"""Cliente HTTP da API SGS do Banco Central.

Endpoint: https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados?formato=json
          &dataInicial=dd/MM/aaaa&dataFinal=dd/MM/aaaa

Cuidados de produção implementados aqui:
- Retry com backoff exponencial para 429/5xx e timeouts.
- A API limita consultas de séries diárias a janelas de até 10 anos, então o período é
  dividido em blocos (chunking) e os resultados são concatenados.
- Parsing de datas no formato brasileiro e valores como Decimal (sem erro de ponto flutuante).
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE_URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{code}/dados"
MAX_WINDOW_DAYS = 365 * 10 - 5
log = logging.getLogger(__name__)


def build_session(total_retries: int = 5, backoff: float = 1.5) -> requests.Session:
    retry = Retry(
        total=total_retries,
        backoff_factor=backoff,
        status_forcelist=(429, 500, 502, 503, 504),
        allowed_methods=("GET",),
        respect_retry_after_header=True,
    )
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=retry))
    session.headers.update({"Accept": "application/json", "User-Agent": "bcb-indicadores-elt/1.0"})
    return session


def date_windows(start: date, end: date, max_days: int = MAX_WINDOW_DAYS) -> Iterator[tuple[date, date]]:
    """Divide [start, end] em janelas consecutivas de no máximo `max_days` dias."""
    if start > end:
        return
    cur = start
    while cur <= end:
        w_end = min(cur + timedelta(days=max_days - 1), end)
        yield cur, w_end
        cur = w_end + timedelta(days=1)


def parse_observation(raw: dict) -> tuple[date, Decimal] | None:
    try:
        ref_date = datetime.strptime(raw["data"], "%d/%m/%Y").date()
        value = Decimal(str(raw["valor"]).strip())
    except (KeyError, ValueError, InvalidOperation):
        log.warning("Observação ignorada por formato inválido: %s", raw)
        return None
    return ref_date, value


def fetch_series(
    code: int, start: date, end: date, session: requests.Session | None = None, timeout: int = 30
) -> list[tuple[date, Decimal]]:
    session = session or build_session()
    rows: dict[date, Decimal] = {}
    for w_start, w_end in date_windows(start, end):
        params = {
            "formato": "json",
            "dataInicial": w_start.strftime("%d/%m/%Y"),
            "dataFinal": w_end.strftime("%d/%m/%Y"),
        }
        resp = session.get(BASE_URL.format(code=code), params=params, timeout=timeout)
        if resp.status_code == 404:  # a API devolve 404 quando não há dados na janela
            continue
        resp.raise_for_status()
        for raw in resp.json():
            parsed = parse_observation(raw)
            if parsed:
                rows[parsed[0]] = parsed[1]
        log.info("série %s: %s a %s -> %s observações", code, w_start, w_end, len(rows))
    return sorted(rows.items())
