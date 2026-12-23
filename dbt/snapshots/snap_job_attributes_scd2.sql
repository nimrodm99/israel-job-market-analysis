{% snapshot snap_job_attributes_scd2 %}

{{
    config(
        target_schema='silver_snapshots',
        unique_key='job_key',
        strategy='check',
        check_cols=['raw_title', 'role_name', 'category', 'seniority', 'is_manager', 'department_raw', 'city_normalized', 'is_ai_mentioned'],
        invalidate_hard_deletes=True
    )
}}

select
    job_key,
    source_ats,
    company_slug,
    company_name,
    raw_title,
    role_name,
    category,
    seniority,
    is_manager,
    department_raw,
    city_normalized,
    is_ai_mentioned,
    snapshot_date
from {{ ref('int_jobs_deduped') }}
where snapshot_date = (select max(snapshot_date) from {{ ref('int_jobs_deduped') }})

{% endsnapshot %}
