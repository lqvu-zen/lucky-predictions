"""How well could a *perfect* model possibly do? (roadmap #14)

The leaderboard keeps reshuffling and no predictor ever pulls away. Two
questions that answers only in combination:

  1. What is the best score anyone could achieve *even knowing the exact law*?
  2. How much does that score wobble over a finite run of draws?

**(1) is exact, no simulation required.** The optimal ticket under the true
order-statistic law scores, in expectation,

    E[pos-hits] = sum_p  grid[v_p][p]        with v = the optimal assignment

and a *randomly chosen* ticket scores

    E[pos-hits] = sum_p sum_v grid[v][p]^2

(the chance the random ticket and the draw independently put the same number at
the same position). The gap between those two numbers is the entire value of
knowing the law perfectly — and it is small.

**(2) needs simulation.** A perfect model still only *averages* its ceiling;
over 130 draws the observed mean bounces around it a lot. That band is the point
of this module: a perfect model would score anywhere in [lo, hi] over your
sample size, so gaps between predictors inside it are noise, not skill. A
predictor counts as a discovery only if it beats that perfect model after
correcting for how many predictors were compared.

Pure Python.
"""
from __future__ import annotations

import random

from config import Product, get_product
from ml.joint import closed_form_grid
from ml.optimal import expected_pos_hits, optimal_ticket


def exact_optimal(product: Product) -> tuple[list[int], float]:
    """The best ticket under the true law, and its expected pos-hits."""
    grid = closed_form_grid(product)
    ticket = optimal_ticket(grid, product)
    return ticket, expected_pos_hits(grid, ticket, product)


def exact_random(product: Product) -> float:
    """Expected pos-hits of a uniformly random ascending ticket."""
    grid = closed_form_grid(product)
    k, N = product.main_count, product.max_value
    return sum(grid[v][p] ** 2 for p in range(k) for v in range(1, N + 1))


def _draw(rng: random.Random, product: Product) -> list[int]:
    return sorted(rng.sample(range(1, product.max_value + 1), product.main_count))


def simulate_perfect(product_name: str, n_draws: int, n_sims: int = 2000,
                     seed: int = 0) -> list[float]:
    """Sorted mean k/6 scores of a player of the law's best ticket."""
    product = get_product(product_name)
    k = product.main_count
    ticket, _ = exact_optimal(product)
    rng = random.Random(seed)
    means = []
    for _ in range(n_sims):
        total = 0
        for _ in range(n_draws):
            actual = _draw(rng, product)
            total += sum(1 for i in range(k) if actual[i] == ticket[i])
        means.append(total / n_draws / k)      # as a k/6 score
    means.sort()
    return means


def _percentile(means: list[float], q: float) -> float:
    return means[min(len(means) - 1, int(q * len(means)))]


def simulate(product_name: str, n_draws: int = 130, n_sims: int = 2000,
             seed: int = 0) -> dict:
    """Sampling distribution of a perfect model's mean k/6 over n_draws draws."""
    product = get_product(product_name)
    k = product.main_count
    ticket, exact = exact_optimal(product)
    rnd_exact = exact_random(product)
    means = simulate_perfect(product_name, n_draws, n_sims, seed)

    return {
        "product": product.label, "game": product_name,
        "n_draws": n_draws, "n_sims": n_sims,
        "optimal_ticket": ticket,
        "ceiling_pos_hits": exact,
        "ceiling_score": exact / k,
        "random_pos_hits": rnd_exact,
        "random_score": rnd_exact / k,
        "sim_mean": sum(means) / len(means),
        "lo": _percentile(means, 0.025), "hi": _percentile(means, 0.975),
        "p5": _percentile(means, 0.05), "p95": _percentile(means, 0.95),
        "max_seen": means[-1],
    }


