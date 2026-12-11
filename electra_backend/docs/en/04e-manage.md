# EtapX Manage

EtapX Manage is the **project management** module. Open it from the product name in the title bar (**EtapX Schematic ▾ › EtapX Manage**). The title bar and its menus stay; the toolbar and the editor give way to the dashboard.

Management data (sheet, versions, tasks, milestones, deliverables) is stored beside the project: it never changes the schematic.

## Projects and sub-projects, project type and schematic

An EtapX Manage project can be broken down into **sub-projects**, on as many levels as needed (8 at most): for instance “North plant site” › “Civil works”, “Main LV board”, “Pump panel”. This hierarchy exists in EtapX Manage only.

Every project has a **project type**: Management, System engineering, Installation engineering, Manufacturing, Governance and coordination, Cost Management and Procurement, Testing and Commissioning — or any other type typed freely (it is then offered for the other projects). The AI assistant can propose a project's type, including a new one when none fits.

Independently of its type, every project is **schematic** or **non-schematic** (**Schematic** field):

- **Schematic**: the project has a schematic; it opens in EtapX Schematic (**↗ Design**, **Open in EtapX Schematic**) and has folios, a DRC, versions and a history;
- **Non-schematic**: a follow-up project only (sheet, attributes, documents, tasks, milestones, deliverables, sub-projects). It does **not** appear in EtapX Schematic and has no versions nor history; the AI assistant changes no schematic in it.

**New project** (dashboard) or **New sub-project** (Sub-projects tab) asks for the title, the project type, schematic or not, and the parent project. A schematic project goes on with the EtapX Schematic creation wizard; a non-schematic project is created directly.

- **Dashboard**: projects show as a tree (▾ / ▸ to expand or collapse) with their type and, in the **Schematic** column, an icon: blue schematic symbol = schematic, greyed struck-through symbol = non-schematic (the label shows on hover); the search covers the type too. The **Columns** button shows or hides columns (Type, Schematic, Client, Affair no., Status, Version, Folios, Elements, DRC, Tasks, Next milestone, Deliverables, Changed); **Show all** restores them. The choice is remembered in the browser. The Project column and the row actions always show. On a parent project, tasks and deliverables are totalled over the whole branch (Σ). A search or a status filter shows a flat list.
- **Sheet**: **Project type**, **Schematic** and **Parent project** are edited in the form (a project cannot be attached to one of its own sub-projects). Making a schematic project non-schematic asks for confirmation: its schematic is kept, but it leaves EtapX Schematic until it is made schematic again.
- **Sub-projects** (tab): the direct sub-projects, **New sub-project**, **Attach an existing project…**, and × to detach a sub-project. The project's path (breadcrumb) shows above the title; each item opens that sheet.

## Dashboard

One row per project of the database:

| Column | Content |
|---|---|
| Project | title, client and affair number |
| Status | Draft, In progress, In review, Delivered (or Recycle bin) |
| Version | the project's latest version; "changed" when the schematic has changed since |
| Folios, Elements | counted in the project's current revision |
| DRC | errors (red) and warnings (+n) of the rules check on the current revision |
| Tasks | open tasks / total, and ⚠ the number of late tasks |
| Next milestone | the first milestone not reached, by due date (red when overdue) |
| Deliverables | issued / total |
| Changed | date of the last change to the schematic |
| ↗ Design | opens this project in EtapX Schematic |
| ✎ | renames the project (project title in EtapX Schematic and in the project list) |
| 🗑 | deletes the project after confirmation: it goes to the recycle bin and can be restored; in the recycle bin, deletes it permanently (another confirmation) |

The search covers the title, client, affair and project manager; the **Status** list filters; **Show the recycle bin** adds the projects in the recycle bin. The project open in EtapX Schematic is marked with a blue line. A click on a row opens the project sheet.

At the top right:

- **New project** opens the EtapX Schematic creation wizard (title, author, title block, folios, variables); the new project then shows in its sheet.
- **Import** imports an existing project (.qet), then shows its sheet.

With **Show the recycle bin**, **Empty recycle bin** permanently deletes every project in the recycle bin (after confirmation).

