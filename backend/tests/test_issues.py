from concurrent.futures import ThreadPoolExecutor

import pytest
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import connections
from rest_framework.test import APIClient

from desk.models import App, AppMembership, Issue
from desk.services import mutate


@pytest.fixture
def setup(db):
    call_command("seed")
    app = App.objects.get(prefix="LAB")

    def actor(role):
        c = APIClient()
        c.force_login(get_user_model().objects.get(username="fixture-LAB-" + role))
        return c

    return actor, f"/api/apps/{app.pk}/", app


sample = {"title": "Help", "kind": "bug", "description": "Something broke"}


def test_issue(setup):
    actor, base, app = setup
    reporter = actor("reporter")
    path = base + "issues/"
    assert (
        reporter.post(path, {**sample, "priority": "high"}, format="json").status_code
        == 403
    )
    r = reporter.post(path, sample, format="json")
    assert r.status_code == 201, r.content
    detail = path + "2/"
    assert reporter.patch(detail, {"title": "x"}, format="json").status_code == 403
    assert (
        actor("viewer").patch(detail, {"title": "x"}, format="json").status_code == 403
    )
    dev = actor("developer")
    assert dev.patch(detail, {"action": "accept"}, format="json").status_code == 403
    user = app.appmembership_set.get(role="developer").user_id
    mgr = actor("maintainer")
    assert (
        mgr.patch(
            detail, {"action": "accept", "assignee": user}, format="json"
        ).status_code
        == 200
    )
    assert dev.patch(detail, {"status": "done"}, format="json").status_code == 400
    for state in ("todo", "in_progress", "done"):
        assert dev.patch(detail, {"status": state}, format="json").status_code == 200
    assert dev.get("/api/me/").json()["resolved"] == 1
    assert dev.get(base + "mine/?status=done&size=1").json()["count"] == 1
    assert "done" in dev.get(base + "board/").json()["columns"]
    assert len(dev.get(detail).json()["activity"]) == 5
    assert "activity" not in reporter.get(detail).json()
    assert (
        reporter.patch(detail, {"action": "reopen"}, format="json").status_code == 200
    )
    other = get_user_model().objects.create_user(username="outsider")
    reporter.force_login(other)
    assert reporter.get(detail).status_code == 403
    AppMembership.objects.create(user=other, app=app, role="reporter")
    assert reporter.get(detail).status_code == 404


def test_files(setup):
    actor, base, app = setup
    c = actor("reporter")
    path = base + "issues/"

    def submit(data):
        return c.post(
            path,
            {**sample, "files": SimpleUploadedFile("test.pdf", data)},
            format="multipart",
        )

    assert submit(b"bad").status_code == 400
    assert app.issue_set.count() == 1
    r = submit(b"%PDF-1.5")
    assert r.status_code == 201, r.content
    file = r.json()["attachments"][0]["id"]
    assert c.get(path + f"2/files/{file}/").status_code == 200


def test_graph(setup):
    actor, base, _app = setup
    c = actor("admin")
    path = base + "issues/"
    assert c.post(path, {**sample, "parent": 1}, format="json").status_code == 201
    assert c.patch(path + "1/", {"parent": 2}, format="json").status_code == 400
    assert (
        c.patch(
            path + "1/",
            {
                "assignee": App.objects.get(prefix="DEMO")
                .appmembership_set.first()
                .user_id
            },
            format="json",
        ).status_code
        == 400
    )
    assert (
        c.patch(
            path + "2/", {"action": "merge", "duplicate": 1}, format="json"
        ).status_code
        == 200
    )
    assert c.patch(path + "1/", {"action": "reject"}, format="json").status_code == 200


@pytest.mark.django_db(transaction=True)
def test_writers():
    call_command("seed")
    app = App.objects.get(prefix="LAB")
    user = app.appmembership_set.get(role="admin").user

    def update(title):
        try:
            mutate(user, app.pk, {"title": title}, 1)
        finally:
            connections.close_all()

    with ThreadPoolExecutor(2) as pool:
        list(pool.map(update, ["first", "second"]))
    assert Issue.objects.get(app=app).activity_set.count() == 3


def test_filters_and_files(setup):
    actor, base, _app = setup
    c = actor("admin")
    label = c.post(base + "labels/", {"name": "web"}, format="json").json()["id"]
    path = base + "issues/"
    request = {
        **sample,
        "due": "2026-12-20",
        "labels": [label],
        "priority": "high",
        "related": [1],
    }
    assert c.post(path, request, format="json").status_code == 201
    response = c.get(
        path + f"?label={label}&date=2026-12-20&priority=high&sort=priority&size=1"
    )
    assert response.json()["results"][0]["number"] == 2
    assert c.get(path + "?page=2&size=1").json()["results"][0]["number"] == 1
    assert c.patch(path + "2/", {"reporter": 123}, format="json").status_code == 400
    assert (
        actor("reporter").patch(path + "0/", {"title": "x"}, format="json").status_code
        == 400
    )
    file = SimpleUploadedFile("internal.txt", b"internal")
    result = c.patch(path + "1/", {"files": file}, format="multipart")
    key = result.json()["attachments"][0]["id"]
    assert actor("reporter").get(path + f"1/files/{key}/").status_code == 404


def test_reporter_timeline_and_incident(setup):
    actor, base, app = setup
    reporter = actor("reporter")
    path = base + "issues/"
    assert reporter.get(path + "1/").json()["timeline"][0]["status"] == "Received"
    response = reporter.post(path, {**sample, "kind": "down"}, format="json")
    assert response.status_code == 201
    assert app.issue_set.get(number=2).incident.severity == 2
    assert (
        actor("maintainer")
        .patch(path + "2/", {"action": "reject"}, format="json")
        .status_code
        == 400
    )
