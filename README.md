# Israel Job Market Warehouse

A daily batch Data Engineering portfolio project that collects open tech positions in Israel from **official, keyless public ATS APIs**, lands idempotent daily snapshots in **Databricks Delta Bronze** (Free Edition), models them into a **Star Schema + SCD Type 2 + daily analytical marts** with **dbt Core**, and publishes a live summary dashboard on **GitHub Pages**.

> **Batch pipeline** — scheduled once daily via GitHub Actions. No streaming is claimed or used.

## Architecture

```mermaid
flowchart LR
    subgraph Sources["Public Keyless ATS APIs (No Scraping)"]
        GH["Greenhouse API (33 boards)"]
        AB["Ashby API (5 boards)"]
        LV["Lever API (2 boards)"]
    end

    subgraph Orchestration["GitHub Actions (Daily 05:00 UTC)"]
        ING["ingestion/fetch_jobs.py\n(1 req/s, backoff, raw JSON)"]
        LOAD["ingestion/load_to_databricks.py\n(Idempotent partition replace)"]
        ALERT["On failure: auto-open\nGitHub Issue alert"]
    end

    subgraph Databricks["Databricks Free Edition (Medallion)"]
        BRZ["bronze.bronze_job_snapshots\nbronze.bronze_ingestion_runs"]
        STG["silver_staging (views)\nstg_greenhouse / ashby / lever"]
        INT["silver_int (tables)\nint_jobs_unioned / deduped / lifecycle"]
        SCD["silver_snapshots (SCD2)\nsnap_job_attributes_scd2"]
        GLD["gold (Star Schema + Marts)\nfct_jobs, dim_*, mart_*"]
    end

    subgraph Serve["Analytics & Docs"]
        DASH["GitHub Pages Dashboard\n(docs/index.html)"]
        SQL["Databricks SQL\n(sql/dashboard_queries.sql)"]
        DOCS["dbt Docs & Lineage"]
    end

    GH & AB & LV --> ING
    ING --> LOAD --> BRZ
    ING -.-> ALERT
    BRZ --> STG --> INT --> GLD
    INT --> SCD
    GLD --> SQL & DASH & DOCS
```

## Data Sources & Provenance

All data comes from **real, publicly documented, keyless employer ATS APIs** — **zero scraping, zero LinkedIn, zero fabricated rows**.

| Source | Endpoint | Boards Verified | Open IL Jobs (2026-12-23) | Stable ID | Rate Limit Policy |
|---|---|---:|---:|---|---|
| **Greenhouse** | `boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true` | 33 | 353 | `id` (integer) | 1 req/sec + backoff |
| **Ashby** | `api.ashbyhq.com/posting-api/job-board/{slug}` | 5 | 33 | `id` (UUID) | 1 req/sec + backoff |
| **Lever** | `api.lever.co/v0/postings/{slug}?mode=json` | 2 | 16 | `id` (UUID) | 1 req/sec (`robots.txt`) |
| **Total** | | **40** | **402** | | |

**Explicitly excluded sources:**
- **LinkedIn:** Forbidden by ToS and blocked against automated collection.
- **Israeli job boards (AllJobs, Drushim, JobMaster):** No documented public API or RSS feed; excluded to keep provenance 100% legitimate.
- **Applicant count metric:** Only available inside LinkedIn; intentionally omitted and replaced with indirect proxies (`median_days_open`, daily churn, AI/ML mention share).
- **Scope note:** This warehouse tracks a representative panel of 40 Israeli tech companies and global R&D centers in Israel — not the entire Israeli labor market.

## First Snapshot Highlights (2026-12-23)

- **402** open jobs across **40/40** verified boards (0 failures)
- **181** postings (**45.0%**) explicitly mention AI/ML/GenAI terms
- Top categories: Software Engineering (98), Other (62), Security (61), Product & Design (48), Data & AI (33 — **90.9%** AI mention rate)
- Top location: Tel Aviv (**290** open roles)

## Project Structure

```text
├── config/companies.yml                  # Verified 40-company panel & onboarding_date
├── ingestion/
│   ├── fetch_jobs.py                     # Polite API fetcher -> atomic JSONL snapshot
│   └── load_to_databricks.py             # Idempotent Delta Bronze loader
├── dbt/
│   ├── dbt_project.yml
│   ├── profiles.yml.example
│   ├── macros/                           # HTML strip, city norm, AI classifier, seniority
│   ├── seeds/                            # companies_metadata.csv, role_category_rules.csv
│   ├── snapshots/                        # snap_job_attributes_scd2.sql
│   ├── models/
│   │   ├── staging/                      # sources.yml (freshness) + per-ATS views
│   │   ├── intermediate/                 # union, cross-source dedup, lifecycle + unit test
│   │   └── marts/                        # Star schema (fct_jobs, dim_*) + 5 daily marts
│   └── tests/                            # Singular data quality tests
├── sql/dashboard_queries.sql             # Databricks SQL queries for BI tiles
├── docs/
│   ├── index.html                        # Static GitHub Pages dashboard
│   ├── data/latest_metrics.json          # Real snapshot aggregates
│   └── interview-notes.md                # Hebrew design decisions & scaling notes
├── data/samples/                         # Compact real sample for offline CI validation
└── .github/workflows/
    ├── daily_ingest.yml                  # Scheduled daily ingestion + failure issue alert
    └── ci.yml                            # Offline CI validation (Python + sample + dbt parse)
```

## Quick Start

### 1. Local setup

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env  # fill in Databricks Free Edition credentials
```

### 2. Run daily ingestion

```bash
python -m ingestion.fetch_jobs \
  --config config/companies.yml \
  --output-dir data/bronze \
  --summary-dir data/runs

# Optional: load to Databricks Delta Bronze
python -m ingestion.load_to_databricks \
  --snapshot-file data/bronze/snapshot_date=$(date -u +%Y-%m-%d)/jobs.jsonl \
  --summary-file data/runs/$(date -u +%Y-%m-%d)_summary.json
```

### 3. Run dbt (Databricks Free Edition)

```bash
cd dbt
cp profiles.yml.example ~/.dbt/profiles.yml
dbt seed
dbt snapshot
dbt build
dbt docs generate
```

### 4. GitHub Actions Secrets (for automated daily runs)

Add these repository secrets in GitHub Settings:
- `DATABRICKS_HOST`
- `DATABRICKS_HTTP_PATH`
- `DATABRICKS_TOKEN`

Optional repository variables:
- `DATABRICKS_CATALOG` (default: `workspace`)
- `DATABRICKS_BRONZE_SCHEMA` (default: `bronze`)

## Key Modeling Highlights

- **Cross-source deduplication:** Canonical `job_key` built from normalized `(company_name, job_title, city)`.
- **Onboarding baseline protection:** Roles first seen on a company's `onboarding_date` are flagged with `is_baseline_load = true` so adding new companies never creates fake "newly opened" spikes.
- **SCD Type 2:** `snap_job_attributes_scd2` tracks changes in job title, category, department, city, and AI flag over time.
- **Testing & Observability:** `not_null`, `unique`, `accepted_values`, `relationships`, 3 singular SQL tests, 1 dbt unit test (`int_job_lifecycle`), source freshness checks, and automatic GitHub Issue creation on pipeline failure.
