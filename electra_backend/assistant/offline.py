"""Offline planner: a deterministic, rule-based stand-in for the LLM.

It understands a fixed set of French and English phrasings, answers in
French or English (the language of the message; other languages get
English -- the LLM backends answer in any language), and
emits the SAME tool calls, through the SAME ToolExecutor and pipeline,
as the Claude backend would. Uses: demos with no API key or no network,
and tests of the whole assistant path without an LLM.

It is intentionally narrow: anything it does not recognise gets a help
message listing what it can do -- it never guesses a modification.
"""

from __future__ import annotations

import re
import unicodedata
from typing import Callable

from . import recipes

NUMBERS = {"un": 1, "une": 1, "deux": 2, "trois": 3, "quatre": 4, "cinq": 5, "six": 6, "sept": 7, "huit": 8,
           "neuf": 9, "dix": 10, "onze": 11, "douze": 12, "treize": 13, "quatorze": 14, "quinze": 15, "seize": 16,
           "dix-sept": 17, "dix-huit": 18, "dix-neuf": 19, "vingt": 20,
           "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
           "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
           "seventeen": 17, "eighteen": 18, "nineteen": 19, "twenty": 20}
# a number followed by a unit is a rating, not a count ("7,5 kW", "400 V", "10 A", "750 W")
_UNIT = r"(?:kw|w|kva|va|v|vac|vdc|a|ma|hz|s|mm2?|°c)\b"

HELP = (
    "Je peux (mode hors-ligne, sans LLM) :\n"
    "• créer un projet : « Crée un projet \"Station de pompage\" »\n"
    "• dessiner des circuits types : « ajoute deux départs moteurs directs 7,5 kW », "
    "« 4 départs moteurs directs 7,5 kW sur un seul folio », "
    "« un inverseur de sens de marche 3 kW », « une alimentation 24 VDC 10 A », « un éclairage avec 3 lampes »\n"
    "• ajouter un folio : « ajoute un folio \"Borniers\" »\n"
    "• fusionner des folios : « fusionne les folios de puissance », « fusionne les folios 1, 4, 7 et 10 »\n"
    "• interroger : « combien de contacteurs ? », « bornes non raccordées », « nomenclature », « liste des folios »\n"
    "• renommer : « renomme KM1 en KM101 »\n"
    "• vérifier : « lance la DRC »\n"
    "• suivre le projet (EtapX Manage) : « avancement du projet », « tâches en retard », « prochain jalon »\n"
    "• ouvrir un projet .qet joint (📎) : « importe ce projet »\n"
    "• répondre à vos questions sur EtapX Schematic à partir de la documentation : « comment activer l'auto-connexion ? », "
    "« comment vider la corbeille ? », « à quoi sert la DRC ? »\n"
    "Avec une clé ANTHROPIC_API_KEY, l'assistant Claude comprend les demandes libres."
)

HELP_EN = (
    "I can (offline mode, no LLM):\n"
    "• create a project: “Create a project \"Pump station\"”\n"
    "• draw standard circuits: “add two direct-on-line motor starters 7.5 kW”, "
    "“4 motor starters 7.5 kW on one folio”, "
    "“a reversing starter 3 kW”, “a 24 VDC power supply 10 A”, “lighting with 3 lamps”\n"
    "• add a folio: “add a folio \"Terminals\"”\n"
    "• merge folios: “merge the power folios”, “merge folios 1, 4, 7 and 10”\n"
    "• ask: “how many contactors?”, “unconnected terminals”, “bill of materials”, “list the folios”\n"
    "• rename: “rename KM1 to KM101”\n"
    "• check: “run the DRC”\n"
    "• follow the project (EtapX Manage): “project progress”, “late tasks”, “next milestone”\n"
    "• open an attached .qet project (📎): “import this project”\n"
    "• answer questions about EtapX Schematic from the documentation: “how do I enable auto-connect?”\n"
    "With an Anthropic key or a LiteLLM gateway (⚙ Settings), the assistant understands free-form requests in any language."
)

# counted by designation prefix (IEC 81346-2 letter codes the recipes use):
# type_guess is derived from the symbol file name and is too weak for this
# (an auxiliary contact "con_simple" would count as a contactor).
TYPE_WORDS = {
    "contacteur": ("KM", "contacteur(s)"), "contacteurs": ("KM", "contacteur(s)"),
    "disjoncteur": ("Q", "disjoncteur(s)/protection(s) Q"), "disjoncteurs": ("Q", "disjoncteur(s)/protection(s) Q"),
    "moteur": ("M", "moteur(s)"), "moteurs": ("M", "moteur(s)"),
    "voyant": ("H", "voyant(s)"), "voyants": ("H", "voyant(s)"), "lampe": ("H", "voyant(s)/lampe(s)"),
    "lampes": ("H", "voyant(s)/lampe(s)"), "bouton": ("S", "organe(s) de commande S"),
    "boutons": ("S", "organe(s) de commande S"), "alimentation": ("T", "alimentation(s)"),
}
TYPE_WORDS_EN = {
    "contactor": ("KM", "contactor(s)"), "contactors": ("KM", "contactor(s)"),
    "breaker": ("Q", "circuit breaker(s)/protective device(s) Q"), "breakers": ("Q", "circuit breaker(s)/protective device(s) Q"),
    "motor": ("M", "motor(s)"), "motors": ("M", "motor(s)"),
    "lamp": ("H", "pilot lamp(s)/lamp(s)"), "lamps": ("H", "pilot lamp(s)/lamp(s)"),
    "light": ("H", "pilot lamp(s)/lamp(s)"), "lights": ("H", "pilot lamp(s)/lamp(s)"),
    "button": ("S", "control device(s) S"), "buttons": ("S", "control device(s) S"),
    "supply": ("T", "power supply(ies)"), "supplies": ("T", "power supply(ies)"),
}

RECIPE_EN = {"dol_starter": "Direct-on-line three-phase motor starter", "reversing_starter": "Reversing starter",
             "psu_24vdc": "24 VDC power supply", "lighting": "Lighting circuit"}


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFD", s.lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def _count_before(text: str, noun_re: str):
    words = "|".join(sorted(NUMBERS, key=len, reverse=True))  # "dix-sept" before "dix"
    m = re.search(r"(?<![\w.,-])(\d+|" + words + r")\b(?![.,]\d)(?!\s*" + _UNIT + r")\s+(?:\w+\s+){0,2}?"
                  + noun_re, text)
    if not m:
        return None
    w = m.group(1)
    return int(w) if w.isdigit() else NUMBERS[w]


def _float(s):
    return float(s.replace(",", "."))


