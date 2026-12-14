with source as (
    select * from {{ source('raw', 'sparcs_discharges_2023') }}
),

cleaned as (
    select
        row_number() over (order by _source_file)                          as discharge_id,
        try_to_number(discharge_year)                                       as discharge_year,
        trim(hospital_service_area)                                         as hospital_service_area,
        trim(hospital_county)                                               as hospital_county,
        trim(permanent_facility_id)                                         as facility_id,
        trim(facility_name)                                                 as facility_name,
        age_group,
        gender,
        race,
        ethnicity,
        zip_code_3_digits                                                   as patient_zip3,
        type_of_admission,
        patient_disposition,
        try_to_number(regexp_replace(length_of_stay, '[^0-9]', ''))         as length_of_stay_days,
        contains(length_of_stay, '+')                                       as is_length_of_stay_capped,
        apr_drg_code,
        apr_drg_description,
        apr_mdc_code,
        apr_mdc_description,
        try_to_number(apr_severity_of_illness_code)                         as severity_code,
        apr_severity_of_illness                                             as severity_label,
        apr_risk_of_mortality                                               as mortality_risk_label,
        apr_medical_surgical                                                as medical_or_surgical,
        ccsr_diagnosis_code,
        ccsr_diagnosis_description,
        coalesce(payment_typology_1, 'Unknown')                             as primary_payer,
        emergency_department_indicator = 'Y'                                as came_through_er,
        try_to_number(replace(total_charges, ',', ''), 14, 2)               as total_charges_usd,
        try_to_number(replace(total_costs, ',', ''), 14, 2)                 as total_costs_usd,
        _source_file
    from source
)

select * from cleaned
