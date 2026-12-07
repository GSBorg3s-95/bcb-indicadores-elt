"""DAG do Airflow: ELT diário dos indicadores do Banco Central.

extract_load (uma task por série, via dynamic task mapping) -> dbt source freshness -> dbt build.
- Cada série roda isolada: se a API falhar para o dólar, IPCA e Selic continuam.
- Retries com backoff exponencial (a API do BC tem instabilidade e rate limit).
- `dbt build` roda modelos e testes juntos: dado ruim não chega na camada marts.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import dag, task

PROJECT_DIR = os.getenv("BCB_ELT_DIR", "/opt/airflow/bcb-indicadores-elt")
DB_PATH = os.getenv("BCB_DUCKDB_PATH", f"{PROJECT_DIR}/data/bcb.duckdb")
SERIES = [432, 12, 1, 433, 189]
DBT = f"cd {PROJECT_DIR}/dbt && BCB_DUCKDB_PATH={DB_PATH} dbt"


@dag(
    dag_id="bcb_indicadores_elt",
    description="API SGS do Banco Central -> DuckDB (raw) -> dbt (staging/intermediate/marts)",
    schedule="0 9 * * 1-5",  # dias úteis, depois da divulgação da PTAX do dia anterior
    start_date=datetime(2026, 11, 1),
    catchup=False,
    max_active_runs=1,
    default_args={
        "owner": "gabriel.borges",
        "retries": 3,
        "retry_delay": timedelta(minutes=2),
        "retry_exponential_backoff": True,
    },
    tags=["elt", "dbt", "duckdb", "api", "banco-central"],
)
def bcb_indicadores_elt():
    @task(max_active_tis_per_dag=1)  # DuckDB aceita um único escritor por vez
    def extract_load(series_code: int) -> dict:
        from bcb_elt.extract_load import run

        return run(series=[series_code], db_path=DB_PATH)[series_code]

    @task
    def summarize(results: list[dict]) -> dict:
        total = {k: sum(r[k] for r in results) for k in ("received", "inserted", "updated")}
        print(f"Carga concluída: {total}")
        return total

    loaded = extract_load.expand(series_code=SERIES)
    freshness = BashOperator(task_id="dbt_source_freshness", bash_command=f"{DBT} source freshness --profiles-dir .")
    build = BashOperator(task_id="dbt_build", bash_command=f"{DBT} build --profiles-dir .")

    summary = summarize(loaded)
    summary >> freshness >> build


bcb_indicadores_elt()
