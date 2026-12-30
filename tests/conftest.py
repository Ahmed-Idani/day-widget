"""Fixtures for more than one test file."""
import pytest


@pytest.fixture
def make(tmp_path):
    """The app with a clock the test moves (tests/qt_day.py). A file may have a `make` of its own."""
    from qt_day import making
    yield from making(tmp_path)