class OfflinePlanner:
    name = "offline"

    def run(self, history, user_text, execute: Callable, context: str) -> tuple:
        if isinstance(user_text, list):  # message with attachments: keep the text blocks
            user_text = " ".join(b.get("text", "") for b in user_text if isinstance(b, dict) and b.get("type") == "text")
        raw = user_text.strip()
        t = _norm(raw)
        lines = []
        from . import lang as L

        want = getattr(execute, "reply_lang", None) or L.resolve(raw)
        self.en = want != "fr"
        self.lang = want or "fr"
        E = self.en

        # ---- attachments: a .qet can be opened; other files need an LLM to be read
        atts = getattr(execute, "attachments", None) or []
        for att in atts:
            if att["kind"] == "qet" and (re.search(r"import|ouvr|charg|open|load", t) or t.startswith("voici")):
                r = execute("import_attachment", {"attachment_id": att["id"]})
                lines.append(((f"Project “{r['data']['title']}” imported from {att['name']} ({r['data']['folios']} folio(s))."
                               if E else f"Projet « {r['data']['title']} » importé depuis {att['name']} "
                               f"({r['data']['folios']} folio(s)).")) if r.get("ok") else self._fail(r))
            elif att["kind"] != "qet":
                lines.append(f"“{att['name']}” is attached, but the offline mode does not read file contents: "
                             "set up LiteLLM or Claude (⚙ Settings) to have it analysed." if E else
                             f"« {att['name']} » est bien joint, mais le mode hors-ligne ne lit pas le contenu des "
                             "fichiers : configurez LiteLLM ou Claude (⚙ Réglages) pour qu'il soit analysé.")

        # ---- EtapX Manufacturing: questions on the manufacturing views (read only)
        if "EtapX Manufacturing" in (context or "") and not HOWTO_RE.search(t):
            mf = self._manufacturing(raw, t, execute)
            if mf is not None:
                return mf, []

        # ---- annotations on any object: list them, or propose one (applied by the person)
        an = self._annotations(raw, t, execute)
        if an is not None:
            return an, []

        # ---- EtapX Model: installations (=) and locations (+)
        wh = self._warehouse(raw, t, execute)
        if wh is not None:
            return wh, []

        # ---- the EtapX Manage dashboard: the whole portfolio
        if PORTFOLIO_RE.search(t) and not HOWTO_RE.search(t):
            r = execute("get_portfolio", {})
            if r.get("ok"):
                return _portfolio_summary(r["data"], E), []

        # ---- project management (EtapX Manage): progress, late tasks, milestones, deliverables
        if MANAGE_Q_RE.search(t) and not HOWTO_RE.search(t):
            r = execute("get_project_management", {})
            if r.get("ok"):
                return _manage_summary(r["data"], E), []

        # ---- recent changes (revision history of the project)
        if HISTORY_RE.search(t):
            return self._history(execute), []

        # ---- how-to questions: answered from the documentation, never turned into an action
        if HOWTO_RE.search(t) and not PROJECT_Q_RE.search(t):
            return self._docs_answer(raw, t, execute), []

        # ---- create project
        m = re.search(r"(?:cr[ée]e[rz]?|nouveau|new|create)\b.{0,20}?\bproje(?:t|ct)\b"
                      r"(?:\s+(?:nomm[ée]|appel[ée]|intitul[ée]|called|named))?\s*"
                      r"(?:[\"«“']\s*(?P<q>[^\"»”']+?)\s*[\"»”']|(?P<u>[^,.;:]+?)(?=\s+(?:avec|with|et|and|pour|,)|[,.;:]|$))",
                      raw, re.I)
        if m:
            title = (m.group("q") or m.group("u") or "").strip() or ("New project" if E else "Nouveau projet")
            client = re.search(r"client\s*[:=]?\s*[\"«“']?([^\"»”',;]+)", raw, re.I)
            params = {"title": title}
            if client:
                params["client"] = client.group(1).strip()
            r = execute("create_project", params)
            if not r.get("ok"):
                return self._fail(r), []
            lines.append(f"Project “{title}” created." if E else f"Projet « {title} » créé.")

        # ---- merge folios ("fusionne les folios de puissance", "fusionne les folios 1, 4, 7 et 10")
        merge = re.search(r"\b(fusionn\w*|regroup\w*|merge|fuse|combin\w*)\b.{0,40}\bfolios?\b", t)
        if merge:
            lines.append(self._merge(t, execute))

        # ---- circuits (possibly several, one per clause)
        circuits = [] if merge else self._circuits(t)
        if circuits:
            call = ({"recipe": circuits[0][0], "params": circuits[0][1]} if len(circuits) == 1
                    else {"circuits": [{"recipe": rid, "params": p} for rid, p in circuits]})
            r = execute("generate_circuit", call)
            d = r.get("data") or {}
            if not r.get("ok"):
                lines.append(self._fail(r))
            elif r.get("status") == "pending_approval":
                lines.append(f"Proposal ready: {_summary_en(d)}." if E else f"Proposition prête : {d.get('summary')}.")
                if d.get("notes"):
                    lines.append(f"{len(d['notes'])} preliminary sizing note(s) to check (see the proposal)." if E else
                                 f"{len(d['notes'])} remarque(s) de prédimensionnement à vérifier (voir la proposition).")
                if r.get("errors"):
                    lines.append(f"The DRC reports {len(r['errors'])} error(s) introduced: see the proposal." if E else
                                 f"Le DRC signale {len(r['errors'])} erreur(s) introduite(s) : voir la proposition.")
            else:
                lines.append((_summary_en(d) if E else d.get("summary")) or ("Circuit added." if E else "Circuit ajouté."))

        # ---- folio
        m = re.search(r"(?:ajoute|cree|nouveau|add|create|new)\w*\s+(?:un\s+|a\s+|an\s+|new\s+)?(?:folio|sheet)\s*"
                      r"(?:nomme\s+|appele\s+|called\s+|named\s+)?[\"«“']?([^\"»”'.;]*)", t)
        if m and not circuits:
            title = _extract_original(raw, m.group(1)).strip() or ("New folio" if E else "Nouveau folio")
            r = execute("create_diagram", {"title": title})
            lines.append((f"Folio “{title}” added." if E else f"Folio « {title} » ajouté.")
                         if r.get("ok") and r.get("status") == "committed" else self._fail(r))

        # ---- rename
        m = re.search(r"(?:renomm\w*|rename)\s+([A-Za-z]+\d+)\s+(?:en|to|as|->|→)\s+([A-Za-z]+[\w:.]*)", raw, re.I)
        if m:
            old, new = m.group(1), m.group(2)
            found = execute("find_device", {"reference_pattern": old})
            match = [d for d in (found.get("data") or []) if d.get("reference") == old]
            if len(match) != 1:
                lines.append(f"I cannot find a single reference “{old}” ({len(match)} match(es))." if E else
                             f"Je ne trouve pas un repère unique « {old} » ({len(match)} résultat(s)).")
            else:
                r = execute("rename_reference", {"device_id": match[0]["id"], "new_designation": new})
                lines.append((f"{old} renamed to {new}." if E else f"{old} renommé en {new}.")
                             if r.get("ok") and r.get("status") == "committed" else self._fail(r))

        # ---- queries
        m = (re.search(r"combien\s+(?:de\s+|d')?(?:y\s+a[- ]t[- ]il\s+(?:de\s+|d'))?(\w+)", t)
             or re.search(r"how\s+many\s+(?:\w+\s+)?(contactors?|breakers?|motors?|lamps?|lights?|buttons?|supplies|supply|\w+)", t))
        if m:
            word = m.group(1)
            typ = TYPE_WORDS.get(word) or TYPE_WORDS_EN.get(word)
            if typ and E and word in TYPE_WORDS:
                typ = (typ[0], TYPE_WORDS_EN.get({"KM": "contactors", "Q": "breakers", "M": "motors", "H": "lamps",
                                                   "S": "buttons", "T": "supplies"}[typ[0]])[1])
            if typ:
                prefix, noun = typ
                r = execute("find_device", {"reference_pattern": prefix})
                refs = sorted({d["reference"] for d in (r.get("data") or [])
                               if re.fullmatch(re.escape(prefix) + r"\d+", d.get("reference") or "")})
                lines.append((f"{len(refs)} {noun} in the project" + (f": {', '.join(refs)}." if refs else ".") if E else
                              f"{len(refs)} {noun} dans le projet" + (f" : {', '.join(refs)}." if refs else "."))
                             if r.get("ok") else self._fail(r))
            else:
                r = execute("get_project", {})
                d = r.get("data") or {}
                lines.append(f"The project has {d.get('device_count', 0)} symbols, {d.get('conductor_count', 0)} "
                             f"conductors and {len(d.get('diagrams', []))} folio(s)." if E else
                             f"Le projet compte {d.get('device_count', 0)} symboles, {d.get('conductor_count', 0)} "
                             f"conducteurs et {len(d.get('diagrams', []))} folio(s).")
        if re.search(r"bornes?\s+non\s+(raccord|connect)|unconnected", t):
            r = execute("find_unconnected_terminals", {})
            n = len(r.get("data") or [])
            lines.append((f"{n} unconnected terminal(s)." if E else f"{n} borne(s) non raccordée(s).") if r.get("ok") else self._fail(r))
        if re.search(r"\b(bom|nomenclature|liste de materiel|bill of materials?|parts list)\b", t):
            r = execute("get_bom", {"group_by": "part"})
            rows = r.get("data") or []
            lines.append((f"Bill of materials: {len(rows)} row(s) (BOM panel for the details)." if E else
                          f"Nomenclature : {len(rows)} ligne(s) (panneau Nomenclature pour le détail).") if r.get("ok") else self._fail(r))
        if re.search(r"(liste|quels sont)\s+(des\s+|les\s+)?folios|\blist\s+(the\s+|all\s+)?(folios|sheets)|which\s+folios|what\s+are\s+the\s+(\d+\s+)?folios", t):
            r = execute("list_folios", {})
            fs = r.get("data") or []
            lines.append("Folios: " + ", ".join(f"{f.get('id')} {f.get('title')}" for f in fs) if fs and E else
                         "Folios : " + ", ".join(f"{f.get('id')} {f.get('title')}" for f in fs) if fs else
                         ("No folio." if E else "Aucun folio."))
        if re.search(r"\bdrc\b|verifi|controle|\bcheck\b", t):
            r = execute("run_drc", {})
            f = (r.get("data") or {}).get("findings", [])
            errs = [x for x in f if x.get("severity") == "error"]
            lines.append((f"DRC: {len(errs)} error(s), {len(f) - len(errs)} warning(s)/info(s)." if E else
                          f"DRC : {len(errs)} erreur(s), {len(f) - len(errs)} avertissement(s)/info(s).")
                         + "".join(f"\n• {x['message']}" for x in f[:8]))

        if not lines:
            return (HELP_EN if E else HELP), []
        pending = any(s.get("status") == "pending_approval" for s in getattr(execute, "turn", {}).get("steps", []))
        if pending:
            lines.append("Check the preview, then click “Apply” (or “Reject”)." if E else
                         "Vérifiez l'aperçu puis cliquez « Appliquer » (ou « Rejeter »).")
        return "\n".join(lines), []

    # ---- helpers

    # ---- EtapX Model (no LLM): list, create, rename, delete installations / locations
    def _manufacturing(self, raw: str, t: str, execute):
        """EtapX Manufacturing (no LLM): answers from get_manufacturing -- ferrules, labels, bill of
        materials (missing references), wiring, manufacturing orders, or an overview; a "+CODE" in the
        question narrows it to that location."""
        E = self.en
        m = re.search(r"(\+[\w.-]+)", raw)
        loc = m.group(1) if m else None
        where = f" ({loc})" if loc else ""
        topics = (("wiring_ferrules", r"\b(embouts?|ferrules?)\b"), ("labels", r"\b(etiquettes?|labels?|reperes?|markers?)\b"),
                  ("orders", r"\b(ordres?|of-?\d*s?|orders?|avancement|progress|statut|status)\b" if not self.en else r"\b(orders?|progress|status)\b"),
                  ("bom", r"\b(nomenclature|bom|references?|articles?|pieces?|parts?|materiel)\b"),
                  ("wiring", r"\b(cablage|fils?|wires?|wiring|cables?|sections?|longueurs?|length)\b"),
                  ("overview", r"\b(resume|synthese|etat|bilan|summary|overview|fabrication|manufacturing|armoires?|cabinets?)\b"))
        topic = next((k for k, rx in topics if re.search(rx, t)), None)
        if topic is None:
            return None
        view = {"wiring_ferrules": "wiring"}.get(topic, topic)
        r = execute("get_manufacturing", {"view": view, **({"location": loc} if loc else {})})
        if not r.get("ok"):
            return self._fail(r)
        d = r["data"]
        if topic == "wiring_ferrules":
            f = d["totals"]["ferrules"]
            if not f:
                return (f"No ferrule can be sized{where}: the wires have no section. Set the sections in EtapX Schematic." if E else
                        f"Aucun embout ne peut être dimensionné{where} : les fils n'ont pas de section. Renseignez les sections dans EtapX Schematic.")
            head = f"Ferrules{where}:" if E else f"Embouts{where} :"
            return "\n".join([head] + [f"• {x['ferrule']} × {x['count']}" + ((" (twin)" if E else " (double)") if x["ferrule"].startswith("2 x") else "")
                                       for x in f])
        if topic == "labels":
            tt = d["totals"]
            return (f"Labels to print{where}: {tt['total']} — {tt['wire']} wire marker(s), {tt['terminal']} terminal(s), {tt['device']} device(s)."
                    if E else f"Étiquettes à imprimer{where} : {tt['total']} — {tt['wire']} repère(s) de fil, {tt['terminal']} borne(s), {tt['device']} appareil(s).")
        if topic == "orders":
            os_ = d["orders"]
            if not os_:
                return (f"No manufacturing order{where} yet." if E else f"Aucun ordre de fabrication{where} pour l'instant.")
            st = {"todo": ("to do", "à faire"), "in_progress": ("in progress", "en cours"), "checked": ("checked", "contrôlé")}
            rows = [f"• {o['number']} {o['location'] or '—'} {o['title']} — {st[o['status']][0 if E else 1]}, {o['progress']} %"
                    + ((" — schematic changed" if E else " — schéma modifié") if o["stale"] else "") for o in os_]
            return "\n".join([(f"Manufacturing orders{where}:" if E else f"Ordres de fabrication{where} :")] + rows)
        if topic == "bom":
            tt, miss = d["totals"], [x for x in d["lines"] if x["missing_reference"]]
            out = [(f"Manufacturing BOM{where}: {tt['lines']} line(s), {tt['quantity']} part(s), {tt['missing']} without manufacturer reference."
                    if E else f"Nomenclature de fabrication{where} : {tt['lines']} ligne(s), {tt['quantity']} article(s), {tt['missing']} sans référence fabricant.")]
            out += [f"• {x['location'] or '—'} {x['designation']} [{', '.join(x['labels'][:8])}]" for x in miss[:15]]
            return "\n".join(out)
        if topic == "wiring":
            tt = d["totals"]
            return (f"Wiring list{where}: {tt['wires']} wire(s), {tt['unnumbered']} without number, {tt['no_section']} without section, "
                    f"{tt['leaving']} leaving the cabinet, {tt['length_m']} m to cut." if E else
                    f"Liste de câblage{where} : {tt['wires']} fil(s), {tt['unnumbered']} sans numéro, {tt['no_section']} sans section, "
                    f"{tt['leaving']} sortant de l'armoire, {tt['length_m']} m à couper.")
        b, w, lb, o = d["bom"], d["wiring"], d["labels"], d["orders"]
        locs = ", ".join(f"{x['code'] or '—'} ({x['devices']})" for x in d["locations"]) or "—"
        return (f"Manufacturing — locations: {locs}. BOM: {b['lines']} line(s), {b['missing']} without reference. Wiring: {w['wires']} wire(s), "
                f"{w['unnumbered']} without number. Labels: {lb['total']}. Orders: {o['orders']} ({o['stale']} with a changed schematic)."
                if E else
                f"Fabrication — localisations : {locs}. Nomenclature : {b['lines']} ligne(s), {b['missing']} sans référence. Câblage : {w['wires']} fil(s), "
                f"{w['unnumbered']} sans numéro. Étiquettes : {lb['total']}. Ordres : {o['orders']} ({o['stale']} avec schéma modifié).")

    def _warehouse(self, raw: str, t: str, execute):
        """EtapX Model (no LLM): list, create, rename, delete functions (=) and locations (+).
        "fonction" / "système" only count with an "=" code (a catalog function is something else)."""
        E = self.en
        if re.search(r"\b(gener\w*|dessin\w*|tracer?|produi\w*|cree[rz]?|draw\w*|generat\w*|create)\b", t) \
                and re.search(r"\b(schemas?|schematics?|cablage|wiring)\b", t) \
                and not re.search(r"\b(distribution|unifilaire|single.line|synopti\w*)\b", t):  # their own generators
            gen = self._generate_from_twin(raw, t, execute)
            if gen is not None:
                return gen
        if re.search(r"\b(gener\w*|dessin\w*|tracer?|produi\w*|cree[rz]?|draw\w*|generat\w*|create)\b", t) \
                and re.search(r"\b(distribution|unifilaire|single.line)\b", t) and re.search(r"(?<![\w=+])\+[A-Za-z0-9]", raw):
            return self._distribution_from_twin(raw, t, execute)
        if re.search(r"\b(identifi\w*|detect\w*|reconnai\w*|trouve\w*|identify\w*|find)\b", t) \
                and re.search(r"\b(3d|scene|glb|maquette)\b", t):
            return self._identify_scene(execute)
        fn_words = r"fonctions?|functions?|systemes?|systèmes?|systems?"
        noun = r"(installations?|plants?|" + fn_words + r"|localisations?|locations?|emplacements?)"
        code = r"([=+]?[\w./-]+)"
        kind_of = lambda w: "location" if re.match(r"(localisation|location|emplacement)", _norm(w)) else "plant"  # noqa: E731
        strict = lambda w: bool(re.match(r"(fonction|function|systeme|system)", _norm(w)))  # noqa: E731
        fix = lambda c, k: c if c[:1] in "=+" else ("=" if k == "plant" else "+") + c  # noqa: E731
        act = re.search(r"\b(cree|creer|ajoute|ajouter|create|add|supprime|supprimer|efface|delete|remove|renomme|renommer|rename)\b", t)
        if not re.search(r"\b" + noun + r"\b", t):
            return None
        if not act:
            m = re.search(r"\b(liste|lister|quelles?|quels?|combien|montre|affiche|list|which|show|how many)\s+"
                          r"(?:les\s+|des\s+|d'\s*|de\s+|the\s+|sont\s+les\s+|y\s+a[- ]t[- ]il\s+d'\s*)?" + noun + r"\b", t)
            if not m or (strict(m.group(2)) and not re.search(r"=|\b(localisation|location)", t)):
                return None
            r = execute("get_locations", {})
            if not r.get("ok"):
                return self._fail(r)
            if re.search(r"\b(3d|scene|visibles?|maquette|glb)\b", t):
                return _locations_scene_summary(r["data"], E)
            return _locations_summary(r["data"], E)
        verb = act.group(1)
        if verb in ("cree", "creer", "ajoute", "ajouter", "create", "add"):
            m = re.search(r"(?:cr[ée]e[rz]?|ajoute[rz]?|create|add)\s+(?:une?\s+|l['’]\s*|la\s+|le\s+|the\s+|an?\s+)?(?:nouvelle?\s+|new\s+)?"
                          + noun + r"\s+" + code
                          + r"(?:\s*[,:]?\s*(?:[«\"“]\s*([^»\"”]+?)\s*[»\"”]|(?:libell[ée]|label|nomm[ée]e?|named|appel[ée]e?)\s+([^,.;]+)))?", raw, re.I)
            if not m or (strict(m.group(1)) and not m.group(2).startswith("=")):
                return None
            kind = kind_of(m.group(1))
            action = {"op": "create", "kind": kind, "code": fix(m.group(2), kind)}
            label = (m.group(3) or m.group(4) or "").strip()
            if label:
                action["label"] = label
            return self._propose_locations(execute, [action])
        data = execute("get_locations", {})
        if not data.get("ok"):
            return self._fail(data)
        if verb in ("renomme", "renommer", "rename"):
            m = re.search(r"(?:renomm\w*|rename)\s+(?:l['’]\s*|la\s+|le\s+|the\s+)?" + noun + r"\s+" + code
                          + r"\s+(?:en|to|as|par)\s+" + code, raw, re.I)
            if not m or (strict(m.group(1)) and not m.group(2).startswith("=")):
                return None
            kind = kind_of(m.group(1))
            old = self._find_location(data["data"], kind, fix(m.group(2), kind))
            if isinstance(old, str):
                return old
            return self._propose_locations(execute, [{"op": "update", "kind": kind, "code": old["code"],
                                                      "changes": {"code": fix(m.group(3), kind)}}])
        m = re.search(r"(?:supprim\w*|effac\w*|delete|remove)\s+(?:l['’]\s*|la\s+|le\s+|the\s+)?" + noun + r"\s+" + code
                      + r"(?:.*?\b(?:r[ée]affect\w*|reassign\w*|vers|to|into|dans)\s+(?:a\s+|à\s+)?(?:l['’]\s*\w+\s+|la\s+\w+\s+)?" + code + r")?",
                      raw, re.I)
        if not m or (strict(m.group(1)) and not m.group(2).startswith("=")):
            return None
        kind = kind_of(m.group(1))
        old = self._find_location(data["data"], kind, fix(m.group(2), kind))
        if isinstance(old, str):
            return old
        action = {"op": "delete", "kind": kind, "code": old["code"]}
        if m.group(3):
            tgt = self._find_location(data["data"], kind, fix(m.group(3), kind))
            if isinstance(tgt, str):
                return tgt
            action["reassign_to"] = {"code": tgt["code"]}
        return self._propose_locations(execute, [action])

    def _generate_from_twin(self, raw, t, execute):
        """« Génère les schémas de +TGBT-A » / « ... des fonctions =FDR11 =FDR12 » / « ... de toutes les
        fonctions » -> generate_from_functions (one proposal, applied only by the person)."""
        E = self.en
        locs = re.findall(r"(?<![\w=+])\+[A-Za-z0-9][\w.\-]*", raw)
        codes = re.findall(r"(?<![\w=+])=[A-Za-z0-9][\w.\-]*", raw)
        if not locs and not codes and not re.search(r"\b(toutes?|tous|all|every|jumeau|twin)\b", t):
            return None
        params = {"location": locs[0]} if locs else {}
        if codes:
            params["codes"] = codes
        # "départs 250 A, section 95 mm²": ratings / sections for the power recipes that take them
        ov = {}
        m = re.search(r"(\d{1,4})\s*a\b", t)
        if m:
            ov["rating"] = int(m.group(1))
        m = re.search(r"(\d{1,3}(?:[.,]5)?)\s*mm", t)
        if m:
            ov["section"] = m.group(1).replace(",", ".")
        if ov:
            params["overrides"] = {rid: dict(ov) for rid in ("feeder_breaker", "ups", "generator_ats")}
        r = execute("generate_from_functions", params)
        if not r.get("ok"):
            return self._fail(r)
        d = r.get("data") or {}
        lines = [d.get("summary_en" if E else "summary") or ""]
        for f in d.get("functions", []):
            lines.append(f"• {f['code']}" + (f" ({f['location']})" if f.get("location") else "") + " : "
                         + (", ".join(f["devices"]) or "-"))
        lines.append("Review the proposal and click Apply (nothing is changed before)." if E else
                     "Vérifiez la proposition puis cliquez sur Appliquer (rien n'est modifié avant).")
        return "\n".join(l for l in lines if l)

    def _distribution_from_twin(self, raw, t, execute):
        """« Génère le schéma de distribution de +TGBT-A » -> generate_distribution_from_twin: source,
        incomer and feeders read from the twin; the wiring schematics then reuse its designations."""
        E = self.en
        loc = re.findall(r"(?<![\w=+])\+[A-Za-z0-9][\w.\-]*", raw)[0]
        ov = {}
        m = re.search(r"(\d{2,5})\s*kva\b", t)
        if m:
            ov["source_rating"] = f"{m.group(1)} kVA"
        m = re.search(r"(\d{1,4})\s*a\b", t)
        if m:
            ov["rating"] = f"{m.group(1)} A"
        params = {"location": loc}
        if ov:
            params["overrides"] = ov
        r = execute("generate_distribution_from_twin", params)
        if not r.get("ok"):
            return self._fail(r)
        d = r.get("data") or {}
        lines = [d.get("summary_en" if E else "summary") or
                 (f"Distribution diagram of {loc} proposed from the twin." if E else
                  f"Schéma de distribution de {loc} proposé depuis le jumeau numérique.")]
        lines.append("The wiring schematics will reuse its designations (Q11 on the single-line = Q11 on the wiring folio)."
                     if E else "Les schémas de câblage reprendront ses désignations (Q11 sur l'unifilaire = Q11 sur le folio de câblage).")
        lines.append("Review the proposal and click Apply (nothing is changed before)." if E else
                     "Vérifiez la proposition puis cliquez sur Appliquer (rien n'est modifié avant).")
        return "\n".join(l for l in lines if l)

    def _find_location(self, d, kind, code):
        rows = d["functions"] if kind == "plant" else d["locations"]
        hits = [x for x in rows if x["code"] == code]
        if not hits:
            return (f"No {'function' if kind == 'plant' else 'location'} {code} in this project." if self.en
                    else f"Aucune {'fonction' if kind == 'plant' else 'localisation'} {code} dans ce projet.")
        return hits[0]

    def _identify_scene(self, execute):
        """Functions / locations identified from the 3D scene: the summary, and a proposal creating
        the new ones (applied only by the person)."""
        E = self.en
        lang = getattr(self, "lang", None) or ("en" if E else "fr")
        r = execute("identify_scene_functions", {"lang": lang})
        if not r.get("ok"):
            return self._fail(r)
        d = r["data"]
        lines = [(f"3D scene “{d['scene']['model']['name']}”: " if E else f"Scène 3D « {d['scene']['model']['name']} » : ")
                 + (f"{d['counts']['functions']} function(s), {d['counts']['locations']} location(s) identified." if E else
                    f"{d['counts']['functions']} fonction(s), {d['counts']['locations']} localisation(s) identifiée(s).")]
        for it in d["items"]:
            tag = ("" if it["kind"] == "location" else
                   (" [reference]" if E else " [référence]") if it["origin"] == "reference" else
                   (" [project-specific]" if E else " [spécifique projet]"))
            st = {"new": "", "exists": " (exists)" if E else " (existe)", "linked": " (already linked)" if E else " (déjà liée)"}[it["status"]]
            line = f"• {it['code']} {it['label']}{tag}{st} — {it['object'] or '-'}"
            if it["kind"] == "plant" and it["origin"] != "reference" and it["candidates"]:
                line += ("; possible reference functions: " if E else " ; fonctions de référence possibles : ") + \
                    ", ".join(f"{c['name']} ({round(c['score'] * 100)} %)" for c in it["candidates"][:3])
            lines.append(line)
        keys = [it["key"] for it in d["items"] if it["status"] == "new"]
        if not keys:
            lines.append("Nothing new to create." if E else "Rien de nouveau à créer.")
            return "\n".join(lines)
        p = execute("propose_location_changes", {"actions": [{"op": "identify", "keys": keys, "lang": lang}],
                                                 "summary": ("Create the functions / locations identified from the 3D scene" if E
                                                             else "Créer les fonctions / localisations identifiées dans la scène 3D")})
        if not p.get("ok"):
            return self._fail(p)
        lines.append("Review the proposal and click Apply (nothing is changed before)." if E else
                     "Vérifiez la proposition puis cliquez sur Appliquer (rien n'est modifié avant).")
        return "\n".join(lines)

    def _propose_locations(self, execute, actions):
        r = execute("propose_location_changes", {"actions": actions})
        if not r.get("ok"):
            return self._fail(r)
        changes = "\n".join("• " + c for c in r["data"]["changes"])
        return (f"Proposal ready:\n{changes}\nReview it and click Apply (nothing is changed before)." if self.en
                else f"Proposition prête :\n{changes}\nVérifiez-la puis cliquez sur Appliquer (rien n'est modifié avant).")

    def _docs_answer(self, raw: str, t: str, execute) -> str:
        lang = "en" if getattr(self, "en", False) else "fr"
        r = execute("search_docs", {"query": raw, "lang": lang, "limit": 3})
        hits = r.get("data") or []
        if not r.get("ok") or not hits:
            return ("Je n'ai rien trouvé à ce sujet dans la documentation. Ouvrez « Documentation » dans le bandeau, "
                    "ou reformulez avec d'autres mots." if lang == "fr" else
                    "I found nothing about this in the documentation. Open \"Documentation\" in the toolbar, "
                    "or rephrase with other words.")
        top = hits[0]
        body = _md_to_text(top["text"])
        if len(body) > 900:
            body = body[:900].rsplit(" ", 1)[0] + "…"
        head = "D'après la documentation" if lang == "fr" else "From the documentation"
        out = [f"{head} — {top['doc_title']} › {top['heading']} :", "", body]
        more = [h for h in hits[1:] if h["heading"] != top["heading"]]
        if more:
            out += ["", ("Voir aussi : " if lang == "fr" else "See also: ")
                    + " ; ".join(f"{h['doc_title']} › {h['heading']}" for h in more)]
        return "\n".join(out)

    def _history(self, execute, limit: int = 5) -> str:
        import time as _time

        E = getattr(self, "en", False)
        r = execute("get_change_history", {})
        if not r.get("ok"):
            return self._fail(r)
        rows = [h for h in (r.get("data") or {}).get("history", []) if h.get("status") == "committed"]
        if not rows:
            return "No change recorded yet." if E else "Aucune modification enregistrée pour l'instant."
        now = _time.time()
        out = [f"Last {min(limit, len(rows))} change(s) of the project ({len(rows)} revision(s) in all):" if E else
               f"{min(limit, len(rows))} dernière(s) modification(s) du projet ({len(rows)} révision(s) au total) :"]
        for h in rows[:limit]:
            what = (TOOL_EN if E else TOOL_FR).get(h.get("tool") or "", h.get("tool") or "")
            if h.get("actor") == "import" or not h.get("tool"):
                what = "project created / imported" if E else "création / import du projet"
            who = {"agent": "the assistant" if E else "l'assistant", "user": "you" if E else "vous",
                   "import": ""}.get(h.get("actor"), h.get("actor") or "")
            counts = []
            for c in h.get("changes") or []:
                word = (OP_EN if E else OP_FR).get(c["op"], c["op"])
                ent = (ENT_EN if E else ENT_FR).get(c["entity"], c["entity"].lower())
                counts.append(f"{c['count']} {ent} {word}")
            detail = ", ".join(counts[:3])
            if h.get("renames"):
                detail = ", ".join(h["renames"]) + (f" ({detail})" if detail and not detail.startswith(str(len(h["renames"]))) else "")
            ago = _ago(now - float(h.get("created_at") or now), E)
            line = f"• {ago} — {what}" + (f" ({'by ' if E else 'par '}{who})" if who else "") + (f" : {detail}" if detail and not E else f": {detail}" if detail else "")
            out.append(line)
        out.append("Full details in the History tab (each change can be undone there)." if E else
                   "Détail complet dans l'onglet Historique (chaque modification peut y être annulée).")
        return "\n".join(out)

    def _merge(self, t: str, execute) -> str:
        r = execute("list_folios", {})
        folios = r.get("data") or []
        ids = re.findall(r"\b(\d{1,3})\b", t.split("folio", 1)[1]) if "folio" in t else []
        if ids:
            chosen = [f for f in folios if str(f.get("id")) in ids]
            chosen.sort(key=lambda f: ids.index(str(f["id"])))
            prefix = None
        else:
            prefix = "puissance" if re.search(r"puissance|power", t) else "commande" if re.search(r"commande|control", t) else None
            if prefix is None:
                return ("Say which folios to merge: “merge the power folios” or “merge folios 1, 4 and 7”." if self.en else
                        "Précisez quels folios fusionner : « fusionne les folios de puissance » ou « fusionne les folios 1, 4 et 7 ».")
            chosen = [f for f in folios if _norm(str(f.get("title", ""))).startswith(prefix)]
        if len(chosen) < 2:
            return (f"At least two folios are needed to merge ({len(chosen)} found)." if self.en else
                    f"Il faut au moins deux folios à fusionner ({len(chosen)} trouvé(s)).")
        refs = [m for f in chosen for m in re.findall(r"\bM\d+\b", str(f.get("title", "")))]
        base = str(chosen[0].get("title", "")).split(" M")[0] if refs else str(chosen[0].get("title", ""))
        title = f"{base} {refs[0]}–{refs[-1]}" if len(refs) > 1 else None
        params = {"diagram_ids": [str(f["id"]) for f in chosen], "share_supply": True}
        if title:
            params["title"] = title
        r = execute("merge_diagrams", params)
        if not r.get("ok"):
            return self._fail(r)
        d = r.get("data") or {}
        sh = d.get("shared_supply") or {}
        if self.en:
            return (f"Proposal ready: folios {', '.join(params['diagram_ids'])} merged onto folio "
                    f"{params['diagram_ids'][0]} ({d.get('cols', {}).get('after')} columns), "
                    f"{len(sh.get('removed_supplies', []))} duplicate supply(ies) replaced by a shared supply. "
                    f"The following folios are renumbered.")
        return (f"Proposition prête : folios {', '.join(params['diagram_ids'])} fusionnés sur le folio "
                f"{params['diagram_ids'][0]} ({d.get('cols', {}).get('after')} colonnes), "
                f"{len(sh.get('removed_supplies', []))} arrivée(s) en double remplacée(s) par une arrivée commune. "
                f"Les folios suivants sont renumérotés.")

    _AN_TYPES = {"reserve": "issue", "reserves": "issue", "issue": "issue", "remarque": "review", "remarques": "review",
                 "remark": "review", "question": "question", "questions": "question", "note": "note", "notes": "note",
                 "decision": "decision", "action": "action", "actions": "action"}

    def _annotations(self, raw: str, t: str, execute):
        """Annotations without an LLM: « quelles réserves sont ouvertes ? », « annotations sur K1 »,
        « ajoute une réserve sur K1 : calibre à vérifier » (a proposal the person applies)."""
        E = self.en
        if re.search(r"\b(trait\w*|process\w*|execut\w*|realis\w*|handle|do)\b", t) and re.search(r"\bactions?\b|an_[0-9a-f]{12}", t):
            return self._process_action(raw, t, execute)
        m = re.search(r"\b(?:annote[rz]?|annotate|ajoute[rz]?\s+(?:une?\s+)?|add\s+(?:an?\s+)?|pose[rz]?\s+(?:une?\s+)?)"
                      r"(reserve|remarque|note|question|decision|action|issue|remark|annotation)?\s*(?:(?:sur|on|a|to)\s+)?"
                      r"(?:l['’]\s*|le\s+|la\s+|the\s+)?(?:appareil\s+|device\s+|folio\s+)?([=+]?[\w./-]+)\s*[:,-]\s*(.+)$", _norm(raw))
        if m and re.search(r"\b(annot\w*|reserve|remarque|remark|question|issue|note)\b", t):
            typ = self._AN_TYPES.get(m.group(1) or "", "note")
            # the text as typed (accents kept): what follows the first « : » / « , » / « - » after the target
            raw_text = re.split(r"\s*[:,-]\s*", raw, maxsplit=1)
            text = raw_text[1].strip() if len(raw_text) > 1 else m.group(3)
            target = re.search(r"([=+]?[\w./-]+)\s*[:,-]", raw)
            r = execute("propose_annotations", {"actions": [{"op": "create", "target": target.group(1) if target else m.group(2),
                                                             "type": typ, "text": text}]})
            if not r.get("ok"):
                return self._fail(r)
            return ("Proposed: " if E else "Proposition : ") + "; ".join(r["data"]["changes"]) + (
                ". Click Apply to record it." if E else ". Cliquez sur Appliquer pour l'enregistrer.")
        if not re.search(r"\b(annotations?|reserves?|remarques?|remarks?)\b", t):
            return None
        if not re.search(r"\b(liste\w*|quel\w*|combien|montre\w*|affiche\w*|ouvert\w*|en cours|list|which|what|show|how many|open)\b", t) \
                and not re.search(r"^(?:les\s+|the\s+)?(?:annotations?|reserves?|remarques?|remarks?)\s+(?:sur|on)\s+\S", t):
            return None
        params = {"status": "all" if re.search(r"\b(toutes|tous|all)\b", t) else "open"}
        if re.search(r"\breserves?\b", t):
            params["type"] = "issue"
        tm = re.search(r"\b(?:sur|on)\s+(?:l['’]\s*|le\s+|la\s+|the\s+)?([=+]?[\w./-]+)", raw)
        if tm and tm.group(1).lower() not in ("le", "la", "les", "the", "projet", "project"):
            params["target"] = tm.group(1)
            params["include_contents"] = True
        r = execute("get_annotations", params)
        if not r.get("ok"):
            return self._fail(r)
        d = r["data"]
        rows = d["annotations"]
        if not rows:
            return "No annotation matches." if E else "Aucune annotation ne correspond."
        head = (f"{d['totals']['total']} annotation(s), {d['totals']['open']} open:" if E else
                f"{d['totals']['total']} annotation(s), dont {d['totals']['open']} ouverte(s) :")
        lines = [f"- [{a['type']}/{a['status']}] {a['on']} — {a['text'][:120]}" + (f" (→ {a['assignee']})" if a["assignee"] else "")
                 for a in rows[:15]]
        return "\n".join([head] + lines)

    def _process_action(self, raw: str, t: str, execute):
        """« Traite les actions » / « traite l'action an_… »: the next open action annotation is
        read (work_on_annotation) and its text handled as a request; the change it produces is
        linked to the annotation (applied by the person). One action per message."""
        E = self.en
        if getattr(self, "_nested", False):
            return None
        m = re.search(r"an_[0-9a-f]{12}", raw)
        r = execute("get_annotations", {"type": "action", "status": "open"})
        if not r.get("ok"):
            return self._fail(r)
        rows = sorted(r["data"]["annotations"], key=lambda a: a.get("created_at", 0))  # the oldest first
        todo = [a for a in rows if a["status"] == "open"]
        # the actions already tried in this conversation come last (one the offline mode cannot do does not block the others)
        tried = set()
        store, session = getattr(execute, "store", None), getattr(execute, "session", None)
        if store is not None and session:
            for msg in store.get_assistant_messages(session["id"]):
                if msg["role"] == "turn":
                    for st in msg["content"].get("steps", []):
                        if st.get("tool") == "work_on_annotation":
                            tried.add((st.get("input") or {}).get("id"))
        todo.sort(key=lambda a: a["id"] in tried)
        pick = m.group(0) if m else (todo[0]["id"] if todo else None)
        if not pick:
            return ("No open action to process." if E else "Aucune action ouverte à traiter.") + (
                f" ({len(rows)} in progress)" if E and rows else f" ({len(rows)} en cours)" if rows else "")
        w = execute("work_on_annotation", {"id": pick})
        if not w.get("ok"):
            return self._fail(w)
        a = w["data"]
        turn = getattr(execute, "turn", None) or {}
        before = len(turn.get("proposals", [])) + len(turn.get("committed", []))
        saved = (self.en, getattr(self, "lang", "fr"))
        self._nested = True
        try:
            answer, _ = self.run([], a["text"] or a["title"], execute, "")
        finally:
            self._nested = False
            self.en, self.lang = saved
        done = len(turn.get("proposals", [])) + len(turn.get("committed", [])) - before
        left = max(0, len(todo) - (1 if any(x["id"] == pick for x in todo) else 0))
        head = (f"Action “{a['text'] or a['title']}” on {a['on']['kind']} {a['on']['label']}: " if E else
                f"Action « {a['text'] or a['title']} » sur {a['on']['label']} : ")
        if not done:
            turn.pop("annotation_id", None)
            return head + ("the offline mode cannot do it: use the Claude assistant (⚙ Settings) or make the change by hand."
                           if E else "le mode hors-ligne ne sait pas la réaliser : utilisez l'assistant Claude (⚙ Réglages) "
                           "ou faites la modification à la main.")
        nxt = ((f" Then {left} other open action(s): ask “process the next action” once this change is applied." if left else "")
               if E else (f" Restent {left} action(s) ouverte(s) : demandez « traite l'action suivante » une fois cette "
                          "modification appliquée." if left else ""))
        return head + answer + nxt

    def _fail(self, r):
        e = (r.get("errors") or [{}])[0]
        return (f"Not possible: {e.get('code')} — {e.get('message')}" if getattr(self, "en", False) else
                f"Impossible : {e.get('code')} — {e.get('message')}")

    def _circuits(self, t: str) -> list:
        out = []
        clauses = re.split(r"\s*(?:;|\bpuis\b|\bthen\b|\bet\b(?=\s+(?:un|une|deux|trois|quatre|cinq|six|\d)\b)"
                           r"|\band\b(?=\s+(?:a|an|one|two|three|four|five|six|\d)\b)"
                           r"|\b(?:and|et|with|avec)\b(?=\s+(?:(?:a|an|une?|l')\s*)?(?:alim|power\s+supply|lighting|eclairage"
                           r"|24\s*v(?!\s*(?:ac|dc|~)?\s*control)))"
                           r"|\+)\s*", t)
        for c in clauses:
            item = self._circuit(c)
            if item:
                out.append(item)
        return out

    def _circuit(self, c: str):
        power = re.search(r"(\d+(?:[.,]\d+)?)\s*kw", c)
        watts = None if power else re.search(r"(?<![\d.,])(\d+(?:[.,]\d+)?)\s*w\b", c)  # "750 W"
        ctrl = (re.search(r"commande\s+(?:en\s+)?(24|230)\s*v\s*(ac|dc|~)?", c)
                or re.search(r"(24|230)\s*v\s*(ac|dc|~)?\s+control|control\s+(?:voltage\s+)?(?:of\s+)?(24|230)\s*v\s*(ac|dc)?", c))
        # the control voltage ("commande 230 V") is not the supply voltage
        rest = c[:ctrl.start()] + " " + c[ctrl.end():] if ctrl else c
        volt = re.search(r"(\d{3})\s*v\b(?!\s*(?:ac|dc|~))", rest)
        motorish = re.search(r"moteur|depart|dol|demarrage|\bmotors?\b|starters?\b|direct[- ]on[- ]line|engines?", c)
        if re.search(r"invers|deux sens|2 sens|avant\s*/?\s*arriere|reversing", c):
            p = {}
            if power: p["power_kw"] = _float(power.group(1))
            elif watts: p["power_kw"] = _float(watts.group(1)) / 1000.0
            if volt: p["voltage"] = int(volt.group(1))
            n = _count_before(c, r"(?:inverseurs?|departs?|moteurs?|reversing|reversers?|motors?|starters?)")
            if n: p["count"] = n
            if ctrl:
                v, kind = (ctrl.group(1), ctrl.group(2)) if ctrl.group(1) else (ctrl.group(3), ctrl.group(4))
                p["control_voltage"] = v + "V" + ("DC" if kind == "dc" else "AC")
            return ("reversing_starter", p)
        if re.search(r"alim\w*\s*(?:de\s+)?24|24\s*v\s*dc|24\s*vcc|alimentation (?:continue|dc)|power\s+supply", c) and not motorish:
            p = {}
            a = re.search(r"(\d+(?:[.,]\d+)?)\s*a\b", c)
            if a: p["psu_current"] = _float(a.group(1))
            return ("psu_24vdc", p)
        if re.search(r"eclairage|lighting|\blampes?\b", c) and not motorish:
            n = _count_before(c, r"(?:lampes?|points? lumineux|luminaires?|lamps?|lights?)")
            return ("lighting", {"lamps": n} if n else {})
        if motorish and (power or re.search(r"direct|depart|dol|demarrage|starter", c)):
            p = {}
            if power: p["power_kw"] = _float(power.group(1))
            elif watts: p["power_kw"] = _float(watts.group(1)) / 1000.0
            if volt: p["voltage"] = int(volt.group(1))
            n = _count_before(c, r"(?:departs?|moteurs?|demarrages?|motors?|starters?|direct)")
            if n: p["count"] = n
            if ctrl:
                v, kind = (ctrl.group(1), ctrl.group(2)) if ctrl.group(1) else (ctrl.group(3), ctrl.group(4))
                p["control_voltage"] = v + "V" + ("DC" if kind == "dc" else "AC")
            if re.search(r"sans\s+voyant|without\s+(?:a\s+|pilot\s+)?(?:lamp|light)", c): p["pilot_lamp"] = False
            if re.search(r"(sur\s+un\s+(seul\s+)?(meme\s+)?folio|meme\s+folio|regroup|group|single\s+(folio|sheet)|one\s+(folio|sheet)"
                         r"|same\s+(folio|sheet)|folio\s+commun)", c):
                p["layout"] = "grouped"
            return ("dol_starter", p)
        return None


