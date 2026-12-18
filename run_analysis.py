"""Full experiment readout: data -> SQL funnels -> inference -> figures -> results.json

    python run_analysis.py
"""
import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT / "src"))

from abtest import sequential, stats as st  # noqa: E402
from abtest.db import run_sql, to_sqlite  # noqa: E402
from abtest.generate import generate, user_metrics  # noqa: E402

plt.rcParams.update({"figure.dpi": 130, "axes.grid": True, "grid.alpha": 0.3,
                     "axes.spines.top": False, "axes.spines.right": False})
OUT = ROOT / "reports"
(OUT / "figures").mkdir(parents=True, exist_ok=True)
(OUT / "tables").mkdir(parents=True, exist_ok=True)


def main():
    t = generate()
    con = to_sqlite(t, ROOT / "data/experiment.db")
    funnel = run_sql(con, "01_funnel_by_variant")
    daily = run_sql(con, "02_user_conversion_daily")
    seg = run_sql(con, "03_segment_conversion")
    guard = run_sql(con, "04_guardrails")
    for n, d in [("funnel", funnel), ("daily", daily), ("segments", seg), ("guardrails", guard)]:
        d.to_csv(OUT / f"tables/{n}.csv", index=False)

    u = user_metrics(t)
    c, tr = u[u.variant == "control"], u[u.variant == "treatment"]
    srm = st.srm_check(len(c), len(tr))
    conv = st.two_proportion(c.converted.sum(), len(c), tr.converted.sum(), len(tr))
    bayes = st.bayesian_beta_binomial(c.converted.sum(), len(c), tr.converted.sum(), len(tr))
    rev = st.welch(c.revenue, tr.revenue)
    rev_boot = st.bootstrap_diff(c.revenue.to_numpy(), tr.revenue.to_numpy(), n_boot=3000)
    cup = st.cuped(u.revenue, u.pre_spend_28d, u.variant == "treatment")
    aov = st.ratio_delta_method(c.revenue, c.orders, tr.revenue, tr.orders)
    chk = st.ratio_delta_method(c.payments, c.checkouts, tr.payments, tr.checkouts)

    # heterogeneous effects with Holm correction
    rows = []
    for (pf, new), g in u.groupby(["platform", "is_new"]):
        gc, gt = g[g.variant == "control"], g[g.variant == "treatment"]
        r = st.two_proportion(gc.converted.sum(), len(gc), gt.converted.sum(), len(gt))
        rows.append({"platform": pf, "user_type": "new" if new else "returning", "users": len(g),
                     "conv_control": r["p_control"], "conv_treatment": r["p_treatment"],
                     "rel_lift": r["rel_lift"], "p_value": r["p_value"]})
    hte = pd.DataFrame(rows)
    hte["p_holm"] = st.holm(hte.p_value)
    hte.round(5).to_csv(OUT / "tables/heterogeneous_effects.csv", index=False)

    # power / design
    p0 = c.converted.mean()
    n_req = st.sample_size_proportion(p0, 0.03)
    mde = st.mde_proportion(p0, len(c))

    # sequential: peeking FPR and OBF boundaries over 14 daily looks, applied to the observed path
    fpr = sequential.peeking_fpr(14)
    obf = sequential.boundaries(14, shape="obf")
    poc = sequential.boundaries(14, shape="pocock")
    z_path = []
    for day, g in daily.groupby("day"):
        g = g.set_index("variant")
        r = st.two_proportion(g.loc["control", "converted_users"], g.loc["control", "exposed_users"],
                              g.loc["treatment", "converted_users"], g.loc["treatment", "exposed_users"])
        z_path.append(r["z"])
    z_path = np.array(z_path)
    stop_obf = sequential.first_crossing(z_path, obf)
    stop_naive = sequential.first_crossing(z_path, np.full(14, 1.96))

    figs(funnel, z_path, obf, poc, hte, cup, u)

    res = {
        "users": int(len(u)), "srm": srm, "conversion": conv, "bayesian": bayes,
        "revenue_per_user": rev, "revenue_bootstrap_ci": rev_boot["ci"],
        "cuped": {"theta": cup["theta"], "corr": cup["corr"], "variance_reduction": cup["variance_reduction"],
                  "raw_ci": cup["raw"]["ci"], "adjusted_ci": cup["adjusted"]["ci"], "adjusted_p": cup["adjusted"]["p_value"],
                  "raw_p": cup["raw"]["p_value"]},
        "aov": aov, "checkout_to_payment": chk,
        "design": {"baseline_conversion": p0, "n_per_arm_for_3pct_rel_mde": n_req, "achieved_mde_rel": mde},
        "sequential": {"fpr_fixed": fpr["fixed_horizon"], "fpr_peeking_14": fpr["peek_every_look"],
                       "obf_bounds": obf.tolist(), "pocock_bound": float(poc[0]), "z_path": z_path.tolist(),
                       "first_crossing_obf_day": stop_obf, "first_crossing_naive_day": stop_naive},
        "guardrails": guard.to_dict(orient="records"),
    }
    json.dump(res, open(OUT / "results.json", "w"), indent=2, default=lambda o: float(o) if np.isscalar(o) else list(o))
    return res, funnel, hte, guard


