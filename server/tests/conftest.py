import os

import pytest


@pytest.fixture(autouse=True)
def the_umask_stays_in_the_server():
    """The server makes its files private for its whole process. Here that is also everybody else's."""
    old = os.umask(0o022)
    os.umask(old)
    yield
    os.umask(old)
