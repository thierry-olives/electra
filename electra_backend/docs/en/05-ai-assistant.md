# The AI assistant

The **AI assistant** tab lets you describe what you want in plain language.

## What it can do

- Create a project, add folios.
- Draw standard circuits: direct-on-line motor starter, reversing starter, 24 VDC power supply, lighting. Several starters can be grouped on one folio.
- Branch a terminal onto the middle of a wire ("connect Q1 terminal 2 to wire 102"): the junction is created and the wire split.
- Move an element's reference or show another of its informations ("move K1's reference 20 to the left", "show KM1's function").
- Merge folios, rename a reference, run the DRC.
- Answer questions about the project: "how many contactors?", "unconnected terminals", "bill of materials".
- In EtapX Manage (the project sheet's **✦ AI assistant** button): follow progress, analyse a project document and propose the sheet, milestones, tasks and deliverables (see [EtapX Manage](04e-manage)).
- **Answer your questions about using EtapX Schematic from this documentation.** The answer cites the pages it used; click a source to open it.

## Proposals and approval

The assistant never changes the data directly. Circuit generation, deletions and bulk edits come back as a **proposal** with a preview of the folios. You click **Apply** or **Reject**. Everything can still be undone from the History.

Proposed sizing values (ratings, thermal settings, cross-sections) are **indicative**: an engineer must check them.

## Assistant engine

The assistant's **Settings** button selects the engine:

- **Claude (Anthropic API)**: understands free-form requests in any language and reads attachments. Needs an API key.
- **Offline (rules)**: no network or key needed; understands a set of French phrasings. It also answers documentation questions.

The API key is stored on the computer (encrypted for your Windows account when possible) and is never sent back to the browser or written into projects.

## Attachments

You can attach schematic images, PDFs, CSV, Excel or Word files, and `.qet` projects. Their content is treated as data, never as instructions. An attached `.qet` project can be opened as a new project.
