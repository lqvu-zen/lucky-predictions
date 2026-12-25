"""Generate a self-contained HTML dashboard from the lottery draw data.

Produces a single `reports/dashboard.html` with:
  - hero header + KPI cards (draw count, date range, latest draw)
  - an all-time frequency bar chart (Chart.js from CDN)
  - a full number heatmap (every number shaded by how often it's drawn)
  - hot / cold (last 30 draws) and most-overdue panels
  - next-draw suggested lines (one per strategy)
  - the 10 most recent draws

All data is embedded as JSON, so the file works by just opening it in a
browser — no server needed. Chart.js + Google Fonts load from CDNs (need
internet the first time it's opened; everything else is offline).

⚠️ For fun/learning only — lottery draws are random.
"""
from __future__ import annotations

import base64
import json
from collections import Counter
from datetime import datetime

from analyze import hot_cold, load_draws, summary
from config import PRODUCTS, REPORTS_DIR, VN_TZ, get_product
from predict import suggest_all
import randomness
import bankroll
import jackpot
import ticket_ev
import portfolio


def _proper_summary(name: str, test_draws: int = 200):
    """Log-loss / Brier of the position grid (best effort — never break build)."""
    try:
        from ml.proper import evaluate
        return evaluate(name, test_draws=test_draws)
    except Exception:  # noqa: BLE001
        return None


def _indep_summary(name: str):
    """Does one draw predict the next? (best effort)"""
    try:
        from ml.independence import summary
        return summary(name)
    except Exception:  # noqa: BLE001
        return None


def _overfit_summary(name: str):
    """In-sample vs out-of-sample by training size (best effort)."""
    try:
        from ml.genetic import sweep
        return sweep(name)
    except Exception:  # noqa: BLE001
        return None


def _residual_summary(name: str):
    """Observed grid vs theory, as a test (best effort)."""
    try:
        from ml.residual import summary
        return summary(name)
    except Exception:  # noqa: BLE001
        return None


def _ceiling_summary(name: str):
    """Best achievable score + per-model noise bands (best effort)."""
    try:
        from ml.ceiling import with_observed
        return with_observed(name)
    except Exception:  # noqa: BLE001
        return None


def _evalue_summary(name: str):
    try:
        from ml.evalue import summary
        return summary(name)
    except Exception:  # noqa: BLE001
        return None

try:
    from ml.score import load_scorecard
except Exception:  # ml package optional
    load_scorecard = lambda: None  # noqa: E731

try:
    from ml import joint as _joint      # pure-Python, safe to import
except Exception:
    _joint = None


def _position_votes(next_prediction: dict) -> list[dict] | None:
    picks = next_prediction.get("consensus_ticket")
    voters = [sorted(ticket) for model, ticket in next_prediction.get("by_model", {}).items()
              if ticket and model != "consensus"]
    if not picks or not voters:
        return None
    positions = []
    for position, pick in enumerate(picks):
        votes = Counter(ticket[position] for ticket in voters)
        ranked = sorted(votes.items(), key=lambda item: (-item[1], item[0]))
        top = [[number, count] for number, count in ranked[:3]]
        if pick not in [number for number, _ in top]:
            top.append([pick, votes[pick]])
        listed = {number for number, _ in top}
        positions.append({"top": top, "others": len(votes.keys() - listed)})
    return positions


def _product_payload(name: str, scorecard: dict | None) -> dict:
    product = get_product(name)
    draws = load_draws(product)
    if not draws:
        return {"label": product.label, "draws": 0}

    ml = None
    if scorecard and name in scorecard.get("games", {}):
        ml = scorecard["games"][name]

    s = summary(name)
    hot30, cold30 = hot_cold(draws, product, 30)
    freq = s["frequency"]
    nums = list(range(product.min_value, product.max_value + 1))
    recent = [
        {"date": d["date"], "id": d["id"], "main": d["main"],
         "bonus": d["result"][-1] if len(d["result"]) > product.main_count else None}
        for d in reversed(draws[-10:])
    ]

    next_draw = product.next_draw_date().isoformat()
    next_prediction = (ml or {}).get("next_prediction") or {}
    logged = (next_prediction.get("by_model", {})
              if next_prediction.get("target_date") == next_draw else {})
    seed = int(next_draw.replace("-", ""))
    predictions = {k: logged.get(f"fun-{k}") or v[0]
                   for k, v in suggest_all(name, tickets=1, seed=seed).items()}

    joint_data = None
    if _joint is not None:
        try:
            gt = _joint.grid_transposed(product, draws)
            ticket = logged.get("joint-grid") or _joint.predict_next(name)["ticket"]
            mx = max((max(row) for row in gt), default=0) or 1.0
            joint_data = {"gridT": [[round(x, 5) for x in row] for row in gt],
                          "ticket": ticket, "max": mx}
        except Exception:
            joint_data = None
    return {
        "label": product.label,
        "range": {"min": product.min_value, "max": product.max_value},
        "draws": len(draws),
        "date_range": s["date_range"],
        "latest": recent[0],
        "freq_labels": nums,
        "freq_values": [freq[n] for n in nums],
        "most_common": s["most_common"],
        "hot": hot30,
        "cold": cold30,
        "overdue": s["most_overdue"],
        "recent": recent,
        "predictions": predictions,
        "next_draw": next_draw,
        "joint": joint_data,
        "position_votes": _position_votes(next_prediction),
        "randomness": randomness.summary(name),
        "bankroll": bankroll.simulate(name),
        "jackpot": jackpot.summary(name),
        "proper": _proper_summary(name),
        "ceiling": _ceiling_summary(name),
        "evalue": _evalue_summary(name),
        "residual": _residual_summary(name),
        "ev": ticket_ev.summary(name),
        "portfolio": portfolio.summary(name),
        "overfit": _overfit_summary(name),
        "indep": _indep_summary(name),
        "ml": ml,
    }


# Brand mark: a gold four-leaf clover badge (works as favicon + header logo)
LOGO_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
    '<defs><linearGradient id="lg" x1="0" y1="0" x2="0" y2="1">'
    '<stop offset="0" stop-color="#ffe89a"/><stop offset="1" stop-color="#f2a900"/>'
    '</linearGradient></defs>'
    '<rect x="3" y="3" width="58" height="58" rx="15" fill="#141b2b" stroke="#33406b"/>'
    '<path d="M32 37 C31 45 31 49 33 53" fill="none" stroke="#37e0a6" '
    'stroke-width="3" stroke-linecap="round"/>'
    '<g fill="url(#lg)">'
    '<circle cx="32" cy="21" r="8.6"/><circle cx="23" cy="30" r="8.6"/>'
    '<circle cx="41" cy="30" r="8.6"/><circle cx="32" cy="39" r="8.6"/></g>'
    '<circle cx="32" cy="30" r="3.2" fill="#141b2b"/>'
    '</svg>'
)


