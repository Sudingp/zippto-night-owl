-- =====================================================================
-- 01_clean.sql  —  Zippto Night Owl: data cleaning (DuckDB)
-- Every step creates a table so row counts can be logged before/after.
-- Run through src/run_pipeline.py (it records counts in outputs/dq_log.csv).
-- =====================================================================

-- ---------------------------------------------------------------------
-- 0. Load raw files exactly as they are (all text, nothing fixed yet)
-- ---------------------------------------------------------------------
CREATE OR REPLACE TABLE raw_orders AS
SELECT * FROM read_csv('data/raw/orders.csv', all_varchar = true, header = true);

CREATE OR REPLACE TABLE stores AS
SELECT store_id, city, night_enabled = 'True' AS night_enabled
FROM read_csv('data/raw/stores.csv', all_varchar = true, header = true);

CREATE OR REPLACE TABLE customers AS
SELECT * FROM read_csv('data/raw/customers.csv', header = true);

CREATE OR REPLACE TABLE experiment AS
SELECT * FROM read_csv('data/raw/experiment_assignment.csv', header = true);

CREATE OR REPLACE TABLE rider_cost AS
SELECT * FROM read_csv('data/raw/cost_rider_by_hour.csv', header = true);

-- ---------------------------------------------------------------------
-- 1. Timestamps: legacy_pos rows are UTC ('...Z'), app rows are IST.
--    A UTC row at 19:00 is really 00:30 IST (a NIGHT order), so this
--    must be fixed before any night/day split.
-- ---------------------------------------------------------------------
CREATE OR REPLACE TABLE orders_typed AS
SELECT
    order_id,
    regexp_replace(order_id, '-R$', '')            AS base_order_id,   -- refunds are '<order_id>-R'
    customer_id,
    store_id,
    rider_id,
    city                                           AS city_raw,
    created_at                                     AS created_at_raw,
    source_system,
    created_at LIKE '%Z'                           AS was_utc,
    CASE WHEN created_at LIKE '%Z'
         THEN strptime(created_at, '%Y-%m-%dT%H:%M:%SZ') + INTERVAL 330 MINUTE   -- UTC -> IST (+5:30)
         ELSE strptime(created_at, '%Y-%m-%d %H:%M:%S')
    END                                            AS created_at_ist,
    status,
    CAST(gmv AS DOUBLE)                            AS gmv,
    CAST(discount AS DOUBLE)                       AS discount,
    CAST(delivery_fee AS DOUBLE)                   AS delivery_fee,
    promo_code,
    CAST(promised_minutes AS INTEGER)              AS promised_minutes,
    CAST(delivered_minutes AS DOUBLE)              AS delivered_minutes,
    is_test = 'True'                               AS is_test
FROM raw_orders;

-- ---------------------------------------------------------------------
-- 2. City spellings: 13 spellings ('BLR', 'Bombay', 'hyderabad ', ...).
--    The store is the source of truth: every store belongs to one city.
-- ---------------------------------------------------------------------
CREATE OR REPLACE TABLE orders_city AS
SELECT o.*, s.city AS city
FROM orders_typed o
JOIN stores s USING (store_id);

-- ---------------------------------------------------------------------
-- 3. Duplicates: the same order_id exported twice (app + legacy_pos, or
--    twice from one system), sometimes with a different city spelling or
--    timestamp format. After steps 1-2 the copies are identical, so keep
--    one row per order_id (refund rows have their own '-R' id).
-- ---------------------------------------------------------------------
CREATE OR REPLACE TABLE orders_dedup AS
SELECT * FROM orders_city
QUALIFY row_number() OVER (PARTITION BY order_id ORDER BY source_system, created_at_raw) = 1;

-- ---------------------------------------------------------------------
-- 4. Test orders: is_test = True (customer C_TEST_QA, GMV = 1.00).
-- ---------------------------------------------------------------------
CREATE OR REPLACE TABLE orders_no_test AS
SELECT * FROM orders_dedup WHERE NOT is_test;

-- ---------------------------------------------------------------------
-- 5. Derived fields used everywhere
--    night        = placed 00:00-03:59 IST
--    since_launch = on/after 2026-09-28 00:00 IST (week 9)
--    week         = 1..16, weeks start Monday 2026-08-03
-- ---------------------------------------------------------------------
CREATE OR REPLACE TABLE orders_enriched AS
SELECT
    *,
    hour(created_at_ist)                                         AS hour_ist,
    hour(created_at_ist) < 4                                     AS is_night,
    created_at_ist >= TIMESTAMP '2026-09-28 00:00:00'            AS since_launch,
    CAST(created_at_ist AS DATE)                                 AS order_date,
    1 + date_diff('day', DATE '2026-08-03', CAST(created_at_ist AS DATE)) // 7 AS week,
    CASE
        WHEN hour(created_at_ist) < 4  THEN '1 Night (00-04)'
        WHEN hour(created_at_ist) < 12 THEN '2 Morning (06-12)'
        WHEN hour(created_at_ist) < 17 THEN '3 Afternoon (12-17)'
        WHEN hour(created_at_ist) < 22 THEN '4 Evening (17-22)'
        ELSE '5 Late (22-24)'
    END                                                          AS hour_band
FROM orders_no_test;

-- ---------------------------------------------------------------------
-- 6. Split: delivered orders vs refund rows (cancelled orders dropped).
--    Refunds are negative rows; they are linked back to the original
--    order so they inherit its night/day flag, date and city.
-- ---------------------------------------------------------------------
CREATE OR REPLACE TABLE delivered AS
SELECT o.*, e.experiment_group
FROM orders_enriched o
LEFT JOIN experiment e USING (customer_id)
WHERE o.status = 'DELIVERED' AND o.order_id NOT LIKE '%-R';

CREATE OR REPLACE TABLE refunds AS
SELECT
    r.order_id                 AS refund_id,
    d.order_id,
    -r.gmv                     AS refund_amount,     -- stored negative, made positive
    r.created_at_ist           AS refunded_at_ist,
    d.created_at_ist           AS order_created_at_ist,
    d.city, d.store_id, d.is_night, d.since_launch, d.week, d.hour_band,
    d.experiment_group, d.customer_id
FROM orders_enriched r
JOIN delivered d ON d.order_id = r.base_order_id
WHERE r.status = 'REFUNDED';

-- ---------------------------------------------------------------------
-- 7. Order-level economics (cost_sheet.json + cost_rider_by_hour.csv)
--    net revenue = 22% x (GMV - discount) + delivery fee
--    margin before store cost = net revenue - rider cost(hour) - packaging 7
--    Night store cost (2300 per night-enabled store per night since launch)
--    is spread over that store-night's orders in 03_unit_economics.sql.
-- ---------------------------------------------------------------------
CREATE OR REPLACE TABLE delivered_econ AS
SELECT
    d.*,
    COALESCE(rf.refund_amount, 0)                         AS refund_amount,
    0.22 * (d.gmv - d.discount) + d.delivery_fee          AS net_revenue,
    rc.rider_cost_per_order                               AS rider_cost,
    7.0                                                   AS packaging_cost,
    0.22 * (d.gmv - d.discount) + d.delivery_fee
        - rc.rider_cost_per_order - 7.0                   AS margin_before_store,
    d.delivered_minutes <= d.promised_minutes             AS on_time
FROM delivered d
JOIN rider_cost rc ON rc.hour = d.hour_ist
LEFT JOIN (SELECT order_id, SUM(refund_amount) AS refund_amount
           FROM refunds GROUP BY order_id) rf USING (order_id);
