import datetime as dt
import json
import re

import analyze
import config
import dashboard
import predict
import pytest
from ml import joint

CARD_GROUND = "#19202e"
NEXT_DRAW = {"power_655": "2026-12-24", "power_645": "2026-12-25"}
LOGGED = {
    "random": [1, 2, 3, 4, 5, 6],
    "hot": [2, 3, 4, 5, 6, 7],
    "cold": [3, 4, 5, 6, 7, 8],
    "overdue": [4, 5, 6, 7, 8, 9],
    "balanced": [5, 6, 7, 8, 9, 10],
}
LOGGED_JOINT = [11, 12, 13, 14, 15, 16]
UNLOGGED_JOINT = {
    "power_655": [1, 16, 24, 32, 40, 55],
    "power_645": [1, 9, 17, 27, 33, 41],
}


def _luminance(colour):
    channels = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast(a, b):
    high, low = sorted((_luminance(a), _luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


def test_build_writes_one_page_with_both_games(tmp_path, monkeypatch):
    monkeypatch.setattr(dashboard, "_product_payload",
                        lambda name, scorecard: {"label": name, "draws": 0})
    monkeypatch.setattr(dashboard, "load_scorecard", lambda: None)
    monkeypatch.setattr(dashboard, "REPORTS_DIR", tmp_path)

    page = dashboard.build(tmp_path / "dashboard.html")

    with open(page, encoding="utf-8") as f:
        html = f.read()
    embedded, _ = json.JSONDecoder().raw_decode(html.split("const DATA = ", 1)[1])
    assert set(embedded) == {"power_655", "power_645"}
    for placeholder in ("__DATA__", "__GENERATED__", "__FAVICON__", "__LOGO__"):
        assert placeholder not in html


def test_secondary_text_is_readable_on_a_card():
    for token in ("--muted", "--faint"):
        colour = re.search(token + r":\s*(#[0-9a-fA-F]{6})", dashboard.HTML_TEMPLATE).group(1)
        assert _contrast(colour, CARD_GROUND) >= 4.5, token


def test_no_text_is_smaller_than_12px():
    css = re.findall(r"font-size:\s*([\d.]+)px", dashboard.HTML_TEMPLATE)
    chart = re.findall(r"font:\s*\{\s*size:\s*([\d.]+)", dashboard.HTML_TEMPLATE)
    assert css and chart
    assert [s for s in css + chart if float(s) < 12] == []


def _style_parts():
    css = dashboard.HTML_TEMPLATE.split("<style>", 1)[1].split("</style>", 1)[0]
    outside, phone, pos = "", "", 0
    for match in re.finditer(r"@media\(max-width:820px\)\{", css):
        depth, end = 1, match.end()
        while depth:
            depth += {"{": 1, "}": -1}.get(css[end], 0)
            end += 1
        outside += css[pos:match.start()]
        phone += css[match.end():end - 1]
        pos = end
    return outside + css[pos:], phone


def _rules(css):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    return [([s.strip() for s in selectors.split(",")], body)
            for selectors, body in re.findall(r"([^{}]+)\{([^{}]*)\}", css)]


def _declarations(css, selector):
    found = {}
    for selectors, body in _rules(css):
        if selector in selectors:
            for declaration in body.split(";"):
                if ":" in declaration:
                    name, value = declaration.split(":", 1)
                    found[name.strip()] = value.strip()
    return found


def test_controls_use_the_page_font():
    outside, phone = _style_parts()
    for control in ("button", "input"):
        assert _declarations(outside, control).get("font-family") == "inherit", control
    for selectors, body in _rules(outside + phone):
        if any(re.match(r"\.(tab|evin|evbtn)(?![\w-])", s) for s in selectors):
            assert not re.search(r"(^|;)\s*font(-family)?\s*:", body), selectors


def test_a_phone_history_row_puts_the_ticket_under_the_score():
    outside, phone = _style_parts()
    assert _declarations(phone, ".htab tr").get("display") == "grid"
    ticket = _declarations(phone, ".htab td:nth-child(2)")
    assert ticket.get("grid-row") == "2"
    assert ticket.get("grid-column") == "1/-1"
    assert "grid" not in _declarations(outside, ".htab tr").get("display", "")


def test_scrolling_tables_are_named_again_when_their_size_changes():
    template = dashboard.HTML_TEMPLATE
    observer = re.search(r"const (\w+) = new ResizeObserver\(\(\)=>markScrollers\(\)\);", template)
    assert observer
    wrap_loop = template.split("p.querySelectorAll('table')", 1)[1].split("wireEvCalc(k);", 1)[0]
    for element in ("w", "t"):
        assert f"{observer.group(1)}.observe({element});" in wrap_loop, element


@pytest.fixture
def temporary_draws(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config.Product, "next_draw_date",
                        lambda self, ref=None: dt.date.fromisoformat(NEXT_DRAW[self.name]))
    for wrapper in ("_proper_summary", "_ceiling_summary", "_residual_summary",
                    "_overfit_summary", "_indep_summary"):
        monkeypatch.setattr(dashboard, wrapper, lambda name: None)
    for product in config.PRODUCTS.values():
        rows = []
        for i in range(60):
            day = dt.date(2026, 12, 22) - dt.timedelta(days=2 * (59 - i))
            numbers = sorted((i * 7 + 8 * j) % product.max_value + 1 for j in range(6))
            rows.append(json.dumps({"date": day.isoformat(), "id": f"{i:05d}", "result": numbers}))
        product.raw_path.write_text("\n".join(rows), encoding="utf-8")


def _scorecard(game, target_date):
    by_model = {f"fun-{strategy}": ticket for strategy, ticket in LOGGED.items()}
    by_model["joint-grid"] = LOGGED_JOINT
    return {"games": {game: {"next_prediction": {"target_date": target_date,
                                                 "by_model": by_model}}}}


def _set_clock(monkeypatch, day):
    class Clock(dt.datetime):
        @classmethod
        def now(cls, tz=None):
            return cls.fromisoformat(day)
    monkeypatch.setattr(analyze, "datetime", Clock)


@pytest.mark.parametrize("game", ["power_655", "power_645"])
def test_fun_lines_show_the_tickets_logged_for_the_next_draw(game, temporary_draws):
    payload = dashboard._product_payload(game, _scorecard(game, NEXT_DRAW[game]))

    assert payload["predictions"] == LOGGED


@pytest.mark.parametrize("game", ["power_655", "power_645"])
def test_fun_lines_ignore_tickets_logged_for_an_earlier_draw(game, temporary_draws):
    payload = dashboard._product_payload(game, _scorecard(game, "2026-12-20"))

    assert set(payload["predictions"]) == set(LOGGED)
    for strategy, line in payload["predictions"].items():
        assert len(set(line)) == 6
        assert line != LOGGED[strategy]


@pytest.mark.parametrize("game", ["power_655", "power_645"])
def test_fun_lines_for_an_unlogged_draw_do_not_change_with_the_day(game, temporary_draws,
                                                                 monkeypatch):
    _set_clock(monkeypatch, "2026-12-22")
    first = dashboard._product_payload(game, None)["predictions"]
    _set_clock(monkeypatch, "2026-12-24")
    second = dashboard._product_payload(game, None)["predictions"]

    assert first == second


@pytest.mark.parametrize("game", ["power_655", "power_645"])
def test_model_pick_shows_the_joint_ticket_logged_for_the_next_draw(game, temporary_draws):
    payload = dashboard._product_payload(game, _scorecard(game, NEXT_DRAW[game]))

    assert payload["joint"]["ticket"] == LOGGED_JOINT


@pytest.mark.parametrize("game", ["power_655", "power_645"])
def test_model_pick_for_an_unlogged_draw_is_the_ticket_joint_grid_would_log(game,
                                                                          temporary_draws):
    payload = dashboard._product_payload(game, _scorecard(game, "2026-12-20"))

    assert payload["joint"]["ticket"] == UNLOGGED_JOINT[game]
    assert joint.predict_next(game)["ticket"] == UNLOGGED_JOINT[game]


CONSENSUS_TICKET = [1, 11, 24, 34, 43, 53]
VOTERS = {
    "sampler": [1, 11, 29, 34, 41, 55],
    "ridge-pos": [1, 11, 24, 35, 47, 55],
    "gb-pos": [6, 26, 29, 31, 43, 54],
    "fun-random": [3, 10, 19, 32, 47, 55],
    "fun-hot": [1, 11, 20, 34, 41, 52],
}


def _votes_payload(**next_prediction):
    scorecard = {"games": {"power_655": {"next_prediction": {
        "target_date": NEXT_DRAW["power_655"], **next_prediction}}}}
    return dashboard._product_payload("power_655", scorecard)["position_votes"]


def test_consensus_votes_are_counted_per_position(temporary_draws):
    votes = _votes_payload(by_model={**VOTERS, "consensus": CONSENSUS_TICKET},
                           consensus_ticket=CONSENSUS_TICKET)

    assert votes == [
        {"top": [[1, 3], [3, 1], [6, 1]], "others": 0},
        {"top": [[11, 3], [10, 1], [26, 1]], "others": 0},
        {"top": [[29, 2], [19, 1], [20, 1], [24, 1]], "others": 0},
        {"top": [[34, 2], [31, 1], [32, 1]], "others": 1},
        {"top": [[41, 2], [47, 2], [43, 1]], "others": 0},
        {"top": [[55, 3], [52, 1], [54, 1], [53, 0]], "others": 0},
    ]


def test_no_position_votes_without_voters_or_a_consensus_ticket(temporary_draws):
    assert _votes_payload(by_model={"consensus": CONSENSUS_TICKET},
                          consensus_ticket=CONSENSUS_TICKET) is None
    assert _votes_payload(by_model=VOTERS) is None


def test_suggest_still_returns_lines_without_any_draws(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)

    lines = predict.suggest("power_655")["tickets"]

    assert [len(set(line)) for line in lines] == [6, 6, 6]


def _record(**extra):
    return {"scored": 2, "mean_hits": 1.0, "pos_hits_total": 1, "mean_pos_score": 0.0833,
            "best_pos_hits": 1, "best_pos_count": 1, "law_pos_score": 0.08,
            "spent": 20000, "won": 0, "net": -20000, "return_pct": -100.0, **extra}


@pytest.mark.parametrize("games", [
    {"models": {"sampler": _record()}, "total_scored": 2},
    {"models": {"sampler": _record(algorithm=1)}, "total_scored": 2,
     "older": [_record(model="joint-grid", algorithm=1)]},
    {"models": {}, "total_scored": 0, "older": [_record(model="joint-grid", algorithm=1)]},
], ids=["no older key", "older record", "only an older record"])
def test_the_page_builds_with_and_without_an_older_record(games, temporary_draws, tmp_path,
                                                          monkeypatch):
    monkeypatch.setattr(dashboard, "load_scorecard",
                        lambda: {"games": {name: games for name in config.PRODUCTS}})
    monkeypatch.setattr(dashboard, "REPORTS_DIR", tmp_path)

    with open(dashboard.build(tmp_path / "dashboard.html"), encoding="utf-8") as f:
        html = f.read()

    embedded, _ = json.JSONDecoder().raw_decode(html.split("const DATA = ", 1)[1])
    assert [embedded[name]["ml"] for name in config.PRODUCTS] == [games, games]
