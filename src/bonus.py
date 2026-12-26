"""Bonus analyses.

    python src/bonus.py      (run after src/run_pipeline.py)

B1. Do night users order more during the DAY too? (halo vs cannibalisation)
B2. 4-week night demand forecast (daily, by city), with a backtest.
"""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs"
o = pd.read_parquet(ROOT / "data/clean/orders_clean.parquet")

# ---------------------------------------------------------------------------
# B1. Halo: day orders per user per week, before vs after launch,
#     for customers who became night users vs everyone else (difference-in-differences)
# ---------------------------------------------------------------------------
night_users = set(o.loc[o.is_night & o.since_launch, "customer_id"])
day = o[~o.is_night].copy()
day["segment"] = np.where(day.customer_id.isin(night_users), "night user", "never ordered at night")
active = o.groupby("customer_id").size().index           # customers with any delivered order
seg_size = pd.Series({"night user": len(night_users), "never ordered at night": len(set(active) - night_users)})
weekly = day.groupby(["segment", "since_launch"]).size().unstack() / seg_size.values[:, None] / 8  # 8 weeks each side
weekly.columns = ["before launch (wk 1-8)", "after launch (wk 9-16)"]
weekly["change"] = weekly.iloc[:, 1] - weekly.iloc[:, 0]
weekly["change_pct"] = 100 * weekly.change / weekly.iloc[:, 0]
did = weekly.loc["night user", "change"] - weekly.loc["never ordered at night", "change"]
weekly.round(4).to_csv(OUT / "bonus_halo.csv")

# ---------------------------------------------------------------------------
# B2. Forecast: daily night orders per city for the next 28 days.
#     Model: linear trend on the last 6 weeks (skips the launch/novelty weeks 9-10)
#     x day-of-week factor. Backtest: fit on weeks 9-14, predict weeks 15-16.
# ---------------------------------------------------------------------------
n = (o[o.is_night & o.since_launch].groupby(["city", "order_date"]).size()
     .rename("orders").reset_index())
n["order_date"] = pd.to_datetime(n.order_date)


def fit_predict(hist: pd.DataFrame, future_dates: pd.DatetimeIndex) -> np.ndarray:
    t = (hist.order_date - hist.order_date.min()).dt.days.to_numpy()
    slope, intercept = np.polyfit(t, hist.orders.to_numpy(), 1)
    trend = intercept + slope * t
    dow = (hist.orders / trend).groupby(hist.order_date.dt.dayofweek).mean()
    tf = (future_dates - hist.order_date.min()).days.to_numpy()
    return np.maximum(0, (intercept + slope * tf) * dow.reindex(future_dates.dayofweek).to_numpy())


rows, backtest = [], []
last = n.order_date.max()
future = pd.date_range(last + pd.Timedelta(days=1), periods=28)
for city, g in n.groupby("city"):
    g = g.sort_values("order_date")
    recent = g[g.order_date > last - pd.Timedelta(days=42)]               # weeks 11-16
    # backtest: train weeks 9-14 (minus first 2 weeks), test weeks 15-16
    cut = last - pd.Timedelta(days=14)
    train = g[(g.order_date > cut - pd.Timedelta(days=28)) & (g.order_date <= cut)]
    test = g[g.order_date > cut]
    pred = fit_predict(train, pd.DatetimeIndex(test.order_date))
    naive = train.tail(7).orders.mean()
    backtest.append({"city": city,
                     "model_MAPE_pct": 100 * np.mean(np.abs(pred - test.orders) / test.orders),
                     "naive_last_week_MAPE_pct": 100 * np.mean(np.abs(naive - test.orders) / test.orders)})
    resid_sd = (recent.orders - fit_predict(recent, pd.DatetimeIndex(recent.order_date))).std()
    fc = fit_predict(recent, future)
    rows += [{"city": city, "date": d.date(), "forecast": f,
              "low_80": max(0, f - 1.28 * resid_sd), "high_80": f + 1.28 * resid_sd}
             for d, f in zip(future, fc)]

fc = pd.DataFrame(rows)
fc["week"] = 17 + (pd.to_datetime(fc.date) - future[0]).dt.days // 7
fc.round(1).to_csv(OUT / "bonus_forecast_daily.csv", index=False)
weekly_fc = fc.groupby(["week", "city"])[["forecast", "low_80", "high_80"]].sum().round(0)
weekly_fc.to_csv(OUT / "bonus_forecast_weekly.csv")
bt = pd.DataFrame(backtest).round(1)
bt.to_csv(OUT / "bonus_forecast_backtest.csv", index=False)

hist_weekly = (o[o.is_night & o.since_launch].groupby("week").size())
print("B1 HALO: day orders per customer per week\n", weekly.round(4).to_string())
print(f"Difference-in-differences: {did:+.4f} day orders/customer/week for night users\n")
print("B2 FORECAST backtest (weeks 15-16)\n", bt.to_string(index=False))
print("\nActual night orders per week (wk 9-16):", hist_weekly.to_dict())
print("Forecast night orders, weeks 17-20 (all cities):\n",
      fc.groupby("week")[["forecast", "low_80", "high_80"]].sum().round(0).to_string())
