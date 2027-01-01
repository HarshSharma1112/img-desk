import hashlib
import secrets
from datetime import timedelta

from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import Token
from .services import require


def fingerprint(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def issue_token(owner, name, scopes, days):
    require(
        isinstance(name, str)
        and 0 < len(name.strip()) <= 100
        and type(days) is int
        and 1 <= days <= 365
    )
    require(
        isinstance(scopes, list)
        and 0 < len(scopes) <= 2
        and all(s in ("read", "write") for s in scopes)
    )
    raw = "desk_" + secrets.token_urlsafe(32)
    row = Token.objects.create(
        owner=owner,
        name=name,
        scopes=scopes,
        digest=fingerprint(raw),
        expires=timezone.now() + timedelta(days=days),
    )
    return row, raw


def valid():
    return Token.objects.filter(
        owner__is_active=True, revoked=None, expires__gt=timezone.now()
    )


@api_view(["GET", "POST", "DELETE"])
def tokens(request):
    rows = Token.objects.filter(owner=request.user)
    if request.method == "GET":
        return Response(
            list(
                rows.values(
                    "id", "name", "scopes", "created", "used", "expires", "revoked"
                )
            )
        )
    data = request.data
    require(isinstance(data, dict))
    if request.method == "DELETE":
        require(type(data.get("id")) is int)
        row = get_object_or_404(rows, pk=data["id"])
        row.revoked = timezone.now()
        row.save(update_fields=["revoked"])
        return Response(status=204)
    require(set(data) == {"name", "days", "scopes"})
    row, raw = issue_token(request.user, **data)
    return Response(
        {"id": row.pk, "token": raw}, 201, headers={"Cache-Control": "no-store"}
    )
