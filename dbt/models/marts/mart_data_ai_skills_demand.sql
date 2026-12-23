-- Deep-dive mart: deterministic skill demand for Data and AI/ML roles.
with target_jobs as (
    select
        snapshot_date,
        job_key,
        category,
        role_name,
        seniority,
        description_plain
    from {{ ref('int_jobs_deduped') }}
    where category in ('Data', 'AI/ML')
),

skills as (
    select
        skill_name,
        skill_group,
        keyword_pattern
    from {{ ref('skill_keywords') }}
),

matched as (
    select
        j.snapshot_date,
        j.category,
        j.role_name,
        s.skill_name,
        s.skill_group,
        j.job_key
    from target_jobs j
    inner join skills s
        on lower(coalesce(j.description_plain, '')) rlike s.keyword_pattern
),

totals as (
    select
        snapshot_date,
        category,
        role_name,
        count(distinct job_key) as role_open_jobs
    from target_jobs
    group by snapshot_date, category, role_name
)

select
    m.snapshot_date as date_day,
    m.category,
    m.role_name,
    m.skill_name,
    m.skill_group,
    count(distinct m.job_key) as jobs_requiring_skill,
    t.role_open_jobs,
    round(count(distinct m.job_key) * 100.0 / nullif(t.role_open_jobs, 0), 1) as skill_share_pct
from matched m
inner join totals t
    on m.snapshot_date = t.snapshot_date
    and m.category = t.category
    and m.role_name = t.role_name
group by
    m.snapshot_date,
    m.category,
    m.role_name,
    m.skill_name,
    m.skill_group,
    t.role_open_jobs
order by m.snapshot_date desc, jobs_requiring_skill desc
