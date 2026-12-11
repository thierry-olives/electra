"""Language of a user message (Agent 6, v0.3.8).

The assistant answers in the language the person writes (or dictates) in.
The LLM backends detect it themselves; this small, deterministic guesser is
used by the offline planner and to tell the LLM which language the UI is in
when a message is too short to tell (« DRC », « KM1 → KM2 »).

detect(text) -> "fr" | "en" | "de" | "es" | "it" | None (not enough evidence).
"""

from __future__ import annotations

import re
import unicodedata

SUPPORTED = ("fr", "en", "de", "es", "it")

_WORDS = {
    "fr": """le la les un une des du de et est sont avec pour dans sur au aux ce cette ces qui que quoi
             combien comment pourquoi ou je tu il nous vous ajoute ajouter cree creer fais lance renomme
             fusionne affiche liste moteur moteurs depart departs folio folios alimentation eclairage
             borne bornes contacteur contacteurs nomenclature projet voyant sans puis mon ma mes quel quels
             quelle sert peux peut veux svp merci bonjour""",
    "en": """the a an and is are with for in on of to this that these what which how why where who
             many much can could please add create make run rename merge show list motor motors starter
             starters sheet supply lighting terminal terminals contactor contactors bill materials project
             lamp without then my i you it do does hello thanks new direct online reversing power""",
    "de": """der die das ein eine und ist sind mit fur im auf zu dieses wie viele warum wo was ich du
             bitte erstelle erstellen hinzufugen fuge motor motoren blatt blatter netzteil beleuchtung
             klemme klemmen schutz schutze stuckliste projekt umbenennen zusammenfuhren zeige danke hallo""",
    "es": """el la los las un una y es son con para en de del que como cuantos cuantas por donde yo
             crea crear anade agregar motor motores arranque hoja hojas fuente alimentacion alumbrado
             borne bornes contactor contactores proyecto renombra fusiona muestra lista gracias hola""",
    "it": """il lo la gli le un una e sono con per nel sul di del che come quanti quante perche dove io
             crea creare aggiungi motore motori avviamento foglio fogli alimentatore illuminazione
             morsetto morsetti contattore contattori progetto rinomina unisci mostra elenco grazie ciao""",
}
_SETS = {k: set(v.split()) for k, v in _WORDS.items()}


def _norm(s: str) -> str:
    s = unicodedata.normalize("NFD", (s or "").lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def detect(text: str):
    words = re.findall(r"[a-z]+", _norm(text))
    if not words:
        return None
    scores = {lang: sum(1 for w in words if w in s) for lang, s in _SETS.items()}
    # French typography / apostrophes are strong hints
    raw = (text or "").lower()
    if re.search(r"[«»]|\b(qu|l|d|j|c|n|s)'", raw) or re.search(r"[éèêàùç]", raw):
        scores["fr"] += 2
    if re.search(r"[äöüß]", raw):
        scores["de"] += 2
    if re.search(r"[ñ¿¡]", raw):
        scores["es"] += 2
    best = max(scores, key=scores.get)
    ranked = sorted(scores.values(), reverse=True)
    if ranked[0] == 0 or ranked[0] == ranked[1]:
        return None
    return best


def resolve(text: str, ui_lang=None) -> str:
    """Language to answer in: the message's, else the UI's, else French."""
    ui = ui_lang if ui_lang in SUPPORTED else None
    return detect(text) or ui or "fr"


NAMES = {"fr": "français", "en": "anglais (English)", "de": "allemand (Deutsch)",
         "es": "espagnol (español)", "it": "italien (italiano)"}


# Messages the assistant itself adds to a reply (not written by the LLM).
MESSAGES = {
    "max_steps": {"fr": "(Nombre maximal d'étapes atteint pour ce tour.)",
                  "en": "(Maximum number of steps reached for this turn.)",
                  "de": "(Maximale Anzahl von Schritten für diese Runde erreicht.)",
                  "es": "(Se alcanzó el número máximo de pasos para este turno.)",
                  "it": "(Numero massimo di passaggi raggiunto per questo turno.)"},
    "llm_error": {"fr": "Le service LLM n'a pas répondu ({err}). Aucune modification n'a été faite par ce tour "
                        "au-delà des étapes listées.",
                  "en": "The LLM service did not answer ({err}). Nothing was changed by this turn beyond the steps listed.",
                  "de": "Der LLM-Dienst hat nicht geantwortet ({err}). In dieser Runde wurde nichts geändert außer "
                        "den aufgeführten Schritten.",
                  "es": "El servicio LLM no respondió ({err}). Este turno no hizo ningún cambio aparte de los pasos indicados.",
                  "it": "Il servizio LLM non ha risposto ({err}). Questo turno non ha modificato nulla oltre ai passaggi elencati."},
    "files_only": {"fr": "Voici le(s) fichier(s) joint(s).", "en": "Here are the attached file(s).",
                   "de": "Hier sind die angehängten Dateien.", "es": "Aquí están los archivos adjuntos.",
                   "it": "Ecco i file allegati."},
}


def msg(key: str, lang, **kw) -> str:
    table = MESSAGES[key]
    return table.get(lang if lang in table else "en").format(**kw)
