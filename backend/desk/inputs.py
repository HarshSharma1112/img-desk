from rest_framework import serializers as s

from .models import KINDS, PRIORITIES, STATES


class Change(s.Serializer):
    title = s.CharField(max_length=200)
    description = s.CharField(max_length=30000)
    url = s.URLField(max_length=200, required=False, allow_blank=True)
    kind = s.ChoiceField(KINDS)
    priority = s.ChoiceField(PRIORITIES, required=False)
    status = s.ChoiceField(STATES, required=False)
    due = s.DateField(required=False, allow_null=True)
    assignee = s.IntegerField(required=False, allow_null=True, min_value=1)
    parent = s.IntegerField(required=False, allow_null=True, min_value=1)
    labels = s.ListField(
        child=s.IntegerField(min_value=1), max_length=50, required=False
    )
    related = s.ListField(
        child=s.IntegerField(min_value=1), max_length=50, required=False
    )
    action = s.ChoiceField(["accept", "reject", "merge", "reopen"], required=False)
    duplicate = s.IntegerField(min_value=1, required=False)


class Filters(s.Serializer):
    status = s.ChoiceField(STATES, required=False)
    priority = s.ChoiceField(PRIORITIES, required=False)
    assignee = s.IntegerField(min_value=1, required=False)
    label = s.IntegerField(min_value=1, required=False)
    date = s.DateField(required=False)
    sort = s.ChoiceField(
        [
            prefix + key
            for prefix in ("", "-")
            for key in (
                "created",
                "due",
                "priority",
                "status",
                "number",
                "assignee",
                "title",
            )
        ],
        default="-created",
    )
    page = s.IntegerField(min_value=1, max_value=1000000, default=1)
    size = s.IntegerField(min_value=1, max_value=100, default=25)
