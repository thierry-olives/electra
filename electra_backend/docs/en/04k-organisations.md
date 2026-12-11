# Organisations and sign-in

EtapX keeps the data of each **organisation** (a customer) apart: each organisation has **its own database**. A user signed in to organisation A neither sees nor reaches any data of organisation B — projects, schematics, documents, annotations, Data Warehouse, 3D models, AI assistant conversations, EtapX Admin settings. An identifier of another organisation answers "not found".

## Signing in

- Everyone has an **account** (e-mail + password) and signs in on the sign-in page. Without a session, the application goes to that page.
- An account may belong to **several organisations**: after signing in, choose one. To switch: click the organisation's name (left of the avatar, in the title bar) and pick it in the list. The application reloads with the other organisation's data.
- The same menu lets you **change your password** and **sign out**.
- A session lasts 7 days at most and ends after 24 h without activity.

## First start

The first time after the update, the **First account** page asks for the name, e-mail and password of the platform administrator. The existing data becomes the organisation **ETAP** (nothing is moved: `electra.sqlite` becomes ETAP's database) and this account is its administrator.

## Platform administration

For platform administrators (account menu › **Platform administration**):

- **Organisations**: create an organisation (unique code, e.g. `ACME`, and name) — its database is created in the `orgs` folder next to `electra.sqlite`; rename; **suspend** (its users are signed out and can no longer sign in to it).
- **Accounts**: create an account (e-mail, name, password), give it a role per organisation (**Administrator** or **Member**), disable it, reset its password, make it a platform administrator (at least one always remains).
- **Log**: sign-ins, failures, organisation switches, creations and changes.

Organisations, accounts and sessions are stored in `etapx-platform.sqlite`, next to `electra.sqlite`.

## Rights applied by the server

Every request is checked against the account's rights in its organisation (per module: No access, Read, Write, Administration):

- **organisation administrator** (role given in the platform administration): every right;
- **member**: the rights of its EtapX Admin roles — account with the same e-mail in **EtapX Admin › Users**, with a role per environment (the highest of its roles applies); a disabled EtapX Admin account has no access;
- member without an EtapX Admin account: the rights of the **Engineer** role.

An action without the needed right is refused ("insufficient right"). The recorded author of a change or an annotation is always the signed-in account.

## Sharing a project with another organisation

In a project's sheet (EtapX Manage), **Share** opens the list of invited people (Write right on Manage):

- invite a person of another organisation by **e-mail**: with an account, the project is shared at once; without, they get an **invitation** (see below);
- choose its **role**: **Viewer** (reads), **Commenter** (+ annotations), **Contributor** (+ tasks, milestones, deliverables, documents, lifecycle states), **Editor** (+ edits the schematic);
- with or without the **sub-projects**, until a **date** or with no limit;
- change or **revoke** at any time: the guest's session on this project ends at once.

The project never leaves your organisation. The guest opens it from its account menu (**Shared with me**); the title bar then shows "Guest · organisation". The guest only sees that project (and its sub-projects when the share includes them): your other projects, catalogue, EtapX Admin, templates and the AI assistant stay out of reach. **Back to my organisation** takes the guest home. Its annotations carry the mention "guest" with its organisation.

A platform administrator can forbid sharing for an organisation (organisation sheet): its projects can no longer be shared and current guests are signed out. Every share, change, revocation and opening is recorded in the platform log.

## Who my project is shared with

- The sheet of a shared project (EtapX Manage) shows a **Shared with** frame: the people grouped by **organisation** (« No organisation » for a pending invitation or an external account), with their role, the end date, and « via “…” » when the share comes from a parent project shared with its sub-projects. « Manage » opens the share dialog.
- In the dashboard, a dashed purple chip with the number of people marks my shared projects; hover it to see the organisations.

## Projects shared with me

- The projects another organisation shared with you show **with your own**: in the EtapX Manage dashboard and in the EtapX Schematic explorer. You stay in your organisation.
- They carry a **purple mark** with the code of the organisation that shared them (for example ETAP). Hover it to see the organisation and your role. Two boxes next to « Show the recycle bin », **My projects** and **Shared with me**, show or hide each origin, independently of the status filter; the tree (project, sub-projects) is kept.
- Opened, they are read and changed in the owner organisation's database, with your guest role. Below « editor », EtapX Schematic opens them read only (editing tools hidden). They cannot be deleted, renamed, shared or moved under one of your projects.
- A new share arrives as a **notification** (bell of the title bar): « ETAP shared the project … with you ». A click opens it in EtapX Manage. Each share is notified once.
- The **AI assistant** works on a shared project, in the owner organisation, limited to that project (and its shared sub-projects) and to your role: a viewer reads, a commenter proposes annotations, a contributor management changes, an editor schematic changes. It sees neither the portfolio nor the other projects of that organisation.

## Inviting a person without an account

- Sharing with an e-mail that has no account creates a **pending invitation**. The dialog shows the **invitation link** (valid 14 days) to copy; « Resend the invitation » makes a new one (the old one stops working).
- When the server has an e-mail server configured, the invitation is also **e-mailed**. Environment variables: `ETAPX_SMTP_HOST` (required), `ETAPX_SMTP_PORT` (587), `ETAPX_SMTP_USER`, `ETAPX_SMTP_PASSWORD`, `ETAPX_SMTP_FROM`, `ETAPX_SMTP_TLS` (`starttls`, `ssl` or `none`), and `ETAPX_PUBLIC_URL` (the server's address in the link).
- The person opens the link, gives a name and chooses a password: the account is created **without organisation** and opens the shared project directly. With an account already, they enter its password to accept. If their organisation creates their account later, the invitation is attached to it automatically.

## Environments, receiving policy, deletion

- **Environments**: a member who is not an organisation admin only sees the projects placed in its environments (EtapX Admin › Users) and those placed in no environment. The others appear in no list and answer « not found ». On a project, its rights are those of its role in that project's environment.
- **Accept shared projects** (organisation sheet, platform): unchecked, the users of that organisation can no longer receive shares; their current guest sessions end.
- **Deletion**: an archived project is no longer visible to guests; permanently deleted, its shares are revoked.
- **Interface**: modules without access are no longer offered; without the right to write in Manage (or as a guest), the create / import / delete buttons are hidden.

## Limits of this step

- EtapX Schematic hides its editing tools when read only; elsewhere a few buttons may still show (the server refuses the action).
- Sign-in through the company directory (SSO / OIDC) and AI keys per organisation come later; today the AI assistant settings are the server's, shared by every organisation.
- Start without sign-in (one database, as before): `python -m electra_backend.cli serve --no-auth`.
