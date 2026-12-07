"""Carga incremental e idempotente no DuckDB (camada raw do ELT).

- Tabela raw.sgs_observations com chave (series_code, ref_date) e UPSERT.
- Watermark por série (raw.load_watermarks): cada execução busca só o que é novo,
  com uma janela de "lookback" para capturar revisões que o BC publica em dados recentes.
- Log de execução (raw.load_log) para auditoria e monitoramento.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal

import duckdb

DDL = """
CREATE SCHEMA IF NOT EXISTS raw;
CREATE TABLE IF NOT EXISTS raw.sgs_observations (
    series_code INTEGER NOT NULL,
    ref_date    DATE    NOT NULL,
    value       DECIMAL(18, 6) NOT NULL,
    _loaded_at  TIMESTAMP NOT NULL,
    _run_id     VARCHAR NOT NULL,
    PRIMARY KEY (series_code, ref_date)
);
CREATE TABLE IF NOT EXISTS raw.load_watermarks (
    series_code   INTEGER PRIMARY KEY,
    last_ref_date DATE NOT NULL,
    updated_at    TIMESTAMP NOT NULL
);
CREATE TABLE IF NOT EXISTS raw.load_log (
    run_id      VARCHAR,
    series_code INTEGER,
    window_start DATE,
    window_end   DATE,
    rows_received INTEGER,
    rows_inserted INTEGER,
    rows_updated  INTEGER,
    started_at  TIMESTAMP,
    finished_at TIMESTAMP
);
"""


def connect(db_path: str) -> duckdb.DuckDBPyConnection:
    con = duckdb.connect(db_path)
    con.execute(DDL)
    return con


def get_watermark(con: duckdb.DuckDBPyConnection, code: int) -> date | None:
    row = con.execute("SELECT last_ref_date FROM raw.load_watermarks WHERE series_code = ?", [code]).fetchone()
    return row[0] if row else None


def incremental_start(con, code: int, default_start: date, lookback_days: int = 45) -> date:
    wm = get_watermark(con, code)
    return default_start if wm is None else max(default_start, wm - timedelta(days=lookback_days))


def upsert_observations(
    con: duckdb.DuckDBPyConnection,
    code: int,
    rows: list[tuple[date, Decimal]],
    window: tuple[date, date],
    run_id: str | None = None,
) -> dict:
    run_id = run_id or uuid.uuid4().hex[:12]
    started = datetime.now()
    if not rows:
        stats = {"received": 0, "inserted": 0, "updated": 0}
    else:
        con.execute("CREATE OR REPLACE TEMP TABLE _incoming (ref_date DATE, value DECIMAL(18,6))")
        con.executemany("INSERT INTO _incoming VALUES (?, ?)", [(d, v) for d, v in rows])
        existing = con.execute(
            """SELECT
                 count(*) FILTER (WHERE o.ref_date IS NULL),
                 count(*) FILTER (WHERE o.ref_date IS NOT NULL AND o.value <> i.value)
               FROM _incoming i
               LEFT JOIN raw.sgs_observations o ON o.series_code = ? AND o.ref_date = i.ref_date""",
            [code],
        ).fetchone()
        con.execute(
            """INSERT INTO raw.sgs_observations
               SELECT ?, ref_date, value, now(), ? FROM _incoming
               ON CONFLICT (series_code, ref_date) DO UPDATE
               SET value = excluded.value, _loaded_at = excluded._loaded_at, _run_id = excluded._run_id
               WHERE raw.sgs_observations.value <> excluded.value""",
            [code, run_id],
        )
        stats = {"received": len(rows), "inserted": existing[0], "updated": existing[1]}
        con.execute(
            """INSERT INTO raw.load_watermarks VALUES (?, ?, now())
               ON CONFLICT (series_code) DO UPDATE
               SET last_ref_date = greatest(raw.load_watermarks.last_ref_date, excluded.last_ref_date),
                   updated_at = excluded.updated_at""",
            [code, max(d for d, _ in rows)],
        )
    con.execute(
        "INSERT INTO raw.load_log VALUES (?, ?, ?, ?, ?, ?, ?, ?, now())",
        [run_id, code, window[0], window[1], stats["received"], stats["inserted"], stats["updated"], started],
    )
    return stats
