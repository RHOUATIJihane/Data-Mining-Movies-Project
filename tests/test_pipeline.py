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
