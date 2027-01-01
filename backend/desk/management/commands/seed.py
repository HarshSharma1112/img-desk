from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from desk.models import Activity, App, AppMembership, Workspace
from desk.services import _allocate


class Command(BaseCommand):
    @transaction.atomic
    def handle(self, **options):
        workspace, _ = Workspace.objects.get_or_create(name="Synthetic training")
        for prefix in ("LAB", "DEMO"):
            app, _ = App.objects.get_or_create(
                workspace=workspace, prefix=prefix, defaults={"name": prefix}
            )
            for role in ("admin", "maintainer", "developer", "viewer", "reporter"):
                user, new = get_user_model().objects.get_or_create(
                    username=f"fixture-{prefix}-{role}"
                )
                if new:
                    user.set_unusable_password()
                    user.save()
                elif user.has_usable_password():
                    raise ValueError("Fixture identity collision")
                AppMembership.objects.get_or_create(
                    user=user, app=app, defaults={"role": role}
                )
            if not app.issue_set.exists():
                issue = _allocate(
                    app.pk,
                    reporter=user,
                    title="Synthetic report",
                    description="Test",
                    kind="bug",
                )
                Activity.objects.create(
                    issue=issue,
                    actor=user,
                    changes={"created": True, "status": "triage"},
                )
