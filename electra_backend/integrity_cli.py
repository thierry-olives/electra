"""Integrity tools of EtapX Schematic (lot 0), from the command line.

    python -m electra_backend.integrity_cli --db electra.sqlite backfill [--project ID]
    python -m electra_backend.integrity_cli --db electra.sqlite verify --project ID [--shallow]
    python -m electra_backend.integrity_cli --db electra.sqlite fingerprint --revision ID [--entity KEY]
    python -m electra_backend.integrity_cli --db electra.sqlite entities --revision ID

Exit code: 0 = intact, 1 = alteration detected (verify), 2 = error.
backfill writes to the database: stop the server and back up the database first.
"""

import argparse
import json
import sqlite3
import sys

from . import integrity as I


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m electra_backend.integrity_cli")
    ap.add_argument("--db", required=True, help="path of the EtapX Schematic SQLite database")
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("backfill", help="seal the revisions made before lot 0")
    b.add_argument("--project")
    v = sub.add_parser("verify", help="check every revision of a project")
    v.add_argument("--project", required=True)
    v.add_argument("--shallow", action="store_true", help="without recomputing the snapshots")
    f = sub.add_parser("fingerprint", help="fingerprints of a revision, Merkle proof of an entity")
    f.add_argument("--revision", required=True)
    f.add_argument("--entity")
    e = sub.add_parser("entities", help="list the entity keys of a revision")
    e.add_argument("--revision", required=True)
    a = ap.parse_args(argv)

    conn = sqlite3.connect(a.db)
    try:
        I.ensure_schema(conn)
        conn.commit()
        if a.cmd == "backfill":
            out, code = {"sealed": I.seal_all(conn, a.project)}, 0
        elif a.cmd == "verify":
            out = I.verify_project(conn, a.project, deep=not a.shallow)
            code = 0 if out["ok"] else 1
        elif a.cmd == "fingerprint":
            out, code = I.get_fingerprint(conn, a.revision, a.entity), 0
        else:
            row = conn.execute("SELECT snapshot_qet FROM revisions WHERE id=?", (a.revision,)).fetchone()
            if row is None:
                raise I.IntegrityError(f"unknown revision: {a.revision}")
            out, code = sorted(I.snapshot_entities(row[0])), 0
        print(json.dumps(out, indent=2, ensure_ascii=False))
        return code
    except (I.IntegrityError, sqlite3.Error) as exc:
        conn.rollback()
        print(f"error: {exc}", file=sys.stderr)
        return 2
    finally:
        conn.close()


if __name__ == "__main__":
    sys.exit(main())
