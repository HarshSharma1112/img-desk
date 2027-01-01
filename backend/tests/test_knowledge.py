import pytest
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from rest_framework.exceptions import ValidationError

from desk.incidents import act
from desk.knowledge import promote, search, sections, write
from desk.models import FIELDS, App, Repository
from desk.repositories import address, sync
from desk.services import mutate


@pytest.mark.django_db
def test_publish():
    call_command("seed")
    app = App.objects.get(prefix="LAB")
    user = app.appmembership_set.get(role="maintainer").user
    act(user, app.pk, 1, {"severity": 2})
    act(user, app.pk, 1, {"action": "ack"})
    for stage in ("identified", "monitoring", "resolved"):
        act(user, app.pk, 1, {"stage": stage, "body": "fixed"})
    write(user, app.pk, 1, {"summary": "restarting"})
    assert not search(user, "restart")
    with pytest.raises(ValidationError):
        mutate(user, app.pk, {"action": "reject"}, 1)
    write(user, app.pk, 1, dict.fromkeys(FIELDS, "restarting"), True)
    promote(user, app.pk, 1, "deployment", ["fix"])
    assert len(search(user, "restart")) == 2
    with pytest.raises(PermissionDenied):
        search(app.issue_set.get().reporter, "restart", app.pk)
    mutate(user, app.pk, {"action": "reject"}, 1)


@pytest.mark.django_db
def test_sync(monkeypatch):
    call_command("seed")
    app = App.objects.get(prefix="LAB")
    user = app.appmembership_set.get(role="developer").user
    with pytest.raises(ValidationError):
        address("https://localhost/foo")
    repo = Repository.objects.create(app=app, url="https://github.com/example/demo")
    snapshot = {"README.md": "# First\nblue\n## Second\nrestart"}
    monkeypatch.setattr("desk.repositories.fetch", lambda url: snapshot)
    assert sync(repo.pk)
    assert search(user, "restart", app.pk, True)[0]["heading"] == "Second"
    snapshot["../bad.md"] = "bad"
    assert not sync(repo.pk)
    assert repo.document_set.count() == 1
    snapshot.clear()
    assert sync(repo.pk) and not repo.document_set.exists()
    assert len(list(sections("# Text\n```\n# code\n```"))) == 1
