"""Inference for A/B tests."""
from __future__ import annotations

import numpy as np
from scipy import stats


def srm_check(n_control, n_treatment, expected_split=0.5):
    """Sample-ratio mismatch: chi-square goodness of fit against the design split."""
    n = n_control + n_treatment
    exp = np.array([n * (1 - expected_split), n * expected_split])
    chi2, p = stats.chisquare([n_control, n_treatment], exp)
    return {"n_control": n_control, "n_treatment": n_treatment, "chi2": chi2, "p_value": p, "srm": p < 0.001}


def two_proportion(x_c, n_c, x_t, n_t, alpha=0.05):
    pc, pt = x_c / n_c, x_t / n_t
    pooled = (x_c + x_t) / (n_c + n_t)
    se0 = np.sqrt(pooled * (1 - pooled) * (1 / n_c + 1 / n_t))
    z = (pt - pc) / se0
    se = np.sqrt(pc * (1 - pc) / n_c + pt * (1 - pt) / n_t)
    zc = stats.norm.ppf(1 - alpha / 2)
    # relative lift CI by the delta method on log(pt/pc)
    se_log = np.sqrt((1 - pc) / (n_c * pc) + (1 - pt) / (n_t * pt))
    rel = pt / pc - 1
    return {"p_control": pc, "p_treatment": pt, "abs_diff": pt - pc,
            "ci_abs": (pt - pc - zc * se, pt - pc + zc * se), "rel_lift": rel,
            "ci_rel": (np.exp(np.log(pt / pc) - zc * se_log) - 1, np.exp(np.log(pt / pc) + zc * se_log) - 1),
            "z": z, "p_value": 2 * (1 - stats.norm.cdf(abs(z)))}


def welch(y_c, y_t, alpha=0.05):
    y_c, y_t = np.asarray(y_c, float), np.asarray(y_t, float)
    d = y_t.mean() - y_c.mean()
    se = np.sqrt(y_c.var(ddof=1) / len(y_c) + y_t.var(ddof=1) / len(y_t))
    t, p = stats.ttest_ind(y_t, y_c, equal_var=False)
    z = stats.norm.ppf(1 - alpha / 2)
    return {"mean_control": y_c.mean(), "mean_treatment": y_t.mean(), "diff": d, "se": se,
            "ci": (d - z * se, d + z * se), "rel_lift": d / y_c.mean(), "t": t, "p_value": p}


def bootstrap_diff(y_c, y_t, n_boot=5000, seed=0, stat=np.mean, alpha=0.05):
    rng = np.random.default_rng(seed)
    y_c, y_t = np.asarray(y_c), np.asarray(y_t)
    bc = rng.choice(y_c, (n_boot, len(y_c))).mean(axis=1) if stat is np.mean else \
        np.array([stat(rng.choice(y_c, len(y_c))) for _ in range(n_boot)])
    bt = rng.choice(y_t, (n_boot, len(y_t))).mean(axis=1) if stat is np.mean else \
        np.array([stat(rng.choice(y_t, len(y_t))) for _ in range(n_boot)])
    diff = bt - bc
    return {"diff": stat(y_t) - stat(y_c), "ci": tuple(np.quantile(diff, [alpha / 2, 1 - alpha / 2]))}


def cuped(y, x, treat):
    """CUPED (Deng et al., 2013): y_adj = y - theta (x - mean x), theta pooled across arms."""
    y, x, treat = np.asarray(y, float), np.asarray(x, float), np.asarray(treat, bool)
    theta = np.cov(y, x)[0, 1] / np.var(x, ddof=1)
    y_adj = y - theta * (x - x.mean())
    raw = welch(y[~treat], y[treat])
    adj = welch(y_adj[~treat], y_adj[treat])
    return {"theta": theta, "raw": raw, "adjusted": adj,
            "variance_reduction": 1 - (adj["se"] / raw["se"]) ** 2, "corr": np.corrcoef(y, x)[0, 1]}


def ratio_delta_method(num_c, den_c, num_t, den_t, alpha=0.05):
    """Ratio metric (e.g. AOV = revenue/orders) with user-level randomisation: delta-method variance."""
    def est(num, den):
        num, den = np.asarray(num, float), np.asarray(den, float)
        n = len(num)
        mx, my = den.mean(), num.mean()
        r = my / mx
        var = (num.var(ddof=1) - 2 * r * np.cov(num, den)[0, 1] + r ** 2 * den.var(ddof=1)) / (n * mx ** 2)
        return r, var
    rc, vc = est(num_c, den_c)
    rt, vt = est(num_t, den_t)
    se = np.sqrt(vc + vt)
    z = (rt - rc) / se
    zc = stats.norm.ppf(1 - alpha / 2)
    return {"ratio_control": rc, "ratio_treatment": rt, "diff": rt - rc, "ci": (rt - rc - zc * se, rt - rc + zc * se),
            "p_value": 2 * (1 - stats.norm.cdf(abs(z)))}


def bayesian_beta_binomial(x_c, n_c, x_t, n_t, prior=(1, 1), draws=200_000, seed=0):
    rng = np.random.default_rng(seed)
    pc = rng.beta(prior[0] + x_c, prior[1] + n_c - x_c, draws)
    pt = rng.beta(prior[0] + x_t, prior[1] + n_t - x_t, draws)
    lift = pt / pc - 1
    return {"prob_treatment_better": (pt > pc).mean(),
            "expected_loss_choose_treatment": np.maximum(pc - pt, 0).mean(),
            "expected_loss_choose_control": np.maximum(pt - pc, 0).mean(),
            "lift_ci95": tuple(np.quantile(lift, [0.025, 0.975])), "lift_median": float(np.median(lift))}


def sample_size_proportion(p0, mde_rel, alpha=0.05, power=0.8):
    """Users per arm for a two-sided two-proportion z-test."""
    p1 = p0 * (1 + mde_rel)
    za, zb = stats.norm.ppf(1 - alpha / 2), stats.norm.ppf(power)
    pbar = (p0 + p1) / 2
    n = (za * np.sqrt(2 * pbar * (1 - pbar)) + zb * np.sqrt(p0 * (1 - p0) + p1 * (1 - p1))) ** 2 / (p1 - p0) ** 2
    return int(np.ceil(n))


def mde_proportion(p0, n_per_arm, alpha=0.05, power=0.8):
    za, zb = stats.norm.ppf(1 - alpha / 2), stats.norm.ppf(power)
    return (za + zb) * np.sqrt(2 * p0 * (1 - p0) / n_per_arm) / p0


def holm(pvals):
    p = np.asarray(pvals)
    order = np.argsort(p)
    m = len(p)
    adj = np.empty(m)
    running = 0
    for rank, i in enumerate(order):
        running = max(running, (m - rank) * p[i])
        adj[i] = min(running, 1.0)
    return adj
