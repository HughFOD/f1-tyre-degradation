"""Builds the project page, docs/index.html, from the files in output/. GitHub Pages serves docs/.
Everything the page shows is computed by run.py and experiments.py; nothing here is typed in by hand
except the explanatory text."""
import json

import pandas as pd

from . import forecast, undercut
from .data import ROOT

OUT = ROOT / "output"
DOCS = ROOT / "docs"
REPO = "https://github.com/HughFOD/f1-tyre-degradation"
SITE = "https://hughod.com/f1-tyre-degradation/"


PLACES = {"Abu Dhabi": "Abu Dhabi", "Australian": "Australia", "Austrian": "Austria", "Azerbaijan": "Baku",
          "Bahrain": "Bahrain", "Belgian": "Spa", "British": "Silverstone", "Canadian": "Montreal",
          "Chinese": "Shanghai", "Dutch": "Zandvoort", "Emilia Romagna": "Imola", "Hungarian": "Hungary",
          "Italian": "Monza", "Japanese": "Suzuka", "Las Vegas": "Las Vegas", "Mexico City": "Mexico City",
          "Miami": "Miami", "Monaco": "Monaco", "Qatar": "Qatar", "Saudi Arabian": "Jeddah",
          "Singapore": "Singapore", "Spanish": "Barcelona", "São Paulo": "São Paulo", "United States": "Austin",
          "Portuguese": "Portimão", "French": "Paul Ricard", "Russian": "Sochi", "Turkish": "Istanbul"}


def _track_label(race: str, year: int) -> str:
    t = forecast.track(race, year)
    if t in ("Sepang", "Madrid"):
        return {"Sepang": "Sepang", "Madrid": "Madrid"}[t]
    short = t.replace(" Grand Prix", "")
    return PLACES.get(short, short)


def explorer_data() -> list:
    """The latest dry race at each track in the test seasons: forecast and actual wear, Pirelli's
    compounds, and the three pit plans."""
    e = pd.read_csv(OUT / "strategy_holdout.csv")
    has_alt = e["plan_without_softs"].notna()
    alloc = pd.read_csv(ROOT / "data" / "compounds.csv")
    e["track"] = [_track_label(r, y) for r, y in zip(e["race"], e["year"])]
    e = e.sort_values(["year", "race_id"]).groupby("track").tail(1)
    out = []
    e["round"] = e["race_id"].str.split("-").str[-1].astype(int)
    for _, r in e.sort_values("round").iterrows():      # calendar order, by each track's latest race
        a = alloc[(alloc["year"] == r["year"]) & (alloc["race"] == r["race"])]
        out.append({
            "track": r["track"], "race": r["race"], "year": int(r["year"]), "laps": int(r["laps"]),
            "pit_loss": float(r["pit_loss"]), "safety_car": bool(r["sc_share"] > 0),
            "forecast": json.loads(r["forecast_params"]), "actual": json.loads(r["actual_params"]),
            "clean_laps": json.loads(r["clean_laps"]),
            "pirelli": ({"SOFT": a.iloc[0]["soft"], "MEDIUM": a.iloc[0]["medium"], "HARD": a.iloc[0]["hard"]}
                        if len(a) else None),
            "plans": {"model": r["plan"], "hindsight": r["hindsight_plan"], "winner": r["winner_plan"]},
            "no_softs": ({"plan": r["plan_without_softs"], "slower_by": round(float(r["softs_faster_by"]), 1)}
                         if has_alt[r.name] else None),
            "plan_cost": round(float(r["plan_cost"]), 1),
        })
    return out


def stats() -> dict:
    s = json.loads((OUT / "summary.json").read_text())
    x = json.loads((OUT / "experiments.json").read_text())
    w = pd.read_csv(OUT / "stint_forecasts_holdout.csv")
    err = {f: float(((w[f] - w["slope"]).abs() * 19).mean())
           for f in ("fuel_only", "typical", "track_history", "weekend", "hindsight")}
    st = s["strategy_holdout"]
    return {"err": err, "floor": s["noise_floor_holdout"]["unpredictable part, s per 20 laps (all pairs)"],
            "stints": int(len(w)), "ranges": s["ranges_holdout"], "strategy": st, "replay": s["replay_holdout"],
            "practice": s["practice_value_holdout"], "sc_window": s.get("settings", {}).get("safety-car window (laps)", 6),
            "rubber": x["Pirelli compound choices"]["median s lost after 20 laps, by rubber"],
            "races": int(pd.read_csv(OUT / "wear_by_race.csv")["race_id"].nunique()),
            "long_runs": int(len(pd.read_csv(OUT / "long_runs.csv")))}


