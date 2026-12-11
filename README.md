# electra_backend

The "Backend Agent" from the Electra roadmap (semaines 4-5): wraps
`qet_parser.Project`'s mutation API in the Command -> validation ->
Revision pipeline specified in `claude/electrical-domain-model.md`
(sections 3-5 of that doc), backed by real persistence instead of a
purely in-memory model.

## What's here

- `electra_backend/catalog.py` — the subset of the S4 tool catalog this
  backend implements, matched against what `qet_parser.Project`
  actually supports (see "Scope" below).
- `electra_backend/pipeline.py` — `CommandPipeline`: schema/type
  validation → referential integrity + structural invariants (via
  `qet_parser`'s own methods, run on a scratch copy) → DRC evaluation →
  commit policy → Revision. Implements `dry_run`, `pending_approval`
  for major changes, DRC-error blocking with an override path,
  `based_on_revision` optimistic concurrency, `commit_change`, and
  `rollback_change`.
- `electra_backend/drc.py` — three real deterministic rules (not a
  stub): unconnected terminal on a validated device (warning),
  duplicate designation (error), validated device with no part
  assigned (warning). `run_drc()` is the only integration point for a
  later agent to add more.
- `electra_backend/store.py` — SQLite persistence. Each committed
  Revision stores a full `.qet` snapshot (via `qet_parser`'s own
  parser/exporter) rather than a generic diff/replay engine — see the
  module docstring for the trade-off this makes on purpose.
- `electra_backend/api.py` — a tiny **stdlib-only** JSON HTTP API (no
  FastAPI/uvicorn — see "Why no web framework" below).
- `electra_backend/cli.py` — `python -m electra_backend.cli import
  file.qet` / `serve`.
- `qet_parser/` — vendored copy of the already real-file-validated
  parser package (see its own README for that validation work).
- `tests/` — pytest suite (92 tests; 24 original + `test_qet_features.py` + `test_tools.py`): the pipeline's every
  branch (dry_run, auto-commit, major/pending_approval,
  STRUCTURAL_CONFLICT, DRC blocking + override, CONCURRENT_MODIFICATION,
  rollback), DRC rules in isolation, SQLite persistence (including
  surviving a reconnect), and an HTTP smoke test against a real running
  server.

Run with:

```
pip install --break-system-packages pytest
cd electra-backend
PYTHONPATH=. pytest -q
```

Try it:

```
PYTHONPATH=. python3 -m electra_backend.cli import tests/fixtures/simple_motor_circuit.qet --db /tmp/electra.sqlite
PYTHONPATH=. python3 -m electra_backend.cli serve --db /tmp/electra.sqlite --port 8765
# in another shell:
curl -s localhost:8765/projects/<project_id> | python3 -m json.tool
```

## Why no web framework

This session's network access does not reach PyPI (confirmed: even
`pip install --dry-run fastapi` fails with no matching distribution —
not a proxy misconfiguration, `pypi.org` itself returns 403 here).
`qet_parser` was already built dependency-free by design; this backend
follows the same rule rather than blocking the whole deliverable on an
install that cannot succeed in this environment. `api.py` is a thin
adapter — swapping it for FastAPI/uvicorn later touches only that one
file; `pipeline.py`, `store.py`, and `drc.py` have no HTTP dependency at
all and their tests don't touch `api.py`.

## Scope — QElectroTech feature set (v0.2.0)

`catalog.py` now exposes **26 query tools and 25 mutation tools** covering
QElectroTech's functional feature set. The full QET-feature → tool matrix
is in **`FEATURES_QET.md`**. By area:

- folios and title blocks
- grid positions (`%f-%l%c`)
- element informations and part selection
- potentials and conductor properties (propagated per potential, as in QET)
- auto-numbering: QET formulas and sequences, stored rules, one number per potential
- cross-references (master/slave)
- folio reports
- terminal strips
- search / replace
- tables: nomenclature, BOM grouped by part, summary, wiring list, conductor numbers, `=`/`+` tree
- `clean_project`
- `trace_impact`

`GET /tools` returns the catalog with descriptions and parameter schemas,
ready for LLM tool calling. `GET /projects/{id}/export?format=` serves
`.qet`, a faithful **SVG of one folio** (QET symbols drawn from the
embedded collection, conductors along their saved segments) and **CSV**
exports (`bom`, `nomenclature`, `wiring`, `terminals`, `conductors`,
`summary`, `references`).

The frontend has a new **QET** panel with these actions:

- cross-references, folio reports
- wiring, terminal strips, potentials
- title block
- search / replace
- auto-numbering

The Nomenclature panel now shows the part-grouped BOM. The toolbar has a
link to the SVG rendering and a menu of CSV exports.

New qet_parser modules:

- `collection.py`: element definitions
- `folio.py`
- `formula.py`
- `autonum.py`
- `potentials.py`
- `links.py`
- `tables.py`
- `terminal_strips.py`
- `search.py`
- `elements.py`
- `render_svg.py`
- `infos.py`: key names copied from the QET source

New in `electra_backend`:

- `handlers.py`: tool → domain module.
- DRC rules derived from QET: unresolved conductor end, xref/links,
  unlinked folio report, potential numbering, element outside the grid.
  Where a fix is deterministic, the finding carries a `suggested_fix`
  (a tool call ready to run).

### Commit policy additions

- A bulk tool (`autonumber_*`, `renumber_terminal_strip`,
  `search_replace`, `set_conductor_properties`) is held for approval when
  it changes more than 10 entities.
- `delete_diagram` and `clean_project` are always major.
- Only DRC errors **introduced by the change** block it. Errors that were
  already in the project are counted in `data.preexisting_errors`.
  Otherwise one old problem in an imported QET project would block every
  edit.

