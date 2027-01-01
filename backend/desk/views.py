import io

from django.db.models import Case, When
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .inputs import Filters
from .models import PRIORITIES
from .policy import TEAM, role, visible
from .services import PUBLIC, get_issue, mutate, require


def present(item, access, detail=False):
    out = {
        "number": item.number,
        "key": item.key,
        "title": item.title,
        "kind": item.kind,
        "created": item.created,
        "status": PUBLIC[item.status],
    }
    if access != "reporter":
        out.update(
            status=item.status,
            priority=item.priority,
            due=item.due,
            assignee=item.assignee_id,
            labels=[l.pk for l in item.labels.all()],
        )
    if detail:
        out.update(description=item.description, url=item.url)
        files = item.attachment_set.filter(comment=None)
        if access not in TEAM:
            files = files.filter(internal=False)
        out["attachments"] = list(files.values("id", "name"))
        if access != "reporter":
            out.update(
                parent=item.parent.number if item.parent else None,
                related=list(item.relation_set.values_list("target__number", flat=True))
                + list(item.incoming.values_list("issue__number", flat=True)),
            )
        events = item.activity_set.order_by("id")
        if access in TEAM:
            out["activity"] = list(events.values("created", "actor_id", "changes"))
        else:
            timeline = []
            for event in events:
                status = PUBLIC.get(event.changes.get("status"))
                if status and (not timeline or timeline[-1]["status"] != status):
                    timeline.append({"created": event.created, "status": status})
            out["timeline"] = timeline
    return out


@api_view(["GET", "POST", "PATCH"])
def issues(request, app, number=None, view="list"):
    access = role(request.user, app)
    if request.method != "GET":
        if (request.method == "POST") != (number is None) or view != "list":
            return Response({}, 405)
        body = request.data
        if request.FILES:
            body = {k: v for k, v in body.items() if k != "files"}
            require(set(request.FILES) == {"files"})
        item = mutate(request.user, app, body, number, request.FILES.getlist("files"))
        return Response(present(item, access, True), 200 if number else 201)
    if number is not None:
        return Response(present(get_issue(request.user, app, number), access, True))
    return Response(listing(request.user, app, request.query_params, view))


def listing(user, app, params, view="list"):
    access = role(user, app)
    form = Filters(data=params)
    require(not set(params) - set(form.fields))
    if access == "reporter":
        require(view == "list" and not set(params) - {"page", "size"})
    form.is_valid(raise_exception=True)
    opts = dict(form.validated_data)
    size = opts.pop("size")
    start = (opts.pop("page") - 1) * size
    sort = opts.pop("sort")
    if "date" in opts:
        opts["due"] = opts.pop("date")
    if "label" in opts:
        opts["labels__pk"] = opts.pop("label")
    qs = (
        visible(user, app)
        .filter(**opts)
        .select_related("app")
        .prefetch_related("labels")
    )
    if view == "mine":
        qs = qs.filter(assignee=user)
    if sort.lstrip("-") == "priority":
        qs = qs.annotate(
            rank=Case(*[When(priority=p, then=i) for i, p in enumerate(PRIORITIES)])
        )
        sort = sort.replace("priority", "rank")
    rows = [present(x, access) for x in qs.order_by(sort, "pk")[start : start + size]]
    result = {"count": qs.count(), "results": rows}
    if view == "board":
        columns = {}
        for row in rows:
            columns.setdefault(row["status"], []).append(row)
        result["columns"] = columns
    return result


@api_view(["GET"])
def download(request, app, number, file):
    issue = get_issue(request.user, app, number)
    files = issue.attachment_set.all()
    if role(request.user, app) not in TEAM:
        files = files.filter(internal=False)
    record = get_object_or_404(files, pk=file)
    response = FileResponse(
        io.BytesIO(record.data),
        as_attachment=True,
        filename=record.name,
        content_type="application/octet-stream",
    )
    response["Cache-Control"] = "private, no-store"
    return response


@api_view(["GET", "POST"])
def labels(request, app):
    from .models import Label

    role(request.user, app, (*TEAM, "viewer") if request.method == "GET" else TEAM)
    if request.method == "POST":
        require(
            isinstance(request.data, dict)
            and set(request.data) == {"name"}
            and isinstance(request.data["name"], str)
            and 0 < len(request.data["name"].strip()) <= 80
        )
        label, _ = Label.objects.get_or_create(
            app_id=app, name=request.data["name"].strip()
        )
        return Response({"id": label.pk})
    return Response(list(Label.objects.filter(app_id=app).values("id", "name")))


