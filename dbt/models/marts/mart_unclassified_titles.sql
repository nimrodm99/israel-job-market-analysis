-- Tracks unmapped raw_title values so taxonomy coverage can be audited and improved over time.
select
    raw_title,
    department_raw,
    count(*) as job_count,
    count(distinct company_name) as company_count,
    min(first_seen_date) as first_seen_date,
    max(last_seen_date) as last_seen_date
from {{ ref('fct_jobs') }}
where not is_classified
group by raw_title, department_raw
order by job_count desc, raw_title asc
