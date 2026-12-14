select
    s.discharge_id,
    md5(coalesce(s.facility_id, 'UNKNOWN'))                         as hospital_key,
    s.apr_drg_code                                                  as drg_code,
    s.severity_code,
    md5(s.primary_payer)                                            as payer_key,
    md5(concat_ws('|', s.age_group, s.gender, s.race, s.ethnicity)) as patient_group_key,
    s.type_of_admission,
    s.patient_disposition,
    s.came_through_er,
    s.length_of_stay_days,
    s.is_length_of_stay_capped,
    s.total_charges_usd,
    s.total_costs_usd
from {{ ref('stg_sparcs__discharges') }} as s
