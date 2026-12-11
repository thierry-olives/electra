"""Object lifecycles (EtapX Manage): states, promote / demote transitions, applied per object type.

A lifecycle = an ordered list of states and the transitions allowed between them. It is assigned to
an object TYPE (project, task, annotation, part...); every object of that type then has a lifecycle
state, which replaces the type's own status: the native status (meta.status of a project, status of a
task or of an annotation...) follows the state's CATEGORY, so every count, filter and rule that reads
the native status keeps working. A change of the native status made elsewhere (an older screen, the
assistant, an annotation verified...) brings the state back in line (`state_of` re-derives it).

Transitions are checked by a deterministic engine (`check_transition`): conditions such as "no DRC
error", "every task done", "no open annotation"; a comment may be required; a locked state makes the
object read-only in EtapX Manage. Every change of state is recorded (`lifecycle_events`).

The AI assistant reads lifecycles and proposes changes (definitions, assignments, transitions); the
person applies them (agent.py, kind "lifecycle").
"""

from __future__ import annotations

import json
import re
import time
import uuid
from typing import Optional

from . import errors as E
from .errors import ApiError

SCHEMA = """
CREATE TABLE IF NOT EXISTS lifecycles (
    id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    data_json TEXT NOT NULL,
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS lifecycle_assignments (
    object_type TEXT PRIMARY KEY,
    lifecycle_id TEXT NOT NULL,
    assigned_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS lifecycle_states (
    ref TEXT PRIMARY KEY,
    object_type TEXT NOT NULL,
    lifecycle_id TEXT NOT NULL,
    state TEXT NOT NULL,
    updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS lifecycle_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ref TEXT NOT NULL,
    object_type TEXT NOT NULL,
    lifecycle_id TEXT NOT NULL,
    from_state TEXT NOT NULL DEFAULT '',
    to_state TEXT NOT NULL,
    transition TEXT NOT NULL DEFAULT '',
    kind TEXT NOT NULL DEFAULT '',
    comment TEXT NOT NULL DEFAULT '',
    actor_json TEXT NOT NULL DEFAULT '{}',
    at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS lifecycle_events_ref ON lifecycle_events(ref);
"""
_ready = {}  # id(connection) -> that connection (kept, so that its id is never reused by another database)


def _schema(store):
    conn = store.conn
    if _ready.get(id(conn)) is conn:
        return
    with store._lock:
        conn.executescript(SCHEMA)
        # one type "business_object" for the objects of the Digital twin (2026-11-13): a lifecycle assigned to one
        # of their former types (equipment, terminal_strip...) becomes that of the business objects
        old = [r for r in conn.execute("SELECT object_type, lifecycle_id FROM lifecycle_assignments ORDER BY assigned_at").fetchall()
               if r[0] in OBJECT_KINDS]
        if old:
            if not conn.execute("SELECT 1 FROM lifecycle_assignments WHERE object_type='business_object'").fetchone():
                conn.execute("INSERT INTO lifecycle_assignments(object_type, lifecycle_id, assigned_at) VALUES ('business_object', ?, ?)",
                             (old[0][1], time.time()))
            conn.executemany("DELETE FROM lifecycle_assignments WHERE object_type=?", [(r[0],) for r in old])
        conn.execute("UPDATE lifecycle_states SET object_type='business_object' WHERE object_type IN (%s)"
                     % ",".join("?" * len(OBJECT_KINDS)), OBJECT_KINDS)
        conn.commit()
    _ready[id(conn)] = conn
    _seed(store)
    _translate_seeded(store)


def _bad(msg):
    raise ApiError(E.VALIDATION_ERROR, msg)


# ---------------------------------------------------------------------------------- object types
# category of a state -> the native status of each type (None: the type has no native status)
CATEGORIES = ("new", "in_progress", "review", "done", "cancelled")
NATIVE = {
    "project": {"new": "draft", "in_progress": "in_progress", "review": "review", "done": "delivered", "cancelled": "delivered"},
    "task": {"new": "todo", "in_progress": "doing", "review": "doing", "done": "done", "cancelled": "done"},
    "milestone": {"new": "planned", "in_progress": "planned", "review": "planned", "done": "reached", "cancelled": "reached"},
    "deliverable": {"new": "todo", "in_progress": "todo", "review": "issued", "done": "approved", "cancelled": "issued"},
    "version": {"new": "draft", "in_progress": "draft", "review": "issued", "done": "approved", "cancelled": "obsolete"},
    "annotation": {"new": "open", "in_progress": "in_progress", "review": "resolved", "done": "closed", "cancelled": "closed"},
}
LANGS = ("fr", "en", "de", "es", "it", "ja", "zh")  # the interface languages (labels)

TYPES = {  # object type -> labels (fr, en), ref kind, module
    "project": ("Projets et sous-projets", "Projects and sub-projects", "project", "manage"),
    "task": ("Tâches", "Tasks", "item", "manage"),
    "milestone": ("Jalons", "Milestones", "item", "manage"),
    "deliverable": ("Livrables", "Deliverables", "item", "manage"),
    "version": ("Versions", "Versions", "item", "manage"),
    "annotation": ("Annotations (notes, réserves, actions…)", "Annotations (notes, issues, actions…)", "annotation", "all"),
    "part": ("Matériel du catalogue", "Catalog parts", "part", "catalog"),
    "libfn": ("Fonctions de bibliothèque", "Library functions", "libfn", "catalog"),
    "function": ("Fonctions / installations (=)", "Functions / installations (=)", "function", "warehouse"),
    "location": ("Localisations (+)", "Locations (+)", "location", "warehouse"),
    "model": ("Maquettes 3D", "3D models", "model", "insight"),
    "folio": ("Folios", "Folios", "folio", "design"),
    # the business objects identified in the Digital twin by the tag rules (EtapX Admin): ONE type for all of them
    # (equipment, terminal strips, terminals, cables, wires, connectors, rails, mounting plates, ducts, accessories
    # and the sub-categories of the organisation) -- user requests 2026-11-13.
    # ref object:<3D model id>/<kind>/<name> (a terminal strip: its code)
    "business_object": ("Objets métier", "Business objects", "object", "twin"),
}
# the kinds of the tag rules (Electric / Mechanic / Accessory) a business object ref may carry; "x_…": a
# sub-category of the organisation
OBJECT_KINDS = ("equipment", "terminal_strip", "terminal", "cable", "wire", "connector", "rail", "mounting_plate", "duct", "accessory", "electromech")
REF_KINDS = {"project", "item", "annotation", "part", "libfn", "function", "location", "model", "folio", "object"}

# deterministic conditions a transition may require: key -> (fr, en, types it applies to; None = every type)
CONDITIONS = {
    "no_open_annotations": ("Aucune annotation ouverte sur l'objet", "No open annotation on the object", None),
    "all_tasks_done": ("Toutes les tâches du projet sont terminées", "Every task of the project is done", ("project",)),
    "milestones_reached": ("Tous les jalons sont atteints", "Every milestone is reached", ("project",)),
    "deliverables_approved": ("Tous les livrables sont approuvés", "Every deliverable is approved", ("project",)),
    "has_version": ("Au moins une version figée", "At least one frozen version", ("project",)),
    "no_drc_error": ("Aucune erreur DRC (projet schématique)", "No DRC error (schematic project)", ("project",)),
    "subprojects_final": ("Tous les sous-projets sont dans un état final", "Every sub-project is in a final state", ("project",)),
    "has_assignee": ("Un responsable est désigné", "An assignee is set", ("task", "annotation")),
    "has_due_date": ("Une échéance est renseignée", "A due date is set", ("task", "milestone", "project", "annotation")),
    "has_revision": ("Un indice de révision est renseigné", "A revision index is set", ("deliverable",)),
    "part_complete": ("Fabricant, référence et désignation renseignés", "Manufacturer, reference and designation set", ("part",)),
}


