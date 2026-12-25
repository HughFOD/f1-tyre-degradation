"""Find every pit-stop battle: two cars running one behind the other, and what happened to their
order once both had stopped.

    chaser = the car behind, leader = the car ahead, both read at the line one lap before the first
    of them stops. "Worked" = the chaser is ahead when the second car finishes its out-lap.

The chaser's gain splits exactly into two parts, with nothing left over:

    margin + gap = tyre_gain + stop_gain
    tyre_gain    = the leader's laps on old tyres minus the chaser's same number of laps on new ones
    stop_gain    = the leader's stop (in-lap + out-lap) minus the chaser's
"""
import numpy as np
import pandas as pd

from .data import DRY
from .forecast import track

MAX_GAP = 3.0        # seconds between the two cars
MAX_WAIT = 5         # laps the second car may wait
SEARCH_GAP = 5.0     # wider net, for the sensitivity table
NEUTRAL = set("4567")   # safety car, red flag, virtual safety car


def find(d: pd.DataFrame) -> pd.DataFrame:
    """Every pair within SEARCH_GAP seconds, usable or not (see `usable`)."""
    d = d.assign(status=d["status"].fillna("None"), compound=d["compound"].fillna("None"))
    d = d.drop_duplicates(["race_id", "driver", "lap"])
    rows = []
    for rid, g in d.groupby("race_id", sort=False):
        table = {c: g.pivot(index="lap", columns="driver", values=c)
                 for c in ("session_time", "compound", "tyre_age", "pit_in")}
        T, comp, age = table["session_time"], table["compound"], table["tyre_age"]
        pit = table["pit_in"].fillna(False).astype(bool)
        team = g.groupby("driver")["team"].first()
        neutral = g["status"].map(lambda s: bool(set(s) & NEUTRAL)).groupby(g["lap"]).mean() > .2
        if (g["status"] != "None").mean() < .5:         # no track status, so safety cars can't be seen
            continue
        last, end = g.groupby("driver")["lap"].max(), int(g["lap"].max())
        year, race = int(g["year"].iloc[0]), g["race"].iloc[0]
        crossings = np.sort(T.to_numpy()[~np.isnan(T.to_numpy())])

        def changed(x, lap):       # a tyre stop, not a drive-through: the tyres are younger afterwards
            return lap + 1 in age.index and not age.at[lap + 1, x] > age.at[lap, x]

        stops = {x: [int(p) for p in pit.index[pit[x]] if p + 1 > last[x] or changed(x, p)] for x in pit.columns}
        for first in pit.columns:
            for p in stops[first]:
                if p < 5 or p - 1 not in T.index:
                    continue
                order = T.loc[p - 1].dropna().sort_values()
                if first not in order.index:
                    continue
                i = order.index.get_loc(first)
                for j in (i - 1, i + 1):
                    if not 0 <= j < len(order):
                        continue
                    other = order.index[j]
                    gap = abs(order.iloc[j] - order.iloc[i])
                    if gap > SEARCH_GAP or any(p - 3 <= s < p for s in stops[other]):
                        continue
                    later = [s for s in stops[other] if s >= p]
                    q = later[0] if later else None
                    chaser_first = j == i - 1
                    if q == p and not chaser_first:
                        continue                        # both stopped: count the pair once
                    kind = "same lap" if q == p else "chaser first" if chaser_first else "leader first"
                    B, A = (first, other) if chaser_first else (other, first)
                    r = dict(race_id=rid, year=year, race=race, track=track(race, year), kind=kind, chaser=B, leader=A,
                             lap=p, gap=gap, wait=np.nan if q is None else q - p, same_team=team[A] == team[B],
                             neutral_start=bool(neutral.loc[p - 1:p + 1].any()), old_chaser=comp.at[p, B],
                             old_leader=comp.at[p, A], leader_age=age.at[p, A])
                    if q is not None and q + 1 in T.index:
                        pB, pA = (p, q) if chaser_first else (q, p)
                        r.update(neutral=bool(neutral.loc[p - 1:q + 1].any()),
                                 again=any(p < s <= q + 1 for s in stops[first]),
                                 new_chaser=comp.at[pB + 1, B], new_leader=comp.at[pA + 1, A],
                                 margin=T.at[q + 1, A] - T.at[q + 1, B],
                                 stop_gain=(T.at[pA + 1, A] - T.at[pA - 1, A]) - (T.at[pB + 1, B] - T.at[pB - 1, B]))
                        r["tyre_gain"] = r["margin"] + gap - r["stop_gain"]
                        out = T.at[pB + 1, B]
                        if out > crossings[0]:
                            r["clear"] = out - crossings[np.searchsorted(crossings, out) - 1]   # car ahead on rejoining
                        e = int(min(last[A], last[B]))
                        if e >= end - 1 and e in T.index:
                            r["ahead_at_flag"] = float(T.at[e, B] < T.at[e, A])
                    rows.append(r)
    return pd.DataFrame(rows)


def usable(b: pd.DataFrame, max_gap: float = MAX_GAP, max_wait: int = MAX_WAIT) -> pd.DataFrame:
    """Fair fights: close, dry, no safety car, not teammates, and the second car answers in time."""
    dry = b[["old_chaser", "old_leader", "new_chaser", "new_leader"]].isin(DRY).all(axis=1)
    m = b[(b["gap"] <= max_gap) & (b["wait"] <= max_wait) & dry & ~b["same_team"].astype(bool)
          & (b["neutral"] == False) & (b["again"] == False) & b["margin"].notna()].copy()     # noqa: E712
    m["worked"] = (m["margin"] > 0).astype(int)
    return m
