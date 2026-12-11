"""python -m electra_backend.cli import <file.qet> --db electra.sqlite [--title X]
python -m electra_backend.cli serve --db electra.sqlite [--port 8765] [--no-reload] [--no-release]
python -m electra_backend.cli version [--release]

`serve` first releases the pending changes of CHANGELOG.md (version.py: the product version
(YY).nn.yy.zzzz is raised automatically -- [structure] / schema change -> nn, [fonction] -> yy,
[correctif] -> zzzz), then serves. --no-release skips it (read-only installs).

`serve` reloads itself automatically when a .py file of electra_backend or
qet_parser changes (a watcher process restarts the server), so updated
backend code is picked up without a manual restart. --no-reload disables it.
Static files (index.html, app.js, styles.css) never need a restart: they
are re-read on every request.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

from .api import serve
from .importer import import_qet_file
from .store import Store


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="electra_backend")
    sub = ap.add_subparsers(dest="command", required=True)

    p_import = sub.add_parser("import", help="import a .qet file as a new project")
    p_import.add_argument("file")
    p_import.add_argument("--db", default="electra.sqlite")
    p_import.add_argument("--title")

    p_serve = sub.add_parser("serve", help="run the HTTP API")
    p_serve.add_argument("--db", default="electra.sqlite")
    p_serve.add_argument("--port", type=int, default=8765)
    p_serve.add_argument("--no-reload", action="store_true", help="do not restart when the code changes")
    p_serve.add_argument("--no-release", action="store_true",
                         help="do not raise the product version from CHANGELOG.md at start (version.py)")
    p_serve.add_argument("--no-auth", action="store_true",
                         help="one database, no sign-in (before organisations; tests, single-user demo)")
    p_serve.add_argument("--platform-db", default=None,
                         help="organisations and accounts (default: etapx-platform.sqlite next to --db); "
                              "--db is then the database of the organisation ETAP")
    p_serve.add_argument("--assistant", choices=["auto", "claude", "offline"], default=None,
                         help="AI assistant backend (default auto: Claude when ANTHROPIC_API_KEY is set)")

    p_version = sub.add_parser("version", help="show the product version and what the next release would give")
    p_version.add_argument("--release", action="store_true", help="apply the pending changes of CHANGELOG.md now")
    p_version.add_argument("--quiet", action="store_true", help="print only when the version changes")

    p_chat = sub.add_parser("chat", help="talk to the AI assistant in the terminal")
    p_chat.add_argument("--db", default="electra.sqlite")
    p_chat.add_argument("--project", help="project id to open")
    p_chat.add_argument("--assistant", choices=["auto", "claude", "offline"], default=None)
    p_chat.add_argument("--yes", action="store_true", help="apply proposals without asking (demo only)")

    args = ap.parse_args(argv)
    if getattr(args, "assistant", None) and args.assistant != "auto":
        os.environ["ELECTRA_ASSISTANT_BACKEND"] = args.assistant

    if args.command == "chat":
        return _chat(args)

    if args.command == "version":
        return _version(apply=args.release, quiet=args.quiet)

    if args.command == "import":
        store = Store(args.db)
        project_id = import_qet_file(store, args.file, title=args.title)
        print(f"project_id={project_id} head_revision_id={store.get_head_revision_id(project_id)}")
        store.close()
        return 0

    if args.command == "serve" and not args.no_reload:
        return _serve_with_reload(args)

    if args.command == "serve":
        if not args.no_release:
            _version(apply=True, quiet=True)
        if args.no_auth:
            store = Store(args.db)
            httpd = serve(store, port=args.port)
        else:  # organisations: each one its own database, every request signed in (tenancy.py)
            from .tenancy import Platform, default_platform_path

            platform = Platform(args.platform_db or default_platform_path(args.db), legacy_db=args.db)
            httpd = serve(None, port=args.port, platform=platform)
            print(f"organisations: {platform.path} -- " + ("first start: create the first account at /login.html"
                                                            if platform.setup_needed() else "sign in at /login.html"))
        print(f"listening on http://{httpd.server_address[0]}:{httpd.server_address[1]}")
        try:
            httpd._electra_thread.join()
        except KeyboardInterrupt:
            httpd.shutdown()
        return 0

    return 1


def _version(apply: bool, quiet: bool = False) -> int:
    """Product version (version.py): show it, or release the pending changes of CHANGELOG.md."""
    from . import version as V

    try:
        r = V.release(apply=apply)
    except Exception as exc:  # the version must never stop the server
        print(f"version: release skipped ({exc})", flush=True)
        return 0
    for w in r["warnings"]:
        print(f"version: {w}", flush=True)
    if apply and r["released"]:
        print(f"version: {r['before']} -> {r['after']} ({r['level']}"
              + (", schema change detected" if r["schema_changed"] else "") + ")", flush=True)
        for e in r["entries"]:
            print(f"    {e}", flush=True)
    elif not quiet:
        print(f"EtapX {r['before']}", flush=True)
        if r["level"]:
            print(f"next release: {r['after']} ({r['level']}"
                  + (", schema change detected" if r["schema_changed"] else "") + ")", flush=True)
            for e in r["entries"]:
                print(f"    {e}", flush=True)
        else:
            print("nothing pending in CHANGELOG.md (« ## À venir »)", flush=True)
    return 0


def _release_fresh(env) -> None:
    """Release with the code as it is on disk now (a fresh process: the watcher's own modules may be old)."""
    subprocess.run([sys.executable, "-m", "electra_backend.cli", "version", "--release", "--quiet"], env=env)


def _chat(args) -> int:
    from .assistant.agent import Assistant

    store = Store(args.db)
    a = Assistant(store)
    session = a.open_session(args.project, os.environ.get("USER") or os.environ.get("USERNAME"))
    print(f"Assistant Electra ({a.backend.name}) -- Ctrl+D pour quitter")
    while True:
        try:
            text = input("> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            break
        if not text:
            continue
        out = a.send(session["id"], text)
        print(out["reply"])
        for p in out["proposals"]:
            answer = "o" if args.yes else input(f"Appliquer « {p['summary']} » ? [o/N] ").strip().lower()
            r = a.decide(session["id"], p["command_id"], answer in ("o", "oui", "y", "yes"))
            print("  appliqué" if r["event"]["approved"] and r["result"].get("ok") else "  rejeté / non appliqué")
    store.close()
    return 0


_WATCHED = [Path(__file__).resolve().parent, Path(__file__).resolve().parent.parent / "qet_parser"]
_CHANGELOG = Path(__file__).resolve().parent.parent / "CHANGELOG.md"  # a new pending line -> restart -> release


def _code_snapshot() -> dict:
    snap = {}
    for folder in _WATCHED:
        for f in folder.rglob("*.py"):
            try:
                snap[str(f)] = f.stat().st_mtime
            except OSError:
                pass
    try:
        snap[str(_CHANGELOG)] = _CHANGELOG.stat().st_mtime
    except OSError:
        pass
    return snap


def _serve_with_reload(args) -> int:
    """Run the real server in a child process; restart it whenever a
    watched .py file changes (dev convenience, stdlib only)."""
    root = str(Path(__file__).resolve().parent.parent)
    env = dict(os.environ)
    env["PYTHONPATH"] = root + (os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
    cmd = [sys.executable, "-m", "electra_backend.cli", "serve", "--db", args.db, "--port", str(args.port), "--no-reload",
           "--no-release"]  # the watcher releases (below), before each start of the server
    release = not args.no_release
    if args.no_auth:
        cmd.append("--no-auth")
    if args.platform_db:
        cmd += ["--platform-db", args.platform_db]
    print("auto-reload on: the server restarts by itself when the backend code changes (Ctrl+C to stop)", flush=True)
    if release:
        _release_fresh(env)
    snap = _code_snapshot()
    child = subprocess.Popen(cmd, env=env)
    try:
        while True:
            time.sleep(1.0)
            now = _code_snapshot()
            if now != snap:
                changed = sorted({Path(k).name for k in set(now) | set(snap) if now.get(k) != snap.get(k)})
                time.sleep(0.5)  # let a multi-file update finish writing
                if release:
                    _release_fresh(env)
                snap = _code_snapshot()
                print(f"code changed ({', '.join(changed[:5])}) -> restarting the server", flush=True)
                child.terminate()
                try:
                    child.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    child.kill()
                child = subprocess.Popen(cmd, env=env)
            elif child.poll() is not None:
                # crashed (e.g. a syntax error mid-edit): retry on the next change
                print("server stopped -- waiting for a code change to restart it", flush=True)
                while _code_snapshot() == snap:
                    time.sleep(1.0)
                time.sleep(0.5)
                if release:
                    _release_fresh(env)
                snap = _code_snapshot()
                child = subprocess.Popen(cmd, env=env)
    except KeyboardInterrupt:
        pass
    finally:
        if child.poll() is None:
            child.terminate()
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
