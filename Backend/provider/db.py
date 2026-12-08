import os
import sqlite3

DB_PATH = os.environ.get("PROVIDER_DB", "provider.db")


def get_conn():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS pagos (
                referencia TEXT PRIMARY KEY,
                pedido_id INTEGER NOT NULL,
                monto INTEGER NOT NULL,
                estado TEXT NOT NULL CHECK (estado IN ('CREADO', 'PAGADO', 'RECHAZADO'))
            )
            """
        )
