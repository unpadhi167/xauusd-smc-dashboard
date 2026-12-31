import sqlite3
from pathlib import Path
import pandas as pd

DB = Path("xauusd_paper_journal.sqlite3")

def init_db():
    with sqlite3.connect(DB) as con:
        con.execute("""CREATE TABLE IF NOT EXISTS trades (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            side TEXT, entry REAL, stop REAL, target REAL, lots REAL,
            timeframe TEXT, notes TEXT, status TEXT DEFAULT 'Open',
            exit_price REAL, pnl_usd REAL
        )""")

def add_trade(side, entry, stop, target, lots, timeframe, notes):
    with sqlite3.connect(DB) as con:
        con.execute("INSERT INTO trades(side,entry,stop,target,lots,timeframe,notes) VALUES(?,?,?,?,?,?,?)",
                    (side,entry,stop,target,lots,timeframe,notes))

def load_trades():
    with sqlite3.connect(DB) as con:
        return pd.read_sql_query("SELECT * FROM trades ORDER BY id DESC", con)

def close_trade(trade_id, exit_price):
    with sqlite3.connect(DB) as con:
        row=con.execute("SELECT side,entry,lots FROM trades WHERE id=? AND status='Open'",(trade_id,)).fetchone()
        if row:
            side,entry,lots=row
            pnl=(exit_price-entry)*lots*100*(1 if side=="Long" else -1)
            con.execute("UPDATE trades SET status='Closed',exit_price=?,pnl_usd=? WHERE id=?",
                        (exit_price,pnl,trade_id))

def delete_trade():
    with sqlite3.connect(DB) as con:
        con.execute("DELETE FROM trades")
