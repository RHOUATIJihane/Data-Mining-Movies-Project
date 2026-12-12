"""Clean each movie source (TMDB, The Numbers, Rotten Tomatoes).

Each function takes the raw table as read from the CSV file and returns a new, cleaned
table. No function reads or writes a file, and none modifies its input.
"""

import ast
import re
import unicodedata

import pandas as pd

TMDB_COLUMNS = [
    "tmdb_id",
    "title",
    "original_title",
    "release_date",
    "release_year",
    "genre_ids",
    "popularity",
    "vote_average",
    "vote_count",
    "original_language",
]

NUMBERS_MONEY_COLUMNS = ["domestic_box_office", "worldwide_box_office", "international_box_office"]

NUMBERS_COLUMNS = [
    "rank",
    "title",
    "year",
    "domestic_box_office",
    "international_box_office",
    "worldwide_box_office",
    "domestic_share",
    "url",
]

ROTTEN_REQUIRED_COLUMNS = ["Title", "Release Date (Theaters)", "Critics score", "Audience score"]
ROTTEN_KEPT_COLUMNS = [
    "Title",
    "Audience score",
    "Critics reviews",
    "Critics score",
    "Audience reviews",
    "Release Date (Theaters)",
    "Genre",
    "Director",
    "Original Language",
    "Runtime",
    "Summary",
]
ROTTEN_NOT_EMPTY_COLUMNS = ["Genre", "Director", "Original Language", "Runtime", "Summary"]
ROTTEN_DATE_PATTERN = r"^[A-Z][a-z]{2} \d{1,2}, \d{4}(, (Limited|Wide|Original))?$"
ROTTEN_RELEASE_TYPE_PATTERN = r",\s*(?:Wide|Limited|Original)\s*$"
ROTTEN_DROPPED_COLUMNS = [
    "critics score",
    "critics reviews",
    "audience score",
    "audience reviews",
    "runtime",
    "release date (theaters)",
]


def normalize_title(title) -> str:
    """Lowercase, strip accents, keep only letters, digits and single spaces.

    Digits are kept to avoid false matches such as "1917" and "17".
    A title without any latin character becomes the empty string.
    """
    title = unicodedata.normalize("NFKD", str(title).lower())
    title = "".join(c for c in title if not unicodedata.combining(c))
    title = re.sub(r"[^a-z\s0-9]", "", title)
    return re.sub(r"\s+", " ", title).strip()


def clean_tmdb(raw: pd.DataFrame) -> pd.DataFrame:
    """Return one row per movie, with a real date, a release year and genre_ids as lists.

    Rows without title are dropped. The same tmdb_id is kept once. A movie that appears
    several times with the same normalized title and the same year is kept once: the
    row with the most votes (then the highest popularity) wins. Titles without any latin
    character are never compared with each other.
    """
    df = raw.dropna(subset=["title"]).copy()
    df = df.drop_duplicates(subset="tmdb_id", keep="first")

    df["release_date"] = pd.to_datetime(df["release_date"], errors="coerce")
    df["release_year"] = df["release_date"].dt.year

    df["title_norm"] = df["title"].map(normalize_title)
    df = df.sort_values(["vote_count", "popularity"], ascending=False)
    is_comparable = df["title_norm"] != ""
    is_copy = df.duplicated(subset=["title_norm", "release_year"], keep="first")
    df = df[~(is_comparable & is_copy)].sort_index().drop(columns="title_norm")

    df["genre_ids"] = df["genre_ids"].apply(lambda x: ast.literal_eval(x) if pd.notna(x) else [])
    df["tmdb_id"] = df["tmdb_id"].astype(int)

    return df[TMDB_COLUMNS].reset_index(drop=True)


