"""Zippto Night Owl dashboard (M5).

    streamlit run app.py

Reads the cleaned data written by src/run_pipeline.py and the experiment
tables written by src/experiment.py.

Speed: only the columns the dashboard needs are loaded (as categories /
float32), everything is cached, and only the selected section is drawn
(st.tabs would compute every tab on every click).
"""
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.io as pio
import streamlit as st

ROOT = Path(__file__).resolve().parent
st.set_page_config(page_title="Zippto Night Owl", page_icon="🦉", layout="wide")

INK, GREEN, RED, MUTED = "#151515", "#2CD62C", "#F0524E", "#8A8F8A"
NIGHT, DAY = INK, GREEN                     # night = ink black, day = green
COLORS = {"Night": NIGHT, "Day": DAY, "free_delivery": INK, "control": "#B9BEB9"}

# light "card" look (inspired by the Orca dashboard on Dribbble): teal frame, soft grey canvas,
# white rounded cards, black + green accents, Urbanist font
pio.templates["orca"] = pio.templates["plotly_white"]
pio.templates["orca"].layout.update(
    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", barcornerradius=8,
    font=dict(family="Urbanist, sans-serif", color=INK, size=13),
    margin=dict(l=10, r=10, t=10, b=10), height=300,
    legend=dict(orientation="h", y=1.12, x=0, title_text=""),
    xaxis=dict(gridcolor="#EEEFEC", zeroline=False), yaxis=dict(gridcolor="#EEEFEC", zeroline=False))
pio.templates.default = "orca"

