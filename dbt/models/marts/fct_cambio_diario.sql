-- Câmbio diário com variação e médias móveis. Modelo INCREMENTAL:
-- cada execução reprocessa só os últimos dias (lookback), com histórico suficiente para as médias.
{{
    config(
        materialized='incremental',
        unique_key='ref_date',
        incremental_strategy='delete+insert',
        on_schema_change='append_new_columns'
    )
}}

{% set lookback_days = 60 %}

with dolar as (
    select ref_date, value as dolar_venda
    from {{ ref('stg_bcb__observations') }}
    where series_slug = 'dolar_venda'
    {% if is_incremental() %}
      and ref_date >= (select max(ref_date) from {{ this }}) - interval {{ lookback_days }} day
    {% endif %}
),

calc as (
    select
        ref_date,
        dolar_venda,
        round((dolar_venda / lag(dolar_venda) over w - 1) * 100, 4)                          as var_dia_pct,
        round(avg(dolar_venda) over (w rows between 20 preceding and current row), 4)         as media_movel_21d,
        count(*) over (w rows between 20 preceding and current row)                           as pregoes_na_janela
    from dolar
    window w as (order by ref_date)
)

select ref_date, dolar_venda, var_dia_pct,
       case when pregoes_na_janela = 21 then media_movel_21d end as media_movel_21d,
       current_timestamp as processed_at
from calc
{% if is_incremental() %}
where ref_date > (select max(ref_date) from {{ this }}) - interval 5 day
{% endif %}
