select
    c.company_name,
    c.source_ats,
    c.sector,
    c.onboarding_date,
    c.active_open_jobs,
    c.active_ai_jobs,
    round(
        c.active_ai_jobs * 100.0 / nullif(c.active_open_jobs, 0),
        2
    ) as active_ai_share_pct,
    count(distinct case when not f.is_baseline_load then f.job_key end) as post_onboarding_jobs_opened,
    count(distinct case when not f.is_open then f.job_key end) as jobs_closed_total,
    round(avg(f.days_open), 1) as avg_days_open,
    dense_rank() over (order by c.active_open_jobs desc, c.company_name asc) as hiring_rank
from {{ ref('dim_company') }} c
left join {{ ref('fct_jobs') }} f
    on c.company_key = f.company_key
group by
    c.company_name,
    c.source_ats,
    c.sector,
    c.onboarding_date,
    c.active_open_jobs,
    c.active_ai_jobs
order by hiring_rank asc