# the other languages of the interface (fr / en are in TYPES / CONDITIONS)
TYPES_I18N = {
    "project": {"de": "Projekte und Unterprojekte", "es": "Proyectos y subproyectos", "it": "Progetti e sottoprogetti", "ja": "プロジェクトとサブプロジェクト", "zh": "项目和子项目"},
    "task": {"de": "Aufgaben", "es": "Tareas", "it": "Attività", "ja": "タスク", "zh": "任务"},
    "milestone": {"de": "Meilensteine", "es": "Hitos", "it": "Milestone", "ja": "マイルストーン", "zh": "里程碑"},
    "deliverable": {"de": "Lieferungen", "es": "Entregables", "it": "Consegne", "ja": "成果物", "zh": "交付物"},
    "version": {"de": "Versionen", "es": "Versiones", "it": "Versioni", "ja": "バージョン", "zh": "版本"},
    "annotation": {"de": "Anmerkungen (Notizen, Vorbehalte, Aktionen…)", "es": "Anotaciones (notas, reservas, acciones…)", "it": "Annotazioni (note, riserve, azioni…)", "ja": "注釈（メモ、指摘、アクション…）", "zh": "批注（备注、保留意见、行动…）"},
    "part": {"de": "Katalogmaterial", "es": "Material del catálogo", "it": "Materiale del catalogo", "ja": "カタログ機器", "zh": "目录设备"},
    "libfn": {"de": "Bibliotheksfunktionen", "es": "Funciones de biblioteca", "it": "Funzioni di libreria", "ja": "ライブラリ機能", "zh": "库功能"},
    "function": {"de": "Funktionen / Anlagen (=)", "es": "Funciones / instalaciones (=)", "it": "Funzioni / impianti (=)", "ja": "機能／設備 (=)", "zh": "功能／装置 (=)"},
    "location": {"de": "Orte (+)", "es": "Ubicaciones (+)", "it": "Ubicazioni (+)", "ja": "場所 (+)", "zh": "位置 (+)"},
    "model": {"de": "3D-Modelle", "es": "Maquetas 3D", "it": "Modelli 3D", "ja": "3D モデル", "zh": "3D 模型"},
    "folio": {"de": "Blätter", "es": "Folios", "it": "Fogli", "ja": "図面", "zh": "图纸"},
    "business_object": {"de": "Geschäftsobjekte", "es": "Objetos de negocio", "it": "Oggetti di business", "ja": "ビジネスオブジェクト", "zh": "业务对象"},
    "equipment": {"de": "Betriebsmittel / Geräte", "es": "Equipos / aparatos", "it": "Apparecchiature / dispositivi", "ja": "機器／装置", "zh": "设备／装置"},
    "terminal_strip": {"de": "Klemmleisten", "es": "Regletas", "it": "Morsettiere", "ja": "端子台", "zh": "端子排"},
    "terminal": {"de": "Klemmen", "es": "Bornes", "it": "Morsetti", "ja": "端子", "zh": "端子"},
    "cable": {"de": "Kabel", "es": "Cables", "it": "Cavi", "ja": "ケーブル", "zh": "电缆"},
    "wire": {"de": "Adern / Drähte", "es": "Hilos", "it": "Fili", "ja": "電線", "zh": "导线"},
    "connector": {"de": "Steckverbinder", "es": "Conectores", "it": "Connettori", "ja": "コネクタ", "zh": "连接器"},
    "rail": {"de": "Schienen", "es": "Carriles", "it": "Guide", "ja": "レール", "zh": "导轨"},
    "mounting_plate": {"de": "Montageplatten", "es": "Placas de montaje", "it": "Piastre di montaggio", "ja": "取付板", "zh": "安装板"},
    "duct": {"de": "Kabelkanäle / Kabelrinnen", "es": "Bandejas / canaletas", "it": "Canaline / passerelle", "ja": "ケーブルラック／ダクト", "zh": "线槽／桥架"},
    "accessory": {"de": "Zubehör", "es": "Accesorios", "it": "Accessori", "ja": "付属品", "zh": "附件"},
    "electromech": {"de": "Elektromechanische Geräte", "es": "Aparatos electromecánicos", "it": "Apparecchi elettromeccanici", "ja": "電気機械機器", "zh": "机电设备"},
}
CONDITIONS_I18N = {
    "no_open_annotations": {"de": "Keine offene Anmerkung am Objekt", "es": "Ninguna anotación abierta en el objeto", "it": "Nessuna annotazione aperta sull'oggetto", "ja": "未解決の注釈がない", "zh": "对象上没有未关闭的批注"},
    "all_tasks_done": {"de": "Alle Aufgaben des Projekts erledigt", "es": "Todas las tareas del proyecto terminadas", "it": "Tutte le attività del progetto completate", "ja": "プロジェクトの全タスクが完了", "zh": "项目所有任务已完成"},
    "milestones_reached": {"de": "Alle Meilensteine erreicht", "es": "Todos los hitos alcanzados", "it": "Tutte le milestone raggiunte", "ja": "全マイルストーン達成", "zh": "所有里程碑已达成"},
    "deliverables_approved": {"de": "Alle Lieferungen freigegeben", "es": "Todos los entregables aprobados", "it": "Tutte le consegne approvate", "ja": "全成果物が承認済み", "zh": "所有交付物已批准"},
    "has_version": {"de": "Mindestens eine eingefrorene Version", "es": "Al menos una versión congelada", "it": "Almeno una versione congelata", "ja": "固定バージョンが 1 つ以上", "zh": "至少一个冻结版本"},
    "no_drc_error": {"de": "Kein DRC-Fehler (Schaltplanprojekt)", "es": "Ningún error DRC (proyecto esquemático)", "it": "Nessun errore DRC (progetto schematico)", "ja": "DRC エラーなし（図面プロジェクト）", "zh": "无 DRC 错误（图纸项目）"},
    "subprojects_final": {"de": "Alle Unterprojekte in einem Endzustand", "es": "Todos los subproyectos en un estado final", "it": "Tutti i sottoprogetti in uno stato finale", "ja": "全サブプロジェクトが最終状態", "zh": "所有子项目处于最终状态"},
    "has_assignee": {"de": "Verantwortlicher festgelegt", "es": "Responsable designado", "it": "Responsabile indicato", "ja": "担当者が設定済み", "zh": "已指定负责人"},
    "has_due_date": {"de": "Termin angegeben", "es": "Fecha límite indicada", "it": "Scadenza indicata", "ja": "期限が設定済み", "zh": "已设定截止日期"},
    "has_revision": {"de": "Revisionsstand angegeben", "es": "Índice de revisión indicado", "it": "Indice di revisione indicato", "ja": "改訂番号が設定済み", "zh": "已填写修订号"},
    "part_complete": {"de": "Hersteller, Referenz und Bezeichnung angegeben", "es": "Fabricante, referencia y designación indicados", "it": "Produttore, riferimento e designazione indicati", "ja": "メーカー・型番・名称が入力済み", "zh": "已填写制造商、型号和名称"},
}
# the labels of the provided lifecycles, by their French text: fr, en, de, es, it, ja, zh
SEED_LABELS = {t[0]: dict(zip(LANGS, t)) for t in [
    ("Brouillon", "Draft", "Entwurf", "Borrador", "Bozza", "下書き", "草稿"),
    ("En étude", "In design", "In Bearbeitung", "En estudio", "In studio", "設計中", "设计中"),
    ("En revue", "In review", "In Prüfung", "En revisión", "In revisione", "レビュー中", "审查中"),
    ("Livré", "Delivered", "Geliefert", "Entregado", "Consegnato", "納品済み", "已交付"),
    ("Annulé", "Cancelled", "Storniert", "Cancelado", "Annullato", "取消", "已取消"),
    ("À faire", "To do", "Zu erledigen", "Por hacer", "Da fare", "未着手", "待办"),
    ("En cours", "In progress", "In Arbeit", "En curso", "In corso", "進行中", "进行中"),
    ("Terminée", "Done", "Erledigt", "Terminada", "Completata", "完了", "已完成"),
    ("En préparation", "In preparation", "In Vorbereitung", "En preparación", "In preparazione", "準備中", "准备中"),
    ("Vérifié", "Checked", "Geprüft", "Verificado", "Verificato", "確認済み", "已审核"),
    ("Approuvé", "Approved", "Freigegeben", "Aprobado", "Approvato", "承認済み", "已批准"),
    ("Obsolète", "Obsolete", "Veraltet", "Obsoleto", "Obsoleto", "廃止", "已作废"),
    ("En conception", "In design", "In Entwicklung", "En diseño", "In progettazione", "設計中", "设计中"),
    ("En validation", "In validation", "In Validierung", "En validación", "In validazione", "検証中", "验证中"),
    ("Validé", "Validated", "Validiert", "Validado", "Validato", "検証済み", "已验证"),
    ("Ouverte", "Open", "Offen", "Abierta", "Aperta", "未対応", "待处理"),
    ("Résolue", "Resolved", "Gelöst", "Resuelta", "Risolta", "解決済み", "已解决"),
    ("Fermée", "Closed", "Geschlossen", "Cerrada", "Chiusa", "完了", "已关闭"),
    ("Démarrer", "Start", "Starten", "Iniciar", "Avviare", "開始", "开始"),
    ("Soumettre en revue", "Submit for review", "Zur Prüfung einreichen", "Enviar a revisión", "Inviare in revisione", "レビューに提出", "提交审查"),
    ("Livrer", "Deliver", "Liefern", "Entregar", "Consegnare", "納品", "交付"),
    ("Renvoyer en étude", "Send back to design", "Zurück in Bearbeitung", "Devolver a estudio", "Rimandare in studio", "設計に差し戻し", "退回设计"),
    ("Rouvrir", "Reopen", "Wieder öffnen", "Reabrir", "Riaprire", "再開", "重新打开"),
    ("Annuler", "Cancel", "Stornieren", "Cancelar", "Annullare", "取消", "取消"),
    ("Réactiver", "Reactivate", "Reaktivieren", "Reactivar", "Riattivare", "再有効化", "重新激活"),
    ("Commencer", "Start", "Beginnen", "Comenzar", "Iniziare", "着手", "开始"),
    ("Terminer", "Finish", "Abschließen", "Terminar", "Completare", "完了にする", "完成"),
    ("Remettre à faire", "Back to to-do", "Zurück zu offen", "Volver a por hacer", "Rimettere da fare", "未着手に戻す", "退回待办"),
    ("Vérifier", "Check", "Prüfen", "Verificar", "Verificare", "確認", "审核"),
    ("Approuver", "Approve", "Freigeben", "Aprobar", "Approvare", "承認", "批准"),
    ("Refuser", "Reject", "Ablehnen", "Rechazar", "Rifiutare", "却下", "驳回"),
    ("Rendre obsolète", "Make obsolete", "Als veraltet markieren", "Marcar obsoleto", "Rendere obsoleto", "廃止にする", "作废"),
    ("Nouvelle révision", "New revision", "Neue Revision", "Nueva revisión", "Nuova revisione", "新しい改訂", "新修订"),
    ("Soumettre", "Submit", "Einreichen", "Enviar", "Inviare", "提出", "提交"),
    ("Valider", "Validate", "Validieren", "Validar", "Validare", "検証", "验证"),
    ("Modifier", "Modify", "Ändern", "Modificar", "Modificare", "修正", "修改"),
    ("Prendre en charge", "Take on", "Übernehmen", "Hacerse cargo", "Prendere in carico", "対応開始", "接手"),
    ("Résoudre", "Resolve", "Lösen", "Resolver", "Risolvere", "解決", "解决"),
    ("Clôturer", "Close", "Schließen", "Cerrar", "Chiudere", "完了にする", "关闭"),
    ("Clôturer sans suite", "Close without action", "Ohne Folge schließen", "Cerrar sin acción", "Chiudere senza seguito", "対応なしで完了", "不处理关闭"),
]}


