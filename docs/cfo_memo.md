# Executive CFO Decision Memo — Zippto NightOwl Late-Night Delivery

**To:** Chief Financial Officer & Executive Leadership  
**From:** Zippto NightOwl Analytics  
**Date:** December 2026  
**Period Reviewed:** 28 September – 22 November 2026 IST (8 weeks / 56 nights post-launch; W1–W8 pre-launch day baseline)  
**Subject:** Decision on Free Night Delivery & Dark-Store Night Footprint

---

## Recommendation

**1. End unconditional free night delivery.**  
**2. Consolidate or close night operations in Gurugram and Hyderabad.**  
**3. Keep Bengaluru and Mumbai open on a 30-day profitability review (test ₹599 MOV instead of blanket ₹0 fee).**

---

## Why Act Now (The Core Evidence)

- **Night delivery is losing ₹6.32 Lakh over 8 weeks (−₹21.52/order).** Before fixed store costs, night orders are actually **margin-positive (+₹48.71/order)** — losses come entirely from spreading **₹2,300/store-night** (₹20.61L total) over insufficient density.
- **Breakeven density is ~46–47 orders per store-night** at current margins.
  - **Gurugram (23.4/night)** and **Hyderabad (22.6/night)** operate at ~50% of breakeven and generate **₹5.29L (84%) of the entire ₹6.32L loss** (`−₹50.65` and `−₹52.14/order`).
  - **Bengaluru (45.0/night, −₹1.77/order)** and **Mumbai (40.1/night, −₹9.41/order)** are close to breakeven; `SBEN01` in Bengaluru is already profitable at `+₹0.25/order` (`46.2/night`).
- **The free-delivery lift disappeared by Week 8 (novelty effect).** While the 8-week average lift looks impressive (**+14.85%**, 95% CI `[+10.3%, +19.4%]`), week-by-week lift decayed steadily:

| Week Since Launch | W1 | W2 | W3 | W4 | W5 | W6 | W7 | W8 | **W7–W8 Pooled** |
|-------------------|----|----|----|----|----|----|----|----|------------------|
| **Night-Order Lift** | +36.6% | +27.2% | +12.1% | +14.4% | +10.2% | +12.5% | +7.5% | **0.0%** | **+3.7%** *(95% CI: −2.3% to +9.6%, p = 0.23)* |

- **Free delivery destroys margin across every lens:**
  - Cuts night margin/order before store cost by **−₹24.73** (`₹61.99 → ₹37.26`, 95% CI `[−₹25.86, −₹23.59]`).
  - Cuts **total Day + Night margin/assigned user** by **−₹7.47** (`95% CI [−₹13.77, −₹1.16]`, `p = 0.020`).
  - Does **not** meaningfully convert new night shoppers (`+0.35 pp`, `95% CI [−0.43, +1.14]`, `p = 0.38`) and does **not** raise AOV (`+₹0.99`, `p = 0.71`).
  - **W5–W8 counterfactual without free delivery:** Bengaluru turns profitable (**+₹32,694**, `+₹6.82/order`) and Mumbai turns marginally positive (**+₹8,934**, `+₹2.14/order`), while Gurugram (`−₹112,380`) and Hyderabad (`−₹101,925`) remain deeply unprofitable.
- **No daytime habit halo exists.** Customers with ≥1 night order average **3.439 day orders** vs **3.437** for customers with zero night orders. Likewise, do **not** misread the **85.7% cumulative repeat rate** as proof of steady weekly habit: only **~32.3%** of Week-1 night customers order in any given later week, and total weekly night orders slipped from **3,946 (W9) to 3,538 (W16)**.
- **Randomisation & data integrity are verified:** Group split SRM (`p = 0.3389`), city mix (`p = 0.4925`), and pre-launch W1–W8 day orders/user (`p = 0.8257`) are balanced.

---

## Financial Impact Summary & Secondary Lever

- **Ending free delivery** restores ~₹24.73/order variable margin immediately (putting Bengaluru & Mumbai into positive territory at W5–W8 run rate).
- **Closing just 2 worst stores (`SHYD00`, `SHYD02`)** at 35% nearby recapture saves **₹257,600** fixed cost and improves night CM by **+₹177,802**. Consolidating all low-density stores in Hyderabad & Gurugram addresses the bulk of the ₹5.29L loss.
- **Phase out flat `NIGHT15` promos:** They yield zero AOV lift (`₹472.33` vs `₹475.68` organic) while costing `₹59.82/order` (`−₹13.80/order` var CM drag).

---

## Key Risks & Mitigations

1. **Perk-removal churn:** Ending an existing free-delivery perk can hurt retention more than never offering it. *Mitigation:* Sunset cleanly to a **₹599 MOV free-delivery threshold** (keeps 23.1% of baskets free, recovers ₹18.99 avg fee) rather than abrupt cold-turkey removal in Bengaluru & Mumbai.
2. **Avoidable vs fixed lease cost:** Closing night shifts only saves `₹2,300/store-night` if staffing, utilities, and security are genuinely avoidable overnight. *Mitigation:* Finance to confirm avoidable variable store-night cost before issuing closure notices.
3. **Short observation window (8 weeks):** Monitor Bengaluru & Mumbai for 30 days post-sunset on **orders/store-night**, **weekly active cohort retention**, **actual delivery minutes** (not just the looser 15-min SLA), and **night CM/order**.
