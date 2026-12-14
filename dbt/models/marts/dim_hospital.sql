select
    md5(coalesce(facility_id, 'UNKNOWN'))          as hospital_key,
    coalesce(facility_id, 'UNKNOWN')               as facility_id,
    any_value(facility_name)                       as facility_name,
    any_value(hospital_county)                     as hospital_county,
    any_value(hospital_service_area)               as hospital_service_area
from {{ ref('stg_sparcs__discharges') }}
group by coalesce(facility_id, 'UNKNOWN')
