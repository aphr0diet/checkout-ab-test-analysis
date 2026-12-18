-- User conversion by platform x user type x variant.
WITH user_conv AS (
    SELECT u.user_id, u.variant, u.platform,
           CASE WHEN u.is_new = 1 THEN 'new' ELSE 'returning' END AS user_type,
           MAX(CASE WHEN o.status = 'completed' THEN 1 ELSE 0 END)  AS converted
    FROM users AS u
    LEFT JOIN orders AS o USING (user_id)
    GROUP BY u.user_id
)
SELECT platform, user_type, variant,
       COUNT(*) AS users, SUM(converted) AS converters, ROUND(AVG(converted), 4) AS conversion
FROM user_conv
GROUP BY platform, user_type, variant
ORDER BY platform, user_type, variant;
