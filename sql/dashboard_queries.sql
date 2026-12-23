-- Databricks SQL Dashboard Queries
-- Schema names match dbt/dbt_project.yml custom schemas (gold, silver_snapshots).

-- 1. Daily job flow (opened vs closed vs net change, excluding onboarding baseline)
SELECT
    date_day,
    active_open_jobs,
    jobs_opened,
    baseline_jobs_loaded,
    jobs_closed,
    net_job_change,
    ai_mention_share_pct
FROM gold.mart_daily_job_flow
ORDER BY date_day;

-- 2. Granular demand slice-and-dice by role_name, category, seniority, company, location
SELECT
    date_day,
    category,
    role_name,
    seniority,
    is_manager,
    city_normalized,
    company_name,
    active_open_jobs,
    ai_mentioned_jobs
FROM gold.mart_role_demand_daily
ORDER BY date_day DESC, active_open_jobs DESC;

-- 3. Median & IQR duration open by specific role_name, category, seniority, is_manager
SELECT
    role_name,
    category,
    seniority,
    is_manager,
    total_jobs,
    open_jobs,
    closed_jobs,
    p25_days_open,
    median_days_open,
    p75_days_open,
    median_days_to_close
FROM gold.mart_role_duration_stats
ORDER BY total_jobs DESC;

-- 4. Top hiring companies leaderboard
SELECT
    hiring_rank,
    company_name,
    source_ats,
    sector,
    active_open_jobs,
    active_ai_jobs,
    active_ai_share_pct,
    post_onboarding_jobs_opened,
    jobs_closed_total,
    avg_days_open
FROM gold.mart_top_hiring_companies
WHERE hiring_rank <= 20
ORDER BY hiring_rank ASC;

-- 5. Data & AI/ML skills deep dive
SELECT
    date_day,
    category,
    role_name,
    skill_name,
    skill_group,
    jobs_requiring_skill,
    role_open_jobs,
    skill_share_pct
FROM gold.mart_data_ai_skills_demand
ORDER BY date_day DESC, jobs_requiring_skill DESC;

-- 6. Taxonomy coverage audit: top unclassified raw titles
SELECT
    raw_title,
    department_raw,
    job_count,
    company_count,
    first_seen_date,
    last_seen_date
FROM gold.mart_unclassified_titles
ORDER BY job_count DESC
LIMIT 30;

-- 7. AI/ML mention share by category over time
SELECT
    date_day,
    category,
    total_open_jobs,
    ai_mentioned_jobs,
    ai_mention_share_pct
FROM gold.mart_ai_impact_daily
ORDER BY date_day, ai_mention_share_pct DESC;

-- 8. SCD2 attribute change audit
SELECT
    job_key,
    company_name,
    raw_title,
    role_name,
    category,
    seniority,
    is_manager,
    city_normalized,
    is_ai_mentioned,
    dbt_valid_from,
    dbt_valid_to
FROM silver_snapshots.snap_job_attributes_scd2
ORDER BY job_key, dbt_valid_from DESC;
