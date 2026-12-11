"""Electra documentation: user guide + technical reference, and a small
section-level search used by the docs viewer and by the AI assistant
(`search_docs` tool).

Layout:
    electra_backend/docs/<lang>/NN-slug.md   user guide (fr, en; other
                                             languages fall back to en)
    <repo>/README.md, <repo>/FEATURES_QET.md technical reference (English)

Search is deterministic and dependency-free: pages are split into
sections at #/##/### headings; a query is normalised (lower case, accents
removed, light plural stemming, stop words dropped) and scored with
TF-IDF over section text, title words weighing more. Files are re-read
when they change on disk, so editing a .md page needs no restart.
"""

from __future__ import annotations

import math
import re
import unicodedata
from pathlib import Path
from typing import Optional

DOCS_DIR = Path(__file__).parent / "docs"
REPO_DIR = Path(__file__).parent.parent
GUIDE_LANGS = ("fr", "en")
REFERENCE = [
    ("ref-backend", REPO_DIR / "README.md", {"fr": "Référence technique — backend", "en": "Technical reference — backend"}),
    ("ref-features", REPO_DIR / "FEATURES_QET.md", {"fr": "Référence technique — couverture fonctionnelle",
                                                     "en": "Technical reference — feature coverage"}),
]

STOP = set("""
le la les l un une des du de d et ou a au aux en dans sur pour par avec sans ce cet cette ces
se sa son ses mon ma mes ton ta tes je tu il elle on nous vous ils elles me te y ne pas plus
est sont etre ai as avez ont fait faire peut peux puis comment quoi que qu qui quel quelle
quels quelles ou combien pourquoi quand dois doit faut il-y est-ce c ca cela ceci
the a an of to in on for with by and or is are be can how what which do does i my me you your
it its this that these those from as at not
change changer modifier utiliser use using get set want veux voudrais souhaite would like please svp stp
electra etapx
""".split())


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def _stem(w: str) -> str:
    for suf in ("ements", "ement", "ations", "ation", "ions", "ion", "es", "s", "x"):
        if len(w) > len(suf) + 3 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def tokens(text: str) -> list:
    return [_stem(w) for w in re.findall(r"[a-z0-9]+", _norm(text)) if w not in STOP and len(w) > 1]


def slug(heading: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", _norm(heading)).strip("-")


# ---------------------------------------------------------------- pages

_cache: dict = {}


def _read(path: Path) -> str:
    key = str(path)
    mtime = path.stat().st_mtime
    hit = _cache.get(key)
    if hit and hit[0] == mtime:
        return hit[1]
    text = path.read_text(encoding="utf-8")
    _cache[key] = (mtime, text)
    return text


def _guide_lang(lang: Optional[str]) -> str:
    return lang if lang in GUIDE_LANGS else "en"


def _guide_files(lang: str) -> list:
    d = DOCS_DIR / lang
    return sorted(d.glob("*.md")) if d.is_dir() else []


def _title(md: str, fallback: str) -> str:
    m = re.search(r"^#\s+(.+)$", md, re.M)
    return m.group(1).strip() if m else fallback


def list_docs(lang: Optional[str] = None) -> list:
    """-> [{id, title, section: guide|reference}] in reading order."""
    g = _guide_lang(lang)
    out = []
    for f in _guide_files(g):
        out.append({"id": f.stem, "title": _title(_read(f), f.stem), "section": "guide", "lang": g})
    for rid, path, titles in REFERENCE:
        if path.exists():
            out.append({"id": rid, "title": titles.get(lang or "en", titles["en"]) if lang in titles else titles["en"],
                        "section": "reference", "lang": "en"})
    return out


def _find(doc_id: str, lang: Optional[str]):
    for rid, path, titles in REFERENCE:
        if rid == doc_id and path.exists():
            return path, "reference", titles
    g = _guide_lang(lang)
    f = DOCS_DIR / g / f"{doc_id}.md"
    if f.exists():
        return f, "guide", None
    # guide pages are numbered alike in every language (03-schema <-> 03-schematic):
    # show the page in the UI language when it exists
    num = doc_id.split("-", 1)[0]
    for lg in (g, "en", "fr"):
        for f in _guide_files(lg):
            if f.stem == doc_id or f.stem.split("-", 1)[0] == num:
                return f, "guide", None
    return None, None, None


# Product name shown in the documentation: the reference pages are the
# developers' own README / FEATURES files (kept factually unchanged on disk);
# the viewer and the assistant see them with the product name. Code spans,
# code blocks, file names and repository names are left untouched.
PRODUCT_NAME = "EtapX Schematic"
_BRAND_RE = re.compile(r"\bQ(?:t)?[Ee]lectro[Tt]ech\b|\bQET\b(?![_/]|\.[A-Za-z])")


def _brand(md: str) -> str:
    md = re.sub(r"^(#\s+)QElectroTech\s*→\s*Electra\s*:", r"\1" + PRODUCT_NAME + ":", md, flags=re.M)
    out, in_code = [], False
    for line in md.split("\n"):
        if line.startswith("```"):
            in_code = not in_code
            out.append(line)
            continue
        if in_code:
            out.append(line)
            continue
        parts = re.split(r"(`[^`]*`)", line)  # keep inline code as is
        out.append("".join(p if p.startswith("`") else _BRAND_RE.sub(PRODUCT_NAME, p) for p in parts))
    return "\n".join(out)


def get_doc(doc_id: str, lang: Optional[str] = None) -> Optional[dict]:
    path, section, titles = _find(str(doc_id or ""), lang)
    if not path:
        return None
    md = _read(path)
    if section == "reference":
        md = _brand(md)
    title = (titles.get(lang, titles["en"]) if titles else _title(md, path.stem))
    return {"id": path.stem if section == "guide" else doc_id, "title": title, "section": section, "markdown": md}


# ---------------------------------------------------------------- search

def _sections(doc_id: str, doc_title: str, md: str) -> list:
    out, cur = [], {"heading": doc_title, "anchor": "", "lines": []}
    in_code = False
    for line in md.splitlines():
        if line.startswith("```"):
            in_code = not in_code
        m = None if in_code else re.match(r"^(#{1,3})\s+(.+)$", line)
        if m:
            if cur["lines"] or cur["anchor"]:
                out.append(cur)
            cur = {"heading": m.group(2).strip(), "anchor": slug(m.group(2)), "lines": []}
        else:
            cur["lines"].append(line)
    out.append(cur)
    res = []
    for s in out:
        text = "\n".join(s["lines"]).strip()
        if not text and not s["anchor"]:
            continue
        res.append({"doc_id": doc_id, "doc_title": doc_title, "heading": s["heading"], "anchor": s["anchor"],
                    "text": text, "idx": len(res)})
    return res


def _corpus(lang: str) -> list:
    secs = []
    for d in list_docs(lang):
        doc = get_doc(d["id"], lang)
        if doc:
            for s in _sections(doc["id"], doc["title"], doc["markdown"]):
                s["section"] = d["section"]
                secs.append(s)
    return secs


def _plain(md: str) -> str:
    t = re.sub(r"```.*?```", " ", md, flags=re.S)
    t = re.sub(r"[*_`>#|]", " ", t)
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t)
    t = re.sub(r"^\s*[-\d.]+\s+", "", t, flags=re.M)
    return re.sub(r"\s+", " ", t).strip()


