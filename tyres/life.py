"""How long a set of tyres really lasts, learned from when teams chose to take them off.

Lap times only show wear while the car is in clean air. Teams also pit for graining, overheating
and the sudden drop-off ("cliff") at the end of a tyre's life, and that knowledge shows up in
WHEN they pit. Treat each stint as a survival time: a green-flag pit stop is an "event" (the team
judged the tyre done); a stint that reached the flag, ended in a safety-car stop, or ended in a
retirement is "censored" (the tyre would have lasted at least that long). A Kaplan-Meier estimate
then gives, per compound and track, the tyre age by which a given share of sets were retired.
"""
import numpy as np
import pandas as pd

from . import forecast
from .data import DRY

NEUTRAL = "4|6|7"            # safety car / VSC / red flag codes in the track status


def stints(d: pd.DataFrame) -> pd.DataFrame:
    """One row per stint on dry tyres: compound, tyre age when it came off, and whether that
    was a choice (green-flag pit stop) or censored."""
    d = d.sort_values(["race_id", "driver", "lap"])
    last_lap = d.groupby("race_id")["lap"].transform("max")
    rows = []
    for (rid, drv, st), g in d.groupby(["race_id", "driver", "stint"], sort=False):
        comp = g["compound"].iloc[0]
        if comp not in DRY or g["compound"].nunique() != 1 or g["tyre_age"].isna().all():
            continue
        end = g.iloc[-1]
        recent = g["status"].tail(2).fillna("").str.contains(NEUTRAL).any()
        chose = bool(end["pit_in"]) and not recent
        finished = end["lap"] >= last_lap.loc[end.name] - 1
        rows.append(dict(race_id=rid, year=end["year"], race=end["race"], date=end["date"], driver=drv,
                         compound=comp, age_end=float(g["tyre_age"].max()), event=chose,
                         ended="pit" if chose else ("flag" if finished else ("neutralised" if recent else "other"))))
    s = pd.DataFrame(rows)
    s["track"] = [forecast.track(r, y) for r, y in zip(s["race"], s["year"])]
    return s


def km_quantile(age: np.ndarray, event: np.ndarray, q: float) -> float:
    """Tyre age by which a share q of sets had been retired by choice (Kaplan-Meier). If fewer
    than q were ever retired by choice, returns the oldest age seen (a lower bound)."""
    order = np.argsort(age, kind="stable")
    age, event = age[order], event[order]
    surv, n = 1.0, len(age)
    for t in np.unique(age):
        at_risk = (age >= t).sum()
        d = ((age == t) & event).sum()
        if at_risk:
            surv *= 1 - d / at_risk
        if 1 - surv >= q:
            return float(t)
    return float(age.max()) if n else np.nan


def usable_life(s: pd.DataFrame, track: str, before, q: float, k: float = 20.0) -> dict:
    """Usable life per compound at `track`, from stints before date `before`: the track's own
    Kaplan-Meier quantile blended with the all-track one (weight n/(n+k) on the track's n stints)."""
    past = s[s["date"] < before]
    out = {}
    for comp in DRY:
        a = past[past["compound"] == comp]
        glob = km_quantile(a["age_end"].to_numpy(), a["event"].to_numpy(), q)
        h = a[a["track"] == track]
        if len(h) >= 5:
            own = km_quantile(h["age_end"].to_numpy(), h["event"].to_numpy(), q)
            wgt = len(h) / (len(h) + k)
            out[comp] = int(round(wgt * own + (1 - wgt) * glob))
        else:
            out[comp] = int(round(glob)) if np.isfinite(glob) else 60
    return out
