import re

from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404

from .models import App, AppMembership, Comment, Notification
from .policy import TEAM, role
from .services import attach, get_issue, require


def inbox(user):
    memberships = AppMembership.objects.filter(user=user)
    return Notification.objects.filter(user=user).filter(
        Q(issue__app_id__in=memberships.filter(role__in=TEAM).values("app_id"))
        | Q(
            internal=False,
            issue__reporter=user,
            issue__app_id__in=memberships.values("app_id"),
        )
    )


def emit(issue, kind, internal=False, recipient=None):
    event = {
        "type": "desk.event",
        "kind": kind,
        "issue": issue.pk,
        "internal": internal,
    }
    groups = (
        [f"user.{recipient}"]
        if recipient
        else [f"issue.{issue.pk}", f"app.{issue.app_id}"]
    )
    for group in groups:
        transaction.on_commit(
            lambda name=group: async_to_sync(get_channel_layer().group_send)(
                name, event
            ),
            robust=True,
        )


def notify(issue, users, message, internal=False):
    from .tasks import deliver

    for uid in set(users) - {None}:
        row = Notification.objects.create(
            issue=issue, user_id=uid, message=message, internal=internal
        )
        emit(issue, "notification", internal, uid)
        transaction.on_commit(lambda pk=row.pk: deliver.delay(pk), robust=True)


def changed(issue, actor, changes):
    emit(issue, "issue", "status" not in changes)
    if "assignee" in changes:
        notify(issue, [issue.assignee_id], "assignment", True)
    if "status" in changes:
        notify(issue, {issue.assignee_id, issue.reporter_id} - {actor.pk}, "status")


def comments(issue, access):
    rows = issue.comment_set.order_by("-pk")
    if access not in TEAM:
        rows = rows.filter(internal=False)
    return [
        {
            "id": c.pk,
            "body": c.body,
            "internal": c.internal,
            "created": c.created,
            "author": c.author_id,
            "files": [f.pk for f in c.attachment_set.all()],
        }
        for c in rows.prefetch_related("attachment_set")[:50]
    ]


@transaction.atomic
def comment(user, app, number, body, internal=False, files=()):
    get_object_or_404(App.objects.select_for_update(), pk=app)
    access = role(user, app, (*TEAM, "reporter"))
    issue = get_issue(user, app, number)
    if internal and access not in TEAM:
        raise PermissionDenied
    require(
        isinstance(body, str)
        and 0 < len(body.strip()) <= 10000
        and type(internal) is bool
        and len(files) <= 5
    )
    row = Comment.objects.create(issue=issue, author=user, body=body, internal=internal)
    for file in files:
        attachment = attach(user, issue, file, internal)
        attachment.comment = row
        attachment.save(update_fields=["comment"])
    names = re.findall(r"(?<!\S)@([\w.@+-]+)", body)
    mentioned = set(
        AppMembership.objects.filter(
            app_id=app, role__in=TEAM, user__username__in=names
        ).values_list("user_id", flat=True)
    ) - {user.pk}
    notify(issue, mentioned, "mention", internal)
    recipients = (
        {issue.assignee_id} if internal else {issue.assignee_id, issue.reporter_id}
    )
    if not issue.assignee_id:
        recipients.update(
            AppMembership.objects.filter(
                app_id=app, role__in=["admin", "maintainer"]
            ).values_list("user_id", flat=True)
        )
    notify(issue, recipients - mentioned - {user.pk}, "reply", internal)
    emit(issue, "comment", internal)
    return row
