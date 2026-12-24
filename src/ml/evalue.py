"""Bet on each predictor against chance, checked after every draw."""
from __future__ import annotations

from config import Product, get_product
from ml import ceiling, ledger, score

SHARES = (0.1, 0.2, 0.4)
SINGLE_BAR = 20


def fair_values(product: Product) -> dict[str, float]:
    return {"random": ceiling.exact_random(product),
            "ceiling": ceiling.exact_optimal(product)[1]}


def wealth_path(pos_hits, fair: float, shares) -> list[float]:
    pots = [1.0] * len(shares)
    path = []
    for hits in pos_hits:
        pots = [pot * (1 + share * (hits / fair - 1)) for pot, share in zip(pots, shares)]
        path.append(sum(pots) / len(pots))
    return path


def summary(product_name: str) -> dict:
    product = get_product(product_name)
    current, older = score.split_by_algorithm(
        [s for s in score._load_scored() if s["game"] == product_name])
    fair = fair_values(product)
    bets = len({(s["model"], ledger.algorithm_of(s)) for s in current + older})
    bar = SINGLE_BAR * bets
    rows = []
    for model in sorted({s["model"] for s in current}):
        drawn = sorted((s for s in current if s["model"] == model),
                       key=lambda s: s["target_date"])
        row = {"model": model, "scored": len(drawn)}
        for line in ("random", "ceiling"):
            path = wealth_path([s["pos_hits"] for s in drawn], fair[line], SHARES)
            peak = max(1.0, *path)
            row[f"{line}_now"] = path[-1]
            row[f"{line}_peak"] = peak
            row[f"beats_{line}"] = peak >= bar
        if row["beats_ceiling"]:
            row["result"] = "above the ceiling: check"
        elif row["beats_random"]:
            row["result"] = "above random only"
        else:
            row["result"] = "not shown"
        rows.append(row)
    r = {"product": product.label, "game": product_name, "single_bar": SINGLE_BAR,
         "bets": bets, "bar": bar, "rows": rows,
         "any_beats_random": any(row["beats_random"] for row in rows),
         "any_beats_ceiling": any(row["beats_ceiling"] for row in rows)}
    r["lone_note"] = lone_note(r)
    r["verdict"] = verdict(r)
    return r


def verdict(r: dict) -> str:
    if not r["rows"]:
        return "No predictor has a scored draw yet."
    if r["any_beats_ceiling"]:
        names = ", ".join(row["model"] for row in r["rows"] if row["beats_ceiling"])
        return (f"{names} grew past the bar against the ceiling. On fair draws that means "
                "a fluke or a mistake, such as a ticket logged after its draw. Check those "
                "tickets first.")
    if r["any_beats_random"]:
        names = ", ".join(row["model"] for row in r["rows"] if row["beats_random"])
        return (f"{names} grew past the bar against a random ticket. Knowing the fixed "
                "position law is enough for that. None is shown to beat the ceiling, so it "
                "is not an edge.")
    return "No predictor is shown to beat a random ticket or the ceiling."


def lone_note(r: dict) -> str:
    lines = (("random", "against a random ticket",
              "Knowing the fixed position law can be enough to grow there, and predictors "
              "that share tickets rise together."),
             ("ceiling", "against the ceiling",
              f"With {r['bets']} bets open, that is expected now and then."))
    notes = []
    for line, where, why in lines:
        lone = sum(1 for row in r["rows"]
                   if row[f"{line}_peak"] >= r["single_bar"] and not row[f"beats_{line}"])
        if lone:
            noun = "predictor" if lone == 1 else "predictors"
            notes.append(f"{lone} {noun} reached {r['single_bar']} {where} but not the bar "
                         f"of {r['bar']}. {why}")
    return " ".join(notes)


def _wealth(value: float) -> str:
    if value > 9999:
        return "over 9,999"
    if value < 0.01:
        return "<0.01"
    return f"{value:.2f}"


def format_report(r: dict) -> str:
    out = [
        f"{r['product']}: if you bet on each predictor, would you get rich?",
        "",
        f"  bar for one predictor : {r['single_bar']}",
        f"  bets opened           : {r['bets']}",
        f"  bar for all of them   : {r['bar']}",
    ]
    if r["rows"]:
        out += ["", f"  {'':<24}{'vs a random ticket':>24}{'vs the ceiling':>24}",
                f"  {'predictor':<18}{'draws':>6}{'now':>12}{'highest':>12}"
                f"{'now':>12}{'highest':>12}  result"]
        for row in r["rows"]:
            out.append(
                f"  {row['model']:<18}{row['scored']:>6}"
                f"{_wealth(row['random_now']):>12}{_wealth(row['random_peak']):>12}"
                f"{_wealth(row['ceiling_now']):>12}{_wealth(row['ceiling_peak']):>12}"
                f"  {row['result']}")
    out += ["", "  " + r["verdict"]]
    if r["lone_note"]:
        out.append("  " + r["lone_note"])
    out += [
        "",
        "  Each predictor starts with 1 unit and bets on itself before every draw. This is",
        "  a statistical test, not money and not a way to play. Without skill the chance of",
        f"  ever reaching {r['single_bar']} is at most 5%, however often you look. The bar "
        "is multiplied by the",
        "  number of bets opened, so the 5% holds for all of them together, per game and",
        "  per line. The random line can be beaten by knowing the fixed position law; only",
        "  growth against the ceiling would be a real discovery.",
    ]
    return "\n".join(out)
