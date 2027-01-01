from datetime import timedelta

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone

from .collaboration import emit, notify
from .models import App, Incident, IncidentUpdate
from .policy import MANAGERS, TEAM, role
from .services import get_issue, require

STAGES = ("investigating", "identified", "monitoring", "resolved")


def managers(issue):
    return issue.app.appmembership_set.filter(role__in=MANAGERS).values_list(
        "user_id", flat=True
    )


def declare(issue, user, severity):
    require(
        type(severity) is int
        and severity in (1, 2, 3)
        and issue.status not in ("done", "cancelled")
        and not hasattr(issue, "incident")
    )
    incident = Incident.objects.create(issue=issue, severity=severity)
    IncidentUpdate.objects.create(
        incident=incident, author=user, state=incident.stage, body="Declared"
    )
    notify(
        issue,
        [issue.assignee_id] if issue.assignee_id else managers(issue),
        "incident",
        True,
    )
    emit(issue, "incident", True)
    return incident


@transaction.atomic
def act(user, app, number, data):
    get_object_or_404(App.objects.select_for_update(), pk=app)
    access = role(user, app, TEAM)
    issue = get_issue(user, app, number)
    require(isinstance(data, dict))
    if set(data) == {"severity"}:
        return declare(issue, user, data["severity"])
    incident = get_object_or_404(Incident.objects.select_for_update(), issue=issue)
    require(not incident.resolved)
    if issue.assignee_id != user.pk and access not in MANAGERS:
        raise PermissionDenied
    if data == {"action": "ack"}:
        require(not incident.acknowledged)
        incident.acknowledged = timezone.now()
        body = "Acknowledged"
    else:
        require(set(data) == {"stage", "body"} and incident.acknowledged)
        body = data["body"]
        require(isinstance(body, str) and 0 < len(body.strip()) <= 5000)
        require(
            data["stage"] in (incident.stage, STAGES[STAGES.index(incident.stage) + 1])
        )
        incident.stage = data["stage"]
        if incident.stage == "resolved":
            incident.resolved = timezone.now()
    incident.save()
    IncidentUpdate.objects.create(
        incident=incident, author=user, state=incident.stage, body=body
    )
    emit(issue, "incident", True)
    return incident


def cutoff():
    return timezone.now() - timedelta(seconds=settings.ACK_SECONDS)


@transaction.atomic
def escalate(pk):
    incident = (
        Incident.objects.select_for_update()
        .filter(
            pk=pk,
            created__lte=cutoff(),
            acknowledged=None,
            resolved=None,
            escalated=None,
        )
        .first()
    )
    if not incident or incident.issue.status in ("done", "cancelled"):
        return False
    incident.escalated = timezone.now()
    incident.save()
    notify(incident.issue, managers(incident.issue), "escalation", True)
    emit(incident.issue, "incident", True)
    return True
