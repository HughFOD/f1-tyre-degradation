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
:focus-visible{outline:2px solid var(--chalk);outline-offset:3px;border-radius:2px}
.wrap{max-width:1080px;margin:0 auto;padding:0 24px}
.read{max-width:66ch}
header.top{display:flex;flex-wrap:wrap;justify-content:space-between;gap:6px 24px;align-items:baseline;padding:22px 0 0;color:var(--dust);font-size:.92rem}
header.top a{color:var(--dust)}
header.top .name{color:var(--chalk);font-weight:700;font-stretch:112%;font-size:1.02rem;text-decoration:none;margin-right:8px;white-space:nowrap}
header.top .by{font-size:.86rem;white-space:nowrap}
h1,h2,h3{font-stretch:125%;font-weight:800;line-height:1.02;letter-spacing:-.01em;margin:0}
h1{font-size:clamp(1.95rem,5vw,3.5rem);margin:44px 0 14px;max-width:15em;text-wrap:balance}
.trackselect{display:none;margin:0 0 16px}
.trackselect select{font:600 1rem var(--wide);color:var(--chalk);background:var(--kerb);border:1px solid var(--line);border-radius:4px;padding:8px 10px;margin-left:8px;min-height:44px}
details.more summary{cursor:pointer;color:var(--dust);margin:14px 0}
.latest{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:40px;margin:22px 0 0}
@media (min-width:760px){.latest.scored{grid-template:auto 1fr/1fr 1fr;gap:0 40px}.scored .happened{grid-area:1/1/3/2}}
.latest h3{font-size:1.2rem;margin:0 0 12px}
table.small{font-size:.9rem;margin:18px 0 8px}
table.small th{width:auto}
h2{font-size:clamp(1.45rem,2.8vw,2.1rem);margin:0 0 14px;text-wrap:balance}
h3{font-size:1.15rem;margin:0 0 6px}
.lede{font-size:1.1rem;line-height:1.5;color:var(--dust);margin:0 0 22px;max-width:40em}
p{margin:0 0 1em}
section{padding:40px 0 0;scroll-margin-top:52px}
section+section{padding-top:72px}
.muted{color:var(--dust)}
.num{font-variant-numeric:tabular-nums;font-stretch:112%;font-weight:700}

/* explorer */
.explorer{display:grid;grid-template-columns:minmax(0,1fr) 300px;gap:28px;align-items:start}
@media (max-width:860px){.explorer{grid-template-columns:1fr}}
.tracks{display:flex;flex-wrap:wrap;gap:6px;margin:0 0 18px}
.tracks button{font:600 .88rem var(--wide);font-stretch:110%;color:var(--dust);background:transparent;border:1px solid var(--line);
border-radius:999px;padding:0 13px;min-height:38px;cursor:pointer}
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
.plan .who{font-size:.9rem;line-height:1.4;color:var(--dust);margin:0 0 5px}
.plan .who b{display:block;color:var(--chalk);font-weight:600}
.bar{display:flex;height:18px;border-radius:3px;overflow:hidden;background:var(--kerb)}
.bar span{display:block;height:100%;border-right:2px solid var(--asphalt)}
.bar span:last-child{border-right:0}
.bar span,.err .t span,.uc-row .t *{-webkit-print-color-adjust:exact;print-color-adjust:exact}
.note{font-size:.92rem;color:var(--dust)}

/* forecast error bars */
.err{max-width:760px;margin:22px 0 26px}
.err .row{display:grid;grid-template-columns:17em 1fr;align-items:center;gap:4px 16px;margin:0 0 10px}
.err .lab{color:var(--dust);font-size:.95rem}
.err .t{position:relative;height:24px}
.err .t span{display:block;height:100%;border-radius:0 2px 2px 0}
.err .t b{position:absolute;top:0;line-height:24px;padding-left:8px;font-size:.95rem;white-space:nowrap}
.err .t i{position:absolute;top:-5px;bottom:-5px;border-left:2px dashed var(--chalk)}

/* the opening chart: wear climbing through each stint and dropping at each stop */
.saw{margin:22px 0 0}
.saw .key{margin:-4px 0 20px}
.saw .lane{margin:0 0 20px}
.saw .name{font-weight:700;font-size:1rem;margin:0}
.saw .plot{position:relative;height:clamp(104px,15vw,150px);border-bottom:1px solid var(--dust)}
.saw svg{position:absolute;left:0;top:0;width:100%;height:100%}
.saw .peak{position:absolute;transform:translate(-100%,-100%);font-size:.88rem;line-height:1.35;padding-right:2px;white-space:nowrap}
.saw .laps{position:relative;height:1.7em;font-size:.88rem;color:var(--dust)}
.saw .laps span{position:absolute;top:4px;white-space:nowrap}

