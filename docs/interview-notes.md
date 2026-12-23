# הערות לראיון עבודה — Israel Job Market Warehouse

מסמך זה מסכם את החלטות הארכיטקטורה, המידול, הפשרות והלקחים מהפרויקט — כפי שהייתי מציג אותו בראיון לתפקיד Senior / Staff Data Engineer.

---

## 1. החלטות מקורות ו־Provenance

- **אפס Scraping ואפס LinkedIn:** LinkedIn חוסם איסוף נתונים ואוסר אותו בתנאי השימוש, וגם ללוחות דרושים ישראליים (AllJobs, Drushim, JobMaster) אין API ציבורי מתועד. בחרתי **רק ב־APIs ציבוריים רשמיים ולגיטימיים ללא מפתח**: Greenhouse Job Board API, Comeet Careers API (עם public token של עמוד הקריירה), Ashby Public Job Postings API, ו־Lever Postings API (v0).
- **הטיית כיסוי (Coverage Bias) — בשקיפות מלאה:** 64 החברות המאומתות (41 Greenhouse, 13 Comeet, 8 Ashby, 2 Lever; ‏647 משרות ייחודיות ב־baseline של 23.12.2026) מייצגות **חתך של שוק ההייטק הישראלי** (יוניקורנים, חברות ציבוריות, מרכזי פיתוח גלובליים וגופים פיננסיים עם ATS פתוח), לא את כלל המשק הישראלי. זה מתועד במפורש ב־README.
- **ויתור על "מספר מועמדים":** מדד זה קיים רק ב־LinkedIn. במקום להמציא או לגרד, ויתרתי עליו ועברתי למדדים עקיפים אמיתיים: *זמן חציוני שמשרה פתוחה* (`median_days_open`), *תחלופה יומית* (פתיחות/סגירות), ו־*שיעור אזכורי AI/ML*.

---

## 2. החלטות Ingestion (Bronze Layer)

- **Daily Snapshot Idempotent:** ה־pipeline רץ פעם ביום (Batch, **לא** Streaming) דרך GitHub Actions (`05:00 UTC`). אם הריצה מתבצעת פעמיים באותו יום, הקובץ הלוקאלי מוחלף אטומית (`os.replace`) וטבלת ה־Delta עוברת `DELETE` לפי `snapshot_date` ואז batched `INSERT`, כך שלא נוצרות כפילויות.
- **Raw JSON Preservation:** כל רשומה שומרת את ה־`raw_payload` בדיוק כמו שחזר מה־API + `payload_sha256` + metadata (`run_id`, `ingested_at_utc`, `api_url`). כך אפשר תמיד לבצע reprocessing / parse מחדש אם נצטרך שדה חדש בעתיד.
- **הגנה מפני "Silent Death":** ימים שמתפספסים אי אפשר לשחזר בדיעבד. לכן:
  1. `fetch_jobs.py` נכשל עם exit code != 0 אם שיעור כשלי הלוחות עובר 25% או אם ה־snapshot ריק.
  2. במקרה כישלון, ה־workflow פותח אוטומטית **GitHub Issue** עם תווית `pipeline-failure`.
  3. ב־dbt קיימים בדיקות `source freshness` (`warn: 26h`, `error: 50h`).

---

## 3. החלטות מידול ב־dbt (Silver / Gold)

