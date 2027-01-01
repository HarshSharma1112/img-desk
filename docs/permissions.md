# Per-App access
A session proves identity. Membership decides access independently for each App. New identities have zero memberships until an administrator assigns one. Provision the first administrator through a trusted operator. Django session authentication and IsAuthenticated are defaults. App-specific authorization uses desk/policy.py. A global staff flag grants no App access.

| Action | Admin | Maintainer | Developer | Viewer | Reporter |
|---|---|---|---|---|---|
| Manage members except self | Yes | — | — | — | — |
| Read App issues | All | All | All | All | Own public projection |
| Submit | Yes | Yes | Yes | — | Yes |
| Edit work | Yes | Yes | Yes | — | Reopen own resolved |
| Triage | Yes | Yes | — | — | — |
| Read internal files/history | Yes | Yes | Yes | — | — |

Reject removal or reassignment to a read-only role while assigned work remains. Recheck membership on each operation. Conventional registration sends a code before accepting a password. Only a stable configured Channel subject links returning OAuth logins. Matching email cannot link two accounts.

Developers can assign work to themselves. Maintainers and administrators may assign eligible team members. Viewer access excludes team activity and internal attachments. Role management relies on App-scoped administrator status. The first administrator needs trusted provisioning.