MANAGE_Q_RE = re.compile(r"avancement|resume\s+(du|le)\s+projet|sous-projets?|point\s+d.avancement|risques?\s+sur\s+le\s+planning|sub-?projects?|schedule|en\s+retard|\btaches?\b|\bjalons?\b|\blivrables?\b|planning|"
                         r"progress|overdue|late\s+tasks|\btasks?\b|milestones?|deliverables?|project\s+(status|summary)")


PORTFOLIO_RE = re.compile(r"portefeuille|quels\s+projets|tous\s+(les\s+)?projets|ensemble\s+des\s+projets|tous\s+projets|"
                          r"portfolio|which\s+projects|all\s+(the\s+)?projects")


def _portfolio_summary(d: dict, en: bool) -> str:
    """The EtapX Manage dashboard, in words (no LLM)."""
    ps, today = d["projects"], d["today"]
    late = sorted([p for p in ps if p["tasks"]["overdue"]], key=lambda p: -p["tasks"]["overdue"])
    over = [p for p in ps if p["due_date"] and p["due_date"] < today and p["status"] != "delivered"]
    nexts = sorted([p for p in ps if p["next_milestone"] and p["next_milestone"].get("due_date")],
                   key=lambda p: p["next_milestone"]["due_date"])[:5]
    if en:
        out = [f"{d['count']} active project(s), {sum(1 for p in ps if p['schematic'])} schematic."]
        out.append("Late tasks: " + (", ".join(f"{p['title']} ({p['tasks']['overdue']})" for p in late[:8]) if late else "none") + ".")
        out.append("Past their due date: " + (", ".join(p["title"] for p in over[:8]) if over else "none") + ".")
        if nexts:
            out.append("Next milestones: " + "; ".join(f"{p['title']} — {p['next_milestone']['title']} ({p['next_milestone']['due_date']})" for p in nexts) + ".")
        out.append("To have the priorities analysed, set up Claude or LiteLLM (⚙ Settings).")
    else:
        out = [f"{d['count']} projet(s) actif(s), dont {sum(1 for p in ps if p['schematic'])} schématique(s)."]
        out.append("Tâches en retard : " + (", ".join(f"{p['title']} ({p['tasks']['overdue']})" for p in late[:8]) if late else "aucune") + ".")
        out.append("Échéance dépassée : " + (", ".join(p["title"] for p in over[:8]) if over else "aucun projet") + ".")
        if nexts:
            out.append("Prochains jalons : " + " ; ".join(f"{p['title']} — {p['next_milestone']['title']} ({p['next_milestone']['due_date']})" for p in nexts) + ".")
        out.append("Pour faire analyser les priorités, configurez Claude ou LiteLLM (⚙ Réglages).")
    return "\n".join(out)


