select
    snapshot_date as date_day,
    category,
    role_name,
    seniority,
    is_manager,
    city_normalized,
    company_name,
    count(distinct job_key) as active_open_jobs,
    count(distinct case when is_ai_mentioned then job_key end) as ai_mentioned_jobs
from {{ ref('int_jobs_deduped') }}
group by
    snapshot_date,
    category,
    role_name,
    seniority,
    is_manager,
    city_normalized,
    company_name
order by snapshot_date, active_open_jobs desc
