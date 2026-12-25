# Answer table: the 12 business questions

All answers use cleaned, delivered orders (IST timestamps). Queries run on DuckDB over the tables built by `sql/01_clean.sql` and `sql/02_unit_economics.sql`.

## Q1. How many delivered orders are there after cleaning (all 16 weeks)?

|   delivered_orders |
|-------------------:|
|            316,981 |

```sql
SELECT COUNT(*) AS delivered_orders
FROM delivered;
```

## Q2. Net GMV (GMV minus refunds) by city since launch, ranked

|   rank | city      |           gmv |    refunds |       net_gmv |
|-------:|:----------|--------------:|-----------:|--------------:|
|      1 | Bengaluru | 32,768,928.70 | 645,156.96 | 32,123,771.74 |
|      2 | Mumbai    | 29,750,190.00 | 586,162.51 | 29,164,027.49 |
|      3 | Gurugram  | 17,351,666.92 | 334,294.26 | 17,017,372.66 |
|      4 | Hyderabad | 17,133,019.82 | 317,167.30 | 16,815,852.52 |

```sql
SELECT
    RANK() OVER (ORDER BY SUM(gmv) - SUM(refund_amount) DESC) AS rank,
    city,
    ROUND(SUM(gmv), 2)                     AS gmv,
    ROUND(SUM(refund_amount), 2)           AS refunds,
    ROUND(SUM(gmv) - SUM(refund_amount), 2) AS net_gmv
FROM delivered_econ
WHERE since_launch
GROUP BY city
ORDER BY rank;
```

## Q3. Share of orders since launch that are night orders (%)

|   night_orders |   all_orders |   night_share_pct |
|---------------:|-------------:|------------------:|
|      29,343.00 |   173,726.00 |             16.89 |

```sql
SELECT
    COUNT(*) FILTER (WHERE is_night)                              AS night_orders,
    COUNT(*)                                                      AS all_orders,
    ROUND(100.0 * COUNT(*) FILTER (WHERE is_night) / COUNT(*), 2) AS night_share_pct
FROM delivered
WHERE since_launch;
```

## Q4. Average order value (GMV) of night and day orders since launch

| period   |   orders |   aov_gmv |
|:---------|---------:|----------:|
| Night    |   29,343 |    475.08 |
| Day      |  144,383 |    575.30 |

```sql
SELECT
    CASE WHEN is_night THEN 'Night' ELSE 'Day' END AS period,
    COUNT(*)                                       AS orders,
    ROUND(AVG(gmv), 2)                             AS aov_gmv
FROM delivered
WHERE since_launch
GROUP BY is_night
ORDER BY period DESC;
```

## Q5. On-time % (delivered within promised minutes), night vs day since launch

| period   |   orders |   on_time_pct |
|:---------|---------:|--------------:|
| Night    |   29,343 |         80.31 |
| Day      |  144,383 |         66.58 |

```sql
SELECT
    CASE WHEN is_night THEN 'Night' ELSE 'Day' END                     AS period,
    COUNT(*)                                                           AS orders,
    ROUND(100.0 * AVG(CASE WHEN on_time THEN 1 ELSE 0 END), 2)         AS on_time_pct
FROM delivered_econ
WHERE since_launch
GROUP BY is_night
ORDER BY period DESC;
```

## Q6. Contribution margin per order, night vs day since launch (incl. empty store-nights)

| period   |   orders |   net_revenue_per_order |   rider_cost_per_order |   packaging_per_order |   store_cost_per_order |   contribution_margin_per_order |
|:---------|---------:|------------------------:|-----------------------:|----------------------:|-----------------------:|--------------------------------:|
| Night    |   29,343 |                  113.71 |                  58.00 |                  7.00 |                  70.23 |                          -21.52 |
| Day      |  144,383 |                  138.99 |                  34.81 |                  7.00 |                   0.00 |                           97.17 |

```sql
SELECT period, orders, net_revenue_per_order, rider_cost_per_order,
       packaging_per_order, store_cost_per_order, contribution_margin_per_order
FROM margin_buildup_night_day;
```

## Q7. City with the most negative contribution margin per night order

| city      |   night_orders |   cm_per_night_order |
|:----------|---------------:|---------------------:|
| Hyderabad |          5,061 |               -52.14 |
| Gurugram  |          5,239 |               -50.65 |
| Mumbai    |          8,973 |                -9.41 |
| Bengaluru |         10,070 |                -1.77 |

