"""The theoretical ceiling: best possible score, and its noise band."""
import json

import pytest

from config import get_product
from ml import ceiling, ledger, score
from ml.joint import closed_form_grid
from ml.optimal import expected_pos_hits


def test_knowing_the_law_beats_a_random_ticket_but_only_just():
    for name in ("power_655", "power_645"):
        product = get_product(name)
        _, best = ceiling.exact_optimal(product)
        rnd = ceiling.exact_random(product)
        assert best > rnd, "the optimal ticket must beat a random one"
        # ...and the whole advantage is worth well under one position in six
        assert best - rnd < 1.0


def test_ceiling_ticket_is_valid():
    for name in ("power_655", "power_645"):
        product = get_product(name)
        ticket, _ = ceiling.exact_optimal(product)
        assert len(ticket) == product.main_count
        assert len(set(ticket)) == product.main_count
        assert ticket == sorted(ticket)


def test_exact_random_matches_definition():
    """sum_p sum_v P(v at p)^2 — the collision probability."""
    product = get_product("power_645")
    g = closed_form_grid(product)
    k, N = product.main_count, product.max_value
    expected = sum(g[v][p] ** 2 for p in range(k) for v in range(1, N + 1))
    assert ceiling.exact_random(product) == pytest.approx(expected, abs=1e-12)


def test_no_ticket_can_beat_the_optimal_one():
    """Spot-check the ceiling really is a ceiling, against random tickets."""
    import random
    product = get_product("power_655")
    grid = closed_form_grid(product)
    _, best = ceiling.exact_optimal(product)
    rng = random.Random(3)
    for _ in range(300):
        t = sorted(rng.sample(range(1, product.max_value + 1), product.main_count))
        assert expected_pos_hits(grid, t, product) <= best + 1e-12


def test_simulated_band_brackets_the_ceiling():
    """A perfect model's simulated mean must centre on its exact ceiling."""
    r = ceiling.simulate("power_655", n_draws=200, n_sims=400, seed=1)
    assert r["lo"] <= r["ceiling_score"] <= r["hi"]
    assert r["sim_mean"] == pytest.approx(r["ceiling_score"], abs=0.01)


def test_band_widens_as_sample_shrinks():
    """The whole point of per-model bands: fewer draws => much wider band."""
    few = ceiling.simulate("power_655", n_draws=10, n_sims=400, seed=2)
    many = ceiling.simulate("power_655", n_draws=300, n_sims=400, seed=2)
    assert (few["hi"] - few["lo"]) > (many["hi"] - many["lo"])


def _scored_lines(model, pos_hits_per_draw):
    return [{"game": "power_645", "model": model, "target_date": f"d{i:04d}",
             "ticket": [1, 9, 18, 27, 36, 45], "actual": [2, 3, 4, 5, 6, 7],
             "hits": pos, "pos_hits": pos}
            for i, pos in enumerate(pos_hits_per_draw)]


@pytest.fixture
def stored(tmp_path, monkeypatch):
    monkeypatch.setattr(score, "PRED_DIR", tmp_path)
    monkeypatch.setattr(score, "SCORED_PATH", tmp_path / "scored.jsonl")
    monkeypatch.setattr(score, "SCORECARD_PATH", tmp_path / "scorecard.json")
    monkeypatch.setattr(ledger, "LEDGER_PATH", tmp_path / "ledger.jsonl")

    def write(records):
        lines = [json.dumps(r) for m, hits in records.items()
                 for r in _scored_lines(m, hits)]
        (tmp_path / "scored.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
        score.rebuild_scorecard()
    return write


def _fast_sim(n_draws=20):
    return ceiling.simulate("power_645", n_draws=n_draws, n_sims=400)


def test_a_stored_score_keeps_its_tie_with_an_equal_simulated_score(stored, monkeypatch):
    monkeypatch.setattr(ceiling, "simulate_null",
                        lambda *a, **k: [0.0, 16 / 23 / 6, 17 / 23 / 6, 18 / 23 / 6, 0.5])
    stored({"m": [1] * 17 + [0] * 6})
    row = ceiling.with_observed("power_645", _fast_sim())["observed"][0]
    assert row["p_value"] == pytest.approx(4 / 6)


def test_a_scorecard_stored_before_the_fix_keeps_its_tie(tmp_path, monkeypatch):
    path = tmp_path / "scorecard.json"
    path.write_text(json.dumps({"games": {"power_645": {"models": {
        "m": {"scored": 23, "mean_pos_hits": 0.739, "mean_pos_score": 0.1232}}}}}),
        encoding="utf-8")
    monkeypatch.setattr(score, "SCORECARD_PATH", path)
    monkeypatch.setattr(ceiling, "simulate_null",
                        lambda *a, **k: [0.0, 16 / 23 / 6, 17 / 23 / 6, 18 / 23 / 6, 0.5])
    row = ceiling.with_observed("power_645", _fast_sim())["observed"][0]
    assert row["p_value"] == pytest.approx(4 / 6)


def test_a_player_of_the_laws_best_ticket_is_not_reported_as_a_discovery(stored):
    stored({"law": [1] * 144 + [0] * 156})
    r = ceiling.with_observed("power_645", _fast_sim())
    assert r["any_beats_law"] is False
    assert r["any_significant"] is True


def test_any_significant_always_agrees_with_the_random_ticket_p_it_is_shown_beside(stored):
    for hits in ([0] * 23, [1] * 144 + [0] * 156, [1] * 200 + [0] * 100):
        stored({"m": hits})
        r = ceiling.with_observed("power_645", _fast_sim())
        assert r["any_significant"] is (r["sidak_p"] < 0.05)


def test_a_planted_predictor_that_beats_the_law_is_reported(stored):
    stored({"cheat": [1] * 200 + [0] * 100})
    assert ceiling.with_observed("power_645", _fast_sim())["any_beats_law"] is True


def test_one_lucky_score_among_many_predictors_is_not_a_discovery(stored):
    lucky = [1] * 19 + [0] * 4
    stored({"lucky": lucky})
    assert ceiling.with_observed("power_645", _fast_sim())["any_beats_law"] is True
    stored({"lucky": lucky, **{f"other{i}": [0] * 23 for i in range(14)}})
    assert ceiling.with_observed("power_645", _fast_sim())["any_beats_law"] is False


def test_the_verdict_follows_the_data(stored):
    records = {"zeros": [0] * 23, "lawful": [1] * 144 + [0] * 156,
               "cheat": [1] * 200 + [0] * 100}
    verdicts = {}
    for name, hits in records.items():
        stored({name: hits})
        r = ceiling.with_observed("power_645", _fast_sim())
        assert r["verdict"] in ceiling.format_report(r)
        verdicts[name] = r["verdict"]
    assert len(set(verdicts.values())) == 3
    assert [name for name, text in verdicts.items() if name in text] == ["cheat"]


def test_the_dashboard_card_states_both_comparisons_and_claims_nothing_of_its_own():
    import dashboard

    card = dashboard.HTML_TEMPLATE.split("let ceilCard", 1)[1].split("let indepCard", 1)[0]
    for field in ("C.verdict", "C.band_note", "o.p_law", "C.sidak_p_law", "o.beats_law"):
        assert field in card, field
    for claim in ("Every dot sits inside", "looks impressive", "keeps changing hands"):
        assert claim not in card, claim
    assert "p_value<0.05" not in card.replace(" ", "")
