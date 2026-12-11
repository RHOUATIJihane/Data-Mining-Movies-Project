import pytest

from movies_pipeline.config import load_config


def write_config(folder, data_dir="data", threshold=100):
    path = folder / "config.toml"
    path.write_text(
        f'[paths]\ndata_dir = "{data_dir}"\n[matching]\nsimilarity_threshold = {threshold}\n'
    )
    return path


def test_relative_data_dir_is_resolved_from_the_config_file(tmp_path, monkeypatch):
    monkeypatch.delenv("DATA_DIR", raising=False)
    config = load_config(write_config(tmp_path))
    assert config.data_dir == tmp_path / "data"
    assert config.similarity_threshold == 100.0


def test_data_dir_environment_variable_wins_over_the_file(tmp_path, monkeypatch):
    other = tmp_path / "elsewhere"
    monkeypatch.setenv("DATA_DIR", str(other))
    assert load_config(write_config(tmp_path)).data_dir == other


def test_the_real_config_file_loads(monkeypatch):
    monkeypatch.delenv("DATA_DIR", raising=False)
    assert load_config().similarity_threshold == 100.0


@pytest.mark.parametrize("threshold", [-1, 101])
def test_a_threshold_outside_0_100_is_rejected(tmp_path, threshold):
    with pytest.raises(ValueError):
        load_config(write_config(tmp_path, threshold=threshold))