### Parser fixes found on the upstream example corpus

- Top-level `<titleblocktemplates>` / `<usage>` / `<terminal_strips>` were
  silently dropped. They are now kept in place.
- QET ≥ 0.9 uuid-form conductor ends (`element1`/`terminal1="{uuid}"`)
  were unresolved: 692 conductors in 6 of the 24 examples. All 24 files
  now resolve 100 % and export back in the same form.
- Device `status` / `part_id` were lost at every Revision. They are now
  persisted.

### Still out of scope

- PDF / DXF / PNG export and printing. PDF and PNG can be made from the
  SVG.
- Editing the 0.100 terminal-strip bridges and levels. They are kept
  verbatim.
- The title-block template editor. Templates are kept verbatim.
- The Qt graphical editors.

### Browser tests (the web editor, feature by feature)

`tests/e2e/test_ui.py` drives Chromium through every editing action listed in `FEATURES_QET.md`, section "Web editor: QElectroTech editing actions". For each action it checks the result through the API. It needs Playwright:

```
pip install playwright && playwright install chromium
PYTHONPATH=. pytest -q tests/e2e
```

If Playwright is not installed, these tests are skipped.

### Running the tests against QET's own examples

```
git clone --depth 1 https://github.com/qelectrotech/qelectrotech-source-mirror /tmp/qet
QET_EXAMPLES_DIR=/tmp/qet/examples PYTHONPATH=. pytest -q
```

## What the tests actually prove

- **`dry_run` really doesn't commit** but the proposal survives and can
  be committed later by `command_id` (matches S4.4's `commit_change`
  description: "Commits a `pending_approval` **or `dry_run`-proposed**
  Command").
- **`delete_device` is always `pending_approval`**, even when called
  with `dry_run=True` — per S4.1, a major tool ignores `dry_run` and
  always requires an explicit `commit_change`.
- **Structural conflicts never reach a Revision**: connecting an
  already-full terminal is rejected by `qet_parser` itself
  (`STRUCTURAL_CONFLICT`), and the pipeline surfaces that without
  creating any Revision — the project's head does not move.
- **A DRC error blocks the commit unless overridden**: renaming a
  device to a designation that already exists triggers
  `naming.duplicate_designation` (error), which holds the change as
  `pending_approval`; passing `override_justification` commits it
  anyway, exactly as S5.3 specifies.
- **Stale `based_on_revision` is rejected** (`CONCURRENT_MODIFICATION`)
  rather than silently applied on top of someone else's change.
- **`rollback_change` preserves history**: rolling back to an earlier
  revision creates a *new* revision restoring that state; the revision
  that was rolled back from is still in `get_change_history`, never
  deleted.
- **The roadmap's "Renomme K1 en K101" demo works end to end** through
  the full pipeline, not just against the bare `qet_parser` model (see
  the module docstring example reproduced in `test_pipeline.py`).

## AI assistant (Agent 6, v0.3.0)

Create a project, its folios and a complete schematic from a sentence, in
the browser (**Assistant IA** tab) or the terminal:

```
PYTHONPATH=. python3 -m electra_backend.cli serve            # UI + API + assistant
PYTHONPATH=. python3 -m electra_backend.cli chat --assistant offline
```

- **Backends.** With `ANTHROPIC_API_KEY` set, the assistant is Claude
  (Messages API tool use, stdlib `urllib`; model `ELECTRA_LLM_MODEL`,
  default `claude-sonnet-5-5`). Without a key, a deterministic **offline
  planner** understands a fixed set of French phrasings and makes the same
  tool calls. Force one with `--assistant claude|offline`.
- **Recipes, not free drawing.** `generate_circuit` draws standard
  circuits from `electra_backend/assistant/recipes.py`: direct-on-line
  starter, reversing starter, 24 VDC supply, lighting. The generator
  places real QElectroTech symbols (vendored under
  `assistant/symbols/`), picks the next free designations, links coils to
  their contacts, wires with saved `<segment>` paths and conductor
  properties -- in one revision. `circuits: [...]` batches several.
- **Human approval.** `generate_circuit` is major: it comes back as a
  proposal with an SVG preview of each proposed folio (pending revision).
  Only the UI's **Appliquer** / **Rejeter** commits or declines it; the
  LLM never sees `commit_change`, `reject_change` or `rollback_change`.
- **Traceability.** Every call carries `actor = {kind: agent, session_id,
  on_behalf_of_user}` and the user's sentence as `intent_text`;
  conversations are stored (`assistant_sessions`, `assistant_messages`).
- Sizing values (In, overload setting, section) are **indicative
  pre-sizing, marked "à vérifier"** -- never a compliance statement.

New routes: `POST /projects {"new": {...}}`, `GET /assistant/status`,
`POST /assistant/sessions`, `GET /assistant/sessions/{sid}`,
`POST /assistant/sessions/{sid}/messages`,
`POST /assistant/sessions/{sid}/proposals/{cmd}/apply|reject`,
control tool `reject_change`. New tools: `generate_circuit`,
`list_recipes`, `list_library_symbols`, `embed_symbol`
(`create_device` also auto-embeds a library symbol).

Model change: terminals of a real (definition-backed) symbol accept **2**
conductors (`collection.DEFINED_TERMINAL_CAPACITY`), so a node is wired as
a daisy chain; placeholder terminals keep 1.

## Recommended next step

Per the roadmap (semaines 6-7): the AI/Agent Developer agent wires an
LLM's tool-calling onto exactly the tool names in `catalog.py`
(`find_device`, `create_device`, `connect`, `rename_reference`, ...),
calling `CommandPipeline.execute(...)` (or the HTTP API in `api.py`)
instead of ever touching `qet_parser` or the SQLite file directly —
which is the whole point of this layer existing.
