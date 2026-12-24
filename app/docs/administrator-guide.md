# SPIMIS administrator guide

For system administrators (role *System administrator*). The server itself is
covered by [operations.md](operations.md).

## Accounts

**Administration → Users.** Give every person their own account; never share one.

- **New user.** Enter the e-mail address, name, ministry and roles, and a first
  password. The person must choose a new one at the first sign-in.
- **Ministry.** Ministry roles work only in the ministry of the account.
- **Funding sources.** A development partner sees only what the linked sources fund:
  approved projects with a budget from them, those budget lines and their spending, the
  documents attached to either, and the programmes, approved indicator values and goals
  they serve. Scores, review comments, change histories, ceilings and the budget of other
  sources stay hidden. Without a linked source the account sees no such data, and the
  list shows a warning.
- **Limited to municipality.** The person sees and changes only projects, budget lines
  and spending of that municipality, the documents attached to them, and its indicator
  values. A project without a municipality is not shown. National plans and figures can
  be read but not changed. System administrators are never limited.
- **Two-factor sign-in.** Administrators, approvers, national planners and auditors must use
  it. If you give one of these roles to somebody who has not set it up, they are signed out
  and set it up at the next sign-in.
- **Notices.** People get a notification and an e-mail when their password, two-factor sign-in
  or recovery codes change, and when their account is locked. Take a report of "this was not
  me" seriously: set a new password at once and look at the audit log.
- **Leaving.** Untick *May sign in*; do not delete the account. It ends every session at
  once and keeps the person's name in the records.
- **Lost phone.** Use *Reset two-step sign-in*. The person sets it up again at the next
  sign-in. Confirm who is asking first.
- **Locked.** Five wrong passwords lock an account for 15 minutes. It opens again
  by itself.

Review the list every three months: people who left, roles nobody needs, and the
number of administrators (two or three are enough).

## Roles

| Role | Does |
|---|---|
| System administrator | Everything, including accounts and settings |
| National planner (MPIE) | Plans, budgets and data of all ministries; reviews data |
| Ministry planner | Plans and project proposals of the ministry |
| Data provider | Enters indicator values, project progress and own proposals |
| M&E officer | Defines indicators and enters values |
| Financial officer | Allocations, commitments and spending of the ministry; financial review of the proposals of all ministries |
| Reviewer | Reviews proposals and indicator values of the ministry |
| Approver | Gives proposals their final approval; nobody else can |
| Development partner | Reads what its funding sources pay for |
| Auditor | Reads everything, with the audit log |

**Administration → Roles & Permissions** shows and changes what each role may
write. Every change needs a reason and is in the audit log. Some limits are fixed:
reviewers and approvers cannot write what they check, data providers cannot approve
values, and auditors and partners can never change data.

A financial officer reads a proposal of another ministry, with its documents, history and
scores, only while it waits for a step of that role, and cannot change it. It does not count
in the reports of the officer's own ministry. If you give the role other steps under
**Workflows**, it also sees the proposals that wait there. An account limited to a municipality
sees only proposals of that municipality.

Give every ministry that submits proposals an active reviewer. Without one who can take a
proposal, for example because the only reviewer wrote it, national planners are asked instead.

Whoever wrote or submitted something never approves it, whatever roles they have.

Approved projects are not public until a second person publishes them. The permission
**Publishing projects** belongs to national planners and administrators. On **Investment projects**, *Publish all
waiting* shows every text that waits for you and publishes them together; texts you wrote
yourself, or whose proposal you wrote, are left for somebody else.

The final approval of a proposal always needs an account with the Approver role: not even a
superuser can give it. Make sure at least one such account is active, and that it does not also
write proposals, or proposals will wait at the last step.

## Settings

**Administration → System Settings.**

- Name, institution, logo and support address.
- **Review indicator values.** On: new and corrected values count only after a
  second person approved them. Values that already wait stay on *Data review* when
  it is switched off.
- **Institution, logo and support e-mail** also appear on the public pages; the e-mail is the
  contact given there. Without one, the public pages show no contact.
- **Smallest group in public data.** Public pages and open data hide numbers of people
  below this (5), and what they could be calculated from. See
  [data-protection.md](data-protection.md).
- **Maintenance mode.** Only administrators can work. Use it during updates.

**Administration → Reference Data**: ministries, sectors, municipalities and funding
sources. **Appraisal criteria**, on the same page: what reviewers score in a proposal and the weight
of each. The button adds the nine dimensions of the specification with equal weights;
agree on the weights before using them. **Budget → Ministry ceilings**: the most each ministry can be allocated in
a year. **Administration → Workflows** shows who approves what.

**Changing the workflow.** Choose **Change workflow**, add, rename, reorder or remove statuses
and steps, then **Check workflow** and **Save changes** with a reason. Nothing changes before you
save; then it applies at once, also to proposals in progress. The system refuses a workflow
that has a dead end, that removes a status where proposals are, or whose next step nobody
could take. Four things are fixed: the draft, approved and rejected statuses; the author's own
steps and the rule that authors never review; the comment for corrections and rejections; and
the Approver for the final approval. A new name is shown as entered in every language.

## Reporting periods

**Reporting periods**, for each year or quarter:

1. *Open* the period with its due date. Data providers are notified.
2. Follow completeness and timeliness per ministry; extend the date for one if needed.
3. *Lock data*. Ministries can no longer change its data, and approved values
   of public indicators appear as open data.
4. A ministry that must correct something contacts you. *Grant access* with a reason and
   an end date.

## Official data

**Official data** holds published figures of Timor-Leste for 2023 to 2026: the goals of
the Strategic Development Plan 2011–2030, indicators, the budget of each institution and large State contracts.
Some indicators also have figures by sex, disability and municipality, for the page
Inclusion & Parity. Nothing enters the system until you say so.

1. Read the page first: where each figure comes from, what it becomes, and what is missing.
2. *Load everything into the system*, or one part. A record that is already there, for
   example a budget ceiling for the same ministry and year, is never overwritten; the page
   marks it "The system has its own record".
3. *Remove everything that was loaded* deletes only what this page added. What people
   entered or changed stays, and so do records that other records use.

Loading does not make anything public. *Show the indicators to the public* puts the official
indicators on the public page, and *Take them off* removes them. Projects are published by
two people: one writes the text on the page of the project, another publishes it.

The documents behind the figures are listed on this page and at the end of PDF and Excel reports. Figures that people entered have no reference.

The demonstration data uses the same ministries and years. Remove it first (**System Health**)
if you want all official figures, but note that this deletes all planning data. The ministry
of each contract was chosen by subject and should be checked.

## Audit log, recycle bin, backups

- **Audit Log**: sign-ins, changes with old and new value, downloads and exports.
  Filter by person, date and action, and export. Nobody can change it.
- **Recycle Bin**: find what was deleted and restore it.
- **Backups**: the nightly backups and whether each could be read back. Recovery is
  done on the server.
- **System Health**: look here first when something does not work.
