# EtapX 3DInsight

EtapX 3DInsight is the **3D layout analysis** module. It is meant for the automatic identification of industrial equipment, AI-assisted. It comes in addition to EtapX Schematic, EtapX Catalog and EtapX Model.

Open it from the product name in the title bar (**EtapX Schematic ▾ › EtapX 3DInsight**). The title bar and its menus stay; the toolbar and the editor give way to the 3D view.

## Importing a GLB model

The module reads models in **GLB** format (glTF 2.0 binary, `.glb` extension), exported by most CAD and digital-mock-up software.

- Click **Import a GLB…** and choose the file, or **drag and drop** the `.glb` file onto the module.
- The file is kept in the database, with a summary (tree, dimensions, triangle count).
- If a project is chosen in the **Project** list (top left), the imported model is associated with it (see below).
- Maximum size: 200 MB. Only `.glb` files are accepted; a file that is not a valid glTF 2.0 binary is refused with a message.

The left column lists the imported models: click a model to open it; **✎** renames it, **×** deletes it (after confirmation). The last model opened is reopened the next time you come to the module.

## Associating a model with an EtapX Schematic project

A model can be associated with **one project** of EtapX Schematic: the 3D layout of an installation goes with its schematics.

- **Project list** (left column): **All projects**, one project, or **No project**. When you come from EtapX Schematic, it is set to the project open in the editor; the model list then only shows that project's models. If there are none, the number of models in other projects is shown.
- **Import a GLB…** associates the new model with the project chosen in the list (none with **All projects** or **No project**).
- **Associated project** (right panel, Model section): choose another project to move the model, or **None** to detach it. With **All projects**, each model shows its project's name.
- **Open in EtapX Schematic** opens the associated project in the editor. Going back to EtapX Schematic through the module switcher also opens the project of the model shown.

A model associated with a project moved to the recycle bin stays associated (flagged "recycle bin"); if the project is deleted permanently, the model is kept, without a project.

## The 3D view

| Action | Mouse |
|---|---|
| Orbit around the model | drag (left button) |
| Pan | drag with the right button, or Shift + drag |
| Zoom | wheel |
| Select an object | click |
| Frame an object | double-click the object (on empty space: the whole model) |

**Fit all** frames the whole model; **Grid** shows or hides the floor grid (at the model's lowest point). The selected object is highlighted in orange, with all its sub-objects.

Units are glTF's: the **metre**, **Y up**.

## Walking inside the model

The **Walk** button (top of the view, or the **V** key) switches to a visit at eye height: you are placed where the orbit was looking, on the model's floor, eyes at **1.70 m**, looking straight ahead. **Orbit** (or **V**, or **Esc**) goes back to turning around the model, around what you were looking at.

| Action | Keyboard / mouse |
|---|---|
| Forward / back | W or Z, ↑ / S, ↓ (physical keys: WASD on a QWERTY keyboard, ZQSD on an AZERTY one) |
| Sideways | A or Q, ← / D, → |
| Up / down | R, Page Up / F, Page Down |
| Faster (× 3) | Shift, at the same time |
| Look around | drag (left button) |
| Step aside / up or down | drag with the right button |
| One step forward / back | wheel |
| Go to a point | double-click: on a floor, you stand there (eyes at 1.70 m); on a wall or an object, you stop 1 m before it |
| Select an object | click |

The **speed** (0.5 to 12 m/s, 1.4 m/s by default: walking pace) is set in the list next to the buttons. There is no collision: you can go through walls (to walk on the floors and be stopped by walls, use the **Character**, below).

Camera moves are **animated**: framing an object, fit all, switching to walk, going to a point, viewpoints (they are instant if the system asks for reduced motion).

## Walking around with a character

The **Character** button (or the **P** key) places a character in the scene: a message asks you to **click a floor** of the model (or the grid around it); it stands there, facing the camera's direction, and you see through its eyes, **1.70 m** above the floor. **Esc** cancels.

Unlike the free walk, the character is the reference of the movement:

- it **walks on the model's floors**: it climbs steps up to 40 cm, follows stairs and ramps, and **falls** when it walks off the edge of a platform;
- it is **stopped by walls and objects** (knees, hips, chest, head) and slides along them;
- **1st person** (through its eyes) or **3rd person** (from behind; the camera comes closer when a wall is between them): button next to the modes, or the **C** key;
- the **Eyes** list sets the eye height (1.50 to 1.90 m, 1.70 m by default, remembered on this computer); the character's size follows.

| Action | Keyboard / mouse |
|---|---|
| Forward / back | W or Z, ↑ / S, ↓ |
| Turn (the character pivots, it always walks straight ahead) | A or Q, ← / D, → |
| Run (× 2.5) | Shift, at the same time |
| Look up / down | R / F (or Page Up / Page Down); laser hidden: also drag |
| Go to a point | laser hidden, or Ctrl held: double-click a floor — the character is put there at once |
| Camera distance (3rd person) | wheel; in 1st person, laser hidden: one step |
| Place the character again | **P**, or **Character** when already with it |

In **Orbit**, the character stays visible in the scene (with a blue ring and an arrow on the floor showing its direction); **Character** brings the camera back to it. **Walk** starts from its eyes. A viewpoint saved from the character replays as a walk view from the same eye. The character is not saved with the model: it goes away when another model is opened.

### Looking at, touching an object: label, schematic set, detailed model

As soon as the character **looks at an object less than 6 m away** (1st person: where you look, or a little lower; 3rd person: straight ahead of it), the object is **selected** (highlighted in orange, details in the right panel) and a **label** shows its name, its path in the tree and the available shortcuts (dashed border while it is at a distance). When it comes against the object, within arm's reach, it **raises its right hand** towards it.

| Shortcut | Action |
|---|---|
| **L**, middle click or Enter | opens the **electrical schematic set** of the associated project |
| **G** | opens the **detailed 3D model of the object** (e.g. the EPLAN export of a cabinet of the layout) |
| **Backspace** (⌫) or the **← model** button | goes back to the previous model, the character where it was |

The label's lines can be clicked too.

*(Screen switched off for now: L and G open the folio viewer and the model directly.)* **The character's screen**: in character mode, **L** (schematic set) and **G** (object's model) no longer open the viewer directly: a **large screen** (TV or projection screen) appears in the scene, ahead of the character, slightly to its right and up, facing it. It shows:
- for **L**: the folio of the associated project's schematic set. To change folio: the **round arrows ◀ ▶** on the sides of the screen or the **◀ ▶** buttons of its bar (click), the **wheel** over the screen, or the **N** / **B** keys;
- for **G**: the detailed 3D model of the object, turning slowly.

