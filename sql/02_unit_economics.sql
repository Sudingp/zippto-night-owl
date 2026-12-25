-- =====================================================================
-- 02_unit_economics.sql  —  contribution margin build-up (DuckDB)
-- GMV -> net revenue after discounts -> minus rider, packaging, night store
-- =====================================================================

-- ---------------------------------------------------------------------
-- 1. Every store-night that must be paid for: each night-enabled store,
--    every night (00:00-04:00 IST) from launch to the last date in the data,
--    whether or not it got any orders.
-- ---------------------------------------------------------------------
CREATE OR REPLACE TABLE store_nights AS
WITH nights AS (
    SELECT CAST(d AS DATE) AS night_date
    FROM generate_series(DATE '2026-09-28',
                         (SELECT MAX(order_date) FROM delivered), INTERVAL 1 DAY) t(d)
)
SELECT s.store_id, s.city, n.night_date, 2300.0 AS store_cost,
       COUNT(d.order_id) AS night_orders
FROM stores s
CROSS JOIN nights n
LEFT JOIN delivered d
       ON d.store_id = s.store_id AND d.order_date = n.night_date AND d.is_night
WHERE s.night_enabled
GROUP BY ALL;

-- ---------------------------------------------------------------------
-- 2. Order-level contribution margin.
--    Night orders carry their share of their store-night's 2,300 cost.
-- ---------------------------------------------------------------------
CREATE OR REPLACE TABLE order_margin AS
SELECT
    e.*,
    CASE WHEN e.is_night AND e.since_launch
         THEN sn.store_cost / sn.night_orders ELSE 0 END             AS store_cost_alloc,
    e.margin_before_store
      - CASE WHEN e.is_night AND e.since_launch
             THEN sn.store_cost / sn.night_orders ELSE 0 END         AS contribution_margin
FROM delivered_econ e
LEFT JOIN store_nights sn
       ON sn.store_id = e.store_id AND sn.night_date = e.order_date AND e.is_night;

-- Store-nights with zero orders still cost money; this table holds that
-- unallocated cost so totals and per-order figures include it.
CREATE OR REPLACE TABLE empty_store_night_cost AS
SELECT city, COUNT(*) AS empty_store_nights, SUM(store_cost) AS unallocated_cost
FROM store_nights WHERE night_orders = 0 GROUP BY city;

-- ---------------------------------------------------------------------
-- 3. Margin build-up since launch: night vs day (per order)
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW margin_buildup_night_day AS
SELECT
    CASE WHEN is_night THEN 'Night' ELSE 'Day' END             AS period,
    COUNT(*)                                                   AS orders,
    ROUND(AVG(gmv), 2)                                         AS gmv_per_order,
    ROUND(AVG(discount), 2)                                    AS discount_per_order,
    ROUND(AVG(0.22 * (gmv - discount)), 2)                     AS goods_margin_per_order,
    ROUND(AVG(delivery_fee), 2)                                AS delivery_fee_per_order,
    ROUND(AVG(net_revenue), 2)                                 AS net_revenue_per_order,
    ROUND(AVG(rider_cost), 2)                                  AS rider_cost_per_order,
    ROUND(AVG(packaging_cost), 2)                              AS packaging_per_order,
    ROUND((SUM(store_cost_alloc)
           + CASE WHEN is_night THEN (SELECT COALESCE(SUM(unallocated_cost), 0)
                                      FROM empty_store_night_cost) ELSE 0 END)
          / COUNT(*), 2)                                       AS store_cost_per_order,
    ROUND((SUM(contribution_margin)
           - CASE WHEN is_night THEN (SELECT COALESCE(SUM(unallocated_cost), 0)
                                      FROM empty_store_night_cost) ELSE 0 END)
          / COUNT(*), 2)                                       AS contribution_margin_per_order
FROM order_margin
WHERE since_launch
GROUP BY is_night
ORDER BY period DESC;

-- ---------------------------------------------------------------------
-- 4. Margin per order by hour band and city (since launch)
-- ---------------------------------------------------------------------
CREATE OR REPLACE VIEW margin_by_band_city AS
SELECT
    hour_band, city,
    COUNT(*)                                     AS orders,
    ROUND(AVG(net_revenue), 2)                   AS net_revenue_per_order,
    ROUND(AVG(rider_cost), 2)                    AS rider_cost_per_order,
    ROUND(AVG(store_cost_alloc), 2)              AS store_cost_per_order,
    ROUND(AVG(contribution_margin), 2)           AS cm_per_order,
    ROUND(SUM(contribution_margin), 0)           AS cm_total
FROM order_margin
WHERE since_launch
GROUP BY ALL
ORDER BY hour_band, city;
