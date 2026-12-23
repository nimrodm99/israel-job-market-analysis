# תיעוד פרויקט ומדדי KPI — Israel Job Market Warehouse

> מסמך זה מרכז את הדוקומנטציה העסקית והטכנית של הפרויקט **Israel Job Market Warehouse** (Batch יומי, **dbt Core + Databricks Free Edition**, מקורות ATS ציבוריים נקיים בלבד — ללא LinkedIn וללא Scraping).

---

## 1. מטרת הפרויקט והיקף שלב 1

לאסוף מדי יום צילום מצב (snapshot) של כל המשרות הפתוחות בישראל מחברות הייטק ישראליות ומרכזי פיתוח גלובליים, ולמדוד לאורך זמן:
- כמה משרות פתוחות, נפתחו ונסגרו מדי יום.
- כמה זמן משרה נשארת פתוחה (חציון וטווח בין־רבעוני).
- מה הביקוש לפי **תפקיד ספציפי** (`role_name`), **קטגוריה** (`category`), **רמת בכירות** (`seniority`), **חברה** ו**מיקום**.
- אילו חברות מגייסות הכי הרבה ומה רמת התחלופה שלהן.
- מהי השפעת ה־**AI/ML/GenAI** על הביקוש לתפקידים ואילו כישורים טכנולוגיים מבוקשים ביותר ב־**Data** ו־**AI/ML**.

**היקף מאומת (Baseline: 23.12.2026):**
- **40 חברות** (33 Greenhouse, 5 Ashby, 2 Lever) — **40/40 הצליחו (0 כשלים)**.
- **402 משרות פתוחות ייחודיות בישראל** (ללא סינון ב־Bronze; כל משרה נשמרת כפי שפורסמה עם `raw_payload` מלא).

---

## 2. קטלוג ה־KPIs המלא

### א. מדדי נפח ותזרים שוק (Market Volume & Flow)
| KPI | נוסחה / הגדרה | טבלת מקור (Gold) | תובנה עסקית | זמינות |
|---|---|---|---|---|
| **Active Open Jobs** | `COUNT(DISTINCT job_key)` ב־`snapshot_date` האחרון | `mart_daily_job_flow` | גודל השוק הפעיל בלוח המנוטר | **זמין (402)** |
| **Jobs Opened (Daily)** | משרות עם `first_seen_date = D` ו־`is_baseline_load = FALSE` | `mart_daily_job_flow` | פתיחות חדשות אמיתיות (ללא הטעינה הראשונית של חברה) | מיום 2+ |
| **Jobs Closed (Daily)** | משרות שנעדרו מ־`max(snapshot_date)` (`closed_date = last_seen_date + 1`) | `mart_daily_job_flow` | משרות שנסגרו / אוישו / הוקפאו | מיום 2+ |
| **Net Job Change** | `jobs_opened - jobs_closed` | `mart_daily_job_flow` | האם השוק מתרחב או מצטמצם | מיום 2+ |
| **Baseline Jobs Loaded** | משרות ש־`first_seen_date = onboarding_date` | `mart_daily_job_flow` | בידוד הטיית הוספת חברות חדשות | **זמין (402)** |

### ב. מדדי משך פתיחה וקצב גיוס (Hiring Velocity & Duration)
| KPI | נוסחה / הגדרה | טבלת מקור (Gold) | תובנה עסקית | זמינות |
|---|---|---|---|---|
| **Median Days Open (p50)** | `PERCENTILE_APPROX(days_open, 0.50)` | `mart_role_duration_stats` | כמה זמן חציוני לוקח למלא תפקיד / כמה זמן הוא "יושב" באוויר | מדויק אחרי 14–30 יום |
| **IQR Days Open (p25 / p75)** | `p25_days_open`, `p75_days_open` | `mart_role_duration_stats` | פיזור זמני הגיוס (אילו תפקידים נסגרים מהר מול תקועים) | מדויק אחרי 14–30 יום |
| **Median Days to Close** | חציון `days_open` רק למשרות סגורות (`NOT is_open`) | `mart_role_duration_stats` | זמן מילוי בפועל ללא הטיה של משרות פתוחות | אחרי שנצברות סגירות |
| **Turnover Rate (חברות)** | `jobs_closed_total / active_open_jobs` | `mart_top_hiring_companies` | חלופה עקיפה לתחרות/קצב איוש (במקום מספר מועמדים) | מיום 14+ |

### ג. מדדי השפעת AI וניתוח עומק Data & AI/ML
| KPI | נוסחה / הגדרה | טבלת מקור (Gold) | תובנה עסקית | זמינות |
|---|---|---|---|---|
| **AI/ML Mention Share (%)** | `ai_mentioned_jobs * 100 / active_open_jobs` | `mart_ai_impact_daily` | שיעור המשרות שמזכירות AI/ML/GenAI/LLM/RAG לפי קטגוריה ולאורך זמן | **זמין (45.0% / 181 משרות)** |
| **Data & AI/ML Role Mix** | ספירת משרות לפי `role_name` נפרד (`Data Engineer`, `Analytics Engineer`, `BI Developer`, `ETL Developer`, `DBA`, `Data Scientist`, `AI/GenAI Engineer`, `ML Engineer`, ...) | `mart_role_demand_daily` | אילו תפקידים ספציפיים מבוקשים ביותר בתוך Data ו־AI/ML | **זמין (35 משרות: 25 AI/ML, 10 Data)** |
| **Top Skill Demand (%)** | `jobs_requiring_skill * 100 / role_open_jobs` (36 מילות מפתח ב־`skill_keywords.csv`) | `mart_data_ai_skills_demand` | אילו טכנולוגיות חובה/יתרון (Python, SQL, Spark, Databricks, LLM, RAG) | **זמין** |

