"""Crawl Power 6/55 and 6/45 results from the lottery's results pages.

Each game has a public results page on vietlott.vn holding a table of
draws, newest first; older draws are on ?page=2 and up. We GET those
pages, parse the table, and append any new draws to a JSONL file,
deduping by draw id.

Each stored record:
    {"date": "YYYY-MM-DD", "id": "01373",
     "result": [n1..n6, bonus], "process_time": ISO8601}

NOTE: This must run on a machine that can reach vietlott.vn directly
(e.g. your Windows PC). It is for educational/personal use only.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Iterable

import re
import sys

import requests
from bs4 import BeautifulSoup

from config import Product, get_product

TIMEOUT = 25


def _parse_html(html: str) -> list[dict]:
    """Parse the results table of a results page into draw records."""
    soup = BeautifulSoup(html or "", "lxml")
    rows: list[dict] = []
    for tr in soup.select("table tr"):
        th = tr.select_one("th[scope=row]")
        td = tr.find("td")
        if th is None or td is None:
            continue
        draw_id = re.search(r"#(\d+)", th.text)
        day = re.search(r"\d{2}\.\d{2}\.\d{4}", td.text)
        numbers = [int(ball.text) for ball in tr.select("span.mg-ball")]
        if not (draw_id and day and numbers):
            continue
        rows.append({
            "date": datetime.strptime(day.group(), "%d.%m.%Y").strftime("%Y-%m-%d"),
            "id": draw_id.group(1),
            "result": numbers,
            "process_time": datetime.now().isoformat(),
        })
    return rows


def fetch_pages(product: Product, index_from: int = 0, index_to: int = 1) -> list[dict]:
    """Fetch draws from page index_from up to and including index_to.

    Page 0 is the most recent draws. Each page holds several draws.
    Returns a flat list of draw records (may contain duplicates across pages).
    Raises RuntimeError when page 0 holds no draws: the site must have changed.
    """
    session = requests.Session()
    all_rows: list[dict] = []
    for page in range(index_from, index_to + 1):
        params = {"page": page + 1} if page else None
        resp = session.get(product.url, params=params, timeout=TIMEOUT)
        resp.raise_for_status()
        rows = _parse_html(resp.text)
        if not rows and page == 0:
            raise RuntimeError(f"no draws found on {resp.url}")
        if not rows:
            print(f"[crawl] {product.name} page {page}: 0 rows parsed",
                  file=sys.stderr)
        all_rows.extend(rows)
    return all_rows


def _load_existing(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def _save(path: Path, records: Iterable[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")


def crawl(product_name: str, index_from: int = 0, index_to: int = 1) -> dict:
    """Crawl a product, merge with stored data, persist. Returns a summary dict."""
    product = get_product(product_name)
    fetched = fetch_pages(product, index_from, index_to)

    existing = _load_existing(product.raw_path)
    existing_ids = {r["id"] for r in existing}

    new_rows = []
    seen = set(existing_ids)
    for r in fetched:
        if r["id"] not in seen:
            new_rows.append(r)
            seen.add(r["id"])

    merged = existing + new_rows
    merged.sort(key=lambda r: (r["date"], r["id"]))
    _save(product.raw_path, merged)

    return {
        "product": product.label,
        "fetched": len(fetched),
        "new": len(new_rows),
        "total": len(merged),
        "latest": merged[-1] if merged else None,
        "new_draws": new_rows,
    }


if __name__ == "__main__":
    import sys

    name = sys.argv[1] if len(sys.argv) > 1 else "power_655"
    to = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    summary = crawl(name, 0, to)
    print(json.dumps({k: v for k, v in summary.items() if k != "new_draws"},
                     ensure_ascii=False, indent=2, default=str))
