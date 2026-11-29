"""Nigeria Macro Monitor — Streamlit dashboard.

Question: Is the naira stabilizing and is inflation coming down after the 2023
FX unification and the CBN's tightening cycle?

Data are refreshed by `python -m pipeline.refresh` (scheduled daily by GitHub
Actions, see .github/workflows/refresh.yml) and stored in ./data. The app reads
those files; the sidebar button runs the same refresh on demand.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
LAGOS = timezone(timedelta(hours=1))  # West Africa Time, no DST
REPO_URL = "https://github.com/asinugobi/nigeria-macro-dashboard"

# Dark-mode categorical slots (validated reference palette), fixed order.
C1, C2, C3, C4 = "#3987e5", "#d95926", "#199e70", "#c98500"
MUTED = "#8a8f9c"
GRID = "rgba(255,255,255,0.07)"

EVENTS = {
    "2023-06-14": "FX windows unified",
    "2025-01-01": "CPI rebased (2024=100)",
}

st.set_page_config(page_title="Nigeria Macro Monitor", page_icon="🇳🇬", layout="wide")


# ---------------------------------------------------------------------------
# data
# ---------------------------------------------------------------------------
@st.cache_data(show_spinner=False)
def load(name: str, _stamp: str) -> pd.DataFrame:
    return pd.read_csv(DATA / f"{name}.csv", parse_dates=["date"])


def load_meta() -> dict:
    return json.loads((DATA / "metadata.json").read_text())


def fmt_ts(iso: str) -> str:
    if not iso:
        return "—"
    t = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    return f"{t.astimezone(LAGOS):%d %b %Y, %H:%M} WAT ({t:%H:%M} UTC)"


def fmt_obs(date_str: str, freq: str) -> str:
    d = pd.Timestamp(date_str)
    if freq.startswith("Monthly"):
        return d.strftime("%b %Y")
    if freq.startswith("Annual"):
        return d.strftime("%Y")
    return d.strftime("%d %b %Y")


meta = load_meta()
stamp = meta["_run"]["last_run_utc"]
fx = load("fx", stamp)
infl = load("inflation", stamp)
rates = load("rates", stamp)
us = load("us_rates", stamp)
res = load("reserves", stamp)
oilp = load("oil_price", stamp)
oilq = load("oil_production", stamp)
prices = load("prices", stamp)
gdp = load("gdp", stamp)

# ---------------------------------------------------------------------------
# sidebar
# ---------------------------------------------------------------------------
with st.sidebar:
    st.header("Controls")
    start = st.date_input(
        "Sample start",
        value=datetime(2019, 1, 1),
        min_value=datetime(2010, 1, 1),
        max_value=datetime.today(),
        help="Charts and the real-exchange-rate base period start here. "
        "2019 shows the pre-COVID baseline, the multiple-window FX regime, "
        "the June-2023 unification and the 2024–26 tightening cycle.",
    )
    start = pd.Timestamp(start)
    show_events = st.toggle("Mark policy events", value=True)
    st.divider()
    st.subheader("Refresh")
    st.caption(
        "Data refresh automatically every day at 17:00 UTC (18:00 WAT) via GitHub Actions. "
        "You can also pull the sources now:"
    )
    if st.button("Fetch latest data now", use_container_width=True):
        from pipeline.refresh import main as run_refresh

        with st.spinner("Downloading from CBN, IMF and the U.S. Treasury…"):
            code = run_refresh()
        st.cache_data.clear()
        if code == 0:
            st.success("Refresh finished.")
        else:
            st.error("All sources failed — showing the last good data.")
        st.rerun()
    st.divider()
    st.markdown(f"[Source code & README]({REPO_URL})")


# ---------------------------------------------------------------------------
# derived series
# ---------------------------------------------------------------------------
def since(df: pd.DataFrame, s: pd.Timestamp = None) -> pd.DataFrame:
    return df[df["date"] >= (s if s is not None else start)]


fx_m = fx.set_index("date")["ngn_per_usd"].resample("MS").mean().rename("ngn_per_usd_avg")
fx_yoy = (fx_m.pct_change(12) * 100).rename("dep_12m")

rer = prices.set_index("date")[["cpi_nga_linked", "cpi_usa_imf"]].join(fx_m, how="inner").dropna()
rer["q"] = rer["ngn_per_usd_avg"] * rer["cpi_usa_imf"] / rer["cpi_nga_linked"]
base = rer.loc[rer.index >= start]
rer["rer_index"] = 100 * rer["q"] / base["q"].mean()
rer["nominal_index"] = 100 * rer["ngn_per_usd_avg"] / base["ngn_per_usd_avg"].mean()
rer = rer.reset_index()

r = rates.set_index("date").join(infl.set_index("date")["headline_yoy"], how="left")
r = r.join(us.set_index("date")["us_3m"], how="left")
r["real_mpr"] = r["mpr"] - r["headline_yoy"]
r["diff"] = r["ng_tbill"] - r["us_3m"]
# realized naira depreciation over the following 12 months (UIP comparison)
r = r.join(((fx_m.shift(-12) / fx_m - 1) * 100).rename("dep_fwd_12m"), how="left")
r = r.reset_index()


# ---------------------------------------------------------------------------
# chart helpers
# ---------------------------------------------------------------------------
def base_fig(height=330, yfmt=None, ytitle=None) -> go.Figure:
    fig = go.Figure()
    fig.update_layout(
        template="plotly_dark",
        height=height,
        margin=dict(l=10, r=10, t=36, b=10),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        hovermode="x unified",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0, bgcolor="rgba(0,0,0,0)"),
        font=dict(size=12),
    )
    fig.update_xaxes(showgrid=False, linecolor=GRID)
    fig.update_yaxes(gridcolor=GRID, zeroline=False, tickformat=yfmt, title=ytitle)
    return fig


def add_events(fig: go.Figure, lo: pd.Timestamp):
    if not show_events:
        return
    for i, (d, label) in enumerate(EVENTS.items()):
        t = pd.Timestamp(d)
        if t >= lo:
            fig.add_vline(x=t, line=dict(color=MUTED, width=1, dash="dot"))
            # stagger labels vertically and place them right of the line so they never collide
            fig.add_annotation(x=t, y=0.04 + 0.09 * i, yref="paper", text=" " + label, showarrow=False,
                               font=dict(size=10, color=MUTED), xanchor="left", yanchor="bottom",
                               bgcolor="rgba(10,12,16,0.7)")


def line(fig, x, y, name, color, width=2, dash=None, hover=".2f"):
    fig.add_trace(go.Scatter(x=x, y=y, name=name, mode="lines",
                             line=dict(color=color, width=width, dash=dash),
                             hovertemplate=f"%{{y:{hover}}}"))


def caption(key: str, extra: str = "", latest: str | None = None):
    m = meta[key]
    obs = latest or fmt_obs(m["latest_observation"], m["frequency"])
    st.caption(
        f"**Units:** {m['units']} · **Frequency:** {m['frequency']} · "
        f"**Latest observation:** {obs}  \n"
        f"**Source:** [{m['source']}]({m['source_page']})"
        + (f"  \n**Transformation:** {extra}" if extra else "")
    )


def card(title: str):
    c = st.container(border=True)
    c.markdown(f"##### {title}")
    return c


# ---------------------------------------------------------------------------
# header
# ---------------------------------------------------------------------------
st.title("🇳🇬 Nigeria Macro Monitor")
st.markdown(
    "**Question:** *Is the naira stabilizing and is inflation coming down after the June-2023 "
    "FX unification and the Central Bank of Nigeria's tightening cycle?*"
)

run = meta["_run"]
ok, tot = run["datasets_ok"], run["datasets_total"]
status_icon = "🟢" if ok == tot else ("🟠" if ok else "🔴")
last_success = max((meta[k].get("last_success_utc", "") for k in meta if not k.startswith("_")), default="")
s1, s2, s3 = st.columns([2, 2, 1.4])
s1.markdown(f"**Last successful data refresh**  \n{fmt_ts(last_success)}")
s2.markdown(f"**Last refresh attempt**  \n{fmt_ts(run['last_run_utc'])}")
s3.markdown(f"**Sources OK**  \n{status_icon} {ok} / {tot} datasets")
st.caption(
    "The refresh time is when the dashboard last pulled the sources. Each chart separately shows "
    "its **latest observation date** — the most recent period the source has published."
)

# KPI row ------------------------------------------------------------------
fx_last = fx.iloc[-1]
fx_1y = fx[fx["date"] <= fx_last["date"] - pd.DateOffset(years=1)].iloc[-1]
inf_last, inf_prev = infl.iloc[-1], infl.iloc[-2]
mpr_last = r.dropna(subset=["mpr"]).iloc[-1]
res_last = res.iloc[-1]
res_1y = res[res["date"] <= res_last["date"] - pd.DateOffset(years=1)].iloc[-1]
oil_last = oilp.iloc[-1]
rer_last = rer.iloc[-1]

k = st.columns(6)
k[0].metric(f"NGN per USD · {fx_last['date']:%d %b}", f"₦{fx_last['ngn_per_usd']:,.1f}",
            f"{(fx_last['ngn_per_usd'] / fx_1y['ngn_per_usd'] - 1) * 100:+.1f}% y/y",
            delta_color="inverse", help="Higher = weaker naira. Delta is change vs. one year earlier.")
k[1].metric(f"Headline inflation · {inf_last['date']:%b %Y}", f"{inf_last['headline_yoy']:.2f}%",
            f"{inf_last['headline_yoy'] - inf_prev['headline_yoy']:+.2f} pp m/m", delta_color="inverse")
k[2].metric(f"Monetary Policy Rate · {mpr_last['date']:%b %Y}", f"{mpr_last['mpr']:.2f}%")
k[3].metric("Real policy rate", f"{mpr_last['real_mpr']:+.2f}%",
            help="MPR minus headline y/y inflation, same month.")
k[4].metric(f"Gross reserves · {res_last['date']:%d %b}", f"${res_last['gross_usd_bn']:.1f} bn",
            f"{res_last['gross_usd_bn'] - res_1y['gross_usd_bn']:+.1f} bn y/y")
k[5].metric(f"Bonny Light · {oil_last['date']:%d %b}", f"${oil_last['bonny_light_usd']:.2f}")

tab_dash, tab_read, tab_src, tab_ver, tab_method = st.tabs(
    ["📈 Dashboard", "🧭 What the data say", "📚 Data & sources", "✅ Refresh & verification", "🧮 Method"]
)

# ---------------------------------------------------------------------------
# dashboard
# ---------------------------------------------------------------------------
with tab_dash:
    a, b = st.columns(2)

    with a, card("1 · Official exchange rate (NGN per USD)"):
        d = since(fx)
        fig = base_fig(yfmt=",.0f", ytitle="₦ per $")
        line(fig, d["date"], d["ngn_per_usd"], "NGN per USD (CBN central rate)", C1, hover=",.2f")
        add_events(fig, start)
        st.plotly_chart(fig, use_container_width=True)
        caption("fx", "Daily level as published; KPI delta and chart 4 use the monthly average of daily rates. "
                "Quotation: naira per 1 USD — a rise is a naira **depreciation**.")

    with b, card("2 · Consumer price inflation"):
        d = since(infl)
        fig = base_fig(yfmt=".0f", ytitle="% y/y")
        line(fig, d["date"], d["headline_yoy"], "Headline", C1)
        line(fig, d["date"], d["food_yoy"], "Food", C2)
        line(fig, d["date"], d["core_yoy"], "Core (ex farm produce & energy)", C3)
        add_events(fig, start)
        st.plotly_chart(fig, use_container_width=True)
        caption("inflation", "None — rates are as published by NBS (12-month % change in the CPI). "
                "January 2025 starts the rebased CPI (base 2024 = 100, new weights), which mechanically "
                "lowered measured inflation; compare levels across that line with care.")

    a, b = st.columns(2)
    with a, card("3 · Monetary policy rate and real policy rate"):
        d = since(r)
        fig = base_fig(yfmt=".0f", ytitle="% per annum")
        line(fig, d["date"], d["mpr"], "Monetary Policy Rate", C1)
        line(fig, d["date"], d["ng_tbill"], "Treasury bill rate", C2)
        line(fig, d["date"], d["real_mpr"], "Real MPR (MPR − headline inflation)", C3)
        fig.add_hline(y=0, line=dict(color=MUTED, width=1))
        add_events(fig, start)
        st.plotly_chart(fig, use_container_width=True)
        caption("rates", "Real MPR = MPR − headline y/y inflation of the same month (ex-post real rate). "
                "Positive = policy is restrictive in real terms.")

    with b, card("4 · Interest parity check: rate differential vs. realized depreciation"):
        d = since(r)
        fig = base_fig(yfmt=".0f", ytitle="% per annum")
        line(fig, d["date"], d["diff"], "NG T-bill − US 3-month Treasury", C1)
        line(fig, d["date"], d["dep_fwd_12m"], "Realized naira depreciation, next 12 months", C2)
        fig.add_hline(y=0, line=dict(color=MUTED, width=1))
        add_events(fig, start)
        full_scale = st.toggle("Show full scale", value=False, key="uip_scale",
                               help="The 2023 devaluations push realized depreciation above 200%; "
                                    "by default the axis is zoomed to −40…100% so the rest is readable.")
        top = d[["diff", "dep_fwd_12m"]].max().max()
        if not full_scale and top > 100:
            pk = d.loc[d["dep_fwd_12m"].idxmax()]
            fig.update_yaxes(range=[-40, 100])
            fig.add_annotation(x=pk["date"], y=100, text=f"peak {pk['dep_fwd_12m']:.0f}% ({pk['date']:%b %Y}) ↑",
                               showarrow=False, yanchor="top", font=dict(size=10, color=MUTED))
        st.plotly_chart(fig, use_container_width=True)
        last_dep = r.dropna(subset=["dep_fwd_12m"]).iloc[-1]["date"]
        caption("rates",
                "Uncovered interest parity says i(NGN) − i(USD) ≈ expected naira depreciation. "
                "Differential = CBN's monthly T-bill rate − monthly mean of the U.S. Treasury 3-month yield "
                f"([Treasury]({meta['us_rates']['source_page']}), latest "
                f"{pd.Timestamp(meta['us_rates']['latest_observation']):%b %Y}). "
                "Realized depreciation = (avg NGN/USD in month t+12 ÷ avg in month t − 1) × 100, so it "
                f"ends 12 months before the latest FX data (last point: {last_dep:%b %Y}). "
                "Points where the orange line is below blue = carry trade earned more than the depreciation.")

    a, b = st.columns(2)
    with a, card("5 · Real exchange rate vs. the U.S. (PPP view)"):
        d = since(rer)
        fig = base_fig(yfmt=".0f", ytitle=f"Index, avg {start:%b %Y}–{d['date'].max():%b %Y} = 100")
        line(fig, d["date"], d["rer_index"], "Real exchange rate index", C1)
        line(fig, d["date"], d["nominal_index"], "Nominal NGN/USD index", C2, dash="dot")
        fig.add_hline(y=100, line=dict(color=MUTED, width=1))
        add_events(fig, start)
        st.plotly_chart(fig, use_container_width=True)
        caption("prices",
                "q = S × P_US / P_NG, with S = monthly average NGN per USD (CBN), P = CPI (IMF). Indexed so the "
                "average over the selected sample = 100. **Above 100 = naira is cheaper in real terms than its "
                "sample average (real depreciation)**; falling = real appreciation, which happens when Nigerian "
                "inflation outpaces nominal depreciation. Nigeria's CPI is linked across the Jan-2025 rebasing "
                f"(link factor {meta['prices'].get('cpi_link_factor', 1):.5f}).",
                latest=f"{pd.Timestamp(meta['prices']['latest_observation']):%b %Y} (limited by IMF CPI release lag)")

    with b, card("6 · Gross external reserves"):
        d = since(res)
        fig = base_fig(yfmt=".0f", ytitle="US$ billion")
        fig.add_trace(go.Scatter(x=d["date"], y=d["gross_usd_bn"], name="Gross reserves", mode="lines",
                                 line=dict(color=C1, width=2), fill="tozeroy",
                                 fillcolor="rgba(57,135,229,0.12)", hovertemplate="$%{y:.2f} bn"))
        add_events(fig, start)
        st.plotly_chart(fig, use_container_width=True)
        caption("reserves", "Published value in U.S. dollars divided by 10⁹. No other transformation.")

    a, b = st.columns(2)
    with a, card("7 · Crude oil: Bonny Light price and output"):
        d = since(oilp)
        fig = base_fig(height=220, yfmt=".0f", ytitle="US$ per barrel")
        line(fig, d["date"], d["bonny_light_usd"], "Bonny Light price", C1, hover=".2f")
        add_events(fig, start)
        st.plotly_chart(fig, use_container_width=True)
        q = since(oilq)
        fig2 = base_fig(height=170, yfmt=".1f", ytitle="mbpd")
        fig2.add_trace(go.Bar(x=q["date"], y=q["production_mbpd"], name="Production (incl. condensates)",
                              marker=dict(color=C3, line=dict(width=0)), hovertemplate="%{y:.2f} mbpd"))
        fig2.update_layout(bargap=0.15, showlegend=True)
        st.plotly_chart(fig2, use_container_width=True)
        caption("oil_price", "None. Price is daily spot (USD/bbl); production is the monthly CBN series in "
                f"million barrels per day, latest {pd.Timestamp(meta['oil_production']['latest_observation']):%b %Y}. "
                "Oil is ~90% of exports, so price × volume drives FX supply.")

    with b, card("8 · Real GDP growth and current account balance"):
        d = gdp[gdp["date"] >= pd.Timestamp(min(start.year, 2015), 1, 1)]
        hist, proj = d[~d["is_projection"]], d[d["is_projection"]]
        fig = base_fig(height=220, yfmt=".0f", ytitle="% change")
        fig.add_trace(go.Bar(x=hist["year"], y=hist["real_gdp_growth"], name="Real GDP growth",
                             marker=dict(color=C1), hovertemplate="%{y:.2f}%"))
        fig.add_trace(go.Bar(x=proj["year"], y=proj["real_gdp_growth"], name="IMF projection",
                             marker=dict(color="rgba(57,135,229,0.25)", line=dict(color=C1, width=1),
                                         pattern=dict(shape="/", fgcolor=C1)), hovertemplate="%{y:.2f}%"))
        fig.update_layout(barmode="overlay", bargap=0.2, hovermode="x")
        fig.add_hline(y=0, line=dict(color=MUTED, width=1))
        st.plotly_chart(fig, use_container_width=True)
        fig2 = base_fig(height=170, yfmt=".0f", ytitle="% of GDP")
        fig2.add_trace(go.Bar(x=hist["year"], y=hist["current_account_pct_gdp"], name="Current account",
                              marker=dict(color=C3), hovertemplate="%{y:.2f}%"))
        fig2.add_trace(go.Bar(x=proj["year"], y=proj["current_account_pct_gdp"], name="IMF projection",
                              marker=dict(color="rgba(25,158,112,0.25)", line=dict(color=C3, width=1),
                                          pattern=dict(shape="/", fgcolor=C3)), hovertemplate="%{y:.2f}%"))
        fig2.update_layout(barmode="overlay", bargap=0.2, hovermode="x")
        fig2.add_hline(y=0, line=dict(color=MUTED, width=1))
        st.plotly_chart(fig2, use_container_width=True)
        caption("gdp", "None. Annual % change in GDP at constant prices and current-account balance as % of GDP "
                f"from the IMF WEO; years ≥ {pd.Timestamp.today().year} are IMF estimates/projections (hatched).",
                latest=f"{pd.Timestamp(meta['gdp']['latest_observation']):%Y} (actual); WEO projections to "
                       f"{int(gdp['year'].max())}")

# ---------------------------------------------------------------------------
# interpretation (computed from the data so it updates with each refresh)
# ---------------------------------------------------------------------------
with tab_read:
    unif = fx[fx["date"] >= "2023-06-14"].iloc[0]
    pre = fx[fx["date"] < "2023-06-14"].iloc[-1]
    vol = fx.set_index("date")["ngn_per_usd"].pct_change().mul(100)
    vol_recent = vol[vol.index >= fx_last["date"] - pd.DateOffset(months=6)].std() * (252 ** 0.5)
    vol_2024 = vol["2024"].std() * (252 ** 0.5)
    peak = infl[infl["date"] >= "2023-01-01"].sort_values("headline_yoy").iloc[-1]
    six = infl.iloc[-7]
    rer_peak = rer.loc[rer["rer_index"].idxmax()]

    st.subheader("Is the naira stabilizing?")
    st.markdown(
        f"""
