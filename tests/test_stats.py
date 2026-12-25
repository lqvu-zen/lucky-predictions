import datetime as dt
import importlib.util
import json
import pathlib

import analyze
import config
import dashboard
import pytest
from bankroll import simulate
from ml import ledger
from randomness import _chi2_sf, summary

RUN_PY = pathlib.Path(__file__).resolve().parent.parent / "run.py"
OVERDUE_ON_24_DECEMBER = [(6, 4), (5, 4), (4, 4), (3, 4), (2, 4), (1, 4),
                          (12, 2), (11, 2), (10, 2), (9, 2)]


@pytest.fixture
def one_in_the_morning_in_vietnam_on_a_utc_machine(tmp_path, monkeypatch):
    class Clock(dt.datetime):
        @classmethod
        def now(cls, tz=None):
            instant = dt.datetime(2026, 12, 23, 18, 0, tzinfo=dt.timezone.utc)
            return instant.astimezone(tz) if tz else instant.replace(tzinfo=None)

    monkeypatch.setattr(analyze, "datetime", Clock)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(ledger, "LEDGER_PATH", tmp_path / "ledger.jsonl")
    draws = [{"date": "2026-12-20", "id": "00001", "result": [1, 2, 3, 4, 5, 6]},
             {"date": "2026-12-22", "id": "00002", "result": [7, 8, 9, 10, 11, 12]}]
    for product in config.PRODUCTS.values():
        product.raw_path.write_text("\n".join(map(json.dumps, draws)), encoding="utf-8")


def test_chi2_sf_in_range_and_monotone():
    assert 0.0 <= _chi2_sf(50, 54) <= 1.0
    # larger statistic -> smaller survival probability
    assert _chi2_sf(80, 54) < _chi2_sf(40, 54)


def test_uniformity_pvalue_valid():
    s = summary("power_655")
    assert 0.0 <= s["uniformity"]["p"] <= 1.0


def test_bankroll_loses_money():
    # small window keeps it fast; every strategy should end negative
    b = simulate("power_655", warmup=1150)
    assert b["draws"] > 0
    assert all(v["net"] < 0 for v in b["totals"].values())


@pytest.mark.parametrize("game", ["power_655", "power_645"])
def test_dashboard_overdue_counts_from_the_vietnam_date(
        game, one_in_the_morning_in_vietnam_on_a_utc_machine):
    assert dashboard._product_payload(game, None)["overdue"] == OVERDUE_ON_24_DECEMBER


def test_analyze_and_daily_report_overdue_count_from_the_vietnam_date(
        one_in_the_morning_in_vietnam_on_a_utc_machine, capsys):
    spec = importlib.util.spec_from_file_location("run", RUN_PY)
    run = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(run)

    run.cmd_analyze(type("Args", (), {"product": "power_655"}))

    assert "6(4d), 5(4d)" in capsys.readouterr().out
    assert "6 (4d), 5 (4d)" in run._report_section("power_655")
