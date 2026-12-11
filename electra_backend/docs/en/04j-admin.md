# EtapX Admin

EtapX Admin gathers the organisation's settings: **customer environments**, **users** and their **roles**, where **projects** are filed, the company **referentials**, the **AI assistant** and the **audit log**. Everything is stored in the application's database, shared by every user.

Personal preferences (theme, language, toolbar display) are not here: they stay in the **Settings** gear of the title bar.

## Opening EtapX Admin

Click the product name in the title bar (**EtapX Schematic ▾**) and choose **EtapX Admin**. The sections are on the left; the list of the section in the middle; the sheet of the chosen item on the right.

## No sign-in yet

The application has no sign-in yet (IdP / SSO): roles are **declared**, not enforced. Anyone can still open every module. The audit log records the identity entered in the title bar (avatar), which is not verified.

## Customer environments

One environment per customer, or for internal use, a demo, tests. Its settings apply to its projects:

| Setting | Values |
|---|---|
| Code | 2 to 32 characters, letters, digits, - or _ (e.g. `ACME-FR`); unique |
| Type | Customer, Internal, Demo, Test |
| Status | Active, Suspended, Archived |
| Default language | Français, English, Deutsch, Español, Italiano, 日本語, 中文 |
| Units | Metric (mm, mm²), Imperial (in, AWG) |
| Standards | IEC / EN, NFPA 79 / UL, IEC + NFPA |
| Designation | IEC 81346 (=, +, -), DIN 40719, Free |
| Data hosting | Europe, United States, Asia-Pacific, On premises |
| Contact, contact e-mail, notes | free text |
| Modules open | the EtapX modules offered to this customer (EtapX Admin always stays open) |
| AI assistant allowed | yes / no |

**+ New environment** opens an empty sheet; **Create** saves it. In the sheet of an existing environment, changes are only sent with **Save** (**Cancel** goes back to the saved version, Ctrl+Enter saves). The sheet also lists its members and projects.

- **Archive**: the environment can still be read but takes no new project.
- **Delete**: only when it is empty (no project, no member).

If two administrators change the same sheet at the same time, the second one to save is told: the sheet is reloaded with the other's version, nothing is overwritten.

Settings are saved and logged. Their use by the other modules (standards and DRC rules, units, modules open) comes in a next lot.

### Digital twin tag analysis

When the environment's **designation** is **free**, or the names of the objects of the 3D model (tags) do not follow the standard, the rules of **Governance › Rules › Model › Model update** (left menu) say how to read them. The page shows at the top the **environment** whose rules are edited (a list; the sheet of an environment gives the number of active rules and a link to this page), the rules in the middle and the test of the rules on the right; changes are sent with **Save** (Cancel goes back to the saved rules). EtapX Data Warehouse applies it in **Identify from the model** for the projects of this environment.

The rules are grouped by module: **Model** (EtapX Model: digital twin analysis) and **Manufacturing** (EtapX Manufacturing: no rules yet).

