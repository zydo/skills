# PII inventory (R18)

Every column holding personal information, and how account deletion reaches
it. Deletion runs as a job: database cascades, R2 files, Stripe customer,
other third-party data. Audit logs are retained with the actor anonymized.
Acceptance: after deletion, querying table by table against this list returns
nothing.

| Table | Column | Kind of PII | Deletion path |
|---|---|---|---|
| user | email | contact | cascade from user |
| session | ip | network | cascade from user |
| audit_events | actor | pseudonymous | anonymized, row retained |
| | | | |

Keep this current in the same PR that adds the column.