def clean_numbers(raw: pd.DataFrame) -> pd.DataFrame:
    """Return the worldwide box office of The Numbers with numeric columns and a year.

    Money columns ("$1,234") and domestic_share ("45.2%") become floats. The title and the
    year are read from title_url, which has the form "Title (2026)": the title column of
    the raw file is sometimes truncated.
    """
    df = raw.copy()

    for column in NUMBERS_MONEY_COLUMNS:
        df[column] = (
            df[column].str.replace("$", "", regex=False).str.replace(",", "", regex=False)
        ).astype(float)
    df["domestic_share"] = df["domestic_share"].str.replace("%", "", regex=False).astype(float)

    df["year"] = df["title_url"].str.extract(r"\((\d{4})\)")[0].astype(int)
    df["title"] = df["title_url"].str.extract(r"^(.*?)(?=\s*\(\d{4}\))")[0]

    return df[NUMBERS_COLUMNS].reset_index(drop=True)


def clean_rotten_tomatoes(raw: pd.DataFrame) -> pd.DataFrame:
    """Return the Rotten Tomatoes movies with numeric scores, counts, date parts and runtime.

    Movies without release date, critics score, audience score, genre, director, language,
    runtime or summary are dropped, as are movies whose release date has an unexpected
    format. A movie is kept once per title and release year.
    """
    df = raw.dropna(how="all")
    df = df[df[ROTTEN_REQUIRED_COLUMNS].notnull().all(axis=1)]
    df = df[ROTTEN_KEPT_COLUMNS]
    df = df[df[ROTTEN_NOT_EMPTY_COLUMNS].notnull().all(axis=1)].copy()
    df.columns = df.columns.str.lower()

    # "30 Reviews" -> 30 ; "1,200 Reviews" -> 1200 ; "30%" -> 30.0
    critic_reviews = df["critics reviews"].str.replace(" Reviews", "", regex=False)
    df["critic_reviews_count"] = pd.to_numeric(
        critic_reviews.str.replace(",", "", regex=False), errors="coerce"
    )
    df["critic_score_percentage"] = df["critics score"].str.replace("%", "", regex=False)
    df["critic_score_percentage"] = df["critic_score_percentage"].astype(float)
    df["audience_score_percentage"] = df["audience score"].str.replace("%", "", regex=False)
    df["audience_score_percentage"] = df["audience_score_percentage"].astype(float)

    # "250+ Verified Ratings" -> True, 250 ; "Fewer than 50 Ratings" -> False, 50
    df["is_audience_rating_verified"] = df["audience reviews"].str.contains(
        "Verified", case=False, na=False
    )
    df["audience_rating_count"] = (
        df["audience reviews"]
        .str.replace(",", "", regex=False)
        .str.extract(r"(\d+)")[0]
        .astype("Int64")
    )

    # "Mar 28, 2025, Wide" -> 2025-03-28 ; rows with another format are dropped
    release = "release date (theaters)"
    df = df[df[release].astype("string").str.match(ROTTEN_DATE_PATTERN, na=False)].copy()
    df[release] = df[release].str.replace(ROTTEN_RELEASE_TYPE_PATTERN, "", regex=True)
    df[release] = pd.to_datetime(df[release], format="%b %d, %Y", errors="coerce")
    df["release_date_theaters_year"] = df[release].dt.year
    df["release_date_theaters_month"] = df[release].dt.month
    df["release_date_theaters_day"] = df[release].dt.day

    # "1h 45m" -> 1 hour and 45 minutes ; a missing part counts as 0
    for part, unit in [("runtime_hour", "h"), ("runtime_minutes", "m")]:
        number = df["runtime"].str.extract(rf"(\d+)\s*{unit}", expand=False)
        df[part] = pd.to_numeric(number, errors="coerce").fillna(0).astype("Int64")

    df = df.drop(columns=ROTTEN_DROPPED_COLUMNS)
    df = df.rename(columns={"original language": "original_language"})
    df = df.drop_duplicates(subset=["title", "release_date_theaters_year"], keep="first")
    return df.reset_index(drop=True)