st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Urbanist:wght@400;500;600;700;800&display=swap');
html, body, .stApp, .stApp * {font-family: 'Urbanist', sans-serif;}
.stApp {background: #8FA7A9;}
[data-testid="stHeader"] {background: transparent;}
[data-testid="stMainBlockContainer"] {background: #F3F4F2; border-radius: 36px; margin: 18px 18px 18px 0;
    padding: 2.2rem 2.4rem 2.6rem; max-width: none;}
[data-testid="stSidebar"] {background: #FFFFFF; border-right: none;}
[class*="st-key-card"] {background: #FFFFFF; border-radius: 24px; padding: 18px 20px 14px;}
.card-title {font-weight: 700; font-size: 1.05rem; margin: 0 0 4px;}
.card-sub {color: #8A8F8A; font-size: .85rem; margin-top: -2px;}
.kpi {background:#FFFFFF; border-radius:24px; padding:18px 20px; height:100%;}
.kpi .icon {width:40px;height:40px;border-radius:50%;background:#2CD62C;display:inline-flex;align-items:center;
    justify-content:center;font-weight:800;color:#151515;margin-right:10px;}
.kpi .label {font-weight:600;font-size:.95rem;}
.kpi .value {font-size:1.9rem;font-weight:700;margin-top:18px;letter-spacing:-.5px;}
.chip {display:inline-block;border-radius:999px;padding:2px 10px;font-size:.78rem;font-weight:700;margin-top:12px;}
.chip.good {background:#DDF8DD;color:#139A13;} .chip.bad {background:#FFE5E4;color:#D23A36;}
.chip.neutral {background:#EEEFEC;color:#555;}
.row {display:flex;align-items:center;justify-content:space-between;padding:10px 0;border-bottom:1px solid #F0F1EE;}
.row:last-child {border-bottom:none;}
.avatar {width:38px;height:38px;border-radius:50%;background:#151515;color:#fff;display:inline-flex;
    align-items:center;justify-content:center;font-weight:700;margin-right:12px;}
.verdict {background:#151515;color:#F3F4F2;border-radius:24px;padding:20px 24px;margin-top:6px;line-height:1.6;}
.verdict b {color:#2CD62C;}
.brand {display:flex;align-items:center;gap:10px;font-weight:800;font-size:1.25rem;margin-bottom:6px;}
.brand .logo {width:36px;height:36px;border-radius:50%;background:conic-gradient(#2CD62C 0 25%,#151515 0 50%,#2CD62C 0 75%,#151515 0);}
.pill {display:inline-block;background:#FFFFFF;border-radius:999px;padding:6px 14px;font-weight:600;font-size:.9rem;}
</style>""", unsafe_allow_html=True)

COLUMNS = ["order_id", "customer_id", "store_id", "city", "hour_ist", "is_night", "since_launch",
           "week", "hour_band", "experiment_group", "gmv", "discount", "net_revenue", "rider_cost",
           "packaging_cost", "store_cost_alloc", "contribution_margin", "on_time", "refund_amount"]


@st.cache_data(show_spinner="Loading 317k orders…")
def load() -> pd.DataFrame:
    o = pd.read_parquet(ROOT / "data/clean/orders_clean.parquet", columns=COLUMNS)
    o["experiment_group"] = o.experiment_group.fillna("not assigned")
    o["refund_amount"] = o.refund_amount.fillna(0)
    o["period"] = o.is_night.map({True: "Night", False: "Day"})
    for c in ["customer_id", "store_id", "city", "hour_band", "experiment_group", "period"]:
        o[c] = o[c].astype("category")
    for c in ["gmv", "discount", "net_revenue", "rider_cost", "packaging_cost", "store_cost_alloc",
              "contribution_margin", "refund_amount"]:
        o[c] = o[c].astype("float32")
    return o


@st.cache_data
def read_csv(name: str):
    p = ROOT / "outputs" / name
    return pd.read_csv(p) if p.exists() else None


@st.cache_data
def read_text(name: str):
    p = ROOT / "outputs" / name
    return p.read_text(encoding="utf-8") if p.exists() else None


def by(df, keys, **aggs):
    return df.groupby(keys, observed=True).agg(**aggs).reset_index()


orders = load()

# ------------------------------------------------------------------ filters --
st.sidebar.markdown('<div class="brand"><span class="logo"></span>Zippto Night Owl</div>', unsafe_allow_html=True)
st.sidebar.caption("Filters · leave one empty to include everything")
all_cities = sorted(orders.city.cat.categories)
cities = st.sidebar.multiselect("City", all_cities, placeholder="All cities")
all_bands = sorted(orders.hour_band.cat.categories)
bands = st.sidebar.multiselect("Hour band", all_bands, placeholder="All hour bands")
weeks = st.sidebar.slider("Week (1 = 3 Aug · launch = week 9)", 1, int(orders.week.max()), (9, int(orders.week.max())))
all_groups = sorted(orders.experiment_group.cat.categories)
groups = st.sidebar.multiselect("Experiment group", all_groups, placeholder="All groups")
st.sidebar.caption("Cleaned, delivered orders · IST · Night = 00:00–04:00")


@st.cache_data
def apply_filters(cities, bands, weeks, groups):
    o = orders
    return o[o.city.isin(cities or all_cities) & o.hour_band.isin(bands or all_bands) & o.week.between(*weeks)
             & o.experiment_group.isin(groups or all_groups)]


f = apply_filters(tuple(cities), tuple(bands), weeks, tuple(groups))


def card(title, fig=None, sub=None, key=None):
    """White rounded card with a title, optionally holding a plotly chart; returns the container."""
    box = st.container(key=f"card_{key or title}")
    box.markdown(f'<div class="card-title">{title}</div>' + (f'<div class="card-sub">{sub}</div>' if sub else ""),
                 unsafe_allow_html=True)
    if fig is not None:
        fig.update_layout(legend_title_text="", height=330, margin=dict(l=10, r=10, t=30, b=10))
        box.plotly_chart(fig, width="stretch", theme=None, config={"displayModeBar": False})
    return box


def launch_line(fig):
    if weeks[0] < 9 <= weeks[1]:
        fig.add_vline(x=8.5, line_dash="dot", line_color=MUTED, annotation_text="night launch",
                      annotation_position="top left")
    return fig


# ------------------------------------------------------------------- header --
h1, h2 = st.columns([3, 1])
h1.markdown('<div style="font-size:2rem;font-weight:800;line-height:1.1">Night Owl Insights</div>'
            '<div style="color:#5d625d;margin-top:4px">Do midnight-to-4 AM deliveries pay off?</div>',
            unsafe_allow_html=True)
h2.markdown(f'<div style="text-align:right;margin-top:8px"><span class="pill">📅 Weeks {weeks[0]}–{weeks[1]}</span></div>',
            unsafe_allow_html=True)
section = st.segmented_control("Section", ["Overview", "Unit economics", "Experiment", "Drill-down",
                                           "Data quality & answers"], default="Overview", key="section",
                               label_visibility="collapsed") or "Overview"
st.write("")
if f.empty:
    st.warning("No orders match these filters.")
    st.stop()


def kpi(icon, label, value, chip_text, tone):
    return (f'<div class="kpi"><div style="display:flex;align-items:center"><span class="icon">{icon}</span>'
            f'<span class="label">{label}</span></div><div class="value">{value}</div>'
            f'<span class="chip {tone}">{chip_text}</span></div>')


# ----------------------------------------------------------------- overview --
if section == "Overview":
    n, d = f[f.is_night], f[~f.is_night]
    cust = f.groupby("customer_id", observed=True).size()
    left, right = st.columns([2.3, 1], gap="medium")
    with left:
        def night_vs_day(fn, fmt, higher_is_better=True):
            if n.empty or d.empty:
                return "night only" if d.empty else "no night orders", "neutral"
            a, b = fn(n), fn(d)
            good = (a >= b) == higher_is_better
            return f"night {fmt(a)} · day {fmt(b)}", "good" if good else "bad"
        cards = [
            ("#", "Orders", f"{len(f):,}", (f"night share {100 * len(n) / len(f):.1f}%", "neutral")),
            ("₹", "GMV", f"₹{f.gmv.sum() / 1e6:,.2f}M", night_vs_day(lambda x: x.gmv.sum() / 1e6, lambda v: f"₹{v:,.1f}M")),
            ("∅", "Avg order value", f"₹{f.gmv.mean():,.0f}", night_vs_day(lambda x: x.gmv.mean(), lambda v: f"₹{v:,.0f}")),
            ("±", "Margin / order", f"₹{f.contribution_margin.mean():,.2f}",
             night_vs_day(lambda x: x.contribution_margin.mean(), lambda v: f"{'−' if v < 0 else ''}₹{abs(v):,.1f}")),
            ("↻", "Repeat rate", f"{100 * (cust >= 2).mean():.1f}%", ("customers with 2+ orders", "neutral")),
            ("⏱", "On-time", f"{100 * f.on_time.mean():.1f}%",
             night_vs_day(lambda x: 100 * x.on_time.mean(), lambda v: f"{v:.0f}%")),
        ]
        for row in (cards[:3], cards[3:]):
            cols = st.columns(3, gap="small")
            for c, (icon, label, value, (chip, tone)) in zip(cols, row):
                c.markdown(kpi(icon, label, value, chip, tone), unsafe_allow_html=True)
            st.write("")
    with right:
        sn = by(f[f.is_night & f.since_launch], "city", orders=("order_id", "count"), stores=("store_id", "nunique"),
                nights=("week", "nunique"))
        rows = ""
        for r in sn.sort_values("orders", ascending=False).itertuples():
            per = r.orders / (r.stores * r.nights * 7)
            keep = per >= 37
            rows += (f'<div class="row"><div style="display:flex;align-items:center"><span class="avatar">{r.city[0]}</span>'
                     f'<div><div style="font-weight:700">{r.city}</div><div class="card-sub">{per:.1f} night orders / store-night</div></div></div>'
                     f'<span class="chip {"good" if keep else "bad"}" style="margin-top:0">{"Keep" if keep else "Pause"}</span></div>')
        box = card("City scorecard", sub="Break-even ≈ 37 orders per store-night", key="cities")
        box.markdown(rows or '<div class="card-sub">No night orders since launch in this filter.</div>',
                     unsafe_allow_html=True)

    wk = by(f, ["week", "period"], orders=("order_id", "count"), margin=("contribution_margin", "mean"),
            on_time=("on_time", "mean"))
    wk["on_time_pct"] = 100 * wk.on_time
    c1, c2 = st.columns(2, gap="medium")
    with c1:
        card("Orders per week", launch_line(px.line(wk, x="week", y="orders", color="period", markers=True,
                                                    color_discrete_map=COLORS, labels={"orders": "orders"})))
    with c2:
        fig = px.line(wk, x="week", y="margin", color="period", markers=True, color_discrete_map=COLORS)
        fig.add_hline(y=0, line_color=RED, line_width=1.5)
        card("Contribution margin per order (₹)", launch_line(fig), sub="Below the red line = losing money")
    c3, c4 = st.columns(2, gap="medium")
    with c3:
        card("GMV by city", px.bar(by(f, ["city", "period"], gmv=("gmv", "sum")), x="city", y="gmv", color="period",
                                   color_discrete_map=COLORS, labels={"gmv": "GMV (₹)", "city": ""}))
    with c4:
        card("On-time % per week", launch_line(px.line(wk, x="week", y="on_time_pct", color="period", markers=True,
                                                       color_discrete_map=COLORS, labels={"on_time_pct": "on-time %"})))
    st.markdown('<div class="verdict"><span style="font-weight:800;font-size:1.05rem">Verdict</span><br>'
                'Not as they run today. Night orders lose <b>₹21.52</b> each (day orders make <b>+₹97</b>). '
                'Keep nights in <b>Bengaluru</b> and <b>Mumbai</b> with the ₹25 fee back, pause <b>Gurugram</b> and '
                '<b>Hyderabad</b>, and end free night delivery: its +15% lift faded to <b>0%</b> by week 16.</div>',
                unsafe_allow_html=True)
    st.caption("Margin = 22% × (GMV − discount) + delivery fee − rider − ₹7 packaging − night store cost "
               "(₹2,300 per store per night, spread over that night's orders).")

# ----------------------------------------------------------- unit economics --
elif section == "Unit economics":
    build = by(f, "period", orders=("order_id", "count"), gmv=("gmv", "mean"), discount=("discount", "mean"),
               net_revenue=("net_revenue", "mean"), rider=("rider_cost", "mean"),
               packaging=("packaging_cost", "mean"), store=("store_cost_alloc", "mean"),
               margin=("contribution_margin", "mean")).set_index("period").round(2)
    c1, c2 = st.columns([1.1, 1], gap="medium")
    with c1:
        if "Night" in build.index:
            nb = build.loc["Night"]
            wf = pd.DataFrame({"step": ["Net revenue", "Rider", "Packaging", "Night store", "Margin"],
                               "value": [nb.net_revenue, -nb.rider, -nb.packaging, -nb.store, nb.margin]})
            fig = px.bar(wf, x="step", y="value", text_auto=".1f", color=wf.value > 0,
                         color_discrete_map={True: GREEN, False: RED})
            fig.update_layout(showlegend=False, xaxis_title=None, yaxis_title="₹ per order")
            card("A night order, step by step (₹)", fig, sub="Where the money goes after the 22% commission")
        else:
            card("A night order, step by step (₹)", sub="No night orders in this filter.")
    with c2:
        box = card("From GMV to contribution margin", sub="Average per order, ₹", key="build")
        box.dataframe(build.T.rename_axis("per order"), width="stretch")
    heat = by(f, ["hour_band", "city"], margin=("contribution_margin", "mean"))
    heat["margin"] = heat.margin.round(1)
    c3, c4 = st.columns(2, gap="medium")
    with c3:
        fig = px.density_heatmap(heat, x="city", y="hour_band", z="margin", histfunc="avg", text_auto=True,
                                 color_continuous_scale=[[0, RED], [0.5, "#F7F7F5"], [1, GREEN]],
                                 color_continuous_midpoint=0, labels={"margin": "₹/order"})
        fig.update_layout(xaxis_title=None, yaxis_title=None)
        card("Margin per order by hour band and city (₹)", fig)
    with c4:
        sn = by(f[f.is_night & f.since_launch], "city", orders=("order_id", "count"), stores=("store_id", "nunique"),
                nights=("week", "nunique"))
        if sn.empty:
            card("Night orders per store-night", sub="No night orders since launch in this filter.")
        else:
            sn["per_store_night"] = (sn.orders / (sn.stores * sn.nights * 7)).round(1)
            fig = px.bar(sn, x="city", y="per_store_night", text_auto=True,
                         color=sn.per_store_night >= 37, color_discrete_map={True: GREEN, False: INK})
            fig.add_hline(y=37, line_dash="dot", line_color=RED, annotation_text="break-even ≈ 37")
            fig.update_layout(showlegend=False, xaxis_title=None, yaxis_title="orders")
            card("Night orders per store-night", fig, sub="Green = above break-even")

# --------------------------------------------------------------- experiment --
elif section == "Experiment":
    eff, bal, wkl = read_csv("experiment_effects.csv"), read_csv("experiment_balance.csv"), read_csv("experiment_weekly_lift.csv")
    if eff is None:
        st.info("Run `python src/experiment.py` to generate the experiment tables.")
    else:
        c1, c2 = st.columns(2, gap="medium")
        with c1:
            fig = px.bar(wkl, x="week", y="lift_pct", text_auto=".1f", color=wkl.lift_pct > 0,
                         color_discrete_map={True: GREEN, False: RED})
            fig.add_hline(y=0, line_color=MUTED, line_width=1)
            fig.update_layout(showlegend=False, yaxis_title="lift %")
            card("Free delivery lift by week (%)", fig, sub="Extra night orders per user vs control: the novelty fades")
        with c2:
            live = by(f[f.is_night & f.since_launch & f.experiment_group.isin(["free_delivery", "control"])],
                      ["week", "experiment_group"], orders=("order_id", "count"))
            if live.empty:
                card("Night orders per week by group", sub="No experiment orders in this filter.")
            else:
                card("Night orders per week by group",
                     px.line(live, x="week", y="orders", color="experiment_group", markers=True,
                             color_discrete_map=COLORS), sub="Uses the current filters")
        view = eff.copy()
        view["p_value"] = view.p_value.map(lambda p: "<0.001" if p < 0.001 else f"{p:.3f}")
        box = card("Effects since launch", sub="Per assigned user unless stated · 95% CI · randomised 50/50 on 28 Sep",
                   key="effects")
        box.dataframe(view.round(3), width="stretch", hide_index=True)
        box = card("Randomisation checks", sub="Did the two groups start out alike?", key="balance")
        box.dataframe(bal.round(4), width="stretch", hide_index=True)

# --------------------------------------------------------------- drill-down --
elif section == "Drill-down":
    box = card("Drill-down", sub="Break the filtered orders down any way you like", key="drill")
    c1, c2 = box.columns(2)
    level = c1.radio("Break down by", ["city", "store_id", "hour_ist", "week", "experiment_group"], horizontal=True)
    pick = c2.selectbox("Focus on one city", ["All"] + sorted(f.city.unique().tolist()))
    d = f if pick == "All" else f[f.city == pick]
    t = by(d, [level, "period"], orders=("order_id", "count"), gmv=("gmv", "sum"), aov=("gmv", "mean"),
           margin_per_order=("contribution_margin", "mean"), on_time=("on_time", "mean"),
           refunds=("refund_amount", "sum"))
    t["on_time_pct"] = 100 * t.pop("on_time")
    t["refund_rate_pct"] = 100 * t.pop("refunds") / t.gmv
    box.dataframe(t.round(2), width="stretch", hide_index=True)
    box.download_button("Download this table (CSV)", t.to_csv(index=False), "drilldown.csv")

# ------------------------------------------------------------- data quality --
else:
    dq = read_csv("dq_log.csv")
    if dq is not None:
        box = card("Data issues found and fixed", sub="Every cleaning step and how many rows it touched", key="dq")
        box.dataframe(dq, width="stretch", hide_index=True)
    ans = read_text("answers.md")
    if ans:
        box = card("The 12 business questions", sub="Answers and the SQL behind them", key="answers")
        with box.expander("Show answers", expanded=False):
            st.markdown(ans)
