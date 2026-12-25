# Zippto NightOwl — Verified Answers to All 12 Mandatory Questions

Generated directly from `data/database/nightowl.duckdb` using `src/analytics/queries.py`.

| # | Business Question | Verified Answer | Key Notes |
|---|-------------------|-----------------|-----------| 
| 1 | Delivered orders after cleaning (all 16 weeks) | **316,981** | After removing 3,702 duplicate rows and 900 deduplicated test rows (is_test=TRUE), excluding CANCELLED and REFUNDED rows. |
| 2 | Net GMV by city since launch (ranked) | **#1 Bengaluru: ₹32,123,771.74  /  #2 Mumbai: ₹29,164,027.49  /  #3 Gurugram: ₹17,017,372.66  /  #4 Hyderabad: ₹16,815,852.52** | Refunds (negative -R rows) linked back to parent order_id; placed >= 2026-09-28 00:00 IST. |
| 3 | Share of orders since launch that are night orders (%) | **16.89% (29,343 / 173,726)** | Night = 00:00 IST inclusive to 04:00 IST exclusive. Launched week 9 (28 Sep 2026). |
| 4 | Average order value (GMV) for night and day since launch | **Night: ₹475.08  /  Day: ₹575.30** | Night AOV is ₹100.22 lower than Day AOV (-17.4%). |
| 5 | On-time delivery % for night and day since launch | **Night: 80.31%  /  Day: 66.58%** | Night SLA is 15 min (avg delivered 12.51 min) vs Day SLA 10 min (avg delivered 9.12 min). |
| 6 | Contribution margin per order (night vs day) since launch | **Night: ₹-21.52  /  Day: ₹97.17** | Exact cost_sheet.json formula: 22%*(GMV-discount)+delivery_fee - rider_cost - ₹7 packaging - ₹2,300/store-night (incl. 0-order store-nights). |
| 7 | City with most negative contribution margin per night order | **Hyderabad (₹-52.14 per night order)** | All 4 cities are negative at night; Hyderabad (-₹52.14) and Gurugram (-₹50.65) suffer from lower order density over fixed ₹2,300 store-night cost. |
| 8 | Night repeat rate since launch (2+ night orders) | **85.72% (7,687 / 8,968)** | Strong habitual demand among customers who try night delivery. |
| 9 | Refund rate (refunded GMV % of GMV) for night and day since launch | **Night: 2.72%  /  Day: 1.81%** | Refunds linked to parent order_id; naive timestamp bucketing would misclassify 4,303 cross-period refunds. |
| 10 | Duplicate order rows removed | **3,702 (exact full-row: 1,133; non-test dups: 3,685)** | 3,702 total duplicate order_id rows removed (1,133 exact copies + cross-source app/legacy_pos pairs). Note: 3,685 duplicates remain if test orders (is_test=TRUE, 17 duplicate rows) are excluded before deduplication. |
| 11 | Raw rows with timestamps stamped in UTC | **102,224** | 100% match legacy_pos source_system rows ending in 'Z' (30.04% of 340,249 raw rows). |
| 12 | Experiment: night orders per assigned user & % lift | **Free Delivery: 0.7467  /  Control: 0.6501  /  Lift: +14.85%** | Denominator includes ALL 42,000 assigned users (including 0-order users): 21,098 free_delivery, 20,902 control. |

---

## Exact DuckDB SQL Queries

### Q1: Delivered orders after cleaning (all 16 weeks)
**Verified Answer:** 316,981

```sql
SELECT COUNT(*) AS delivered_orders FROM delivered_orders;
```

### Q2: Net GMV by city since launch (ranked)
**Verified Answer:** #1 Bengaluru: ₹32,123,771.74 | #2 Mumbai: ₹29,164,027.49 | #3 Gurugram: ₹17,017,372.66 | #4 Hyderabad: ₹16,815,852.52

```sql
SELECT
    city_clean AS city,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_amt), 2) AS refunds,
    ROUND(SUM(net_gmv), 2) AS net_gmv,
    RANK() OVER (ORDER BY SUM(net_gmv) DESC) AS rank
FROM delivered_orders
WHERE since_launch = TRUE
GROUP BY city_clean
ORDER BY net_gmv DESC;
```

### Q3: Share of orders since launch that are night orders (%)
**Verified Answer:** 16.89% (29,343 / 173,726)

```sql
SELECT
    SUM(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_orders,
    COUNT(*) AS total_orders,
    ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_share_pct
FROM delivered_orders
WHERE since_launch = TRUE;
```

### Q4: Average order value (GMV) for night and day since launch
**Verified Answer:** Night: ₹475.08 | Day: ₹575.30

```sql
SELECT
    period,
    ROUND(AVG(gmv), 2) AS aov_inr
FROM delivered_orders
WHERE since_launch = TRUE
GROUP BY period
ORDER BY period;
```

### Q5: On-time delivery % for night and day since launch
**Verified Answer:** Night: 80.31% | Day: 66.58%