**A click elsewhere on the screen** opens the viewer as before: the folio viewer (on the folio shown), or the model itself (**←** button to come back). With the pointer on the screen, its frame turns blue and the laser stops on it. **Esc** closes the screen; a new L or G replaces it. The screen stays in place while the character moves.

**Field of view** (on by default, remembered on this computer):
- a **red laser** goes from the character (beside its head, or just under your eyes in 1st person) to the object looked at, with an impact dot; when no object is looked at within 6 m, it is faint and 6 m long;
- the **area seen** is drawn on the floor in translucent blue: 60° wide (30° each side), 6 m deep, cut by walls;
- the **names of the other objects seen** in that area (up to 8, the nearest) show as small tags; the object the laser points at keeps the large label with the shortcuts.

**Keyboard for the character, mouse for the laser**: the arrows / WASD are kept for moving the character, the **mouse** for the laser. Laser shown, the laser goes from the character's eyes to the point under the pointer (an object in between stops the beam) and follows the pointer while walking; dragging does not turn the character; a click selects the object. **Ctrl** held: the mouse acts on the **scene** instead of the laser (which stays where it was) — drag to turn the character and look up / down, double-click to put it at a point at once, wheel for a step forward / back (1st or 3rd person); the cursor becomes a hand. Ctrl released: the mouse directs the laser again. The laser reaches 15 m; the object aimed at gets the large label (L: schematic set, G: model). Pointer outside the view: the laser goes back to the line of sight.

**Laser hidden** (key **X**): the mouse then moves the character — drag to turn it and look up / down, double-click to put it at a point at once, wheel for a step (1st person); the label goes back to the object looked at.

**Show / hide the laser**: key **X**. **Laser width**: the **Laser width** list (1, 3, 8, 16 or 30 mm, remembered on this computer) or the **+** / **−** keys; far away, the beam stays at least one pixel wide so that it remains visible. **Shift + X** (or the **🔦 Field of view** button) shows or hides the floor area and the small tags.

**Schematic set**: the viewer shows every folio of the **schematic project associated with the model** (right panel, "Associated project"), in order:

- folio list on the left; **◀ ▶** or the arrow keys to go from one folio to the next;
- wheel to zoom into the folio; once zoomed in, **drag with the right button (or the pressed wheel)** to move it — the left button does not move it; double-click or **Fit** to see it whole again;
- the window is **moved** by dragging its title bar and **resized** from its bottom-right corner (position and size remembered on this computer); **⛶** or a double-click on its bar switches it to full size and back;
- **Print / PDF** lays out every folio (A3 landscape, one per page): choose "Save as PDF" in the print window to get the PDF of the set;
- **Esc** or **×** closes the viewer.

