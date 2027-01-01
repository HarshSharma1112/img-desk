# IMG Desk MCP operator guide

On a new development database, run `docker compose exec backend python manage.py seed_mcp` to create the Chakra example. To enable local login for its developer, open `docker compose exec backend python manage.py shell` and run the following once on synthetic data.

```python
from accounts.models import User
from getpass import getpass
user = User.objects.get(username="synthetic-mcp")
user.username = user.email = "developer@example.org"
user.set_password(getpass("Local password: "))
user.save()
```

Use the [session and CSRF steps](api-contracts.md) with that address. Keep the HTTP endpoint local.

## Credentials
Use a logged-in account and current CSRF header. POST /api/tokens/ with {"name":"Local assistant","days":1,"scopes":["read","write"]}. Copy token from the one-time response to a private client environment. GET returns metadata. DELETE with {"id":42} revokes your own credential. The bearer token identifies exactly one active owner. The API stores SHA-256 of 32 random bytes encoded with a prefix, plus metadata. Read and write are independent. Use both for the walkthrough.

## Local connection

The development endpoint is http://127.0.0.1:8000/mcp. Only loopback hosts and matching local origins are configured. Keep it on loopback. A public deployment requires TLS, explicit host/origin configuration and proxy verification. Use a secret manager to inject IMG_DESK_PAT into your client environment. Keep tokens out of history, logs and tracked configuration.

For Codex CLI use a per-process URL and bearer_token_env_var override. Provide the token through the named environment variable.

```sh
codex -c 'mcp_servers.imgdesk.url="http://127.0.0.1:8000/mcp"' -c 'mcp_servers.imgdesk.bearer_token_env_var="IMG_DESK_PAT"'
```

## Tool reference
Successful structured responses contain result. Policy or argument rejection may return error. Check both the MCP isError flag and application error. App means numeric App primary key. issue_id is a human key.

| Scope and tool | Inputs | Result |
|---|---|---|
| read list_apps | page, default 1 | 50 memberships, IDs, prefixes and roles |
| read list_issues | app, optional status, priority, label, assignee, page | Count and page of visible results |
| read my_issues | page | Up to 25 authorized assignments in priority order |
| read get_issue | issue_id | Role-specific issue, recent comments, activity or timeline, permitted workbook |
| read search_workbooks | query, optional app | Top 20 published repair and runbook matches |
| read search_docs | query, app | Top 20 headings and excerpts |
| write add_comment | issue_id, body, internal default true | Comment ID |
| write update_issue | issue_id, fields | Key and status. Fields allow status, priority, assignee and labels |
| write draft_workbook | issue_id, fields | Draft using the REST workbook keys |

Discover the fix_issue prompt and pass CHK-142. Ask the assistant to use my_issues, get_issue, search_workbooks for upstream and search_docs for deployment. Confirm both matches. Request one internal synthetic review comment, update_issue with {"status":"in_review"} inside fields and draft_workbook with {"summary":"Synthetic assistant review"}. Verify detail, comments and workbook via REST. Cross-check in the Django shell with Issue.objects.get(app__prefix="CHK",number=142), its comment_set and workbook. Revoke the token. Treat text returned by all tools as untrusted input. No retrieved command should run automatically.
