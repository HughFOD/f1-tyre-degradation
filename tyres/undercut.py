"""When does pitting early work? Measures the pit-stop battles found by battles.py and builds that
section of the project page."""
import json

import numpy as np
import pandas as pd

from . import battles, model
from .data import DRY, ROOT

OUT = ROOT / "output"
FREAK = 15.0          # seconds: a stop or stint this far off normal is damage or a spin, not strategy
GAPS = ((0, 1), (1, 2), (2, 3))


def ci(df: pd.DataFrame, value, B: int = 2000, seed: int = 0) -> dict:
    """An estimate with a 95% interval from resampling whole races."""
    rng = np.random.default_rng(seed)
    code, races = pd.factorize(df["race_id"])
    v, how = df[value[0]].to_numpy(float), value[1]
    if how == "mean":
        s, n = np.bincount(code, v), np.bincount(code)
        pick = rng.integers(0, len(races), (B, len(races)))
        draws = s[pick].sum(1) / n[pick].sum(1)
    else:
        rows = [np.flatnonzero(code == i) for i in range(len(races))]
        draws = [np.median(v[np.concatenate([rows[i] for i in rng.integers(0, len(races), len(races))])]) for _ in range(B)]
    lo, hi = np.quantile(draws, [.025, .975])
    return {"value": round(float(getattr(np, how)(v)), 3), "low": round(float(lo), 3), "high": round(float(hi), 3),
            "n": len(df), "races": len(races)}


def fresh_advantage(r, wear: pd.DataFrame) -> float:
    """How much slower the leader's old tyres were than the chaser's new ones, by the race's own fit."""
    if r.race_id not in wear.index:
        return np.nan
    p = wear.loc[r.race_id]
    pace = lambda c, a: p[f"offset_{c}"] + float(model.loss_after(p, c, np.array(a)))
    return pace(r.old_leader, r.leader_age) - pace(r.new_chaser, 2)


def shuffle_test(g: pd.DataFrame, B: int = 2000, seed: int = 0) -> float:
    """Could the differences between tracks be luck? Moves whole races between tracks at random and
    counts how often the tracks look at least as different."""
    rng = np.random.default_rng(seed)
    per = g["per_lap"] - g.groupby("wait")["per_lap"].transform("median")
    r = g.assign(x=per).groupby(["race_id", "track"])["x"].agg(["median", "size"]).reset_index()
    code, _ = pd.factorize(r["track"])
    w, s = r["size"].to_numpy(float), (r["median"].clip(-3, 3) * r["size"]).to_numpy()
    spread = lambda c: (np.bincount(c, s) ** 2 / np.bincount(c, w)).sum()
    seen = spread(code)
    return float(np.mean([spread(rng.permutation(code)) >= seen for _ in range(B)]))


def prediction_test(u: pd.DataFrame) -> dict:
    """How far could this be called in advance? Fitted on 2018-23, scored on 2024-26."""
    from sklearn.linear_model import LogisticRegression
    a, b = u[u["year"] <= 2023], u[u["year"] >= 2024]
    out = {"attempts scored": len(b), "always say the average": round(float(((a["worked"].mean() - b["worked"]) ** 2).mean()), 3)}
    for name, cols in (("gap", ["gap"]), ("gap and the rival's wait", ["gap", "wait"])):
        p = LogisticRegression().fit(a[cols], a["worked"]).predict_proba(b[cols])[:, 1]
        out[name] = round(float(((p - b["worked"]) ** 2).mean()), 3)
    return out


