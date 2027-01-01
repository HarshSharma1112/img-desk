from unittest.mock import patch

import pytest
from asgiref.sync import async_to_sync, sync_to_async
from asgiref.testing import ApplicationCommunicator
from django.core.exceptions import PermissionDenied
from django.core.management import call_command
from django.db import transaction

from config.asgi import application
from desk.collaboration import comment, comments, emit, inbox
from desk.models import App, Notification
from desk.tasks import deliver


@pytest.mark.django_db
def test_comments(mailoutbox):
    call_command("seed")
    app = App.objects.get(prefix="LAB")
    issue = app.issue_set.get()
    admin = app.appmembership_set.get(role="admin").user
    admin.email = "a@example.org"
    admin.save()
    comment(admin, app.pk, 1, "hidden", True)
    comment(issue.reporter, app.pk, 1, "**public** @fixture-LAB-admin")
    assert len(comments(issue, "reporter")) == 1
    assert not inbox(issue.reporter).exists()
    with pytest.raises(PermissionDenied):
        comment(issue.reporter, app.pk, 1, "bad", True)
    row = inbox(admin).get(message="mention")
    with patch("desk.tasks.send_mail", side_effect=OSError), pytest.raises(OSError):
        deliver(row.pk)
    deliver(row.pk)
    deliver(row.pk)
    assert len(mailoutbox) == 1
    assert Notification.objects.filter(sent=True).count() == 1


@pytest.mark.django_db(transaction=True)
def test_socket(client):
    call_command("seed")
    app = App.objects.get(prefix="LAB")
    issue = app.issue_set.select_related("app").get()
    client.force_login(issue.reporter)
    cookie = client.cookies["sessionid"].value.encode()

    async def exercise():
        async def connect(headers):
            socket = ApplicationCommunicator(
                application,
                {
                    "type": "websocket",
                    "path": f"/ws/apps/{app.pk}/1/",
                    "headers": [(b"origin", b"http://localhost:5173"), *headers],
                },
            )
            await socket.send_input({"type": "websocket.connect"})
            return socket

        anon = await connect([])
        assert (await anon.receive_output())["type"] == "websocket.close"
        anon.stop()
        socket = await connect([(b"cookie", b"sessionid=" + cookie)])
        assert (await socket.receive_output())["type"] == "websocket.accept"

        def rollback():
            with transaction.atomic():
                emit(issue, "discard")
                transaction.set_rollback(True)

        await sync_to_async(rollback)()
        await sync_to_async(emit)(issue, "comment", True)
        await sync_to_async(emit)(issue, "issue")
        assert '"issue"' in (await socket.receive_output())["text"]
        await app.appmembership_set.filter(role="reporter").adelete()
        await sync_to_async(emit)(issue, "issue")
        assert (await socket.receive_output())["type"] == "websocket.close"
        await socket.send_input({"type": "websocket.disconnect", "code": 1000})
        await socket.wait()

    async_to_sync(exercise)()


@pytest.mark.django_db
def test_private_files_and_read_state():
    from django.core.files.uploadedfile import SimpleUploadedFile
    from rest_framework.test import APIClient

    call_command("seed")
    app = App.objects.get(prefix="LAB")
    admin = app.appmembership_set.get(role="admin").user
    report = app.issue_set.get()
    path = f"/api/apps/{app.pk}/issues/1/"
    client = APIClient()
    client.force_login(admin)
    response = client.post(
        path + "comments/",
        {
            "body": "hidden",
            "internal": "true",
            "files": SimpleUploadedFile("trace.txt", b"private"),
        },
        format="multipart",
    )
    assert response.status_code == 201
    file = client.get(path + "comments/").json()[0]["files"][0]
    client.force_login(report.reporter)
    assert client.get(path + "comments/").json() == []
    assert client.get(path + f"files/{file}/").status_code == 404
    assert (
        client.post(path + "comments/", {"body": "public"}, format="json").status_code
        == 201
    )
    notice = inbox(admin).get(message="reply")
    change = {"id": notice.pk, "read": True}
    assert client.patch("/api/notifications/", change, format="json").status_code == 404
    client.force_login(admin)
    assert client.patch("/api/notifications/", change, format="json").json()[0]["read"]


@pytest.mark.django_db
def test_retry(mailoutbox):
    call_command("seed")
    issue = App.objects.get(prefix="LAB").issue_set.get()
    user = issue.reporter
    user.email = "synthetic@example.invalid"
    user.save()
    row = Notification.objects.create(issue=issue, user=user, message="reply")
    with patch("desk.tasks.send_mail", side_effect=[OSError("temporary"), 1]) as send:
        assert deliver.apply(args=(row.pk,)).successful()
        assert send.call_count == 2