def _manage_summary(d: dict, en: bool) -> str:
    """Progress of the project from the management data (no LLM)."""
    sh, ind = d["sheet"], d["indicators"]
    st_names = ({"draft": "draft", "in_progress": "in progress", "review": "in review", "delivered": "delivered"} if en else
                {"draft": "brouillon", "in_progress": "en cours", "review": "en validation", "delivered": "livré"})
    sh = dict(sh, status=st_names.get(sh.get("status"), sh.get("status")))
    today = d.get("today") or ""
    late = [x for x in d["tasks"] if x.get("status") != "done" and x.get("due_date") and x["due_date"] < today]
    open_t = [x for x in d["tasks"] if x.get("status") != "done"]
    nm, v, dl = ind.get("next_milestone"), ind.get("version"), ind["deliverables"]
    if en:
        out = [f"Project “{d['title']}” — status {sh.get('status')}" + (f", due {sh['due_date']}" if sh.get("due_date") else "") + "."]
        out.append(f"Tasks: {len(open_t)} open out of {len(d['tasks'])}" + (f", {len(late)} late: " + ", ".join(x["title"] for x in late[:8]) if late else "") + ".")
        out.append(f"Next milestone: {nm['title']} ({nm.get('due_date') or 'no date'})" + (" — late" if nm.get("late") else "") + "." if nm else "No milestone pending.")
        out.append(f"Deliverables: {dl['issued']} issued out of {dl['total']}, {dl['approved']} approved.")
        out.append(f"Latest version: {v['label']}" + (" (the schematic has changed since)." if v["changed_since"] else " (up to date).") if v else "No version yet.")
        out.append("To have the planning or a document analysed and completed, set up Claude or LiteLLM (⚙ Settings).")
    else:
        out = [f"Projet « {d['title']} » — statut {sh.get('status')}" + (f", échéance {sh['due_date']}" if sh.get("due_date") else "") + "."]
        out.append(f"Tâches : {len(open_t)} ouverte(s) sur {len(d['tasks'])}" + (f", {len(late)} en retard : " + ", ".join(x["title"] for x in late[:8]) if late else "") + ".")
        out.append(f"Prochain jalon : {nm['title']} ({nm.get('due_date') or 'sans date'})" + (" — en retard" if nm.get("late") else "") + "." if nm else "Aucun jalon en attente.")
        out.append(f"Livrables : {dl['issued']} émis sur {dl['total']}, {dl['approved']} validé(s).")
        out.append(f"Dernière version : {v['label']}" + (" (le schéma a changé depuis)." if v["changed_since"] else " (à jour).") if v else "Aucune version pour l'instant.")
        out.append("Pour faire analyser un document ou compléter le planning, configurez Claude ou LiteLLM (⚙ Réglages).")
    return "\n".join(out)


