select distinct
    severity_code,
    severity_label
from {{ ref('stg_sparcs__discharges') }}
