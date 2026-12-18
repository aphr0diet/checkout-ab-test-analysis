-- Cumulative user conversion by experiment day (what a dashboard would show if you peeked daily).
WITH first_order AS (
    SELECT o.user_id, MIN(date(s.session_start)) AS first_order_day
    FROM orders AS o
    JOIN sessions AS s USING (session_id)
    WHERE o.status = 'completed'
    GROUP BY o.user_id
),
first_seen AS (
    SELECT user_id, MIN(date(session_start)) AS first_day
    FROM sessions
    GROUP BY user_id
),
days AS (SELECT DISTINCT date(session_start) AS day FROM sessions)
SELECT
    d.day,
    u.variant,
    SUM(fs.first_day <= d.day)                                      AS exposed_users,
    SUM(fo.first_order_day IS NOT NULL AND fo.first_order_day <= d.day) AS converted_users
FROM days AS d
CROSS JOIN users AS u
LEFT JOIN first_seen  AS fs ON fs.user_id = u.user_id
LEFT JOIN first_order AS fo ON fo.user_id = u.user_id
GROUP BY d.day, u.variant
ORDER BY d.day, u.variant;
