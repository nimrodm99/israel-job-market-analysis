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
    where source_ats = 'ashby'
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
    coalesce(
        nullif(trim(get_json_object(raw_payload, '$.department')), ''),
        trim(get_json_object(raw_payload, '$.team'))
    ) as department_raw,
    trim(get_json_object(raw_payload, '$.location')) as location_raw,
    lower(trim(get_json_object(raw_payload, '$.workplaceType'))) as workplace_type_raw,
    to_timestamp(get_json_object(raw_payload, '$.publishedAt')) as published_at,
    cast(null as timestamp) as updated_at,
    trim(get_json_object(raw_payload, '$.jobUrl')) as job_url,
    coalesce(
        nullif(trim(get_json_object(raw_payload, '$.descriptionPlain')), ''),
        {{ strip_html("get_json_object(raw_payload, '$.descriptionHtml')") }}
    ) as description_plain
from src
