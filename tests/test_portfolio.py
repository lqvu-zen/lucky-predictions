import dataclasses
import subprocess
import sys
from itertools import combinations
from pathlib import Path

import config
import dashboard
import portfolio
import pytest
import ticket_ev

ROOT = Path(__file__).resolve().parent.parent
TWO_TIERS = ((2, 50_000), (3, 500_000))


def _game(main_count, max_value):
    return dataclasses.replace(config.POWER_655, main_count=main_count,
                               max_value=max_value, prize_tiers=TWO_TIERS)


def _draws(game):
    return [set(d) for d in combinations(range(1, game.max_value + 1), game.main_count)]


def _all_lines(game):
    return [set(line) for line in
            combinations(range(1, game.max_value + 1), game.main_count)]


def _share_won(line_sets, draws, needed):
    wins = sum(any(len(line & draw) >= needed for line in lines)
               for lines in line_sets for draw in draws)
    return wins / (len(line_sets) * len(draws))


def _run(*args):
    return subprocess.run([sys.executable, str(ROOT / "run.py"), "portfolio", *args],
                          capture_output=True, text=True, encoding="utf-8")


def _way(comparison, key):
    return next(way for way in comparison["ways"] if way["key"] == key)


@pytest.mark.parametrize("lines", [1, 3, 7, 9, 28])
def test_wheel_chance_matches_enumeration(lines):
    game = dataclasses.replace(config.POWER_655, max_value=13)
    tickets = [set(t) for t in portfolio.wheel_lines(game, lines)]
    draws = _draws(game)

    assert len(draws) == 1716
    assert len(tickets) == lines
    assert portfolio.wheel_chance(game, lines) == pytest.approx(
        _share_won([tickets], draws, 3))


def test_random_chance_matches_enumeration():
    game = _game(3, 7)
    lines = _all_lines(game)
    pairs = [(a, b) for a in lines for b in lines]

    assert portfolio.random_chance(game, 2) == pytest.approx(
        _share_won(pairs, _draws(game), 2))


@pytest.mark.parametrize("lines", [1, 2, 3])
def test_spread_chance_matches_enumeration(lines):
    game = _game(3, 10)
    disjoint = [{1, 2, 3}, {4, 5, 6}, {7, 8, 9}][:lines]

    assert portfolio.spread_chance(game, lines) == pytest.approx(
        _share_won([disjoint], _draws(game), 2))


def test_spread_chance_past_the_disjoint_limit_matches_enumeration():
    game = _game(3, 7)
    lines = _all_lines(game)
    sets = [(a, b, c) for a in lines for b in lines if not a & b for c in lines]

    assert portfolio.spread_chance(game, 3) == pytest.approx(
        _share_won(sets, _draws(game), 2))


@pytest.mark.parametrize("name", ["power_655", "power_645"])
def test_one_line_equals_ticket_ev(name):
    one = ticket_ev.summary(name)
    ways = portfolio.compare(config.get_product(name), 1)["ways"]

    assert [way["key"] for way in ways] == ["wheel", "random", "spread"]
    assert ways[0]["detail"] == "1 line from 6 numbers"
    for way in ways:
        assert way["p_any"] == pytest.approx(one["p_any_prize"])
        assert way["net_ev"] == pytest.approx(one["net_ev"])


@pytest.mark.parametrize("name, wheel, random, spread", [
    ("power_655", 0.02228, 0.08966, 0.09302),
    ("power_645", 0.03937, 0.15537, 0.16581),
])
def test_known_figures_at_seven_lines(name, wheel, random, spread):
    game = config.get_product(name)

    assert portfolio.wheel_chance(game, 7) == pytest.approx(wheel, abs=5e-6)
    assert portfolio.random_chance(game, 7) == pytest.approx(random, abs=5e-6)
    assert portfolio.spread_chance(game, 7) == pytest.approx(spread, abs=5e-6)


