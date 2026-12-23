with meta as (
    select
        slug as company_slug,
        company_name,
        ats as source_ats,
        cast(onboarding_date as date) as onboarding_date,
        sector
    from {{ ref('companies_metadata') }}
),

job_stats as (
    select
        company_slug,
        count(*) as total_jobs_ever_seen,
        sum(case when is_open then 1 else 0 end) as active_open_jobs,
        sum(case when is_ai_mentioned and is_open then 1 else 0 end) as active_ai_jobs,
        min(first_seen_date) as first_job_seen_date,
        max(last_seen_date) as last_job_seen_date
    from {{ ref('int_job_lifecycle') }}
    group by company_slug
)

select
    md5(m.company_slug) as company_key,
    m.company_slug,
    m.company_name,
    m.source_ats,
    m.sector,
    m.onboarding_date,
    coalesce(s.total_jobs_ever_seen, 0) as total_jobs_ever_seen,
    coalesce(s.active_open_jobs, 0) as active_open_jobs,
    coalesce(s.active_ai_jobs, 0) as active_ai_jobs,
    s.first_job_seen_date,
    s.last_job_seen_date
from meta m
left join job_stats s
    on m.company_slug = s.company_slug
