# XAU/USD Smart Money Concepts Trading Desk

A standalone Streamlit prototype for XAU/USD analysis using a transparent, rule-based SMC heuristic.

## Included
- Top-down 4H bias → 1H setup → 15M entry context
- BOS / CHoCH, confirmed swing points, FVG candidates, order-block candidates and liquidity sweeps
- Plotly candlestick chart with overlays
- Risk-based position-size calculator (manual broker contract specification)
- SQLite paper-trade journal
- Methodology and limitations

## Run locally
```bash
pip install -r requirements.txt
streamlit run app.py
```

## Streamlit Community Cloud
1. Create a new GitHub repository, e.g. `xauusd-smc-dashboard`.
2. Upload `app.py`, `smc_engine.py`, `trade_journal.py`, and `requirements.txt`.
3. Deploy the repository on Streamlit Community Cloud with `app.py` as the entry point.

## Data and trading limitations
- The prototype reads Yahoo Finance `XAUUSD=X`. This may be delayed, incomplete, rate-limited, or unavailable.
- Yahoo's spot-gold volume is not centralized traded volume and should not be treated as institutional order flow.
- SMC definitions vary between traders. The code uses explicit heuristic definitions, not actual bank order-book data.
- Order blocks are candidates, not verified institutional positions.
- The paper journal is local SQLite storage. On hosted Streamlit, local storage can be ephemeral and should not be treated as durable backup.
- Position sizing requires the user's broker-specific ounces-per-lot, minimum lot, lot step, and current conversion rate. The journal P&L uses a simplified 100-ounce-per-lot assumption and is for illustration only; edit the broker contract setting before relying on it.
- No broker execution, real-money order routing, or financial advice is included.

## Suggested next development stage
Replace the Yahoo data adapter with a licensed market-data provider or broker API, add spread/slippage modelling, implement a walk-forward backtester, and validate every SMC event against manually reviewed examples before using the signals.
