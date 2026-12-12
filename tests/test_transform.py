import pandas as pd
import pytest

from movies_pipeline.transform import (
    clean_numbers,
    clean_rotten_tomatoes,
    clean_tmdb,
    normalize_title,
)


def raw_tmdb(rows):
    """rows: list of (tmdb_id, title, release_date, vote_count)."""
    df = pd.DataFrame(rows, columns=["tmdb_id", "title", "release_date", "vote_count"])
    df["original_title"] = df["title"]
    df["genre_ids"] = "[28, 12]"
    df["popularity"] = 1.0
    df["vote_average"] = 7.0
    df["original_language"] = "en"
    df["adult"] = False
    return df


def raw_numbers(title_urls):
    df = pd.DataFrame({"title_url": title_urls})
    df["title"] = "truncated"
    df["rank"] = range(1, len(df) + 1)
    df["domestic_box_office"] = "$1,000"
    df["international_box_office"] = "$2,500"
    df["worldwide_box_office"] = "$3,500"
    df["domestic_share"] = "28.6%"
    df["url"] = "https://www.the-numbers.com/movie/x"
    return df


def raw_rotten(rows):
    """rows: list of (title, release date, audience reviews, runtime)."""
    df = pd.DataFrame(
        rows, columns=["Title", "Release Date (Theaters)", "Audience reviews", "Runtime"]
    )
    df["Critics score"] = "85%"
    df["Audience score"] = "90%"
    df["Critics reviews"] = "1,200 Reviews"
    df["Genre"] = "Drama"
    df["Director"] = "Someone"
    df["Original Language"] = "English"
    df["Summary"] = "A film."
    return df


def test_normalize_title_strips_accents_punctuation_and_keeps_digits():
    assert normalize_title("  Amélie: Le  Fabuleux Destin! ") == "amelie le fabuleux destin"
    assert normalize_title("1917") == "1917"
    assert normalize_title("기생충") == ""


def test_clean_tmdb_keeps_most_voted_copy_and_converts_genres():
    raw = raw_tmdb(
        [
            (1, "Dune", "2024-03-01", 10),
            (2, "DUNE!", "2024-06-01", 500),
            (3, "Dune", "2025-03-01", 5),
            (3, "Dune again", "2025-03-01", 5),
            (4, None, "2025-03-01", 5),
        ]
    )
    result = clean_tmdb(raw)
    assert result["tmdb_id"].tolist() == [2, 3]
    assert result.loc[0, "genre_ids"] == [28, 12]
    assert result.loc[0, "release_year"] == 2024
    assert "adult" not in result.columns
    assert len(raw) == 5


def test_clean_numbers_converts_money_and_reads_title_and_year_from_url():
    result = clean_numbers(raw_numbers(["Avatar: Fire and Ash (2025)"]))
    assert result.loc[0, "title"] == "Avatar: Fire and Ash"
    assert result.loc[0, "year"] == 2025
    assert result.loc[0, "worldwide_box_office"] == 3500.0
    assert result.loc[0, "domestic_share"] == 28.6


def test_clean_rotten_tomatoes_converts_values_and_drops_bad_dates():
    raw = raw_rotten(
        [
            ("Film A", "Mar 28, 2025, Wide", "1,250+ Verified Ratings", "1h 45m"),
            ("Film B", "Mar 28, 2025", "Fewer than 50 Ratings", "2h"),
            ("Film C", "not a date", "500+ Verified Ratings", "1h 30m"),
        ]
    )
    result = clean_rotten_tomatoes(raw)
    assert result["title"].tolist() == ["Film A", "Film B"]
    first = result.loc[0]
    assert first["critic_reviews_count"] == 1200
    assert first["critic_score_percentage"] == 85.0
    assert first["audience_rating_count"] == 1250
    assert bool(first["is_audience_rating_verified"]) is True
    assert (first["release_date_theaters_year"], first["release_date_theaters_month"]) == (2025, 3)
    assert (first["runtime_hour"], first["runtime_minutes"]) == (1, 45)
    assert (result.loc[1, "runtime_hour"], result.loc[1, "runtime_minutes"]) == (2, 0)
    assert bool(result.loc[1, "is_audience_rating_verified"]) is False


@pytest.mark.parametrize("function", [clean_tmdb, clean_numbers, clean_rotten_tomatoes])
def test_cleaning_does_not_modify_its_input(function):
    raw = {
        clean_tmdb: raw_tmdb([(1, "Dune", "2024-03-01", 10)]),
        clean_numbers: raw_numbers(["Dune (2024)"]),
        clean_rotten_tomatoes: raw_rotten(
            [("Dune", "Mar 01, 2024, Wide", "50+ Verified Ratings", "2h 30m")]
        ),
    }[function]
    before = raw.copy()
    function(raw)
    pd.testing.assert_frame_equal(raw, before)


def test_clean_rotten_tomatoes_drops_movies_without_title():
    raw = raw_rotten(
        [
            ("Film A", "Mar 28, 2025, Wide", "10 Verified Ratings", "2h"),
            (None, "Mar 28, 2025, Wide", "10 Verified Ratings", "2h"),
        ]
    )
    assert clean_rotten_tomatoes(raw)["title"].tolist() == ["Film A"]
