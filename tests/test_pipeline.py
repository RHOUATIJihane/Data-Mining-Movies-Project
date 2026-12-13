import shutil
from pathlib import Path

import pandas as pd
import pytest
import requests

from movies_pipeline import pipeline

FROZEN = Path(__file__).resolve().parents[1] / "data" / "frozen"
print("forzen", FROZEN)


@pytest.fixture
def no_internet(monkeypatch):
    def refuse(*args, **kwargs):
        raise requests.ConnectionError("No internet in this test")

    monkeypatch.setattr(requests, "get", refuse)


def data_dir_with_frozen_copy(folder: Path) -> Path:
    shutil.copytree(FROZEN, folder / "frozen")
    return folder


def test_pipeline_frozen_runs_offline(tmp_path):
    data_dir = data_dir_with_frozen_copy(tmp_path)
    print("data_dir", data_dir, tmp_path)
    output = pipeline.run("frozen", data_dir)

    table = pd.read_csv(output)

    # Check that the merged dataset is not empty.
    assert len(table) > 0

    # Check that all three sources are represented.
    assert table["in_tmdb"].any()
    assert table["in_numbers"].any()
    assert table["in_rotten"].any()

    # Check that movie titles are valid.
    assert table["title"].notna().all()
    assert table["title"].ne("").all()


def test_pipeline_is_idempotent(tmp_path):
    data_dir = data_dir_with_frozen_copy(tmp_path)
    print("data_dir", data_dir, tmp_path)
    first = pd.read_csv(pipeline.run("frozen", data_dir))
    second = pd.read_csv(pipeline.run("frozen", data_dir))

    # Check that the number of movies remains unchanged.
    assert len(second) == len(first)

    # Check that the entire dataset remains identical.
    assert second.equals(first)

    # Check that each movie appears only once.
    assert not second.duplicated(subset=["title", "year"]).any()


def test_merge_raw_keeps_the_fresh_row_and_adds_new_ones():
    old = pd.DataFrame({"tmdb_id": [1, 2], "vote_count": [10, 20], "genre_ids": ["[1]", "[2]"]})
    fresh = pd.DataFrame({"tmdb_id": [2, 3], "vote_count": [99, 5], "genre_ids": [[2], [3]]})
    merged = pipeline.merge_raw(old, fresh, key="tmdb_id")
    assert merged["tmdb_id"].tolist() == [1, 2, 3]
    assert merged.loc[1, "vote_count"] == 99
    assert merged.loc[2, "genre_ids"] == "[3]"


def test_merge_raw_without_fresh_rows_changes_nothing():
    old = pd.DataFrame({"tmdb_id": [1], "vote_count": [10], "genre_ids": ["[1]"]})
    assert pipeline.merge_raw(old, pd.DataFrame(), key="tmdb_id") is old
