-- Painel macroeconômico mensal: juros, inflação, câmbio e juro real.
with mensal as (
    select * from {{ ref('int_indicadores__mensal') }}
),

acumulados as (
    select
        *,
        count(ipca_mes_pct) over w12 as meses_ipca_na_janela,
        exp(sum(ln(1 + ipca_mes_pct / 100)) over w12) - 1 as ipca_12m,
        exp(sum(ln(1 + igpm_mes_pct / 100)) over w12) - 1 as igpm_12m,
        count(cdi_mes_pct) over w12 as meses_cdi_na_janela,
        exp(sum(ln(1 + cdi_mes_pct / 100)) over w12) - 1 as cdi_12m,
        lag(dolar_fim_mes) over (order by ref_month) as dolar_fim_mes_anterior
    from mensal
    window w12 as (order by ref_month rows between 11 preceding and current row)
)

select
    ref_month,
    round(selic_meta_fim_mes_aa, 2)                                         as selic_meta_aa,
    round(cdi_mes_pct, 4)                                                   as cdi_mes_pct,
    dias_uteis,
    round(ipca_mes_pct, 2)                                                  as ipca_mes_pct,
    round(igpm_mes_pct, 2)                                                  as igpm_mes_pct,
    case when meses_ipca_na_janela = 12 then round(ipca_12m * 100, 2) end   as ipca_12m_pct,
    case when meses_ipca_na_janela = 12 then round(igpm_12m * 100, 2) end   as igpm_12m_pct,
    case when meses_cdi_na_janela = 12 then round(cdi_12m * 100, 2) end     as cdi_12m_pct,
    case when meses_ipca_na_janela = 12 and meses_cdi_na_janela = 12
         then round(((1 + cdi_12m) / (1 + ipca_12m) - 1) * 100, 2) end      as juro_real_12m_pct,
    round(dolar_medio, 4)                                                   as dolar_medio,
    round(dolar_fim_mes, 4)                                                 as dolar_fim_mes,
    round((dolar_fim_mes / dolar_fim_mes_anterior - 1) * 100, 2)            as dolar_var_mes_pct
from acumulados
order by ref_month