- **Level.** The naira went from ₦{pre['ngn_per_usd']:,.0f}/$ on {pre['date']:%d %b %Y} (before unification) to
  ₦{fx_last['ngn_per_usd']:,.0f}/$ on {fx_last['date']:%d %b %Y} — a cumulative
  {(fx_last['ngn_per_usd'] / pre['ngn_per_usd'] - 1) * 100:,.0f}% rise in naira per dollar. Over the last year it moved
  **{(fx_last['ngn_per_usd'] / fx_1y['ngn_per_usd'] - 1) * 100:+.1f}%**.
- **Volatility.** Annualized volatility of daily changes over the last 6 months is **{vol_recent:.1f}%**, versus
  {vol_2024:.1f}% in calendar 2024.
- **Real terms.** The real exchange rate index peaked at {rer_peak['rer_index']:.0f} in {rer_peak['date']:%b %Y}
  and is now {rer_last['rer_index']:.0f} ({rer_last['date']:%b %Y}). A falling index with a flat nominal rate means
  Nigerian inflation is eroding the competitiveness gained from the devaluations (PPP pulling back).
- **Buffers.** Gross reserves are **${res_last['gross_usd_bn']:.1f} bn**, {res_last['gross_usd_bn'] - res_1y['gross_usd_bn']:+.1f} bn
  versus a year earlier, which gives the CBN room to smooth FX moves.