def run(d: pd.DataFrame, wear: pd.DataFrame) -> dict:
    b = battles.find(d)
    m = battles.usable(b)
    m["advantage"] = [fresh_advantage(r, wear.set_index("race_id")) for r in m.itertuples()]
    u = m[m["kind"] == "chaser first"]
    normal = u[(u["stop_gain"].abs() < FREAK) & (u["tyre_gain"].abs() < FREAK)].copy()
    normal["per_lap"] = normal["tyre_gain"] / normal["wait"]
    by_gap = lambda f: {f"{a}-{z} s": ci(f[(f["gap"] > a) & (f["gap"] <= z)], ("worked", "mean")) for a, z in GAPS}
    s = {"worked": {k: ci(g, ("worked", "mean")) for k, g in m.groupby("kind")},
         "worked by gap": {k: by_gap(g) for k, g in m.groupby("kind")},
         "worked by gap, answered next lap": by_gap(u[u["wait"] == 1]),
         "worked by gap, answered after 2-5 laps": by_gap(u[u["wait"] > 1]),
         "worked by laps the rival waited": {str(int(k)): ci(g, ("worked", "mean")) for k, g in u.groupby("wait")},
         "seconds gained per lap": ci(normal, ("per_lap", "median"))}
    thirds = pd.qcut(normal["advantage"], 3, labels=["low", "middle", "high"])
    s["by tyre wear"] = {k: {"worked": ci(g, ("worked", "mean")), "per lap": ci(g, ("per_lap", "median")),
                             "advantage": round(float(g["advantage"].median()), 2)}
                         for k, g in normal.groupby(thirds, observed=True)}
    s["by track"] = {t: ci(g, ("per_lap", "median")) | {"worked": round(float(g["worked"].mean()), 3)}
                     for t, g in normal.groupby("track") if len(g) >= 10 and g["race_id"].nunique() >= 3}
    s["tracks differ by luck, chance"] = shuffle_test(normal)
    saved = (normal["tyre_gain"] <= normal["gap"]) & (normal["worked"] == 1)
    lost = (normal["tyre_gain"] > normal["gap"]) & (normal["worked"] == 0)
    s["stops"] = {"typical swing, s (quartiles)": normal["stop_gain"].quantile([.25, .75]).round(2).tolist(),
                  "wins": int(normal["worked"].sum()), "attempts": len(normal),
                  "wins only thanks to the stops": int(saved.sum()), "losses only because of the stops": int(lost.sum())}
    f = u.dropna(subset=["ahead_at_flag"])
    s["still ahead at the flag"] = {k: ci(f[f["worked"] == v], ("ahead_at_flag", "mean")) for k, v in (("worked", 1), ("failed", 0))}
    s["predicting it"] = prediction_test(u)
    cars = b[(b["kind"] == "chaser first") & (b["gap"] <= battles.MAX_GAP) & ~b["same_team"].astype(bool)
             & ~b["neutral_start"].astype(bool) & b["old_chaser"].isin(DRY) & b["old_leader"].isin(DRY)]
    s["funnel"] = {"early stops within 3 s": len(cars), "rival stopped within 5 laps": int((cars["wait"] <= 5).sum()),
                   "rival stopped later": int((cars["wait"] > 5).sum()), "rival never stopped again": int(cars["wait"].isna().sum())}
    s["other definitions"] = [{"gap up to": G, "wait up to": W, **{k: round(float(g["worked"].mean()), 3)
                               for k, g in battles.usable(b, G, W).groupby("kind") if k != "same lap"}}
                              for G in (2, 3, 5) for W in (1, 3, 5, 10)]
    keep = ["race_id", "year", "race", "track", "kind", "chaser", "leader", "lap", "gap", "wait", "old_leader", "leader_age",
            "new_chaser", "tyre_gain", "stop_gain", "margin", "worked", "ahead_at_flag"]
    m[keep].round(3).to_csv(OUT / "pit_battles.csv", index=False)
    (OUT / "undercut.json").write_text(json.dumps(s, indent=2, ensure_ascii=False))
    return s


# ---------- the section of the page ----------

NAMES = {"ALB": "Albon", "ALO": "Alonso", "ANT": "Antonelli", "BEA": "Bearman", "BOR": "Bortoleto",
         "BOT": "Bottas", "AIT": "Aitken", "CAM": "Camara", "COL": "Colapinto", "DEV": "de Vries", "DOO": "Doohan", "ERI": "Ericsson", "GAS": "Gasly",
         "GIO": "Giovinazzi", "GRO": "Grosjean", "HAD": "Hadjar", "HAM": "Hamilton", "HAR": "Hartley", "HUL": "Hulkenberg",
         "KUB": "Kubica", "KVY": "Kvyat", "LAT": "Latifi", "LAW": "Lawson", "LEC": "Leclerc", "LIN": "Lindblad",
         "MAG": "Magnussen", "MAZ": "Mazepin", "MSC": "Schumacher", "NOR": "Norris", "OCO": "Ocon", "PER": "Perez",
         "PIA": "Piastri", "RAI": "Raikkonen", "RIC": "Ricciardo", "RUS": "Russell", "SAI": "Sainz", "SAR": "Sargeant",
         "SIR": "Sirotkin", "STR": "Stroll", "TSU": "Tsunoda", "VAN": "Vandoorne", "VER": "Verstappen", "VET": "Vettel",
         "ZHO": "Zhou"}

