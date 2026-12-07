with source as (
    select * from {{ source('bcb_raw', 'sgs_observations') }}
),

catalog as (
    select * from {{ ref('series_catalog') }}
)

select
    s.series_code,
    c.slug as series_slug,
    c.frequency,
    s.ref_date,
    date_trunc('month', s.ref_date)::date as ref_month,
    cast(s.value as double) as value,
    s._loaded_at as loaded_at
from source s
inner join catalog c using (series_code)
