"""electra_backend -- Backend Agent (Electra roadmap, semaines 4-5).

Wraps qet_parser's Project mutation API in the Command -> validation ->
Revision pipeline specified in the Electra project's
claude/electrical-domain-model.md (S3/S4), backed by real persistence
(SQLite) instead of the purely in-memory qet_parser.Project, plus a
small but real deterministic rules engine (S5).

Deliberately dependency-free (stdlib only, like qet_parser) -- this
session's network access does not reach PyPI, and there is no reason a
demo-scale backend needs anything else yet. See README.md for how to
swap electra_backend.api's tiny stdlib HTTP layer for FastAPI/uvicorn
later without touching pipeline.py/store.py/drc.py.
"""
