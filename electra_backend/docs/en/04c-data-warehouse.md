# EtapX Model

EtapX Model is the **project data** module: functions (=), locations (+) and the functional tree. Its interface is the one of EtapX Catalog.

## Function or location?

IEC 81346 describes every device under **independent aspects**:

| Prefix | Aspect | Question | Examples |
|---|---|---|---|
| `=` | **Function** | What is the device for? | `=PUMPING`, `=COOLING`, `=LIGHTING` |
| `+` | **Location** | Where is it mounted? | `+MSB`, `+CAB1`, `+UPS-ROOM` |
| `-` | Product | What is it? | `-K1`, `-Q1` |

`=PUMPING+CAB1-K1` reads: contactor K1 of the pumping function, mounted in cabinet CAB1.

- A **cabinet, a room or a building is always a location (+)**, never a function.
- A function can have devices in several locations, and a location can hold devices of several functions. The two lists are therefore independent.
- In `.qet` project files, the function is stored in the "Plant" field of elements and title blocks.

## Open EtapX Model

Click the product name in the title bar (**EtapX Schematic ▾**) and choose **EtapX Model**. The module, tab and layout used last are reopened at the next start.

- **Left panel** ("Project data"). Like the functions panel of EtapX Catalog, it collapses (▾), floats (⧉ or double-click its title) and docks left or right by drag and drop. It holds:
  - the **project**, chosen in the same explorer as in EtapX 3DInsight (▣ schematic project, ○ non-schematic project, sub-projects under their parent);
    - A project with sub-projects is **folded by default** and **unfolds / folds**: click the triangle (›) in front of its name, without choosing it, or use → / ← on the keyboard. Folded, it shows how many projects are hidden (+6). The buttons at the top of the list **unfold all** or **fold all**.
    - Unfolded projects are remembered in this browser and apply to every project picker. When the list opens, the parents of the current project unfold so that it stays visible, and the filter shows every match, even inside a folded project.
  - three **tabs**: **Functions**, **Locations** and **Tree**;
  - the search;
  - the categories of the tab.
- **Centre**: the cards, the **New function** / **New location** button and the project's 3D scene.
- **Right panel**, with tabs like EtapX Schematic's:
  - **Inspector**: the record of the selected function or location. It opens as soon as you click a card.
  - **etap AI assistant**: the assistant (see below), also opened by the **etap AI assistant** button at the top of the page.
  - × closes the panel. The columns can be resized (double-click to restore).

## Functions and locations