HISTORY_RE = re.compile(r"what\s+(has\s+)?changed|recent\s+changes|latest\s+(revisions|changes)|change\s+history|\bhistory\b"
                        r"|qu'?est[- ]ce\s+qui\s+a\s+change|derni\w*\s+(modif\w*|revisions?|changements?)|historique"
                        r"|modifications?\s+recentes?|changements?\s+recents?")

TOOL_FR = {"create_project": "création du projet", "generate_circuit": "circuits générés", "merge_diagrams": "folios fusionnés", "rename_reference": "repère renommé",
           "create_device": "symbole ajouté", "delete_device": "symbole supprimé", "delete_devices": "symboles supprimés",
           "connect": "raccordement", "disconnect": "raccordement supprimé", "move_devices": "symboles déplacés",
           "create_diagram": "folio ajouté", "delete_diagram": "folio supprimé", "update_folio": "cartouche modifié",
           "set_element_info": "informations d'élément", "autonumber_conductors": "fils numérotés",
           "autonumber_devices": "éléments numérotés", "set_conductor_properties": "propriétés de fil",
           "duplicate_device": "symbole dupliqué", "paste_devices": "collage", "search_replace": "rechercher / remplacer",
           "select_component": "article affecté", "update_device": "élément modifié", "reset_conductors": "tracé des fils réinitialisé"}
