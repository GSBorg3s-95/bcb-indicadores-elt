"""CLI de Extract & Load: API do Banco Central -> DuckDB (raw).

Exemplos:
    python -m bcb_elt.extract_load                       # todas as séries, incremental
    python -m bcb_elt.extract_load --series 432 433      # séries específicas
    python -m bcb_elt.extract_load --full-refresh --start 2015-01-01
    python -m bcb_elt.extract_load --fixtures tests/fixtures   # modo offline (CI)
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import uuid
from datetime import date
from decimal import Decimal
from pathlib import Path

from bcb_elt import client, load
from bcb_elt.series import SERIES

log = logging.getLogger("bcb_elt")
DEFAULT_DB = os.getenv("BCB_DUCKDB_PATH", "data/bcb.duckdb")
DEFAULT_START = date(2015, 1, 1)


def _from_fixture(folder: str, code: int, start: date, end: date) -> list[tuple[date, Decimal]]:
    data = json.loads((Path(folder) / f"sgs_{code}.json").read_text())
    rows = [client.parse_observation(r) for r in data]
    return [r for r in rows if r and start <= r[0] <= end]


def run(
    series: list[int] | None = None,
    db_path: str = DEFAULT_DB,
    start: date = DEFAULT_START,
    end: date | None = None,
    full_refresh: bool = False,
    fixtures: str | None = None,
) -> dict[int, dict]:
    end = end or date.today()
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    con = load.connect(db_path)
    session = None if fixtures else client.build_session()
    run_id = uuid.uuid4().hex[:12]
    results = {}
    for code in series or list(SERIES):
        if full_refresh:
            con.execute("DELETE FROM raw.sgs_observations WHERE series_code = ?", [code])
            con.execute("DELETE FROM raw.load_watermarks WHERE series_code = ?", [code])
        w_start = load.incremental_start(con, code, start)
        if fixtures:
            rows = _from_fixture(fixtures, code, w_start, end)
        else:
            rows = client.fetch_series(code, w_start, end, session=session)
        stats = load.upsert_observations(con, code, rows, (w_start, end), run_id)
        results[code] = stats
        log.info("[%s] %s: %s", code, SERIES[code].slug, stats)
    con.close()
    return results


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--series", type=int, nargs="*", choices=list(SERIES))
    p.add_argument("--db", default=DEFAULT_DB)
    p.add_argument("--start", type=date.fromisoformat, default=DEFAULT_START)
    p.add_argument("--end", type=date.fromisoformat, default=None)
    p.add_argument("--full-refresh", action="store_true")
    p.add_argument("--fixtures", default=None, help="pasta com JSONs no formato da API (modo offline)")
    a = p.parse_args()
    for code, stats in run(a.series, a.db, a.start, a.end, a.full_refresh, a.fixtures).items():
        print(f"{code:>4} {SERIES[code].slug:<12} {stats}")


if __name__ == "__main__":
    main()
