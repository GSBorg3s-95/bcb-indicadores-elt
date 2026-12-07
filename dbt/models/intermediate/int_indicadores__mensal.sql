-- Consolida as 5 séries (diárias e mensais) em uma linha por mês.
with obs as (
    select * from {{ ref('stg_bcb__observations') }}
)

select
    ref_month,
    arg_max(value, ref_date) filter (where series_slug = 'selic_meta')        as selic_meta_fim_mes_aa,
    {{ compound_pct("value", where="series_slug = 'cdi'") }} as cdi_mes_pct,
    count(*) filter (where series_slug = 'cdi')                                as dias_uteis,
    avg(value) filter (where series_slug = 'dolar_venda')                      as dolar_medio,
    arg_max(value, ref_date) filter (where series_slug = 'dolar_venda')        as dolar_fim_mes,
    max(value) filter (where series_slug = 'ipca')                             as ipca_mes_pct,
    max(value) filter (where series_slug = 'igpm')                             as igpm_mes_pct
from obs
group by ref_month