If the model is not associated with a project, or is associated with a project without schematics, the viewer says so and shows no folio.

**Detailed model**: an object is linked to another model of the base
- **automatically** when a model has the same name as the object or one of its parents (e.g. object "Cabinet_MDB" ↔ model "Cabinet MDB.glb");
- otherwise **manually**: **G** on an object that is not linked opens the list of the base's models (with search); pick one, the link is saved with the model (shared) and the detailed model opens. To change or remove a link: **Shift + G** opens that list again (**Unlink** button).

Saving links with the model needs an up-to-date (restarted) EtapX server; otherwise the link is kept on this computer only, and a message says so.

### Going to an object or a location

The **📍 Go to…** field of the toolbar (model open) takes the **name of an object** of the model (suggestions while typing) or the **reference of a location** of EtapX Model linked to this model (+TO, =A1…, or its label):
- **Enter** (or 📍): the character is **placed in front** of the object, on its nearest side, on the floor, facing it and looking at it (character mode is turned on if needed);
- **Shift+Enter** (or 🚶): the character **walks there**. A path is found on the floor at its level, around the obstacles, then followed with the usual collisions; on arrival it turns to the object. A movement key stops the walk. Without a walking path (another level, too far, passage too narrow), it is placed directly.

The same actions are offered for the **selected object** (click in the view or in the tree): **📍 Place in front** and **🚶 Walk there** buttons in the right panel. To go to any point of the floor: double-click (laser hidden, or Ctrl held).

### Vertical axis and units of the file

glTF specifies **Y up** and the **metre**, but many files do not follow it: **Z-up** exports (trimesh, some CAD software) or **millimetres** (cabinets and machines exported from CAD). A wrongly oriented model lies on its side (the grid is vertical) and the character cannot be placed on it; a model in millimetres looks 1000 times too big, and the character is tiny in it.

The viewer **detects** the vertical axis (from a camera of the file, else from the orientation of the horizontal surfaces) and the units (a model taller than 100 units is taken as millimetres). The result is shown at the top of the right panel, lists **Vertical axis** (Auto, Y, Z) and **Units** (Auto, m, cm, mm, inch, foot): if the detection is wrong, pick the right value and the model is reloaded. The choice is remembered per model on this computer. Dimensions and positions are then shown in metres, in the corrected frame. Viewpoints saved before a change of frame no longer match and must be saved again.

## Hiding objects, isolate, X-ray

- **Hide**: the eye 👁 at the start of each tree row hides the object and everything it contains (a building, a false ceiling, a cabinet…); hidden rows are greyed and struck through, another click on the eye shows them again. **🙈 Hide** in the selected object (key **H**) does the same. **Show all** (under the tree filter, or in the banner at the top left of the view, or **Shift+H**) shows everything again. A hidden object no longer stops the character, clicks or the laser either. Hidden objects are remembered per model on this computer; the GLB file is never changed.
- **◎ Isolate** (key **I**): only the selected object stays shown.
- **🩻 X-ray** (key **J**): the rest of the model becomes transparent and grey, the selected object stays in colour — a wire can be followed through cabinets, cable trays and walls.
- Isolate and X-ray follow the selection; a banner at the top left of the view says so, **×** or **Esc** goes back to the normal view.
- **🔀 From / to ends** switches to X-ray while its views are open, to see the wire's route from end to end.

## Schematic and non-schematic projects

A model can be associated with any project: the **Associated project** list (and the project filter) groups them into **Schematic projects (EtapX Schematic)** and **Non-schematic projects** (EtapX Manage follow-up projects). For a non-schematic project, **Open in EtapX Schematic** is not offered: it has no schematic.

## Models of a project and its sub-projects

As in EtapX Model, choosing a project in the **Project** filter shows its models **and those of its sub-projects** (at any depth). When there are several, the central screen switches to **All models**: one zone per project, in tree order (the project, then its sub-projects indented and marked **Sub-project**), and in each zone one card per model with its preview.

- **Choosing another project** in the filter changes the models shown.
- **Clicking a model** opens it and **makes its project the active one**: the filter moves to that project, and the AI assistant and the annotations work on it.
- The **All models** button (under **Import a GLB…**, when the list holds at least two models) shows or closes the zones; × goes back to the open model.

