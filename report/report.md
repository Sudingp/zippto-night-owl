---
title: "Zippto Night Owl: Do Midnight-to-4 AM Deliveries Pay Off?"
subtitle: "India AI Open · Round 2 · Data Analyst (Gen AI) · Sudin G Poojary"
---

**Repo:** github.com/Sudingp/zippto-night-owl · **Dashboard:** [https://zippto-night-owl-sudin.streamlit.app/](https://zippto-night-owl-sudin.streamlit.app/) · **Data:** 340,249 raw order rows, 3 Aug – 22 Nov 2026 (16 weeks; night delivery launched 28 Sep, week 9)

# Summary

| Question | Answer |
|---|---|
| Are night orders margin-positive? | **No.** −₹21.52 per night order vs +₹97.17 per day order (since launch) |
| Where is it worst? | Hyderabad (−₹52.14) and Gurugram (−₹50.65). Bengaluru (−₹1.77) and Mumbai (−₹9.41) are close to break-even |
| Does free delivery work? | It adds **+14.9%** night orders per user, but no new night customers, the lift fades to **0% by week 16**, and it lowers total margin per user (−₹7.47, p = 0.02) |
| Does night build a habit? | Yes among night users (85.7% repeat), but **no spill-over into day orders** |
| Decision | Keep nights in Bengaluru and Mumbai with the ₹25 fee restored. Pause Gurugram and Hyderabad. End the free-delivery waiver. |

The CFO memo is on the last page.

# M1. Data quality

All cleaning is in `sql/01_clean.sql`. Each step creates a table, so the counts below come straight from the pipeline (`outputs/dq_log.csv`).

| Issue found | Rows affected | Fix | Rows before → after |
|------------------------------|-----:|------------------------------|----------|
| **Mixed time zones.** `legacy_pos` rows are UTC (`2026-08-24T13:17:47Z`), `app` rows are IST | **102,224** | Converted UTC to IST (+5:30) **before** the night/day split. A UTC order at 19:30 is really 01:00 IST, a night order | 340,249 → 340,249 |
| **City spelled 13 ways** (BLR, Bangalore, bengaluru, Bombay, mumbai, Gurgaon, Hyd, trailing spaces…) | 102,359 | City taken from the store master (`store_id → city`). Every store maps to exactly one city | 340,249 → 340,249 |
| **Duplicate rows:** the same `order_id` exported twice (1,547 app + legacy pairs, 1,845 app + app, 310 legacy + legacy), often with a different city spelling or time format | **3,702** | After fixes 1–2 the copies are identical, so one row per `order_id` is kept | 340,249 → 336,547 |
| **Test orders** (`is_test = True`, customer `C_TEST_QA`, GMV ₹1.00) | 917 raw / 900 after de-dup | Removed | 336,547 → 335,647 |
| **Refunds as negative rows** (`<order_id>-R`, status REFUNDED, negative GMV, partial amounts) | 10,005 (10,128 raw) | Not counted as orders. Linked to the original order, so they inherit its city and night/day flag, then subtracted from GMV | 335,647 → 325,642 |
| **Cancelled orders** | 8,661 | Excluded (the questions use delivered orders) | 325,642 → **316,981** |

**Cleaning decisions worth explaining:**

- **Order of steps.** Time zone and city are fixed *before* de-duplicating. Copies of the same order only look identical once both are fixed.
- **The duplicate count (3,702) includes 17 duplicated test rows.** Excluding those, it's 3,685.
- **Refunds are dated by the original order**, not the refund timestamp, which is about 6 hours later. A refund on a 01:00 order is a night refund even if it was processed at 07:00.
- **Checks that found nothing:** no missing store, rider or customer IDs. Every order's store exists. Night orders only come from night-enabled stores. There are no orders between 04:00 and 06:00.

# M2. Unit economics

Formula (from `cost_sheet.json`): **net revenue = 22% × (GMV − discount) + delivery fee**. Then subtract **rider cost** (by hour of the day), **₹7 packaging**, and the **night store cost**. The store cost is ₹2,300 for each night-enabled store (16 stores) for every night since launch (56 nights), which comes to **₹20.6 lakh**. It's spread over that store-night's orders. All 896 store-nights had at least one order, so no cost was left unallocated. The code still handles empty store-nights.

**Margin build-up per order since launch:**

| | Day | Night |
|---|---:|---:|
| Orders | 144,383 | 29,343 |
| GMV (AOV) | ₹575.30 | ₹475.08 |
| Discount | ₹11.73 | ₹10.84 |
| **Net revenue** (22% of net GMV + delivery fee) | ₹138.99 | ₹113.71 |
| Rider cost | −₹34.81 | −₹58.00 |
| Packaging | −₹7.00 | −₹7.00 |
| Night store cost | ₹0 | −₹70.23 |
| **Contribution margin per order** | **+₹97.17** | **−₹21.52** |

**Margin per order by hour band and city:**

| Hour band | Bengaluru | Gurugram | Hyderabad | Mumbai |
|---|---:|---:|---:|---:|
| Night (00–04) | −1.77 | −50.65 | −52.14 | −9.41 |
| Morning (06–12) | 97.70 | 98.12 | 96.94 | 97.62 |
| Afternoon (12–17) | 99.50 | 99.33 | 98.11 | 98.39 |
| Evening (17–22) | 96.97 | 98.04 | 97.99 | 97.74 |
| Late (22–24) | 88.85 | 90.26 | 91.37 | 90.41 |

**Conclusion: night orders are not margin-positive.** Before the store cost, a night order makes about ₹48. The fixed ₹2,300 per store-night needs about **37 orders per store-night** to break even (₹2,300 ÷ ~₹62 variable margin for a fee-paying order). The actual figures are:

| City | Orders per store-night |
|---|---:|
| Bengaluru | 45.0 |
| Mumbai | 40.1 |
| Gurugram | 23.4 |
| Hyderabad | 22.6 |

The city gap is a **volume** problem, not a price problem: AOV and variable margin are almost the same in every city.

*Sensitivity:* the cost sheet's formula ignores refunds. Night refunds are higher (₹12.92 per order vs ₹10.42 by day). If the lost goods margin on refunds (22% of refunded GMV) is also deducted, the night margin falls to about −₹24.4.

# M3. The 12 business questions

Full answer table with every query: `outputs/answers.md` (generated from `sql/03_answers.sql`). Each answer was checked a second time with an independent pandas script, and all 12 matched.

| # | Question | Answer |
|---|---|---|
| Delivered orders after cleaning (16 weeks) | **316,981** |
| Net GMV by city since launch, ranked | 1. Bengaluru ₹3,21,23,771.74 · 2. Mumbai ₹2,91,64,027.49 · 3. Gurugram ₹1,70,17,372.66 · 4. Hyderabad ₹1,68,15,852.52 |
| Night share of orders since launch | **16.89%** (29,343 of 173,726) |
| AOV since launch | Night **₹475.08** · Day **₹575.30** |
| On-time % since launch | Night **80.31%** · Day **66.58%** |
| Contribution margin per order since launch | Night **−₹21.52** · Day **+₹97.17** |
| City with the most negative margin per night order | **Hyderabad (−₹52.14)** |
| Night repeat rate | **85.72%** (7,687 of 8,968 night customers) |
| Refund rate since launch | Night **2.72%** · Day **1.81%** |
| 10 | Duplicate order rows removed | **3,702** |
| 11 | Raw rows with UTC timestamps | **102,224** |
| 12 | Night orders per assigned user (since launch) | Free delivery **0.7467** · Control **0.6501** · Lift **+14.85%** |

# M4. Experiment: free night delivery vs control

**Design.** 42,000 customers were randomised on 28 Sep: 21,098 got free night delivery (₹0 fee) and 20,902 were the control group (₹25 night fee). The unit of analysis is the **assigned user**. Users who never ordered count as zero, so the comparison stays randomised and isn't biased towards people who already order. The code is in `src/experiment.py`.

**Randomisation checks:**

| Check | Result |
|---|---|
| Group sizes vs 50/50 (sample-ratio test) | p = 0.34 → fine |
| Orders per user before launch (weeks 1–8) | 3.41 vs 3.41, p = 0.83 → balanced |
| GMV per user before launch | ₹1,962 vs ₹1,973, p = 0.53 → balanced |
| City mix | p = 0.49 → balanced |
| Days since signup | 253.6 vs 256.6, **p = 0.009** → a small imbalance (3 days, 1%). Behaviour before launch is balanced, so this shouldn't bias the outcome |

**Effects since launch** (95% confidence intervals; Welch t-test, or a user-level bootstrap for ratio metrics):

| Metric | Free delivery | Control | Difference (95% CI) | p |
|---|---:|---:|---|---:|
| **Conversion:** % of users with 1+ night order | 21.53% | 21.18% | +0.35 pp (−0.43 to +1.14) | 0.38 |
| **Frequency:** night orders per assigned user | 0.747 | 0.650 | **+0.097 (+0.067 to +0.126), +14.9%** | <0.001 |
| Night orders per night customer | 3.47 | 3.07 | +0.40 (+0.33 to +0.47) | <0.001 |
| **AOV:** GMV per night order | ₹475.54 | ₹474.54 | +₹0.99 (−₹4.12 to +₹6.04) | 0.72 |
| **Margin:** variable margin per night order | ₹37.26 | ₹61.99 | **−₹24.73 (−₹25.89 to −₹23.60)** | <0.001 |
| Night variable margin per assigned user | ₹27.82 | ₹40.30 | **−₹12.48 (−₹14.16 to −₹10.80)** | <0.001 |
| Day orders per assigned user | 3.454 | 3.421 | +0.033 (−0.026 to +0.091) | 0.28 |
| **Total** variable margin per user (day + night) | ₹364.37 | ₹371.84 | **−₹7.47 (−₹13.77 to −₹1.16)** | 0.02 |

*The fixed store cost is the same in both groups, so the margin comparison uses variable margin (before store cost).*

**Novelty check.** Lift in night orders per user, by week:

| Week | 9 | 10 | 11 | 12 | 13 | 14 | 15 | 16 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Lift | **+36.6%** | +27.2% | +12.0% | +14.4% | +10.2% | +12.5% | +7.5% (n.s.) | **−0.0%** (n.s.) |

The lift falls by about 4.3 points a week (trend p = 0.002): weeks 9–12 averaged +22.6%, weeks 13–16 +7.5%. **This is a classic novelty effect.** The 8-week average (+14.9%) overstates the long-run effect, which looks close to zero.

**Could the result be wrong?**

- Randomisation passed every check except a small signup-age gap, and behaviour before launch was balanced.
- The frequency gain is very significant, but it **decays**, so the long-term effect is uncertain. Week 16 alone can't prove the effect is zero.
- The groups weren't isolated: they share the same stores and riders. Extra free-delivery orders could have slowed the control group's deliveries slightly. That would tend to *overstate* the lift.
- Only 8 weeks were measured, so there's no evidence on long-term retention.

**Verdict:** free delivery buys extra night orders from **existing** night customers for a few weeks, at ₹25 per order on **all** their night orders. It **reduces** total margin per user. End it.

# M5. Dashboard

A live Streamlit app (`app.py`) built on the cleaned data, in a card layout:

- **KPI cards:** orders, GMV, AOV, margin per order, repeat rate, on-time %. Each card has a night-vs-day chip (green when night does better, red when worse).
- **City scorecard:** night orders per store-night for each city, tagged *Keep* or *Pause* against the break-even of about 37.
- **Filters:** city, hour band, week and experiment group. They start empty, and an empty filter means "everything".
- **Sections:**
  - **Overview:** weekly orders, margin, GMV by city, on-time %, and the verdict.
  - **Unit economics:** a night order step by step, the build-up table, a margin heatmap by hour band × city, and orders per store-night vs break-even.
  - **Experiment:** the weekly lift (novelty fading), live charts by group, effects and randomisation checks.
  - **Drill-down:** by city, store, hour, week or group, with a CSV download.
  - **Data quality and answers.**

With week 9–16 selected, the dashboard numbers match the answer table: 173,726 orders, ₹97.00M GMV, ₹77.13 margin per order.

# M6. CFO memo

See the last page.

# M7. AI judgment

- **Where AI helped:** I used Claude (an AI assistant) to draft the DuckDB cleaning and answer queries, the experiment script (Welch tests, user-level bootstrap), the Streamlit dashboard, and first drafts of this report. I decided the cleaning order, the metric definitions, and the final decision.
- **How I checked it:**
  1. All 12 answers were recomputed with a **separate pandas script** written independently of the SQL, and every number matched.
  2. Every cleaning step's row counts reconcile: 340,249 − 3,702 − 900 − 10,005 − 8,661 = 316,981.
  3. The night store cost was checked by hand: 16 stores × 56 nights × ₹2,300 = ₹20,60,800, which is ₹70.23 per night order.
  4. The dashboard totals were checked against the answer table.
- **Where AI was wrong:**
  1. The AI first told me the deadline was 26 Dec. The contest page says 27 Dec, 11:59 PM.
  2. The first dashboard heatmap used Plotly's default **sum**, and its legend said "sum of contribution_margin". It only looked right because each cell had one value. I changed it to an explicit average and fixed the label.
  3. The AI's first comparison for the "halo" bonus (night users vs everyone else) is **confounded**: night users are a different kind of customer who rarely order by day (0.12 vs 1.57 orders/week). I don't treat it as causal and rely on the randomised experiment instead.
  4. Its trend-based forecast did **not** beat a simple "same as last week" baseline in 3 of 4 cities, so I report that honestly rather than claiming the model is better.
  5. Its first pipeline code called `.fetchone()` on a DuckDB relation, which threw an error in the current DuckDB version. I fixed it by running the query through `con.execute(...)`.
  6. The first dashboard took more than 5 seconds to load and looked generic. I pushed for a faster version (only the needed columns, caching, one section drawn at a time) and a cleaner layout.

# My approach and what surprised me

**What confused me first.** The raw orders were much messier than I expected for a midnight-to-4 AM question. The `legacy_pos` rows (102,224 of them) were in UTC, not IST, so a 19:30 UTC order really happened at 01:00 IST, at night. City names had 13 spellings, and there were duplicates, test orders, and refunds stored as separate `-R` rows. The confusing part was the order of the steps: if I removed duplicates before fixing the time zone and city names, I would miss copies that didn't look identical yet.

**What surprised me.** Two numbers together: 85.72% of night customers ordered again, so the habit looked real, yet night orders still lost ₹21.52 each while day orders made ₹97.17. The free-delivery test surprised me even more. Overall it looked like a win (+14.85%), but week by week the lift fell from +36.6% in week 9 to about 0% by week 16, it didn't bring in significantly more night customers, and total margin per user fell by ₹7.47.

**Would I agree as CFO?** Yes. The fixed store cost (₹2,300 per store per night, about ₹70 per night order) only pays off once a store clears about 37 orders a night. Bengaluru (~45) and Mumbai (~40) do; Gurugram and Hyderabad (~23) don't, and Hyderabad loses ₹52.14 per order. One thing I would change: before shutting Gurugram and Hyderabad for good, I'd test a narrower window (for example 00:00–02:00, or weekends only) or run fewer night stores per city, to see whether pooling the volume pushes them past break-even.

**What I checked myself.** I ran the pipeline, the experiment script and the dashboard on my own laptop and cross-checked the key numbers across outputs: 316,981 delivered orders in `outputs/answers.md`, the weekly lift trend (+36.6% down to about 0%, −4.26 points a week) from `experiment.py`, and the dashboard totals for weeks 9–16 (173,726 orders, ₹97.00M GMV, ₹77.13 margin per order).

# Bonus

**B1. Do night users order more during the day too?** No.

- Night users barely use the day service: 0.123 day orders per week before launch and 0.123 after. Other customers went from 1.565 to 1.583.
- The difference-in-differences is −0.018 orders per week.
- The randomised test agrees: free delivery didn't change day orders (+1.0%, p = 0.28).
- So nights neither grow nor cannibalise day demand. They're a separate, small customer segment.

**B2. 4-week night demand forecast** (`outputs/bonus_forecast_weekly.csv`). Daily linear trend × day-of-week factor, fitted on weeks 11–16:

| Week | Bengaluru | Mumbai | Gurugram | Hyderabad | Total |
|---|---:|---:|---:|---:|---:|
| 17 | 1,175 | 1,109 | 623 | 586 | 3,494 |
| 18 | 1,159 | 1,111 | 615 | 577 | 3,462 |
| 19 | 1,143 | 1,112 | 607 | 567 | 3,430 |
| 20 | 1,128 | 1,114 | 599 | 558 | 3,398 |

- Actual weekly night orders fell from 3,946 (week 9) to about 3,540 (weeks 13–16), and the forecast continues that slight decline.
- **Backtest** (fit on weeks 11–14, predict weeks 15–16):
  - The model's error was 6.6–10.3% (MAPE).
  - A naive "same as last week" forecast had 6.2–10.0%.
  - The model only beat naive in Hyderabad.
- So the honest forecast is **about 3,400–3,550 night orders a week, with no growth.** That's still far below the ~37 orders per store-night that Gurugram and Hyderabad need to break even.
- This assumes free delivery continues. If the ₹25 fee returns, expect a few percent less, since the experiment's lift had already faded to about 0%.

\newpage

