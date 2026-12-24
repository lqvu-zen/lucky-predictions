"""Betting on each predictor against chance."""
import argparse
import importlib.util
import json
import random
import subprocess
import sys
from pathlib import Path

import pytest

from config import get_product
from ml import ceiling, evalue, score

ROOT = Path(__file__).resolve().parent.parent
GAMES = ("power_655", "power_645")
LAWFUL = [1, 0] * 150
CHEAT = [1] * 200 + [0] * 100


def _lines(model, pos_hits_per_draw, **extra):
    return [{"game": "power_645", "model": model, "target_date": f"d{i:04d}",
             "pos_hits": pos, **extra}
            for i, pos in enumerate(pos_hits_per_draw)]


@pytest.fixture
def record(tmp_path, monkeypatch):
    path = tmp_path / "scored.jsonl"
    monkeypatch.setattr(score, "SCORED_PATH", path)

    def write(*groups):
        path.write_text("".join(json.dumps(line) + "\n" for group in groups for line in group),
                        encoding="utf-8")
    return write


def _summary():
    return evalue.summary("power_645")


def test_wealth_follows_a_hand_worked_example():
    assert evalue.wealth_path([1, 0], 0.5, (0.5,)) == pytest.approx([1.5, 0.75])
    assert evalue.wealth_path([1, 0], 0.5, (0.2, 0.6)) == pytest.approx([1.4, 0.8])


def test_a_later_draw_never_changes_earlier_wealth():
    for later in ([], [6, 6], [0, 0, 0]):
        path = evalue.wealth_path([1, 0, *later], 0.5, (0.5,))
        assert path[:2] == pytest.approx([1.5, 0.75])


def _share_reaching_20(product, line, ticket_for, histories=1000, draws=300):
    rng = random.Random(5)
    numbers = range(1, product.max_value + 1)
    fair = evalue.fair_values(product)[line]
    reached = 0
    for _ in range(histories):
        hits = []
        for _ in range(draws):
            ticket = ticket_for(rng, numbers, product.main_count)
            actual = sorted(rng.sample(numbers, product.main_count))
            hits.append(sum(a == b for a, b in zip(ticket, actual)))
        reached += max(evalue.wealth_path(hits, fair, evalue.SHARES)) >= 20
    return reached / histories


@pytest.mark.parametrize("game", GAMES)
def test_a_skill_free_predictor_rarely_reaches_20_even_when_checked_after_every_draw(game):
    share = _share_reaching_20(get_product(game), "random",
                               lambda rng, numbers, k: sorted(rng.sample(numbers, k)))
    assert 0 < share <= 0.05


@pytest.mark.parametrize("game", GAMES)
def test_the_laws_best_ticket_is_not_caught_by_the_ceiling_line(game):
    product = get_product(game)
    best, _ = ceiling.exact_optimal(product)
    share = _share_reaching_20(product, "ceiling", lambda rng, numbers, k: best)
    assert 0 < share <= 0.05


def test_a_planted_cheat_is_caught(record):
    record(_lines("cheat", CHEAT))
    r = _summary()
    assert r["rows"][0]["beats_ceiling"] is True
    assert r["rows"][0]["result"] == "above the ceiling: check"
    assert "cheat" in r["verdict"]


def test_knowing_only_the_position_law_is_never_called_a_discovery(record):
    record(_lines("law", LAWFUL))
    r = _summary()
    assert r["rows"][0]["beats_random"] is True
    assert r["rows"][0]["beats_ceiling"] is False
    assert r["rows"][0]["result"] == "above random only"
    assert "not an edge" in r["verdict"]


def test_a_wealth_just_under_the_bar_is_not_rounded_up(record, monkeypatch):
    monkeypatch.setattr(evalue, "SHARES", (1.0,))
    record(_lines("m", [1]))
    for fair, peak, marked in ((0.05, 20.0, True), (0.050001, 19.9996, False)):
        monkeypatch.setattr(evalue, "fair_values",
                            lambda product, fair=fair: {"random": fair, "ceiling": fair})
        r = _summary()
        assert r["bar"] == 20
        assert r["rows"][0]["random_peak"] == pytest.approx(peak)
        assert r["rows"][0]["beats_random"] is marked
        assert r["rows"][0]["beats_ceiling"] is marked


def test_every_bet_ever_opened_raises_the_bar(record, monkeypatch):
    monkeypatch.setattr(evalue, "SHARES", (1.0,))
    monkeypatch.setattr(evalue, "fair_values",
                        lambda product: {"random": 0.02, "ceiling": 0.02})
    record(_lines("a", [1]), _lines("b", [0]), _lines("c", [0]),
           _lines("joint-grid", [0], algorithm=1))
    r = _summary()
    assert (r["bets"], r["bar"]) == (4, 80)
    assert r["rows"][0]["random_peak"] == pytest.approx(50)
    assert r["any_beats_random"] is False
    assert r["any_beats_ceiling"] is False
    assert r["lone_note"] == (
        "1 predictor reached 20 against a random ticket but not the bar of 80. Knowing the "
        "fixed position law can be enough to grow there, and predictors that share tickets "
        "rise together. 1 predictor reached 20 against the ceiling but not the bar of 80. "
        "With 4 bets open, that is expected now and then.")