def test_every_way_has_the_value_of_its_real_payouts():
    game = _game(3, 7)
    pay = dict(game.prize_tiers)
    draws = _draws(game)
    lines = _all_lines(game)
    played = {
        "wheel": [[set(t) for t in portfolio.wheel_lines(game, 2)]],
        "random": [(a, b) for a in lines for b in lines],
        "spread": [({1, 2, 3}, {4, 5, 6})],
    }
    comparison = portfolio.compare(game, 2)

    for key, line_sets in played.items():
        paid = sum(pay.get(len(line & draw), 0)
                   for tickets in line_sets for line in tickets for draw in draws)
        value = paid / (len(line_sets) * len(draws)) - 2 * game.ticket_cost
        assert _way(comparison, key)["net_ev"] == pytest.approx(value), key


@pytest.mark.parametrize("name", ["power_655", "power_645"])
def test_every_count_loses_the_same_whichever_way(name):
    by_count = portfolio.summary(name)["by_count"]

    assert [c["lines"] for c in by_count] == list(range(1, 29))
    for comparison in by_count:
        losses = [way["net_ev"] for way in comparison["ways"]]
        assert losses == pytest.approx([losses[0]] * 3)
        assert losses[0] < 0


@pytest.mark.parametrize("name, loss, chances", [
    ("power_655", "53,338", ("2.228%", "8.966%", "9.302%")),
    ("power_645", "50,098", ("3.937%", "15.537%", "16.581%")),
])
def test_the_report_states_the_loss_beside_each_chance(name, loss, chances):
    done = _run(name, "--lines", "7")

    assert done.returncode == 0, done.stderr
    for way, chance in zip(("Wheel", "Random", "Spread out"), chances):
        row = next(line for line in done.stdout.splitlines()
                   if line.strip().startswith(way))
        assert loss in row, way
        assert chance in row, way


@pytest.mark.parametrize("name, fits", [("power_655", 9), ("power_645", 7)])
def test_the_row_text_says_whether_the_lines_fit(name, fits):
    game = config.get_product(name)

    assert (_way(portfolio.compare(game, fits), "spread")["detail"]
            == "no number in two lines")
    assert (_way(portfolio.compare(game, fits + 1), "spread")["detail"]
            == f"fresh shuffle every {fits} lines; no repeats within a batch")


@pytest.mark.parametrize("lines, detail", [
    (7, "all 7 lines from 7 numbers (bao 7)"),
    (10, "10 of the 28 lines from 8 numbers"),
])
def test_the_wheel_row_says_whether_the_wheel_is_full(lines, detail):
    assert _way(portfolio.compare(config.POWER_655, lines), "wheel")["detail"] == detail


def test_wheel_lines_are_in_colexicographic_order():
    assert portfolio.wheel_lines(config.POWER_655, 8) == [
        [1, 2, 3, 4, 5, 6],
        [1, 2, 3, 4, 5, 7],
        [1, 2, 3, 4, 6, 7],
        [1, 2, 3, 5, 6, 7],
        [1, 2, 4, 5, 6, 7],
        [1, 3, 4, 5, 6, 7],
        [2, 3, 4, 5, 6, 7],
        [1, 2, 3, 4, 5, 8],
    ]


@pytest.mark.parametrize("lines", ["0", "29"])
def test_a_count_out_of_range_is_refused(lines):
    assert _run("power_655", "--lines", lines).returncode == 2


def test_the_page_payload_and_card_carry_the_comparison(monkeypatch):
    for wrapper in ("_proper_summary", "_ceiling_summary", "_evalue_summary",
                    "_residual_summary", "_overfit_summary", "_indep_summary"):
        monkeypatch.setattr(dashboard, wrapper, lambda name: None)

    for name in config.PRODUCTS:
        payload = dashboard._product_payload(name, None)
        assert len(payload["portfolio"]["by_count"]) == 28

    template = dashboard.HTML_TEMPLATE
    assert "${linesCard}" in template
    assert "wireLines(k);" in template.split("function markScrollers", 1)[0]
    assert "d.portfolio" in template.split("let linesCard", 1)[1].split("let resCard", 1)[0]
    script = template.split("function wireLines", 1)[1].split("function drawChart", 1)[0]
    for field in ("r.net_ev", "r.p_any", "c.verdict"):
        assert field in script, field
