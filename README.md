# Zippto Night Owl: do midnight-to-4 AM deliveries pay off?

India AI Open, Round 2 · Data Analyst (Gen AI) · Build level · Sudin G Poojary

Zippto launched 00:00–04:00 IST delivery in 4 cities and waived the delivery fee for a random half of users. The CFO thinks nights burn cash. Growth thinks they build a habit. This repo settles it with data.

**Report (PDF):** [`report/Zippto_Night_Owl_Report.pdf`](report/Zippto_Night_Owl_Report.pdf) · **CFO memo:** [`report/CFO_memo.md`](report/CFO_memo.md) · **Live dashboard:** [https://zippto-night-owl-sudin.streamlit.app/](https://zippto-night-owl-sudin.streamlit.app/)

## Headline
- Night orders lose **₹21.52 each**. Day orders make **+₹97.17**.
- Bengaluru and Mumbai are near break-even. Gurugram and Hyderabad lose about ₹51 per night order.
- Free delivery lifts night orders per user by **+14.9%**, but it brings no new customers, the lift fades to **0% by week 16**, and total margin per user falls by ₹7.47.
- **Decision:** keep nights in Bengaluru and Mumbai with the ₹25 fee restored, pause Gurugram and Hyderabad, and end the waiver.

## My take
- **What confused me first:** 102,224 `legacy_pos` rows were in UTC, city names had 13 spellings, and duplicates only show up *after* fixing time zone and city, so the cleaning order matters.
- **What surprised me:** 85.72% of night customers came back, yet each night order still loses ₹21.52. Free delivery's lift fell from +36.6% in week 9 to about 0% by week 16.
- **What I'd change as CFO:** before shutting Gurugram and Hyderabad for good, test a narrower window (00:00–02:00 or weekends) or fewer night stores per city to pool volume past the ~37 orders/night break-even.

## How to run
```bash
pip install -r requirements.txt
python src/run_pipeline.py    # M1 cleaning, M2 unit economics, M3 the 12 answers
python src/experiment.py      # M4 experiment readout
python src/bonus.py           # bonus: day halo + 4-week night forecast
streamlit run app.py          # M5 dashboard
```

## Repo layout
| Path | What it is |
|---|---|
| `data/raw/` | Dataset as provided (unchanged) |
| `sql/01_clean.sql` | M1 cleaning: UTC→IST, city spellings, duplicates, test orders, refunds, cancellations |
| `sql/02_unit_economics.sql` | M2 margin build-up, incl. night store cost for every store-night |
| `sql/03_answers.sql` | M3 the 12 business questions, one query each |
| `src/run_pipeline.py` | Runs the SQL in DuckDB and writes `outputs/` and `data/clean/` |
| `src/experiment.py` | M4 randomisation checks, effects with 95% CIs, weekly novelty check |
| `src/bonus.py` | Bonus: do night users order more by day? 4-week forecast with backtest |
| `app.py` | M5 Streamlit dashboard (filters: city, hour band, week, experiment group; drill-down) |
| `outputs/answers.md` | Answer table: each answer with the query that produced it |
| `outputs/dq_log.csv` | Every data issue with rows affected and before/after counts |
| `report/` | Full report (M1–M7 + bonus) and the 1-page CFO memo |

## Definitions
- **Night** = orders placed 00:00–03:59 IST.
- **Since launch** = from 28 Sep 2026, 00:00 IST.
- Answers use cleaned, delivered orders. Refunds are linked to the original order (its date and night/day flag).
- **Net revenue** = 22% × (GMV − discount) + delivery fee.
- **Contribution margin** = net revenue − rider cost (by hour) − ₹7 packaging − night store cost (₹2,300 per night-enabled store per night, spread over that store-night's orders).