CSS = r"""
:root{--asphalt:#24282c;--kerb:#2f3439;--line:#434a51;--chalk:#eceeea;--dust:#a3aab1;
--soft:#ee3b2b;--medium:#f4c430;--hard:#f2f3ef;--model:#7cc3ef;
--wide:"Archivo",system-ui,sans-serif}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--asphalt);color:var(--chalk);font:400 17px/1.6 var(--wide);font-stretch:100%}
a{color:var(--chalk);text-decoration-color:var(--dust);text-underline-offset:3px}
a:hover{text-decoration-color:var(--chalk)}
:focus-visible{outline:2px solid var(--medium);outline-offset:3px;border-radius:2px}
.wrap{max-width:1080px;margin:0 auto;padding:0 24px}
.read{max-width:66ch}
header.top{display:flex;flex-wrap:wrap;justify-content:space-between;gap:6px 24px;align-items:baseline;padding:22px 0 0;color:var(--dust);font-size:.92rem}
header.top a{color:var(--dust)}
h1,h2,h3{font-stretch:125%;font-weight:800;line-height:1.02;letter-spacing:-.01em;margin:0}
h1{font-size:clamp(2.4rem,6.2vw,4.6rem);margin:0 0 18px;max-width:13em}
.kicker{margin:56px 0 12px;color:var(--dust);font-size:1.05rem}
.facts.hero{margin:0 0 20px}
.trackselect{display:none;margin:0 0 16px}
.trackselect select{font:600 1rem var(--wide);color:var(--chalk);background:var(--kerb);border:1px solid var(--line);border-radius:4px;padding:8px 10px;margin-left:8px}
@media (max-width:600px){.tracks{display:none}.trackselect{display:block}.chart text{font-size:16px}}
details.more summary{cursor:pointer;color:var(--dust);margin:14px 0}
.latest{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:40px;margin:22px 0 0}
.latest h3{font-size:1.2rem;margin:0 0 12px}
table.small{font-size:.9rem;margin:18px 0 8px}
table.small th{width:auto}
h2{font-size:clamp(1.6rem,3.4vw,2.4rem);margin:0 0 14px}
h3{font-size:1.15rem;margin:0 0 6px}
.lede{font-size:1.2rem;color:var(--dust);margin:0 0 36px;max-width:40em}
p{margin:0 0 1em}
section{padding:96px 0 0}
.muted{color:var(--dust)}
.num{font-variant-numeric:tabular-nums;font-stretch:112%;font-weight:700}

/* explorer */
.explorer{display:grid;grid-template-columns:minmax(0,1fr) 300px;gap:28px;align-items:start}
@media (max-width:860px){.explorer{grid-template-columns:1fr}}
.tracks{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 18px}
.tracks button{font:600 .88rem var(--wide);font-stretch:110%;color:var(--dust);background:transparent;border:1px solid var(--line);
border-radius:999px;padding:5px 12px;cursor:pointer}
.tracks button[aria-pressed=true]{color:var(--asphalt);background:var(--chalk);border-color:var(--chalk)}
.tracks button:hover{color:var(--chalk);border-color:var(--dust)}
.tracks button[aria-pressed=true]:hover{color:var(--asphalt)}
.chart{width:100%;height:auto;display:block}
.chart text{fill:var(--dust);font:500 13px var(--wide)}
.chart .grid{stroke:var(--line);stroke-width:1}
.legend{display:flex;flex-wrap:wrap;gap:16px;margin:10px 0 0;font-size:.9rem;color:var(--dust)}
.legend i{display:inline-block;width:22px;height:0;border-top:3px solid var(--dust);vertical-align:middle;margin-right:6px}
.legend i.dash{border-top-style:dashed}
.side h3{font-size:1.5rem}
.side .pirelli{display:flex;gap:6px;margin:12px 0 18px}
.tyre{display:inline-flex;align-items:center;justify-content:center;width:52px;height:52px;border-radius:50%;
border:7px solid;font:800 .85rem var(--wide);font-stretch:112%;background:#16191c;color:var(--chalk)}
.plans{margin:6px 0 0}
.plan{margin:0 0 14px}
.plan .who{display:flex;justify-content:space-between;font-size:.9rem;color:var(--dust);margin:0 0 4px}
.bar{display:flex;height:18px;border-radius:3px;overflow:hidden;background:var(--kerb)}
.bar span{display:block;height:100%;border-right:2px solid var(--asphalt)}
.bar span:last-child{border-right:0}
.note{font-size:.92rem;color:var(--dust)}

/* story charts */
.bars{width:100%;max-width:760px;height:auto;display:block;margin:8px 0 6px}
.bars text{fill:var(--chalk);font:500 14px var(--wide)}
.bars .lab{fill:var(--dust)}
.facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:28px;margin:26px 0 0}
.fact .big{font-size:2.6rem;line-height:1;font-stretch:125%;font-weight:800;margin:0 0 8px;font-variant-numeric:tabular-nums}
.fact p{color:var(--dust);margin:0}
table{border-collapse:collapse;width:100%;max-width:900px;font-size:.96rem}
td,th{padding:12px 14px 12px 0;border-top:1px solid var(--line);vertical-align:top;text-align:left}
th{font-weight:700;width:34%}
td.kept{color:var(--chalk)}td{color:var(--dust)}
.verdict{display:inline-block;font-weight:700;color:var(--chalk);margin-right:6px}
footer{margin:110px 0 48px;padding-top:18px;border-top:1px solid var(--line);color:var(--dust);font-size:.92rem}
@media (prefers-reduced-motion:no-preference){.chart path.curve{transition:d .5s ease}}
"""


