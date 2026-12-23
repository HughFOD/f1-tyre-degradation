"""Confidence intervals that respect races: stints and drivers in one race share its conditions
(track, weather, safety cars), so they are resampled together, whole races at a time."""
import numpy as np
import pandas as pd


def race_bootstrap(df: pd.DataFrame, stat, cluster: str = "race_id", B: int = 4000, seed: int = 0) -> dict:
    """stat(frame) -> float. Returns the estimate and a 95% interval from resampling whole races."""
    rng = np.random.default_rng(seed)
    groups = [g for _, g in df.groupby(cluster, sort=False)]
    est = float(stat(df))
    draws = []
    for _ in range(B):
        pick = rng.integers(0, len(groups), len(groups))
        draws.append(stat(pd.concat([groups[i] for i in pick], ignore_index=True)))
    lo, hi = np.quantile(draws, [0.025, 0.975])
    return {"estimate": round(est, 3), "95% interval": [round(float(lo), 3), round(float(hi), 3)], "races": len(groups)}


def paired_gap(a: str, b: str):
    """Mean of a - b (e.g. positions: positive means b finished ahead)."""
    return lambda f: float((f[a] - f[b]).mean())
