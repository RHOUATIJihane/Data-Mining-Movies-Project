from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py"
MASTER = APP.parents[1] / "data" / "master" / "merged_db.csv"


@pytest.mark.skipif(not MASTER.exists(), reason="the master table has not been built")
def test_app_starts_without_error():
    app = AppTest.from_file(str(APP), default_timeout=60).run()
    assert not app.exception
    assert app.title[0].value.startswith("Movies")
    assert len(app.tabs) == 3
