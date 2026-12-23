with date_bounds as (
    select
        coalesce(min(snapshot_date), current_date()) as start_date,
        coalesce(max(snapshot_date), current_date()) as end_date
    from {{ ref('int_jobs_deduped') }}
),

spine as (
    select explode(sequence(start_date, end_date, interval 1 day)) as date_day
    from date_bounds
)

select
    date_day,
    cast(date_format(date_day, 'yyyyMMdd') as int) as date_key,
    year(date_day) as year_num,
    quarter(date_day) as quarter_num,
    month(date_day) as month_num,
    date_format(date_day, 'yyyy-MM') as year_month,
    weekofyear(date_day) as iso_week_num,
    dayofweek(date_day) as day_of_week_num,
    date_format(date_day, 'EEEE') as day_name,
    dayofweek(date_day) in (6, 7) as is_israel_weekend
from spine
