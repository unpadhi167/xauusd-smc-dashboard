import numpy as np
import pandas as pd
import plotly.graph_objects as go

def _pivots(df, left=3, right=3):
    h, l = df["High"].to_numpy(), df["Low"].to_numpy()
    ph, pl = [], []
    for i in range(left, len(df)-right):
        if h[i] == np.max(h[i-left:i+right+1]) and np.sum(h[i-left:i+right+1] == h[i]) == 1:
            ph.append((i, float(h[i])))
        if l[i] == np.min(l[i-left:i+right+1]) and np.sum(l[i-left:i+right+1] == l[i]) == 1:
            pl.append((i, float(l[i])))
    return ph, pl

def analyse_smc(df, left=3, right=3):
    if df is None or len(df) < 25:
        return {"bias":"Insufficient data","structure":"Insufficient data","last_event":"—",
                "liquidity_event":"—","active_fvg":"None","active_order_block":"None",
                "sweep_recent":False,"fvg_recent":False,"events":[],"fvg_zones":[],"ob_zones":[],
                "swing_highs":[],"swing_lows":[],"premium_discount":"—"}
    d = df.copy().reset_index(drop=False)
    ph, pl = _pivots(d, left, right)
    events, state, last_structure = [], None, "No confirmed break"
    for i in range(len(d)):
        highs = [(ix,v) for ix,v in ph if ix+right < i]
        lows = [(ix,v) for ix,v in pl if ix+right < i]
        if highs and d.loc[i,"Close"] > highs[-1][1] and (i == 0 or d.loc[i-1,"Close"] <= highs[-1][1]):
            kind = "Bullish BOS" if state in (None,"Bullish") else "Bullish CHoCH"
            events.append({"i":i,"kind":kind,"level":highs[-1][1]})
            state, last_structure = "Bullish", kind
        if lows and d.loc[i,"Close"] < lows[-1][1] and (i == 0 or d.loc[i-1,"Close"] >= lows[-1][1]):
            kind = "Bearish BOS" if state in (None,"Bearish") else "Bearish CHoCH"
            events.append({"i":i,"kind":kind,"level":lows[-1][1]})
            state, last_structure = "Bearish", kind
    # Three-candle FVG with a displacement filter on the middle candle.
    fvg = []
    ranges = (d["High"]-d["Low"]).rolling(20, min_periods=5).mean()
    for i in range(2,len(d)):
        mid_range = d.loc[i-1,"High"]-d.loc[i-1,"Low"]
        threshold = ranges.iloc[i-1]
        if pd.notna(threshold) and mid_range >= 1.15*threshold:
            if d.loc[i,"Low"] > d.loc[i-2,"High"]:
                fvg.append({"i":i,"side":"Bullish","low":float(d.loc[i-2,"High"]),"high":float(d.loc[i,"Low"])})
            elif d.loc[i,"High"] < d.loc[i-2,"Low"]:
                fvg.append({"i":i,"side":"Bearish","low":float(d.loc[i,"High"]),"high":float(d.loc[i-2,"Low"])})
    # Sweep confirmed swing levels: wick through, close back inside.
    sweeps = []
    for i in range(len(d)):
        prior_h = [(ix,v) for ix,v in ph if ix+right < i]
        prior_l = [(ix,v) for ix,v in pl if ix+right < i]
        if prior_h and d.loc[i,"High"] > prior_h[-1][1] and d.loc[i,"Close"] < prior_h[-1][1]:
            sweeps.append({"i":i,"kind":"BSL sweep","level":prior_h[-1][1]})
        if prior_l and d.loc[i,"Low"] < prior_l[-1][1] and d.loc[i,"Close"] > prior_l[-1][1]:
            sweeps.append({"i":i,"kind":"SSL sweep","level":prior_l[-1][1]})
    # Heuristic OB: last opposite candle in preceding 5 bars before a displacement BOS candle.
    obs=[]
    for ev in events:
        i=ev["i"]
        if i < 2: continue
        bullish = ev["kind"].startswith("Bullish")
        for j in range(i-1,max(-1,i-6),-1):
            candle_bull = d.loc[j,"Close"] > d.loc[j,"Open"]
            if candle_bull != bullish:
                obs.append({"i":j,"side":"Bullish" if bullish else "Bearish",
                            "low":float(d.loc[j,"Low"]),"high":float(d.loc[j,"High"])})
                break
    last_sweep = sweeps[-1] if sweeps else None
    latest_fvg = fvg[-1] if fvg else None
    latest_ob = obs[-1] if obs else None
    # Latest dealing range from most recent confirmed high and low.
    hi = ph[-1][1] if ph else float(d["High"].max())
    lo = pl[-1][1] if pl else float(d["Low"].min())
    mid=(hi+lo)/2
    close=float(d["Close"].iloc[-1])
    pd_zone = "Premium" if close>mid else "Discount" if close<mid else "Equilibrium"
    bias = state or ("Bullish" if close>mid else "Bearish")
    recent = max(1,min(5,len(d)//10))
    return {
        "bias":bias,"structure":last_structure,
        "last_event":events[-1]["kind"] if events else "No recent BOS/CHoCH",
        "liquidity_event":last_sweep["kind"] if last_sweep else "No confirmed recent sweep",
        "active_fvg":f'{latest_fvg["side"]} ${latest_fvg["low"]:.2f}–${latest_fvg["high"]:.2f}' if latest_fvg else "None",
        "active_order_block":f'{latest_ob["side"]} ${latest_ob["low"]:.2f}–${latest_ob["high"]:.2f}' if latest_ob else "None",
        "sweep_recent":bool(last_sweep and len(d)-1-last_sweep["i"]<=recent),
        "fvg_recent":bool(latest_fvg and len(d)-1-latest_fvg["i"]<=recent),
        "events":events,"fvg_zones":fvg[-20:],"ob_zones":obs[-20:],
        "swing_highs":ph[-30:],"swing_lows":pl[-30:],
        "premium_discount":pd_zone
    }

def market_summary(bias, setup, entry):
    return {"bias":bias["bias"],"setup":setup["structure"],"entry":entry["signal"] if "signal" in entry else "Wait"}

def add_smc_overlays(df, result, title="XAU/USD SMC"):
    d=df.copy()
    fig=go.Figure(data=[go.Candlestick(x=d.index,open=d["Open"],high=d["High"],low=d["Low"],close=d["Close"],name="XAU/USD")])
    for z in result["fvg_zones"][-8:]:
        x0=d.index[max(0,z["i"]-2)]; x1=d.index[-1]
        fig.add_shape(type="rect",x0=x0,x1=x1,y0=z["low"],y1=z["high"],
                      fillcolor="rgba(30,160,100,0.13)" if z["side"]=="Bullish" else "rgba(220,70,70,0.13)",
                      line_width=0,layer="below")
    for z in result["ob_zones"][-6:]:
        x0=d.index[z["i"]]; x1=d.index[-1]
        fig.add_shape(type="rect",x0=x0,x1=x1,y0=z["low"],y1=z["high"],
                      fillcolor="rgba(60,120,220,0.10)",line={"color":"rgba(60,120,220,0.5)","width":1},
                      layer="below")
    for ev in result["events"][-12:]:
        fig.add_annotation(x=d.index[ev["i"]],y=ev["level"],text=ev["kind"],showarrow=True,
                           arrowhead=2,ax=0,ay=-35 if ev["kind"].startswith("Bullish") else 35,
                           font={"size":10})
    for sw in result["swing_highs"][-12:]:
        fig.add_trace(go.Scatter(x=[d.index[sw[0]]],y=[sw[1]],mode="markers",marker={"symbol":"triangle-down","size":7},name="Swing high",showlegend=False))
    for sw in result["swing_lows"][-12:]:
        fig.add_trace(go.Scatter(x=[d.index[sw[0]]],y=[sw[1]],mode="markers",marker={"symbol":"triangle-up","size":7},name="Swing low",showlegend=False))
    fig.update_layout(title=title,height=650,xaxis_rangeslider_visible=False,template="plotly_dark",
                      margin={"l":20,"r":20,"t":50,"b":20},legend={"orientation":"h"})
    return fig
