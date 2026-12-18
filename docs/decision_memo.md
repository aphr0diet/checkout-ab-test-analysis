# Decision memo — One-page checkout experiment

**Recommendation: ship to Android and iOS; hold web for a follow-up test.**

## Context
Checkout→payment was the leakiest late-funnel step: 26% of sessions that started checkout never submitted payment. We tested a one-page checkout (treatment) against the 3-step flow (control) on 120,000 users for 14 days, randomised 50/50 at user level.

## Validity
* **SRM:** 59,815 vs 60,185, χ² p = 0.29. The split is fine.
* **Pre-period balance:** 28-day orders, spend and the share of new users are equal across arms.
* **Power:** the design needed 41,262 users per arm for a 3% relative MDE. We had about 60,000 per arm, for an achieved MDE of 2.5%.

## Results
| Metric | Control | Treatment | Effect (95% CI) | p |
|---|---|---|---|---|
| **User conversion (primary)** | 29.89% | 31.01% | **+3.75% rel.** (+2.0% to +5.5%) | 2 × 10⁻⁵ |
| Checkout → payment (session) | 74.1% | 78.2% | +4.0 pp (+3.4 to +4.7) | < 10⁻⁶ |
| Revenue / user (CUPED) | Rs 169.9 | Rs 178.6 | +Rs 9.2 (+5.6 to +12.9) | 7 × 10⁻⁷ |
| AOV (delta method) | Rs 421.0 | Rs 423.1 | +Rs 2.1 (−2.2 to +6.4) | 0.34 |
| Bayesian P(treatment > control) | | | 99.999% | |

CUPED on pre-period spend cut the variance of revenue per user by 13%, which tightened the confidence interval without changing the conclusion.

## Where the lift comes from
* The funnel moves **only** at checkout→payment, with every earlier step flat. This rules out a novelty effect showing up elsewhere in the funnel and matches the mechanism we hypothesised.
* Segments, Holm-adjusted across 6 cells: Android returning users +4.5% (p_holm = 0.003); Android new +7.1% and iOS new +8.8% (p_holm = 0.07 each); iOS returning +1.9% (n.s.); **web shows no effect** (+0.4% returning, −6.7% new, both n.s. and underpowered at about 12k users).

## Guardrails
| | Control | Treatment |
|---|---|---|
| Checkout latency | 902 ms | 927 ms (+2.8%) |
| Payment failure rate | 6.46% | 6.56% |
| Cancellation rate | 3.72% | 3.65% |

All are within tolerance. The latency increase comes from loading the full page up front, and it should be watched after launch.

## Monitoring note
A daily-peek rule (stop at the first p < 0.05) has a 22% false-positive rate over 14 looks, which is why the test ran to its planned horizon. Under an O'Brien–Fleming boundary the observed z-path would have allowed stopping on day 6.

## Next steps
1. Roll out to Android and iOS at 100%, with a 5% hold-out for 4 weeks to measure long-run impact.
2. Run a web-specific redesign test, powered for web traffic (about 4 weeks).
3. Investigate latency: lazy-load the address and offer modules.
