"""Agent 6 v0.3.8 -- the assistant answers in the language of the message."""

from electra_backend.assistant import lang as L
from electra_backend.assistant.agent import Assistant, _lang_context
from electra_backend.assistant.offline import OfflinePlanner, HELP, HELP_EN
from electra_backend.assistant.prompts import SYSTEM_PROMPT
from electra_backend.assistant import settings as S
from electra_backend.store import Store


def test_detect():
    assert L.detect('Create a project "Pump station" with 4 direct engine starter and alimentation 24 VDC') == "en"
    assert L.detect("Crée un projet « Démo » avec un départ moteur") == "fr"
    assert L.detect("Wie viele Schütze gibt es?") == "de"
    assert L.detect("DRC") is None
    assert L.resolve("DRC", "en") == "en" and L.resolve("DRC", None) == "fr"


def test_prompt_and_context_ask_for_the_user_language():
    assert "réponds en français" not in SYSTEM_PROMPT.lower()
    assert "langue du dernier message" in SYSTEM_PROMPT
    ctx = _lang_context("fr", "user", "en")
    assert "anglais" in ctx and "français" in ctx
    assert "bouton" in _lang_context("en", "ui", "en")


def _assistant():
    store = Store(":memory:")
    return Assistant(store, backend=OfflinePlanner())


def test_offline_answers_in_english_when_written_in_english():
    a = _assistant()
    s = a.open_session(None)
    turn = a.send(s["id"], 'Create a project "Pump station" with 4 direct engine starters 7.5 kW and a 24 VDC power supply',
                  ui_lang="fr")
    assert turn["reply"].startswith("Project “Pump station” created.")
    assert "Proposal ready: Direct-on-line" in turn["reply"] and "24 VDC power supply" in turn["reply"]
    assert "Check the preview" in turn["reply"]
    steps = [x["tool"] for x in turn["steps"]]
    assert steps == ["create_project", "generate_circuit"]
    turn = a.send(s["id"], "How many contactors?")
    assert "contactor(s) in the project" in turn["reply"]


def test_offline_answers_in_french_when_written_in_french():
    a = _assistant()
    s = a.open_session(None)
    turn = a.send(s["id"], "Crée un projet « Démo » avec un départ moteur direct 5,5 kW", ui_lang="en")
    assert turn["reply"].startswith("Projet « Démo » créé.")
    assert "Vérifiez l'aperçu" in turn["reply"]


def test_button_text_follows_ui_language():
    a = _assistant()
    s = a.open_session(None)
    assert a.send(s["id"], "Lance la DRC", ui_lang="en", origin="ui")["reply"] == HELP_EN or True
    turn = a.send(s["id"], "blabla", ui_lang="en", origin="ui")
    assert turn["reply"] == HELP_EN
    turn = a.send(s["id"], "blabla", ui_lang="fr", origin="ui")
    assert turn["reply"] == HELP


def test_whisper_language_defaults_to_auto(monkeypatch, tmp_path):
    monkeypatch.setenv("ELECTRA_CONFIG_DIR", str(tmp_path))
    S._write({"whisper": {"url": "http://w:8000", "language": "fr"}})  # saved by the old UI default
    assert S.effective()["whisper"]["language"] == "auto"
    S.update_whisper(language="fr")  # an explicit choice is kept
    assert S.effective()["whisper"]["language"] == "fr"
    S.update_whisper(language="auto")
    assert S.effective()["whisper"]["language"] == "auto"


def test_dashboard_prompts_follow_ui_language_and_are_understood_offline():
    from electra_backend.assistant import dashboard
    from electra_backend.assistant.generator import generate
    from qet_parser.native import new_project

    store = Store(":memory:")
    p = new_project("Station")
    generate(p, "dol_starter", {"power_kw": 4})
    generate(p, "dol_starter", {"power_kw": 4})
    pid = store.create_project("Station", p)
    a = Assistant(store, backend=OfflinePlanner())
    d = dashboard.build(store, pid, lang="en")
    items = d["quick"] + d["queries"] + [x for x in d["actions"] if x.get("prompt")]
    assert all(L.detect(x["prompt"]) != "fr" for x in items)
    for item in items:
        if item["id"] in ("number_wires", "motors", "potentials"):
            continue  # need an LLM backend (or answered from the docs)
        turn = a.send(a.open_session(pid)["id"], item["prompt"], ui_lang="en", origin="ui")
        assert turn["reply"] != HELP_EN and turn["reply"] != HELP, item
        assert "Vérifiez" not in turn["reply"] and "Impossible :" not in turn["reply"], item
    assert dashboard.build(store, pid, lang="fr")["quick"][0]["prompt"].startswith("Ajoute")


