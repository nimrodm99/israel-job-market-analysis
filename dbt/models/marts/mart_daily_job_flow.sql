with active_daily as (
    select
        snapshot_date as date_day,
        count(distinct job_key) as active_open_jobs,
        count(distinct case when is_ai_mentioned then job_key end) as active_ai_jobs
    from {{ ref('int_jobs_deduped') }}
    group by snapshot_date
),

opened_daily as (
    select
        first_seen_date as date_day,
        count(distinct case when not is_baseline_load then job_key end) as jobs_opened,
        count(distinct case when is_baseline_load then job_key end) as baseline_jobs_loaded
    from {{ ref('fct_jobs') }}
    group by first_seen_date
),

closed_daily as (
    select
        closed_date as date_day,
        count(distinct job_key) as jobs_closed
    from {{ ref('fct_jobs') }}
    where closed_date is not null
    group by closed_date
)

select
    d.date_day,
    d.year_month,
    d.day_name,
    coalesce(a.active_open_jobs, 0) as active_open_jobs,
    coalesce(a.active_ai_jobs, 0) as active_ai_jobs,
    coalesce(o.jobs_opened, 0) as jobs_opened,
    coalesce(o.baseline_jobs_loaded, 0) as baseline_jobs_loaded,
    coalesce(c.jobs_closed, 0) as jobs_closed,
    coalesce(o.jobs_opened, 0) - coalesce(c.jobs_closed, 0) as net_job_change,
    case
        when coalesce(a.active_open_jobs, 0) > 0
            then round(coalesce(a.active_ai_jobs, 0) * 100.0 / a.active_open_jobs, 2)
        else 0.0
    end as ai_mention_share_pct
from {{ ref('dim_date') }} d
left join active_daily a on d.date_day = a.date_day
left join opened_daily o on d.date_day = o.date_day
left join closed_daily c on d.date_day = c.date_day
order by d.date_day
