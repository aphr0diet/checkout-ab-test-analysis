-- Guardrails: checkout latency, payment failure (submitted but no order), cancellation rate.
WITH s AS (
    SELECT u.variant, s.session_id, s.max_step, s.checkout_latency_ms
    FROM sessions AS s JOIN users AS u USING (user_id)
),
o AS (
    SELECT u.variant, o.status
    FROM orders AS o JOIN users AS u USING (user_id)
)
SELECT
    s.variant,
    ROUND(AVG(s.checkout_latency_ms), 1)                                         AS avg_checkout_latency_ms,
    ROUND(1.0 * SUM(s.max_step = 4) / NULLIF(SUM(s.max_step >= 4), 0), 4)          AS payment_failure_rate,
    (SELECT ROUND(AVG(o.status = 'cancelled'), 4) FROM o WHERE o.variant = s.variant) AS cancellation_rate
FROM s
GROUP BY s.variant;