JS = r"""
const DATA = __DATA__;
const COL = {SOFT:'var(--soft)', MEDIUM:'var(--medium)', HARD:'var(--hard)'};
const COMP = ['SOFT','MEDIUM','HARD'];
const AGE = 40;

function loss(p, c, a){ return p['wear_'+c]*a + p['curve_'+c]*a*a/100; }
function curve(p, c){
  // wear never goes down with age (same rule the pit-plan search uses)
  let out=[], m=0;
  for(let a=0;a<=AGE;a++){ m=Math.max(m, loss(p,c,a), 0); out.push([a,m]); }
  return out;
}
function el(tag, attrs, parent){
  const e=document.createElementNS('http://www.w3.org/2000/svg',tag);
  for(const k in attrs) e.setAttribute(k, attrs[k]); if(parent) parent.appendChild(e); return e;
}
function draw(t){
  const svg=document.getElementById('curves'); svg.innerHTML='';
  const W=Math.max(300, Math.round(svg.parentNode.clientWidth||720)), H=W<560?Math.round(W*0.78):380, L=46,R=12,T=14,B=44;
  svg.setAttribute('viewBox',`0 0 ${W} ${H}`);
  const series=[];
  for(const c of COMP){
    series.push({c, kind:'forecast', pts:curve(t.forecast,c)});
    if(t.clean_laps[c]>=100) series.push({c, kind:'actual', pts:curve(t.actual,c)});
  }
  let ymax=Math.max(2, ...series.flatMap(s=>s.pts.map(p=>p[1])));
  ymax=Math.min(Math.ceil(ymax), 8);
  const x=a=>L+(W-L-R)*a/AGE, y=v=>T+(H-T-B)*(1-Math.min(v,ymax)/ymax);
  for(let v=0; v<=ymax; v++){
    el('line',{x1:L,x2:W-R,y1:y(v),y2:y(v),class:'grid'},svg);
    el('text',{x:L-10,y:y(v)+4,'text-anchor':'end'},svg).textContent=v+' s';
  }
  for(let a=0;a<=AGE;a+=10) el('text',{x:x(a),y:H-B+22,'text-anchor':'middle'},svg).textContent=a;
  el('text',{x:(L+W-R)/2,y:H-6,'text-anchor':'middle'},svg).textContent='Laps on the tyre';
  for(const s of series){
    const d=s.pts.map((p,i)=>(i?'L':'M')+x(p[0]).toFixed(1)+','+y(p[1]).toFixed(1)).join('');
    el('path',{d, fill:'none', stroke:COL[s.c], 'stroke-width':s.kind==='actual'?3.2:2,
      'stroke-dasharray':s.kind==='forecast'?'7 6':'', class:'curve', opacity:s.kind==='forecast'?0.85:1},svg);
  }
  svg.setAttribute('aria-label', `Time lost to tyre wear at ${t.track} ${t.year}: forecast and actual, by compound`);
}
function bar(plan, laps){
  const wrap=document.createElement('div'); wrap.className='bar';
  for(const part of plan.split(' > ')){
    const c={S:'SOFT',M:'MEDIUM',H:'HARD'}[part[0]], n=+part.slice(1);
    const s=document.createElement('span'); s.style.width=(100*n/laps)+'%'; s.style.background=COL[c];
    s.title=`${c.toLowerCase()} for ${n} laps`; wrap.appendChild(s);
  }
  return wrap;
}
function words(plan){
  const parts=plan.split(' > ').map(p=>({S:'soft',M:'medium',H:'hard'}[p[0]])+' '+p.slice(1));
  const stops=parts.length-1;
  return `${stops} stop${stops===1?'':'s'}: `+parts.join(', ');
}
function side(t){
  const s=document.getElementById('side');
  const tyres = t.pirelli ? COMP.map(c=>`<span class="tyre" style="border-color:${COL[c]}" title="${c.toLowerCase()} was ${t.pirelli[c]}">${t.pirelli[c]}</span>`).join('') : '';
  s.innerHTML = `<h3>${t.track} ${t.year}</h3>
    <p class="note">${t.laps} laps. A green-flag pit stop cost ${t.pit_loss.toFixed(0)} s${t.safety_car?'; there was a safety car or VSC':''}.</p>
    ${t.pirelli?`<div class="pirelli" aria-label="Pirelli compounds">${tyres}</div>`:''}
    <div class="plans"></div>
    <p class="note">Scored on how the tyres actually wore that day, the model's plan was ${t.plan_cost.toFixed(1)} s slower than the best plan in hindsight.</p>`;
  const box=s.querySelector('.plans');
  const rows=[['Model, before the race',t.plans.model],['Best plan in hindsight',t.plans.hindsight],['What the winner did',t.plans.winner]];
  if(t.no_softs) rows.splice(1,0,[`Without softs, ${t.no_softs.slower_by.toFixed(1)} s slower by the forecast`,t.no_softs.plan]);
  for(const [label,plan] of rows){
    const d=document.createElement('div'); d.className='plan';
    d.innerHTML=`<div class="who"><span>${label}</span><span>${words(plan)}</span></div>`;
    d.appendChild(bar(plan, t.laps)); box.appendChild(d);
  }
}
function pick(i){
  current=i;
  document.querySelectorAll('.tracks button').forEach((b,j)=>b.setAttribute('aria-pressed', i===j));
  sel.value=String(i);
  draw(DATA[i]); side(DATA[i]);
}
const nav=document.querySelector('.tracks');
DATA.forEach((t,i)=>{ const b=document.createElement('button'); b.type='button'; b.textContent=t.track;
  b.addEventListener('click',()=>pick(i)); nav.appendChild(b); });
const sel=document.getElementById('trackselect');
DATA.forEach((t,i)=>{ const o=document.createElement('option'); o.value=String(i); o.textContent=`${t.track} ${t.year}`; sel.appendChild(o); });
sel.addEventListener('change',()=>pick(+sel.value));
// start on the most recent race (the list is in calendar order, so the last one of the latest season)
const newest=Math.max(...DATA.map(t=>t.year));
let current=DATA.map(t=>t.year).lastIndexOf(newest);
pick(current);
let rt; window.addEventListener('resize',()=>{clearTimeout(rt); rt=setTimeout(()=>draw(DATA[current]),150);});
"""