/* what the top 10 ran */
.grid10{margin:10px 0 0}
.grid10 div.r{display:grid;grid-template-columns:4.4em 1fr;align-items:center;margin:0 0 5px;font-size:.9rem;color:var(--dust)}
.grid10 .bar{height:21px}
.grid10 .bar span{color:#14171a;font-weight:700;font-size:.8rem;line-height:21px;padding-left:6px}

/* tabs */
.tabbar{position:sticky;top:0;z-index:5;background:var(--asphalt);border-bottom:1px solid var(--line)}
.tabs{display:flex;gap:28px}
.tabs a{display:flex;align-items:center;min-height:48px;font-weight:600;color:var(--dust);text-decoration:none;white-space:nowrap}
.tabs a:hover{color:var(--chalk)}
.tabs a[aria-selected=true]{color:var(--chalk);box-shadow:inset 0 -3px var(--chalk)}
.js .panel:not(.on){display:none}
.inner .lede{display:none}.inner h1{font-size:1.15rem;margin:20px 0 4px;max-width:none}      /* past Overview, the title shrinks to one line */
section:focus{outline:none}
.found{max-width:46em;margin:22px 0 0}
.found>div{padding:20px 0;border-top:1px solid var(--line)}
.found h3{font-size:1.3rem;font-stretch:108%;font-weight:700;line-height:1.3;letter-spacing:0;margin:0 0 6px}
.found p{margin:0}
.err.simple .row{grid-template-columns:7.5em 1fr;margin-bottom:12px}.err.simple .lab{color:var(--chalk);font-size:1rem}
.wts{margin:20px 0 0}
.wt{display:grid;grid-template-columns:7.2em 1fr 3em;gap:12px;align-items:center;min-height:30px;border-top:1px solid var(--line);font-size:.95rem}
.wt a{display:flex;align-items:center;min-height:30px}
.wt .t{position:relative;height:12px}
.wt i{position:absolute;top:3px;width:6px;height:6px;margin-left:-3px;border-radius:50%;background:var(--dust);opacity:.55}
.wt b{position:absolute;top:0;width:12px;height:12px;margin-left:-6px;border-radius:50%;background:var(--model)}
.side dl{margin:14px 0}.side dl div{display:flex;justify-content:space-between;gap:12px;padding:8px 0;border-top:1px solid var(--line)}
.side dt{color:var(--dust)}.side dd{margin:0;white-space:nowrap}
.jump{display:flex;flex-wrap:wrap;gap:0 22px;margin:14px 0 -16px;font-size:.95rem}
.jump a,.next a{display:inline-flex;align-items:center;min-height:44px}
.next{margin:56px 0 0;font-weight:600}
ul.cautions{margin:0 0 1em;padding-left:1.15em}ul.cautions li{margin:0 0 .5em}
@media print{.js .panel:not(.on){display:block}.tabbar{position:static}}

.facts{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:28px;margin:26px 0 0}
.fact .big{font-size:2.6rem;line-height:1;font-stretch:125%;font-weight:800;margin:0 0 8px;font-variant-numeric:tabular-nums}
.fact p{color:var(--dust);margin:0}
table{border-collapse:collapse;width:100%;max-width:900px;font-size:.96rem}
td,th{padding:12px 14px 12px 0;border-top:1px solid var(--line);vertical-align:top;text-align:left}
th{font-weight:700;width:34%}
td{color:var(--dust)}table.small td{color:var(--chalk)}
.verdict{display:inline-block;font-weight:700;color:var(--chalk);margin-right:6px}
footer{margin:56px 0 48px;padding-top:18px;border-top:1px solid var(--line);color:var(--dust);font-size:.92rem}
@media (prefers-reduced-motion:no-preference){.chart path.curve{transition:d .5s ease}}
@media (max-width:600px){
.wrap{padding:0 16px}
h1{margin-top:28px}
header.top{flex-wrap:nowrap;gap:10px}header.top .name{font-size:.93rem;margin-right:4px}header.top .by{font-size:.8rem}header.top .wide{display:none}
.tracks{display:none}.trackselect{display:block}
.tabs{gap:0;justify-content:space-between}.tabs a{font-size:clamp(.82rem,3.9vw,.95rem)}
section+section{padding-top:56px}
.facts{gap:18px}
.fact{display:grid;grid-template-columns:6rem 1fr;gap:12px}
.fact .big{font-size:1.5rem}
.err:not(.simple) .row{grid-template-columns:1fr;margin-bottom:14px}
.found h3{font-size:1.15rem}
table.small{font-size:.86rem}
}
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
// all tracks: the average curve, for each tyre over the tracks where it ran enough clean laps to measure
function average(c){
  const l=DATA.filter(t=>t.clean_laps[c]>=100); if(!l.length) return null;
  const mean=k=>curve(l[0][k],c).map((p,a)=>[a,l.reduce((s,t)=>s+curve(t[k],c)[a][1],0)/l.length]);
  return {forecast:mean('forecast'), actual:mean('actual')};
}
function draw(t){
  const svg=document.getElementById('curves'); svg.innerHTML='';
  const W=Math.max(300, Math.round(svg.parentNode.clientWidth||720)), H=W<560?Math.round(W*0.78):380, L=46,R=12,T=14,B=44;
  svg.setAttribute('viewBox',`0 0 ${W} ${H}`);
  const series=[];
  if(!t) for(const c of COMP){ const m=average(c); if(m) series.push({c,kind:'forecast',pts:m.forecast},{c,kind:'actual',pts:m.actual}); }
  if(t) for(const c of COMP){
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
  svg.setAttribute('aria-label', !t ? `Time lost to tyre wear, average of ${DATA.length} tracks: forecast and actual, by compound` : `Time lost to tyre wear at ${t.track} ${t.year}: forecast and actual, by compound`);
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
  if(!t){
    const n=DATA.length, stops=p=>p.split(' > ').length-1, soft=p=>/S/.test(p), of=f=>`${DATA.filter(f).length} of ${n}`;
    s.innerHTML=`<h3>All tracks</h3><p class="note">The latest dry race at each of ${n} tracks. Each tyre's lines use only the tracks where it ran enough clean laps.</p><dl>
      <div><dt>Model and winner made the same number of stops</dt><dd class="num">${of(d=>stops(d.plans.model)===stops(d.plans.winner))}</dd></div>
      <div><dt>Model's plan used softs</dt><dd class="num">${of(d=>soft(d.plans.model))}</dd></div>
      <div><dt>Winner used softs</dt><dd class="num">${of(d=>soft(d.plans.winner))}</dd></div></dl>
      <p class="note">${of(d=>d.year===newest)} are ${newest} races, so these counts differ from the ones on the Accuracy tab, which cover every dry race since 2024.</p>`;
    return;
  }
  const tyres = t.pirelli ? COMP.map(c=>`<span class="tyre" style="border-color:${COL[c]}" title="${c.toLowerCase()} was ${t.pirelli[c]}">${t.pirelli[c]}</span>`).join('') : '';
  s.innerHTML = `<h3>${t.track} ${t.year}</h3>
    <p class="note">${t.laps} laps. A green-flag pit stop cost ${t.pit_loss.toFixed(0)} s${t.safety_car?'; there was a safety car or VSC':''}.</p>
    ${t.pirelli?`<div class="pirelli" aria-label="Pirelli compounds">${tyres}</div>`:''}
    <div class="plans"></div>
    <p class="note">Scored on how the tyres actually wore that day, the model's plan was ${t.plan_cost.toFixed(1)} s slower than the best plan in hindsight.</p>`;
  const box=s.querySelector('.plans');
  const rows=[['Model, before the race',t.plans.model],['Best plan in hindsight',t.plans.hindsight],['What the winner did',t.plans.winner]];
  if(t.no_softs) rows.splice(1,0,[`Best without softs, forecast ${t.no_softs.slower_by.toFixed(1)} s slower`,t.no_softs.plan]);
  for(const [label,plan] of rows){
    const d=document.createElement('div'); d.className='plan';
    d.innerHTML=`<div class="who"><b>${label}</b>${words(plan)}</div>`;
    d.appendChild(bar(plan, t.laps)); box.appendChild(d);
  }
}
function pick(i){
  current=i;
  document.querySelectorAll('.tracks button').forEach((b,j)=>b.setAttribute('aria-pressed', i===j-1));
  sel.value=String(i);
  draw(DATA[i]); side(DATA[i]);        // -1, all tracks, has no entry
}
const nav=document.querySelector('.tracks');
[{track:'All tracks'},...DATA].forEach((t,j)=>{ const i=j-1, b=document.createElement('button'); b.type='button'; b.textContent=t.track;
  b.addEventListener('click',()=>pick(i)); nav.appendChild(b); });
const sel=document.getElementById('trackselect');
[{track:'All tracks',year:''},...DATA].forEach((t,j)=>{ const o=document.createElement('option'); o.value=String(j-1); o.textContent=`${t.track} ${t.year}`.trim(); sel.appendChild(o); });
sel.addEventListener('change',()=>pick(+sel.value));
const newest=Math.max(...DATA.map(t=>t.year));
let current=-1;            // start on all tracks, not on any one race
document.querySelectorAll('[data-track]').forEach(a=>a.addEventListener('click',()=>pick(DATA.findIndex(t=>t.track===a.dataset.track))));
pick(current);
let rt; window.addEventListener('resize',()=>{clearTimeout(rt); rt=setTimeout(()=>draw(DATA[current]),150);});
"""


# Tabs. Without scripts every panel shows and the tab links jump down the page, so nothing depends on this.
# Each section keeps its own address (#undercut, #replay, ...), which opens its tab and scrolls to it.
TABS_JS = r"""
(function(){
const tabs=[...document.querySelectorAll('.tabs a')], panels=[...document.querySelectorAll('.panel')], bar=document.querySelector('.tabbar');
const home=panels[0];
document.querySelector('.tabs').setAttribute('role','tablist');
tabs.forEach((a,i)=>{ a.id='tab-'+panels[i].id; a.setAttribute('role','tab'); a.setAttribute('aria-controls',panels[i].id);
  panels[i].setAttribute('role','tabpanel'); panels[i].setAttribute('aria-labelledby',a.id); });
function open(panel){
  panels.forEach((p,i)=>{ const on=p===panel; p.classList.toggle('on',on); tabs[i].setAttribute('aria-selected',on); tabs[i].tabIndex=on?0:-1; });
  document.body.classList.toggle('inner',panel!==home);
  // a hidden chart has no width, so draw it now; a chart that fails must not take the tabs down with it
  try{ draw(DATA[current]); }catch(e){ console.error(e); }
  try{ drawUndercut(); }catch(e){ console.error(e); }
}
const find=hash=>{ let e=null; try{ e=document.getElementById(decodeURIComponent(hash.slice(1))); }catch(_){} return e&&e.closest('.panel')?e:null; };
function place(e){            // a tab's first section starts at the tab bar; later ones scroll into view
  const first=e.closest('.panel').querySelector('section');
  if(e!==first) e.scrollIntoView(); else if(window.scrollY>barTop()) window.scrollTo(0,barTop());
}
function barTop(){ const p=bar.style.position; bar.style.position='static'; const y=bar.getBoundingClientRect().top+window.scrollY; bar.style.position=p; return y; }
function go(hash,swap){       // swap: replace the history entry, so arrowing through tabs doesn't fill it
  const e=find(hash); if(!e) return false;
  history.replaceState({y:window.scrollY},'');
  if(hash!==location.hash) history[swap?'replaceState':'pushState']({y:0},'',hash);
  open(e.closest('.panel')); place(e); history.replaceState({y:window.scrollY},''); return true;
}
history.scrollRestoration='manual';
document.addEventListener('click',ev=>{ const a=ev.target.closest('a[href^="#"]');
  if(!a||ev.metaKey||ev.ctrlKey||ev.shiftKey||ev.button) return;
  if(go(a.getAttribute('href'))){ ev.preventDefault(); if(!tabs.includes(a)){ const t=find(a.getAttribute('href')); t.tabIndex=-1; t.focus({preventScroll:true}); } } });
document.querySelector('.tabs').addEventListener('keydown',ev=>{ const i=tabs.indexOf(document.activeElement); if(i<0) return;
  const j={ArrowRight:(i+1)%tabs.length,ArrowLeft:(i+tabs.length-1)%tabs.length,Home:0,End:tabs.length-1}[ev.key];
  if(ev.key===' '){ ev.preventDefault(); go(tabs[i].getAttribute('href')); }
  if(j===undefined) return; ev.preventDefault(); go(tabs[j].getAttribute('href'),true); tabs[j].focus({preventScroll:true}); });
let st; window.addEventListener('scroll',()=>{ clearTimeout(st); st=setTimeout(()=>history.replaceState({y:window.scrollY},''),120); },{passive:true});
window.addEventListener('popstate',ev=>{ clearTimeout(st); const e=find(location.hash); open(e?e.closest('.panel'):home);
  if(ev.state&&ev.state.y!==undefined) window.scrollTo(0,ev.state.y); else if(e) place(e); else window.scrollTo(0,0); });
const e=find(location.hash), back=history.state; open(e?e.closest('.panel'):home);
if(back&&back.y!==undefined) window.scrollTo(0,back.y);
else if(e){ const put=()=>{ if(e!==e.closest('.panel').querySelector('section')) e.scrollIntoView(); else window.scrollTo(0,barTop()); };
  put(); if(document.fonts) document.fonts.ready.then(put); }      // the web font can change heights
})();
"""


def _error_bars(st: dict) -> str:
    rows = [("Ignore tyre wear", st["err"]["fuel_only"], "#5b636b"),
            ("Assume a typical race", st["err"]["typical"], "#5b636b"),
            ("This track's history", st["err"]["track_history"], "#5b636b"),
            ("+ this weekend's practice", st["err"]["weekend"], "var(--model)"),
            ("Hindsight: fitted on the race itself", st["err"]["hindsight"], "#5b636b")]
    at = lambda v: 100 * v / 1.75
    out = "".join(f'<div class="row"><span class="lab">{lab}</span><div class="t"><span style="width:{at(v):.1f}%;background:{col}"></span>'
                  f'<i style="left:{at(st["floor"]):.1f}%"></i><b class="num" style="left:{at(v):.1f}%">{v:.2f} s</b></div></div>'
                  for lab, v, col in rows)
    return (f'<div class="err">{out}<p class="note">Dashed line, {st["floor"]:.2f} s: even two matched stints differ this much.</p></div>')


def _ci_words(x: dict, unit: str = "places") -> str:
    """'0.36 places better (95% interval +0.05 to +0.69)', positive meaning better."""
    e, (lo, hi) = x["estimate"], x["95% interval"]
    way = "better" if e >= 0 else "worse"
    sure = "" if lo > 0 or hi < 0 else ", not clearly different from zero"
    size = "no difference on average" if abs(e) < 0.005 else f"{abs(e):.2f} {unit} {way}"
    return f"{size} (95% interval {lo:+.2f} to {hi:+.2f}{sure})"


COLOUR = {"S": "var(--soft)", "M": "var(--medium)", "H": "var(--hard)", "I": "#43a25f", "W": "#5b7fd6"}      # Pirelli's own colours
OTHER = "#7b848c"                                    # a set the timing feed didn't name
NAME = {"SOFT": "Soft", "MEDIUM": "Medium", "HARD": "Hard"}
NAME_LETTER = {"S": "soft", "M": "medium", "H": "hard", "I": "intermediate", "W": "wet"}
DRY = {"S": "SOFT", "M": "MEDIUM", "H": "HARD"}


def _plan_bar(stints: list, total: int) -> str:
    """stints: [('S', 14), ('M', 20)] drawn as one bar, each stint as long as its share of the race."""
    spans = "".join(f'<span style="width:{100 * n / total:.2f}%;background:{COLOUR.get(c, OTHER)}"></span>' for c, n in stints)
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


def _lane(name: str, stints: list, params: dict, laps: int, ymax: float, faint: set = frozenset()) -> str:
    """One row of the opening chart: wear climbs through each stint and drops to zero at the stop."""
    shapes, peaks, labels, said, start = "", "", "", [], 0
    for i, (c, n) in enumerate(stints):
        ys, share, tyre = _wear(params, c, n), n / laps, NAME_LETTER.get(c, "unnamed tyre")
        x = lambda a: 100 * (start + a) / laps
        said.append(f"{tyre} for {n} laps" + (f", {ys[-1]:.1f} seconds a lap slower by the end" if ys else ""))
        if ys:
            pts = " ".join(f"{x(a):.2f},{100 - 100 * y / ymax:.2f}" for a, y in enumerate(ys))
            shapes += f'<polygon points="{x(0):.2f},100 {pts} {x(n):.2f},100" fill="{COLOUR[c]}"{" opacity=.4" if c in faint else ""}/>'
            if share >= .14:                         # shorter stints have no room for the number
                peaks += f'<span class="peak num" style="left:{x(n):.2f}%;top:{100 - 100 * ys[-1] / ymax:.2f}%">+{ys[-1]:.1f} s</span>'
        else:                                        # wet-weather tyres have no wear model: a flat block, no number
            shapes += f'<rect x="{x(0):.2f}" y="88" width="{100 * share:.2f}" height="12" fill="{COLOUR.get(c, OTHER)}"/>'
        text = f"{tyre}, {n} laps" if i == 0 and share >= .3 else f"{tyre} {n}" if share >= .4 or (share >= .2 and len(tyre) < 7) else f"{c}{n}" if share >= .09 else ""
        labels += f'<span style="left:{x(0):.2f}%">{text}</span>'
        start += n
    return (f'<div class="lane" role="img" aria-label="{name}: {"; then ".join(said)}."><p class="name">{name}</p><div class="plot">'
            f'<svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true">{shapes}</svg>{peaks}</div>'
            f'<div class="laps">{labels}</div></div>')


def _wear(params: dict, c: str, laps: int) -> list:
    """Seconds a lap slower than a new tyre at each age. Never falls with age, as in the pit-plan search.
    Empty for tyres the model doesn't cover (intermediates and wets)."""
    if c not in DRY:
        return []
    out, m = [], 0.0
    for a in range(laps + 1):
        m = max(m, params[f"wear_{DRY[c]}"] * a + params[f"curve_{DRY[c]}"] * a * a / 100)
        out.append(m)
    return out


def _opening_chart(f: dict, plan: list) -> str:
    """The forecast plan above what the winner did. The winner's lane uses the wear fitted on that race when
    output/wear_by_race.csv has it (run.py writes it), and the forecast's own wear until then."""
    top = f.get("after the race", {}).get("top 10 plans", [])
    lanes = [("Forecast, before the race", plan, f["params"], set())]
    note = "Measured against a new tyre, with fuel burn taken out. Forecast wear is uncertain: its ranges are in the table below."
    if top:
        w = pd.read_csv(OUT / "wear_by_race.csv")
        w = w[(w["year"] == f["year"]) & (w["race"] == f["race"])]
        won = _parse(top[0]["plan"])
        who = undercut.NAMES.get(top[0]["driver"], top[0]["driver"])
        if len(w):
            real = w.iloc[0].to_dict()
            few = {c for c, _ in won if c in DRY and real[f"laps_{DRY[c]}"] < 100}
            note += " The winner's lane uses wear fitted across the whole field, not just their own laps."
            if few:
                note += " Faded: too few clean laps on that tyre to be sure."
        else:
            real, few = f["params"], set()
            note += " Both lanes use the forecast's wear."
        if any(c not in DRY for c, _ in won):
            note += " Flat blocks are tyres the wear model doesn't cover."
        lanes.append((f"What the winner did ({who})", won, real, few))
    laps = max(sum(n for _, n in s) for _, s, _, _ in lanes)
    ymax = 1.28 * max([y for _, s, p, _ in lanes for c, n in s for y in _wear(p, c, n)[-1:]] + [0.5])       # headroom for the labels
    return (f'<figure class="saw"><p class="key">Each slope is a set of tyres losing time, in seconds a lap. A new slope is a pit stop.</p>{"".join(_lane(n, s, p, laps, ymax, few) for n, s, p, few in lanes)}'
            f'<figcaption class="note">{note}</figcaption></figure>')


def _about(x: float) -> str:
    """A share in plain words, for the Overview: 0.48 is 'about half'."""
    words = {.1: "one time in ten", .2: "one time in five", .25: "a quarter of the time", 1 / 3: "a third of the time", .4: "two times in five",
             .5: "half the time", .6: "three times in five", 2 / 3: "two thirds of the time", .75: "three quarters of the time"}
    return "about " + words[min(words, key=lambda k: abs(k - x))]


def wear_by_track(min_races: int = 4) -> tuple[str, str]:
    """Seconds a lap lost after 20 laps, by track. Returns a five-bar summary for the Overview and the full
    list for the Races tab, where every race since 2018 is a dot."""
    w = pd.read_csv(OUT / "wear_by_race.csv")

    def lost(r) -> float:                            # the race's tyres, weighted by how many clean laps each ran
        used = [(r[f"laps_{k}"], _wear(r, c, 20)[-1]) for c, k in DRY.items() if r[f"laps_{k}"] >= 100]
        return sum(n * v for n, v in used) / sum(n for n, _ in used) if used else float("nan")

    w["lost"] = w.apply(lost, axis=1)
    w["place"] = [_track_label(a, b) for a, b in zip(w["race"], w["year"])]
    g = w.dropna(subset=["lost"]).groupby("place")["lost"]
    med = g.median()[g.count() >= min_races].sort_values(ascending=False)
    top = 0.25 + max(g.get_group(t).max() for t in med.index)
    linked = {t["track"] for t in explorer_data()}
    rows = ""
    for t, m in med.items():
        dots = "".join(f'<i style="left:{100 * v / top:.1f}%"></i>' for v in g.get_group(t))
        name = f'<a href="#explorer" data-track="{t}">{t}</a>' if t in linked else f'<span class="muted">{t}</span>'
        rows += (f'<div class="wt" title="{t}: {g.count()[t]} races">{name}<div class="t" aria-hidden="true">{dots}<b style="left:{100 * m / top:.1f}%"></b></div>'
                 f'<span class="num">{m:.1f} s</span></div>')
    bars = [(t, med[t], "var(--model)") for t in med.index[:2]] + [("Typical", w["lost"].median(), "#7b848c")] \
        + [(t, med[t], "var(--model)") for t in med.index[-2:]]
    short = "".join(f'<div class="row"><span class="lab">{t}</span><div class="t"><span style="width:{76 * v / med.iloc[0]:.1f}%;background:{col}"></span>'
                    f'<b class="num" style="left:{76 * v / med.iloc[0]:.1f}%">{v:.1f} s</b></div></div>' for t, v, col in bars)
    summary = f'''<section id="wear"><h2>Some tracks wear tyres out much faster</h2>
<p>How much slower each lap is after 20 laps on the same tyres.</p>
<div class="err simple">{short}</div>
<p><a href="#by-track">See all {len(med)} tracks</a></p></section>'''
    return summary, (f'''<section id="by-track">
<h2>{med.index[0]} is hardest on tyres, {med.index[-1]} and {med.index[-2]} the easiest</h2>
<p class="read">Seconds a lap lost after 20 laps on a set. Each small dot is one race since 2018, and the large dot is the track's median.
Pick a track to see its latest race above.</p>
<div class="wts">{rows}</div>
<p class="note read" style="margin-top:12px">Tracks with at least {min_races} races. The same track can wear very differently from year to year, so neighbours in the list
are often too close to call. Each race averages its tyres by the clean laps they ran.</p>
</section>''')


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
    after = f.get("after the race")
    stops_word = lambda k: {0: "no", 1: "one", 2: "two", 3: "three", 4: "four"}.get(k, str(k))
    n_stops = len(plan) - 1
    title = f'{_track_label(f["race"], f["year"])} {f["year"]}, forecast {stops_word(n_stops)} stop{"" if n_stops == 1 else "s"}'
    if after and after.get("top 10 plans"):
        won = after["top 10 plans"][0]["plan"].count(">")
        title += f", won with {stops_word(won)}" if won != n_stops else f", and {stops_word(won)} won it"
    plan_words = " then ".join(f"{NAME_LETTER[c]} for {n} laps" for c, n in plan)
    alt = [(x.split()[0][0], int(x.split()[1])) for x in f["plan"].get("best plan without softs", [])]
    alt_html = "" if not alt else (
        f'<p class="note" style="margin-top:14px">Best plan without softs, {f["plan"]["slower without softs by (s)"]:.1f} s slower over the race: '
        f'{" then ".join(f"{NAME_LETTER[c]} for {n} laps" for c, n in alt)}.</p>{_plan_bar(alt, total)}')
    head = f"""
<section id="latest">
<h2>Latest race: {title}</h2>
{_opening_chart(f, plan)}
<div class="read" style="margin-top:32px">
<p>Forecast made {made}, after the last practice session and before the race, and saved to GitHub so the time can't be changed
afterwards ({link}). It uses {f["uses"]["races before this one"]} earlier races and {f["uses"]["practice long runs this weekend"]}
long runs from that weekend's practice.</p>
</div>
<div class="latest{" scored" if after else ""}">"""
    fc_html = f"""
<div>
<h3>The forecast</h3>
<p>Pit plan: {plan_words}. If a safety car is out near the stop, stop then.</p>
{alt_html}
<table class="small"><tr><th scope="col">Tyre</th><th scope="col">Time lost after 20 laps</th><th scope="col">Could differ by (80% range)</th></tr>{wear}</table>
</div>"""
    if not after:
        return head + fc_html + """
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
            used = " and ".join(sorted({NAME_LETTER.get(x, "unnamed tyre") + "s" for x in second if x != plan[1][0]}))
            if hit == len(second):
                tyre_text = f" All of them used {fc}s for the second stint, as forecast."
            elif hit == 0:
                tyre_text = f" The forecast said {fc}s for the second stint, but all of them used {used}."
            else:
                tyre_text = f" The forecast said {fc}s for the second stint: {hit} of {len(second)} used them, the others {used}."
        verdict += f"<p><b>Pit plan:</b> {stop_text}{tyre_text}</p>"
    verdict += '<p class="note">One race proves little. The next forecast appears here after the last practice session of the next race.</p>'
    letters = lambda p: "".join(f'<span style="width:{100 * n / total:.2f}%;background:{COLOUR.get(c, OTHER)}">{c}{n}</span>'
                                for c, n in _parse(p))
    plans = "".join(f'<div class="r"><span>{t["position"]}. {t["driver"]}</span><div class="bar">{letters(t["plan"])}</div></div>' for t in top)
    seen = {c for t in top for c, _ in _parse(t["plan"])}
    key = ", ".join(f"{k} {v}" for k, v in NAME_LETTER.items() if k in seen)
    top_html = "" if not top else (f'<h3 style="margin-top:28px">What the top 10 ran</h3><p class="note" style="margin:0">Tyre and laps on each set: {key}.</p>'
                                   f'<div class="grid10">{plans}</div>')
    return head + fc_html + f"""
<div class="happened">
<h3>What happened</h3>
{verdict}
<table class="small"><tr><th scope="col">Tyre</th><th scope="col">Clean stints</th><th scope="col">Typical miss, 20 laps</th><th scope="col">Inside the range</th></tr>{rows}</table>
<p class="note">A compound with only one or two clean stints says little either way.</p>
</div>
<div>{top_html}</div>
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
    first, second = undercut.headline()
    track_summary, track_chart = wear_by_track()
    latest = latest_section()
    pit = pd.read_csv(OUT / "strategy_holdout.csv")["pit_loss"].median()
    findings = f"""<section id="findings"><h2>What I found</h2>
<div class="found">
<div><h3>Tyre wear can be predicted before a race, but only roughly.</h3>
<p>After 20 laps, the forecast lap time is off by {st['err']['weekend']:.2f} seconds on average. Ignoring wear, it's {st['err']['fuel_only']:.2f}.
<a href="#forecast">See the accuracy</a></p></div>
<div><h3>The model's pit stops work as well as the teams' own, but no better.</h3>
<p>I reran {rp["races"]} past races on a computer with each set of stops, and the average finish came out level. <a href="#replay">See the replay</a></p></div>
<div><h3>A driver close behind who stops first gets ahead {_about(first)}.</h3>
<p>If the car in front stops first instead, they get ahead only {_about(second)}. <a href="#undercut">See when it works</a></p></div>
</div></section>
{track_summary}"""
    body = f"""
<div class="wrap">
<header class="top"><span><a class="name" href="#findings">F1 Tyre Degradation</a> <a class="by" href="https://hughod.com/">by Hugh O'Donnell</a></span>
<a href="{REPO}">Code<span class="wide"> on GitHub</span></a></header>

<h1>When F1 tyres wear out, and when to stop</h1>
<p class="lede">Formula 1 tyres get slower as they wear, but a pit stop for new ones costs about {pit:.0f} seconds.
I built a model that predicts the wear and picks when to stop.</p>

<nav class="tabbar" aria-label="Parts of this page"><div class="tabs">
<a href="#findings">Overview</a><a href="#explorer">Races</a><a href="#undercut">Pitting early</a><a href="#forecast">Accuracy</a><a href="#method">Method</a>
</div></nav>
<noscript><p class="note" style="margin-top:16px">The interactive charts need JavaScript. Everything else is below.</p></noscript>

<div class="panel on" id="overview">
{findings}
</div>

<div class="panel" id="races">
<p class="jump"><a href="#explorer">Every track</a><a href="#by-track">Wear by track</a>{'<a href="#latest">Latest race</a>' if latest else ""}</p>
<section id="explorer">
<div class="read">
<h2>Every track's latest race</h2>
<p>The forecast against what happened, averaged over every track. Pick one to see its race, and the model's pit plan beside the winner's.</p>
</div>
<label class="trackselect"><span class="note">Track</span> <select id="trackselect"></select></label>
<div class="tracks" role="group" aria-label="Choose a track"></div>
<div class="explorer">
  <figure style="margin:0">
    <svg id="curves" class="chart" viewBox="0 0 720 380" role="img" aria-label="Wear curves for the chosen track"></svg>
    <div class="legend"><span><i></i>What happened (fitted on the race)</span><span><i class="dash"></i>Forecast from earlier races</span>
    <span><i style="border-color:var(--soft)"></i>Soft</span><span><i style="border-color:var(--medium)"></i>Medium</span><span><i style="border-color:var(--hard)"></i>Hard</span></div>
    <figcaption class="note" style="margin-top:8px">Seconds slower than a new tyre, with fuel burn and each driver's pace taken out.
    A compound with too few clean laps in the race has only its forecast drawn. These forecasts and pit plans use earlier races only,
    not that weekend's practice, so they can differ from the forecast saved before the latest race.</figcaption>
  </figure>
  <aside id="side" class="side" aria-live="polite"></aside>
</div>
</section>
{track_chart}
{latest}
<p class="next"><a href="#undercut">Next: when pitting early works</a></p>
</div>

<div class="panel" id="pit-early">
{undercut.section(_track_label)}
<p class="next"><a href="#forecast">Next: how good the forecasts and plans are</a></p>
</div>

<div class="panel" id="results">
<p class="jump"><a href="#forecast">Wear forecasts</a><a href="#strategy">Pit plans</a><a href="#replay">Finishing positions</a></p>
<section id="forecast">
<div class="read">
<h2>Can wear be forecast before the race?</h2>
<p>For {st['stints']:,} stints from the 2024 to 2026 seasons, I forecast how much time each would lose using only earlier races and
that weekend's practice, then compared with what happened. The error below is for a 20-lap stint.</p>
</div>
{_error_bars(st)}
<div class="read">
<p>Modelling wear at all is most of the gain. The dashed line is the part nobody can forecast: two stints from the same race,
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
the tyres really wore that day. These plans, and the replay below, use earlier races only, not that weekend's practice.</p>
</div>
<div class="facts">
  <div class="fact"><div class="big">{100 * sg['stops match hindsight']:.0f}%</div><p>of plans chose the same number of stops as the model's own best plan in hindsight.</p></div>
  <div class="fact"><div class="big">{100 * sg['stops match winner']:.0f}%</div><p>matched the winner, about as often as the hindsight plan itself ({100 * sg['hindsight stops match winner']:.0f}%).</p></div>
  <div class="fact"><div class="big">{100 * sg['plan uses soft']:.0f}%</div><p>of plans use softs. Only {100 * sg['winner used soft']:.0f}% of winners did.</p></div>
</div>
<div class="read" style="margin-top:28px">
<p>The soft tyre is the weak spot, and the choice is usually close: where a plan uses softs, it beats the best plan without them by
a median of {sg['when the plan uses softs, faster than the best plan without them by, median s']:.1f} s over the whole race. The <a href="#explorer">Races tab</a> shows both.</p>
<p>Softs probably look better in race data than they are. In practice they lose more time per lap than mediums, but in races the two wear
about the same, most likely because drivers nurse them over short stints. The model takes that at face value and plans longer soft
stints than teams run.</p>
<details class="more"><summary>What the model can't see about softs</summary>
<p>Teams may have other reasons it can't see: some of their softs are used sets, drivers manage their pace to
make a set last, and softs grain, overheat and fall off a cliff. The order of the stints makes no difference to the model, so each
plan follows the order teams have used most.
Whenever extra data nudged the plans toward what teams actually do, the lap-time model scored the result as slower.
A model built on lap times alone can't settle that argument, so I scored the plans on finishing position too.</p></details>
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
<p><b>Read the model as level with the teams, and the safety-car rule as promising, not proven.</b> Four cautions:</p>
<ul class="cautions"><li>The other cars don't react to the replayed one, so undercuts and covering stops aren't in it.</li>
<li>Stops under a safety car are assumed to cost half the usual time.</li>
<li>Every stint is replayed on new tyres, though teams sometimes start on used ones.</li>
<li>The replay judges plans with the same wear model they came from. The best plan in hindsight finishes
{rp_ci["best plan in hindsight vs team's plan (the replay's home advantage)"]["estimate"]:.2f} places ahead of the teams here,
which is how much any plan of this kind is flattered.</li></ul>
</div>
</section>

<p class="next"><a href="#method">Next: how it works, and what I tried</a></p>
</div>

<div class="panel" id="how">
<p class="jump"><a href="#method">Fuel and tyres</a><a href="#tried">What I tried</a></p>
<section id="method" class="read">
<h2>Separating fuel from tyres</h2>
<p>Each race's wear is forecast from earlier races and that weekend's practice. I tested the forecasts, and pit plans built from
earlier races alone, on 2024 to 2026, seasons the model never saw while it was being built.</p>
<p>Within a stint, the fuel load falls and the tyres age together, lap after lap, so the two effects can't be told apart.
A pit stop breaks the link: the tyres start again from new while the fuel keeps burning. Because drivers stop on different
laps, every race has enough of those resets to separate them. Cars get about six hundredths of a second faster per lap from
burning fuel and the track rubbering in together, in the range expected for fuel alone.</p>
<p>Only laps that show real pace count: no safety cars, no pit laps, no lap 1, and no laps stuck within two seconds of the car
in front. That last filter matters most. Without it the soft tyre looks slow, because softs are used at the start, when
the field is still queued up. That leaves {st['races']} races and {st['long_runs']:,} practice long runs to learn from.</p>
</section>

<section id="tried">
<div class="read"><h2>What I tried, and what held up</h2>
<p>Every idea was tuned on seasons up to 2023 and then tested on 2024 to 2026, races it had never seen.
These are the ones that held up.</p></div>
<table>{idea_rows}</table>
<details class="more"><summary>Show the {n_other} that didn't</summary><table>{other_rows}</table></details>
</section>
</div>

<footer><p>Lap times for 2018 to 2026 come from <a href="https://github.com/TracingInsights">TracingInsights</a>, which archives
Formula 1's official timing. The tyres Pirelli brought to each race are listed on GitHub with their sources. This is an unofficial
project, not associated with Formula 1 or Pirelli.</p>
<p>The code, the data and the full write-up are <a href="{REPO}">on GitHub</a>. More of my projects are at <a href="https://hughod.com/">hughod.com</a>.</p></footer>
</div>"""
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>When F1 tyres wear out, and when to stop | Hugh O'Donnell</title>
<meta property="og:title" content="When F1 tyres wear out, and when to stop"><meta property="og:description" content="Tyre wear separated from fuel burn for {st['races']} F1 races since 2018, forecast before each race and tested on pit strategy, plus when pitting early gains a place."><meta property="og:image" content="https://hughod.com/f1-tyre-degradation/og.png"><meta property="og:image:width" content="1200"><meta property="og:image:height" content="630"><meta property="og:url" content="https://hughod.com/f1-tyre-degradation/"><meta property="og:type" content="website"><meta name="twitter:card" content="summary_large_image">
<meta name="description" content="Tyre wear separated from fuel burn for {st['races']} F1 races since 2018, forecast before each race and tested on pit strategy, plus when pitting early gains a place.">
<link rel="canonical" href="{SITE}">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@62..125,400..800&display=swap">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Ccircle cx='16' cy='16' r='12' fill='%2324282c' stroke='%23ee3b2b' stroke-width='6'/%3E%3C/svg%3E">
<script>document.documentElement.className="js"</script>
<style>{undercut.CSS}{CSS}</style></head><body>{body}
<script>{JS.replace("__DATA__", json.dumps(data))}</script>
<script>{undercut.script(_track_label)}</script>
<script>{TABS_JS}</script></body></html>"""
    DOCS.mkdir(exist_ok=True)
    (DOCS / "index.html").write_text(page)
    return str(DOCS / "index.html")
