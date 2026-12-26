"""Builds the project page, docs/index.html, from the files in output/. GitHub Pages serves docs/.
Everything the page shows is computed by run.py and experiments.py; nothing here is typed in by hand
except the explanatory text."""
import json
import re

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
          "Portuguese": "Portimão", "French": "Paul Ricard", "Russian": "Sochi", "Turkish": "Istanbul", "German": "Hockenheim",
          "Eifel": "Nürburgring", "Tuscan": "Mugello", "Sakhir": "Bahrain (outer)"}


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
    e = pd.read_csv(OUT / "strategy_holdout.csv")
    softs = e["winner_plan"].str.contains("S").groupby(e["year"]).agg(["sum", "size"])
    return {"err": err, "stop": float(e["pit_loss"].median()), "winner_softs": [(int(y), int(r["sum"]), int(r["size"])) for y, r in softs.iterrows()], "floor": s["noise_floor_holdout"]["unpredictable part, s per 20 laps (all pairs)"],
            "stints": int(len(w)), "ranges": s["ranges_holdout"], "strategy": st, "replay": s["replay_holdout"],
            "practice": s["practice_value_holdout"], "sc_window": s.get("settings", {}).get("safety-car window (laps)", 6),
            "rubber": x["Pirelli compound choices"]["median s lost after 20 laps, by rubber"],
            "races": int(pd.read_csv(OUT / "wear_by_race.csv")["race_id"].nunique()),
            "long_runs": int(len(pd.read_csv(OUT / "long_runs.csv")))}