### ד. מדדי איכות נתונים ותפעול (Data Quality & Pipeline Health)
| KPI | נוסחה / הגדרה | טבלת מקור | יעד / SLA | מצב נוכחי |
|---|---|---|---|---|
| **Board Success Rate (%)** | `boards_ok * 100 / boards_total` | `bronze_ingestion_runs` | `>= 95%` (כשל ריצה מעל `25%` כשלים) | **100% (40/40)** |
| **Taxonomy Coverage (%)** | `classified_jobs * 100 / total_open_jobs` | `fct_jobs` / `mart_unclassified_titles` | מעל `75%` עם דוח ביקורת ללא סיווג כפוי | **77.1% (310/402)** |
| **Source Freshness** | שעות מאז `MAX(ingested_at_utc)` | `dbt source freshness` | `warn: 26h`, `error: 50h` | מוגדר |
| **Duplicate Collapse Count** | `duplicate_record_count` ב־`int_jobs_deduped` | `int_jobs_deduped` | `0` כפילויות אחרי dedup | **0 כפילויות** |
| **SCD2 Change Tracking** | מספר גרסאות ל־`job_key` ב־`snap_job_attributes_scd2` | `silver_snapshots` | זיהוי שינויי כותרת/קטגוריה/עיר/AI | פעיל |

> **למה אין KPI של "כמות מועמדים למשרה"?** מדד זה קיים רק ב־LinkedIn (אסור לגירוד). במקום להמציא נתונים, הוחלף במדדים אמיתיים עקיפים: `median_days_open`, `jobs_closed`, ו־`turnover`.

---

## 3. ממצאי Baseline אמיתיים (23 בדצמבר 2026)

- **סה"כ משרות פתוחות בישראל:** `402` ב־`40` חברות (`353` Greenhouse, `33` Ashby, `16` Lever).
- **כיסוי טקסונומיה דטרמיניסטית:** `310/402` (**77.1%**), `92` משרות ב־`Other/Unclassified` ללא סיווג כפוי.
- **תפקידים ניהוליים (`is_manager = true`):** `56` משרות (לא כולל Product/Project/Account/CSM/Marketing Manager).
- **משרות שמזכירות AI/ML/GenAI:** `181` (**45.0%**).
- **חלוקת עיר/אזור מובילה:** תל אביב (`290`, 72.1%), ישראל לא מפורט (`29`), Remote - Israel (`27`), הרצליה (`20`).
- **חברות מגייסות מובילות:** Cato Networks (45), Nebius (41), Wiz (28), Lemonade (22), Payoneer (22), Via (22), JFrog (21), AppsFlyer (19), Riskified (19), NICE (17).
- **12 הכישורים המובילים ב־Data ו־AI/ML (`35` משרות):**
  `Python` (65.7%), `LLM / GenAI` (54.3%), `AWS` (45.7%), `SQL` (37.1%), `RAG` (34.3%), `OpenAI / Anthropic` (31.4%), `Go` (25.7%), `Spark` (25.7%), `PyTorch` (25.7%), `Airflow` (22.9%), `Snowflake` (20.0%), `Databricks` (20.0%).

---

## 4. ארכיטקטורה וזרימת נתונים (Medallion)

1. **Bronze (`bronze`):** קבצי snapshot יומיים idempotent עם `raw_payload` JSON מלא, `payload_sha256`, `run_id`, ו־`ingested_at_utc`.
2. **Silver Staging (`silver_staging`, Views):** פריסת JSON ייחודית לכל ATS (`stg_greenhouse_jobs`, `stg_ashby_jobs`, `stg_lever_jobs`, `stg_ingestion_runs`).
3. **Silver Intermediate (`silver_int`, Tables):**
   - `int_jobs_unioned`: איחוד + סיווג דטרמיניסטי דרך `seeds/role_taxonomy.csv` + `seniority` + `is_manager` + `is_ai_mentioned`.
   - `int_jobs_deduped`: זיהוי כפילויות בין מקורות שונים (`cross_source_job_key`).
   - `int_job_lifecycle`: חישוב `first_seen_date`, `last_seen_date`, `closed_date`, `days_open`, `is_baseline_load`.
4. **Silver Snapshots (`silver_snapshots`, SCD2):** `snap_job_attributes_scd2` (`strategy='check'`).
5. **Gold (`gold`, Star Schema + Marts):** `dim_date`, `dim_company`, `dim_category`, `dim_role`, `fct_jobs` + 8 מרטים אנליטיים.

---

## 5. טקסונומיית התפקידים הדטרמיניסטית

- מנוהלת כ־Seed בגיט: `dbt/seeds/role_taxonomy.csv` (72 כללים ו־aliases עם `priority`).
- 10 קטגוריות: `Data`, `AI/ML`, `Software`, `Platform/Infrastructure`, `Cybersecurity`, `QA`, `Product`, `Design`, `GTM`, `Business Operations` (בנוסף ל־`Other/Unclassified`).
- כללי הפרדה מפורשים:
  - `Data Engineer`, `Analytics Engineer`, `BI Developer`, `ETL Developer`, `DBA`, `Data Scientist` — מופרדים במפורש.
  - `Product Manager` → `Product`; `Product Analyst` → `Data`; `Business Analyst` / `Systems Analyst` → `Product`.
  - `Marketing Analyst` → `GTM`; `FP&A` / `Operations` / `Fraud-Risk Analyst` → `Business Operations`; `SOC Analyst` → `Cybersecurity`.
- רמת בכירות (`seniority`) נמדדת בנפרד (`Junior`, `Mid`, `Senior`, `Staff`, `Principal`, `Lead`, `Manager`, `Director`, `VP`, `Unknown`).
