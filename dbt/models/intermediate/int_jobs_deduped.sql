-- Deduplicates identical postings observed on the same snapshot_date
-- across multiple ATS sources or duplicated req IDs within the same company.
with ranked as (
    select
        *,
        count(*) over (
            partition by snapshot_date, cross_source_job_key
        ) as duplicate_record_count,
        count(distinct source_ats) over (
            partition by snapshot_date, cross_source_job_key
        ) as distinct_source_count,
        row_number() over (
            partition by snapshot_date, cross_source_job_key
            order by
                case when description_plain is not null and length(description_plain) > 50 then 0 else 1 end,
                case when published_at is not null then 0 else 1 end,
                updated_at desc nulls last,
                ingested_at_utc desc,
                source_job_key asc
        ) as rn
    from {{ ref('int_jobs_unioned') }}
)

select
    snapshot_date,
    ingested_at_utc,
    run_id,
    cross_source_job_key as job_key,
    source_job_key,
    source_ats,
    company_slug,
    company_name,
    onboarding_date,
    external_job_id,
    raw_title,
    department_raw,
    role_name,
    category,
    seniority,
    is_manager,
    is_classified,
    location_raw,
    city_normalized,
    workplace_type,
    published_at,
    updated_at,
    job_url,
    description_plain,
    is_ai_mentioned,
    payload_sha256,
    duplicate_record_count,
    distinct_source_count
from ranked
where rn = 1