## Project sheet

At the top: the title (✎ beside it renames it in place: Enter saves, Escape cancels), the status, the latest version, **Open in EtapX Schematic**, and the indicators (version, folios, elements, DRC findings, open and late tasks, deliverables issued, revisions). Going back to EtapX Schematic through the module switcher shows the project of the open sheet.

In EtapX Schematic, the **‹ EtapX Manage** button of the title bar (right of the module name) takes you back to where you came from: the same sheet, on the same tab. The button appears whenever you arrive in EtapX Schematic from another module (EtapX Catalog, 3DInsight…) and goes back to that module.

- **Sheet**: status, client, affair number, **version number** (typed freely, e.g. V2.1; for an EtapX Schematic project, the latest version frozen in the Versions tab is shown first), project manager, start and due dates, **project title**, **project overview** — a text editor with its toolbar: bold, italic, underline, strikethrough (Ctrl+B / I / U), heading, subheading, paragraph, bulleted or numbered lists, quote, link (https, http or mailto), clear formatting, undo / redo; drag its corner to enlarge it; pasted text comes without its original formatting — then the **project attributes** — like the characteristics of an equipment: one row per attribute (name, value, unit), **Add an attribute**, × to remove one; the names already used in other projects are suggested. The project variables (`%{name}` in title blocks) are edited in EtapX Schematic (Project properties). A single **Save** button saves everything. **Clean up the project** removes the symbols no longer used from the project collection. A project in the recycle bin offers **Restore project** or **Delete permanently**.
  - **Project documents**: attach the specification, client brief, offer… (**Attach a document** or drag and drop; any format, 200 MB max per file). A click on the name opens or downloads it; × deletes it (after confirmation). **✦ Analyse** hands the document to the AI assistant (PDF, Word .docx, Excel .xlsx, text, images, SEE Electrical .s2z export, SEE 3D Panel .s3z model; other formats are only kept). A .s2z file also has a **View** button (SEE Schematic Studio).
- **Versions**: a version freezes the state of the schematic at a given time (the current model revision) under a name — for instance A, B or V1.0 — with a purpose ("Issued for approval"), a state (Draft, Issued, Approved, Obsolete) and an author. The suggested name follows the latest version (A → B, V1.0 → V1.1); two versions of a project cannot share a name. For every version: the date, the frozen content (folios, elements, DRC errors) and
  - **.qet**: downloads the project as it was at this version;
  - **PDF**: prints the folios of this version;
  - **Restore**: puts the schematic back in the version's state (a new revision: nothing is lost);
  - **Copy as project**: creates a new project "title — version" from this version.

  The version matching the current schematic is marked **Current state**. When the schematic has changed since the latest version, the sheet and the dashboard say so ("changed").
- **Tasks**: an add row (title, owner, due date, milestone), then the task table. Every field is edited directly in the table; the check box completes the task. An unfinished task past its due date is shown in red.
- **Milestones**: title, due date, state (Planned / Reached) and the progress of the attached tasks. Deleting a milestone keeps its tasks, without a milestone.
- **Deliverables**: title, type (folios, bill of materials, terminal strips, wiring list, PDF export, DXF / DWG export, project file, other), **revision index**, state (To produce / Issued / Approved) and issue date (filled in automatically when set to Issued). **Next revision** moves to the next index (A → B, 1 → 2) and sets the deliverable back to To produce.
- **History**: every revision of the schematic, newest first (date, change, number of changes, DRC findings). **Restore** goes back to an earlier revision by creating a **new** revision: nothing is lost, and the restore can itself be undone.

## AI assistant

The sheet's **etap AI assistant** button opens the AI assistant beside the sheet: the same panel as in EtapX Schematic (same look, conversation, settings, attachments and dictation, same **dashboard**), focused on the sheet's project. Its dashboard is about management: suggested queries (progress, delays, next milestone, deliverables, sub-projects, risks), key insights (tasks and delays, next milestone, deliverables, version, sub-projects, documents — plus the schematic and the DRC for an EtapX Schematic project), recommended actions (reschedule late tasks, analyse a document not analysed yet, complete the sheet, prepare the schedule, define the deliverables, create the next version) and quick prompts (weekly progress report…). It knows the project's sheet, tasks, milestones, deliverables, versions and documents:

