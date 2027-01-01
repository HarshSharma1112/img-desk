# IMG Desk

IMG Desk tracks issue reports, incident response and the repairs that teams publish for reuse. Local development uses Django, PostgreSQL and Redis. A small Vite page shows whether the API can reach both services.

## Run locally

Install Docker with Compose, Make and Python 3. Start Docker and run these commands from the repository root.

```sh
make setup
make up
make migrate
make health
```

Open http://localhost:5173 for the status page or http://localhost:8000/api/health/ for the JSON response. The API returns 503 if PostgreSQL or Redis is unavailable.

Run `make check` before submitting changes. Use `make logs` for recent container output and `make down` to stop services while keeping the database volume. Rebuild with `make up` after changing source files.

Keep the generated `.env` private. Use a fresh Compose project for development and keep the ports bound to loopback.


## Issue API

The [local API walkthrough](docs/api-contracts.md) covers test accounts, raising an issue and assigning it to a developer. [Permissions](docs/permissions.md) are checked per app. The same person can maintain one app and report issues in another.


## Collaboration and incident response

Django Channels sends live updates after a change commits. Celery workers deliver notifications and Beat schedules escalation checks. Local mail stays under `/tmp/desk-mail` in the worker container.

## MCP

The [MCP guide](docs/mcp-tools.md) walks through finding an assignment, searching past repairs and saving a draft through `http://localhost:8000/mcp`. Run `docker compose exec -T backend pytest -q tests/test_protocol.py` for the authenticated integration test. The older `make mcp-smoke` command checks the standalone transport example.

See the [architecture](docs/architecture.md) and [database reference](docs/erd.md) for the service boundaries and relationships.