def _error_bars(st: dict) -> str:
    rows = [("Ignore tyre wear", st["err"]["fuel_only"], "var(--line)"),
            ("Assume a typical race", st["err"]["typical"], "var(--line)"),
            ("This track's history", st["err"]["track_history"], "var(--dust)"),
            ("+ this weekend's practice", st["err"]["weekend"], "var(--model)"),
            ("Hindsight: fitted on the race itself", st["err"]["hindsight"], "#5b636b")]
    W, L, rowh, mx = 760, 300, 46, 1.6
    xs = lambda v: L + (W - L - 70) * v / mx
    out = [f'<svg class="bars" viewBox="0 0 {W} {rowh * len(rows) + 40}" role="img" '
           f'aria-label="Forecast error per 20-lap stint by method">']
    for i, (lab, v, col) in enumerate(rows):
        yy = i * rowh + 10
        out.append(f'<text class="lab" x="0" y="{yy + 20}">{lab}</text>'
                   f'<rect x="{L}" y="{yy + 4}" width="{xs(v) - L:.1f}" height="24" fill="{col}" rx="2"/>'
                   f'<text x="{xs(v) + 8:.1f}" y="{yy + 21}" class="num">{v:.2f} s</text>')
    fx = xs(st["floor"])
    h = rowh * len(rows) + 10
    out.append(f'<line x1="{fx:.1f}" x2="{fx:.1f}" y1="4" y2="{h}" stroke="var(--soft)" stroke-dasharray="4 4"/>'
               f'<text x="{fx + 6:.1f}" y="{h + 22}" fill="var(--soft)" style="fill:var(--soft)">'
               f'{st["floor"]:.2f} s: even matched stints differ this much</text></svg>')
    return "".join(out)


def _ci_words(x: dict, unit: str = "places") -> str:
    """'0.36 places better (95% interval +0.05 to +0.69)', positive meaning better."""
    e, (lo, hi) = x["estimate"], x["95% interval"]
    way = "better" if e >= 0 else "worse"
    sure = "" if lo > 0 or hi < 0 else ", not clearly different from zero"
    size = "no difference on average" if abs(e) < 0.005 else f"{abs(e):.2f} {unit} {way}"
    return f"{size} (95% interval {lo:+.2f} to {hi:+.2f}{sure})"


COLOUR = {"S": "var(--soft)", "M": "var(--medium)", "H": "var(--hard)"}
NAME = {"SOFT": "Soft", "MEDIUM": "Medium", "HARD": "Hard"}
NAME_LETTER = {"S": "soft", "M": "medium", "H": "hard"}


def _plan_bar(stints: list, total: int) -> str:
    """stints: [('S', 14), ('M', 20)] drawn as one bar, each stint as long as its share of the race."""
    spans = "".join(f'<span style="width:{100 * n / total:.2f}%;background:{COLOUR[c]}"></span>' for c, n in stints)
    return f'<div class="bar" aria-hidden="true">{spans}</div>'


def _parse(plan: str) -> list:
    return [(p.strip()[0], int(p.strip()[1:])) for p in plan.split(">")]


def latest_forecast() -> dict | None:
    """The newest live forecast in forecasts/<year>/<round>-<race>.json, if there is one."""
    files = sorted((ROOT / "forecasts").glob("*/*.json"), key=lambda p: (p.parent.name, p.name))
    if not files:
        return None
    f = json.loads(files[-1].read_text())
    f["file"] = files[-1].relative_to(ROOT).as_posix()
    return f