def figs(funnel, z_path, obf, poc, hte, cup, u):
    steps = ["app_open", "menu_view", "add_to_cart", "checkout_start", "payment_submit", "order_placed"]
    f = funnel.set_index("variant")[steps]
    f = f.div(f["app_open"], axis=0) * 100
    fig, ax = plt.subplots(figsize=(8, 4))
    x = np.arange(len(steps))
    for i, v in enumerate(f.index):
        ax.bar(x + (i - 0.5) * 0.38, f.loc[v], 0.38, label=v)
    ax.set_xticks(x, [s.replace("_", "\n") for s in steps], fontsize=8)
    ax.set_ylabel("% of sessions")
    ax.set_title("Session funnel by variant")
    ax.legend()
    fig.tight_layout()
    fig.savefig(OUT / "figures/funnel.png")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4))
    d = np.arange(1, 15)
    ax.plot(d, z_path, "ko-", ms=4, label="observed z (cumulative)")
    ax.plot(d, obf, "r--", label="O'Brien-Fleming")
    ax.plot(d, poc, "b:", label="Pocock")
    ax.axhline(1.96, c="grey", lw=0.8, label="naive 1.96")
    ax.set_xlabel("experiment day")
    ax.set_ylabel("z")
    ax.set_title("Sequential monitoring of user conversion")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT / "figures/sequential.png")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(7, 3.8))
    lab = hte.platform + " · " + hte.user_type
    ax.barh(lab, hte.rel_lift * 100, color=np.where(hte.p_holm < 0.05, "#55A868", "#bbbbbb"))
    ax.axvline(0, c="k", lw=0.8)
    ax.set_xlabel("relative lift in conversion (%)")
    ax.set_title("Lift by segment (green = significant after Holm)")
    fig.tight_layout()
    fig.savefig(OUT / "figures/segments.png")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(6.5, 3.5))
    for name, r in [("raw", cup["raw"]), ("CUPED", cup["adjusted"])]:
        lo, hi = r["ci"]
        ax.errorbar(r["diff"], name, xerr=[[r["diff"] - lo], [hi - r["diff"]]], fmt="o", capsize=5)
    ax.axvline(0, c="k", lw=0.8)
    ax.set_xlabel("Δ revenue per user (Rs), 95% CI")
    ax.set_title(f"CUPED variance reduction: {cup['variance_reduction']:.0%}")
    fig.tight_layout()
    fig.savefig(OUT / "figures/cuped.png")
    plt.close(fig)


if __name__ == "__main__":
    res, funnel, hte, guard = main()
    print(funnel.to_string(index=False))
    print(hte.round(4).to_string(index=False))
    print(guard.to_string(index=False))
    print(json.dumps({k: v for k, v in res.items() if k not in ("guardrails",)}, indent=1, default=lambda o: float(o) if np.isscalar(o) else list(o))[:4000])
