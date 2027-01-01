from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client

from desk.models import ROLES, App


@pytest.mark.django_db
def test_registration(mailoutbox):
    c = Client(enforce_csrf_checks=True)

    def post(route, **data):
        return c.post(
            "/api/auth/" + route + "/",
            dict(email="test@example.org", **data),
            content_type="application/json",
            HTTP_X_CSRFTOKEN=c.get("/api/auth/csrf/").json()["csrf"],
        )

    assert c.post("/api/auth/register/").status_code == 403
    assert post("register").status_code == 202
    code = mailoutbox[0].body
    import secrets

    password = secrets.token_urlsafe()
    assert post("verify", code=code, password=password).status_code == 200
    assert post("verify", code=code, password=password).status_code == 400
    assert (
        c.patch(
            "/api/me/", {"role": "admin"}, content_type="application/json"
        ).status_code
        == 403
    )
    assert post("logout").status_code == 200
    assert c.get("/api/me/").status_code == 403
    assert post("login", password=password).status_code == 200
    assert c.get("/api/me/").status_code == 200


@pytest.mark.django_db
def test_roles(client):
    call_command("seed")
    for role in ROLES:
        user = get_user_model().objects.get(username="fixture-LAB-" + role)
        client.force_login(user)
        for app in App.objects.all():
            assert client.get(f"/api/apps/{app.pk}/members/").status_code == (
                200 if role == "admin" and app.prefix == "LAB" else 403
            )


@pytest.mark.django_db
def test_provider(client, monkeypatch):
    for k in (
        "AUTHORIZE",
        "TOKEN",
        "USERINFO",
        "REDIRECT",
        "CLIENT_ID",
        "CLIENT_SECRET",
        "SUBJECT",
    ):
        monkeypatch.setenv("CHANNEL_" + k, "https://synthetic.invalid/" + k)
    client.get("/api/channel/start/")
    state = client.session["oauth"][0]
    with (
        patch("accounts.views.httpx.post") as token,
        patch("accounts.views.httpx.get") as info,
    ):
        token.return_value.raise_for_status.return_value.json.return_value = {
            "access_token": "synthetic"
        }
        info.return_value.raise_for_status.return_value.json.return_value = {
            "https://synthetic.invalid/SUBJECT": "subject"
        }
        url = "/api/channel/callback/?code=fixture&state=" + state
        assert client.get(url).status_code == 302
        assert client.get(url).status_code == 403


@pytest.mark.django_db
def test_limits(mailoutbox):
    from datetime import timedelta

    from accounts.models import Challenge
    from accounts.services import request_code, verify

    email = "limit@example.org"
    request_code(email)
    code = mailoutbox[0].body
    for i in range(5):
        assert verify(email, "xxxxxx", "invalid") is None
    assert verify(email, code, "invalid") is None
    row = Challenge.objects.get(email=email)
    row.attempts = 0
    row.issued -= timedelta(hours=1)
    row.save()
    assert verify(email, code, "invalid") is None


@pytest.mark.django_db
def test_membership(client):
    call_command("seed")
    user = get_user_model().objects.create_user(username="visitor")
    app = App.objects.get(prefix="LAB")
    route = f"/api/apps/{app.pk}/members/"
    for member in app.appmembership_set.all():
        client.force_login(member.user)
        result = client.put(
            route, {"user": user.pk, "role": "viewer"}, content_type="application/json"
        )
        assert result.status_code == (200 if member.role == "admin" else 403)
    assert app.appmembership_set.get(user=user).role == "viewer"
