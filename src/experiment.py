"""M4: free-delivery experiment readout.

    python src/experiment.py      (run after src/run_pipeline.py)

Unit of analysis = the assigned user (42,000 users, randomised on 2026-09-28).
Every metric is computed per assigned user, including users who never ordered,
so the comparison stays a fair randomised comparison.

Writes outputs/experiment_*.csv and prints a readout.
"""
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs"
RNG = np.random.default_rng(42)
TREAT, CTRL = "free_delivery", "control"

con = duckdb.connect()
orders = con.execute(f"SELECT * FROM '{(ROOT / 'data/clean/orders_clean.parquet').as_posix()}'").fetchdf()
assign = pd.read_csv(ROOT / "data/raw/experiment_assignment.csv")
customers = pd.read_csv(ROOT / "data/raw/customers.csv")


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------
def welch(t: pd.Series, c: pd.Series) -> dict:
    """Difference in means with Welch t-test and 95% CI."""
    diff = t.mean() - c.mean()
    se = np.sqrt(t.var(ddof=1) / len(t) + c.var(ddof=1) / len(c))
    p = stats.ttest_ind(t, c, equal_var=False).pvalue
    return {"treatment": t.mean(), "control": c.mean(), "diff": diff,
            "ci_low": diff - 1.96 * se, "ci_high": diff + 1.96 * se,
            "lift_pct": 100 * diff / c.mean() if c.mean() else np.nan, "p_value": p}


def bootstrap_ratio(df_t: pd.DataFrame, df_c: pd.DataFrame, num: str, den: str, n=2000) -> dict:
    """Ratio metrics like AOV (sum GMV / sum orders): resample USERS, not orders,
    because one user's orders are not independent of each other."""
    def ratio(df):
        return df[num].sum() / df[den].sum()
    obs_t, obs_c = ratio(df_t), ratio(df_c)
    at, ac = df_t[[num, den]].to_numpy(), df_c[[num, den]].to_numpy()
    diffs = np.empty(n)
    for i in range(n):
        st = at[RNG.integers(0, len(at), len(at))]
        sc = ac[RNG.integers(0, len(ac), len(ac))]
        diffs[i] = st[:, 0].sum() / st[:, 1].sum() - sc[:, 0].sum() / sc[:, 1].sum()
    diff = obs_t - obs_c
    p = 2 * min((diffs <= 0).mean(), (diffs >= 0).mean())
    return {"treatment": obs_t, "control": obs_c, "diff": diff,
            "ci_low": np.percentile(diffs, 2.5), "ci_high": np.percentile(diffs, 97.5),
            "lift_pct": 100 * diff / obs_c, "p_value": max(p, 1 / n)}


# --------------------------------------------------------------------------
# 1. Randomisation checks
# --------------------------------------------------------------------------
counts = assign.experiment_group.value_counts()
srm_p = stats.chisquare([counts[TREAT], counts[CTRL]]).pvalue   # expected 50/50

pre = orders[~orders.since_launch]
pre_user = (pre.groupby("customer_id")
               .agg(pre_orders=("order_id", "count"), pre_gmv=("gmv", "sum"))
               .reindex(assign.customer_id, fill_value=0).reset_index()
               .merge(assign, on="customer_id")
               .merge(customers[["customer_id", "city", "signup_date"]], on="customer_id"))
pre_user["signup_days_before"] = (pd.Timestamp("2026-09-28") - pd.to_datetime(pre_user.signup_date)).dt.days

balance = []
for col, label in [("pre_orders", "Orders per user, weeks 1-8 (before launch)"),
                   ("pre_gmv", "GMV per user, weeks 1-8"),
                   ("signup_days_before", "Days since signup at launch")]:
    r = welch(pre_user.loc[pre_user.experiment_group == TREAT, col],
              pre_user.loc[pre_user.experiment_group == CTRL, col])
    balance.append({"check": label, **r})
city_tab = pd.crosstab(pre_user.city, pre_user.experiment_group)
city_p = stats.chi2_contingency(city_tab).pvalue
balance.append({"check": "City mix (chi-square)", "p_value": city_p})
balance.append({"check": f"Group sizes {counts[TREAT]:,} vs {counts[CTRL]:,} (sample-ratio test vs 50/50)",
                "p_value": srm_p})
