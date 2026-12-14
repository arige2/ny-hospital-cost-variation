select
    apr_drg_code                                   as drg_code,
    any_value(apr_drg_description)                 as drg_description,
    any_value(apr_mdc_code)                        as mdc_code,
    any_value(apr_mdc_description)                 as mdc_description,
    any_value(medical_or_surgical)                 as medical_or_surgical
from {{ ref('stg_sparcs__discharges') }}
group by apr_drg_code