CSS = r"""
:root{--asphalt:#111416;--kerb:#1c2124;--line:#2b3136;--chalk:#f3f4f0;--dust:#a9b0b6;--context:#69727a;
--soft:#ff4a36;--medium:#ffcf33;--hard:#ffffff;--model:#7cc3ef;
--wide:"Archivo",system-ui,sans-serif;--answer:800 clamp(27px,3.7vw,40px)/1.08 var(--wide);--stretch:125%}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%;color-scheme:dark}
body{margin:0;background:var(--asphalt);color:var(--chalk);font:400 17px/1.6 var(--wide);font-stretch:100%}
a{color:var(--chalk);text-decoration-color:var(--dust);text-underline-offset:3px}
a:hover{text-decoration-color:var(--chalk)}
:focus-visible{outline:2px solid var(--chalk);outline-offset:3px;border-radius:2px}
.wrap{max-width:1080px;margin:0 auto;padding:0 24px}
.read{max-width:66ch}
header.top{display:flex;flex-wrap:wrap;justify-content:space-between;gap:6px 24px;align-items:center;padding:8px 0 0;color:var(--dust);font-size:.92rem}
header.top a{color:var(--dust);display:inline-flex;align-items:center;min-height:44px}
header.top .name{color:var(--chalk);font-weight:700;font-stretch:112%;font-size:1.02rem;text-decoration:none;margin-right:8px;white-space:nowrap}
header.top .by{font-size:.86rem;white-space:nowrap}
h1,h2,h3{font-stretch:125%;font-weight:800;line-height:1.02;letter-spacing:-.01em;margin:0}
.trackselect{display:block;margin:0 0 16px}
.trackselect select{font:600 1rem var(--wide);color:var(--chalk);background:var(--kerb);border:1px solid var(--line);border-radius:4px;padding:8px 10px;margin-left:8px;min-height:44px}
.trackselect select,#attempts select{-webkit-appearance:none;appearance:none;padding-right:34px;background:var(--kerb) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='8'%3E%3Cpath d='M1 1.5l5 5 5-5' fill='none' stroke='%23f3f4f0' stroke-width='2'/%3E%3C/svg%3E") no-repeat right 12px center}
table.small{font-size:.9rem;margin:18px 0 8px}
table.small th{width:auto}
h2{font-size:clamp(1.45rem,2.8vw,2.1rem);margin:0 0 14px;text-wrap:balance}
h3{font-size:1.15rem;margin:0 0 6px}
p{margin:0 0 1em}
section{padding:40px 0 0;scroll-margin-top:48px}
section+section{padding-top:72px}
.muted{color:var(--dust)}
.num{font-variant-numeric:tabular-nums;font-stretch:112%;font-weight:700}

/* explorer */
.explorer{display:grid;grid-template-columns:minmax(0,1fr) 300px;gap:28px;align-items:start}
@media (max-width:860px){.explorer{grid-template-columns:minmax(0,1fr)}}
.chart{width:100%;height:auto;display:block}
.chart text{fill:var(--dust);font:500 13px var(--wide)}
.chart .name{fill:var(--chalk);font-weight:700;font-size:15px}
.chart .grid{stroke:var(--line);stroke-width:1}
.legend{display:flex;flex-wrap:wrap;gap:16px;margin:10px 0 0;font-size:.9rem;color:var(--dust)}
.legend i{display:inline-block;width:22px;height:0;border-top:3px solid var(--dust);vertical-align:middle;margin-right:6px}
.legend i.dash{border-top-style:dashed}
.side h3{font-size:1.5rem}
.side .pirelli{display:flex;gap:6px;margin:12px 0 18px}
.tyre{display:inline-flex;align-items:center;justify-content:center;width:52px;height:52px;border-radius:50%;
border:7px solid;font:800 .85rem var(--wide);font-stretch:112%;background:var(--asphalt);color:var(--chalk)}
.plans{margin:6px 0 0}
.plan{margin:0 0 14px}
.plan .who{font-size:.9rem;line-height:1.4;color:var(--dust);margin:0 0 5px}
.plan .who b{display:block;color:var(--chalk);font-weight:600}
.bar{display:flex;height:18px;border-radius:3px;overflow:hidden;background:var(--kerb)}
.bar span{display:block;height:100%;border-right:2px solid var(--asphalt)}
.bar span:last-child{border-right:0}
.side .bar{height:32px}.side .bar span{color:#14171a;font-weight:700;font-size:.86rem;line-height:32px;padding-left:7px;white-space:nowrap;overflow:hidden}
.bar span,.rows .t span,.cols span,.gaps span,.gap,.uc-row .t *{-webkit-print-color-adjust:exact;print-color-adjust:exact}
.note{font-size:.92rem;color:var(--dust)}


/* the opening chart: wear climbing through each stint and dropping at each stop */
.saw{margin:22px 0 0}
.saw .lane{margin:0 0 20px}
.saw .name{font-weight:700;font-size:1rem;margin:0}
.saw .plot{position:relative;height:clamp(104px,15vw,150px);border-bottom:1px solid var(--dust)}
.saw svg{position:absolute;left:0;top:0;width:100%;height:100%}
.saw .peak{position:absolute;transform:translate(-100%,-100%);font-size:.88rem;line-height:1.35;padding-right:2px;white-space:nowrap}
.saw .laps{position:relative;height:1.7em;font-size:.88rem;color:var(--dust)}
.saw .laps span{position:absolute;top:4px;white-space:nowrap}

/* what the top 10 ran */
.grid10{margin:10px 0 0}
.grid10 div.r{display:grid;grid-template-columns:8em 1fr;align-items:center;margin:0 0 5px;font-size:.9rem;color:var(--dust)}
.grid10 .bar{height:21px}
.grid10 .bar span{color:#14171a;font-weight:700;font-size:.8rem;line-height:21px;padding-left:6px}

/* tabs */
.tabbar{position:sticky;top:0;z-index:5;margin-top:14px;background:var(--asphalt);box-shadow:0 0 0 100vmax var(--asphalt);clip-path:inset(0 -100vmax);border-bottom:1px solid var(--line)}
.tabs{display:flex;gap:28px}
.tabs a{display:flex;align-items:center;min-height:48px;font-weight:600;color:var(--dust);text-decoration:none;white-space:nowrap}
.tabs a:hover{color:var(--chalk)}
.tabs a[aria-selected=true]{color:var(--chalk);box-shadow:inset 0 -3px var(--chalk)}
.js .panel:not(.on){display:none}
section:focus{outline:none}
.wts{margin:20px 0 0}
.wt{display:grid;grid-template-columns:7.2em 1fr 3em;gap:12px;align-items:center;min-height:44px;border-top:1px solid var(--line);font-size:.95rem}
.wt a{display:flex;align-items:center;min-height:44px}
.wt .t{position:relative;align-self:stretch;background:repeating-linear-gradient(90deg,var(--line) 0 1px,transparent 1px var(--step))}
.wt.ax{border-top:0;min-height:26px;color:var(--dust);font-size:.88rem}.wt.ax .t{background:none}.wt.ax .t span{position:absolute;transform:translateX(-50%);white-space:nowrap}
#by-track p{max-width:66ch}
.wt i{position:absolute;top:calc(50% - 3px);width:6px;height:6px;margin-left:-3px;border-radius:50%;background:var(--dust);opacity:.55}
.wt b{position:absolute;top:calc(50% - 6px);width:12px;height:12px;margin-left:-6px;border-radius:50%;background:var(--model)}
.side dl{margin:14px 0}.side dl div{display:flex;justify-content:space-between;gap:12px;padding:8px 0;border-top:1px solid var(--line)}
.side dt{color:var(--dust)}.side dd{margin:0;white-space:nowrap}
ul.cautions{margin:0 0 1em;padding-left:1.15em}ul.cautions li{margin:0 0 .5em}
@media print{.js .panel:not(.on){display:block}.tabbar{position:static}.go,.go .ty,.gap{animation:none!important}}

table{border-collapse:collapse;width:100%;font-size:.96rem}
td,th{padding:12px 14px 12px 0;border-top:1px solid var(--line);vertical-align:top;text-align:left}
th{font-weight:700;width:34%}
td{color:var(--dust)}table.small td{color:var(--chalk)}
.verdict{display:inline-block;font-weight:700;color:var(--chalk);margin-right:6px}
footer{margin:56px 0 48px;padding-top:18px;border-top:1px solid var(--line);color:var(--dust);font-size:.92rem}
@media (max-width:600px){
.wrap{padding:0 16px}
header.top{flex-wrap:nowrap;gap:10px}header.top .name{font-size:.93rem;margin-right:4px}header.top .by{font-size:.8rem}header.top .wide{display:none}
.tabs{gap:0;justify-content:space-between}.tabs a{font-size:clamp(.82rem,3.9vw,.95rem)}
section+section{padding-top:56px}
table.small{font-size:.86rem}
}

/* the top of each section, its bars and its folds */
.line{color:var(--dust);margin:0}
.lead h2,#attempts h2,#tried h2{font:var(--answer);font-stretch:var(--stretch);letter-spacing:-.015em;margin:0 0 10px;text-wrap:balance}
.lead .show{min-width:0}
.fold{scroll-margin-top:52px;border-top:1px solid var(--line)}
.fold+.fold{margin-top:0}.fold:last-of-type{border-bottom:1px solid var(--line)}
.fold>.in{max-width:760px}.fold.wide>.in{max-width:none}
.fold>summary{scroll-margin-top:60px;cursor:pointer;min-height:50px;display:flex;align-items:center;justify-content:space-between;gap:12px;font-weight:600;list-style:none}
.fold>summary::-webkit-details-marker{display:none}
.fold>summary::after{content:"+";font-size:1.4rem;font-weight:500;line-height:1;color:var(--dust)}
.fold[open]>summary::after{content:"−"}
.fold>summary:hover{text-decoration:underline;text-underline-offset:3px}
.fold>.in{padding:4px 0 18px}
.folds{margin:28px 0 0}
.under{margin:26px 0 0;max-width:66ch}
.key2{display:flex;flex-wrap:wrap;gap:6px 18px;font-size:.92rem;color:var(--dust);margin:14px 0 0}
.key2 i{display:inline-block;width:12px;height:12px;margin-right:6px;vertical-align:-1px;background:var(--model)}
.key2 i.o{background:var(--context)}
.rows .r{display:grid;align-items:center;gap:14px;margin:0;min-height:44px;color:inherit;text-decoration:none}
.rows .t{position:relative;height:26px;margin-right:3.4em}      /* room for the number after a full bar */
.rows .t span{display:block;height:100%}
.rows .v{font-weight:700}
.rows a.r:hover .n{text-decoration:underline}
.three{display:grid;grid-template-columns:repeat(3,1fr);gap:clamp(14px,4vw,40px)}.three p{font-weight:700;margin:0 0 12px;white-space:nowrap}
.three .sketch{height:170px;border-bottom:1px solid var(--context)}
.side{margin:28px 0 0}
.side .plans{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:10px 32px;margin:0 0 14px}
.side .plans{margin-top:18px}
@media (min-width:861px){.side .plans{grid-template-columns:1fr 1fr}}
.sketch{position:relative}.sketch svg{display:block;width:100%;height:100%;overflow:visible}
.sketch path{fill:none;vector-effect:non-scaling-stroke}
section{padding-top:32px}section+section{padding-top:80px}
.lead .say{max-width:900px}.lead .show{margin:24px 0 0}
.tabs a{font-size:17px}.tabs a[aria-selected=true]{box-shadow:inset 0 -4px var(--chalk)}
.cols{display:none}
@media (min-width:860px){.show>.short{display:none}
.cols{display:grid;grid-auto-flow:column;grid-auto-columns:1fr;gap:7px;height:300px;margin:0 0 96px}
.cols .c{min-width:0;display:flex;flex-direction:column;justify-content:flex-end;height:100%;text-decoration:none;position:relative}
.cols .c span{background:var(--model);border-radius:2px 2px 0 0}.cols div.c span{background:var(--context)}.cols a:hover span,.cols a.on span{background:var(--chalk)}
.cols .c b{font-size:13px;font-stretch:100%;text-align:center;padding-bottom:4px}
.cols .c em{font-style:normal;font-size:14px;position:absolute;top:100%;right:50%;margin-top:8px;white-space:nowrap;transform:rotate(-45deg);transform-origin:100% 0}}
.rows .r{grid-template-columns:15.5em 1fr;min-height:54px}
.rows .t{height:38px}
.rows .t .v{position:absolute;top:0;line-height:38px;padding-left:10px;font-size:1.15rem;white-space:nowrap}
.greykey{display:none}@media (min-width:860px){.greykey{display:block;margin:-6px 0 0}}
.three .sketch{height:168px}
.gaps{display:grid;grid-template-columns:repeat(3,1fr);gap:clamp(18px,5vw,64px);height:340px}
.gaps .g{display:grid;grid-template-rows:1fr auto;gap:10px}
.gaps .p{display:grid;grid-template-columns:1fr 1fr;gap:6px;align-items:end}
.gaps .p div{display:flex;flex-direction:column;justify-content:flex-end;height:100%;font-weight:700;font-size:clamp(1.05rem,2.4vw,1.6rem)}
.gaps .p span{display:block;background:var(--context);border-radius:3px 3px 0 0}.gaps .p div:first-child span{background:var(--model)}
.gaps .p div:last-child b{color:var(--dust)}
h1{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
h2.hero{font-size:clamp(33px,6vw,68px);line-height:1;letter-spacing:-.02em;margin:0 0 14px;max-width:13em}
#start .line{font-size:clamp(1.05rem,1.7vw,1.25rem)}#start{padding-top:clamp(28px,4vw,44px);scroll-margin-top:200px}
.asks{display:grid;grid-template-columns:repeat(3,1fr);gap:0 28px;margin:26px 0 0}
.asks a{display:flex;align-items:center;justify-content:space-between;gap:12px;min-height:58px;border-top:2px solid var(--chalk);font-weight:700;text-decoration:none;font-size:1.05rem}
.asks a::after{content:"";flex:none;width:9px;height:9px;border:solid;border-width:2.5px 2.5px 0 0;transform:rotate(45deg);margin-right:4px}.asks a:hover{color:var(--model);border-color:var(--model)}
.wait{--ty:clamp(44px,6vw,66px);margin:26px 0 22px}.wait p{margin:0 0 6px;font-weight:700}.wait .cap{font-weight:400;font-size:.85rem;margin:-8px 0 0}
.lane1{position:relative;height:var(--ty);margin:0 0 20px;overflow:hidden;border-bottom:2px solid var(--line)}
.lane1::after{content:"";position:absolute;right:0;top:0;bottom:0;border-right:3px solid var(--chalk)}
.go{position:absolute;inset:0}.ty{position:absolute;right:3px;top:0;width:var(--ty);height:var(--ty)}
.go.old{right:34%}
.gap{position:absolute;right:6px;width:calc(34% - 6px);top:12%;bottom:12%;background:var(--model);display:flex;align-items:center;justify-content:center;color:#111416;font-size:clamp(1rem,2.4vw,1.8rem);white-space:nowrap}
@media (prefers-reduced-motion:no-preference){
.go{animation:roll 2s linear .3s both}.go .ty{animation:spin 1s linear .3s 2}
.gap{animation:wipe .35s ease-out 2.4s both}}
@media (min-width:701px) and (max-height:720px){h2.hero{font-size:3rem}.wait{--ty:44px;margin:14px 0 12px}.lane1{margin-bottom:14px}.asks{margin-top:14px}}
@keyframes wipe{from{clip-path:inset(-10% 100% -10% 0)}to{clip-path:inset(-10% 0 -10% 0)}}
@keyframes roll{from{transform:translateX(calc(-100% + var(--ty)))}to{transform:none}}
@keyframes spin{to{transform:rotate(360deg)}}
@media (max-width:700px){.asks{grid-template-columns:1fr;gap:0}.asks a{min-height:50px;border-top:1px solid var(--line)}.asks a:last-child{border-bottom:1px solid var(--line)}}
.gaps .n{white-space:nowrap;border-top:1px solid var(--line);padding-top:8px;font-size:.98rem}
@media (max-width:600px){.cols{height:240px}.gaps{height:280px}.gaps .n{font-size:.86rem}.tabs a{font-size:clamp(12.5px,3.65vw,14px)}
.rows .r{grid-template-columns:1fr;gap:4px;margin:0 0 12px;min-height:0}.rows.short .r{grid-template-columns:6.6em 1fr;margin:0 0 4px;min-height:44px}table:not(.small) th,table:not(.small) td{display:block;width:auto}table:not(.small) th{padding:12px 0 2px}table:not(.small) td{border-top:0;padding:0 0 12px}.rows .t{height:28px}.rows .t .v{line-height:28px}}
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
  const W=Math.max(300, Math.round(svg.parentNode.clientWidth||720)), H=W<560?Math.round(W*0.78):440, L=46,R=W<560?70:86,T=36,B=44;
  svg.setAttribute('viewBox',`0 0 ${W} ${H}`);
  el('text',{x:0,y:13},svg).textContent='Seconds a lap lost';
  const series=[];
  if(!t) for(const c of COMP){ const m=average(c); if(m) series.push({c,kind:'forecast',pts:m.forecast},{c,kind:'actual',pts:m.actual}); }
  if(t) for(const c of COMP){
    series.push({c, kind:'forecast', pts:curve(t.forecast,c)});
    if(t.clean_laps[c]>=100) series.push({c, kind:'actual', pts:curve(t.actual,c)});
  }
  let ymax=Math.max(2, ...series.flatMap(s=>s.pts.map(p=>p[1])));
  ymax=Math.min(Math.ceil(ymax), 8);
  const y=v=>T+(H-T-B)*(1-Math.min(v,ymax)/ymax), step=ymax>4?2:1;
  const w=W-L-R, x=a=>L+w*a/AGE;
  for(let v=0; v<=ymax; v+=step){
    el('line',{x1:L,x2:L+w,y1:y(v),y2:y(v),class:'grid'},svg);
    el('text',{x:L-10,y:y(v)+4,'text-anchor':'end'},svg).textContent=v+' s';
  }
  for(let a=0;a<=AGE;a+=10) el('text',{x:x(a),y:H-B+22,'text-anchor':'middle'},svg).textContent=a;
  el('text',{x:(L+W-R)/2,y:H-6,'text-anchor':'middle'},svg).textContent='Laps on the tyre';
  // each tyre's name sits at the end of its line
  const ends=[];
  const drawn=[];
  for(const s of series.sort((a,b)=>(a.kind==='actual')-(b.kind==='actual'))){
    const hit=s.pts.findIndex(p=>p[1]>ymax), pts=hit<0?s.pts:s.pts.slice(0,hit+1);
    real=s.kind==='actual';
    const same=real&&drawn.some(o=>o.every((p,i)=>Math.abs(y(p[1])-y(s.pts[i][1]))<3)), up=same?4:0; if(real) drawn.push(s.pts);      // two lines on top of each other: show both
    const d=pts.map((p,i)=>(i?'L':'M')+x(p[0]).toFixed(1)+','+(y(p[1])-up).toFixed(1)).join('');
    el('path',{d, fill:'none', stroke:COL[s.c], 'stroke-width':real?4:2.2, 'stroke-dasharray':real?'':'7 6', class:'curve'},svg);
    if(real||!series.some(o=>o.c===s.c&&o.kind==='actual')) ends.push({c:s.c,y:y(pts[pts.length-1][1])-up});
  }
  ends.sort((a,b)=>a.y-b.y).forEach((e,i)=>{ if(i&&e.y-ends[i-1].y<18) e.y=ends[i-1].y+18; });
  const last=ends.length-1; if(last>=0) ends[last].y=Math.min(ends[last].y,H-B);
  for(let i=last-1;i>=0;i--) ends[i].y=Math.min(ends[i].y,ends[i+1].y-18);
  ends.forEach(e=>el('text',{x:L+w+8,y:e.y+5,class:'name',style:'fill:'+COL[e.c]},svg).textContent=e.c[0]+e.c.slice(1).toLowerCase());
  svg.setAttribute('aria-label', !t ? `Time lost to tyre wear, averaged over the latest race at each track where a tyre ran enough: forecast and actual, by compound` : `Time lost to tyre wear at ${t.track} ${t.year}: forecast and actual, by compound`);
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
      <p class="note">${of(d=>d.year===newest)} are ${newest} races, when winners used softs more often. The <a href="#replay">Pit plans tab</a> covers every dry race since 2024.</p>`;
    return;
  }
  const tyres = t.pirelli ? COMP.map(c=>`<span class="tyre" style="border-color:${COL[c]}" title="${c.toLowerCase()} was ${t.pirelli[c]}">${t.pirelli[c]}</span>`).join('') : '';
  s.innerHTML = `<h3>${t.track} ${t.year}: pit plans</h3>
    <p class="note">${t.laps} laps. A normal pit stop cost ${t.pit_loss.toFixed(0)} s.${t.safety_car?' There was a safety car, or a virtual one.':''}</p>
    ${t.pirelli?`<p class="note" style="margin:0">Pirelli's soft, medium and hard that weekend. C1 is the hardest rubber it makes.</p><div class="pirelli" aria-label="Pirelli compounds">${tyres}</div>`:''}
    <div class="plans"></div>
    <p class="note">Scored on how the tyres actually wore that day, the model's plan was ${t.plan_cost.toFixed(1)} s slower than the best plan in hindsight.</p>`;
  const box=s.querySelector('.plans');
  const rows=[['My model, before the race',t.plans.model],['Best plan in hindsight',t.plans.hindsight],['What the winner did',t.plans.winner]];
  if(t.no_softs) rows.splice(1,0,[`Best without softs, forecast ${t.no_softs.slower_by.toFixed(1)} s slower`,t.no_softs.plan]);
  for(const [label,plan] of rows){
    const d=document.createElement('div'); d.className='plan';
    d.innerHTML=`<div class="who"><b>${label}</b>${words(plan)}</div>`; const s=bar(plan, t.laps), sets=plan.split(' > '); s.setAttribute('role','img'); s.setAttribute('aria-label',words(plan));
    sets.forEach((q,i)=>{ const n=q.slice(1), k=n/t.laps, name={S:'Soft',M:'Medium',H:'Hard'}[q[0]]; s.children[i].textContent=k>.33?`${name}, ${n} laps`:k>.21?`${name} ${n}`:k>.07?n:''; });
    d.appendChild(s); box.appendChild(d);
  }
}
// one race in a sentence: what 20-lap-old tyres cost, weighted by the clean laps each tyre ran, against the forecast
function verdict(t){
  const c=COMP.filter(k=>t.clean_laps[k]>=100), n=c.reduce((s,k)=>s+t.clean_laps[k],0); if(!n) return null;
  const at=p=>c.reduce((s,k)=>s+t.clean_laps[k]*curve(p,k)[20][1],0)/n, a=at(t.actual), f=at(t.forecast), d=a-f;
  return {head:Math.abs(d)<.3?'tyres wore about as forecast':d>0?'tyres wore faster than forecast':'tyres wore less than forecast',
    few:c.length<3, line:`After 20 laps on a set they cost ${a.toFixed(1)} s a lap. I forecast ${f.toFixed(1)} s.`};
}
function pick(i){
  current=i; const v=DATA[i]&&verdict(DATA[i]);
  document.querySelectorAll('[data-track]').forEach(a=>a.classList.toggle('on',!!DATA[i]&&a.dataset.track===DATA[i].track));
  const h=document.querySelector('#explorer h2'), all=DATA.map(verdict).filter(Boolean), near=all.filter(x=>x.head.includes('about')).length, none=DATA.filter(t=>!verdict(t)).map(t=>t.track);
  h.dataset.all=`Tyres wore about as forecast at ${near} of ${all.length} tracks`; h.textContent=DATA[i]?`${DATA[i].track} ${DATA[i].year}: ${v?v.head:'how each tyre wore'}`:h.dataset.all;
  document.getElementById('span').textContent=DATA[i]?(v?v.line:'Too few clean laps to measure what happened.'):`"About" means within 0.3 s a lap after 20 laps on a set. They wore faster at ${all.filter(x=>x.head.includes('faster')).length} and less at ${all.filter(x=>x.head.includes('less')).length}.${none.length?` ${none.join(' and ')} had too few clean laps to tell.`:''}`;
  document.getElementById('few').textContent=!DATA[i]?`The chart averages the latest race at each track. Each tyre covers different tracks (${COMP.map(c=>`${c.toLowerCase()} ${DATA.filter(t=>t.clean_laps[c]>=100).length}`).join(', ')}), so don't rank one against another.`:!v||v.few?'A tyre with no solid line ran too few clean laps to measure.':'';
  sel.value=String(i);
  draw(DATA[i]); side(DATA[i]);        // -1, all tracks, has no entry
}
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
const of=tabs.map(a=>document.querySelector(a.getAttribute('href')).closest('.panel'));      // the opening view has no tab of its own
tabs.forEach((a,i)=>{ a.id='tab-'+of[i].id; a.setAttribute('role','tab'); a.setAttribute('aria-controls',of[i].id);
  of[i].setAttribute('role','tabpanel'); of[i].setAttribute('aria-labelledby',a.id); });
// each history entry remembers the scroll, the track and the open folds, so a reload or Back lands where you were
const folds=[...document.querySelectorAll('details.fold')];
const snap=y=>({y:y===undefined?window.scrollY:y,t:DATA[current]?DATA[current].track:'',f:folds.flatMap((d,i)=>d.open?[i]:[])});
function hist(how,state,hash){ try{ history[how](state,'',hash); }catch(e){} }      // Safari refuses more than 100 calls in 10 seconds
const track=s=>{ if(s&&s.t!==undefined){ const i=DATA.findIndex(t=>t.track===s.t); if(i!==current) pick(i); } };
function open(panel){
  panels.forEach(p=>p.classList.toggle('on',p===panel)); const k=of.indexOf(panel);
  tabs.forEach((a,i)=>{ a.setAttribute('aria-selected',i===k); a.tabIndex=i===Math.max(k,0)?0:-1; });
  document.body.classList.toggle('at-home',k<0);
  // a hidden chart has no width, so draw it now; a chart that fails must not take the tabs down with it
  try{ draw(DATA[current]); }catch(e){ console.error(e); }
  try{ drawUndercut(); }catch(e){ console.error(e); }
}
const find=hash=>{ let e=null; try{ e=document.getElementById(decodeURIComponent(hash.slice(1))); }catch(_){} return e&&e.closest('.panel')?e:null; };
function unfold(e){ for(let d=e.closest('details');d;d=d.parentElement.closest('details')) d.open=true; }      // an address inside a fold opens it
function place(e){            // a tab's first section starts at the tab bar; later ones scroll into view
  const first=e.closest('.panel').querySelector('section');
  if(e!==first&&!first.querySelector('.lead')?.contains(e)) e.scrollIntoView(); else if(window.scrollY>barTop()) window.scrollTo(0,barTop());
}
function barTop(){ const p=bar.style.position; bar.style.position='static'; const y=bar.getBoundingClientRect().top+window.scrollY; bar.style.position=p; return y; }
function go(hash,swap){       // swap: replace the history entry, so arrowing through tabs doesn't fill it
  const e=find(hash); if(!e) return false;
  if(hash!==location.hash){ if(!swap) hist('replaceState',snap()); hist(swap?'replaceState':'pushState',snap(0),hash); }
  unfold(e); open(e.closest('.panel')); place(e); hist('replaceState',snap()); return true;
}
history.scrollRestoration='manual';
document.addEventListener('click',ev=>{ const a=ev.target.closest('a[href^="#"]');
  if(!a||ev.metaKey||ev.ctrlKey||ev.shiftKey||ev.button) return;
  if(go(a.getAttribute('href'))){ ev.preventDefault(); if(!tabs.includes(a)){ const t=find(a.getAttribute('href')); t.tabIndex=-1; t.focus({preventScroll:true}); } } });
document.querySelector('.tabs').addEventListener('keydown',ev=>{ const i=tabs.indexOf(document.activeElement); if(i<0) return;
  const j={ArrowRight:(i+1)%tabs.length,ArrowLeft:(i+tabs.length-1)%tabs.length,Home:0,End:tabs.length-1}[ev.key];
  if(ev.key===' '){ ev.preventDefault(); go(tabs[i].getAttribute('href')); }
  if(j===undefined) return; ev.preventDefault(); go(tabs[j].getAttribute('href'),tabs.some(t=>t.getAttribute('aria-selected')==='true')); tabs[j].focus({preventScroll:true}); });
let st; window.addEventListener('scroll',()=>{ clearTimeout(st); st=setTimeout(()=>hist('replaceState',snap()),120); },{passive:true});
sel.addEventListener('change',()=>hist('replaceState',snap())); folds.forEach(d=>d.addEventListener('toggle',()=>hist('replaceState',snap())));
window.addEventListener('pageshow',ev=>{ const s=history.state; if(ev.persisted&&s&&s.y!==undefined) window.scrollTo(0,s.y); });
window.addEventListener('popstate',ev=>{ clearTimeout(st); track(ev.state); const e=find(location.hash); if(e) unfold(e); open(e?e.closest('.panel'):home);
  if(ev.state&&ev.state.y!==undefined) window.scrollTo(0,ev.state.y); else if(e) place(e); else window.scrollTo(0,0); });
const e=find(location.hash), back=history.state; track(back); if(back&&back.f) back.f.forEach(i=>{ if(folds[i]) folds[i].open=true; }); if(e) unfold(e); open(e?e.closest('.panel'):home);
if(back&&back.y!==undefined){ const y=back.y, put=()=>window.scrollTo(0,y); put();
  if(document.readyState!=='complete') window.addEventListener('load',()=>{ put(); setTimeout(put,0); },{once:true}); }
else if(e){ const put=()=>{ if(document.contains(e)) place(e); };
  put(); if(document.fonts) document.fonts.ready.then(put); }      // the web font can change heights
})();
"""


