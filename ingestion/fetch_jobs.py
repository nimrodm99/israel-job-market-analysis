"""Fetch daily snapshots of open Israel tech roles from public ATS APIs.

Supported keyless official APIs:
- Greenhouse Job Board API (with content=true)
- Ashby Public Job Postings API
- Lever Postings API (v0)

Stores raw JSON payloads alongside ingestion metadata in an idempotent
date-partitioned JSONL file: data/bronze/snapshot_date=YYYY-MM-DD/jobs.jsonl
"""

from __future__ import annotations

import argparse
import hashlib
import json
import logging
import os
import re
import sys
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml

logger = logging.getLogger("ingestion.fetch_jobs")

USER_AGENT = "IsraelJobMarketWarehouse/1.0 (+https://github.com/nimrodm99/israel-job-market-analysis)"

ISRAEL_LOCATION_RE = re.compile(
    r"\b("
    r"israel|tel[\s-]?aviv|tlv|herzliya|haifa|jerusalem|netanya|"
    r"ra'?anana|be'?er[\s-]?sheva|petah[\s-]?tikva|ramat[\s-]?gan|"
    r"rehovot|caesarea|yokneam|kfar[\s-]?saba|hod[\s-]?hasharon|"
    r"modi'?in|bne?i[\s-]?brak|givatayim|holon|rishon[\s-]?le?zion|"
    r"ashdod|rosh[\s-]?ha'?ayin|azrieli|kiryat[\s-]?gat|yavne|nes[\s-]?ziona"
    r")\b|ישראל|תל[\s-]?אביב|חיפה|ירושלים|רמת[\s-]?גן|פתח[\s-]?תקווה|הרצליה|ראשון[\s-]?לציון|נתניה|רעננה|באר[\s-]?שבע|לוד",
    re.IGNORECASE,
)

# Minimum seconds between consecutive HTTP requests to the same ATS provider.
DEFAULT_RATE_LIMIT_SECONDS = {
    "greenhouse": 1.0,
    "ashby": 1.0,
    "lever": 1.0,
    "comeet": 1.0,
}

RETRYABLE_HTTP_CODES = {429, 500, 502, 503, 504}


@dataclass(frozen=True)
class CompanyConfig:
    slug: str
    company_name: str
    ats: str
    onboarding_date: str
    enabled: bool = True
    company_uid: str = ""
    public_token: str = ""


@dataclass
class RawJobRecord:
    snapshot_date: str
    ingested_at_utc: str
    run_id: str
    source_ats: str
    company_slug: str
    company_name: str
    onboarding_date: str
    external_job_id: str
    api_url: str
    payload_sha256: str
    raw_payload: str  # Preserved verbatim as JSON string


def load_companies(config_path: Path) -> list[CompanyConfig]:
    with config_path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)
    companies = []
    for item in data.get("companies", []):
        if not item.get("enabled", True):
            continue
        companies.append(
            CompanyConfig(
                slug=str(item["slug"]).strip(),
                company_name=str(item["company_name"]).strip(),
                ats=str(item["ats"]).strip().lower(),
                onboarding_date=str(item.get("onboarding_date", "")).strip(),
                enabled=bool(item.get("enabled", True)),
                company_uid=str(item.get("company_uid", "")).strip(),
                public_token=str(item.get("public_token", "")).strip(),
            )
        )
    return companies


def build_api_url(company: CompanyConfig) -> str:
    if company.ats == "greenhouse":
        return f"https://boards-api.greenhouse.io/v1/boards/{company.slug}/jobs?content=true"
    if company.ats == "ashby":
        return f"https://api.ashbyhq.com/posting-api/job-board/{company.slug}"
    if company.ats == "lever":
        return f"https://api.lever.co/v0/postings/{company.slug}?mode=json"
    if company.ats == "comeet":
        if not company.company_uid or not company.public_token:
            raise ValueError(f"Comeet board '{company.slug}' requires company_uid and public_token")
        return (
            f"https://www.comeet.co/careers-api/2.0/company/{company.company_uid}"
            f"/positions?token={company.public_token}&details=true"
        )
    raise ValueError(f"Unsupported ATS provider: {company.ats}")


class RateLimiter:
    """Simple per-provider rate limiter ensuring polite API access."""

    def __init__(self, delays: dict[str, float] | None = None) -> None:
        self._delays = delays or DEFAULT_RATE_LIMIT_SECONDS
        self._last_call: dict[str, float] = {}

    def wait(self, provider: str) -> None:
        min_gap = self._delays.get(provider, 1.0)
        now = time.monotonic()
        last = self._last_call.get(provider)
        if last is not None:
            elapsed = now - last
            if elapsed < min_gap:
                time.sleep(min_gap - elapsed)
        self._last_call[provider] = time.monotonic()


