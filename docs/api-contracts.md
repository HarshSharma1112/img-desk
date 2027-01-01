# Core API and local demonstration

Start with make up, inspect migrations and run make migrate. Use docker compose exec backend python manage.py seed on a development target. This creates LAB and DEMO. Fixture passwords are unusable. In docker compose exec backend python manage.py shell, use the following **only on your synthetic development database** to enable three local logins. Type a different temporary password for each role when prompted. Re-running seed after you change these identities triggers its collision guard.

```python
from accounts.models import User
from desk.models import App
from getpass import getpass
print(list(App.objects.values("id","prefix")))
for role in ["reporter","maintainer","developer"]:
    u = User.objects.get(username="fixture-LAB-"+role)
    u.username = role+"@example.org"
    u.email = u.username
    u.set_password(getpass(role))
    u.save()
    print(role,u.pk)
```

Use separate cookie jars in an API client. Base URL is http://localhost:8000/api/. Requests and responses use JSON unless indicated. A trailing slash is required. Copy the csrf value from GET auth/csrf/ into X-CSRFToken on writes and retain cookies. POST auth/login/ with email and password, replacing the header with the fresh csrf value returned. GET me/ supplies user ID, roles, name, picture URL, raised/resolved totals, published workbook count and average resolution duration. PATCH me/ accepts name and picture. POST auth/logout/ ends a session.

| Step | Request under apps/{LAB database ID}/ | Expected observation |
|---|---|---|
| Reporter | POST issues/ with {"title":"Page unavailable","description":"Synthetic browser report","kind":"bug","url":"https://example.org/"} | 201, number N, key LAB-N and Received |
| Maintainer | PATCH issues/N/ with {"action":"accept","assignee":D} replacing D with developer user ID | backlog with developer assigned |
| Developer | GET mine/ then PATCH issues/N/ with {"status":"todo"} and then {"status":"in_progress"} | Two distinct changes. Reporter sees In Progress. |
| Developer | GET issues/N/ | Activity array contains actor IDs and committed changes |
| Reporter | GET issues/N/ | Public timeline and own public attachments |
| Reporter | Replace LAB App ID with DEMO App ID in GET issues/N/ | 403 for missing membership. Another reporter within LAB gets 404 for a private issue. |

A separate reproducible path runs docker compose exec backend pytest tests/test_auth.py tests/test_issues.py. Tests use temporary databases and simulated provider HTTP. Real registration requires EMAIL_HOST, EMAIL_PORT, EMAIL_HOST_USER, EMAIL_HOST_PASSWORD, EMAIL_USE_TLS and DEFAULT_FROM_EMAIL in .env. POST auth/register/ with email then POST auth/verify/ with email, six-digit code and password within ten minutes. Five failed guesses exhaust a challenge. Configure CHANNEL_AUTHORIZE, CHANNEL_TOKEN, CHANNEL_USERINFO, CHANNEL_CLIENT_ID, CHANNEL_CLIENT_SECRET, CHANNEL_REDIRECT, CHANNEL_SUBJECT and optional CHANNEL_SCOPE from the provider. Start GET channel/start/. The HTTPS callback must reach channel/callback/. Confirm the subject field, bearer exchange and registered redirect with IMG.

## Issue contract

Numbers including parent, duplicate and related are App-local. Labels and assignees use database IDs. GET labels/ lists options and POST labels/ accepts name. PUT members/ takes user and role, DELETE takes user. GET lists user_id and role. Administrators manage others. PATCH actions accept, reject and merge operate only in triage. Merge supplies duplicate, preserves the original record and links it to the target. Reopen moves done to in_progress. Ordinary transitions are backlog → todo, todo → backlog or in_progress, in_progress → todo, in_review or done, in_review → in_progress or done. Each active state after triage also permits cancelled. Closed incidents require published knowledge. Reporter cancellation currently appears as Resolved. Down reports create SEV2 incidents pending the incident phase.

GET issues/, board/ and mine/ return count and results. Board adds columns for the current page. Filter status, priority, assignee, label and date (due date). Sort by created, due, priority, status, number, assignee or title with optional leading minus. Default newest first. Page starts at 1, size defaults to 25 with a maximum of 100. Reporter lists permit page and size only.

Use multipart/form-data with repeated files on creation or team PATCH. Up to five files per request, each at most 5 MiB. PDF, JPEG and PNG are signature checked, text requires UTF-8. Files are stored transactionally in PostgreSQL. Download through issues/N/files/F/ using the returned attachment ID. Team uploads are internal. The response forces a binary download. Signature checks cannot establish that a document is safe to open. Production requires further file analysis and request limits.

See [role rules](permissions.md).

## Comments, incidents and knowledge

Use the existing session and CSRF conventions. Let I mean /api/apps/{app}/issues/{number}/ and A mean /api/apps/{app}/. All Markdown bodies are untrusted source text.

| Route | Operation | Input and output |
|---|---|---|
| I comments/ | GET, POST | GET returns the latest 50 permitted entries. POST {"body":"**Ready** @username","internal":false} or multipart with repeated files. Returns id. Use I files/{file}/ for downloads. |
| /api/notifications/ | GET, PATCH | Latest 100 accessible notices. PATCH {"id":1,"read":true} marks a single owned notice. |
| I incident/ | POST, GET | Declare with {"severity":1}, acknowledge with {"action":"ack"}, post {"stage":"identified","body":"Located failure"}. GET returns severity, stage, timeline, escalation time and tta/ttr seconds. |
| I workbook/ | GET, POST | POST a subset of summary, symptoms, cause, components, steps, fix, verification, prevention, links. Set publish true when all text fields are complete. POST {"topic":"Deployment","fields":["fix"]} to promote a published section. Omit fields to promote all text. |
| A knowledge/runbook/ | GET | Topic, source ID and Markdown. |
| A knowledge/docs/ | GET, POST | POST {"path":"guide.md","body":"# Setup"} to create or replace a manual document. GET with q searches sections. |
| A knowledge/books/ | GET | q searches published workbooks and runbook entries. |
| A knowledge/repositories/ | GET, POST | POST {"url":"https://github.com/OWNER/REPO"} to link or resync a public repository. GET returns status metadata. |
| /api/tokens/ | GET, POST, DELETE | See [MCP guide](mcp-tools.md). |

### Live delivery
Use session cookies and an allowed Origin. Subscribe to /ws/me/, /ws/apps/{app}/ or /ws/apps/{app}/{number}/. A message such as {"kind":"comment","key":"CHK-142"} instructs the client to refetch REST state. Kinds are issue, comment, notification and incident. Board status moves use issue. After reconnect fetch the latest state immediately. The server checks current membership and the saved session on delivery. Loss of access can close the connection on its next event. No commands are accepted over this transport.
