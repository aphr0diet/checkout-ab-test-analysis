import numpy as np
import pytest
from scipy import stats as sps

from abtest import sequential, stats as st
from abtest.generate import generate, user_metrics


def test_two_proportion_matches_statsmodels_style_z():
    r = st.two_proportion(300, 1000, 345, 1000)
    pooled = 645 / 2000
    z = (0.345 - 0.3) / np.sqrt(pooled * (1 - pooled) * 2 / 1000)
    assert r["z"] == pytest.approx(z)
    assert r["p_value"] == pytest.approx(2 * (1 - sps.norm.cdf(z)))


def test_srm_flags_bad_split():
    assert not st.srm_check(50_100, 49_900)["srm"]
    assert st.srm_check(51_000, 49_000)["srm"]


def test_sample_size_textbook():
    # 10% -> 12% at alpha=5%, power=80% needs ~3,841 per arm
    assert st.sample_size_proportion(0.10, 0.20) == pytest.approx(3841, abs=5)


def test_cuped_unbiased_and_reduces_variance():
    rng = np.random.default_rng(1)
    n = 20_000
    x = rng.normal(100, 20, n)
    treat = rng.random(n) < 0.5
    y = 0.8 * x + rng.normal(0, 10, n) + 2.0 * treat
    r = st.cuped(y, x, treat)
    assert abs(r["adjusted"]["diff"] - 2.0) < 3 * r["adjusted"]["se"]
    assert r["variance_reduction"] > 0.6


def test_holm_monotone_and_bounded():
    adj = st.holm([0.01, 0.04, 0.03, 0.5])
    assert adj[0] == pytest.approx(0.04) and (adj <= 1).all()


def test_peeking_inflates_fpr_and_obf_controls_it():
    fpr = sequential.peeking_fpr(10, n_sims=100_000)
    assert fpr["fixed_horizon"] == pytest.approx(0.05, abs=0.005)
    assert fpr["peek_every_look"] > 0.15
    b = sequential.boundaries(10, n_sims=200_000)
    rng = np.random.default_rng(9)
    z = np.cumsum(rng.standard_normal((100_000, 10)), axis=1) / np.sqrt(np.arange(1, 11))
    assert (np.abs(z) > b).any(axis=1).mean() == pytest.approx(0.05, abs=0.005)


def test_aa_experiment_has_no_effect():
    u = user_metrics(generate(n_users=40_000, aa=True, seed=11))
    c, t = u[u.variant == "control"], u[u.variant == "treatment"]
    r = st.two_proportion(c.converted.sum(), len(c), t.converted.sum(), len(t))
    assert r["p_value"] > 0.01


def test_ratio_delta_method_matches_bootstrap():
    rng = np.random.default_rng(1)
    den = rng.poisson(2, 5000) + 1
    num = den * rng.lognormal(6, 0.3, 5000)
    r = st.ratio_delta_method(num[:2500], den[:2500], num[2500:], den[2500:])
    boots = []
    for _ in range(400):
        i, j = rng.integers(0, 2500, 2500), rng.integers(2500, 5000, 2500)
        boots.append(num[j].sum() / den[j].sum() - num[i].sum() / den[i].sum())
    se_delta = (r["ci"][1] - r["ci"][0]) / (2 * 1.96)
    assert se_delta == pytest.approx(np.std(boots), rel=0.15)
