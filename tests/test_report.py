import datetime as dt
import importlib.util
import json
import pathlib
import re
import subprocess
import sys

import config
import dashboard
import pytest
from ml import chain, gap, ledger, perpos, positional, score

ROOT = pathlib.Path(__file__).resolve().parent.parent
NEXT_DRAW = {"power_655": "2026-12-24", "power_645": "2026-12-25"}
EARLIER_DRAW = "2026-12-20"
STRATEGIES = ("random", "hot", "cold", "overdue", "balanced")
LOGGED = {
    "power_655": {
        "fun-random": [1, 2, 3, 4, 5, 6],
        "fun-hot": [2, 3, 4, 5, 6, 7],
        "fun-cold": [3, 4, 5, 6, 7, 8],
        "fun-overdue": [4, 5, 6, 7, 8, 9],
        "fun-balanced": [5, 6, 7, 8, 9, 10],
        "joint-grid": [11, 12, 13, 14, 15, 16],
    },
    "power_645": {
        "fun-random": [21, 22, 23, 24, 25, 26],
        "fun-hot": [22, 23, 24, 25, 26, 27],
        "fun-cold": [23, 24, 25, 26, 27, 28],
        "fun-overdue": [24, 25, 26, 27, 28, 29],
        "fun-balanced": [25, 26, 27, 28, 29, 30],
        "joint-grid": [31, 32, 33, 34, 35, 36],
    },
}
SHOWN = {
    "power_655": {
        "random": "01 - 02 - 03 - 04 - 05 - 06",
        "hot": "02 - 03 - 04 - 05 - 06 - 07",
        "cold": "03 - 04 - 05 - 06 - 07 - 08",
        "overdue": "04 - 05 - 06 - 07 - 08 - 09",
        "balanced": "05 - 06 - 07 - 08 - 09 - 10",
        "pick": "11 - 12 - 13 - 14 - 15 - 16",
    },
    "power_645": {
        "random": "21 - 22 - 23 - 24 - 25 - 26",
        "hot": "22 - 23 - 24 - 25 - 26 - 27",
        "cold": "23 - 24 - 25 - 26 - 27 - 28",
        "overdue": "24 - 25 - 26 - 27 - 28 - 29",
        "balanced": "25 - 26 - 27 - 28 - 29 - 30",
        "pick": "31 - 32 - 33 - 34 - 35 - 36",
    },
}
COMPUTED_PICK = {
    "power_655": "01 - 16 - 24 - 32 - 40 - 55",
    "power_645": "01 - 09 - 17 - 27 - 33 - 41",
}


def _load_run():
    spec = importlib.util.spec_from_file_location("run", ROOT / "run.py")
    run = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(run)
    return run


def _log(game, target_date, models=None):
    for model, ticket in LOGGED[game].items():
        if models is None or model in models:
            ledger.append({"game": game, "target_date": target_date, "model": model,
                           "version": "2026-12-23T20:00:00", "ticket": ticket})


def _section(report, game):
    label = config.PRODUCTS[game].label
    return report.split(f"## {label}\n", 1)[1].split("\n## ", 1)[0]


def _pick(section):
    return re.search(r"\*\*Model pick \([\d-]+\):\*\* `([^`]+)`", section).group(1)


def _rows(section):
    return dict(re.findall(r"^\| (\w+) \| `([^`]+)` \|$", section, re.MULTILINE))


def _assert_shows_logged(report, game):
    section = _section(report, game)
    expected = dict(SHOWN[game])
    assert _pick(section) == expected.pop("pick")
    assert _rows(section) == expected


def _daily(run):
    run.cmd_daily(type("Args", (), {"no_crawl": True, "pages": 1}))


def _reports(run):
    latest = (run.REPORTS_DIR / "latest.md").read_text(encoding="utf-8")
    [dated] = run.REPORTS_DIR.glob("report_*.md")
    return latest, dated.read_text(encoding="utf-8")