def latest_section() -> str:
    f = latest_forecast()
    if f is None:
        return ""
    made = pd.Timestamp(f["made_at_utc"]).strftime("%a %-d %b %Y, %H:%M UTC")
    plan = [(x.split()[0][0], int(x.split()[1])) for x in f["plan"]["stints"]]
    total = sum(n for _, n in plan)
    wear = ""
    for k, v in f["tyres"].items():
        r, t = v["80% range"], v["20-lap stint trend (s/lap)"]
        # the range as how far the stint could differ from the forecast over 20 laps
        rng = "" if not r else f"{abs(20 * (r[0] - t)):.1f} s less to {20 * (r[1] - t):.1f} s more"
        wear += (f'<tr><th scope="row">{NAME[k]}</th><td>{v["time lost to wear after 10 / 20 / 30 laps (s)"][1]:.2f} s</td>'
                 f'<td>{rng}</td></tr>')
    link = f'<a href="{REPO}/blob/main/{f["file"]}">the forecast file</a>'
    plan_words = " then ".join(f"{NAME_LETTER[c]} for {n} laps" for c, n in plan)
    alt = [(x.split()[0][0], int(x.split()[1])) for x in f["plan"].get("best plan without softs", [])]
    alt_html = "" if not alt else (
        f'<p class="note" style="margin-top:14px">Best plan without softs, {f["plan"]["slower without softs by (s)"]:.1f} s slower over the race: '
        f'{" then ".join(f"{NAME_LETTER[c]} for {n} laps" for c, n in alt)}.</p>{_plan_bar(alt, total)}')
    head = f"""
<section id="latest">
<div class="read">
<h2>Latest forecast: {f["race"]} {f["year"]}</h2>
<p>Made {made}, after the last practice session and before the race, and saved to GitHub so the time can't be changed
afterwards ({link}). It uses {f["uses"]["races before this one"]} earlier races and {f["uses"]["practice long runs this weekend"]}
long runs from that weekend's practice.</p>
</div>
<div class="latest">
<div>
<h3>The forecast</h3>
<p class="note">Pit plan: {plan_words}. If a safety car is out near the stop, stop then.</p>
{_plan_bar(plan, total)}
{alt_html}
<table class="small"><tr><th scope="col">Tyre</th><th scope="col">Time lost after 20 laps</th><th scope="col">Could differ by (80% range)</th></tr>{wear}</table>
</div>"""
    after = f.get("after the race")
    if not after:
        return head + """
<div><h3>What happened</h3><p class="note">The race hasn't been scored yet. The score appears here after the flag.</p></div>
</div>
</section>"""
    rows = ""
    for k, v in after["stints"].items():
        share = v["share inside 80% range"]
        typ = v.get("median absolute miss over 20 laps (s)", abs(v["median miss over 20 laps (s)"]))
        rows += (f'<tr><th scope="row">{NAME[k]}</th><td>{v["count"]}</td><td>{typ:.2f} s</td>'
                 f'<td>{"" if share is None else f"{100 * share:.0f}%"}</td></tr>')
    top = after.get("top 10 plans", [])
    n = sum(v["count"] for v in after["stints"].values())
    inside = sum(v["count"] * (v["share inside 80% range"] or 0) for v in after["stints"].values())
    verdict = f"<p><b>Tyre wear:</b> {inside:.0f} of {n} clean stints finished inside their 80% ranges.</p>"
    if top:
        tp = [_parse(t["plan"]) for t in top]
        stops = [len(p) - 1 for p in tp]
        want = len(plan) - 1
        same_stops = sum(x == want for x in stops)
        others = sorted({x for x in stops if x != want})
        times = lambda k: {1: "once", 2: "twice"}.get(k, f"{k} times")
        stop_text = (f"{same_stops} of the top {len(tp)} stopped {times(want)}, as forecast"
                     + (f"; the rest stopped {' or '.join(times(k) for k in others)}" if others else "") + ".")
        tyre_text = ""
        if len(plan) > 1:
            second = [p[1][0] for p in tp if len(p) > 1]
            fc = NAME_LETTER[plan[1][0]]
            hit = sum(x == plan[1][0] for x in second)
            used = " and ".join(sorted({NAME_LETTER[x] + "s" for x in second if x != plan[1][0]}))
            if hit == len(second):
                tyre_text = f" All of them used {fc}s for the second stint, as forecast."
            elif hit == 0:
                tyre_text = f" The forecast said {fc}s for the second stint, but all of them used {used}."
            else:
                tyre_text = f" The forecast said {fc}s for the second stint: {hit} of {len(second)} used them, the others {used}."
        verdict += f"<p><b>Pit plan:</b> {stop_text}{tyre_text}</p>"
    verdict += '<p class="note">One race proves little. Each new race is added here, forecast before and scored after.</p>'
    plans = "".join(
        f'<div class="plan"><div class="who"><span>{t["position"]}. {t["driver"]}</span><span>{t["plan"]}</span></div>'
        f'{_plan_bar(_parse(t["plan"]), total)}</div>' for t in top)
    return head + f"""
<div>
<h3>What happened</h3>
{verdict}
<table class="small"><tr><th scope="col">Tyre</th><th scope="col">Clean stints</th><th scope="col">Typical miss, 20 laps</th><th scope="col">Inside the range</th></tr>{rows}</table>
<p class="note">A compound with only one or two clean stints says little either way.</p>
{f'<p class="note" style="margin-top:18px">What the top 10 ran</p><div class="plans">{plans}</div>' if plans else ""}
</div>
</div>
</section>"""


