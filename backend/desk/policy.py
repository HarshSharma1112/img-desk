from django.contrib.auth.backends import ModelBackend
from django.core.exceptions import PermissionDenied

from .models import AppMembership, Issue

TEAM = ("admin", "maintainer", "developer")
MANAGERS = ("admin", "maintainer")


def role(user, app_id, allowed=None):
    value = (
        AppMembership.objects.filter(user=user, app_id=app_id)
        .values_list("role", flat=True)
        .first()
    )
    if not value or (allowed and value not in allowed):
        raise PermissionDenied
    return value


def visible(user, app_id):
    access = role(user, app_id)
    issues = Issue.objects.filter(app_id=app_id)
    return issues.filter(reporter=user) if access == "reporter" else issues


class DeskBackend(ModelBackend):
    def has_perm(self, user_obj, perm, obj=None):
        if isinstance(obj, Issue) and perm == "desk.view_issue":
            return (
                user_obj.is_active
                and visible(user_obj, obj.app_id).filter(pk=obj.pk).exists()
            )
        return super().has_perm(user_obj, perm, obj)
