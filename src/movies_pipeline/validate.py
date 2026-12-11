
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
        "Title": pa.Column(str, nullable=False),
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
        "Release Date (TV)": pa.Column(str, nullable=True),
        "Release Date (DVD)": pa.Column(str, nullable=True),
        "Creator": pa.Column(str, nullable=True),
    },
    strict=True,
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
        "release_date": pa.Column(str, nullable=True),
        "original_language": pa.Column(str, nullable=False),
        "genre_ids": pa.Column(str, nullable=True),
        "adult": pa.Column(bool, nullable=False, coerce=True),
    },
    strict=True,
    coerce=True,
)


# ============================================================
# VALIDATION FUNCTIONS
# ============================================================

def validate_numbers(df: pd.DataFrame) -> pd.DataFrame:
    """Validate The Numbers box-office data."""
    return NUMBERS_SCHEMA.validate(df, lazy=True)


def validate_rotten(df: pd.DataFrame) -> pd.DataFrame:
    """Validate Rotten Tomatoes movie data."""
    return ROTTEN_SCHEMA.validate(df, lazy=True)


def validate_tmdb(df: pd.DataFrame) -> pd.DataFrame:
    """Validate TMDB movie data."""
    return TMDB_SCHEMA.validate(df, lazy=True)
