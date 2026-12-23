"""Ideas tried to improve the forecasts and plans, kept so every number in the README can be
reproduced. Each was judged on the validation season (2023) first; only an idea that helped there
would have been run on 2024-2026. The noise-floor analysis uses 2024-2026 because it is
descriptive (it fits nothing).
"""
import itertools

import numpy as np
import pandas as pd

from . import forecast, model, strategy

VALIDATION = [2023]


def temperature(params: pd.DataFrame, last_year: int = 2023) -> pd.DataFrame:
    """At the same track, do hotter races wear tyres more? Race-to-race change in time lost after
    20 laps vs change in track temperature, both relative to the track's average (2019-2023)."""
    r = params[params["year"] <= last_year].copy()
    rows = []
    for k in model.COMPOUNDS:
        u = r[r[f"laps_{k}"] >= 100].copy()
        u["loss20"] = model.loss_after(u, k, 20)
        u = u[u.groupby("track")["track"].transform("size") >= 2]
        dl = u["loss20"] - u.groupby("track")["loss20"].transform("mean")
        dt = u["track_temp"] - u.groupby("track")["track_temp"].transform("mean")
        rows.append({"compound": k, "races": len(u), "s per 20 laps per degC": float(np.polyfit(dt, dl, 1)[0]),
                     "correlation": float(np.corrcoef(dt, dl)[0, 1])})
    return pd.DataFrame(rows)


def _team_adjusted(w: pd.DataFrame, by: str, k: float, window: int) -> np.ndarray:
    """Forecast + the team's (or driver's) average miss in its last `window` races, shrunk by k."""
    out = np.full(len(w), np.nan)
    for n, idx in w.groupby("n").groups.items():
        past = w[(w["n"] < n) & (w["n"] >= n - window)]
        st = past.groupby(by)["res"].agg(["sum", "count"])
        g = w.loc[idx]
        out[w.index.get_indexer(idx)] = (g["track_history"] + g[by].map(st["sum"]).fillna(0.0)
                                         / (g[by].map(st["count"]).fillna(0.0) + k))
    return out


def team_wear(c: pd.DataFrame, ridge: float, k: float) -> dict:
    """Do some teams (or drivers) consistently wear tyres more than forecast? Settings picked on
    2023; the best is then scored on 2024-2026."""
    w = forecast.walk_forward(c, list(range(2021, 2027)), ridge, k).reset_index(drop=True)
    w["res"] = w["slope"] - w["track_history"]
    order = w[["race_id", "date"]].drop_duplicates().sort_values("date").reset_index(drop=True)
    w = w.merge(order.assign(n=range(len(order)))[["race_id", "n"]], on="race_id")

    def mae(col, years):
        m = w["year"].isin(years)
        return float(((w.loc[m, col] - w.loc[m, "slope"]).abs() * 19).mean())

    grid = []
    for by, kk, win in itertools.product(["team", "driver"], [10, 30, 100], [5, 10, 20]):
        w["adj"] = _team_adjusted(w, by, kk, win)
        grid.append((mae("adj", VALIDATION), by, kk, win))
    best = min(grid)
    w["adj"] = _team_adjusted(w, best[1], best[2], best[3])
    hold = [2024, 2025, 2026]
    return {"best setting (2023)": f"{best[1]}, k={best[2]}, last {best[3]} races",
            "2023 without": mae("track_history", VALIDATION), "2023 with": best[0],
            "2024-26 without": mae("track_history", hold), "2024-26 with": mae("adj", hold)}


def robust_planning(d: pd.DataFrame, c: pd.DataFrame, ridge: float, k: float) -> pd.DataFrame:
    """Plan for the race as it might go: average over simulated races (wear varied as much as it
    has year to year at each track; safety cars as often as they've happened there)."""
    rows = []
    for name, kw in (("wear spread + safety cars", {}), ("safety cars only", {"use_spread": False}),
                     ("wear spread only", {"use_sc": False})):
        e = strategy.evaluate_robust(d, c, VALIDATION, ridge, k, **kw)
        rows.append({"variant": name, "races": len(e),
                     "plain plan, median s lost": float(e["plain_cost"].median()),
                     "robust plan, median s lost": float(e["robust_cost"].median()),
                     "plain starts on soft": float(e["plain"].str.startswith("S").mean()),
                     "robust starts on soft": float(e["robust"].str.startswith("S").mean())})
    return pd.DataFrame(rows)


