import numpy as np
import pandas as pd
import pytest

from movies_pipeline.kpis import (
    critic_audience_gap,
    index_by_month,
    international_share,
    seasonal_index,
)


def make_films(rows: list[dict]) -> pd.DataFrame:
    """Un DataFrame de films. Chaque dict ne donne que les champs à changer :
    les autres prennent une valeur valide par défaut."""
    default = {
        "title": "Film",
        "year": 2010,
        "in_numbers": True,
        "in_rotten": True,
        "domestic_box_office": 40e6,
        "international_box_office": 60e6,
        "worldwide_box_office": 100e6,
        "critic_score_percentage": 80.0,
        "audience_score_percentage": 70.0,
        "critic_reviews_count": 200,
        "audience_rating_count": 5000,
        "release_date_theaters_month": 6,
    }
    return pd.DataFrame([{**default, **row} for row in rows])


# ---------- international_share ----------
def test_international_share_value():
    films = make_films(
        [{"title": "A", "international_box_office": 60e6, "worldwide_box_office": 100e6}]
    )
    result = international_share(films)

    assert len(result) == 1
    row = result.iloc[0]
    assert row["title"] == "A"
    assert row["intl_share"] == pytest.approx(0.6)


def test_international_share_excludes_invalid_films():
    films = make_films(
        [
            {"title": "ok"},
            {"title": "not_in_numbers", "in_numbers": False},
            {"title": "zero_worldwide", "worldwide_box_office": 0.0},
            {"title": "negative_intl", "international_box_office": -1e6},
            {"title": "missing_intl", "international_box_office": np.nan},
        ]
    )
    result = international_share(films)

    assert list(result["title"]) == ["ok"]


def test_international_share_is_capped_at_one():
    # international > worldwide : donnée incohérente, la part est plafonnée à 1
    films = make_films([{"international_box_office": 12e6, "worldwide_box_office": 10e6}])

    assert international_share(films).iloc[0]["intl_share"] == 1.0


# ---------- critic_audience_gap ----------
def test_critic_audience_gap_sign_and_value():
    films = make_films(
        [
            {
                "title": "critics_higher",
                "critic_score_percentage": 90.0,
                "audience_score_percentage": 70.0,
            },
            {"title": "equal", "critic_score_percentage": 70.0, "audience_score_percentage": 70.0},
            {
                "title": "audience_higher",
                "critic_score_percentage": 40.0,
                "audience_score_percentage": 80.0,
            },
        ]
    )
    result = critic_audience_gap(films).set_index("title")

    assert result.loc["critics_higher", "gap"] == 20
    assert result.loc["equal", "gap"] == 0
    assert result.loc["audience_higher", "gap"] == -40


def test_critic_audience_gap_excludes_unreliable_films():
    films = make_films(
        [
            {"title": "ok"},
            {"title": "not_in_rotten", "in_rotten": False},
            {"title": "few_critics", "critic_reviews_count": 10},
            {"title": "few_audience", "audience_rating_count": 50},
            {"title": "no_audience_score", "audience_score_percentage": np.nan},
        ]
    )
    result = critic_audience_gap(films)

    assert list(result["title"]) == ["ok"]


# ---------- seasonal_index ----------
def test_seasonal_index_relative_to_year_median():
    films = make_films(
        [
            {"title": "A", "worldwide_box_office": 100e6, "release_date_theaters_month": 12},
            {"title": "B", "worldwide_box_office": 50e6, "release_date_theaters_month": 6},
            {"title": "C", "worldwide_box_office": 10e6, "release_date_theaters_month": 1},
        ]
    )
    result = seasonal_index(films, min_films_per_year=3).set_index("title")

    # la médiane de 2010 est 50M (film B)
    assert result.loc["B", "box_office_index"] == pytest.approx(1.0)
    assert result.loc["A", "box_office_index"] == pytest.approx(2.0)
    assert result.loc["C", "box_office_index"] == pytest.approx(0.2)


def test_seasonal_index_excludes_invalid_films():
    films = make_films(
        [
            {"title": "A", "worldwide_box_office": 100e6},
            {"title": "B", "worldwide_box_office": 50e6},
            {"title": "C", "worldwide_box_office": 10e6},
            {"title": "not_in_numbers", "in_numbers": False},
            {"title": "zero_box_office", "worldwide_box_office": 0.0},
            {"title": "month_13", "release_date_theaters_month": 13},
            {"title": "no_month", "release_date_theaters_month": np.nan},
        ]
    )
    result = seasonal_index(films, min_films_per_year=3)

    assert list(result["title"]) == ["A", "B", "C"]


def test_seasonal_index_drops_years_with_too_few_films():
    films = make_films(
        [
            {"title": "A", "year": 2010},
            {"title": "B", "year": 2010},
            {"title": "C", "year": 2010},
            {"title": "alone", "year": 2012},  # seul film de 2012
        ]
    )
    result = seasonal_index(films, min_films_per_year=3)

    assert set(result["year"]) == {2010}


def test_seasonal_index_median_is_computed_per_year():
    films = make_films(
        [
            {"title": "a1", "year": 2010, "worldwide_box_office": 100e6},
            {"title": "a2", "year": 2010, "worldwide_box_office": 50e6},
            {"title": "a3", "year": 2010, "worldwide_box_office": 10e6},
            {"title": "b1", "year": 2020, "worldwide_box_office": 400e6},
            {"title": "b2", "year": 2020, "worldwide_box_office": 200e6},
            {"title": "b3", "year": 2020, "worldwide_box_office": 100e6},
        ]
    )
    result = seasonal_index(films, min_films_per_year=3).set_index("title")

    # chaque année est comparée à sa propre médiane (50M puis 200M)
    assert result.loc["a2", "box_office_index"] == pytest.approx(1.0)
    assert result.loc["b2", "box_office_index"] == pytest.approx(1.0)
    assert result.loc["b1", "box_office_index"] == pytest.approx(2.0)


# ---------- index_by_month ----------
def test_index_by_month_median_and_count():
    films = make_films(
        [
            {"title": "A", "worldwide_box_office": 100e6, "release_date_theaters_month": 12},
            {"title": "B", "worldwide_box_office": 50e6, "release_date_theaters_month": 12},
            {"title": "C", "worldwide_box_office": 10e6, "release_date_theaters_month": 1},
        ]
    )
    indexed = seasonal_index(films, min_films_per_year=3)
    monthly = index_by_month(indexed).set_index("release_date_theaters_month")

    assert monthly.loc[12, "films"] == 2
    assert monthly.loc[12, "median_index"] == pytest.approx(1.5)  # médiane de 2.0 et 1.0
    assert monthly.loc[1, "median_index"] == pytest.approx(0.2)