def _lead(answer: str, line: str, chart: str, after: str = "") -> str:
    """The top of every section: one answer, one line, then the chart."""
    return f'<div class="lead"><div class="say"><h2>{answer}</h2><p class="line">{line}</p>{after}</div><div class="show">{chart}</div></div>'


def _fold(title: str, inner: str, wide: bool = False, id: str = "") -> str:
    return (f'<details class="fold{" wide" if wide else ""}"{f' id="{id}"' if id else ""}><summary>{title}</summary>'
            f'<div class="in">{inner}</div></details>')


def _rows(rows: list, top: float, unit: str = " s", digits: int = 2) -> str:
    """Horizontal bars. rows: (label, value, is it ours)."""
    return '<div class="rows">' + "".join(
        f'<div class="r"><span class="n">{lab}</span><div class="t"><span style="width:{100 * v / top:.1f}%;background:var(--{"model" if ours else "context"})"></span>'
        f'<b class="v num" style="left:{100 * v / top:.1f}%">{v:.{digits}f}{unit}</b></div></div>' for lab, v, ours in rows) + "</div>"


def _error_bars(st: dict) -> str:
    e = st["err"]
    return _rows([("Ignore tyre wear", e["fuel_only"], False), ("Assume a typical race", e["typical"], False), ("This track's history", e["track_history"], False), ("My forecast", e["weekend"], True),
                  ("Best possible, in hindsight", e["hindsight"], False)], 1.6)