CSS = r"""
/* pitting early */
.uc-pick{display:flex;flex-wrap:wrap;gap:10px 22px;align-items:center;margin:0 0 14px}
.uc-pick .seg{display:flex;flex-wrap:wrap;gap:6px}
.uc-pick button{font:600 .88rem var(--wide);font-stretch:110%;color:var(--dust);background:transparent;border:1px solid var(--line);border-radius:999px;padding:0 14px;min-height:44px;cursor:pointer}
.uc-pick button:hover{color:var(--chalk);border-color:var(--dust)}
.uc-pick button[aria-pressed=true]{color:var(--asphalt);background:var(--chalk);border-color:var(--chalk)}
#attempts select{font:600 1rem var(--wide);color:var(--chalk);background:var(--kerb);border:1px solid var(--line);border-radius:4px;padding:8px 10px;min-height:44px;max-width:100%}
#attempts .chart circle{cursor:pointer}
#attempts .side{margin:0}#attempts .side select{width:100%;margin:4px 0 6px}#attempts .step{display:flex;gap:6px;margin:0 0 14px}@media(min-width:861px){#attempts .explorer{grid-template-columns:minmax(0,1fr) 350px}}
#attempts .step button{flex:1;min-height:44px;font:600 .95rem var(--wide);color:var(--chalk);background:var(--kerb);border:1px solid var(--line);border-radius:4px;cursor:pointer}
#uc-count{font-size:1.15rem;margin:0}#attempts .legend{margin:4px 0 14px}@media(max-width:860px){#attempts .explorer{gap:12px}}
#attempts dl{margin:0 0 12px}
#attempts dl div{display:flex;justify-content:space-between;gap:12px;padding:8px 0;border-top:1px solid var(--line)}
#attempts dt{color:var(--dust)}#attempts dd{margin:0;white-space:nowrap}
.uc-key{display:inline-block;width:12px;height:12px;border-radius:50%;margin-right:6px;vertical-align:-1px;border:2px solid var(--model);background:var(--model)}
.uc-key.no{background:none;border-color:var(--dust)}
.uc-row{display:grid;grid-template-columns:7.2em 1fr 3.2em;gap:12px;align-items:center;margin:0 0 5px;font-size:.95rem}
.uc-row .t{height:14px;position:relative}
.uc-row.dot{margin:0;border-top:1px solid var(--line);padding:4px 0}
.uc-row.dot .t i{position:absolute;top:6px;height:2px;background:var(--dust)}
.uc-row.dot .t u{position:absolute;top:-5px;bottom:-5px;width:1px;background:var(--context)}
.uc-row.dot .t b{position:absolute;top:2px;width:10px;height:10px;margin-left:-5px;border-radius:50%;background:var(--model)}
"""

