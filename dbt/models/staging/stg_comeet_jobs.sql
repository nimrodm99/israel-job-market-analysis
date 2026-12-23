with src as (
    select
        snapshot_date,
        ingested_at_utc,
        run_id,
        source_ats,
        company_slug,
        company_name,
        onboarding_date,
        external_job_id,
        api_url,
        payload_sha256,
        raw_payload
    from {{ source('bronze', 'bronze_job_snapshots') }}
    where source_ats = 'comeet'
)

select
    snapshot_date,
    ingested_at_utc,
    run_id,
    source_ats,
    company_slug,
    company_name,
    onboarding_date,
    external_job_id,
    api_url,
    payload_sha256,
    trim(get_json_object(raw_payload, '$.name')) as job_title,
    trim(get_json_object(raw_payload, '$.department')) as department_raw,
    coalesce(
        nullif(trim(get_json_object(raw_payload, '$.location.name')), ''),
        trim(get_json_object(raw_payload, '$.location.city'))
    ) as location_raw,
    lower(trim(get_json_object(raw_payload, '$.workplace_type'))) as workplace_type_raw,
    cast(null as timestamp) as published_at,
    to_timestamp(get_json_object(raw_payload, '$.time_updated')) as updated_at,
    coalesce(
        nullif(trim(get_json_object(raw_payload, '$.url_active_page')), ''),
        trim(get_json_object(raw_payload, '$.url_comeet_hosted_page'))
    ) as job_url,
    {{ strip_html(
        "concat_ws(' ', get_json_object(raw_payload, '$.details[0].value'), get_json_object(raw_payload, '$.details[1].value'), get_json_object(raw_payload, '$.details[2].value'))"
    ) }} as description_plain
from src
