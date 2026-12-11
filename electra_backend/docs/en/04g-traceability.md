# EtapX Trace

EtapX Trace carries the digital thread of a project, from design to maintenance. This first version covers two uses: **sealing a version** of a schematic and **verifying** that a document or a fingerprint matches a sealed version. Not to be confused with publishing the model, which will come later. The module reads the schematic and never changes it: corrections are made in EtapX Schematic.

## Fingerprints and sealed revisions

Every change committed in EtapX Schematic creates a revision. Every committed revision is **sealed**: EtapX Schematic computes a fingerprint (SHA-256) of its electrical content, its layout, the change made and the rule check. The seal includes the fingerprint of the previous revision, so the revisions form a chain: changing an old revision breaks every link after it, and the check detects it.

- **Electrical content**: devices, labels, terminals, wires and their numbers. Moving a symbol does not change it.
- **Layout**: symbol positions and wire routes.
- The short fingerprint (12 characters, e.g. `41ab0c9e7d11`) is the one shown in the interface and printed on documents.

Revisions created before fingerprints were introduced are sealed afterwards and marked **backfilled**. Their fingerprint proves the state at the backfill date, not at their original date.

The validator and the author of the changes do not appear in clear in the seal: they appear under a pseudonym. The text of the requests made to the assistant appears only as a cryptographic commitment.

## Opening EtapX Trace

Click the product name in the title bar (**EtapX Schematic ▾**) and choose **EtapX Trace**.

- **Left column**: the **project**, the two views (**Versions** and **Verify**) and the list of the project's sealed schematic versions.
- **Centre**: the chosen view.
- **Inspector** on the right: the details of the selected version.

## Sealed schematic versions

A version freezes a revision of the schematic under a name, for example `ARM-001-V1`:

- **Object**: the code of the delivered assembly (cabinet, switchboard), for example `ARM-001`;
- **Version**: `V1`, `V2`… (the next one is suggested).

The totals at the top show the number of versions and revisions, the latest version and the **integrity** status of the chain. **Full check** recomputes the fingerprints of every revision of the project from its content.

Below the versions, the **committed revisions** table gives, for each one, its date, the change made, its short fingerprint and, if it was sealed, the name of its version.

### Sealing a schematic version

1. Click **Seal a schematic version**, or **Seal** next to a revision.
2. Enter the object, the version, the revision (the current revision by default), your name as validator and, if needed, a comment.
3. Click **Preview**. EtapX Trace checks the whole chain of the revision, runs the full rule check and generates the reference documents.
4. If everything is correct, click **Seal**.

Sealing is refused if the chain is altered or if the rule check finds an error: correct the schematic in EtapX Schematic, then seal the new revision. A sealed version can no longer be changed nor deleted. The same version cannot be sealed twice.

### Reference documents

Each version lists its reference documents: the project file and one SVG per folio. They are regenerated from the sealed revision and are byte-for-byte identical to the ones at sealing. Their fingerprint is recorded in the version. **Download** provides the document. If the revision or the generator has changed since, the download is refused rather than delivering a different document.

### Inspector

For the selected version:

- **Checks**: version fingerprint, sealing event, link to the revision and revision chain;
- full **fingerprints** (**Copy** button): version, revision, electrical content, layout, rule set;
- **Reference documents**;
- **Proof file**: a JSON file with the version, the seal of the revision and the sealing event. Each fingerprint can be recomputed outside EtapX;
- a reminder shows whether revisions were committed after this version.

## Verifying a document

The **Verify** view answers the question: "does this document match a sealed version?"

- **Drop a file**: an SVG folio, the project file or a proof file (`.json`).
- Or **type a fingerprint**: full (`sha256:…`), short (at least 8 characters, for example the one printed on a document) or the identifier of a version (`rel_…`).

The result says:

- **Authentic**: the file matches a version, a document or a revision, and the chain is intact;
- **Alteration detected**: a match exists, but the chain or the proof no longer verifies;
- **Unknown**: nothing matches. A single changed byte is enough to change the fingerprint.

A project file that is not byte-for-byte identical is compared by its **electrical content**: the same schematic saved again is recognised.

## Limits of this version

- **Signatures**: versions are not signed yet. The validator's name is recorded, but the electronic signature comes with a later lot. Versions are marked **Unsigned**.
- **Anchoring**: no external timestamp yet. Versions are marked **Not anchored**.
- **Scope**: a version covers the whole project. Sealing a single cabinet of a larger project will come later.
- Physical instances, the intervention log, deviations and the assistant tools for EtapX Trace come with the next lots.

## Command-line tools

With the server stopped and the database backed up, the administrator can seal older revisions and check a project:

```
python -m electra_backend.integrity_cli --db electra.sqlite backfill
python -m electra_backend.integrity_cli --db electra.sqlite verify --project <id>
```

The exit code is 0 when everything is intact, 1 when an alteration is detected and 2 on error. The file `electra-integrity.key`, created next to the database, holds the pseudonym key: back it up, but never share it.