@pytest.fixture
def run(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config.Product, "next_draw_date",
                        lambda self, ref=None: dt.date.fromisoformat(NEXT_DRAW[self.name]))
    monkeypatch.setattr(ledger, "PRED_DIR", tmp_path)
    monkeypatch.setattr(ledger, "LEDGER_PATH", tmp_path / "ledger.jsonl")
    for product in config.PRODUCTS.values():
        rows = []
        for i in range(60):
            day = dt.date(2026, 12, 22) - dt.timedelta(days=2 * (59 - i))
            numbers = sorted((i * 7 + 8 * j) % product.max_value + 1 for j in range(6))
            rows.append(json.dumps({"date": day.isoformat(), "id": f"{i:05d}", "result": numbers}))
        product.raw_path.write_text("\n".join(rows), encoding="utf-8")
    module = _load_run()
    monkeypatch.setattr(module, "REPORTS_DIR", tmp_path / "reports")
    return module


@pytest.fixture
def built(monkeypatch):
    calls = []
    monkeypatch.setattr(dashboard, "build", lambda: calls.append(True))
    return calls


@pytest.mark.parametrize("game", ["power_655", "power_645"])
def test_the_report_shows_the_tickets_logged_for_the_next_draw(game, run):
    for name in NEXT_DRAW:
        _log(name, NEXT_DRAW[name])
    before = ledger.LEDGER_PATH.read_bytes()

    section = run._report_section(game)

    expected = dict(SHOWN[game])
    assert _pick(section) == expected.pop("pick")
    assert _rows(section) == expected
    assert ledger.LEDGER_PATH.read_bytes() == before


@pytest.mark.parametrize("game", ["power_655", "power_645"])
def test_a_draw_with_nothing_logged_still_gets_its_lines(game, run):
    _log(game, EARLIER_DRAW)

    section = run._report_section(game)

    assert _pick(section) == COMPUTED_PICK[game]
    rows = _rows(section)
    assert set(rows) == set(STRATEGIES)
    for strategy, line in rows.items():
        assert len(set(line.split(" - "))) == 6
        assert line != SHOWN[game][strategy]


def test_the_daily_report_shows_tickets_logged_by_the_same_run(run, built, monkeypatch):
    _log("power_655", EARLIER_DRAW, models={"fun-random"})
    older = ledger.LEDGER_PATH.read_bytes()

    def loop(verbose):
        for name in NEXT_DRAW:
            _log(name, NEXT_DRAW[name])

    monkeypatch.setattr(run, "_run_ml_loop", loop)

    _daily(run)

    for report in _reports(run):
        for name in NEXT_DRAW:
            _assert_shows_logged(report, name)
    assert ledger.LEDGER_PATH.read_bytes().startswith(older)


@pytest.mark.parametrize("failure", ["loop", "ledger"])
def test_the_daily_report_is_written_when_the_model_loop_or_the_ledger_fails(
        failure, run, built, monkeypatch):
    def loop(verbose):
        if failure == "loop":
            raise RuntimeError("loop broke")

    if failure == "ledger":
        ledger.LEDGER_PATH.write_text("not json\n", encoding="utf-8")
    monkeypatch.setattr(run, "_run_ml_loop", loop)

    _daily(run)

    latest, _ = _reports(run)
    for name in NEXT_DRAW:
        section = _section(latest, name)
        assert _pick(section) == COMPUTED_PICK[name]
        assert set(_rows(section)) == set(STRATEGIES)
    assert built == [True]


def _ledger_warnings(err, line_number):
    return [line for line in err.splitlines()
            if "ledger" in line and f"line {line_number}" in line]


