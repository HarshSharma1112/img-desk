# Database reference

Django creates a bigint primary key named id for each domain table. A question mark permits SQL NULL. The diagram shows parent to child and allows zero children. One-to-one fields limit children to one.

```mermaid
erDiagram
  User ||--o| Profile : user
  Workspace ||--o{ App : workspace
  App ||--o{ AppMembership : app
  User ||--o{ AppMembership : user
  App ||--o{ Label : app
  App ||--o{ Issue : app
  User ||--o{ Issue : reporter
  User o|--o{ Issue : assignee
  User o|--o{ Issue : resolver
  Issue o|--o{ Issue : parent
  Issue o|--o{ Issue : duplicate
  App ||--o{ IssueLabel : app
  Issue ||--o{ IssueLabel : issue
  Label ||--o{ IssueLabel : label
  App ||--o{ Relation : app
  Issue ||--o{ Relation : issue
  Issue ||--o{ Relation : target
  Issue ||--o{ Comment : issue
  User ||--o{ Comment : author
  Issue ||--o{ Attachment : issue
  Comment o|--o{ Attachment : comment
  User ||--o{ Attachment : uploader
  Issue ||--o{ Activity : issue
  User ||--o{ Activity : actor
  Issue ||--o| Incident : issue
  Incident ||--o{ IncidentUpdate : incident
  User ||--o{ IncidentUpdate : author
  Issue ||--o| Workbook : issue
  User ||--o{ Workbook : author
  App ||--o{ Topic : app
  Topic ||--o{ Entry : topic
  Workbook ||--o{ Entry : source
  App ||--o{ Repository : app
  App ||--o{ Document : app
  Repository o|--o{ Document : repository
  Document ||--o{ Section : document
  User ||--o{ Notification : user
  Issue ||--o{ Notification : issue
  User ||--o{ Token : owner
```

## Profile

- id BigAutoField  unique
- created DateTimeField
- updated DateTimeField
- user OneToOneField CASCADE unique
- picture CharField
- subject? CharField  unique

Unique combinations () Checks [] Indexes []

## Workspace

- id BigAutoField  unique
- created DateTimeField
- updated DateTimeField
- name CharField  unique

Unique combinations () Checks [] Indexes []

## App

- id BigAutoField  unique
- created DateTimeField
- updated DateTimeField
- workspace ForeignKey PROTECT
- name CharField
- prefix CharField  unique
- counter PositiveBigIntegerField

Unique combinations () Checks [] Indexes []

## AppMembership

- id BigAutoField  unique
- created DateTimeField
- updated DateTimeField
- app ForeignKey CASCADE
- user ForeignKey CASCADE
- role CharField

Unique combinations (('app', 'user'),) Checks ['valid_role'] Indexes []

## Label

- id BigAutoField  unique
- created DateTimeField
- updated DateTimeField
- app ForeignKey CASCADE
- name CharField

Unique combinations (('app', 'name'), ('app', 'id')) Checks [] Indexes []

## Issue

- id BigAutoField  unique
- created DateTimeField
- updated DateTimeField
- app ForeignKey PROTECT
- number PositiveBigIntegerField
- title CharField
- description TextField
- url CharField
- kind CharField
- status CharField
- priority CharField
- due? DateField
- reporter ForeignKey PROTECT
- assignee? ForeignKey PROTECT
- resolver? ForeignKey PROTECT
- resolved? DateTimeField
- parent? ForeignKey PROTECT
- duplicate? ForeignKey PROTECT

Unique combinations (('app', 'number'), ('app', 'id')) Checks ['issue_fields'] Indexes [['app', 'status'], ['app', 'assignee']]

## IssueLabel

- id BigAutoField  unique
- app ForeignKey CASCADE
- issue ForeignKey CASCADE
- label ForeignKey CASCADE

Unique combinations (('issue', 'label'),) Checks [] Indexes []

## Relation

- id BigAutoField  unique
- app ForeignKey CASCADE
- issue ForeignKey CASCADE
- target ForeignKey CASCADE

Unique combinations (('issue', 'target'),) Checks ['canonical_pair'] Indexes []

## Comment

- id BigAutoField  unique
- created DateTimeField
- updated DateTimeField
- issue ForeignKey CASCADE
- author ForeignKey PROTECT
- body TextField
- internal BooleanField

Unique combinations (('issue', 'id'),) Checks [] Indexes []

## Attachment

- id BigAutoField  unique
- created DateTimeField
- updated DateTimeField
- issue ForeignKey CASCADE
- comment? ForeignKey CASCADE
- uploader ForeignKey PROTECT
- name CharField
- data BinaryField
- internal BooleanField

