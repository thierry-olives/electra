# EtapX Catalog

EtapX Catalog is the second module of the application, next to the EtapX Schematic schematic editor. It is the **function library**, shared by every project of the database:

- **reference functions**: the standard functions of an IEC electrical installation, with or without a schematic;
- **typical schematics** (your functions): variants, schematics saved from a selection, EtapX Catalog examples;
- the **equipment catalog**: manufacturers' equipment, by class, with its characteristics (see below).

The functional tree (IEC 81346) is in the [EtapX Model](04c-data-warehouse) module.

## Opening EtapX Catalog

Click the product name in the title bar (**EtapX Schematic ▾**), then choose **EtapX Catalog**. The toolbar and the editor give way to the catalog, and the title bar shows "Electrical function catalog, AI-assisted.". To go back to the editor, open the same menu and choose **EtapX Schematic**.

The module used last is reopened at the next start (stored in this browser).

The title bar stays available in both modules: **Documentation**, **Notifications**, **Settings** (gear) and **Identity**.

## The catalog screen

- **Functions panel** (on the left by default): three tabs — **Equipment** is described below —, **Functions** (the reference functions, supplied with EtapX, read-only) and **Typical schematics** (your variants, your schematics and the examples), with their counts; then the search, the **With a schematic only** box (**Functions** tab only: typical schematics all have a schematic), **All families** and the 12 families. Each family's count depends on the tab, on the **With a schematic only** box and on the search; a second click on a family deselects it. Opening a function (link, attached function…) shows its tab.
- The Functions panel is **dockable**, like the symbol palette of EtapX Schematic: drag its header to float it (a floating window, resizable by its corner) and drop it near the left or right edge of the catalog to dock it there; **double-click** the header or the **⧉** button: float / dock; **▾**: collapse / expand. Docked on the right, its handle widens it to the left. The layout is stored in this browser.
- **Centre**: the function cards and the creation button: **New function** in the Functions tab, **New typical schematic** in the Typical schematics tab (same choices: variant, from a selection, examples).
- **Right panel**: the sheet of the selected function, its parameters, the preview, the **target project** next to **Insert into the project** and, for your functions, the **Edit the function** section.

The library does not depend on the project: the **target project**, chosen in the sheet next to the **Insert into the project** button (by default the one open in the editor), is only used for insertion. If there is no project, create or import one first in EtapX Schematic.

## Reference functions

About 80 standard functions in 12 families: incoming supply and distribution, protection, earthing and bonding, motors and drives, lighting, socket outlets and dedicated circuits, heating-ventilation-air conditioning, machine and personal safety, control and signalling, automation-measurement-communication, backup supplies, energy and metering.

Each sheet gives the description, the **IEC 81346-2 class** of the main object (letter Q, K, F, M, T…, indicative), the **typical components** and the relevant **standards** (IEC 60364, IEC 60204-1, IEC 60947…).

Each card carries a badge:

- **Schematic available**: the function has a generator and a parameter form;
- **No schematic**: the function is listed for classification; you can attach your own schematic to it (see below).

| Function with a generated schematic | Family | Main parameters |
|---|---|---|
| Direct-on-line starter | Motors | power, voltage, number of feeders, control voltage, pilot lamp, function, layout |
| Reversing starter | Motors | power, voltage, number of feeders, control voltage, function, layout |
| Star-delta starter | Motors | power (4 to 55 kW), voltage, control voltage, delay, pilot lamp, function |
| Two-speed motor (Dahlander) | Motors | low / high speed power, voltage, control voltage, function |
| Variable-frequency drive | Motors | power, voltage, line contactor, control voltage, function |
| Single-phase motor | Motors | power (0.09 to 3 kW), function |
| Level-controlled pump | Motors | power, voltage, control voltage, pilot lamp, function |
| Main incomer | Incoming | rating, cross-section |
| Control transformer | Control | primary 400 / 230 V, secondary 230 / 24 VAC, rating (VA) |
| 24 VDC power supply | Control | current (A) |
| 230 V socket circuit | Sockets | number of sockets, rating, title |
| Three-phase socket | Sockets | rating, title |
| Lighting circuit | Lighting | number of lamps, title |
| Lighting by impulse relay | Lighting | number of buttons, number of lamps, title |
| Heating with thermostat | HVAC | number of heaters, power, title |
| Panel ventilation | HVAC | thermostat setpoint |
| Emergency stop | Safety | number of emergency stops, control voltage |
| Fault signalling | Control | control voltage |
| PLC digital inputs | Automation | channels, sensor type, title |
| PLC digital outputs | Automation | channels, load type, title |
| Solenoid valves | Automation | count, voltage (24 VDC / 230 VAC), title |

