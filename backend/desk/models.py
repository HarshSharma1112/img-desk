from django.conf import settings
from django.contrib.postgres.indexes import GinIndex
from django.contrib.postgres.search import SearchVector
from django.db import models as m
from django.db.models import F, Q

USER = settings.AUTH_USER_MODEL
ROLES = ("admin", "maintainer", "developer", "reporter", "viewer")
STATES = ("triage", "backlog", "todo", "in_progress", "in_review", "done", "cancelled")
KINDS = ("bug", "content_update", "user_data_change", "feature_request", "down")
PRIORITIES = ("urgent", "high", "medium", "low", "none")


class Record(m.Model):
    created = m.DateTimeField(auto_now_add=True)
    updated = m.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class Profile(Record):
    user = m.OneToOneField(USER, on_delete=m.CASCADE)
    picture = m.URLField(blank=True)
    subject = m.CharField(max_length=255, null=True, unique=True)


class Workspace(Record):
    name = m.CharField(max_length=120, unique=True)


class App(Record):
    workspace = m.ForeignKey(Workspace, on_delete=m.PROTECT)
    name = m.CharField(max_length=120)
    prefix = m.CharField(max_length=12, unique=True)
    counter = m.PositiveBigIntegerField(default=0)


class AppMembership(Record):
    app = m.ForeignKey(App, on_delete=m.CASCADE)
    user = m.ForeignKey(USER, on_delete=m.CASCADE)
    role = m.CharField(max_length=12)

    class Meta:
        unique_together = [("app", "user")]
        constraints = [
            m.CheckConstraint(condition=Q(role__in=ROLES), name="valid_role")
        ]


class Label(Record):
    app = m.ForeignKey(App, on_delete=m.CASCADE)
    name = m.CharField(max_length=80)

    class Meta:
        unique_together = [("app", "name"), ("app", "id")]


class Issue(Record):
    app = m.ForeignKey(App, on_delete=m.PROTECT)
    number = m.PositiveBigIntegerField()
    title = m.CharField(max_length=200)
    description = m.TextField()
    url = m.URLField(blank=True)
    kind = m.CharField(max_length=24)
    status = m.CharField(max_length=16, default="triage")
    priority = m.CharField(max_length=8, default="none")
    due = m.DateField(null=True)
    reporter = m.ForeignKey(USER, on_delete=m.PROTECT, related_name="raised")
    assignee = m.ForeignKey(
        USER, on_delete=m.PROTECT, null=True, related_name="assigned"
    )
    resolver = m.ForeignKey(
        USER, on_delete=m.PROTECT, null=True, related_name="resolved"
    )
    resolved = m.DateTimeField(null=True)
    parent = m.ForeignKey(
        "self", on_delete=m.PROTECT, null=True, related_name="children"
    )
    duplicate = m.ForeignKey(
        "self", on_delete=m.PROTECT, null=True, related_name="duplicates"
    )
    labels = m.ManyToManyField(Label, through="IssueLabel")

    class Meta:
        unique_together = [("app", "number"), ("app", "id")]
        indexes = [
            m.Index(fields=["app", "status"]),
            m.Index(fields=["app", "assignee"]),
        ]
        constraints = [
            m.CheckConstraint(
                condition=Q(
                    status__in=STATES,
                    priority__in=PRIORITIES,
                    kind__in=KINDS,
                    number__gt=0,
                )
                & ~Q(parent=F("id"))
                & ~Q(duplicate=F("id")),
                name="issue_fields",
            )
        ]

    @property
    def key(self):
        return f"{self.app.prefix}-{self.number}"


class IssueLabel(m.Model):
    app = m.ForeignKey(App, on_delete=m.CASCADE)
    issue = m.ForeignKey(Issue, on_delete=m.CASCADE)
    label = m.ForeignKey(Label, on_delete=m.CASCADE)

    class Meta:
        unique_together = [("issue", "label")]


class Relation(m.Model):
    app = m.ForeignKey(App, on_delete=m.CASCADE)
    issue = m.ForeignKey(Issue, on_delete=m.CASCADE)
    target = m.ForeignKey(Issue, on_delete=m.CASCADE, related_name="incoming")

    class Meta:
        unique_together = [("issue", "target")]
        constraints = [
            m.CheckConstraint(condition=Q(issue__lt=F("target")), name="canonical_pair")
        ]


class Comment(Record):
    issue = m.ForeignKey(Issue, on_delete=m.CASCADE)
    author = m.ForeignKey(USER, on_delete=m.PROTECT)
    body = m.TextField()
    internal = m.BooleanField(default=True)

    class Meta:
        unique_together = [("issue", "id")]