balance = pd.DataFrame(balance)

# --------------------------------------------------------------------------
# 2. Effects since launch, per assigned user
# --------------------------------------------------------------------------
post = orders[orders.since_launch]
night = post[post.is_night]
day = post[~post.is_night]


def per_user(df, prefix):
    g = df.groupby("customer_id").agg(**{
        f"{prefix}_orders": ("order_id", "count"),
        f"{prefix}_gmv": ("gmv", "sum"),
        f"{prefix}_var_margin": ("margin_before_store", "sum"),
    })
    return g


users = (assign.set_index("customer_id")
         .join(per_user(night, "night")).join(per_user(day, "day"))
         .fillna(0).reset_index())
users["night_converted"] = (users.night_orders > 0).astype(int)
users["total_var_margin"] = users.night_var_margin + users.day_var_margin
T, C = users[users.experiment_group == TREAT], users[users.experiment_group == CTRL]

effects = []


def add(label, res):
    effects.append({"metric": label, **res})


add("Conversion: % of users with 1+ night order", {k: (v * 100 if k in ("treatment", "control", "diff", "ci_low", "ci_high") else v)
    for k, v in welch(T.night_converted, C.night_converted).items()})
add("Frequency: night orders per assigned user", welch(T.night_orders, C.night_orders))
add("Frequency: night orders per night customer",
    welch(T.loc[T.night_orders > 0, "night_orders"], C.loc[C.night_orders > 0, "night_orders"]))
add("Night AOV (GMV per night order)",
    bootstrap_ratio(T[T.night_orders > 0], C[C.night_orders > 0], "night_gmv", "night_orders"))
add("Night variable margin per night order (before fixed store cost)",
    bootstrap_ratio(T[T.night_orders > 0], C[C.night_orders > 0], "night_var_margin", "night_orders"))
add("Night variable margin per assigned user", welch(T.night_var_margin, C.night_var_margin))
add("Day orders per assigned user (halo or cannibalisation?)", welch(T.day_orders, C.day_orders))
add("Total variable margin per assigned user (day + night)", welch(T.total_var_margin, C.total_var_margin))
effects = pd.DataFrame(effects)

# --------------------------------------------------------------------------
# 3. Novelty check: lift in night orders per user, week by week (weeks 9-16)
# --------------------------------------------------------------------------
wk = (night.groupby(["customer_id", "week"]).size().unstack(fill_value=0)
      .reindex(assign.customer_id, fill_value=0))
wk = wk.join(assign.set_index("customer_id"))
weekly = []
for w in sorted(c for c in wk.columns if isinstance(c, (int, np.integer))):
    r = welch(wk.loc[wk.experiment_group == TREAT, w], wk.loc[wk.experiment_group == CTRL, w])
    weekly.append({"week": int(w), **r})
weekly = pd.DataFrame(weekly)
slope = stats.linregress(weekly.week, weekly.lift_pct)
first_half = weekly[weekly.week <= 12].lift_pct.mean()
second_half = weekly[weekly.week > 12].lift_pct.mean()

# --------------------------------------------------------------------------
# save + print
# --------------------------------------------------------------------------
balance.to_csv(OUT / "experiment_balance.csv", index=False)
effects.to_csv(OUT / "experiment_effects.csv", index=False)
weekly.to_csv(OUT / "experiment_weekly_lift.csv", index=False)

pd.set_option("display.width", 200)
pd.set_option("display.float_format", lambda x: f"{x:,.4f}")
print("RANDOMISATION CHECKS\n", balance.to_string(index=False), "\n")
print("EFFECTS SINCE LAUNCH (per assigned user unless stated)\n", effects.to_string(index=False), "\n")
print("WEEKLY LIFT IN NIGHT ORDERS PER USER\n", weekly[["week", "treatment", "control", "lift_pct", "p_value"]].to_string(index=False))
print(f"\nLift trend: {slope.slope:+.2f} pct-points per week (p = {slope.pvalue:.3f}); "
      f"weeks 9-12 avg {first_half:.1f}%, weeks 13-16 avg {second_half:.1f}%")
