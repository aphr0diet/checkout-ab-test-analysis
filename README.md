# One-Page Checkout A/B Test — Experiment Analysis

[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/YOUR_USERNAME/checkout-ab-test-analysis/blob/main/notebooks/checkout_experiment_readout.ipynb)
[![tests](https://github.com/YOUR_USERNAME/checkout-ab-test-analysis/actions/workflows/tests.yml/badge.svg)](https://github.com/YOUR_USERNAME/checkout-ab-test-analysis/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![SQL](https://img.shields.io/badge/SQL-SQLite-lightgrey)

An end-to-end experiment readout for a product decision: **should a food-delivery app replace its 3-step checkout with a one-page checkout?** It follows the workflow a PM or analyst would use: experiment design and power analysis, trust checks, SQL funnels, frequentist and Bayesian inference, variance reduction with CUPED, ratio metrics by the delta method, segment analysis with multiple-testing correction, guardrails, the peeking problem with group-sequential boundaries, and a written decision memo.

The data is synthetic (120k users, 287k sessions, 822k events, 51k orders) and has a known ground truth, so every method can be checked against the effect that was built in. An A/A version of the generator is used in the tests to confirm the methods don't find effects that aren't there.

## Headline

| Metric | Control | Treatment | Effect (95% CI) |
|---|---|---|---|
| **User conversion (primary)** | 29.89% | 31.01% | **+3.75% relative** (+2.0%, +5.5%), p = 2 × 10⁻⁵ |
| Checkout → payment | 74.1% | 78.2% | +4.0 pp |
| Revenue per user (CUPED) | Rs 169.9 | Rs 178.6 | +Rs 9.2 (+5.6, +12.9) |
| AOV | Rs 421 | Rs 423 | n.s. (p = 0.34) |

**Decision: ship to Android and iOS, and hold web**, which showed no lift. The full reasoning is in [`docs/decision_memo.md`](docs/decision_memo.md).

<p align="center">
  <img src="reports/figures/funnel.png" width="49%"/>
  <img src="reports/figures/segments.png" width="45%"/>
</p>
<p align="center">
  <img src="reports/figures/sequential.png" width="49%"/>
  <img src="reports/figures/cuped.png" width="42%"/>
</p>

## Methods

| Question | Method | Where |
|---|---|---|
| Is the randomisation healthy? | Sample-ratio-mismatch χ² test; pre-period balance | `stats.srm_check` |
| How many users do we need? | Two-proportion sample size and achieved MDE | `stats.sample_size_proportion`, `mde_proportion` |
| Where in the funnel does the change act? | Step-to-step conversion in SQL (conditional aggregation) | `sql/01_funnel_by_variant.sql` |
| Did conversion go up? | Two-proportion z-test, delta-method CI on the relative lift | `stats.two_proportion` |
| How sure are we? | Beta–binomial posterior, P(B > A), expected loss | `stats.bayesian_beta_binomial` |
| Revenue per user with less noise | Welch t-test, bootstrap CI, **CUPED** on 28-day pre-period spend | `stats.welch`, `bootstrap_diff`, `cuped` |
| AOV and other ratio metrics | **Delta method** for ratios randomised at user level | `stats.ratio_delta_method` |
| Who benefits? | Segment lifts with the **Holm** correction | `run_analysis.py` |
| Did anything break? | Latency, payment failures, cancellations | `sql/04_guardrails.sql` |
| Can we stop early? | Peeking simulation (14 looks → 22% FPR); **O'Brien–Fleming** and **Pocock** boundaries by simulation | `sequential.py` |

## Reproduce

```bash
pip install -r requirements.txt
python run_analysis.py      # ~15 s; builds data/experiment.db, writes reports/
pytest -q                   # 8 tests incl. an A/A check, CUPED unbiasedness, OBF size control
```

## Layout

```
├── src/abtest/
│   ├── generate.py     # synthetic users/sessions/events/orders with segment-level true lifts
│   ├── db.py           # SQLite load + SQL runner
│   ├── stats.py        # SRM, z-test, Welch, bootstrap, CUPED, delta method, Bayesian, power, Holm
│   └── sequential.py   # peeking FPR; Pocock / O'Brien-Fleming boundaries
├── sql/                # funnel, daily cumulative conversion, segments, guardrails
├── run_analysis.py
├── notebooks/checkout_experiment_readout.ipynb
├── reports/            # results.json, tables/, figures/
└── docs/decision_memo.md
```

## References
* Kohavi, R., Tang, D. & Xu, Y. (2020). *Trustworthy Online Controlled Experiments*. Cambridge University Press.
* Deng, A., Xu, Y., Kohavi, R. & Walker, T. (2013). Improving the sensitivity of online controlled experiments by utilizing pre-experiment data (CUPED). *WSDM*.
* Deng, A., Knoblich, U. & Lu, J. (2018). Applying the delta method in metric analytics. *KDD*.
* O'Brien, P. & Fleming, T. (1979). A multiple testing procedure for clinical trials. *Biometrics*, 35(3).
* Holm, S. (1979). A simple sequentially rejective multiple test procedure. *Scandinavian Journal of Statistics*, 6(2).
* Fabijan, A. et al. (2019). Diagnosing sample ratio mismatch in online controlled experiments. *KDD*.
