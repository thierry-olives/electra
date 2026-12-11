# Object lifecycles

A **lifecycle** is a series of **states** and the **transitions** allowed between them (promote ▲ / demote ▼). It is edited in **EtapX Admin → Lifecycles** (list, assignments, “Open the editor” button) and **assigned to an object type**: projects and sub-projects, tasks, milestones, deliverables, versions, annotations, catalog parts, library functions, functions / installations (=), locations (+), 3D models, folios.

## What the assignment changes

- The type's status **is** the lifecycle state: it is no longer changed through the Status menu but by **Promote / Demote**.
- Each state has a **category** (New, In progress, In review, Done, Cancelled): the original status follows (a “Done” project is Delivered, a task Done…); counters, late flags and filters keep working.
- On assignment, each object's state is derived from its current status. Removing the lifecycle gives the type its own status back.

## Editor

- Lifecycle list (New, Duplicate, Delete), name, description, **diagram** (promotions in blue, demotions in orange, dashed = checks or comment).
- The editor is a **movable** window (by its title bar).
- **Label language**: the interface language (title bar menu). Name, description and the labels of states and transitions are entered in each of the 7 languages (fr, en, de, es, it, ja, zh) by switching the interface language; the Languages column shows how many are filled in. A language without a label shows the default label (French, else the first one entered). The five provided lifecycles are translated. Chips, menus, history and the editor follow the interface language.
- **Editable diagram**: drag a state to move it; drag a relation's handle (dot) to bend it; double-click the handle: default shape; **Automatic layout** puts the states back in a row. Positions and bends are saved with the lifecycle. **Selection**: clicking a state or a relation in the diagram selects its row in the table (highlighted, scrolled to, label ready to type); clicking a table row highlights it in the diagram.
- **States**: **ID** (letters, digits, _ . -; suggested from the label for a new state), label, color, category, initial, final, **locked** (object read-only in that state; it can still be moved), order. Changing a state's ID: the objects in that state and their history follow.
- **Transitions**: **ID** (empty = automatic `t_<from>__<to>`, which follows the state IDs), from, to, direction, label, comment required, **checks**: no open annotation, every task done, milestones reached, deliverables approved, at least one version, no DRC error, sub-projects final, assignee / due date / revision set, part complete. “Standard transitions” creates promotions and demotions between successive states.
- **Assignment to object types**: one lifecycle per type. It is done in the **Assignment to object types** tab, or right on a lifecycle's page: the **Apply this lifecycle to objects** section lists the types (**Business objects**: parts, library functions, functions / installations, locations, 3D models, folios; **Project management**; **Annotations**) with the lifecycle each one follows; ticking a type makes it follow this lifecycle (after confirmation, it leaves its current one), unticking it gives it its own status back. The list of lifecycles shows the types using each.

Five lifecycles are provided: Project — standard, Task — simple, Document — approval, Business object — validation, Annotation — review.

## Use

- **Project sheet**: a State band with the transition buttons (greyed with the reason when a check fails), history (who, when, comment).
- **Lists** (projects, tasks, milestones, deliverables, versions): the state chip; a click opens the Promote / Demote menu.
- **Annotations, parts, functions, locations, 3D models, folios**: a State band above the object's annotations.
- **EtapX Model**: the status of functions and locations on their cards, in the Inspector and in the tree (click → Promote / Demote).
- **Business objects of the digital twin** (13/11/2026): the kinds of the tag rules — equipment, terminal strips, terminals, cables, wires, connectors (Electric), rails, mounting plates, cable trays (Mechanic), accessories — can follow a lifecycle (group "Digital twin business objects" on a lifecycle's page). Each object then has its own status, shown and changed in the EtapX Model tree. Reference: `object:<3D model>/<kind>/<name>`; an object is known by its name in the model, so its status does not follow a model re-imported under another id.
- **AI assistant**: `get_lifecycles`, `get_object_lifecycle`, `propose_lifecycle_changes` (create / change / assign a lifecycle, promote / demote an object): nothing is applied without your approval; a blocked transition is explained by its checks.
- **API**: `GET|POST /lifecycles`, `GET|POST|DELETE /lifecycles/{id}`, `POST /lifecycles/assign`, `POST /lifecycles/states`, `GET /lifecycles/objects/{ref}`, `POST /lifecycles/objects/{ref}/transition`.