# the names and descriptions of the provided lifecycles: fr, en, de, es, it, ja, zh
SEED_NAMES = {t[0][0]: (dict(zip(LANGS, t[0])), dict(zip(LANGS, t[1]))) for t in [
    (("Projet — standard", "Project — standard", "Projekt — Standard", "Proyecto — estándar", "Progetto — standard", "プロジェクト — 標準", "项目 — 标准"),
     ("Projet d'ingénierie : étude, revue, livraison ; retour possible en étude.",
      "Engineering project: design, review, delivery; can go back to design.",
      "Engineering-Projekt: Planung, Prüfung, Lieferung; Rückkehr in die Planung möglich.",
      "Proyecto de ingeniería: estudio, revisión, entrega; puede volver a estudio.",
      "Progetto di ingegneria: studio, revisione, consegna; ritorno possibile allo studio.",
      "エンジニアリングプロジェクト：設計、レビュー、納品。設計に戻すことも可能。",
      "工程项目：设计、审核、交付；可退回设计。")),
    (("Tâche — simple", "Task — simple", "Aufgabe — einfach", "Tarea — simple", "Attività — semplice", "タスク — シンプル", "任务 — 简单"),
     ("À faire → En cours → Terminée.", "To do → In progress → Done.", "Zu erledigen → In Arbeit → Erledigt.",
      "Por hacer → En curso → Terminada.", "Da fare → In corso → Completata.", "未着手 → 進行中 → 完了。", "待办 → 进行中 → 已完成。")),
    (("Document — approbation", "Document — approval", "Dokument — Freigabe", "Documento — aprobación", "Documento — approvazione", "ドキュメント — 承認", "文档 — 审批"),
     ("Livrable ou version : préparation, vérification, approbation, obsolescence.",
      "Deliverable or version: preparation, check, approval, obsolescence.",
      "Liefergegenstand oder Version: Vorbereitung, Prüfung, Freigabe, Veraltung.",
      "Entregable o versión: preparación, verificación, aprobación, obsolescencia.",
      "Deliverable o versione: preparazione, verifica, approvazione, obsolescenza.",
      "成果物またはバージョン：準備、確認、承認、廃止。",
      "交付物或版本：准备、校核、批准、作废。")),
    (("Objet métier — validation", "Business object — validation", "Fachobjekt — Validierung", "Objeto de negocio — validación",
      "Oggetto di business — convalida", "業務オブジェクト — 検証", "业务对象 — 验证"),
     ("Matériel, fonction de bibliothèque, fonction / localisation, maquette : conception, validation, mise en service.",
      "Equipment, library function, function / location, model: design, validation, commissioning.",
      "Betriebsmittel, Bibliotheksfunktion, Funktion / Ort, Modell: Entwurf, Validierung, Inbetriebnahme.",
      "Material, función de biblioteca, función / ubicación, maqueta: diseño, validación, puesta en servicio.",
      "Materiale, funzione di libreria, funzione / ubicazione, modello: progettazione, convalida, messa in servizio.",
      "機器、ライブラリ機能、機能／ロケーション、モデル：設計、検証、運用開始。",
      "设备、库功能、功能／位置、模型：设计、验证、投运。")),
    (("Annotation — revue", "Annotation — review", "Anmerkung — Prüfung", "Anotación — revisión", "Annotazione — revisione", "注釈 — レビュー", "批注 — 审阅"),
     ("Ouverte → En cours → Résolue → Fermée (la clôture reste humaine).",
      "Open → In progress → Resolved → Closed (closing stays a human decision).",
      "Offen → In Arbeit → Gelöst → Geschlossen (das Schließen bleibt menschlich).",
      "Abierta → En curso → Resuelta → Cerrada (el cierre sigue siendo humano).",
      "Aperta → In corso → Risolta → Chiusa (la chiusura resta umana).",
      "未対応 → 進行中 → 解決済み → 完了（完了は人が判断）。",
      "待处理 → 进行中 → 已解决 → 已关闭（关闭由人决定）。")),
]}


def _translate_seeded(store):
    """Fill the labels of the states / transitions of every lifecycle that has none, from SEED_LABELS
    (the provided lifecycles were created in French only)."""
    with store._lock:
        rows = store.conn.execute("SELECT id, data_json FROM lifecycles").fetchall()
        for r in rows:
            d, changed = json.loads(r["data_json"]), False
            for x in d.get("states", []) + d.get("transitions", []):
                if not x.get("labels") and x.get("label") in SEED_LABELS:
                    x["labels"] = dict(SEED_LABELS[x["label"]])
                    changed = True
            if not d.get("names"):
                nm = store.conn.execute("SELECT name FROM lifecycles WHERE id=?", (r["id"],)).fetchone()["name"]
                if nm in SEED_NAMES:
                    d["names"], d["descriptions"] = dict(SEED_NAMES[nm][0]), dict(SEED_NAMES[nm][1])
                    changed = True
            if changed:
                store.conn.execute("UPDATE lifecycles SET data_json=? WHERE id=?", (json.dumps(d, ensure_ascii=False), r["id"]))
        store.conn.commit()

COLORS = ("#64748b", "#2563eb", "#d97706", "#16a34a", "#dc2626", "#7c3aed", "#0891b2", "#db2777")


# ---------------------------------------------------------------------------------- definitions
def _slug(s: str) -> str:
    import unicodedata

    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")[:40] or "state"


_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.\-]{0,39}")


def _labels(v, size=60) -> dict:
    """{lang: label} for the known languages (60 characters at most each)."""
    out = {}
    if isinstance(v, dict):
        for lg, txt in v.items():
            txt = str(txt or "").strip()
            if lg in LANGS and txt:
                out[lg] = txt[:size]
    return out


