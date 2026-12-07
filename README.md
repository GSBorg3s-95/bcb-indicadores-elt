# 📈 Indicadores econômicos do Banco Central: ELT com Python, dbt, DuckDB e Airflow

Pipeline **ELT** que coleta séries oficiais da **API SGS do Banco Central** (Selic, CDI, IPCA,
IGP-M e dólar PTAX), carrega de forma **incremental e idempotente** em um data warehouse
**DuckDB** e transforma com **dbt** em um painel macroeconômico mensal, com **testes de dados**,
orquestração no **Airflow** e **CI** no GitHub Actions.

## O problema de negócio

Times de crédito, cobrança e planejamento financeiro precisam de uma base confiável e
atualizada de indicadores para responder perguntas como:

- Qual o **juro real** (CDI acima da inflação) nos últimos 12 meses?
- Como a **inflação acumulada** (IPCA e IGP-M) evoluiu e qual o impacto em reajustes de contratos?
- Qual foi a **variação do dólar** no mês e a tendência da média móvel?

Copiar isso de planilhas do site do BC todo mês é lento e sujeito a erro. Este projeto automatiza
a coleta, garante a qualidade e entrega tabelas prontas para Power BI.

## Arquitetura

<p align="center"><img src="docs/arquitetura.png" width="540" alt="Fluxo do projeto"></p>

```mermaid
flowchart LR
    API[API SGS<br/>Banco Central] -->|Python: retry, chunking,<br/>watermark incremental| RAW[(DuckDB<br/>raw.sgs_observations)]
    RAW --> STG[dbt staging<br/>stg_bcb__observations]
    SEED[seed<br/>series_catalog] --> STG
    STG --> INT[dbt intermediate<br/>int_indicadores__mensal]
    INT --> M1[(marts<br/>fct_indicadores_mensais)]
    STG --> M2[(marts<br/>fct_cambio_diario<br/>incremental)]
    M1 & M2 --> BI[Power BI / notebooks]
    AF[Airflow] -. orquestra .-> API
    AF -. dbt build .-> STG
```

## Destaques técnicos

**Extract & Load em Python (`src/bcb_elt`)**
- Sessão HTTP com **retry e backoff exponencial** para 429/5xx, respeitando `Retry-After`.
- **Chunking de datas**: a API limita séries diárias a janelas de 10 anos, então o período é
  quebrado em blocos automaticamente.
- **Carga incremental por watermark**, com janela de *lookback* de 45 dias para capturar
  revisões que o BC publica em dados recentes.
- **Upsert idempotente** (`INSERT ... ON CONFLICT DO UPDATE`): rodar duas vezes não duplica, e
  valores revisados são atualizados. Toda execução fica registrada em `raw.load_log`.
- Valores tratados como `Decimal`, sem erro de ponto flutuante na entrada.

**Transformação com dbt (`dbt/`)**
- Camadas **staging → intermediate → marts**, com seed de catálogo das séries.
- Macro `compound_pct` para **composição de taxas** (produto de `1 + r` via soma de logaritmos),
  usada no CDI mensal e nos acumulados de 12 meses.
- **Window functions**: IPCA, IGP-M e CDI acumulados em 12 meses (só calculados com janela
  completa), juro real ex-post e variação mensal do dólar.
- Modelo **incremental** (`fct_cambio_diario`) com `delete+insert` e lookback, mantendo a média
  móvel de 21 pregões correta.
- **22 testes de dados**: `unique`, `not_null`, `accepted_values`, testes genéricos próprios
  (`accepted_range`, `no_month_gaps`, `unique_combination`) e um teste de regra de negócio
  (o CDI anualizado do mês precisa ficar perto da meta Selic).
- **Source freshness**: alerta se a carga parar de atualizar.

**Orquestração e qualidade de engenharia**
- DAG do Airflow 3 com **dynamic task mapping** (uma task por série, falhas isoladas) e `dbt build`.
- **15 testes em pytest**: cliente HTTP com respostas simuladas, upsert e watermark, e um teste
  ponta a ponta que roda o `dbt build` inteiro sobre fixtures no formato da API.
- **CI no GitHub Actions**: lint + testes offline em todo push, e um job semanal contra a API real
  para detectar mudança de contrato.

## Modelo final: `marts.fct_indicadores_mensais`

| coluna | descrição |
|---|---|
| `ref_month` | mês de referência |
| `selic_meta_aa` | meta Selic vigente no fim do mês (% a.a.) |
| `cdi_mes_pct` / `cdi_12m_pct` | CDI composto no mês e em 12 meses |
| `ipca_mes_pct` / `ipca_12m_pct` | IPCA do mês e acumulado em 12 meses |
| `igpm_mes_pct` / `igpm_12m_pct` | IGP-M do mês e acumulado em 12 meses |
| `juro_real_12m_pct` | `(1 + CDI 12m) / (1 + IPCA 12m) - 1` |
| `dolar_medio`, `dolar_fim_mes`, `dolar_var_mes_pct` | câmbio médio, de fechamento e variação |

## Como rodar

```bash
python -m venv .venv && source .venv/bin/activate
make install   # dependências
make run       # coleta da API do BC desde 2015 + dbt build
make test      # pytest (offline, usa fixtures)
make docs      # documentação e linhagem do dbt no navegador
```

Consultar o resultado:

```bash
python -c "import duckdb; print(duckdb.connect('data/bcb.duckdb').sql('select * from marts.fct_indicadores_mensais order by ref_month desc limit 12'))"
```

> As fixtures em `tests/fixtures` seguem o formato exato da API, mas os valores são sintéticos
> (servem só para testes e CI). Os dados reais vêm da API ao rodar `make run`.

## Estrutura

```
├── src/bcb_elt/          # extract & load: cliente da API, carga incremental, CLI
├── dbt/
│   ├── models/staging/   # fonte + tipagem
│   ├── models/intermediate/
│   ├── models/marts/     # fct_indicadores_mensais, fct_cambio_diario (incremental)
│   ├── macros/           # compound_pct + testes genéricos próprios
│   ├── seeds/            # catálogo das séries
│   └── tests/            # teste de regra de negócio
├── orchestration/airflow/dags/bcb_indicadores_dag.py
├── tests/                # pytest (unitário + ponta a ponta com dbt)
└── .github/workflows/ci.yml
```

## Stack

`Python` · `requests` · `DuckDB` · `dbt-core` + `dbt-duckdb` · `Apache Airflow 3` · `pytest` · `GitHub Actions` · `SQL`

---

Feito por **Gabriel Borges**, Engenheiro de Dados ·
[LinkedIn](https://www.linkedin.com/in/gabrielsborges-dados)