"""
    )
    st.subheader("Is inflation coming down?")
    st.markdown(
        f"""
- Headline inflation peaked at **{peak['headline_yoy']:.1f}%** in {peak['date']:%b %Y} (old CPI base) and is
  **{inf_last['headline_yoy']:.2f}%** in {inf_last['date']:%b %Y}, versus {six['headline_yoy']:.2f}% six months earlier.
  Food inflation is {inf_last['food_yoy']:.1f}% and core {inf_last['core_yoy']:.1f}%.
- The MPR is **{mpr_last['mpr']:.2f}%**, so the ex-post real policy rate is **{mpr_last['real_mpr']:+.2f}%**
  ({'restrictive' if mpr_last['real_mpr'] > 0 else 'still negative'}).
- Part of the 2025 drop is a **statistical break**: the January-2025 CPI rebasing cut measured inflation by roughly
  7 pp in one month. The trend since then is the cleaner signal.
"""
    )
    st.info(
        "These bullet points are generated from the latest data on every refresh, so the numbers stay current. "
        "The interpretation (e.g. 'restrictive') follows simple rules stated in the Method tab."
    )

# ---------------------------------------------------------------------------
# sources
# ---------------------------------------------------------------------------
with tab_src:
    rows = []
    for key in ["fx", "inflation", "rates", "us_rates", "prices", "reserves", "oil_price", "oil_production", "gdp"]:
        m = meta[key]
        rows.append({
            "Dataset": m["title"], "Units": m["units"], "Frequency": m["frequency"],
            "Latest observation": fmt_obs(m["latest_observation"], m["frequency"]),
            "Last successful refresh": fmt_ts(m.get("last_success_utc", "")),
            "Source": m["source"], "Source page": m["source_page"], "API endpoint": m["api"],
        })
    st.dataframe(pd.DataFrame(rows), hide_index=True, use_container_width=True,
                 column_config={"Source page": st.column_config.LinkColumn(),
                                "API endpoint": st.column_config.TextColumn(width="medium")})
    st.markdown(
        "**Exchange-rate convention.** All nominal rates are quoted as **naira per U.S. dollar** "
        "(price of one dollar in naira). An increase is a naira depreciation. The real exchange rate is "
        "defined the same way (USD basket priced in NGN basket units), so an increase is a real depreciation."
    )
    st.subheader("Download")
    names = {"fx": fx, "inflation": infl, "rates": rates, "us_rates": us, "reserves": res, "oil_price": oilp,
             "oil_production": oilq, "prices": prices, "gdp": gdp}
    cols = st.columns(4)
    for i, (n, df) in enumerate(names.items()):
        cols[i % 4].download_button(f"{n}.csv", df.to_csv(index=False).encode(), f"nigeria_{n}.csv",
                                    "text/csv", use_container_width=True)
    derived = rer.merge(r, on="date", how="outer")
    st.download_button("Derived series (RER, real MPR, parity).csv", derived.to_csv(index=False).encode(),
                       "nigeria_derived.csv", "text/csv")

# ---------------------------------------------------------------------------
# refresh log & verification
# ---------------------------------------------------------------------------
with tab_ver:
    st.subheader("Refresh status by dataset")
    stat = pd.DataFrame([
        {"Dataset": k, "Last attempt": fmt_ts(v["last_attempt_utc"]), "Status": v["last_status"],
         "Detail": v["last_detail"], "Last successful refresh": fmt_ts(v.get("last_success_utc", "")),
         "Latest observation": v.get("latest_observation", ""), "Rows": v.get("rows", 0)}
        for k, v in meta.items() if not k.startswith("_")
    ])
    st.dataframe(stat, hide_index=True, use_container_width=True)
    st.caption("“no new data at source” = the refresh succeeded but the source had not published anything new; "
               "values are unchanged, which still counts as a successful refresh.")

    st.subheader("Refresh log (most recent 60 entries)")
    log = pd.read_csv(DATA / "refresh_log.csv")
    st.dataframe(log.tail(60).iloc[::-1], hide_index=True, use_container_width=True)

    vpath = ROOT / "verification" / "verification_results.csv"
    if vpath.exists():
        st.subheader("Spot checks against the original sources")
        st.dataframe(pd.read_csv(vpath), hide_index=True, use_container_width=True)
        st.caption("Produced by `python -m verification.verify`, which re-downloads one observation per series "
                   "directly from the source (independently of the pipeline code path) and compares it with the "
                   "value shown on the dashboard. Manual checks with screenshots are in WRITEUP.md.")

# ---------------------------------------------------------------------------
# method
# ---------------------------------------------------------------------------
with tab_method:
    st.markdown(
        r"""