**Layout** (direct-on-line): *2 folios per motor*, or *grouped folios* (up to 4 motors on a shared power folio with a single supply, and one control folio).

The emergency stop is a principle schematic: the real safety function must be designed and validated (ISO 13849-1 / IEC 62061, IEC 60204-1), usually with a certified safety relay.

### Deducible from the digital twin

Every reference function carries the **Deducible from the twin** attribute: can the digital twin (the project's 3D model) tell that this function exists?

| Value | Meaning | Examples |
|---|---|---|
| **Yes** (12) | One object of the model is enough: the equipment or the terminals are visible. Power and rating are still to be given. | MV/LV transformer, UPS, HVAC unit, EV charger, luminaires, sockets |
| **Partial** (26) | The load is visible, not the way it is fed or controlled. | A pump, but not its starter (direct-on-line, star-delta, drive); luminaires, but not their control; a board, but not its incomer; emergency stop or light curtain only when the machine is detailed |
| **No** (40) | Content of a board or circuit invisible in a twin: it must come from an existing schematic, an imported list, the specification or a declaration. | Breaker feeders, RCDs, surge protection, earthing, control, automation, metering |

Each function card shows a **Yes / Partial / No** chip (hover it for the reason), the sheet gives the reason, and the **Twin: all / deducible / partial / not deducible** list, under the **With a schematic only** box, filters the functions. Variants inherit the attribute of their reference function. "Distribution diagram (single-line)" is rated **No**: it is a document, not a function of the installation.

This rating is an indicative engineering judgement, to be confirmed by your business experts.

## Typical schematics (my functions)

The **Typical schematics** tab gathers what you added to the library, for every project:

- **My variant**: a function with a generated schematic, saved with your name, family and default values;
- **My schematic**: a piece of schematic saved from a selection in EtapX Schematic;
- **EtapX Catalog**: 43 functions taken from example projects (incomers, supplies, emergency stops, PLC modules, home lighting, domestic boards, transfer switch, photovoltaics…). They are imported once, the first time the catalog opens; if you delete some, **New function › Import 'EtapX Catalog examples'** adds them back.

### Creating a function

- **Variant**: on a function with a generated schematic, set the parameters, then **Save as variant…**; give a name, a family and a description. Or **New function › Variant of a standard function**.
- **From a selection**: in EtapX Schematic, select the elements (rubber band or Ctrl+click), then **Save as function** in the Inspector. The wires and cross-references between the selected elements are kept, with the symbol definitions. Choose the family and, optionally, the **reference function** it implements: it then also appears in that function's sheet (**My functions attached**). A **View in EtapX Catalog** link shows in the status bar.
  - **Active function**: if a function is open in EtapX Catalog when you come back to EtapX Schematic, the tile shows it (→ name) and the dialog offers to **save under that function** (default): a standard function or a variant gets the schematic as an attached function (name, family and reference function prefilled); a typical schematic saved from a selection gets its **schematic replaced** (name, family and description unchanged). Pick **New function** for the free form. Closing the sheet in EtapX Catalog clears the active function.

### Editing or deleting

- **Edit the function** (in its sheet): name, family, reference function, IEC 81346-2 class, description, then **Save**.
- On a variant, **Save these values** replaces its defaults with the form's values.
- **Delete** removes the function from the library. Projects it was inserted into do not change.

Reference functions are read-only: their sheet carries the **Read-only** badge, and their **Parameters for insertion** are only used for the preview and the insertion. To keep values, save a variant.

## Equipment catalog (Equipment tab)

The third tab of the Functions panel, **Equipment**, is the catalog of **manufacturers' electrical equipment**: one record per manufacturer reference, shared by every project.

- **Classes** (left column): circuit breaker, motor circuit breaker, residual current device, switch-disconnector, fuse, contactor, relay, timer relay, overload relay, drive, soft starter, power supply, transformer, PLC / I/O module, push button and selector, pilot light, meter, surge protector, terminal block, socket / connector, cable, motor, sensor, enclosure, other. Each class carries its **IEC 81346-2** letter (indicative) and its **characteristics** (for a circuit breaker: rated current, poles, curve, breaking capacity, voltage, width in modules).
- **List**: manufacturer, reference, designation, class and main characteristics. The panel's search covers the reference, designation, description, EAN and characteristic values; **All manufacturers** filters by manufacturer.
- **Record** (right panel): every characteristic, EAN, ETIM / ECLASS classes, supplier, origin (manual entry or imported file) and the datasheet link; **Edit** and **Delete**.
- **New equipment**: manufacturer, reference, class (its characteristics then appear to be filled in), designation, description, other free characteristics (name, value, unit), EAN, supplier, ETIM / ECLASS classes, lifecycle (active / obsolete) and datasheet URL. A manufacturer + reference pair exists only once.

### Manufacturer articles of the symbol collection

**Import collection** reads the **manufacturer article** symbols of the symbol collection installed with the application: the project's `BDD/elements` folder (or the folder given by the `ELECTRA_QET_ELEMENTS` environment variable). The `10_electric/20_manufacturers_articles` folder (one sub-folder per manufacturer: Schneider Electric, Legrand, Hager, WAGO, WEG, Eaton, Phoenix Contact…) and the manufacturer libraries (WEG) are read; generic symbols are not products and are skipped.

For each symbol: the **manufacturer** (the symbol's "manufacturer" field, else the folder name; "SCHNEIDER" and "Schneider Electric" are merged), the **reference** (the symbol's "designation" field, else the reference read in the name), the **designation** (symbol name), the description and the comment (for instance the "2.5-4A" setting range of a GV2ME08). The class is proposed from the symbol's name, folder and type. A product drawn by several symbols (power part, auxiliary contacts) gives one item. Each item keeps the **path of its symbol** (shown in its record).

A preview comes before the import; importing again updates the references without duplicating them. These articles mostly carry an identification (manufacturer, reference, designation): detailed technical characteristics remain to be filled in. **Licence**: the symbols of this collection are under the **CC-BY 3.0** licence, which asks to credit their authors. Every imported item therefore carries the required licence notice, shown in its record (**Data source**). Importing again adds it to items imported earlier.

### Collecting the references already used in the projects

**Collect from the projects…** (tab toolbar, or the button of the empty catalog) gathers the manufacturer references already entered on the elements of **every project** (current revision), of your **functions** and of the **EtapX Catalog examples**: manufacturer, reference, designation, description, supplier, rated voltages and currents. The class is proposed from the designation, then from the element's comment and **symbol** (a circuit-breaker symbol gives "Circuit breaker", "GV2" a motor circuit breaker…): check it. A preview shows where each reference was found; **Import** adds them to the catalog (a reference already there is updated, never duplicated). A reference without a manufacturer is filed under "(fabricant non renseigné)".

### Importing manufacturer data

**Import…** reads a product-data file you downloaded from your manufacturer or distributor account:

| Format | What is read |
|---|---|
| CSV / text, Excel (.xlsx) | one row per product; the **column mapping** is proposed from the headers (manufacturer, reference, designation, EAN…) and can be changed; other columns become characteristics ("Current (A)" gives the unit A). For a workbook, the fullest sheet is read (selectable). |
| BMEcat XML (1.2 and 2005) | manufacturer, reference, descriptions, EAN, supplier reference, ETIM or ECLASS class and features, datasheet |
| ETIM xChange (JSON) | reference, GTIN, descriptions (French when available), ETIM class and features. Read tolerantly: to be checked against your suppliers' real files. |

A **preview** is always shown before the import: detected format, number of rows, new references, updates and rejected rows, and the first rows. **Import** adds the new references and updates the known ones (same manufacturer + reference): fields present in the file replace the old ones, characteristics are merged. When the file gives no class, one is **proposed** from the designation; a class chosen by hand is never replaced by a proposed one.

ETIM and BMEcat files name the characteristics with **codes** (EF…, EC…, EV…). **Import a label dictionary** (CSV: code ; label), for instance an export of the ETIM model, to show their names.

**What can be obtained from manufacturers.** The major manufacturers (Schneider Electric, Siemens, ABB, Legrand, Hager, Phoenix Contact, WAGO, Eaton…) publish their product data in standard exchange formats (ETIM, BMEcat, ECLASS, FAB-DIS in France), but mostly through **partner portals, distributor accounts or contracted data platforms**; terms of use vary and often restrict reuse. EtapX therefore downloads nothing automatically and does not scrape manufacturers' sites: you import the files obtained with your own account. The **ETIM** classification model is freely downloadable (ODC-BY licence, attribution required); **ECLASS** is under a paid licence. Have your legal department check the reuse terms of each source.

### Assigning equipment to an element (EtapX Schematic)

In an element's Inspector, the **Equipment** section shows the equipment assigned (manufacturer, reference, designation; "Catalog equipment" when it comes from the catalog). **Choose from the catalog…** opens the search (text and class); **Assign** writes on the element the manufacturer, manufacturer reference, designation, description, supplier, category and, when the catalog knows them, the rated voltage and current — in one revision, undoable. The project's bill of materials uses this information.

## Manufacturing operations (Operations tab)

What the workshop does to build a cabinet, classified by trade: **Mechanical** (enclosure, mounting plate, rails, ducts, busbars, ventilation), **Electrical** (wire preparation, crimping, power and control wiring, connections, marking, tests) and **Assembly** (kit, device and terminal strip mounting, labelling, final inspection, documentation, shipping).

- **Default operations**: about thirty operations shipped with EtapX, so you do not start from scratch. They are read-only; **Create an operation from this one** makes an editable copy. The tests listed (insulation, dielectric test…) are the usual verifications; their exact content belongs to the applicable standard (IEC 61439-1 for assemblies).
- **Operations of the organisation**: **New operation** (name, trade, description). In the sheet, **Edit** changes the name, trade or description; **Delete** removes it from the catalog after confirmation. The environments that used it no longer show it; the message names them.
- The left panel filters by trade; the search looks in the name and description.

Each customer environment then chooses its operations in **EtapX Admin › Rules › Manufacturing › Manufacturing operations** (link at the bottom of the sheet).

## Preview and insertion of a function

1. Click a card: the right panel shows its sheet and, for a function with a schematic, its **Preview**: the folios it would produce, generated without changing the target project (click to enlarge), with the summary and sizing notes.
2. Set the **parameters**: the preview updates automatically (**Defaults** resets them).
3. **Insert into the project** adds the function to the target project as one revision, after a DRC check. If the DRC finds errors, nothing is inserted and the errors are shown; warnings are reported after insertion.
4. **Open in EtapX Schematic** goes back to the editor on the first new folio.

Designations (Q, KM, F, M…) continue from those already used in the project. A saved schematic is placed on a new folio, at its original positions; a designation already in use gets the next free one.

## Traceability and undo

An inserted function goes through the same path as any other change: structured command, DRC check, then revision. It shows in the editor's **History** and is undone like any change.

Sizing values (ratings, cross-sections, settings) are indicative and must be checked by the engineer.

## Theme, language and preferences

The **Settings** gear in the title bar opens the preferences in both modules:

- **Theme**: Light, Dark or etap branding; the catalog follows the theme.
- **Language**: French, English, German, Spanish, Italian, Japanese, Chinese; the catalog follows the language (texts not translated yet show in English).

Toolbar display, junction style and panel reset only concern the editor: these settings are hidden in EtapX Catalog.

## With the AI assistant

The editor's AI assistant can generate the same standard circuits from a plain-language request, for example: "Add a star-delta starter for a 22 kW fan". See [AI assistant](05-ai-assistant).
