"""Why peeking inflates false positives, and group-sequential boundaries that fix it."""
from __future__ import annotations

import numpy as np


def _brownian_z(n_sims, looks, rng):
    """Z statistics at K equally spaced looks under H0 (standardised partial sums)."""
    inc = rng.standard_normal((n_sims, looks))
    return np.cumsum(inc, axis=1) / np.sqrt(np.arange(1, looks + 1))


def peeking_fpr(looks=14, alpha=0.05, n_sims=200_000, seed=0):
    """False-positive rate if you stop at the first look with |Z| > z_{alpha/2}."""
    from scipy.stats import norm
    z = _brownian_z(n_sims, looks, np.random.default_rng(seed))
    crit = norm.ppf(1 - alpha / 2)
    return {"fixed_horizon": float((np.abs(z[:, -1]) > crit).mean()),
            "peek_every_look": float((np.abs(z) > crit).any(axis=1).mean())}


def boundaries(looks=14, alpha=0.05, shape="obf", n_sims=400_000, seed=1):
    """Calibrate c so that P(any |Z_k| > b_k) = alpha, with b_k = c (Pocock) or c*sqrt(K/k) (O'Brien-Fleming)."""
    rng = np.random.default_rng(seed)
    z = np.abs(_brownian_z(n_sims, looks, rng))
    k = np.arange(1, looks + 1)
    w = np.sqrt(looks / k) if shape == "obf" else np.ones(looks)
    stat = (z / w).max(axis=1)              # crossing iff max_k |Z_k|/w_k > c
    c = np.quantile(stat, 1 - alpha)
    return c * w


def first_crossing(z_path, bounds):
    hit = np.flatnonzero(np.abs(z_path) > bounds)
    return int(hit[0]) + 1 if len(hit) else None
