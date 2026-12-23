"""Replaying a real race with a different pit plan, with track position.

The other 19 cars are kept exactly as they really drove (their real time at the end of every
lap). One driver's race is re-run lap by lap with a new plan, using how the tyres actually wore
that day (the race's own fit) and that driver's own pace. When the replayed car closes on the car
ahead it only gets past if its pace advantage that lap is bigger than what this track has needed
for a pass; otherwise it is stuck a few tenths behind. Team plans and model plans go through the
same replay, so the comparison between them is fair.
"""
import numpy as np
import pandas as pd

from . import forecast, model, strategy
from .data import DRY

NEUTRAL = "4|5|6|7"
FOLLOW = 0.35          # seconds behind the car ahead when stuck
INTERACT = 1.0         # within this many seconds the car ahead matters
SC_GAP = 1.0           # gap to the car ahead once the field has bunched behind a safety car


# ---------- how hard is it to pass here? ----------

def predicted_laps(g: pd.DataFrame, p: dict) -> pd.Series:
    """Each car's expected lap time from the race fit: its pace + fuel + compound + wear."""
    pace = g["driver"].map(p["pace"])
    age = g["tyre_age"].fillna(1).to_numpy(float)
    comp = g["compound"].to_numpy()
    wear = np.zeros(len(g))
    for k in DRY:
        m = comp == k
        wear[m] = p[f"offset_{k}"] + model.loss_after(p, k, age[m])
    return pace + p["fuel"] * g["lap"] + wear


def passing_pairs(d: pd.DataFrame, c: pd.DataFrame, ridge: float, glob: dict) -> pd.DataFrame:
    """Every green-flag lap on which a car started within 1 s of the car ahead, with its pace
    advantage that lap (from the race fit) and whether it was ahead by the end of the lap."""
    rows = []
    for rid, g in d.groupby("race_id", sort=False):
        cc = c[c["race_id"] == rid]
        if cc["compound"].nunique() < 2 or len(cc) < 200:
            continue
        p = model.fit_race(cc, prior=glob, ridge=ridge)
        g = g[g["compound"].isin(DRY) & g["driver"].isin(p["pace"].keys())].copy()
        g["pred"] = predicted_laps(g, p)
        S = g.pivot_table(index="lap", columns="driver", values="session_time")
        P = g.pivot_table(index="lap", columns="driver", values="pred")
        clean = g.assign(ok=((g["status"] == "1") & ~g["pit_in"] & ~g["pit_out"]).astype(int)).pivot_table(
            index="lap", columns="driver", values="ok", aggfunc="max", fill_value=0).astype(bool)
        for lap in S.index[1:]:
            if lap - 1 not in S.index:
                continue
            prev = S.loc[lap - 1].dropna().sort_values()
            for a, b in zip(prev.index[:-1], prev.index[1:]):
                gap = prev[b] - prev[a]
                if not (0 < gap <= INTERACT):
                    continue
                if lap not in clean.index or a not in clean.columns or b not in clean.columns:
                    continue
                if not (clean.at[lap, a] and clean.at[lap, b]):
                    continue
                sa, sb = S.at[lap, a], S.at[lap, b]
                if np.isnan(sa) or np.isnan(sb):
                    continue
                rows.append(dict(race_id=rid, year=int(g["year"].iloc[0]), race=g["race"].iloc[0],
                                 advantage=P.at[lap, a] - P.at[lap, b], gap=gap, passed=sb < sa))
    s = pd.DataFrame(rows)
    s["track"] = [forecast.track(r, y) for r, y in zip(s["race"], s["year"])]
    return s


def pass_model(pairs: pd.DataFrame, k: float = 200.0) -> dict:
    """Chance of a pass on one lap given the pace advantage: a logistic fit of passed ~ advantage,
    with its own intercept per track pulled toward the all-track one (by k pairs)."""
    from sklearn.linear_model import LogisticRegression
    X = pairs[["advantage"]].to_numpy()
    y = pairs["passed"].to_numpy()
    base = LogisticRegression().fit(X, y)
    b = float(base.coef_[0][0])
    a0 = float(base.intercept_[0])
    out = {}
    for trk, g in pairs.groupby("track"):
        # intercept for this track with the slope held at the overall value, shrunk by size
        off = np.log((g["passed"].mean() + 1e-3) / (1 - g["passed"].mean() + 1e-3)) - \
              np.log((y.mean() + 1e-3) / (1 - y.mean() + 1e-3))
        a = a0 + off * len(g) / (len(g) + k)
        out[trk] = a
    return {"slope": b, "intercept": out, "default": a0}


