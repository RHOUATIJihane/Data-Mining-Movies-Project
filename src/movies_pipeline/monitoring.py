"""Watch the data. For now: how recent is the most recent film of the table?

TP6 adds the other checks (completeness, drift) to this module.
"""

from datetime import UTC, datetime

import pandas as pd

MAX_AGE_DAYS = 30  # older than this, the table is called stale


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
