from concurrent.futures import ThreadPoolExecutor

import pytest
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.db import connections
from rest_framework.exceptions import ValidationError

from desk.incidents import act, escalate
from desk.models import App, Notification


@pytest.mark.django_db
def test_incident(settings):
    call_command("seed")
    app = App.objects.get(prefix="LAB")
    manager = app.appmembership_set.get(role="maintainer").user

    def change(**data):
        return act(manager, app.pk, 1, data)

    row = change(severity=1)
    assert not escalate(row.pk)
    settings.ACK_SECONDS = 0
    assert escalate(row.pk) and not escalate(row.pk)
    assert Notification.objects.filter(message="escalation").count() == 2
    with pytest.raises(PermissionDenied):
        act(app.issue_set.get().reporter, app.pk, 1, {"action": "ack"})
    row = change(action="ack")
    assert row.acknowledged >= row.created
    with pytest.raises(ValidationError):
        change(stage="resolved", body="skip")
    for stage in ("identified", "monitoring", "resolved"):
        row = change(stage=stage, body="update")
    assert row.resolved >= row.acknowledged
    assert not escalate(row.pk)


@pytest.mark.django_db(transaction=True)
def test_race(settings):
    call_command("seed")
    app = App.objects.get(prefix="LAB")
    user = app.appmembership_set.get(role="admin").user
    row = act(user, app.pk, 1, {"severity": 3})
    settings.ACK_SECONDS = 0

    def run(ack):
        try:
            if ack:
                act(user, app.pk, 1, {"action": "ack"})
            else:
                escalate(row.pk)
        finally:
            connections.close_all()

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(run, [True, False]))
    row.refresh_from_db()
    assert row.acknowledged and (not row.escalated or row.escalated <= row.acknowledged)


@pytest.mark.django_db
def test_metrics(client):
    call_command("seed")
    app = App.objects.get(prefix="LAB")
    path = f"/api/apps/{app.pk}/issues/1/incident/"
    user = app.appmembership_set.get(role="admin").user
    act(user, app.pk, 1, {"severity": 1})
    row = act(user, app.pk, 1, {"action": "ack"})
    client.force_login(user)
    assert (
        client.get(path).json()["tta"]
        == (row.acknowledged - row.created).total_seconds()
    )
    client.force_login(app.issue_set.get().reporter)
    assert client.get(path).status_code == 403
