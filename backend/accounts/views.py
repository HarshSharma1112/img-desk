import json
import os
import secrets
import time
from urllib.parse import urlencode

import httpx
from django.contrib.auth import login, logout
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Avg, F
from django.http import JsonResponse
from django.middleware.csrf import get_token
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.csrf import csrf_protect
from rest_framework import serializers
from rest_framework.decorators import api_view
from rest_framework.response import Response

from desk.models import ROLES, App, AppMembership, Profile, Workbook
from desk.policy import role

from .models import User
from .services import request_code, signin, verify


class Credentials(serializers.Serializer):
    email = serializers.EmailField(max_length=150)
    password = serializers.CharField(
        max_length=256, trim_whitespace=False, required=False
    )
    code = serializers.RegexField(r"^[0-9]{6}$", required=False)


@csrf_protect
def auth(request, action):
    if request.method == "GET" and action == "csrf":
        return JsonResponse({"csrf": get_token(request)})
    if request.method != "POST":
        return JsonResponse({}, status=405)
    if action == "logout":
        logout(request)
        return JsonResponse({})
    try:
        data = json.loads(request.body)
        form = Credentials(data=data)
        if not form.is_valid() or set(data) - set(form.fields):
            raise ValueError
        values = form.validated_data
        email = values["email"].lower()
        if action == "register":
            request_code(email)
            return JsonResponse({"status": "accepted"}, status=202)
        if action == "verify":
            user = verify(email, values["code"], values["password"])
        elif action == "login":
            user = signin(request, email, values["password"])
        else:
            raise ValueError
    except (ValueError, KeyError, ValidationError):
        return JsonResponse({"error": "Invalid input or password policy"}, status=400)
    except OSError:
        return JsonResponse({"error": "Delivery unavailable"}, status=503)
    if not user:
        return JsonResponse({"error": "Invalid credentials"}, status=400)
    login(request, user)
    return JsonResponse({"csrf": get_token(request)})


def oauth(request):
    keys = (
        "AUTHORIZE",
        "TOKEN",
        "USERINFO",
        "CLIENT_ID",
        "CLIENT_SECRET",
        "REDIRECT",
        "SUBJECT",
    )
    cfg = {k: os.getenv("CHANNEL_" + k) for k in keys}
    if not all(cfg.values()) or any(
        not cfg[k].startswith("https://")
        for k in ("AUTHORIZE", "TOKEN", "USERINFO", "REDIRECT")
    ):
        return JsonResponse({}, status=503)
    args = {"client_id": cfg["CLIENT_ID"], "redirect_uri": cfg["REDIRECT"]}
    if request.path.endswith("/start/"):
        state = secrets.token_urlsafe()
        request.session["oauth"] = [state, time.time()]
        return redirect(
            cfg["AUTHORIZE"]
            + "?"
            + urlencode(
                dict(
                    args,
                    response_type="code",
                    state=state,
                    scope=os.getenv("CHANNEL_SCOPE", ""),
                )
            )
        )
    state, issued = request.session.pop("oauth", ["", 0])
    if (
        not state
        or time.time() - issued > 300
        or request.GET.get("state") != state
        or not request.GET.get("code")
    ):
        raise PermissionDenied
    try:
        token = (
            httpx.post(
                cfg["TOKEN"],
                data=dict(
                    args,
                    client_secret=cfg["CLIENT_SECRET"],
                    grant_type="authorization_code",
                    code=request.GET["code"],
                ),
            )
            .raise_for_status()
            .json()["access_token"]
        )
        subject = (
            httpx.get(cfg["USERINFO"], headers={"Authorization": "Bearer " + token})
            .raise_for_status()
            .json()[cfg["SUBJECT"]]
        )
        if (
            not isinstance(subject, (str, int))
            or isinstance(subject, bool)
            or not str(subject).strip()
            or len(str(subject)) > 255
        ):
            raise ValueError
    except (ValueError, TypeError, KeyError, httpx.HTTPError):
        return JsonResponse({}, status=502)
    profile = (
        Profile.objects.filter(subject=str(subject)).select_related("user").first()
    )
    if profile:
        user = profile.user
    else:
        try:
            with transaction.atomic():
                user = User.objects.create_user(
                    username="channel:" + secrets.token_hex(16)
                )
                Profile.objects.create(user=user, subject=str(subject))
        except IntegrityError:
            # A competing first login can claim this provider subject.
            user = Profile.objects.select_related("user").get(subject=str(subject)).user
    if not user.is_active:
        raise PermissionDenied
    login(request, user)
    return redirect("/")


class Details(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    picture = serializers.URLField(required=False, allow_blank=True)


@api_view(["GET", "PATCH"])
def me(request):
    user = request.user
    profile, _ = Profile.objects.get_or_create(user=user)
    if request.method == "PATCH":
        form = Details(data=request.data, partial=True)
        if not isinstance(request.data, dict) or set(request.data) - set(form.fields):
            return Response({}, 400)
        form.is_valid(raise_exception=True)
        user.first_name = form.validated_data.get("name", user.first_name)
        profile.picture = form.validated_data.get("picture", profile.picture)
        user.save(update_fields=["first_name"])
        profile.save(update_fields=["picture"])
    done = user.resolved.filter(resolved__isnull=False)
    return Response(
        {
            "id": user.pk,
            "name": user.first_name,
            "picture": profile.picture,
            "roles": list(
                user.appmembership_set.values("app_id", "app__prefix", "role")
            ),
            "raised": user.raised.count(),
            "resolved": done.count(),
            "workbooks": Workbook.objects.filter(author=user, published=True).count(),
            "average_duration": done.aggregate(value=Avg(F("resolved") - F("created")))[
                "value"
            ],
        }
    )


@api_view(["GET", "PUT", "DELETE"])
@transaction.atomic
def members(request, app):
    get_object_or_404(App.objects.select_for_update(), pk=app)
    role(request.user, app, ["admin"])
    rows = AppMembership.objects.filter(app_id=app)
    if request.method == "GET":
        return Response(list(rows.values("user_id", "role")))
    expected = {"user"} if request.method == "DELETE" else {"user", "role"}
    if (
        not isinstance(request.data, dict)
        or set(request.data) != expected
        or type(request.data["user"]) is not int
    ):
        return Response({}, 400)
    target = get_object_or_404(User, pk=request.data["user"], is_active=True)
    if target == request.user:
        raise PermissionDenied
    if request.method == "DELETE":
        if (
            rows.filter(user=target).exists()
            and target.assigned.filter(app_id=app).exists()
        ):
            return Response({}, 409)
        rows.filter(user=target).delete()
    else:
        if request.data["role"] not in ROLES:
            return Response({}, 400)
        if (
            request.data["role"] in ("viewer", "reporter")
            and target.assigned.filter(app_id=app).exists()
        ):
            return Response({}, 409)
        AppMembership.objects.update_or_create(
            app_id=app, user=target, defaults={"role": request.data["role"]}
        )
    return Response({}, 200)
