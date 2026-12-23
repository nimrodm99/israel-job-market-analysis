select
    role_name,
    category,
    seniority,
    is_manager,
    count(*) as total_jobs,
    sum(case when is_open then 1 else 0 end) as open_jobs,
    sum(case when not is_open then 1 else 0 end) as closed_jobs,
    round(percentile_approx(days_open, 0.25), 1) as p25_days_open,
    round(percentile_approx(days_open, 0.50), 1) as median_days_open,
    round(percentile_approx(days_open, 0.75), 1) as p75_days_open,
    round(avg(days_open), 1) as avg_days_open,
    round(
        percentile_approx(case when not is_open then days_open end, 0.50),
        1
    ) as median_days_to_close
from {{ ref('fct_jobs') }}
group by role_name, category, seniority, is_manager
order by total_jobs desc