def _sketch() -> str:
    """Not data: why a pit stop separates fuel from tyres."""
    stops = [0, 18, 38, 57]
    fuel = lambda lap: 46 * (1 - lap / 57)

    def path(burn: bool, wear: bool) -> str:
        d = ""
        for a, b in zip(stops, stops[1:]):
            y = lambda lap: 98 - burn * fuel(lap) - wear * 2.1 * (lap - a)
            d += f'{"L" if d else "M"}{100 * a / 57:.1f},{y(a):.1f} L{100 * b / 57:.1f},{y(b):.1f} '
        return d

    says = "Illustration: time lost to fuel falls steadily over a race; time lost to tyres climbs and starts again at each stop"
    svg = lambda inner: f'<svg viewBox="0 24 100 76" preserveAspectRatio="none" aria-hidden="true">{inner}</svg>'
    parts = [("Lap time", path(True, True)), ("Fuel", path(True, False)), ("Tyres", path(False, True))]
    return (f'<div class="three" role="img" aria-label="{says}">' + "".join(
        f'<div><p>{sign}{name}</p><div class="sketch">{svg(f"""<path d="{d}" stroke="var(--{"model" if name == "Tyres" else "chalk"})" stroke-width="4"/>""")}</div></div>'
        for (name, d), sign in zip(parts, ("", "= ", "+ "))) + "</div>")


