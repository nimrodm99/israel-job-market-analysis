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
- **64 חברות** (41 Greenhouse, 13 Comeet, 8 Ashby, 2 Lever), כולן עם משרות פעילות בישראל ב־baseline.
- **647 משרות פתוחות ייחודיות בישראל** אחרי dedup לפי `job_key` (ללא סינון ב־Bronze; כל משרה נשמרת כפי שפורסמה עם `raw_payload` מלא). כל האגרגציות בדשבורד מחושבות מהרשימה הייחודית, כך שסכומי קטגוריות/חברות/ATS שווים למספר הכותרת.

---

## 2. קטלוג ה־KPIs המלא

### א. מדדי נפח ותזרים שוק (Market Volume & Flow)
| KPI | נוסחה / הגדרה | טבלת מקור (Gold) | תובנה עסקית | זמינות |
|---|---|---|---|---|
| **Active Open Jobs** | `COUNT(DISTINCT job_key)` ב־`snapshot_date` האחרון | `mart_daily_job_flow` | גודל השוק הפעיל בלוח המנוטר | **זמין (647)** |
| **Jobs Opened (Daily)** | משרות עם `first_seen_date = D` ו־`is_baseline_load = FALSE` | `mart_daily_job_flow` | פתיחות חדשות אמיתיות (ללא הטעינה הראשונית של חברה) | מיום 2+ |
| **Jobs Closed (Daily)** | משרות שנעדרו מ־`max(snapshot_date)` (`closed_date = last_seen_date + 1`) | `mart_daily_job_flow` | משרות שנסגרו / אוישו / הוקפאו | מיום 2+ |
| **Net Job Change** | `jobs_opened - jobs_closed` | `mart_daily_job_flow` | האם השוק מתרחב או מצטמצם | מיום 2+ |
| **Baseline Jobs Loaded** | משרות ש־`first_seen_date = onboarding_date` | `mart_daily_job_flow` | בידוד הטיית הוספת חברות חדשות | **זמין (647)** |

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
| **AI/ML Mention Share (%)** | `ai_mentioned_jobs * 100 / active_open_jobs` | `mart_ai_impact_daily` | שיעור המשרות שמזכירות AI/ML/GenAI/LLM/RAG לפי קטגוריה ולאורך זמן | **זמין (36.0% / 233 משרות)** |
| **Data & AI/ML Role Mix** | ספירת משרות לפי `role_name` נפרד (`Data Engineer`, `Analytics Engineer`, `BI Developer`, `ETL Developer`, `DBA`, `Data Scientist`, `AI/GenAI Engineer`, `ML Engineer`, ...) | `mart_role_demand_daily` | אילו תפקידים ספציפיים מבוקשים ביותר בתוך Data ו־AI/ML | **זמין (58 משרות: 44 AI/ML, 14 Data)** |
| **Top Skill Demand (%)** | `jobs_requiring_skill * 100 / role_open_jobs` (36 מילות מפתח ב־`skill_keywords.csv`) | `mart_data_ai_skills_demand` | אילו טכנולוגיות חובה/יתרון (Python, SQL, Spark, Databricks, LLM, RAG) | **זמין** |

### ד. מדדי איכות נתונים ותפעול (Data Quality & Pipeline Health)
| KPI | נוסחה / הגדרה | טבלת מקור | יעד / SLA | מצב נוכחי |
|---|---|---|---|---|
| **Board Success Rate (%)** | `boards_ok * 100 / boards_total` | `bronze_ingestion_runs` | `>= 95%` (כשל ריצה מעל `25%` כשלים) | **64/64 לוחות עם משרות IL ב־baseline** |
| **Taxonomy Coverage (%)** | `classified_jobs * 100 / total_open_jobs` | `fct_jobs` / `mart_unclassified_titles` | מעל `75%` עם דוח ביקורת ללא סיווג כפוי | **86.2% (558/647)** |
| **Source Freshness** | שעות מאז `MAX(ingested_at_utc)` | `dbt source freshness` | `warn: 26h`, `error: 50h` | מוגדר |
| **Duplicate Collapse Count** | `duplicate_record_count` ב־`int_jobs_deduped` | `int_jobs_deduped` | `0` כפילויות אחרי dedup | **0 כפילויות** |
| **SCD2 Change Tracking** | מספר גרסאות ל־`job_key` ב־`snap_job_attributes_scd2` | `silver_snapshots` | זיהוי שינויי כותרת/קטגוריה/עיר/AI | פעיל |

> **למה אין KPI של "כמות מועמדים למשרה"?** מדד זה קיים רק ב־LinkedIn (אסור לגירוד). במקום להמציא נתונים, הוחלף במדדים אמיתיים עקיפים: `median_days_open`, `jobs_closed`, ו־`turnover`.

---

## 3. ממצאי Baseline אמיתיים (23 בדצמבר 2026)

