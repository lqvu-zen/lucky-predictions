import json

import pytest
import requests

import config
import crawler
from crawler import _parse_html

HEADER = """<thead><tr><th scope="col">Kỳ QSMT</th><th scope="col">Ngày QSMT</th>
<th scope="col">Kết quả</th><th scope="col"><span class="sr-only">Chi tiết</span></th></tr></thead>"""

ROW_655_01441 = """<tr>
<th scope="row"><span class="mg-kq__id"><span class="mg-kq__lbl">Kỳ QSMT: </span>#01441</span></th>
<td>Thứ 5<span class="mg-kq__cm">, </span><br class="mg-kq__br"><span class="mg-kq__n">Ngày</span> 24.12.2026</td>
<td><span class="mg-balls mg-balls--lg" aria-label="Kết quả: 04 07 14 19 21 45, số đặc biệt 18"><span class="mg-ball">04</span><span class="mg-ball">07</span><span class="mg-ball">14</span><span class="mg-ball">19</span><span class="mg-ball">21</span><span class="mg-ball">45</span><i class="mg-balls__sep" aria-hidden="true"></i><span class="mg-ball mg-ball--sp">18</span></span></td>
<td><button class="mg-kq__more" type="button" data-jg-draw="01441"></button></td>
</tr>"""

ROW_655_01426 = """<tr>
<th scope="row"><span class="mg-kq__id"><span class="mg-kq__lbl">Kỳ QSMT: </span>#01426</span><img class="mg-kq__jp" alt="Jackpot" /></th>
<td>Thứ 5<span class="mg-kq__cm">, </span><br class="mg-kq__br"><span class="mg-kq__n">Ngày</span> 19.11.2026</td>
<td><span class="mg-balls mg-balls--lg" aria-label="Kết quả: 03 13 21 23 38 43, số đặc biệt 16"><span class="mg-ball">03</span><span class="mg-ball">13</span><span class="mg-ball">21</span><span class="mg-ball">23</span><span class="mg-ball">38</span><span class="mg-ball">43</span><i class="mg-balls__sep" aria-hidden="true"></i><span class="mg-ball mg-ball--sp">16</span></span></td>
<td><button class="mg-kq__more" type="button" data-jg-draw="01426"></button></td>
</tr>"""

ROW_645_01605 = """<tr>
<th scope="row"><span class="mg-kq__id"><span class="mg-kq__lbl">Kỳ QSMT: </span>#01605</span></th>
<td>Thứ 4,&nbsp; <span class="mg-kq__n">Ngày</span> 23.12.2026</td>
<td><span class="mg-balls mg-balls--lg" aria-label="Kết quả: 01 22 23 36 39 41"><span class="mg-ball">01</span><span class="mg-ball">22</span><span class="mg-ball">23</span><span class="mg-ball">36</span><span class="mg-ball">39</span><span class="mg-ball">41</span></span></td>
<td><button class="mg-kq__more" type="button" data-jg-draw="01605"></button></td>
</tr>"""

URL_655 = "https://vietlott.vn/vi/san-pham/power-6-55/ket-qua.html"
URL_645 = "https://vietlott.vn/vi/san-pham/mega-6-45/ket-qua.html"


def _page(*rows):
    return f"<p>#01442</p><table>{HEADER}<tbody>{''.join(rows)}</tbody></table>"


@pytest.fixture
def site(monkeypatch):
    pages = {
        URL_655: _page(ROW_655_01441),
        URL_655 + "?page=2": _page(ROW_655_01426),
        URL_645: _page(ROW_645_01605),
    }

    def send(self, request, **kwargs):
        response = requests.Response()
        response.url = request.url
        response.request = request
        found = request.method == "GET" and request.url in pages
        response.status_code = 200 if found else 404
        response._content = pages[request.url].encode("utf-8") if found else b""
        response.encoding = "utf-8"
        return response

    monkeypatch.setattr(requests.Session, "send", send)
    return pages


def _facts(rows):
    return [(r["id"], r["date"], r["result"]) for r in rows]


def test_parses_rows_and_converts_dates():
    assert _facts(_parse_html(_page(ROW_655_01441, ROW_655_01426))) == [
        ("01441", "2026-12-24", [4, 7, 14, 19, 21, 45, 18]),
        ("01426", "2026-11-19", [3, 13, 21, 23, 38, 43, 16]),
    ]


def test_a_645_row_has_six_numbers_and_no_bonus():
    assert _facts(_parse_html(_page(ROW_645_01605))) == [
        ("01605", "2026-12-23", [1, 22, 23, 36, 39, 41]),
    ]


def test_empty_html_is_safe():
    assert _parse_html("") == []
    assert _parse_html("<table></table>") == []


def test_the_first_two_pages_are_the_newest_draws(site):
    rows = crawler.fetch_pages(config.get_product("power_655"), 0, 1)
    assert [r["id"] for r in rows] == ["01441", "01426"]


@pytest.mark.parametrize("name, file, latest", [
    ("power_655", "power655.jsonl", "01441"),
    ("power_645", "power645.jsonl", "01605"),
])
def test_each_game_is_read_from_its_own_results_page(site, tmp_path, monkeypatch, name, file, latest):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    crawler.crawl(name, 0, 0)
    stored = [json.loads(line) for line in (tmp_path / file).read_text(encoding="utf-8").splitlines()]
    assert [r["id"] for r in stored] == [latest]


def test_a_crawl_keeps_stored_draws_and_adds_only_unseen_ones_in_order(site, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    stored = [
        {"date": "2026-11-17", "id": "01425", "result": [1, 2, 3, 4, 5, 6, 7], "process_time": "kept"},
        {"date": "2026-12-24", "id": "01441", "result": [4, 7, 14, 19, 21, 45, 18], "process_time": "kept"},
    ]
    path = tmp_path / "power655.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in stored), encoding="utf-8")

    summary = crawler.crawl("power_655", 0, 1)

    after = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
    assert [r["id"] for r in after] == ["01425", "01426", "01441"]
    assert [after[0], after[2]] == stored
    assert summary["new"] == 1


def test_an_empty_first_page_is_an_error_and_leaves_the_stored_file_alone(site, tmp_path, monkeypatch):
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    site[URL_655] = _page()
    path = tmp_path / "power655.jsonl"
    before = b'{"id": "01425", "date": "2026-11-17", "result": [1, 2, 3, 4, 5, 6, 7]}\n'
    path.write_bytes(before)

    with pytest.raises(RuntimeError, match="no draws found"):
        crawler.crawl("power_655", 0, 1)

    assert path.read_bytes() == before


def test_an_empty_later_page_keeps_the_draws_already_read(site):
    site[URL_655 + "?page=2"] = _page()
    rows = crawler.fetch_pages(config.get_product("power_655"), 0, 1)
    assert [r["id"] for r in rows] == ["01441"]