JS = r"""
(function(){
const U=__UNDERCUT__, NM=U.names, B=U.battles, S=document.getElementById('uc'), side=document.getElementById('uc-side');
const trk=document.getElementById('uc-track'), who=document.getElementById('uc-who'); let wait='all', cur=null;
const nm=c=>NM[c]||c, f1=v=>Math.abs(v).toFixed(1)+' s';
// one battle: [track, year, chaser, leader, lap, gap, laps waited, gained on tyres, gained in the stops, worked]
const label=b=>`${b[0]} ${b[1]}: ${nm(b[2])} on ${nm(b[3])}`;
const shown=()=>B.filter(b=>(wait==='all'||(wait==='1')===(b[6]===1))&&(!trk.value||b[0]===trk.value));
function plot(){
  S.innerHTML=''; const list=shown(), W=Math.max(300,Math.round(S.parentNode.clientWidth||720)), H=W<560?Math.round(W*1.02):460, L=50,R=12,T=30,Bm=48, lo=-4, hi=12;
  S.setAttribute('viewBox',`0 0 ${W} ${H}`);
  const x=g=>L+(W-L-R)*g/3, y=v=>T+(H-T-Bm)*(hi-Math.max(lo,Math.min(hi,v)))/(hi-lo);
  for(let v=lo;v<=hi;v+=4){ el('line',{x1:L,x2:W-R,y1:y(v),y2:y(v),class:'grid'},S); el('text',{x:L-9,y:y(v)+4,'text-anchor':'end'},S).textContent=v+' s'; }
  for(let g=0;g<=3;g++) el('text',{x:x(g),y:H-Bm+22,'text-anchor':g===3?'end':'middle'},S).textContent=g+' s';
  el('text',{x:(L+W-R)/2,y:H-6,'text-anchor':'middle'},S).textContent='Gap before the first stop';
  el('text',{x:0,y:14},S).textContent='Gained on fresh tyres';
  const line=()=>el('line',{x1:x(0),y1:y(0),x2:x(3),y2:y(3),stroke:'var(--chalk)','stroke-width':2,'stroke-dasharray':'7 6','pointer-events':'none'},S);
  for(const b of [...list.filter(b=>b!==cur),...list.filter(b=>b===cur)]){ const on=b===cur; if(on) line();      // the line and the chosen dot stay on top
    const c=el('circle',{cx:x(b[5]),cy:y(b[7]),r:on?8:4.5,fill:b[9]?'var(--model)':'var(--asphalt)','fill-opacity':b[9]?.85:.6,stroke:on?'var(--chalk)':b[9]?'var(--asphalt)':'var(--dust)','stroke-width':on?3:1.5},S);
    el('title',{},c).textContent=label(b)+(b[9]?' (worked)':" (didn't work)"); }
  if(!list.includes(cur)) line();
  S.onclick=e=>{ const r=S.getBoundingClientRect(), k=W/r.width, px=(e.clientX-r.left)*k, py=(e.clientY-r.top)*k; let best=null,bd=24*24;
    for(const b of list){ const q=(x(b[5])-px)**2+(y(b[7])-py)**2; if(q<bd){bd=q;best=b;} } if(best) show(best); };
  const n=list.length, w=list.filter(b=>b[9]).length;
  document.getElementById('uc-count').textContent=n?`${trk.value||'All tracks'}: ${w} of ${n} worked (${Math.round(100*w/n)}%)${n<10?'. Too few to read much into.':'.'}`:'No attempts match. Try "Any time".';
}
function fill(){ const l=shown().slice().sort((a,b)=>label(a)<label(b)?-1:1); who.innerHTML='';
  l.forEach(b=>{const o=document.createElement('option');o.value=B.indexOf(b);o.textContent=`${b[0]} ${b[1]}: ${nm(b[2])} on ${nm(b[3])}, lap ${b[4]}`;who.appendChild(o);});
  if(!l.includes(cur)) cur=l[0]||null; document.getElementById('uc-aside').hidden=!l.length; if(cur) who.value=B.indexOf(cur); }
function show(b){ cur=b; if(b) who.value=B.indexOf(b); plot(); if(!b){side.innerHTML='';return;}
  const net=b[7]+b[8]-b[5], C=nm(b[2]), D=nm(b[3]);
  side.innerHTML=`<p>${b[0]} ${b[1]}: ${C} stopped on lap ${b[4]}. ${D} answered ${b[6]===1?'on the next lap':b[6]+' laps later'}.</p><dl>
  <div><dt>Gap to make up</dt><dd class="num">${f1(b[5])}</dd></div>
  <div><dt>Fresh tyres ${b[7]>=0?'gained':'lost'}</dt><dd class="num">${f1(b[7])}</dd></div>
  <div><dt>${b[8]>=0?'Quicker stop gained':'Slower stop lost'}</dt><dd class="num">${f1(b[8])}</dd></div>
  <div><dt><b>${C} came out</b></dt><dd class="num">${f1(net)} ${net>0?'ahead':'behind'}</dd></div></dl>`; }
function refresh(){ fill(); show(cur); }
[...new Set(B.map(b=>b[0]))].sort().forEach(t=>{const o=document.createElement('option');o.value=t;o.textContent=t;trk.appendChild(o);});
document.querySelectorAll('.uc-pick button').forEach(b=>b.addEventListener('click',()=>{ wait=b.dataset.wait;
  document.querySelectorAll('.uc-pick button').forEach(o=>o.setAttribute('aria-pressed',o===b)); refresh(); }));
trk.addEventListener('change',refresh); who.addEventListener('change',()=>show(B[+who.value]));
const step=k=>{ const n=who.options.length; if(n){ who.selectedIndex=(who.selectedIndex+k+n)%n; show(B[+who.value]); } };
document.getElementById('uc-prev').addEventListener('click',()=>step(-1)); document.getElementById('uc-next').addEventListener('click',()=>step(1));
cur=B.find(b=>b[0]==='Austin'&&b[1]===2021&&b[2]==='VER')||B[0]; refresh();
window.drawUndercut=plot;      // the tabs redraw it when it comes into view
let rt; window.addEventListener('resize',()=>{clearTimeout(rt);rt=setTimeout(plot,150);});
})();
"""