@pytest.mark.parametrize("bad", ["[1,  2]", "5", "null", '"text"'])
def test_a_ledger_line_that_is_not_an_object_does_not_stop_the_daily_run(
        bad, run, built, monkeypatch, capsys):
    ledger.LEDGER_PATH.write_text(bad + "\n", encoding="utf-8")
    for name in NEXT_DRAW:
        _log(name, NEXT_DRAW[name])
    before = ledger.LEDGER_PATH.read_bytes()
    monkeypatch.setattr(run, "_run_ml_loop", lambda verbose: None)

    _daily(run)

    for report in _reports(run):
        for name in NEXT_DRAW:
            _assert_shows_logged(report, name)
    assert built == [True]
    assert len(_ledger_warnings(capsys.readouterr().err, 1)) == 1
    assert ledger.LEDGER_PATH.read_bytes() == before


def test_a_daily_run_that_scores_keeps_a_ledger_line_that_is_not_an_object(
        run, built, monkeypatch, tmp_path):
    monkeypatch.setattr(score, "PRED_DIR", tmp_path)
    monkeypatch.setattr(score, "SCORED_PATH", tmp_path / "scored.jsonl")
    monkeypatch.setattr(score, "SCORECARD_PATH", tmp_path / "scorecard.json")
    for module in (positional, gap, chain, perpos):
        monkeypatch.setattr(module, "predict_next", lambda name, kind=None: {
            "target_date": NEXT_DRAW[name], "ticket": [1, 9, 18, 27, 36, 45]})
    _log("power_655", "2026-12-22", models={"fun-random"})
    with ledger.LEDGER_PATH.open("a", encoding="utf-8") as f:
        f.write("[1,  2]\n")
    _log("power_645", "2026-12-22", models={"fun-random"})

    _daily(run)

    lines = ledger.LEDGER_PATH.read_text(encoding="utf-8").splitlines()
    assert lines[1] == "[1,  2]"
    assert [json.loads(lines[i])["scored"] for i in (0, 2)] == [True, True]
    assert lines.count("[1,  2]") == 1
    assert len(lines) > 3
    scored = (tmp_path / "scored.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(line)["game"] for line in scored] == ["power_655", "power_645"]
    card = json.loads((tmp_path / "scorecard.json").read_text(encoding="utf-8"))
    assert {name: game["next_prediction"]["target_date"]
            for name, game in card["games"].items()} == NEXT_DRAW
    assert built == [True]


def test_the_daily_report_builds_without_the_ml_extra(run, tmp_path):
    for name in NEXT_DRAW:
        _log(name, NEXT_DRAW[name], models={f"fun-{s}" for s in STRATEGIES})
    code = ("import sys\n"
            "sys.modules['numpy'] = None\n"
            "sys.modules['sklearn'] = None\n"
            "sys.path.insert(0, sys.argv[1] + '/src')\n"
            "import datetime as dt, importlib.util, json\n"
            "from pathlib import Path\n"
            "import config\n"
            "tmp = Path(sys.argv[2])\n"
            "config.DATA_DIR = config.PRED_DIR = tmp\n"
            "config.REPORTS_DIR = tmp / 'reports'\n"
            "days = json.loads(sys.argv[3])\n"
            "config.Product.next_draw_date = "
            "lambda self, ref=None: dt.date.fromisoformat(days[self.name])\n"
            "spec = importlib.util.spec_from_file_location('run', sys.argv[1] + '/run.py')\n"
            "run = importlib.util.module_from_spec(spec)\n"
            "spec.loader.exec_module(run)\n"
            "run.dashboard.build = lambda: None\n"
            "run.cmd_daily(type('Args', (), {'no_crawl': True, 'pages': 1}))\n")

    done = subprocess.run(
        [sys.executable, "-c", code, str(ROOT), str(tmp_path), json.dumps(NEXT_DRAW)],
        capture_output=True, encoding="utf-8")

    assert done.returncode == 0, done.stderr
    assert "[ml] extras not installed" in done.stdout
    latest, _ = _reports(run)
    for name in NEXT_DRAW:
        section = _section(latest, name)
        expected = dict(SHOWN[name])
        expected.pop("pick")
        assert _rows(section) == expected
        assert _pick(section) == COMPUTED_PICK[name]
