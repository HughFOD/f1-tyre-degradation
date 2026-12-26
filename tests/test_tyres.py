"""Checks: no forecast uses its own race or later ones, strategies obey the rules, and the
lap filters remove what they should."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tyres import data, forecast, model, strategy  # noqa: E402

WEAR = {"SOFT": (0.10, -0.6), "MEDIUM": (0.06, -0.3), "HARD": (0.03, 0.0)}   # s/lap, offset vs hard


def fake_laps(races=8, drivers=8, laps=40, seed=0) -> pd.DataFrame:
    """Made-up dry races: every driver one-stops (on different laps), half start on soft, half on
    medium, then hard."""
    rng = np.random.default_rng(seed)
    rows = []
    for r in range(races):
        date = pd.Timestamp("2023-03-01") + pd.to_timedelta(14 * r, unit="D")
        for i in range(drivers):
            # drivers stop on different laps: that is what lets fuel and wear be told apart
            stop = 12 + (3 * i + r) % 14
            first = "SOFT" if i % 2 == 0 else "MEDIUM"
            pace = 90 + 0.2 * i
            for lap in range(1, laps + 1):
                comp, age = (first, lap) if lap <= stop else ("HARD", lap - stop)
                w, off = WEAR[comp]
                t = pace - 0.06 * lap + off + w * age + rng.normal(0, 0.15)
                rows.append(dict(driver=f"D{i}", team="T", lap=lap, lap_time=t, compound=comp,
                                 stint=1 if lap <= stop else 2, tyre_age=age, fresh=True, pos=i + 1,
                                 status="1", pit_in=lap == stop, pit_out=lap == stop + 1, accurate=True,
                                 deleted=False, session_time=lap * 90 + i * 3.0, track_temp=35.0,
                                 year=2023 + (r >= races // 2), race=f"GP{r % 4}", date=date,
                                 total_laps=laps, round=r + 1, race_id=f"R{r:02d}"))
    return pd.DataFrame(rows)


def test_model_recovers_known_wear():
    c = data.clean_laps(fake_laps(), min_gap=None)
    p = model.fit_race(c[c["race_id"] == "R00"], ridge=0.01)
    assert p["fuel"] == pytest.approx(-0.06, abs=0.02)
    for k, (w, off) in WEAR.items():
        assert model.loss_after(p, k, 10) == pytest.approx(10 * w, abs=0.25)


def test_clean_laps_drops_pit_laps_lap_one_and_neutralised_laps():
    d = fake_laps(races=1)
    d.loc[d["lap"] == 7, "status"] = "14"          # safety car on lap 7
    c = data.clean_laps(d, min_gap=None)
    assert not c["pit_in"].any() and not c["pit_out"].any()
    assert (c["lap"] > 1).all() and not (c["lap"] == 7).any()


def test_gap_to_car_ahead():
    d = data.add_gap(fake_laps(races=1))
    assert np.isinf(d.loc[d["pos"] == 1, "gap_ahead"]).all()
    assert np.allclose(d.loc[d["pos"] == 2, "gap_ahead"], 3.0)


def test_forecasts_only_use_earlier_races(monkeypatch):
    seen = []
    orig = model.fit_all

    def spy(c, *a, **k):
        seen.append(c["date"].max())
        return orig(c, *a, **k)

    monkeypatch.setattr(model, "fit_all", spy)
    c = data.clean_laps(fake_laps(), min_gap=None)
    test_years = [2024]
    w = forecast.walk_forward(c, test_years, ridge=100, k=0.3)
    first_test = c.loc[c["year"].isin(test_years), "date"].min()
    assert seen and max(seen) < c["date"].max()
    assert min(seen) < first_test
    for rid in w["race_id"].unique():                    # every forecast row's race is after its history
        assert c.loc[c["race_id"] == rid, "date"].iloc[0] >= first_test


def test_plans_obey_the_rules():
    p = {"fuel": -0.06, **{f"offset_{k}": v[1] for k, v in WEAR.items()},
         **{f"wear_{k}": v[0] for k, v in WEAR.items()}, **{f"curve_{k}": 0.0 for k in WEAR}}
    ms = {k: 50 for k in WEAR}
    for comps, lens in strategy.plans(50, ms):
        assert len(set(comps)) >= 2 and sum(lens) == 50 and min(lens) >= 5
    best = strategy.best_plan(p, 50, pit_loss=22, max_stint=ms)
    assert best["stops"] in (1, 2)


def test_stint_order_is_free_to_the_model_and_set_on_purpose():
    import itertools
    p = {"fuel": -0.06, **{f"offset_{k}": v[1] for k, v in WEAR.items()},
         **{f"wear_{k}": v[0] for k, v in WEAR.items()}, **{f"curve_{k}": 0.0 for k in WEAR}}
    for n in (2, 3):
        for comps in itertools.product(strategy.COMPOUNDS, repeat=n):
            if len(set(comps)) < 2:
                continue
            lens = (10, 25, 15)[:n]
            got_c, got_l = strategy.arrange(comps, lens)
            assert sorted(zip(got_c, got_l)) == sorted(zip(comps, lens))          # the same stints ...
            assert strategy.plan_time(p, got_c, got_l, 22) == pytest.approx(strategy.plan_time(p, comps, lens, 22))
            for order in itertools.permutations(zip(comps, lens)):                 # ... whatever order they came in
                assert strategy.arrange(*zip(*order)) == (got_c, got_l)
    best = strategy.best_plan(p, 50, pit_loss=22, max_stint={k: 50 for k in WEAR})
    assert strategy.arrange(best["compounds"], best["laps"]) == (best["compounds"], best["laps"])
    assert best["first_stop"] == best["laps"][0]
    S, M, H = "SOFT", "MEDIUM", "HARD"
    assert strategy.arrange((S, S, M), (10, 12, 28)) == ((S, M, S), (10, 28, 12))
    assert strategy.arrange((M, M, H), (15, 10, 25)) == ((M, H, M), (10, 25, 15))
    assert strategy.arrange((S, M, H), (10, 15, 25)) == ((M, H, S), (15, 25, 10))


def test_planners_use_the_usual_order_and_lose_no_time():
    # mediums far quicker than the rest and wearing fast: the best plan is two mediums and a short hard
    p = {"fuel": -0.06, "offset_SOFT": 3.0, "wear_SOFT": 0.5, "offset_MEDIUM": -1.0, "wear_MEDIUM": 0.12,
         "offset_HARD": 0.0, "wear_HARD": 0.10, **{f"curve_{k}": 0.0 for k in WEAR}}
    caps = {k: 50 for k in WEAR}
    best = strategy.best_plan(p, 50, pit_loss=15, max_stint=caps)
    assert best["compounds"] == ("MEDIUM", "HARD", "MEDIUM")
    C, L, stops, stop_laps = strategy.plan_matrix(50, caps)
    t = strategy.plan_times(p, 50, C, L, stops, stop_laps, 15)
    ok = strategy.usual_order(C, L)
    assert ok.any() and not ok.all()
    assert t[ok].min() == pytest.approx(t.min()) == pytest.approx(best["time"])


def test_tyre_cost_never_falls_with_age():
    p = {"offset_SOFT": 0.0, "wear_SOFT": 0.05, "curve_SOFT": -0.5}    # a curve that bends down
    costs = [strategy.tyre_cost(p, "SOFT", L) for L in range(1, 60)]
    per_lap = np.diff([0] + costs)
    assert (np.diff(per_lap) >= -1e-9).all()


def test_long_runs_keep_only_race_like_running():
    o = fake_laps(races=1)
    o["session"] = "FP2"
    o.loc[o["lap"] == 10, "lap_time"] += 5          # a push lap / traffic: >3% off, dropped
    o.loc[o["lap"] == 20, "status"] = "2"            # yellow flag: dropped
    runs = data.long_runs(o)
    assert len(runs) and (runs["laps"] >= 5).all()
    assert set(runs["compound"]) <= set(data.DRY)


def test_weekend_shift_is_zero_without_practice():
    w = pd.DataFrame({"track_history": [0.05, 0.10], "wk_sum_all": [0.0, 0.0], "wk_n_all": [0, 0]})
    out = forecast.add_weekend(w, beta=0.15, k=10)
    assert np.allclose(out["weekend"], w["track_history"])


def test_plan_without_softs():
    p = {"fuel": -0.06}
    for k, (w, off) in WEAR.items():
        p.update({f"wear_{k}": w, f"offset_{k}": off, f"curve_{k}": 0.0})
    caps = {k: 50 for k in WEAR}
    p["wear_SOFT"] = 0.02                                             # softs clearly best: the plan uses them
    best = strategy.best_plan(p, 50, 22, caps)
    alt = strategy.without_softs(p, 50, 22, caps, best)
    assert "SOFT" in best["compounds"] and "SOFT" not in alt["compounds"]
    assert sum(alt["laps"]) == 50 and len(set(alt["compounds"])) == 2
    assert alt["slower_by"] > 0
    assert np.isclose(alt["slower_by"], strategy.plan_time(p, alt["compounds"], alt["laps"], 22) - best["time"])
    p["wear_SOFT"], p["offset_SOFT"] = 1.0, 5.0                       # softs hopeless: no alternative needed
    assert strategy.without_softs(p, 50, 22, caps, strategy.best_plan(p, 50, 22, caps)) is None


def test_ranges_use_only_earlier_seasons():
    rng = np.random.default_rng(1)
    n = 200
    w = pd.DataFrame({"year": np.repeat([2023, 2024], n), "compound": "HARD",
                      "weekend": 0.05, "slope": 0.05 + rng.normal(0, 0.02, 2 * n),
                      "age0": 1, "age1": 20, "track_seen_before": True})
    w.loc[w["year"] == 2024, "slope"] += 10           # a wild later season must not affect its own range
    out = forecast.add_ranges(w)
    assert out.loc[out["year"] == 2023, "range_low"].isna().all()      # nothing earlier to learn from
    width = (out["range_high"] - out["range_low"]).dropna()
    assert (width < 0.2).all()                                          # built from 2023's small misses only


def test_ranges_widen_for_short_stints_and_new_tracks():
    scale = forecast.range_scale
    assert scale(1, 20) == 1 and scale(1, 40) == 1                       # never narrower than a 20-lap stint's
    assert scale(1, 10) > scale(1, 15) > 1
    assert np.isclose(scale(5, 14), scale(1, 10))                        # stint length counts, not tyre age
    assert np.isclose(scale(1, 10, True), forecast.RANGE_NEW_TRACK * scale(1, 10))
    # misses noisier at 10 laps than at 20: the ranges must still hold on both
    rng = np.random.default_rng(2)
    n = 4000
    laps = np.tile([10, 20], n)
    noise = 0.02 * (20 / laps) ** forecast.RANGE_POWER
    w = pd.DataFrame({"year": np.repeat([2023, 2024], n), "compound": "HARD", "weekend": 0.05,
                      "slope": 0.05 + rng.normal(0, 1, 2 * n) * noise, "age0": 1, "age1": laps, "track_seen_before": True})
    out = forecast.add_ranges(w).dropna(subset=["range_low"])
    inside = (out["slope"] >= out["range_low"]) & (out["slope"] <= out["range_high"])
    assert inside.groupby(out["age1"]).mean().between(0.77, 0.83).all()


def _two_car_race(laps=20, gap=0.2, slow_by=0.5):
    """Car A leads car B by `gap` s and laps `slow_by` s slower; both on mediums, no stops."""
    import pandas as pd
    rows = []
    for drv, start, lt in (("A", 0.0, 90 + slow_by), ("B", gap, 90.0)):
        for lap in range(1, laps + 1):
            t = 100 + start + (90 + slow_by) + lt * (lap - 1)         # same first lap, so B starts behind
            rows.append(dict(driver=drv, lap=lap, lap_time=lt, session_time=t,
                             compound="MEDIUM", stint=1, pos=1 if drv == "A" else 2, status="1",
                             pit_in=False, pit_out=False))
    return pd.DataFrame(rows)


def _flat_params():
    from tyres import model
    p = {k: 0.0 for k in model.PARAMS}
    p["pace"] = {"A": 90.5, "B": 90.0}
    return p


def test_replay_needs_pace_to_pass():
    from tyres import replay
    race = _two_car_race()
    hard = {"slope": 1.0, "intercept": {}, "default": -50.0}     # passing all but impossible
    easy = {"slope": 1.0, "intercept": {}, "default": 50.0}      # any car alongside gets by
    stuck = replay.replay(race, "B", [("MEDIUM", 20)], _flat_params(), 20, hard, "x")
    free = replay.replay(race, "B", [("MEDIUM", 20)], _flat_params(), 20, easy, "x")
    assert stuck["position"] == 2 and stuck["stuck_laps"] > 10
    assert free["position"] == 1


def test_safety_car_moves_the_stop():
    from tyres import replay
    race = _two_car_race(laps=30, gap=60)                        # no traffic
    race.loc[race["lap"].between(8, 9), "status"] = "4"          # safety car on laps 8-9
    plan = [("MEDIUM", 15), ("HARD", 15)]
    easy = {"slope": 1.0, "intercept": {}, "default": 50.0}
    base = replay.replay(race, "B", plan, _flat_params(), 20, easy, "x")
    early = replay.replay(race, "B", plan, _flat_params(), 20, easy, "x", sc_window=10)
    assert early["time"] < base["time"]                          # half-price stop under the SC


def test_2018_names_become_relative():
    import pandas as pd
    from tyres import data
    s = pd.Series(["SOFT", "ULTRASOFT", "SUPERSOFT", "INTERMEDIATE", None])
    assert data.relative_compounds(s).fillna("missing").tolist() == ["HARD", "SOFT", "MEDIUM", "INTERMEDIATE", "missing"]
    same = pd.Series(["HARD", "MEDIUM", "SOFT"])
    assert data.relative_compounds(same).tolist() == ["HARD", "MEDIUM", "SOFT"]


def test_race_bootstrap_interval_contains_estimate():
    import numpy as np
    import pandas as pd
    from tyres import stats
    rng = np.random.default_rng(1)
    df = pd.DataFrame({"race_id": np.repeat(np.arange(30), 10), "x": rng.normal(1.0, 1.0, 300)})
    r = stats.race_bootstrap(df, lambda f: float(f["x"].mean()), B=500)
    lo, hi = r["95% interval"]
    assert lo < r["estimate"] < hi and r["races"] == 30 and 0.6 < lo and hi < 1.4


def test_rounds_follow_first_session_date(tmp_path):
    import json
    import live
    for name, date in (("Late GP", "2026-06-01T12:00:00"), ("Early GP", "2026-03-01T12:00:00"),
                       ("Pre-Season Testing", "2026-02-20T09:00:00")):
        p = tmp_path / "2026" / name / "Practice 1"
        p.mkdir(parents=True)
        (p / "session_info.json").write_text(json.dumps({"t0_date": date}))
    w = list(live.weekends(2026, raw=tmp_path))
    assert [(x[1], x[4]) for x in w] == [("Early GP", 1), ("Late GP", 2)]


def test_page_tabs_keep_every_old_address(tmp_path, monkeypatch):
    """Links shared before the page had tabs must still land on a section inside a tab."""
    import re
    from tyres import website
    monkeypatch.setattr(website, "DOCS", tmp_path)
    page = Path(website.build()).read_text()
    for old in ("latest", "explorer", "method", "forecast", "strategy", "replay", "undercut", "tried", "by-track", "wear", "start"):
        assert page.count(f'id="{old}"') == 1
    first = page.split('class="panel on" id="home">')[1].split('class="panel"')[0]
    assert re.search(r"<b>\d\.\d s a lap</b>", first)
    assert 'id="latest"' not in first                 # the page opens on every race, not on the newest one
    links = set(re.findall(r'href="#([\w-]+)"', page))
    assert all(f'id="{x}"' in page for x in links)
    assert page.count('class="panel') - 1 == page.split('class="tabs">')[1].split("</div>")[0].count("<a ")


def test_opening_chart_copes_before_and_after_a_race(monkeypatch):
    """The live job rebuilds the page on race weekends, when the newest race has no score or no fitted wear yet."""
    from tyres import website
    f = website.latest_forecast()
    if f is None or "after the race" not in f:
        return
    unscored = {k: v for k, v in f.items() if k != "after the race"}
    monkeypatch.setattr(website, "latest_forecast", lambda: unscored)
    page = website.latest_section()
    assert "What the winner did" not in page and "hasn't been scored yet" in page
    monkeypatch.setattr(website, "latest_forecast", lambda: {**f, "year": 2099})      # scored, but not in wear_by_race.csv
    assert "Both lanes use the forecast's wear" in website.latest_section()


def test_page_builds_when_a_race_turns_wet(tmp_path, monkeypatch):
    """Intermediates in the winner's or anyone's plan must not stop the live job from saving its scores."""
    import copy
    from tyres import website
    f = copy.deepcopy(website.latest_forecast())
    if f is None or "after the race" not in f:
        return
    top = f["after the race"]["top 10 plans"]
    top[0]["plan"], top[6]["plan"], top[7]["plan"] = "I14 > M20 > S24", "S14 > I44", "W10 > N48"
    monkeypatch.setattr(website, "latest_forecast", lambda: f)
    monkeypatch.setattr(website, "DOCS", tmp_path)
    page = Path(website.build()).read_text()
    assert "intermediate for 14 laps" in page and "I44" in page