class Attachment(Record):
    issue = m.ForeignKey(Issue, on_delete=m.CASCADE)
    comment = m.ForeignKey(Comment, on_delete=m.CASCADE, null=True)
    uploader = m.ForeignKey(USER, on_delete=m.PROTECT)
    name = m.CharField(max_length=150)
    data = m.BinaryField()
    internal = m.BooleanField(default=True)


class Activity(Record):
    issue = m.ForeignKey(Issue, on_delete=m.CASCADE)
    actor = m.ForeignKey(USER, on_delete=m.PROTECT)
    changes = m.JSONField()


class Incident(Record):
    escalated = m.DateTimeField(null=True)
    stage = m.CharField(max_length=20, default="investigating")
    issue = m.OneToOneField(Issue, on_delete=m.PROTECT)
    severity = m.PositiveSmallIntegerField(default=2)
    acknowledged = m.DateTimeField(null=True)
    resolved = m.DateTimeField(null=True)

    class Meta:
        constraints = [
            m.CheckConstraint(
                condition=Q(severity__range=(1, 3)), name="severity_range"
            )
        ]


class IncidentUpdate(Record):
    incident = m.ForeignKey(Incident, on_delete=m.CASCADE)
    author = m.ForeignKey(USER, on_delete=m.PROTECT)
    state = m.CharField(max_length=20)
    body = m.TextField()


FIELDS = (
    "summary",
    "symptoms",
    "cause",
    "components",
    "steps",
    "fix",
    "verification",
    "prevention",
)


class Workbook(Record):
    class Meta:
        indexes = [
            GinIndex(SearchVector(*FIELDS, config="english"), name="workbook_text")
        ]

    issue = m.OneToOneField(Issue, on_delete=m.PROTECT)
    author = m.ForeignKey(USER, on_delete=m.PROTECT)
    published = m.BooleanField(default=False)
    summary = m.TextField(blank=True)
    symptoms = m.TextField(blank=True)
    cause = m.TextField(blank=True)
    components = m.TextField(blank=True)
    steps = m.TextField(blank=True)
    fix = m.TextField(blank=True)
    verification = m.TextField(blank=True)
    prevention = m.TextField(blank=True)
    links = m.JSONField(default=list)


class Topic(Record):
    app = m.ForeignKey(App, on_delete=m.CASCADE)
    title = m.CharField(max_length=150)

    class Meta:
        unique_together = [("app", "title"), ("app", "id")]


class Entry(Record):
    class Meta:
        indexes = [GinIndex(SearchVector("body", config="english"), name="entry_text")]

    topic = m.ForeignKey(Topic, on_delete=m.CASCADE)
    source = m.ForeignKey(Workbook, on_delete=m.PROTECT)
    body = m.TextField()


class Repository(Record):
    synced = m.DateTimeField(null=True)
    error = m.TextField(blank=True)
    app = m.ForeignKey(App, on_delete=m.CASCADE)
    url = m.URLField()

    class Meta:
        unique_together = [("app", "url"), ("app", "id")]


class Document(Record):
    app = m.ForeignKey(App, on_delete=m.CASCADE)
    repository = m.ForeignKey(Repository, null=True, on_delete=m.PROTECT)
    path = m.CharField(max_length=500)
    body = m.TextField()

    class Meta:
        unique_together = [("app", "repository", "path")]


class Section(Record):
    document = m.ForeignKey(Document, on_delete=m.CASCADE)
    heading = m.TextField()
    body = m.TextField()
    position = m.PositiveIntegerField()

    class Meta:
        unique_together = [("document", "position")]
        indexes = [
            GinIndex(
                SearchVector("heading", "body", config="english"), name="section_text"
            )
        ]


class Notification(Record):
    suppressed = m.BooleanField(default=False)
    internal = m.BooleanField(default=False)
    sent = m.BooleanField(default=False)
    user = m.ForeignKey(USER, on_delete=m.CASCADE)
    issue = m.ForeignKey(Issue, on_delete=m.CASCADE)
    message = m.TextField()
    read = m.BooleanField(default=False)


class Token(Record):
    name = m.CharField(max_length=100, default="Desk")
    used = m.DateTimeField(null=True)
    owner = m.ForeignKey(USER, on_delete=m.CASCADE)
    digest = m.CharField(max_length=64, unique=True)
    scopes = m.JSONField(default=list)
    expires = m.DateTimeField()
    revoked = m.DateTimeField(null=True)
