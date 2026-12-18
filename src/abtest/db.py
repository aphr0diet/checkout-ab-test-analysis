import sqlite3
from pathlib import Path

import pandas as pd

SQL_DIR = Path(__file__).resolve().parents[2] / "sql"


def to_sqlite(tables, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    con = sqlite3.connect(path)
    for name, df in tables.items():
        d = df.copy()
        for c in d.columns:
            if pd.api.types.is_datetime64_any_dtype(d[c]):
                d[c] = d[c].dt.strftime("%Y-%m-%d %H:%M:%S")
        d.to_sql(name, con, index=False)
    con.executescript("""
        CREATE INDEX idx_events_session ON events(session_id);
        CREATE INDEX idx_events_user ON events(user_id);
        CREATE INDEX idx_sessions_user ON sessions(user_id);
        CREATE INDEX idx_orders_user ON orders(user_id);
        CREATE UNIQUE INDEX idx_users ON users(user_id);
    """)
    con.commit()
    return con


def run_sql(con, name):
    return pd.read_sql((SQL_DIR / f"{name}.sql").read_text(), con)
