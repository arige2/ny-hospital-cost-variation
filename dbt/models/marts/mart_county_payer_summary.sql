select
    h.hospital_county,
    h.hospital_service_area,
    p.primary_payer,
    g.age_group,
    count(*)                                   as stays,
    round(sum(f.total_costs_usd), 0)           as total_cost_usd,
    round(sum(f.total_charges_usd), 0)         as total_charges_usd,
    round(avg(f.length_of_stay_days), 2)       as avg_stay_days
from {{ ref('fct_discharge') }} as f
join {{ ref('dim_hospital') }} as h using (hospital_key)
join {{ ref('dim_payer') }} as p using (payer_key)
join {{ ref('dim_patient_group') }} as g using (patient_group_key)
group by 1, 2, 3, 4
