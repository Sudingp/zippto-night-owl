"""Zippto Night Owl dashboard (M5).

    streamlit run app.py

Reads the cleaned data written by src/run_pipeline.py and the experiment
tables written by src/experiment.py.
"""
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title="Zippto Night Owl", page_icon="🦉", layout="wide")


@st.cache_data
def load():
    o = pd.read_parquet(ROOT / "data/clean/orders_clean.parquet")
    o["period"] = o.is_night.map({True: "Night", False: "Day"})
    o["experiment_group"] = o.experiment_group.fillna("not assigned")
    o["refund_amount"] = o.refund_amount.fillna(0)
    return o


def read_csv(name):
    p = ROOT / "outputs" / name
    return pd.read_csv(p) if p.exists() else None


orders = load()

# ------------------------------------------------------------------ filters --
st.sidebar.title("🦉 Filters")
cities = st.sidebar.multiselect("City", sorted(orders.city.unique()), default=sorted(orders.city.unique()))
bands = st.sidebar.multiselect("Hour band", sorted(orders.hour_band.unique()), default=sorted(orders.hour_band.unique()))
w_min, w_max = int(orders.week.min()), int(orders.week.max())
weeks = st.sidebar.slider("Week (1 = 3 Aug; launch = week 9)", w_min, w_max, (9, w_max))
groups = st.sidebar.multiselect("Experiment group", sorted(orders.experiment_group.unique()),
                                default=sorted(orders.experiment_group.unique()))
st.sidebar.caption("Cleaned, delivered orders only. Times in IST. Night = 00:00-04:00.")

f = orders[orders.city.isin(cities) & orders.hour_band.isin(bands)
           & orders.week.between(*weeks) & orders.experiment_group.isin(groups)]

st.title("Zippto Night Owl: do midnight-to-4 AM deliveries pay off?")
if f.empty:
    st.warning("No orders match these filters.")
    st.stop()


def kpis(df):
    cust = df.groupby("customer_id").size()
    return {
        "Orders": f"{len(df):,}",
        "GMV": f"₹{df.gmv.sum() / 1e6:,.2f}M",
        "AOV": f"₹{df.gmv.mean():,.0f}",
        "Margin / order": f"₹{df.contribution_margin.mean():,.2f}",
        "Repeat rate": f"{100 * (cust >= 2).mean():.1f}%",
        "On-time": f"{100 * df.on_time.mean():.1f}%",
    }


cols = st.columns(6)
for col, (k, v) in zip(cols, kpis(f).items()):
    col.metric(k, v)
st.caption("Margin / order = 22% x (GMV - discount) + delivery fee - rider cost - packaging - night store cost "
           "(₹2,300 per night-enabled store per night, spread over that store-night's orders). "
           "Repeat rate = % of customers in the selection with 2+ orders.")

tab_trend, tab_econ, tab_exp, tab_drill, tab_dq = st.tabs(
    ["📈 Trends", "💰 Unit economics", "🧪 Experiment", "🔍 Drill-down", "🧹 Data quality & answers"])

# ------------------------------------------------------------------- trends --
with tab_trend:
    wk = (f.groupby(["week", "period"])
            .agg(orders=("order_id", "count"), gmv=("gmv", "sum"), margin=("contribution_margin", "mean"),
                 on_time=("on_time", "mean")).reset_index())
    c1, c2 = st.columns(2)
    c1.plotly_chart(px.line(wk, x="week", y="orders", color="period", markers=True,
                            title="Orders per week"), width="stretch")
    c2.plotly_chart(px.line(wk, x="week", y="margin", color="period", markers=True,
                            title="Contribution margin per order (₹)"), width="stretch")
    c3, c4 = st.columns(2)
    city_wk = f.groupby(["city", "period"]).agg(gmv=("gmv", "sum")).reset_index()
    c3.plotly_chart(px.bar(city_wk, x="city", y="gmv", color="period", title="GMV by city"),
                    width="stretch")
    wk["on_time_pct"] = 100 * wk.on_time
    c4.plotly_chart(px.line(wk, x="week", y="on_time_pct", color="period", markers=True,
                            title="On-time % per week"), width="stretch")