- **Read IEC 81346 designations in names**: `=A1` is a function, `+CAB1` a location. Untick it when `=` or `+` mean something else in your tags.
- **Then apply the built-in keywords**: pump, cabinet, room, lighting… after your rules. Untick it to recognise only what your rules describe.
- **Order in which a tag is read**: 1) if it can be read as **IEC 81346** (box ticked), the standard makes a first split into parts — `=FUNC+ARM15` gives the function part `=FUNC` and the location part `+ARM15`; 2) **each part then goes through the rules of its kind**: a location rule works on `+ARM15`, a function rule on `=FUNC`, and what the rule extracts becomes the code of the part — with the regular expression `(?<=\+)[^\d]+` (which drops the digits), you get the location `+ARM` and the function `=FUNC`. A regular expression sees the part with its sign (`+ARM15`); "starts with / ends with / contains" see it without (`ARM15`) and recognise the part as is. Without IEC parts, the rule works on the whole tag; 3) the keywords, when neither IEC nor a rule decided.
- **Rules by domain** — the same way of defining them in each, rules numbered per domain (S1, E1, M1…), each domain folds:
  - **System**: Location (+), Function (=), Object to ignore — applied to each IEC 81346 part of the tag (see the reading order above);
  - **Electric**: Equipment / device, Terminal strip, Cable, Wire, Connector — an electrical object is never a function nor a location; an equipment, a terminal strip, a connector are components of the function above them; a cable or a wire is left out with what it holds (cables recognised by default stay left out);
  - **Mechanic**: Rail, Mounting plate, Cable duct, Accessory — left out of the identification of functions and locations.
  - **Order of application, over the whole model**: 1) the **System** rules (and the IEC 81346 reading) first qualify the locations and the functions; 2) then the **Mechanic** (M1, M2…), **Accessory** (A1, A2…) and finally the **Electric** (E1, E2…) rules, last (rule of 14/11/2026: a cable duct is no longer taken by a broad “Equipment” rule), in the order of their numbers, on the objects not qualified yet: the first rule that matches qualifies the object, which the next rules no longer see; 3) what is left takes the default reading (keywords of the kinds with no rule). A tag with an IEC product part (`=FUNC+ARM16-X1`) is not qualified by System: it stays open to the Electric rules, its function and location kept as context. In IEC 81346, `-X1` / `-K3` is no longer part of the function or location code: `=PU1-K3` gives the function `=PU1`.
  - **`{Location(+)}` / `{Function(=)}` in a pattern** (Electric and Mechanic rules): the name of one of the locations / functions found in step 1 (their code, with or without its sign, or the name of their object). Example: "starts with `{Location(+)}`" → every object whose name starts with that of a location is an equipment. They can be written in any language of the interface (`{Localisation(+)}`, `{Ort(+)}`, `{+}`…), are stored language-free and shown again in each person's language; the `{Location}` / `{Function}` buttons of the rule insert them. In a regular expression they mean "one of these names". The justification gives the location that made the rule match.
  - **Digital Twin property** (Electric, Mechanic, Accessory rules): instead of the tag, the rule can read a property of the object in the GLB (glTF extras, dotted path, letter case ignored). Example: "the Digital Twin property `semantique.typeObjet` contains `Equipement`" → Electric › Equipment / device; the code of the object stays its tag. Models imported before this version are read again from their file. In the tester, type the properties after the tag: `P101 ; semantique.typeObjet=Equipement`.
  - **Several conditions** (Electric, Mechanic, Accessory rules): “+ Condition (AND / OR)” adds a condition, on the tag or on a Digital Twin property. AND comes before OR; the “(” / “)” lists of each condition add parentheses (a warning while they are not balanced). Example: `(property semantique.categorie contains $Terminal OR starts with X) AND contains :`. The code taken from the tag comes from the first condition; when it is not true, it is the whole tag.
  - **Description** (every rule, on the same principle as the Code): none, taken from the tag, or the value of a Digital Twin property (e.g. `semantique.descriptionMateriel`). It is shown under the reference on the tiles of EtapX Model, and becomes the description of an identified location / function.
  - **Code = Digital Twin property** (Electric, Mechanic, Accessory rules): “Code: Digital Twin property” + the path of the property (e.g. `semantique.repere`) → the code of the object is the value of that property; an object without it keeps its tag. The justification shows the value taken.
  - **Digital Twin properties first**: a tag read as a location / function by the System reading (IEC standard or a System rule), e.g. `+ARMB05-0-15__1262` read `+ARMB`, stays visible to the Electric / Mechanic / Accessory rules reading a Digital Twin property; its IEC reading is kept as context.
  - **Terminal strip of a terminal** (Terminal rules): the “Terminal strip” field is a regular expression on the tag of the terminal; the group `strip` (or the 1st group) gives its terminal strip. E.g. `\+ARM(?P<strip>[A-Z]\d+-\d+)-` on `+ARMB05-0-15__1262` → `B05-0`. “Identify from the model” then proposes the strip, once, with its terminals, when no object of the model is that strip.
  - **Terminal strip made of several objects**: the objects recognised as “Terminal strip” with the same code (e.g. code = property `semantique.groupeAssemblage` = `B05-0` on each of its pieces) make **one** terminal strip proposed, with the list of its objects. The “Terminal strip” field of a Terminal rule can also be a **Digital Twin property** (e.g. `semantique.groupeAssemblage`) instead of an expression on the tag.
  - “Identify from the model” also lists the electrical and mechanical objects recognised (nothing is created for them).
