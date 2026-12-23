with unioned as (
    select * from {{ ref('stg_greenhouse_jobs') }}
    union all
    select * from {{ ref('stg_ashby_jobs') }}
    union all
    select * from {{ ref('stg_lever_jobs') }}
    union all
    select * from {{ ref('stg_comeet_jobs') }}
),

rules as (
    select
        priority,
        keyword_pattern,
        role_name,
        category
    from {{ ref('role_taxonomy') }}
),

enriched as (
    select
        u.snapshot_date,
        u.ingested_at_utc,
        u.run_id,
        u.source_ats,
        u.company_slug,
        u.company_name,
        u.onboarding_date,
        u.external_job_id,
        u.job_title as raw_title,
        coalesce(nullif(u.department_raw, ''), 'Unknown') as department_raw,
        u.location_raw,
        {{ normalize_city("u.location_raw") }} as city_normalized,
        coalesce(u.workplace_type_raw, 'unspecified') as workplace_type,
        u.published_at,
        u.updated_at,
        u.job_url,
        u.description_plain,
        u.payload_sha256,
        {{ extract_seniority("u.job_title") }} as seniority,
        {{ is_manager_role("u.job_title") }} as is_manager,
        {{ classify_ai_mention("u.job_title", "u.description_plain") }} as is_ai_mentioned,
        -- Deterministic cross-source job key for deduplication
        md5(
            concat_ws(
                '||',
                lower(trim(u.company_name)),
                regexp_replace(lower(trim(u.job_title)), '[^a-z0-9]+', ' '),
                lower({{ normalize_city("u.location_raw") }})
            )
        ) as cross_source_job_key,
        md5(concat_ws('||', u.source_ats, u.company_slug, u.external_job_id)) as source_job_key
    from unioned u
),

-- Match deterministically against raw_title first (no forced classification from generic departments)
rule_matches as (
    select
        e.*,
        r.role_name as matched_role_name,
        r.category as matched_category,
        row_number() over (
            partition by e.snapshot_date, e.source_job_key
            order by coalesce(r.priority, 999) asc
        ) as rule_rn
    from enriched e
    left join rules r
        on lower(e.raw_title) rlike r.keyword_pattern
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
    source_job_key,
    cross_source_job_key,
    raw_title,
    department_raw,
    coalesce(matched_role_name, 'Other/Unclassified') as role_name,
    coalesce(matched_category, 'Other/Unclassified') as category,
    seniority,
    is_manager,
    (matched_role_name is not null) as is_classified,
    location_raw,
    city_normalized,
    workplace_type,
    published_at,
    updated_at,
    job_url,
    description_plain,
    is_ai_mentioned,
    payload_sha256
from rule_matches
where rule_rn = 1
