"""Check the movie data before it is used and before it is saved."""

import pandas as pd
import pandera.pandas as pa

# ============================================================
# THE NUMBERS SCHEMA
# ============================================================

NUMBERS_SCHEMA = pa.DataFrameSchema(
    {
        "rank": pa.Column(int, pa.Check.ge(1), nullable=False, coerce=True),
        "title": pa.Column(str, nullable=False),
        "worldwide_box_office": pa.Column(str, nullable=True),
        "domestic_box_office": pa.Column(str, nullable=True),
        "international_box_office": pa.Column(str, nullable=True),
        "domestic_share": pa.Column(str, nullable=True),
        "url": pa.Column(str, nullable=True),
        "release_year": pa.Column(str, nullable=True, required=False),
        "title_url": pa.Column(str, nullable=True),
    },
    strict=True,
    coerce=True,
)


# ============================================================
# ROTTEN TOMATOES SCHEMA
# ============================================================

ROTTEN_SCHEMA = pa.DataFrameSchema(
    {
        "Release Date (TV)": pa.Column(str, nullable=True, required=False),
        "Release Date (DVD)": pa.Column(str, nullable=True, required=False),
        "Creator": pa.Column(str, nullable=True, required=False),
        "Title": pa.Column(str, nullable=True),
        "Summary": pa.Column(str, nullable=True),
        "Director": pa.Column(str, nullable=True),
        "Producer": pa.Column(str, nullable=True),
        "Distributor": pa.Column(str, nullable=True),
        "Genre": pa.Column(str, nullable=True),
        "Original Language": pa.Column(str, nullable=True),
        "Release Date(Streaming)": pa.Column(str, nullable=True),
        "Runtime": pa.Column(str, nullable=True),
        "Critics score": pa.Column(str, nullable=True),
        "Critics reviews": pa.Column(str, nullable=True),
        "Audience score": pa.Column(str, nullable=True),
        "Audience reviews": pa.Column(str, nullable=True),
        "Screenwriter": pa.Column(str, nullable=True),
        "Production Co": pa.Column(str, nullable=True),
        "Rating": pa.Column(str, nullable=True),
        "Release Date (Theaters)": pa.Column(str, nullable=True),
        "Rerelease Date (Theaters)": pa.Column(str, nullable=True),
        "Release Date (Streaming)": pa.Column(str, nullable=True),
        "Box Office (Gross USA)": pa.Column(str, nullable=True),
        "Sound Mix": pa.Column(str, nullable=True),
        "Aspect Ratio": pa.Column(str, nullable=True),
    },
    strict=False,
    coerce=True,
)


# ============================================================
# TMDB SCHEMA
# ============================================================

TMDB_SCHEMA = pa.DataFrameSchema(
    {
        "tmdb_id": pa.Column(int, pa.Check.ge(1), nullable=False, unique=True, coerce=True),
        "title": pa.Column(str, nullable=False),
        "original_title": pa.Column(str, nullable=False),
        "popularity": pa.Column(float, pa.Check.ge(0), nullable=False, coerce=True),
        "vote_average": pa.Column(
            float,
            pa.Check.in_range(0, 10),
            nullable=False,
            coerce=True,
        ),
        "vote_count": pa.Column(int, pa.Check.ge(0), nullable=False, coerce=True),
        "release_date": pa.Column(str, nullable=False),
        "original_language": pa.Column(str, nullable=False),
        "genre_ids": pa.Column(str, nullable=False),
        "adult": pa.Column(bool, nullable=False, coerce=True),
    },
    strict=True,
    coerce=True,
)


rotten_cleaned_schema = pa.DataFrameSchema(
    {
        "title": pa.Column(str, nullable=False),
        "genre": pa.Column(str, nullable=False),
        "director": pa.Column(str, nullable=False),
        "original_language": pa.Column(str, nullable=False),
        "summary": pa.Column(str, nullable=False),
        "critic_reviews_count": pa.Column(int, nullable=False),
        "critic_score_percentage": pa.Column(float, nullable=False),
        "audience_score_percentage": pa.Column(float, nullable=False),
        "is_audience_rating_verified": pa.Column(bool, nullable=False),
        "audience_rating_count": pa.Column(pa.Int64, nullable=True),
        "release_date_theaters_year": pa.Column(int, nullable=False),
        "release_date_theaters_month": pa.Column(
            int, checks=pa.Check.in_range(1, 12), nullable=False
        ),
        "release_date_theaters_day": pa.Column(
            int, checks=pa.Check.in_range(1, 31), nullable=False
        ),
        "runtime_hour": pa.Column(int, nullable=False),
        "runtime_minutes": pa.Column(int, checks=pa.Check.in_range(0, 59), nullable=False),
    },
    strict=True,
    coerce=True,
)


# ---------------------------------------------------------------------
# The Numbers cleaned dataset
# ---------------------------------------------------------------------

