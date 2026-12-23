-- After cross-source deduplication, each job_key may appear at most once per snapshot_date.
select
    snapshot_date,
    job_key,
    count(*) as row_count
from {{ ref('int_jobs_deduped') }}
group by snapshot_date, job_key
having count(*) > 1
