-- Every observed job must be open for at least 1 day.
select
    job_key,
    days_open
from {{ ref('fct_jobs') }}
where days_open < 1
