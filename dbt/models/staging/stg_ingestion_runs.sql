select
    run_id,
    snapshot_date,
    ingested_at_utc,
    boards_total,
    boards_ok,
    boards_failed,
    failure_ratio,
    israel_jobs_saved,
    status
from {{ source('bronze', 'bronze_ingestion_runs') }}