@api_view(["GET", "POST"])
def conversation(request, app, number):
    from .collaboration import comment, comments

    if request.method == "POST":
        require(
            isinstance(request.data, dict)
            and not set(request.data) - {"body", "internal", "files"}
        )
        flag = request.data.get("internal", False)
        if request.FILES:
            flag = {"true": True, "false": False}.get(str(flag).lower())
        row = comment(
            request.user,
            app,
            number,
            request.data.get("body"),
            flag,
            request.FILES.getlist("files"),
        )
        return Response({"id": row.pk}, 201)
    return Response(
        comments(get_issue(request.user, app, number), role(request.user, app))
    )


@api_view(["GET", "PATCH"])
def notices(request):
    from .collaboration import inbox

    rows = inbox(request.user)
    if request.method == "PATCH":
        require(
            isinstance(request.data, dict)
            and set(request.data) == {"id", "read"}
            and type(request.data.get("id")) is int
            and type(request.data.get("read")) is bool
        )
        row = get_object_or_404(rows, pk=request.data["id"])
        row.read = request.data["read"]
        row.save(update_fields=["read"])
    return Response(
        list(
            rows.order_by("-pk").values(
                "id", "issue__app_id", "issue__number", "message", "read", "created"
            )[:100]
        )
    )


@api_view(["GET", "POST"])
def incident(request, app, number):
    from .incidents import act
    from .models import Incident

    role(request.user, app, TEAM)
    row = (
        act(request.user, app, number, request.data)
        if request.method == "POST"
        else get_object_or_404(Incident, issue=get_issue(request.user, app, number))
    )

    def elapsed(stamp):
        return (stamp - row.created).total_seconds() if stamp else None

    return Response(
        {
            "stage": row.stage,
            "severity": row.severity,
            "created": row.created,
            "acknowledged": row.acknowledged,
            "resolved": row.resolved,
            "escalated": row.escalated,
            "tta": elapsed(row.acknowledged),
            "ttr": elapsed(row.resolved),
            "timeline": list(
                row.incidentupdate_set.order_by("id").values(
                    "state", "body", "author_id", "created"
                )
            ),
        }
    )


@api_view(["GET", "POST"])
def book(request, app, number):
    from .knowledge import FIELDS, promote, workbook, write

    if request.method == "GET":
        return Response(
            workbook(get_issue(request.user, app, number), request.user) or {}
        )
    data = request.data
    require(isinstance(data, dict))
    if "topic" in data:
        entry = promote(
            request.user, app, number, data["topic"], data.get("fields", list(FIELDS))
        )
        return Response({"entry": entry.pk})
    publish = data.get("publish", False)
    require(type(publish) is bool)
    return Response(
        write(
            request.user,
            app,
            number,
            {k: v for k, v in data.items() if k != "publish"},
            publish,
        )
    )


@api_view(["GET", "POST"])
def knowledge(request, app, kind):
    from django.db import transaction

    from .knowledge import search, store
    from .models import App, Document, Entry, Repository
    from .policy import MANAGERS
    from .repositories import address
    from .tasks import sync_repo

    role(request.user, app, (*TEAM, "viewer"))
    require(kind in ("docs", "books", "runbook", "repositories"))
    if request.method == "GET":
        if kind == "repositories":
            return Response(
                list(
                    Repository.objects.filter(app_id=app).values(
                        "id", "url", "synced", "error"
                    )
                )
            )
        if kind == "runbook":
            return Response(
                list(
                    Entry.objects.filter(topic__app_id=app).values(
                        "topic__title", "source_id", "body"
                    )[:50]
                )
            )
        if kind == "docs" and "q" not in request.GET:
            return Response(
                list(
                    Document.objects.filter(app_id=app).values("id", "path", "body")[
                        :50
                    ]
                )
            )
        return Response(search(request.user, request.GET.get("q"), app, kind == "docs"))
    role(request.user, app, MANAGERS)
    data = request.data
    require(isinstance(data, dict))
    if kind == "repositories":
        address(data.get("url"))
        repo, _ = Repository.objects.get_or_create(app_id=app, url=data["url"])
        transaction.on_commit(lambda: sync_repo.delay(repo.pk))
        return Response({"id": repo.pk}, 202)
    require(kind == "docs")
    with transaction.atomic():
        App.objects.select_for_update().get(pk=app)
        return Response({"id": store(app, data.get("path"), data.get("body")).pk})