def _num(v, lo=-5000, hi=20000):
    try:
        x = float(v)
    except (TypeError, ValueError):
        return None
    return None if x != x else round(max(lo, min(hi, x)), 1)


def clean_definition(data: dict) -> dict:
    """Check a lifecycle definition {states, transitions} -> the normalized one.
    State: key (its ID: letters, digits, _ . -; from the label when not given), label (default) and
    labels {lang: text}, category, color, initial, final, locked, x / y (place in the editor's diagram),
    was (its previous ID, when renamed: the objects in that state follow).
    Transition: id (its ID; t_<from>__<to> when not given), from, to, kind, label / labels,
    comment_required, conditions, bend {dx, dy} (the curve's offset in the diagram)."""
    if not isinstance(data, dict):
        _bad("object expected")
    states_in = data.get("states")
    if not isinstance(states_in, list) or not states_in:
        _bad("states: a non-empty list")
    if len(states_in) > 30:
        _bad("30 states at most")
    states, keys, renames = [], set(), {}
    for i, s in enumerate(states_in):
        if not isinstance(s, dict):
            _bad("states: objects {key, label, labels, category, color, initial, final, locked}")
        labels = _labels(s.get("labels"))
        label = str(s.get("label") or "").strip() or next((labels[lg] for lg in LANGS if lg in labels), "")
        if not label or len(label) > 60:
            _bad(f"state {i + 1}: label required (60 characters at most)")
        given = str(s.get("key") or "").strip()
        if given:
            if not _ID_RE.fullmatch(given):
                _bad(f"state « {label} »: ID « {given} » — letters, digits, _ . - (40 characters at most)")
            if given in keys:
                _bad(f"state ID « {given} » used twice")
            key = given
        else:
            key = _slug(label)
            while key in keys:
                key += "_2"
        keys.add(key)
        if s.get("was") and str(s["was"]) != key:
            renames[str(s["was"])] = key
        cat = s.get("category") or "in_progress"
        if cat not in CATEGORIES:
            _bad(f"state « {label} »: category one of {list(CATEGORIES)}")
        color = str(s.get("color") or COLORS[i % len(COLORS)]).strip()
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
            _bad(f"state « {label} »: color #rrggbb")
        st = {"key": key, "label": label, "labels": labels, "category": cat, "color": color.lower(),
              "initial": bool(s.get("initial")), "final": bool(s.get("final")), "locked": bool(s.get("locked")),
              "description": str(s.get("description") or "").strip()[:300]}
        x, y = _num(s.get("x")), _num(s.get("y"))
        if x is not None and y is not None:
            st["x"], st["y"] = x, y
        states.append(st)
    inits = [s for s in states if s["initial"]]
    if len(inits) > 1:
        _bad("one initial state only")
    if not inits:
        states[0]["initial"] = True
    by_label = {}
    for s in states:
        for txt in [s["label"], *s["labels"].values()]:
            by_label.setdefault(txt.strip().lower(), s["key"])

    def state_key(v, what):
        v = str(v or "").strip()
        if v in keys:
            return v
        if v in renames:
            return renames[v]
        if v.lower() in by_label:
            return by_label[v.lower()]
        k = _slug(v)
        if k in keys:
            return k
        _bad(f"transition: {what} « {v} » is not a state of this lifecycle")

    order = {s["key"]: i for i, s in enumerate(states)}
    cats = {x["key"]: x["category"] for x in states}
    trs, seen, ids = [], set(), set()
    for i, t in enumerate(data.get("transitions") or []):
        if not isinstance(t, dict):
            _bad("transitions: objects {id, from, to, kind, label, labels, comment_required, conditions}")
        a, b = state_key(t.get("from"), "from"), state_key(t.get("to"), "to")
        if a == b:
            _bad(f"transition {i + 1}: from and to are the same state")
        if (a, b) in seen:
            _bad(f"transition {a} → {b} defined twice")
        seen.add((a, b))
        kind = t.get("kind") or ("demote" if cats[b] == "cancelled" or order[b] < order[a] else "promote")
        if kind not in ("promote", "demote"):
            _bad("transition kind: promote | demote")
        conds = []
        for c in t.get("conditions") or []:
            c = str(c).strip()
            if c not in CONDITIONS:
                _bad(f"unknown condition « {c} » (one of {list(CONDITIONS)})")
            if c not in conds:
                conds.append(c)
        given = str(t.get("id") or "").strip()
        auto = not given or given == f"t_{t.get('from')}__{t.get('to')}"  # an automatic ID follows its states
        if not auto and not _ID_RE.fullmatch(given):
            _bad(f"transition {a} → {b}: ID « {given} » — letters, digits, _ . - (40 characters at most)")
        tid = f"t_{a}__{b}" if auto else given
        while tid in ids:
            if not auto:
                _bad(f"transition ID « {tid} » used twice")
            tid += "_2"
        ids.add(tid)
        labels = _labels(t.get("labels"))
        label = (str(t.get("label") or "").strip() or next((labels[lg] for lg in LANGS if lg in labels), ""))[:60]
        tr_ = {"id": tid, "from": a, "to": b, "kind": kind, "label": label, "labels": labels,
               "comment_required": bool(t.get("comment_required")), "conditions": conds}
        bend = t.get("bend")
        if isinstance(bend, dict):
            dx, dy = _num(bend.get("dx"), -3000, 3000), _num(bend.get("dy"), -3000, 3000)
            if dx is not None and dy is not None:
                tr_["bend"] = {"dx": dx, "dy": dy}
        trs.append(tr_)
    if len(trs) > 120:
        _bad("120 transitions at most")
    return {"states": states, "transitions": trs, "renames": renames}


def label_of(x: dict, lang: str = "fr") -> str:
    """A state's / transition's label in a language (its default label otherwise)."""
    return (x.get("labels") or {}).get(lang) or x.get("label") or x.get("key") or ""


def _row(r) -> dict:
    d = json.loads(r["data_json"])
    return {"id": r["id"], "name": r["name"], "description": r["description"], "names": d.get("names") or {},
            "descriptions": d.get("descriptions") or {}, "states": d["states"],
            "transitions": d["transitions"], "created_at": r["created_at"], "updated_at": r["updated_at"]}


def list_lifecycles(store) -> list:
    _schema(store)
    with store._lock:
        rows = store.conn.execute("SELECT * FROM lifecycles ORDER BY name COLLATE NOCASE").fetchall()
        used = {}
        for r in store.conn.execute("SELECT object_type, lifecycle_id FROM lifecycle_assignments").fetchall():
            used.setdefault(r["lifecycle_id"], []).append(r["object_type"])
    return [dict(_row(r), used_by=sorted(used.get(r["id"], []))) for r in rows]


def get_lifecycle(store, ref) -> dict:
    """By id, or by name (case-insensitive)."""
    _schema(store)
    ref = str(ref or "").strip()
    if not ref:
        _bad("lifecycle required (id or name)")
    with store._lock:
        r = store.conn.execute("SELECT * FROM lifecycles WHERE id=?", (ref,)).fetchone() or \
            store.conn.execute("SELECT * FROM lifecycles WHERE lower(name)=lower(?)", (ref,)).fetchone()
    if r is None:
        raise ApiError(E.NOT_FOUND, f"no such lifecycle: {ref}")
    return _row(r)


def _name(store, name, except_id=""):
    name = str(name or "").strip()
    if not name or len(name) > 80:
        _bad("name required (80 characters at most)")
    with store._lock:
        if store.conn.execute("SELECT 1 FROM lifecycles WHERE lower(name)=lower(?) AND id<>?", (name, except_id)).fetchone():
            _bad(f"le cycle de vie « {name} » existe déjà")
    return name


def create_lifecycle(store, data: dict) -> dict:
    _schema(store)
    name = _name(store, data.get("name"))
    d = clean_definition(data)
    d.pop("renames", None)
    d["names"], d["descriptions"] = _labels(data.get("names"), 80), _labels(data.get("descriptions"), 2000)
    lid, now = f"lc_{uuid.uuid4().hex[:12]}", time.time()
    with store._lock:
        store.conn.execute("INSERT INTO lifecycles(id, name, description, data_json, created_at, updated_at) VALUES (?,?,?,?,?,?)",
                           (lid, name, str(data.get("description") or "").strip()[:2000], json.dumps(d, ensure_ascii=False), now, now))
        store.conn.commit()
    return get_lifecycle(store, lid)


