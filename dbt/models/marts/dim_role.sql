with distinct_roles as (
    select distinct
        role_name,
        category,
        seniority,
        is_manager
    from {{ ref('int_job_lifecycle') }}
)

select
    md5(concat_ws('||', role_name, category, seniority, cast(is_manager as string))) as role_key,
    role_name,
    category,
    seniority,
    is_manager
from distinct_roles