def search(query: str, lang: Optional[str] = None, limit: int = 5) -> list:
    """-> best sections: [{doc_id, doc_title, heading, anchor, section, score, snippet, text}]"""
    q = tokens(query or "")
    if not q:
        return []
    g = _guide_lang(lang)
    other = "en" if g == "fr" else "fr"
    # the question may be typed in the other language than the UI: search both
    # guides (the UI language first), keep one hit per page section
    primary = _score(q, _corpus(g))
    secondary = [dict(h, score=round(h["score"] * 0.85, 3))
                 for h in _score(q, [s for s in _corpus(other) if s["section"] == "guide"])]
    key = lambda h: (h["doc_id"].split("-", 1)[0] if h["section"] == "guide" else h["doc_id"], h["idx"])
    best = {}
    for h in primary:
        best.setdefault(key(h), h)
    for h in secondary:  # the same section in the UI language wins unless it is a far weaker match
        k = key(h)
        if k not in best or best[k]["score"] < 0.5 * h["score"]:
            best[k] = h
    out = sorted(best.values(), key=lambda x: -x["score"])
    return out[: max(1, min(int(limit or 5), 10))]


def _score(q: list, secs: list) -> list:
    if not secs:
        return []
    docs_tokens = [(tokens(s["heading"]), tokens(s["text"])) for s in secs]
    n = len(secs)
    df = {}
    for ht, bt in docs_tokens:
        for w in set(ht) | set(bt):
            df[w] = df.get(w, 0) + 1
    scored = []
    for s, (ht, bt) in zip(secs, docs_tokens):
        score, matched = 0.0, 0
        for w in set(q):
            idf = math.log(1 + n / (1 + df.get(w, 0)))
            tf = bt.count(w) + 3 * ht.count(w)
            if tf:
                matched += 1
                score += idf * (1 + math.log(tf))
        if not matched:
            continue
        score *= matched / len(set(q))  # favour sections covering more of the question
        if s["section"] == "reference":
            score *= 0.6                  # the user guide answers usage questions first
        plain = _plain(s["text"])
        scored.append(dict(s, score=round(score, 3), snippet=(plain[:320] + "…") if len(plain) > 320 else plain,
                           text=s["text"][:2500]))
    scored.sort(key=lambda x: -x["score"])
    return scored
