select
    f.drg_code,
    d.drg_description,
    f.severity_code,
    count(*)                                                        as stays,
    count(distinct f.hospital_key)                                  as hospitals,
    percentile_cont(0.10) within group (order by f.total_costs_usd) as cost_p10,
    median(f.total_costs_usd)                                       as cost_median,
    percentile_cont(0.90) within group (order by f.total_costs_usd) as cost_p90,
    round(cost_p90 / nullif(cost_p10, 0), 1)                        as spread_ratio_p90_p10
from {{ ref('fct_discharge') }} as f
join {{ ref('dim_diagnosis') }} as d using (drg_code)
group by f.drg_code, d.drg_description, f.severity_code
having count(*) >= 100