- **Origin**: each card (and the inspector) shows where the function or location comes from: **Schematic** (the code is carried by devices or folio title blocks), **Digital twin** (identified from the digital twin: the project's 3D scene), **Created** (created by hand here), **AI assistant** (an etap AI assistant proposal that was validated) or **Other** (origin not recorded: made before 10/11/2026, by an annotation or an import). One record can have several, for example Schematic and Digital twin. For older records, a function from a 3D proposal or a location associated with a 3D object counts as Digital twin.
- **Projects included**: under the message, one row per project of the view (sub-projects indented): its name, its 3D scene (or "No 3D scene"), what it holds (devices, functions, locations — only what exists, otherwise "Empty"), and the **Identify** (when it has its own scene) and **Open** (sub-project) buttons. When devices exist without a function or location, a message says so, in the Tree tab too.
- **Loading**: an indicator is shown while loading. When the project and its sub-projects have no function or location, the **No function or location** message says so in one sentence, followed by the actions that fill the lists: **Digital model interpretation** (the project's, otherwise the first sub-project's that has one), **New function** / **New location** and **etap AI assistant** (opens the assistant). A loading error is shown as such, with **Retry**, instead of an empty list.
- **Project and sub-projects**: a project shows its own functions and locations and those of all its sub-projects, at any depth (for example a non-schematic data centre project, its digital twin and its schematic project). The subtitle gives the number of sub-projects included.
  - A code found in several projects appears once. The inspector lists the projects that use it, with their devices and folios.
  - A function or location defined only in a sub-project carries the **Sub-project: …** badge and a dashed border. It can also be edited and deleted from here (✏️ / 🗑, multiple selection): the action applies to the sub-project that holds it, after a confirmation naming it. **Open the sub-project** leads there.
  - **This project** category and one category per sub-project. The search also finds the sub-project's name.
  - The Tree tab adds the tree of the schematic sub-projects. Clicking a device opens its project in EtapX Schematic.
  - Without a 3D scene of its own, the banner lists the sub-projects' scenes, and **Open in 3DInsight** opens the scene of each object's project.
- **Search**: the search field of the panel looks for functions and locations at once. It compares the code, label, description, 3D object, reference function and linked codes (a location is found by the functions it holds). Accents and case are ignored, and every word typed must be present.
  - The matching words are highlighted on the cards. Each tab shows its number of results (for example 1/3).
  - When the results are in the other tab, a **Show** link leads there.
  - **/** puts the cursor in the search, **Enter** opens the first result in the inspector and **Esc** (or ×) clears the search.
- **Functions and Locations tabs**. They list the codes used in the schematic (by devices or folio title blocks) and the ones created here. Categories:
  - all;
  - used in the schematic;
  - no device;
  - visible in the 3D scene;
  - then one category per code of the other aspect: "Present in +CAB1" for functions, "Holding =PUMPING" for locations.
- Each card shows:
  - the code;
  - the label;
  - the number of devices;
  - the codes of the other aspect;
  - **No record** when the code is used in the schematic but has no record yet;
  - the **3D** badge when it is visible in the scene.
- A function's record lists the **locations where it has devices**; a location's record lists the **functions present**, with device counts. Click one to open its record.
- **Create**: **New function** or **New location** opens a window that recalls the definition, then asks for the code, label and description.
- **Edit**: the **Edit** button at the top of the inspector, or the pencil of a card (on hover). A window gives the code, label, description, object of the 3D scene and, for a function, the **reference function** (none = project-specific; the ones proposed by the 3D scene come first). Then click **Save**.
  - Label, description, 3D object and reference function do not touch the schematic. A reference function chosen is taken as is: its name and description replace the label and description.
  - **Renaming** a code updates the devices and title blocks that use it. A location is renamed for every function, and the devices' functions do not change. A window shows how many devices and folios are affected and asks for confirmation. The change goes through the `rename_function_location` tool: a traced revision, undoable in EtapX Schematic.
- **Delete**: the **Delete** button of the inspector, or the bin of a card:
  - a code with no devices is deleted after confirmation, with its record (3D object and proposal included);
  - a code still in use asks for another code of the same aspect to reassign its devices and folios, and its record is merged into the target.
- **Delete a selection**: tick cards (box at the top left, or Ctrl+click), in the Functions tab as in the Locations tab. The selection is kept from one tab to the other. The selection bar shows how many functions and locations are ticked and offers **Select all** (the cards shown), **Clear selection** and **Delete the selection**. The confirmation window lists the items:
  - those with no device or folio are deleted with their record;
  - for those still in use, choose, per aspect, a function or location outside the selection to reassign their devices to (one revision per code, undoable), or **Do not delete them**.

Location records filed under a plant by a previous version become independent locations at start-up. The same location under several plants is merged into one.

## 3D scene

There is no GLB file to pick. The 3D scene is the EtapX 3DInsight model associated with the project, or else the one of its parent project (EtapX Manage sub-projects). The bar above the cards shows it. If no model is associated, associate a `.glb` with the project in EtapX 3DInsight.

- Each function and location is shown on the **object of the scene** that carries its name. It is found automatically:
  1. an object named like the code or label;
  2. otherwise, an object whose name contains the code, like `=A1+CAB1 Cabinet` for `+CAB1`. That object is the cabinet: it is not used for the function `=A1`.
- Another object can be chosen in **Edit**, field **Object of the 3D scene**.
- **Open in 3DInsight** (record, or the **3D** badge of cards and tree) shows the scene with that object selected and framed.

## Identify functions from the 3D scene

The **Digital model interpretation** button (under the project and its environment, whatever the tab, when the project has a 3D scene) analyses the objects of the scene: their names and their tree. The analysis follows fixed rules, so the same file always gives the same result. Nothing is created until you confirm.

- **Locations (+)**: a building, a room, an area, a cabinet, an enclosure or a switchboard ("Workshop", "MSB", "Cabinet 2"), or a name containing `+CODE`. Several objects that give the **same code** make **one location**: with a rule that reads "+ARM491A01__64", "+ARM420A03__107"… as `+ARM`, the window proposes `+ARM` once (label "ARM") and shows the 3D objects concerned. The `+` sign is the IEC 81346 prefix of locations: it belongs to the code, not to the label.
- **Functions (=)**: an equipment recognised by a keyword (pump, UPS, lighting, charging point, transformer…), or a name containing `=CODE`. The objects under a function are its components. For example, the motor of a pump skid strengthens the possible matches.
- **Language**: the label of a location created is in the interface language. A name already in that language is kept as is. Otherwise the kind of place is translated and the identifiers are kept: in French, "Electrical room 2" becomes "Local électrique 2" (code `+LOCAL-ELECTRIQUE-2`). Words that cannot be translated stay in parentheses with the original name. An acronym such as `MSB` stays the code, and codes stay in Latin letters (English for Japanese and Chinese).
- **Cables and wires left out**: a cable, a wire, wiring or a cable tray ("Cable trays", "CHEMIN_UPS_A_SEG0", "Cable MSB A - critical board A"…) is never a function or a location, nor are the objects below it, even when its name carries designations ("FIL_1713_+ARMX/…_vers_+ARMX/…") or an organisation tag rule would match it. Joined, numbered or upper-case names are recognised ("WireRun_12", "FIL_12"), as are cable types and cross-sections ("H07V-K 2.5 mm²", "U1000 R2V"). The identification window files them under the **Electric** (cables, wires) and **Mechanic** (cable trays) domains.
- **Location of a function**: the nearest location among its parent objects, otherwise the location whose volume contains it.

Each function is compared with the **reference functions** of EtapX Catalog:

| Result | Mark | What is created |
|---|---|---|
| A reference function matches with certainty (85 % or more) | **Reference** | The reference function, as is: its name and description |
| No certain match | **Project-specific** | A function of the project, named after the object |

The window lists **every identified object, by domain**, each with its 3D object, its function or location, and its **justification** (the rule or keyword that recognised it):

- **System**: the locations (+) and functions (=). These are created or completed in the model. You can edit their code. If a ticked function has a new location, that location is created with it. An item that already exists is completed: its 3D object and its proposal are added.
- **Electric**: equipment, terminal strips, connectors, cables, wires, grouped by kind.
- **Mechanic**: rails, mounting plates, cable trays and ducts, accessories.

The electrical and mechanical objects come from the tag analysis rules of the environment (EtapX Admin, rule number E1, M1…) or from the default rules. Validating them **records their classification** (they then show "Already validated"); nothing is created in the electrical model.

**The proposed selection**: new items are ticked; those that already exist or are validated are not. To adjust the selection:

- **Select all**, **Deselect all**, **Proposed selection** (back to the proposal);
- the box of a **domain** or a **group** ticks or unticks all its visible items (it is partial when only some are ticked); a group's title folds or unfolds it (groups of more than 150 items start folded);
- a click on a row ticks or unticks it; **Shift+click** ticks or unticks the whole range from the previous row;
- the **filter** (code, name, 3D object, rule, justification, and the titles of the groups and domains: "Locations" shows the whole group) and **Hide the existing or validated items** (with the number of items hidden, greyed out when everything is new) narrow the list; the counter then gives the number of items shown. The buttons and group boxes act only on the visible items; the validation takes every ticked item, even hidden.

**Associate with**: for a location or a function of the System domain, the **Associate with** list offers the other known codes: those **existing in the project** and the **other proposals of this analysis**, or **Another code…** to type one. For example, `+ARMBPC` (13 3D objects) can be associated with `+ARM_BPC`: the row is ticked and marked "Associated with +ARM_BPC: will be validated". On validation, the 3D objects join `+ARM_BPC` (created if needed, or completed) and no `+ARMBPC` record is created. The choice is **remembered**: the next identifications propose `+ARM_BPC` for those objects directly, with "Earlier choice: +ARMBPC → +ARM_BPC". **Back to the proposal of the analysis** undoes it.

The counter shows how many items are selected, and **Validate the selection (N)** applies it all.

Each item created is **linked to its 3D object**. A function and its location appear in each other marked "planned (3D scene)" until devices use them.

The **proposal** stays in the function's inspector (section *Proposal (3D scene)*). It holds the justification and the reference functions that may match, with their score.

- **Choose** takes the reference function as is: the function becomes **Reference**, and its label and description are replaced.
- **None: project-specific** undoes the choice.

The **Reference functions** and **Project-specific** categories filter the cards.

The assistant does it too: "Identify the functions and locations of the 3D scene". It lists what it found and prepares a proposal, applied only when you click **Apply**.

### Object list (Tree tab)

The **Object list** view of the **Tree** tab (third button, next to **By function** and **By location**) lists the objects of the model of the hierarchy, other than functions and locations: schematic devices, devices, terminal strips, terminals, wires, cables, rails, cable channels, accessories and the organisation's sub-categories. For each one: its type, code or name, project of origin and relations (part of, located in, mounted on, connects). The left column filters by type; the search covers the code, name, type and relations. **3D** shows the object in EtapX 3DInsight.

### Standards of the analysis and conformity

At the top of the analysis (shown in the page, in place of the cards; **Back to the functions / locations** closes it), **Standards of the analysis** lists the standards by trade; tick those of your trade then **Run the analysis again with these standards** (the choice is kept for the next analyses of the project):

| Trade | Standards |
|---|---|
| Building electrician | IEC 60364, IEC 60898, IEC 61008, NF C 15-100 |
| Control panel wirer | IEC 61439, IEC 60947, IEC 60445 |
| Industrial automation engineer | IEC 60204-1, IEC 61131, IEC 62061 |
| Electrotechnician | IEC 60034, IEC 60076, IEC 60909 |
| Electrical safety engineer | IEC 61508, IEC 62305, IEC 60079 |

- **Vocabulary**: locations and functions are deduced from the standard, with no particular property in the model. A name left unrecognised is read with the vocabulary of the trade (e.g. "Logement A12", "GTL" for buildings; "pupitre", push-button box for automation; "poste" for electrotechnics); the justification says so ("vocabulary of NF C 15-100").
- **Conformity**: the **Conformity with the standards** section lists the deviations found, by check, as **warnings** (⚠) and **information** (ℹ). They **do not block** the validation. In the list of standards, each ticked standard carries a status: **✔ green** when it has no deviation (information only: its number in blue, without the green), only its number of warnings in **orange** when it only has warnings (respected, to check), **✖ red** when it has an error, **— grey** when nothing it asks can be read in the 3D model; its warnings are counted in **orange** (⚠) and its information in **blue** (ℹ), which does not make it non-compliant. The general status, next to the titles, is **Standards respected** (green, no warning), **Standards respected with warnings** (orange) or **Standards not respected** (red, at least one error). When the section is folded, the list of the chosen standards shows next to its title. The **📄 Conformity report** button (in the section, or under the project in the left column) runs the analysis again with the chosen standards and gives what the last **interpretation of the mock-up** computed; a mock-up reset and not interpreted since gives an "Empty model" report — and produces a laid-out report: product and version, organisation, project (and highest-level project), environment, mock-up, date, person who runs it, reference (CR-…), general status, result per standard and deviations by check. Formats: **PDF**, **HTML** (printable page), **Excel** (.xlsx), **CSV** (; separator) and **JSON**. The report is written in French or English. The section folds by its title; the **Warnings** and **Information** boxes filter the deviations shown. Checks: PE in each cabinet / board, conductor colours (PE green-yellow, N blue) when the model gives them, RCD in each board, designation letter per IEC 81346-2 (breaker `-Q`, terminal strip `-X`…), terminal numbering, red emergency stop, device data (rated current, curve, sensitivity, power, voltage, SIL / PL, Ex marking).
- **Outside the model**: what a 3D model cannot show is said (e.g. IEC 60909: short-circuit calculation to be done on the network). These EtapX checks are inspired by the standards and are not a certification.

## Generate the schematics from the twin

Once the functions are identified, their schematics can be drawn automatically. Every function linked to a **reference function** that has a schematic in EtapX Catalog (circuit-breaker feeder, UPS, transfer switch, HVAC unit feeder, lighting…) is drawn with that schematic.

Ask the assistant:

- "Generate the schematics of +TGBT-A": every function of that location;
- "Generate the schematics of =UPS1 =ATS1": these functions only;
- "Generate the schematics of every function of the twin".

What you get:

- **One proposal**, with a preview of the folios. Nothing is created before you click **Apply**; it is one revision, undone in one step.
- **Identical feeders** of one location are drawn together, 4 per folio.
- Every drawn device carries **its function (=) and its location (+)**; the folios' title block carries the location. The function is no longer "planned": it has its devices.
- The main device takes the **designation read on the 3D object** when it is free ("Disjoncteur Q11" → Q11).
- A generator set =GENn and its transfer switch =ATSn give **one** transfer-switch schematic.

Not drawn, with the reason: functions already drawn, **project-specific** functions (pick a reference function first) and those whose reference function has no schematic yet. Ratings, cross-sections and powers are default or indicative values, **to be checked**; you can give them in the request ("250 A feeders, 95 mm² cross-section").

## Generate the distribution diagram from the twin

Draw a switchboard's distribution diagram (single-line) **before** its wiring schematics. Ask the assistant "Generate the distribution diagram of +TGBT-A". You can add ratings: "Generate the distribution diagram of +TGBT-A, 1600 kVA, 250 A feeders".

The diagram is read from the twin:

- the **feeders** are the location's feeder functions (circuit-breaker, fuse or RCD feeders), with the designations of the 3D objects (Q11, Q12…);
- the **source** is the transformer of the same path ("Transformateur T1 (voie A)" for +TGBT-A).

It is one proposal, applied only when you click **Apply**. A diagram holds at most 24 feeders.

**Shared designations.** The wiring schematics generated afterwards reuse the distribution diagram's designations: Q11 on the single-line is Q11 on the wiring folio, the same device. The DRC checks that both agree (designation, manufacturer, reference, description).

## Functional tree

The **Tree** tab shows the project according to IEC 81346, read-only. It is a **view of the model**: it computes nothing, it reads the objects of the model and their relations. It holds every function and location of the project and its sub-projects, whatever their origin (schematic, digital twin, created, AI assistant), with:

- the **schematic's devices**: each project's schematic enters the model (one object per device, related to its function and location), without validation, and is written again whenever the schematic changes;
- the **validated 3D objects** ("By rules" / "Identify") of each digital mock-up: at validation, each object enters the model related as the interpretation attaches it — its function (=), its location (+) by the enclosing volume, the parent object, "Mounted on" or the tag rules, its support, its terminals for a terminal strip —; the locations are related to one another ("Included in"). Nothing enters the model before validation. Only the functions and locations that exist get their objects: a mere proposal of the analysis does not appear.

**Update the model** computes these attachments again for every object already validated in the hierarchy (useful for objects validated before this version); the tree's **Re-run the analysis** does the same. A relation removed from the model moves the object in the tree; a reset mock-up takes its objects out.

Three views, to choose from (the choice is kept in this browser):

- **By function (=)**: Function → Location → devices and 3D objects;
- **By location (+)**: Location → Function → devices and 3D objects. The objects of a location without a function are listed right under it;
- **Object list**: the table of the objects of the model (see above).

Other points:

- Each function or location shows its label, its origin and, when relevant, its sub-project. Beyond 30 items, **Show the N others** unfolds the rest.
- The categories filter by function or by location, depending on the hierarchy.
- A device without a function or location takes its folio's; otherwise it is filed under "(no function)" / "(no location)".
- The search filters by reference, function, code or 3D object name.
- Clicking a device opens EtapX Schematic on it; clicking a 3D object opens it in EtapX 3DInsight.
- The tab's count adds the devices and the 3D objects.
- **Terminal strip**: a terminal strip shows all its terminals / pieces ("N terminal(s) / piece(s)", unfoldable); they are not repeated on their own. Clicking the strip opens EtapX 3DInsight on **the whole strip**: all its terminals are highlighted in the scene and in the tree, and the view frames them together. Clicking a terminal shows it alone; choosing another object in 3DInsight lets the strip go.
- The electrical and mechanical objects (wires, terminal strips…) whose function or location does not exist yet are listed at the end, under **Objects not attached**: validate or create their location in the analysis to file them. A terminal strip made of several pieces, or deduced from its terminals, appears once, under its code, with its number of pieces or terminals. The tree reads every object of the model (the analysis window shows at most 3000 per kind).
- **Attaching a business object to its location** (rule of 13/11/2026): an electrical or mechanical object (terminal strip, wire, equipment…) is filed under the location **named in its tag** (first `+…` designation, read with the environment's rules: "=BORNIER_0VCC+ARMX/--1A__508" → `+ARMX`), provided that location **exists** in the project and is **at least "in progress"** in its lifecycle (category In progress, In review or Done; when locations follow no lifecycle, they have **no status** and nothing is attached to them). Otherwise nothing is blocked: the object is reported under **Objects not attached to a location**, grouped by reason — location with no status or not "in progress" yet (with its state and a **Change the status** link), location that does not exist, no location in the tag. An Electric or Mechanic rule also applies to a tag carrying a location designation, as soon as it recognises the tag without that designation ("+ARM491A01__64" alone stays the cabinet).
- The same rule applies to the **3D objects carrying a location code** ("+ARM491A01__64" under `+ARM`): until the location is at least "in progress", they are reported, not attached (remark of 13/11/2026).

### Status of a function or a location

Each function and location has a **status**: the state of its lifecycle (Admin › Lifecycles, or the "Apply this lifecycle to objects" section of a lifecycle's page). It is shown on the card, in the Inspector (**Status** row) and in the tree; a click opens the Promote / Demote menu (checks and comment of the transition, history). A function or location coming from the schematic or the twin and not recorded yet is recorded at its first status change. When no lifecycle is applied to the type, the chip says **No status** and a click offers to apply one.

In the tree, the **business objects of the twin** (equipment, terminal strips, terminals, cables, wires, connectors, rails, mounting plates, cable trays, accessories) also show their status when a lifecycle is applied to their kind; a click on the chip opens the same menu.
- Under each node, the items are **classified**: **Schematic devices**, **3D objects carrying the code** (for example the +ARM… cabinets), then the twin's objects by kind: **Equipment**, **Terminal strips**, **Connectors**, **Cables**, **Wires**, **Rails**, **Mounting plates**, **Cable trays / ducts**, **Accessories**, **Components**. Each group folds and shows its count (folded at first beyond 200). A wire or cable neither under nor inside a location is filed under the location named in its tag ("FIL_12_+ARMX/…_vers_+ARMY/…" → the first one, `+ARMX` read by the rules).

## AI assistant

The **etap AI assistant** tab of the right panel (or the button of the same name) shows the assistant. It is the same panel, conversation and settings as in EtapX Schematic.

- It knows the functions and locations of the project. For example: "Which functions and locations are there?" or "Which locations are not visible in the 3D scene?".
- It **proposes** creations, edits or deletions with reassignment, for example "Create the function =COOLING “Cooling”". Nothing changes until you click **Apply**.
- Without an LLM key, the offline mode understands simple requests: list, create, rename, delete. The word "function" must then be followed by an `=` code, so it is not mistaken for an EtapX Catalog function.