def update_lifecycle(store, lid: str, data: dict) -> dict:
    """Name, description and / or the definition. Objects in a state that no longer exists go back to
    the state of the same category (else the initial state)."""
    cur = get_lifecycle(store, lid)
    name = _name(store, data.get("name", cur["name"]), cur["id"])
    desc = str(data.get("description", cur["description"]) or "").strip()[:2000]
    d = clean_definition({"states": data.get("states", cur["states"]), "transitions": data.get("transitions", cur["transitions"])}) \
        if ("states" in data or "transitions" in data) else {"states": cur["states"], "transitions": cur["transitions"]}
    renames = d.pop("renames", None) or {}
    d["names"] = _labels(data["names"], 80) if "names" in data else cur["names"]
    d["descriptions"] = _labels(data["descriptions"], 2000) if "descriptions" in data else cur["descriptions"]
    with store._lock:
        # a state ID changed: its objects and history follow (in two steps, so that IDs can be swapped)
        for phase in (0, 1):
            for old_key, new_key in renames.items():
                src, dst = (old_key, "\x00" + new_key) if phase == 0 else ("\x00" + new_key, new_key)
                store.conn.execute("UPDATE lifecycle_states SET state=? WHERE lifecycle_id=? AND state=?", (dst, cur["id"], src))
                store.conn.execute("UPDATE lifecycle_events SET from_state=? WHERE lifecycle_id=? AND from_state=?", (dst, cur["id"], src))
                store.conn.execute("UPDATE lifecycle_events SET to_state=? WHERE lifecycle_id=? AND to_state=?", (dst, cur["id"], src))
        store.conn.execute("UPDATE lifecycles SET name=?, description=?, data_json=?, updated_at=? WHERE id=?",
                           (name, desc, json.dumps(d, ensure_ascii=False), time.time(), cur["id"]))
        keys = {s["key"] for s in d["states"]}
        old = {s["key"]: s for s in cur["states"]}
        for r in store.conn.execute("SELECT ref, state FROM lifecycle_states WHERE lifecycle_id=?", (cur["id"],)).fetchall():
            if r["state"] not in keys:
                cat = (old.get(r["state"]) or {}).get("category")
                new = next((s["key"] for s in d["states"] if s["category"] == cat), None) or _initial(d)["key"]
                store.conn.execute("UPDATE lifecycle_states SET state=?, updated_at=? WHERE ref=?", (new, time.time(), r["ref"]))
        store.conn.commit()
    return get_lifecycle(store, cur["id"])


def delete_lifecycle(store, lid: str) -> None:
    cur = get_lifecycle(store, lid)
    with store._lock:
        used = [r["object_type"] for r in store.conn.execute(
            "SELECT object_type FROM lifecycle_assignments WHERE lifecycle_id=?", (cur["id"],)).fetchall()]
        if used:
            _bad(f"« {cur['name']} » est affecté à : {', '.join(TYPES[t][0] for t in used if t in TYPES)} — retirez l'affectation d'abord")
        store.conn.execute("DELETE FROM lifecycles WHERE id=?", (cur["id"],))
        store.conn.execute("DELETE FROM lifecycle_states WHERE lifecycle_id=?", (cur["id"],))
        store.conn.commit()


def duplicate_lifecycle(store, lid: str, name: str = None) -> dict:
    cur = get_lifecycle(store, lid)
    base = name or f"{cur['name']} (copie)"
    n, nm = 2, base
    with store._lock:
        while store.conn.execute("SELECT 1 FROM lifecycles WHERE lower(name)=lower(?)", (nm,)).fetchone():
            nm, n = f"{base} {n}", n + 1
    return create_lifecycle(store, {"name": nm, "description": cur["description"], "states": cur["states"],
                                    "transitions": cur["transitions"], "descriptions": cur["descriptions"],
                                    "names": {lg: f"{v} (2)" for lg, v in cur["names"].items()} if not name else {}})


def _initial(d) -> dict:
    return next((s for s in d["states"] if s.get("initial")), d["states"][0])


# ---------------------------------------------------------------------------------- assignments
def assignments(store) -> dict:
    _schema(store)
    with store._lock:
        return {r["object_type"]: r["lifecycle_id"] for r in
                store.conn.execute("SELECT object_type, lifecycle_id FROM lifecycle_assignments").fetchall()}


def assign(store, object_type: str, lifecycle_id) -> dict:
    """Apply a lifecycle to an object type ('' / None = the type's own status again). The objects keep
    their state when the new lifecycle has it; otherwise the state is derived from their status."""
    _schema(store)
    if object_type not in TYPES:
        _bad(f"object type one of {list(TYPES)}")
    with store._lock:
        if not lifecycle_id:
            store.conn.execute("DELETE FROM lifecycle_assignments WHERE object_type=?", (object_type,))
            store.conn.execute("DELETE FROM lifecycle_states WHERE object_type=?", (object_type,))
        else:
            lc = get_lifecycle(store, lifecycle_id)
            store.conn.execute("INSERT INTO lifecycle_assignments(object_type, lifecycle_id, assigned_at) VALUES (?,?,?) "
                               "ON CONFLICT(object_type) DO UPDATE SET lifecycle_id=excluded.lifecycle_id, assigned_at=excluded.assigned_at",
                               (object_type, lc["id"], time.time()))
            keys = {s["key"] for s in lc["states"]}
            for r in store.conn.execute("SELECT ref, state FROM lifecycle_states WHERE object_type=?", (object_type,)).fetchall():
                if r["state"] in keys:
                    store.conn.execute("UPDATE lifecycle_states SET lifecycle_id=? WHERE ref=?", (lc["id"], r["ref"]))
                else:
                    store.conn.execute("DELETE FROM lifecycle_states WHERE ref=?", (r["ref"],))
        store.conn.commit()
    return assignments(store)


def lifecycle_for_type(store, object_type: str) -> Optional[dict]:
    lid = assignments(store).get(object_type)
    if not lid:
        return None
    try:
        return get_lifecycle(store, lid)
    except ApiError:
        return None


# ---------------------------------------------------------------------------------- objects
def parse_ref(ref) -> tuple:
    ref = str(ref or "").strip()
    if ":" not in ref:
        _bad("ref: 'kind:id' (project:…, item:…, annotation:…, part:…, libfn:…, function:…, location:…, model:…, folio:project/folio)")
    kind, oid = ref.split(":", 1)
    if kind not in REF_KINDS or not oid.strip():
        _bad(f"ref kind one of {sorted(REF_KINDS)}")
    return kind, oid.strip()


def _item(store, iid):
    row = store.conn.execute("SELECT * FROM manage_items WHERE id=?", (iid,)).fetchone()
    if row is None:
        raise ApiError(E.NOT_FOUND, f"no such item: {iid}")
    return {"kind": row["kind"], "project_id": row["project_id"], **json.loads(row["data_json"])}


