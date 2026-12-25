import datetime as dt
import importlib.util
import json
import pathlib
from collections import Counter

import config
import predict
import pytest
from ml import ceiling, chain, decode, evalue, joint, ledger, perpos, positional, sampler, score
from ml.score import hits_and_pos

ROOT = pathlib.Path(__file__).resolve().parent.parent
OLD_VERSION = "2026-09-28T21:00:12"
NEW_VERSION = "2026-09-29T21:53:02"
SPREAD = [1, 9, 18, 27, 36, 45]
LOW = [1, 2, 3, 4, 5, 6]


def test_position_accuracy_example():
    # actual 1-2-3-4-5-6 vs guess 1-19-29-37-36-55 -> only the 1 is right,
    # and it's at the right (first) position, so 1 hit and 1 pos-hit
    hits, pos = hits_and_pos([1, 19, 29, 37, 36, 55], [1, 2, 3, 4, 5, 6], 6)
    assert hits == 1
    assert pos == 1


def test_right_number_wrong_position_counts_as_hit_not_pos():
    # 2 is present but not at its sorted position
    hits, pos = hits_and_pos([2, 10, 20, 30, 40, 50], [1, 2, 3, 4, 5, 6], 6)
    assert hits == 1
    assert pos == 0


def test_perfect_ticket():
    hits, pos = hits_and_pos([1, 2, 3, 4, 5, 6], [6, 5, 4, 3, 2, 1], 6)
    assert (hits, pos) == (6, 6)


def test_uses_only_main_numbers():
    # actual has a 7th bonus number that must be ignored
    hits, pos = hits_and_pos([1, 2, 3, 4, 5, 6], [1, 2, 3, 4, 5, 6, 99], 6)
    assert (hits, pos) == (6, 6)