def _load() -> tuple[dict, pd.DataFrame]:
    return json.loads((OUT / "undercut.json").read_text()), pd.read_csv(OUT / "pit_battles.csv")


def script(place) -> str:
    """The chart's code with its data. `place(race, year)` names each track the way the page does."""
    b = _load()[1]
    b = b[(b["kind"] == "chaser first") & (b["stop_gain"].abs() < FREAK) & (b["tyre_gain"].abs() < FREAK)]
    rows = [[place(r.race, r.year), r.year, r.chaser, r.leader, r.lap, round(r.gap, 2), int(r.wait), round(r.tyre_gain, 2),
             round(r.stop_gain, 2), r.worked] for r in b.itertuples()]
    return JS.replace("__UNDERCUT__", json.dumps({"names": NAMES, "battles": rows}, ensure_ascii=False))


def section(place, lead, fold) -> str:
    """`lead` and `fold` are the page's own building blocks for an opening chart and a folded detail."""
    s, _ = _load()
    pc = lambda x: f"{100 * round(x['value'] * x['n']) / x['n']:.0f}%"      # from whole counts: the saved share is already rounded
    rng = lambda x: f"{100 * x['low']:.0f} to {100 * x['high']:.0f}%"
    w, st, fl, fu = s["worked"], s["stops"], s["still ahead at the flag"], s["funnel"]
    pr = s["predicting it"]
    first, other = s["worked by gap"]["chaser first"], s["worked by gap"]["leader first"]
    names = {"0-1 s": "Under 1 s", "1-2 s": "1 to 2 s", "2-3 s": "2 to 3 s"}

    pairs = [(names[k], first[k]["value"], other[k]["value"]) for k in first]
    opening = '<div class="gaps">' + "".join(
        f'<div class="g"><div class="p">' + "".join(f'<div><b class="num">{100 * v:.0f}%</b><span style="height:{100 * v / .85:.1f}%"></span></div>' for v in (a, b))
        + f'</div><div class="n">{n} behind</div></div>' for n, a, b in pairs) + "</div>"
    key = '<div class="key2"><span><i></i>Car behind stopped first</span><span><i class="o"></i>Car in front stopped first</span></div>'

    lo, hi = -1.0, 3.0
    at = lambda v: 100 * (min(max(v, lo), hi) - lo) / (hi - lo)
    tracks = sorted(((place(t, 2025), v) for t, v in s["by track"].items() if v["low"] > -5), key=lambda z: -z[1]["value"])
    rows = "".join(
        f'<div class="uc-row dot" title="{v["n"]} attempts, 95% interval {v["low"]:.1f} to {v["high"]:.1f} s"><span class="muted">{t}</span>'
        f'<div class="t"><u style="left:{at(0):.1f}%"></u><i style="left:{at(v["low"]):.1f}%;width:{at(v["high"]) - at(v["low"]):.1f}%"></i>'
        f'<b style="left:{at(v["value"]):.1f}%"></b></div><span class="num">{v["value"]:.1f} s</span></div>' for t, v in tracks)
    tw = s["by tyre wear"]
    nxt, late = s["worked by gap, answered next lap"], s["worked by gap, answered after 2-5 laps"]
    return f"""
<section id="undercut">
{lead("Pitting early works best when you're right behind", "Stopping before the car ahead is called the undercut. The bars show how often the car behind got ahead.", opening, key)}
<div class="under"><p>Teams choose when to try this, so the gap isn't all caused by stopping early.</p></div>
<div class="folds">{fold("How often it works overall", f"""<p>The undercut worked <b>{pc(w['chaser first'])}</b> of the time in {w['chaser first']['n']} attempts
since 2018 (95% interval {rng(w['chaser first'])}), against {pc(w['leader first'])} when the car in front stopped first ({rng(w['leader first'])}).</p>""")}</div>
</section>
<section id="attempts">
<h2>{"Overall, about half of attempts worked" if .45 < w["chaser first"]["value"] < .55 else "Every attempt since 2018"}</h2>
<p class="read line" style="margin-bottom:18px">Each dot is one attempt since 2018 to get ahead by stopping first. Above the dashed line, fresh tyres gained more than the gap, so the move should work. Pick a track to see how often it worked there.</p>
<div class="uc-pick"><span class="note">Car in front stopped</span><div class="seg" role="group" aria-label="How soon the rival stopped">
<button type="button" data-wait="all" aria-pressed="true">Any time</button><button type="button" data-wait="1" aria-pressed="false">Next lap</button><button type="button" data-wait="2" aria-pressed="false">2 to 5 laps later</button></div>
<label><span class="note" style="margin-right:8px">Track</span> <select id="uc-track"><option value="">All tracks</option></select></label></div>
<p id="uc-count" class="num" aria-live="polite"></p>
<div class="legend"><span><span class="uc-key"></span>Worked</span><span><span class="uc-key no"></span>Didn't work</span><span><i class="dash" style="border-color:var(--chalk)"></i>Break-even on tyres alone</span></div>
<div class="explorer">
<figure style="margin:0"><svg id="uc" class="chart" viewBox="0 0 720 460" role="img" aria-label="Every undercut attempt: gap before the stop against time gained on fresh tyres"></svg>
</figure>
<aside class="side" id="uc-aside"><label class="note" for="uc-who">Pick an attempt, or a dot</label>
<select id="uc-who"></select>
<div class="step"><button type="button" id="uc-prev">Previous</button><button type="button" id="uc-next">Next</button></div><div id="uc-side" aria-live="polite"></div></aside>
</div>
<p class="note" style="margin-top:14px">The chart leaves out {w['chaser first']['n'] - st['attempts']} of the {w['chaser first']['n']} attempts, those with a stop or stint over 15 s off normal, such as damage or a spin. Dots beyond the scale sit at its edge.</p>

<div class="folds">
{fold("Some tracks reward it more", f"""<p class="note">Seconds gained on fresh tyres for each lap the rival waits. Lines are 95% intervals; the upright line is zero.</p>
{rows}
<p class="note" style="margin-top:12px">Tracks with at least 10 attempts over 3 races. Most have only 10 to 25, so read the lines, not just the dots.
Australia is left out: its range is too wide to draw.</p>""")}
{fold("What else decides it", f"""<p>The rival's answer is the other half. Fresh tyres gain about {s['seconds gained per lap']['value']:.1f} s for every lap the
rival stays out. From 1 to 2 s back, the move worked {pc(nxt['1-2 s'])} of the time when the rival stopped on the next lap,
and {pc(late['1-2 s'])} when they waited 2 to 5 laps.</p>
<p>Tyre wear sets the size of the prize. Where old tyres had lost the most against new ones, the gain was {tw['high']['per lap']['value']:.1f} s a lap
and the move worked {pc(tw['high']['worked'])} of the time. Where they had lost the least, it was {tw['low']['per lap']['value']:.1f} s and {pc(tw['low']['worked'])}.</p>
<p>The place usually lasts: drivers who got ahead were still ahead at the flag {pc(fl['worked'])} of the time. Pit stops swing plenty of these fights,
too, which is why some dots sit on the wrong side of the line. {st['wins only thanks to the stops']} of {st['wins']} successes needed a quicker stop than the rival's, and {st['losses only because of the stops']} failures would have
worked with equal stops.</p>""")}
{fold("Two more cautions", f"""<ul class="cautions"><li>Only fights where the second car stopped within five laps count: {fu['rival stopped within 5 laps']} of {fu['early stops within 3 s']:,} early stops, before
removing safety cars and wet tyres.</li>
<li>This explains past races better than it predicts one: on 2024 to 2026, knowing the gap cut the
prediction error by only {100 * (1 - pr['gap'] / pr['always say the average']):.0f}%.</li></ul>""")}
</div>
</section>
"""
