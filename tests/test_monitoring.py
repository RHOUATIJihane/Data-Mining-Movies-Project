from datetime import UTC, datetime

import pandas as pd

from movies_pipeline.monitoring import freshness

NOW = datetime(2026, 12, 14, 12, 0, tzinfo=UTC)


def films(*dates):
    return pd.DataFrame({"release_date": list(dates)})


def test_freshness_ok_when_a_film_was_released_recently():
    result = freshness(films("2026-12-10", "2025-01-01"), now=NOW)
    assert result["age_days"] == 4
    assert result["last_release_date"] == "2026-12-10"
    assert result["ok"]


def test_freshness_fails_when_the_last_film_is_old():
    result = freshness(films("2026-10-01"), now=NOW)
    assert result["age_days"] == 74
    assert not result["ok"]


def test_freshness_ignores_upcoming_films_and_bad_dates():
    result = freshness(films("2027-03-01", "not a date", None, "2026-12-01"), now=NOW)
    assert result["last_release_date"] == "2026-12-01"
    assert result["age_days"] == 13


def test_freshness_fails_without_any_valid_date():
    result = freshness(films(None, "oops"), now=NOW)
    assert result["last_release_date"] is None
    assert not result["ok"]