- In each domain, rules applied in order (↑ ↓ to sort them): the first one that matches wins. Each rule says:
  - **Recognise as**: a type of the domain (above); a former “Component” rule becomes Electric › Equipment;
  - **If the tag** starts with, ends with, contains (case-insensitive) or matches a **regular expression**;
  - **Code**: taken from the tag (the word carrying the pattern, or the named group `code` / the 1st group of a regular expression: `^F_(?P<code>[A-Z]+\d+)` gives `=PU101` for `F_PU101`) or generated (mnemonic + number);
  - for a function: a **mnemonic** (e.g. `PU`) and, optionally, the catalogue **reference function** to take;
  - a comment, quoted in the justification of the proposal, and a box to switch the rule off without deleting it.
- **Test the rules**: on typed tags (one per line) or on the 3D model of a project of the environment, with the rules shown, even unsaved. The table shows, for each tag, **one row for the location and one row for the function** found, each with its code and a small note icon; hovering it (or reaching it with the keyboard) shows the justification in a bubble: the IEC 81346 part, the rule applied (its pattern) and the code obtained, followed by the comment of the rule — e.g. "IEC 81346: part +ARM16 → rule 1 (regular expression “(?<=\+)[^\d]+”) → +ARM — cabinet type". Ignored tags, components and unrecognised tags keep a single row.

The rules are saved with the sheet (**Save**) and logged. A project without environment keeps the default reading.

- **Propose rules…** (top bar): from the model of a project **synchronised** with its other raw data (EtapX 3DInsight › Synchronise the raw data, e.g. a GLB and the SEE Electrical `.s3d` file). Choose the project; its objects are grouped by type (cabinet, cable channel, rail, plate, cable gland, terminal, device…) and one rule is proposed per type, with the number of objects it recognises and examples. The rules read the **synchronised properties**: `sync.type` (the type), `sync.tag` (the tag, which becomes the code), `sync.attr.Location`, `sync.attr.Equipment`…, and **H2 Mounted on** = `sync.mounted_on`. Nothing is saved: the rules ticked are added to the editor, to review then **Save** (or **Cancel**). A rule already there is not ticked. The synchronised wires get no rule (the identification sets the wires aside); their data (from / to, colour, gauge…) are shown in EtapX 3DInsight.

### Hierarchical location

Two rules, at the bottom of **Rules › Model › Model update**:

- **H1 Included in** (locations): a location is included in another one (room in a building, cabinet in a room). Read from a parent-type **Digital Twin property** (e.g. `semantique.parent`, giving the code or the name of the location that contains it) and / or, failing that, from the **tree of the 3D model** (the location above).
- **H2 Mounted on** (business objects and locations): what an object or a location is mounted on (device on a rail, rail on a plate, cabinet on a plinth). Read from a Digital Twin property (e.g. `semantique.support`, name or code of the support) and / or from the 3D tree (the parent element).
- In EtapX Model, the analysis shows **Included in** for each location and **Mounted on** for each object, with their origin (property, 3D tree, by hand). Each link can be **corrected by hand**: the choice is saved at once for the project and wins over the rules. A loop (A in B in A) is never kept.

### Equipotentials (Electric)

The **Electric › Equipotentials** block computes the equipotentials from the tags of the wires and cables of the model, as EtapX Schematic does on the schematic: wires that touch are one potential, and a potential never runs through a device (the two sides of a pole are two potentials).

- **Rules** (P1, P2… in their order; a kind with no rule keeps its default rule):
  - **Wire number**: the group `(?P<num>…)` of an expression (default: `FIL_1713…`, `W12…`);
  - **Ends**: an expression with `(?P<from>…)` and `(?P<to>…)` (device:terminal, optionally `+LOC/…`; default: `…_vers_…`, `…_to_…`);
  - **Bridge / shunt / comb**: recognises the object; its ends (groups from / to, else the Ends rules) are joined (default: PONT, SHUNT, JUMPER, PEIGNE);
  - **Potential name**: the name given to the potential of the wires recognised (PE, L1, +24V…).
