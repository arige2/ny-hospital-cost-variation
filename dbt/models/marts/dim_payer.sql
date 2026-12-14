select distinct
    md5(primary_payer)                             as payer_key,
    primary_payer
from {{ ref('stg_sparcs__discharges') }}
