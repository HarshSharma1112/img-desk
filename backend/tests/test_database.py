from concurrent.futures import ThreadPoolExecutor

import pytest
from django.core.management import call_command
from django.db import IntegrityError, connections

from desk.models import App, Issue
from desk.services import _allocate


@pytest.mark.django_db(transaction=True)
def test_schema():
    call_command("seed")
    call_command("seed")
    assert Issue.objects.count() == 2
    app = App.objects.get(prefix="LAB")
    item = app.issue_set.get()
    with pytest.raises(IntegrityError):
        Issue.objects.filter(pk=item.pk).update(
            parent=Issue.objects.exclude(app=app).get()
        )
    with pytest.raises(IntegrityError):
        Issue.objects.filter(pk=item.pk).update(priority="invalid")

    def allocate(index):
        try:
            return _allocate(
                app.pk, title=str(index), reporter_id=item.reporter_id, kind="bug"
            ).number
        finally:
            connections.close_all()

    with ThreadPoolExecutor(4) as pool:
        assert sorted(pool.map(allocate, range(8))) == list(range(2, 10))