def build() -> str:
    data, st = explorer_data(), stats()
    sg = st["strategy"]
    rg = st["ranges"]
    rp = st["replay"]
    rp_ci = rp["places gained, 95% intervals resampling whole races"]
    pv = st["practice"]
    SC_WINDOW = st["sc_window"]
    ideas = [
        ("This weekend's practice long runs", "Kept", "Shifting the forecast by how Friday's race simulations went cut the error from "
         f"{st['err']['track_history']:.3f} to {st['err']['weekend']:.3f} s. A small gain: "
         f"{_ci_words(pv['practice gain over track history, s per 20 laps (95% interval, whole races)'], 's')}, "
         "and part of it is just correcting the forecasts' average bias."),
        ("One more season of history (2018)", "Kept", "Forecasts about the same; pit plans lost less time (median 9.5 to 7.6 s), once its tyre names were fixed (in 2018 \"soft\" was a fixed compound, often the hardest one that weekend)."),
        ("Pirelli's compound choices", "Didn't help", "Matching each tyre to the same rubber's history at that track was slightly worse, "
         "because Pirelli already picks compounds so that soft, medium and hard behave alike at every circuit."),
        ("Track temperature", "Didn't help", "At the same track, hotter races showed no more wear."),
        ("Team or driver tyre wear", "Didn't help", "A small gain on 2023 that vanished on 2024 to 2026."),
        ("Watching the first part of the race", "Worse", "Early laps on heavy fuel and a green track mislead about later stints."),
        ("Planning for safety cars and uncertain wear", "Didn't hold up", "Looked better on 2023, no better on 2024 to 2026."),
        ("Practice data in the pit plans", "Trade-off", "Plans pit when winners do, but the lap-time model calls them slower."),
        ("Capping stints at what teams have run", "Trade-off", "Plans look more like the winners', and slower to the model."),
        ("Weighting practice sessions differently", "No change", "About a thousandth of a second."),
        ("Stopping early for a safety car", "Kept", f"If a safety car or VSC is out within {SC_WINDOW} laps of a planned stop, stop then. "
         f"Chosen on 2021 to 2023; on 2024 to 2026 it was {_ci_words(rp_ci['SC rule on top of the model plan'])} than the plain plan."),
        ("Letting the replayed car close up behind a safety car", "Not adopted", "It's what the real field does, but on 2023 it made the "
         "replay more optimistic about every plan rather than more accurate."),
        ("Tyre-life limits from when teams pitted", "Didn't help", "Capping stints at the age most earlier stints there had reached "
         "looked better on 2021 to 2023, then made no difference on 2024 to 2026."),
        ("Rebuilding each driver's tyre sets", "Stopped", "Lap data couldn't show reliably which used sets each driver had left, so no plans were built on it."),
        ("Pirelli's track ratings", "Not tested", "Only two seasons exist in a usable form, too few to test fairly."),
        ("Wet races", "Not tested", "Too few: about one or two a season. Intermediates barely wear anyway; the drying track matters more."),
    ]
    row = lambda a, b, c: f'<tr><th scope="row">{a}</th><td><span class="verdict">{b}.</span>{c}</td></tr>'
    idea_rows = "".join(row(*i) for i in ideas if i[1] == "Kept")
    other_rows = "".join(row(*i) for i in ideas if i[1] != "Kept")
    n_other = sum(i[1] != "Kept" for i in ideas)
    body = f"""
<div class="wrap">
<header class="top"><span><a href="https://hughod.com/">Hugh O'Donnell</a></span><span><a href="{REPO}">Code and full write-up on GitHub</a></span></header>

<p class="kicker">Formula 1 tyre wear and pit stops</p>
<h1>When F1 tyres wear out, and when to stop</h1>
<p class="lede">I separated fuel burn from tyre wear in every Grand Prix since 2018, forecast each race's wear from earlier
races and that weekend's practice, and tested the forecasts and the pit plans they lead to on 2024 to 2026, seasons the model
never saw while it was being built. I also measured <a href="#undercut">when pitting before a rival gains the place</a>.</p>

<div class="facts hero">
  <div class="fact"><div class="big">{st['err']['weekend']:.2f} s</div><p>typical forecast miss over a 20-lap stint,
  against {st['err']['fuel_only']:.2f} s ignoring tyre wear and {st['err']['hindsight']:.2f} s even with hindsight.</p></div>
  <div class="fact"><div class="big">{100 * sg['stops match hindsight']:.0f}%</div><p>of pre-race pit plans pick the same number of stops
  as the model's best plan in hindsight. The weak spot is the soft tyre.</p></div>
  <div class="fact"><div class="big">{rp["average finish, model plan"]:.1f} vs {rp["average finish, team's real plan"]:.1f}</div><p>average finish
  replaying top-10 drivers' races with the model's plan and with their team's: level, within the replay's error.</p></div>
</div>

{latest_section()}

<section id="explorer">
<div class="read">
<h2>Every track's latest race</h2>
<p>Pick a track to compare the forecast with what happened, and the model's pit plan with the winner's.</p>
</div>
<label class="trackselect"><span class="note">Track</span> <select id="trackselect"></select></label>
<div class="tracks" role="group" aria-label="Choose a track"></div>
<div class="explorer">
  <figure style="margin:0">
    <svg id="curves" class="chart" viewBox="0 0 720 380" role="img" aria-label="Wear curves for the chosen track"></svg>
    <div class="legend"><span><i></i>What happened (fitted on the race)</span><span><i class="dash"></i>Forecast before the race</span>
    <span><i style="border-color:var(--soft)"></i>Soft</span><span><i style="border-color:var(--medium)"></i>Medium</span><span><i style="border-color:var(--hard)"></i>Hard</span></div>
    <figcaption class="note" style="margin-top:8px">Seconds slower than a new tyre, with fuel burn and each driver's pace taken out.
    A compound with too few clean laps in the race has only its forecast drawn.</figcaption>
  </figure>
  <aside id="side" class="side" aria-live="polite"></aside>
</div>
</section>

<section id="method" class="read">
<h2>Separating fuel from tyres</h2>
<p>Within a stint, the fuel load falls and the tyres age together, lap after lap, so the two effects can't be told apart.
A pit stop breaks the link: the tyres start again from new while the fuel keeps burning. Because drivers stop on different
laps, every race has enough of those resets to separate them. Cars get about six hundredths of a second faster per lap from
burning fuel and the track rubbering in together, in the range expected for fuel alone.</p>
<p>Only laps that show real pace count: no safety cars, no pit laps, no lap 1, and no laps stuck within two seconds of the car
in front. That last filter matters most. Without it the soft tyre looks slow, because softs are used at the start, when
the field is still queued up. That leaves {st['races']} races and {st['long_runs']:,} practice long runs to learn from.</p>
</section>

<section id="forecast">
<div class="read">
<h2>Can wear be forecast before the race?</h2>
<p>For {st['stints']:,} stints from the 2024 to 2026 seasons, I forecast how much time each would lose using only earlier races and
that weekend's practice, then compared with what happened. The error below is for a 20-lap stint.</p>
</div>
{_error_bars(st)}
<div class="read">
<p>Modelling wear at all is most of the gain. The red line is the part nobody can forecast: two stints from the same race,
on the same compound and at the same tyre ages still differ by that much, from traffic and from how each driver managed the tyres.
Fitting on the race itself gets close to that line, so only about a third of the remaining error could ever be won back.</p>
<p>Each forecast also comes with a range meant to hold 80% of the time. It held {100 * rg['inside 80% range']:.0f}% of the time
(95% interval {100 * rg['inside, 95% interval resampling whole races']['95% interval'][0]:.0f} to {100 * rg['inside, 95% interval resampling whole races']['95% interval'][1]:.0f}%),
and about as often on short stints ({100 * rg['by stint length']['8-13 laps']:.0f}% for 8 to 13 laps) as on long ones, but only
{100 * (rg['new tracks'] or 0):.0f}% at tracks with no history. Misses are mostly whole-race surprises, when a track wears very differently from its past.</p>
</div>
</section>

<section id="strategy">
<div class="read">
<h2>Why the pit plans fall short</h2>
<p>For each of {sg['dry races']} dry races I took the fastest one or two-stop plan under the pre-race forecast and scored it on how
the tyres really wore that day.</p>
</div>
<div class="facts">
  <div class="fact"><div class="big">{100 * sg['stops match hindsight']:.0f}%</div><p>of plans chose the same number of stops as the model's own best plan in hindsight.</p></div>
  <div class="fact"><div class="big">{100 * sg['stops match winner']:.0f}%</div><p>matched the winner, about as often as the hindsight plan itself ({100 * sg['hindsight stops match winner']:.0f}%).</p></div>
  <div class="fact"><div class="big">{100 * sg['plan uses soft']:.0f}%</div><p>of plans use softs. Only {100 * sg['winner used soft']:.0f}% of winners did.</p></div>
</div>
<div class="read" style="margin-top:28px">
<p>The soft tyre is the weak spot, and the choice is usually close: where a plan uses softs, it beats the best plan without them by
a median of {sg['when the plan uses softs, faster than the best plan without them by, median s']:.1f} s over the whole race. The track pages above show both.</p>
<p>Softs probably look better in race data than they are. In practice they lose more time per lap than mediums, but in races the two wear
about the same, most likely because drivers nurse them over short stints. The model takes that at face value and plans longer soft
stints than teams run. Teams may have other reasons it can't see: some of their softs are used sets, drivers manage their pace to
make a set last, and softs grain, overheat and fall off a cliff. The order of the stints makes no difference to the model, so each
plan follows the order teams have used most.
Whenever extra data nudged the plans toward what teams actually do, the lap-time model scored the result as slower.
A model built on lap times alone can't settle that argument, so I scored the plans on finishing position too.</p>
</div>
</section>

<section id="replay">
<div class="read">
<h2>Where would they have finished?</h2>
<p>For every top-10 finisher in {rp['races']} dry races from 2024 to 2026, I re-ran their race lap by lap with a different plan,
while the other 19 cars drove exactly as they really did. Catching the car ahead isn't enough to pass it: the replayed car needs
the pace advantage that real passes at that track have needed, learned only from earlier seasons. Monaco asks for about twice
the advantage Bahrain does.</p>
</div>
<div class="facts">
  <div class="fact"><div class="big">{rp["average finish, model plan"]:.2f}</div><p>average finish with the model's pre-race plan, against
  {rp["average finish, team's real plan"]:.2f} with the team's own plan replayed the same way: {_ci_words(rp_ci["model plan vs team's plan (same replay)"])}.</p></div>
  <div class="fact"><div class="big">{rp["average finish, model plan + safety-car rule"]:.2f}</div><p>with one rule added: if a safety car or VSC is
  out within {SC_WINDOW} laps of a planned stop, stop then. Against the team's plan: {_ci_words(rp_ci["model + SC rule vs team's plan (same replay)"])}.
  The rule changed the outcome in {rp["races where the SC rule changed the plan"]} of {rp["races"]} races.</p></div>
  <div class="fact"><div class="big">{rp["average finish, what these drivers really achieved"]:.2f}</div><p>is where these drivers really finished.
  Replaying the teams' own plans gives {rp["average finish, team's real plan"]:.2f}, so the replay is {abs(rp["replay bias: team plan replayed minus real result (places)"]):.2f}
  places {"too pessimistic" if rp["replay bias: team plan replayed minus real result (places)"] > 0 else "too optimistic"}. Compare plans with each other, not with the real results.</p></div>
</div>
<div class="read" style="margin-top:28px">
<p>Four cautions. The other cars don't react to the replayed one, so undercuts and covering stops aren't in it. Stops under a
safety car are assumed to cost half the usual time. Every stint is replayed on new tyres, though teams sometimes start on used ones. And the replay judges plans with the same wear model they came from: the best
plan in hindsight finishes {rp_ci["best plan in hindsight vs team's plan (the replay's home advantage)"]["estimate"]:.2f} places ahead of the teams here,
which is how much any plan of this kind is flattered. So read the model as level with the teams, and the safety-car rule as promising,
not proven.</p>
</div>
</section>

{undercut.section(_track_label)}
<section id="tried">
<div class="read"><h2>What I tried, and what held up</h2>
<p>Every idea was tuned on seasons up to 2023 and then tested on 2024 to 2026, races it had never seen.
These are the ones that held up.</p></div>
<table>{idea_rows}</table>
<details class="more"><summary>Show the {n_other} that didn't</summary><table>{other_rows}</table></details>
</section>

<footer><p>Lap timing for 2018 to 2026 comes from <a href="https://github.com/TracingInsights">TracingInsights</a>, which archives
the official live-timing feed. Pirelli's compound choices are in the repository with a source for every race. This is an unofficial
project, not associated with Formula 1 or Pirelli.</p>
<p>The code, the data and the full write-up are <a href="{REPO}">on GitHub</a>. More of my projects are at <a href="https://hughod.com/">hughod.com</a>.</p></footer>
</div>"""
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>When F1 tyres wear out, and when to stop | Hugh O'Donnell</title>
<meta property="og:title" content="When F1 tyres wear out, and when to stop"><meta property="og:description" content="Tyre wear separated from fuel burn for every F1 race since 2018, forecast before each race and tested on pit strategy, plus when pitting early gains a place."><meta property="og:image" content="https://hughod.com/f1-tyre-degradation/og.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:url" content="https://hughod.com/f1-tyre-degradation/"><meta property="og:type" content="website"><meta name="twitter:card" content="summary_large_image">
<meta name="description" content="Tyre wear separated from fuel burn for every F1 race since 2018, forecast before each race and tested on pit strategy, plus when pitting early gains a place.">
<link rel="canonical" href="{SITE}">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..125,400..800&display=swap">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Ccircle cx='16' cy='16' r='12' fill='%2324282c' stroke='%23ee3b2b' stroke-width='6'/%3E%3C/svg%3E">
<style>{CSS}{undercut.CSS}</style></head><body>{body}
<script>{JS.replace("__DATA__", json.dumps(data))}{undercut.script(_track_label)}</script></body></html>"""
    DOCS.mkdir(exist_ok=True)
    (DOCS / "index.html").write_text(page)
    return str(DOCS / "index.html")