- **Always**: two wires on the same terminal are one potential.
- **Options**: same wire number = same potential; feed-through terminal of a terminal strip (its two sides `X1:5.A` / `X1:5.B` = one potential; terminal strip = IEC letter X or an object classified as Terminal strip).
- **Name**: Name rule, else a name found in the tags (PE, PEN, N, L1, L2, L3, 0V, +24V…), else the most frequent wire number, else P001….
- **Issues** reported, never corrected: several wire numbers in one potential, a wire with less than two ends read, a device not found in the model, a protective earth joined to a phase / a neutral / a voltage.
- **Test the rules** shows the equipotentials found (potential, wires, terminals; icons: issues and justification — why the wires are together: same terminal, same number, bridge, feed-through terminal). “Identify from the model” returns them too. Nothing is written in the electrical model.

### Manufacturing operations

**Governance › Rules › Manufacturing › Manufacturing operations**: the operations the workshop carries out for the projects of an environment, in three columns (Mechanical, Electrical, Assembly). Choose the environment at the top (an environment's sheet also links to this page).

- As long as the environment has chosen nothing, it uses the **default operations** of the catalog (EtapX Catalog › Operations).
- **×** removes an operation from the environment; **↑ ↓** change the order within the trade.
- **+ Add from the catalog…** takes an operation of the catalog (default or of the organisation) not already taken.
- **+ Operation of this environment** adds an operation that exists for this environment only (✎ renames it).
- **Back to the default operations** drops the environment's own list.
- Changes are sent with **Save** and recorded in the audit log (Cancel goes back to the saved list). An operation deleted from the catalog disappears from the environments that used it.

## Users

One person = one e-mail address (unique), with **one role per environment**. **+ Add an environment** in the sheet adds an environment + role row. An account can be **disabled** (it stays in the log) or deleted.

Rule: an environment with active members keeps **at least one active administrator**. To remove the last administrator, name another one first.

The **Overview** shows your account, found by the e-mail of your identity (title bar); **Create my account** creates it when it does not exist.

## Projects

A project is filed in an environment from **EtapX Manage**, in its sheet: **Customer environment** field, with the box **Also apply to its sub-projects, at every level** (children, grandchildren…). The change is sent with **Save** and logged here, project by project. The Overview counts the projects filed; the sheet of an environment lists its own.

## Roles and rights

Roles are the organisation's own: the **Roles and rights** section shows the matrix of rights per module (**No access**, Read, Write, Administer, plus annotations); click a role to open its sheet.

- **+ New role**: an **ID** (technical identifier: a-z, digits, - or _, e.g. `wiring_tech`), a **Name**, typed in the current language of the interface (like the names of lifecycle states and transitions; the n/7 badge shows the languages already filled in, the others are optional and show the English, then the French name instead), a description and its rights — **Start from the rights of** copies those of an existing role, to adjust afterwards. Names are unique in each language.
- The **ID never changes** after creation: memberships and the log refer to it. The Name changes freely without impacting anything. For another ID, create another role.
- Role sheet: names, description and rights are changed then sent with **Save** (same as the other sheets, with the same protection against two simultaneous changes).
- **Delete**: only when the role is given to nobody.
- Five starting roles are created the first time: Administrator, Project lead, Engineer, Reviewer, Viewer. They can be renamed, changed or deleted like the others, except **Administrator**: system role, every right, always there (only its names and description change). It is the one counted by the rule "at least one active administrator".

Every creation, change or deletion of a role is in the audit log.

## Referentials

What the organisation's work is built on, counted: reference and user functions, parts, project templates, DRC rules (with the ruleset version) and libraries. Each referential is edited in its module: **Open EtapX Catalog**, **Open EtapX Manage**.

## AI assistant

The engine (automatic, Claude, LiteLLM, offline), the model, and whether a key or token is configured, never showing it. **Edit the assistant settings** opens the settings in the assistant panel of EtapX Schematic.

Today these settings are stored on the server, outside the database. For the cloud, keys will go to a secrets vault per environment.

## Audit log

Every change made in EtapX Admin: when, who, the action (created, changed, deleted, filed), the object, and the detail before → after. The filter at the top limits the log to environments, users, roles or projects. The log cannot be edited.