def pass_chance(m: dict, track: str, advantage: float) -> float:
    a = m["intercept"].get(track, m["default"])
    return 1 / (1 + np.exp(-(a + m["slope"] * advantage)))


# ---------- the replay ----------

def replay(race: pd.DataFrame, driver: str, plan, p: dict, pit_loss: float, passing: dict, track: str,
           sc_window: int = 0, bunch: bool = False) -> dict:
    """Re-run `driver`'s race with `plan` = [(compound, laps), ...] among the real field.
    Returns finishing time and position (among cars that completed the same distance)."""
    S = race.pivot_table(index="lap", columns="driver", values="session_time")
    laps = int(race.loc[race["driver"] == driver, "lap"].max())
    lead = race[race["pos"] == 1].set_index("lap")["status"].fillna("")
    neutral = {lap for lap, s in lead.items() if any(ch in s for ch in "4567")}
    safety_car = {lap for lap, s in lead.items() if "4" in s}     # full SC: the field bunches up (a VSC freezes gaps)
    deployed = {lap for lap, s in lead.items() if any(ch in s for ch in "46")}   # SC or VSC out (not "ending")
    lt = race.pivot_table(index="lap", columns="driver", values="lap_time")
    clean_lt = race[~race["pit_in"] & ~race["pit_out"]].pivot_table(index="lap", columns="driver", values="lap_time")
    others = [x for x in S.columns if x != driver]
    comps = [comp for comp, _ in plan]
    stops = list(np.cumsum([n for _, n in plan])[:-1])    # pit at the end of these laps
    pace = p["pace"][driver]
    T = S.at[1, driver]                                   # the start and lap 1 as they really happened
    stuck_laps = 0
    held = {}                                             # car ahead -> chance we are still behind it
    stint, start = 0, 1                                   # current stint and the lap it began
    for lap in range(2, laps + 1):
        if stint < len(stops) and lap - 1 == stops[stint]:
            stint, start = stint + 1, lap
        # react only to a safety car or VSC already out on the previous lap, so the call is one a pit wall
        # could really make before the car reaches the pit entry
        if sc_window and lap - 1 in deployed and stint < len(stops) and 0 <= stops[stint] - lap <= sc_window \
                and lap - start >= 3:
            stops[stint] = lap                             # cheap stop under the safety car
        comp, age = comps[min(stint, len(comps) - 1)], lap - start + 1
        if lap in neutral:
            base = float(np.nanmedian(clean_lt.loc[lap].to_numpy())) if lap in clean_lt.index else float(lt.loc[lap].median())
        else:
            wear = max(0.0, max(model.loss_after(p, comp, a) for a in range(1, age + 1)))
            base = pace + p["fuel"] * lap + p[f"offset_{comp}"] + wear
        if start == lap and lap > 2 and stint > 0:         # pitted at the end of the previous lap
            base += pit_loss * (0.5 if (lap - 1 in neutral or lap in neutral) else 1.0)
        prov = T + base
        prev = S.loc[lap - 1, others]
        now = S.loc[lap, others] if lap in S.index else pd.Series(dtype=float)
        # deal with the cars ahead one at a time (a train of cars can hold the car up twice)
        for _ in range(5):
            ahead = prev[(prev < T) & now.notna()]
            ahead = ahead[now[ahead.index] > T - 30]       # ignore cars a lap or more up the road
            if ahead.empty:
                break
            a = ahead.idxmax()
            if prov > now[a] + FOLLOW:                     # no interaction this lap
                break
            their_lap = now[a] - prev[a]
            advantage = their_lap - base
            if lap not in neutral:
                held[a] = held.get(a, 1.0) * (1 - pass_chance(passing, track, advantage))
                if held[a] < 0.5:                          # more likely than not past by now
                    held.pop(a)
                    prev = prev.drop(a)
                    continue
            prov = max(prov, now[a] + FOLLOW)              # stuck behind
            stuck_laps += 1
            break
        if bunch and lap in safety_car:                   # tested on 2023 and not adopted: made the replay more optimistic
            ahead_now = now[(now < prov) & (now > prov - 60)] if len(now) else now
            if len(ahead_now):
                prov = min(prov, max(ahead_now.max() + SC_GAP, T + base * 0.5))
        T = prov
    finished = S.loc[laps, others].dropna() if laps in S.index else pd.Series(dtype=float)
    return {"time": T, "position": int((finished < T).sum()) + 1, "stuck_laps": stuck_laps}


