"""Prediction ledger: record every prediction BEFORE its draw happens.

Predictions are appended to predictions/ledger.jsonl. Locking a prediction
in before the result exists is what makes later scoring honest (no
hindsight). A separate scoring step (Phase 4) will match ledger entries to
actual draws and compute rolling metrics.

Ledger entry:
    {
      "game": "power_655",
      "target_date": "2026-07-21",   # the draw this predicts
      "model": "logreg",
      "version": "2026-07-20T21:30:00",
      "algorithm": 1,                 # which of the model's methods made it
      "top6": [3, 12, 22, 34, 41, 55],
      "probs": {"1": 0.108, ...},     # per-number P(appear)
      "created_at": "2026-07-20T21:30:05",
      "scored": false
    }
"""
from __future__ import annotations

import json
from datetime import datetime

from config import PRED_DIR

LEDGER_PATH = PRED_DIR / "ledger.jsonl"

_MODE_DECODING = "2026-09-29T21:52:14"
_OVERDUE_FROM_LAST_DRAW = "2026-12-24T14:24:03"
_GAP_RIDGE_RETIRED = "2026-12-25T10:06:57"

METHOD_CHANGES: dict[str, tuple[str, ...]] = {
    "positional-ridge": (_MODE_DECODING,),
    "positional-gb": (_MODE_DECODING,),
    "gap-ridge": (_MODE_DECODING,),
    "chain-ridge": (_MODE_DECODING,),
    "perpos-clf": (_MODE_DECODING,),
    "joint-grid": (_MODE_DECODING,),
    "consensus": (_MODE_DECODING, _GAP_RIDGE_RETIRED),
    "fun-overdue": (_OVERDUE_FROM_LAST_DRAW,),
}

AFTER_DRAW_VERSIONS = frozenset({"bf", "backfill"})


def current_algorithm(model: str | None) -> int:
    return 1 + len(METHOD_CHANGES.get(model, ()))


def algorithm_of(entry: dict) -> int | None:
    version = entry.get("version") or ""
    if version in AFTER_DRAW_VERSIONS:
        return None
    if "algorithm" in entry:
        return entry["algorithm"]
    changes = METHOD_CHANGES.get(entry.get("model"), ())
    return 1 + sum(changed <= version for changed in changes)


def append(entry: dict) -> None:
    PRED_DIR.mkdir(parents=True, exist_ok=True)
    entry.setdefault("created_at", datetime.now().isoformat())
    entry.setdefault("scored", False)
    entry.setdefault("algorithm", current_algorithm(entry.get("model")))
    with LEDGER_PATH.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def read_lines() -> list[tuple[int, str, object]]:
    if not LEDGER_PATH.exists():
        return []
    with LEDGER_PATH.open("r", encoding="utf-8") as f:
        return [(number, line.rstrip("\n"), json.loads(line))
                for number, line in enumerate(f, start=1) if line.strip()]


def load() -> list[dict]:
    return [value for _, _, value in read_lines() if isinstance(value, dict)]


def bad_line_numbers() -> list[int]:
    return [number for number, _, value in read_lines()
            if not isinstance(value, dict)]


def find(game: str, target_date: str) -> list[dict]:
    return [e for e in load()
            if e.get("game") == game and e.get("target_date") == target_date]


def pending_keys() -> set:
    """(game, model, target_date) tuples already predicted but not yet scored."""
    return {(e["game"], e.get("model"), e["target_date"])
            for e in load() if not e.get("scored")}
