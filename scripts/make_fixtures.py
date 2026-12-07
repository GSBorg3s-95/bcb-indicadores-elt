"""Gera fixtures no MESMO formato JSON da API SGS, para testes e CI offline.

ATENÇÃO: os valores são sintéticos (aproximações plausíveis), não são dados oficiais.
Os dados reais vêm da API ao rodar `make run`.
"""

import json
import random
import sys
from datetime import date, timedelta
from pathlib import Path

out = Path(sys.argv[1] if len(sys.argv) > 1 else "tests/fixtures")
out.mkdir(parents=True, exist_ok=True)
rng = random.Random(7)
start, end = date(2022, 1, 1), date(2024, 12, 31)
selic_path = [
    (date(2022, 1, 1), 9.25),
    (date(2022, 2, 3), 10.75),
    (date(2022, 3, 17), 11.75),
    (date(2022, 5, 5), 12.75),
    (date(2022, 6, 16), 13.25),
    (date(2022, 8, 4), 13.75),
    (date(2023, 8, 3), 13.25),
    (date(2023, 9, 21), 12.75),
    (date(2023, 11, 2), 12.25),
    (date(2023, 12, 14), 11.75),
    (date(2024, 2, 1), 11.25),
    (date(2024, 3, 21), 10.75),
    (date(2024, 5, 9), 10.50),
    (date(2024, 9, 19), 10.75),
    (date(2024, 11, 7), 11.25),
    (date(2024, 12, 12), 12.25),
]


def selic_on(d):
    v = selic_path[0][1]
    for dt, rate in selic_path:
        if d >= dt:
            v = rate
    return v


def fmt(d):
    return d.strftime("%d/%m/%Y")


selic, cdi, dolar = [], [], []
fx = 5.40
d = start
while d <= end:
    if d.weekday() < 5:
        s = selic_on(d)
        selic.append({"data": fmt(d), "valor": f"{s:.2f}"})
        cdi.append({"data": fmt(d), "valor": f"{((1 + (s - 0.10) / 100) ** (1 / 252) - 1) * 100:.6f}"})
        fx = max(4.6, min(6.3, fx * (1 + rng.gauss(0, 0.007))))
        dolar.append({"data": fmt(d), "valor": f"{fx:.4f}"})
    d += timedelta(days=1)

ipca, igpm = [], []
for y in (2022, 2023, 2024):
    for m in range(1, 13):
        ipca.append({"data": fmt(date(y, m, 1)), "valor": f"{rng.gauss(0.40, 0.30):.2f}"})
        igpm.append({"data": fmt(date(y, m, 1)), "valor": f"{rng.gauss(0.30, 0.60):.2f}"})

for code, data in {432: selic, 12: cdi, 1: dolar, 433: ipca, 189: igpm}.items():
    (out / f"sgs_{code}.json").write_text(json.dumps(data))
print("fixtures geradas em", out)