TOOL_EN = {"create_project": "project created", "generate_circuit": "circuits generated", "merge_diagrams": "folios merged", "rename_reference": "reference renamed",
           "create_device": "symbol added", "delete_device": "symbol deleted", "delete_devices": "symbols deleted",
           "connect": "connection", "disconnect": "connection removed", "move_devices": "symbols moved",
           "create_diagram": "folio added", "delete_diagram": "folio deleted", "update_folio": "title block changed",
           "set_element_info": "element information", "autonumber_conductors": "wires numbered",
           "autonumber_devices": "elements numbered", "set_conductor_properties": "wire properties",
           "duplicate_device": "symbol duplicated", "paste_devices": "paste", "search_replace": "search / replace",
           "select_component": "part assigned", "update_device": "element changed", "reset_conductors": "wire paths reset"}
OP_FR = {"create": "ajouté(s)", "delete": "supprimé(s)", "update": "modifié(s)", "move": "déplacé(s)"}
OP_EN = {"create": "added", "delete": "deleted", "update": "changed", "move": "moved"}
ENT_FR = {"Device": "symbole(s)", "Conductor": "conducteur(s)", "Folio": "folio(s)", "Reference": "repère(s)",
          "Diagram": "folio(s)", "Text": "texte(s)", "Shape": "forme(s)"}
