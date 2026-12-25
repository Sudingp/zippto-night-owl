"""Run the full SQL pipeline and write the outputs.

    python src/run_pipeline.py

Creates:
  data/zippto.duckdb          cleaned tables (used by the dashboard)
  data/clean/*.parquet        cleaned orders and refunds
  outputs/dq_log.csv          data-quality issues with before/after counts (M1)
  outputs/answers.md          the 12 answers with their queries (M3)
  outputs/margin_*.csv        unit-economics tables (M2)
"""
import re
from pathlib import Path

import duckdb
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
SQL = ROOT / "sql"
OUT = ROOT / "outputs"
OUT.mkdir(exist_ok=True)
(ROOT / "data" / "clean").mkdir(parents=True, exist_ok=True)


def run_script(con, path: Path):
    con.execute(path.read_text(encoding="utf-8"))


def scalar(con, sql: str):
    return con.execute(sql).fetchone()[0]


def data_quality_log(con) -> pd.DataFrame:
    """M1: every issue, the rows it affected, the fix and before/after counts."""
    n = lambda t, w="TRUE": scalar(con, f"SELECT COUNT(*) FROM {t} WHERE {w}")
    raw = n("raw_orders")
    rows = [
        ("Timestamps in UTC (legacy_pos, '...Z')", n("raw_orders", "created_at LIKE '%Z'"),
         "Converted to IST (+5:30) before any night/day split", raw, raw),
        ("City spelled 13 ways (BLR, Bangalore, Bombay, Gurgaon, Hyd, lower case, trailing spaces)",
         n("orders_city", "trim(city_raw) <> city"),
         "City taken from the store master (store_id -> city)", raw, n("orders_city")),
        ("Duplicate order rows (same order_id exported twice)",
         n("orders_city") - n("orders_dedup"),
         "Kept one row per order_id after fixing time zone and city", n("orders_city"), n("orders_dedup")),
        ("Test orders (is_test = True, customer C_TEST_QA, GMV 1.00)",
         n("orders_dedup", "is_test"), "Removed", n("orders_dedup"), n("orders_no_test")),
        ("Refunds stored as separate negative rows ('<order_id>-R')",
         n("orders_no_test", "status = 'REFUNDED'"),
         "Kept out of order counts; linked to the original order and subtracted from GMV",
         n("orders_no_test"), n("orders_no_test", "status <> 'REFUNDED'")),
        ("Cancelled orders", n("orders_no_test", "status = 'CANCELLED'"),
         "Excluded (questions use delivered orders only)",
         n("orders_no_test", "status <> 'REFUNDED'"), n("delivered")),
    ]
    return pd.DataFrame(rows, columns=["issue", "rows_affected", "fix", "rows_before", "rows_after"])


def run_answers(con) -> str:
    text = (SQL / "03_answers.sql").read_text(encoding="utf-8")
    blocks = re.split(r"^-- @(Q\d+) ", text, flags=re.M)[1:]
    md = ["# Answer table: the 12 business questions\n",
          "All answers use cleaned, delivered orders (IST timestamps). Queries run on DuckDB "
          "over the tables built by `sql/01_clean.sql` and `sql/02_unit_economics.sql`.\n"]
    for qid, body in zip(blocks[0::2], blocks[1::2]):
        title, sql = body.split("\n", 1)
        result = con.execute(sql.strip().rstrip(";")).fetchdf()
        md.append(f"## {qid}. {title.strip()}\n")
        md.append(result.to_markdown(index=False, floatfmt=",.2f", intfmt=",") + "\n")
        md.append("```sql\n" + sql.strip() + "\n```\n")
    return "\n".join(md)


def main():
    db_path = ROOT / "data" / "zippto.duckdb"
    if db_path.exists():
        db_path.unlink()
    con = duckdb.connect(str(db_path))
    con.execute(f"SET file_search_path = '{ROOT.as_posix()}'")

    run_script(con, SQL / "01_clean.sql")
    run_script(con, SQL / "02_unit_economics.sql")

    dq = data_quality_log(con)
    dq.to_csv(OUT / "dq_log.csv", index=False)
    print(dq.to_string(index=False))

    (OUT / "answers.md").write_text(run_answers(con), encoding="utf-8")
    con.execute("SELECT * FROM margin_buildup_night_day").fetchdf().to_csv(OUT / "margin_night_day.csv", index=False)
    con.execute("SELECT * FROM margin_by_band_city").fetchdf().to_csv(OUT / "margin_by_band_city.csv", index=False)

    con.execute(f"COPY order_margin TO '{(ROOT / 'data/clean/orders_clean.parquet').as_posix()}' (FORMAT parquet)")
    con.execute(f"COPY refunds TO '{(ROOT / 'data/clean/refunds_clean.parquet').as_posix()}' (FORMAT parquet)")
    con.close()
    print("\nWrote outputs/answers.md, outputs/dq_log.csv, outputs/margin_*.csv, data/clean/*.parquet")


if __name__ == "__main__":
    main()