def _lone_record(record, monkeypatch, fair):
    monkeypatch.setattr(evalue, "SHARES", (1.0,))
    monkeypatch.setattr(evalue, "fair_values", lambda product: fair)
    record(_lines("a", [1]), _lines("b", [1]), _lines("c", [0]))
    return _summary()


def test_lone_predictors_on_the_random_line_are_not_explained_by_the_number_of_bets(
        record, monkeypatch):
    r = _lone_record(record, monkeypatch, {"random": 0.025, "ceiling": 0.5})
    assert r["lone_note"] == (
        "2 predictors reached 20 against a random ticket but not the bar of 60. Knowing the "
        "fixed position law can be enough to grow there, and predictors that share tickets "
        "rise together.")


def test_lone_predictors_on_the_ceiling_line_are_put_down_to_the_number_of_bets(
        record, monkeypatch):
    r = _lone_record(record, monkeypatch, {"random": 0.5, "ceiling": 0.025})
    assert r["lone_note"] == (
        "2 predictors reached 20 against the ceiling but not the bar of 60. With 3 bets open, "
        "that is expected now and then.")


def test_wealth_follows_the_draw_dates_not_the_order_of_the_lines(record, monkeypatch):
    monkeypatch.setattr(evalue, "SHARES", (0.5,))
    monkeypatch.setattr(evalue, "fair_values",
                        lambda product: {"random": 0.5, "ceiling": 0.5})
    for lines in (_lines("m", [1, 0]), _lines("m", [1, 0])[::-1]):
        record(lines)
        row = _summary()["rows"][0]
        assert (row["random_peak"], row["random_now"]) == pytest.approx((1.5, 0.75))


def test_older_and_after_draw_tickets_place_no_bet(record):
    current = _lines("joint-grid", [1, 0], algorithm=2)
    record(current)
    alone = _summary()
    record(current, _lines("joint-grid", [6] * 5, algorithm=1),
           _lines("backfilled", [6] * 5, version="backfill"))
    r = _summary()
    assert r["rows"] == alone["rows"]
    assert (alone["bets"], r["bets"]) == (1, 2)


def test_no_scored_draw_gives_an_empty_table_and_says_so(record):
    r = _summary()
    assert r["rows"] == []
    assert r["verdict"] == "No predictor has a scored draw yet."
    assert r["lone_note"] == ""
    assert r["verdict"] in evalue.format_report(r)


def _command_output(capsys):
    spec = importlib.util.spec_from_file_location("run_cli", ROOT / "run.py")
    cli = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cli)
    capsys.readouterr()
    cli.cmd_evalue(argparse.Namespace(product="power_645"))
    return capsys.readouterr().out


def test_the_verdict_follows_the_data_and_the_command_prints_it(record, capsys):
    records = {"zeros": [0] * 23, "lawful": LAWFUL, "cheat": CHEAT}
    verdicts = {}
    for name, hits in records.items():
        record(_lines(name, hits))
        r = _summary()
        assert r["verdict"] in evalue.format_report(r)
        assert r["verdict"] in _command_output(capsys)
        verdicts[name] = r["verdict"]
    assert len(set(verdicts.values())) == 3
    assert "cheat" in verdicts["cheat"]


def test_the_card_shows_both_lines_and_takes_its_conclusion_from_the_data():
    import dashboard

    card = dashboard.HTML_TEMPLATE.split("let betCard", 1)[1].split("let overfitCard", 1)[0]
    for field in ("random_peak", "ceiling_peak", "E.bar", "E.verdict", "r.result"):
        assert field in card, field


def test_it_runs_without_the_ml_extra(record, tmp_path):
    record(_lines("m", [1, 0]))
    code = ("import sys\n"
            "sys.modules['numpy'] = None\n"
            "sys.modules['sklearn'] = None\n"
            "sys.path.insert(0, sys.argv[1])\n"
            "from pathlib import Path\n"
            "from ml import evalue, score\n"
            "score.SCORED_PATH = Path(sys.argv[2])\n"
            "print(evalue.summary('power_645')['bets'])\n")
    done = subprocess.run(
        [sys.executable, "-c", code, str(ROOT / "src"), str(tmp_path / "scored.jsonl")],
        capture_output=True, text=True)
    assert done.stdout.strip() == "1", done.stderr