# --------------------------------------------------------- unit economics --
with tab_econ:
    st.subheader("Margin build-up per order")
    build = (f.groupby("period").agg(
        orders=("order_id", "count"), gmv=("gmv", "mean"), discount=("discount", "mean"),
        net_revenue=("net_revenue", "mean"), rider_cost=("rider_cost", "mean"),
        packaging=("packaging_cost", "mean"), store_cost=("store_cost_alloc", "mean"),
        contribution_margin=("contribution_margin", "mean")).round(2))
    st.dataframe(build, width="stretch")
    heat = (f.groupby(["hour_band", "city"]).contribution_margin.mean().round(1).reset_index())
    st.plotly_chart(px.density_heatmap(heat, x="city", y="hour_band", z="contribution_margin",
                                       text_auto=True, color_continuous_scale="RdYlGn", histfunc="avg",
                                       labels={"contribution_margin": "₹ per order"},
                                       color_continuous_midpoint=0,
                                       title="Contribution margin per order (₹) by hour band and city"),
                    width="stretch")
    hourly = f.groupby("hour_ist").agg(orders=("order_id", "count"),
                                       margin=("contribution_margin", "mean")).reset_index()
    st.plotly_chart(px.bar(hourly, x="hour_ist", y="margin", title="Margin per order by hour of day (IST)",
                           labels={"hour_ist": "hour"}), width="stretch")

# --------------------------------------------------------------- experiment --
with tab_exp:
    st.subheader("Free night delivery vs control (randomised 50/50 on 28 Sep)")
    eff, bal, wkl = read_csv("experiment_effects.csv"), read_csv("experiment_balance.csv"), read_csv("experiment_weekly_lift.csv")
    if eff is None:
        st.info("Run `python src/experiment.py` to generate the experiment tables.")
    else:
        st.markdown("**Effects since launch** (per assigned user unless stated; 95% CI)")
        eff_view = eff.copy()
        eff_view["p_value"] = eff_view.p_value.map(lambda p: "<0.001" if p < 0.001 else f"{p:.3f}")
        st.dataframe(eff_view.round(3), width="stretch", hide_index=True)
        fig = px.line(wkl, x="week", y="lift_pct", markers=True,
                      title="Lift in night orders per user, by week (novelty check)")
        fig.add_hline(y=0, line_dash="dot")
        st.plotly_chart(fig, width="stretch")
        st.markdown("**Randomisation checks**")
        st.dataframe(bal.round(4), width="stretch", hide_index=True)
    live = (f[f.is_night & f.since_launch & f.experiment_group.isin(["free_delivery", "control"])]
            .groupby(["week", "experiment_group"]).agg(orders=("order_id", "count"),
                                                         margin=("contribution_margin", "mean")).reset_index())
    if not live.empty:
        st.plotly_chart(px.line(live, x="week", y="orders", color="experiment_group", markers=True,
                                title="Night orders per week by group (current filters)"),
                        width="stretch")

# --------------------------------------------------------------- drill-down --
with tab_drill:
    level = st.radio("Break down by", ["city", "store_id", "hour_ist", "week", "experiment_group"], horizontal=True)
    pick_city = st.selectbox("Focus on one city (optional)", ["All"] + sorted(f.city.unique()))
    d = f if pick_city == "All" else f[f.city == pick_city]
    table = (d.groupby([level, "period"]).agg(
        orders=("order_id", "count"), gmv=("gmv", "sum"), aov=("gmv", "mean"),
        margin_per_order=("contribution_margin", "mean"), on_time_pct=("on_time", "mean"),
        refund_rate_pct=("refund_amount", "sum")).reset_index())
    table["refund_rate_pct"] = 100 * table.refund_rate_pct / table.gmv
    table["on_time_pct"] = 100 * table.on_time_pct
    st.dataframe(table.round(2), width="stretch", hide_index=True)
    st.download_button("Download this table (CSV)", table.to_csv(index=False), "drilldown.csv")

# ------------------------------------------------------------ data quality --
with tab_dq:
    dq = read_csv("dq_log.csv")
    if dq is not None:
        st.subheader("Data issues found and fixed")
        st.dataframe(dq, width="stretch", hide_index=True)
    ans = ROOT / "outputs" / "answers.md"
    if ans.exists():
        with st.expander("The 12 business questions: answers and queries"):
            st.markdown(ans.read_text(encoding="utf-8"))
