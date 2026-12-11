# Annotations

An annotation is a note, a question, a review remark, a reservation, a decision or an action attached to **an object** of EtapX: the project, a folio, a device, a conductor, a function (=), a location (+), a 3D model or an object of it, a library function, a part, a management item.

The annotation belongs to the object, not to a view: every module showing the object shows its annotations.

## Annotating an object

- **EtapX Schematic**: select a device or a conductor; with nothing selected, the Inspector is about the folio shown. The **Annotations** section of the Inspector lists the object's annotations; **+ Annotate** adds one.
- **EtapX 3DInsight**: select an object of the model (or nothing: the model); the **Annotations** section is under the selected object. The camera viewpoint is saved with the annotation.
- **EtapX Model**: the sheet of a function or a location has the same section.
- **EtapX Catalog**: so does the sheet of a library function or a part (objects shared by every project).
- **EtapX Manage**: the sheet of a project.

In the annotation window: the **type**, the **text**, and under **More options** a title, the priority, the assignee, the due date and the visibility (Team, Private, Shareable with client). Ctrl+Enter saves.

The author is the identity entered in the title bar (avatar). It is not verified: there is no authentication yet.

| Type | Use |
|---|---|
| Note | Information |
| Question | Request for clarification |
| Review remark | Finding of a design review |
| Reservation | Non-conformity or blocking point to clear |
| Decision | Choice made, to be traced |
| Action | Work to do (can become an EtapX Manage task) |

Statuses: **Open**, **In progress**, **Resolved**, **Closed**.

## Seeing the annotations

- **Markers**: a bubble on every annotated device, conductor or folio of the schematic, a pin on every annotated object of the 3D model. Filled = at least one open annotation; outline = all resolved. The colour follows the **status**: red = Open, blue = In progress, green = Resolved, grey = Closed; when an object has several annotations, the most pressing status wins (the legend is at the top of the panel). Cards and counters use the same code; the type stays written on each card. A click opens the panel on the object.
- **Counters**: in the folio explorer (annotations of the folio and of the objects drawn on it), the device list, EtapX Model and Catalog cards, the EtapX Manage dashboard.
- **Annotations panel**: the bubble button of the title bar, in every module. Its badge counts the open annotations of the current project. The panel is a floating window: drag its header to move it, pull the bottom-right corner to resize it; double-click the header to put it back under the title bar. Position and size are kept by the browser.
  - Scope: **This project**, **All projects**, **Shared objects** (library, parts).
  - Filters: status, type, **Mine** (author or assignee), search.
  - **Show annotations**: see below.

**Show / hide annotations**: the eye button of the title bar (or Alt+Shift+A, or the box in the panel) hides the annotations in every module: schematic and 3D markers, counters of the lists and cards, Inspector sections, DRC Reservation buttons. The Annotations button and its counter stay visible. The setting is kept by the browser.

A click on an annotation opens its sheet: object, **Open in…** (the same object in EtapX Schematic, 3DInsight, EtapX Model…), text, editable status and fields, replies, history.

To change the title or the text: **✎ Edit** in the sheet, or the pencil shown when hovering an annotation of the list. Changes made in the sheet (title, text, status, type, priority, visibility, assignee, due date) are not saved one by one: the **Unsaved changes** bar appears, **Save** applies them at once (a single history entry), **Cancel** goes back to the saved version. Ctrl+Enter saves, Esc cancels. While changes are pending, replying, creating a task or processing with AI is disabled, and leaving the sheet asks for confirmation.

## One object, several representations

One object can appear in several modules: a location (+CAB1) and the cabinet of the 3D model that shows it, for example. An annotation made on one is visible on the other, marked **via**.

- The link between a function / location and its 3D object comes from EtapX Model.
- **Same object as…** (Annotations section of a device or a 3D object) links a schematic device and an object of the model.

In the section of a folio, a function, a location or the project, **Include what it contains** adds the annotations of the devices and conductors it contains.

## What happens to annotations when the project changes

- An annotation does not change the schematic: it creates no revision. It has its own history (creation, edits, statuses, replies, deletion).
- It follows its object: a renamed device (K1 → K5), a moved or renumbered folio, a renamed function keep their annotations.
- **Object changed since**: the object was changed after the annotation.
- **Object deleted**: its annotations are deleted with it, there is no orphan annotation. This holds for every object: device, conductor, folio, function, location, 3D model and its objects, part, library function, management item, document. Deleted annotations stay in the history; undoing the deletion in EtapX Schematic (Ctrl+Z) brings them back.
- Deleting an annotation removes it from the lists; it stays in the history.

## With the other tools

- **DRC**: every finding that names an element has a **Reservation** button that prepares a reservation on it.
- **EtapX Manage**: **Create a task** (annotation sheet) creates the matching task; the annotation goes in progress. The project indicators count the open and overdue annotations.
- **Notifications**: the bell reports an annotation assigned to you, a reply to one of yours, an @name mention.
- **Process the actions with AI**: in the panel, the **✦ Process the actions with AI (n)** button (scope This project) hands the open **Action** annotations to the assistant; **✦ Process with AI** in an action's sheet hands only that one. The assistant takes them one by one, oldest first: it reads the action and the object it is on, then prepares the schematic change. A major change waits for your **Apply** in the assistant panel; a simple change (a rename) is applied at once and can be undone (Ctrl+Z). Either way the annotation gets a reply signed by the assistant (what was done, the revision) and goes **In progress**; a **To check** card then appears in the assistant panel (and a banner in the annotation sheet): **✓ Yes, close** closes the annotation, **✗ No, reopen** sets it back to Open (an optional comment is added as a reply). Saying no does not undo the schematic change: undo it with Ctrl+Z if needed. Annotations waiting for this check are flagged on the cards. An action the assistant cannot carry out is reported and it moves to the next. Then ask "process the next action". Offline, only actions written like the requests the assistant understands without AI are carried out ("rename K1 to KM101", "add a lighting circuit with 3 lamps"…); the Claude assistant handles free wording.
- **AI assistant**: it reads the annotations ("which reservations are open?") and can **propose** some ("add a reservation on K1: …"); nothing is saved before **Apply**. It never resolves or closes an annotation.

## Review mode

**▶ Review mode** (Annotations panel) goes through the annotations of the list shown, one by one: each opens in its object's module (schematic, 3D, EtapX Model…), with its sheet. The review bar: **Previous**, **Next**, **Resolve**, ×. Shortcuts: Alt+→ and Alt+←.

## Report and BCF

At the bottom of the panel (scope **This project**):

- **Printable report (PDF)**: table of the filtered annotations, to print or save as PDF from the browser.
- **Table (CSV / Excel)**.
- **Export BCF** / **Import BCF…**: BIM Collaboration Format 3.0 (buildingSMART). The export holds one topic per annotation, its replies and, for a 3D object, a viewpoint. On import, a topic already known only gets its new comments and its status; a new topic becomes an annotation on the object it names, else on the project.

BCF viewpoints take the EtapX 3DInsight camera: they can be approximate in another tool if the model is placed differently there.
