from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from desk.knowledge import store, write
from desk.models import FIELDS, Activity, App, AppMembership, Workspace
from desk.services import _allocate


class Command(BaseCommand):
    @transaction.atomic
    def handle(self, **kwargs):
        space, _ = Workspace.objects.get_or_create(name="Synthetic MCP walkthrough")
        app, new = App.objects.get_or_create(
            workspace=space,
            prefix="CHK",
            defaults={"name": "Chakra training", "counter": 140},
        )
        if not new:
            if app.issue_set.filter(number=142).exists():
                return
            raise CommandError("Existing CHK needs inspection")
        user = get_user_model().objects.create_user(username="synthetic-mcp")
        AppMembership.objects.create(app=app, user=user, role="developer")
        for stage in ("done", "in_progress"):
            issue = _allocate(
                app.pk,
                reporter=user,
                assignee=user,
                title="Synthetic upstream 502",
                description="Check deployment",
                kind="bug",
                status=stage,
            )
            Activity.objects.create(issue=issue, actor=user, changes={"status": stage})
            if stage == "done":
                write(
                    user,
                    app.pk,
                    issue.number,
                    dict.fromkeys(
                        FIELDS,
                        "Verify upstream deployment health after a gateway timeout",
                    ),
                    True,
                )
        store(
            app.pk,
            "README.md",
            "# Deployment\nInspect upstream health and compare the release revision.",
        )