def stint_caps(d: pd.DataFrame, c: pd.DataFrame, ridge: float, k: float) -> pd.DataFrame:
    """Only plan stints as long as teams have actually run each compound at that track."""
    rows = []
    for name, caps in (("no caps", None), ("longest stint run there", {"quantile": 1.0}),
                       ("90th percentile", {"quantile": 0.9}), ("75th percentile", {"quantile": 0.75})):
        e = strategy.evaluate(d, c, VALIDATION, ridge, k, caps_by_track=caps)
        rows.append({"stint limit": name, "races": len(e),
                     "mean s lost vs best plan (lap-time model)": float(e["plan_cost"].mean()),
                     "stops match winner": float((e["plan_stops"] == e["winner_stops"]).mean()),
                     "first stop vs winner, laps later": float((e["plan_first_stop"] - e["winner_first_stop"]).mean()),
                     "starts on soft": float(e["plan"].str.startswith("S").mean())})
    return pd.DataFrame(rows)


def noise_floor(w: pd.DataFrame, max_age_gap: int = 3) -> dict:
    """How differently do stints behave that should behave the same: same race, same compound,
    tyre ages within a few laps at both ends? With independent noise in each, the typical gap
    between two such stints is sqrt(2) times the per-stint noise."""
    diffs, mates = [], []
    for _, g in w.groupby(["race_id", "compound"]):
        g = g.reset_index(drop=True)
        for i, j in itertools.combinations(range(len(g)), 2):
            a, b = g.iloc[i], g.iloc[j]
            if abs(a["age0"] - b["age0"]) <= max_age_gap and abs(a["age1"] - b["age1"]) <= max_age_gap:
                diffs.append(abs(a["slope"] - b["slope"]) * 19)
                mates.append(a["team"] == b["team"])
    diffs, mates = np.array(diffs), np.array(mates)
    return {"matched pairs": int(len(diffs)), "teammate pairs": int(mates.sum()),
            "unpredictable part, s per 20 laps (all pairs)": float(diffs.mean() / np.sqrt(2)),
            "unpredictable part, s per 20 laps (teammates)": float(diffs[mates].mean() / np.sqrt(2))}


def practice_in_strategy(d: pd.DataFrame, c: pd.DataFrame, runs: pd.DataFrame, ridge: float, k: float) -> pd.DataFrame:
    """Do pit plans get better if wear is first shifted by this weekend's practice long runs?"""
    rows = []
    for name, wk in (("track history only", None), ("+ practice, all compounds", {"beta": 0.15, "k": 10}),
                     ("+ practice, each compound's own", {"beta": 0.5, "k": 10, "per_compound": True, "k_comp": 10}),
                     ("+ practice, each compound's own (stronger)", {"beta": 1.0, "k": 10, "per_compound": True, "k_comp": 10})):
        e = strategy.evaluate(d, c, VALIDATION, ridge, k, runs=runs if wk else None, weekend=wk)
        rows.append({"plan uses": name, "races": len(e),
                     "median s lost vs best plan": float(e["plan_cost"].median()),
                     "mean s lost": float(e["plan_cost"].mean()),
                     "stops match winner": float((e["plan_stops"] == e["winner_stops"]).mean()),
                     "first stop vs winner, laps later": float((e["plan_first_stop"] - e["winner_first_stop"]).mean()),
                     "starts on soft": float(e["plan"].str.startswith("S").mean())})
    return pd.DataFrame(rows)


def new_tracks(w: pd.DataFrame) -> pd.DataFrame:
    """Forecast error on tracks raced before vs tracks with no history (2024-26 stints)."""
    rows = []
    for seen, g in w.groupby("track_seen_before"):
        rows.append({"track": "raced before" if seen else "no history", "stints": len(g),
                     **{f: float(((g[f] - g["slope"]).abs() * 19).mean()) for f in ("typical", "track_history", "weekend")}})
    return pd.DataFrame(rows)


def session_weights(val: pd.DataFrame, hold: pd.DataFrame, beta: float = 0.15, k: float = 10) -> dict:
    """Should race-simulation sessions count more? Weights for FP1 / FP3 / sprint relative to FP2,
    chosen on 2023, scored on 2024-26 against equal weights."""
    S = ("FP1", "FP2", "FP3", "S")

    def pred(w, b, kk, wts):
        num = sum(wts[s] * w[f"wk_sum_{s}"] for s in S)
        n = sum(wts[s] * w[f"wk_n_{s}"] for s in S)
        return w["track_history"] + b * num / (n + kk)

    def mae(w, p):
        return float(((p - w["slope"]).abs() * 19).mean())

    equal = {s: 1.0 for s in S}
    grid = []
    for f1, f3, sp, b, kk in itertools.product([0, .5, 1], [0, .5, 1], [1, 2, 4], [.1, .15, .25, .35], [5, 10, 20]):
        wts = {"FP1": f1, "FP2": 1.0, "FP3": f3, "S": sp}
        grid.append((mae(val, pred(val, b, kk, wts)), wts, b, kk))
    best = min(grid, key=lambda r: r[0])
    return {"best weights (2023)": best[1], "2023 equal": mae(val, pred(val, beta, k, equal)), "2023 best": best[0],
            "2024-26 equal": mae(hold, pred(hold, beta, k, equal)),
            "2024-26 best": mae(hold, pred(hold, best[2], best[3], best[1]))}