Unique combinations () Checks [] Indexes []

## Activity

- id BigAutoField  unique
- created DateTimeField
- updated DateTimeField
- issue ForeignKey CASCADE
- actor ForeignKey PROTECT
- changes JSONField

Unique combinations () Checks [] Indexes []

## Incident

- id BigAutoField  unique
- created DateTimeField
- updated DateTimeField
- issue OneToOneField PROTECT unique
- severity PositiveSmallIntegerField
- acknowledged? DateTimeField
- resolved? DateTimeField

Unique combinations () Checks ['severity_range'] Indexes []

## IncidentUpdate

- id BigAutoField  unique
- created DateTimeField
- updated DateTimeField
- incident ForeignKey CASCADE
- author ForeignKey PROTECT
- state CharField
- body TextField

Unique combinations () Checks [] Indexes []

## Workbook

- id BigAutoField  unique
- created DateTimeField
- updated DateTimeField
- issue OneToOneField PROTECT unique
- author ForeignKey PROTECT
- published BooleanField
- summary TextField
- symptoms TextField
- cause TextField
- components TextField
- steps TextField
- fix TextField
- verification TextField
- prevention TextField
- links JSONField

Unique combinations () Checks [] Indexes []

## Topic

- id BigAutoField  unique
- created DateTimeField
- updated DateTimeField
- app ForeignKey CASCADE
- title CharField

Unique combinations (('app', 'title'), ('app', 'id')) Checks [] Indexes []

## Entry

- id BigAutoField  unique
- created DateTimeField
- updated DateTimeField
- topic ForeignKey CASCADE
- source ForeignKey PROTECT
- body TextField

Unique combinations () Checks [] Indexes []

## Repository

- id BigAutoField  unique
- created DateTimeField
- updated DateTimeField
- app ForeignKey CASCADE
- url CharField

Unique combinations (('app', 'url'), ('app', 'id')) Checks [] Indexes []

## Document

- id BigAutoField  unique
- created DateTimeField
- updated DateTimeField
- app ForeignKey CASCADE
- repository? ForeignKey PROTECT
- path CharField
- body TextField

Unique combinations (('app', 'repository', 'path'),) Checks [] Indexes []

## Section

- id BigAutoField  unique
- created DateTimeField
- updated DateTimeField
- document ForeignKey CASCADE
- heading TextField
- body TextField
- position PositiveIntegerField

Unique combinations (('document', 'position'),) Checks [] Indexes []

## Notification

- id BigAutoField  unique
- created DateTimeField
- updated DateTimeField
- user ForeignKey CASCADE
- issue ForeignKey CASCADE
- message TextField
- read BooleanField

Unique combinations () Checks [] Indexes []

## Token

- id BigAutoField  unique
- created DateTimeField
- updated DateTimeField
- owner ForeignKey CASCADE
- digest CharField  unique
- scopes JSONField
- expires DateTimeField
- revoked? DateTimeField

Unique combinations () Checks [] Indexes []

## Authentication and scope supplement
User inherits Django's identity fields including unique username and password verifier. accounts.Challenge owns a separate unique email, digest, issuance timestamp and failed attempt count. A challenge may precede a User. Django sessions store an expiring session identifier and serialized state. The scoped foreign keys in desk.0002 pair App with parent, duplicate, assignee membership, both relation endpoints, issue-label endpoints and document repository. Attachment comments must match the issue. Related pairs are stored lower ID first. Future promotion must validate workbook and topic provenance.

## Migrations through Phase 08
accounts.0003 adds sent to Challenge. desk.0003 adds internal and sent to Notification. desk.0004 adds stage and nullable escalated to Incident. desk.0005 adds nullable synced and error to Repository and GIN expression indexes on Workbook fields, Entry body and Section heading/body. desk.0006 adds name and nullable used to Token. Token.digest is unique and owner references User.

```mermaid
erDiagram
    Issue ||--o{ Comment : contains
    Comment |o--o{ Attachment : owns
    Issue ||--o{ Notification : generates
    User ||--o{ Notification : receives
    Issue ||--o| Incident : escalates
    Incident ||--o{ IncidentUpdate : records
    Issue ||--o| Workbook : explains
    Workbook ||--o{ Entry : supplies
    Topic ||--o{ Entry : groups
    Repository |o--o{ Document : imports
    Document ||--o{ Section : contains
    User ||--o{ Token : controls
```

desk.0007 adds Notification.suppressed. The worker marks an ineligible recipient so periodic sweeps do not attempt that notice after permission restoration.
