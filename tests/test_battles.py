"""Checks for the pit-stop battles: a made-up race with a known answer, and what must be left out."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from tyres import battles  # noqa: E402


def race(gap=1.0, stop_b=10, stop_a=12, fresh=1.0, slow_stop_a=0.0, status=None, teams=("X", "Y"), drive_through=False):
    """Leader A, chaser B `gap` s behind. Laps take 90 s, `fresh` s less on new tyres; a stop costs 20 s."""
    rows = []
    for drv, team, t, stop, extra in (("A", teams[0], 0.0, stop_a, slow_stop_a), ("B", teams[1], gap, stop_b, 0.0)):
        age = 0
        for lap in range(1, 31):
            age += 1
            if lap == stop + 1 and not drive_through:
                age = 1
            t += 90 - (fresh if lap > stop + 1 else 0) + (20 + extra if lap == stop + 1 else 0)
            rows.append(dict(race_id="2023-01", year=2023, race="Test Grand Prix", driver=drv, team=team, lap=lap,
                             session_time=t, compound="MEDIUM" if lap <= stop else "HARD", tyre_age=age, pit_in=lap == stop,
                             status=(status or {}).get(lap, "1")))
    return pd.DataFrame(rows)


def only(d):
    m = battles.usable(battles.find(d))
    assert len(m) == 1
    return m.iloc[0]


def test_undercut_gain_adds_up():
    r = only(race(gap=1.0, stop_b=10, stop_a=12, fresh=1.0))      # 2 laps on new tyres at 1 s a lap, 1 s to make up
    assert (r.kind, r.chaser, r.leader, r.wait) == ("chaser first", "B", "A", 2)
    assert np.isclose(r.tyre_gain, 2) and np.isclose(r.stop_gain, 0) and np.isclose(r.margin, 1) and r.worked == 1
    assert only(race(gap=2.5)).worked == 0


def test_a_slow_stop_is_not_credited_to_the_tyres():
    r = only(race(gap=2.5, slow_stop_a=1.5))
    assert np.isclose(r.tyre_gain, 2) and np.isclose(r.stop_gain, 1.5) and r.worked == 1


def test_leader_first_and_same_lap():
    r = only(race(stop_b=12, stop_a=10))
    assert r.kind == "leader first" and r.worked == 0 and np.isclose(r.margin, -3)
    assert only(race(stop_b=10, stop_a=10)).kind == "same lap"


def test_unfair_fights_are_left_out():
    for d in (race(status={11: "4"}), race(teams=("X", "X")), race(gap=3.5), race(stop_a=17), race(drive_through=True)):
        b = battles.find(d)
        assert b.empty or battles.usable(b).empty
