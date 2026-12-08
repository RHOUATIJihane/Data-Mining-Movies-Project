import pandas as pd

from movies_pipeline.matching import (
    ambiguous_matches,
    build_master,
    duplicate_keys,
    match_one_to_one,
    prepare,
)


def titles_and_years(rows):
    """rows: list of (normalized title, year). Returns two Series sharing the same index."""
    df = pd.DataFrame(rows, columns=["title", "year"])
    return df["title"], df["year"]


def test_same_title_but_different_year_does_not_match():
    left = titles_and_years([("dune", 2021)])
    right = titles_and_years([("dune", 2024)])
    assert match_one_to_one(*left, *right).empty


def test_a_row_is_never_matched_twice():
    left = titles_and_years([("dune", 2024), ("dune", 2024)])
    right = titles_and_years([("dune", 2024)])
    pairs = match_one_to_one(*left, *right)
    assert len(pairs) == 1
    assert pairs.loc[0, "score"] == 100.0


def test_similar_titles_match_only_below_a_strict_threshold():
    left = titles_and_years([("batman", 2022)])
    right = titles_and_years([("batmen", 2022)])
    assert match_one_to_one(*left, *right, threshold=100).empty
    assert len(match_one_to_one(*left, *right, threshold=80)) == 1


def test_best_score_is_assigned_first():
    left = titles_and_years([("avatar", 2025), ("avatars", 2025)])
    right = titles_and_years([("avatars", 2025)])
    pairs = match_one_to_one(*left, *right, threshold=80)
    assert pairs["left_idx"].tolist() == [1]


def test_empty_titles_and_missing_years_never_match():
    left = titles_and_years([("", 2024), ("dune", None)])
    right = titles_and_years([("", 2024), ("dune", None)])
    assert match_one_to_one(*left, *right).empty


def source_tables():
    tmdb = pd.DataFrame(
        {
            "tmdb_id": [1, 2],
            "title": ["Film A", "Film B"],
            "release_year": [2025, 2025],
            "genre_ids": [[1], [2]],
            "original_language": ["en", "fr"],
        }
    )
    numbers = pd.DataFrame(
        {
            "rank": [1, 2],
            "title": ["FILM A!", "Film C"],
            "year": [2025, 2025],
            "worldwide_box_office": [100.0, 50.0],
            "url": ["u1", "u2"],
        }
    )
    rotten = pd.DataFrame(
        {
            "title": ["film a", "Film D"],
            "release_date_theaters_year": [2025, 2025],
            "release_date_theaters_month": [3, 4],
            "release_date_theaters_day": [1, 2],
            "critic_score_percentage": [80.0, 60.0],
        }
    )
    return tmdb, numbers, rotten


def test_build_master_keeps_every_movie_once_and_tracks_sources():
    master = build_master(*source_tables())
    assert len(master) == 4
    assert master["title"].tolist() == ["Film A", "Film B", "Film C", "Film D"]
    assert master["n_sources"].tolist() == [3, 1, 1, 1]
    assert master["in_tmdb"].tolist() == [True, True, False, False]
    assert master["in_numbers"].tolist() == [True, False, True, False]
    assert master["in_rotten"].tolist() == [True, False, False, True]
    assert master["master_id"].tolist() == [0, 1, 2, 3]
    assert master.loc[0, "numbers_worldwide_box_office"] == 100.0
    assert master.loc[0, "rotten_critic_score_percentage"] == 80.0


def test_build_master_drops_junk_columns_and_does_not_modify_inputs():
    tables = source_tables()
    before = [table.copy() for table in tables]
    master = build_master(*tables)
    assert "tmdb_genre_ids" not in master.columns
    assert "numbers_url" not in master.columns
    assert "rotten_release_date_theaters_day" not in master.columns
    assert "rotten_release_date_theaters_month" in master.columns
    for table, original in zip(tables, before, strict=True):
        pd.testing.assert_frame_equal(table, original)


def test_ambiguous_matches_and_duplicate_keys_find_repeated_titles():
    tmdb, numbers, _ = source_tables()
    tmdb.loc[1, "title"] = "film a"  # two TMDB movies now share the title and the year
    tmdb_p = prepare(tmdb, "tmdb", year_col="release_year")
    numbers_p = prepare(numbers, "numbers")
    assert len(duplicate_keys(tmdb_p, "tmdb")) == 2
    assert len(ambiguous_matches(tmdb_p, "tmdb", numbers_p, "numbers")) == 2
