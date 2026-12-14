with expected as (
    select
        drg_code,
        severity_code,
        avg(total_costs_usd) as state_avg_cost
    from {{ ref('fct_discharge') }}
    group by drg_code, severity_code
),

per_stay as (
    select
        f.hospital_key,
        f.total_costs_usd,
        e.state_avg_cost
    from {{ ref('fct_discharge') }} as f
    join expected as e using (drg_code, severity_code)
)

select
    h.facility_id,
    h.facility_name,
    h.hospital_county,
    h.hospital_service_area,
    count(*)                                                              as stays,
    round(sum(p.total_costs_usd), 0)                                      as actual_cost_usd,
    round(sum(p.state_avg_cost), 0)                                       as expected_cost_usd,
    round(sum(p.total_costs_usd) / nullif(sum(p.state_avg_cost), 0), 2)   as cost_index
from per_stay as p
join {{ ref('dim_hospital') }} as h using (hospital_key)
group by 1, 2, 3, 4
having count(*) >= 500
