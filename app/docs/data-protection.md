# Personal data in SPIMIS

A factual record of what the system holds and how it is protected, for the
institution's data protection officer and security reviewers. The legal basis, the
privacy notice and the retention periods are decisions of the institution; the
points still open are listed at the end.

## What is held

| Data | About | Why | Where |
|---|---|---|---|
| Name, e-mail, ministry, region, roles, language | Users | Access and responsibility | Database |
| Password (one-way hash), two-factor secret (encrypted), recovery codes (hashes) | Users | Sign-in | Database |
| Actions with date, network address and browser | Users | Accountability and investigation | Audit log |
| Author or reviewer of records, comments | Users | Accountability | Database |
| Notifications, e-mails | Users | Information about work | Database, mail server |
| Uploaded documents | Whoever they mention | Evidence for plans and projects | Object storage |
| Unsent records, name and roles for 7 days | The user of the device | Work without a connection | The user's browser |

Indicator values are totals. **Do not enter names or other data about individual
citizens**, and do not upload documents containing them unless they are needed.
Small groups can identify people. For indicators that count people, public pages
and open data hide every number from 1 up to the threshold (**System settings →
Smallest group in public data**, 5 unless changed, never below 3), and as many other
groups, quarters or yearly figures as needed so that the hidden number cannot be
calculated from the totals. Rates, amounts and zeros are shown. An indicator is
treated as counting people when it is marked so (*Hide small groups* on its page),
when its unit says so, or when it is a count broken down by sex, age or disability.
SPIMIS compares the figures of one indicator only: check by hand that two published
indicators do not reveal a small group together. Reports for signed-in users show
all numbers; do not pass them on outside the institution.

## Who can see it

- Ministry roles see their own ministry; national roles and auditors read all
  ministries. A financial officer also reads proposals of other ministries, with their
  documents, while these wait for the financial review. A development partner reads only
  what its linked funding sources pay for, and an account can be limited to one municipality. Documents follow the same
  rules.
- Only administrators and auditors see the audit log.
- The public pages show only indicators marked as open data: definition and approved
  values of locked periods; and approved projects that somebody published, with their
  code, title, public text, ministry and municipality. They hold no personal data:
  whoever publishes a project text checks that it names nobody.

## How it is protected

HTTPS on every connection; two-factor sign-in, mandatory for administrators,
approvers, national planners and auditors; account
lock and rate limits; sessions in cookies that scripts cannot read; separate rights
for writing and approving; an audit log the database itself refuses to change; private
document storage; daily verified backups. The disks of the server and of the backups
must be encrypted by the operator (see [operations.md](operations.md)).

The system loads no analytics or advertising. The project map loads background
images from Google or CARTO, which therefore receive the user's network address and
the area viewed.

## Requests of people

- **See or correct**: people see and change their name and language under *My
  account*; administrators correct the rest.
- **Remove**: deactivate the account. The name stays on records and in the audit log
  as long as these must be kept.

## To be decided by the institution

1. Legal basis and privacy notice, and a link to it on the sign-in page.
   *About the figures* on the public pages only states facts about the site.
2. How long the audit log, notifications, deleted records and inactive accounts are
   kept. The system deletes none of these by itself.
3. Who is responsible for data protection and for reporting incidents.
4. Agreement with whoever hosts the server, the mail and the backups.
