from datetime import UTC, datetime

import pandas as pd

from movies_pipeline.monitoring import (
    completeness,
    failed_checks,
    freshness,
    scrape_freshness,
)

NOW = datetime(2026, 1, 2, 11, 0, tzinfo=UTC)


def scraped(when: str, rows: int = 3) -> pd.DataFrame:
    return pd.DataFrame({"title": ["Film"] * rows, "scraped_at": [when] * rows})


def summary(fresh: bool = True, drifted: bool = False) -> dict:
    return {
        "sources": {
            "tmdb": {
                "freshness": {"ok": fresh},
                "completeness": {"problems": []},
            }
        },
        "films": {"ok": True},
        "drift": {"tmdb.popularity": {"drifted": drifted}},
    }


def test_freshness_ok_when_recent():
    result = scrape_freshness(scraped("2026-01-01T23:00:00+00:00"), now=NOW)
    assert result["age_hours"] == 12.0
    assert result["ok"]


def test_freshness_fails_after_nine_days():
    result = scrape_freshness(scraped("2025-12-24T11:00:00+00:00"), now=NOW)
    assert result["age_hours"] == 216.0
    assert not result["ok"]


def test_upcoming_films_are_ignored():
    films = pd.DataFrame({"release_date": ["2026-01-01", "2026-06-01"]})
    result = freshness(films, now=NOW)
    assert result["last_release_date"] == "2026-01-01"
    assert result["ok"]


def test_completeness_reports_missing_rows():
    reference = scraped("2026-01-01", rows=100)
    current = reference.iloc[:52]  # 48 rows removed
    result = completeness(current, reference, ["title"])
    assert result["rows"] == 52
    assert result["problems"] == ["rows fell from 100 to 52"]
    assert not result["ok"]


def test_failed_checks_when_only_freshness_fails():
    assert len(failed_checks(summary(fresh=False))) == 1


def test_drift_does_not_block():
    assert failed_checks(summary(drifted=True)) == []