def _ci_words(x: dict, unit: str = "places") -> str:
    """'0.36 places better (95% interval +0.05 to +0.69)', positive meaning better."""
    e, (lo, hi) = x["estimate"], x["95% interval"]
    way = "better" if e >= 0 else "worse"
    sure = "" if lo > 0 or hi < 0 else ", not clearly different from zero"
    size = "no difference on average" if abs(e) < 0.005 else f"{abs(e):.2f} {unit} {way}"
    return f"{size} (95% interval {lo:+.2f} to {hi:+.2f}{sure})"


COLOUR = {"S": "var(--soft)", "M": "var(--medium)", "H": "var(--hard)", "I": "#43a25f", "W": "#5b7fd6"}      # Pirelli's own colours
OTHER = "var(--context)"                                    # a set the timing feed didn't name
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
        text = f"{tyre.capitalize()}, {n} laps" if share >= .36 else f"{tyre.capitalize()} {n}" if share >= .4 or (share >= .2 and len(tyre) < 7) else f"{c}{n}" if share >= .09 else ""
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
    return (f'<figure class="saw">{"".join(_lane(n, s, p, laps, ymax, few) for n, s, p, few in lanes)}'
            f'{_fold("How to read this chart", f"<p>Seconds a lap. {note}</p>")}</figure>')


