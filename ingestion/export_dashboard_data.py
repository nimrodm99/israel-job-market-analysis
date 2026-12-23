"""Export daily dashboard JSON files and archive closed jobs from Bronze snapshot.

Reads:
- Latest snapshot JSONL: data/bronze/snapshot_date=YYYY-MM-DD/jobs.jsonl
- Previous active list:  docs/data/open_jobs.json (if present)
- Existing archive:      docs/data/closed_jobs_archive.json (if present)
- Monthly history:       docs/data/monthly_category_history.json (if present)

Writes:
- docs/data/open_jobs.json               (active open jobs with first_seen_date)
- docs/data/closed_jobs_archive.json     (jobs removed from snapshot, with closed_date & days_open)
- docs/data/monthly_category_history.json (accumulates real monthly totals)
- docs/data/latest_metrics.json          (KPIs & aggregated dashboard metrics)
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

AI_RE = re.compile(
    r"\b(artificial intelligence|generative ai|gen ?ai|llm|llms|large language model|"
    r"machine learning|deep learning|agentic|rag|retrieval[- ]augmented|pytorch|"
    r"tensorflow|langchain|langgraph|openai|anthropic|claude|bedrock|vertex ai|"
    r"foundation model|nlp|natural language processing|computer vision|mlops)\b",
    re.I,
)
AI_TITLE_RE = re.compile(r"\b(ai|ml)\b", re.I)
HTML_RE = re.compile(r"<[^>]+>")
NON_MGR_RE = re.compile(
    r"\b(product manager|project manager|program manager|account manager|"
    r"customer success manager|renewal manager|renewals manager|marketing manager|"
    r"community manager|office manager|operations manager|deal desk manager)\b",
    re.I,
)
MGR_RE = re.compile(
    r"\b(vp|vice president|svp|evp|chief|cxo|director|head of|manager|mgr|"
    r"team lead|group lead|engineering lead|general manager)\b",
    re.I,
)


def strip_html(s: str) -> str:
    return re.sub(r"\s+", " ", HTML_RE.sub(" ", s or "")).strip()


def extract_seniority(title: str) -> str:
    l = (title or "").lower()
    if re.search(r"\b(vp|vice president|svp|evp|chief|cxo)\b", l):
        return "VP"
    if re.search(r"\b(director|head of)\b", l):
        return "Director"
    if re.search(r"\b(manager|mgr)\b", l):
        return "Manager"
    if re.search(r"\b(team lead|tech lead|group lead|engineering lead|lead)\b", l):
        return "Lead"
    if re.search(r"\b(principal|distinguished|fellow)\b", l):
        return "Principal"
    if re.search(r"\b(staff)\b", l):
        return "Staff"
    if re.search(r"\b(senior|sr\.?|experienced)\b", l):
        return "Senior"
    if re.search(r"\b(mid[- ]?level|intermediate|ii)\b", l):
        return "Mid"
    if re.search(r"\b(junior|jr\.?|entry[- ]?level|graduate|intern|student|associate)\b", l):
        return "Junior"
    return "Unknown"


def norm_city(loc: str) -> str:
    l = (loc or "").lower()
    if re.search(r"tel[ -]?aviv|\btlv\b|azrieli|תל[\s-]?אביב", l):
        return "Tel Aviv"
    if re.search(r"herzliya|הרצליה", l):
        return "Herzliya"
    if re.search(r"haifa|matam|חיפה", l):
        return "Haifa"
    if re.search(r"jerusalem|ירושלים", l):
        return "Jerusalem"
    if re.search(r"netanya|נתניה", l):
        return "Netanya"
    if re.search(r"ra'?anana|רעננה", l):
        return "Raanana"
    if re.search(r"be'?er[ -]?sheva|באר[\s-]?שבע", l):
        return "Beer Sheva"
    if re.search(r"petah[ -]?tikva|פתח[\s-]?תקווה", l):
        return "Petah Tikva"
    if re.search(r"ramat[ -]?gan|רמת[\s-]?גן", l):
        return "Ramat Gan"
    if re.search(r"rehovot|רחובות", l):
        return "Rehovot"
    if re.search(r"lod|לוד", l):
        return "Lod"
    if re.search(r"remote", l):
        return "Remote - Israel"
    if re.search(r"israel|ישראל", l):
        return "Israel (Unspecified)"
    return "Other Israel"


def make_job_key(company: str, title: str, city: str) -> str:
    norm_title = re.sub(r"[^a-z0-9\u0590-\u05ff]+", " ", (title or "").lower()).strip()
    raw = f"{company.strip().lower()}||{norm_title}||{city.lower()}"
    return hashlib.md5(raw.encode("utf-8")).hexdigest()[:16]


def load_rules(seed_path: Path) -> list[tuple[int, re.Pattern[str], str, str]]:
    rules = []
    with seed_path.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            rules.append(
                (int(r["priority"]), re.compile(r["keyword_pattern"], re.I), r["role_name"], r["category"])
            )
    rules.sort(key=lambda x: x[0])
    return rules


def load_skills(seed_path: Path) -> list[tuple[str, re.Pattern[str]]]:
    skills = []
    with seed_path.open(encoding="utf-8") as f:
        for s in csv.DictReader(f):
            skills.append((s["skill_name"], re.compile(s["keyword_pattern"], re.I)))
    return skills


def load_translations(seed_path: Path) -> dict[str, str]:
    if not seed_path.exists():
        return {}
    mapping: dict[str, str] = {}
    with seed_path.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            raw = (row.get("raw_title") or "").strip()
            en = (row.get("title_en") or "").strip()
            if raw and en:
                mapping[raw] = en
    return mapping


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Export dashboard JSON and update closed jobs archive.")
    parser.add_argument("--snapshot-file", type=Path, required=True)
    parser.add_argument("--docs-data-dir", type=Path, default=Path("docs/data"))
    parser.add_argument("--taxonomy-seed", type=Path, default=Path("dbt/seeds/role_taxonomy.csv"))
    parser.add_argument("--skills-seed", type=Path, default=Path("dbt/seeds/skill_keywords.csv"))
    parser.add_argument("--translations-seed", type=Path, default=Path("dbt/seeds/title_translations_he_en.csv"))
    return parser.parse_args()


def _days_between(start_date: str, end_date: str) -> int:
    try:
        d1 = datetime.strptime(start_date, "%Y-%m-%d").date()
        d2 = datetime.strptime(end_date, "%Y-%m-%d").date()
        return max(1, (d2 - d1).days + 1)
    except Exception:
        return 1


def main() -> int:
    args = parse_args()
    out_dir = args.docs_data_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    rules = load_rules(args.taxonomy_seed)
    skills = load_skills(args.skills_seed)
    translations = load_translations(args.translations_seed)

    rows = [
        json.loads(line)
        for line in args.snapshot_file.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    if not rows:
        raise RuntimeError(f"Snapshot file is empty: {args.snapshot_file}")
    snapshot_date = str(rows[0]["snapshot_date"])

    # Load previous active jobs to detect closures and preserve first_seen_date
    open_jobs_path = out_dir / "open_jobs.json"
    prev_jobs_by_key: dict[str, dict] = {}
    prev_snapshot_date = ""
    if open_jobs_path.exists():
        prev_doc = json.loads(open_jobs_path.read_text(encoding="utf-8"))
        prev_snapshot_date = prev_doc.get("last_updated", "")
        for j in prev_doc.get("jobs", []):
            key = j.get("job_key") or make_job_key(j["company"], j["title"], j["city"])
            prev_jobs_by_key[key] = j

    # Load existing closed archive (append-only, deduplicated by job_key + closed_date)
    archive_path = out_dir / "closed_jobs_archive.json"
    if archive_path.exists():
        archive_doc = json.loads(archive_path.read_text(encoding="utf-8"))
        closed_jobs: list[dict] = list(archive_doc.get("jobs", []))
    else:
        closed_jobs = []
    archived_keys = {(j.get("job_key"), j.get("closed_date")) for j in closed_jobs}

    by_cat: Counter[str] = Counter()
    by_cat_ai: Counter[str] = Counter()
    by_role: Counter[str] = Counter()
    by_role_cat: dict[str, str] = {}
    by_sen: Counter[str] = Counter()
    by_company: Counter[str] = Counter()
    by_company_ai: Counter[str] = Counter()
    company_ats: dict[str, str] = {}
    by_ats: Counter[str] = Counter()
    by_city: Counter[str] = Counter()
    unclassified: Counter[str] = Counter()
    data_ai_skills: Counter[str] = Counter()
    data_ai_total = 0
    classified = 0
    total_ai = 0
    mgr_count = 0

    current_jobs_by_key: dict[str, dict] = {}

    for r in rows:
        ats = r["source_ats"]
        p = json.loads(r["raw_payload"])
        pub_date = ""
        if ats == "greenhouse":
            raw_title = (p.get("title") or "").strip()
            loc = (p.get("location") or {}).get("name") or ""
            desc = strip_html(p.get("content") or "")
            url = (p.get("absolute_url") or "").strip()
            pub_date = (p.get("first_published") or p.get("updated_at") or "")[:10]
        elif ats == "ashby":
            raw_title = (p.get("title") or "").strip()
            loc = p.get("location") or ""
            desc = p.get("descriptionPlain") or strip_html(p.get("descriptionHtml") or "")
            url = (p.get("jobUrl") or "").strip()
            pub_date = (p.get("publishedAt") or "")[:10]
        elif ats == "lever":
            raw_title = (p.get("text") or "").strip()
            loc = (p.get("categories") or {}).get("location") or ""
            desc = p.get("descriptionPlain") or strip_html(p.get("description") or "")
            url = (p.get("hostedUrl") or "").strip()
            if p.get("createdAt"):
                pub_date = datetime.fromtimestamp(p["createdAt"] / 1000, tz=timezone.utc).strftime("%Y-%m-%d")
        else:  # comeet
            raw_title = (p.get("name") or "").strip()
            lobj = p.get("location") or {}
            loc = lobj.get("name") or lobj.get("city") or ""
            details = p.get("details") or []
            desc = strip_html(" ".join(str(x.get("value") or "") for x in details if isinstance(x, dict)))
            url = (p.get("url_active_page") or p.get("url_comeet_hosted_page") or "").strip()
            pub_date = (p.get("time_updated") or "")[:10]

        title_en = translations.get(raw_title, raw_title)

        role_name, cat = "Other/Unclassified", "Other/Unclassified"
        for _, pat, rn, ct in rules:
            if pat.search(raw_title) or pat.search(title_en):
                role_name, cat = rn, ct
                classified += 1
                break
        if cat == "Other/Unclassified":
            unclassified[raw_title] += 1

        sen = extract_seniority(title_en)
        is_mgr = bool(MGR_RE.search(title_en.lower()) and not NON_MGR_RE.search(title_en.lower()))
        if is_mgr:
            mgr_count += 1
        is_ai = bool(AI_RE.search(f"{title_en} {desc}") or AI_TITLE_RE.search(title_en))
        city = norm_city(loc)
        job_key = make_job_key(r["company_name"], raw_title, city)

        prev = prev_jobs_by_key.get(job_key)
        first_seen = (prev or {}).get("first_seen_date") or snapshot_date

        current_jobs_by_key[job_key] = {
            "job_key": job_key,
            "company": r["company_name"],
            "ats": ats,
            "title": raw_title,
            "title_en": title_en,
            "role": role_name,
            "category": cat,
            "seniority": sen,
            "is_manager": is_mgr,
            "city": city,
            "is_ai": is_ai,
            "date": pub_date,
            "first_seen_date": first_seen,
            "last_seen_date": snapshot_date,
            "url": url,
            "_desc": desc,
        }

        by_cat[cat] += 1
        by_role[role_name] += 1
        by_role_cat[role_name] = cat
        by_sen[sen] += 1
        by_company[r["company_name"]] += 1
        company_ats[r["company_name"]] = ats
        by_ats[ats] += 1
        by_city[city] += 1
        if is_ai:
            total_ai += 1
            by_cat_ai[cat] += 1
            by_company_ai[r["company_name"]] += 1
        if cat in ("Data", "AI/ML"):
            data_ai_total += 1
            dlow = desc.lower()
            for sname, spat in skills:
                if spat.search(dlow):
                    data_ai_skills[sname] += 1

    # Detect jobs that disappeared since previous snapshot and move them to archive
    newly_closed = 0
    if prev_snapshot_date and prev_snapshot_date < snapshot_date:
        for key, prev_job in prev_jobs_by_key.items():
            if key not in current_jobs_by_key:
                arch_key = (key, snapshot_date)
                if arch_key not in archived_keys:
                    first_seen = prev_job.get("first_seen_date") or prev_snapshot_date
                    last_seen = prev_job.get("last_seen_date") or prev_snapshot_date
                    closed_jobs.append(
                        {
                            "job_key": key,
                            "company": prev_job["company"],
                            "ats": prev_job.get("ats", ""),
                            "title": prev_job["title"],
                            "title_en": prev_job.get("title_en") or translations.get(prev_job["title"], prev_job["title"]),
                            "role": prev_job["role"],
                            "category": prev_job["category"],
                            "seniority": prev_job["seniority"],
                            "city": prev_job["city"],
                            "is_ai": bool(prev_job.get("is_ai", False)),
                            "first_seen_date": first_seen,
                            "last_seen_date": last_seen,
                            "closed_date": snapshot_date,
                            "days_open": _days_between(first_seen, snapshot_date),
                            "url": prev_job.get("url", ""),
                        }
                    )
                    archived_keys.add(arch_key)
                    newly_closed += 1

    # Write open_jobs.json
    open_list = sorted(
        current_jobs_by_key.values(),
        key=lambda x: (x["company"].lower(), x["title"].lower()),
    )

    # Recompute every dashboard aggregate from the deduplicated job list.
    # Counting raw snapshot rows here would inflate totals whenever the same
    # canonical job_key appears more than once in a snapshot.
    by_cat = Counter(j["category"] for j in open_list)
    by_cat_ai = Counter(j["category"] for j in open_list if j["is_ai"])
    by_role = Counter(j["role"] for j in open_list)
    by_role_cat = {j["role"]: j["category"] for j in open_list}
    by_sen = Counter(j["seniority"] for j in open_list)
    by_company = Counter(j["company"] for j in open_list)
    by_company_ai = Counter(j["company"] for j in open_list if j["is_ai"])
    company_ats = {j["company"]: j["ats"] for j in open_list}
    by_ats = Counter(j["ats"] for j in open_list)
    by_city = Counter(j["city"] for j in open_list)
    unclassified = Counter(
        j["title"] for j in open_list if j["category"] == "Other/Unclassified"
    )
    classified = sum(
        1 for j in open_list if j["category"] != "Other/Unclassified"
    )
    total_ai = sum(1 for j in open_list if j["is_ai"])
    mgr_count = sum(1 for j in open_list if j["is_manager"])
    data_ai_jobs = [j for j in open_list if j["category"] in ("Data", "AI/ML")]
    data_ai_total = len(data_ai_jobs)
    data_ai_skills = Counter()
    for j in data_ai_jobs:
        dlow = (j.get("_desc") or "").lower()
        for sname, spat in skills:
            if spat.search(dlow):
                data_ai_skills[sname] += 1
    for j in open_list:
        j.pop("_desc", None)
    open_jobs_path.write_text(
        json.dumps({"last_updated": snapshot_date, "jobs": open_list}, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    # Write closed_jobs_archive.json (newest closures first)
    closed_jobs.sort(key=lambda x: (x.get("closed_date", ""), x.get("company", "").lower()), reverse=True)
    archive_path.write_text(
        json.dumps(
            {
                "last_updated": snapshot_date,
                "archive_started": archive_doc.get("archive_started", snapshot_date) if archive_path.exists() else snapshot_date,
                "total_closed_jobs": len(closed_jobs),
                "jobs": closed_jobs,
            },
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )

    # Update monthly_category_history.json (never erases prior months)
    hist_path = out_dir / "monthly_category_history.json"
    history = json.loads(hist_path.read_text(encoding="utf-8")) if hist_path.exists() else {"months": {}}
    month_key = snapshot_date[:7]
    history.setdefault("months", {})[month_key] = dict(by_cat.most_common())
    history["last_updated"] = snapshot_date
    hist_path.write_text(json.dumps(history, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Write latest_metrics.json
    all_companies = [
        {
            "company": comp,
            "ats": company_ats[comp],
            "open_jobs": cnt,
            "ai_jobs": by_company_ai[comp],
            "ai_share_pct": round(by_company_ai[comp] * 100.0 / cnt, 1),
        }
        for comp, cnt in by_company.most_common()
    ]
    metrics = {
        "last_updated": snapshot_date,
        "total_open_jobs": len(open_list),
        "total_closed_jobs": len(closed_jobs),
        "companies_tracked": len(by_company),
        "classified_jobs": classified,
        "coverage_pct": round(classified * 100.0 / len(open_list), 1),
        "unclassified_jobs": len(open_list) - classified,
        "manager_jobs": mgr_count,
        "ai_mentioned_jobs": total_ai,
        "ai_mention_share_pct": round(total_ai * 100.0 / len(open_list), 1),
        "by_ats": dict(by_ats),
        "by_category": [
            {
                "category": cat,
                "open_jobs": cnt,
                "ai_jobs": by_cat_ai[cat],
                "ai_share_pct": round(by_cat_ai[cat] * 100.0 / cnt, 1),
            }
            for cat, cnt in by_cat.most_common()
        ],
        "by_role": [
            {"role_name": rn, "category": by_role_cat[rn], "open_jobs": cnt}
            for rn, cnt in by_role.most_common()
        ],
        "by_seniority": [{"seniority": s, "open_jobs": n} for s, n in by_sen.most_common()],
        "top_companies": all_companies[:15],
        "all_companies": all_companies,
        "by_city": [{"city": c, "open_jobs": n} for c, n in by_city.most_common(12)],
        "data_ai_deep_dive": {
            "total_jobs": data_ai_total,
            "top_skills": [
                {
                    "skill": sk,
                    "jobs": cnt,
                    "share_pct": round(cnt * 100.0 / data_ai_total, 1) if data_ai_total else 0,
                }
                for sk, cnt in data_ai_skills.most_common(16)
            ],
        },
        "top_unclassified_titles": [
            {"raw_title": t, "title_en": translations.get(t, t), "count": c}
            for t, c in unclassified.most_common(25)
        ],
    }
    (out_dir / "latest_metrics.json").write_text(
        json.dumps(metrics, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        f"Exported dashboard JSON: date={snapshot_date} open={len(open_list)} "
        f"newly_closed={newly_closed} archived_total={len(closed_jobs)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