def pirelli_compounds(c: pd.DataFrame, runs: pd.DataFrame, params: pd.DataFrame, ridge: float, k: float) -> dict:
    """Does knowing which rubber Pirelli brought (C0-C6) help? (1) Forecast each compound from the
    same rubber's wear at that track, whatever it was called then; scored overall and where
    Pirelli changed the compounds from the previous visit. (2) Typical wear by C-number."""
    alloc = forecast.load_allocations()
    w = forecast.walk_forward(c, list(range(2023, 2027)), ridge, k, runs=runs, alloc=alloc)
    al = alloc.copy()
    al["track"] = [forecast.track(r, y) for r, y in zip(al["race"], al["year"])]
    al = al.sort_values("year")
    key = al[["hard", "medium", "soft"]].astype(str).agg("/".join, axis=1)
    prev = al.groupby(["track", "gen"])[["hard", "medium", "soft"]].shift(1)
    al["changed"] = prev.notna().all(axis=1) & (key != prev.astype("Int64").astype(str).agg("/".join, axis=1))
    w = w.merge(al[["year", "race", "changed"]], on=["year", "race"], how="left")

    def mae(g, col):
        return float(((g[col] - g["slope"]).abs() * 19).mean())

    out = {}
    for name, yrs in (("2023", [2023]), ("2024-26", [2024, 2025, 2026])):
        g = w[w["year"].isin(yrs)]
        ch = g[g["changed"] == True]  # noqa: E712
        out[name] = {"label-based": mae(g, "track_history"), "rubber-matched": mae(g, "rubber"),
                     "races where Pirelli changed compounds": int(ch["race_id"].nunique()),
                     "...label-based there": mae(ch, "track_history"), "...rubber-matched there": mae(ch, "rubber")}
    p = params.merge(alloc, on=["year", "race"])
    rows = []
    for _, r in p.iterrows():
        for lab in model.COMPOUNDS:
            if r[f"laps_{lab}"] >= 100:
                rows.append((r["gen"], f"C{r[lab.lower()]}", float(model.loss_after(r, lab, 20))))
    t = pd.DataFrame(rows, columns=["generation", "compound", "loss20"])
    out["median s lost after 20 laps, by rubber"] = {
        f"{g} {cc}": round(float(v), 2) for (g, cc), v in t.groupby(["generation", "compound"])["loss20"].median().items()}
    return out


def replay_choices(d: pd.DataFrame, c: pd.DataFrame, ridge: float, k: float, years=(2021, 2022, 2023)) -> dict:
    """Choices made inside the race replay on seasons before the 2024-26 test: how many laps ahead of a
    planned stop a safety car should trigger an early stop, and whether tyre-life limits (the lap by
    which 50%, 75% or 90% of earlier stints on that compound at that track had been pitted,
    Kaplan-Meier) help plans. Each season's overtaking model is learned only from seasons before it.
    Average finishing position of the replayed top-10 finishers; lower is better."""
    from . import life, replay
    windows = (3, 6, 10, 15, 20)
    parts = []
    for y in years:
        early = c[c["year"] < y]
        pairs = replay.passing_pairs(d[d["year"] < y], early, ridge, forecast.typical(model.fit_all(early, ridge=1.0)))
        parts.append(replay.evaluate(d, c, [y], ridge, k, replay.pass_model(pairs), life_stints=life.stints(d),
                                     life_q=(0.5, 0.75, 0.9), sc_windows=windows))
    r = pd.concat(parts, ignore_index=True)
    cols = [x for x in r.columns if x.endswith("_position") and x != "actual_position"]
    changed = {w: int(sum((g[f"sc{w}_time"] != g["model_time"]).any() for _, g in r.groupby("race_id"))) for w in windows}
    return {"seasons": list(years), "drivers replayed": len(r), "races": int(r["race_id"].nunique()),
            "average finish": {x[:-9]: round(float(r[x].mean()), 3) for x in cols},
            "average finish by season": {int(y): {x[:-9]: round(float(g[x].mean()), 2) for x in cols} for y, g in r.groupby("year")},
            "races where the SC rule changed anything, by window": changed}
