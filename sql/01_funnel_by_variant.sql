-- Session funnel by variant: sessions reaching each step and step-to-step conversion.
WITH steps AS (
    SELECT u.variant, e.session_id, e.event_name
    FROM events AS e
    JOIN users  AS u USING (user_id)
),
counts AS (
    SELECT
        variant,
        COUNT(DISTINCT CASE WHEN event_name = 'app_open'       THEN session_id END) AS app_open,
        COUNT(DISTINCT CASE WHEN event_name = 'menu_view'      THEN session_id END) AS menu_view,
        COUNT(DISTINCT CASE WHEN event_name = 'add_to_cart'    THEN session_id END) AS add_to_cart,
        COUNT(DISTINCT CASE WHEN event_name = 'checkout_start' THEN session_id END) AS checkout_start,
        COUNT(DISTINCT CASE WHEN event_name = 'payment_submit' THEN session_id END) AS payment_submit,
        COUNT(DISTINCT CASE WHEN event_name = 'order_placed'   THEN session_id END) AS order_placed
    FROM steps
    GROUP BY variant
)
SELECT
    variant, app_open, menu_view, add_to_cart, checkout_start, payment_submit, order_placed,
    ROUND(1.0 * menu_view      / app_open, 4)       AS cr_open_to_menu,
    ROUND(1.0 * add_to_cart    / menu_view, 4)      AS cr_menu_to_cart,
    ROUND(1.0 * checkout_start / add_to_cart, 4)    AS cr_cart_to_checkout,
    ROUND(1.0 * payment_submit / checkout_start, 4) AS cr_checkout_to_payment,
    ROUND(1.0 * order_placed   / payment_submit, 4) AS cr_payment_to_order,
    ROUND(1.0 * order_placed   / app_open, 4)       AS cr_overall
FROM counts
ORDER BY variant;
