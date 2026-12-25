"""Timestamped tyre forecasts made before each race, scored after it.

    python live.py forecast [--year 2027]   # forecast each weekend once its last practice (FP3 or the sprint) is in, before the race
    python live.py score    [--year 2027]   # score every saved forecast whose race has now happened

A forecast is written once to forecasts/<year>/<round>-<race>.json (round 01, 02, ...) with the UTC time it was made
and is never overwritten, so the git history proves it existed before the race. Scoring adds an
"after the race" section to the same file. Settings are the ones chosen in run.py.
"""
import argparse
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from run import MIN_GAP, RIDGE, SC_WINDOW, TRACK_K, WEEKEND
from tyres import data, forecast, model, strategy

OUT = Path("forecasts")
RANGES = Path("output/ranges.json")           # 80% miss quantiles per compound, written by run.py


def slug(race: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", race.lower()).strip("-")


def first_session(ev: Path) -> str:
    """Date of the weekend's earliest session that has been published (ISO text sorts by time)."""
    dates = []
    for f in data.SESSIONS:
        info = ev / f / "session_info.json"
        if info.exists():
            try:
                dates.append(json.loads(info.read_text()).get("t0_date") or "")
            except ValueError:
                pass
    return min([x for x in dates if x], default="9999")


def weekends(year: int, raw: Path = data.RAW):
    """(folder, race name, practice sessions present, race present, round) for each weekend, in
    calendar order. The round is the weekend's place in the season by its first session date."""
    evs = [ev for ev in (raw / str(year)).glob("*")
           if ev.is_dir() and not ev.name.startswith(".") and "testing" not in ev.name.lower()]
    for rnd, ev in enumerate(sorted(evs, key=first_session), start=1):
        have = {tag: (ev / f / "session_laptimes.json").exists() for f, tag in data.SESSIONS.items()}
        yield ev, ev.name, [t for t, ok in have.items() if ok and t != "R"], have.get("R", False), rnd


def practice_runs(ev: Path, year: int, race_id: str) -> pd.DataFrame:
    parts = []
    for folder, tag in data.SESSIONS.items():
        if tag != "R" and (ev / folder / "session_laptimes.json").exists():
            parts.append(data._race(ev / folder, year, tag))
    if not parts:
        return pd.DataFrame()
    o = pd.concat(parts, ignore_index=True).assign(race_id=race_id)
    return data.long_runs(o)


def make_forecast(year: int, ev: Path, race: str, c: pd.DataFrame, d: pd.DataFrame) -> dict:
    trk = forecast.track(race, year)
    glob = forecast.typical(model.fit_all(c, ridge=1.0))
    past = forecast.race_params(c, glob, RIDGE)
    fc = forecast.track_forecast(past, trk, glob, TRACK_K)
    runs = practice_runs(ev, year, f"{year}-{slug(race)}")
    fc = forecast.weekend_adjust(fc, runs if len(runs) else None, **WEEKEND)
    same = d[[forecast.track(r, y) == trk for r, y in zip(d["race"], d["year"])]]
    total = int(same.sort_values("date")["total_laps"].iloc[-1]) if len(same) else 57
    pl = strategy.pit_losses(d)
    pl["track"] = [forecast.track(a, b) for a, b in zip(pl["race"], pl["year"])]
    pit = pl.loc[pl["track"] == trk, "pit_loss"].median()
    pit = float(pit if pd.notna(pit) else pl["pit_loss"].median())
    plan = strategy.best_plan(fc, total, pit, {x: total for x in data.DRY})
    no_softs = strategy.without_softs(fc, total, pit, {x: total for x in data.DRY}, plan)
    ranges = json.loads(RANGES.read_text()) if RANGES.exists() else {}
    new_track = not (past["track"] == trk).any()
    wider = float(forecast.range_scale(1, forecast.RANGE_LAPS, new_track))      # these ranges are for a 20-lap stint
    tyres = {}
    for comp in model.COMPOUNDS:
        trend = float(forecast.predicted_slope(fc, comp, 1, 20))
        lo, hi = ranges.get(comp, [None, None])
        tyres[comp] = {
            "time lost to wear after 10 / 20 / 30 laps (s)": [round(float(model.loss_after(fc, comp, a)), 2) for a in (10, 20, 30)],
            "20-lap stint trend (s/lap)": round(trend, 3),
            "80% range": None if lo is None else [round(trend + lo * wider, 3), round(trend + hi * wider, 3)],
        }
    return {
        "race": race, "year": year, "track": trk, "made_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "uses": {"races before this one": int(c["race_id"].nunique()), "practice long runs this weekend": int(len(runs))},
        "tyres": tyres,
        "range rule": {"for a stint of (laps)": forecast.RANGE_LAPS, "shorter stints: times (20 / laps) to the power": forecast.RANGE_POWER,
                       "no history at this track": new_track},
        "plan": {"stints": [f"{x} {n} laps" for x, n in zip(plan["compounds"], plan["laps"])],
                 **({"best plan without softs": [f"{x} {n} laps" for x, n in zip(no_softs["compounds"], no_softs["laps"])],
                     "slower without softs by (s)": round(no_softs["slower_by"], 1)} if no_softs else {}),
                 "pit loss used (s)": round(pit, 1),
                 "safety car rule": f"if a safety car or VSC comes out within {SC_WINDOW} laps of a planned stop, stop then"},
        "params": {k: float(v) for k, v in fc.items() if isinstance(v, (int, float, np.floating))},
    }


def top10_plans(f: dict, d: pd.DataFrame) -> list:
    """What the top 10 actually ran: finishing position, driver and stints like 'S14 > M20 > S24'."""
    from tyres import replay
    race = d[(d["year"] == f["year"]) & (d["race"] == f["race"])]
    if race.empty:
        return []
    last = race[race["lap"] == race["lap"].max()].sort_values("pos").head(10)
    return [{"position": int(p), "driver": drv,
             "plan": " > ".join(f"{str(x)[0]}{n}" for x, n in replay.actual_plan(race, drv))}
            for p, drv in zip(last["pos"], last["driver"])]


def score_one(f: dict, c: pd.DataFrame, d: pd.DataFrame | None = None) -> dict | None:
    this = c[(c["year"] == f["year"]) & (c["race"] == f["race"])]
    if this["compound"].nunique() < 2:
        return None
    glob = forecast.typical(model.fit_all(c[c["year"] < f["year"]], ridge=1.0))
    s = forecast.stints(this)
    if s.empty:
        return None
    out = {"scored_at_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"), "stints": {}}
    for comp, g in s.groupby("compound"):
        if comp not in f["tyres"]:
            continue
        pred = forecast.predicted_slope(f["params"], comp, g["age0"], g["age1"])
        miss = (g["slope"] - pred) * 20
        r = f["tyres"][comp]["80% range"]
        inside = None
        if r:
            t = f["tyres"][comp]["20-lap stint trend (s/lap)"]
            # forecasts made before ranges depended on stint length are scored as they were made
            power = f.get("range rule", {}).get("shorter stints: times (20 / laps) to the power", 0.0)
            s_ = forecast.range_scale(g["age0"], g["age1"], power=power)
            inside = float(((g["slope"] - pred >= (r[0] - t) * s_) & (g["slope"] - pred <= (r[1] - t) * s_)).mean())
        out["stints"][comp] = {"count": int(len(g)), "median miss over 20 laps (s)": round(float(np.median(miss)), 2),
                               "median absolute miss over 20 laps (s)": round(float(np.median(np.abs(miss))), 2),
                               "share inside 80% range": None if inside is None else round(inside, 2)}
    if d is not None:
        out["top 10 plans"] = top10_plans(f, d)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("what", choices=["forecast", "score"])
    ap.add_argument("--year", type=int, default=datetime.now(timezone.utc).year)
    a = ap.parse_args()
    data.SEASONS = range(data.SEASONS.start, max(data.SEASONS.stop, a.year + 1))
    data.download(data.SEASONS)             # a new season's repo appears once its first session runs
    d = data.add_gap(data.build())
    c = data.clean_laps(d, min_gap=MIN_GAP)
    c["track"] = [forecast.track(r, y) for r, y in zip(c["race"], c["year"])]
    folder = OUT / str(a.year)
    folder.mkdir(parents=True, exist_ok=True)
    for ev, race, practice, raced, rnd in weekends(a.year):
        path = folder / f"{rnd:02d}-{slug(ev.name)}.json"         # e.g. 23-abu-dhabi-grand-prix.json
        last_practice_done = "FP3" in practice or "S" in practice      # FP3, or the sprint on sprint weekends
        if a.what == "forecast" and last_practice_done and not raced and not path.exists():
            path.write_text(json.dumps(make_forecast(a.year, ev, race, c, d), indent=1))
            print("forecast", path)
        elif a.what == "score" and raced and path.exists():
            f = json.loads(path.read_text())
            if "after the race" not in f and (s := score_one(f, c, d)):
                f["after the race"] = s
                path.write_text(json.dumps(f, indent=1))
                print("scored", path)


if __name__ == "__main__":
    main()