```sql
SELECT
    period,
    ROUND(100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1.0 ELSE 0.0 END), 2) AS on_time_pct,
    ROUND(AVG(promised_minutes), 2) AS avg_promised_min,
    ROUND(AVG(delivered_minutes), 2) AS avg_delivered_min
FROM delivered_orders
WHERE since_launch = TRUE
GROUP BY period
ORDER BY period;
```

### Q6: Contribution margin per order (night vs day) since launch
**Verified Answer:** Night: ₹-21.52 | Day: ₹97.17

```sql
WITH order_agg AS (
    SELECT
        period,
        COUNT(*) AS orders,
        SUM(net_revenue) AS net_revenue,
        SUM(rider_cost_per_order) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost
    FROM delivered_orders
    WHERE since_launch = TRUE
    GROUP BY period
),
store_cost AS (
    SELECT 'Night' AS period, SUM(store_cost_inr) AS night_store_cost
    FROM store_nights
)
SELECT
    o.period,
    o.orders,
    ROUND((o.net_revenue - o.rider_cost - o.packaging_cost - COALESCE(s.night_store_cost, 0)) / o.orders, 2) AS cm_per_order_inr,
    ROUND(o.net_revenue - o.rider_cost - o.packaging_cost - COALESCE(s.night_store_cost, 0), 2) AS cm_total_inr
FROM order_agg o
LEFT JOIN store_cost s USING (period)
ORDER BY o.period;
```

### Q7: City with most negative contribution margin per night order
**Verified Answer:** Hyderabad (₹-52.14 per night order)

```sql
WITH city_night AS (
    SELECT
        city_clean AS city,
        COUNT(*) AS night_orders,
        SUM(net_revenue) AS net_revenue,
        SUM(rider_cost_per_order) AS rider_cost,
        SUM(packaging_cost) AS packaging_cost
    FROM delivered_orders
    WHERE since_launch = TRUE AND is_night = TRUE
    GROUP BY city_clean
),
city_store AS (
    SELECT city_clean AS city, SUM(store_cost_inr) AS store_cost
    FROM store_nights
    GROUP BY city_clean
)
SELECT
    n.city,
    n.night_orders,
    ROUND((n.net_revenue - n.rider_cost - n.packaging_cost - s.store_cost) / n.night_orders, 2) AS cm_per_night_order_inr,
    ROUND(n.net_revenue - n.rider_cost - n.packaging_cost - s.store_cost, 2) AS total_night_cm_inr
FROM city_night n
JOIN city_store s USING (city)
ORDER BY cm_per_night_order_inr ASC;
```

### Q8: Night repeat rate since launch (2+ night orders)
**Verified Answer:** 85.72% (7,687 / 8,968)

```sql
WITH cust_night AS (
    SELECT customer_id, COUNT(*) AS n_orders
    FROM delivered_orders
    WHERE since_launch = TRUE AND is_night = TRUE
    GROUP BY customer_id
)
SELECT
    SUM(CASE WHEN n_orders >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
    COUNT(*) AS total_night_customers,
    ROUND(100.0 * SUM(CASE WHEN n_orders >= 2 THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_repeat_rate_pct
FROM cust_night;
```

### Q9: Refund rate (refunded GMV % of GMV) for night and day since launch
**Verified Answer:** Night: 2.72% | Day: 1.81%

```sql
SELECT
    period,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_amt), 2) AS refunded_gmv,
    ROUND(100.0 * SUM(refund_amt) / SUM(gmv), 2) AS refund_rate_pct
FROM delivered_orders
WHERE since_launch = TRUE
GROUP BY period
ORDER BY period;
```

### Q10: Duplicate order rows removed
**Verified Answer:** 3,702 (exact full-row: 1,133; non-test dups: 3,685)

```sql
-- Deduplicate raw orders on order_id (cross-source app IST + legacy_pos UTC & exact copies)
SELECT
    COUNT(*) AS raw_rows,
    COUNT(DISTINCT order_id) AS unique_order_ids,
    COUNT(*) - COUNT(DISTINCT order_id) AS duplicate_rows_removed
FROM read_csv_auto('data/raw/orders.csv');
```

### Q11: Raw rows with timestamps stamped in UTC
**Verified Answer:** 102,224

```sql
-- Raw rows originally stamped in UTC (ISO-8601 ending in 'Z', source_system = 'legacy_pos')
SELECT COUNT(*) AS utc_raw_rows
FROM read_csv_auto('data/raw/orders.csv')
WHERE ends_with(TRIM(CAST(created_at AS VARCHAR)), 'Z');
```

### Q12: Experiment: night orders per assigned user & % lift
**Verified Answer:** Free Delivery: 0.7467 | Control: 0.6501 | Lift: +14.85%

```sql
WITH grp AS (
    SELECT
        experiment_group,
        COUNT(*) AS assigned_users,
        SUM(night_orders) AS night_orders,
        AVG(CAST(night_orders AS DOUBLE)) AS orders_per_user
    FROM experiment_users
    GROUP BY experiment_group
)
SELECT
    experiment_group,
    assigned_users,
    night_orders,
    ROUND(orders_per_user, 4) AS orders_per_user
FROM grp
ORDER BY experiment_group;
```