@pytest.fixture
def record(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(score, "PRED_DIR", tmp_path)
    monkeypatch.setattr(score, "SCORED_PATH", tmp_path / "scored.jsonl")
    monkeypatch.setattr(score, "SCORECARD_PATH", tmp_path / "scorecard.json")
    monkeypatch.setattr(ledger, "PRED_DIR", tmp_path)
    monkeypatch.setattr(ledger, "LEDGER_PATH", tmp_path / "ledger.jsonl")
    return tmp_path


def _write(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def _read(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def _scored(model, version, target_date, hits, pos_hits, **extra):
    return {"game": "power_645", "model": model, "version": version,
            "target_date": target_date, "ticket": SPREAD, "actual": LOW,
            "hits": hits, "pos_hits": pos_hits, **extra}


def _pending(model, version, target_date, ticket=SPREAD, **extra):
    return {"game": "power_645", "target_date": target_date, "model": model,
            "version": version, "ticket": ticket, "scored": False, **extra}


def _fix_next_draw(monkeypatch, days):
    monkeypatch.setattr(config.Product, "next_draw_date",
                        lambda self, ref=None: dt.date.fromisoformat(days[self.name]))


def test_each_new_ticket_is_logged_once_with_its_algorithm(record, monkeypatch):
    next_draws = {"power_655": "2026-12-26", "power_645": "2026-12-25"}
    _fix_next_draw(monkeypatch, next_draws)
    for product in config.PRODUCTS.values():
        _write(product.raw_path, [
            {"date": (dt.date(2026, 12, 22) - dt.timedelta(days=2 * (59 - i))).isoformat(),
             "id": f"{i:05d}",
             "result": sorted((i * 7 + 8 * j) % product.max_value + 1 for j in range(6))}
            for i in range(60)])
    for module in (positional, chain, perpos):
        monkeypatch.setattr(module, "predict_next", lambda name, kind=None: {
            "target_date": next_draws[name], "ticket": SPREAD})
    spec = importlib.util.spec_from_file_location("run", ROOT / "run.py")
    run = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(run)

    run._run_ml_loop(verbose=False)
    run._run_ml_loop(verbose=False)

    lines = ledger.load()
    assert Counter(line["game"] for line in lines) == {"power_655": 14, "power_645": 14}
    assert len({(line["game"], line["model"]) for line in lines}) == 28
    for line in lines:
        assert line["target_date"] == next_draws[line["game"]]
    algorithms = {line["model"]: line.get("algorithm") for line in lines}
    assert algorithms["chain-ridge"] == 2
    assert algorithms["sampler"] == 1
    assert "gap-ridge" not in algorithms


def test_scoring_keeps_the_algorithm_and_leaves_old_lines_alone(record):
    _write(config.get_product("power_645").raw_path,
           [{"date": "2026-12-20", "id": "01604", "result": [1, 9, 20, 21, 22, 27]}])
    before = [_pending("chain-ridge", OLD_VERSION, "2026-12-20"),
              _pending("sampler", "bf", "2026-12-20"),
              _pending("chain-ridge", NEW_VERSION, "2026-12-20", algorithm=2),
              _pending("chain-ridge", NEW_VERSION, "2026-12-23", algorithm=2)]
    _write(ledger.LEDGER_PATH, before)

    score.score_pending()

    assert ledger.load() == [{**before[0], "scored": True}, {**before[1], "scored": True},
                             {**before[2], "scored": True}, before[3]]
    legacy, after_draw, stamped = _read(score.SCORED_PATH)
    assert "algorithm" not in legacy
    assert "algorithm" not in after_draw
    assert stamped.get("algorithm") == 2
    assert [(s["hits"], s["pos_hits"]) for s in (legacy, after_draw, stamped)] == [(3, 2)] * 3


def test_older_and_after_draw_tickets_stay_out_of_the_current_record(record):
    _write(score.SCORED_PATH, [
        _scored("sampler", "bf", "2026-07-19", 6, 6),
        _scored("positional-ridge", "bf", "2026-07-19", 6, 6),
        _scored("consensus", "backfill", "2026-07-22", 6, 6),
        _scored("sampler", "2026-08-01T20:00:05", "2026-08-02", 2, 2),
        _scored("positional-ridge", OLD_VERSION, "2026-09-30", 4, 4),
        _scored("positional-ridge", NEW_VERSION, "2026-10-02", 3, 1),
        _scored("positional-ridge", "2026-10-02T20:00:05", "2026-10-04", 0, 0, algorithm=2),
        _scored("positional-ridge", "2026-10-04T20:00:05", "2026-10-07", 1, 1, algorithm=1),
    ])

    game = score.rebuild_scorecard()["games"]["power_645"]

    assert {m: (r.get("algorithm"), r["scored"], r["pos_hits_total"], r["net"])
            for m, r in game["models"].items()} == {
        "positional-ridge": (2, 2, 1, 10_000), "sampler": (1, 1, 2, -10_000)}
    assert [(r["model"], r["algorithm"], r["scored"], r["pos_hits_total"], r["net"])
            for r in game["older"]] == [("positional-ridge", 1, 2, 5, 280_000)]
    assert game["total_scored"] == 3
    assert game["trend"] == {
        "labels": ["2026-08-02", "2026-10-02", "2026-10-04"],
        "series": {"positional-ridge": [None, 0.1667, 0.0833],
                   "sampler": [0.3333, 0.3333, 0.3333]}}
    assert [(h["date"], [p["model"] for p in h["preds"]]) for h in game["history"]] == [
        ("2026-10-07", ["positional-ridge"]), ("2026-10-04", ["positional-ridge"]),
        ("2026-10-02", ["positional-ridge"]), ("2026-09-30", ["positional-ridge"]),
        ("2026-08-02", ["sampler"])]


def test_a_predictor_with_only_older_tickets_has_no_current_record(record):
    _write(score.SCORED_PATH, [
        _scored("positional-ridge", OLD_VERSION, "2026-09-27", 5, 5),
        _scored("sampler", OLD_VERSION, "2026-09-27", 0, 0)])
    _write(ledger.LEDGER_PATH, [
        _pending("positional-ridge", "2026-12-23T20:00:05", "2026-12-25", algorithm=2),
        _pending("sampler", "2026-12-23T20:00:05", "2026-12-25", algorithm=1)])

    game = score.rebuild_scorecard()["games"]["power_645"]

    assert set(game["models"]) == {"sampler"}
    assert [(r["model"], r["algorithm"]) for r in game["older"]] == [("positional-ridge", 1)]
    assert game["next_prediction"]["model_order"] == ["sampler", "positional-ridge"]
    assert set(game["next_prediction"]["model_stats"]) == {"sampler"}


def test_the_scorecard_holds_the_position_score_and_the_expected_score(record):
    _write(config.get_product("power_645").raw_path, [
        {"date": "2026-12-18", "id": "01603", "result": [1, 9, 18, 20, 21, 22]},
        {"date": "2026-12-20", "id": "01604", "result": [2, 3, 4, 5, 6, 7]}])
    for model, algorithm in (("chain-ridge", 2), ("sampler", 1)):
        ledger.append(_pending(model, NEW_VERSION, "2026-12-18", algorithm=algorithm))
    ledger.append(_pending("sampler", NEW_VERSION, "2026-12-20", LOW, algorithm=1))
    score.score_pending()

    models = score.rebuild_scorecard()["games"]["power_645"]["models"]

    assert (models["chain-ridge"]["mean_pos_score"], models["chain-ridge"]["mean_hits"],
            models["chain-ridge"]["law_pos_score"]) == (0.5, 3.0, 0.08)
    assert (models["sampler"]["mean_pos_score"], models["sampler"]["mean_hits"],
            models["sampler"]["law_pos_score"]) == (0.25, 4.0, 0.0525)


def test_p_values_use_only_the_current_algorithm(record):
    _write(score.SCORED_PATH, [
        _scored("positional-ridge", "bf", "2026-07-19", 6, 6),
        _scored("positional-ridge", OLD_VERSION, "2026-09-25", 6, 6),
        _scored("positional-ridge", OLD_VERSION, "2026-09-27", 6, 6),
        _scored("positional-ridge", NEW_VERSION, "2026-10-02", 1, 1),
        _scored("positional-ridge", NEW_VERSION, "2026-10-04", 0, 0),
        _scored("gap-ridge", OLD_VERSION, "2026-09-27", 6, 6)])
    score.rebuild_scorecard()

    result = ceiling.with_observed(
        "power_645", ceiling.simulate("power_645", n_draws=20, n_sims=200))

    assert [(r["model"], r["scored"], r["score"]) for r in result["observed"]] == [
        ("positional-ridge", 2, pytest.approx(1 / 12))]
    assert result["n_models"] == 1


def test_a_retired_predictors_tickets_are_still_scored_and_counted(record):
    _write(config.get_product("power_645").raw_path,
           [{"date": "2026-12-25", "id": "01606", "result": [1, 9, 20, 21, 22, 27]}])
    _write(score.SCORED_PATH, [
        _scored("gap-ridge", OLD_VERSION, "2026-09-27", 0, 0),
        _scored("sampler", NEW_VERSION, "2026-10-02", 1, 1)])
    _write(ledger.LEDGER_PATH, [
        _pending("gap-ridge", "2026-12-23T20:00:05", "2026-12-25", algorithm=2)])

    score.score_pending()
    game = score.rebuild_scorecard()["games"]["power_645"]

    assert (game["models"]["gap-ridge"]["algorithm"],
            game["models"]["gap-ridge"]["scored"]) == (2, 1)
    assert [(r["model"], r["algorithm"]) for r in game["older"]] == [("gap-ridge", 1)]
    observed = ceiling.with_observed(
        "power_645", ceiling.simulate("power_645", n_draws=20, n_sims=200))
    assert observed["n_models"] == 2
    assert evalue.summary("power_645")["bets"] == 3


LOGGED_VOTERS = {
    "positional-ridge": [1, 11, 29, 34, 41, 55],
    "positional-gb": [1, 11, 24, 35, 47, 55],
    "joint-grid": [1, 11, 22, 33, 44, 55],
    "gap-ridge": [1, 11, 29, 34, 41, 55],
    "chain-ridge": [1, 11, 20, 36, 47, 55],
    "perpos-clf": [1, 11, 29, 34, 41, 55],
    "perpos-hgb": [3, 11, 29, 34, 42, 55],
    "perpos-mlp": [1, 11, 29, 34, 41, 55],
    "sampler": [4, 18, 46, 50, 52, 54],
    "fun-random": [2, 7, 23, 28, 30, 55],
    "fun-hot": [8, 12, 39, 49, 52, 55],
    "fun-cold": [24, 36, 43, 44, 48, 54],
    "fun-overdue": [11, 32, 35, 39, 48, 52],
    "fun-balanced": [5, 23, 27, 28, 29, 50],
}


def _replay(model):
    if model == "consensus":
        return decode.consensus_ticket(list(LOGGED_VOTERS.values()),
                                       config.get_product("power_655"))
    if model.startswith("fun-"):
        lines = predict.suggest_all("power_655", tickets=1, seed=20261224)
        return lines[model.removeprefix("fun-")][0]
    module = {"sampler": sampler, "joint-grid": joint}[model]
    return module.predict_next("power_655")["ticket"]


@pytest.mark.parametrize("model, algorithm, logged", [
    ("fun-random", 1, LOGGED_VOTERS["fun-random"]),
    ("fun-hot", 1, LOGGED_VOTERS["fun-hot"]),
    ("fun-cold", 1, LOGGED_VOTERS["fun-cold"]),
    ("fun-overdue", 1, LOGGED_VOTERS["fun-overdue"]),
    ("fun-balanced", 1, LOGGED_VOTERS["fun-balanced"]),
    ("sampler", 1, LOGGED_VOTERS["sampler"]),
    ("joint-grid", 2, LOGGED_VOTERS["joint-grid"]),
    ("consensus", 2, [1, 11, 29, 34, 41, 55]),
])
def test_a_predictor_at_the_same_algorithm_repeats_its_logged_ticket(model, algorithm, logged,
                                                                    tmp_path, monkeypatch):
    if ledger.current_algorithm(model) != algorithm:
        pytest.skip(f"{model} has a newer algorithm than its logged ticket")
    history = _read(config.get_product("power_655").raw_path)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    _write(config.get_product("power_655").raw_path,
           [draw for draw in history if draw["date"] <= "2026-12-22"])
    _fix_next_draw(monkeypatch, {"power_655": "2026-12-24"})

    assert _replay(model) == logged