- **Deduplication בין מקורות:** `int_jobs_deduped` בונה `cross_source_job_key` דטרמיניסטי (`md5` של שם חברה מנורמל + כותרת משרה מנורמלת + עיר מנורמלת), ושומר את הרשומה העשירה והעדכנית ביותר.
- **טיפול ב־Baseline Load Bias:** כשמתחילים לעקוב אחרי חברה ביום X, כל המשרות שכבר היו פתוחות אצלה נראות כאילו "נפתחו" ביום X. הפתרון: לכל חברה יש `onboarding_date`, ו־`int_job_lifecycle` מסמן `is_baseline_load = (first_seen_date = onboarding_date)`. במרט `mart_daily_job_flow` מפרידים `baseline_jobs_loaded` מ־`jobs_opened` כדי לא לעוות גרפים של גיוס יומי.
- **הסקת סגירת משרה:** משרה שהופיעה בעבר ונעדרת מה־`max(snapshot_date)` הגלובלי נחשבת סגורה עם `closed_date = last_seen_date + 1`.
  - *פשרה:* אם חברה מסוימת חוותה תקלה זמנית ב־API ביום אחד והשליפה שלה נכשלה, המשרות שלה עלולות להיראות כ"נסגרו" ואז "נפתחו מחדש". בשיפור עתידי הייתי בודק פר-חברה מול `stg_ingestion_runs` ולא סוגר משרות אם הסריקה של אותה חברה נכשלה באותו יום.
- **Seeds + Macros למיפוי קטגוריות:** במקום `CASE WHEN` ענק קשיח, הכללים יושבים ב־`seeds/role_taxonomy.csv (76 כללים)` עם `priority`. כך הוספת קטגוריה היא PR של שורה אחת ב־CSV.
- **SCD Type 2 (`snap_job_attributes_scd2`):** עוקב אחרי שינויי תפקיד, קטגוריה, מחלקה, עיר ודגל AI לאורך זמן לכל משרה באמצעות `strategy='check'`.

---

## 4. מה הייתי עושה אחרת בקנה מידה גדול (Production Scale)

1. **Object Storage + Auto Loader:** במקום `INSERT INTO ... VALUES` ב־batches דרך JDBC/SQL connector (שמתאים מצוין ל־~650 שורות ב־Free Edition), הייתי כותב קבצי Parquet ל־S3/ADLS/GCS ומטעין עם **Databricks Auto Loader** + `COPY INTO` או `MERGE`.
2. **Per-company Closed Inference:** השוואה של `last_seen_date` מול `max(successful_snapshot_date)` **של אותה חברה ספציפית** (לא הגלובלי) כדי שתקלת API נקודתית לא תייצר סגירות מדומות.
3. **סיווג תפקידים ו־AI מדויק יותר:** במצב הנוכחי 89/647 משרות (13.8%) ב־`Other/Unclassified`, כיסוי דטרמיניסטי של 86.2%, וזיהוי AI מבוסס regex (עלול לתפוס אזכור שיווקי של "our AI-powered platform" גם במשרת Finance). בקנה מידה גדול הייתי מוסיף שדה `ai_signal_strength` (`title_ai`, `core_requirement`, `company_boilerplate_only`) או סיווג מבוסס LLM בעלות נמוכה עם evaluation set.
4. **הרחבת כיסוי לחברות נוספות:** Comeet כבר נוסף (13 לוחות עם UID+public token מאומתים); השלב הבא הוא סקירת 150–250 חברות ישראליות נוספות ובדיקת ATS נוספים עם API ציבורי מתועד.
5. **Orchestration ו־Observability:** מעבר מ־GitHub Actions ל־Dagster / Airflow עם התראות Slack/PagerDuty, Data Contracts, וניטור anomaly detection על נפח המשרות היומי לכל חברה.

---

## 5. דשבורד ו־PWA

- הדשבורד הסטטי ב־GitHub Pages הוא שכבת ההגשה הציבורית: EN/HE + RTL, Light/Dark עם שמירת העדפה, והתקנה כאפליקציה במובייל (manifest + service worker; network-first לנתונים היומיים כדי שלא יוצג snapshot ישן).
- כל מדדי הדשבורד מחושבים מהרשימה הייחודית אחרי dedup לפי `job_key` — תיקון חשוב: ספירת שורות snapshot גולמיות ניפחה בעבר את סכומי הקטגוריות מעל מספר המשרות הייחודיות.
- דוח ה־PDF והאייקונים נוצרים ב־CI ממקורות טקסט (`docs/report.html`, `scripts/generate_pwa_icons.py`), כך שהריפו נשאר ניתן לשחזור בלי דחיפת בינארי ידנית.
