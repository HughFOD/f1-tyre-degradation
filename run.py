"""Runs everything: download, tidy, fit, test, charts. Results go to output/ and docs/img/.

    python run.py            (first run downloads ~140 MB of lap data from GitHub)
"""
import json
import time

import numpy as np
import pandas as pd

from tyres import data, forecast, model, replay, report, strategy

# Chosen on 2023 only (validation). 2024-2026 is the holdout.
MIN_GAP = 2.0      # seconds behind the car ahead for a lap to count as clean air
RIDGE = 300        # how strongly a race's estimates are pulled toward typical values
TRACK_K = 0.3      # how much a track's own history is trusted vs the typical race
WEEKEND = {"beta": 0.15, "k": 10}   # how much this weekend's practice/sprint long runs shift it
VALIDATION, HOLDOUT = [2023], [2024, 2025, 2026]
SC_WINDOW = 10                 # pit early if an SC/VSC comes out within this many laps of a stop (chosen on 2023)
RANGE_HISTORY = [2021, 2022]   # forecast too, only so later seasons' ranges have more misses to learn from


def main():
    t0 = time.time()
    out = data.ROOT / "output"
    img = data.ROOT / "docs" / "img"
    out.mkdir(exist_ok=True)
    img.mkdir(parents=True, exist_ok=True)

    print("1/4 Lap data ...")
    data.download()
    d = data.add_gap(data.build())
    c = data.clean_laps(d, min_gap=MIN_GAP)
    runs = data.long_runs(data.build_other(d))
    runs.to_csv(out / "long_runs.csv", index=False)
    print(f"    {d['race_id'].nunique()} races, {len(d):,} laps, {len(c):,} clean-air laps; "
          f"{len(runs):,} practice/sprint long runs")

    print("2/4 Wear: every race fitted, then forecast from earlier races ...")
    glob = forecast.typical(model.fit_all(c, ridge=1.0))
    params = forecast.race_params(c, glob, RIDGE)
    params.to_csv(out / "wear_by_race.csv", index=False)
    summary = {}
    # Forecast every season from 2021 on: 2021-22 are only used to build the ranges for later seasons.
    both = forecast.add_weekend(forecast.walk_forward(c, RANGE_HISTORY + VALIDATION + HOLDOUT, RIDGE, TRACK_K,
                                                      runs=runs), **WEEKEND)
    both = forecast.add_ranges(both)                  # each season's ranges from all earlier seasons' misses
    summary["ranges_holdout"] = forecast.range_coverage(both[both["year"].isin(HOLDOUT)])
    miss = both["slope"] - both["weekend"]          # every season's misses, for live.py's ranges
    (out / "ranges.json").write_text(json.dumps(
        {k: [float(x) for x in np.quantile(miss[both["compound"] == k], [0.1, 0.9])] for k in model.COMPOUNDS}))
    for name, yrs in (("validation", VALIDATION), ("holdout", HOLDOUT)):
        w = both[both["year"].isin(yrs)]
        w.to_csv(out / f"stint_forecasts_{name}.csv", index=False)
        summary[f"stint_{name}"] = forecast.score(w).round(3).to_dict("records")
        if name == "holdout":
            from tyres import experiments
            floor = experiments.noise_floor(w)
            summary["noise_floor_holdout"] = floor
            report.forecast_errors(w, img / "stint_forecast_error.png",
                                   floor=floor["unpredictable part, s per 20 laps (all pairs)"])
            summary["stint_holdout_by_compound"] = {
                k: forecast.score(g).set_index("forecast")["MAE (s per 20 laps)"].round(3).to_dict()
                for k, g in w.groupby("compound")}
    live = forecast.walk_forward_live(c, VALIDATION, RIDGE, TRACK_K)
    summary["live_update_validation"] = {f: round(float(((live[f] - live["slope"]).abs() * 19).mean()), 3)
                                         for f in ("typical", "track_history", "live")}

    print("3/4 Strategy: pre-race plan vs hindsight vs the winner ...")
    for name, yrs in (("validation", VALIDATION), ("holdout", HOLDOUT)):
        e = strategy.evaluate(d, c, yrs, RIDGE, TRACK_K)
        e.to_csv(out / f"strategy_{name}.csv", index=False)
        sc = e["sc_share"] > 0
        summary[f"strategy_{name}"] = {
            "dry races": len(e),
            "plan cost vs hindsight best, median s": round(float(e["plan_cost"].median()), 1),
            "plan cost, mean s": round(float(e["plan_cost"].mean()), 1),
            "stops match hindsight": round(float((e["plan_stops"] == e["hindsight_stops"]).mean()), 2),
            "stops match winner": round(float((e["plan_stops"] == e["winner_stops"]).mean()), 2),
            "hindsight stops match winner": round(float((e["hindsight_stops"] == e["winner_stops"]).mean()), 2),
            "first stop, model minus winner, mean laps": round(float((e["plan_first_stop"] - e["winner_first_stop"]).mean()), 1),
            "plan starts on soft": round(float(e["plan"].str.startswith("S").mean()), 2),
            "winner started on soft": round(float(e["winner_plan"].str.startswith("S").mean()), 2),
            "races with SC/VSC": int(sc.sum()),
            "winner 2+ stops, with SC": round(float((e.loc[sc, "winner_stops"] >= 2).mean()), 2),
            "winner 2+ stops, no SC": round(float((e.loc[~sc, "winner_stops"] >= 2).mean()), 2),
        }
        if name == "holdout":
            report.first_stops(e, img / "first_stop.png")

    print("    ... and by finishing position: replaying each top-10 finisher's race with other plans")
    pairs = replay.passing_pairs(d, c, RIDGE, glob)
    for name, yrs in (("validation", VALIDATION), ("holdout", HOLDOUT)):
        passing = replay.pass_model(pairs[pairs["year"] < min(yrs)])     # passing learned from earlier seasons
        r = replay.evaluate(d, c, yrs, RIDGE, TRACK_K, passing, sc_windows=(SC_WINDOW,))
        r.to_csv(out / f"replay_{name}.csv", index=False)
        sc = f"sc{SC_WINDOW}"
        summary[f"replay_{name}"] = {
            "drivers replayed": len(r), "races": int(r["race_id"].nunique()),
            "team plan replay within 1 place of the real result": round(float(((r["team_position"] - r["actual_position"]).abs() <= 1).mean()), 2),
            **{f"average finish, {lab}": round(float(r[f"{col}_position"].mean()), 2) for lab, col in
               (("team's real plan", "team"), ("model plan", "model"), ("model plan + safety-car rule", sc),
                ("best plan in hindsight", "hindsight"))},
            "model + SC rule beats team plan": round(float((r[f"{sc}_position"] < r["team_position"]).mean()), 2),
            "model + SC rule loses to team plan": round(float((r[f"{sc}_position"] > r["team_position"]).mean()), 2),
        }

    print("4/4 Charts ...")
    # Headline chart: the lowest- and highest-wear 2026 dry races with reliable estimates
    # (at least two compounds with 150+ clean laps), picked from wear_by_race.csv.
    ids = d[d["year"] == 2026].drop_duplicates("race").set_index("race")["race_id"]
    report.wear_pair(c, ids["Italian Grand Prix"], ids["Hungarian Grand Prix"],
                     img / "wear_monza_vs_hungary_2026.png")
    (out / "summary.json").write_text(json.dumps(summary, indent=2, default=float))
    if (out / "experiments.json").exists():           # the page also shows the experiments' results
        from tyres import website
        website.build()
    print(f"\nDone in {time.time() - t0:.0f}s. See output/summary.json")
    return summary


if __name__ == "__main__":
    main()