The previews are drawn in the browser when the zones open, then kept for the session.

## Cameras stored in the GLB

When the file contains cameras (glTF `cameras`, set by the exporting software: presentation view, top view…), the model opens on **the first camera**: same position, same direction and same vertical field of view. All the cameras are listed under **Model cameras** (📷); a click brings the view back to one. An orthographic camera (top, front view…) is rendered in perspective with an equivalent framing. A camera's sideways tilt (roll) is not reproduced: the view keeps the vertical. A saved viewpoint (**+ View**) also keeps the field of view. With no camera in the file, the model opens on the overall view, as before.

## Viewpoints and guided tour

The **Viewpoints** section of the right panel keeps views of the model, saved with it (shared by every user of the database):

- **+ View** saves the current camera (orbit or walk) under a name;
- a click on a viewpoint takes the camera there, smoothly, in the right mode;
- **↑ / ↓** reorder, **✎** renames, **×** deletes;
- **▶ Guided tour** goes through the viewpoints in order (animated move then a 1.5 s pause on each); **Stop**, a click in the view or a movement key interrupts it.

## Animations contained in the file

If the GLB contains animations (a door opening, a conveyor, a turning machine…), a bar appears at the bottom of the view:

- the list picks one animation, or **All animations** together;
- **▶ / ⏸** plays or pauses, the slider sets the animation at a given time; **Loop** restarts it at the end;
- animated objects stay selectable where they are at that moment.

Object moves, rotations and scaling are played (linear, step and cubic-spline interpolation). Deformations (skeletons, morphing) are not played. With no animation played, the model is in its rest pose.

## The right panel

- **Model**: associated project, file, size, overall dimensions (W × H × D), number of nodes, meshes, triangles, materials, animations and the software that created it.
- **Viewpoints**: see above.
- **Tree**: the objects (nodes) of the file with their name and triangle count; an unnamed node takes its mesh's name. **Filter objects…** keeps the objects whose name contains the text, with their parents; the objects found are in bold. **Enter** locates the first object found.
- **Locating an object**: a click in the tree selects the object and locates it in the 3D view: the camera frames it (orbit view, with some context around), it **blinks** in yellow for a few seconds and a **pulsing marker with its name** rings it, visible even when it is hidden behind other objects. The **🎯 Zoom on the chosen object** box (under the filter) turns the framing off: the object only blinks. In Visit or Character mode the camera does not move: the object blinks and the marker shows it. The **🎯 Locate** button of the selected object does the same again; double-click = tight framing.
- **From / to ends of a cable**: with a cable, a wire or a cable tray selected, the **🔀 From / to ends** button of the selected object opens two views on the right of the scene, each zoomed closely on the connection point of one end (the tip of the wire, seen from the side with nothing in front), while the main view frames the whole route (markers **From** in green and **To** in red). Each view names the equipment closest to its end (“near “TGBT cabinet A””). In a view: wheel = zoom, drag = turn around the end, double-click = re-centre. **⇄** swaps from and to, **×** closes both views. The ends are the two points farthest apart **along the cable** (not in a straight line): a cable that goes up to a tray, runs along it and comes back down near where it started is handled; separate pieces of one object are joined. The title gives the approximate length along the cable. If an end is wrong, **📍** in its view then a click on the right point in the main view corrects it. The from → to direction is a guess, swap it if needed.
- **Selected object**: name, path in the tree, dimensions and centre (x, y, z in metres), triangles and materials. The **In the model** section says what the model (EtapX Model) knows of the object: its type, its relations (part of the function, located in the location, mounted on, connects — and the other way round: includes, contains, carries, connected by; a click on an object of the mock-up selects it), its project of origin and its history. A click on a piece of an object (one of its meshes) shows the object of the model it belongs to (**Object of the model** row). In blue, the objects of the mock-up (a click selects them); in black, those with no node in it (function, location, another mock-up, schematic device). An object not validated ("By rules" / "Identify") or of a reset mock-up is not in it.

Each chapter (**Model**, **Viewpoints**, **Model cameras**, **Tree**, **Selected object**, **Annotations**) folds or unfolds with a click on its title; the browser remembers the choice.

## Current limits

- **Automatic equipment identification** (AI) is not available yet: the tree and the names come from the file.
- **Textures** are not displayed: each object takes its material's base colour.
- **Compressed** geometry (Draco, meshopt) cannot be displayed: the panel says so. Re-export the model without compression.
- Only triangles are drawn (not lines or points); transparency is not rendered.
- The 3D view needs a browser with **WebGL2** (recent browsers).
