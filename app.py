import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from datetime import datetime, timezone
from smc_engine import analyse_smc, add_smc_overlays, market_summary
from trade_journal import init_db, add_trade, load_trades, close_trade, delete_trade

st.set_page_config(page_title="XAU/USD SMC Trading Desk", page_icon="🥇", layout="wide")
st.title("🥇 XAU/USD · Smart Money Concepts Trading Desk")
st.caption("Independent gold-analysis workspace | 4H bias → 1H setup → 15M entry")

st.info(
    "Research and paper-trading tool only. Yahoo Finance XAUUSD=X data can be delayed, incomplete, "
    "or unavailable; it is not an executable broker quote. Verify every level with your broker."
)

@st.cache_data(ttl=180)
def fetch_data(interval: str, period: str):
    import yfinance as yf
    ticker = yf.Ticker("XAUUSD=X")
    df = ticker.history(period=period, interval=interval, auto_adjust=False)
    if df is None or df.empty:
        return pd.DataFrame()
    df = df.rename(columns={c: c.title() for c in df.columns})
    df.index = pd.to_datetime(df.index)
    if df.index.tz is None:
        df.index = df.index.tz_localize("UTC")
    else:
        df.index = df.index.tz_convert("UTC")
    keep = [c for c in ["Open", "High", "Low", "Close", "Volume"] if c in df.columns]
    return df[keep].dropna(subset=["Open", "High", "Low", "Close"])

def resample_4h(df):
    if df.empty:
        return df
    out = df.resample("4h").agg({"Open":"first","High":"max","Low":"min","Close":"last","Volume":"sum"}).dropna()
    return out

def show_price(value):
    return "—" if pd.isna(value) else f"${value:,.2f}"

init_db()

with st.sidebar:
    st.header("Market data")
    source = st.selectbox("Data source", ["Yahoo Finance · XAUUSD=X"])
    st.caption("Indicative spot-gold reference data; check feed quality and broker spread.")
    period = st.selectbox("History", ["60d", "180d", "1y", "2y"], index=2)
    st.caption("15-minute history is limited by the provider.")
    refresh = st.button("↻ Refresh data", use_container_width=True)
    if refresh:
        st.cache_data.clear()

@st.cache_data(ttl=180)
def load_all(period):
    d15 = fetch_data("15m", "60d" if period in ["180d","1y","2y"] else "60d")
    d1h = fetch_data("1h", period if period in ["60d","180d"] else "730d")
    d1d = fetch_data("1d", period)
    d4h = resample_4h(d1h)
    return d15, d1h, d4h, d1d

try:
    d15, d1h, d4h, d1d = load_all(period)
except Exception as exc:
    st.error(f"Could not retrieve market data: {exc}")
    st.stop()

if d15.empty or d1h.empty or d4h.empty:
    st.error("Market data is unavailable from the selected source. Try refreshing later or use another data provider.")
    st.stop()

bias = analyse_smc(d4h)
setup = analyse_smc(d1h)
entry = analyse_smc(d15)
last = float(d15["Close"].iloc[-1])
summary = market_summary(bias, setup, entry)

m1, m2, m3, m4 = st.columns(4)
m1.metric("Latest 15M close", show_price(last))
m2.metric("4H directional bias", bias["bias"])
m3.metric("1H structure", setup["structure"])
m4.metric("15M entry context", entry["signal"])

tabs = st.tabs(["SMC Overview", "Multi-timeframe charts", "Position sizing", "Paper journal", "Methodology"])

with tabs[0]:
    st.subheader("Top-down SMC assessment")
    c1, c2, c3 = st.columns(3)
    for col, name, result in [(c1,"4H · Bias",bias),(c2,"1H · Setup",setup),(c3,"15M · Entry",entry)]:
        with col:
            st.markdown(f"**{name}**")
            st.metric("Bias", result["bias"])
            st.write(f"**Structure:** {result['structure']}")
            st.write(f"**Latest event:** {result['last_event']}")
            st.write(f"**Liquidity:** {result['liquidity_event']}")
            st.write(f"**FVG:** {result['active_fvg']}")
            st.write(f"**Order block:** {result['active_order_block']}")
    st.divider()
    st.subheader("Setup checklist")
    checks = [
        ("4H directional context is defined", bias["bias"] in ["Bullish","Bearish"]),
        ("1H structure has a directional break", setup["structure"] in ["Bullish BOS","Bearish BOS","Bullish CHoCH","Bearish CHoCH"]),
        ("15M has a recent liquidity sweep", entry["sweep_recent"]),
        ("15M has a displacement/FVG context", entry["fvg_recent"]),
        ("15M aligns with 4H bias", bias["bias"] == entry["bias"] and bias["bias"] in ["Bullish","Bearish"]),
    ]
    for label, ok in checks:
        st.write(("✅ " if ok else "⬜ ") + label)
    passed = sum(x[1] for x in checks)
    st.metric("Rule checklist", f"{passed}/5")
    st.caption("This is a transparent rule checklist, not a predictive probability or a promise of institutional order-flow detection.")

with tabs[1]:
    timeframe = st.radio("Chart timeframe", ["15M", "1H", "4H", "Daily"], horizontal=True)
    data_map = {"15M":d15, "1H":d1h, "4H":d4h, "Daily":d1d}
    chosen = data_map[timeframe]
    result = analyse_smc(chosen)
    fig = add_smc_overlays(chosen, result, title=f"XAU/USD · {timeframe} · SMC")
    st.plotly_chart(fig, use_container_width=True)
    st.caption("BOS/CHoCH labels use confirmed swing points. FVG and order-block zones are heuristic candidates and may be invalidated.")