def wear_by_track(min_races: int = 4) -> tuple[str, float]:
    """Seconds a lap lost after 20 laps, by track: a simple chart, and a fold with every race since 2018 as a dot.
    Also returns the typical track's value, for the opening view."""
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
    axis = ('<div class="wt ax" aria-hidden="true"><span></span><div class="t">' + "".join(f'<span style="left:{100 * v / top:.1f}%">{v} s</span>' for v in range(int(top) + 1))
            + "</div><span></span></div>")
    typical, peak = w["lost"].median(), med.iloc[0]
    five = [(t, med[t]) for t in med.index[:2]] + [("Typical track", typical)] + [(t, med[t]) for t in med.index[-2:]]
    def tap(t, cls, inner):                              # tracks with a race to show open it
        return f'<a class="{cls}" href="#explorer" data-track="{t}">{inner}</a>' if t in linked else f'<div class="{cls}">{inner}</div>'
    chart = '<div class="rows short">' + "".join(tap(t, "r", f'<span class="n">{t}</span><div class="t"><span style="width:{100 * v / peak:.1f}%;background:var(--{"context" if t == "Typical track" else "model"})"></span>'
                                                     f'<b class="v num" style="left:{100 * v / peak:.1f}%">{v:.1f} s</b></div>') for t, v in five) + "</div>"
    cols = "".join(tap(t, "c", f'<b class="num">{m:.1f}</b><span style="height:{88 * m / peak:.1f}%"></span><em>{t}</em>') for t, m in med.items())
    chart += f'<div class="cols">{cols}</div>'           # a wide screen has room for every track, and hides the short list
    if any(t not in linked for t in med.index):
        chart += '<p class="note greykey">Grey: no recent race to open.</p>'
    n_text = f"All {len(med)} tracks, race by race"
    return f'''<section id="wear">
{_lead(f"{med.index[0]} wears tyres out fastest. {med.index[-1]} barely does.", "Seconds a lap lost after 20 laps on one set." + " Pick a track to see its latest race.", chart)}
<div class="folds">{_fold(n_text, f"""<p>Seconds a lap lost after 20 laps on a set. Each small dot is one race since 2018, and the large dot is the track's median.
Pick a track to see its latest race.</p>
<div class="wts" style="--step:{100 / top:.3f}%">{axis}{rows}</div>
<p class="note" style="margin-top:12px">At least {min_races} races each. The same track can wear very differently from year to year, so neighbours in the list
are often too close to call. Each race averages its tyres by the clean laps they ran.</p>""", True, "by-track")}</div>
</section>''', typical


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
    old = re.search(r"within (\d+) laps", f["plan"].get("safety car rule", ""))
    now = stats()["sc_window"]
    rule = (f"If a safety car is out within {old[1]} laps of the stop, stop then" + (f" (the rule is now {now} laps)." if int(old[1]) != now else ".")
            if old else "If a safety car is out near the stop, stop then.")
    made_fold = _fold("The forecast, saved before the race", f"""
<p>Pit plan: {plan_words}. {rule}</p>
{alt_html}
<table class="small"><tr><th scope="col">Tyre</th><th scope="col">Seconds a lap lost after 20 laps</th><th scope="col">Could differ by (80% range)</th></tr>{wear}</table>
<p>Forecast made {made}, after the last practice session and before the race, and saved to GitHub so the time can't be changed
afterwards ({link}). It uses {f["uses"]["races before this one"]} earlier races and {f["uses"]["practice long runs this weekend"]}
long runs from that weekend's practice.</p>""")
    head = f"""
<section id="latest">
{_lead("Latest race: " + title, "Seconds a lap lost as each set of tyres wears. Each new slope starts at a pit stop.", _opening_chart(f, plan))}"""
    if not after:
        return head + f"""
<div class="under"><h3>What happened</h3><p class="note">The race hasn't been scored yet. The score appears here after the flag.</p></div>
<div class="folds">{made_fold}</div>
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
    verdict = f"<p><b>Tyre wear:</b> {inside:.0f} of {n} stints landed inside the forecast range. A good range holds about {.8 * n:.0f}.</p>"
    if top:
        tp = [_parse(t["plan"]) for t in top]
        stops = [len(p) - 1 for p in tp]
        want = len(plan) - 1
        same_stops = sum(x == want for x in stops)
        others = sorted({x for x in stops if x != want})
        times = lambda k: {1: "once", 2: "twice"}.get(k, f"{k} times")
        ran = lambda k: "didn't stop" if k == 0 else f"stopped {times(k)}"
        stop_text = (f"{same_stops} of the top {len(tp)} {ran(want)}, as forecast" if same_stops else
                     f"The forecast said {stops_word(want)} stop{'' if want == 1 else 's'}, but none of the top {len(tp)} did that") \
            + (f"; {'the rest' if same_stops else 'they'} {' or '.join(ran(k) for k in others)}" if others else "") + "."
        tyre_text = ""
        if len(plan) > 1 and any(len(p) > 1 for p in tp):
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
    plans = "".join(f'<div class="r"><span>{t["position"]}. {undercut.NAMES.get(t["driver"], t["driver"])}</span><div class="bar">{letters(t["plan"])}</div></div>' for t in top)
    seen = {c for t in top for c, _ in _parse(t["plan"])}
    key = ", ".join(f"{k} {v}" for k, v in NAME_LETTER.items() if k in seen)
    top_html = "" if not top else _fold("What the top 10 ran", f'<p class="note" style="margin:0">Tyre and laps on each set: {key}.</p><div class="grid10">{plans}</div>')
    misses = _fold("How far off each tyre was", f"""<table class="small"><tr><th scope="col">Tyre</th><th scope="col">Clean stints</th><th scope="col">Typical miss, s a lap at 20 laps</th><th scope="col">Inside the range</th></tr>{rows}</table>
<p class="note">A compound with only one or two clean stints says little either way.</p>""")
    return head + f"""
<div class="under"><h3>What happened</h3>
{verdict}</div>
<div class="folds">{misses}{made_fold}{top_html}</div>
</section>"""


def _home(races: int, typical: float, stop: float) -> str:
    """The opening view: two tyres roll one lap, and the old one is still short of the line when the new one gets there."""
    asks = [("wear", "Which tracks wear tyres most?"), ("undercut", "Does stopping early work?"), ("replay", "Can my model match the teams?")]
    links = "".join(f'<a href="#{h}">{q}</a>' for h, q in asks)
    tyre = ('<svg class="ty" viewBox="0 0 60 60" aria-hidden="true"><circle cx="30" cy="30" r="29" fill="#1d2226"/><circle cx="30" cy="30" r="22" fill="none" stroke="var(--chalk)" stroke-width="3.5" stroke-dasharray="52 17"/>'
            '<circle cx="30" cy="30" r="14" fill="#59626a"/><path d="M30,17V43M18.7,23.5L41.3,36.5M18.7,36.5L41.3,23.5" stroke="#1d2226" stroke-width="3"/></svg>')
    return f"""<div class="panel on" id="home"><section id="start">
