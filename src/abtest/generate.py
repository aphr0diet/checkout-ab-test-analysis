"""Synthetic experiment: one-page checkout (treatment) vs three-step checkout (control)
in a food-delivery app, 14 days, randomised at user level."""
from __future__ import annotations

import numpy as np
import pandas as pd

STEPS = ["app_open", "menu_view", "add_to_cart", "checkout_start", "payment_submit", "order_placed"]

BASE = {"menu": 0.86, "cart": 0.42, "checkout": 0.66, "payment": 0.74, "success": 0.935}
# relative lift on checkout_start -> payment_submit, by segment (the design change acts here)
LIFT = {("android", 1): 0.10, ("android", 0): 0.06, ("ios", 1): 0.07, ("ios", 0): 0.035,
        ("web", 1): 0.03, ("web", 0): 0.0}


def generate(n_users=120_000, days=14, start="2025-03-03", seed=7, lift_scale=1.0, aa=False):
    rng = np.random.default_rng(seed)
    users = pd.DataFrame({
        "user_id": np.arange(1, n_users + 1),
        "variant": np.where(rng.random(n_users) < 0.5, "control", "treatment"),
        "platform": rng.choice(["android", "ios", "web"], n_users, p=[0.56, 0.34, 0.10]),
        "is_new": (rng.random(n_users) < 0.28).astype(int),
        "city": rng.choice(["Bengaluru", "Hyderabad", "Mumbai", "Delhi", "Pune"], n_users,
                           p=[0.27, 0.2, 0.22, 0.21, 0.10]),
    })
    # latent engagement drives both pre-period and in-experiment behaviour (makes CUPED useful)
    eng = rng.gamma(2.0, 0.5, n_users) * np.where(users.is_new == 1, 0.55, 1.0)
    users["pre_orders_28d"] = rng.poisson(eng * 2.2)
    basket = rng.lognormal(np.log(380), 0.35, n_users)
    users["pre_spend_28d"] = np.round(
        [rng.lognormal(np.log(b), 0.25, k).sum() if k else 0.0 for b, k in zip(basket, users.pre_orders_28d)], 2)

    n_sess = rng.poisson(eng * 2.4 + 0.3)
    sess_user = np.repeat(np.arange(n_users), n_sess)
    ns = len(sess_user)
    treat = (users.variant.to_numpy()[sess_user] == "treatment") & (not aa)
    key = list(zip(users.platform.to_numpy()[sess_user], users.is_new.to_numpy()[sess_user]))
    lift = np.array([LIFT[k] for k in key]) * lift_scale * treat

    p = {
        "menu_view": np.full(ns, BASE["menu"]),
        "add_to_cart": np.clip(BASE["cart"] * (0.8 + 0.2 * eng[sess_user]), 0, 0.9),
        "checkout_start": np.full(ns, BASE["checkout"]),
        "payment_submit": np.clip(BASE["payment"] * (1 + lift), 0, 0.99),
        "order_placed": np.full(ns, BASE["success"]),
    }
    reached = np.ones(ns, dtype=bool)
    depth = np.zeros(ns, dtype=int)
    for k, step in enumerate(STEPS[1:], start=1):
        reached &= rng.random(ns) < p[step]
        depth[reached] = k

    day = rng.integers(0, days, ns)
    sec = rng.integers(8 * 3600, 23 * 3600, ns)
    ts0 = pd.Timestamp(start) + pd.to_timedelta(day, "D") + pd.to_timedelta(sec, "s")
    sessions = pd.DataFrame({"session_id": np.arange(1, ns + 1), "user_id": sess_user + 1, "session_start": ts0,
                             "max_step": depth})
    # checkout latency (ms) - guardrail; one-page checkout loads slightly more content
    lat = rng.lognormal(np.log(850), 0.35, ns) * np.where(treat, 1.03, 1.0)
    sessions["checkout_latency_ms"] = np.where(depth >= 3, np.round(lat), np.nan)

    ev_sess = np.repeat(np.arange(ns), depth + 1)
    ev_step = np.concatenate([np.arange(d + 1) for d in depth])
    offs = np.cumsum(rng.integers(5, 90, len(ev_sess)))
    first = np.r_[0, np.cumsum(depth + 1)[:-1]]
    offs = offs - np.repeat(offs[first], depth + 1)
    events = pd.DataFrame({
        "session_id": ev_sess + 1,
        "user_id": sess_user[ev_sess] + 1,
        "event_name": np.array(STEPS)[ev_step],
        "event_ts": ts0.to_numpy()[ev_sess] + pd.to_timedelta(offs, "s").to_numpy(),
    })

    orders_sess = np.flatnonzero(depth == 5)
    value = np.round(basket[sess_user[orders_sess]] * rng.lognormal(0, 0.3, len(orders_sess)), 2)
    cancelled = rng.random(len(orders_sess)) < 0.035
    orders = pd.DataFrame({"order_id": np.arange(1, len(orders_sess) + 1), "session_id": orders_sess + 1,
                           "user_id": sess_user[orders_sess] + 1, "order_value": value,
                           "status": np.where(cancelled, "cancelled", "completed")})
    return {"users": users, "sessions": sessions, "events": events, "orders": orders}


def user_metrics(t):
    """One row per user with experiment metrics (used by the Python inference layer)."""
    u = t["users"].copy()
    o = t["orders"][t["orders"].status == "completed"].groupby("user_id").agg(
        orders=("order_id", "size"), revenue=("order_value", "sum"))
    s = (t["sessions"].assign(checkouts=lambda d: d.max_step >= 3, payments=lambda d: d.max_step >= 4)
         .groupby("user_id").agg(sessions=("session_id", "size"), checkouts=("checkouts", "sum"),
                                 payments=("payments", "sum")))
    u = u.merge(o, on="user_id", how="left").merge(s, on="user_id", how="left").fillna(
        {"orders": 0, "revenue": 0.0, "sessions": 0, "checkouts": 0, "payments": 0})
    u["converted"] = (u.orders > 0).astype(int)
    return u