def describe(store, ref: str) -> dict:
    """-> {ref, type, label, project_id, native} (the object must exist)."""
    kind, oid = parse_ref(ref)
    c = store.conn
    with store._lock:
        if kind == "project":
            from . import manage as G

            title = store.project_title(oid)
            m = G.get_meta(store, oid)
            return {"ref": ref, "type": "project", "label": (f"{m['code']} " if m.get("code") else "") + title,
                    "project_id": oid, "native": m.get("status") or "draft"}
        if kind == "item":
            it = _item(store, oid)
            return {"ref": ref, "type": it["kind"], "label": it.get("title") or it.get("label") or oid,
                    "project_id": it["project_id"], "native": it.get("status") or ""}
        if kind == "annotation":
            r = c.execute("SELECT title, body, status, project_id FROM annotations WHERE id=? AND deleted_at IS NULL", (oid,)).fetchone()
            if r is None:
                raise ApiError(E.NOT_FOUND, f"no such annotation: {oid}")
            return {"ref": ref, "type": "annotation", "label": r["title"] or (r["body"] or "")[:60],
                    "project_id": r["project_id"], "native": r["status"]}
        if kind == "part":
            r = c.execute("SELECT manufacturer, data_json FROM parts WHERE id=?", (oid,)).fetchone()
            if r is None:
                raise ApiError(E.NOT_FOUND, f"no such part: {oid}")
            d = json.loads(r["data_json"])
            return {"ref": ref, "type": "part", "label": f"{r['manufacturer']} {d.get('reference', '')}".strip(),
                    "project_id": None, "native": None, "data": d}
        if kind == "libfn":
            r = c.execute("SELECT name FROM library_functions WHERE id=?", (oid,)).fetchone()
            if r is None:
                raise ApiError(E.NOT_FOUND, f"no such library function: {oid}")
            return {"ref": ref, "type": "libfn", "label": r["name"], "project_id": None, "native": None}
        if kind in ("function", "location"):
            r = c.execute("SELECT kind, code, label, project_id FROM fl_nodes WHERE id=?", (oid,)).fetchone()
            if r is None:
                raise ApiError(E.NOT_FOUND, f"no such {kind}: {oid}")
            return {"ref": ref, "type": "function" if r["kind"] == "plant" else "location",
                    # the code may already carry its sign (+ARM): not twice; the label only when it says more than the code
                    "label": ("" if r["code"][:1] in "=+" else ("=" if r["kind"] == "plant" else "+")) + r["code"]
                    + (f" {r['label']}" if r["label"] and r["label"] != r["code"].lstrip("=+") else ""),
                    "project_id": r["project_id"], "native": None}
        if kind == "model":
            r = c.execute("SELECT name, project_id FROM insight_models WHERE id=?", (oid,)).fetchone()
            if r is None:
                raise ApiError(E.NOT_FOUND, f"no such 3D model: {oid}")
            return {"ref": ref, "type": "model", "label": r["name"], "project_id": r["project_id"], "native": None}
        if kind == "object":  # object:<3D model id>/<kind>/<name>: a business object of the Digital twin
            mid, _, rest = oid.partition("/")
            okind, _, name = rest.partition("/")
            if (okind not in OBJECT_KINDS and not okind.startswith("x_")) or not name.strip():
                _bad(f"object ref: object:<3D model id>/<kind>/<name>, kind one of {list(OBJECT_KINDS)}")
            r = c.execute("SELECT project_id FROM insight_models WHERE id=?", (mid,)).fetchone()
            if r is None:
                raise ApiError(E.NOT_FOUND, f"no such 3D model: {mid}")
            return {"ref": ref, "type": "business_object", "kind": okind, "label": name, "project_id": r["project_id"], "native": None}
        if kind == "folio":  # folio:<project id>/<folio id>
            pid, _, fid = oid.partition("/")
            if not fid:
                _bad("folio ref: folio:<project id>/<folio id>")
            store._require_project(pid)
            return {"ref": ref, "type": "folio", "label": f"Folio {fid}", "project_id": pid, "native": None}
    _bad("unknown ref")


def _stored(store, ref):
    r = store.conn.execute("SELECT * FROM lifecycle_states WHERE ref=?", (ref,)).fetchone()
    return dict(r) if r else None


def _from_native(lc, otype, native) -> dict:
    """The state an object with this native status is in (the first one of the matching category)."""
    m = NATIVE.get(otype)
    if m and native:
        for s in lc["states"]:
            if m.get(s["category"]) == native:
                return s
    return _initial(lc)


def state_of(store, ref: str, obj: dict = None) -> Optional[dict]:
    """-> {ref, type, lifecycle_id, lifecycle, state: {...}, stored} | None (no lifecycle for the type)."""
    _schema(store)
    obj = obj or describe(store, ref)
    lc = lifecycle_for_type(store, obj["type"])
    if lc is None:
        return None
    by_key = {s["key"]: s for s in lc["states"]}
    st = _stored(store, ref)
    state = by_key.get(st["state"]) if st and st["lifecycle_id"] == lc["id"] else None
    m = NATIVE.get(obj["type"])
    if state is None or (m and obj.get("native") and m.get(state["category"]) != obj["native"]):
        state = _from_native(lc, obj["type"], obj.get("native"))  # changed elsewhere: back in line
    return {"ref": ref, "type": obj["type"], "label": obj["label"], "lifecycle_id": lc["id"], "lifecycle": lc["name"],
            "lifecycle_names": lc.get("names") or {}, "state": state, "states": lc["states"], "stored": bool(st)}


def states_for(store, refs: list) -> dict:
    """Batch: {ref: {state key, label, color, category, locked, final, lifecycle}} for the refs whose type has
    a lifecycle (the others are left out)."""
    _schema(store)
    asg = assignments(store)
    if not asg:
        return {}
    out = {}
    for ref in refs[:2000]:
        try:
            s = state_of(store, ref)
        except ApiError:
            continue
        if s:
            st = s["state"]
            out[ref] = {"key": st["key"], "label": st["label"], "labels": st.get("labels") or {}, "color": st["color"], "category": st["category"],
                        "locked": st["locked"], "final": st["final"], "lifecycle": s["lifecycle"], "lifecycle_names": s["lifecycle_names"]}
    return out


def is_locked(store, ref: str) -> bool:
    try:
        s = state_of(store, ref)
    except ApiError:
        return False
    return bool(s and s["state"].get("locked"))


# ---------------------------------------------------------------------------------- the engine
def _cond_ok(store, cond: str, obj: dict) -> tuple:
    """-> (ok, detail)."""
    kind, oid = parse_ref(obj["ref"])
    c = store.conn
    if cond == "no_open_annotations":
        akind, aid = ("item", oid) if kind == "item" else (kind, oid)
        if kind == "folio":
            aid = oid.split("/", 1)[1]
        try:
            n = c.execute("SELECT COUNT(*) FROM annotations WHERE target_kind=? AND target_id=? AND deleted_at IS NULL "
                          "AND status IN ('open', 'in_progress')", (akind, aid)).fetchone()[0]
        except Exception:
            n = 0
        return n == 0, f"{n} annotation(s) ouverte(s)" if n else ""
    if kind == "project":
        from . import manage as G

        items = G.list_items(store, oid)
        if cond == "all_tasks_done":
            n = sum(1 for i in items if i["kind"] == "task" and i.get("status") != "done")
            return n == 0, f"{n} tâche(s) non terminée(s)" if n else ""
        if cond == "milestones_reached":
            n = sum(1 for i in items if i["kind"] == "milestone" and i.get("status") != "reached")
            return n == 0, f"{n} jalon(s) non atteint(s)" if n else ""
        if cond == "deliverables_approved":
            n = sum(1 for i in items if i["kind"] == "deliverable" and i.get("status") != "approved")
            return n == 0, f"{n} livrable(s) non approuvé(s)" if n else ""
        if cond == "has_version":
            ok = any(i["kind"] == "version" for i in items)
            return ok, "" if ok else "aucune version"
        if cond == "no_drc_error":
            ind = G.project_indicators(store, oid, items)
            if not ind.get("model"):
                return True, ""
            e = (ind["model"].get("drc") or {}).get("error", 0)
            return e == 0, f"{e} erreur(s) DRC" if e else ""
        if cond == "subprojects_final":
            bad = []
            for k in G.sub_projects(store, oid):
                s = state_of(store, f"project:{k['id']}")
                final = s["state"]["final"] if s else G.get_meta(store, k["id"]).get("status") == "delivered"
                if not final:
                    bad.append(k["title"])
            return not bad, ("non finalisé(s) : " + ", ".join(bad[:5])) if bad else ""
        if cond == "has_due_date":
            ok = bool(G.get_meta(store, oid).get("due_date"))
            return ok, "" if ok else "pas d'échéance"
    if kind == "item":
        it = _item(store, oid)
        if cond == "has_assignee":
            return bool(it.get("assignee")), "" if it.get("assignee") else "pas de responsable"
        if cond == "has_due_date":
            return bool(it.get("due_date")), "" if it.get("due_date") else "pas d'échéance"
        if cond == "has_revision":
            return bool(it.get("revision")), "" if it.get("revision") else "pas d'indice de révision"
    if kind == "annotation":
        r = c.execute("SELECT assignee, due_date FROM annotations WHERE id=?", (oid,)).fetchone()
        if cond == "has_assignee":
            return bool(r and r["assignee"]), "" if r and r["assignee"] else "pas de destinataire"
        if cond == "has_due_date":
            return bool(r and r["due_date"]), "" if r and r["due_date"] else "pas d'échéance"
    if kind == "part" and cond == "part_complete":
        d = obj.get("data") or {}
        miss = [k for k in ("reference", "designation") if not d.get(k)]
        return not miss, ("manque : " + ", ".join(miss)) if miss else ""
    return True, ""  # a condition that does not apply to this type is not blocking