def simulate_null(product_name: str, n_draws: int, n_sims: int = 2000,
                  seed: int = 11) -> list[float]:
    """Null distribution of the k/6 score for a *skill-free* player (roadmap #15).

    Each run picks a fresh random ascending ticket and plays it against n_draws
    random draws. The resulting spread is what "no skill whatsoever" looks like
    over that sample size — the reference for a p-value.
    """
    product = get_product(product_name)
    k, N = product.main_count, product.max_value
    rng = random.Random(seed)
    means = []
    for _ in range(n_sims):
        ticket = sorted(rng.sample(range(1, N + 1), k))
        total = 0
        for _ in range(n_draws):
            actual = _draw(rng, product)
            total += sum(1 for i in range(k) if actual[i] == ticket[i])
        means.append(total / n_draws / k)
    means.sort()
    return means


def null_p_value(null_means: list[float], observed: float) -> float:
    """P(a simulated player scores at least this well). Add-one corrected."""
    ge = sum(1 for m in null_means if m >= observed)
    return (ge + 1) / (len(null_means) + 1)


def _exact_score(m: dict, k: int) -> float:
    n = m["scored"]
    total = m.get("pos_hits_total")
    if total is None:
        total = round(m.get("mean_pos_score", 0.0) * k * n)
    return total / n / k


def _sidak(p: float, m: int) -> float:
    return 1.0 - (1.0 - p) ** m if m else 1.0


def with_observed(product_name: str, sim: dict | None = None) -> dict:
    """Attach each real predictor's observed score and whether it's in-band.

    IMPORTANT: each predictor is judged against a band simulated for *its own*
    number of scored draws. A model with 5 results has a hugely wider band than
    one with 130; using a single band would flag short-run luck as a discovery.
    """
    from ml.score import load_scorecard
    sim = sim or simulate(product_name)
    k = get_product(product_name).main_count
    card = load_scorecard()
    rows = []
    bands: dict[int, dict] = {}
    if card:
        g = card.get("games", {}).get(product_name, {})
        for name, m in (g.get("models") or {}).items():
            n = int(m.get("scored", 0) or 0)
            if n <= 0:
                continue
            s = _exact_score(m, k)
            if n not in bands:
                perfect = simulate_perfect(product_name, n, n_sims=sim["n_sims"])
                bands[n] = {"lo": _percentile(perfect, 0.025),
                            "hi": _percentile(perfect, 0.975),
                            "max": perfect[-1], "perfect": perfect,
                            "null": simulate_null(product_name, n,
                                                  n_sims=sim["n_sims"])}
            band = bands[n]
            rows.append({
                "model": name, "score": s, "scored": n,
                "band_lo": band["lo"], "band_hi": band["hi"],
                "in_band": band["lo"] <= s <= band["hi"],
                "above_ceiling": s > sim["ceiling_score"],
                "p_value": null_p_value(band["null"], s),
                "p_law": null_p_value(band["perfect"], s),
            })
    rows.sort(key=lambda r: -r["score"])

    # Multiple comparisons: with this many predictors, the *smallest* p-value is
    # not the chance of a fluke — the chance that at least one of them looks
    # good is much higher. Šidák-adjust the best one.
    m = len(rows)
    min_p = min((r["p_value"] for r in rows), default=1.0)
    min_p_law = min((r["p_law"] for r in rows), default=1.0)
    for r in rows:
        r["beats_law"] = _sidak(r["p_law"], m) < 0.05
    sim["observed"] = rows
    sim["n_models"] = m
    sim["min_p"] = min_p
    sim["sidak_p"] = _sidak(min_p, m)
    sim["min_p_law"] = min_p_law
    sim["sidak_p_law"] = _sidak(min_p_law, m)
    sim["any_significant"] = sim["sidak_p"] < 0.05
    sim["any_beats_law"] = sim["sidak_p_law"] < 0.05
    sim["bands"] = {str(n): {kk: vv for kk, vv in b.items()
                             if kk not in ("null", "perfect")}
                    for n, b in bands.items()}
    sim["verdict"] = verdict(sim)
    sim["band_note"] = band_note(sim)
    return sim


