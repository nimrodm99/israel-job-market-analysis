-- Computes job lifecycle dates from daily snapshots.
-- A posting absent from the latest global snapshot date is considered closed.
-- `is_baseline_load` flags roles first seen on a company's onboarding_date so
-- they are excluded from "newly opened" spikes.
with bounds as (
    select
        min(snapshot_date) as min_snapshot_date,
        max(snapshot_date) as max_snapshot_date
    from {{ ref('int_jobs_deduped') }}
),

latest_attr as (
    select
        *,
        row_number() over (
            partition by job_key
            order by snapshot_date desc, ingested_at_utc desc
        ) as latest_rn
    from {{ ref('int_jobs_deduped') }}
),

agg as (
    select
        job_key,
        min(snapshot_date) as first_seen_date,
        max(snapshot_date) as last_seen_date,
        count(distinct snapshot_date) as snapshots_observed,
        max(case when is_ai_mentioned then 1 else 0 end) = 1 as ever_ai_mentioned
    from {{ ref('int_jobs_deduped') }}
    group by job_key
)

select
    a.job_key,
    l.source_ats,
    l.company_slug,
    l.company_name,
    l.onboarding_date,
    l.external_job_id,
    l.raw_title,
    l.department_raw,
    l.role_name,
    l.category,
    l.seniority,
    l.is_manager,
    l.is_classified,
    l.location_raw,
    l.city_normalized,
    l.workplace_type,
    l.published_at,
    l.updated_at,
    l.job_url,
    l.is_ai_mentioned,
    a.ever_ai_mentioned,
    a.first_seen_date,
    a.last_seen_date,
    a.snapshots_observed,
    (a.last_seen_date = b.max_snapshot_date) as is_open,
    case
        when a.last_seen_date = b.max_snapshot_date then cast(null as date)
        else date_add(a.last_seen_date, 1)
    end as closed_date,
    datediff(
        case
            when a.last_seen_date = b.max_snapshot_date then b.max_snapshot_date
            else date_add(a.last_seen_date, 1)
        end,
        a.first_seen_date
    ) + 1 as days_open,
    (a.first_seen_date = l.onboarding_date) as is_baseline_load,
    l.duplicate_record_count,
    l.distinct_source_count,
    b.max_snapshot_date as warehouse_as_of_date
from agg a
inner join latest_attr l
    on a.job_key = l.job_key
    and l.latest_rn = 1
cross join bounds b
