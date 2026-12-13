"""Key indicators computed from the merged film table. Each KPI is a function with a test."""

import pandas as pd

MIN_CRITIC_REVIEWS = 20  # fewer reviews: the Tomatometer is unreliable
MIN_AUDIENCE_RATINGS = 100  # fewer ratings: the audience score is unreliable
MIN_FILMS_PER_YEAR = 5  # a year with fewer films has an unstable median


def international_share(films: pd.DataFrame) -> pd.DataFrame:
    """Excluded: films not in The Numbers, missing worldwide or international box office,
    worldwide box office of 0 or less, negative international box office."""
    df = films[films["in_numbers"]]
    df = df.dropna(subset=["international_box_office", "worldwide_box_office"])
    df = df[(df["worldwide_box_office"] > 0) & (df["international_box_office"] >= 0)]
    share = df["international_box_office"] / df["worldwide_box_office"]
    df = df.assign(intl_share=share.clip(upper=1))
    return df[["title", "year", "intl_share"]].reset_index(drop=True)


def critic_audience_gap(
    films: pd.DataFrame,
    min_critics: int = MIN_CRITIC_REVIEWS,
    min_audience: int = MIN_AUDIENCE_RATINGS,
) -> pd.DataFrame:
    """One row per film: critic score minus audience score, in percentage points.

    Columns: title, year, gap (-100 to +100, positive when critics rated higher).
    Excluded: films not in Rotten Tomatoes, films with a missing score on either side,
    fewer than min_critics critic reviews, fewer than min_audience audience ratings.
    """
    df = films[films["in_rotten"]]
    df = df.dropna(subset=["critic_score_percentage", "audience_score_percentage"])
    df = df[
        (df["critic_reviews_count"] >= min_critics) & (df["audience_rating_count"] >= min_audience)
    ]
    gap = df["critic_score_percentage"] - df["audience_score_percentage"]
    return df.assign(gap=gap)[["title", "year", "gap"]].reset_index(drop=True)


def seasonal_index(
    films: pd.DataFrame, min_films_per_year: int = MIN_FILMS_PER_YEAR
) -> pd.DataFrame:
    """One row per film: worldwide box office divided by the median of the same year.

    Columns: title, year, release_date_theaters_month, box_office_index
    (1.0 = typical film of that year, 2.0 = twice the median).
    Excluded: films not in The Numbers, worldwide box office missing or 0 or less,
    release month missing or outside 1-12, years with fewer than
    min_films_per_year eligible films.
    """
    df = films[films["in_numbers"]]
    df = df.dropna(subset=["worldwide_box_office", "release_date_theaters_month"])
    df = df[
        (df["worldwide_box_office"] > 0)                      # <- this line was missing
        & df["release_date_theaters_month"].between(1, 12)
    ]
    df = df.groupby("year").filter(lambda g: len(g) >= min_films_per_year)
    year_median = df.groupby("year")["worldwide_box_office"].transform("median")
    df = df.assign(box_office_index=df["worldwide_box_office"] / year_median)
    return df[
        ["title", "year", "release_date_theaters_month", "box_office_index"]
    ].reset_index(drop=True)


def index_by_month(indexed: pd.DataFrame) -> pd.DataFrame:
    """One row per release month: median box_office_index and number of films.

    Columns: release_date_theaters_month, median_index, films.
    """
    grouped = indexed.groupby("release_date_theaters_month")["box_office_index"]
    return pd.DataFrame({"median_index": grouped.median(), "films": grouped.size()}).reset_index()
