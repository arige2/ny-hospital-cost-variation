select fact_rows, raw_rows
from (
    select
        (select count(*) from {{ ref('fct_discharge') }})                     as fact_rows,
        (select count(*) from {{ source('raw', 'sparcs_discharges_2023') }})  as raw_rows
)
where fact_rows != raw_rows
