import re

from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404
from rest_framework import serializers as s

from .models import (
    FIELDS,
    App,
    AppMembership,
    Document,
    Entry,
    Section,
    Topic,
    Workbook,
)
from .policy import MANAGERS, TEAM, role
from .services import get_issue, require


class Links(s.Serializer):
    links = s.ListField(child=s.URLField(max_length=500), max_length=20)


def workbook(issue, user):
    access = role(user, issue.app_id)
    if access == "reporter":
        return None
    rows = Workbook.objects.filter(issue=issue)
    if access not in MANAGERS:
        rows = (
            rows.filter(published=True)
            if access == "viewer"
            else rows.filter(author=user) | rows.filter(published=True)
        )
    return rows.values("id", "author_id", "published", "links", *FIELDS).first()


@transaction.atomic
def write(user, app, number, data, publish=False):
    get_object_or_404(App.objects.select_for_update(), pk=app)
    role(user, app, TEAM)
    issue = get_issue(user, app, number)
    require(
        isinstance(data, dict)
        and (data or publish)
        and not set(data) - set(FIELDS) - {"links"}
    )
    row, _ = Workbook.objects.get_or_create(issue=issue, defaults={"author": user})
    if row.author != user:
        raise PermissionDenied
    require(not row.published)
    for key, value in data.items():
        if key == "links":
            form = Links(data={"links": value})
            form.is_valid(raise_exception=True)
            row.links = form.validated_data["links"]
        else:
            require(isinstance(value, str) and len(value) <= 10000)
            setattr(row, key, value)
    if publish:
        require(all(getattr(row, k).strip() for k in FIELDS))
    row.published = publish
    row.save()
    return workbook(issue, user)


@transaction.atomic
def promote(user, app, number, title, fields):
    role(user, app, MANAGERS)
    require(
        isinstance(title, str)
        and 0 < len(title.strip()) <= 150
        and isinstance(fields, list)
        and fields
        and all(k in FIELDS for k in fields)
        and len(fields) <= len(FIELDS)
    )
    source = get_object_or_404(
        Workbook, issue__app_id=app, issue__number=number, published=True
    )
    topic, _ = Topic.objects.get_or_create(app_id=app, title=title)
    return Entry.objects.create(
        topic=topic,
        source=source,
        body="\n\n".join(f"## {k}\n{getattr(source, k)}" for k in fields),
    )


def sections(text):
    heading = "Introduction"
    lines = []
    fence = None
    for line in text.splitlines():
        marker = re.match(r"^ {0,3}(```+|~~~+)", line)
        if marker:
            if fence is None:
                fence = marker[1]
            elif line.strip().startswith(fence) and not line.strip().strip(fence[0]):
                fence = None
        match = re.match(r"^ {0,3}#{1,6}\s+(.+)", line) if not fence else None
        if match:
            if lines:
                yield heading, "\n".join(lines)
            heading, lines = match[1], []
        else:
            lines.append(line)
    yield heading, "\n".join(lines)


@transaction.atomic
def store(app, path, body, repository=None):
    require(
        isinstance(path, str)
        and 0 < len(path) <= 500
        and not path.startswith("/")
        and ".." not in path.split("/")
        and "\\" not in path
    )
    require(
        isinstance(body, str) and len(body.encode()) <= 256000 and "\x00" not in body
    )
    doc, _ = Document.objects.update_or_create(
        app_id=app, path=path, repository=repository, defaults={"body": body}
    )
    parts = list(sections(body))
    require(len(parts) <= 500)
    doc.section_set.all().delete()
    Section.objects.bulk_create(
        [
            Section(document=doc, heading=h, body=b, position=i)
            for i, (h, b) in enumerate(parts)
        ]
    )
    return doc


def search(user, query, app=None, docs=False):
    require(isinstance(query, str) and 0 < len(query.strip()) <= 200)
    apps = AppMembership.objects.filter(
        user=user, role__in=(*TEAM, "viewer")
    ).values_list("app_id", flat=True)
    if app is not None:
        role(user, app, (*TEAM, "viewer"))
        apps = [app]
    term = SearchQuery(query, config="english")

    def ranked(rows, *fields):
        vector = SearchVector(*fields, config="english")
        return (
            rows.annotate(vector=vector, rank=SearchRank(vector, term))
            .filter(vector=term)
            .order_by("-rank", "pk")[:20]
        )

    if docs:
        return [
            {
                "id": r.pk,
                "path": r.document.path,
                "heading": r.heading,
                "text": r.body[:2000],
                "rank": r.rank,
            }
            for r in ranked(
                Section.objects.select_related("document").filter(
                    document__app_id__in=apps
                ),
                "heading",
                "body",
            )
        ]
    results = [
        {
            "kind": "workbook",
            "id": r.pk,
            "issue": r.issue.key,
            "text": (r.summary + "\n" + r.fix)[:2000],
            "rank": r.rank,
        }
        for r in ranked(
            Workbook.objects.select_related("issue__app").filter(
                issue__app_id__in=apps, published=True
            ),
            *FIELDS,
        )
    ]
    results.extend(
        {
            "kind": "runbook",
            "id": r.pk,
            "topic": r.topic.title,
            "text": r.body[:2000],
            "rank": r.rank,
        }
        for r in ranked(
            Entry.objects.select_related("topic").filter(
                topic__app_id__in=apps, source__published=True
            ),
            "body",
        )
    )
    return sorted(results, key=lambda x: -x["rank"])[:20]
