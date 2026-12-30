"""Fixtures for more than one test file."""
import os
import tempfile
import time

import pytest

if hasattr(time, "tzset"):          # what "today" is must not depend on where the tests run
    os.environ["TZ"] = "UTC"
    time.tzset()
if not os.environ.get("PARASANG_DATA"):         # no test may ever meet the data of whoever runs it
    os.environ["PARASANG_DATA"] = os.path.join(tempfile.mkdtemp(prefix="parasang-tests-"), "data.json")


@pytest.fixture
def make(tmp_path):
    """The app with a clock the test moves (tests/qt_day.py). A file may have a `make` of its own."""
    from qt_day import making
    yield from making(tmp_path)