def verdict(r: dict) -> str:
    """What the two corrected comparisons allow us to say, in plain text."""
    if not r["observed"]:
        return "No predictor has a scored draw yet."
    if r["any_beats_law"]:
        names = ", ".join(o["model"] for o in r["observed"] if o["beats_law"])
        return (f"{names} scored above what the position law allows, even after "
                "correction. On fair draws that means a fluke or a mistake, such as "
                "a ticket logged after its draw. Check those tickets first.")
    if r["any_significant"]:
        return ("At least one predictor beats a random ticket. Knowing the fixed "
                "position law is enough for that, and the law is the same every "
                "draw. None is shown to beat what the law allows, so this is not an "
                "edge.")
    return ("No predictor is shown to beat a random ticket, and none is shown to beat "
            "what the position law allows. Test enough candidates and one always "
            "looks gifted.")


def band_note(r: dict) -> str:
    """How many predictors fall outside their own band, in plain text."""
    rows = r["observed"]
    if not rows:
        return ""
    above = sum(1 for o in rows if o["score"] > o["band_hi"])
    below = sum(1 for o in rows if o["score"] < o["band_lo"])
    if not above and not below:
        return f"All {len(rows)} predictors are inside their bands."
    counts = " and ".join(f"{count} {side}" for count, side in
                          ((above, "above"), (below, "below")) if count)
    note = f"{counts} their band, of {len(rows)} predictors."
    if below:
        note += " Below means it scored less than a perfect model would."
    if above:
        note += (" One above is not a discovery by itself: the corrected p against "
                 "the law decides.")
    return note


def _row_flag(o: dict) -> str:
    if o["beats_law"]:
        return "ABOVE the law — investigate"
    if o["in_band"]:
        return "in band"
    return "above band" if o["score"] > o["band_hi"] else "below band"


def format_report(r: dict) -> str:
    k_lo, k_hi = r["lo"], r["hi"]
    out = [
        f"{r['product']} — how good could a perfect model be?",
        "",
        f"  optimal ticket under the true law : {r['optimal_ticket']}",
        f"  its expected correct positions    : {r['ceiling_pos_hits']:.5f} of "
        f"6  → score {r['ceiling_score']:.4f}",
        f"  a randomly chosen ticket          : {r['random_pos_hits']:.5f} of "
        f"6  → score {r['random_score']:.4f}",
        f"  value of knowing the law exactly  : "
        f"{r['ceiling_score'] - r['random_score']:+.4f} score",
        "",
        f"  Over {r['n_draws']} draws ({r['n_sims']} simulated runs), even that "
        f"perfect model lands anywhere in",
        f"  [{k_lo:.4f}, {k_hi:.4f}]  (95%), best run seen {r['max_seen']:.4f}.",
    ]
    if r.get("observed"):
        out += ["", "  observed predictors (each vs a band for its OWN sample size):"]
        for o in r["observed"]:
            star = " *" if o["above_ceiling"] else ""
            out.append(
                f"    {o['model']:<18}{o['score']:.4f}  ({o['scored']:>3} scored)  "
                f"band [{o['band_lo']:.4f}, {o['band_hi']:.4f}]  "
                f"p random={o['p_value']:.3f}  p law={o['p_law']:.3f}  "
                f"{_row_flag(o)}{star}")
        out += [
            "",
            "  * = above the ceiling's *mean*; over a handful of draws that is ordinary luck,",
            "    which is exactly why each model is judged against its own sample size.",
            "",
            "  p random = chance a random ticket scores at least that well;",
            "  p law    = chance a player of the law's best ticket does.",
            f"  vs a random ticket: best p {r['min_p']:.4f}, corrected "
            f"(Šidák, {r['n_models']} predictors) {r['sidak_p']:.4f}",
            f"  vs what the law allows: best p {r['min_p_law']:.4f}, corrected "
            f"(Šidák, {r['n_models']} predictors) {r['sidak_p_law']:.4f}",
        ]
    out += ["", "  " + r["verdict"]]
    if r["band_note"]:
        out.append("  " + r["band_note"])
    out += ["", "  Read it this way: perfect knowledge is worth almost nothing here."]
    return "\n".join(out)


if __name__ == "__main__":
    import sys
    name = sys.argv[1] if len(sys.argv) > 1 else "power_655"
    print(format_report(with_observed(name)))
