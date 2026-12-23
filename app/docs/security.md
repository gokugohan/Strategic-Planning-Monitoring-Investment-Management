# Security of SPIMIS

For security reviewers and the people who approve the system. The yardstick is
**OWASP ASVS, level 2**, meant for systems that hold sensitive data, with the
OWASP Top 10. This is the developers' own assessment of 24 December 2026. It is not a
certificate: an independent penetration test has not been done and is a condition for
live use.

## What is in place

| Area | How | Checked by |
|---|---|---|
| Passwords | At least 12 characters, common ones refused, stored as one-way hashes; one set by an administrator must be replaced | Tests |
| Guessing | Account lock after 5 failures, also for the password asked of a signed-in person; limits per network address | Tests |
| Two-factor sign-in | Required for administrators, approvers, national planners and auditors; open to everyone; each code works once; secrets encrypted in the database | Tests |
| Sessions | Cookies that scripts cannot read; office accounts end after 2 hours without use or 12 hours; signing out, a new password or deactivation ends a session at once | Tests |
| Notices | Notification and e-mail when the protection of an account changes or it is locked | Tests |
| Access | Decided on the server for every request, by role, ministry, municipality and funding source; refused unless allowed | Tests per role and kind of record |
| Separation of duties | Nobody approves their own work; only the Approver gives final approval; a second person publishes | Tests |
| Injection and scripts | Database access through the framework with parameters; strict content policy; text in exported tables cannot become a formula | Tests, code scan |
| Requests from other sites | Origin check for every change, SameSite cookies, fixed list of allowed sites | Tests |
| Uploads | Allowed types, real content, macros, size, unpacked size and viruses are checked; files are private and only downloaded through the application | Tests |
| Data in transit | HTTPS only, with HSTS. A separate database server must use an encrypted connection | Refuses to start otherwise |
| Data in caches | Answers with data are marked "do not store" | Tests |
| Audit log | Sign-ins, failures, locks, changes, downloads and exports, with person and address; the database refuses to change or delete entries | Tests |
| Server | Only the web server is reachable; it cannot reach the database or documents; programs run without administrator rights; example secrets are refused | Production settings |
| Packages and code | Known vulnerabilities and insecure code are checked on every push and weekly; updates are proposed automatically | GitHub Actions |
| Backups | Nightly, checked, with a recovery procedure | [operations.md](operations.md) |

## Deliberate exceptions

- **Data providers and M&E officers stay signed in for up to 7 days**, because they collect
  data without a connection. An account with any other role as well gets the office limits.
  Shorten it with `SESSION_IDLE_HOURS` and `SESSION_MAX_HOURS` if that work is not needed.
- **Styles inside pages are allowed** by the content policy; scripts are not. The page
  framework needs it.
- **Pillow, CVE-2026-137940**: in a function SPIMIS does not use; no corrected version exists
  yet. Remove the exception in `checks.yml` when it does.
- **Traffic between the parts on the one server is not encrypted.** It stays on the server's
  internal network.

## Still open

| What | Who |
|---|---|
| Independent penetration test, repeated yearly | Institution, TIC Timor |
| Encrypted disks for the server and the backups; backups on another machine. The application does not encrypt them | Whoever runs the server |
| Logs sent to a separate log server and watched | Whoever runs the server |
| Retention periods, privacy notice, responsible persons, incident contacts | Institution |
| Security policies and risk register, if ISO/IEC 27001 is wanted: it certifies an organisation, not a program | Institution |

Report a weakness to the support address in the portal's settings, not in public. What to do
in an incident is in [operations.md](operations.md), section 9.