<h2 class="hero">When should an F1 car change tyres?</h2>
<p class="line">Old tyres are slower, but a stop costs about {stop:.0f} seconds. I studied {races} races.</p>
<div class="wait" role="img" aria-label="One lap on new tyres and one on tyres 20 laps old: at a typical track the old set is {typical:.1f} seconds slower">
<p>New tyres</p><div class="lane1"><div class="go new">{tyre}</div></div>
<p>20 laps old</p><div class="lane1"><div class="gap"><b>{typical:.1f} s a lap</b></div><div class="go old">{tyre}</div></div>
<p class="note cap">Time lost at a typical track. The gap is drawn larger than it is.</p></div>
<nav class="asks" aria-label="Start here">{links}</nav>
</section></div>"""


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
        ("Stopping under a safety car", "Kept", f"If a safety car (or a virtual one) is out in the {SC_WINDOW} laps before a planned stop, stop then. "
         f"Chosen on 2021 to 2023; on 2024 to 2026 it was {_ci_words(rp_ci['SC rule on top of the model plan'])} than my plan without it. Against the teams' plans it isn't proven."),
        ("Letting the replayed car close up behind a safety car", "Not adopted", "It's what the real field does, but on 2023 it made the "
         "replay more optimistic about every plan rather than more accurate."),
        ("Tyre-life limits from when teams pitted", "Didn't help", "Capping stints at the age most earlier stints there had reached "
         "looked better on 2021 to 2023, then made no difference on 2024 to 2026."),
        ("Rebuilding each driver's tyre sets", "Stopped", "Lap data couldn't show reliably which used sets each driver had left, so no plans were built on it."),
        ("Pirelli's track ratings", "Not tested", "Only two seasons exist in a usable form, too few to test fairly."),
        ("Wet races", "Not tested", "Too few: about one or two a season. Intermediates barely wear anyway; the drying track matters more."),
    ]
    brief = {"This weekend's practice long runs": f"Friday's long runs cut the miss from {st['err']['track_history']:.2f} to {st['err']['weekend']:.2f} s.",
             "One more season of history (2018)": "Forecasts about the same, but pit plans lost less time.",
             "Stopping under a safety car": f"{abs(rp_ci['SC rule on top of the model plan']['estimate']):.2f} places {'better' if rp_ci['SC rule on top of the model plan']['estimate'] > 0 else 'worse'} than my plan without it. Promising, not proven."}
    row = lambda a, b, c: f'<tr><th scope="row">{a}</th><td><span class="verdict">{b}.</span>{c}</td></tr>'
    idea_rows = "".join(row(a, b, brief.get(a, c)) for a, b, c in ideas if b == "Kept")
    kept_rows = "".join(row(*i) for i in ideas if i[1] == "Kept")
    other_rows = "".join(row(*i) for i in ideas if i[1] != "Kept")
    n_other = sum(i[1] != "Kept" for i in ideas)
    track_wear, typical = wear_by_track()
    latest = latest_section()
    gained = rp_ci["model plan vs team's plan (same replay)"]
    level = gained["95% interval"][0] < 0 < gained["95% interval"][1]
    finish = _rows([("Teams' own plans", rp["average finish, team's real plan"], False), ("My model's plans", rp["average finish, model plan"], True),
                    ("Model + safety-car stops", rp["average finish, model plan + safety-car rule"], True)], 6, "")
    (y0, a0, n0), (y1, a1, n1) = st["winner_softs"][0], st["winner_softs"][-1]
    soft_trend = f" Winners are using softs more: {a0} of {n0} races in {y0}, {a1} of {n1} in {y1}." if a1 / n1 > a0 / n0 + .1 else ""
    softs = _rows([("My model's plans", 100 * sg["plan uses soft"], True), ("Race winners", 100 * sg["winner used soft"], False)], 100, "%", 0)
    body = f"""
<div class="wrap">
<header class="top"><span><a class="name" href="#start">F1 Tyre Degradation</a> <a class="by" href="https://hughod.com/">by Hugh O'Donnell</a></span>
<a href="{REPO}">Code<span class="wide">&nbsp;on GitHub</span></a></header>
<h1>A model of F1 tyre wear and when to stop</h1>

<nav class="tabbar" aria-label="Parts of this page"><div class="tabs">
<a href="#wear">Tracks</a><a href="#undercut">Pitting early</a><a href="#replay">Pit plans</a><a href="#forecast">Forecasts</a><a href="#method">Method</a>
</div></nav>
<main>
<noscript><p class="note" style="margin-top:16px">The interactive charts need JavaScript. Everything else is below.</p></noscript>

{_home(st["races"], typical, st["stop"])}

<div class="panel" id="tracks">
{track_wear}
<section id="explorer">
{_lead("What was forecast, and what happened", '<span id="span"></span>',
       '<p id="few" class="note" style="margin:0 0 10px"></p><div class="legend" style="margin:0 0 12px"><span><i style="border-color:var(--chalk)"></i>What happened</span><span><i class="dash" style="border-color:var(--chalk)"></i>My forecast</span></div><svg id="curves" class="chart" viewBox="0 0 720 380" role="img" aria-label="Wear curves for the chosen track"></svg>',
       '<label class="trackselect" style="margin:16px 0 0"><span class="note">Track</span> <select id="trackselect"></select></label>')}
<div id="side" class="side" aria-live="polite"></div>
<div class="folds">{_fold("Soft, medium and hard: why softs look so tough", """<p>Every race has three kinds of dry tyre. Softer rubber grips better and should wear out sooner.
In race data softs often seem to last as well as the others, most likely because drivers nurse them. Teams also don't use every tyre enough at every track to measure it.</p>""")}
{_fold("How to read this chart", """<p>Seconds a lap slower than a new tyre, with fuel burn and each driver's pace taken out.
What happened was fitted on the race itself. A compound with too few clean laps in the race has only its forecast drawn.
These forecasts and pit plans use earlier races only,
not that weekend's practice, so they can differ from the forecast saved before the latest race.</p>""")}</div>
</section>
</div>

<div class="panel" id="pit-early">
{undercut.section(_track_label, _lead, _fold)}
</div>

<div class="panel" id="plans">
<section id="replay">
{_lead("The model's pit plans finish about level with the teams'" if level else "The model's pit plans against the teams'",
       f"Average finish for drivers who made the real top 10, over {rp['races']} replayed races. Lower is better.", finish)}
