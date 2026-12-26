"""Watch the data. For now: how recent is the most recent film of the table?

TP6 adds the other checks (completeness, drift) to this module.
"""

import argparse
import json
import logging
import shutil
import sys
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
from evidently import Report
from evidently.presets import DataDriftPreset, DataSummaryPreset

from movies_pipeline.config import PROJECT_ROOT, load_config
from movies_pipeline.ingest import RAW_FILES

logger = logging.getLogger("movies_pipeline")
REPORTS_DIR = PROJECT_ROOT / "reports"
REFERENCE_DIR = load_config().data_dir / "reference"

MAX_AGE_DAYS = 30            # newest released film
MAX_AGE_HOURS = 72           # last real scrape
MAX_ROW_DROP = 0.20
MAX_MISSING_INCREASE = 0.15
DRIFT_METHOD = "wasserstein"
KEY_COLUMNS = {
    "tmdb": ["title", "release_date", "vote_average"],
    "numbers": ["title_url", "worldwide_box_office"],
    "rt": ["Title", "Summary", "Critics score"],
}
MONITORED_COLUMNS = {
    "tmdb": ["vote_average", "vote_count", "popularity"],
    "numbers": ["worldwide_box_office"],
    "rt": ["Critics score", "Audience score"],
}

def load(path: Path) -> pd.DataFrame:
    """Read a CSV; return an empty table if it is missing or empty."""
    try:
        return pd.read_csv(path)
    except (FileNotFoundError, pd.errors.EmptyDataError):
        return pd.DataFrame()

def freshness(films: pd.DataFrame, now: datetime | None = None) -> dict:
    """Age, in days, of the most recent film already released.

    Upcoming films are ignored: TMDB also lists movies whose release date is in the future.
    """
    today = pd.Timestamp((now or datetime.now(UTC)).date())
    dates = pd.to_datetime(films["release_date"], errors="coerce").dropna()
    released = dates[dates <= today]
    if released.empty:
        return {"last_release_date": None, "age_days": None, "ok": False}
    last = released.max()
    age_days = (today - last).days
    return {
        "last_release_date": last.date().isoformat(),
        "age_days": age_days,
        "ok": age_days <= MAX_AGE_DAYS,
    }


def scrape_freshness(data: pd.DataFrame, now: datetime | None = None) -> dict:
    """Age, in hours, of the last real scrape (frozen data has no date)."""
    dates = data.get("scraped_at", pd.Series(dtype=str))
    last = pd.to_datetime(dates, utc=True).max()
    if pd.isna(last):
        return {"age_hours": None, "ok": False}
    age = (pd.Timestamp(now or datetime.now(UTC)) - last).total_seconds() / 3600
    return {"age_hours": round(age, 1), "ok": age <= MAX_AGE_HOURS}


def completeness(current: pd.DataFrame, reference: pd.DataFrame, columns: list[str]) -> dict:
    """Compare row count and empty fields with the reference run."""
    def share(df, column):
        return float(df[column].isna().mean()) if column in df and len(df) else 1.0

    problems = []
    if current.empty:
        problems.append("0 rows")
    elif len(current) < (1 - MAX_ROW_DROP) * len(reference):
        problems.append(f"rows fell from {len(reference)} to {len(current)}")
    for column in columns:
        now_missing = share(current, column)
        too_many = len(reference) and now_missing > share(reference, column) + MAX_MISSING_INCREASE
        if now_missing == 1 or too_many:
            problems.append(f"{column}: {now_missing:.0%} missing")
    return {"rows": len(current), "problems": problems, "ok": not problems}


def split_reference_current(source: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Reference = last run that passed. Current = this run."""
    return load(REFERENCE_DIR / f"{source}.csv"), load(PROJECT_ROOT / RAW_FILES[source])

def drift_report(reference, current, columns: list[str], html_path: Path) -> dict:
    def numeric(df):
        return df.reindex(columns=columns).apply(lambda s: pd.to_numeric(
            s.astype(str).str.replace(r"[$,%]", "", regex=True), errors="coerce"))

    reference, current = numeric(reference), numeric(current)
    usable = [c for c in columns if reference[c].notna().any() and current[c].notna().any()]
    if not usable:
        return {}
    report = Report(
        [DataDriftPreset(columns=usable, method=DRIFT_METHOD), DataSummaryPreset()]
    )
    snapshot = report.run(current[usable], reference[usable])
    snapshot.save_html(str(html_path))

    drifted = {}
    for metric in snapshot.dict()["metrics"]:
        config = metric.get("config", {})
        if str(config.get("type", "")).endswith("ValueDrift"):
            value, threshold = float(metric["value"]), float(config["threshold"])
            drifted[config["column"]] = {
                "score": round(value, 4),
                "threshold": threshold,
                "drifted": value > threshold,
            }
    return drifted


def run(reports_dir: Path = REPORTS_DIR, now: datetime | None = None) -> dict:
    reports_dir.mkdir(parents=True, exist_ok=True)
    summary = {
        "generated_at": (now or datetime.now(UTC)).isoformat(timespec="seconds"),
        "sources": {},
        "drift": {},
    }
    for source in RAW_FILES:
        reference, current = split_reference_current(source)
        summary["sources"][source] = {
            "freshness": scrape_freshness(current, now),
            "completeness": completeness(current, reference, KEY_COLUMNS[source]),
        }
        html_path = reports_dir / f"monitoring_{source}.html"
        scores = drift_report(reference, current, MONITORED_COLUMNS[source], html_path)
        summary["drift"].update({f"{source}.{c}": r for c, r in scores.items()})

    tmdb = load(Path(RAW_FILES["tmdb"])).reindex(columns=["release_date"])
    summary["films"] = freshness(tmdb, now)
    (reports_dir / "monitoring.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    return summary


def failed_checks(summary: dict) -> list[str]:
    """The checks that stop the workflow. Drift is reported, not blocking."""
    problems = []
    for source, checks in summary["sources"].items():
        if not checks["freshness"]["ok"]:
            problems.append(f"{source}: stale or frozen data")
        problems += [f"{source}: {p}" for p in checks["completeness"]["problems"]]
    if not summary["films"]["ok"]:
        problems.append(f"no film released in the last {MAX_AGE_DAYS} days")
    return problems


def main() -> None:
    parser = argparse.ArgumentParser(description="Monitor the movie data.")
    parser.add_argument("--check", action="store_true", help="exit with code 1 on failure")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

    summary = run()
    for source, checks in summary["sources"].items():
        logger.info("%s: %s", source, checks)
    for column, result in summary["drift"].items():
        logger.info("drift %s: %s", column, result)

    problems = failed_checks(summary)
    for problem in problems:
        logger.error("CHECK FAILED: %s", problem)
    if not problems:  # this run becomes the next reference
        REFERENCE_DIR.mkdir(parents=True, exist_ok=True)
        for source, path in RAW_FILES.items():
            shutil.copy(path, REFERENCE_DIR / f"{source}.csv")
    if args.check and problems:
        sys.exit(1)


if __name__ == "__main__":
    main()