with tabs[2]:
    st.subheader("Position-size calculator")
    st.warning("Gold contract sizes, lot definitions, tick values and margin differ by broker. Enter your broker's contract specification before using the estimate.")
    a,b,c = st.columns(3)
    with a:
        capital_inr = st.number_input("Account capital (₹)", min_value=1.0, value=10000.0, step=1000.0)
        usd_inr = st.number_input("USD/INR conversion (manual)", min_value=1.0, value=86.0, step=0.25)
        risk_pct = st.number_input("Risk per trade (%)", min_value=0.1, max_value=5.0, value=1.0, step=0.1)
    with b:
        entry_price = st.number_input("Planned entry (USD/oz)", min_value=0.01, value=last, step=0.1, format="%.2f")
        stop_price = st.number_input("Stop-loss (USD/oz)", min_value=0.01, value=max(0.01,last-5), step=0.1, format="%.2f")
        contract_oz = st.number_input("Ounces per 1.00 lot (broker spec)", min_value=0.001, value=100.0, step=1.0)
    with c:
        target_price = st.number_input("Take-profit (USD/oz)", min_value=0.01, value=last+10, step=0.1, format="%.2f")
        min_lot = st.number_input("Broker minimum lot", min_value=0.001, value=0.01, step=0.01, format="%.3f")
        lot_step = st.number_input("Broker lot increment", min_value=0.001, value=0.01, step=0.01, format="%.3f")
    risk_inr = capital_inr * risk_pct / 100
    risk_usd = risk_inr / usd_inr
    stop_dist = abs(entry_price-stop_price)
    raw_lots = risk_usd/(stop_dist*contract_oz) if stop_dist > 0 else 0
    lots = np.floor(raw_lots/lot_step)*lot_step if lot_step > 0 else 0
    rr = abs(target_price-entry_price)/stop_dist if stop_dist > 0 else 0
    x,y,z = st.columns(3)
    x.metric("Cash risk budget", f"₹{risk_inr:,.2f}")
    y.metric("Estimated position", f"{lots:.3f} lots")
    z.metric("Reward / risk", f"{rr:.2f}R")
    if lots < min_lot:
        st.error("Calculated size is below the broker's minimum lot. Do not round up automatically; doing so would exceed the chosen risk budget.")
    st.caption(f"Formula: lots = INR risk ÷ USDINR ÷ (stop distance × ounces per lot). Excludes spread, slippage, fees, swaps and currency-conversion differences.")

with tabs[3]:
    st.subheader("Paper trade journal")
    with st.expander("Add a paper trade", expanded=True):
        with st.form("new_trade"):
            p1,p2,p3 = st.columns(3)
            side = p1.selectbox("Side", ["Long","Short"])
            trade_entry = p2.number_input("Entry price", min_value=0.01, value=last, step=0.1)
            trade_stop = p3.number_input("Stop-loss", min_value=0.01, value=max(0.01,last-5), step=0.1)
            p4,p5,p6 = st.columns(3)
            trade_target = p4.number_input("Target", min_value=0.01, value=last+10, step=0.1)
            trade_lots = p5.number_input("Lots", min_value=0.001, value=0.01, step=0.01)
            trade_tf = p6.selectbox("Entry timeframe", ["15M","1H","4H"])
            notes = st.text_area("SMC rationale / notes", placeholder="e.g. 4H bullish bias, 1H BOS, 15M SSL sweep + bullish displacement...")
            submitted = st.form_submit_button("Save paper trade")
            if submitted:
                add_trade(side, trade_entry, trade_stop, trade_target, trade_lots, trade_tf, notes)
                st.success("Paper trade saved.")
    trades = load_trades()
    if trades.empty:
        st.info("No paper trades yet.")
    else:
        st.dataframe(trades, use_container_width=True, hide_index=True)
        open_ids = trades.loc[trades["status"]=="Open","id"].tolist()
        if open_ids:
            with st.form("close_trade"):
                selected = st.selectbox("Close trade ID", open_ids)
                exit_price = st.number_input("Exit price", min_value=0.01, value=last, step=0.1)
                if st.form_submit_button("Close selected trade"):
                    close_trade(int(selected), exit_price)
                    st.success("Trade closed.")
                    st.rerun()
        if st.button("Delete all journal records", type="secondary"):
            delete_trade()
            st.rerun()

with tabs[4]:
    st.subheader("How this SMC prototype defines concepts")
    st.markdown("""
- **Swing points:** local highs/lows confirmed using a configurable pivot window. Confirmation is delayed by the right-side bars; no future bar is used before confirmation.
- **BOS / CHoCH:** close breaks a previously confirmed swing. The prior directional state determines BOS versus CHoCH.
- **FVG:** three-candle imbalance where candle 3 does not overlap candle 1. The middle candle must show displacement relative to recent candle ranges.
- **Liquidity sweep:** price trades beyond a confirmed swing and closes back inside it.
- **Order block:** last opposite-colour candle before a qualifying displacement candle that breaks a swing. This is a heuristic, not verified institutional order data.
- **Premium / discount:** midpoint of the latest confirmed dealing range.
""")
    st.markdown("**Important limitations:** SMC terms are not standardised. This prototype uses explicit, testable definitions. It does not see bank orders, dealer inventory, true centralized spot volume, or hidden liquidity. Yahoo Finance volume may be missing or unsuitable for spot gold.")
    st.markdown("For live use, replace the data adapter with a regulated broker or licensed market-data feed, then validate all signals against that feed.")

st.divider()
st.caption(f"Data symbol: XAUUSD=X · Last data timestamp (UTC): {d15.index[-1].strftime('%Y-%m-%d %H:%M')} · App build: prototype 1.0")