ENT_EN = {"Device": "symbol(s)", "Conductor": "conductor(s)", "Folio": "folio(s)", "Reference": "reference(s)",
          "Diagram": "folio(s)", "Text": "text(s)", "Shape": "shape(s)"}


def _ago(seconds: float, en: bool) -> str:
    s = max(0, int(seconds))
    if s < 60:
        return "just now" if en else "à l'instant"
    for size, fr, e in ((86400, "j", "d"), (3600, "h", "h"), (60, "min", "min")):
        if s >= size:
            n = s // size
            return f"{n} {e} ago" if en else f"il y a {n} {fr}"
    return ""


# "what are the folios of the project?" is a question about THIS project, not about using Electra
PROJECT_Q_RE = re.compile(r"^\s*(what\s+are\s+the|which|quels?\s+sont|quelles?\s+sont|list)\b.*"
                          r"\b(folios?|sheets?|terminals?|bornes?|contactors?|contacteurs?)\b")

HOWTO_RE = re.compile(
    r"^\s*(comment\b|ou\s+(se\s+trouve|trouver|est|sont)\b|a\s+quoi\s+sert|qu'?est[- ]ce\s+qu|c'est\s+quoi|"
    r"pourquoi\b|explique|aide\b|documentation|doc\b|est[- ]il\s+possible|peut[- ]on\b|puis[- ]je\b|"
    r"how\b(?!\s+many)|explain\b|what\s+(is|are|does)\b|where\b|why\b|can\s+i\b|is\s+there\b|help\b)")


