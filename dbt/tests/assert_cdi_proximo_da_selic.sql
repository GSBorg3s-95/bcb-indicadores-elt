-- Regra de negócio: o CDI anualizado do mês deve ficar perto da meta Selic (diferença < 1,5 p.p.).
-- Se falhar, provavelmente há dia faltando na série diária ou erro de composição.
select ref_month, selic_meta_aa, cdi_mes_pct, dias_uteis,
       (power(1 + cdi_mes_pct / 100, 252.0 / dias_uteis) - 1) * 100 as cdi_anualizado
from {{ ref('fct_indicadores_mensais') }}
where dias_uteis >= 15
  and abs((power(1 + cdi_mes_pct / 100, 252.0 / dias_uteis) - 1) * 100 - selic_meta_aa) > 1.5