<div class="under"><p>Stopping while a safety car slows the field looks promising, not proven. <a href="#explorer">See the plans at one track</a></p></div>
<div class="folds">
{_fold("How the replay works", f"""<p>For every top-10 finisher in {rp['races']} dry races from 2024 to 2026, I re-ran their race lap by lap with a different plan,
while the other 19 cars drove exactly as they really did. Catching the car ahead isn't enough to pass it: the replayed car needs
the pace advantage that real passes at that track have needed, learned only from earlier seasons. Monaco asks for about twice
the advantage Bahrain does.</p>""")}
{_fold("The results in full", f"""<p>The model's pre-race plan averaged {rp["average finish, model plan"]:.2f}, against
{rp["average finish, team's real plan"]:.2f} with the team's own plan replayed the same way: {_ci_words(rp_ci["model plan vs team's plan (same replay)"])}.</p>
<p>The safety-car rule: if a safety car (or a virtual one) is out in the {SC_WINDOW} laps before a planned stop, stop then. It averaged {rp["average finish, model plan + safety-car rule"]:.2f}.
Against the team's plan: {_ci_words(rp_ci["model + SC rule vs team's plan (same replay)"])}.
The rule changed the outcome in {rp["races where the SC rule changed the plan"]} of {rp["races"]} races.</p>
<p><b>Read the model as level with the teams, and the safety-car rule as promising, not proven.</b></p>
<p>These drivers really finished {rp["average finish, what these drivers really achieved"]:.2f} on average, so the replay is {abs(rp["replay bias: team plan replayed minus real result (places)"]):.2f}
places {"too pessimistic" if rp["replay bias: team plan replayed minus real result (places)"] > 0 else "too optimistic"}. Compare plans with each other, not with the real results.</p>""")}
{_fold("Four cautions", f"""<ul class="cautions"><li>The other cars don't react to the replayed one, so undercuts and covering stops aren't in it.</li>
<li>Stops under a safety car are assumed to cost half the usual time.</li>
<li>Every stint is replayed on new tyres, though teams sometimes start on used ones.</li>
<li>The replay judges plans with the same wear model they came from. The best plan in hindsight finishes
{rp_ci["best plan in hindsight vs team's plan (the replay's home advantage)"]["estimate"]:.2f} places ahead of the teams here,
which is how much any plan of this kind is flattered.</li></ul>""")}
</div>
</section>

<section id="strategy">
{_lead("The model likes soft tyres more than winners do", f"Share using softs, the tyre with the most grip, over {sg['dry races']} dry races from 2024 to 2026.", softs)}
<div class="under"><p>The choice is usually close: where a plan uses softs, it beats the best plan without them by
a median of {sg['when the plan uses softs, faster than the best plan without them by, median s']:.1f} s over the whole race.{soft_trend}</p></div>
<div class="folds">
{_fold("Do the plans stop as often as winners?", f"""<p>For each race I took the fastest one or two-stop plan under the pre-race forecast and scored it on how
the tyres really wore that day. These plans, and the replay above, use earlier races only, not that weekend's practice.</p>
<p>{100 * sg['stops match winner']:.0f}% of plans made the same number of stops as the winner, about as often as the model's own best plan in hindsight ({100 * sg['hindsight stops match winner']:.0f}%).
{100 * sg['stops match hindsight']:.0f}% matched that hindsight plan.</p>""")}
{_fold("Why softs look better to the model", """<p>Softs probably look better in race data than they are. In practice they lose more time per lap than mediums, but in races the two wear
about the same, most likely because drivers nurse them over short stints. The model takes that at face value and plans longer soft
stints than teams run.</p>""")}
{_fold("What the model can't see about softs", """<p>Teams may have other reasons it can't see: some of their softs are used sets, drivers manage their pace to
make a set last, and softs grain, overheat and fall off a cliff. The order of the stints makes no difference to the model, so each
plan follows the order teams have used most.
Whenever extra data nudged the plans toward what teams actually do, the lap-time model scored the result as slower.
A model built on lap times alone can't settle that argument, so I scored the plans on finishing position too.</p>""")}
</div>
</section>
</div>

<div class="panel" id="results">
<section id="forecast">
{_lead(f"My forecasts miss by {st['err']['weekend']:.2f}&nbsp;s a lap",
       f"The average miss in lap time on tyres 20 laps old. Ignoring wear misses by {st['err']['fuel_only']:.2f} s.", _error_bars(st))}
<div class="folds">
{_fold("How I tested it", f"""<p>For {st['stints']:,} stints from the 2024 to 2026 seasons, I forecast how much slower each would get using only earlier races and
that weekend's practice, then compared with what happened. The miss is in seconds a lap at the end of a 20-lap stint. The last row is
fitted on the race itself, so it isn't a forecast.</p>""")}
{_fold("Why it can't reach zero", f"""<p>Modelling wear at all is most of the gain. About {st['floor']:.2f} s of the miss is the part nobody can forecast: two stints from the same race,
on the same compound and at the same tyre ages still differ by that much, from traffic and from how each driver managed the tyres.
Fitting on the race itself gets close to that, so only about a third of the remaining error could ever be won back.</p>""")}
{_fold("How sure is each forecast?", f"""<p>Each forecast comes with a range meant to hold 80% of the time. It held {100 * rg['inside 80% range']:.0f}% of the time, but only
{100 * (rg['new tracks'] or 0):.0f}% at tracks with no history.</p><p>The 95% interval on that {100 * rg['inside 80% range']:.0f}% is
{100 * rg['inside, 95% interval resampling whole races']['95% interval'][0]:.0f} to {100 * rg['inside, 95% interval resampling whole races']['95% interval'][1]:.0f}%.
The ranges held about as often on short stints ({100 * rg['by stint length']['8-13 laps']:.0f}% for 8 to 13 laps) as on long ones.
Misses are mostly whole-race surprises, when a track wears very differently from its past.</p>""")}
</div>
</section>
{latest}
</div>

<div class="panel" id="how">
<section id="method">
{_lead("Pit stops reveal how much tyres slow a car", "Fuel burns off all race. Tyres start again at each stop.", _sketch() + '<p class="note" style="margin:10px 0 0">Higher is slower. Illustration, not data.</p>')}
<div class="folds">
{_fold("How fuel and tyres are separated", """<p>Within a stint, the fuel load falls and the tyres age together, lap after lap, so the two effects can't be told apart.
A pit stop breaks the link: the tyres start again from new while the fuel keeps burning. Because drivers stop on different
laps, every race has enough of those resets to separate them. Cars get about six hundredths of a second faster per lap from
burning fuel and the track rubbering in together, in the range expected for fuel alone.</p>""")}
{_fold("Which laps count", f"""<p>Only laps that show real pace count: no safety cars, no pit laps, no lap 1, and no laps stuck within two seconds of the car
in front. That last filter matters most. Without it the soft tyre looks slow, because softs are used at the start, when
the field is still queued up. That leaves {st['races']} races and {st['long_runs']:,} practice long runs to learn from.</p>""")}
{_fold("How the forecasts are tested", """<p>Each race's wear is forecast from earlier races and that weekend's practice. I tested the forecasts, and pit plans built from
earlier races alone, on 2024 to 2026, seasons the model never saw while it was being built.</p>""")}
</div>
</section>

<section id="tried">
<h2>Of {len(ideas)} ideas, {len(ideas) - n_other} made it in</h2>
<p class="read line" style="margin-bottom:18px">Those I could test were tuned on seasons up to 2023, then checked on 2024 to 2026.</p>
<table>{idea_rows}</table>
<div class="folds">{_fold("More on what made it in", f"<table>{kept_rows}</table>", True)}
{_fold(f"The {n_other} that didn't", f"<table>{other_rows}</table>", True)}</div>
</section>
</div>

</main>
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
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 32 32'%3E%3Ccircle cx='16' cy='16' r='12' fill='%23111416' stroke='%23ee3b2b' stroke-width='6'/%3E%3C/svg%3E">
<script>document.documentElement.className="js"</script>
<style>{undercut.CSS}{CSS}</style></head><body>{body}
<script>{JS.replace("__DATA__", json.dumps(data))}</script>
<script>{undercut.script(_track_label)}</script>
<script>{TABS_JS}</script></body></html>"""
    DOCS.mkdir(exist_ok=True)
    (DOCS / "index.html").write_text(page)
    return str(DOCS / "index.html")