- questions: “Summarise the project's progress”, “Which tasks are late?”, “Should we create a new version?”;
- a schedule from a document: **✦ Analyse** on a project document joins it to the conversation; the assistant summarises it and proposes to complete the sheet (client, due date, description), milestones, tasks (attached to milestones) and deliverables.

The assistant changes nothing by itself: its changes come as a **proposal** (the list of changes) that you **apply** or **reject**. The dates it proposes are assumptions to check. The × or ✦ AI assistant button closes the panel; it goes back to EtapX Schematic when you switch modules.

With no LLM engine configured (offline mode), the assistant answers progress questions from the management data; document analysis and schedule proposals need Claude or LiteLLM (assistant ⚙ Settings).

Dates follow the interface language. Deleting a project permanently also deletes its management data.

## Dashboard AI assistant

The dashboard's **etap AI assistant** button opens the same assistant beside the project list, this time for **all the projects**: portfolio status, late projects, milestones of the next two weeks, projects past their due date, incomplete sheets, schematic projects with DRC errors. Its dashboard offers for instance “Review “Cabinet purchasing”” for a late project: the assistant then opens that project and proposes a rescheduling, to apply or reject. Opening a sheet, the panel follows and switches to that project; back on the dashboard, it switches to all the projects again. The column width is set as in the sheet.

## SEE Schematic Studio (S2Z files)

The **SEE Schematic Studio** data type is meant for folders made with SEE Electrical (IGE+XAO): the project has no EtapX Schematic schematic, its schematics are the **.s2z** exports attached to its documents.

- Choose **SEE Schematic Studio — S2Z file viewer** in **Data type** (new project, sheet, template editor). The orange icon of the Data type column, or the sheet's **Open in SEE Schematic Studio** button, opens the viewer in a new tab. The **View** button of a .s2z document opens it on that file.
- The viewer shows the pages of the folder (lines, symbols, texts, title blocks, images): page list with number and title, previous / next page (‹ ›, Page Up / Page Down), mouse-wheel zoom, drag to pan, **Fit**. Sheet cross-references (e.g. "060-03") are clickable.
- Hovering a symbol shows its tag and attributes; a click shows them in the **Info** panel with the attributes of the page and of the folder and the list of the page's components. **Search** covers the tags, their attributes and the texts of every page.
- **Add a .s2z** stores a file in the project documents. Several files: pick one in the list at the top.
- The viewer is read only: it does not change the SEE folder. The AI assistant reads these files too (**✦ Analyse**).

## Project structure templates

A **template** keeps the structure of a project: the project, its sub-projects at every level and, optionally, their milestones, tasks and deliverables. Dates become offsets in days from the project start (D+). Client, affair, statuses, versions and documents are not kept.

- **Create a template**: in a project sheet, **Save as template** (name, description, with or without milestones / tasks / deliverables).
- **Manage templates**: the dashboard's **Templates** button. For each template: **Create a project**, **Edit**, **Delete**. The editor renames the template, changes its description, renames the projects, sets schematic or not, adds or removes sub-projects, milestones, tasks and deliverables, and sets due offsets (D+).
- **Create a project from a template**: a template's **Create a project** button (title, start date, optional parent), or the **Structure template** choice of the **New project** dialog. The whole tree is created; dates start from the start date.

Deleting or changing a template does not change the projects already created.

## Building a structure with the AI assistant

The assistant can create a whole structure in **one proposal**, to apply or reject: a project, its sub-projects at every level and their milestones, tasks and deliverables. It can also use templates: "create project Grenoble plant from template Plant, starting January 4", "save this project as a template", "delete template X". Nothing is applied without your approval.

The same operations are available through the API: `POST /manage/projects/{id}/actions` (`{id}` = `-` with no current project), `GET|POST /manage/templates`, `GET|POST|DELETE /manage/templates/{tid}`, `POST /manage/templates/{tid}/instantiate`.