def _md_to_text(md: str) -> str:
    """Markdown section -> readable plain text for the chat bubble."""
    lines = []
    for line in md.splitlines():
        line = re.sub(r"\*\*([^*]+)\*\*", r"\1", line)
        line = re.sub(r"`([^`]+)`", r"\1", line)
        if re.match(r"^\s*\|?\s*-{3,}", line):
            continue
        if line.strip().startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            line = " — ".join(c for c in cells if c)
        line = re.sub(r"^\s*[-*]\s+", "• ", line)
        lines.append(line.rstrip())
    return re.sub(r"\n{3,}", "\n\n", "\n".join(lines)).strip()


def _extract_original(raw: str, normalized_piece: str) -> str:
    """Recover the user's own spelling (accents, case) of a normalised slice."""
    if not normalized_piece.strip():
        return ""
    nraw = _norm(raw)
    i = nraw.find(normalized_piece.strip())
    return raw[i:i + len(normalized_piece.strip())] if i >= 0 else normalized_piece


def _summary_en(d: dict) -> str:
    if d.get("summary_en"):
        return d["summary_en"]
    rec = d.get("recipe")
    names = [RECIPE_EN.get(r, r) for r in (rec if isinstance(rec, list) else [rec] if rec else [])]
    if not names:
        return d.get("summary") or ""
    head = " + ".join(names)
    return (f"{head}: {len(d.get('folios') or [])} folio(s), {len(d.get('devices') or [])} symbols, "
            f"{d.get('conductor_count', 0)} conductors ({', '.join(d.get('labels') or [])})")


def _locations_summary(d: dict, en: bool) -> str:
    """Functions (=) and locations (+) of the project (EtapX Model), no LLM."""
    fns, locs = d["functions"], d["locations"]
    if not fns and not locs:
        return ("No function (=) nor location (+) in this project yet." if en
                else "Aucune fonction (=) ni localisation (+) dans ce projet pour l'instant.")
    def row(x, other):
        lab = f" — {x['label']}" if x["label"] else ""
        cross = f" [{', '.join(x[other])}]" if x[other] else ""
        return f"• {x['code']}{lab} ({x['devices']} {'device(s)' if en else 'appareil(s)'}){cross}"
    out = [(f"Functions (=), what the devices are for — {len(fns)}:" if en else f"Fonctions (=), à quoi servent les appareils — {len(fns)} :")]
    out += [row(x, "locations") for x in fns] or ["• —"]
    out.append(f"Locations (+), where they are mounted — {len(locs)}:" if en else f"Localisations (+), où ils sont montés — {len(locs)} :")
    out += [row(x, "functions") for x in locs] or ["• —"]
    if d.get("scene"):
        out.append(f"3D scene: {d['scene']['model']['name']}." if en else f"Scène 3D : {d['scene']['model']['name']}.")
    return "\n".join(out)


def _locations_scene_summary(d: dict, en: bool) -> str:
    """Which functions / locations are (not) shown in the project's 3D scene."""
    if not d.get("scene"):
        return ("No 3D scene is associated with this project: associate a .glb file with it in EtapX 3DInsight." if en
                else "Aucune scène 3D n'est associée à ce projet : associez-lui un fichier .glb dans EtapX 3DInsight.")
    rows = [(x["code"], x.get("scene_object")) for x in d["functions"] + d["locations"]]
    missing = [c for c, o in rows if not o]
    shown = [f"{c} → {o}" for c, o in rows if o]
    name = d["scene"]["model"]["name"]
    if en:
        out = f"3D scene: {name}. " + (f"Not visible ({len(missing)}): {', '.join(missing)}." if missing else "Every function and location is visible.")
        return out + (f"\nVisible: {'; '.join(shown)}." if shown else "") + (
            "\nTo show one, give it the name of an object of the scene (Edit › Object of the 3D scene)." if missing else "")
    out = f"Scène 3D : {name}. " + (f"Non visibles ({len(missing)}) : {', '.join(missing)}." if missing else "Toutes les fonctions et localisations sont visibles.")
    return out + (f"\nVisibles : {'; '.join(shown)}." if shown else "") + (
        "\nPour en montrer une, choisissez un objet de la scène (Modifier › Objet de la scène 3D)." if missing else "")
