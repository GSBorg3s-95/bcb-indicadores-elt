"""Catálogo das séries do SGS (Sistema Gerenciador de Séries Temporais do Banco Central)."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Series:
    code: int
    slug: str
    name: str
    unit: str
    frequency: str  # "D" diária | "M" mensal


SERIES: dict[int, Series] = {
    s.code: s
    for s in [
        Series(432, "selic_meta", "Meta da taxa Selic definida pelo Copom", "% a.a.", "D"),
        Series(12, "cdi", "Taxa DI (CDI) diária", "% a.d.", "D"),
        Series(1, "dolar_venda", "Dólar comercial (venda), PTAX", "R$/US$", "D"),
        Series(433, "ipca", "IPCA, variação mensal", "% a.m.", "M"),
        Series(189, "igpm", "IGP-M, variação mensal", "% a.m.", "M"),
    ]
}