```sql
WITH city_night AS (
    SELECT
        m.city,
        COUNT(*)                                                  AS night_orders,
        SUM(m.contribution_margin)
          - COALESCE(MAX(e.unallocated_cost), 0)                  AS cm_total
    FROM order_margin m
    LEFT JOIN empty_store_night_cost e USING (city)
    WHERE m.since_launch AND m.is_night
    GROUP BY m.city
)
SELECT city, night_orders, ROUND(cm_total / night_orders, 2) AS cm_per_night_order
FROM city_night
ORDER BY cm_per_night_order ASC;
```

## Q8. Night repeat rate: % of night customers (since launch) with 2+ night orders

|   night_customers |   repeat_customers |   repeat_rate_pct |
|------------------:|-------------------:|------------------:|
|          8,968.00 |           7,687.00 |             85.72 |

```sql
WITH per_customer AS (
    SELECT customer_id, COUNT(*) AS night_orders
    FROM delivered
    WHERE since_launch AND is_night
    GROUP BY customer_id
)
SELECT
    COUNT(*)                                                         AS night_customers,
    COUNT(*) FILTER (WHERE night_orders >= 2)                        AS repeat_customers,
    ROUND(100.0 * COUNT(*) FILTER (WHERE night_orders >= 2) / COUNT(*), 2) AS repeat_rate_pct
FROM per_customer;
```

## Q9. Refund rate (refunded GMV as % of GMV), night vs day since launch

| period   |           gmv |   refunded_gmv |   refund_rate_pct |
|:---------|--------------:|---------------:|------------------:|
| Night    | 13,940,154.26 |     378,998.28 |              2.72 |
| Day      | 83,063,651.18 |   1,503,782.75 |              1.81 |

```sql
SELECT
    CASE WHEN is_night THEN 'Night' ELSE 'Day' END             AS period,
    ROUND(SUM(gmv), 2)                                         AS gmv,
    ROUND(SUM(refund_amount), 2)                               AS refunded_gmv,
    ROUND(100.0 * SUM(refund_amount) / SUM(gmv), 2)            AS refund_rate_pct
FROM delivered_econ
WHERE since_launch
GROUP BY is_night
ORDER BY period DESC;
```

## Q10. How many duplicate order rows were removed?

|   duplicate_rows_removed |   of_which_test_rows |
|-------------------------:|---------------------:|
|                    3,702 |                   17 |

```sql
SELECT
    (SELECT COUNT(*) FROM orders_city)  - (SELECT COUNT(*) FROM orders_dedup) AS duplicate_rows_removed,
    (SELECT COUNT(*) FROM orders_city WHERE is_test)
      - (SELECT COUNT(*) FROM orders_dedup WHERE is_test)                     AS of_which_test_rows;
```

## Q11. How many raw rows have timestamps in UTC?

|   utc_rows |
|-----------:|
|    102,224 |

```sql
SELECT COUNT(*) AS utc_rows
FROM raw_orders
WHERE created_at LIKE '%Z';
```

## Q12. Night orders per assigned user since launch: free delivery vs control, % lift

| experiment_group   |   assigned_users |   night_orders |   night_orders_per_user |   lift_vs_control_pct |
|:-------------------|-----------------:|---------------:|------------------------:|----------------------:|
| free_delivery      |           21,098 |         15,754 |                    0.75 |                 14.85 |
| control            |           20,902 |         13,589 |                    0.65 |                  0.00 |

```sql
WITH users AS (
    SELECT experiment_group, COUNT(*) AS assigned_users
    FROM experiment GROUP BY experiment_group
),
night AS (
    SELECT experiment_group, COUNT(*) AS night_orders
    FROM delivered
    WHERE since_launch AND is_night
    GROUP BY experiment_group
)
SELECT
    u.experiment_group,
    u.assigned_users,
    n.night_orders,
    ROUND(n.night_orders / u.assigned_users, 4) AS night_orders_per_user,
    ROUND(100.0 * ((n.night_orders / u.assigned_users)
          / (SELECT n2.night_orders / u2.assigned_users
             FROM users u2 JOIN night n2 USING (experiment_group)
             WHERE u2.experiment_group = 'control') - 1), 2) AS lift_vs_control_pct
FROM users u JOIN night n USING (experiment_group)
ORDER BY u.experiment_group DESC;
```
