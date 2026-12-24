import json
import re

import dashboard

CARD_GROUND = "#19202e"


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
