select distinct
    md5(concat_ws('|', age_group, gender, race, ethnicity)) as patient_group_key,
    age_group,
    gender,
    race,
    ethnicity
from {{ ref('stg_sparcs__discharges') }}