HTML_TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Lucky Predictions Dashboard</title>
<link rel="icon" type="image/svg+xml" href="__FAVICON__">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;600;700&family=Inter:wght@400;500;600&display=swap" rel="stylesheet">
<script src="https://cdnjs.cloudflare.com/ajax/libs/Chart.js/4.4.1/chart.umd.min.js"></script>
<style>
  :root{
    --bg:#0b0f1a; --bg2:#0e1524;
    --card:rgba(255,255,255,.045); --card-brd:rgba(255,255,255,.09);
    --ink:#eef2fb; --muted:#93a0bd; --faint:#8592b0;
    --gold:#f7c948; --gold2:#ff9f1c;
    --hot:#ff5d6c; --cold:#4da6ff; --mint:#37e0a6; --violet:#9b6dff;
    --line:rgba(255,255,255,.08);
  }
  *{box-sizing:border-box}
  html{scroll-behavior:smooth; scroll-padding-top:70px}
  body{
    margin:0; color:var(--ink);
    font-family:Inter,system-ui,Segoe UI,Roboto,Arial,sans-serif;
    background:
      radial-gradient(1200px 600px at 80% -10%, rgba(155,109,255,.18), transparent 60%),
      radial-gradient(1000px 500px at -10% 10%, rgba(77,166,255,.14), transparent 55%),
      linear-gradient(180deg,var(--bg),var(--bg2));
    background-attachment:fixed; min-height:100vh;
  }
  .wrap{max-width:1080px; margin:0 auto; padding:28px 22px 56px}
  h1,h2,h3,.mono{font-family:"Space Grotesk",Inter,sans-serif}

  /* hero */
  .hero{
    position:relative; overflow:hidden; border-radius:22px; padding:28px 28px 24px;
    background:linear-gradient(135deg, rgba(247,201,72,.16), rgba(155,109,255,.14) 55%, rgba(77,166,255,.12));
    border:1px solid var(--card-brd);
    box-shadow:0 20px 60px -30px rgba(0,0,0,.8);
  }
  .brand{display:flex; align-items:center; gap:16px}
  .logo{flex:0 0 auto; width:56px; height:56px; filter:drop-shadow(0 8px 16px rgba(247,201,72,.28))}
  .logo svg{width:100%; height:100%; display:block}
  .hero h1{margin:0; font-size:30px; letter-spacing:-.5px;
    background:linear-gradient(90deg,var(--gold),#fff 60%); -webkit-background-clip:text; background-clip:text; color:transparent}
  .hero .sub{color:var(--muted); font-size:13px; margin-top:6px}
  .pill{display:inline-flex; align-items:center; gap:7px; margin-top:14px; padding:7px 13px;
    font-size:12px; color:#ffe9a8; background:rgba(247,201,72,.12);
    border:1px solid rgba(247,201,72,.28); border-radius:999px}
  .pill .dot{width:7px;height:7px;border-radius:50%;background:var(--gold);box-shadow:0 0 10px var(--gold)}

  /* tabs */
  .tabs{display:flex; gap:10px; margin:22px 0 4px}
  .tab{padding:11px 20px; min-height:44px; border-radius:14px; cursor:pointer; font-weight:600; font-size:16px;
    color:var(--muted); background:var(--card); border:1px solid var(--card-brd); transition:.18s}
  .tab:hover{color:var(--ink); transform:translateY(-1px)}
  .tab.active{color:#12151d;
    background:linear-gradient(135deg,var(--gold),var(--gold2)); border-color:transparent;
    box-shadow:0 10px 24px -10px rgba(247,201,72,.6)}

  .panel{display:none; animation:fade .35s ease}
  .panel.active{display:block}
  @keyframes fade{from{opacity:0;transform:translateY(8px)}to{opacity:1;transform:none}}

  /* kpis */
  .kpis{display:grid; grid-template-columns:repeat(auto-fit,minmax(150px,1fr)); gap:14px; margin-top:18px}
  .kpi{background:var(--card); border:1px solid var(--card-brd); border-radius:16px; padding:16px 18px;
    backdrop-filter:blur(8px)}
  .kpi .l{font-size:12px; text-transform:uppercase; letter-spacing:.8px; color:var(--faint)}
  .kpi .n{font-family:"Space Grotesk"; font-size:24px; font-weight:700; margin-top:6px}
  .kpi .n.small{font-size:16px}

  /* cards grid */
  .grid{display:grid; grid-template-columns:repeat(12,1fr); gap:16px; margin-top:16px}
  .card{background:var(--card); border:1px solid var(--card-brd); border-radius:18px; padding:18px 20px;
    backdrop-filter:blur(8px); min-width:0}
  .note{margin:8px 0 0; color:var(--muted); font-size:13.5px; line-height:1.5; max-width:75ch}
  .secnav{display:flex; gap:8px; margin-top:16px; padding:4px; overflow-x:auto; position:sticky; top:0; z-index:2;
    background:var(--bg2); border:1px solid var(--card-brd); border-radius:14px}
  .secnav a{flex:0 0 auto; display:inline-flex; align-items:center; min-height:44px; padding:0 8px;
    border-radius:8px; color:var(--muted); font-size:13.5px; white-space:nowrap}
  .secnav a{scroll-margin-top:-70px}
  .secnav a:hover{color:var(--ink)}
  .tickets{display:flex; flex-direction:column; gap:16px}
  .card.tickets h3{margin:0}
  .tickets .balls{margin-top:8px}
  .tklist{display:grid; grid-template-columns:repeat(auto-fill,minmax(min(100%,280px),1fr)); gap:8px 24px}
  .tkrow{display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:8px}
  .tkrow .tk,.tkrow .cnums{margin-left:auto}
  .tkname{min-width:0; overflow-wrap:anywhere; font-weight:600}
  .tkbadge{display:block; color:var(--faint); font-size:12px; font-weight:400}
  .fill{display:flex; flex-direction:column}
  .fill .chartbox{flex:1 0 300px}
  .card h3{margin:0 0 14px; font-size:12px; text-transform:uppercase; letter-spacing:.9px; color:var(--muted);
    display:flex; align-items:center; gap:8px}
  .card h3 .ic{width:8px;height:8px;border-radius:50%}
  .col12{grid-column:span 12} .col8{grid-column:span 8} .col6{grid-column:span 6} .col4{grid-column:span 4}
  @media(max-width:820px){.col8,.col6,.col4{grid-column:span 12}}
  /* bounded box stops Chart.js from growing infinitely */
  .chartbox{position:relative; height:300px; width:100%}
  .chartbox canvas{position:absolute; inset:0; width:100%!important; height:100%!important}

  /* balls */
  .balls{display:flex; flex-wrap:wrap; gap:9px; margin-top:16px}
  .ball{width:44px;height:44px;border-radius:50%; display:flex; align-items:center; justify-content:center;
    font-family:"Space Grotesk"; font-weight:700; font-size:16px; color:#0c1020;
    background:radial-gradient(circle at 32% 28%, #fff, #cdd6ea 70%, #aeb9d6);
    box-shadow:0 6px 14px -6px rgba(0,0,0,.7), inset 0 -3px 6px rgba(0,0,0,.18);
    animation:pop .4s backwards}
  .ball.bonus{color:#2a1c00; background:radial-gradient(circle at 32% 28%, #ffe9a6, var(--gold) 65%, var(--gold2))}
  .ball.sm{width:34px;height:34px;font-size:13px}
  @keyframes pop{from{opacity:0;transform:scale(.5)}to{opacity:1;transform:none}}

  /* heatmap */
  .heat{display:grid; grid-template-columns:repeat(11,1fr); gap:7px}
  .cell{aspect-ratio:1; border-radius:10px; display:flex; flex-direction:column; align-items:center; justify-content:center;
    font-size:13px; font-weight:600; line-height:1.1; position:relative; border:1px solid rgba(255,255,255,.08)}
  .cell small{font-size:12px; font-weight:600}
  .legend{display:flex; align-items:center; gap:8px; margin-top:12px; font-size:12px; color:var(--muted)}
  .legend .bar{flex:1; height:8px; border-radius:6px;
    background:linear-gradient(90deg,#2b4a7a,#4da6ff,#37e0a6,#f7c948,#ff5d6c)}
  /* consensus numbers */
  .cnums{display:flex; flex-wrap:wrap; gap:8px}
  .cnum{display:inline-flex; flex-direction:column; align-items:center; justify-content:center;
    width:40px; height:42px; border-radius:8px; font-weight:700; font-size:14px; line-height:1.1;
    font-family:"Space Grotesk"; background:var(--card); border:1px solid var(--card-brd); color:var(--ink)}
  .cnum.pick{background:var(--gold); border-color:var(--gold); color:var(--bg)}
  .cnum small{font-size:12px; font-weight:600}
  /* joint number x position heatmap */
  .jrow{display:flex; align-items:center; gap:8px; margin-bottom:3px}
  .jlab{width:26px; text-align:right; font-size:12px; color:var(--muted); font-family:"Space Grotesk"}
  .jline{display:grid; flex:1; min-width:0; gap:1px}
  .jcell{height:16px; border-radius:2px}
  .jpk{flex:0 0 60px; font-size:12px; color:var(--muted); white-space:nowrap; font-variant-numeric:tabular-nums}
  .jaxis{display:flex; justify-content:space-between; font-size:12px; color:var(--faint); margin:5px 68px 0 34px}
  /* prediction history */
  .hscroll{max-height:420px; overflow-y:auto; margin:2px -4px 10px 0; padding-right:8px}
  .tscroll{overflow-x:auto}
  .hscroll::-webkit-scrollbar,.tscroll::-webkit-scrollbar,.secnav::-webkit-scrollbar{width:8px; height:8px}
  .hscroll::-webkit-scrollbar-thumb,.tscroll::-webkit-scrollbar-thumb,.secnav::-webkit-scrollbar-thumb{background:var(--card-brd); border-radius:8px}
  .hdraw{border:1px solid var(--card-brd); border-radius:12px; padding:12px 14px; margin-bottom:12px}
  .hhead{display:flex; align-items:center; gap:10px; flex-wrap:wrap; margin-bottom:8px}
  .hdate{font-family:"Space Grotesk"; font-weight:700; font-size:13px}
  .tk{display:inline-flex; gap:3px}
  .tkb{display:inline-flex; align-items:center; justify-content:center; width:24px; height:22px;
    border-radius:5px; font-size:12px; font-weight:700; background:#20293b; color:var(--muted); border:1px solid var(--line)}
  .tkb.x{background:var(--mint); color:#08110c; border-color:var(--mint)}
  .tkb.o{background:transparent; color:var(--gold); border:1px dashed var(--gold)}
  .htab{width:100%; border-collapse:collapse; font-size:12px}
  .htab td{padding:4px 6px; border-bottom:1px solid var(--line)}
  .htab td:first-child{color:var(--muted); white-space:nowrap}
  .sc{font-family:"Space Grotesk"; font-weight:700}
  .betname{min-width:16ch; max-width:32ch; overflow-wrap:anywhere}

  /* lists */
  table{width:100%; border-collapse:collapse; font-size:13.5px; font-variant-numeric:tabular-nums}
  td,th{padding:8px 6px; text-align:left; border-bottom:1px solid var(--line)}
  td.sc,th.sc{text-align:right}
  .n2 td:nth-child(n+2),.n2 th:nth-child(n+2),.n3 td:nth-child(n+3),.n3 th:nth-child(n+3){text-align:right}
  .n3 td:nth-child(2){white-space:nowrap}
  tr:last-child td{border-bottom:none}
  th{color:var(--faint); font-weight:600; font-size:12px; text-transform:uppercase; letter-spacing:.6px}
  .num{display:inline-flex; align-items:center; justify-content:center; width:30px; height:30px; border-radius:9px;
    font-family:"Space Grotesk"; font-weight:700; font-size:13px}
  .num.hot{background:rgba(255,93,108,.16); color:#ff8a95; border:1px solid rgba(255,93,108,.3)}
  .num.cold{background:rgba(77,166,255,.14); color:#8cc4ff; border:1px solid rgba(77,166,255,.3)}
  .num.over{background:rgba(247,201,72,.14); color:#ffd970; border:1px solid rgba(247,201,72,.3)}
  .mini{height:6px; border-radius:4px; background:linear-gradient(90deg,var(--cold),var(--gold)); }

  /* predictions */
  .pred{display:flex; flex-direction:column; gap:12px}
  .pred .row{display:flex; align-items:center; gap:14px; flex-wrap:wrap}
  .pred .tag{width:auto; min-width:84px; white-space:nowrap; font-size:12px; font-weight:600; text-transform:uppercase; letter-spacing:.5px; color:var(--muted)}
  .recent-nums{font-family:"Space Grotesk"; letter-spacing:1px; font-weight:600}
  .recent-nums .b{color:var(--gold)}

  footer{margin-top:30px; text-align:center; color:var(--faint); font-size:12px}
  a{color:var(--cold); text-decoration:none}

  button,input{font-family:inherit}
  .evin{width:56px; height:44px; padding:0 8px; border-radius:8px; border:1px solid var(--faint);
    background:var(--card); color:inherit; text-align:center; font-size:16px}
  .evbtn{height:44px; margin-left:8px; padding:0 16px; border-radius:8px; cursor:pointer;
    border:1px solid var(--card-brd); background:var(--card); color:inherit; font-size:16px}
  .evbtn:hover{background:var(--card-brd)}

  @media(max-width:820px){
    .wrap{padding-left:16px; padding-right:16px}
    .card{padding:16px}
    .hero{padding:16px}
    .logo{width:40px; height:40px}
    .hero h1{font-size:24px}
    .pill{border-radius:14px}
    .fill{display:block}
    .heat{grid-template-columns:repeat(7,1fr)}
    .jline{gap:0}
    .rank,.rank tbody{display:block}
    .rank tbody{display:grid; grid-template-columns:1fr 1fr; column-gap:16px}
    .rank tr{display:flex; align-items:center; gap:8px; border-bottom:1px solid var(--line)}
    .rank td{padding:8px 0; border:none}
    .rank td:last-child{flex:1}
    .htab,.htab tbody{display:block}
    .htab tr{display:grid; grid-template-columns:minmax(0,1fr) auto auto; border-bottom:1px solid var(--line)}
    .htab tr:last-child{border-bottom:none}
    .htab td{border-bottom:none}
    .htab td:first-child{white-space:normal; overflow-wrap:anywhere}
    .htab td:nth-child(2){grid-row:2; grid-column:1/-1; padding-top:0}
  }
  @media(prefers-reduced-motion:reduce){
    html{scroll-behavior:auto}
    *{animation:none!important; transition:none!important}
    .tab:hover{transform:none}
  }
</style>
</head>
<body>
<div class="wrap">
  <div class="hero">
    <div class="brand">
      <span class="logo">__LOGO__</span>
      <div>
        <h1>Lucky Predictions</h1>
        <div class="sub">Power 6/55 &amp; 6/45 &middot; generated __GENERATED__</div>
      </div>
    </div>
    <div class="pill"><span class="dot"></span>Lottery draws are random — stats describe the past and can't predict the future. For fun only.</div>
  </div>

  <div class="tabs" id="tabs" role="group" aria-label="Game"></div>
  <div id="main"></div>

  <footer>Built with the lucky-predictions project · numbers are for entertainment, not advice.</footer>
</div>

<script>
const DATA = __DATA__;
const keys = Object.keys(DATA);
const charts = {};
if(window.Chart && window.matchMedia('(prefers-reduced-motion: reduce)').matches) Chart.defaults.animation=false;

const pad = n => String(n).padStart(2,'0');
function vnd(x){
  if(Math.abs(x) >= 1e9) return (x/1e9).toFixed(1)+'bn';
  if(Math.abs(x) >= 1e6) return (x/1e6).toFixed(1)+'m';
  return Math.round(x).toLocaleString();
}
function balls(main, bonus, sm){
  const c = sm ? ' sm' : '';
  let h = main.map((n,i)=>`<div class="ball${c}" style="animation-delay:${i*45}ms">${pad(n)}</div>`).join('');
  if(bonus!=null) h += `<div class="ball bonus${c}" style="animation-delay:${main.length*45}ms">${pad(bonus)}</div>`;
  return `<div class="balls">${h}</div>`;
}
// blue -> mint -> gold -> red ramp for a normalized value t in [0,1]
function heatColor(t){
  const stops = [[43,74,122],[77,166,255],[55,224,166],[247,201,72],[255,93,108]];
  const x = Math.max(0,Math.min(1,t))*(stops.length-1);
  const i = Math.floor(x), f = x-i;
  const a = stops[i], b = stops[Math.min(i+1,stops.length-1)];
  const c = a.map((v,k)=>Math.round(v+(b[k]-v)*f));
  return `rgb(${c[0]},${c[1]},${c[2]})`;
}
function heatInk(t){
  return t < 0.125 ? '#fff' : '#000';
}
function rowsTable(list, cls, unit){
  const max = Math.max(...list.map(x=>x[1]),1);
  return list.map(([n,v])=>`<tr>
    <td><span class="num ${cls}">${n}</span></td>
    <td>${v}${unit||''}</td>
    <td style="width:38%"><div class="mini" style="width:${Math.max(8,v/max*100)}%"></div></td>
  </tr>`).join('');
}
// small balls for a ticket, coloured vs the actual draw:
//  green = correct number at correct sorted position, amber = right number
//  wrong position, plain = miss
function ticketBalls(ticket, actual){
  const act = actual.slice().sort((a,b)=>a-b);
  const tik = ticket.slice().sort((a,b)=>a-b);
  const set = new Set(act);
  return `<span class="tk">` + tik.map((v,i)=>{
    const cls = (v===act[i]) ? 'x' : (set.has(v) ? 'o' : '');
    return `<span class="tkb ${cls}">${pad(v)}</span>`;
  }).join('') + `</span>`;
}

const tabs = document.getElementById('tabs');
const main = document.getElementById('main');
const tableSizes = new ResizeObserver(()=>markScrollers());

keys.forEach((k,idx)=>{
  const d = DATA[k];
  const btn = document.createElement('button');
  btn.className='tab'+(idx===0?' active':''); btn.textContent=d.label;
  btn.setAttribute('aria-pressed', String(idx===0));
  btn.onclick=()=>activate(k); tabs.appendChild(btn);

  const p=document.createElement('div');
  p.className='panel'+(idx===0?' active':''); p.id='panel-'+k;

  if(!d.draws){ p.innerHTML=`<div class="card" style="margin-top:16px">No data yet for ${d.label}.</div>`; main.appendChild(p); return; }

  const avg = d.freq_values.reduce((a,b)=>a+b,0)/d.freq_values.length;
  const fmin = Math.min(...d.freq_values), fmax = Math.max(...d.freq_values);
  const heat = d.freq_labels.map((n,i)=>{
    const v=d.freq_values[i], t=(v-fmin)/((fmax-fmin)||1);
    return `<div class="cell" title="Number ${n}: drawn ${v} times"
      style="background:${heatColor(t)};color:${heatInk(t)}">${pad(n)}<small>${v}</small></div>`;
  }).join('');

  const predRows = Object.entries(d.predictions||{}).map(([s,line])=>
    `<div class="row"><div class="tag">${s}</div>${balls(line,null,true)}</div>`).join('');

  let mlCard = '';
  if(d.ml){
    const m = d.ml;
    // leaderboard: rank every predictor by the k/6 position score, then hits
    // expected k/6 under the exact law, as a share of the best possible
    const ceil = m.pos_baseline_score || 0;
    const expCell = x => (x==null || !ceil) ? '<span style="color:var(--faint)">–</span>'
      : `${x.toFixed(3)} <span style="color:var(--faint)">(${Math.round(100*x/ceil)}%)</span>`;
    const ranked = Object.entries(m.models||{})
      .sort((a,b)=> (b[1].mean_pos_score - a[1].mean_pos_score) || (b[1].mean_hits - a[1].mean_hits));
    const rows = ranked.map(([k,v],i)=>{
      const isC = k==='consensus';
      const lead = i===0 ? 'style="background:rgba(55,224,166,.10)"' : (isC?'style="background:rgba(247,201,72,.10)"':'');
      const pct = (v.mean_pos_score*100).toFixed(1);
      return `<tr ${lead}><td>${i+1}.</td><td><b${isC?' style="color:var(--gold)"':''}>${k}</b></td><td>${v.scored}</td>
        <td><b>${v.mean_pos_score.toFixed(3)}</b> <span style="color:var(--faint)">(${pct}%)</span></td>
        <td>${expCell(v.law_pos_score)}</td>
        <td style="color:var(--muted)">${v.mean_hits.toFixed(2)}</td>
        <td style="color:var(--faint)">${v.best_pos_hits}/6</td></tr>`;
    }).join('');
    const scored = m.total_scored||0;
    const older = m.older||[];
    const olderRows = older.map(v=>
      `<tr><td style="white-space:nowrap"><b>${v.model}</b> <span style="color:var(--faint)">v${v.algorithm}</span></td><td>${v.scored}</td>
        <td><b>${v.mean_pos_score.toFixed(3)}</b> <span style="color:var(--faint)">(${(v.mean_pos_score*100).toFixed(1)}%)</span></td>
        <td>${expCell(v.law_pos_score)}</td>
        <td style="color:var(--muted)">${v.mean_hits.toFixed(2)}</td>
        <td style="color:var(--faint)">${v.best_pos_hits}/6</td>
        <td style="color:${v.net<0?'var(--hot)':'var(--mint)'}">${(v.net/1e3).toFixed(0)}k</td></tr>`).join('');
    const olderPart = older.length ? `
        <h3 style="margin-top:16px"><span class="ic" style="background:var(--faint)"></span>Older versions · ${older.reduce((n,v)=>n+v.scored,0)} predictions scored</h3>
        <table class="n2"><thead><tr><th>Predictor</th><th>Scored</th><th>Score (k/6)</th><th>Expected</th><th>Hits</th><th>Best</th><th>Net</th></tr></thead><tbody>${olderRows}</tbody></table>
        <div class="note">These tickets came from an earlier method of the same predictor. They are kept for the record and count nowhere else.</div>` : '';
    mlCard = `
      <div class="card col12" id="${k}-record">
        <h3><span class="ic" style="background:var(--violet)"></span>Leaderboard ${scored?`· ${scored} predictions scored`:'· awaiting first results'}</h3>
        ${rows ? `<table class="n3"><thead><tr><th>#</th><th>Predictor</th><th>Scored</th><th>Score (k/6)</th><th>Expected</th><th>Hits</th><th>Best</th></tr></thead><tbody>${rows}</tbody></table>
          <div class="note"><b>Score = k / 6</b>, where k = correct number at the correct sorted position, averaged over scored draws (e.g. actual 1-2-3-4-5-6 vs guess 1-19-29-37-36-55 scores 1/6 ≈ 0.167). Best-possible if you always guessed each position's mode ≈ <b>${(m.pos_baseline_score||0).toFixed(3)}</b>. <b>Expected</b> = the same score with the luck removed: each logged ticket graded by the exact position law, as a share of that best possible. It is the number that shows whether a change to a model helped — Score needs thousands of draws to say the same. Hits = number overlap. The leader is luck: over enough draws every predictor converges — there is no real edge.${older.length?' This table counts the current versions only.':''}</div>`
          : `<div style="color:var(--muted);font-size:13px">${older.length?'No ticket of the current versions has been scored yet.':'No predictions scored yet. After the next draw is crawled and scored, the ranking appears here.'}</div>`}
        ${olderPart}
      </div>`;
  }

  let nextCard = '';
  if(d.ml && d.ml.next_prediction){
    const np = d.ml.next_prediction;
    const ceil = d.ml.pos_baseline_score || 0;
    const npOrder = np.model_order || Object.keys(np.by_model);
    const npStats = np.model_stats || {};
    const badge = m => {
      const st = npStats[m];
      const law = (np.law_scores||{})[m];
      const exp = (law!=null && ceil) ? ` · exp ${Math.round(100*law/ceil)}%` : '';
      return st
        ? `<span class="tkbadge" title="best ${st.best_pos_hits}/6, reached ${st.best_pos_count}x over ${st.scored} scored draws; exp = this ticket's expected k/6 as a share of the best possible">${st.best_pos_hits}/6 &times;${st.best_pos_count}${exp}</span>`
        : `<span class="tkbadge">no record yet${exp}</span>`;
    };
    const tickets = npOrder.filter(m=>m!=='consensus' && np.by_model[m]).map(m=>
      `<div class="tkrow"><div class="tkname">${m}${badge(m)}</div>${ticketBalls(np.by_model[m], [])}</div>`).join('');
    let consensus = '';
    if(d.position_votes){
      const positions = d.position_votes.map(({top,others},i)=>{
        const chips = top.map(([num,c])=>{
          const picked = num===np.consensus_ticket[i];
          const label = `Number ${num}, ${c} of ${np.n_models} votes${picked?', in the ticket':''}`;
          return `<span class="cnum${picked?' pick':''}" role="img" aria-label="${label}" title="${label}">${pad(num)}<small>&times;${c}</small></span>`;
        }).join('');
        const more = others ? `<span class="tkbadge">+${others} other number${others===1?'':'s'}</span>` : '';
        return `<div class="tkrow"><div class="tkname">Position ${i+1}${more}</div><div class="cnums">${chips}</div></div>`;
      }).join('');
      consensus = `
        <div><div class="tkname" style="color:var(--gold)">Consensus ticket (votes per position)${badge('consensus')}</div>${balls(np.consensus_ticket,null)}</div>
        <div><div class="tklist">${positions}</div>
          <div class="note">For each sorted position, the numbers that got the most votes from the ${np.n_models} predictors; &times; is the vote count, and gold is the number in the ticket. The ticket is the rising line of six with the most votes in total, so it can pass over a position's favourite; ties go to the line with the higher expected position score. This only adds up the predictors' tickets — it still can't beat the odds.</div></div>`;
    }
    nextCard = `
      <div class="card col12 tickets" id="${k}-next">
        <h3><span class="ic" style="background:var(--gold)"></span>Tickets for the draw of ${np.target_date}${np.target_date < d.next_draw ? ' · awaiting result' : ''}</h3>
        ${consensus}
        <h3><span class="ic" style="background:var(--mint)"></span>Each predictor</h3>
        <div><div class="tklist">${tickets}</div>
          <div class="note">Ordered by track record: highest best k/6 first, then how many times that best was reached. The badge reads best/6 &times; times. Ordering is cosmetic — a predictor's past position-accuracy says nothing about the next draw. <i>exp</i> = this ticket's expected score as a share of the best possible.</div></div>
      </div>`;
  }

  let trendCard = '';
  if(d.ml && d.ml.trend && (d.ml.trend.labels||[]).length>1
     && Object.values(d.ml.trend.series||{}).some(a=>a.filter(v=>v!=null).length>=10)){
    trendCard = `
      <div class="card col12">
        <h3><span class="ic" style="background:var(--cold)"></span>Accuracy trend · running score (k/6) over draws</h3>
        <div class="chartbox"><canvas id="trend-${k}"></canvas></div>
        <div class="note">Each predictor's running mean position-score as draws accumulate: gold is the consensus, violet the models, blue the for-fun lines. A line starts after 10 scored draws. Over few draws, luck can put a line above the grey dashed best-possible line (${(d.ml.pos_baseline_score||0).toFixed(3)}); over many draws, each settles at or below it. The "leader" keeps changing, which is exactly what no-edge looks like.${(d.ml.older||[]).length?' The lines use the current versions only.':''}</div>
      </div>`;
  }

  let histCard = '';
  if(d.ml && (d.ml.history||[]).length){
    const draws = d.ml.history.map(h=>{
      const k = h.actual.length;
      const rows = h.preds.map(pr=>{
        const isC = pr.model==='consensus';
        return `<tr role="row" ${isC?'style="background:rgba(247,201,72,.14)"':''}>
        <td role="cell"><b${isC?' style="color:var(--gold)"':'' }>${pr.model}</b></td>
        <td role="cell">${ticketBalls(pr.ticket, h.actual)}</td>
        <td role="cell" class="sc">${pr.pos}/${k}</td>
        <td role="cell" style="color:var(--muted)">${pr.hits} hits</td></tr>`;}).join('');
      return `<div class="hdraw">
        <div class="hhead"><span class="hdate">${h.date}</span>
          <span style="color:var(--faint);font-size:12px">actual</span>${balls(h.actual,null,true)}</div>
        <table class="htab" role="table"><tbody role="rowgroup">${rows}</tbody></table>
      </div>`;
    }).join('');
    histCard = `
      <div class="card col12">
        <h3><span class="ic" style="background:var(--gold)"></span>Past predictions vs actual result</h3>
        <div class="hscroll">${draws}</div>
        <div class="note">
          <span style="color:var(--mint)">green</span> = correct number at the correct sorted position ·
          <span style="color:var(--gold)">amber</span> = right number, wrong position · score = correct-position / 6.
        </div>
      </div>`;
  }

  let jointCard = '';
  if(d.joint){
    const N=d.range.max, mx=d.joint.max, gt=d.joint.gridT, K=gt.length;
    let rows='';
    for(let pp=0; pp<K; pp++){
      let line='';
      for(let i=0;i<N;i++){
        const v=gt[pp][i];
        line+=`<div class="jcell" title="number ${i+1} at position p${pp+1}: ${(v*100).toFixed(1)}%" style="background:${heatColor(v/mx)}"></div>`;
      }
      const top=gt[pp].indexOf(Math.max(...gt[pp]));
      const peak=`${pad(top+1)} · ${Math.round(gt[pp][top]*100)}%`;
      rows+=`<div class="jrow"><div class="jlab">p${pp+1}</div><div class="jline" role="img" aria-label="Position p${pp+1} peaks at ${peak}" style="grid-template-columns:repeat(${N},1fr)">${line}</div><div class="jpk">${peak}</div></div>`;
    }
    jointCard=`
      <div class="card col12">
        <h3><span class="ic" style="background:var(--violet)"></span>Number × position map — P(each number lands at each ordered slot)</h3>
        ${rows}
        <div class="jaxis"><span>number 1</span><span>${N}</span></div>
        <div class="row" style="margin-top:14px"><div class="tag">model pick</div>${balls(d.joint.ticket,null,true)}</div>
        <div class="note">Each row is one ordered position's distribution over the numbers. The diagonal band is the order-statistic law of a random draw — identical every time, so it's the best view but carries no edge. The model pick weighs these counts against that law, and past counts usually get no weight, so it can differ from the peaks on the right; it carries no edge either.</div>
      </div>`;
  }

  let jackCard = '';
  if(d.jackpot){
    const j = d.jackpot;
    const bil = n => (n/1e9).toFixed(0)+'B';
    jackCard = `
      <div class="card col12" id="${k}-money">
        <h3><span class="ic" style="background:var(--gold)"></span>How long to win the jackpot?</h3>
        <div class="kpis">
          <div class="kpi"><div class="l">Odds per line</div><div class="n small">1 in ${j.one_in.toLocaleString()}</div></div>
          <div class="kpi"><div class="l">Expected wait</div><div class="n">${j.expected_years.toLocaleString()} yrs</div></div>
          <div class="kpi"><div class="l">Expected spend to win once</div><div class="n small">${bil(j.expected_cost)} VND</div></div>
          <div class="kpi"><div class="l">vs the jackpot</div><div class="n">${j.cost_vs_jackpot}×</div></div>
        </div>
        <div class="note">Buying one line every draw, you'd wait ~${j.expected_years.toLocaleString()} years and spend ~${bil(j.expected_cost)} VND to win the jackpot once on average — about <b>${j.cost_vs_jackpot}×</b> the prize itself. You're ~<b>${j.lightning_ratio}×</b> more likely to be struck by lightning this year than to win with a single line.</div>
      </div>`;
  }

  let bankCard = '';
  if(d.bankroll && d.bankroll.draws){
    const b = d.bankroll;
    const fmt = n => (n/1e6).toFixed(2)+'M';
    const trows = Object.entries(b.totals).map(([s,v])=>
      `<tr><td>${s}</td><td>${fmt(v.spent)}</td><td>${fmt(v.won)}</td>
        <td class="sc" style="color:var(--hot)">${fmt(v.net)}</td>
        <td style="color:var(--hot)">${v.return_pct}%</td></tr>`).join('');
    // real bankroll for every predictor from its logged results (grows over time)
    let realTable = '';
    if(d.ml && d.ml.models){
      const rr = Object.entries(d.ml.models)
        .filter(([,v])=>v.scored>0)
        .sort((a,b)=> b[1].net - a[1].net);
      if(rr.length){
        const vnd = n => (n/1e3).toFixed(0)+'k';
        realTable = `<h3 style="margin-top:18px"><span class="ic" style="background:var(--gold)"></span>Real P/L to date · every predictor (${d.ml.total_scored} scored)</h3>
          <table class="n2"><thead><tr><th>Predictor</th><th>Draws</th><th>Spent</th><th>Won</th><th>Net</th><th>Return</th></tr></thead><tbody>`
          + rr.map(([m,v])=>`<tr ${m==='consensus'?'style="background:rgba(247,201,72,.10)"':''}>
              <td><b>${m}</b></td><td>${v.scored}</td>
              <td>${vnd(v.spent)}</td><td>${vnd(v.won)}</td>
              <td class="sc" style="color:${v.net<0?'var(--hot)':'var(--mint)'}">${vnd(v.net)}</td>
              <td style="color:${v.return_pct<0?'var(--hot)':'var(--mint)'}">${v.return_pct}%</td></tr>`).join('')
          + `</tbody></table>
          <div class="note">Real out-of-sample results from each logged prediction (models, fun lines, and consensus). Grows with every draw.${(d.ml.older||[]).length?' It counts the current versions only.':''}</div>`;
      }
    }
    bankCard = `
      <div class="card col12">
        <h3><span class="ic" style="background:var(--hot)"></span>If you actually played every draw · bankroll</h3>
        <div class="note" style="margin:0 0 8px">Simulated over all ${b.draws.toLocaleString()} draws (representative strategies), 1 line/draw @ ${(b.cost/1000)}k VND:</div>
        <div class="chartbox"><canvas id="bank-${k}"></canvas></div>
        <table class="n2" style="margin-top:12px"><thead><tr><th>Strategy</th><th>Spent</th><th>Won</th><th>Net</th><th>Return</th></tr></thead><tbody>${trows}</tbody></table>
        ${realTable}
        <div class="note">Every line trends down — that's the house edge. No ticket, model or system changes it.</div>
      </div>`;
  }

  let randCard = '';
  if(d.randomness && d.randomness.uniformity){
    const R=d.randomness, u=R.uniformity, oe=R.odd_even, rp=R.repeats;
    const ok = u.p > 0.05;
    randCard = `
      <div class="card col12" id="${k}-random">
        <h3><span class="ic" style="background:${ok?'var(--mint)':'var(--hot)'}"></span>Is the draw actually random?</h3>
        <table><tbody>
          <tr><td>Chi-square uniformity</td><td>X² = ${u.chi2} (dof ${u.dof})</td>
              <td class="sc" style="color:${ok?'var(--mint)':'var(--hot)'}">p = ${u.p}</td></tr>
          <tr><td>Odd / even balance</td><td>${oe.odd} odd · ${oe.even} even</td>
              <td class="sc">p = ${oe.p}</td></tr>
          <tr><td>Repeats vs previous draw</td><td>mean ${rp.mean_repeat}</td>
              <td style="color:var(--muted);text-align:right">expected ${rp.expected}</td></tr>
        </tbody></table>
        <div class="note">Over ${R.draws.toLocaleString()} draws. A high p-value means we <b>cannot reject</b> a fair uniform draw. ${R.verdict}</div>
      </div>`;
  }

  let properCard = '';
  if(d.proper && d.proper.models){
    const P = d.proper, floor = P.entropy_floor;
    const rows = Object.entries(P.models).sort((a,b)=> a[1].logloss - b[1].logloss);
    const labels = {
      'uniform':'Uniform (knows nothing)',
      'theory':'Theory (closed-form law)',
      'empirical':'Learned from all history',
      'empirical-100':'Learned from last 100 draws',
      'shrunk':'Shrunk toward theory'
    };
    const body = rows.map(([k,v],i)=>{
      const good = i===0 ? 'style="background:rgba(55,224,166,.10)"' : '';
      const ex = v.excess>=0 ? `+${v.excess.toFixed(4)}` : v.excess.toFixed(4);
      return `<tr ${good}><td>${labels[k]||k}</td>
        <td class="sc"><b>${v.logloss.toFixed(4)}</b></td>
        <td class="sc" style="color:var(--faint)">[${v.logloss_lo.toFixed(3)}, ${v.logloss_hi.toFixed(3)}]</td>
        <td class="sc" style="color:var(--muted)">${ex}</td>
        <td class="sc" style="color:var(--muted)">${v.brier.toFixed(4)}</td></tr>`;
    }).join('');
    properCard = `
      <div class="card col12">
        <h3><span class="ic" style="background:var(--violet)"></span>How much does each model really know? · log-loss</h3>
        <table><thead><tr><th>Model</th><th class="sc">Log-loss</th><th class="sc">95% CI</th><th class="sc">vs floor</th><th class="sc">Brier</th></tr></thead>
        <tbody>${body}</tbody></table>
        <div class="note">
          Instead of asking "did it guess the number", this grades the whole probability
          the model put on the number that actually landed at each position — a
          <b>proper scoring rule</b>, far less noisy than k/6. Lower is better, in nats, over ${P.tested} draws.
          The <b>floor is ${floor.toFixed(4)}</b>: the entropy of the true position law, i.e. the irreducible
          uncertainty of a fair draw. Nothing that only reads past draws can beat it — and nothing does.
          "Uniform" is much worse, which proves the position law is <i>real</i> structure (position 1 really is
          usually small); but that structure is identical every draw, so it still predicts nothing.
        </div>
      </div>`;
  }

  let ceilCard = '';
  if(d.ceiling && d.ceiling.ceiling_score!=null){
    const C = d.ceiling;
    const obs = (C.observed||[]);
    // scale bars against the widest band so the noise is visually obvious
    const top = Math.max(C.ceiling_score*1.6, ...obs.map(o=>o.band_hi||0), 0.02);
    const bars = obs.map(o=>{
      const l = 100*o.band_lo/top, w = Math.max(100*(o.band_hi-o.band_lo)/top, 0.6);
      const dot = 100*Math.min(o.score,top)/top;
      const col = o.in_band ? 'var(--mint)' : 'var(--hot)';
      return `<tr><td style="white-space:nowrap">${o.model}</td>
        <td class="sc" style="color:var(--muted)">${o.scored}</td>
        <td class="sc"><b>${o.score.toFixed(4)}</b></td>
        <td class="sc" style="color:${o.beats_law?'var(--gold)':'var(--faint)'}">${o.p_value.toFixed(3)}</td>
        <td class="sc" style="color:${o.beats_law?'var(--gold)':'var(--faint)'}">${o.p_law.toFixed(3)}</td>
        <td style="width:55%">
          <div style="position:relative;height:14px;background:rgba(255,255,255,.04);border-radius:7px">
            <div style="position:absolute;left:${l}%;width:${w}%;top:0;bottom:0;background:rgba(255,255,255,.13);border-radius:7px"></div>
            <div style="position:absolute;left:${100*C.ceiling_score/top}%;top:-2px;bottom:-2px;width:2px;background:var(--gold)"></div>
            <div style="position:absolute;left:calc(${dot}% - 3px);top:3px;width:8px;height:8px;border-radius:50%;background:${col}"></div>
          </div></td></tr>`;
    }).join('');
    ceilCard = `
      <div class="card col12">
        <h3><span class="ic" style="background:var(--gold)"></span>How good could a <i>perfect</i> model be?</h3>
        <div class="kpis">
          <div class="kpi"><div class="l">Ceiling (knows the exact law)</div><div class="n">${C.ceiling_score.toFixed(4)}</div></div>
          <div class="kpi"><div class="l">A random ticket</div><div class="n">${C.random_score.toFixed(4)}</div></div>
          <div class="kpi"><div class="l">Worth of perfect knowledge</div><div class="n">+${(C.ceiling_score-C.random_score).toFixed(4)}</div></div>
          <div class="kpi"><div class="l">Optimal ticket</div><div class="n small">${C.optimal_ticket.join(' · ')}</div></div>
        </div>
        ${bars ? `<table style="margin-top:12px"><thead><tr><th>Predictor</th><th class="sc">n</th><th class="sc">Score</th><th class="sc">p vs random</th><th class="sc">p vs law</th>
          <th style="min-width:180px">Where a perfect model would land over the same n draws</th></tr></thead><tbody>${bars}</tbody></table>
          <div class="note">
            <b>p vs random</b> is the chance that a random ticket scores at least that well.
            <b>p vs law</b> is the chance that a player of the law's best ticket does: the ticket that follows
            from knowing how often each number lands at each position, the same for every draw.
            The more predictors are compared, the likelier one gets a low p by luck, so the best p of each
            kind is corrected for all <b>${C.n_models}</b> (Šidák).
            Vs random: best p <b>${C.min_p.toFixed(4)}</b>, corrected <b>${C.sidak_p.toFixed(4)}</b>.
            Vs the law: best p <b>${C.min_p_law.toFixed(4)}</b>, corrected <b>${C.sidak_p_law.toFixed(4)}</b>.
            Gold marks a predictor whose corrected p vs the law is below 0.05.
          </div>` : ''}
        <div class="note">${C.verdict} ${C.band_note}</div>
        <div class="note">
          The gold line is the ceiling: the best expected k/6 anyone could reach <b>even knowing the draw law exactly</b>
          (${C.ceiling_score.toFixed(4)} vs ${C.random_score.toFixed(4)} for a random ticket — perfect knowledge is worth
          almost nothing). The grey bar is the 95% range a <i>perfect</i> model would still land in over that predictor's
          own number of scored draws; the dot is where it actually landed.
        </div>
      </div>`;
  }

  let indepCard = '';
  if(d.indep && d.indep.corr){
    const I = d.indep, C2 = I.corr, W = C2.worst;
    const olap = I.overlap.map(o=>
      `<tr><td class="sc">${o.lag}</td><td class="sc">${o.mean.toFixed(4)}</td>
       <td class="sc" style="color:var(--muted)">${o.z>=0?'+':''}${o.z.toFixed(2)}</td>
       <td class="sc" style="color:${o.p<0.05?'var(--gold)':'var(--faint)'}">${o.p.toFixed(4)}</td></tr>`).join('');
    indepCard = `
      <div class="card col12">
        <h3><span class="ic" style="background:${I.clean?'var(--mint)':'var(--hot)'}"></span>Does one draw predict the next?</h3>
        <div class="kpis">
          <div class="kpi"><div class="l">Correlations tested</div><div class="n">${C2.n_tests}</div></div>
          <div class="kpi"><div class="l">Beyond 2&sigma;</div><div class="n">${C2.n_beyond_2sigma}</div><div class="l">expect ~${C2.expected_beyond_2sigma.toFixed(1)}</div></div>
          <div class="kpi"><div class="l">Strongest r</div><div class="n">${W.r>=0?'+':''}${W.r.toFixed(4)}</div><div class="l">pos ${W.position}, lag ${W.lag}</div></div>
          <div class="kpi"><div class="l">Šidák p</div><div class="n">${C2.sidak_p.toFixed(3)}</div><div class="l">corrected</div></div>
        </div>
        <table style="margin-top:12px"><thead><tr><th class="sc">Lag</th><th class="sc">Shared numbers</th><th class="sc">z</th><th class="sc">p</th></tr></thead>
          <tbody>${olap}</tbody></table>
        <div class="note">
          Every other test on this page checks whether the numbers are <i>distributed</i> right. This one checks
          something they all miss: whether the past leaks into the future. A machine could produce a perfect-looking
          distribution and still always follow 7 with 23 — nothing else here would notice.
          Each sorted position is correlated with itself 1&ndash;${I.max_lag} draws back (${C2.n_tests} tests; the
          strongest is r = ${W.r.toFixed(4)}, which becomes p = ${C2.sidak_p.toFixed(3)} once corrected for
          running that many), and each draw's overlap with an earlier one is compared to the hypergeometric
          expectation of ${I.overlap[0].expected.toFixed(4)} shared numbers${I.overlap_dist && I.overlap_dist.n ?
          `, with the whole lag-1 overlap distribution &chi;&sup2;-tested (p = ${I.overlap_dist.p.toFixed(3)})` : ''}.
          ${I.verdict}
        </div>
      </div>`;
  }

  let betCard = '';
  if(d.evalue){
    const E = d.evalue;
    const wealth = x => x>9999 ? 'over&nbsp;9,999' : (x<0.01 ? '&lt;0.01' : x.toFixed(2));
    const tone = {'not shown':'var(--faint)', 'above the ceiling: check':'var(--gold)'};
    const betRows = E.rows.map(r=>`<tr>
      <td><div class="betname">${r.model}</div></td><td>${r.scored}</td>
      <td style="color:var(--muted)">${wealth(r.random_now)}</td><td>${wealth(r.random_peak)}</td>
      <td style="color:var(--muted)">${wealth(r.ceiling_now)}</td><td>${wealth(r.ceiling_peak)}</td>
      <td style="color:${tone[r.result]||'var(--ink)'}">${r.result}</td></tr>`).join('');
    betCard = `
      <div class="card col12">
        <h3><span class="ic" style="background:var(--violet)"></span>If you bet on each predictor, would you get rich?</h3>
        ${betRows ? `<div class="kpis">
          <div class="kpi"><div class="l">Bar for one predictor</div><div class="n">${E.single_bar}</div></div>
          <div class="kpi"><div class="l">Bets opened</div><div class="n">${E.bets}</div></div>
          <div class="kpi"><div class="l">Bar for all of them</div><div class="n">${E.bar}</div></div>
        </div>
        <table class="n2" style="margin-top:16px"><thead><tr><th>Predictor</th><th>Draws</th><th>vs random: now</th><th aria-label="vs random: highest">highest</th><th>vs ceiling: now</th><th aria-label="vs ceiling: highest">highest</th><th>Result</th></tr></thead><tbody>${betRows}</tbody></table>` : ''}
        <div class="note">${E.verdict} ${E.lone_note}</div>
        <div class="note">
          Each predictor starts with 1 unit and bets on itself before every draw. This is a statistical test,
          not money and not a way to play. Without skill the chance of ever reaching ${E.single_bar} is at most 5%,
          however often you look.${E.bets ? ` With ${E.bets} bets opened the bar is multiplied by their number,
          so the 5% holds for all of them together, per game and per line.` : ''} The random line can be beaten by
          knowing the fixed position law; only growth against the ceiling would be a real discovery.
        </div>
      </div>`;
  }

  let overfitCard = '';
  if(d.overfit && (d.overfit.rows||[]).length){
    const O = d.overfit;
    const rws = O.rows.map(x=>{
      const gap = x.train_score - x.test_score;
      const over = x.train_score > O.ceiling_score;
      return `<tr><td class="sc">${x.n_train}</td>
        <td class="sc" style="color:${over?'var(--hot)':'var(--muted)'}"><b>${x.train_score.toFixed(4)}</b></td>
        <td class="sc" style="color:var(--muted)">${x.test_score.toFixed(4)}</td>
        <td class="sc" style="color:var(--faint)">+${gap.toFixed(4)}</td></tr>`;
    }).join('');
    overfitCard = `
      <div class="card col12">
        <h3><span class="ic" style="background:var(--hot)"></span>Why "it worked on past draws" means nothing</h3>
        <div class="chartbox"><canvas id="over-${k}"></canvas></div>
        <table style="margin-top:12px"><thead><tr><th class="sc">Training draws</th><th class="sc">Score on them</th>
          <th class="sc">Score on unseen</th><th class="sc">Gap</th></tr></thead><tbody>${rws}</tbody></table>
        <div class="note">
          A ticket was optimised against N past draws, then scored on ${O.n_test} draws it never saw.
          With only 10 training draws it scores <b>${O.rows[0].train_score.toFixed(4)}</b> on them —
          ${(O.rows[0].train_score/O.ceiling_score).toFixed(1)}&times; the theoretical ceiling of
          ${O.ceiling_score.toFixed(4)}, which no genuine knowledge could ever pass — and then delivers
          <b>${O.rows[0].test_score.toFixed(4)}</b> on new draws, at or below a random ticket
          (${O.random_score.toFixed(4)}). As the training set grows the gap closes and the "discovered"
          ticket turns out to be the plain theoretical one. Overfitting is not a flaw of one algorithm;
          it is the ratio of freedom to evidence. Any backtest without held-out data can be made to look
          like this.
        </div>
      </div>`;
  }

  let evCard = '';
  if(d.ev && d.ev.tiers){
    const E = d.ev;
    const trows = E.tiers.map(t=>
      `<tr><td>${t.matches} of ${E.main_count}</td>
       <td class="sc" style="color:var(--muted)">1 in ${Math.round(t.one_in).toLocaleString()}</td>
       <td class="sc">${vnd(t.prize)}</td>
       <td class="sc" style="color:var(--faint)">${Math.round(t.contribution).toLocaleString()} VND</td></tr>`).join('');
    evCard = `
      <div class="card col12" id="${k}-check">
        <h3><span class="ic" style="background:var(--hot)"></span>What is your line actually worth?</h3>
        <div style="display:flex;gap:6px;flex-wrap:wrap;align-items:center;margin-bottom:10px">
          <span style="color:var(--muted);font-size:12px;margin-right:4px">Your ${E.main_count} numbers (1&ndash;${E.max_value}):</span>
          ${Array.from({length:E.main_count},(_,i)=>
            `<input id="ev-${k}-${i}" class="evin" type="number" inputmode="numeric" min="1" max="${E.max_value}" placeholder="?"
              aria-label="Number ${i+1} of ${E.main_count}" aria-describedby="ev-${k}-out">`).join('')}
          <button id="ev-${k}-pick" class="evbtn">Quick pick</button>
        </div>
        <div id="ev-${k}-out" role="status" style="font-size:12px;color:var(--muted);margin-bottom:12px">Type a line to check it.</div>
        <table class="n2"><thead><tr><th>Match</th><th class="sc">Chance</th><th class="sc">Prize</th><th class="sc">Adds to EV</th></tr></thead>
          <tbody>${trows}</tbody></table>
        <div class="kpis" style="margin-top:12px">
          <div class="kpi"><div class="l">Line costs</div><div class="n">${E.ticket_cost.toLocaleString()}</div></div>
          <div class="kpi"><div class="l">Expected return</div><div class="n">${Math.round(E.gross_ev).toLocaleString()}</div></div>
          <div class="kpi"><div class="l">Expected loss</div><div class="n" style="color:var(--hot)">${Math.round(E.net_ev).toLocaleString()}</div></div>
          <div class="kpi"><div class="l">Return</div><div class="n" style="color:var(--hot)">${E.return_pct.toFixed(1)}%</div></div>
        </div>
        <div class="note">
          Chance of winning <i>anything</i>: ${(100*E.p_any_prize).toFixed(2)}% (1 in ${(1/E.p_any_prize).toFixed(0)}).
          Notice what the table above does when you change your numbers: <b>nothing</b>. The probabilities depend only on
          how many numbers you pick from how many — never on which ones. All ${E.total_tickets.toLocaleString()} possible
          tickets carry the identical expected value of <b>${Math.round(E.net_ev).toLocaleString()} VND</b> per line.
          Every strategy on this page, mine included, is decoration on top of that one number.
        </div>
      </div>`;
  }

  let linesCard = '';
  if(d.portfolio){
    const L = d.portfolio;
    linesCard = `
      <div class="card col12">
        <h3><span class="ic" style="background:var(--hot)"></span>Does it matter how you spread several lines?</h3>
        <div style="display:flex;gap:8px;flex-wrap:wrap;align-items:center">
          <label for="lines-${k}-n" style="color:var(--muted);font-size:12px">Number of lines (1&ndash;${L.max_lines}):</label>
          <input id="lines-${k}-n" class="evin" type="number" inputmode="numeric" min="1" max="${L.max_lines}" step="1"
            value="${L.default_lines}" aria-describedby="lines-${k}-out">
        </div>
        <div id="lines-${k}-out" class="note" role="status"></div>
        <table class="n2" style="margin-top:16px"><thead><tr><th>Way</th><th>Expected loss</th><th>Chance of any prize</th><th>Winning lines when any wins</th></tr></thead>
          <tbody id="lines-${k}-rows"></tbody></table>
        <div class="note">${L.by_count[0].note}</div>
      </div>`;
  }

  let resCard = '';
  if(d.residual && d.residual.positions){
    const R2 = d.residual;
    const prow = R2.positions.map(p=>
      `<tr><td>Position ${p.position}</td>
       <td class="sc" style="color:var(--muted)">${p.chi2.toFixed(1)} / ${p.dof}</td>
       <td class="sc" style="color:${p.ok?'var(--mint)':'var(--gold)'}">${p.p.toFixed(4)}</td></tr>`).join('');
    resCard = `
      <div class="card col12">
        <h3><span class="ic" style="background:${R2.clean!==false?'var(--mint)':'var(--hot)'}"></span>Does "number K at position I" match theory?</h3>
        <div class="kpis">
          <div class="kpi"><div class="l">Cells beyond 2&sigma;</div><div class="n">${(100*R2.frac_gt2).toFixed(1)}%</div><div class="l">expect ~4.6%</div></div>
          <div class="kpi"><div class="l">Largest |z|</div><div class="n">${R2.max_abs_z.toFixed(2)}</div><div class="l">p = ${R2.max_z_p.toFixed(3)}</div></div>
          <div class="kpi"><div class="l">Mean z</div><div class="n">${R2.mean_z.toFixed(3)}</div><div class="l">expect ~0</div></div>
          <div class="kpi"><div class="l">Šidák p</div><div class="n">${R2.sidak_p.toFixed(3)}</div><div class="l">${R2.n_positions_failing}/6 raw hits</div></div>
        </div>
        <table style="margin-top:12px"><thead><tr><th>Position</th><th class="sc">&chi;&sup2; / dof</th><th class="sc">p</th></tr></thead><tbody>${prow}</tbody></table>
        <div class="note">
          Each cell of the number&times;position grid is compared with its exact theoretical rate as
          z = (observed &minus; expected)/sd, over ${R2.draws.toLocaleString()} draws. Numbers are binned so every
          &chi;&sup2; bin expects at least 5 — without that the test would look rigorous and mean nothing.
          ${R2.verdict}
        </div>
      </div>`;
  }

  const recent = d.recent.map(r=>`<tr>
      <td>${r.date}</td><td>#${r.id}</td>
      <td class="recent-nums">${r.main.map(pad).join(' ')}${r.bonus!=null?` <span class="b">| ${pad(r.bonus)}</span>`:''}</td>
    </tr>`).join('');

  p.innerHTML=`
    <div class="kpis">
      <div class="kpi"><div class="l">Draws on record</div><div class="n">${d.draws.toLocaleString()}</div></div>
      <div class="kpi"><div class="l">History since</div><div class="n small">${d.date_range[0]}</div></div>
      <div class="kpi"><div class="l">Latest draw</div><div class="n">#${d.latest.id}</div></div>
      <div class="kpi"><div class="l">Number pool</div><div class="n">1–${d.range.max}</div></div>
    </div>

    <nav class="secnav" aria-label="Sections">
      <a href="#${k}-next">Next draw</a>
      <a href="#${k}-record">Track record</a>
      <a href="#${k}-numbers">Numbers</a>
      <a href="#${k}-money">Money</a>
      <a href="#${k}-random">Is it random?</a>
      <a href="#${k}-check">Check a line</a>
      <a href="#${k}-recent">Recent draws</a>
    </nav>

    <div class="grid">
      <div class="card col12">
        <h3><span class="ic" style="background:var(--gold)"></span>Latest result · ${d.latest.date}</h3>
        ${balls(d.latest.main, d.latest.bonus)}
      </div>

      ${nextCard}

      ${mlCard}

      ${trendCard}

      ${histCard}

      <div class="card col8 fill" id="${k}-numbers">
        <h3><span class="ic" style="background:var(--cold)"></span>All-time frequency</h3>
        <div class="chartbox"><canvas id="chart-${k}"></canvas></div>
      </div>
      <div class="card col4">
        <h3><span class="ic" style="background:var(--mint)"></span>For-fun lines · next draw ${d.next_draw}</h3>
        <div class="pred">${predRows}</div>
      </div>

      <div class="card col12">
        <h3><span class="ic" style="background:var(--violet)"></span>Number heatmap — every number, shaded by how often it's drawn</h3>
        <div class="heat">${heat}</div>
        <div class="legend"><span>less</span><div class="bar"></div><span>more</span></div>
      </div>

      ${jointCard}

      <div class="card col4">
        <h3><span class="ic" style="background:var(--hot)"></span>Hot · last 30 draws</h3>
        <table class="rank"><tbody>${rowsTable(d.hot,'hot')}</tbody></table>
      </div>
      <div class="card col4">
        <h3><span class="ic" style="background:var(--cold)"></span>Cold · last 30 draws</h3>
        <table class="rank"><tbody>${rowsTable(d.cold,'cold')}</tbody></table>
      </div>
      <div class="card col4">
        <h3><span class="ic" style="background:var(--gold)"></span>Most overdue</h3>
        <table class="rank"><tbody>${rowsTable(d.overdue,'over','d')}</tbody></table>
      </div>

      ${jackCard}

      ${bankCard}

      ${randCard}

      ${properCard}

      ${resCard}

      ${ceilCard}

      ${betCard}

      ${indepCard}

      ${overfitCard}

      ${evCard}

      ${linesCard}

      <div class="card col12" id="${k}-recent">
        <h3><span class="ic" style="background:#fff"></span>Recent draws</h3>
        <table><thead><tr><th>Date</th><th>Draw</th><th>Numbers</th></tr></thead><tbody>${recent}</tbody></table>
      </div>
    </div>`;
  main.appendChild(p);
  p.querySelectorAll('.secnav a').forEach(a=>{ if(!p.querySelector(a.getAttribute('href'))) a.remove(); });
  p.querySelectorAll('table').forEach(t=>{
    const w=document.createElement('div');
    w.className='tscroll';
    t.before(w);
    w.appendChild(t);
    tableSizes.observe(w);
    tableSizes.observe(t);
  });
  wireEvCalc(k);
  wireLines(k);
});

function scrollerName(el){
  const title = [...el.closest('.card').querySelectorAll('h3')]
    .filter(h=>h.compareDocumentPosition(el) & Node.DOCUMENT_POSITION_FOLLOWING).pop();
  const draw = el.closest('.hdraw');
  return title.textContent.trim() + (draw ? ` · ${draw.querySelector('.hdate').textContent}` : '');
}
function markScrollers(){
  document.querySelectorAll('.panel.active .tscroll, .panel.active .hscroll').forEach(el=>{
    if(el.scrollWidth>el.clientWidth || el.scrollHeight>el.clientHeight){
      el.tabIndex=0;
      el.setAttribute('role','region');
      el.setAttribute('aria-label', scrollerName(el));
    } else {
      ['tabindex','role','aria-label'].forEach(a=>el.removeAttribute(a));
    }
  });
}

// Interactive line checker. Validates the entry, then reports the same expected
// value no matter what was typed — which is the entire point of the exercise.
function wireEvCalc(k){
  const d = DATA[k]; if(!d.ev) return;
  const E = d.ev, N = E.max_value, K = E.main_count;
  const out = document.getElementById('ev-'+k+'-out');
  const boxes = Array.from({length:K},(_,i)=>document.getElementById('ev-'+k+'-'+i));
  if(!out || boxes.some(b=>!b)) return;

  function check(){
    const raw = boxes.map(b=>b.value.trim()).filter(v=>v!=='');
    if(raw.length < K){
      out.style.color='var(--muted)';
      out.textContent = `Enter ${K-raw.length} more number${K-raw.length>1?'s':''} to check a line.`;
      return;
    }
    const nums = raw.map(Number);
    if(nums.some(n=>!Number.isInteger(n) || n<1 || n>N)){
      out.style.color='var(--hot)';
      out.textContent = `Numbers must be whole, between 1 and ${N}.`;
      return;
    }
    if(new Set(nums).size !== K){
      out.style.color='var(--hot)';
      out.textContent = 'Numbers must all be different.';
      return;
    }
    const line = nums.slice().sort((a,b)=>a-b);
    out.style.color='var(--muted)';
    out.innerHTML = `Your line <b style="color:var(--gold)">${line.map(pad).join(' · ')}</b> — `
      + `expected value <b style="color:var(--hot)">${Math.round(E.net_ev).toLocaleString()} VND</b> per draw. `
      + `Exactly the same as every other line. Try changing a number.`;
  }

  boxes.forEach(b=>b.addEventListener('input', check));
  const pick = document.getElementById('ev-'+k+'-pick');
  if(pick) pick.addEventListener('click', ()=>{
    const pool = Array.from({length:N},(_,i)=>i+1);
    for(let i=pool.length-1;i>0;i--){ const j=Math.floor(Math.random()*(i+1)); [pool[i],pool[j]]=[pool[j],pool[i]]; }
    pool.slice(0,K).sort((a,b)=>a-b).forEach((v,i)=>{ boxes[i].value = v; });
    check();
  });
}

function wireLines(k){
  const L = DATA[k].portfolio; if(!L) return;
  const box = document.getElementById(`lines-${k}-n`);
  const out = document.getElementById(`lines-${k}-out`);
  const rows = document.getElementById(`lines-${k}-rows`);
  if(!box || !out || !rows) return;
  let shown = L.default_lines;

  function show(){
    const raw = box.value.trim();
    const n = Number(raw);
    const empty = raw === '' && !box.validity.badInput;
    const valid = raw !== '' && Number.isInteger(n) && n >= 1 && n <= L.max_lines;
    box.removeAttribute('aria-invalid');
    out.style.color = '';
    if(empty){
      out.textContent = `Enter a number of lines, 1 to ${L.max_lines}.`;
      return;
    }
    if(!valid){
      box.setAttribute('aria-invalid', 'true');
      out.style.color = 'var(--hot)';
      out.textContent = `Enter a whole number from 1 to ${L.max_lines}. Still showing ${shown} line${shown>1?'s':''}.`;
      return;
    }
    shown = n;
    const c = L.by_count[n-1];
    out.textContent = c.verdict;
    rows.innerHTML = c.ways.map(r=>`<tr>
      <td class="betname">${r.name}<div style="color:var(--muted)">${r.detail}</div></td>
      <td class="sc" style="color:var(--hot);white-space:nowrap">${Math.round(-r.net_ev).toLocaleString('en-US')} VND</td>
      <td class="sc">${(100*r.p_any).toFixed(3)}%</td>
      <td class="sc">${r.winning_lines.toFixed(2)}</td></tr>`).join('');
  }

  box.addEventListener('input', show);
  show();
}

function drawChart(k){
  const d=DATA[k];
  if(!d.draws||charts[k]||!window.Chart) return;
  const ctx=document.getElementById('chart-'+k); if(!ctx) return;
  const avg=d.freq_values.reduce((a,b)=>a+b,0)/d.freq_values.length;
  const g=ctx.getContext('2d').createLinearGradient(0,0,0,260);
  g.addColorStop(0,'rgba(247,201,72,.95)'); g.addColorStop(1,'rgba(255,159,28,.35)');
  const gcold=ctx.getContext('2d').createLinearGradient(0,0,0,260);
  gcold.addColorStop(0,'rgba(77,166,255,.8)'); gcold.addColorStop(1,'rgba(77,166,255,.2)');
  charts[k]=new Chart(ctx,{type:'bar',
    data:{labels:d.freq_labels, datasets:[{data:d.freq_values, borderRadius:5, borderSkipped:false,
      backgroundColor:d.freq_values.map(v=> v>=avg? g : gcold)}]},
    options:{maintainAspectRatio:false, plugins:{legend:{display:false},
      tooltip:{callbacks:{title:it=>'Number '+it[0].label, label:it=>it.raw+' times'}}},
      scales:{x:{ticks:{color:'#8592b0',autoSkip:true,maxTicksLimit:28,font:{size:12}},grid:{display:false}},
        y:{ticks:{color:'#8592b0'},grid:{color:'rgba(255,255,255,.06)'}}}}});
}
const bankColors={random:'#4da6ff',hot:'#ff5d6c',cold:'#37e0a6',overdue:'#f7c948',balanced:'#9b6dff'};
function drawBankroll(k){
  const d=DATA[k], b=d.bankroll;
  if(!b||!b.draws||charts['bank-'+k]||!window.Chart) return;
  const ctx=document.getElementById('bank-'+k); if(!ctx) return;
  const ds=Object.entries(b.chart.series).map(([s,arr])=>({
    label:s, data:arr.map(v=>v/1e6), borderColor:bankColors[s]||'#8b97ad',
    backgroundColor:'transparent', borderWidth:2, pointRadius:0, tension:.15}));
  charts['bank-'+k]=new Chart(ctx,{type:'line',
    data:{labels:b.chart.labels, datasets:ds},
    options:{maintainAspectRatio:false,
      plugins:{legend:{labels:{color:'#93a0bd',boxWidth:12,font:{size:12}}},
        tooltip:{callbacks:{label:it=>it.dataset.label+': '+it.raw.toFixed(1)+'M VND'}}},
      scales:{x:{ticks:{color:'#8592b0',autoSkip:true,maxTicksLimit:8,font:{size:12}},grid:{display:false}},
        y:{ticks:{color:'#8592b0',callback:v=>v+'M'},grid:{color:'rgba(255,255,255,.06)'},
           title:{display:true,text:'cumulative VND',color:'#8592b0',font:{size:12}}}}}});
}
const trendColors={consensus:'#f7c948',model:'#9b6dff',fun:'#4da6ff',best:'#8592b0'};
const trendRole = m => m==='consensus' ? 'consensus' : (m.startsWith('fun-') ? 'fun' : 'model');
function fromTenth(values){
  let seen=0;
  return values.map(v=> v!=null && ++seen>=10 ? v : null);
}
function drawTrend(k){
  const d=DATA[k], t=d.ml&&d.ml.trend;
  if(!t||!(t.labels||[]).length||charts['trend-'+k]||!window.Chart) return;
  const ctx=document.getElementById('trend-'+k); if(!ctx) return;
  const base=(d.ml.pos_baseline_score)||0;
  const ds=Object.entries(t.series).map(([m,arr])=>({
    label:m, data:fromTenth(arr), borderColor:trendColors[trendRole(m)],
    backgroundColor:'transparent', borderWidth: m==='consensus'?3:1.5, order: m==='consensus'?0:1,
    pointRadius:0, tension:.2, spanGaps:true}));
  ds.push({label:'best possible', data:t.labels.map(()=>base), borderColor:trendColors.best,
    borderDash:[5,5], borderWidth:1, pointRadius:0});
  charts['trend-'+k]=new Chart(ctx,{type:'line',
    data:{labels:t.labels, datasets:ds},
    options:{maintainAspectRatio:false,
      interaction:{mode:'nearest', intersect:false},
      plugins:{legend:{display:false},
        tooltip:{callbacks:{label:it=>it.dataset.label+': '+(it.raw==null?'-':it.raw.toFixed(3))}}},
      scales:{x:{ticks:{color:'#8592b0',autoSkip:true,maxTicksLimit:8,font:{size:12}},grid:{display:false}},
        y:{ticks:{color:'#8592b0'},grid:{color:'rgba(255,255,255,.06)'},title:{display:true,text:'running k/6',color:'#8592b0',font:{size:12}}}}}});
}
function drawOverfit(k){
  const d=DATA[k], o=d.overfit;
  if(!o||!(o.rows||[]).length||charts['over-'+k]||!window.Chart) return;
  const ctx=document.getElementById('over-'+k); if(!ctx) return;
  const labels=o.rows.map(r=>r.n_train);
  charts['over-'+k]=new Chart(ctx,{type:'line',
    data:{labels, datasets:[
      {label:'score on training draws', data:o.rows.map(r=>r.train_score),
       borderColor:'#ff5d6c', backgroundColor:'transparent', borderWidth:2.5,
       pointRadius:3, tension:.2},
      {label:'score on unseen draws', data:o.rows.map(r=>r.test_score),
       borderColor:'#37e0a6', backgroundColor:'transparent', borderWidth:2.5,
       pointRadius:3, tension:.2},
      {label:'theoretical ceiling', data:labels.map(()=>o.ceiling_score),
       borderColor:'#f7c948', borderDash:[5,5], borderWidth:1.5, pointRadius:0},
      {label:'random ticket', data:labels.map(()=>o.random_score),
       borderColor:'#8592b0', borderDash:[3,3], borderWidth:1, pointRadius:0}]},
    options:{maintainAspectRatio:false,
      plugins:{legend:{labels:{color:'#93a0bd',boxWidth:12,font:{size:12}}},
        tooltip:{callbacks:{title:it=>it[0].label+' training draws',
          label:it=>it.dataset.label+': '+it.raw.toFixed(4)}}},
      scales:{x:{ticks:{color:'#8592b0',font:{size:12}},grid:{display:false},
          title:{display:true,text:'training draws',color:'#8592b0',font:{size:12}}},
        y:{ticks:{color:'#8592b0'},grid:{color:'rgba(255,255,255,.06)'},
           title:{display:true,text:'k/6 score',color:'#8592b0',font:{size:12}}}}}});
}
function activate(k){
  document.querySelectorAll('.tab').forEach((t,i)=>{
    t.classList.toggle('active',keys[i]===k);
    t.setAttribute('aria-pressed', String(keys[i]===k));
  });
  document.querySelectorAll('.panel').forEach(p=>p.classList.toggle('active',p.id==='panel-'+k));
  drawChart(k); drawBankroll(k); drawTrend(k); drawOverfit(k);
}
window.addEventListener('load',()=>{drawChart(keys[0]); drawBankroll(keys[0]); drawTrend(keys[0]); drawOverfit(keys[0]);});
</script>
</body>
</html>
"""


def build(output_path=None) -> str:
    scorecard = load_scorecard()
    payload = {name: _product_payload(name, scorecard) for name in PRODUCTS}
    favicon = "data:image/svg+xml;base64," + base64.b64encode(
        LOGO_SVG.encode("utf-8")).decode("ascii")
    html = (HTML_TEMPLATE
            .replace("__DATA__", json.dumps(payload, ensure_ascii=False))
            .replace("__GENERATED__",
                     datetime.now(VN_TZ).strftime("%Y-%m-%d %H:%M") + " (Vietnam time)")
            .replace("__FAVICON__", favicon)
            .replace("__LOGO__", LOGO_SVG))
    out = output_path or (REPORTS_DIR / "dashboard.html")
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(html)
    return str(out)


if __name__ == "__main__":
    print("wrote", build())
