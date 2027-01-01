from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model
from django.db import OperationalError
from redis import RedisError


@pytest.mark.django_db
def test_user():
    model = get_user_model()
    user = model.objects.create_user(username="sample")
    assert model._meta.label == "accounts.User"
    assert model.objects.get(pk=user.pk).username == "sample"


@pytest.mark.django_db
def test_ready(client):
    response = client.get("/api/health/")
    assert response.status_code == 200
    assert response.json() == {"status": "ready"}
    assert client.get("/mcp").status_code == 404


@pytest.mark.django_db
@pytest.mark.parametrize(
    "target,error",
    [
        ("health.views.connection.cursor", OperationalError),
        ("health.views.Redis.from_url", RedisError),
    ],
)
def test_unavailable(client, target, error):
    with patch(target, side_effect=error("private diagnostic")):
        response = client.get("/api/health/")
    assert response.status_code == 503
    assert response.json() == {"status": "unavailable"}