def transitions_of(store, ref: str) -> dict:
    """The object's state and the transitions from it, each with its checks:
    {..., transitions: [{id, to, kind, label, comment_required, checks: [{key, label, ok, detail}], allowed}], history}."""
    obj = describe(store, ref)
    s = state_of(store, ref, obj)
    if s is None:
        return {"ref": ref, "type": obj["type"], "label": obj["label"], "lifecycle_id": None, "transitions": [], "history": history(store, ref)}
    lc = get_lifecycle(store, s["lifecycle_id"])
    by_key = {x["key"]: x for x in lc["states"]}
    out = []
    for t in lc["transitions"]:
        if t["from"] != s["state"]["key"]:
            continue
        checks = []
        for cnd in t["conditions"]:
            ok, detail = _cond_ok(store, cnd, obj)
            checks.append({"key": cnd, "label": CONDITIONS[cnd][0], "label_en": CONDITIONS[cnd][1],
                           "labels": {"fr": CONDITIONS[cnd][0], "en": CONDITIONS[cnd][1], **CONDITIONS_I18N.get(cnd, {})},
                           "ok": ok, "detail": detail})
        to = by_key[t["to"]]
        out.append(dict(t, to_label=to["label"], to_labels=to.get("labels") or {}, to_color=to["color"], checks=checks,
                        allowed=all(c["ok"] for c in checks)))
    out.sort(key=lambda t: (t["kind"] != "promote", [x["key"] for x in lc["states"]].index(t["to"])))
    return dict(s, transitions=out, history=history(store, ref))


def _write_native(store, obj, state, actor):
    m = NATIVE.get(obj["type"])
    if not m:
        return
    native = m.get(state["category"])
    if not native or native == obj.get("native"):
        return
    kind, oid = parse_ref(obj["ref"])
    if kind == "project":
        from . import manage as G

        G.set_meta(store, oid, {"status": native}, _lifecycle=True)
    elif kind == "item":
        from . import manage as G

        G.update_item(store, oid, {"status": native}, _lifecycle=True)
    elif kind == "annotation":
        from . import annotations as A

        A.update(store, oid, {"status": native, "author": actor or {"name": "EtapX"}})


def apply_transition(store, ref: str, transition: str = None, to: str = None, comment: str = "", actor: dict = None,
                     force_state: bool = False) -> dict:
    """Promote / demote an object along its lifecycle. transition = its id, or to = the target state
    (key or label). The checks must pass; a comment is required when the transition says so."""
    obj = describe(store, ref)
    info = transitions_of(store, ref)
    if not info.get("lifecycle_id"):
        _bad(f"no lifecycle is applied to « {TYPES.get(obj['type'], (obj['type'],))[0]} »")
    comment = str(comment or "").strip()[:2000]
    if force_state:  # the initial setting of a state by a person (assignment), not a transition
        lc = get_lifecycle(store, info["lifecycle_id"])
        st = next((x for x in lc["states"] if x["key"] == to or x["label"].lower() == str(to or "").lower()), None)
        if not st:
            _bad(f"no state « {to} » in « {lc['name']} »")
        t = {"id": "", "kind": "set", "to": st["key"]}
    else:
        t = None
        for x in info["transitions"]:
            if transition and x["id"] == transition:
                t = x
            elif to and (x["to"] == to or x["to_label"].lower() == str(to).lower()):
                t = x
        if t is None:
            allowed = ", ".join(f"{x['to_label']} ({x['kind']})" for x in info["transitions"]) or "aucune"
            _bad(f"« {obj['label']} » ({info['state']['label']}) : transition impossible vers « {to or transition} ». "
                 f"Possibles : {allowed}")
        if not t["allowed"]:
            why = "; ".join(f"{c['label']} — {c['detail']}" for c in t["checks"] if not c["ok"])
            raise ApiError(E.STRUCTURAL_CONFLICT, f"transition bloquée : {why}")
        if t["comment_required"] and not comment:
            _bad("un commentaire est obligatoire pour cette transition")
    lc = get_lifecycle(store, info["lifecycle_id"])
    new = next(x for x in lc["states"] if x["key"] == t["to"])
    frm = info["state"]["key"]
    with store._lock:
        store.conn.execute("INSERT INTO lifecycle_states(ref, object_type, lifecycle_id, state, updated_at) VALUES (?,?,?,?,?) "
                           "ON CONFLICT(ref) DO UPDATE SET object_type=excluded.object_type, lifecycle_id=excluded.lifecycle_id, "
                           "state=excluded.state, updated_at=excluded.updated_at", (ref, obj["type"], lc["id"], new["key"], time.time()))
        store.conn.execute("INSERT INTO lifecycle_events(ref, object_type, lifecycle_id, from_state, to_state, transition, kind, comment, "
                           "actor_json, at) VALUES (?,?,?,?,?,?,?,?,?,?)",
                           (ref, obj["type"], lc["id"], frm, new["key"], t.get("id") or "", t.get("kind") or "", comment,
                            json.dumps(actor or {}, ensure_ascii=False), time.time()))
        store.conn.commit()
    _write_native(store, obj, new, actor)
    return transitions_of(store, ref)


def history(store, ref: str, limit: int = 100) -> list:
    _schema(store)
    with store._lock:
        rows = store.conn.execute("SELECT * FROM lifecycle_events WHERE ref=? ORDER BY id DESC LIMIT ?", (ref, limit)).fetchall()
        names = {}
        for r in rows:
            if r["lifecycle_id"] not in names:
                try:
                    lc = get_lifecycle(store, r["lifecycle_id"])
                    names[r["lifecycle_id"]] = {s["key"]: s for s in lc["states"]}
                except ApiError:
                    names[r["lifecycle_id"]] = {}
    def lab(lid, k):
        st = names[lid].get(k)
        return (st["label"], st.get("labels") or {}) if st else (k, {})

    return [{"from": r["from_state"], "to": r["to_state"], "from_label": lab(r["lifecycle_id"], r["from_state"])[0],
             "from_labels": lab(r["lifecycle_id"], r["from_state"])[1], "to_label": lab(r["lifecycle_id"], r["to_state"])[0],
             "to_labels": lab(r["lifecycle_id"], r["to_state"])[1], "kind": r["kind"], "comment": r["comment"],
             "actor": json.loads(r["actor_json"] or "{}"), "at": r["at"]} for r in rows]


def overview(store) -> dict:
    """Everything the editor needs."""
    _schema(store)
    return {"lifecycles": list_lifecycles(store), "assignments": assignments(store),
            "types": [{"key": k, "fr": v[0], "en": v[1], **TYPES_I18N.get(k, {}), "module": v[3], "native": bool(NATIVE.get(k))}
                      for k, v in TYPES.items()],
            "conditions": [{"key": k, "fr": v[0], "en": v[1], **CONDITIONS_I18N.get(k, {}), "types": list(v[2]) if v[2] else None}
                           for k, v in CONDITIONS.items()],
            "languages": list(LANGS),
            "categories": list(CATEGORIES)}


# ---------------------------------------------------------------------------------- AI proposals
AI_OPS = ("create_lifecycle", "update_lifecycle", "delete_lifecycle", "assign", "transition")


