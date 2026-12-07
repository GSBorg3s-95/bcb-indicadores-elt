from datetime import date
from decimal import Decimal

from bcb_elt import load


def test_upsert_is_idempotent_and_tracks_revisions(tmp_path):
    con = load.connect(str(tmp_path / "t.duckdb"))
    rows = [(date(2024, 1, 1), Decimal("0.42")), (date(2024, 2, 1), Decimal("0.83"))]
    w = (date(2024, 1, 1), date(2024, 2, 29))

    assert load.upsert_observations(con, 433, rows, w) == {"received": 2, "inserted": 2, "updated": 0}
    assert load.upsert_observations(con, 433, rows, w) == {"received": 2, "inserted": 0, "updated": 0}

    revised = [(date(2024, 2, 1), Decimal("0.80")), (date(2024, 3, 1), Decimal("0.16"))]
    assert load.upsert_observations(con, 433, revised, w) == {"received": 2, "inserted": 1, "updated": 1}

    values = con.execute("SELECT ref_date, value FROM raw.sgs_observations ORDER BY 1").fetchall()
    assert values == [
        (date(2024, 1, 1), Decimal("0.420000")),
        (date(2024, 2, 1), Decimal("0.800000")),
        (date(2024, 3, 1), Decimal("0.160000")),
    ]
    assert load.get_watermark(con, 433) == date(2024, 3, 1)
    assert con.execute("SELECT count(*) FROM raw.load_log").fetchone()[0] == 3


def test_incremental_start_uses_watermark_with_lookback(tmp_path):
    con = load.connect(str(tmp_path / "t.duckdb"))
    default = date(2015, 1, 1)
    assert load.incremental_start(con, 432, default) == default
    load.upsert_observations(con, 432, [(date(2024, 6, 30), Decimal("10.5"))], (default, date(2024, 6, 30)))
    assert load.incremental_start(con, 432, default, lookback_days=30) == date(2024, 5, 31)


def test_watermark_never_moves_backwards(tmp_path):
    con = load.connect(str(tmp_path / "t.duckdb"))
    w = (date(2024, 1, 1), date(2024, 12, 31))
    load.upsert_observations(con, 1, [(date(2024, 12, 2), Decimal("6.0"))], w)
    load.upsert_observations(con, 1, [(date(2024, 11, 1), Decimal("5.8"))], w)
    assert load.get_watermark(con, 1) == date(2024, 12, 2)
