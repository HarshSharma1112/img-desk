# Proposed IMG Desk architecture

IMG Desk uses a modular monolith. One backend owns the rules for all Apps. An App here means a maintained system such as Chakra. A Django module groups related Python code. Adding another maintained system should create a database row.

## From a click or prompt to a durable change

A reporter submits a form to a REST endpoint. A developer's assistant calls a named tool over HTTPS at /mcp. Each adapter verifies its credential, validates the input and passes the identified actor and request to a shared service. The service checks App membership, role, object ownership and allowed transitions. A transaction saves the issue change and activity entry together. After commit, workers can deliver notifications and Channels can tell authorized clients to refresh. A failed transaction must produce neither an activity entry nor a live announcement.

Nginx fronts one origin for the React files, REST, WebSockets and Streamable HTTP. An ASGI application routes these three server protocols and manages the SDK's startup/shutdown lifecycle. Verify proxy upgrade, streaming and timeout behavior with a real assistant before December 8. PostgreSQL holds durable state. Redis carries transient channel messages and Celery jobs. Beat schedules jobs and a worker executes them. A reconnecting browser fetches current state from REST.

## Ownership and integrity proposals for Phase 02

| Domain | Data owned and rules to verify |
|---|---|
| Accounts and Apps | Custom user before first migration, external identity unique by provider and subject, unique user/App membership, named Django permissions plus scoped queries. Confirm whether Admin has workspace authority. |
| Issues | Unique App prefix and unique (App, sequence). Lock the App counter while allocating an ID. Validate parent, duplicate, related issue, assignee and labels against the same App. Paginate lists and index App/status and App/assignee queries. |
| Collaboration | Separate public/internal comments, protected files, immutable activity and per-recipient notifications. Apply visibility to mentions, search, downloads, email, socket delivery and activity payloads. Recheck access on membership changes. |
| Incidents | One incident per issue. Record severity, declaration, acknowledgment, timeline and resolution times. Lock the incident when deciding escalation or closure. Use a unique delivery key to prevent repeat escalations on retries. |
| Knowledge | Structured issue-linked workbook with author and publication state. Runbook sections retain source and topic. Repository documents own heading sections keyed by repository, path and heading identity. Scope search before ranking and add PostgreSQL GIN indexes for search vectors. |
| Integrations | PAT owner, digest, scopes, expiry and revocation. Show generated token once. Re-evaluate owner permissions on every call. Limit repo imports to approved sources, sizes and timeouts. Protect private attachments behind object authorization. |

Use cookie sessions with CSRF protection for the browser. OAuth needs state validation and a verified identity-linking policy. OTPs need expiration, single use and attempt limits. Enforce origin and authentication checks on WebSockets. For retryable jobs, persist delivery state and dispatch after commit. Consider a durable outbox if losing a job between commit and enqueue would miss an escalation.

## Proposed MCP contracts

Read tools require read scope and visibility. Write tools require write scope and the owner's corresponding action permission. All issue identifiers resolve within the caller's authorized query. Bound list sizes and return stable pagination. Define typed errors for invalid fields, forbidden operations and stale transitions. Use the same visibility-safe result for missing and inaccessible object lookups.

| Tool | Inputs | Output |
|---|---|---|
| list_apps | pagination | authorized App summaries |
| list_issues | App, optional status, priority, label, assignee, pagination | filtered issue summaries |
| my_issues | pagination | actor's assignments in priority order |
| get_issue | issue ID | visible details, comments, activity and linked workbook if permitted |
| search_workbooks | query, optional App, pagination | ranked workbook/runbook excerpts and IDs |
| search_docs | App, query, pagination | ranked headings, excerpts and document references |
| add_comment | issue ID, Markdown body, public/internal visibility | saved comment and timestamp |
| update_issue | issue ID, changed status, priority, assignee or labels | updated issue |
| draft_workbook | issue ID, structured fields from WB-01 | draft ID and saved fields |

The fix_issue(issue_id) prompt guides retrieval, comparison, a proposed local fix and a structured draft. The assistant's local code change is outside the backend transaction. Treat imported docs and comments as untrusted text.

## Decisions requiring confirmation

Propose that triage/backlog/todo display as Received, active/review as In Progress and done as Resolved. Confirm the public wording for declined, merged, cancelled and reopened requests. Propose that incident closure requires a published workbook and the default escalation interval is configurable per App. Confirm both with reviewers. Confirm who may submit to an App, viewer visibility of internal material, and the distinction between workspace admin and per-App admin before writing permission tests. Phase 02 must produce the reviewed ERD. This document records design intent pending phase approval.

## Implemented core · December 18

The [decision record](decisions/0001-core-backend.md), [schema](erd.md), [permissions](permissions.md) and [API guide](api-contracts.md) describe current behavior. The existing MCP experiment remains synthetic.

```mermaid
sequenceDiagram
    participant C as Client
    participant V as DRF view
    participant S as desk.services.mutate
    participant P as PostgreSQL
    C->>V: Session, CSRF and issue fields
    V->>S: Actor, App ID, fields and optional number
    S->>P: Lock App and check membership
    S->>P: Allocate or load scoped issue
    S->>P: Save issue, links, files and activity
    P-->>S: Commit or roll back
    S-->>V: Issue or exception
    V-->>C: Role-specific JSON
```

## Advanced backend · December 19

```mermaid
flowchart TD
  HTTP[REST sessions] --> Service[Domain operations]
  MCP[Streamable HTTP and bearer auth] --> Service
  Service --> DB[(PostgreSQL)]
  DB --> Commit[Commit callbacks]
  Commit --> Layer[Redis Channels]
  Layer --> WS[Session and membership recheck]
  Commit --> Broker[Celery Redis broker]
  Beat[Beat] --> Broker
  Broker --> Worker[Mail, escalation and repository workers]
  Worker --> DB
```

An ASGI dispatcher owns the SDK lifespan and routes /mcp to the stateless transport. WebSocket connections use Channels and all other HTTP uses Django. Readiness still measures SQL and Redis connectivity. Inspect worker ping and Beat separately. REST and MCP share the same role checks, mutation transaction, comment and workbook services. Live messages are invalidations. A missed event is recoverable by reading the current authorized state. The PostgreSQL transaction covers notifications, attachments and activity. It cannot guarantee exactly-once acceptance by an external SMTP system.