numbers_cleaned_schema = pa.DataFrameSchema(
    {
        "rank": pa.Column(int, checks=pa.Check.ge(1), nullable=False),
        "title": pa.Column(str, nullable=False),
        "year": pa.Column(int, nullable=False),
        "domestic_box_office": pa.Column(float, nullable=False),
        "international_box_office": pa.Column(float, nullable=False),
        "worldwide_box_office": pa.Column(float, nullable=False),
        "domestic_share": pa.Column(
            float,
            checks=pa.Check.in_range(0, 100),
            nullable=True,
        ),
        "url": pa.Column(str, nullable=False),
    },
    strict=True,
    coerce=True,
)


# ---------------------------------------------------------------------
# TMDB cleaned dataset
# ---------------------------------------------------------------------

tmdb_cleaned_schema = pa.DataFrameSchema(
    {
        "tmdb_id": pa.Column(int, checks=pa.Check.ge(1), nullable=False),
        "title": pa.Column(str, nullable=False),
        "original_title": pa.Column(str, nullable=True),
        "release_date": pa.Column(pa.DateTime, nullable=True),
        "release_year": pa.Column(int, nullable=True),
        "genre_ids": pa.Column(object, nullable=True),
        "popularity": pa.Column(float, nullable=True),
        "vote_average": pa.Column(
            float,
            checks=pa.Check.in_range(0, 10),
            nullable=True,
        ),
        "vote_count": pa.Column(int, checks=pa.Check.ge(0), nullable=True),
        "original_language": pa.Column(str, nullable=True),
    },
    strict=True,
    coerce=True,
)

MASTER_SCHEMA = pa.DataFrameSchema(
    {
        # Movie identification
        "title": pa.Column(str, nullable=False),
        "year": pa.Column(float, nullable=False, coerce=True),
        # Source availability
        "in_tmdb": pa.Column(bool, nullable=False, coerce=True),
        "in_numbers": pa.Column(bool, nullable=False, coerce=True),
        "in_rotten": pa.Column(bool, nullable=False, coerce=True),
        "n_sources": pa.Column(
            int,
            checks=pa.Check.in_range(1, 3),
            nullable=False,
            coerce=True,
        ),
        # TMDB
        "release_date": pa.Column(str, nullable=True),
        "popularity": pa.Column(float, nullable=True, coerce=True),
        "vote_average": pa.Column(float, nullable=True, coerce=True),
        "vote_count": pa.Column(float, nullable=True, coerce=True),
        # The Numbers
        "rank": pa.Column(float, nullable=True, coerce=True),
        "domestic_box_office": pa.Column(float, nullable=True, coerce=True),
        "international_box_office": pa.Column(float, nullable=True, coerce=True),
        "worldwide_box_office": pa.Column(float, nullable=True, coerce=True),
        "domestic_share": pa.Column(float, nullable=True, coerce=True),
        # Rotten Tomatoes
        "genre": pa.Column(str, nullable=True),
        "director": pa.Column(str, nullable=True),
        "original_language": pa.Column(str, nullable=True),
        "summary": pa.Column(str, nullable=True),
        "critic_reviews_count": pa.Column(float, nullable=True, coerce=True),
        "critic_score_percentage": pa.Column(float, nullable=True, coerce=True),
        "audience_score_percentage": pa.Column(float, nullable=True, coerce=True),
        "is_audience_rating_verified": pa.Column(bool, nullable=True, coerce=True),
        "audience_rating_count": pa.Column(float, nullable=True, coerce=True),
        "release_date_theaters_month": pa.Column(float, nullable=True, coerce=True),
        "runtime_hour": pa.Column(float, nullable=True, coerce=True),
        "runtime_minutes": pa.Column(float, nullable=True, coerce=True),
    },
    strict=True,
    coerce=True,
)

# ---------------------------------------------------------------------
# Validation functions
# ---------------------------------------------------------------------


def validate_master(df):
    """Validate the unified master movie dataframe."""
    return MASTER_SCHEMA.validate(df, lazy=True)


def validate_rotten_cleaned(df):
    return rotten_cleaned_schema.validate(df)


def validate_numbers_cleaned(df):
    return numbers_cleaned_schema.validate(df)


def validate_tmdb_cleaned(df):
    return tmdb_cleaned_schema.validate(df)


def validate_numbers(df: pd.DataFrame) -> pd.DataFrame:
    """Validate The Numbers box-office data."""
    return NUMBERS_SCHEMA.validate(df, lazy=True)


def validate_rotten(df: pd.DataFrame) -> pd.DataFrame:
    """Validate Rotten Tomatoes movie data."""
    return ROTTEN_SCHEMA.validate(df, lazy=True)


def validate_tmdb(df: pd.DataFrame) -> pd.DataFrame:
    """Validate TMDB movie data."""
    return TMDB_SCHEMA.validate(df, lazy=True)
