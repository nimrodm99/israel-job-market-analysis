-- Closed date must never precede the date the job was first observed.
select
    job_key,
    first_seen_date,
    closed_date
from {{ ref('fct_jobs') }}
where closed_date is not null
  and closed_date < first_seen_date