def actual_plan(race: pd.DataFrame, driver: str):
    g = race[race["driver"] == driver].sort_values("lap")
    plan = []
    for _, s in g.groupby("stint", sort=True):
        plan.append((s["compound"].iloc[0], len(s)))
    return plan


def parse(plan_str: str):
    return [({"S": "SOFT", "M": "MEDIUM", "H": "HARD"}[p[0]], int(p[1:])) for p in plan_str.split(" > ")]


def evaluate(d: pd.DataFrame, c: pd.DataFrame, years, ridge: float, k: float, passing: dict,
             life_stints: pd.DataFrame | None = None, life_q=(), sc_windows=(), top: int = 10) -> pd.DataFrame:
    """For every dry race in `years` and each of its top-`top` finishers who ran the full
    distance: replay the team's real plan, the model's pre-race plan (fastest by lap time), the
    model's plan with tyre-life limits (one per quantile in life_q) and the best plan by lap time
    in hindsight. One row per driver per race."""
    from . import life
    pl = strategy.pit_losses(d)
    pl["track"] = [forecast.track(a, b) for a, b in zip(pl["race"], pl["year"])]
    rows, cache = [], {}
    races = d[d["year"].isin(years)][["race_id", "date", "race", "year", "total_laps"]].drop_duplicates("race_id").sort_values("date")
    for rid, date, rname, year, total in races.itertuples(index=False):
        race = d[d["race_id"] == rid]
        if race["compound"].isin(["INTERMEDIATE", "WET"]).any() or race["status"].fillna("").str.contains("5").any():
            continue                                        # wet or red-flagged
        this = c[c["race_id"] == rid]
        if this["compound"].nunique() < 2:
            continue
        past_laps = c[c["date"] < date]
        key = past_laps["race_id"].nunique()
        if key not in cache:
            glob = forecast.typical(model.fit_all(past_laps, ridge=1.0))
            cache = {key: (forecast.race_params(past_laps, glob, ridge), glob)}
        past, glob = cache[key]
        trk = forecast.track(rname, year)
        fc = forecast.track_forecast(past, trk, glob, k)
        hind = model.fit_race(this, prior=glob, ridge=ridge)
        pp = pl[(pl["track"] == trk) & (pl["year"] < year)]["pit_loss"]
        pit_f = pp.median() if len(pp) else pl[pl["year"] < year]["pit_loss"].median()
        ph = pl.loc[pl["race_id"] == rid, "pit_loss"]
        pit_h = ph.iloc[0] if len(ph) else pit_f
        total = int(total)
        free = {x: total for x in DRY}
        cands = {"model": strategy.best_plan(fc, total, pit_f, free),
                 "hindsight": strategy.best_plan(hind, total, pit_h, free)}
        for q in life_q:
            caps = life.usable_life(life_stints, trk, date, q)
            caps = {x: max(5, min(total, caps[x])) for x in DRY}
            try:
                cands[f"life_{q}"] = strategy.best_plan(fc, total, pit_f, caps)
            except TypeError:                               # no legal plan under these limits
                cands[f"life_{q}"] = cands["model"]
        fin = race.groupby("driver")["lap"].max()
        finishers = race[(race["lap"] == race["lap"].max())].sort_values("pos")["driver"].head(top)
        for drv in finishers:
            if drv not in hind["pace"] or fin[drv] < total:
                continue
            real = race[race["driver"] == drv]
            team = actual_plan(race, drv)
            if any(cmp not in DRY for cmp, _ in team):
                continue
            row = dict(race_id=rid, year=year, race=rname, track=trk, driver=drv,
                       actual_position=int(real.loc[real["lap"].idxmax(), "pos"]),
                       team_plan=" > ".join(f"{x[0]}{n}" for x, n in team))
            for name, plan in [("team", team)] + [(n, list(zip(v["compounds"], v["laps"]))) for n, v in cands.items()]:
                r = replay(race, drv, plan, hind, pit_h, passing, trk)
                row[f"{name}_position"], row[f"{name}_time"] = r["position"], r["time"]
                row[f"{name}_stuck"] = r["stuck_laps"]
                if name != "team":
                    row[f"{name}_plan"] = " > ".join(f"{x[0]}{n}" for x, n in plan)
                if name == "model":
                    for w in sc_windows:
                        r = replay(race, drv, plan, hind, pit_h, passing, trk, sc_window=w)
                        row[f"sc{w}_position"], row[f"sc{w}_time"] = r["position"], r["time"]
            rows.append(row)
    return pd.DataFrame(rows)
