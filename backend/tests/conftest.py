import pytest

from config import app


@pytest.fixture(autouse=True)
def local_tasks():
    """Keep test database IDs out of the running development worker."""
    previous = app.conf.task_always_eager
    app.conf.task_always_eager = True
    yield
    app.conf.task_always_eager = previous
