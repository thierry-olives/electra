"""Product version (YY).nn.yy.zzzz: shown at the bottom left of every page, raised automatically
from CHANGELOG.md and from schema changes (electra_backend/version.py)."""

import datetime as dt
import json
import re
from pathlib import Path

from electra_backend import version as V
from electra_backend.api import _STATIC_FILES, STATIC_DIR

DAY = dt.date(2026, 11, 16)


def _setup(tmp_path, pending="", state=None):
    state_p, log_p = tmp_path / "version.json", tmp_path / "CHANGELOG.md"
    state_p.write_text(json.dumps(state or {"major": 1, "feature": 1, "hotfix": 1, "schema": "s1"}), encoding="utf-8")
    log_p.write_text(V._CHANGELOG_TEMPLATE + pending, encoding="utf-8")
    return state_p, log_p


def _release(tmp_path, pending="", fp="s1", state=None, apply=True):
    state_p, log_p = _setup(tmp_path, pending, state)
    r = V.release(apply=apply, today=DAY, state_path=state_p, changelog_path=log_p, fingerprint=fp)
    return r, state_p, log_p


def test_format_and_automatic_vintage(tmp_path):
    state_p, _ = _setup(tmp_path)
    assert V.product_version(DAY, state_p) == "(26).1.1.1"
    assert V.product_version(dt.date(2027, 1, 1), state_p) == "(27).1.1.1"
    assert re.fullmatch(r"\(\d{2}\)\.\d+\.\d+\.\d+", V.product_version())


def test_fix_raises_hotfix_only(tmp_path):
    r, *_ = _release(tmp_path, "- [correctif] bug\n")
    assert (r["level"], r["after"]) == ("hotfix", "(26).1.1.2")


def test_feature_resets_hotfix_and_highest_level_wins(tmp_path):
    r, *_ = _release(tmp_path, "- [correctif] a\n- [fonction] b\n- [fix] c\n")
    assert (r["level"], r["after"]) == ("feature", "(26).1.2.0")


def test_declared_structure_change_is_major(tmp_path):
    r, *_ = _release(tmp_path, "- [fonction] a\n- [structure] new table\n")
    assert (r["level"], r["after"]) == ("major", "(26).2.0.0")


def test_schema_change_detected_without_tag(tmp_path):
    r, state_p, log_p = _release(tmp_path, "- [correctif] a\n", fp="s2")
    assert r["schema_changed"] and r["after"] == "(26).2.0.0"
    assert json.loads(state_p.read_text(encoding="utf-8"))["schema"] == "s2"
    assert "(détectée automatiquement)" in log_p.read_text(encoding="utf-8")


def test_nothing_pending_is_not_a_release(tmp_path):
    r, state_p, _ = _release(tmp_path, "")
    assert r["level"] is None and not r["released"] and r["after"] == "(26).1.1.1"


def test_first_start_records_schema_without_bump(tmp_path):
    r, state_p, _ = _release(tmp_path, "", fp="s9", state={"major": 1, "feature": 1, "hotfix": 1, "schema": None})
    assert r["after"] == "(26).1.1.1" and json.loads(state_p.read_text(encoding="utf-8"))["schema"] == "s9"


def test_released_lines_move_to_a_dated_section_untyped_stay(tmp_path):
    r, _, log_p = _release(tmp_path, "- [correctif] a\n- sans type\n")
    text = log_p.read_text(encoding="utf-8")
    pending = text.split("## À venir", 1)[1].split("## (26)", 1)[0]
    assert "- sans type" in pending and "[correctif] a" not in pending
    assert "## (26).1.1.2 — 2026-11-16" in text and r["warnings"]


def test_dry_run_writes_nothing(tmp_path):
    state_p, log_p = _setup(tmp_path, "- [fonction] a\n")
    before = (state_p.read_text(encoding="utf-8"), log_p.read_text(encoding="utf-8"))
    r = V.release(apply=False, today=DAY, state_path=state_p, changelog_path=log_p, fingerprint="s1")
    assert r["after"] == "(26).1.2.0"
    assert (state_p.read_text(encoding="utf-8"), log_p.read_text(encoding="utf-8")) == before


def test_schema_fingerprint_is_stable():
    assert V.schema_fingerprint() == V.schema_fingerprint()


def test_script_carries_the_version():
    js = V.version_js(DAY)
    assert 'var v = "(26).' in js and "etapx-version" in js


def test_every_page_loads_the_badge():
    assert "/version.js" in _STATIC_FILES
    pages = [f for f, ct in _STATIC_FILES.values() if ct.startswith("text/html")]
    for name in set(pages):
        assert '<script src="/version.js"></script>' in (Path(STATIC_DIR) / name).read_text(encoding="utf-8"), name


def test_history_survives_a_changelog_caught_empty(tmp_path, monkeypatch):
    """The file is read once: an editor rewriting it while the server releases (file empty for an
    instant) never makes the release write the history over."""
    old = V._CHANGELOG_TEMPLATE + "- [correctif] bug\n\n## (26).1.1.1 — 2026-11-16\n\n- [fonction] ancienne ligne\n"
    state_p, log_p = _setup(tmp_path)
    log_p.write_text(old, encoding="utf-8")
    reads = {"n": 0}
    real = Path.read_text

    def flaky(self, *a, **k):  # the first read finds the file empty, as mid-rewrite
        if self == log_p:
            reads["n"] += 1
            if reads["n"] == 1:
                return ""
        return real(self, *a, **k)
    monkeypatch.setattr(Path, "read_text", flaky)
    r = V.release(apply=True, today=DAY, state_path=state_p, changelog_path=log_p, fingerprint="s1")
    text = real(log_p, encoding="utf-8")
    assert r["after"] == "(26).1.1.2" and text.startswith("# Journal des versions EtapX")
    assert "- [fonction] ancienne ligne" in text and "## (26).1.1.2 — 2026-11-16" in text
    assert not (tmp_path / "CHANGELOG.md.tmp").exists()
