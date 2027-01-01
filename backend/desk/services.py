import json
from pathlib import Path

from django.core.exceptions import PermissionDenied
from django.core.serializers.json import DjangoJSONEncoder
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from .inputs import Change
from .models import (
    Activity,
    App,
    AppMembership,
    Attachment,
    Issue,
    IssueLabel,
    Relation,
    Workbook,
)
from .policy import MANAGERS, TEAM, role, visible


@transaction.atomic
def _allocate(app_id: int, **fields) -> Issue:
    app = App.objects.select_for_update().get(pk=app_id)
    app.counter += 1
    app.save(update_fields=["counter"])
    return Issue.objects.create(app=app, number=app.counter, **fields)


NEXT = {
    "backlog": {"todo", "cancelled"},
    "todo": {"backlog", "in_progress", "cancelled"},
    "in_progress": {"todo", "in_review", "done", "cancelled"},
    "in_review": {"in_progress", "done", "cancelled"},
}
PUBLIC = {
    "triage": "Received",
    "backlog": "Received",
    "todo": "Received",
    "in_progress": "In Progress",
    "in_review": "In Progress",
    "done": "Resolved",
    "cancelled": "Resolved",
}


def require(condition):
    if not condition:
        raise ValidationError("Invalid fields, relationship or transition.")


def get_issue(user, app, number):
    issue = get_object_or_404(visible(user, app), number=number)
    if not user.has_perm("desk.view_issue", issue):
        raise PermissionDenied
    return issue


def attach(user, issue, file, internal):
    require(0 < file.size <= 5 * 1024 * 1024 and len(file.name) <= 150)
    content = file.read()
    ext = Path(file.name).suffix.lower()
    signatures = {
        ".pdf": b"%PDF-",
        ".png": b"\x89PNG\r\n\x1a\n",
        ".jpg": b"\xff\xd8\xff",
        ".jpeg": b"\xff\xd8\xff",
    }
    if ext == ".txt":
        require(b"\x00" not in content)
        try:
            content.decode()
        except UnicodeError:
            raise ValidationError("Invalid text")
    else:
        require(ext in signatures and content.startswith(signatures[ext]))
    return Attachment.objects.create(
        issue=issue, uploader=user, internal=internal, name=file.name, data=content
    )


@transaction.atomic
def mutate(user, app, body, number=None, files=()):
    require(number is None or number > 0)
    get_object_or_404(App.objects.select_for_update(), pk=app)
    access = role(user, app, (*TEAM, "reporter"))
    form = Change(data=body, partial=number is not None)
    require(
        isinstance(body, dict) and not set(body) - set(form.fields) and (body or files)
    )
    form.is_valid(raise_exception=True)
    data = dict(form.validated_data)
    action = data.pop("action", None)
    require(len(files) <= 5)
    if access == "reporter" and (
        (number and (action != "reopen" or data or files))
        or (not number and set(data) - {"title", "description", "url", "kind"})
    ):
        raise PermissionDenied
    if access == "developer" and "assignee" in data and data["assignee"] != user.pk:
        raise PermissionDenied
    if number is None:
        require(not action and "status" not in data)
        issue = _allocate(
            app,
            reporter=user,
            **{k: data.pop(k) for k in ("title", "description", "kind")},
        )
        changes = {"created": True, "status": "triage"}
    else:
        issue = get_issue(user, app, number)
        changes = {}
        require("kind" not in data)
    require(("duplicate" in data) == (action == "merge"))
    if action:
        require("status" not in data)
        if action == "reopen":
            require(issue.status == "done")
            data["status"] = "in_progress"
        else:
            if access not in MANAGERS:
                raise PermissionDenied
            require(issue.status == "triage")
            data["status"] = "backlog" if action == "accept" else "cancelled"
            if action == "merge":
                target = (
                    Issue.objects.filter(app_id=app, number=data["duplicate"])
                    .exclude(pk=issue.pk)
                    .exclude(status="cancelled")
                    .first()
                )
                require(target)
                issue.duplicate = target
                changes["duplicate"] = data.pop("duplicate")
        changes["action"] = action
    elif "status" in data:
        require(data["status"] in NEXT.get(issue.status, set()))
    if "status" in data:
        closing = data["status"] in ("done", "cancelled")
        if closing and hasattr(issue, "incident"):
            require(issue.incident.resolved is not None)
            require(Workbook.objects.filter(issue=issue, published=True).exists())
        issue.resolved = timezone.now() if data["status"] == "done" else None
        issue.resolver = user if issue.resolved else None
    if "assignee" in data:
        uid = data["assignee"]
        require(
            uid is None
            or AppMembership.objects.filter(
                app_id=app, user_id=uid, user__is_active=True, role__in=TEAM
            ).exists()
        )
        issue.assignee_id = uid
    if "parent" in data:
        parent = data["parent"]
        node = (
            Issue.objects.filter(app_id=app, number=parent).first() if parent else None
        )
        require(parent is None or node)
        issue.parent = node
        seen = {issue.pk}
        while node:
            require(node.pk not in seen)
            seen.add(node.pk)
            node = node.parent
    if "labels" in data:
        labels = data["labels"]
        require(issue.app.label_set.filter(pk__in=labels).count() == len(labels))
        issue.issuelabel_set.all().delete()
        IssueLabel.objects.bulk_create(
            [IssueLabel(app_id=app, issue=issue, label_id=i) for i in labels]
        )
    if "related" in data:
        targets = list(
            Issue.objects.filter(app_id=app, number__in=data["related"]).exclude(
                pk=issue.pk
            )
        )
        require(len(targets) == len(data["related"]))
        Relation.objects.filter(Q(issue=issue) | Q(target=issue)).delete()
        for target in targets:
            a, b = sorted([issue.pk, target.pk])
            Relation.objects.create(app_id=app, issue_id=a, target_id=b)
    for field in ("title", "description", "url", "status", "priority", "due"):
        if field in data:
            setattr(issue, field, data[field])
    issue.save()
    if number is None and issue.kind == "down":
        from .incidents import declare

        declare(issue, user, 2)
    changes.update(data)
    if files:
        changes["files"] = [
            attach(user, issue, f, access != "reporter").pk for f in files
        ]
    Activity.objects.create(
        issue=issue,
        actor=user,
        changes=json.loads(json.dumps(changes, cls=DjangoJSONEncoder)),
    )
    from .collaboration import changed

    changed(issue, user, changes)
    return issue
