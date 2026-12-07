"""Teste ponta a ponta: fixtures (formato da API) -> raw DuckDB -> dbt build (modelos + testes)."""

from datetime import date
from pathlib import Path

import duckdb
import pytest

from bcb_elt.extract_load import run

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def warehouse(tmp_path_factory):
    db = str(tmp_path_factory.mktemp("wh") / "bcb.duckdb")
    run(db_path=db, start=date(2022, 1, 1), end=date(2024, 12, 31), fixtures=str(ROOT / "tests" / "fixtures"))
    return db


def test_dbt_build_passes_all_models_and_tests(warehouse, monkeypatch):
    from dbt.cli.main import dbtRunner

    monkeypatch.setenv("BCB_DUCKDB_PATH", warehouse)
    monkeypatch.chdir(ROOT / "dbt")
    result = dbtRunner().invoke(["build", "--profiles-dir", ".", "--quiet"])
    assert result.success, result.exception

    con = duckdb.connect(warehouse)
    n_months, first_12m = con.execute(
        "SELECT count(*), min(ref_month) FILTER (WHERE ipca_12m_pct IS NOT NULL) FROM marts.fct_indicadores_mensais"
    ).fetchone()
    assert n_months == 36
    assert first_12m == date(2022, 12, 1)  # acumulado de 12 meses só com janela completa
    assert con.execute("SELECT count(*) FROM marts.fct_cambio_diario").fetchone()[0] > 700


def test_second_load_is_incremental(warehouse):
    stats = run(
        db_path=warehouse, start=date(2022, 1, 1), end=date(2024, 12, 31), fixtures=str(ROOT / "tests" / "fixtures")
    )
    assert all(s["inserted"] == 0 and s["updated"] == 0 for s in stats.values())
    assert stats[432]["received"] < 60  # só a janela de lookback, não o histórico inteiro