**Why these indicators (FINC-470 framework).** The question is about the price of the naira and the price of goods,
so the dashboard follows the international-finance links covered in class:

| Link | Indicator(s) |
|---|---|
| Nominal exchange rate and its drivers | 1 NGN/USD, 6 reserves, 7 oil, 8 current account |
| Purchasing power parity / real exchange rate | 5 RER index (uses 1 and CPI) |
| Fisher effect and real interest rates | 3 MPR, T-bill, real MPR (uses 2) |
| Uncovered interest parity / carry | 4 rate differential vs. realized depreciation |
| Inflation and growth | 2 inflation, 8 real GDP growth |

**Formulas**

- 12-month depreciation: $100 \times (S_t / S_{t-12} - 1)$ on monthly averages of daily NGN/USD.
- Real exchange rate: $q_t = S_t \, P^{US}_t / P^{NG}_t$; index $= 100\, q_t / \bar q$ over the selected sample.
- Real policy rate (ex post): $r_t = MPR_t - \pi_t$, with $\pi_t$ = headline y/y inflation.
- UIP comparison: $i^{NG}_t - i^{US}_t$ versus $100 \times (S_{t+12}/S_t - 1)$.
- Nigeria CPI link across the Jan-2025 rebasing: $P(\text{Jan25}) = P(\text{Jan24}) (1 + \pi_{\text{Jan25}})$, later months scaled by the same factor.

**Sample period.** Data are stored from 2010; the default view starts in January 2019 so the chart shows the
multiple-window FX regime, the June-2023 unification and the 2024–26 tightening cycle with a few years of context.
The RER base period follows the sample selector.

**Refresh.** A GitHub Actions workflow runs `python -m pipeline.refresh` daily at 17:00 UTC. Each dataset is
downloaded, checked (non-empty, values in a plausible range, no duplicate dates, no large drop in rows) and only
then saved. If a source fails, the previous file is kept and the failure is logged, so the dashboard never shows
a broken series and the *last successful refresh* time stays truthful.
"""
    )
