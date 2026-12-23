with distinct_categories as (
    select distinct category
    from {{ ref('int_job_lifecycle') }}
)

select
    md5(category) as category_key,
    category
from distinct_categories
