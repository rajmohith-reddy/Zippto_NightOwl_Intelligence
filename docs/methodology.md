# Zippto NightOwl Intelligence — Methodology & Data Pipeline

## 1. Exact Business Definitions

| Term | Exact Definition |
|------|------------------|
| **Night** | Orders placed from `00:00:00 IST` inclusive to `04:00:00 IST` exclusive (`hour_ist IN (0, 1, 2, 3)`). |
| **Day** | All other hours (`04:00:00–23:59:59 IST`). |
| **Since Launch** | Orders placed on or after `2026-09-28 00:00:00 IST` (Week 9 launch). |
| **Analytical Population** | Cleaned `DELIVERED` orders only (after deduplication, test removal, and excluding `CANCELLED` / separate `REFUNDED` rows). |
| **Refunds** | Negative `gmv` rows with status `REFUNDED` and `-R` suffix on `order_id`. Linked back to their parent `DELIVERED` order via `base_order_id = REGEXP_REPLACE(order_id, '-R$', '')`. |
| **Net GMV** | `SUM(gmv) - SUM(refund_amt)` (equivalently `SUM(gmv + refund_gmv_neg)`). |
| **Net Revenue** | Exact formula from `cost_sheet.json`: `0.22 * (GMV - discount) + delivery_fee`. |
| **Rider Cost** | Joined by IST order hour from `cost_rider_by_hour.csv` (`₹58` for 00–03, `₹42` for 04–05 & 22–23, `₹34` for 06–21). |
| **Packaging Cost** | `₹7.00` per delivered order (`cost_sheet.json`). |
| **Night Store Cost** | `₹2,300.00` per night-enabled store per night since launch (`16 stores × 56 nights = 896 store-nights = ₹2,060,800.00`). Complete Cartesian spine built explicitly so zero-order store-nights are never omitted. |
| **Contribution Margin (Night)** | `net_revenue - rider_cost - packaging_cost - night_store_cost`. |
| **Experiment Denominator** | All `42,000` assigned users in `experiment_assignment.csv` (`21,098` `free_delivery`, `20,902` `control`), including users with zero night orders. |

## 2. Raw-to-Clean Data Quality Funnel

1. **Raw rows ingested (`orders.csv`)**: `340,249` rows across 16 weeks (`2026-08-03` to `2026-11-22 IST`).
2. **UTC timestamp detection & conversion**: `102,224` raw rows (`30.04%`) are stamped in UTC (`legacy_pos` ISO-8601 ending in `'Z'`). All timestamps converted to `Asia/Kolkata` (IST = UTC + 05:30).
3. **City normalization**: Raw variants mapped to canonical names:
   - `bengaluru`, `bangalore`, `blr` → `Bengaluru`
   - `mumbai`, `bombay` → `Mumbai`
   - `gurugram`, `gurgaon` → `Gurugram`
   - `hyderabad`, `hyd` → `Hyderabad`
   - Zero unmapped values remain.
4. **Duplicate detection & removal**: `3,702` duplicate `order_id` rows removed (`1,133` exact full-row duplicates; remaining pairs are cross-source duplicates appearing once in `app` IST and once in `legacy_pos` UTC and/or with different city spellings). Once normalized to IST and canonical city, **zero** field discrepancies exist inside duplicate `order_id` groups. Canonical `app` rows are retained when both exist.
5. **Test order removal**: `917` raw rows flagged `is_test = TRUE` (`C_TEST_QA`, `gmv = ₹1.00`); `900` unique test orders removed after deduplication (`17` were duplicates).
6. **Clean analytical orders**: `335,647` rows total:
   - `DELIVERED`: `316,981` (`173,726` since launch: `29,343` Night, `144,383` Day)
   - `REFUNDED`: `10,005` (100% matched to parent `DELIVERED` order; `0` unmatched)
   - `CANCELLED`: `8,661` (excluded from delivered-order population)
7. **Refund linkage nuance**: `4,303` of `10,005` refund rows occur in a different Night/Day window than their parent order, and `33` cross the launch boundary. Attributing refunds to their parent `order_id` prevents a major distortion (naive bucketing would falsely show `3.71%` night vs `1.66%` day instead of the verified `2.72%` night vs `1.81%` day).

## 3. Financial Consistency & Sensitivity Notes

- **Official CM Formula** (`cost_sheet.json`): `net_revenue = 0.22 * (GMV - discount) + delivery_fee` yields Night CM/order = **-₹21.52**, Day CM/order = **+₹97.17**, and Hyderabad Night CM/order = **-₹52.14**.
- **Refund-Adjusted Sensitivity** (available as a toggle in Decision Lab): deducting refunded GMV before applying the 22% margin yields Night CM/order = **-₹24.36**, Day CM/order = **+₹94.88**, and Hyderabad Night CM/order = **-₹54.67**. Direction and ranking are unchanged.
- **No Double Counting**: Refunds are aggregated once per parent `order_id` before joining to `delivered_orders`, preserving exactly 1 row per delivered `order_id`. Discounts are subtracted once inside `0.22 * (GMV - discount)`. Fixed store costs are computed from the store-night spine and never multiplied by duplicate joins.

## 4. Analytical Limitations

- Night operations launched in Week 9 (8 weeks of data vs 16 weeks for Day), so long-term seasonality and churn decay are not yet observable.
- Free-delivery experiment assigns at the **user level** rather than store/city cluster level; localized rider contention could introduce minor interference.
- Refund records omit reason codes (missing item vs damaged vs late).
- Delivery fee waiver tests only `₹0` vs `₹25` with no intermediate MOV threshold arm.