- **סה"כ משרות פתוחות ייחודיות בישראל:** `647` ב־`64` חברות (`354` Greenhouse, `231` Comeet, `46` Ashby, `16` Lever).
- **כיסוי טקסונומיה דטרמיניסטית:** `558/647` (**86.2%**), `89` משרות ב־`Other/Unclassified` ללא סיווג כפוי.
- **תפקידים ניהוליים (`is_manager = true`):** `91` משרות (לא כולל Product/Project/Account/CSM/Marketing Manager).
- **משרות שמזכירות AI/ML/GenAI:** `233` (**36.0%**). קטגוריות מובילות: Software ‏(123), Other/Unclassified ‏(89), Product ‏(76), GTM ‏(74), Platform/Infrastructure ‏(54), Finance ‏(45), AI/ML ‏(44), Data ‏(14).
- **חלוקת עיר/אזור מובילה:** תל אביב (`412`, 63.7%), Other Israel (`76`), ישראל לא מפורט (`45`), Remote - Israel (`24`), הרצליה (`23`), חיפה (`23`).
- **חברות מגייסות מובילות:** CommIT (50) ושני מעסיקי Comeet נוספים בראש הרשימה, Cato Networks (40), Nebius (40), VAST Data (39), KPMG Israel (38), Wiz (28), Lemonade (22), Payoneer (22), JFrog (21), Via (21).
- **הכישורים המובילים ב־Data ו־AI/ML (`58` משרות):**
  `Python` (62.1%), `LLM / GenAI` (53.4%), `AWS` (46.6%), `RAG` (29.3%), `OpenAI / Anthropic` (29.3%), `SQL` (29.3%), `GCP` (29.3%), `Azure` (25.9%), `Go` (24.1%), `LangChain / LangGraph` (22.4%), `Spark` (20.7%), `Databricks` (15.5%).

---

## 4. ארכיטקטורה וזרימת נתונים (Medallion)

1. **Bronze (`bronze`):** קבצי snapshot יומיים idempotent עם `raw_payload` JSON מלא, `payload_sha256`, `run_id`, ו־`ingested_at_utc`.
2. **Silver Staging (`silver_staging`, Views):** פריסת JSON ייחודית לכל ATS (`stg_greenhouse_jobs`, `stg_comeet_jobs`, `stg_ashby_jobs`, `stg_lever_jobs`, `stg_ingestion_runs`).
3. **Silver Intermediate (`silver_int`, Tables):**
   - `int_jobs_unioned`: איחוד + סיווג דטרמיניסטי דרך `seeds/role_taxonomy.csv` + `seniority` + `is_manager` + `is_ai_mentioned`.
   - `int_jobs_deduped`: זיהוי כפילויות בין מקורות שונים (`cross_source_job_key`).
   - `int_job_lifecycle`: חישוב `first_seen_date`, `last_seen_date`, `closed_date`, `days_open`, `is_baseline_load`.
4. **Silver Snapshots (`silver_snapshots`, SCD2):** `snap_job_attributes_scd2` (`strategy='check'`).
5. **Gold (`gold`, Star Schema + Marts):** `dim_date`, `dim_company`, `dim_category`, `dim_role`, `fct_jobs` + 8 מרטים אנליטיים.

---

## 5. טקסונומיית התפקידים הדטרמיניסטית

- מנוהלת כ־Seed בגיט: `dbt/seeds/role_taxonomy.csv` (76 כללים ו־aliases עם `priority`), לצד `skill_keywords.csv` ‏(36 כישורים) ו־`title_translations_he_en.csv` ‏(57 תרגומי כותרות HE→EN, כשהכותרת הגולמית נשמרת verbatim).
- 12 קטגוריות: `Data`, `AI/ML`, `Software`, `Platform/Infrastructure`, `Cybersecurity`, `QA`, `Product`, `Design`, `GTM`, `Business Operations`, `Finance`, `Banking` (בנוסף ל־`Other/Unclassified`).
- כללי הפרדה מפורשים:
  - `Data Engineer`, `Analytics Engineer`, `BI Developer`, `ETL Developer`, `DBA`, `Data Scientist` — מופרדים במפורש.
  - `Product Manager` → `Product`; `Product Analyst` → `Data`; `Business Analyst` / `Systems Analyst` → `Product`.
  - `Marketing Analyst` → `GTM`; `FP&A` / `Operations` / `Fraud-Risk Analyst` → `Business Operations`; `SOC Analyst` → `Cybersecurity`.
- רמת בכירות (`seniority`) נמדדת בנפרד (`Junior`, `Mid`, `Senior`, `Staff`, `Principal`, `Lead`, `Manager`, `Director`, `VP`, `Unknown`).

---

## 6. דשבורד, PWA ותיעוד

- **דשבורד חי:** https://nimrodm99.github.io/israel-job-market-analysis/ — EN/HE עם RTL, מצב **Light/Dark** (נשמר ב־`localStorage`, ברירת מחדל לפי מערכת ההפעלה), וכפתור **התקן כאפליקציה** במובייל.
- **PWA:** `docs/manifest.webmanifest` + `docs/sw.js` (network-first ל־JSON היומי, cache-first ל־app shell) + אייקונים (`docs/icons/`). קבצי ה־PNG וה־PDF נוצרים מחדש ב־CI ‏(`.github/workflows/docs-assets.yml`) מהמקורות הטקסטואליים, כך שאין צורך לדחוף בינארי ידנית.
- **דוח PDF:** `docs/israel-job-market-warehouse-report.pdf`, נוצר מ־`docs/report.html` (מקור עריך) באותו workflow.
- **עקביות מדדים:** `ingestion/export_dashboard_data.py` מחשב את כל האגרגציות מהרשימה הייחודית אחרי dedup; CI בודק שסכומי הקטגוריות/ATS שווים ל־`total_open_jobs`.
