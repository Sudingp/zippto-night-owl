# Zippto Night Owl — do midnight-to-4 AM deliveries pay off?

India AI Open, Round 2 · Data Analyst (Gen AI) · Build level

Zippto launched 00:00–04:00 IST delivery in 4 cities 8 weeks ago and waived the delivery fee for a random half of users. The CFO thinks nights burn cash; Growth thinks they build a habit. This repo settles it with data.

## How to run
```bash
pip install -r requirements.txt
python src/run_pipeline.py      # cleans the data, answers the 12 questions, builds margin tables
```

## Repo layout
| Path | What it is |
|---|---|
| `data/raw/` | The dataset as provided (unchanged) |
| `sql/01_clean.sql` | Data cleaning: time zones, city spellings, duplicates, test orders, refunds |
| `sql/02_unit_economics.sql` | Contribution margin build-up incl. night store cost for every store-night |
| `sql/03_answers.sql` | The 12 business questions, one query each |
| `src/run_pipeline.py` | Runs the SQL in DuckDB, writes `outputs/` and `data/clean/` |
| `outputs/dq_log.csv` | Every data issue with rows affected and before/after counts |
| `outputs/answers.md` | Answer table: each answer with the query that produced it |