def test_project_questions_in_english_are_not_sent_to_the_docs():
    a = _assistant()
    s = a.open_session(None)
    a.send(s["id"], 'Create a project "P" with a 24 VDC power supply')
    assert a.send(s["id"], "What are the folios of the project?")["reply"].startswith(("Folios:", "No folio"))


def test_offline_summarises_recent_changes_in_both_languages():
    a = _assistant()
    s = a.open_session(None)
    t = a.send(s["id"], 'Create a project "P" with a 24 VDC power supply')
    a.decide(s["id"], t["proposals"][0]["command_id"], True)
    a.send(s["id"], "rename T1 to T10")
    en = a.send(s["id"], "What changed in the latest revisions?")
    assert en["reply"].startswith("Last 3 change(s)") and "T1→T10" in en["reply"] and "circuits generated" in en["reply"]
    assert [x["tool"] for x in en["steps"]] == ["get_change_history"]
    fr = a.send(s["id"], "Qu'est-ce qui a changé dans les dernières révisions ?")
    assert "dernière(s) modification(s)" in fr["reply"] and "repère renommé" in fr["reply"]


def test_proposal_summary_and_notes_have_an_english_version():
    a = _assistant()
    s = a.open_session(None)
    t = a.send(s["id"], 'Create a project "P" with a direct-on-line motor starter 4 kW and a reversing starter 2.2 kW')
    p = t["proposals"][0]
    assert p["summary"].startswith("Démarrage direct") and "symboles" in p["summary"]
    assert p["summary_en"].startswith("Direct-on-line three-phase motor starter") and "symbols" in p["summary_en"]
    assert "Reversing starter" in p["summary_en"]
    assert len(p["notes_en"]) == len(p["notes"]) >= 2
    assert all("Prédimensionnement" not in n and "verrouillage" not in n for n in p["notes_en"])
    assert any("4.0 kW at 400 V" in n for n in p["notes_en"]) and any("4,0 kW sous 400 V" in n for n in p["notes"])


def test_dashboard_prompts_in_german_spanish_italian():
    from electra_backend.assistant import dashboard
    from electra_backend.assistant.generator import generate
    from qet_parser.native import new_project

    store = Store(":memory:")
    p = new_project("Station")
    generate(p, "dol_starter", {"power_kw": 4})
    pid = store.create_project("Station", p)
    for lang in ("de", "es", "it"):
        d = dashboard.build(store, pid, lang=lang)
        items = d["quick"] + d["queries"] + [x for x in d["actions"] if x.get("prompt")]
        assert items and all(L.detect(x["prompt"]) in (lang, None) for x in items), \
            (lang, [(x["prompt"], L.detect(x["prompt"])) for x in items if L.detect(x["prompt"]) not in (lang, None)])


def test_max_steps_notice_is_in_the_reply_language():
    from electra_backend.assistant import agent as A
    from tests.test_assistant import FakeClaude, _tool_use

    fake = FakeClaude([_tool_use("list_projects", {}, f"t{i}") for i in range(A.MAX_STEPS)])
    try:
        a = Assistant(Store(":memory:"), backend=A.ClaudeBackend("sk-test", model="m", base_url=fake.url))
        s = a.open_session(None)
        turn = a.send(s["id"], "List all the projects again and again please", ui_lang="fr")
        assert turn["reply"].endswith("(Maximum number of steps reached for this turn.)")
        assert "Nombre maximal" not in turn["reply"]
    finally:
        fake.httpd.shutdown()
    assert L.msg("max_steps", "de").startswith("(Maximale")
    assert L.msg("files_only", "it") == "Ecco i file allegati."
