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
    where source_ats = 'greenhouse'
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
    trim(get_json_object(raw_payload, '$.title')) as job_title,
    trim(get_json_object(raw_payload, '$.departments[0].name')) as department_raw,
    trim(get_json_object(raw_payload, '$.location.name')) as location_raw,
    cast(null as string) as workplace_type_raw,
    to_timestamp(get_json_object(raw_payload, '$.first_published')) as published_at,
    to_timestamp(get_json_object(raw_payload, '$.updated_at')) as updated_at,
    trim(get_json_object(raw_payload, '$.absolute_url')) as job_url,
    {{ strip_html("get_json_object(raw_payload, '$.content')") }} as description_plain
from src
