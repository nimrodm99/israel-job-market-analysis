-- Tracks AI/ML/GenAI mention share by category over time.
select
    snapshot_date as date_day,
    category,
    count(distinct job_key) as total_open_jobs,
    count(distinct case when is_ai_mentioned then job_key end) as ai_mentioned_jobs,
    round(
        count(distinct case when is_ai_mentioned then job_key end) * 100.0
        / nullif(count(distinct job_key), 0),
        2
    ) as ai_mention_share_pct
from {{ ref('int_jobs_deduped') }}
group by snapshot_date, category
order by snapshot_date, ai_mention_share_pct desc