def fetch_json_with_retry(
    url: str,
    timeout_seconds: int = 25,
    max_retries: int = 3,
) -> Any:
    last_err: Exception | None = None
    for attempt in range(1, max_retries + 1):
        req = urllib.request.Request(
            url,
            headers={
                "User-Agent": USER_AGENT,
                "Accept": "application/json",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            last_err = exc
            if exc.code not in RETRYABLE_HTTP_CODES or attempt == max_retries:
                raise
            retry_after = exc.headers.get("Retry-After")
            wait_s = float(retry_after) if retry_after and retry_after.isdigit() else 2.0 ** attempt
            logger.warning("HTTP %s on %s (attempt %d/%d); sleeping %.1fs", exc.code, url, attempt, max_retries, wait_s)
            time.sleep(wait_s)
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
            last_err = exc
            if attempt == max_retries:
                raise
            wait_s = 2.0 ** attempt
            logger.warning("Network error on %s (%s, attempt %d/%d); sleeping %.1fs", url, exc, attempt, max_retries, wait_s)
            time.sleep(wait_s)
    if last_err:
        raise last_err
    raise RuntimeError(f"Failed to fetch {url}")


def is_israel_job(ats: str, job: dict[str, Any]) -> bool:
    """Return True if any structured location field indicates Israel."""
    candidates: list[str] = []
    if ats == "greenhouse":
        loc = job.get("location") or {}
        candidates.append(str(loc.get("name", "")))
        for office in job.get("offices") or []:
            candidates.append(str(office.get("name", "")))
            candidates.append(str(office.get("location", "")))
    elif ats == "ashby":
        candidates.append(str(job.get("location", "")))
        for sec in job.get("secondaryLocations") or []:
            if isinstance(sec, dict):
                candidates.append(str(sec.get("location", "")))
                candidates.append(str(sec.get("address", "")))
            else:
                candidates.append(str(sec))
        addr = job.get("address") or {}
        if isinstance(addr, dict):
            postal = addr.get("postalAddress") or {}
            candidates.append(str(postal.get("addressCountry", "")))
            candidates.append(str(postal.get("addressLocality", "")))
    elif ats == "lever":
        cats = job.get("categories") or {}
        candidates.append(str(cats.get("location", "")))
        for loc in cats.get("allLocations") or []:
            candidates.append(str(loc))
        if str(job.get("country", "")).upper() == "IL":
            return True
    elif ats == "comeet":
        loc = job.get("location") or {}
        if isinstance(loc, dict):
            if str(loc.get("country", "")).upper() == "IL":
                return True
            for k in ("name", "city", "country"):
                candidates.append(str(loc.get(k, "")))

    combined = " | ".join(c for c in candidates if c)
    return bool(ISRAEL_LOCATION_RE.search(combined))


def extract_jobs_list(ats: str, payload: Any) -> list[dict[str, Any]]:
    if ats == "greenhouse":
        return list(payload.get("jobs", [])) if isinstance(payload, dict) else []
    if ats == "ashby":
        return list(payload.get("jobs", [])) if isinstance(payload, dict) else []
    if ats in ("lever", "comeet"):
        return list(payload) if isinstance(payload, list) else []
    raise ValueError(f"Unsupported ATS provider: {ats}")


def canonical_json(obj: dict[str, Any]) -> str:
    return json.dumps(obj, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def run_fetch(
    config_path: Path,
    output_dir: Path,
    snapshot_date: str,
    run_summary_dir: Path | None = None,
    max_failure_ratio: float = 0.25,
) -> tuple[Path, dict[str, Any]]:
    companies = load_companies(config_path)
    if not companies:
        raise RuntimeError(f"No enabled companies found in {config_path}")

    run_id = str(uuid.uuid4())
    ingested_at_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    limiter = RateLimiter()

    records_by_key: dict[tuple[str, str, str], RawJobRecord] = {}
    board_results: list[dict[str, Any]] = []
    failed_boards = 0

    for company in companies:
        url = build_api_url(company)
        limiter.wait(company.ats)
        t0 = time.monotonic()
        try:
            payload = fetch_json_with_retry(url)
            all_jobs = extract_jobs_list(company.ats, payload)
            il_jobs = [j for j in all_jobs if is_israel_job(company.ats, j)]
            for job in il_jobs:
                job_id = str(job.get("id") or job.get("uid") or "").strip()
                if not job_id:
                    continue
                raw_str = canonical_json(job)
                digest = hashlib.sha256(raw_str.encode("utf-8")).hexdigest()
                key = (company.ats, company.slug, job_id)
                # Deduplicate within the same snapshot run by natural key.
                records_by_key[key] = RawJobRecord(
                    snapshot_date=snapshot_date,
                    ingested_at_utc=ingested_at_utc,
                    run_id=run_id,
                    source_ats=company.ats,
                    company_slug=company.slug,
                    company_name=company.company_name,
                    onboarding_date=company.onboarding_date,
                    external_job_id=job_id,
                    api_url=url,
                    payload_sha256=digest,
                    raw_payload=raw_str,
                )
            elapsed_ms = int((time.monotonic() - t0) * 1000)
            board_results.append(
                {
                    "ats": company.ats,
                    "slug": company.slug,
                    "company_name": company.company_name,
                    "status": "ok",
                    "total_jobs": len(all_jobs),
                    "israel_jobs": len(il_jobs),
                    "elapsed_ms": elapsed_ms,
                }
            )
            logger.info(
                "OK %-10s %-18s total=%4d israel=%3d (%dms)",
                company.ats,
                company.slug,
                len(all_jobs),
                len(il_jobs),
                elapsed_ms,
            )
        except Exception as exc:
            failed_boards += 1
            elapsed_ms = int((time.monotonic() - t0) * 1000)
            board_results.append(
                {
                    "ats": company.ats,
                    "slug": company.slug,
                    "company_name": company.company_name,
                    "status": "error",
                    "error": str(exc),
                    "total_jobs": 0,
                    "israel_jobs": 0,
                    "elapsed_ms": elapsed_ms,
                }
            )
            logger.error("FAIL %-10s %-18s %s", company.ats, company.slug, exc)

    partition_dir = output_dir / f"snapshot_date={snapshot_date}"
    partition_dir.mkdir(parents=True, exist_ok=True)
    out_file = partition_dir / "jobs.jsonl"
    tmp_file = partition_dir / "jobs.jsonl.tmp"

    sorted_records = sorted(
        records_by_key.values(),
        key=lambda r: (r.source_ats, r.company_slug, r.external_job_id),
    )

    with tmp_file.open("w", encoding="utf-8") as f:
        for rec in sorted_records:
            f.write(json.dumps(asdict(rec), ensure_ascii=False) + "\n")
    # Atomic replace ensures re-runs on the same day never append duplicates.
    os.replace(tmp_file, out_file)

    failure_ratio = failed_boards / len(companies)
    summary = {
        "run_id": run_id,
        "snapshot_date": snapshot_date,
        "ingested_at_utc": ingested_at_utc,
        "boards_total": len(companies),
        "boards_ok": len(companies) - failed_boards,
        "boards_failed": failed_boards,
        "failure_ratio": round(failure_ratio, 4),
        "israel_jobs_saved": len(sorted_records),
        "output_file": str(out_file),
        "status": "failed" if (failure_ratio > max_failure_ratio or len(sorted_records) == 0) else "success",
        "boards": board_results,
    }

    if run_summary_dir is not None:
        run_summary_dir.mkdir(parents=True, exist_ok=True)
        summary_file = run_summary_dir / f"{snapshot_date}_summary.json"
        summary_file.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    if summary["status"] == "failed":
        raise RuntimeError(
            f"Ingestion failed quality gate: boards_failed={failed_boards}/{len(companies)} "
            f"(ratio={failure_ratio:.2%}, max={max_failure_ratio:.2%}), jobs_saved={len(sorted_records)}"
        )

    return out_file, summary


def parse_args() -> argparse.Namespace:
    today_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    parser = argparse.ArgumentParser(description="Fetch daily public ATS job snapshots for Israel.")
    parser.add_argument("--config", type=Path, default=Path("config/companies.yml"))
    parser.add_argument("--output-dir", type=Path, default=Path("data/bronze"))
    parser.add_argument("--summary-dir", type=Path, default=Path("data/runs"))
    parser.add_argument("--snapshot-date", default=today_utc, help="Partition date YYYY-MM-DD (UTC).")
    parser.add_argument("--max-failure-ratio", type=float, default=0.25)
    return parser.parse_args()


def main() -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s - %(message)s",
    )
    args = parse_args()
    try:
        out_file, summary = run_fetch(
            config_path=args.config,
            output_dir=args.output_dir,
            snapshot_date=args.snapshot_date,
            run_summary_dir=args.summary_dir,
            max_failure_ratio=args.max_failure_ratio,
        )
        logger.info(
            "Snapshot complete: date=%s boards_ok=%d/%d israel_jobs=%d file=%s",
            summary["snapshot_date"],
            summary["boards_ok"],
            summary["boards_total"],
            summary["israel_jobs_saved"],
            out_file,
        )
        return 0
    except Exception as exc:
        logger.exception("Snapshot failed: %s", exc)
        return 1


if __name__ == "__main__":
    sys.exit(main())
