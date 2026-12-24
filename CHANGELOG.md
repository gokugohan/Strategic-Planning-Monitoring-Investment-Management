# Versions of SPIMIS

Numbers follow MAJOR.MINOR.PATCH: a correction raises the last number, a new function the
middle one, and a change that needs special care when updating the first.

## 1.9.2 — 25 December 2026

- A notice at the top of the public pages and the sign-in page, and at the foot of the
  staff pages: this is not an official portal of the ministry but a personal project.
- Corrected: a new installation had no approval workflow, so that no proposal could be
  submitted and the official data could not be loaded.
- Corrected: large numbers beside the charts of indicators lost their first digit.
- The README describes what the system does today, with a picture.

## 1.9.1 — 25 December 2026

- Documents can be kept in a hosted S3 store (`S3_REGION`, `S3_ADDRESSING_STYLE`).

## 1.9.0 — 25 December 2026

- The sign-in page has the header, menu and footer of the public pages, with the form on the
  photo. The name of the system is shown in the language chosen.
- The public pages and the sign-in page show the date and time in Timor-Leste.

## 1.8.0 — 25 December 2026

New public pages. No special care is needed when updating.

- The start page introduces the site, shows six key figures, and then every indicator under
  its topic in short rows. Indicators without a target say so quietly.
- New page **About the figures**: where they come from, how the status is decided, privacy,
  accessibility and open data. The support e-mail of the system settings is shown as contact.
- One menu, also on a phone; the name of the ministry, the topics and the official indicators
  are shown in the language chosen.
- The World Bank's population figure says so in its name, once it is loaded again.

## 1.7.1 — 25 December 2026

- The public pages and their data (`/api/open-data/`) no longer list the documents behind the
  official figures. **Official data** and the PDF and Excel reports still do.

## 1.7.0 — 24 December 2026

Readable addresses. No special care is needed when updating.

- The address of a goal, indicator, proposal or project has its name after the number, such as
  `/planning/goals/42-roads-and-bridges`. Addresses with the number only keep working.
- The documents behind the official figures are no longer listed under every page. They are on
  **Official data**, on the public pages and in PDF and Excel reports. The address
  `/api/references/` is gone.

## 1.6.0 — 24 December 2026

Publishing projects together. No special care is needed when updating.

- **Investment projects** has the button *Publish all waiting*. It shows the texts that wait for
  you and publishes them in one step. Whoever wrote a text still cannot publish it.
- The page of a project says what its six implementation stages are.

## 1.5.0 — 24 December 2026

Official figures on the public page. No special care is needed when updating.

- **Official data** has a button that shows the official indicators on the public page, and one
  that takes them off again. Before, each indicator had to be published by hand.
- The public pages name the documents their official figures come from.

## 1.4.0 — 24 December 2026

References in every report, and official figures for women and men, people with disability and
municipalities. The update adds the municipality of Ataúro, by the usual migration.

- PDF and Excel reports with official figures end with **References**: the documents, with the
  pages, the date and the address. In Excel this is a last sheet. CSV and JSON stay as they were.
- Pages that are downloaded as PDF or JPG include the references shown under them.
- **Official data** has figures by sex, disability and municipality, and three new indicators:
  the national population projection, people with disability, and school attendance. They
  appear on the page Inclusion & Parity.
- Loading the indicators again adds the new figures to those that were loaded before and that
  nobody changed. Press *Load this part* at "Indicators" after the update.

## 1.3.0 — 24 December 2026

The real goals. No special care is needed when updating.

- **Official data** also has the Strategic Development Plan 2011–2030: its 4 parts as goals,
  22 chapters as outcomes and 49 targets as objectives, each with its page in the plan.
- The official indicators are linked to these goals. The planning pages show the references.

## 1.2.0 — 24 December 2026

Official figures of Timor-Leste. The update adds one database table, by the usual migration.

- Administration has a new page, **Official data**: published indicators, budgets by
  institution and large State contracts for 2023 to 2026. Every figure shows its document and
  page, and the page says what is missing or preliminary.
- Every page that shows loaded official figures ends with **References**: the documents they
  were taken from, and on the page of one indicator or project the exact page.
- An administrator loads the figures with a button, all or by part, and removes them again.
  Loading never overwrites a record; removing keeps what people entered or changed.
- A project without any report says "Not reported yet" instead of "Not started", and one
  without a budget says "No budget line" instead of "$0 of $0".

## 1.1.0 — 24 December 2026

Easier and safer to use. No special care is needed when updating.

- A page that could not be loaded says so and offers "Try again", instead of showing "none yet"
  or zeros.
- The system asks before a form with unsaved text is left. Deletions are confirmed in the
  system's own window.
- Every proposal has its own page with description, map, documents, scores and history. The
  decision is taken in the Reviewer hub, where all of this is in view.
- Proposals have a location, chosen on the map. An approved project without one gets it once,
  on its page.
- Lists can be sorted by column. The results chain can be searched, filtered and folded.
- The user guide opens inside the system, in the language of the screen.
- The path at the top names the open record, amounts show the currency, and page headers fit
  small screens.

## 1.0.0 — 24 December 2026

First numbered version, meant for the pilot. Before national use it needs an independent
security test and the decisions listed in `app/docs/security.md`.

- **Planning:** goals, programmes, indicators and their yearly targets, linked to the SDP, the
  medium-term plan, the SDGs and ASEAN commitments.
- **Project proposals:** scoring, technical and financial review, and final approval by the
  Approver only. Nobody reviews their own proposal. The steps can be changed on a page.
- **Budget and projects:** ceilings, allocations, commitments, spending, progress, milestones
  and public project texts.
- **Monitoring:** data entry, import, work without a connection, review by a second person,
  reporting periods and corrections with a reason.
- **Reports:** dashboards by year, comparison of years, map, report builder, donor report, PDF,
  Excel and CSV, public pages and open data.
- **Access:** roles by ministry, municipality and funding source; permissions page; audit log.
- **Notifications:** in the portal and by e-mail, to whoever has to act.
- **Security:** two-factor sign-in, limited sessions, virus check of uploads, verified backups.
- **Languages:** English, Portuguese and Tetum. Tetum and Portuguese still need a check by
  native speakers.
