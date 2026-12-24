from __future__ import annotations

from itertools import combinations
from math import comb

from config import Product, get_product
import ticket_ev

MAX_LINES = 28
DEFAULT_LINES = 7


def _min_matches(product: Product) -> int:
    return min(matches for matches, _ in product.prize_tiers)


def _wheel_pool(product: Product, lines: int) -> int:
    pool = product.main_count
    while comb(pool, product.main_count) < lines:
        pool += 1
    return pool


def wheel_lines(product: Product, lines: int) -> list[list[int]]:
    pool = _wheel_pool(product, lines)
    ordered = sorted(combinations(range(1, pool + 1), product.main_count),
                     key=lambda ticket: ticket[::-1])
    return [list(ticket) for ticket in ordered[:lines]]


def wheel_chance(product: Product, lines: int) -> float:
    k, N = product.main_count, product.max_value
    t = _min_matches(product)
    pool = _wheel_pool(product, lines)
    tickets = [set(ticket) for ticket in wheel_lines(product, lines)]
    winning = 0
    for size in range(k + 1):
        for subset in combinations(range(1, pool + 1), size):
            if any(len(ticket.intersection(subset)) >= t for ticket in tickets):
                winning += comb(N - pool, k - size)
    return winning / comb(N, k)


def _line_chance(product: Product) -> float:
    return sum(row["prob"] for row in ticket_ev.tier_table(product))


def random_chance(product: Product, lines: int) -> float:
    return 1 - (1 - _line_chance(product)) ** lines


def _times(a: list[int], b: list[int], degree: int) -> list[int]:
    product = [0] * (degree + 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b[:degree + 1 - i]):
            product[i + j] += x * y
    return product


def _disjoint_losing_chance(product: Product, lines: int) -> float:
    k, N = product.main_count, product.max_value
    one_line = [comb(k, j) for j in range(min(_min_matches(product), k + 1))]
    rest = N - lines * k
    losing = [comb(rest, j) for j in range(k + 1)]
    for _ in range(lines):
        losing = _times(losing, one_line, k)
    return losing[k] / comb(N, k)


def spread_chance(product: Product, lines: int) -> float:
    per_batch = product.max_value // product.main_count
    full, partial = divmod(lines, per_batch)
    losing = _disjoint_losing_chance(product, per_batch) ** full
    if partial:
        losing *= _disjoint_losing_chance(product, partial)
    return 1 - losing


def _count(lines: int) -> str:
    return f"{lines} line" if lines == 1 else f"{lines} lines"


def _wheel_detail(product: Product, lines: int) -> str:
    pool = _wheel_pool(product, lines)
    full = comb(pool, product.main_count)
    if lines == 1:
        return f"1 line from {pool} numbers"
    if lines == full:
        return f"all {lines} lines from {pool} numbers (bao {pool})"
    return f"{lines} of the {full} lines from {pool} numbers"


def _spread_detail(product: Product, lines: int) -> str:
    per_batch = product.max_value // product.main_count
    if lines <= per_batch:
        return "no number in two lines"
    return f"fresh shuffle every {per_batch} lines; no repeats within a batch"


def _verdict(lines: int, cost: int, gross: float, smallest: int) -> str:
    one = lines == 1
    middle = ("With one line there is nothing to spread." if one else
              "Spreading the numbers changes how the wins are bunched, not what "
              "they are worth: a win comes more often, several winning lines at "
              "once less often.")
    return (f"However you choose {'it' if one else 'them'}, {_count(lines)} "
            f"{'costs' if one else 'cost'} {cost:,} VND and "
            f"{'returns' if one else 'return'} {gross:,.0f} VND on average: an "
            f"expected loss of {cost - gross:,.0f} VND. {middle} "
            f"The smallest prize pays {smallest:,} VND.")


def compare(product: Product, lines: int) -> dict:
    p = _line_chance(product)
    value = sum(row["contribution"] for row in ticket_ev.tier_table(product))
    cost = lines * product.ticket_cost
    gross = lines * value
    net = gross - cost
    smallest = dict(product.prize_tiers)[_min_matches(product)]
    ways = []
    for key, name, detail, chance in (
            ("wheel", "Wheel", _wheel_detail(product, lines), wheel_chance),
            ("random", "Random", "each line picked on its own", random_chance),
            ("spread", "Spread out", _spread_detail(product, lines), spread_chance)):
        p_any = chance(product, lines)
        ways.append({"key": key, "name": name, "detail": detail, "p_any": p_any,
                     "winning_lines": lines * p / p_any, "net_ev": net})
    return {
        "lines": lines,
        "cost": cost,
        "gross_ev": gross,
        "net_ev": net,
        "smallest_prize": smallest,
        "verdict": _verdict(lines, cost, gross, smallest),
        "note": (f"Any prize means at least {_min_matches(product)} matching numbers. "
                 "Prizes are this project's nominal tiers; sharing a jackpot is not "
                 "modelled. None of these ways makes a line worth more."),
        "ways": ways,
    }


def summary(product_name: str) -> dict:
    product = get_product(product_name)
    return {
        "product": product.label,
        "max_lines": MAX_LINES,
        "default_lines": DEFAULT_LINES,
        "by_count": [compare(product, n) for n in range(1, MAX_LINES + 1)],
    }


def format_report(comparison: dict, label: str) -> str:
    out = [
        f"{label} — {_count(comparison['lines'])} ({comparison['cost']:,} VND)",
        "",
        f"  {'way':<12}{'expected loss':>16}{'any prize':>12}{'winning lines':>15}",
    ]
    for way in comparison["ways"]:
        loss = f"{-way['net_ev']:,.0f} VND"
        out.append(f"  {way['name']:<12}{loss:>16}{way['p_any']:>12.3%}"
                   f"{way['winning_lines']:>15.2f}   {way['detail']}")
    out += [
        "",
        "  winning lines = how many lines win, on average, when any does.",
        "",
        comparison["verdict"],
        "",
        comparison["note"],
    ]
    return "\n".join(out)