def validate_ai_actions(store, actions) -> list:
    """Check proposed lifecycle changes without applying them -> [{action, fr, en}]."""
    if not isinstance(actions, list) or not actions:
        _bad("actions: non-empty list")
    out = []
    for n, a in enumerate(actions, 1):
        if not isinstance(a, dict) or a.get("op") not in AI_OPS:
            _bad(f"action {n}: op one of {list(AI_OPS)}")
        op = a["op"]
        try:
            if op == "create_lifecycle":
                name = _name(store, a.get("name"))
                d = clean_definition(a)
                d.pop("renames", None)
                out.append({"action": {"op": op, "name": name, "description": a.get("description") or "", **d,
                                       "names": _labels(a.get("names"), 80), "descriptions": _labels(a.get("descriptions"), 2000)},
                            "fr": f"Créer le cycle de vie « {name} » : " + " → ".join(s["label"] for s in d["states"]),
                            "en": f"Create lifecycle “{name}”: " + " → ".join(s["label"] for s in d["states"])})
            elif op == "update_lifecycle":
                lc = get_lifecycle(store, a.get("lifecycle"))
                ch = {k: a[k] for k in ("name", "description", "names", "descriptions", "states", "transitions") if k in a}
                if "name" in ch:
                    ch["name"] = _name(store, ch["name"], lc["id"])
                if "states" in ch or "transitions" in ch:
                    clean_definition({"states": ch.get("states", lc["states"]), "transitions": ch.get("transitions", lc["transitions"])})  # checked; applied as given
                out.append({"action": {"op": op, "lifecycle": lc["id"], "fields": ch},
                            "fr": f"Modifier le cycle de vie « {lc['name']} » ({', '.join(ch)})", "en": f"Change lifecycle “{lc['name']}” ({', '.join(ch)})"})
            elif op == "delete_lifecycle":
                lc = get_lifecycle(store, a.get("lifecycle"))
                out.append({"action": {"op": op, "lifecycle": lc["id"]}, "fr": f"Supprimer le cycle de vie « {lc['name']} »",
                            "en": f"Delete lifecycle “{lc['name']}”"})
            elif op == "assign":
                t = a.get("object_type")
                if t not in TYPES:
                    _bad(f"object_type one of {list(TYPES)}")
                lc = get_lifecycle(store, a["lifecycle"]) if a.get("lifecycle") else None
                out.append({"action": {"op": op, "object_type": t, "lifecycle": lc["id"] if lc else ""},
                            "fr": f"Appliquer « {lc['name']} » aux {TYPES[t][0].lower()}" if lc else f"Retirer le cycle de vie des {TYPES[t][0].lower()}",
                            "en": f"Apply “{lc['name']}” to {TYPES[t][1].lower()}" if lc else f"Remove the lifecycle of {TYPES[t][1].lower()}"})
            elif op == "transition":
                info = transitions_of(store, str(a.get("ref") or ""))
                if not info.get("lifecycle_id"):
                    _bad("no lifecycle on this object type")
                to = str(a.get("to") or "")
                t = next((x for x in info["transitions"] if x["to"] == to or x["to_label"].lower() == to.lower() or x["id"] == to), None)
                if t is None:
                    _bad(f"« {info['label']} » ({info['state']['label']}) → « {to} » : pas de transition ; possibles : "
                         + (", ".join(x["to_label"] for x in info["transitions"]) or "aucune"))
                if not t["allowed"]:
                    _bad("transition bloquée : " + "; ".join(f"{c['label']} — {c['detail']}" for c in t["checks"] if not c["ok"]))
                if t["comment_required"] and not str(a.get("comment") or "").strip():
                    _bad("cette transition demande un commentaire (comment)")
                verb = "Promouvoir" if t["kind"] == "promote" else "Rétrograder"
                out.append({"action": {"op": op, "ref": info["ref"], "transition": t["id"], "comment": str(a.get("comment") or "")},
                            "fr": f"{verb} « {info['label']} » : {info['state']['label']} → {t['to_label']}",
                            "en": f"{'Promote' if t['kind'] == 'promote' else 'Demote'} “{info['label']}”: {info['state']['label']} → {t['to_label']}"})
        except ApiError as exc:
            raise ApiError(E.VALIDATION_ERROR, f"action {n} ({op}): {exc.message}") from None
    return out


def apply_ai_actions(store, actions, actor: dict = None) -> list:
    checked = validate_ai_actions(store, actions)
    res = []
    for c in checked:
        a = c["action"]
        op = a["op"]
        if op == "create_lifecycle":
            res.append({"op": op, "id": create_lifecycle(store, a)["id"]})
        elif op == "update_lifecycle":
            res.append({"op": op, "id": update_lifecycle(store, a["lifecycle"], a["fields"])["id"]})
        elif op == "delete_lifecycle":
            delete_lifecycle(store, a["lifecycle"])
            res.append({"op": op, "id": a["lifecycle"]})
        elif op == "assign":
            assign(store, a["object_type"], a["lifecycle"] or None)
            res.append({"op": op, "object_type": a["object_type"]})
        elif op == "transition":
            r = apply_transition(store, a["ref"], transition=a["transition"], comment=a["comment"], actor=actor)
            res.append({"op": op, "ref": a["ref"], "state": r["state"]["key"]})
    return res


def compact(store) -> dict:
    """For the assistant: lifecycles, assignments, conditions."""
    ov = overview(store)
    return {"lifecycles": [{"id": l["id"], "name": l["name"], "description": l["description"], "used_by": l["used_by"],
                            "states": [{k: s[k] for k in ("key", "label", "category", "initial", "final", "locked")} for s in l["states"]],
                            "transitions": [{k: t[k] for k in ("id", "from", "to", "kind", "label", "comment_required", "conditions")}
                                            for t in l["transitions"]]} for l in ov["lifecycles"]],
            "assignments": ov["assignments"], "object_types": list(TYPES), "conditions": {k: v[1] for k, v in CONDITIONS.items()},
            "categories": list(CATEGORIES)}


# ---------------------------------------------------------------------------------- defaults
def _seed(store):
    with store._lock:
        if store.conn.execute("SELECT COUNT(*) FROM lifecycles").fetchone()[0]:
            return
        if store.conn.execute("SELECT value FROM library_meta WHERE key='lifecycles_seeded'").fetchone():
            return
    S = lambda label, cat, color, **k: dict(label=label, category=cat, color=color, **k)  # noqa: E731
    defaults = [
        ("Projet — standard", "Projet d'ingénierie : étude, revue, livraison ; retour possible en étude.",
         [S("Brouillon", "new", "#64748b", initial=True), S("En étude", "in_progress", "#2563eb"),
          S("En revue", "review", "#d97706"), S("Livré", "done", "#16a34a", final=True, locked=True),
          S("Annulé", "cancelled", "#dc2626", final=True, locked=True)],
         [("Brouillon", "En étude", "Démarrer", [], False), ("En étude", "En revue", "Soumettre en revue", ["no_drc_error"], False),
          ("En revue", "Livré", "Livrer", ["all_tasks_done", "no_open_annotations", "subprojects_final"], False),
          ("En revue", "En étude", "Renvoyer en étude", [], True), ("Livré", "En étude", "Rouvrir", [], True),
          ("Brouillon", "Annulé", "Annuler", [], True), ("En étude", "Annulé", "Annuler", [], True),
          ("Annulé", "Brouillon", "Réactiver", [], False)]),
        ("Tâche — simple", "À faire → En cours → Terminée.",
         [S("À faire", "new", "#64748b", initial=True), S("En cours", "in_progress", "#2563eb"), S("Terminée", "done", "#16a34a", final=True)],
         [("À faire", "En cours", "Commencer", [], False), ("En cours", "Terminée", "Terminer", [], False),
          ("En cours", "À faire", "Remettre à faire", [], False), ("Terminée", "En cours", "Rouvrir", [], True)]),
        ("Document — approbation", "Livrable ou version : préparation, vérification, approbation, obsolescence.",
         [S("En préparation", "new", "#64748b", initial=True), S("Vérifié", "review", "#d97706"),
          S("Approuvé", "done", "#16a34a", final=True, locked=True), S("Obsolète", "cancelled", "#94a3b8", final=True, locked=True)],
         [("En préparation", "Vérifié", "Vérifier", ["has_revision"], False), ("Vérifié", "Approuvé", "Approuver", [], True),
          ("Vérifié", "En préparation", "Refuser", [], True), ("Approuvé", "Obsolète", "Rendre obsolète", [], True),
          ("Approuvé", "En préparation", "Nouvelle révision", [], True)]),
        ("Objet métier — validation", "Matériel, fonction de bibliothèque, fonction / localisation, maquette : conception, validation, mise en service.",
         [S("En conception", "new", "#64748b", initial=True), S("En validation", "review", "#d97706"),
          S("Validé", "done", "#16a34a", locked=True), S("Obsolète", "cancelled", "#94a3b8", final=True, locked=True)],
         [("En conception", "En validation", "Soumettre", [], False), ("En validation", "Validé", "Valider", ["no_open_annotations"], True),
          ("En validation", "En conception", "Refuser", [], True), ("Validé", "En conception", "Modifier", [], True),
          ("Validé", "Obsolète", "Rendre obsolète", [], True)]),
        ("Annotation — revue", "Ouverte → En cours → Résolue → Fermée (la clôture reste humaine).",
         [S("Ouverte", "new", "#dc2626", initial=True), S("En cours", "in_progress", "#2563eb"),
          S("Résolue", "review", "#16a34a"), S("Fermée", "done", "#64748b", final=True)],
         [("Ouverte", "En cours", "Prendre en charge", [], False), ("En cours", "Résolue", "Résoudre", [], False),
          ("Résolue", "Fermée", "Clôturer", [], False), ("Résolue", "Ouverte", "Rouvrir", [], True), ("Fermée", "Ouverte", "Rouvrir", [], True),
          ("Ouverte", "Fermée", "Clôturer sans suite", [], True)]),
    ]
    for name, desc, states, trs in defaults:
        try:
            create_lifecycle(store, {"name": name, "description": desc, "states": states,
                                     "transitions": [{"from": a, "to": b, "label": l, "conditions": c, "comment_required": cr}
                                                     for a, b, l, c, cr in trs]})
        except ApiError:
            pass
    with store._lock:
        store.conn.execute("INSERT OR REPLACE INTO library_meta(key, value) VALUES ('lifecycles_seeded', '1')")
        store.conn.commit()
