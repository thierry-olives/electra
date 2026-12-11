"use strict";
/* EtapX 3DInsight — fourth entry of the module switcher of the title bar
 * (EtapX Schematic | EtapX Catalog | EtapX Model | EtapX 3DInsight).
 *
 * Purpose: analysis and understanding of a 3D layout (implantation), with
 * automatic identification of the industrial equipment, AI-assisted.
 *
 * What is here:
 *  - import of 3D layout models in glTF 2.0 binary (.glb): button or drag and
 *    drop; the server keeps the file and its summary (insight3d.py,
 *    /insight/models), shared by every project of the database;
 *  - a built-in, dependency-free WebGL2 viewer: orbit (left drag), pan (right
 *    drag or Shift + drag), zoom (wheel), click = select an object, double-click
 *    = frame it (on empty space: the whole model), floor grid; a walk at eye height,
 *    and a character placed on a floor and walked with collisions (1st / 3rd person);
 *  - the node tree of the file (names, triangles) and the selected object's
 *    dimensions and position, from the server summary.
 * The automatic identification of equipment is not implemented yet: the view
 * says so plainly. Geometry compressed with Draco / meshopt and textures are
 * not drawn (base colours only).
 *
 * Its labels are registered here (I18N comes from i18n.js, loaded first);
 * the switcher is catalog_module.js (window.electraRegisterModule).
 */
(function () {
  const tr = (k, p) => (typeof t === "function" ? t(k, p) : k);
  const h = (v) => (typeof esc === "function" ? esc(v) : String(v == null ? "" : v));

  const TXT = {
    fr: { "mod.insight.desc": "Module d'analyse des implantations 3D et d'identification automatique des équipements industriels.",
      "tbar.tagline.insight": "Analyse et compréhension d'une implantation 3D, assisté par IA",
      "in.title": "EtapX 3DInsight", "in.sub": "Module d'analyse des implantations 3D et d'identification automatique des équipements industriels.",
      "in.empty.title": "Aucune implantation 3D", "in.empty.text": "Importez une maquette 3D au format GLB (glTF 2.0 binaire) : bouton « Importer un GLB… » ou glisser-déposer du fichier ici.",
      "in.models": "Maquettes 3D", "in.import": "Importer un GLB…", "in.importing": "Import de {name}…", "in.drop": "Déposez le fichier GLB pour l'importer",
      "in.nomodels": "Aucune maquette importée.", "in.onlyglb": "Seuls les fichiers .glb (glTF 2.0 binaire) sont acceptés.",
      "in.rename": "Renommer", "in.rename.ask": "Nouveau nom de la maquette :", "in.delete": "Supprimer", "in.delete.ask": "Supprimer la maquette « {name} » ?",
      "in.loading": "Chargement de la maquette…", "in.nogl": "Ce navigateur ne permet pas l'affichage 3D (WebGL2 indisponible).",
      "in.fit": "Vue d'ensemble", "in.grid": "Grille", "in.help": "Glisser : orbite (3 axes) · Ctrl + glisser : pivoter · clic droit ou Maj + glisser : déplacer · molette : zoom · clic : sélectionner · double-clic : cadrer",
      "in.info": "Maquette", "in.tree": "Arborescence", "in.tree.search": "Filtrer les objets…", "in.sel": "Objet sélectionné", "in.sel.none": "Cliquez un objet dans la vue ou dans l'arborescence.",
      "in.f.file": "Fichier", "in.f.size": "Taille", "in.f.nodes": "Nœuds", "in.f.meshes": "Maillages", "in.f.tris": "Triangles", "in.f.mats": "Matériaux",
      "in.f.dims": "Dimensions (L × H × P)", "in.f.gen": "Créé avec", "in.f.pos": "Centre (x, y, z)", "in.f.path": "Chemin", "in.f.mat": "Matériaux",
      "in.unnamed": "(nœud {i})", "in.unsupported": "Non affichable : {what}.", "in.textures": "Les textures ne sont pas affichées (couleurs de base uniquement).",
      "in.ai.note": "L'identification automatique des équipements (IA) n'est pas encore disponible : l'arborescence provient du fichier." },
    en: { "mod.insight.desc": "3D layout analysis and automatic identification of industrial equipment.",
      "tbar.tagline.insight": "Analysis and understanding of a 3D layout, AI-assisted",
      "in.title": "EtapX 3DInsight", "in.sub": "3D layout analysis and automatic identification of industrial equipment.",
      "in.empty.title": "No 3D layout", "in.empty.text": "Import a 3D model in GLB format (glTF 2.0 binary): \"Import a GLB…\" button or drag and drop the file here.",
      "in.models": "3D models", "in.import": "Import a GLB…", "in.importing": "Importing {name}…", "in.drop": "Drop the GLB file to import it",
      "in.nomodels": "No model imported.", "in.onlyglb": "Only .glb files (glTF 2.0 binary) are accepted.",
      "in.rename": "Rename", "in.rename.ask": "New model name:", "in.delete": "Delete", "in.delete.ask": "Delete the model \"{name}\"?",
      "in.loading": "Loading the model…", "in.nogl": "This browser cannot display 3D (WebGL2 unavailable).",
      "in.fit": "Fit all", "in.grid": "Grid", "in.help": "Drag: orbit (3 axes) · Ctrl + drag: roll · right-click or Shift + drag: pan · wheel: zoom · click: select · double-click: frame",
      "in.info": "Model", "in.tree": "Tree", "in.tree.search": "Filter objects…", "in.sel": "Selected object", "in.sel.none": "Click an object in the view or in the tree.",
      "in.f.file": "File", "in.f.size": "Size", "in.f.nodes": "Nodes", "in.f.meshes": "Meshes", "in.f.tris": "Triangles", "in.f.mats": "Materials",
      "in.f.dims": "Dimensions (W × H × D)", "in.f.gen": "Created with", "in.f.pos": "Centre (x, y, z)", "in.f.path": "Path", "in.f.mat": "Materials",
      "in.unnamed": "(node {i})", "in.unsupported": "Cannot be displayed: {what}.", "in.textures": "Textures are not displayed (base colours only).",
      "in.ai.note": "Automatic equipment identification (AI) is not available yet: the tree comes from the file." },
    de: { "mod.insight.desc": "Analyse von 3D-Aufstellungsplänen und automatische Erkennung von Industrieanlagen.",
      "tbar.tagline.insight": "Analyse und Verständnis eines 3D-Aufstellungsplans, KI-gestützt",
      "in.title": "EtapX 3DInsight", "in.sub": "Analyse von 3D-Aufstellungsplänen und automatische Erkennung von Industrieanlagen.",
      "in.empty.title": "Kein 3D-Aufstellungsplan", "in.empty.text": "Importieren Sie ein 3D-Modell im GLB-Format (glTF 2.0 binär): Schaltfläche „GLB importieren…“ oder Datei hierher ziehen.",
      "in.models": "3D-Modelle", "in.import": "GLB importieren…", "in.importing": "{name} wird importiert…", "in.drop": "GLB-Datei zum Importieren ablegen",
      "in.nomodels": "Kein Modell importiert.", "in.onlyglb": "Nur .glb-Dateien (glTF 2.0 binär) werden akzeptiert.",
      "in.rename": "Umbenennen", "in.rename.ask": "Neuer Modellname:", "in.delete": "Löschen", "in.delete.ask": "Modell „{name}“ löschen?",
      "in.loading": "Modell wird geladen…", "in.nogl": "Dieser Browser kann kein 3D anzeigen (WebGL2 nicht verfügbar).",
      "in.fit": "Gesamtansicht", "in.grid": "Raster", "in.help": "Ziehen: Orbit (3 Achsen) · Strg + Ziehen: Rollen · Rechtsklick oder Umschalt + Ziehen: Verschieben · Mausrad: Zoom · Klick: Auswählen · Doppelklick: Einpassen",
      "in.info": "Modell", "in.tree": "Struktur", "in.tree.search": "Objekte filtern…", "in.sel": "Ausgewähltes Objekt", "in.sel.none": "Klicken Sie ein Objekt in der Ansicht oder in der Struktur an.",
      "in.f.file": "Datei", "in.f.size": "Größe", "in.f.nodes": "Knoten", "in.f.meshes": "Netze", "in.f.tris": "Dreiecke", "in.f.mats": "Materialien",
      "in.f.dims": "Abmessungen (B × H × T)", "in.f.gen": "Erstellt mit", "in.f.pos": "Mitte (x, y, z)", "in.f.path": "Pfad", "in.f.mat": "Materialien",
      "in.unnamed": "(Knoten {i})", "in.unsupported": "Nicht darstellbar: {what}.", "in.textures": "Texturen werden nicht angezeigt (nur Grundfarben).",
      "in.ai.note": "Die automatische Erkennung der Anlagen (KI) ist noch nicht verfügbar: Die Struktur stammt aus der Datei." },
    es: { "mod.insight.desc": "Análisis de implantaciones 3D e identificación automática de equipos industriales.",
      "tbar.tagline.insight": "Análisis y comprensión de una implantación 3D, asistido por IA",
      "in.title": "EtapX 3DInsight", "in.sub": "Análisis de implantaciones 3D e identificación automática de equipos industriales.",
      "in.empty.title": "Ninguna implantación 3D", "in.empty.text": "Importe una maqueta 3D en formato GLB (glTF 2.0 binario): botón «Importar un GLB…» o arrastre el archivo aquí.",
      "in.models": "Maquetas 3D", "in.import": "Importar un GLB…", "in.importing": "Importando {name}…", "in.drop": "Suelte el archivo GLB para importarlo",
      "in.nomodels": "Ninguna maqueta importada.", "in.onlyglb": "Solo se aceptan archivos .glb (glTF 2.0 binario).",
      "in.rename": "Renombrar", "in.rename.ask": "Nuevo nombre de la maqueta:", "in.delete": "Eliminar", "in.delete.ask": "¿Eliminar la maqueta «{name}»?",
      "in.loading": "Cargando la maqueta…", "in.nogl": "Este navegador no puede mostrar 3D (WebGL2 no disponible).",
      "in.fit": "Vista general", "in.grid": "Cuadrícula", "in.help": "Arrastrar: órbita (3 ejes) · Ctrl + arrastrar: girar · clic derecho o Mayús + arrastrar: desplazar · rueda: zoom · clic: seleccionar · doble clic: encuadrar",
      "in.info": "Maqueta", "in.tree": "Árbol", "in.tree.search": "Filtrar objetos…", "in.sel": "Objeto seleccionado", "in.sel.none": "Haga clic en un objeto en la vista o en el árbol.",
      "in.f.file": "Archivo", "in.f.size": "Tamaño", "in.f.nodes": "Nodos", "in.f.meshes": "Mallas", "in.f.tris": "Triángulos", "in.f.mats": "Materiales",
      "in.f.dims": "Dimensiones (An × Al × P)", "in.f.gen": "Creado con", "in.f.pos": "Centro (x, y, z)", "in.f.path": "Ruta", "in.f.mat": "Materiales",
      "in.unnamed": "(nodo {i})", "in.unsupported": "No visualizable: {what}.", "in.textures": "Las texturas no se muestran (solo colores base).",
      "in.ai.note": "La identificación automática de equipos (IA) aún no está disponible: el árbol procede del archivo." },
    it: { "mod.insight.desc": "Analisi dei layout 3D e identificazione automatica delle apparecchiature industriali.",
      "tbar.tagline.insight": "Analisi e comprensione di un layout 3D, assistita dall'IA",
      "in.title": "EtapX 3DInsight", "in.sub": "Analisi dei layout 3D e identificazione automatica delle apparecchiature industriali.",
      "in.empty.title": "Nessun layout 3D", "in.empty.text": "Importa un modello 3D in formato GLB (glTF 2.0 binario): pulsante «Importa un GLB…» o trascina qui il file.",
      "in.models": "Modelli 3D", "in.import": "Importa un GLB…", "in.importing": "Importazione di {name}…", "in.drop": "Rilascia il file GLB per importarlo",
      "in.nomodels": "Nessun modello importato.", "in.onlyglb": "Sono accettati solo file .glb (glTF 2.0 binario).",
      "in.rename": "Rinomina", "in.rename.ask": "Nuovo nome del modello:", "in.delete": "Elimina", "in.delete.ask": "Eliminare il modello «{name}»?",
      "in.loading": "Caricamento del modello…", "in.nogl": "Questo browser non può visualizzare il 3D (WebGL2 non disponibile).",
      "in.fit": "Vista d'insieme", "in.grid": "Griglia", "in.help": "Trascina: orbita (3 assi) · Ctrl + trascina: ruota · clic destro o Maiusc + trascina: sposta · rotellina: zoom · clic: seleziona · doppio clic: inquadra",
      "in.info": "Modello", "in.tree": "Struttura", "in.tree.search": "Filtra oggetti…", "in.sel": "Oggetto selezionato", "in.sel.none": "Fai clic su un oggetto nella vista o nella struttura.",
      "in.f.file": "File", "in.f.size": "Dimensione", "in.f.nodes": "Nodi", "in.f.meshes": "Mesh", "in.f.tris": "Triangoli", "in.f.mats": "Materiali",
      "in.f.dims": "Dimensioni (L × A × P)", "in.f.gen": "Creato con", "in.f.pos": "Centro (x, y, z)", "in.f.path": "Percorso", "in.f.mat": "Materiali",
      "in.unnamed": "(nodo {i})", "in.unsupported": "Non visualizzabile: {what}.", "in.textures": "Le texture non sono visualizzate (solo colori base).",
      "in.ai.note": "L'identificazione automatica delle apparecchiature (IA) non è ancora disponibile: la struttura proviene dal file." },
    ja: { "mod.insight.desc": "3D レイアウトの解析と産業機器の自動識別。",
      "tbar.tagline.insight": "AI 支援による 3D レイアウトの解析と理解",
      "in.title": "EtapX 3DInsight", "in.sub": "3D レイアウトの解析と産業機器の自動識別。",
      "in.empty.title": "3D レイアウトがありません", "in.empty.text": "GLB 形式（glTF 2.0 バイナリ）の 3D モデルを取り込んでください：「GLB を取り込む…」ボタン、またはここにファイルをドラッグ＆ドロップ。",
      "in.models": "3D モデル", "in.import": "GLB を取り込む…", "in.importing": "{name} を取り込み中…", "in.drop": "GLB ファイルをドロップして取り込み",
      "in.nomodels": "取り込まれたモデルはありません。", "in.onlyglb": ".glb ファイル（glTF 2.0 バイナリ）のみ対応しています。",
      "in.rename": "名前を変更", "in.rename.ask": "モデルの新しい名前：", "in.delete": "削除", "in.delete.ask": "モデル「{name}」を削除しますか？",
      "in.loading": "モデルを読み込み中…", "in.nogl": "このブラウザーでは 3D を表示できません（WebGL2 が利用できません）。",
      "in.fit": "全体表示", "in.grid": "グリッド", "in.help": "ドラッグ：回転（3 軸）· Ctrl + ドラッグ：ロール · 右クリックまたは Shift + ドラッグ：移動 · ホイール：ズーム · クリック：選択 · ダブルクリック：フィット",
      "in.info": "モデル", "in.tree": "ツリー", "in.tree.search": "オブジェクトを絞り込む…", "in.sel": "選択中のオブジェクト", "in.sel.none": "ビューまたはツリーでオブジェクトをクリックしてください。",
      "in.f.file": "ファイル", "in.f.size": "サイズ", "in.f.nodes": "ノード", "in.f.meshes": "メッシュ", "in.f.tris": "三角形", "in.f.mats": "マテリアル",
      "in.f.dims": "寸法（幅 × 高さ × 奥行き）", "in.f.gen": "作成ツール", "in.f.pos": "中心 (x, y, z)", "in.f.path": "パス", "in.f.mat": "マテリアル",
      "in.unnamed": "（ノード {i}）", "in.unsupported": "表示できません：{what}。", "in.textures": "テクスチャは表示されません（基本色のみ）。",
      "in.ai.note": "機器の自動識別（AI）はまだ利用できません。ツリーはファイルの内容です。" },
    zh: { "mod.insight.desc": "三维布置分析与工业设备自动识别。",
      "tbar.tagline.insight": "AI 辅助的三维布置分析与理解",
      "in.title": "EtapX 3DInsight", "in.sub": "三维布置分析与工业设备自动识别。",
      "in.empty.title": "没有三维布置", "in.empty.text": "导入 GLB 格式（glTF 2.0 二进制）的三维模型：点击“导入 GLB…”按钮，或将文件拖放到此处。",
      "in.models": "三维模型", "in.import": "导入 GLB…", "in.importing": "正在导入 {name}…", "in.drop": "拖放 GLB 文件以导入",
      "in.nomodels": "尚未导入模型。", "in.onlyglb": "仅接受 .glb 文件（glTF 2.0 二进制）。",
      "in.rename": "重命名", "in.rename.ask": "模型新名称：", "in.delete": "删除", "in.delete.ask": "删除模型“{name}”？",
      "in.loading": "正在加载模型…", "in.nogl": "此浏览器无法显示三维（WebGL2 不可用）。",
      "in.fit": "全景", "in.grid": "网格", "in.help": "拖动：环绕（三轴）· Ctrl + 拖动：滚转 · 右键或 Shift + 拖动：平移 · 滚轮：缩放 · 单击：选择 · 双击：聚焦",
      "in.info": "模型", "in.tree": "结构树", "in.tree.search": "筛选对象…", "in.sel": "选中对象", "in.sel.none": "在视图或结构树中单击一个对象。",
      "in.f.file": "文件", "in.f.size": "大小", "in.f.nodes": "节点", "in.f.meshes": "网格", "in.f.tris": "三角形", "in.f.mats": "材质",
      "in.f.dims": "尺寸（宽 × 高 × 深）", "in.f.gen": "创建工具", "in.f.pos": "中心 (x, y, z)", "in.f.path": "路径", "in.f.mat": "材质",
      "in.unnamed": "（节点 {i}）", "in.unsupported": "无法显示：{what}。", "in.textures": "不显示纹理（仅基础颜色）。",
      "in.ai.note": "设备自动识别（AI）尚未提供：结构树来自文件。" },
  };
  // association with an EtapX Schematic project
  const TXT_PROJ = {
    fr: { "in.grp.design": "Projets schématiques (EtapX Schematic)", "in.grp.manage": "Projets non schématiques", "in.grp.manage.tag": "non schématique", "in.grp.manage.one": "Projet non schématique : pas de schéma dans EtapX Schematic",
      "in.project": "Projet", "in.proj.all": "Tous les projets", "in.proj.none": "Sans projet", "in.f.project": "Projet associé",
      "in.proj.unset": "Aucun", "in.openDesign": "Ouvrir dans EtapX Schematic", "in.nomodels.proj": "Aucune maquette associée à ce projet.",
      "in.others": "{n} autre(s) maquette(s) dans la base : choisissez « Tous les projets » pour les voir et les associer.", "in.archived": "corbeille",
      "in.import.into": "La maquette importée sera associée à « {p} »." },
    en: { "in.grp.design": "Schematic projects (EtapX Schematic)", "in.grp.manage": "Non-schematic projects", "in.grp.manage.tag": "non-schematic", "in.grp.manage.one": "Non-schematic project: no schematic in EtapX Schematic",
      "in.project": "Project", "in.proj.all": "All projects", "in.proj.none": "No project", "in.f.project": "Associated project",
      "in.proj.unset": "None", "in.openDesign": "Open in EtapX Schematic", "in.nomodels.proj": "No model associated with this project.",
      "in.others": "{n} other model(s) in the database: choose \"All projects\" to see and associate them.", "in.archived": "recycle bin",
      "in.import.into": "The imported model will be associated with \"{p}\"." },
    de: { "in.grp.design": "Projekte mit Schaltplan (EtapX Schematic)", "in.grp.manage": "Projekte ohne Schaltplan", "in.grp.manage.tag": "ohne Schaltplan", "in.grp.manage.one": "Projekt ohne Schaltplan: kein Schaltplan in EtapX Schematic",
      "in.project": "Projekt", "in.proj.all": "Alle Projekte", "in.proj.none": "Ohne Projekt", "in.f.project": "Zugeordnetes Projekt",
      "in.proj.unset": "Keines", "in.openDesign": "In EtapX Schematic öffnen", "in.nomodels.proj": "Diesem Projekt ist kein Modell zugeordnet.",
      "in.others": "{n} weitere(s) Modell(e) in der Datenbank: „Alle Projekte“ wählen, um sie zu sehen und zuzuordnen.", "in.archived": "Papierkorb",
      "in.import.into": "Das importierte Modell wird „{p}“ zugeordnet." },
    es: { "in.grp.design": "Proyectos esquemáticos (EtapX Schematic)", "in.grp.manage": "Proyectos no esquemáticos", "in.grp.manage.tag": "no esquemático", "in.grp.manage.one": "Proyecto no esquemático: sin esquema en EtapX Schematic",
      "in.project": "Proyecto", "in.proj.all": "Todos los proyectos", "in.proj.none": "Sin proyecto", "in.f.project": "Proyecto asociado",
      "in.proj.unset": "Ninguno", "in.openDesign": "Abrir en EtapX Schematic", "in.nomodels.proj": "Ninguna maqueta asociada a este proyecto.",
      "in.others": "{n} maqueta(s) más en la base: elija «Todos los proyectos» para verlas y asociarlas.", "in.archived": "papelera",
      "in.import.into": "La maqueta importada se asociará a «{p}»." },
    it: { "in.grp.design": "Progetti schematici (EtapX Schematic)", "in.grp.manage": "Progetti non schematici", "in.grp.manage.tag": "non schematico", "in.grp.manage.one": "Progetto non schematico: nessuno schema in EtapX Schematic",
      "in.project": "Progetto", "in.proj.all": "Tutti i progetti", "in.proj.none": "Senza progetto", "in.f.project": "Progetto associato",
      "in.proj.unset": "Nessuno", "in.openDesign": "Apri in EtapX Schematic", "in.nomodels.proj": "Nessun modello associato a questo progetto.",
      "in.others": "Altri {n} modelli nel database: scegli «Tutti i progetti» per vederli e associarli.", "in.archived": "cestino",
      "in.import.into": "Il modello importato sarà associato a «{p}»." },
    ja: { "in.grp.design": "図面ありのプロジェクト (EtapX Schematic)", "in.grp.manage": "図面なしのプロジェクト", "in.grp.manage.tag": "図面なし", "in.grp.manage.one": "図面なしのプロジェクト：EtapX Schematic に図面はありません",
      "in.project": "プロジェクト", "in.proj.all": "すべてのプロジェクト", "in.proj.none": "プロジェクトなし", "in.f.project": "関連プロジェクト",
      "in.proj.unset": "なし", "in.openDesign": "EtapX Schematic で開く", "in.nomodels.proj": "このプロジェクトに関連付けられたモデルはありません。",
      "in.others": "データベースに他のモデルが {n} 件あります：「すべてのプロジェクト」を選ぶと表示・関連付けできます。", "in.archived": "ごみ箱",
      "in.import.into": "取り込んだモデルは「{p}」に関連付けられます。" },
    zh: { "in.grp.design": "含图纸项目 (EtapX Schematic)", "in.grp.manage": "无图纸项目", "in.grp.manage.tag": "无图纸", "in.grp.manage.one": "无图纸项目：在 EtapX Schematic 中没有图纸",
      "in.project": "项目", "in.proj.all": "所有项目", "in.proj.none": "无项目", "in.f.project": "关联项目",
      "in.proj.unset": "无", "in.openDesign": "在 EtapX Schematic 中打开", "in.nomodels.proj": "没有与此项目关联的模型。",
      "in.others": "数据库中还有 {n} 个模型：选择“所有项目”即可查看并关联。", "in.archived": "回收站",
      "in.import.into": "导入的模型将关联到“{p}”。" },
  };
  // navigation (orbit / visit), viewpoints and guided tour, animations of the file
  const TXT_NAV = {
    fr: { "in.cams.none": "Ce fichier GLB ne contient aucune caméra : la maquette s'ouvre en vue d'ensemble. Pour en avoir une, exportez le GLB avec ses caméras (Blender : option « Caméras » de l'export glTF).", "in.cams": "Caméras du modèle", "in.cam.def": "Caméra {n}", "in.cam.tip": "Vue de la caméra enregistrée dans le GLB",
      "in.mode.orbit": "Orbite", "in.mode.walk": "Visite", "in.mode.orbit.tip": "Tourner autour de la maquette (V)",
      "in.mode.walk.tip": "Se déplacer à l'intérieur, à hauteur d'homme (V)", "in.speed": "Vitesse",
      "in.help.walk": "Z/W ↑ avancer · S ↓ reculer · Q/A ← D → pas de côté · R/F monter/descendre · Maj : plus vite · glisser : regarder · molette : avancer · double-clic : aller à ce point · Échap : orbite",
      "in.views": "Points de vue", "in.view.add": "Vue", "in.view.ask": "Nom du point de vue :", "in.view.def": "Vue {n}",
      "in.view.none": "Aucun point de vue. Placez la caméra puis « + Vue » pour l'enregistrer.", "in.view.up": "Monter", "in.view.down": "Descendre",
      "in.view.del.ask": "Supprimer le point de vue « {name} » ?", "in.tour.play": "Visite guidée", "in.tour.stop": "Arrêter",
      "in.anim.all": "Toutes les animations", "in.anim.n": "Animation {n}", "in.anim.play": "Lecture", "in.anim.pause": "Pause", "in.anim.loop": "En boucle",
      "in.f.anims": "Animations" },
    en: { "in.cams.none": "This GLB file contains no camera: the model opens on the overall view. To get one, export the GLB with its cameras (Blender: “Cameras” option of the glTF export).", "in.cams": "Model cameras", "in.cam.def": "Camera {n}", "in.cam.tip": "View of the camera stored in the GLB",
      "in.mode.orbit": "Orbit", "in.mode.walk": "Walk", "in.mode.orbit.tip": "Turn around the model (V)",
      "in.mode.walk.tip": "Move inside, at eye height (V)", "in.speed": "Speed",
      "in.help.walk": "W/Z ↑ forward · S ↓ back · A/Q ← D → sideways · R/F up/down · Shift: faster · drag: look · wheel: step · double-click: go there · Esc: orbit",
      "in.views": "Viewpoints", "in.view.add": "View", "in.view.ask": "Viewpoint name:", "in.view.def": "View {n}",
      "in.view.none": "No viewpoint. Place the camera, then \"+ View\" to save it.", "in.view.up": "Move up", "in.view.down": "Move down",
      "in.view.del.ask": "Delete the viewpoint \"{name}\"?", "in.tour.play": "Guided tour", "in.tour.stop": "Stop",
      "in.anim.all": "All animations", "in.anim.n": "Animation {n}", "in.anim.play": "Play", "in.anim.pause": "Pause", "in.anim.loop": "Loop",
      "in.f.anims": "Animations" },
    de: { "in.cams.none": "Diese GLB-Datei enthält keine Kamera: Das Modell öffnet sich in der Gesamtansicht. Exportieren Sie das GLB mit seinen Kameras (Blender: Option „Kameras“ beim glTF-Export).", "in.cams": "Kameras des Modells", "in.cam.def": "Kamera {n}", "in.cam.tip": "Ansicht der im GLB gespeicherten Kamera",
      "in.mode.orbit": "Orbit", "in.mode.walk": "Begehung", "in.mode.orbit.tip": "Um das Modell drehen (V)",
      "in.mode.walk.tip": "Im Inneren bewegen, auf Augenhöhe (V)", "in.speed": "Tempo",
      "in.help.walk": "W/Z ↑ vor · S ↓ zurück · A/Q ← D → seitwärts · R/F hoch/runter · Umschalt: schneller · Ziehen: umsehen · Mausrad: Schritt · Doppelklick: dorthin gehen · Esc: Orbit",
      "in.views": "Standpunkte", "in.view.add": "Ansicht", "in.view.ask": "Name des Standpunkts:", "in.view.def": "Ansicht {n}",
      "in.view.none": "Kein Standpunkt. Kamera platzieren, dann „+ Ansicht“ zum Speichern.", "in.view.up": "Nach oben", "in.view.down": "Nach unten",
      "in.view.del.ask": "Standpunkt „{name}“ löschen?", "in.tour.play": "Geführter Rundgang", "in.tour.stop": "Stopp",
      "in.anim.all": "Alle Animationen", "in.anim.n": "Animation {n}", "in.anim.play": "Abspielen", "in.anim.pause": "Pause", "in.anim.loop": "Endlos",
      "in.f.anims": "Animationen" },
    es: { "in.cams.none": "Este archivo GLB no contiene ninguna cámara: el modelo se abre en vista general. Para tener una, exporte el GLB con sus cámaras (Blender: opción «Cámaras» de la exportación glTF).", "in.cams": "Cámaras del modelo", "in.cam.def": "Cámara {n}", "in.cam.tip": "Vista de la cámara guardada en el GLB",
      "in.mode.orbit": "Órbita", "in.mode.walk": "Recorrido", "in.mode.orbit.tip": "Girar alrededor de la maqueta (V)",
      "in.mode.walk.tip": "Moverse por el interior, a la altura de los ojos (V)", "in.speed": "Velocidad",
      "in.help.walk": "W/Z ↑ avanzar · S ↓ retroceder · A/Q ← D → lateral · R/F subir/bajar · Mayús: más rápido · arrastrar: mirar · rueda: paso · doble clic: ir ahí · Esc: órbita",
      "in.views": "Puntos de vista", "in.view.add": "Vista", "in.view.ask": "Nombre del punto de vista:", "in.view.def": "Vista {n}",
      "in.view.none": "Ningún punto de vista. Coloque la cámara y pulse «+ Vista» para guardarlo.", "in.view.up": "Subir", "in.view.down": "Bajar",
      "in.view.del.ask": "¿Eliminar el punto de vista «{name}»?", "in.tour.play": "Visita guiada", "in.tour.stop": "Detener",
      "in.anim.all": "Todas las animaciones", "in.anim.n": "Animación {n}", "in.anim.play": "Reproducir", "in.anim.pause": "Pausa", "in.anim.loop": "En bucle",
      "in.f.anims": "Animaciones" },
    it: { "in.cams.none": "Questo file GLB non contiene telecamere: il modello si apre nella vista d'insieme. Per averne una, esporta il GLB con le sue telecamere (Blender: opzione «Telecamere» dell'esportazione glTF).", "in.cams": "Telecamere del modello", "in.cam.def": "Telecamera {n}", "in.cam.tip": "Vista della telecamera salvata nel GLB",
      "in.mode.orbit": "Orbita", "in.mode.walk": "Visita", "in.mode.orbit.tip": "Ruotare intorno al modello (V)",
      "in.mode.walk.tip": "Muoversi all'interno, all'altezza degli occhi (V)", "in.speed": "Velocità",
      "in.help.walk": "W/Z ↑ avanti · S ↓ indietro · A/Q ← D → laterale · R/F su/giù · Maiusc: più veloce · trascina: guardare · rotellina: passo · doppio clic: vai lì · Esc: orbita",
      "in.views": "Punti di vista", "in.view.add": "Vista", "in.view.ask": "Nome del punto di vista:", "in.view.def": "Vista {n}",
      "in.view.none": "Nessun punto di vista. Posiziona la camera, poi «+ Vista» per salvarlo.", "in.view.up": "Su", "in.view.down": "Giù",
      "in.view.del.ask": "Eliminare il punto di vista «{name}»?", "in.tour.play": "Visita guidata", "in.tour.stop": "Ferma",
      "in.anim.all": "Tutte le animazioni", "in.anim.n": "Animazione {n}", "in.anim.play": "Riproduci", "in.anim.pause": "Pausa", "in.anim.loop": "In loop",
      "in.f.anims": "Animazioni" },
    ja: { "in.cams.none": "この GLB ファイルにはカメラがありません。モデルは全体表示で開きます。カメラ付きで GLB を書き出してください（Blender：glTF 書き出しの「カメラ」オプション）。", "in.cams": "モデルのカメラ", "in.cam.def": "カメラ {n}", "in.cam.tip": "GLB に保存されたカメラの視点",
      "in.mode.orbit": "オービット", "in.mode.walk": "ウォーク", "in.mode.orbit.tip": "モデルの周りを回る (V)",
      "in.mode.walk.tip": "目の高さで内部を移動 (V)", "in.speed": "速度",
      "in.help.walk": "W/Z ↑ 前進 · S ↓ 後退 · A/Q ← D → 横移動 · R/F 上下 · Shift：速く · ドラッグ：見回す · ホイール：一歩 · ダブルクリック：その地点へ · Esc：オービット",
      "in.views": "視点", "in.view.add": "視点", "in.view.ask": "視点の名前：", "in.view.def": "視点 {n}",
      "in.view.none": "視点がありません。カメラを配置して「+ 視点」で保存します。", "in.view.up": "上へ", "in.view.down": "下へ",
      "in.view.del.ask": "視点「{name}」を削除しますか？", "in.tour.play": "ガイドツアー", "in.tour.stop": "停止",
      "in.anim.all": "すべてのアニメーション", "in.anim.n": "アニメーション {n}", "in.anim.play": "再生", "in.anim.pause": "一時停止", "in.anim.loop": "ループ",
      "in.f.anims": "アニメーション" },
    zh: { "in.cams.none": "此 GLB 文件不包含相机：模型以整体视图打开。如需相机，请连同相机一起导出 GLB（Blender：glTF 导出的“相机”选项）。", "in.cams": "模型相机", "in.cam.def": "相机 {n}", "in.cam.tip": "GLB 中保存的相机视角",
      "in.mode.orbit": "环绕", "in.mode.walk": "漫游", "in.mode.orbit.tip": "围绕模型旋转 (V)",
      "in.mode.walk.tip": "以人眼高度在内部移动 (V)", "in.speed": "速度",
      "in.help.walk": "W/Z ↑ 前进 · S ↓ 后退 · A/Q ← D → 横移 · R/F 上升/下降 · Shift：加速 · 拖动：环顾 · 滚轮：前进一步 · 双击：前往该点 · Esc：环绕",
      "in.views": "视点", "in.view.add": "视点", "in.view.ask": "视点名称：", "in.view.def": "视点 {n}",
      "in.view.none": "没有视点。放置相机后点击“+ 视点”保存。", "in.view.up": "上移", "in.view.down": "下移",
      "in.view.del.ask": "删除视点“{name}”？", "in.tour.play": "导览", "in.tour.stop": "停止",
      "in.anim.all": "全部动画", "in.anim.n": "动画 {n}", "in.anim.play": "播放", "in.anim.pause": "暂停", "in.anim.loop": "循环",
      "in.f.anims": "动画" },
  };
  // character (avatar) walked through the scene
  // overview of the models of a project and its sub-projects; foldable sections; load errors
  const TXT_OV = {
    fr: { "in.ov.btn": "Toutes les maquettes", "in.ov.tip": "Toutes les maquettes du projet et de ses sous-projets, chacune dans sa zone",
      "in.ov.title": "Toutes les maquettes — {p}", "in.ov.all": "Tous les projets", "in.ov.none": "Sans projet", "in.ov.n": "{n} maquette(s)",
      "in.ov.close": "Fermer (revenir à la maquette ouverte)", "in.ov.open": "Ouvrir cette maquette et activer le projet « {p} »",
      "in.ov.thumb": "Aperçu en cours…", "in.ov.nothumb": "Aperçu indisponible", "in.ov.sub": "Sous-projet",
      "in.fold.tip": "Plier / déplier", "in.err.load": "Chargement impossible ({msg}). Vérifiez que le serveur EtapX est démarré, puis rechargez la page." },
    en: { "in.ov.btn": "All models", "in.ov.tip": "Every model of the project and of its sub-projects, each in its own zone",
      "in.ov.title": "All models — {p}", "in.ov.all": "All projects", "in.ov.none": "No project", "in.ov.n": "{n} model(s)",
      "in.ov.close": "Close (back to the open model)", "in.ov.open": "Open this model and make “{p}” the active project",
      "in.ov.thumb": "Rendering preview…", "in.ov.nothumb": "No preview", "in.ov.sub": "Sub-project",
      "in.fold.tip": "Fold / unfold", "in.err.load": "Loading failed ({msg}). Check that the EtapX server is running, then reload the page." },
    de: { "in.ov.btn": "Alle Modelle", "in.ov.tip": "Alle Modelle des Projekts und seiner Unterprojekte, jedes in seinem Bereich",
      "in.ov.title": "Alle Modelle — {p}", "in.ov.all": "Alle Projekte", "in.ov.none": "Ohne Projekt", "in.ov.n": "{n} Modell(e)",
      "in.ov.close": "Schließen (zurück zum geöffneten Modell)", "in.ov.open": "Dieses Modell öffnen und „{p}“ als aktives Projekt setzen",
      "in.ov.thumb": "Vorschau wird erstellt…", "in.ov.nothumb": "Keine Vorschau", "in.ov.sub": "Unterprojekt",
      "in.fold.tip": "Ein- / ausklappen", "in.err.load": "Laden fehlgeschlagen ({msg}). Prüfen Sie, ob der EtapX-Server läuft, und laden Sie die Seite neu." },
    es: { "in.ov.btn": "Todas las maquetas", "in.ov.tip": "Todas las maquetas del proyecto y de sus subproyectos, cada una en su zona",
      "in.ov.title": "Todas las maquetas — {p}", "in.ov.all": "Todos los proyectos", "in.ov.none": "Sin proyecto", "in.ov.n": "{n} maqueta(s)",
      "in.ov.close": "Cerrar (volver a la maqueta abierta)", "in.ov.open": "Abrir esta maqueta y activar el proyecto «{p}»",
      "in.ov.thumb": "Generando vista previa…", "in.ov.nothumb": "Sin vista previa", "in.ov.sub": "Subproyecto",
      "in.fold.tip": "Plegar / desplegar", "in.err.load": "Error de carga ({msg}). Compruebe que el servidor EtapX está en marcha y recargue la página." },
    it: { "in.ov.btn": "Tutti i modelli", "in.ov.tip": "Tutti i modelli del progetto e dei suoi sottoprogetti, ciascuno nella sua zona",
      "in.ov.title": "Tutti i modelli — {p}", "in.ov.all": "Tutti i progetti", "in.ov.none": "Senza progetto", "in.ov.n": "{n} modello/i",
      "in.ov.close": "Chiudi (torna al modello aperto)", "in.ov.open": "Apri questo modello e attiva il progetto «{p}»",
      "in.ov.thumb": "Anteprima in corso…", "in.ov.nothumb": "Anteprima non disponibile", "in.ov.sub": "Sottoprogetto",
      "in.fold.tip": "Comprimi / espandi", "in.err.load": "Caricamento non riuscito ({msg}). Verificate che il server EtapX sia avviato, poi ricaricate la pagina." },
    ja: { "in.ov.btn": "すべてのモデル", "in.ov.tip": "プロジェクトとサブプロジェクトのすべてのモデル（それぞれ個別の領域）",
      "in.ov.title": "すべてのモデル — {p}", "in.ov.all": "すべてのプロジェクト", "in.ov.none": "プロジェクトなし", "in.ov.n": "{n} モデル",
      "in.ov.close": "閉じる（開いているモデルに戻る）", "in.ov.open": "このモデルを開き、「{p}」をアクティブなプロジェクトにする",
      "in.ov.thumb": "プレビューを作成中…", "in.ov.nothumb": "プレビューなし", "in.ov.sub": "サブプロジェクト",
      "in.fold.tip": "折りたたむ / 展開する", "in.err.load": "読み込みに失敗しました（{msg}）。EtapX サーバーが起動していることを確認し、ページを再読み込みしてください。" },
    zh: { "in.ov.btn": "全部模型", "in.ov.tip": "项目及其子项目的所有模型，每个模型一个区域",
      "in.ov.title": "全部模型 — {p}", "in.ov.all": "所有项目", "in.ov.none": "无项目", "in.ov.n": "{n} 个模型",
      "in.ov.close": "关闭（返回已打开的模型）", "in.ov.open": "打开此模型并将“{p}”设为当前项目",
      "in.ov.thumb": "正在生成预览…", "in.ov.nothumb": "无预览", "in.ov.sub": "子项目",
      "in.fold.tip": "折叠 / 展开", "in.err.load": "加载失败（{msg}）。请确认 EtapX 服务器已启动，然后重新加载页面。" },
  };
  const TXT_LOC = {
    fr: { "in.loc.zoom": "Zoomer sur l'objet choisi", "in.loc.zoom.tip": "Un clic dans l'arborescence cadre l'objet dans la vue 3D (vue orbite) ; il clignote et un repère l'entoure",
      "in.loc.enter": "Entrée : localiser le premier objet trouvé", "in.loc.btn": "Localiser", "in.loc.btn.tip": "Cadrer l'objet et le faire clignoter" },
    en: { "in.loc.zoom": "Zoom on the chosen object", "in.loc.zoom.tip": "A click in the tree frames the object in the 3D view (orbit view); it blinks and a marker rings it",
      "in.loc.enter": "Enter: locate the first object found", "in.loc.btn": "Locate", "in.loc.btn.tip": "Frame the object and make it blink" },
    de: { "in.loc.zoom": "Auf das gewählte Objekt zoomen", "in.loc.zoom.tip": "Ein Klick im Baum rahmt das Objekt in der 3D-Ansicht ein (Orbit); es blinkt und wird markiert",
      "in.loc.enter": "Eingabe: erstes gefundenes Objekt lokalisieren", "in.loc.btn": "Lokalisieren", "in.loc.btn.tip": "Objekt einrahmen und blinken lassen" },
    es: { "in.loc.zoom": "Ampliar el objeto elegido", "in.loc.zoom.tip": "Un clic en el árbol encuadra el objeto en la vista 3D (órbita); parpadea y un marcador lo rodea",
      "in.loc.enter": "Intro: localizar el primer objeto encontrado", "in.loc.btn": "Localizar", "in.loc.btn.tip": "Encuadrar el objeto y hacerlo parpadear" },
    it: { "in.loc.zoom": "Zoom sull'oggetto scelto", "in.loc.zoom.tip": "Un clic nell'albero inquadra l'oggetto nella vista 3D (orbita); lampeggia e un indicatore lo circonda",
      "in.loc.enter": "Invio: localizza il primo oggetto trovato", "in.loc.btn": "Localizza", "in.loc.btn.tip": "Inquadra l'oggetto e fallo lampeggiare" },
    ja: { "in.loc.zoom": "選択したオブジェクトにズーム", "in.loc.zoom.tip": "ツリーをクリックすると 3D ビュー（オービット）でオブジェクトを表示し、点滅してマーカーで囲みます",
      "in.loc.enter": "Enter：最初に見つかったオブジェクトを表示", "in.loc.btn": "位置を表示", "in.loc.btn.tip": "オブジェクトを表示して点滅させる" },
    zh: { "in.loc.zoom": "缩放到所选对象", "in.loc.zoom.tip": "在树中单击即在 3D 视图（轨道视图）中显示该对象；对象闪烁并有标记环绕",
      "in.loc.enter": "回车：定位第一个找到的对象", "in.loc.btn": "定位", "in.loc.btn.tip": "显示对象并使其闪烁" },
  };
  const TXT_ENDS = {
    fr: { "in.ends.btn": "Tenant / aboutissant", "in.ends.btn.tip": "Câble, fil, chemin : deux vues à côté de la scène, zoomées sur chacune de ses extrémités, pour suivre son cheminement",
      "in.ends.a": "Tenant", "in.ends.b": "Aboutissant", "in.ends.near": "près de « {obj} »", "in.ends.none": "aucun équipement proche",
      "in.ends.swap": "Inverser tenant et aboutissant", "in.ends.close": "Fermer les vues tenant / aboutissant", "in.ends.fail": "Extrémités introuvables pour cet objet.",
      "in.ends.hint": "molette : zoom · glisser : tourner · double-clic : recentrer", "in.ends.pick.tip": "Corriger cette extrémité : cliquez ensuite sur le bon point dans la vue principale", "in.ends.title": "« {obj} » — ≈ {len} le long du câble" },
    en: { "in.ends.btn": "From / to ends", "in.ends.btn.tip": "Cable, wire, tray: two views beside the scene, zoomed on each of its ends, to follow its route",
      "in.ends.a": "From", "in.ends.b": "To", "in.ends.near": "near “{obj}”", "in.ends.none": "no equipment nearby",
      "in.ends.swap": "Swap from and to", "in.ends.close": "Close the from / to views", "in.ends.fail": "No ends found for this object.",
      "in.ends.hint": "wheel: zoom · drag: turn · double-click: re-centre", "in.ends.pick.tip": "Correct this end: then click the right point in the main view", "in.ends.title": "“{obj}” — ≈ {len} along the cable" },
    de: { "in.ends.btn": "Anfang / Ende", "in.ends.btn.tip": "Kabel, Leitung, Trasse: zwei Ansichten neben der Szene, auf jedes Ende gezoomt, um den Verlauf zu verfolgen",
      "in.ends.a": "Anfang", "in.ends.b": "Ende", "in.ends.near": "bei „{obj}“", "in.ends.none": "kein Gerät in der Nähe",
      "in.ends.swap": "Anfang und Ende tauschen", "in.ends.close": "Ansichten Anfang / Ende schließen", "in.ends.fail": "Keine Enden für dieses Objekt gefunden.",
      "in.ends.hint": "Mausrad: Zoom · Ziehen: drehen · Doppelklick: zentrieren", "in.ends.pick.tip": "Dieses Ende korrigieren: dann den richtigen Punkt in der Hauptansicht anklicken", "in.ends.title": "„{obj}“ — ≈ {len} entlang des Kabels" },
    es: { "in.ends.btn": "Origen / destino", "in.ends.btn.tip": "Cable, hilo, bandeja: dos vistas junto a la escena, ampliadas en cada extremo, para seguir su recorrido",
      "in.ends.a": "Origen", "in.ends.b": "Destino", "in.ends.near": "cerca de «{obj}»", "in.ends.none": "ningún equipo cerca",
      "in.ends.swap": "Invertir origen y destino", "in.ends.close": "Cerrar las vistas origen / destino", "in.ends.fail": "No se encontraron extremos para este objeto.",
      "in.ends.hint": "rueda: zoom · arrastrar: girar · doble clic: recentrar", "in.ends.pick.tip": "Corregir este extremo: luego haga clic en el punto correcto de la vista principal", "in.ends.title": "«{obj}» — ≈ {len} a lo largo del cable" },
    it: { "in.ends.btn": "Origine / destinazione", "in.ends.btn.tip": "Cavo, filo, passerella: due viste accanto alla scena, ingrandite su ciascuna estremità, per seguirne il percorso",
      "in.ends.a": "Origine", "in.ends.b": "Destinazione", "in.ends.near": "vicino a «{obj}»", "in.ends.none": "nessuna apparecchiatura vicina",
      "in.ends.swap": "Inverti origine e destinazione", "in.ends.close": "Chiudi le viste origine / destinazione", "in.ends.fail": "Estremità non trovate per questo oggetto.",
      "in.ends.hint": "rotella: zoom · trascinare: ruotare · doppio clic: ricentrare", "in.ends.pick.tip": "Correggi questa estremità: poi clicca il punto giusto nella vista principale", "in.ends.title": "«{obj}» — ≈ {len} lungo il cavo" },
    ja: { "in.ends.btn": "始点 / 終点", "in.ends.btn.tip": "ケーブル・電線・トレイ：両端をそれぞれ拡大した 2 つのビューを横に表示し、経路を追跡します",
      "in.ends.a": "始点", "in.ends.b": "終点", "in.ends.near": "「{obj}」付近", "in.ends.none": "近くに機器なし",
      "in.ends.swap": "始点と終点を入れ替え", "in.ends.close": "始点 / 終点ビューを閉じる", "in.ends.fail": "このオブジェクトの端点が見つかりません。",
      "in.ends.hint": "ホイール：ズーム · ドラッグ：回転 · ダブルクリック：中心に戻す", "in.ends.pick.tip": "この端点を修正：続けてメインビューで正しい点をクリック", "in.ends.title": "「{obj}」— ケーブル沿い約 {len}" },
    zh: { "in.ends.btn": "起点 / 终点", "in.ends.btn.tip": "电缆、导线、桥架：在场景旁打开两个视图，分别放大其两端，以跟踪其走向",
      "in.ends.a": "起点", "in.ends.b": "终点", "in.ends.near": "靠近“{obj}”", "in.ends.none": "附近无设备",
      "in.ends.swap": "交换起点和终点", "in.ends.close": "关闭起点 / 终点视图", "in.ends.fail": "未找到该对象的端点。",
      "in.ends.hint": "滚轮：缩放 · 拖动：旋转 · 双击：重新居中", "in.ends.pick.tip": "修正此端点：然后在主视图中单击正确的点", "in.ends.title": "“{obj}”— 沿电缆约 {len}" },
  };
  // object identification launched from the Model section: deterministic rules (scene_identify.py), the etap AI assistant, or both
  const TXT_ID = {
    fr: { "in.col.tip": "Glisser pour redimensionner la colonne · double-clic : largeur par défaut", "in.sg.view": "Voir", "in.sg.look": "Affichage", "in.f.seeinfo": "Projet SEE", "in.f.seeinfo.v": "Fonctions {f} · Localisations {l} · {n} références", "in.fac.lbl": "Catégories", "in.fac.3d": "Maquette : le reste en rayons X", "in.fac.3d.tip": "Les catégories décochées restent visibles en rayons X dans la maquette", "in.fac.vis.tip": "Maquette : visible → rayons X → masqué", "in.fac.reset": "Tout afficher", "in.fac.other": "Autres", "in.org.lbl": "Organiser par", "in.org.mount": "Monté sur", "in.org.cat": "Catégorie", "in.org.fn": "Fonction", "in.org.glb": "Fichier", "in.org.nwires": "{n} fils", "in.org.wires": "Câbles et fils", "in.org.nofn": "Sans fonction", "in.org.more": "Liste limitée aux 1 500 premiers objets : affinez la recherche ou les catégories.", "in.sg.wires": "Fils", "in.conn.all": "Tous", "in.conn.show.tip": "Voir les fils qui partent (Tenants) et / ou qui arrivent (Aboutissants) — Isoler ou Rayons X", "in.sg.av": "Personnage", "in.id.lbl": "Identifier les objets", "in.id.rules": "Par règles", "in.id.ai": "Par IA", "in.id.both": "Règles +",
      "in.id.rules.tip": "Règles déterministes sur les noms et l'arborescence des objets (rapide, reproductible). Vous choisissez ensuite ce qui est créé.",
      "in.id.ai.tip": "L'assistant etap AI analyse la scène 3D et propose des fonctions (=) et localisations (+) ; rien n'est créé sans votre accord.",
      "in.id.both.tip": "D'abord les règles, puis l'assistant etap AI sur les objets que les règles n'ont pas reconnus.",
      "in.id.noproj": "Associez d'abord la maquette à un projet (liste « Projet » ci-dessus).", "in.id.title": "Identification des objets par règles",
      "in.id.other": "Scène analysée : « {name} », la maquette la plus récente du projet (pas celle affichée).",
      "in.id.next": "Ensuite, l'assistant etap AI examinera les {n} objet(s) non reconnu(s).", "in.id.allrec": "Les règles ont reconnu tous les objets : rien de plus à confier à l'IA.",
      "in.id.apply.ai": "Créer la sélection puis lancer l'IA", "in.id.go.ai": "Continuer avec l'IA", "in.id.noai": "L'assistant etap AI n'est pas disponible." },
    en: { "in.col.tip": "Drag to resize the column · double-click: default width", "in.sg.view": "View", "in.sg.look": "Display", "in.f.seeinfo": "SEE project", "in.f.seeinfo.v": "Functions {f} · Locations {l} · {n} part numbers", "in.fac.lbl": "Categories", "in.fac.3d": "Model: the rest in X-ray", "in.fac.3d.tip": "Unticked categories stay visible in X-ray in the model", "in.fac.vis.tip": "Model: visible → X-ray → hidden", "in.fac.reset": "Show all", "in.fac.other": "Others", "in.org.lbl": "Organise by", "in.org.mount": "Mounted on", "in.org.cat": "Category", "in.org.fn": "Function", "in.org.glb": "File", "in.org.nwires": "{n} wires", "in.org.wires": "Cables and wires", "in.org.nofn": "No function", "in.org.more": "List limited to the first 1,500 objects: refine the search or the categories.", "in.sg.wires": "Wires", "in.conn.all": "All", "in.conn.show.tip": "Show the wires leaving (From) and / or arriving (To) — Isolate or X-ray", "in.sg.av": "Character", "in.id.lbl": "Identify the objects", "in.id.rules": "By rules", "in.id.ai": "By AI", "in.id.both": "Rules +",
      "in.id.rules.tip": "Deterministic rules on the object names and tree (fast, repeatable). You then choose what is created.",
      "in.id.ai.tip": "The etap AI assistant analyses the 3D scene and proposes functions (=) and locations (+); nothing is created without your approval.",
      "in.id.both.tip": "The rules first, then the etap AI assistant on the objects the rules did not recognise.",
      "in.id.noproj": "First associate the model with a project (“Project” list above).", "in.id.title": "Object identification by rules",
      "in.id.other": "Scene analysed: “{name}”, the newest model of the project (not the one shown).",
      "in.id.next": "Then the etap AI assistant will look at the {n} object(s) not recognised.", "in.id.allrec": "The rules recognised every object: nothing more for the AI.",
      "in.id.apply.ai": "Create the selection, then run the AI", "in.id.go.ai": "Continue with the AI", "in.id.noai": "The etap AI assistant is not available." },
    de: { "in.col.tip": "Ziehen, um die Spalte zu verbreitern · Doppelklick: Standardbreite", "in.sg.view": "Ansicht", "in.sg.look": "Darstellung", "in.f.seeinfo": "SEE-Projekt", "in.f.seeinfo.v": "Funktionen {f} · Orte {l} · {n} Artikelnummern", "in.fac.lbl": "Kategorien", "in.fac.3d": "Modell: der Rest im Röntgenmodus", "in.fac.3d.tip": "Abgewählte Kategorien bleiben im Modell im Röntgenmodus sichtbar", "in.fac.vis.tip": "Modell: sichtbar → Röntgen → ausgeblendet", "in.fac.reset": "Alles zeigen", "in.fac.other": "Sonstige", "in.org.lbl": "Ordnen nach", "in.org.mount": "Montiert auf", "in.org.cat": "Kategorie", "in.org.fn": "Funktion", "in.org.glb": "Datei", "in.org.nwires": "{n} Leitungen", "in.org.wires": "Kabel und Leitungen", "in.org.nofn": "Ohne Funktion", "in.org.more": "Liste auf die ersten 1.500 Objekte begrenzt: Suche oder Kategorien verfeinern.", "in.sg.wires": "Leitungen", "in.conn.all": "Alle", "in.conn.show.tip": "Abgehende (From) und / oder ankommende (To) Leitungen zeigen — Isolieren oder Röntgen", "in.sg.av": "Figur", "in.id.lbl": "Objekte erkennen", "in.id.rules": "Mit Regeln", "in.id.ai": "Mit KI", "in.id.both": "Regeln +",
      "in.id.rules.tip": "Deterministische Regeln auf Namen und Struktur der Objekte (schnell, reproduzierbar). Sie wählen danach, was angelegt wird.",
      "in.id.ai.tip": "Der etap AI-Assistent analysiert die 3D-Szene und schlägt Funktionen (=) und Orte (+) vor; nichts wird ohne Ihre Zustimmung angelegt.",
      "in.id.both.tip": "Zuerst die Regeln, dann der etap AI-Assistent für die Objekte, die die Regeln nicht erkannt haben.",
      "in.id.noproj": "Verknüpfen Sie das Modell zuerst mit einem Projekt (Liste „Projekt“ oben).", "in.id.title": "Objekterkennung mit Regeln",
      "in.id.other": "Analysierte Szene: „{name}“, das neueste Modell des Projekts (nicht das angezeigte).",
      "in.id.next": "Danach prüft der etap AI-Assistent die {n} nicht erkannten Objekte.", "in.id.allrec": "Die Regeln haben alle Objekte erkannt: nichts weiter für die KI.",
      "in.id.apply.ai": "Auswahl anlegen, dann KI starten", "in.id.go.ai": "Weiter mit der KI", "in.id.noai": "Der etap AI-Assistent ist nicht verfügbar." },
    es: { "in.col.tip": "Arrastrar para redimensionar la columna · doble clic: ancho por defecto", "in.sg.view": "Ver", "in.sg.look": "Visualización", "in.f.seeinfo": "Proyecto SEE", "in.f.seeinfo.v": "Funciones {f} · Ubicaciones {l} · {n} referencias", "in.fac.lbl": "Categorías", "in.fac.3d": "Maqueta: el resto en rayos X", "in.fac.3d.tip": "Las categorías desmarcadas siguen visibles en rayos X en la maqueta", "in.fac.vis.tip": "Maqueta: visible → rayos X → oculto", "in.fac.reset": "Mostrar todo", "in.fac.other": "Otros", "in.org.lbl": "Organizar por", "in.org.mount": "Montado sobre", "in.org.cat": "Categoría", "in.org.fn": "Función", "in.org.glb": "Archivo", "in.org.nwires": "{n} hilos", "in.org.wires": "Cables e hilos", "in.org.nofn": "Sin función", "in.org.more": "Lista limitada a los primeros 1.500 objetos: afine la búsqueda o las categorías.", "in.sg.wires": "Hilos", "in.conn.all": "Todos", "in.conn.show.tip": "Ver los hilos que salen (From) y / o llegan (To) — Aislar o Rayos X", "in.sg.av": "Personaje", "in.id.lbl": "Identificar los objetos", "in.id.rules": "Por reglas", "in.id.ai": "Por IA", "in.id.both": "Reglas +",
      "in.id.rules.tip": "Reglas deterministas sobre los nombres y el árbol de los objetos (rápido, reproducible). Después elige lo que se crea.",
      "in.id.ai.tip": "El asistente etap AI analiza la escena 3D y propone funciones (=) y ubicaciones (+); no se crea nada sin su acuerdo.",
      "in.id.both.tip": "Primero las reglas, luego el asistente etap AI sobre los objetos que las reglas no reconocieron.",
      "in.id.noproj": "Asocie primero la maqueta a un proyecto (lista «Proyecto» de arriba).", "in.id.title": "Identificación de objetos por reglas",
      "in.id.other": "Escena analizada: «{name}», la maqueta más reciente del proyecto (no la mostrada).",
      "in.id.next": "Después, el asistente etap AI examinará los {n} objeto(s) no reconocido(s).", "in.id.allrec": "Las reglas reconocieron todos los objetos: nada más para la IA.",
      "in.id.apply.ai": "Crear la selección y lanzar la IA", "in.id.go.ai": "Continuar con la IA", "in.id.noai": "El asistente etap AI no está disponible." },
    it: { "in.col.tip": "Trascina per ridimensionare la colonna · doppio clic: larghezza predefinita", "in.sg.view": "Vista", "in.sg.look": "Visualizzazione", "in.f.seeinfo": "Progetto SEE", "in.f.seeinfo.v": "Funzioni {f} · Ubicazioni {l} · {n} codici", "in.fac.lbl": "Categorie", "in.fac.3d": "Modello: il resto ai raggi X", "in.fac.3d.tip": "Le categorie deselezionate restano visibili ai raggi X nel modello", "in.fac.vis.tip": "Modello: visibile → raggi X → nascosto", "in.fac.reset": "Mostra tutto", "in.fac.other": "Altri", "in.org.lbl": "Organizza per", "in.org.mount": "Montato su", "in.org.cat": "Categoria", "in.org.fn": "Funzione", "in.org.glb": "File", "in.org.nwires": "{n} fili", "in.org.wires": "Cavi e fili", "in.org.nofn": "Senza funzione", "in.org.more": "Elenco limitato ai primi 1.500 oggetti: affinare la ricerca o le categorie.", "in.sg.wires": "Fili", "in.conn.all": "Tutti", "in.conn.show.tip": "Vedere i fili in partenza (From) e / o in arrivo (To) — Isola o Raggi X", "in.sg.av": "Personaggio", "in.id.lbl": "Identifica gli oggetti", "in.id.rules": "Con regole", "in.id.ai": "Con IA", "in.id.both": "Regole +",
      "in.id.rules.tip": "Regole deterministiche sui nomi e sulla struttura degli oggetti (rapido, riproducibile). Poi sceglie cosa creare.",
      "in.id.ai.tip": "L'assistente etap AI analizza la scena 3D e propone funzioni (=) e ubicazioni (+); nulla viene creato senza il suo consenso.",
      "in.id.both.tip": "Prima le regole, poi l'assistente etap AI sugli oggetti che le regole non hanno riconosciuto.",
      "in.id.noproj": "Associ prima il modello a un progetto (elenco «Progetto» qui sopra).", "in.id.title": "Identificazione degli oggetti con regole",
      "in.id.other": "Scena analizzata: «{name}», il modello più recente del progetto (non quello visualizzato).",
      "in.id.next": "Poi l'assistente etap AI esaminerà gli {n} oggetti non riconosciuti.", "in.id.allrec": "Le regole hanno riconosciuto tutti gli oggetti: nient'altro per l'IA.",
      "in.id.apply.ai": "Crea la selezione e avvia l'IA", "in.id.go.ai": "Continua con l'IA", "in.id.noai": "L'assistente etap AI non è disponibile." },
    ja: { "in.col.tip": "ドラッグで列の幅を変更 · ダブルクリックで既定の幅", "in.sg.view": "表示", "in.sg.look": "表示モード", "in.f.seeinfo": "SEE プロジェクト", "in.f.seeinfo.v": "機能 {f} · 位置 {l} · 品番 {n} 件", "in.fac.lbl": "カテゴリ", "in.fac.3d": "モデル：その他を X 線表示", "in.fac.3d.tip": "チェックを外したカテゴリはモデル内で X 線表示のまま", "in.fac.vis.tip": "モデル：表示 → X 線 → 非表示", "in.fac.reset": "すべて表示", "in.fac.other": "その他", "in.org.lbl": "整理方法", "in.org.mount": "取付先", "in.org.cat": "カテゴリ", "in.org.fn": "機能", "in.org.glb": "ファイル", "in.org.nwires": "電線 {n} 本", "in.org.wires": "ケーブルと電線", "in.org.nofn": "機能なし", "in.org.more": "最初の 1,500 オブジェクトのみ表示：検索またはカテゴリを絞り込んでください。", "in.sg.wires": "電線", "in.conn.all": "すべて", "in.conn.show.tip": "出発 (From) / 到着 (To) の電線を表示 — 分離表示または X 線", "in.sg.av": "キャラクター", "in.id.lbl": "オブジェクトを識別", "in.id.rules": "ルール", "in.id.ai": "AI", "in.id.both": "ルール +",
      "in.id.rules.tip": "オブジェクトの名前とツリーに対する決定論的ルール（高速・再現可能）。作成する項目はその後で選択します。",
      "in.id.ai.tip": "etap AI アシスタントが 3D シーンを分析し、機能 (=) と位置 (+) を提案します。承認なしには何も作成されません。",
      "in.id.both.tip": "まずルール、次にルールで認識できなかったオブジェクトを etap AI アシスタントが確認します。",
      "in.id.noproj": "まずモデルをプロジェクトに関連付けてください（上の「プロジェクト」リスト）。", "in.id.title": "ルールによるオブジェクト識別",
      "in.id.other": "分析したシーン：「{name}」（プロジェクトの最新モデル。表示中のモデルではありません）。",
      "in.id.next": "続いて etap AI アシスタントが未認識の {n} 個のオブジェクトを確認します。", "in.id.allrec": "ルールがすべてのオブジェクトを認識しました。AI に渡すものはありません。",
      "in.id.apply.ai": "選択を作成して AI を実行", "in.id.go.ai": "AI で続行", "in.id.noai": "etap AI アシスタントは利用できません。" },
    zh: { "in.col.tip": "拖动以调整列宽 · 双击：恢复默认宽度", "in.sg.view": "查看", "in.sg.look": "显示", "in.f.seeinfo": "SEE 项目", "in.f.seeinfo.v": "功能 {f} · 位置 {l} · {n} 个料号", "in.fac.lbl": "类别", "in.fac.3d": "模型：其余以 X 光显示", "in.fac.3d.tip": "未勾选的类别在模型中以 X 光显示", "in.fac.vis.tip": "模型：可见 → X 光 → 隐藏", "in.fac.reset": "全部显示", "in.fac.other": "其他", "in.org.lbl": "组织方式", "in.org.mount": "安装于", "in.org.cat": "类别", "in.org.fn": "功能", "in.org.glb": "文件", "in.org.nwires": "{n} 根导线", "in.org.wires": "电缆和导线", "in.org.nofn": "无功能", "in.org.more": "列表仅显示前 1,500 个对象：请缩小搜索或类别。", "in.sg.wires": "导线", "in.conn.all": "全部", "in.conn.show.tip": "显示出发 (From) 和 / 或到达 (To) 的导线 — 隔离或 X 光", "in.sg.av": "人物", "in.id.lbl": "识别对象", "in.id.rules": "按规则", "in.id.ai": "按 AI", "in.id.both": "规则 +",
      "in.id.rules.tip": "基于对象名称和结构树的确定性规则（快速、可重复）。之后由您选择要创建的内容。",
      "in.id.ai.tip": "etap AI 助手分析 3D 场景并提出功能 (=) 和位置 (+)；未经您同意不会创建任何内容。",
      "in.id.both.tip": "先用规则，再由 etap AI 助手处理规则未识别的对象。",
      "in.id.noproj": "请先将模型关联到项目（上方“项目”列表）。", "in.id.title": "按规则识别对象",
      "in.id.other": "已分析的场景：“{name}”，即项目的最新模型（不是当前显示的模型）。",
      "in.id.next": "随后 etap AI 助手将检查 {n} 个未识别的对象。", "in.id.allrec": "规则已识别所有对象：无需再交给 AI。",
      "in.id.apply.ai": "创建所选项，然后运行 AI", "in.id.go.ai": "继续使用 AI", "in.id.noai": "etap AI 助手不可用。" },
  };
  // object classes of the tree filter (electrical / mechanical / unidentified, then the kind of object)
  const TXT_CLS = {
    fr: {"in.glb.o.parent": "du parent", "in.glb.o.pnote": "Propriétés portées par l'objet parent « {n} » (l'exportateur range la géométrie sous l'objet).", "in.glb.o.mesh": "du maillage", "in.glb.o.child": "de l'objet enfant", "in.glb.title": "Propriétés du fichier GLB", "in.glb.node": "Nœud", "in.glb.extras": "Propriétés personnalisées (extras)", "in.glb.noextras": "Aucune propriété personnalisée dans le fichier pour cet objet.", "in.glb.mesh": "Maillage", "in.glb.prim": "Primitive", "in.glb.material": "Matériau", "in.glb.index": "Index", "in.glb.name": "Nom", "in.glb.t": "Translation", "in.glb.r": "Rotation (quaternion)", "in.glb.s": "Échelle", "in.glb.matrix": "Matrice", "in.glb.children": "Enfants", "in.glb.camera": "Caméra", "in.glb.skin": "Squelette", "in.glb.weights": "Poids", "in.glb.ext": "Extensions", "in.glb.mode": "Mode", "in.glb.verts": "Sommets", "in.glb.attrs": "Attributs", "in.glb.targets": "Cibles de morphing", "in.glb.bounds": "Limites (local)", "in.glb.prims": "Primitives", "in.glb.color": "Couleur de base", "in.glb.mr": "Métal / rugosité", "in.glb.alpha": "Transparence", "in.glb.double": "Double face", "in.glb.yes": "oui", "in.glb.emissive": "Émission", "in.glb.tex": "Textures", "in.w.tag": "Tag", "in.conn.lbl": "Fils connectés", "in.conn.sum": "{f} au départ · {t} à l'arrivée", "in.conn.geo": "trouvés par la géométrie", "in.conn.hint": "Isoler ou Rayons X : les fils et les éléments à leurs extrémités, avec Tenant (vert) / Aboutissant (rouge)", "in.conn.spread": "Écarter les fils superposés", "in.conn.spread.n": "{n} fils", "in.conn.from": "Départ (From)", "in.conn.to": "Arrivée (To)", "in.ends.move.bar": "Glisser pour déplacer les deux vues · double-clic : remettre à leur place", "in.ends.move.one": "Glisser pour déplacer cette vue (coin : redimensionner) · double-clic : remettre à sa place", "in.dom.ac": "Accessoires", "in.why.m.prefix": "commence par", "in.why.m.suffix": "finit par", "in.why.m.contains": "contient", "in.why.m.regex": "expression", "in.why.val": "→ valeur « {v} »", "in.why.src": "(donnée par l'objet « {o} »)", "in.why.kw": "Règle par défaut : mot-clé « {w} »", "in.why.iec": "Règle par défaut : code IEC {c} ({m})", "in.why.srv": "Règle par défaut : nom de câble, de fil ou de chemin de câbles → {k}", "in.why.shape": "Règle par défaut : forme d'un fil (mesurée)", "in.why.none": "Non identifié : aucune règle ne le reconnaît", "in.iec.q": "commutation / puissance : disjoncteur, contacteur", "in.iec.k": "traitement de signaux : relais, automate", "in.iec.f": "protection : fusible", "in.iec.t": "transformation : transformateur, alimentation", "in.iec.m": "entraînement : moteur", "in.iec.s": "commande manuelle : bouton", "in.iec.h": "signalisation : voyant", "in.iec.p": "mesure / indication", "in.iec.g": "source / générateur", "in.iec.a": "ensemble / module", "in.iec.b": "capteur", "in.iec.e": "énergie : éclairage, chauffage", "in.cls.rule": "Règle {r} de l'environnement (EtapX Admin)", "in.cls.all": "Tous", "in.dom.el": "Électrique", "in.dom.me": "Mécanique", "in.dom.sy": "Système", "in.dom.un": "Non identifié", "in.cls.tip": "Classement des objets d'après leur nom.", "in.cls.lbl": "Type d'objet", "in.cls.src.env": "Règles de l'environnement {env} ({n} règle(s), EtapX Admin) ; règles par défaut pour les types sans règle", "in.cls.src.def": "Règles par défaut : aucune règle dans l'environnement du projet (EtapX Admin)", "in.cat.equipment": "Équipements", "in.cat.terminal_strip": "Borniers", "in.cat.terminal": "Bornes", "in.cat.cable": "Câbles", "in.cat.wire": "Fils", "in.cat.connector": "Connecteurs", "in.cat.rail": "Rails", "in.cat.mounting_plate": "Plaques de montage", "in.cat.duct": "Goulottes / chemins de câbles", "in.cat.accessory": "Accessoires", "in.cat.location": "Localisations", "in.cat.function": "Fonctions", "in.cat.ignore": "Ignorés"},
    en: {"in.glb.o.parent": "of the parent", "in.glb.o.pnote": "Properties held by the parent object “{n}” (the exporter puts the geometry below the object).", "in.glb.o.mesh": "of the mesh", "in.glb.o.child": "of the child object", "in.glb.title": "GLB file properties", "in.glb.node": "Node", "in.glb.extras": "Custom properties (extras)", "in.glb.noextras": "No custom property in the file for this object.", "in.glb.mesh": "Mesh", "in.glb.prim": "Primitive", "in.glb.material": "Material", "in.glb.index": "Index", "in.glb.name": "Name", "in.glb.t": "Translation", "in.glb.r": "Rotation (quaternion)", "in.glb.s": "Scale", "in.glb.matrix": "Matrix", "in.glb.children": "Children", "in.glb.camera": "Camera", "in.glb.skin": "Skin", "in.glb.weights": "Weights", "in.glb.ext": "Extensions", "in.glb.mode": "Mode", "in.glb.verts": "Vertices", "in.glb.attrs": "Attributes", "in.glb.targets": "Morph targets", "in.glb.bounds": "Bounds (local)", "in.glb.prims": "Primitives", "in.glb.color": "Base colour", "in.glb.mr": "Metallic / roughness", "in.glb.alpha": "Transparency", "in.glb.double": "Double-sided", "in.glb.yes": "yes", "in.glb.emissive": "Emissive", "in.glb.tex": "Textures", "in.w.tag": "Tag", "in.conn.lbl": "Connected wires", "in.conn.sum": "{f} leaving · {t} arriving", "in.conn.geo": "found by the geometry", "in.conn.hint": "Isolate or X-ray: the wires and the elements at their ends, with From (green) / To (red)", "in.conn.spread": "Move superposed wires apart", "in.conn.spread.n": "{n} wires", "in.conn.from": "Leaving (From)", "in.conn.to": "Arriving (To)", "in.ends.move.bar": "Drag to move both views · double-click: back to their place", "in.ends.move.one": "Drag to move this view (corner: resize) · double-click: back to its place", "in.dom.ac": "Accessories", "in.why.m.prefix": "starts with", "in.why.m.suffix": "ends with", "in.why.m.contains": "contains", "in.why.m.regex": "expression", "in.why.val": "→ value “{v}”", "in.why.src": "(given by the object “{o}”)", "in.why.kw": "Default rule: keyword “{w}”", "in.why.iec": "Default rule: IEC code {c} ({m})", "in.why.srv": "Default rule: cable, wire or cable tray name → {k}", "in.why.shape": "Default rule: shape of a wire (measured)", "in.why.none": "Unidentified: no rule recognises it", "in.iec.q": "switching / power: breaker, contactor", "in.iec.k": "signal processing: relay, PLC", "in.iec.f": "protection: fuse", "in.iec.t": "conversion: transformer, power supply", "in.iec.m": "drive: motor", "in.iec.s": "manual control: push button", "in.iec.h": "signalling: indicator light", "in.iec.p": "measuring / indicating", "in.iec.g": "source / generator", "in.iec.a": "assembly / module", "in.iec.b": "sensor", "in.iec.e": "energy: lighting, heating", "in.cls.rule": "Rule {r} of the environment (EtapX Admin)", "in.cls.all": "All", "in.dom.el": "Electrical", "in.dom.me": "Mechanical", "in.dom.sy": "System", "in.dom.un": "Unidentified", "in.cls.tip": "Objects classified from their names.", "in.cls.lbl": "Object type", "in.cls.src.env": "Rules of the environment {env} ({n} rule(s), EtapX Admin); default rules for the kinds with no rule", "in.cls.src.def": "Default rules: no rule in the project's environment (EtapX Admin)", "in.cat.equipment": "Equipment", "in.cat.terminal_strip": "Terminal strips", "in.cat.terminal": "Terminals", "in.cat.cable": "Cables", "in.cat.wire": "Wires", "in.cat.connector": "Connectors", "in.cat.rail": "Rails", "in.cat.mounting_plate": "Mounting plates", "in.cat.duct": "Cable channels / trays", "in.cat.accessory": "Accessories", "in.cat.location": "Locations", "in.cat.function": "Functions", "in.cat.ignore": "Ignored"},
    de: {"in.glb.o.parent": "des übergeordneten", "in.glb.o.pnote": "Eigenschaften des übergeordneten Objekts „{n}“ (der Exporter legt die Geometrie unter das Objekt).", "in.glb.o.mesh": "des Netzes", "in.glb.o.child": "des Unterobjekts", "in.glb.title": "Eigenschaften der GLB-Datei", "in.glb.node": "Knoten", "in.glb.extras": "Benutzerdefinierte Eigenschaften (extras)", "in.glb.noextras": "Keine benutzerdefinierte Eigenschaft in der Datei für dieses Objekt.", "in.glb.mesh": "Netz", "in.glb.prim": "Primitiv", "in.glb.material": "Material", "in.glb.index": "Index", "in.glb.name": "Name", "in.glb.t": "Verschiebung", "in.glb.r": "Drehung (Quaternion)", "in.glb.s": "Skalierung", "in.glb.matrix": "Matrix", "in.glb.children": "Kinder", "in.glb.camera": "Kamera", "in.glb.skin": "Skelett", "in.glb.weights": "Gewichte", "in.glb.ext": "Erweiterungen", "in.glb.mode": "Modus", "in.glb.verts": "Eckpunkte", "in.glb.attrs": "Attribute", "in.glb.targets": "Morph-Ziele", "in.glb.bounds": "Grenzen (lokal)", "in.glb.prims": "Primitive", "in.glb.color": "Grundfarbe", "in.glb.mr": "Metall / Rauheit", "in.glb.alpha": "Transparenz", "in.glb.double": "Beidseitig", "in.glb.yes": "ja", "in.glb.emissive": "Emission", "in.glb.tex": "Texturen", "in.w.tag": "Kennzeichen", "in.conn.lbl": "Angeschlossene Leitungen", "in.conn.sum": "{f} abgehend · {t} ankommend", "in.conn.geo": "über die Geometrie gefunden", "in.conn.hint": "Isolieren oder Röntgen: die Leitungen und die Elemente an ihren Enden, mit Anfang (grün) / Ende (rot)", "in.conn.spread": "Übereinanderliegende Leitungen auseinanderrücken", "in.conn.spread.n": "{n} Leitungen", "in.conn.from": "Abgehend (From)", "in.conn.to": "Ankommend (To)", "in.ends.move.bar": "Ziehen, um beide Ansichten zu verschieben · Doppelklick: zurück an ihren Platz", "in.ends.move.one": "Ziehen, um diese Ansicht zu verschieben (Ecke: Größe ändern) · Doppelklick: zurück an ihren Platz", "in.dom.ac": "Zubehör", "in.why.m.prefix": "beginnt mit", "in.why.m.suffix": "endet mit", "in.why.m.contains": "enthält", "in.why.m.regex": "Ausdruck", "in.why.val": "→ Wert „{v}“", "in.why.src": "(vom Objekt „{o}“)", "in.why.kw": "Standardregel: Schlüsselwort „{w}“", "in.why.iec": "Standardregel: IEC-Kennbuchstabe {c} ({m})", "in.why.srv": "Standardregel: Kabel-, Leitungs- oder Kabeltrassenname → {k}", "in.why.shape": "Standardregel: Form einer Leitung (gemessen)", "in.why.none": "Nicht erkannt: keine Regel trifft zu", "in.iec.q": "Schalten / Leistung: Leistungsschalter, Schütz", "in.iec.k": "Signalverarbeitung: Relais, SPS", "in.iec.f": "Schutz: Sicherung", "in.iec.t": "Umformung: Transformator, Netzteil", "in.iec.m": "Antrieb: Motor", "in.iec.s": "Handbetätigung: Taster", "in.iec.h": "Meldung: Leuchtmelder", "in.iec.p": "Messen / Anzeigen", "in.iec.g": "Quelle / Generator", "in.iec.a": "Baugruppe / Modul", "in.iec.b": "Sensor", "in.iec.e": "Energie: Beleuchtung, Heizung", "in.cls.rule": "Regel {r} der Umgebung (EtapX Admin)", "in.cls.all": "Alle", "in.dom.el": "Elektrisch", "in.dom.me": "Mechanisch", "in.dom.sy": "System", "in.dom.un": "Nicht erkannt", "in.cls.tip": "Einordnung der Objekte nach ihrem Namen.", "in.cls.lbl": "Objekttyp", "in.cls.src.env": "Regeln der Umgebung {env} ({n} Regel(n), EtapX Admin); Standardregeln für Typen ohne Regel", "in.cls.src.def": "Standardregeln: keine Regel in der Umgebung des Projekts (EtapX Admin)", "in.cat.equipment": "Betriebsmittel", "in.cat.terminal_strip": "Klemmleisten", "in.cat.terminal": "Klemmen", "in.cat.cable": "Kabel", "in.cat.wire": "Leitungen", "in.cat.connector": "Steckverbinder", "in.cat.rail": "Schienen", "in.cat.mounting_plate": "Montageplatten", "in.cat.duct": "Kabelkanäle / -trassen", "in.cat.accessory": "Zubehör", "in.cat.location": "Orte", "in.cat.function": "Funktionen", "in.cat.ignore": "Ignoriert"},
    es: {"in.glb.o.parent": "del padre", "in.glb.o.pnote": "Propiedades del objeto padre «{n}» (el exportador coloca la geometría bajo el objeto).", "in.glb.o.mesh": "de la malla", "in.glb.o.child": "del objeto hijo", "in.glb.title": "Propiedades del archivo GLB", "in.glb.node": "Nodo", "in.glb.extras": "Propiedades personalizadas (extras)", "in.glb.noextras": "Ninguna propiedad personalizada en el archivo para este objeto.", "in.glb.mesh": "Malla", "in.glb.prim": "Primitiva", "in.glb.material": "Material", "in.glb.index": "Índice", "in.glb.name": "Nombre", "in.glb.t": "Traslación", "in.glb.r": "Rotación (cuaternión)", "in.glb.s": "Escala", "in.glb.matrix": "Matriz", "in.glb.children": "Hijos", "in.glb.camera": "Cámara", "in.glb.skin": "Esqueleto", "in.glb.weights": "Pesos", "in.glb.ext": "Extensiones", "in.glb.mode": "Modo", "in.glb.verts": "Vértices", "in.glb.attrs": "Atributos", "in.glb.targets": "Objetivos de morph", "in.glb.bounds": "Límites (local)", "in.glb.prims": "Primitivas", "in.glb.color": "Color base", "in.glb.mr": "Metal / rugosidad", "in.glb.alpha": "Transparencia", "in.glb.double": "Doble cara", "in.glb.yes": "sí", "in.glb.emissive": "Emisión", "in.glb.tex": "Texturas", "in.w.tag": "Etiqueta", "in.conn.lbl": "Hilos conectados", "in.conn.sum": "{f} de salida · {t} de llegada", "in.conn.geo": "encontrados por la geometría", "in.conn.hint": "Aislar o Rayos X: los hilos y los elementos en sus extremos, con Origen (verde) / Destino (rojo)", "in.conn.spread": "Separar los hilos superpuestos", "in.conn.spread.n": "{n} hilos", "in.conn.from": "Salida (From)", "in.conn.to": "Llegada (To)", "in.ends.move.bar": "Arrastrar para mover las dos vistas · doble clic: volver a su sitio", "in.ends.move.one": "Arrastrar para mover esta vista (esquina: redimensionar) · doble clic: volver a su sitio", "in.dom.ac": "Accesorios", "in.why.m.prefix": "empieza por", "in.why.m.suffix": "termina por", "in.why.m.contains": "contiene", "in.why.m.regex": "expresión", "in.why.val": "→ valor «{v}»", "in.why.src": "(dado por el objeto «{o}»)", "in.why.kw": "Regla por defecto: palabra clave «{w}»", "in.why.iec": "Regla por defecto: código IEC {c} ({m})", "in.why.srv": "Regla por defecto: nombre de cable, hilo o bandeja → {k}", "in.why.shape": "Regla por defecto: forma de un hilo (medida)", "in.why.none": "No identificado: ninguna regla lo reconoce", "in.iec.q": "conmutación / potencia: interruptor, contactor", "in.iec.k": "tratamiento de señales: relé, autómata", "in.iec.f": "protección: fusible", "in.iec.t": "transformación: transformador, fuente", "in.iec.m": "accionamiento: motor", "in.iec.s": "mando manual: pulsador", "in.iec.h": "señalización: piloto", "in.iec.p": "medida / indicación", "in.iec.g": "fuente / generador", "in.iec.a": "conjunto / módulo", "in.iec.b": "sensor", "in.iec.e": "energía: alumbrado, calefacción", "in.cls.rule": "Regla {r} del entorno (EtapX Admin)", "in.cls.all": "Todos", "in.dom.el": "Eléctrico", "in.dom.me": "Mecánico", "in.dom.sy": "Sistema", "in.dom.un": "No identificado", "in.cls.tip": "Clasificación de los objetos según su nombre.", "in.cls.lbl": "Tipo de objeto", "in.cls.src.env": "Reglas del entorno {env} ({n} regla(s), EtapX Admin); reglas por defecto para los tipos sin regla", "in.cls.src.def": "Reglas por defecto: ninguna regla en el entorno del proyecto (EtapX Admin)", "in.cat.equipment": "Equipos", "in.cat.terminal_strip": "Regletas", "in.cat.terminal": "Bornes", "in.cat.cable": "Cables", "in.cat.wire": "Hilos", "in.cat.connector": "Conectores", "in.cat.rail": "Raíles", "in.cat.mounting_plate": "Placas de montaje", "in.cat.duct": "Canaletas / bandejas", "in.cat.accessory": "Accesorios", "in.cat.location": "Ubicaciones", "in.cat.function": "Funciones", "in.cat.ignore": "Ignorados"},
    it: {"in.glb.o.parent": "del padre", "in.glb.o.pnote": "Proprietà dell'oggetto padre «{n}» (l'esportatore mette la geometria sotto l'oggetto).", "in.glb.o.mesh": "della mesh", "in.glb.o.child": "dell'oggetto figlio", "in.glb.title": "Proprietà del file GLB", "in.glb.node": "Nodo", "in.glb.extras": "Proprietà personalizzate (extras)", "in.glb.noextras": "Nessuna proprietà personalizzata nel file per questo oggetto.", "in.glb.mesh": "Mesh", "in.glb.prim": "Primitiva", "in.glb.material": "Materiale", "in.glb.index": "Indice", "in.glb.name": "Nome", "in.glb.t": "Traslazione", "in.glb.r": "Rotazione (quaternione)", "in.glb.s": "Scala", "in.glb.matrix": "Matrice", "in.glb.children": "Figli", "in.glb.camera": "Telecamera", "in.glb.skin": "Scheletro", "in.glb.weights": "Pesi", "in.glb.ext": "Estensioni", "in.glb.mode": "Modalità", "in.glb.verts": "Vertici", "in.glb.attrs": "Attributi", "in.glb.targets": "Target morph", "in.glb.bounds": "Limiti (locale)", "in.glb.prims": "Primitive", "in.glb.color": "Colore base", "in.glb.mr": "Metallo / rugosità", "in.glb.alpha": "Trasparenza", "in.glb.double": "Doppia faccia", "in.glb.yes": "sì", "in.glb.emissive": "Emissione", "in.glb.tex": "Texture", "in.w.tag": "Etichetta", "in.conn.lbl": "Fili collegati", "in.conn.sum": "{f} in partenza · {t} in arrivo", "in.conn.geo": "trovati dalla geometria", "in.conn.hint": "Isola o Raggi X: i fili e gli elementi alle loro estremità, con Origine (verde) / Destinazione (rosso)", "in.conn.spread": "Separare i fili sovrapposti", "in.conn.spread.n": "{n} fili", "in.conn.from": "Partenza (From)", "in.conn.to": "Arrivo (To)", "in.ends.move.bar": "Trascina per spostare le due viste · doppio clic: torna al loro posto", "in.ends.move.one": "Trascina per spostare questa vista (angolo: ridimensiona) · doppio clic: torna al suo posto", "in.dom.ac": "Accessori", "in.why.m.prefix": "inizia con", "in.why.m.suffix": "finisce con", "in.why.m.contains": "contiene", "in.why.m.regex": "espressione", "in.why.val": "→ valore «{v}»", "in.why.src": "(dato dall'oggetto «{o}»)", "in.why.kw": "Regola predefinita: parola chiave «{w}»", "in.why.iec": "Regola predefinita: codice IEC {c} ({m})", "in.why.srv": "Regola predefinita: nome di cavo, filo o passerella → {k}", "in.why.shape": "Regola predefinita: forma di un filo (misurata)", "in.why.none": "Non identificato: nessuna regola lo riconosce", "in.iec.q": "commutazione / potenza: interruttore, contattore", "in.iec.k": "elaborazione segnali: relè, PLC", "in.iec.f": "protezione: fusibile", "in.iec.t": "trasformazione: trasformatore, alimentatore", "in.iec.m": "azionamento: motore", "in.iec.s": "comando manuale: pulsante", "in.iec.h": "segnalazione: spia", "in.iec.p": "misura / indicazione", "in.iec.g": "sorgente / generatore", "in.iec.a": "insieme / modulo", "in.iec.b": "sensore", "in.iec.e": "energia: illuminazione, riscaldamento", "in.cls.rule": "Regola {r} dell'ambiente (EtapX Admin)", "in.cls.all": "Tutti", "in.dom.el": "Elettrico", "in.dom.me": "Meccanico", "in.dom.sy": "Sistema", "in.dom.un": "Non identificato", "in.cls.tip": "Classificazione degli oggetti secondo il loro nome.", "in.cls.lbl": "Tipo di oggetto", "in.cls.src.env": "Regole dell'ambiente {env} ({n} regola/e, EtapX Admin); regole predefinite per i tipi senza regola", "in.cls.src.def": "Regole predefinite: nessuna regola nell'ambiente del progetto (EtapX Admin)", "in.cat.equipment": "Apparecchiature", "in.cat.terminal_strip": "Morsettiere", "in.cat.terminal": "Morsetti", "in.cat.cable": "Cavi", "in.cat.wire": "Fili", "in.cat.connector": "Connettori", "in.cat.rail": "Guide", "in.cat.mounting_plate": "Piastre di montaggio", "in.cat.duct": "Canaline / passerelle", "in.cat.accessory": "Accessori", "in.cat.location": "Ubicazioni", "in.cat.function": "Funzioni", "in.cat.ignore": "Ignorati"},
    ja: {"in.glb.o.parent": "親", "in.glb.o.pnote": "親オブジェクト「{n}」のプロパティ（エクスポーターは形状をオブジェクトの下に配置します）。", "in.glb.o.mesh": "メッシュ", "in.glb.o.child": "子オブジェクト", "in.glb.title": "GLB ファイルのプロパティ", "in.glb.node": "ノード", "in.glb.extras": "カスタムプロパティ (extras)", "in.glb.noextras": "このオブジェクトのカスタムプロパティはファイルにありません。", "in.glb.mesh": "メッシュ", "in.glb.prim": "プリミティブ", "in.glb.material": "マテリアル", "in.glb.index": "インデックス", "in.glb.name": "名前", "in.glb.t": "移動", "in.glb.r": "回転（クォータニオン）", "in.glb.s": "スケール", "in.glb.matrix": "行列", "in.glb.children": "子", "in.glb.camera": "カメラ", "in.glb.skin": "スキン", "in.glb.weights": "ウェイト", "in.glb.ext": "拡張", "in.glb.mode": "モード", "in.glb.verts": "頂点", "in.glb.attrs": "属性", "in.glb.targets": "モーフターゲット", "in.glb.bounds": "範囲（ローカル）", "in.glb.prims": "プリミティブ数", "in.glb.color": "ベースカラー", "in.glb.mr": "メタリック / ラフネス", "in.glb.alpha": "透明度", "in.glb.double": "両面", "in.glb.yes": "はい", "in.glb.emissive": "発光", "in.glb.tex": "テクスチャ", "in.w.tag": "タグ", "in.conn.lbl": "接続された電線", "in.conn.sum": "出発 {f} · 到着 {t}", "in.conn.geo": "形状から検出", "in.conn.hint": "分離表示または X 線：電線とその両端の要素、始点（緑）/ 終点（赤）", "in.conn.spread": "重なった電線を離して表示", "in.conn.spread.n": "電線 {n} 本", "in.conn.from": "出発 (From)", "in.conn.to": "到着 (To)", "in.ends.move.bar": "ドラッグで両方のビューを移動 · ダブルクリックで元の位置へ", "in.ends.move.one": "ドラッグでこのビューを移動（角：サイズ変更）· ダブルクリックで元の位置へ", "in.dom.ac": "付属品", "in.why.m.prefix": "で始まる", "in.why.m.suffix": "で終わる", "in.why.m.contains": "を含む", "in.why.m.regex": "正規表現", "in.why.val": "→ 値「{v}」", "in.why.src": "（オブジェクト「{o}」由来）", "in.why.kw": "既定のルール：キーワード「{w}」", "in.why.iec": "既定のルール：IEC コード {c}（{m}）", "in.why.srv": "既定のルール：ケーブル・電線・ケーブルラックの名前 → {k}", "in.why.shape": "既定のルール：電線の形状（測定）", "in.why.none": "未識別：該当するルールがありません", "in.iec.q": "開閉 / 電力：遮断器、接触器", "in.iec.k": "信号処理：リレー、PLC", "in.iec.f": "保護：ヒューズ", "in.iec.t": "変換：変圧器、電源", "in.iec.m": "駆動：モーター", "in.iec.s": "手動操作：押しボタン", "in.iec.h": "表示：表示灯", "in.iec.p": "計測 / 指示", "in.iec.g": "電源 / 発電機", "in.iec.a": "組立品 / モジュール", "in.iec.b": "センサー", "in.iec.e": "エネルギー：照明、加熱", "in.cls.rule": "環境のルール {r}（EtapX Admin）", "in.cls.all": "すべて", "in.dom.el": "電気", "in.dom.me": "機械", "in.dom.sy": "システム", "in.dom.un": "未識別", "in.cls.tip": "名前によるオブジェクトの分類。", "in.cls.lbl": "オブジェクトの種類", "in.cls.src.env": "環境 {env} のルール（{n} 件、EtapX Admin）、ルールのない種類には既定のルール", "in.cls.src.def": "既定のルール：プロジェクトの環境にルールがありません（EtapX Admin）", "in.cat.equipment": "機器", "in.cat.terminal_strip": "端子台", "in.cat.terminal": "端子", "in.cat.cable": "ケーブル", "in.cat.wire": "電線", "in.cat.connector": "コネクタ", "in.cat.rail": "レール", "in.cat.mounting_plate": "取付板", "in.cat.duct": "配線ダクト / ケーブルラック", "in.cat.accessory": "付属品", "in.cat.location": "位置", "in.cat.function": "機能", "in.cat.ignore": "無視"},
    zh: {"in.glb.o.parent": "父对象", "in.glb.o.pnote": "父对象“{n}”的属性（导出程序将几何体放在对象下）。", "in.glb.o.mesh": "网格", "in.glb.o.child": "子对象", "in.glb.title": "GLB 文件属性", "in.glb.node": "节点", "in.glb.extras": "自定义属性 (extras)", "in.glb.noextras": "文件中此对象没有自定义属性。", "in.glb.mesh": "网格", "in.glb.prim": "图元", "in.glb.material": "材质", "in.glb.index": "索引", "in.glb.name": "名称", "in.glb.t": "平移", "in.glb.r": "旋转（四元数）", "in.glb.s": "缩放", "in.glb.matrix": "矩阵", "in.glb.children": "子节点", "in.glb.camera": "相机", "in.glb.skin": "蒙皮", "in.glb.weights": "权重", "in.glb.ext": "扩展", "in.glb.mode": "模式", "in.glb.verts": "顶点", "in.glb.attrs": "属性", "in.glb.targets": "变形目标", "in.glb.bounds": "范围（局部）", "in.glb.prims": "图元数", "in.glb.color": "基础颜色", "in.glb.mr": "金属度 / 粗糙度", "in.glb.alpha": "透明度", "in.glb.double": "双面", "in.glb.yes": "是", "in.glb.emissive": "自发光", "in.glb.tex": "纹理", "in.w.tag": "标签", "in.conn.lbl": "连接的导线", "in.conn.sum": "出发 {f} · 到达 {t}", "in.conn.geo": "通过几何检测", "in.conn.hint": "隔离或 X 光：导线及其两端的元件，起点（绿）/ 终点（红）", "in.conn.spread": "分开重叠的导线", "in.conn.spread.n": "{n} 根导线", "in.conn.from": "出发 (From)", "in.conn.to": "到达 (To)", "in.ends.move.bar": "拖动以移动两个视图 · 双击：恢复原位", "in.ends.move.one": "拖动以移动此视图（角：调整大小）· 双击：恢复原位", "in.dom.ac": "附件", "in.why.m.prefix": "开头为", "in.why.m.suffix": "结尾为", "in.why.m.contains": "包含", "in.why.m.regex": "表达式", "in.why.val": "→ 值“{v}”", "in.why.src": "（来自对象“{o}”）", "in.why.kw": "默认规则：关键词“{w}”", "in.why.iec": "默认规则：IEC 代码 {c}（{m}）", "in.why.srv": "默认规则：电缆、导线或桥架名称 → {k}", "in.why.shape": "默认规则：导线形状（测量）", "in.why.none": "未识别：没有规则识别它", "in.iec.q": "开关 / 电力：断路器、接触器", "in.iec.k": "信号处理：继电器、PLC", "in.iec.f": "保护：熔断器", "in.iec.t": "变换：变压器、电源", "in.iec.m": "驱动：电动机", "in.iec.s": "手动控制：按钮", "in.iec.h": "信号：指示灯", "in.iec.p": "测量 / 指示", "in.iec.g": "电源 / 发电机", "in.iec.a": "组件 / 模块", "in.iec.b": "传感器", "in.iec.e": "能源：照明、加热", "in.cls.rule": "环境规则 {r}（EtapX Admin）", "in.cls.all": "全部", "in.dom.el": "电气", "in.dom.me": "机械", "in.dom.sy": "系统", "in.dom.un": "未识别", "in.cls.tip": "根据名称对对象分类。", "in.cls.lbl": "对象类型", "in.cls.src.env": "环境 {env} 的规则（{n} 条，EtapX Admin）；无规则的类型使用默认规则", "in.cls.src.def": "默认规则：项目环境中没有规则（EtapX Admin）", "in.cat.equipment": "设备", "in.cat.terminal_strip": "端子排", "in.cat.terminal": "端子", "in.cat.cable": "电缆", "in.cat.wire": "导线", "in.cat.connector": "连接器", "in.cat.rail": "导轨", "in.cat.mounting_plate": "安装板", "in.cat.duct": "线槽 / 桥架", "in.cat.accessory": "附件", "in.cat.location": "位置", "in.cat.function": "功能", "in.cat.ignore": "已忽略"},
  };
  const TXT_LOOK = {
    fr: { "in.mount.manual": "saisi à la main", "in.mount.none": "non calculé", "in.mount.edit": "Saisir / modifier à la main (l'emporte sur le calcul ; vide = revenir au calcul)", "in.mount.ph": "Nom ou code du support", "in.ins.text": "Le fil arrive {from} — la flèche montre le sens d'insertion", "in.ins.top": "par le haut", "in.ins.bottom": "par le bas", "in.ins.left": "par la gauche", "in.ins.right": "par la droite", "in.ins.front": "par l'avant", "in.ins.back": "par l'arrière", "in.ins.and": "et", "in.tdock.left": "Ancrer dans une colonne à gauche", "in.tdock.right": "Ancrer dans l'inspecteur Maquette", "in.tdock.float": "Fenêtre flottante (déplacer par le titre, redimensionner par le coin ; double-clic : ancrer à gauche)", "in.mount.on": "Monté sur", "in.mount.gap": "à {g}", "in.mount.face": "Face de montage", "in.w.len": "Longueur (le long du fil)", "in.w.sec": "Section", "in.w.src.glb": "(propriétés de la maquette)", "in.w.src.name": "(nom du fil)", "in.w.sec.est": "≈ {s} — estimée d'après le diamètre modélisé Ø {d} mm (isolant compris), à vérifier", "in.w.from": "Tenant (From)", "in.w.to": "Aboutissant (To)", "in.av.remove.short": "Retirer le personnage", "in.look.showsel": "Afficher", "in.look.showsel.tip": "Afficher de nouveau l'objet sélectionné (H)", "in.av.remove": "✕ Retirer le personnage", "in.av.remove.tip": "Retirer le personnage de la maquette (Maj+P) ; Personnage ou P pour le remettre", "in.av.removed": "Personnage retiré : « Personnage » (ou P) puis un clic sur un sol pour le remettre.", "in.look.isolate": "Isoler", "in.look.isolate.tip": "N'afficher que l'objet sélectionné (I) ; Échap pour tout revoir",
      "in.look.xray": "Rayons X", "in.look.xray.tip": "Le reste de la maquette devient transparent, l'objet sélectionné reste en couleur (J)",
      "in.look.hidesel": "Masquer", "in.look.hidesel.tip": "Masquer l'objet sélectionné (H, qui le réaffiche aussi) ; Maj+H : tout afficher",
      "in.look.hide.tip": "Masquer cet objet et ce qu'il contient", "in.look.show.tip": "Afficher de nouveau cet objet",
      "in.look.showall": "Tout afficher ({n} masqué(s))", "in.look.showall.short": "Tout afficher", "in.look.hidden": "{n} objet(s) masqué(s)",
      "in.look.isolate.on": "◎ Objet isolé", "in.look.xray.on": "🩻 Rayons X", "in.look.back.tip": "Tout revoir (Échap)",
      "in.look.nosel": "Sélectionnez un objet (vue ou arborescence) pour l'isoler ou le voir en rayons X." },
    en: { "in.mount.manual": "typed by hand", "in.mount.none": "not computed", "in.mount.edit": "Type / change by hand (wins over the calculation; empty = back to the calculation)", "in.mount.ph": "Name or code of the support", "in.ins.text": "The wire comes {from} — the arrow shows the insertion direction", "in.ins.top": "from the top", "in.ins.bottom": "from below", "in.ins.left": "from the left", "in.ins.right": "from the right", "in.ins.front": "from the front", "in.ins.back": "from the back", "in.ins.and": "and", "in.tdock.left": "Dock in a column on the left", "in.tdock.right": "Dock in the Model inspector", "in.tdock.float": "Floating window (move by the title, resize by the corner; double-click: dock on the left)", "in.mount.on": "Mounted on", "in.mount.gap": "{g} away", "in.mount.face": "Mounting face", "in.w.len": "Length (along the wire)", "in.w.sec": "Cross-section", "in.w.src.glb": "(model properties)", "in.w.src.name": "(wire name)", "in.w.sec.est": "≈ {s} — estimated from the modelled diameter Ø {d} mm (insulation included), to be checked", "in.w.from": "From", "in.w.to": "To", "in.av.remove.short": "Remove the character", "in.look.showsel": "Show", "in.look.showsel.tip": "Show the selected object again (H)", "in.av.remove": "✕ Remove the character", "in.av.remove.tip": "Take the character out of the model (Shift+P); Character or P to put it back", "in.av.removed": "Character removed: “Character” (or P) then a click on a floor to put it back.", "in.look.isolate": "Isolate", "in.look.isolate.tip": "Show the selected object only (I); Esc to see everything again",
      "in.look.xray": "X-ray", "in.look.xray.tip": "The rest of the model becomes transparent, the selected object stays in colour (J)",
      "in.look.hidesel": "Hide", "in.look.hidesel.tip": "Hide the selected object (H, which also shows it again); Shift+H: show all",
      "in.look.hide.tip": "Hide this object and what it contains", "in.look.show.tip": "Show this object again",
      "in.look.showall": "Show all ({n} hidden)", "in.look.showall.short": "Show all", "in.look.hidden": "{n} object(s) hidden",
      "in.look.isolate.on": "◎ Object isolated", "in.look.xray.on": "🩻 X-ray", "in.look.back.tip": "See everything again (Esc)",
      "in.look.nosel": "Select an object (view or tree) to isolate it or see it in X-ray." },
    de: { "in.mount.manual": "von Hand eingegeben", "in.mount.none": "nicht berechnet", "in.mount.edit": "Von Hand eingeben / ändern (hat Vorrang vor der Berechnung; leer = zurück zur Berechnung)", "in.mount.ph": "Name oder Code des Trägers", "in.ins.text": "Die Leitung kommt {from} — der Pfeil zeigt die Einführrichtung", "in.ins.top": "von oben", "in.ins.bottom": "von unten", "in.ins.left": "von links", "in.ins.right": "von rechts", "in.ins.front": "von vorne", "in.ins.back": "von hinten", "in.ins.and": "und", "in.tdock.left": "In einer Spalte links andocken", "in.tdock.right": "Im Modell-Inspektor andocken", "in.tdock.float": "Schwebendes Fenster (am Titel verschieben, an der Ecke skalieren; Doppelklick: links andocken)", "in.mount.on": "Montiert auf", "in.mount.gap": "Abstand {g}", "in.mount.face": "Montagefläche", "in.w.len": "Länge (entlang der Leitung)", "in.w.sec": "Querschnitt", "in.w.src.glb": "(Modelleigenschaften)", "in.w.src.name": "(Leitungsname)", "in.w.sec.est": "≈ {s} — geschätzt aus dem modellierten Durchmesser Ø {d} mm (mit Isolierung), zu prüfen", "in.w.from": "Anfang (From)", "in.w.to": "Ende (To)", "in.av.remove.short": "Figur entfernen", "in.look.showsel": "Einblenden", "in.look.showsel.tip": "Ausgewähltes Objekt wieder einblenden (H)", "in.av.remove": "✕ Figur entfernen", "in.av.remove.tip": "Die Figur aus dem Modell entfernen (Umschalt+P); Figur oder P, um sie wieder zu platzieren", "in.av.removed": "Figur entfernt: „Figur“ (oder P) und dann ein Klick auf einen Boden, um sie wieder zu platzieren.", "in.look.isolate": "Isolieren", "in.look.isolate.tip": "Nur das ausgewählte Objekt anzeigen (I); Esc zeigt wieder alles",
      "in.look.xray": "Röntgen", "in.look.xray.tip": "Der Rest des Modells wird transparent, das ausgewählte Objekt bleibt farbig (J)",
      "in.look.hidesel": "Ausblenden", "in.look.hidesel.tip": "Ausgewähltes Objekt ausblenden (H); Umschalt+H: alles anzeigen",
      "in.look.hide.tip": "Dieses Objekt und seinen Inhalt ausblenden", "in.look.show.tip": "Dieses Objekt wieder anzeigen",
      "in.look.showall": "Alles anzeigen ({n} ausgeblendet)", "in.look.showall.short": "Alles anzeigen", "in.look.hidden": "{n} Objekt(e) ausgeblendet",
      "in.look.isolate.on": "◎ Objekt isoliert", "in.look.xray.on": "🩻 Röntgen", "in.look.back.tip": "Wieder alles sehen (Esc)",
      "in.look.nosel": "Wählen Sie ein Objekt (Ansicht oder Baum), um es zu isolieren oder geröntgt zu sehen." },
    es: { "in.mount.manual": "introducido a mano", "in.mount.none": "no calculado", "in.mount.edit": "Introducir / cambiar a mano (prevalece sobre el cálculo; vacío = volver al cálculo)", "in.mount.ph": "Nombre o código del soporte", "in.ins.text": "El cable llega {from} — la flecha indica el sentido de inserción", "in.ins.top": "por arriba", "in.ins.bottom": "por abajo", "in.ins.left": "por la izquierda", "in.ins.right": "por la derecha", "in.ins.front": "por delante", "in.ins.back": "por detrás", "in.ins.and": "y", "in.tdock.left": "Acoplar en una columna a la izquierda", "in.tdock.right": "Acoplar en el inspector Maqueta", "in.tdock.float": "Ventana flotante (mover por el título, redimensionar por la esquina; doble clic: acoplar a la izquierda)", "in.mount.on": "Montado en", "in.mount.gap": "a {g}", "in.mount.face": "Cara de montaje", "in.w.len": "Longitud (a lo largo del cable)", "in.w.sec": "Sección", "in.w.src.glb": "(propiedades de la maqueta)", "in.w.src.name": "(nombre del cable)", "in.w.sec.est": "≈ {s} — estimada según el diámetro modelado Ø {d} mm (aislante incluido), a verificar", "in.w.from": "Origen (From)", "in.w.to": "Destino (To)", "in.av.remove.short": "Quitar el personaje", "in.look.showsel": "Mostrar", "in.look.showsel.tip": "Volver a mostrar el objeto seleccionado (H)", "in.av.remove": "✕ Quitar el personaje", "in.av.remove.tip": "Quitar el personaje de la maqueta (Mayús+P); Personaje o P para volver a ponerlo", "in.av.removed": "Personaje quitado: «Personaje» (o P) y luego un clic en un suelo para volver a ponerlo.", "in.look.isolate": "Aislar", "in.look.isolate.tip": "Mostrar solo el objeto seleccionado (I); Esc para volver a verlo todo",
      "in.look.xray": "Rayos X", "in.look.xray.tip": "El resto de la maqueta se vuelve transparente, el objeto seleccionado sigue en color (J)",
      "in.look.hidesel": "Ocultar", "in.look.hidesel.tip": "Ocultar el objeto seleccionado (H); Mayús+H: mostrar todo",
      "in.look.hide.tip": "Ocultar este objeto y lo que contiene", "in.look.show.tip": "Volver a mostrar este objeto",
      "in.look.showall": "Mostrar todo ({n} oculto(s))", "in.look.showall.short": "Mostrar todo", "in.look.hidden": "{n} objeto(s) oculto(s)",
      "in.look.isolate.on": "◎ Objeto aislado", "in.look.xray.on": "🩻 Rayos X", "in.look.back.tip": "Volver a verlo todo (Esc)",
      "in.look.nosel": "Seleccione un objeto (vista o árbol) para aislarlo o verlo en rayos X." },
    it: { "in.mount.manual": "inserito a mano", "in.mount.none": "non calcolato", "in.mount.edit": "Inserire / modificare a mano (prevale sul calcolo; vuoto = tornare al calcolo)", "in.mount.ph": "Nome o codice del supporto", "in.ins.text": "Il filo arriva {from} — la freccia indica il verso di inserimento", "in.ins.top": "dall'alto", "in.ins.bottom": "dal basso", "in.ins.left": "da sinistra", "in.ins.right": "da destra", "in.ins.front": "dal davanti", "in.ins.back": "da dietro", "in.ins.and": "e", "in.tdock.left": "Ancorare in una colonna a sinistra", "in.tdock.right": "Ancora nell'ispettore Modello", "in.tdock.float": "Finestra mobile (sposta dal titolo, ridimensiona dall'angolo; doppio clic: ancora a sinistra)", "in.mount.on": "Montato su", "in.mount.gap": "a {g}", "in.mount.face": "Faccia di montaggio", "in.w.len": "Lunghezza (lungo il filo)", "in.w.sec": "Sezione", "in.w.src.glb": "(proprietà del modello)", "in.w.src.name": "(nome del filo)", "in.w.sec.est": "≈ {s} — stimata dal diametro modellato Ø {d} mm (isolante compreso), da verificare", "in.w.from": "Origine (From)", "in.w.to": "Destinazione (To)", "in.av.remove.short": "Rimuovi il personaggio", "in.look.showsel": "Mostra", "in.look.showsel.tip": "Mostra di nuovo l'oggetto selezionato (H)", "in.av.remove": "✕ Rimuovi il personaggio", "in.av.remove.tip": "Togli il personaggio dal modello (Maiusc+P); Personaggio o P per rimetterlo", "in.av.removed": "Personaggio rimosso: «Personaggio» (o P) poi un clic su un pavimento per rimetterlo.", "in.look.isolate": "Isola", "in.look.isolate.tip": "Mostra solo l'oggetto selezionato (I); Esc per rivedere tutto",
      "in.look.xray": "Raggi X", "in.look.xray.tip": "Il resto del modello diventa trasparente, l'oggetto selezionato resta a colori (J)",
      "in.look.hidesel": "Nascondi", "in.look.hidesel.tip": "Nascondi l'oggetto selezionato (H); Maiusc+H: mostra tutto",
      "in.look.hide.tip": "Nascondi questo oggetto e ciò che contiene", "in.look.show.tip": "Mostra di nuovo questo oggetto",
      "in.look.showall": "Mostra tutto ({n} nascosti)", "in.look.showall.short": "Mostra tutto", "in.look.hidden": "{n} oggetto/i nascosto/i",
      "in.look.isolate.on": "◎ Oggetto isolato", "in.look.xray.on": "🩻 Raggi X", "in.look.back.tip": "Rivedere tutto (Esc)",
      "in.look.nosel": "Selezionate un oggetto (vista o albero) per isolarlo o vederlo ai raggi X." },
    ja: { "in.mount.manual": "手入力", "in.mount.none": "未計算", "in.mount.edit": "手入力 / 変更（計算より優先。空欄で計算に戻る）", "in.mount.ph": "取付先の名前またはコード", "in.ins.text": "電線は{from}から来ます — 矢印は挿入方向", "in.ins.top": "上", "in.ins.bottom": "下", "in.ins.left": "左", "in.ins.right": "右", "in.ins.front": "手前", "in.ins.back": "奥", "in.ins.and": "と", "in.tdock.left": "左の列にドッキング", "in.tdock.right": "モデルインスペクターにドッキング", "in.tdock.float": "フローティングウィンドウ（タイトルで移動、角でサイズ変更、ダブルクリックで左にドッキング）", "in.mount.on": "取付先", "in.mount.gap": "間隔 {g}", "in.mount.face": "取付面", "in.w.len": "長さ（電線沿い）", "in.w.sec": "断面積", "in.w.src.glb": "（モデルのプロパティ）", "in.w.src.name": "（電線名）", "in.w.sec.est": "≈ {s} — モデルの直径 Ø {d} mm（絶縁体を含む）からの推定、要確認", "in.w.from": "始点 (From)", "in.w.to": "終点 (To)", "in.av.remove.short": "キャラクターを削除", "in.look.showsel": "表示", "in.look.showsel.tip": "選択したオブジェクトを再表示（H）", "in.av.remove": "✕ キャラクターを削除", "in.av.remove.tip": "モデルからキャラクターを取り除く（Shift+P）。キャラクターまたは P で再配置", "in.av.removed": "キャラクターを削除しました。「キャラクター」（または P）を押して床をクリックすると再配置できます。", "in.look.isolate": "分離表示", "in.look.isolate.tip": "選択したオブジェクトのみ表示（I）、Esc で全体に戻る",
      "in.look.xray": "X 線", "in.look.xray.tip": "モデルの残りを半透明にし、選択したオブジェクトはカラーのまま（J）",
      "in.look.hidesel": "非表示", "in.look.hidesel.tip": "選択したオブジェクトを非表示（H）、Shift+H：すべて表示",
      "in.look.hide.tip": "このオブジェクトと内容を非表示", "in.look.show.tip": "このオブジェクトを再表示",
      "in.look.showall": "すべて表示（{n} 件非表示）", "in.look.showall.short": "すべて表示", "in.look.hidden": "{n} 件のオブジェクトを非表示",
      "in.look.isolate.on": "◎ 分離表示中", "in.look.xray.on": "🩻 X 線", "in.look.back.tip": "全体に戻る（Esc）",
      "in.look.nosel": "分離表示または X 線表示するには、オブジェクト（ビューまたはツリー）を選択してください。" },
    zh: { "in.mount.manual": "手动输入", "in.mount.none": "未计算", "in.mount.edit": "手动输入 / 修改（优先于计算；留空则恢复计算）", "in.mount.ph": "支撑的名称或代码", "in.ins.text": "导线从{from}进入 — 箭头表示插入方向", "in.ins.top": "上方", "in.ins.bottom": "下方", "in.ins.left": "左侧", "in.ins.right": "右侧", "in.ins.front": "前方", "in.ins.back": "后方", "in.ins.and": "和", "in.tdock.left": "停靠在左侧栏", "in.tdock.right": "停靠在模型检查器中", "in.tdock.float": "浮动窗口（拖动标题移动，拖动角调整大小；双击：停靠到左侧）", "in.mount.on": "安装于", "in.mount.gap": "间距 {g}", "in.mount.face": "安装面", "in.w.len": "长度（沿导线）", "in.w.sec": "截面积", "in.w.src.glb": "（模型属性）", "in.w.src.name": "（导线名称）", "in.w.sec.est": "≈ {s} — 根据建模直径 Ø {d} mm（含绝缘层）估算，需核实", "in.w.from": "起点 (From)", "in.w.to": "终点 (To)", "in.av.remove.short": "移除人物", "in.look.showsel": "显示", "in.look.showsel.tip": "重新显示所选对象（H）", "in.av.remove": "✕ 移除人物", "in.av.remove.tip": "从模型中移除人物（Shift+P）；点击“人物”或按 P 重新放置", "in.av.removed": "已移除人物：点击“人物”（或按 P），再单击地面即可重新放置。", "in.look.isolate": "隔离", "in.look.isolate.tip": "仅显示所选对象（I）；Esc 恢复全部",
      "in.look.xray": "X 光", "in.look.xray.tip": "模型其余部分变为透明，所选对象保持彩色（J）",
      "in.look.hidesel": "隐藏", "in.look.hidesel.tip": "隐藏所选对象（H）；Shift+H：全部显示",
      "in.look.hide.tip": "隐藏此对象及其包含的内容", "in.look.show.tip": "重新显示此对象",
      "in.look.showall": "全部显示（已隐藏 {n} 个）", "in.look.showall.short": "全部显示", "in.look.hidden": "已隐藏 {n} 个对象",
      "in.look.isolate.on": "◎ 已隔离对象", "in.look.xray.on": "🩻 X 光", "in.look.back.tip": "恢复全部（Esc）",
      "in.look.nosel": "请选择一个对象（视图或树）以隔离或以 X 光查看。" },
  };
  const TXT_AV = {
    fr: { "in.goto.ph": "Aller à… (objet, +repère)", "in.goto.tip": "Nom d'un objet de la maquette ou repère de localisation (+TO, =A1…) : Entrée = placer le personnage devant, Maj+Entrée = y aller à pied", "in.goto.place": "Placer le personnage devant (Entrée)", "in.goto.walk": "Y aller à pied (Maj+Entrée)", "in.goto.place.short": "Placer devant", "in.goto.walk.short": "Y aller", "in.goto.unknown": "« {q} » introuvable dans la maquette ni dans les localisations.", "in.goto.none": "Aucune place libre devant cet objet.", "in.goto.nopath": "Pas de chemin à pied trouvé : personnage placé directement.", "in.goto.walking": "En route vers « {name} »… (une touche de déplacement arrête)", "in.lia.max": "Agrandir / réduire (double-clic sur la barre) · redimensionner : coin en bas à droite", "in.scr.hint": "Flèches ◀ ▶, N / B ou molette sur l'écran : changer de folio · clic ailleurs sur l'écran : ouvrir · Échap : fermer", "in.scr.tip.lia": "◀ ▶ / N, B / molette : folios · clic : ouvrir la liasse · Échap : fermer", "in.scr.tip.glb": "clic : ouvrir la maquette · Échap : fermer", "in.scr.empty": "Maquette vide", "in.rtab.info": "Maquette 3D", "in.rtab.sel": "Objet sélectionné", "in.ai.welcome": "Je suis l'assistant d'EtapX 3DInsight, sur la maquette « {model} » et le projet qui lui est associé : posez vos questions sur le projet, ses folios, ses appareils, ou sur l'objet sélectionné.", "in.ai.welcome.noproj": "Je suis l'assistant d'EtapX 3DInsight. La maquette « {model} » n'est associée à aucun projet : associez-la (onglet Maquette 3D, « Projet associé ») pour que je puisse répondre sur ses schémas.", "in.ai.ph": "Posez une question sur la maquette ou le projet…", "in.ai.sug.obj": "Que sait-on de « {obj} » dans le projet associé ?", "in.ai.sug.proj": "Résume le projet associé à cette maquette", "in.ai.sug.folios": "Liste les folios de la liasse de schémas", "in.ai.sug.check": "Lance la vérification (DRC) du projet et explique les erreurs", "in.av.laser.btn.on": "🔴 Laser activé", "in.av.laser.btn.off": "⭘ Laser désactivé", "in.av.laser.tip": "Afficher / masquer le laser (X). Laser désactivé : la souris déplace le personnage", "in.grp.tree": "Projets (▣ schématique · ○ non schématique)", "in.av.aimrate": "Précision visée", "in.av.aimrate.tip": "Vitesse de déplacement du laser en mode laser : plus elle est faible, plus la visée est précise (touches 1 à 5)", "in.av.laserw": "Finesse laser", "in.av.laserw.tip": "Épaisseur du faisceau laser (touches + / − pour l'ajuster)", "in.av.aim": "🎯 Mode laser", "in.av.aim.tip": "Mode laser : les touches de déplacement orientent le laser au lieu du personnage (T)", "in.av.aim.hint": "Mode laser — ← → (Q / D) et ↑ ↓ (Z / S) orientent le laser · souris : viser · Maj : plus vite · 1 à 5 : précision (1 = très fine) · L : liasse · G : maquette · T ou Échap : reprendre le personnage", "in.av.laser.on": "Laser affiché (X)", "in.av.laser.off": "Laser masqué (X)", "in.av.fov": "🔦 Champ de vision", "in.av.fov.tip": "Afficher le champ de vision (laser vers l'objet regardé, zone au sol) et le nom des objets vus (X)", "in.touch.hint": "L ou clic molette : liasse des schémas", "in.touch.glb": "G : ouvrir la maquette « {name} »", "in.touch.link": "G : relier une maquette 3D à cet objet", "in.link.title": "Relier « {obj} » à une maquette 3D", "in.link.search": "Rechercher une maquette…", "in.link.none": "Aucune autre maquette dans la base.", "in.link.unlink": "Délier", "in.link.local": "Liaison enregistrée sur ce poste seulement : redémarrez le serveur EtapX pour l'enregistrer avec la maquette.", "in.back.tip": "Revenir à « {name} » (touche Retour arrière)", "in.lia.title": "Liasse des schémas électriques", "in.lia.noproj": "Cette maquette n'est associée à aucun projet EtapX Schematic : associez-la à un projet schématique (panneau de droite, « Projet associé ») pour afficher sa liasse de schémas.", "in.lia.manage": "Le projet associé est un projet sans schéma : il n'a pas de liasse à afficher.", "in.lia.empty": "Le projet associé ne contient aucun folio.", "in.lia.loading": "Chargement de la liasse…", "in.lia.error": "Impossible de charger la liasse : {msg}", "in.lia.page": "Folio {i} / {n}", "in.lia.fit": "Ajuster", "in.lia.print": "Imprimer / PDF", "in.lia.prev": "Folio précédent (←)", "in.lia.next": "Folio suivant (→)", "in.lia.close": "Fermer (Échap)",
      "in.fr.up": "Axe vertical", "in.fr.unit": "Unités", "in.fr.auto": "Auto : {v}", "in.fr.up.y": "Y (glTF)", "in.fr.up.z": "Z (CAO)", "in.fr.unit.m": "m", "in.fr.unit.cm": "cm", "in.fr.unit.mm": "mm", "in.fr.unit.in": "pouce", "in.fr.unit.ft": "pied", "in.fr.tip": "Orientation et unités du fichier, détectées automatiquement : à corriger si la maquette apparaît couchée ou à la mauvaise échelle (mémorisé sur ce poste)",
      "in.mode.avatar": "Personnage", "in.mode.avatar.tip": "Poser un personnage et se promener avec lui, les yeux à hauteur d'homme (P)",
      "in.av.place": "Cliquez sur un sol de la maquette (ou sur la grille) pour poser le personnage · Échap : annuler",
      "in.av.noground": "Aucun sol à cet endroit : cliquez sur un plancher ou sur la grille.",
      "in.av.first": "👁 1re personne", "in.av.third": "🎥 3e personne", "in.av.view.tip": "Voir par les yeux du personnage ou le suivre de dos (C)", "in.av.eye": "Yeux",
      "in.help.avatar": "Flèches / ZQSD : marcher et tourner · R / F (Page↑ / Page↓) : regarder en haut / en bas · Maj : courir · souris : diriger le laser (Ctrl maintenu : la souris agit sur la scène — glisser : tourner, double-clic : y placer, molette : avancer / reculer d'un pas) · L ou clic molette : liasse · G : maquette de l'objet · Retour arrière : revenir · X : laser oui / non — laser masqué, la souris déplace le personnage (glisser : tourner, double-clic : placer au point) · C : 1re / 3e personne · P : replacer · Maj+X : zone de vision · + / − : finesse du laser · Échap : orbite" },
    en: { "in.goto.ph": "Go to… (object, +reference)", "in.goto.tip": "Name of an object of the model or location reference (+TO, =A1…): Enter = place the character in front, Shift+Enter = walk there", "in.goto.place": "Place the character in front (Enter)", "in.goto.walk": "Walk there (Shift+Enter)", "in.goto.place.short": "Place in front", "in.goto.walk.short": "Walk there", "in.goto.unknown": "“{q}” not found in the model or the locations.", "in.goto.none": "No free spot in front of this object.", "in.goto.nopath": "No walking path found: character placed directly.", "in.goto.walking": "Walking to “{name}”… (a movement key stops)", "in.lia.max": "Maximize / restore (double-click the bar) · resize: bottom-right corner", "in.scr.hint": "Arrows ◀ ▶, N / B or the wheel on the screen: change folio · click elsewhere on the screen: open · Esc: close", "in.scr.tip.lia": "◀ ▶ / N, B / wheel: folios · click: open the schematic set · Esc: close", "in.scr.tip.glb": "click: open the model · Esc: close", "in.scr.empty": "Empty model", "in.rtab.info": "3D layout", "in.rtab.sel": "Selected object", "in.ai.welcome": "I am the EtapX 3DInsight assistant, on the model “{model}” and its associated project: ask about the project, its folios, its devices, or the selected object.", "in.ai.welcome.noproj": "I am the EtapX 3DInsight assistant. The model “{model}” is not associated with a project: associate it (3D layout tab, “Associated project”) so that I can answer about its schematics.", "in.ai.ph": "Ask about the model or the project…", "in.ai.sug.obj": "What do we know about “{obj}” in the associated project?", "in.ai.sug.proj": "Summarize the project associated with this model", "in.ai.sug.folios": "List the folios of the schematic set", "in.ai.sug.check": "Run the project check (DRC) and explain the errors", "in.av.laser.btn.on": "🔴 Laser on", "in.av.laser.btn.off": "⭘ Laser off", "in.av.laser.tip": "Show / hide the laser (X). Laser off: the mouse moves the character", "in.grp.tree": "Projects (▣ schematic · ○ non-schematic)", "in.av.aimrate": "Aim precision", "in.av.aimrate.tip": "How fast the laser moves in laser mode: the lower, the more precise the aim (keys 1 to 5)", "in.av.laserw": "Laser width", "in.av.laserw.tip": "Width of the laser beam (keys + / − to adjust it)", "in.av.aim": "🎯 Laser mode", "in.av.aim.tip": "Laser mode: the movement keys aim the laser instead of moving the character (T)", "in.av.aim.hint": "Laser mode — ← → (A / D) and ↑ ↓ (W / S) aim the laser · mouse: aim · Shift: faster · 1 to 5: precision (1 = finest) · L: schematic set · G: model · T or Esc: back to the character", "in.av.laser.on": "Laser shown (X)", "in.av.laser.off": "Laser hidden (X)", "in.av.fov": "🔦 Field of view", "in.av.fov.tip": "Show the field of view (laser to the object looked at, area on the floor) and the names of the objects seen (X)", "in.touch.hint": "L or middle click: schematic set", "in.touch.glb": "G: open the model “{name}”", "in.touch.link": "G: link a 3D model to this object", "in.link.title": "Link “{obj}” to a 3D model", "in.link.search": "Search a model…", "in.link.none": "No other model in the base.", "in.link.unlink": "Unlink", "in.link.local": "Link saved on this computer only: restart the EtapX server to save it with the model.", "in.back.tip": "Back to “{name}” (Backspace)", "in.lia.title": "Electrical schematic set", "in.lia.noproj": "This model is not associated with an EtapX Schematic project: associate it with a schematic project (right panel, “Associated project”) to show its schematic set.", "in.lia.manage": "The associated project has no schematics: there is no schematic set to show.", "in.lia.empty": "The associated project has no folio.", "in.lia.loading": "Loading the schematic set…", "in.lia.error": "Cannot load the schematic set: {msg}", "in.lia.page": "Folio {i} / {n}", "in.lia.fit": "Fit", "in.lia.print": "Print / PDF", "in.lia.prev": "Previous folio (←)", "in.lia.next": "Next folio (→)", "in.lia.close": "Close (Esc)",
      "in.fr.up": "Vertical axis", "in.fr.unit": "Units", "in.fr.auto": "Auto: {v}", "in.fr.up.y": "Y (glTF)", "in.fr.up.z": "Z (CAD)", "in.fr.unit.m": "m", "in.fr.unit.cm": "cm", "in.fr.unit.mm": "mm", "in.fr.unit.in": "inch", "in.fr.unit.ft": "foot", "in.fr.tip": "Orientation and units of the file, detected automatically: correct them if the model lies on its side or has the wrong scale (remembered on this computer)",
      "in.mode.avatar": "Character", "in.mode.avatar.tip": "Place a character and walk around with it, at eye height (P)",
      "in.av.place": "Click a floor of the model (or the grid) to place the character · Esc: cancel",
      "in.av.noground": "No floor there: click a floor or the grid.",
      "in.av.first": "👁 1st person", "in.av.third": "🎥 3rd person", "in.av.view.tip": "See through the character's eyes or follow it from behind (C)", "in.av.eye": "Eyes",
      "in.help.avatar": "Arrows / WASD: walk and turn · R / F (Page Up / Down): look up / down · Shift: run · mouse: direct the laser (Ctrl held: the mouse acts on the scene — drag: turn, double-click: go there, wheel: a step forward / back) · L or middle click: schematic set · G: object's model · Backspace: back · X: laser on / off — laser hidden, the mouse moves the character (drag: turn, double-click: go there) · C: 1st / 3rd person · P: place again · Shift+X: field of view · + / −: laser width · Esc: orbit" },
    de: { "in.goto.ph": "Gehe zu… (Objekt, +Kennz.)", "in.goto.tip": "Name eines Objekts oder Ortskennzeichen (+TO, =A1…): Eingabe = Figur davor platzieren, Umschalt+Eingabe = hingehen", "in.goto.place": "Figur davor platzieren (Eingabe)", "in.goto.walk": "Hingehen (Umschalt+Eingabe)", "in.goto.place.short": "Davor platzieren", "in.goto.walk.short": "Hingehen", "in.goto.unknown": "„{q}“ weder im Modell noch in den Orten gefunden.", "in.goto.none": "Kein freier Platz vor diesem Objekt.", "in.goto.nopath": "Kein Fußweg gefunden: Figur direkt platziert.", "in.goto.walking": "Unterwegs zu „{name}“… (eine Bewegungstaste stoppt)", "in.lia.max": "Maximieren / wiederherstellen (Doppelklick auf die Leiste) · Größe ändern: Ecke unten rechts", "in.scr.hint": "Pfeile ◀ ▶, N / B oder Mausrad auf dem Bildschirm: Blatt wechseln · Klick sonst auf den Bildschirm: öffnen · Esc: schließen", "in.scr.tip.lia": "◀ ▶ / N, B / Mausrad: Blätter · Klick: Schaltplansatz öffnen · Esc: schließen", "in.scr.tip.glb": "Klick: Modell öffnen · Esc: schließen", "in.scr.empty": "Leeres Modell", "in.rtab.info": "3D-Layout", "in.rtab.sel": "Ausgewähltes Objekt", "in.ai.welcome": "Ich bin der Assistent von EtapX 3DInsight, zum Modell „{model}“ und seinem zugeordneten Projekt: Fragen Sie zum Projekt, seinen Blättern, Geräten oder zum ausgewählten Objekt.", "in.ai.welcome.noproj": "Ich bin der Assistent von EtapX 3DInsight. Das Modell „{model}“ ist keinem Projekt zugeordnet: Ordnen Sie es zu (Registerkarte 3D-Layout, „Zugeordnetes Projekt“).", "in.ai.ph": "Frage zum Modell oder Projekt…", "in.ai.sug.obj": "Was wissen wir über „{obj}“ im zugeordneten Projekt?", "in.ai.sug.proj": "Fasse das diesem Modell zugeordnete Projekt zusammen", "in.ai.sug.folios": "Liste die Blätter des Schaltplansatzes auf", "in.ai.sug.check": "Prüfung (DRC) des Projekts starten und Fehler erklären", "in.av.laser.btn.on": "🔴 Laser an", "in.av.laser.btn.off": "⭘ Laser aus", "in.av.laser.tip": "Laser ein- / ausblenden (X). Laser aus: Die Maus bewegt die Figur", "in.grp.tree": "Projekte (▣ mit Schaltplan · ○ ohne Schaltplan)", "in.av.aimrate": "Zielgenauigkeit", "in.av.aimrate.tip": "Geschwindigkeit des Lasers im Lasermodus: je niedriger, desto genauer (Tasten 1 bis 5)", "in.av.laserw": "Laserstärke", "in.av.laserw.tip": "Breite des Laserstrahls (Tasten + / − zum Anpassen)", "in.av.aim": "🎯 Lasermodus", "in.av.aim.tip": "Lasermodus: Die Bewegungstasten richten den Laser statt der Figur aus (T)", "in.av.aim.hint": "Lasermodus — ← → (A / D) und ↑ ↓ (W / S) richten den Laser aus · Maus: zielen · Umschalt: schneller · 1 bis 5: Genauigkeit (1 = sehr fein) · L: Schaltplansatz · G: Modell · T oder Esc: zurück zur Figur", "in.av.laser.on": "Laser eingeblendet (X)", "in.av.laser.off": "Laser ausgeblendet (X)", "in.av.fov": "🔦 Sichtfeld", "in.av.fov.tip": "Sichtfeld anzeigen (Laser zum betrachteten Objekt, Bereich am Boden) und die Namen der gesehenen Objekte (X)", "in.touch.hint": "L oder Mittelklick: Schaltplansatz", "in.touch.glb": "G: Modell „{name}“ öffnen", "in.touch.link": "G: diesem Objekt ein 3D-Modell zuordnen", "in.link.title": "„{obj}“ einem 3D-Modell zuordnen", "in.link.search": "Modell suchen…", "in.link.none": "Kein anderes Modell in der Datenbank.", "in.link.unlink": "Lösen", "in.link.local": "Zuordnung nur auf diesem Rechner gespeichert: EtapX-Server neu starten, um sie mit dem Modell zu speichern.", "in.back.tip": "Zurück zu „{name}“ (Rücktaste)", "in.lia.title": "Elektro-Schaltplansatz", "in.lia.noproj": "Dieses Modell ist keinem EtapX-Schematic-Projekt zugeordnet: Ordnen Sie es einem Schaltplanprojekt zu (rechtes Feld, „Zugeordnetes Projekt“), um den Schaltplansatz anzuzeigen.", "in.lia.manage": "Das zugeordnete Projekt hat keine Schaltpläne.", "in.lia.empty": "Das zugeordnete Projekt enthält kein Blatt.", "in.lia.loading": "Schaltplansatz wird geladen…", "in.lia.error": "Schaltplansatz kann nicht geladen werden: {msg}", "in.lia.page": "Blatt {i} / {n}", "in.lia.fit": "Einpassen", "in.lia.print": "Drucken / PDF", "in.lia.prev": "Vorheriges Blatt (←)", "in.lia.next": "Nächstes Blatt (→)", "in.lia.close": "Schließen (Esc)",
      "in.fr.up": "Vertikale Achse", "in.fr.unit": "Einheiten", "in.fr.auto": "Auto: {v}", "in.fr.up.y": "Y (glTF)", "in.fr.up.z": "Z (CAD)", "in.fr.unit.m": "m", "in.fr.unit.cm": "cm", "in.fr.unit.mm": "mm", "in.fr.unit.in": "Zoll", "in.fr.unit.ft": "Fuß", "in.fr.tip": "Ausrichtung und Einheiten der Datei, automatisch erkannt: korrigieren, wenn das Modell liegt oder falsch skaliert ist (auf diesem Rechner gespeichert)",
      "in.mode.avatar": "Figur", "in.mode.avatar.tip": "Eine Figur platzieren und mit ihr herumgehen, auf Augenhöhe (P)",
      "in.av.place": "Auf einen Boden des Modells (oder das Raster) klicken, um die Figur zu platzieren · Esc: abbrechen",
      "in.av.noground": "Dort ist kein Boden: auf einen Boden oder das Raster klicken.",
      "in.av.first": "👁 Ich-Perspektive", "in.av.third": "🎥 Verfolgerperspektive", "in.av.view.tip": "Durch die Augen der Figur sehen oder ihr von hinten folgen (C)", "in.av.eye": "Augen",
      "in.help.avatar": "Pfeile / WASD: gehen und drehen · R / F (Bild↑ / Bild↓): nach oben / unten sehen · Umschalt: laufen · Maus: Laser richten (Strg gedrückt: Die Maus wirkt auf die Szene — Ziehen: drehen, Doppelklick: gehen, Mausrad: Schritt) · L oder Mittelklick: Schaltplansatz · G: Modell des Objekts · Rücktaste: zurück · X: Laser ein / aus — ohne Laser bewegt die Maus die Figur (Ziehen: drehen, Doppelklick: dorthin gehen) · C: Perspektive · P: neu platzieren · Umschalt+X: Sichtfeld · + / −: Laserstärke · Esc: Orbit" },
    es: { "in.goto.ph": "Ir a… (objeto, +código)", "in.goto.tip": "Nombre de un objeto de la maqueta o código de ubicación (+TO, =A1…): Intro = colocar el personaje delante, Mayús+Intro = ir a pie", "in.goto.place": "Colocar el personaje delante (Intro)", "in.goto.walk": "Ir a pie (Mayús+Intro)", "in.goto.place.short": "Colocar delante", "in.goto.walk.short": "Ir a pie", "in.goto.unknown": "«{q}» no encontrado en la maqueta ni en las ubicaciones.", "in.goto.none": "No hay sitio libre delante de este objeto.", "in.goto.nopath": "No se encontró camino a pie: personaje colocado directamente.", "in.goto.walking": "Camino de «{name}»… (una tecla de movimiento detiene)", "in.lia.max": "Maximizar / restaurar (doble clic en la barra) · redimensionar: esquina inferior derecha", "in.scr.hint": "Flechas ◀ ▶, N / B o rueda en la pantalla: cambiar de hoja · clic en otra parte de la pantalla: abrir · Esc: cerrar", "in.scr.tip.lia": "◀ ▶ / N, B / rueda: hojas · clic: abrir los esquemas · Esc: cerrar", "in.scr.tip.glb": "clic: abrir la maqueta · Esc: cerrar", "in.scr.empty": "Maqueta vacía", "in.rtab.info": "Maqueta 3D", "in.rtab.sel": "Objeto seleccionado", "in.ai.welcome": "Soy el asistente de EtapX 3DInsight, sobre la maqueta «{model}» y su proyecto asociado: pregunte por el proyecto, sus hojas, sus aparatos o el objeto seleccionado.", "in.ai.welcome.noproj": "Soy el asistente de EtapX 3DInsight. La maqueta «{model}» no está asociada a ningún proyecto: asóciela (pestaña Maqueta 3D, «Proyecto asociado»).", "in.ai.ph": "Pregunte sobre la maqueta o el proyecto…", "in.ai.sug.obj": "¿Qué se sabe de «{obj}» en el proyecto asociado?", "in.ai.sug.proj": "Resume el proyecto asociado a esta maqueta", "in.ai.sug.folios": "Lista las hojas del juego de esquemas", "in.ai.sug.check": "Lanza la verificación (DRC) del proyecto y explica los errores", "in.av.laser.btn.on": "🔴 Láser activado", "in.av.laser.btn.off": "⭘ Láser desactivado", "in.av.laser.tip": "Mostrar / ocultar el láser (X). Láser desactivado: el ratón mueve el personaje", "in.grp.tree": "Proyectos (▣ con esquemas · ○ sin esquemas)", "in.av.aimrate": "Precisión de puntería", "in.av.aimrate.tip": "Velocidad del láser en modo láser: cuanto menor, más precisa la puntería (teclas 1 a 5)", "in.av.laserw": "Grosor láser", "in.av.laserw.tip": "Grosor del haz láser (teclas + / − para ajustarlo)", "in.av.aim": "🎯 Modo láser", "in.av.aim.tip": "Modo láser: las teclas de movimiento orientan el láser en lugar del personaje (T)", "in.av.aim.hint": "Modo láser — ← → (A / D) y ↑ ↓ (W / S) orientan el láser · ratón: apuntar · Mayús: más rápido · 1 a 5: precisión (1 = muy fina) · L: esquemas · G: maqueta · T o Esc: volver al personaje", "in.av.laser.on": "Láser visible (X)", "in.av.laser.off": "Láser oculto (X)", "in.av.fov": "🔦 Campo de visión", "in.av.fov.tip": "Mostrar el campo de visión (láser hacia el objeto mirado, zona en el suelo) y el nombre de los objetos vistos (X)", "in.touch.hint": "L o clic central: juego de esquemas", "in.touch.glb": "G: abrir la maqueta «{name}»", "in.touch.link": "G: vincular una maqueta 3D a este objeto", "in.link.title": "Vincular «{obj}» a una maqueta 3D", "in.link.search": "Buscar una maqueta…", "in.link.none": "No hay otra maqueta en la base.", "in.link.unlink": "Desvincular", "in.link.local": "Vínculo guardado solo en este equipo: reinicie el servidor EtapX para guardarlo con la maqueta.", "in.back.tip": "Volver a «{name}» (Retroceso)", "in.lia.title": "Juego de esquemas eléctricos", "in.lia.noproj": "Esta maqueta no está asociada a ningún proyecto EtapX Schematic: asóciela a un proyecto con esquemas (panel derecho, «Proyecto asociado») para mostrar su juego de esquemas.", "in.lia.manage": "El proyecto asociado no tiene esquemas.", "in.lia.empty": "El proyecto asociado no contiene ninguna hoja.", "in.lia.loading": "Cargando el juego de esquemas…", "in.lia.error": "No se puede cargar el juego de esquemas: {msg}", "in.lia.page": "Hoja {i} / {n}", "in.lia.fit": "Ajustar", "in.lia.print": "Imprimir / PDF", "in.lia.prev": "Hoja anterior (←)", "in.lia.next": "Hoja siguiente (→)", "in.lia.close": "Cerrar (Esc)",
      "in.fr.up": "Eje vertical", "in.fr.unit": "Unidades", "in.fr.auto": "Auto: {v}", "in.fr.up.y": "Y (glTF)", "in.fr.up.z": "Z (CAD)", "in.fr.unit.m": "m", "in.fr.unit.cm": "cm", "in.fr.unit.mm": "mm", "in.fr.unit.in": "pulgada", "in.fr.unit.ft": "pie", "in.fr.tip": "Orientación y unidades del archivo, detectadas automáticamente: corríjalas si la maqueta aparece tumbada o con una escala incorrecta (guardado en este equipo)",
      "in.mode.avatar": "Personaje", "in.mode.avatar.tip": "Colocar un personaje y pasear con él, a la altura de los ojos (P)",
      "in.av.place": "Haga clic en un suelo de la maqueta (o en la cuadrícula) para colocar el personaje · Esc: cancelar",
      "in.av.noground": "No hay suelo ahí: haga clic en un suelo o en la cuadrícula.",
      "in.av.first": "👁 1.ª persona", "in.av.third": "🎥 3.ª persona", "in.av.view.tip": "Ver por los ojos del personaje o seguirlo por detrás (C)", "in.av.eye": "Ojos",
      "in.help.avatar": "Flechas / WASD: caminar y girar · R / F (RePág / AvPág): mirar arriba / abajo · Mayús: correr · ratón: dirigir el láser (Ctrl pulsado: el ratón actúa sobre la escena — arrastrar: girar, doble clic: caminar, rueda: un paso) · L o clic central: esquemas · G: maqueta del objeto · Retroceso: volver · X: láser sí / no — sin láser, el ratón mueve el personaje (arrastrar: girar, doble clic: caminar hasta ahí) · C: 1.ª / 3.ª persona · P: recolocar · Mayús+X: campo de visión · + / −: grosor del láser · Esc: órbita" },
    it: { "in.goto.ph": "Vai a… (oggetto, +codice)", "in.goto.tip": "Nome di un oggetto del modello o codice di ubicazione (+TO, =A1…): Invio = posiziona il personaggio davanti, Maiusc+Invio = vai a piedi", "in.goto.place": "Posiziona il personaggio davanti (Invio)", "in.goto.walk": "Vai a piedi (Maiusc+Invio)", "in.goto.place.short": "Posiziona davanti", "in.goto.walk.short": "Vai a piedi", "in.goto.unknown": "«{q}» non trovato nel modello né nelle ubicazioni.", "in.goto.none": "Nessuno spazio libero davanti a questo oggetto.", "in.goto.nopath": "Nessun percorso a piedi: personaggio posizionato direttamente.", "in.goto.walking": "In cammino verso «{name}»… (un tasto di movimento ferma)", "in.lia.max": "Ingrandisci / ripristina (doppio clic sulla barra) · ridimensiona: angolo in basso a destra", "in.scr.hint": "Frecce ◀ ▶, N / B o rotellina sullo schermo: cambia foglio · clic altrove sullo schermo: apri · Esc: chiudi", "in.scr.tip.lia": "◀ ▶ / N, B / rotellina: fogli · clic: apri il fascicolo · Esc: chiudi", "in.scr.tip.glb": "clic: apri il modello · Esc: chiudi", "in.scr.empty": "Modello vuoto", "in.rtab.info": "Layout 3D", "in.rtab.sel": "Oggetto selezionato", "in.ai.welcome": "Sono l'assistente di EtapX 3DInsight, sul modello «{model}» e sul suo progetto associato: chiedi del progetto, dei fogli, degli apparecchi o dell'oggetto selezionato.", "in.ai.welcome.noproj": "Sono l'assistente di EtapX 3DInsight. Il modello «{model}» non è associato ad alcun progetto: associalo (scheda Layout 3D, «Progetto associato»).", "in.ai.ph": "Fai una domanda sul modello o sul progetto…", "in.ai.sug.obj": "Cosa sappiamo di «{obj}» nel progetto associato?", "in.ai.sug.proj": "Riassumi il progetto associato a questo modello", "in.ai.sug.folios": "Elenca i fogli del fascicolo schemi", "in.ai.sug.check": "Avvia la verifica (DRC) del progetto e spiega gli errori", "in.av.laser.btn.on": "🔴 Laser attivo", "in.av.laser.btn.off": "⭘ Laser disattivato", "in.av.laser.tip": "Mostra / nascondi il laser (X). Laser disattivato: il mouse muove il personaggio", "in.grp.tree": "Progetti (▣ con schemi · ○ senza schemi)", "in.av.aimrate": "Precisione mira", "in.av.aimrate.tip": "Velocità del laser in modalità laser: più è bassa, più la mira è precisa (tasti da 1 a 5)", "in.av.laserw": "Spessore laser", "in.av.laserw.tip": "Spessore del raggio laser (tasti + / − per regolarlo)", "in.av.aim": "🎯 Modalità laser", "in.av.aim.tip": "Modalità laser: i tasti di movimento orientano il laser invece del personaggio (T)", "in.av.aim.hint": "Modalità laser — ← → (A / D) e ↑ ↓ (W / S) orientano il laser · mouse: mirare · Maiusc: più veloce · 1–5: precisione (1 = finissima) · L: schemi · G: modello · T o Esc: torna al personaggio", "in.av.laser.on": "Laser visibile (X)", "in.av.laser.off": "Laser nascosto (X)", "in.av.fov": "🔦 Campo visivo", "in.av.fov.tip": "Mostra il campo visivo (laser verso l'oggetto guardato, zona a terra) e il nome degli oggetti visti (X)", "in.touch.hint": "L o clic centrale: fascicolo schemi", "in.touch.glb": "G: apri il modello «{name}»", "in.touch.link": "G: collega un modello 3D a questo oggetto", "in.link.title": "Collega «{obj}» a un modello 3D", "in.link.search": "Cerca un modello…", "in.link.none": "Nessun altro modello nella base.", "in.link.unlink": "Scollega", "in.link.local": "Collegamento salvato solo su questo computer: riavvia il server EtapX per salvarlo con il modello.", "in.back.tip": "Torna a «{name}» (Backspace)", "in.lia.title": "Fascicolo degli schemi elettrici", "in.lia.noproj": "Questo modello non è associato ad alcun progetto EtapX Schematic: associalo a un progetto con schemi (pannello destro, «Progetto associato») per mostrare il fascicolo.", "in.lia.manage": "Il progetto associato non ha schemi.", "in.lia.empty": "Il progetto associato non contiene fogli.", "in.lia.loading": "Caricamento del fascicolo…", "in.lia.error": "Impossibile caricare il fascicolo: {msg}", "in.lia.page": "Foglio {i} / {n}", "in.lia.fit": "Adatta", "in.lia.print": "Stampa / PDF", "in.lia.prev": "Foglio precedente (←)", "in.lia.next": "Foglio successivo (→)", "in.lia.close": "Chiudi (Esc)",
      "in.fr.up": "Asse verticale", "in.fr.unit": "Unità", "in.fr.auto": "Auto: {v}", "in.fr.up.y": "Y (glTF)", "in.fr.up.z": "Z (CAD)", "in.fr.unit.m": "m", "in.fr.unit.cm": "cm", "in.fr.unit.mm": "mm", "in.fr.unit.in": "pollice", "in.fr.unit.ft": "piede", "in.fr.tip": "Orientamento e unità del file, rilevati automaticamente: correggili se il modello appare coricato o in scala errata (memorizzato su questo computer)",
      "in.mode.avatar": "Personaggio", "in.mode.avatar.tip": "Posizionare un personaggio e passeggiare con lui, all'altezza degli occhi (P)",
      "in.av.place": "Clicca su un pavimento del modello (o sulla griglia) per posizionare il personaggio · Esc: annulla",
      "in.av.noground": "Nessun pavimento qui: clicca su un pavimento o sulla griglia.",
      "in.av.first": "👁 1ª persona", "in.av.third": "🎥 3ª persona", "in.av.view.tip": "Vedere con gli occhi del personaggio o seguirlo da dietro (C)", "in.av.eye": "Occhi",
      "in.help.avatar": "Frecce / WASD: camminare e girare · R / F (PagSu / PagGiù): guardare su / giù · Maiusc: correre · mouse: dirigere il laser (Ctrl premuto: il mouse agisce sulla scena — trascina: girare, doppio clic: camminare, rotellina: un passo) · L o clic centrale: schemi · G: modello dell'oggetto · Backspace: indietro · X: laser sì / no — senza laser il mouse muove il personaggio (trascina: girare, doppio clic: cammina fin lì) · C: 1ª / 3ª persona · P: riposiziona · Maiusc+X: campo visivo · + / −: spessore del laser · Esc: orbita" },
    ja: { "in.goto.ph": "移動先…（物体、+記号）", "in.goto.tip": "モデルの物体名または場所記号（+TO, =A1…）：Enter = 前に配置、Shift+Enter = 歩いて行く", "in.goto.place": "キャラクターを前に配置 (Enter)", "in.goto.walk": "歩いて行く (Shift+Enter)", "in.goto.place.short": "前に配置", "in.goto.walk.short": "歩いて行く", "in.goto.unknown": "「{q}」はモデルにも場所にも見つかりません。", "in.goto.none": "この物体の前に空きがありません。", "in.goto.nopath": "歩行経路が見つかりません：直接配置しました。", "in.goto.walking": "「{name}」へ移動中…（移動キーで停止）", "in.lia.max": "最大化 / 元に戻す（バーをダブルクリック）· サイズ変更：右下の角", "in.scr.hint": "画面の ◀ ▶、N / B またはホイール：シート切替 · 画面のその他の場所をクリック：開く · Esc：閉じる", "in.scr.tip.lia": "◀ ▶ / N, B / ホイール：シート · クリック：回路図を開く · Esc：閉じる", "in.scr.tip.glb": "クリック：モデルを開く · Esc：閉じる", "in.scr.empty": "空のモデル", "in.rtab.info": "3D レイアウト", "in.rtab.sel": "選択したオブジェクト", "in.ai.welcome": "EtapX 3DInsight のアシスタントです。モデル「{model}」と関連プロジェクトについて、プロジェクト、シート、機器、選択中の物体について質問してください。", "in.ai.welcome.noproj": "EtapX 3DInsight のアシスタントです。モデル「{model}」はプロジェクトに関連付けられていません（3D レイアウト タブ「関連プロジェクト」で関連付けてください）。", "in.ai.ph": "モデルまたはプロジェクトについて質問…", "in.ai.sug.obj": "関連プロジェクトで「{obj}」について分かることは？", "in.ai.sug.proj": "このモデルに関連するプロジェクトを要約して", "in.ai.sug.folios": "回路図一式のシートを一覧表示して", "in.ai.sug.check": "プロジェクトのチェック（DRC）を実行してエラーを説明して", "in.av.laser.btn.on": "🔴 レーザー オン", "in.av.laser.btn.off": "⭘ レーザー オフ", "in.av.laser.tip": "レーザーの表示 / 非表示 (X)。オフのときはマウスでキャラクターを動かす", "in.grp.tree": "プロジェクト（▣ 回路図あり · ○ 回路図なし）", "in.av.aimrate": "照準精度", "in.av.aimrate.tip": "レーザーモードでのレーザーの移動速度：小さいほど精密 (1〜5 キー)", "in.av.laserw": "レーザー幅", "in.av.laserw.tip": "レーザー光線の太さ（+ / − キーで調整）", "in.av.aim": "🎯 レーザーモード", "in.av.aim.tip": "レーザーモード：移動キーでキャラクターではなくレーザーを向ける (T)", "in.av.aim.hint": "レーザーモード — ← →（A / D）と ↑ ↓（W / S）でレーザーを向ける · マウス：照準 · Shift：速く · 1〜5：精度（1 = 最も細かい）· L：回路図 · G：モデル · T または Esc：キャラクターに戻る", "in.av.laser.on": "レーザー表示 (X)", "in.av.laser.off": "レーザー非表示 (X)", "in.av.fov": "🔦 視野", "in.av.fov.tip": "視野（見ている物体へのレーザー、床の範囲）と見えている物体の名前を表示 (X)", "in.touch.hint": "L または中クリック：回路図一式", "in.touch.glb": "G：モデル「{name}」を開く", "in.touch.link": "G：この物体に 3D モデルを関連付ける", "in.link.title": "「{obj}」を 3D モデルに関連付ける", "in.link.search": "モデルを検索…", "in.link.none": "他のモデルはありません。", "in.link.unlink": "解除", "in.link.local": "この PC にのみ保存されました：モデルと一緒に保存するには EtapX サーバーを再起動してください。", "in.back.tip": "「{name}」に戻る（Backspace）", "in.lia.title": "電気回路図一式", "in.lia.noproj": "このモデルは EtapX Schematic のプロジェクトに関連付けられていません。回路図プロジェクトに関連付けてください（右パネル「関連プロジェクト」）。", "in.lia.manage": "関連プロジェクトには回路図がありません。", "in.lia.empty": "関連プロジェクトにシートがありません。", "in.lia.loading": "回路図を読み込み中…", "in.lia.error": "回路図を読み込めません：{msg}", "in.lia.page": "シート {i} / {n}", "in.lia.fit": "全体表示", "in.lia.print": "印刷 / PDF", "in.lia.prev": "前のシート (←)", "in.lia.next": "次のシート (→)", "in.lia.close": "閉じる (Esc)",
      "in.fr.up": "鉛直軸", "in.fr.unit": "単位", "in.fr.auto": "自動：{v}", "in.fr.up.y": "Y (glTF)", "in.fr.up.z": "Z (CAD)", "in.fr.unit.m": "m", "in.fr.unit.cm": "cm", "in.fr.unit.mm": "mm", "in.fr.unit.in": "インチ", "in.fr.unit.ft": "フィート", "in.fr.tip": "ファイルの向きと単位（自動検出）：モデルが横倒し、または縮尺が違う場合に修正（この PC に保存）",
      "in.mode.avatar": "キャラクター", "in.mode.avatar.tip": "キャラクターを置いて、目の高さで一緒に歩く (P)",
      "in.av.place": "モデルの床（またはグリッド）をクリックしてキャラクターを置く · Esc：キャンセル",
      "in.av.noground": "そこには床がありません。床かグリッドをクリックしてください。",
      "in.av.first": "👁 一人称", "in.av.third": "🎥 三人称", "in.av.view.tip": "キャラクターの目線で見る／後ろから追う (C)", "in.av.eye": "目の高さ",
      "in.help.avatar": "矢印 / WASD：歩く・向きを変える · R / F（PageUp / PageDown）：上 / 下を見る · Shift：走る · マウス：レーザーを向ける（Ctrl 押下中：マウスはシーン操作 — ドラッグ：向き、ダブルクリック：歩く、ホイール：一歩）· L / 中クリック：回路図 · G：物体のモデル · Backspace：戻る · X：レーザー オン / オフ — レーザーなしではマウスでキャラクターを動かす（ドラッグ：向き、ダブルクリック：そこまで歩く）· C：一人称 / 三人称 · P：置き直す · Shift+X：視野 · + / −：レーザー幅 · Esc：オービット" },
    zh: { "in.goto.ph": "前往…（物体、+代号）", "in.goto.tip": "模型中物体名称或位置代号（+TO、=A1…）：回车 = 放到其前方，Shift+回车 = 步行前往", "in.goto.place": "将人物放到前方（回车）", "in.goto.walk": "步行前往（Shift+回车）", "in.goto.place.short": "放到前方", "in.goto.walk.short": "步行前往", "in.goto.unknown": "在模型和位置中均未找到“{q}”。", "in.goto.none": "此物体前方没有空位。", "in.goto.nopath": "未找到步行路径：已直接放置人物。", "in.goto.walking": "正在前往“{name}”…（按移动键停止）", "in.lia.max": "最大化 / 还原（双击标题栏）· 调整大小：右下角", "in.scr.hint": "屏幕上的 ◀ ▶、N / B 或滚轮：翻页 · 点击屏幕其他位置：打开 · Esc：关闭", "in.scr.tip.lia": "◀ ▶ / N、B / 滚轮：翻页 · 点击：打开图册 · Esc：关闭", "in.scr.tip.glb": "点击：打开模型 · Esc：关闭", "in.scr.empty": "空模型", "in.rtab.info": "3D 布局", "in.rtab.sel": "所选对象", "in.ai.welcome": "我是 EtapX 3DInsight 助手，针对模型“{model}”及其关联项目：可询问项目、图页、设备或所选物体。", "in.ai.welcome.noproj": "我是 EtapX 3DInsight 助手。模型“{model}”未关联项目：请在“3D 布局”选项卡的“关联项目”中关联。", "in.ai.ph": "就模型或项目提问…", "in.ai.sug.obj": "关联项目中关于“{obj}”有哪些信息？", "in.ai.sug.proj": "总结此模型关联的项目", "in.ai.sug.folios": "列出图册的图页", "in.ai.sug.check": "运行项目检查（DRC）并解释错误", "in.av.laser.btn.on": "🔴 激光已开启", "in.av.laser.btn.off": "⭘ 激光已关闭", "in.av.laser.tip": "显示 / 隐藏激光 (X)。关闭时鼠标移动人物", "in.grp.tree": "项目（▣ 含图纸 · ○ 无图纸）", "in.av.aimrate": "瞄准精度", "in.av.aimrate.tip": "激光模式下激光的移动速度：越低瞄准越精确（1 至 5 键）", "in.av.laserw": "激光粗细", "in.av.laserw.tip": "激光束的粗细（+ / − 键调整）", "in.av.aim": "🎯 激光模式", "in.av.aim.tip": "激光模式：移动键用于瞄准激光而非移动人物 (T)", "in.av.aim.hint": "激光模式 — ← →（A / D）和 ↑ ↓（W / S）调整激光方向 · 鼠标：瞄准 · Shift：加快 · 1–5：精度（1 = 最精细）· L：图册 · G：模型 · T 或 Esc：返回人物控制", "in.av.laser.on": "激光已显示 (X)", "in.av.laser.off": "激光已隐藏 (X)", "in.av.fov": "🔦 视野", "in.av.fov.tip": "显示视野（指向注视物体的激光、地面区域）及所见物体的名称 (X)", "in.touch.hint": "L 或中键单击：电气图册", "in.touch.glb": "G：打开模型“{name}”", "in.touch.link": "G：为此物体关联 3D 模型", "in.link.title": "将“{obj}”关联到 3D 模型", "in.link.search": "搜索模型…", "in.link.none": "库中没有其他模型。", "in.link.unlink": "取消关联", "in.link.local": "仅保存在本机：重启 EtapX 服务器后可随模型保存。", "in.back.tip": "返回“{name}”（退格键）", "in.lia.title": "电气原理图册", "in.lia.noproj": "此模型未关联 EtapX Schematic 项目：请将其关联到含图纸的项目（右侧面板“关联项目”）以显示图册。", "in.lia.manage": "关联项目没有图纸。", "in.lia.empty": "关联项目没有图页。", "in.lia.loading": "正在加载图册…", "in.lia.error": "无法加载图册：{msg}", "in.lia.page": "图页 {i} / {n}", "in.lia.fit": "适应", "in.lia.print": "打印 / PDF", "in.lia.prev": "上一页 (←)", "in.lia.next": "下一页 (→)", "in.lia.close": "关闭 (Esc)",
      "in.fr.up": "竖直轴", "in.fr.unit": "单位", "in.fr.auto": "自动：{v}", "in.fr.up.y": "Y (glTF)", "in.fr.up.z": "Z (CAD)", "in.fr.unit.m": "米", "in.fr.unit.cm": "厘米", "in.fr.unit.mm": "毫米", "in.fr.unit.in": "英寸", "in.fr.unit.ft": "英尺", "in.fr.tip": "文件的方向和单位（自动检测）：如模型躺倒或比例不对，请在此更正（保存在本机）",
      "in.mode.avatar": "人物", "in.mode.avatar.tip": "放置一个人物并以人眼高度随其漫步 (P)",
      "in.av.place": "点击模型的地面（或网格）放置人物 · Esc：取消",
      "in.av.noground": "此处没有地面：请点击地面或网格。",
      "in.av.first": "👁 第一人称", "in.av.third": "🎥 第三人称", "in.av.view.tip": "以人物视角观看，或从背后跟随 (C)", "in.av.eye": "眼高",
      "in.help.avatar": "方向键 / WASD：行走与转身 · R / F（PageUp / PageDown）：向上 / 向下看 · Shift：奔跑 · 鼠标：控制激光（按住 Ctrl：鼠标操作场景 — 拖动：转身，双击：行走，滚轮：一步）· L 或中键：图册 · G：物体模型 · 退格：返回 · X：激光开 / 关 — 关闭激光时鼠标移动人物（拖动：转身，双击：走到该点）· C：第一 / 第三人称 · P：重新放置 · Shift+X：视野 · + / −：激光粗细 · Esc：环绕" },
  };
  // the models come from EtapX Manage (raw 3D data of the installation engineering projects)
  const TXT_MG = {
    fr: { "in.faces": "Vues standard", "in.face.front": "Vue de face", "in.face.back": "Vue arrière", "in.face.left": "Vue de gauche",
      "in.face.right": "Vue de droite", "in.face.top": "Vue de dessus", "in.face.bottom": "Vue de dessous", "in.face.iso": "Vue isométrique",
      "in.why.strip": "Bornier {s}", "in.cable.n": "{n} conducteurs", "in.cable.tip": "Câble {s} : {n} conducteurs — cliquer pour les sélectionner ensemble", "in.why.cable": "Câble {s}", "in.strip.n": "{n} bornes", "in.strip.tip": "Bornier {s} : {n} bornes — cliquer pour les sélectionner ensemble", "in.proj.notInst": "autre type de projet", "in.proj.env": "Environnement", "in.proj.env.none": "aucun",
      "in.managed": "Maquette gérée dans EtapX Manage (données brutes 3D du projet) : elle s'y ajoute, s'y renomme et s'y supprime." },
    en: { "in.faces": "Standard views", "in.face.front": "Front view", "in.face.back": "Back view", "in.face.left": "Left view",
      "in.face.right": "Right view", "in.face.top": "Top view", "in.face.bottom": "Bottom view", "in.face.iso": "Isometric view",
      "in.why.strip": "Terminal strip {s}", "in.cable.n": "{n} cores", "in.cable.tip": "Cable {s}: {n} cores — click to select them together", "in.why.cable": "Cable {s}", "in.strip.n": "{n} terminals", "in.strip.tip": "Terminal strip {s}: {n} terminals — click to select them together", "in.proj.notInst": "other project type", "in.proj.env": "Environment", "in.proj.env.none": "none",
      "in.managed": "Model managed in EtapX Manage (raw 3D data of the project): it is added, renamed and deleted there." },
    de: { "in.faces": "Standardansichten", "in.face.front": "Vorderansicht", "in.face.back": "Rückansicht", "in.face.left": "Ansicht von links",
      "in.face.right": "Ansicht von rechts", "in.face.top": "Draufsicht", "in.face.bottom": "Untersicht", "in.face.iso": "Isometrische Ansicht",
      "in.why.strip": "Klemmleiste {s}", "in.cable.n": "{n} Adern", "in.cable.tip": "Kabel {s}: {n} Adern — klicken, um sie gemeinsam auszuwählen", "in.why.cable": "Kabel {s}", "in.strip.n": "{n} Klemmen", "in.strip.tip": "Klemmleiste {s}: {n} Klemmen — klicken, um sie gemeinsam auszuwählen", "in.proj.notInst": "anderer Projekttyp", "in.proj.env": "Umgebung", "in.proj.env.none": "keine",
      "in.managed": "Modell wird in EtapX Manage verwaltet (3D-Rohdaten des Projekts): dort hinzufügen, umbenennen und löschen." },
    es: { "in.faces": "Vistas estándar", "in.face.front": "Vista frontal", "in.face.back": "Vista posterior", "in.face.left": "Vista izquierda",
      "in.face.right": "Vista derecha", "in.face.top": "Vista superior", "in.face.bottom": "Vista inferior", "in.face.iso": "Vista isométrica",
      "in.why.strip": "Regleta {s}", "in.cable.n": "{n} conductores", "in.cable.tip": "Cable {s}: {n} conductores — haga clic para seleccionarlos juntos", "in.why.cable": "Cable {s}", "in.strip.n": "{n} bornes", "in.strip.tip": "Regleta {s}: {n} bornes — haga clic para seleccionarlos juntos", "in.proj.notInst": "otro tipo de proyecto", "in.proj.env": "Entorno", "in.proj.env.none": "ninguno",
      "in.managed": "Maqueta gestionada en EtapX Manage (datos brutos 3D del proyecto): allí se añade, se renombra y se elimina." },
    it: { "in.faces": "Viste standard", "in.face.front": "Vista frontale", "in.face.back": "Vista posteriore", "in.face.left": "Vista da sinistra",
      "in.face.right": "Vista da destra", "in.face.top": "Vista dall'alto", "in.face.bottom": "Vista dal basso", "in.face.iso": "Vista isometrica",
      "in.why.strip": "Morsettiera {s}", "in.cable.n": "{n} conduttori", "in.cable.tip": "Cavo {s}: {n} conduttori — clic per selezionarli insieme", "in.why.cable": "Cavo {s}", "in.strip.n": "{n} morsetti", "in.strip.tip": "Morsettiera {s}: {n} morsetti — clic per selezionarli insieme", "in.proj.notInst": "altro tipo di progetto", "in.proj.env": "Ambiente", "in.proj.env.none": "nessuno",
      "in.managed": "Modello gestito in EtapX Manage (dati grezzi 3D del progetto): lì si aggiunge, si rinomina e si elimina." },
    ja: { "in.faces": "標準ビュー", "in.face.front": "正面図", "in.face.back": "背面図", "in.face.left": "左側面図",
      "in.face.right": "右側面図", "in.face.top": "平面図", "in.face.bottom": "底面図", "in.face.iso": "等角図",
      "in.why.strip": "端子台 {s}", "in.cable.n": "心線 {n} 本", "in.cable.tip": "ケーブル {s}：心線 {n} 本 — クリックでまとめて選択", "in.why.cable": "ケーブル {s}", "in.strip.n": "端子 {n} 個", "in.strip.tip": "端子台 {s}：端子 {n} 個 — クリックでまとめて選択", "in.proj.notInst": "別のプロジェクト種別", "in.proj.env": "環境", "in.proj.env.none": "なし",
      "in.managed": "EtapX Manage で管理されるモデル（プロジェクトの 3D 生データ）：追加・名前変更・削除はそちらで行います。" },
    zh: { "in.faces": "标准视图", "in.face.front": "前视图", "in.face.back": "后视图", "in.face.left": "左视图",
      "in.face.right": "右视图", "in.face.top": "俯视图", "in.face.bottom": "仰视图", "in.face.iso": "等轴测视图",
      "in.why.strip": "端子排 {s}", "in.cable.n": "{n} 根芯线", "in.cable.tip": "电缆 {s}：{n} 根芯线 — 点击一起选择", "in.why.cable": "电缆 {s}", "in.strip.n": "{n} 个端子", "in.strip.tip": "端子排 {s}：{n} 个端子 — 点击一起选择", "in.proj.notInst": "其他项目类型", "in.proj.env": "环境", "in.proj.env.none": "无",
      "in.managed": "在 EtapX Manage 中管理的模型（项目的三维原始数据）：在那里添加、重命名和删除。" } };
  // synchronisation of the raw data (a model enriched with an .s3d): the dialog and the object's synchronised data
  const SYNC_F = {
    fr: ["Repère", "Type", "Monté sur", "Bornes", "De", "Vers", "Couleur", "Section", "Longueur (mm)", "Goulottes", "Faisceau", "Fabricant", "Référence", "Description", "Fonction", "Classe", "ID externe", "Bornier", "Bornier (AssemblyId)"],
    en: ["Tag", "Type", "Mounted on", "Terminals", "From", "To", "Colour", "Gauge", "Length (mm)", "Pathways", "Harness", "Manufacturer", "Part", "Description", "Function", "Class", "External ID", "Terminal strip", "Terminal strip (AssemblyId)"],
    de: ["Kennzeichen", "Typ", "Montiert auf", "Klemmen", "Von", "Nach", "Farbe", "Querschnitt", "Länge (mm)", "Kanäle", "Kabelbaum", "Hersteller", "Artikel", "Beschreibung", "Funktion", "Klasse", "Externe ID", "Klemmleiste", "Klemmleiste (AssemblyId)"],
    es: ["Referencia", "Tipo", "Montado en", "Bornes", "Desde", "Hasta", "Color", "Sección", "Longitud (mm)", "Canaletas", "Mazo", "Fabricante", "Artículo", "Descripción", "Función", "Clase", "ID externo", "Regleta", "Regleta (AssemblyId)"],
    it: ["Sigla", "Tipo", "Montato su", "Morsetti", "Da", "A", "Colore", "Sezione", "Lunghezza (mm)", "Canaline", "Cablaggio", "Costruttore", "Articolo", "Descrizione", "Funzione", "Classe", "ID esterno", "Morsettiera", "Morsettiera (AssemblyId)"],
    ja: ["記号", "種類", "取付先", "端子", "接続元", "接続先", "色", "断面積", "長さ (mm)", "配線ダクト", "ハーネス", "メーカー", "型番", "説明", "機能", "クラス", "外部 ID", "端子台", "端子台 (AssemblyId)"],
    zh: ["标识", "类型", "安装于", "端子", "起点", "终点", "颜色", "截面", "长度 (mm)", "线槽", "线束", "制造商", "型号", "说明", "功能", "类别", "外部 ID", "端子排", "端子排 (AssemblyId)"] };
  const SYNC_FK = ["tag", "type", "mounted_on", "terminals", "from", "to", "colour", "gauge", "length", "pathways", "harness", "Manufacturer", "Equipment", "EquipmentDescription", "FunctionalDescription", "EquipmentClass", "ExternalID", "strip", "strip_assembly"];
  const TXT_SYNC = {
    fr: { "in.sync.btn": "Synchroniser les données brutes", "in.sync.tip": "Enrichir une maquette du projet avec ses autres données brutes (fichier .s3d de SEE Electrical)",
      "in.sync.title": "Synchroniser les données brutes", "in.sync.help": "La maquette (GLB) reçoit les données du fichier choisi : les équipements par leur identifiant commun, les fils et câbles par leur tracé. Le GLB n'est pas modifié ; un aperçu précède l'application.",
      "in.sync.model": "Maquette (GLB)", "in.sync.source": "Données à intégrer (.s3d)", "in.sync.what": "À synchroniser",
      "in.sync.devices": "Équipements : repère, type, monté sur, bornes, fabricant", "in.sync.wires": "Fils et câbles : de / vers, couleur, section, longueur, goulottes",
      "in.sync.preview": "Aperçu", "in.sync.apply": "Appliquer", "in.sync.close": "Fermer", "in.sync.remove": "Retirer", "in.sync.sample": "Exemples",
      "in.sync.none": "Aucun fichier .s3d dans ce projet : déposez-le dans EtapX Manage (données brutes autres).",
      "in.sync.res.devices": "Équipements : {m} / {s} reliés", "in.sync.res.wires": "Fils : {m} / {s} reliés (repère {f}, écart médian {g})",
      "in.sync.res.wires.short": "fils : {m} / {s}", "in.sync.res.strips": "Borniers déduits des bornes : {t} par le repère, {a} par AssemblyId — {r}", "in.sync.res.strips.same": "mêmes regroupements de bornes", "in.sync.res.strips.diff": "regroupements différents, à vérifier", "in.sync.res.strips.codes": "Codes (repère ↔ AssemblyId) : {l}", "in.sync.res.by": "{i} par identifiant, {p} par tracé", "in.sync.res.onlySrc": "Absents de la maquette : {l}", "in.sync.res.colour": "{n} couleur(s) incohérente(s) à vérifier",
      "in.sync.applied": "Synchronisation appliquée : {n} objets enrichis.", "in.sync.done": "Synchronisations appliquées",
      "in.sync.data": "Données synchronisées", "in.sync.move": "Glisser pour déplacer la fenêtre · double-clic : la recentrer", "in.sync.src.model": "Données de la maquette (sans S3D)", "in.sync.complete": "Compléter avec les données de la maquette", "in.sync.complete.tip": "Les objets de la maquette absents du S3D sont créés quand même, avec leurs propres données (De / Vers, repère, type…), marqués « depuis la maquette ». Les règles restent les mêmes.", "in.sync.res.modelsrc": "Données lues dans la maquette elle-même : {d} équipement(s), {w} fil(s) — marqués « depuis la maquette »", "in.sync.res.onlyModel": "Absents du S3D : {d} équipement(s), {w} fil(s) de la maquette", "in.sync.res.incoherent": "Le S3D n'est pas cohérent avec la maquette : {d} équipement(s) et {w} fil(s) de la maquette n'y figurent pas. Exportez de nouveau le S3D complet depuis SEE, ou cochez « Compléter avec les données de la maquette ».", "in.sync.res.completed": "Complétés depuis la maquette : {d} équipement(s), {w} fil(s)", "in.sync.res.completed.short": "{n} complété(s) depuis la maquette", "in.sync.origin": "depuis la maquette", "in.sync.origin.tip": "Données lues dans la maquette (absent du S3D)", "in.sync.src.tip": "Fichier source (données brutes du projet)" },
    en: { "in.sync.btn": "Synchronise the raw data", "in.sync.tip": "Enrich a model of the project with its other raw data (SEE Electrical .s3d file)",
      "in.sync.title": "Synchronise the raw data", "in.sync.help": "The model (GLB) receives the data of the chosen file: the equipment by its common identifier, the wires and cables by their path. The GLB is not changed; a preview comes before applying.",
      "in.sync.model": "Model (GLB)", "in.sync.source": "Data to bring in (.s3d)", "in.sync.what": "To synchronise",
      "in.sync.devices": "Equipment: tag, type, mounted on, terminals, manufacturer", "in.sync.wires": "Wires and cables: from / to, colour, gauge, length, pathways",
      "in.sync.preview": "Preview", "in.sync.apply": "Apply", "in.sync.close": "Close", "in.sync.remove": "Remove", "in.sync.sample": "Examples",
      "in.sync.none": "No .s3d file in this project: put it in EtapX Manage (raw data other).",
      "in.sync.res.devices": "Equipment: {m} / {s} matched", "in.sync.res.wires": "Wires: {m} / {s} matched (frame {f}, median gap {g})",
      "in.sync.res.wires.short": "wires: {m} / {s}", "in.sync.res.strips": "Terminal strips deduced from the terminals: {t} by the tag, {a} by AssemblyId — {r}", "in.sync.res.strips.same": "same groups of terminals", "in.sync.res.strips.diff": "different groups, to check", "in.sync.res.strips.codes": "Codes (tag ↔ AssemblyId): {l}", "in.sync.res.by": "{i} by identifier, {p} by path", "in.sync.res.onlySrc": "Not in the model: {l}", "in.sync.res.colour": "{n} inconsistent colour(s) to check",
      "in.sync.applied": "Synchronisation applied: {n} objects enriched.", "in.sync.done": "Synchronisations applied",
      "in.sync.data": "Synchronised data", "in.sync.move": "Drag to move the window · double-click: centre it again", "in.sync.src.model": "Model data (no S3D)", "in.sync.complete": "Complete with the model's data", "in.sync.complete.tip": "The objects of the model missing from the S3D are created anyway, with their own data (From / To, tag, type…), marked \"from the model\". The rules stay the same.", "in.sync.res.modelsrc": "Data read in the model itself: {d} device(s), {w} wire(s) — marked \"from the model\"", "in.sync.res.onlyModel": "Missing from the S3D: {d} device(s), {w} wire(s) of the model", "in.sync.res.incoherent": "The S3D is not consistent with the model: {d} device(s) and {w} wire(s) of the model are not in it. Export the complete S3D again from SEE, or tick \"Complete with the model's data\".", "in.sync.res.completed": "Completed from the model: {d} device(s), {w} wire(s)", "in.sync.res.completed.short": "{n} completed from the model", "in.sync.origin": "from the model", "in.sync.origin.tip": "Data read in the model (missing from the S3D)", "in.sync.src.tip": "Source file (raw data of the project)" },
    de: { "in.sync.btn": "Rohdaten synchronisieren", "in.sync.tip": "Ein Modell des Projekts mit seinen anderen Rohdaten anreichern (SEE-Electrical-Datei .s3d)",
      "in.sync.title": "Rohdaten synchronisieren", "in.sync.help": "Das Modell (GLB) erhält die Daten der gewählten Datei: Betriebsmittel über ihre gemeinsame Kennung, Leitungen und Kabel über ihren Verlauf. Das GLB wird nicht geändert; vor dem Anwenden gibt es eine Vorschau.",
      "in.sync.model": "Modell (GLB)", "in.sync.source": "Einzubindende Daten (.s3d)", "in.sync.what": "Zu synchronisieren",
      "in.sync.devices": "Betriebsmittel: Kennzeichen, Typ, montiert auf, Klemmen, Hersteller", "in.sync.wires": "Leitungen und Kabel: von / nach, Farbe, Querschnitt, Länge, Kanäle",
      "in.sync.preview": "Vorschau", "in.sync.apply": "Anwenden", "in.sync.close": "Schließen", "in.sync.remove": "Entfernen", "in.sync.sample": "Beispiele",
      "in.sync.none": "Keine .s3d-Datei in diesem Projekt: in EtapX Manage ablegen (sonstige Rohdaten).",
      "in.sync.res.devices": "Betriebsmittel: {m} / {s} zugeordnet", "in.sync.res.wires": "Leitungen: {m} / {s} zugeordnet (Bezugssystem {f}, mittlerer Abstand {g})",
      "in.sync.res.wires.short": "Leitungen: {m} / {s}", "in.sync.res.strips": "Aus den Klemmen abgeleitete Klemmleisten: {t} über das Kennzeichen, {a} über AssemblyId — {r}", "in.sync.res.strips.same": "gleiche Klemmengruppen", "in.sync.res.strips.diff": "unterschiedliche Gruppen, zu prüfen", "in.sync.res.strips.codes": "Codes (Kennzeichen ↔ AssemblyId): {l}", "in.sync.res.by": "{i} über Kennung, {p} über Verlauf", "in.sync.res.onlySrc": "Nicht im Modell: {l}", "in.sync.res.colour": "{n} widersprüchliche Farbe(n) zu prüfen",
      "in.sync.applied": "Synchronisierung angewendet: {n} Objekte angereichert.", "in.sync.done": "Angewendete Synchronisierungen",
      "in.sync.data": "Synchronisierte Daten", "in.sync.move": "Ziehen, um das Fenster zu verschieben · Doppelklick: wieder zentrieren", "in.sync.src.model": "Modelldaten (ohne S3D)", "in.sync.complete": "Mit den Modelldaten ergänzen", "in.sync.complete.tip": "Die Objekte des Modells, die im S3D fehlen, werden trotzdem angelegt, mit ihren eigenen Daten (Von / Nach, Kennzeichen, Typ…), als „aus dem Modell“ markiert. Die Regeln bleiben gleich.", "in.sync.res.modelsrc": "Im Modell selbst gelesene Daten: {d} Betriebsmittel, {w} Leitung(en) — als „aus dem Modell“ markiert", "in.sync.res.onlyModel": "Fehlen im S3D: {d} Betriebsmittel, {w} Leitung(en) des Modells", "in.sync.res.incoherent": "Das S3D passt nicht zum Modell: {d} Betriebsmittel und {w} Leitung(en) des Modells fehlen darin. Exportieren Sie das vollständige S3D erneut aus SEE oder aktivieren Sie „Mit den Modelldaten ergänzen“.", "in.sync.res.completed": "Aus dem Modell ergänzt: {d} Betriebsmittel, {w} Leitung(en)", "in.sync.res.completed.short": "{n} aus dem Modell ergänzt", "in.sync.origin": "aus dem Modell", "in.sync.origin.tip": "Im Modell gelesene Daten (fehlt im S3D)", "in.sync.src.tip": "Quelldatei (Rohdaten des Projekts)" },
    es: { "in.sync.btn": "Sincronizar los datos brutos", "in.sync.tip": "Enriquecer una maqueta del proyecto con sus otros datos brutos (archivo .s3d de SEE Electrical)",
      "in.sync.title": "Sincronizar los datos brutos", "in.sync.help": "La maqueta (GLB) recibe los datos del archivo elegido: los equipos por su identificador común, los hilos y cables por su trazado. El GLB no se modifica; una vista previa precede a la aplicación.",
      "in.sync.model": "Maqueta (GLB)", "in.sync.source": "Datos a integrar (.s3d)", "in.sync.what": "A sincronizar",
      "in.sync.devices": "Equipos: referencia, tipo, montado en, bornes, fabricante", "in.sync.wires": "Hilos y cables: desde / hasta, color, sección, longitud, canaletas",
      "in.sync.preview": "Vista previa", "in.sync.apply": "Aplicar", "in.sync.close": "Cerrar", "in.sync.remove": "Quitar", "in.sync.sample": "Ejemplos",
      "in.sync.none": "Ningún archivo .s3d en este proyecto: depositelo en EtapX Manage (otros datos brutos).",
      "in.sync.res.devices": "Equipos: {m} / {s} vinculados", "in.sync.res.wires": "Hilos: {m} / {s} vinculados (referencia {f}, separación mediana {g})",
      "in.sync.res.wires.short": "hilos: {m} / {s}", "in.sync.res.strips": "Regletas deducidas de los bornes: {t} por la referencia, {a} por AssemblyId — {r}", "in.sync.res.strips.same": "mismos grupos de bornes", "in.sync.res.strips.diff": "grupos diferentes, a revisar", "in.sync.res.strips.codes": "Códigos (referencia ↔ AssemblyId): {l}", "in.sync.res.by": "{i} por identificador, {p} por trazado", "in.sync.res.onlySrc": "Ausentes de la maqueta: {l}", "in.sync.res.colour": "{n} color(es) incoherente(s) a revisar",
      "in.sync.applied": "Sincronización aplicada: {n} objetos enriquecidos.", "in.sync.done": "Sincronizaciones aplicadas",
      "in.sync.data": "Datos sincronizados", "in.sync.move": "Arrastrar para mover la ventana · doble clic: volver a centrarla", "in.sync.src.model": "Datos de la maqueta (sin S3D)", "in.sync.complete": "Completar con los datos de la maqueta", "in.sync.complete.tip": "Los objetos de la maqueta ausentes del S3D se crean igualmente, con sus propios datos (Origen / Destino, marca, tipo…), marcados «desde la maqueta». Las reglas son las mismas.", "in.sync.res.modelsrc": "Datos leídos en la propia maqueta: {d} equipo(s), {w} hilo(s) — marcados «desde la maqueta»", "in.sync.res.onlyModel": "Ausentes del S3D: {d} equipo(s), {w} hilo(s) de la maqueta", "in.sync.res.incoherent": "El S3D no es coherente con la maqueta: {d} equipo(s) y {w} hilo(s) de la maqueta no figuran en él. Exporte de nuevo el S3D completo desde SEE o marque «Completar con los datos de la maqueta».", "in.sync.res.completed": "Completados desde la maqueta: {d} equipo(s), {w} hilo(s)", "in.sync.res.completed.short": "{n} completado(s) desde la maqueta", "in.sync.origin": "desde la maqueta", "in.sync.origin.tip": "Datos leídos en la maqueta (ausente del S3D)", "in.sync.src.tip": "Archivo de origen (datos brutos del proyecto)" },
    it: { "in.sync.btn": "Sincronizza i dati grezzi", "in.sync.tip": "Arricchire un modello del progetto con gli altri dati grezzi (file .s3d di SEE Electrical)",
      "in.sync.title": "Sincronizza i dati grezzi", "in.sync.help": "Il modello (GLB) riceve i dati del file scelto: le apparecchiature tramite il loro identificativo comune, fili e cavi tramite il loro percorso. Il GLB non viene modificato; un'anteprima precede l'applicazione.",
      "in.sync.model": "Modello (GLB)", "in.sync.source": "Dati da integrare (.s3d)", "in.sync.what": "Da sincronizzare",
      "in.sync.devices": "Apparecchiature: sigla, tipo, montato su, morsetti, costruttore", "in.sync.wires": "Fili e cavi: da / a, colore, sezione, lunghezza, canaline",
      "in.sync.preview": "Anteprima", "in.sync.apply": "Applica", "in.sync.close": "Chiudi", "in.sync.remove": "Rimuovi", "in.sync.sample": "Esempi",
      "in.sync.none": "Nessun file .s3d in questo progetto: caricalo in EtapX Manage (altri dati grezzi).",
      "in.sync.res.devices": "Apparecchiature: {m} / {s} collegate", "in.sync.res.wires": "Fili: {m} / {s} collegati (riferimento {f}, scarto mediano {g})",
      "in.sync.res.wires.short": "fili: {m} / {s}", "in.sync.res.strips": "Morsettiere dedotte dai morsetti: {t} dalla sigla, {a} da AssemblyId — {r}", "in.sync.res.strips.same": "stessi gruppi di morsetti", "in.sync.res.strips.diff": "gruppi diversi, da verificare", "in.sync.res.strips.codes": "Codici (sigla ↔ AssemblyId): {l}", "in.sync.res.by": "{i} tramite identificativo, {p} tramite percorso", "in.sync.res.onlySrc": "Assenti dal modello: {l}", "in.sync.res.colour": "{n} colore/i incoerente/i da verificare",
      "in.sync.applied": "Sincronizzazione applicata: {n} oggetti arricchiti.", "in.sync.done": "Sincronizzazioni applicate",
      "in.sync.data": "Dati sincronizzati", "in.sync.move": "Trascinare per spostare la finestra · doppio clic: ricentrarla", "in.sync.src.model": "Dati del modello (senza S3D)", "in.sync.complete": "Completare con i dati del modello", "in.sync.complete.tip": "Gli oggetti del modello assenti dall'S3D vengono creati comunque, con i propri dati (Origine / Destinazione, sigla, tipo…), contrassegnati «dal modello». Le regole restano le stesse.", "in.sync.res.modelsrc": "Dati letti nel modello stesso: {d} apparecchiatura/e, {w} filo/i — contrassegnati «dal modello»", "in.sync.res.onlyModel": "Assenti dall'S3D: {d} apparecchiatura/e, {w} filo/i del modello", "in.sync.res.incoherent": "L'S3D non è coerente con il modello: {d} apparecchiatura/e e {w} filo/i del modello non vi figurano. Esportare di nuovo l'S3D completo da SEE, oppure selezionare «Completare con i dati del modello».", "in.sync.res.completed": "Completati dal modello: {d} apparecchiatura/e, {w} filo/i", "in.sync.res.completed.short": "{n} completato/i dal modello", "in.sync.origin": "dal modello", "in.sync.origin.tip": "Dati letti nel modello (assente dall'S3D)", "in.sync.src.tip": "File sorgente (dati grezzi del progetto)" },
    ja: { "in.sync.btn": "生データを同期", "in.sync.tip": "プロジェクトのモデルを他の生データ（SEE Electrical の .s3d ファイル）で補完します",
      "in.sync.title": "生データを同期", "in.sync.help": "モデル（GLB）が選択したファイルのデータを受け取ります。機器は共通 ID で、電線とケーブルは経路で対応付けます。GLB は変更されません。適用前にプレビューします。",
      "in.sync.model": "モデル（GLB）", "in.sync.source": "取り込むデータ（.s3d）", "in.sync.what": "同期する内容",
      "in.sync.devices": "機器：記号、種類、取付先、端子、メーカー", "in.sync.wires": "電線・ケーブル：接続元 / 接続先、色、断面積、長さ、配線ダクト",
      "in.sync.preview": "プレビュー", "in.sync.apply": "適用", "in.sync.close": "閉じる", "in.sync.remove": "解除", "in.sync.sample": "例",
      "in.sync.none": "このプロジェクトに .s3d ファイルがありません。EtapX Manage（その他の生データ）に追加してください。",
      "in.sync.res.devices": "機器：{m} / {s} 件を対応付け", "in.sync.res.wires": "電線：{m} / {s} 件を対応付け（座標系 {f}、中央値の差 {g}）",
      "in.sync.res.wires.short": "電線：{m} / {s}", "in.sync.res.strips": "端子から推定した端子台：記号で {t} 件、AssemblyId で {a} 件 — {r}", "in.sync.res.strips.same": "端子のまとまりは同じ", "in.sync.res.strips.diff": "まとまりが異なります（要確認）", "in.sync.res.strips.codes": "コード（記号 ↔ AssemblyId）：{l}", "in.sync.res.by": "ID で {i} 件、経路で {p} 件", "in.sync.res.onlySrc": "モデルにないもの：{l}", "in.sync.res.colour": "色の不一致 {n} 件（要確認）",
      "in.sync.applied": "同期を適用しました：{n} 個のオブジェクトを補完。", "in.sync.done": "適用済みの同期",
      "in.sync.data": "同期データ", "in.sync.move": "ドラッグでウィンドウを移動 · ダブルクリック：中央に戻す", "in.sync.src.model": "モデルのデータ（S3D なし）", "in.sync.complete": "モデルのデータで補完", "in.sync.complete.tip": "S3D にないモデルのオブジェクトも、自身のデータ（始点 / 終点、記号、種類…）で作成し、「モデルから」と表示します。ルールは同じです。", "in.sync.res.modelsrc": "モデル自体から読み取ったデータ：機器 {d} 件、電線 {w} 本 —「モデルから」と表示", "in.sync.res.onlyModel": "S3D にないもの：モデルの機器 {d} 件、電線 {w} 本", "in.sync.res.incoherent": "S3D がモデルと一致していません：モデルの機器 {d} 件と電線 {w} 本が含まれていません。SEE から完全な S3D を再エクスポートするか、「モデルのデータで補完」をオンにしてください。", "in.sync.res.completed": "モデルから補完：機器 {d} 件、電線 {w} 本", "in.sync.res.completed.short": "モデルから補完 {n} 件", "in.sync.origin": "モデルから", "in.sync.origin.tip": "モデルから読み取ったデータ（S3D にない）", "in.sync.src.tip": "元ファイル（プロジェクトの生データ）" },
    zh: { "in.sync.btn": "同步原始数据", "in.sync.tip": "用项目的其他原始数据（SEE Electrical 的 .s3d 文件）丰富项目模型",
      "in.sync.title": "同步原始数据", "in.sync.help": "模型（GLB）接收所选文件的数据：设备按共同标识符对应，导线和电缆按走线对应。GLB 不会被修改；应用前先预览。",
      "in.sync.model": "模型（GLB）", "in.sync.source": "要整合的数据（.s3d）", "in.sync.what": "同步内容",
      "in.sync.devices": "设备：标识、类型、安装于、端子、制造商", "in.sync.wires": "导线和电缆：起点 / 终点、颜色、截面、长度、线槽",
      "in.sync.preview": "预览", "in.sync.apply": "应用", "in.sync.close": "关闭", "in.sync.remove": "移除", "in.sync.sample": "示例",
      "in.sync.none": "此项目中没有 .s3d 文件：请在 EtapX Manage（其他原始数据）中添加。",
      "in.sync.res.devices": "设备：已对应 {m} / {s}", "in.sync.res.wires": "导线：已对应 {m} / {s}（坐标系 {f}，中位偏差 {g}）",
      "in.sync.res.wires.short": "导线：{m} / {s}", "in.sync.res.strips": "由端子推断的端子排：按标识 {t} 个，按 AssemblyId {a} 个 — {r}", "in.sync.res.strips.same": "端子分组相同", "in.sync.res.strips.diff": "分组不同，需检查", "in.sync.res.strips.codes": "代码（标识 ↔ AssemblyId）：{l}", "in.sync.res.by": "按标识符 {i} 条，按走线 {p} 条", "in.sync.res.onlySrc": "模型中没有：{l}", "in.sync.res.colour": "{n} 处颜色不一致，需检查",
      "in.sync.applied": "已应用同步：丰富了 {n} 个对象。", "in.sync.done": "已应用的同步",
      "in.sync.data": "同步数据", "in.sync.move": "拖动以移动窗口 · 双击：重新居中", "in.sync.src.model": "模型数据（无 S3D）", "in.sync.complete": "用模型数据补全", "in.sync.complete.tip": "S3D 中缺少的模型对象仍会创建，使用其自身数据（起点 / 终点、标识、类型…），并标记为“来自模型”。规则保持不变。", "in.sync.res.modelsrc": "从模型本身读取的数据：{d} 个设备，{w} 根导线 — 标记为“来自模型”", "in.sync.res.onlyModel": "S3D 中缺少：模型的 {d} 个设备，{w} 根导线", "in.sync.res.incoherent": "S3D 与模型不一致：模型中有 {d} 个设备和 {w} 根导线不在其中。请从 SEE 重新导出完整的 S3D，或勾选“用模型数据补全”。", "in.sync.res.completed": "从模型补全：{d} 个设备，{w} 根导线", "in.sync.res.completed.short": "{n} 个从模型补全", "in.sync.origin": "来自模型", "in.sync.origin.tip": "从模型读取的数据（S3D 中缺少）", "in.sync.src.tip": "源文件（项目原始数据）" } };
  for (const [lang, v] of Object.entries({"fr": {"in.id.objs.done": "{n} objet(s) validé(s) sur la maquette."}, "en": {"in.id.objs.done": "{n} object(s) validated on the model."}, "de": {"in.id.objs.done": "{n} Objekt(e) am Modell validiert."}, "es": {"in.id.objs.done": "{n} objeto(s) validado(s) en la maqueta."}, "it": {"in.id.objs.done": "{n} oggetto/i convalidato/i sul modello."}, "ja": {"in.id.objs.done": "モデル上でオブジェクト {n} 件を検証しました。"}, "zh": {"in.id.objs.done": "已在模型上验证 {n} 个对象。"}})) if (TXT_SYNC[lang]) Object.assign(TXT_SYNC[lang], v);
  for (const [lang, v] of Object.entries({"fr": {"in.id.objs": "{n} objet(s) classifié(s) par les règles (Électrique, Électromécanique, Mécanique, Accessoires) : validés sur la maquette en même temps — l'explorateur les montre ensuite"}, "en": {"in.id.objs": "{n} object(s) classified by the rules (Electrical, Electromechanical, Mechanical, Accessories): validated on the model at the same time — the explorer then shows them"}, "de": {"in.id.objs": "{n} von den Regeln klassifizierte(s) Objekt(e) (Elektrisch, Elektromechanisch, Mechanisch, Zubehör): gleichzeitig am Modell validiert — der Explorer zeigt sie dann"}, "es": {"in.id.objs": "{n} objeto(s) clasificado(s) por las reglas (Eléctrico, Electromecánico, Mecánico, Accesorios): validados en la maqueta al mismo tiempo — el explorador los muestra después"}, "it": {"in.id.objs": "{n} oggetto/i classificato/i dalle regole (Elettrico, Elettromeccanico, Meccanico, Accessori): convalidati sul modello contemporaneamente — l'esploratore li mostra poi"}, "ja": {"in.id.objs": "ルールで分類されたオブジェクト {n} 件（電気、電気機械、機械、付属品）：同時にモデル上で検証 — その後エクスプローラーに表示"}, "zh": {"in.id.objs": "按规则分类的 {n} 个对象（电气、机电、机械、附件）：同时在模型上验证 — 之后浏览器显示它们"}})) if (TXT_SYNC[lang]) Object.assign(TXT_SYNC[lang], v);
  for (const [lang, v] of Object.entries({"fr": {"in.why.unclassified": "Maquette non classifiée : lancez « Par règles » pour classer ses objets", "in.id.reset": "Réinitialiser", "in.id.reset.tip": "Repartir de zéro : effacer la classification de cette maquette (objets validés, fonctions / localisations créées depuis la scène, codes choisis) — impossible si la maquette est en release", "in.id.reset.title": "Réinitialiser la maquette « {m} »", "in.id.reset.body": "La maquette redevient comme si aucune règle ne lui avait été appliquée : les classes validées de ses objets, les fonctions et localisations créées depuis sa scène 3D (celles qu'un appareil ou un folio utilise sont conservées) et les codes choisis lors des identifications précédentes sont effacés. Relancez ensuite « Par règles ».", "in.id.reset.sync": "Réinitialiser aussi ses synchronisations (données S3D / maquette) pour repartir de zéro", "in.id.reset.ok": "Réinitialiser", "in.why.reset": "Maquette réinitialisée : non classifiée tant que « Par règles » n'a pas été relancé", "in.id.reset.done": "Maquette réinitialisée : {o} objet(s) validé(s) effacé(s), {d} fonction(s) / localisation(s) supprimée(s), {k} conservée(s) (utilisées), {s} synchronisation(s) retirée(s)."}, "en": {"in.why.unclassified": "Model not classified: run “By rules” to classify its objects", "in.id.reset": "Reset", "in.id.reset.tip": "Start from scratch: clear this model's classification (validated objects, functions / locations created from the scene, chosen codes) — not possible while the model is released", "in.id.reset.title": "Reset the model “{m}”", "in.id.reset.body": "The model goes back to as if no rule had been applied to it: the validated classes of its objects, the functions and locations created from its 3D scene (those a device or a folio uses are kept) and the codes chosen in earlier identifications are cleared. Then run “By rules” again.", "in.id.reset.sync": "Also reset its synchronisations (S3D / model data) to start from scratch", "in.id.reset.ok": "Reset", "in.why.reset": "Model reset: unclassified until “By rules” is run again", "in.id.reset.done": "Model reset: {o} validated object(s) cleared, {d} function(s) / location(s) deleted, {k} kept (in use), {s} synchronisation(s) removed."}, "de": {"in.why.unclassified": "Modell nicht klassifiziert: „Nach Regeln“ ausführen, um seine Objekte zu klassifizieren", "in.id.reset": "Zurücksetzen", "in.id.reset.tip": "Neu beginnen: die Klassifizierung dieses Modells löschen (validierte Objekte, aus der Szene erstellte Funktionen / Orte, gewählte Codes) — nicht möglich, solange das Modell freigegeben ist", "in.id.reset.title": "Modell „{m}“ zurücksetzen", "in.id.reset.body": "Das Modell wird so, als wäre keine Regel angewendet worden: die validierten Klassen seiner Objekte, die aus seiner 3D-Szene erstellten Funktionen und Orte (die von einem Gerät oder Blatt verwendeten bleiben erhalten) und die in früheren Identifizierungen gewählten Codes werden gelöscht. Danach „Nach Regeln“ erneut ausführen.", "in.id.reset.sync": "Auch seine Synchronisierungen (S3D- / Modelldaten) zurücksetzen, um bei null zu beginnen", "in.id.reset.ok": "Zurücksetzen", "in.why.reset": "Modell zurückgesetzt: nicht klassifiziert, bis „Nach Regeln“ erneut ausgeführt wird", "in.id.reset.done": "Modell zurückgesetzt: {o} validierte(s) Objekt(e) gelöscht, {d} Funktion(en) / Ort(e) gelöscht, {k} behalten (verwendet), {s} Synchronisierung(en) entfernt."}, "es": {"in.why.unclassified": "Maqueta sin clasificar: ejecute «Por reglas» para clasificar sus objetos", "in.id.reset": "Reiniciar", "in.id.reset.tip": "Empezar de cero: borrar la clasificación de esta maqueta (objetos validados, funciones / ubicaciones creadas desde la escena, códigos elegidos) — imposible si la maqueta está liberada", "in.id.reset.title": "Reiniciar la maqueta «{m}»", "in.id.reset.body": "La maqueta vuelve a quedar como si no se le hubiera aplicado ninguna regla: se borran las clases validadas de sus objetos, las funciones y ubicaciones creadas desde su escena 3D (se conservan las que usa un aparato o un folio) y los códigos elegidos en identificaciones anteriores. Después, vuelva a ejecutar «Por reglas».", "in.id.reset.sync": "Reiniciar también sus sincronizaciones (datos S3D / maqueta) para empezar de cero", "in.id.reset.ok": "Reiniciar", "in.why.reset": "Maqueta reiniciada: sin clasificar hasta volver a ejecutar «Por reglas»", "in.id.reset.done": "Maqueta reiniciada: {o} objeto(s) validado(s) borrado(s), {d} función(es) / ubicación(es) eliminada(s), {k} conservada(s) (en uso), {s} sincronización(es) retirada(s)."}, "it": {"in.why.unclassified": "Modello non classificato: eseguire «Per regole» per classificarne gli oggetti", "in.id.reset": "Reimposta", "in.id.reset.tip": "Ripartire da zero: cancellare la classificazione di questo modello (oggetti convalidati, funzioni / ubicazioni create dalla scena, codici scelti) — impossibile se il modello è rilasciato", "in.id.reset.title": "Reimposta il modello «{m}»", "in.id.reset.body": "Il modello torna come se nessuna regola gli fosse stata applicata: vengono cancellate le classi convalidate dei suoi oggetti, le funzioni e le ubicazioni create dalla sua scena 3D (quelle usate da un apparecchio o da un foglio sono mantenute) e i codici scelti nelle identificazioni precedenti. Poi rieseguire «Per regole».", "in.id.reset.sync": "Reimpostare anche le sue sincronizzazioni (dati S3D / modello) per ripartire da zero", "in.id.reset.ok": "Reimposta", "in.why.reset": "Modello reimpostato: non classificato finché «Per regole» non viene rieseguito", "in.id.reset.done": "Modello reimpostato: {o} oggetto/i convalidato/i cancellato/i, {d} funzione/i / ubicazione/i eliminata/e, {k} mantenuta/e (in uso), {s} sincronizzazione/i rimossa/e."}, "ja": {"in.why.unclassified": "モデルは未分類：オブジェクトを分類するには「ルールで」を実行してください", "in.id.reset": "リセット", "in.id.reset.tip": "最初からやり直す：このモデルの分類（検証済みオブジェクト、シーンから作成された機能／場所、選択したコード）を消去 — モデルがリリース済みの場合は不可", "in.id.reset.title": "モデル「{m}」をリセット", "in.id.reset.body": "モデルはルールが適用されていない状態に戻ります：オブジェクトの検証済みクラス、3D シーンから作成された機能と場所（機器やフォリオが使用しているものは保持）、以前の識別で選択したコードが消去されます。その後「ルールで」を再実行してください。", "in.id.reset.sync": "同期（S3D／モデルのデータ）もリセットして最初からやり直す", "in.id.reset.ok": "リセット", "in.why.reset": "モデルはリセット済み：「ルールで」を再実行するまで未分類", "in.id.reset.done": "モデルをリセットしました：検証済みオブジェクト {o} 件を消去、機能／場所 {d} 件を削除、{k} 件を保持（使用中）、同期 {s} 件を解除。"}, "zh": {"in.why.unclassified": "模型未分类：运行“按规则”以对其对象分类", "in.id.reset": "重置", "in.id.reset.tip": "从头开始：清除此模型的分类（已验证对象、从场景创建的功能／位置、所选代码）— 模型已发布时不可用", "in.id.reset.title": "重置模型“{m}”", "in.id.reset.body": "模型恢复为未应用任何规则的状态：清除其对象的已验证类别、从其 3D 场景创建的功能和位置（设备或图纸使用的会保留）以及之前识别中选择的代码。然后重新运行“按规则”。", "in.id.reset.sync": "同时重置其同步（S3D／模型数据），从头开始", "in.id.reset.ok": "重置", "in.why.reset": "模型已重置：重新运行“按规则”之前未分类", "in.id.reset.done": "模型已重置：清除 {o} 个已验证对象，删除 {d} 个功能／位置，保留 {k} 个（使用中），移除 {s} 个同步。"}})) if (TXT_SYNC[lang]) Object.assign(TXT_SYNC[lang], v);
  for (const [lang, v] of Object.entries({"fr": {"in.acc.sub": "Accessoire"}, "en": {"in.acc.sub": "Accessory"}, "de": {"in.acc.sub": "Zubehör"}, "es": {"in.acc.sub": "Accesorio"}, "it": {"in.acc.sub": "Accessorio"}, "ja": {"in.acc.sub": "アクセサリ"}, "zh": {"in.acc.sub": "附件"}})) if (TXT_SYNC[lang]) Object.assign(TXT_SYNC[lang], v);
  // the 3D object in the model (EtapX Model, user request 2026-12-11)
  for (const [lang, v] of Object.entries({"fr": {"in.mdl.via": "Objet du modèle", "in.mdl.title": "Dans le modèle", "in.mdl.loading": "Lecture du modèle…", "in.mdl.none": "Pas dans le modèle : objet non validé (« Par règles » / « Identifier ») ou maquette réinitialisée.", "in.mdl.kind": "Type", "in.mdl.origin": "Projet d'origine", "in.mdl.hist": "Historique", "in.mdl.hist.n": "{n} changement(s), dernier le {d}", "in.mdl.r.part_of": "Fait partie de", "in.mdl.r.located_in": "Situé dans", "in.mdl.r.mounted_on": "Monté sur", "in.mdl.r.connects": "Relie", "in.mdl.ri.part_of": "Comprend", "in.mdl.ri.located_in": "Contient", "in.mdl.ri.mounted_on": "Supporte", "in.mdl.ri.connects": "Relié par", "in.mdl.tip": "Ce que le modèle (EtapX Model) dit de cet objet : ses relations aux fonctions, localisations et autres objets"}, "en": {"in.mdl.via": "Object of the model", "in.mdl.title": "In the model", "in.mdl.loading": "Reading the model…", "in.mdl.none": "Not in the model: object not validated (“By rules” / “Identify”) or mock-up reset.", "in.mdl.kind": "Type", "in.mdl.origin": "Project of origin", "in.mdl.hist": "History", "in.mdl.hist.n": "{n} change(s), last on {d}", "in.mdl.r.part_of": "Part of", "in.mdl.r.located_in": "Located in", "in.mdl.r.mounted_on": "Mounted on", "in.mdl.r.connects": "Connects", "in.mdl.ri.part_of": "Includes", "in.mdl.ri.located_in": "Contains", "in.mdl.ri.mounted_on": "Carries", "in.mdl.ri.connects": "Connected by", "in.mdl.tip": "What the model (EtapX Model) says of this object: its relations to functions, locations and other objects"}, "de": {"in.mdl.via": "Objekt des Modells", "in.mdl.title": "Im Modell", "in.mdl.loading": "Modell wird gelesen…", "in.mdl.none": "Nicht im Modell: Objekt nicht validiert („Nach Regeln“ / „Identifizieren“) oder Modell zurückgesetzt.", "in.mdl.kind": "Typ", "in.mdl.origin": "Ursprungsprojekt", "in.mdl.hist": "Verlauf", "in.mdl.hist.n": "{n} Änderung(en), zuletzt am {d}", "in.mdl.r.part_of": "Teil von", "in.mdl.r.located_in": "Befindet sich in", "in.mdl.r.mounted_on": "Montiert auf", "in.mdl.r.connects": "Verbindet", "in.mdl.ri.part_of": "Umfasst", "in.mdl.ri.located_in": "Enthält", "in.mdl.ri.mounted_on": "Trägt", "in.mdl.ri.connects": "Verbunden durch", "in.mdl.tip": "Was das Modell (EtapX Model) über dieses Objekt sagt: seine Beziehungen zu Funktionen, Orten und anderen Objekten"}, "es": {"in.mdl.via": "Objeto del modelo", "in.mdl.title": "En el modelo", "in.mdl.loading": "Leyendo el modelo…", "in.mdl.none": "No está en el modelo: objeto no validado («Por reglas» / «Identificar») o maqueta reiniciada.", "in.mdl.kind": "Tipo", "in.mdl.origin": "Proyecto de origen", "in.mdl.hist": "Historial", "in.mdl.hist.n": "{n} cambio(s), el último el {d}", "in.mdl.r.part_of": "Forma parte de", "in.mdl.r.located_in": "Situado en", "in.mdl.r.mounted_on": "Montado en", "in.mdl.r.connects": "Conecta", "in.mdl.ri.part_of": "Incluye", "in.mdl.ri.located_in": "Contiene", "in.mdl.ri.mounted_on": "Soporta", "in.mdl.ri.connects": "Conectado por", "in.mdl.tip": "Lo que el modelo (EtapX Model) dice de este objeto: sus relaciones con funciones, ubicaciones y otros objetos"}, "it": {"in.mdl.via": "Oggetto del modello", "in.mdl.title": "Nel modello", "in.mdl.loading": "Lettura del modello…", "in.mdl.none": "Non nel modello: oggetto non validato («Per regole» / «Identifica») o modello reimpostato.", "in.mdl.kind": "Tipo", "in.mdl.origin": "Progetto di origine", "in.mdl.hist": "Cronologia", "in.mdl.hist.n": "{n} modifica/e, l'ultima il {d}", "in.mdl.r.part_of": "Fa parte di", "in.mdl.r.located_in": "Situato in", "in.mdl.r.mounted_on": "Montato su", "in.mdl.r.connects": "Collega", "in.mdl.ri.part_of": "Comprende", "in.mdl.ri.located_in": "Contiene", "in.mdl.ri.mounted_on": "Supporta", "in.mdl.ri.connects": "Collegato da", "in.mdl.tip": "Ciò che il modello (EtapX Model) dice di questo oggetto: le sue relazioni con funzioni, ubicazioni e altri oggetti"}, "ja": {"in.mdl.via": "モデルのオブジェクト", "in.mdl.title": "モデル内", "in.mdl.loading": "モデルを読み込み中…", "in.mdl.none": "モデルにありません：未検証のオブジェクト（「ルールで」/「識別」）またはリセットされたモックアップ。", "in.mdl.kind": "種類", "in.mdl.origin": "元のプロジェクト", "in.mdl.hist": "履歴", "in.mdl.hist.n": "{n} 件の変更、最終 {d}", "in.mdl.r.part_of": "所属", "in.mdl.r.located_in": "設置場所", "in.mdl.r.mounted_on": "取付先", "in.mdl.r.connects": "接続", "in.mdl.ri.part_of": "含む", "in.mdl.ri.located_in": "収容", "in.mdl.ri.mounted_on": "支持", "in.mdl.ri.connects": "接続元", "in.mdl.tip": "モデル（EtapX Model）がこのオブジェクトについて示す内容：機能、ロケーション、他のオブジェクトとの関係"}, "zh": {"in.mdl.via": "模型对象", "in.mdl.title": "模型中", "in.mdl.loading": "正在读取模型…", "in.mdl.none": "不在模型中：对象未验证（“按规则”/“识别”）或样机已重置。", "in.mdl.kind": "类型", "in.mdl.origin": "来源项目", "in.mdl.hist": "历史", "in.mdl.hist.n": "{n} 次更改，最近一次 {d}", "in.mdl.r.part_of": "属于", "in.mdl.r.located_in": "位于", "in.mdl.r.mounted_on": "安装于", "in.mdl.r.connects": "连接", "in.mdl.ri.part_of": "包含", "in.mdl.ri.located_in": "容纳", "in.mdl.ri.mounted_on": "承载", "in.mdl.ri.connects": "连接自", "in.mdl.tip": "模型（EtapX Model）对此对象的描述：其与功能、位置及其他对象的关系"}})) if (TXT_SYNC[lang]) Object.assign(TXT_SYNC[lang], v);
  for (const [lang, v] of Object.entries({"fr": {"in.why.route": "Chemin théorique {s}", "in.route.n": "{n} segments", "in.route.tip": "Chemin théorique {s} : {n} segments — cliquer pour les sélectionner ensemble", "in.sync.res.routes": "{n} segment(s) de chemin théorique dans la maquette, soit {p} chemin(s) théorique(s) — absents du S3D par nature ; cochez « Compléter avec les données de la maquette » pour les créer", "in.sync.res.routes.done": "Chemins théoriques créés depuis la maquette : {p} chemin(s) de {n} segment(s), nommés RP1, RP2…"}, "en": {"in.why.route": "Theoretical path {s}", "in.route.n": "{n} segments", "in.route.tip": "Theoretical path {s}: {n} segments — click to select them together", "in.sync.res.routes": "{n} theoretical path segment(s) in the model, i.e. {p} path(s) — absent from the S3D by nature; tick \"Complete with the model's data\" to create them", "in.sync.res.routes.done": "Theoretical paths created from the model: {p} path(s) of {n} segment(s), named RP1, RP2…"}, "de": {"in.why.route": "Theoretischer Pfad {s}", "in.route.n": "{n} Segmente", "in.route.tip": "Theoretischer Pfad {s}: {n} Segmente — klicken, um sie gemeinsam auszuwählen", "in.sync.res.routes": "{n} Segment(e) theoretischer Pfade im Modell, also {p} Pfad(e) — naturgemäß nicht im S3D; „Mit den Modelldaten ergänzen“ ankreuzen, um sie anzulegen", "in.sync.res.routes.done": "Theoretische Pfade aus dem Modell angelegt: {p} Pfad(e) aus {n} Segment(en), benannt RP1, RP2…"}, "es": {"in.why.route": "Recorrido teórico {s}", "in.route.n": "{n} segmentos", "in.route.tip": "Recorrido teórico {s}: {n} segmentos — haga clic para seleccionarlos juntos", "in.sync.res.routes": "{n} segmento(s) de recorrido teórico en la maqueta, es decir {p} recorrido(s) — ausentes del S3D por naturaleza; marque «Completar con los datos de la maqueta» para crearlos", "in.sync.res.routes.done": "Recorridos teóricos creados desde la maqueta: {p} recorrido(s) de {n} segmento(s), llamados RP1, RP2…"}, "it": {"in.why.route": "Percorso teorico {s}", "in.route.n": "{n} segmenti", "in.route.tip": "Percorso teorico {s}: {n} segmenti — clic per selezionarli insieme", "in.sync.res.routes": "{n} segmento/i di percorso teorico nel modello, ovvero {p} percorso/i — assenti dal S3D per natura; spuntare «Completa con i dati del modello» per crearli", "in.sync.res.routes.done": "Percorsi teorici creati dal modello: {p} percorso/i di {n} segmento/i, denominati RP1, RP2…"}, "ja": {"in.why.route": "理論経路 {s}", "in.route.n": "{n} セグメント", "in.route.tip": "理論経路 {s}：{n} セグメント — クリックでまとめて選択", "in.sync.res.routes": "モデル内の理論経路セグメント {n} 個（経路 {p} 本）— 性質上 S3D には含まれません。作成するには「モデルのデータで補完」をオンにしてください", "in.sync.res.routes.done": "モデルから理論経路を作成：経路 {p} 本（セグメント {n} 個）、名前は RP1、RP2…"}, "zh": {"in.why.route": "理论路径 {s}", "in.route.n": "{n} 段", "in.route.tip": "理论路径 {s}：{n} 段 — 点击一起选择", "in.sync.res.routes": "模型中有 {n} 段理论路径，即 {p} 条路径 — 按其性质不在 S3D 中；勾选“用模型数据补全”以创建它们", "in.sync.res.routes.done": "已从模型创建理论路径：{p} 条路径，共 {n} 段，命名为 RP1、RP2…"}})) if (TXT_SYNC[lang]) Object.assign(TXT_SYNC[lang], v);
  for (const [lang, [d, k]] of Object.entries({"fr": ["Électromécanique", "Appareils électromécaniques"], "en": ["Electromechanical", "Electromechanical devices"], "de": ["Elektromechanik", "Elektromechanische Geräte"], "es": ["Electromecánica", "Aparatos electromecánicos"], "it": ["Elettromeccanica", "Apparecchi elettromeccanici"], "ja": ["電気機械", "電気機械機器"], "zh": ["机电", "机电设备"]})) if (TXT_SYNC[lang]) Object.assign(TXT_SYNC[lang], { "in.dom.em": d, "in.cat.electromech": k });
  for (const [lang, lbl] of Object.entries(SYNC_F)) SYNC_FK.forEach((k, i) => { TXT_SYNC[lang][`in.sync.f.${k}`] = lbl[i]; });
  if (typeof I18N !== "undefined") {
    for (const [lang, keys] of Object.entries(TXT)) if (I18N[lang]) Object.assign(I18N[lang], keys, TXT_PROJ[lang], TXT_NAV[lang], TXT_AV[lang], TXT_OV[lang], TXT_LOC[lang], TXT_ENDS[lang], TXT_LOOK[lang], TXT_ID[lang], TXT_CLS[lang], TXT_MG[lang], TXT_SYNC[lang]);
  }

  // ---- the view, next to the other module views ------------------------------------------
  const view = document.createElement("section");
  view.id = "insight-view";
  view.hidden = true;
  const anchor = document.getElementById("warehouse-view") || document.getElementById("catalog-view");
  if (anchor) anchor.after(view); else document.body.appendChild(view);
  view.innerHTML = `
    <div class="in-tree-float" id="in-tree-float" hidden></div>
    <aside class="in-leftcol" id="in-leftcol" hidden></aside>
    <div class="in-colsplit" data-col="l" role="separator" aria-orientation="vertical"></div>
    <div class="in-colsplit" data-col="r" role="separator" aria-orientation="vertical"></div>
    <div class="in-stage" id="in-stage">
      <canvas id="in-canvas" tabindex="0"></canvas>
      <div class="in-mosaic" id="in-mosaic" hidden></div>
      <div class="in-ends" id="in-ends" hidden>
        <div class="in-ends-bar"><strong id="in-ends-title"></strong><button type="button" id="in-ends-swap">⇄</button><button type="button" id="in-ends-close">×</button></div>
        <div class="in-end" data-end="0"><div class="in-end-head"><b class="in-end-tag a"></b><span class="in-end-near"></span><button type="button" class="in-end-pick">📍</button></div><div class="in-end-body"><div class="in-ins"><svg class="in-ins-arrow" viewBox="0 0 120 120" aria-hidden="true"><path d="M6 60 H44" /><path d="M34 50 L46 60 L34 70" /></svg><b class="in-ins-depth"></b></div><span class="in-ins-txt"></span></div></div>
        <div class="in-end" data-end="1"><div class="in-end-head"><b class="in-end-tag b"></b><span class="in-end-near"></span><button type="button" class="in-end-pick">📍</button></div><div class="in-end-body"><div class="in-ins"><svg class="in-ins-arrow" viewBox="0 0 120 120" aria-hidden="true"><path d="M6 60 H44" /><path d="M34 50 L46 60 L34 70" /></svg><b class="in-ins-depth"></b></div><span class="in-ins-txt"></span></div></div>
      </div>
      <div class="in-faces" id="in-faces" role="toolbar"></div>
      <div class="in-tools">
        <div class="in-seg" role="group"><button type="button" id="in-mode-orbit" class="on" aria-pressed="true"></button><button type="button" id="in-mode-walk" aria-pressed="false"></button><button type="button" id="in-mode-avatar" aria-pressed="false"></button></div>
        <button type="button" id="in-av-remove" class="in-av-remove" hidden></button>
        <button type="button" id="in-av-view" hidden></button>
        <button type="button" id="in-av-aim" hidden></button>
        <button type="button" id="in-av-laser" hidden></button>
        <button type="button" id="in-av-fov" hidden></button>
        <label class="in-chk in-speed" id="in-speed-box" hidden><span id="in-speed-lbl"></span><select id="in-speed">${[0.5, 1, 1.4, 3, 6, 12].map((v) => `<option value="${v}"${v === 1.4 ? " selected" : ""}>${v} m/s</option>`).join("")}</select></label>
        <label class="in-chk in-speed" id="in-aimrate-box" hidden><span id="in-aimrate-lbl"></span><select id="in-aim-rate">${[2, 6, 20, 50, 100].map((v, i) => `<option value="${v}">${i + 1} · ${v} °/s</option>`).join("")}</select></label>
        <label class="in-chk in-speed" id="in-laser-box" hidden><span id="in-laser-lbl"></span><select id="in-laser-w">${[0.001, 0.003, 0.008, 0.016, 0.03].map((v) => `<option value="${v}">${Math.round(v * 1000)} mm</option>`).join("")}</select></label>
        <label class="in-chk in-speed" id="in-eye-box" hidden><span id="in-eye-lbl"></span><select id="in-eye">${[1.5, 1.6, 1.7, 1.8, 1.9].map((v) => `<option value="${v}">${v.toFixed(2)} m</option>`).join("")}</select></label>
        <button type="button" id="in-back" class="in-back" hidden></button>
        <span class="in-goto" id="in-goto-box"><span aria-hidden="true">📍</span><input type="search" id="in-goto" list="in-goto-list" autocomplete="off">
          <button type="button" id="in-goto-place"></button><button type="button" id="in-goto-walk"></button><datalist id="in-goto-list"></datalist></span>
        <button type="button" id="in-fit"></button>
        <label class="in-chk"><input type="checkbox" id="in-grid" checked><span id="in-grid-lbl"></span></label>
      </div>
      <div class="in-anim" id="in-anim" hidden>
        <select id="in-anim-sel"></select>
        <button type="button" id="in-anim-play"></button>
        <input type="range" id="in-anim-time" min="0" max="1000" value="0">
        <span class="in-anim-t" id="in-anim-t"></span>
        <label class="in-anim-loop"><input type="checkbox" id="in-anim-loop" checked><span id="in-anim-loop-lbl"></span></label>
      </div>
      <p class="in-help" id="in-help"></p>
      <p class="in-hint" id="in-hint" role="status" hidden></p>
      <div class="in-tags" id="in-tags" hidden></div>
      <div class="in-scr-tag" id="in-scr-tag" hidden></div>
      <div class="in-touch" id="in-touch" hidden></div>
      <div class="in-liasse in-link" id="in-link" hidden role="dialog" aria-modal="true">
        <div class="in-link-box">
          <header class="in-lia-head"><div class="in-lia-title"><strong id="in-link-title"></strong><span id="in-link-sub"></span></div>
            <button type="button" id="in-link-close" class="in-lia-x">×</button></header>
          <input type="search" id="in-link-q" class="in-link-q">
          <ul class="in-link-list" id="in-link-list"></ul>
          <footer class="in-link-foot"><button type="button" id="in-link-unlink"></button></footer>
        </div>
      </div>
      <div class="in-liasse" id="in-liasse" hidden role="dialog" aria-modal="true">
        <div class="in-lia-box">
          <header class="in-lia-head">
            <div class="in-lia-title"><strong id="in-lia-obj"></strong><span id="in-lia-proj"></span></div>
            <button type="button" id="in-lia-prev">◀</button><span class="in-lia-pg" id="in-lia-page"></span><button type="button" id="in-lia-next">▶</button>
            <button type="button" id="in-lia-fit"></button><button type="button" id="in-lia-print"></button>
            <button type="button" id="in-lia-max" class="in-lia-x" aria-pressed="false">⛶</button>
            <button type="button" id="in-lia-close" class="in-lia-x">×</button>
          </header>
          <div class="in-lia-body"><ol class="in-lia-list" id="in-lia-list"></ol><div class="in-lia-view" id="in-lia-view"></div></div>
        </div>
      </div>
      <div class="in-empty" id="in-empty"></div>
      <div class="in-drop" id="in-drop"></div>
    </div>
    <aside class="cat-detail in-detail" id="in-detail">
      <div class="in-rtabs" role="tablist"><button type="button" role="tab" data-rtab="ai" id="in-rtab-ai"><em class="in-etap">etap</em> AI assistant</button>
        <button type="button" role="tab" data-rtab="info" id="in-rtab-info"></button>
        <button type="button" role="tab" data-rtab="sel" id="in-rtab-sel"></button></div>
      <!-- the project, its environment, the synchronisation and the models: in the "3D model" tab (no left column) -->
      <nav class="in-side" id="in-side">
        <header class="cat-head" hidden><h2 class="in-h"></h2></header>
        <label class="in-proj-filter"><span id="in-project-lbl"></span><select id="in-project"></select></label>
        <p class="in-proj-env" id="in-project-env"></p>
        <button type="button" class="in-sync-btn" id="in-sync-btn" hidden></button>
        <p class="in-import-into" id="in-import-into"></p>
        <p class="in-status" id="in-status" role="status"></p>
        <ul class="in-models" id="in-models"></ul>
        <div class="in-tree-left" id="in-tree-left" hidden></div>
      </nav>
      <div class="in-detail-body" id="in-detail-body"></div>
      <div class="in-ai-slot" id="in-ai-slot" hidden></div>
    </aside>`;
  const $ = (id) => document.getElementById(id);
  const ICON = '<path d="M12 2.5l8 4.5v10l-8 4.5-8-4.5v-10z"/><path d="M4 7l8 4.5 8-4.5M12 11.5v10"/>';
  const MODEL_KEY = "electra.insight.model";
  // per project, the model opened last (this browser): EtapX Manage opens 3DInsight on a project -> every model of
  // the project is listed, the last one opened is shown at once (none yet: the newest)
  const LAST_BY_PROJECT_KEY = "electra.insight.lastByProject";
  const lastByProject = () => { try { return JSON.parse(localStorage.getItem(LAST_BY_PROJECT_KEY) || "{}") || {}; } catch (e) { return {}; } };

  // projectFilter: "all", "none" (models without a project) or a project id
  const st = { models: [], total: 0, projects: [], projectFilter: "all", lastDesignPid: null,
    modelId: null, model: null, selected: null, busy: false, filter: "", error: "" };

  // ---- small 4x4 matrix helpers (column-major, like glTF and WebGL) -----------------------
  const M = {
    ident: () => new Float32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]),
    mul(a, b) {
      const o = new Float32Array(16);
      for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) {
        let s = 0;
        for (let k = 0; k < 4; k++) s += a[k * 4 + r] * b[c * 4 + k];
        o[c * 4 + r] = s;
      }
      return o;
    },
    local(n) {
      if (Array.isArray(n.matrix) && n.matrix.length === 16) return new Float32Array(n.matrix);
      const [tx, ty, tz] = n.translation || [0, 0, 0];
      const [qx, qy, qz, qw] = n.rotation || [0, 0, 0, 1];
      const [sx, sy, sz] = n.scale || [1, 1, 1];
      return new Float32Array([
        (1 - 2 * (qy * qy + qz * qz)) * sx, 2 * (qx * qy + qz * qw) * sx, 2 * (qx * qz - qy * qw) * sx, 0,
        2 * (qx * qy - qz * qw) * sy, (1 - 2 * (qx * qx + qz * qz)) * sy, 2 * (qy * qz + qx * qw) * sy, 0,
        2 * (qx * qz + qy * qw) * sz, 2 * (qy * qz - qx * qw) * sz, (1 - 2 * (qx * qx + qy * qy)) * sz, 0,
        tx, ty, tz, 1]);
    },
    invert(m) {
      const a = m, o = new Float32Array(16);
      const b00 = a[0] * a[5] - a[1] * a[4], b01 = a[0] * a[6] - a[2] * a[4], b02 = a[0] * a[7] - a[3] * a[4];
      const b03 = a[1] * a[6] - a[2] * a[5], b04 = a[1] * a[7] - a[3] * a[5], b05 = a[2] * a[7] - a[3] * a[6];
      const b06 = a[8] * a[13] - a[9] * a[12], b07 = a[8] * a[14] - a[10] * a[12], b08 = a[8] * a[15] - a[11] * a[12];
      const b09 = a[9] * a[14] - a[10] * a[13], b10 = a[9] * a[15] - a[11] * a[13], b11 = a[10] * a[15] - a[11] * a[14];
      let det = b00 * b11 - b01 * b10 + b02 * b09 + b03 * b08 - b04 * b07 + b05 * b06;
      if (!det) return null;
      det = 1 / det;
      o[0] = (a[5] * b11 - a[6] * b10 + a[7] * b09) * det; o[1] = (a[2] * b10 - a[1] * b11 - a[3] * b09) * det;
      o[2] = (a[13] * b05 - a[14] * b04 + a[15] * b03) * det; o[3] = (a[10] * b04 - a[9] * b05 - a[11] * b03) * det;
      o[4] = (a[6] * b08 - a[4] * b11 - a[7] * b07) * det; o[5] = (a[0] * b11 - a[2] * b08 + a[3] * b07) * det;
      o[6] = (a[14] * b02 - a[12] * b05 - a[15] * b01) * det; o[7] = (a[8] * b05 - a[10] * b02 + a[11] * b01) * det;
      o[8] = (a[4] * b10 - a[5] * b08 + a[7] * b06) * det; o[9] = (a[1] * b08 - a[0] * b10 - a[3] * b06) * det;
      o[10] = (a[12] * b04 - a[13] * b02 + a[15] * b00) * det; o[11] = (a[9] * b02 - a[8] * b04 - a[11] * b00) * det;
      o[12] = (a[5] * b07 - a[4] * b09 - a[6] * b06) * det; o[13] = (a[0] * b09 - a[1] * b07 + a[2] * b06) * det;
      o[14] = (a[13] * b01 - a[12] * b03 - a[14] * b00) * det; o[15] = (a[8] * b03 - a[9] * b01 + a[10] * b00) * det;
      return o;
    },
    apply: (m, p) => [m[0] * p[0] + m[4] * p[1] + m[8] * p[2] + m[12], m[1] * p[0] + m[5] * p[1] + m[9] * p[2] + m[13], m[2] * p[0] + m[6] * p[1] + m[10] * p[2] + m[14]],
    applyDir: (m, d) => [m[0] * d[0] + m[4] * d[1] + m[8] * d[2], m[1] * d[0] + m[5] * d[1] + m[9] * d[2], m[2] * d[0] + m[6] * d[1] + m[10] * d[2]],
    perspective(fovy, aspect, near, far) {
      const f = 1 / Math.tan(fovy / 2), nf = 1 / (near - far);
      return new Float32Array([f / aspect, 0, 0, 0, 0, f, 0, 0, 0, 0, (far + near) * nf, -1, 0, 0, 2 * far * near * nf, 0]);
    },
    lookAt(e, c, u) {
      let zx = e[0] - c[0], zy = e[1] - c[1], zz = e[2] - c[2];
      let l = Math.hypot(zx, zy, zz) || 1; zx /= l; zy /= l; zz /= l;
      let xx = u[1] * zz - u[2] * zy, xy = u[2] * zx - u[0] * zz, xz = u[0] * zy - u[1] * zx;
      l = Math.hypot(xx, xy, xz) || 1; xx /= l; xy /= l; xz /= l;
      const yx = zy * xz - zz * xy, yy = zz * xx - zx * xz, yz = zx * xy - zy * xx;
      return new Float32Array([xx, yx, zx, 0, xy, yy, zy, 0, xz, yz, zz, 0,
        -(xx * e[0] + xy * e[1] + xz * e[2]), -(yx * e[0] + yy * e[1] + yz * e[2]), -(zx * e[0] + zy * e[1] + zz * e[2]), 1]);
    },
  };

  // ---- GLB -> merged triangle buffers (world space) ---------------------------------------
  const COMP = { 5120: [1, "getInt8", 127], 5121: [1, "getUint8", 255], 5122: [2, "getInt16", 32767],
    5123: [2, "getUint16", 65535], 5125: [4, "getUint32", 0], 5126: [4, "getFloat32", 0] };
  const NCOMP = { SCALAR: 1, VEC2: 2, VEC3: 3, VEC4: 4, MAT2: 4, MAT3: 9, MAT4: 16 };

  function parseGlb(buf) {
    const dv = new DataView(buf);
    if (buf.byteLength < 20 || dv.getUint32(0, true) !== 0x46546C67) throw new Error("not a GLB file");
    let off = 12, doc = null, bin = null;
    const len = Math.min(dv.getUint32(8, true), buf.byteLength);
    while (off + 8 <= len) {
      const clen = dv.getUint32(off, true), ctype = dv.getUint32(off + 4, true);
      off += 8;
      if (ctype === 0x4E4F534A && !doc) doc = JSON.parse(new TextDecoder().decode(new Uint8Array(buf, off, clen)));
      else if (ctype === 0x004E4942 && !bin) bin = new DataView(buf, off, clen);
      off += clen;
    }
    if (!doc) throw new Error("no JSON chunk");
    return { doc, bin };
  }

  function readAccessor(doc, bin, i, Out) {
    const a = doc.accessors[i];
    const n = NCOMP[a.type] || 1;
    const out = new Out(a.count * n);
    if (a.bufferView == null || !bin) return out;
    const bv = doc.bufferViews[a.bufferView];
    if ((bv.buffer || 0) !== 0) return out;  // external buffers: not in a GLB
    const [sz, getter, norm] = COMP[a.componentType] || COMP[5126];
    const stride = bv.byteStride || n * sz;
    const base = (bv.byteOffset || 0) + (a.byteOffset || 0);
    for (let k = 0; k < a.count; k++) {
      const o = base + k * stride;
      for (let c = 0; c < n; c++) {
        let v = bin[getter](o + c * sz, true);
        if (a.normalized && norm) v = Math.max(v / norm, -1);
        out[k * n + c] = v;
      }
    }
    return out;
  }

  // ---- animations of the file: node translation / rotation / scale (glTF channels) ---------
  // Morph-target weights are not played; a node given by a matrix cannot be animated (glTF rule).
  function parseAnimations(doc, bin) {
    const nodes = doc.nodes || [];
    return (doc.animations || []).map((a, ai) => {
      const channels = [];
      for (const ch of a.channels || []) {
        const tg = ch.target || {}, smp = (a.samplers || [])[ch.sampler], node = nodes[tg.node];
        if (!smp || !node || Array.isArray(node.matrix) || !["translation", "rotation", "scale"].includes(tg.path)) continue;
        if (smp.input == null || smp.output == null) continue;
        const times = readAccessor(doc, bin, smp.input, Float32Array);
        const values = readAccessor(doc, bin, smp.output, Float32Array);
        if (!times.length) continue;
        channels.push({ node: tg.node, path: tg.path, n: tg.path === "rotation" ? 4 : 3, times, values,
          interp: smp.interpolation === "STEP" || smp.interpolation === "CUBICSPLINE" ? smp.interpolation : "LINEAR" });
      }
      const duration = channels.reduce((m, c) => Math.max(m, c.times[c.times.length - 1]), 0);
      return { index: ai, name: a.name || "", channels, duration };
    });
  }

  function slerp(a, b, s) {
    let d = a[0] * b[0] + a[1] * b[1] + a[2] * b[2] + a[3] * b[3];
    if (d < 0) { b = b.map((v) => -v); d = -d; }
    if (d > 0.9995) return a.map((v, j) => v + (b[j] - v) * s);
    const th = Math.acos(Math.min(1, d)), sn = Math.sin(th);
    const wa = Math.sin((1 - s) * th) / sn, wb = Math.sin(s * th) / sn;
    return a.map((v, j) => wa * v + wb * b[j]);
  }

  // value of a channel at time t (LINEAR / slerp, STEP, CUBICSPLINE)
  function sampleChannel(ch, t) {
    const T = ch.times, n = ch.n, k = T.length, cubic = ch.interp === "CUBICSPLINE";
    const val = (i) => { const o = (cubic ? i * 3 + 1 : i) * n; return Array.from(ch.values.subarray(o, o + n)); };
    let r;
    if (k === 1 || t <= T[0]) r = val(0);
    else if (t >= T[k - 1]) r = val(k - 1);
    else {
      let lo = 0, hi = k - 1;
      while (hi - lo > 1) { const m = (lo + hi) >> 1; if (T[m] <= t) lo = m; else hi = m; }
      const dt = T[hi] - T[lo], s = dt > 0 ? (t - T[lo]) / dt : 0;
      if (ch.interp === "STEP") r = val(lo);
      else if (cubic) {
        const p0 = val(lo), p1 = val(hi), m0 = (lo * 3 + 2) * n, m1 = hi * 3 * n;
        const s2 = s * s, s3 = s2 * s;
        const h00 = 2 * s3 - 3 * s2 + 1, h10 = s3 - 2 * s2 + s, h01 = -2 * s3 + 3 * s2, h11 = s3 - s2;
        r = p0.map((v, j) => h00 * v + h10 * dt * ch.values[m0 + j] + h01 * p1[j] + h11 * dt * ch.values[m1 + j]);
      } else if (n === 4) r = slerp(val(lo), val(hi), s);
      else { const a = val(lo), b = val(hi); r = a.map((v, j) => v + (b[j] - v) * s); }
    }
    if (n === 4) { const l = Math.hypot(r[0], r[1], r[2], r[3]) || 1; r = r.map((v) => v / l); }
    return r;
  }

  // cofactor of the upper 3x3 of a 4x4 (column-major mat3): transforms normals, re-normalised later
  function cofactor(a) {
    return new Float32Array([a[5] * a[10] - a[6] * a[9], a[6] * a[8] - a[4] * a[10], a[4] * a[9] - a[5] * a[8],
      a[2] * a[9] - a[1] * a[10], a[0] * a[10] - a[2] * a[8], a[1] * a[8] - a[0] * a[9],
      a[1] * a[6] - a[2] * a[5], a[2] * a[4] - a[0] * a[6], a[0] * a[5] - a[1] * a[4]]);
  }

  // Line primitives (glTF LINES / LINE_STRIP / LINE_LOOP) as thin tubes: GL lines are one pixel wide, cannot be
  // hit by the ray picking, and some drivers (ANGLE / Direct3D with antialiasing) do not draw them at all.
  // Each segment becomes a three-sided prism; the radius follows the size of the model: a wire / cable (an
  // object made of lines only) ~0.04 % of the model's diagonal (1.3 mm for a 3 m cabinet), the outlines of
  // a solid part a third of it. Wires are few (at most ~20 000 segments in the models seen); outlines can
  // number close to a million (6 triangles each): beyond TUBE_MAX_EDGES they are left out, as before.
  const TUBE_MAX_EDGES = 100000;
  function tubeLines(lines, statics, dyns) {
    if (!lines.length) return;
    const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
    const grow = (a) => { for (let k = 0; k < a.length; k += 3) for (let j = 0; j < 3; j++) { const v = a[k + j]; if (v < lo[j]) lo[j] = v; if (v > hi[j]) hi[j] = v; } };
    for (const s of statics) grow(s.wp);
    for (const l of lines) if (!l.dyn) grow(l.pts);
    const diag = isFinite(lo[0]) ? Math.hypot(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]) : 1;
    const rWire = Math.max(diag * 0.0004, 1e-6), rEdge = rWire / 3;
    const edges = lines.reduce((s, l) => s + (l.solid ? l.seg.length / 2 : 0), 0);
    const keep = edges > TUBE_MAX_EDGES ? lines.filter((l) => !l.solid) : lines;
    const C3 = [1, -0.5, -0.5], S3 = [0, 0.8660254, -0.8660254];
    for (const l of keep) {
      const ns = l.seg.length / 2, r = l.solid ? rEdge : rWire, P = l.pts;
      const wp = new Float32Array(ns * 18), wn = new Float32Array(ns * 18), idx = new Uint32Array(ns * 18);
      const vc = l.vcol ? new Float32Array(ns * 18) : null;
      let v = 0, x = 0;
      for (let s = 0; s < ns; s++) {
        const a = l.seg[s * 2] * 3, b = l.seg[s * 2 + 1] * 3;
        let dx = P[b] - P[a], dy = P[b + 1] - P[a + 1], dz = P[b + 2] - P[a + 2];
        const len = Math.hypot(dx, dy, dz);
        if (!(len > 0)) continue;
        dx /= len; dy /= len; dz /= len;
        // u, w: unit vectors across the segment
        const rx = Math.abs(dy) < 0.9 ? 0 : 1, ry = Math.abs(dy) < 0.9 ? 1 : 0;
        let ux = dy * 0 - dz * ry, uy = dz * rx - dx * 0, uz = dx * ry - dy * rx;
        const ul = Math.hypot(ux, uy, uz) || 1; ux /= ul; uy /= ul; uz /= ul;
        const wx = dy * uz - dz * uy, wy = dz * ux - dx * uz, wz = dx * uy - dy * ux;
        for (let k = 0; k < 3; k++) {
          const nx = ux * C3[k] + wx * S3[k], ny = uy * C3[k] + wy * S3[k], nz = uz * C3[k] + wz * S3[k];
          for (const [e, q] of [[a, 0], [b, 1]]) {
            const o = (v + k * 2 + q) * 3;
            wp[o] = P[e] + nx * r; wp[o + 1] = P[e + 1] + ny * r; wp[o + 2] = P[e + 2] + nz * r;
            wn[o] = nx; wn[o + 1] = ny; wn[o + 2] = nz;
            if (vc) { vc[o] = l.vcol[e]; vc[o + 1] = l.vcol[e + 1]; vc[o + 2] = l.vcol[e + 2]; }
          }
        }
        for (let k = 0; k < 3; k++) {  // side k: corners (a_k, b_k) and (a_k+1, b_k+1)
          const a0 = v + k * 2, b0 = a0 + 1, a1 = v + ((k + 1) % 3) * 2, b1 = a1 + 1;
          idx[x++] = a0; idx[x++] = b0; idx[x++] = b1;
          idx[x++] = a0; idx[x++] = b1; idx[x++] = a1;
        }
        v += 6;
      }
      if (!x) continue;
      (l.dyn ? dyns : statics).push({ wp: wp.subarray(0, v * 3), wn: wn.subarray(0, v * 3), idx: idx.subarray(0, x), node: l.node, color: l.color,
        vcol: vc ? vc.subarray(0, v * 3) : null });
    }
  }

  // every triangle primitive of the default scene, merged in one set of buffers (position, normal,
  // colour, node index for picking / highlighting). Fixed objects are baked in world space and drawn
  // in one call; animated objects (animated nodes and their sub-trees) stay in their node's space,
  // grouped per node and drawn with the node's current world matrix.
  function buildScene(doc, bin) {
    const nodes = doc.nodes || [], meshes = doc.meshes || [], mats = doc.materials || [];
    const scenes = doc.scenes || [];
    let roots = (scenes[doc.scene || 0] || {}).nodes;
    if (!roots) { const kids = new Set(nodes.flatMap((n) => n.children || [])); roots = nodes.map((_, i) => i).filter((i) => !kids.has(i)); }
    const anims = parseAnimations(doc, bin);
    const animated = new Set(anims.flatMap((a) => a.channels.map((c) => c.node)));
    const parent = new Int32Array(nodes.length).fill(-1);
    const restLocal = [], world = [], order = [], dynamic = new Set();
    const statics = [], dyns = [], lines = [];
    const seen = new Set();
    const colorOf = (mi) => {
      const m = mats[mi] || {};
      const pbr = m.pbrMetallicRoughness || {};
      const c = pbr.baseColorFactor || [1, 1, 1, 1];
      if (pbr.baseColorTexture && c[0] === 1 && c[1] === 1 && c[2] === 1) return [0.75, 0.75, 0.75];
      return mi == null ? [0.78, 0.8, 0.82] : [c[0], c[1], c[2]];
    };
    const walk = (i, par, pm, dyn, depth) => {
      if (seen.has(i) || depth > 256 || !nodes[i]) return;
      seen.add(i);
      const n = nodes[i];
      parent[i] = par;
      restLocal[i] = M.local(n);
      const m = M.mul(pm, restLocal[i]);
      world[i] = m;
      order.push(i);
      const isDyn = dyn || animated.has(i);
      if (isDyn) dynamic.add(i);
      if (Number.isInteger(n.mesh) && meshes[n.mesh]) {
        const cof = isDyn ? null : cofactor(m);
        for (const p of meshes[n.mesh].primitives || []) {
          const mode = p.mode == null ? 4 : p.mode;
          if (mode === 0 || mode > 6 || (p.extensions && p.extensions.KHR_draco_mesh_compression)) continue;  // points: not drawn
          const pa = (p.attributes || {}).POSITION;
          if (pa == null) continue;
          const pos = readAccessor(doc, bin, pa, Float32Array);
          const count = pos.length / 3;
          let idx = p.indices != null ? readAccessor(doc, bin, p.indices, Uint32Array) : null;
          if (!idx) { idx = new Uint32Array(count); for (let k = 0; k < count; k++) idx[k] = k; }
          // vertex colours (COLOR_0, VEC3 / VEC4, float or normalised integers): glTF multiplies them by the
          // material's base colour (white when the primitive has no material) -- wires and cables of CAD
          // exports are often coloured this way only
          const ca = (p.attributes || {}).COLOR_0;
          let vcol = null;
          if (ca != null && doc.accessors[ca]) {
            const raw = readAccessor(doc, bin, ca, Float32Array), nc = NCOMP[doc.accessors[ca].type] || 3;
            const base = p.material == null ? [1, 1, 1] : colorOf(p.material);
            vcol = new Float32Array(count * 3);
            for (let k = 0; k < count; k++) for (let j = 0; j < 3; j++) vcol[k * 3 + j] = base[j] * raw[k * nc + j];
          }
          if (mode === 1 || mode === 2 || mode === 3) {
            // lines (wires and cables of CAD exports, outlines of the parts): turned into thin tubes once the
            // size of the model is known (tubeLines) -- fixed objects in world space, animated ones in their own
            const seg = [];
            if (mode === 1) for (let k = 0; k + 1 < idx.length; k += 2) seg.push(idx[k], idx[k + 1]);
            else {
              for (let k = 0; k + 1 < idx.length; k++) seg.push(idx[k], idx[k + 1]);
              if (mode === 2 && idx.length > 2) seg.push(idx[idx.length - 1], idx[0]);
            }
            let lp = pos;
            if (!isDyn) {
              lp = new Float32Array(count * 3);
              for (let k = 0; k < count; k++) {
                const x = pos[k * 3], y = pos[k * 3 + 1], z = pos[k * 3 + 2];
                lp[k * 3] = m[0] * x + m[4] * y + m[8] * z + m[12];
                lp[k * 3 + 1] = m[1] * x + m[5] * y + m[9] * z + m[13];
                lp[k * 3 + 2] = m[2] * x + m[6] * y + m[10] * z + m[14];
              }
            }
            // an object made of lines only is a wire / cable; lines on a solid object are its outlines (thinner)
            const solid = (meshes[n.mesh].primitives || []).some((q) => [4, 5, 6].includes(q.mode == null ? 4 : q.mode));
            lines.push({ pts: lp, seg, node: i, color: colorOf(p.material), vcol, dyn: isDyn, solid });
            continue;
          }
          if (mode === 5 || mode === 6) {  // triangle strip / fan -> a plain triangle list
            const tl = [];
            for (let k = 0; k + 2 < idx.length; k++) {
              if (mode === 6) tl.push(idx[0], idx[k + 1], idx[k + 2]);
              else if (k % 2 === 0) tl.push(idx[k], idx[k + 1], idx[k + 2]);
              else tl.push(idx[k + 1], idx[k], idx[k + 2]);
            }
            idx = Uint32Array.from(tl);
          }
          const nor = (p.attributes || {}).NORMAL != null ? readAccessor(doc, bin, p.attributes.NORMAL, Float32Array) : null;
          let wp = pos, wn = new Float32Array(count * 3);
          if (!isDyn) {  // bake in world space
            wp = new Float32Array(count * 3);
            for (let k = 0; k < count; k++) {
              const x = pos[k * 3], y = pos[k * 3 + 1], z = pos[k * 3 + 2];
              wp[k * 3] = m[0] * x + m[4] * y + m[8] * z + m[12];
              wp[k * 3 + 1] = m[1] * x + m[5] * y + m[9] * z + m[13];
              wp[k * 3 + 2] = m[2] * x + m[6] * y + m[10] * z + m[14];
            }
          }
          if (nor) {
            if (cof) {
              for (let k = 0; k < count; k++) {
                const x = nor[k * 3], y = nor[k * 3 + 1], z = nor[k * 3 + 2];
                wn[k * 3] = cof[0] * x + cof[3] * y + cof[6] * z;
                wn[k * 3 + 1] = cof[1] * x + cof[4] * y + cof[7] * z;
                wn[k * 3 + 2] = cof[2] * x + cof[5] * y + cof[8] * z;
              }
            } else wn.set(nor);
          } else {  // no normals: area-weighted vertex normals from the faces
            for (let t = 0; t + 2 < idx.length; t += 3) {
              const i0 = idx[t] * 3, i1 = idx[t + 1] * 3, i2 = idx[t + 2] * 3;
              const ux = wp[i1] - wp[i0], uy = wp[i1 + 1] - wp[i0 + 1], uz = wp[i1 + 2] - wp[i0 + 2];
              const vx = wp[i2] - wp[i0], vy = wp[i2 + 1] - wp[i0 + 1], vz = wp[i2 + 2] - wp[i0 + 2];
              const cx = uy * vz - uz * vy, cy = uz * vx - ux * vz, cz = ux * vy - uy * vx;
              for (const j of [i0, i1, i2]) { wn[j] += cx; wn[j + 1] += cy; wn[j + 2] += cz; }
            }
          }
          (isDyn ? dyns : statics).push({ wp, wn, idx, node: i, color: colorOf(p.material), vcol });
        }
      }
      for (const c of n.children || []) walk(c, i, m, isDyn, depth + 1);
    };
    for (const r of roots) walk(r, -1, M.ident(), false, 0);
    tubeLines(lines, statics, dyns);
    const chunks = statics.concat(dyns);
    const nv = chunks.reduce((s, c) => s + c.wp.length / 3, 0), ni = chunks.reduce((s, c) => s + c.idx.length, 0);
    const P = new Float32Array(nv * 3), N = new Float32Array(nv * 3), C = new Float32Array(nv * 3), I = new Float32Array(nv);
    const X = new Uint32Array(ni);
    let vo = 0, xo = 0, staticCount = 0, staticVerts = 0;
    const groups = [];
    chunks.forEach((ch, ci) => {
      const cnt = ch.wp.length / 3;
      P.set(ch.wp, vo * 3); N.set(ch.wn, vo * 3);
      if (ch.vcol) C.set(ch.vcol, vo * 3); else for (let k = 0; k < cnt; k++) C.set(ch.color, (vo + k) * 3);
      for (let k = 0; k < cnt; k++) I[vo + k] = ch.node;
      for (let k = 0; k < ch.idx.length; k++) X[xo + k] = ch.idx[k] + vo;
      if (ci < statics.length) { staticCount += ch.idx.length; staticVerts += cnt; }
      else {
        const g = groups[groups.length - 1];
        if (g && g.node === ch.node && g.start + g.count === xo) g.count += ch.idx.length;
        else groups.push({ node: ch.node, start: xo, count: ch.idx.length });
      }
      vo += cnt; xo += ch.idx.length;
    });
    return { P, N, C, I, X, nodeCount: nodes.length, staticCount, staticVerts, groups,
      scene: { nodes, parent, restLocal, world, rest: world.map((w) => w && w.slice()), order, dynamic, anims } };
  }

  // ---- model frame: vertical axis and units -------------------------------------------------------
  // glTF is Y-up, in metres, but many files are not: trimesh / some CAD exports are Z-up, cabinet and
  // machine exports (EPLAN, SharpGLTF…) are in millimetres. Orbit, visit, character and grid need Y up in
  // metres, so the frame is detected from the file (or chosen in the right panel, kept per model on this
  // computer) and applied as a root transform: static triangles in place, node world matrices premultiplied.
  const UNITS = { m: 1, cm: 0.01, mm: 0.001, in: 0.0254, ft: 0.3048 }, FRAME_KEY = "electra.insight.frame";
  const frameStore = () => { try { return JSON.parse(localStorage.getItem(FRAME_KEY) || "{}") || {}; } catch (e) { return {}; } };
  function detectFrame(geo, doc) {
    // vertical axis: a camera of the file tells it (its up vector), else the axis the horizontal surfaces face
    let up = null;
    const sc = geo.scene;
    for (const i of sc.order) {
      const n = (doc.nodes || [])[i], w = sc.world[i];
      if (!n || !Number.isInteger(n.camera) || !w) continue;
      const u = norm3([w[4], w[5], w[6]]);
      if (Math.abs(u[2]) > 0.7) { up = "z"; break; }
      if (Math.abs(u[1]) > 0.7) { up = "y"; break; }
    }
    const P = geo.P, X = geo.X, nt = geo.staticCount / 3, stride = Math.max(1, Math.floor(nt / 400000));
    const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
    let ay = 0, az = 0;
    for (let t = 0; t < nt; t += stride) {
      const a = X[t * 3] * 3, b = X[t * 3 + 1] * 3, c = X[t * 3 + 2] * 3;
      const ux = P[b] - P[a], uy = P[b + 1] - P[a + 1], uz = P[b + 2] - P[a + 2];
      const vx = P[c] - P[a], vy = P[c + 1] - P[a + 1], vz = P[c + 2] - P[a + 2];
      const cx = uy * vz - uz * vy, cy = uz * vx - ux * vz, cz = ux * vy - uy * vx, ar = Math.hypot(cx, cy, cz);
      if (Math.abs(cy) > 0.9 * ar) ay += ar; else if (Math.abs(cz) > 0.9 * ar) az += ar;
      for (const k of [a, b, c]) for (let j = 0; j < 3; j++) { const v = P[k + j]; if (v < lo[j]) lo[j] = v; if (v > hi[j]) hi[j] = v; }
    }
    if (!isFinite(lo[0])) return { up: "y", unit: "m" };
    const ext = [0, 1, 2].map((j) => hi[j] - lo[j]);
    if (!up) up = az > ay * 1.3 && ext[2] < ext[1] ? "z" : "y";
    // units: a layout taller than 100 units is not in metres; CAD exports are then in millimetres
    const H = up === "z" ? ext[2] : ext[1];
    return { up, unit: H > 100 ? "mm" : "m" };
  }
  function frameMatrix(fr) {
    const s = UNITS[fr.unit] || 1;
    return fr.up === "z" ? new Float32Array([s, 0, 0, 0, 0, 0, -s, 0, 0, s, 0, 0, 0, 0, 0, 1])  // (x, y, z) -> (x, z, -y)
      : new Float32Array([s, 0, 0, 0, 0, s, 0, 0, 0, 0, s, 0, 0, 0, 0, 1]);
  }
  function applyFrame(geo, T) {
    const P = geo.P, N = geo.N, ns = geo.staticVerts, rot = T[9] !== 0;
    if (T[0] !== 1 || rot) {
      for (let k = 0; k < ns * 3; k += 3) {
        const x = P[k], y = P[k + 1], z = P[k + 2];
        P[k] = T[0] * x; P[k + 1] = rot ? T[9] * z : T[5] * y; P[k + 2] = rot ? T[6] * y : T[10] * z;
        if (rot) { const ny = N[k + 1]; N[k + 1] = N[k + 2]; N[k + 2] = -ny; }
      }
      const sc = geo.scene;
      for (const i of sc.order) { if (sc.world[i]) sc.world[i] = M.mul(T, sc.world[i]); if (sc.rest[i]) sc.rest[i] = M.mul(T, sc.rest[i]); }
    }
    V.rootM = T;
  }
  // a box of the file (summary) in the viewer's frame
  function xfBox(bb) {
    if (!bb || !V.rootM) return bb;
    const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
    for (let c = 0; c < 8; c++) {
      const p = M.apply(V.rootM, [bb[c & 1][0], bb[(c >> 1) & 1][1], bb[(c >> 2) & 1][2]]);
      for (let j = 0; j < 3; j++) { lo[j] = Math.min(lo[j], p[j]); hi[j] = Math.max(hi[j], p[j]); }
    }
    return [lo, hi];
  }
  async function setFrame(key, val) {  // from the right panel: "auto" or a value; the model is reloaded
    if (!st.model) return;
    const all = frameStore(), cur = Object.assign({}, all[st.model.id] || {});
    if (val === "auto") delete cur[key]; else cur[key] = val;
    if (Object.keys(cur).length) all[st.model.id] = cur; else delete all[st.model.id];
    try { localStorage.setItem(FRAME_KEY, JSON.stringify(all)); } catch (e) { /* this session only */ }
    await openModel(st.model.id, true);
  }

  // ---- WebGL2 renderer ------------------------------------------------------------------------
  const VS = `#version 300 es
in vec3 aPos; in vec3 aNor; in vec3 aCol; in float aId;
uniform mat4 uView; uniform mat4 uProj; uniform mat4 uModel; uniform mat3 uNorm; uniform sampler2D uSel; uniform int uSelW; uniform int uNoSel;
uniform int uMode; uniform float uGrow; uniform int uSpread; uniform int uSelWire;
out vec3 vNor; out vec3 vNorW; out vec3 vCol; flat out float vId; flat out float vSel;
void main() {
  vNorW = uNorm * aNor; vNor = mat3(uView) * vNorW; vCol = aCol; vId = aId;
  int id = int(aId + 0.5);
  int fl = uNoSel == 1 ? 0 : int(texelFetch(uSel, ivec2(id % uSelW, id / uSelW), 0).r * 255.0 + 0.5);
  bool sel = (fl & 1) != 0, hid = (fl & 2) != 0;
  // 1: selected; 2 / 3: a wire connected to the selected object, leaving it (From) / arriving at it (To)
  vSel = sel ? 1.0 : (fl & 8) != 0 ? 2.0 : (fl & 16) != 0 ? 3.0 : 0.0;
  // hidden objects, and outside the focus (isolate / X-ray) the objects of the other pass: out of the view
  bool comp = (fl & 28) != 0;  // the equipment at the ends of the selected wire (4), the wires of the selected object (8, 16)
  // 32: a wire drawn moved apart (spread mesh, uSpread == 1) -- its original is not drawn in the focus
  bool spreadOrig = (fl & 32) != 0 && uSpread == 0 && uMode != 0;
  bool cull = hid || spreadOrig || (uMode == 1 && !sel && !comp) || (uMode == 2 && (sel || comp));
  // 64: an object of a category shown in X-ray (explorer): left out of the normal pass, drawn faint by pass 3
  bool gh = (fl & 64) != 0;
  if ((uMode == 0 && gh) || (uMode == 3 && !gh)) cull = true;
  // the X-ray halo: wires only (the selected wire, the wires of the selected object) -- the outline of an equipment,
  // grown, would look like a cable's route
  if (uGrow > 0.0 && !((fl & 24) != 0 || (sel && uSelWire == 1))) cull = true;
  vec3 pos = uGrow > 0.0 ? aPos + normalize(aNor) * uGrow : aPos;  // X-ray halo: the object, a little fatter
  gl_Position = cull ? vec4(2.0, 2.0, 2.0, 1.0) : uProj * uView * uModel * vec4(pos, 1.0);
}`;
  const FS = `#version 300 es
precision highp float;
in vec3 vNor; in vec3 vNorW; in vec3 vCol; flat in float vId; flat in float vSel;
uniform int uPick; uniform vec3 uHi; uniform float uHiK; uniform int uGhost; uniform vec4 uFlat;
out vec4 o;
void main() {
  if (uPick == 1) {
    int i = int(vId + 0.5) + 1;
    o = vec4(float(i & 255) / 255.0, float((i >> 8) & 255) / 255.0, float((i >> 16) & 255) / 255.0, 1.0);
    return;
  }
  if (uFlat.a > 0.0) { o = uFlat; return; }  // a flat colour (the X-ray halo)
  vec3 n = normalize(vNor);
  float d = abs(n.z);
  float up = max(normalize(vNorW).y, 0.0);  // light from above (floors stay readable at grazing angles)
  vec3 c = vCol * min(1.05, 0.32 + 0.5 * d + 0.3 * up) + vec3(0.06) * pow(d, 24.0);
  if (vSel > 0.5 && vSel < 1.5) c = mix(c, uHi, uHiK);
  if (uGhost == 1) { o = vec4(mix(c, vec3(0.42, 0.47, 0.55), 0.5), 0.22); return; }  // X-ray: the rest, faint
  o = vec4(c, 1.0);
}`;
  const GVS = `#version 300 es
in vec3 aPos; uniform mat4 uView; uniform mat4 uProj;
void main() { gl_Position = uProj * uView * vec4(aPos, 1.0); }`;
  const GFS = `#version 300 es
precision highp float; uniform vec4 uColor; out vec4 o; void main() { o = uColor; }`;

  const V = { gl: null, glFailed: false, prog: null, gprog: null, vao: null, gvao: null, count: 0, gcount: 0, selTex: null, selW: 1024, selWidth: 1,
    pickFb: null, pickW: 0, pickH: 0, geo: null, cam: { yaw: 0.8, pitch: 0.5, dist: 10, target: [0, 0, 0], fov: 0.8 },
    radius: 1, bbox: null, center: [0, 0, 0], showGrid: true, loopId: 0, last: 0,
    staticCount: 0, groups: [], scene: null, mode: "orbit", keys: new Set(), run: false, speed: 1.4, camAnim: null, tour: null,
    eyeH: 1.7, av: null, placing: false, idx: null, avVao: null, avCount: 0, trail: [],
    anim: { sel: -1, time: 0, playing: false, loop: true } };
  const IDENT4 = new Float32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]), IDENT3 = new Float32Array([1, 0, 0, 0, 1, 0, 0, 0, 1]);

  function compile(gl, vs, fs) {
    const p = gl.createProgram();
    for (const [type, src] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
      const s = gl.createShader(type);
      gl.shaderSource(s, src); gl.compileShader(s);
      if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
      gl.attachShader(p, s);
    }
    gl.linkProgram(p);
    if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
    return p;
  }

  function initGL() {
    if (V.gl || V.glFailed) return V.gl;
    try {
      const gl = $("in-canvas").getContext("webgl2", { antialias: true, alpha: true });
      if (!gl) { V.glFailed = true; return null; }
      V.prog = compile(gl, VS, FS);
      V.gprog = compile(gl, GVS, GFS);
      V.selTex = gl.createTexture();
      V.gl = gl;
    } catch (e) { V.glFailed = true; }
    return V.gl;
  }

  function attr(gl, prog, name, data, size) {
    const loc = gl.getAttribLocation(prog, name);
    if (loc < 0) return;
    const b = gl.createBuffer();
    gl.bindBuffer(gl.ARRAY_BUFFER, b);
    gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
    gl.enableVertexAttribArray(loc);
    gl.vertexAttribPointer(loc, size, gl.FLOAT, false, 0, 0);
    (V.glOwn || (V.glOwn = [])).push(b);  // freed with the model (freeModelGL)
    return b;
  }
  // the GPU buffers of the model shown (and its grid): deleted before another model is uploaded -- they were
  // kept until the page closed, and a few reopenings of a large model (drill-down, back, units) filled the memory
  function freeModelGL() {
    const gl = V.gl;
    if (!gl) return;
    if (typeof freeSpread === "function") freeSpread();
    for (const b of V.glOwn || []) gl.deleteBuffer(b);
    V.glOwn = [];
    if (V.vao) gl.deleteVertexArray(V.vao);
    if (V.gvao) gl.deleteVertexArray(V.gvao);
  }

  function upload(geo) {
    const gl = V.gl;
    V.vao = gl.createVertexArray();
    gl.bindVertexArray(V.vao);
    attr(gl, V.prog, "aPos", geo.P, 3);
    attr(gl, V.prog, "aNor", geo.N, 3);
    attr(gl, V.prog, "aCol", geo.C, 3);
    attr(gl, V.prog, "aId", geo.I, 1);
    const ib = gl.createBuffer();
    (V.glOwn || (V.glOwn = [])).push(ib);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ib);
    gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, geo.X, gl.STATIC_DRAW);
    gl.bindVertexArray(null);
    V.count = geo.X.length;
    V.staticCount = geo.staticCount;
    V.groups = geo.groups;
    V.scene = geo.scene;
    V.geo = geo;
    updateSelTex();
  }

  // the wires of the selected object shown: leaving it (From) and / or arriving at it (To), remembered
  const CONN_SHOW_KEY = "electra.insight.connshow";
  let connShow = { from: true, to: true };
  try { const v = JSON.parse(localStorage.getItem(CONN_SHOW_KEY) || "null"); if (v) connShow = { from: v.from !== false, to: v.to !== false }; } catch (e) { /* default: all */ }
  // selection flags per node (1 = highlighted): the selected node and its sub-tree
  function updateSelTex() {
    const gl = V.gl;
    if (!gl) return;
    const n = Math.max(1, (V.geo && V.geo.nodeCount) || 1);
    const w = Math.min(V.selW, n), hgt = Math.ceil(n / w);
    const data = new Uint8Array(w * hgt);
    const sel = st.selected;
    const byIdx = st.model ? new Map(st.model.summary.nodes.map((e) => [e.index, e])) : new Map();
    // a group shown together (EtapX Model: every terminal of a terminal strip), highlighted with the selection
    const roots = sel != null ? [sel] : [];
    if (st.group && st.model) for (const g of st.group) if (g !== sel) roots.push(g);
    if (roots.length && st.model) {
      const stack = roots.slice();
      while (stack.length) {
        const i = stack.pop();
        if (i < data.length) data[i] |= 1;
        const e = byIdx.get(i);
        if (e) stack.push(...e.children);
      }
    }
    // the equipment at the From / To ends of the selected wire: shown with it when isolated / in X-ray
    const R = V.ends || V.selEnds;
    if (R && st.model && R.node === sel) {
      for (const q of R.near || []) {
        if (q == null) continue;
        const stack = [q];
        while (stack.length) {
          const i = stack.pop();
          if (i < data.length) data[i] |= 4;
          const e = byIdx.get(i);
          if (e) stack.push(...e.children);
        }
      }
    }
    // the wires connected to the selected object (an equipment, a terminal...): leaving it (From, 8) / arriving (To, 16)
    V.conn = null; V.connEnds = null;
    const mark = (q, bit) => {
      const stack = [q];
      while (stack.length) {
        const i = stack.pop();
        if (i < data.length) data[i] |= bit;
        const e = byIdx.get(i);
        if (e) stack.push(...e.children);
      }
    };
    if (sel != null && st.model && !(R && R.node === sel) && !wireLike(sel)) {
      let c = connOf(sel, V.look !== "all");
      // a group shown together (a terminal strip and its terminals): the wires leaving / arriving at ANY of them
      // (user 2026-11-13: "selecting a terminal strip, I should see it with all the wires leaving or arriving")
      if (st.group && st.group.length > 1) {
        const from = new Set(c.from), to = new Set(c.to), inGroup = new Set(st.group);
        for (const g of st.group) {
          if (g === sel || !nodeEntry(g)) continue;
          const cg = connOf(g, V.look !== "all");
          for (const w of cg.from) from.add(w);
          for (const w of cg.to) to.add(w);
        }
        for (const w of from) to.delete(w);
        for (const g of inGroup) { from.delete(g); to.delete(g); }
        c = { from: [...from], to: [...to], via: c.via || (from.size || to.size ? "name" : "") };
      }
      V.conn = c;
      // the wires shown: leaving (From) and / or arriving (To) -- the selected object's tick boxes
      const cf = connShow.from ? c.from : [], ct = connShow.to ? c.to : [];
      for (const q of cf) mark(q, 8);
      for (const q of ct) mark(q, 16);
      // isolate / X-ray: the ends of these wires (From / To labels) and the equipment at their ends, shown too
      if (V.look !== "all") {
        V.connEnds = [...cf, ...ct].slice(0, CONN_ENDS_MAX).map((w) => ({ node: w, r: endsOf(w) })).filter((x) => x.r);
        for (const { r } of V.connEnds) for (const q of r.near || []) if (q != null) mark(q, 4);
      }
    }
    buildSpread(V.look !== "all" && V.conn ? [...(connShow.from ? V.conn.from : []), ...(connShow.to ? V.conn.to : [])] : null);
    if (V.spread) for (const w of V.spread.wires) mark(w, 32);
    V.hidFlags = null; V.hasGhost = false;
    // the explorer's categories: hidden, or in X-ray (faint) -- the selected object and what is shown with it excepted
    const fv = st.model ? facVisMap() : null;
    if (st.model && (hiddenSet().size || (fv && fv.hidden.length))) {
      const hf = new Uint8Array(n);
      const stack = [...hiddenSet(), ...(fv ? fv.hidden : [])];
      while (stack.length) {
        const i = stack.pop();
        if (i >= n || hf[i]) continue;
        hf[i] = 1; data[i] |= 2;
        const e = byIdx.get(i);
        if (e) stack.push(...e.children);
      }
      V.hidFlags = hf;
    }
    if (fv) for (const i of fv.ghost) if (i < data.length && !(data[i] & 31)) { data[i] |= 64; V.hasGhost = true; }
    gl.bindTexture(gl.TEXTURE_2D, V.selTex);
    gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
    V.selData = data;
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.R8, w, hgt, 0, gl.RED, gl.UNSIGNED_BYTE, data);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.NEAREST);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.NEAREST);
    V.selWidth = w;
    redraw();
  }

  function niceStep(span) {
    const raw = span / 20, p = Math.pow(10, Math.floor(Math.log10(raw || 1)));
    for (const k of [1, 2, 5, 10]) if (raw <= k * p) return k * p;
    return 10 * p;
  }
  function buildGrid(bb) {
    const gl = V.gl;
    const [lo, hi] = bb;
    const span = Math.max(hi[0] - lo[0], hi[2] - lo[2], 1e-3) * 1.3;
    const step = niceStep(span);
    const cx = (lo[0] + hi[0]) / 2, cz = (lo[2] + hi[2]) / 2, y = lo[1];
    const x0 = Math.floor((cx - span / 2) / step) * step, x1 = Math.ceil((cx + span / 2) / step) * step;
    const z0 = Math.floor((cz - span / 2) / step) * step, z1 = Math.ceil((cz + span / 2) / step) * step;
    const v = [];
    for (let x = x0; x <= x1 + 1e-9; x += step) v.push(x, y, z0, x, y, z1);
    for (let z = z0; z <= z1 + 1e-9; z += step) v.push(x0, y, z, x1, y, z);
    V.gvao = gl.createVertexArray();
    gl.bindVertexArray(V.gvao);
    attr(gl, V.gprog, "aPos", new Float32Array(v), 3);
    gl.bindVertexArray(null);
    V.gcount = v.length / 3;
  }

  function camMatrices(w, hgt) {
    const c = V.cam, e = eyeOf(c);
    let near, far;
    if (V.mode !== "orbit") {
      near = 0.03;
      far = Math.max(50, V.radius * 4 + 2 * Math.hypot(e[0] - V.center[0], e[1] - V.center[1], e[2] - V.center[2]));
    } else {
      near = Math.max(c.dist * 0.002, V.radius * 1e-4);
      far = c.dist + V.radius * 4;
    }
    // up: the camera's own (orbit: any orientation, over the top or rolled); elsewhere the vertical
    const up = V.mode === "orbit" ? camBasis(c).u : [0, 1, 0];
    return { view: M.lookAt(e, c.target, up), proj: M.perspective(c.fov, w / Math.max(1, hgt), near, far) };
  }

  function resize() {
    const cv = $("in-canvas");
    const dpr = window.devicePixelRatio || 1;
    const w = Math.max(1, Math.round(cv.clientWidth * dpr)), hgt = Math.max(1, Math.round(cv.clientHeight * dpr));
    if (cv.width !== w || cv.height !== hgt) { cv.width = w; cv.height = hgt; }
  }

  function draw(pick) {
    const gl = V.gl;
    if (!gl) return;
    const cv = $("in-canvas");
    const w = cv.width, hgt = cv.height;
    const { view, proj } = camMatrices(w, hgt);
    if (!pick && V.mode === "avatar" && V.av && V.av.screen && V.av.screen.ready) renderScreenModel(gl);  // the character's screen (3D model)
    gl.viewport(0, 0, w, hgt);
    gl.clearColor(0, 0, 0, pick ? 1 : 0);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.DEPTH_TEST);
    if (!V.vao) return;
    if (V.showGrid && V.gvao && !pick) {
      gl.useProgram(V.gprog);
      gl.uniformMatrix4fv(gl.getUniformLocation(V.gprog, "uView"), false, view);
      gl.uniformMatrix4fv(gl.getUniformLocation(V.gprog, "uProj"), false, proj);
      const th = document.documentElement.dataset.theme;
      gl.uniform4fv(gl.getUniformLocation(V.gprog, "uColor"), th === "dark" || th === "etap" ? [1, 1, 1, 0.2] : [0.1, 0.15, 0.25, 0.32]);
      gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
      gl.depthMask(false);
      gl.bindVertexArray(V.gvao);
      gl.drawArrays(gl.LINES, 0, V.gcount);
      gl.depthMask(true);
      gl.disable(gl.BLEND);
    }
    gl.useProgram(V.prog);
    gl.uniformMatrix4fv(gl.getUniformLocation(V.prog, "uView"), false, view);
    gl.uniformMatrix4fv(gl.getUniformLocation(V.prog, "uProj"), false, proj);
    gl.uniform1i(gl.getUniformLocation(V.prog, "uPick"), pick ? 1 : 0);
    gl.uniform1i(gl.getUniformLocation(V.prog, "uSelW"), V.selWidth || 1);
    gl.uniform1i(gl.getUniformLocation(V.prog, "uNoSel"), 0);
    // a located object blinks (bright yellow <-> its own colour, about twice a second); otherwise the steady orange
    const bk = V.blink && !pick ? 0.5 + 0.5 * Math.cos((performance.now() - V.blink.t0) / 1000 * Math.PI * 2 * 2.2) : -1;
    gl.uniform3fv(gl.getUniformLocation(V.prog, "uHi"), bk < 0 ? [1.0, 0.55, 0.1] : [1.0, 0.92, 0.15]);
    gl.uniform1f(gl.getUniformLocation(V.prog, "uHiK"), bk < 0 ? 0.55 : 0.1 + 0.85 * bk);
    gl.activeTexture(gl.TEXTURE0);
    gl.bindTexture(gl.TEXTURE_2D, V.selTex);
    gl.uniform1i(gl.getUniformLocation(V.prog, "uSel"), 0);
    gl.bindVertexArray(V.vao);
    const uM = gl.getUniformLocation(V.prog, "uModel"), uN = gl.getUniformLocation(V.prog, "uNorm");
    const uMd = gl.getUniformLocation(V.prog, "uMode"), uGh = gl.getUniformLocation(V.prog, "uGhost");
    const geomPass = (mode, ghost) => {
      gl.uniform1i(uMd, mode); gl.uniform1i(uGh, ghost ? 1 : 0);
      gl.uniformMatrix4fv(uM, false, IDENT4);
      gl.uniformMatrix3fv(uN, false, IDENT3);
      if (V.staticCount) gl.drawElements(gl.TRIANGLES, V.staticCount, gl.UNSIGNED_INT, 0);
      for (const g of V.groups) {  // animated objects, with their node's current transform
        const w = V.scene.world[g.node];
        gl.uniformMatrix4fv(uM, false, w);
        gl.uniformMatrix3fv(uN, false, cofactor(w));
        gl.drawElements(gl.TRIANGLES, g.count, gl.UNSIGNED_INT, g.start * 4);
      }
      if (mode === 1 && V.spread && V.spread.vao) {  // the superposed wires, moved apart along their common stretch
        gl.uniform1i(uSp, 1);
        gl.uniformMatrix4fv(uM, false, IDENT4); gl.uniformMatrix3fv(uN, false, IDENT3);
        gl.bindVertexArray(V.spread.vao);
        gl.drawArrays(gl.TRIANGLES, 0, V.spread.count);
        gl.bindVertexArray(V.vao);
        gl.uniform1i(uSp, 0);
      }
    };
    // isolate: the selected object alone; X-ray: the selected object, then the rest faint (no depth written)
    const focus = V.look !== "all" && st.selected != null;
    const uSp = gl.getUniformLocation(V.prog, "uSpread");
    gl.uniform1i(uSp, 0);
    if (!focus) {
      geomPass(0, false);
      if (V.hasGhost && !pick) {  // the categories in X-ray (explorer): faint, writing no depth
        gl.enable(gl.BLEND); gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(false);
        geomPass(3, true);
        gl.depthMask(true); gl.disable(gl.BLEND);
      }
    }
    else if (V.look === "xray" && !pick) {
      // X-ray: the rest first, faint and writing no depth; then the selected object on top of it, opaque and in a
      // vivid colour, so that nothing in front of a wire dims it
      // (the canvas is transparent over the page: its alpha must add up too, else the faint objects vanish)
      gl.enable(gl.BLEND); gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(false);
      geomPass(2, true);
      gl.depthMask(true); gl.disable(gl.BLEND);
      // a glowing halo around the selected object (thin wires stay a few pixels wide otherwise), then the object
      const uGr = gl.getUniformLocation(V.prog, "uGrow"), uFl = gl.getUniformLocation(V.prog, "uFlat");
      gl.enable(gl.BLEND); gl.depthMask(false);
      gl.uniform1i(gl.getUniformLocation(V.prog, "uSelWire"), wireLike(st.selected) ? 1 : 0);
      gl.uniform1f(uGr, Math.max(0.004, V.cam.dist * 0.0035)); gl.uniform4fv(uFl, [1.0, 0.82, 0.1, 0.55]);
      geomPass(1, false);
      gl.uniform1f(uGr, 0); gl.uniform4fv(uFl, [0, 0, 0, 0]);
      gl.depthMask(true); gl.disable(gl.BLEND);
      if (bk < 0) { gl.uniform3fv(gl.getUniformLocation(V.prog, "uHi"), [1.0, 0.3, 0.0]); gl.uniform1f(gl.getUniformLocation(V.prog, "uHiK"), 0.9); }
      geomPass(1, false);
    } else if (V.look === "xray") geomPass(0, false);  // picking in X-ray: any visible object can be clicked
    else geomPass(1, false);
    gl.uniform1i(uMd, 0); gl.uniform1i(uGh, 0); gl.uniform1i(uSp, 0);
    if (V.av && !pick) drawAvatar(gl, uM, uN);
    gl.bindVertexArray(null);
    if (V.av && !pick) drawScreen(gl, view, proj);
    if (V.av && !pick) drawFov(gl, view, proj);
    if (!pick && V.ends) drawEnds(gl);
    if (!pick) {
      placeTouchLabel(view, proj); const pv = M.mul(proj, view); placeTags(pv); placeScreenTag(pv);
      for (const f of frameHooks) { try { f(pv); } catch (e) { /* an overlay never breaks the view */ } }
    }
  }

  // overlays drawn over the 3D view (annotations.js: annotation pins): called with proj x view after each frame
  const frameHooks = [(pv) => locateRing(pv), (pv) => endMarks(pv)];
  function redraw() { kick(); }

  // node index under a canvas point (CSS pixels), or null
  // a wire or a cable, told at once (no measure of its shape): synchronised as such, named as such, or already measured
  function pickWire(i) {
    if (st.enrich && st.enrich[i] && (st.enrich[i].kind === "wire" || st.enrich[i].kind === "cable")) return true;
    const e = nodeEntry(i);
    if (e && WIRE_RE.test(nodeName(e))) return true;
    cacheReset();
    return wireCache.wire.get(i) === true;
  }
  function pickAt(x, y) {
    const gl = V.gl;
    if (!gl || !V.vao) return null;
    const cv = $("in-canvas");
    resize();
    const w = cv.width, hgt = cv.height;
    if (!V.pickFb || V.pickW !== w || V.pickH !== hgt) {
      // the previous picking target (another size of the view) is freed
      if (V.pickFb) { gl.deleteFramebuffer(V.pickFb); gl.deleteTexture(V.pickTex); gl.deleteRenderbuffer(V.pickRb); }
      V.pickFb = gl.createFramebuffer();
      const tex = gl.createTexture();
      V.pickTex = tex;
      gl.bindTexture(gl.TEXTURE_2D, tex);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, w, hgt, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
      const rb = gl.createRenderbuffer();
      V.pickRb = rb;
      gl.bindRenderbuffer(gl.RENDERBUFFER, rb);
      gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT24, w, hgt);
      gl.bindFramebuffer(gl.FRAMEBUFFER, V.pickFb);
      gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
      gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, rb);
      V.pickW = w; V.pickH = hgt;
    }
    gl.bindFramebuffer(gl.FRAMEBUFFER, V.pickFb);
    draw(true);
    const dpr = w / Math.max(1, cv.clientWidth);
    // the pixel clicked; on empty space, the nearest object within a few pixels (wires drawn as lines are
    // one pixel wide: hitting one exactly is a matter of luck)
    // a wire is preferred to anything else within about 12 pixels: it can be clicked without zooming far in, even
    // lying on a plate or a device (user request 2026-11-30)
    const cx = Math.floor(x * dpr), cy = Math.floor(hgt - y * dpr - 1), r = Math.max(2, Math.round(4 * dpr)), rw = Math.max(r, Math.round(12 * dpr));
    const x0 = Math.max(0, cx - rw), y0 = Math.max(0, cy - rw), x1 = Math.min(w - 1, cx + rw), y1 = Math.min(hgt - 1, cy + rw);
    const bw = x1 - x0 + 1, bh = y1 - y0 + 1;
    const px = new Uint8Array(Math.max(1, bw * bh) * 4);
    if (bw > 0 && bh > 0) gl.readPixels(x0, y0, bw, bh, gl.RGBA, gl.UNSIGNED_BYTE, px);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    redraw();
    let id = 0, best = Infinity, wid = 0, wbest = Infinity;
    const isW = new Map();
    for (let j = 0; j < bh; j++) for (let i = 0; i < bw; i++) {
      const o = (j * bw + i) * 4, v = px[o] + (px[o + 1] << 8) + (px[o + 2] << 16);
      if (!v) continue;
      const d = (x0 + i - cx) ** 2 + (y0 + j - cy) ** 2;
      if (d < best && d <= r * r) { best = d; id = v; }
      if (d < wbest && d <= rw * rw) {
        if (!isW.has(v)) isW.set(v, pickWire(v - 1));
        if (isW.get(v)) { wbest = d; wid = v; }
      }
    }
    if (wid) id = wid;
    return id > 0 ? id - 1 : null;
  }

  function frame(bb, ms, k) {  // k: the margin around the box (1.05: tight; locating an object leaves some context)
    if (!bb) return;
    const [lo, hi] = bb;
    const r = Math.max(Math.hypot(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]) / 2, 1e-3);
    if (V.mode !== "orbit") { V.mode = "orbit"; V.keys.clear(); renderModeUI(); }
    stopTour();
    animateTo({ target: [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2], dist: r / Math.sin(V.cam.fov / 2) * (k || 1.05),
      yaw: V.cam.yaw, pitch: V.cam.dist > WALK_D * 2 ? V.cam.pitch : 0.5 }, ms);
  }
  function fitAll(ms) { frame(V.bbox, ms); }

  // ---- standard views: the 6 faces of the model and an isometric view (icon bar on the left of the view) ------
  // The viewer's frame is Y up (the file's vertical axis, detected or chosen): front = seen from +Z (glTF), right =
  // from +X, top = from above with the front at the bottom of the screen. The whole model is framed, upright.
  const FACES = { front: [0, 0], back: [Math.PI, 0], left: [-Math.PI / 2, 0], right: [Math.PI / 2, 0],
    top: [0, Math.PI / 2], bottom: [0, -Math.PI / 2], iso: [Math.PI / 4, Math.atan(1 / Math.SQRT2)] };
  function viewFace(key) {
    const f = FACES[key], bb = V.bbox;
    if (!f || !bb) return;
    const [lo, hi] = bb, r = Math.max(Math.hypot(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]) / 2, 1e-3);
    if (V.mode !== "orbit") { V.mode = "orbit"; V.keys.clear(); renderModeUI(); }
    stopTour();
    animateTo({ target: [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2], dist: r / Math.sin(V.cam.fov / 2) * 1.05,
      yaw: f[0], pitch: f[1], roll: 0 }, 500);
  }
  // a cube in oblique view (front square, back square offset up-right); the face of the view filled
  // (a hidden face -- back, left, bottom -- dashed)
  const CUBE = { front: "3,8 15,8 15,20 3,20", back: "9,3 21,3 21,15 9,15", top: "3,8 9,3 21,3 15,8",
    bottom: "3,20 9,15 21,15 15,20", right: "15,8 21,3 21,15 15,20", left: "3,8 9,3 9,15 3,20" };
  const HIDDEN_FACE = { back: 1, left: 1, bottom: 1 };
  function faceIcon(key) {
    const edges = `<path d="M3 8h12v12H3z M3 8l6-5h12l-6 5 M21 3v12l-6 5" fill="none"/><path d="M9 3v12h12 M9 15l-6 5" fill="none" stroke-dasharray="1.6 1.6" opacity=".55"/>`;
    const face = key === "iso" ? `<polygon points="${CUBE.front}" class="f"/><polygon points="${CUBE.top}" class="f t"/><polygon points="${CUBE.right}" class="f r"/>`
      : `<polygon points="${CUBE[key]}" class="f${HIDDEN_FACE[key] ? " h" : ""}"/>`;
    return `<svg viewBox="0 0 24 24" aria-hidden="true">${face}${edges}</svg>`;
  }
  function renderFaces() {
    const bar = $("in-faces");
    if (!bar) return;
    bar.setAttribute("aria-label", tr("in.faces"));
    bar.innerHTML = Object.keys(FACES).map((k) => `<button type="button" data-face="${k}" title="${h(tr("in.face." + k))}" aria-label="${h(tr("in.face." + k))}">${faceIcon(k)}</button>`).join("");
  }

  // ---- mouse: orbit / pan / zoom / pick; in visit mode: look around / go to ----------------------
  (function wireMouse() {
    const cv = $("in-canvas");
    let drag = null;
    cv.addEventListener("contextmenu", (e) => e.preventDefault());
    cv.addEventListener("pointerleave", () => { if (V.av && V.av.mouse) { V.av.mouse = null; V.av.touchDirty = true; kick(); } });
    cv.addEventListener("mousedown", (e) => { if (e.button === 1) e.preventDefault(); });  // no browser autoscroll
    cv.addEventListener("pointerdown", (e) => {
      if (V.locMark != null || V.blink) { V.locMark = null; V.blink = null; kick(); }  // a click in the view: the located mark goes
      cv.focus();
      if (e.button === 1 && V.mode === "avatar" && V.av && V.av.focus) {  // middle click on the object looked at: its schematics
        e.preventDefault();
        actLiasse(V.av.focus.node);
        return;
      }
      stopTour();
      // orbit: drag = turn about the screen's vertical / horizontal axes, Ctrl + drag = turn about the line of sight
      drag = { x: e.clientX, y: e.clientY, pan: e.button === 2 || e.button === 1 || e.shiftKey, roll: e.ctrlKey, moved: false };
      cv.setPointerCapture(e.pointerId);
    });
    cv.addEventListener("pointermove", (e) => {
      // character mode: with the laser shown, the mouse only directs the laser (dragging included: it does not
      // turn the character). Ctrl held: the mouse acts on the scene instead (drag = turn / look, double-click =
      // walk there, wheel = a step), the laser stays where it was
      if (V.mode === "avatar" && V.av && ((V.showLaser && !e.ctrlKey) || !drag)) {
        const r = cv.getBoundingClientRect(), raw = [e.clientX - r.left, e.clientY - r.top], A = V.av;
        if (!e.ctrlKey) A.mouse = raw;
        A.mouseRaw = raw;
        if (A.screen) {
          const over = !!screenHitAt(raw[0], raw[1]);
          if (over !== !!A.screen.hover) { A.screen.hover = over; view.classList.toggle("over-screen", over); }
        }
        if (V.showLaser && !e.ctrlKey) A.touchDirty = true;
        if (drag && Math.abs(e.clientX - drag.x) + Math.abs(e.clientY - drag.y) >= 3) drag.moved = true;
        kick();
        return;
      }
      if (!drag) return;
      const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
      if (!drag.moved && Math.abs(dx) + Math.abs(dy) < 3) return;
      drag.moved = true;
      V.camAnim = null;
      drag.x = e.clientX; drag.y = e.clientY;
      const c = V.cam;
      if (V.mode === "avatar" && V.av) {  // turn the character / look up and down (its eyes, or the camera behind it)
        const A = V.av;
        A.yaw -= dx * 0.005;
        A.camYaw = A.yaw;
        A.touchDirty = true;
        kick();
        if (A.view === "first") A.pitch = Math.max(-1.4, Math.min(1.4, A.pitch + dy * 0.005));
        else A.pitch3 = Math.max(-0.35, Math.min(1.35, A.pitch3 + dy * 0.005));
        syncAvatarCam();
      } else if (V.mode === "walk") {
        const eye = eyeOf(c);
        if (drag.pan) {  // step sideways / up and down
          const rt = [Math.cos(c.yaw), 0, -Math.sin(c.yaw)], k = 0.01;
          setEye([eye[0] - rt[0] * dx * k, eye[1] + dy * k, eye[2] - rt[2] * dx * k]);
        } else {  // look around (the eye stays)
          c.yaw -= dx * 0.005;
          c.pitch = Math.max(-1.5, Math.min(1.5, c.pitch + dy * 0.005));
          setEye(eye);
        }
      } else if (drag.pan) {  // move along the screen's axes (whatever the camera's orientation)
        const k = 2 * c.dist * Math.tan(c.fov / 2) / Math.max(1, cv.clientHeight), b = camBasis(c);
        c.target = [0, 1, 2].map((i) => c.target[i] - (dx * b.r[i] - dy * b.u[i]) * k);
      } else {
        // free orbit (trackball): about the screen's vertical axis (horizontal drag), its horizontal axis (vertical
        // drag, no stop at the poles), or the line of sight (Ctrl + drag) -- the three axes, none blocked
        const b = camBasis(c);
        let f = b.f, u = b.u;
        if (drag.roll) u = rotAbout(u, f, dx * 0.008);
        else {
          f = rotAbout(f, b.u, -dx * 0.008);
          const r = norm3(cross(f, u));
          f = rotAbout(f, r, -dy * 0.008); u = rotAbout(u, r, -dy * 0.008);
        }
        setCamFromBasis(c, norm3(f), norm3(u));
      }
      redraw();
    });
    cv.addEventListener("pointerup", (e) => {
      const d = drag;
      drag = null;
      if (d && !d.moved && e.button === 0 && !e.shiftKey) {
        const r = cv.getBoundingClientRect();
        if (V.placing) placeAt(e.clientX - r.left, e.clientY - r.top);
        else if (V.endPick != null && V.ends) setEndAt(e.clientX - r.left, e.clientY - r.top);
        else if (screenHitAt(e.clientX - r.left, e.clientY - r.top)) {  // a click on the character's screen: change folio, or the full viewer
          if (!screenNav(screenHitAt(e.clientX - r.left, e.clientY - r.top))) openScreenViewer();
        }
        else select(pickAt(e.clientX - r.left, e.clientY - r.top), false);
      }
    });
    cv.addEventListener("dblclick", (e) => {
      const r = cv.getBoundingClientRect();
      const x = e.clientX - r.left, y = e.clientY - r.top;
      if (V.placing) return;
      if (V.mode === "avatar") { if (!V.showLaser || e.ctrlKey) walkTo(x, y); return; }  // the mouse moves the character: laser hidden, or Ctrl held
      if (V.mode === "walk") { goToPoint(x, y); return; }
      const id = pickAt(x, y);
      if (id == null) { fitAll(); return; }
      select(id, false);
      frameNode(id);
    });
    cv.addEventListener("wheel", (e) => {
      e.preventDefault();
      stopTour();
      V.camAnim = null;
      if (V.mode === "avatar" && V.av && V.av.screen && V.av.screen.kind === "liasse" && screenHitAt(e.clientX - cv.getBoundingClientRect().left, e.clientY - cv.getBoundingClientRect().top)) {
        screenFolio(V.av.screen.i + (e.deltaY > 0 ? 1 : -1));  // the wheel on the screen: next / previous folio
      } else if (V.mode === "avatar" && V.av) avatarWheel(e.deltaY, e.ctrlKey);
      else if (V.mode === "walk") {  // step forward / backward where you look
        const f = fwdOf(V.cam), eye = eyeOf(V.cam), step = -Math.sign(e.deltaY) * Math.max(0.25, V.speed * 0.5);
        setEye([eye[0] + f[0] * step, eye[1] + f[1] * step, eye[2] + f[2] * step]);
      } else {
        V.cam.dist = Math.max(V.radius * 1e-3, Math.min(V.radius * 50, V.cam.dist * Math.exp(e.deltaY * 0.0012)));
      }
      redraw();
    }, { passive: false });
    if (typeof ResizeObserver === "function") new ResizeObserver(() => { if (!view.hidden) redraw(); }).observe(cv);
  })();

  // ---- camera: orbit around a target, or visit (walk) at eye height ------------------------
  // cam = {target, dist, yaw, pitch}: the eye is target + dist * dirOf(yaw, pitch). In visit mode
  // the target is kept WALK_D ahead of the eye, so the same maths drives both modes.
  const WALK_D = 0.05, FOV0 = 0.8;
  const REDUCED = typeof matchMedia === "function" && matchMedia("(prefers-reduced-motion: reduce)").matches;
  const dirOf = (yaw, pitch) => [Math.cos(pitch) * Math.sin(yaw), Math.sin(pitch), Math.cos(pitch) * Math.cos(yaw)];
  // the camera's axes: forward f, right r, up u -- yaw, pitch, then roll (V.cam.roll: a turn about the line of sight,
  // orbit only; 0 elsewhere). With the roll, the orbit turns freely about the 3 axes (no pole, no blocked axis).
  function camBasis(c) {
    const y = c.yaw, p = c.pitch, q = c.roll || 0;
    const f = dirOf(y, p).map((v) => -v);
    const r0 = [Math.cos(y), 0, -Math.sin(y)], u0 = [-Math.sin(p) * Math.sin(y), Math.cos(p), -Math.sin(p) * Math.cos(y)];
    const cq = Math.cos(q), sq = Math.sin(q);
    return { f, r: [0, 1, 2].map((k) => r0[k] * cq + u0[k] * sq), u: [0, 1, 2].map((k) => u0[k] * cq - r0[k] * sq) };
  }
  // yaw, pitch and roll of a camera looking along f with u up
  function setCamFromBasis(c, f, u) {
    const d = f.map((v) => -v);
    c.pitch = Math.asin(Math.max(-1, Math.min(1, d[1])));
    c.yaw = Math.atan2(d[0], d[2]);
    const y = c.yaw, p = c.pitch;
    const r0 = [Math.cos(y), 0, -Math.sin(y)], u0 = [-Math.sin(p) * Math.sin(y), Math.cos(p), -Math.sin(p) * Math.cos(y)];
    const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
    c.roll = Math.atan2(-dot(u, r0), dot(u, u0));
  }
  // v turned by angle a about the unit axis k (Rodrigues)
  function rotAbout(v, k, a) {
    const cs = Math.cos(a), sn = Math.sin(a), d = k[0] * v[0] + k[1] * v[1] + k[2] * v[2];
    const kx = [k[1] * v[2] - k[2] * v[1], k[2] * v[0] - k[0] * v[2], k[0] * v[1] - k[1] * v[0]];
    return [0, 1, 2].map((i) => v[i] * cs + kx[i] * sn + k[i] * d * (1 - cs));
  }
  const eyeOf = (c) => { const d = dirOf(c.yaw, c.pitch); return [c.target[0] + c.dist * d[0], c.target[1] + c.dist * d[1], c.target[2] + c.dist * d[2]]; };
  const fwdOf = (c) => dirOf(c.yaw, c.pitch).map((v) => -v);
  const norm3 = (v) => { const l = Math.hypot(v[0], v[1], v[2]) || 1; return [v[0] / l, v[1] / l, v[2] / l]; };
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  function setEye(e) {  // visit mode: place the eye, keep the direction
    const d = dirOf(V.cam.yaw, V.cam.pitch);
    V.cam.target = [e[0] - d[0] * V.cam.dist, e[1] - d[1] * V.cam.dist, e[2] - d[2] * V.cam.dist];
  }

  // smooth camera moves (cubic ease, shortest turn, log-scaled distance)
  function animateTo(goal, ms, done) {
    const from = { target: V.cam.target.slice(), dist: V.cam.dist, yaw: V.cam.yaw, pitch: V.cam.pitch, fov: V.cam.fov, roll: V.cam.roll || 0 };
    let dy = goal.yaw - from.yaw;
    dy = ((dy + Math.PI) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI) - Math.PI;
    // fov: a viewpoint / GLB camera brings its own lens; a plain move (fit, select) keeps the current one
    // roll: a viewpoint / GLB camera and the visit stand upright; a plain move in orbit keeps the current one
    let rollTo = goal.roll != null ? goal.roll : goal.fov != null || V.mode !== "orbit" ? 0 : from.roll;
    rollTo = from.roll + ((((rollTo - from.roll) + Math.PI) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI) - Math.PI);
    const to = { target: goal.target.slice(), dist: Math.max(1e-4, goal.dist), yaw: from.yaw + dy, pitch: goal.pitch,
      fov: goal.fov != null ? goal.fov : from.fov, roll: rollTo };
    if (typeof ms !== "number" || !isFinite(ms)) ms = 600;
    if (REDUCED || ms <= 0) { Object.assign(V.cam, to); V.camAnim = null; kick(); if (done) done(); return; }
    V.camAnim = { from, to, t0: performance.now(), ms, done };
    kick();
  }
  function stepCamAnim(now) {
    const a = V.camAnim;
    const s = Math.min(1, Math.max(0, (now - a.t0) / a.ms));
    const e = s < 0.5 ? 4 * s * s * s : 1 - Math.pow(-2 * s + 2, 3) / 2;
    const f = a.from, t = a.to;
    V.cam.target = f.target.map((v, k) => v + (t.target[k] - v) * e);
    V.cam.dist = Math.exp(Math.log(f.dist) + (Math.log(t.dist) - Math.log(f.dist)) * e);
    V.cam.yaw = f.yaw + (t.yaw - f.yaw) * e;
    V.cam.pitch = f.pitch + (t.pitch - f.pitch) * e;
    V.cam.fov = f.fov + (t.fov - f.fov) * e;
    V.cam.roll = (f.roll || 0) + ((t.roll || 0) - (f.roll || 0)) * e;
    if (s >= 1) { V.camAnim = null; if (a.done) a.done(); }
  }

  // ---- render loop: runs while something moves (camera, visit keys, animation, guided tour) --------
  function kick() {
    if (!V.gl || V.loopId) return;
    V.loopId = requestAnimationFrame(tick);
  }
  function tick(now) {
    V.loopId = 0;
    const dt = V.last ? Math.min(0.1, (now - V.last) / 1000) : 0;
    V.last = now;
    let active = false;
    if (V.camAnim) { stepCamAnim(now); active = true; }
    if (V.mode === "walk" && V.keys.size) { moveWalk(dt); active = true; }
    if (V.mode === "avatar" && V.av && !V.camAnim) { if (stepAvatar(dt)) active = true; syncAvatarCam(); }
    if (V.mode === "avatar" && V.av && V.av.screen && V.av.screen.ready) active = true;  // the model on the screen turns
    if (V.anim.playing) { stepAnim(dt); active = true; }
    if (V.blink) { if (now > V.blink.until || st.selected !== V.blink.node) V.blink = null; else active = true; }
    if (V.tour) {
      active = true;
      if (V.tour.holdUntil && now >= V.tour.holdUntil) { V.tour.holdUntil = 0; nextTourStep(); }
    }
    resize();
    draw(false);
    if (active) V.loopId = requestAnimationFrame(tick);
    else V.last = 0;
  }

  // ---- ray casting (CPU): visit "go to", floor detection, orbit target ------------------------
  function screenRay(x, y) {
    const cv = $("in-canvas");
    const w = Math.max(1, cv.clientWidth), hgt = Math.max(1, cv.clientHeight);
    const nx = 2 * x / w - 1, ny = 1 - 2 * y / hgt;
    const e = eyeOf(V.cam), f = fwdOf(V.cam);
    // the screen's axes: the camera's own in orbit (turned over or rolled), else from the vertical
    const b = V.mode === "orbit" ? camBasis(V.cam) : null;
    const r = b ? b.r : norm3(cross(f, [0, 1, 0])), u = b ? b.u : cross(r, f);
    const th = Math.tan(V.cam.fov / 2), asp = w / hgt;
    return { o: e, d: norm3([0, 1, 2].map((k) => f[k] + r[k] * nx * th * asp + u[k] * ny * th)) };
  }
  // calls cb(t, node, rawNormalWorld) for every triangle hit along o + t d (t > 0)
  function raycastEach(o, d, cb) {
    const g = V.geo;
    if (!g) return;
    const P = g.P, X = g.X, I = g.I;
    const hf = V.hidFlags;
    const test = (o, d, start, count, xf) => {
      for (let k = start; k < start + count; k += 3) {
        if (hf && hf[I[X[k]]]) continue;  // a hidden object
        const a = X[k] * 3, b = X[k + 1] * 3, c = X[k + 2] * 3;
        const e1x = P[b] - P[a], e1y = P[b + 1] - P[a + 1], e1z = P[b + 2] - P[a + 2];
        const e2x = P[c] - P[a], e2y = P[c + 1] - P[a + 1], e2z = P[c + 2] - P[a + 2];
        const px = d[1] * e2z - d[2] * e2y, py = d[2] * e2x - d[0] * e2z, pz = d[0] * e2y - d[1] * e2x;
        const det = e1x * px + e1y * py + e1z * pz;
        if (Math.abs(det) < 1e-12) continue;
        const inv = 1 / det;
        const tx = o[0] - P[a], ty = o[1] - P[a + 1], tz = o[2] - P[a + 2];
        const u = (tx * px + ty * py + tz * pz) * inv;
        if (u < 0 || u > 1) continue;
        const qx = ty * e1z - tz * e1y, qy = tz * e1x - tx * e1z, qz = tx * e1y - ty * e1x;
        const v = (d[0] * qx + d[1] * qy + d[2] * qz) * inv;
        if (v < 0 || u + v > 1) continue;
        const t = (e2x * qx + e2y * qy + e2z * qz) * inv;
        if (t <= 1e-6) continue;
        let n = [e1y * e2z - e1z * e2y, e1z * e2x - e1x * e2z, e1x * e2y - e1y * e2x];
        if (xf) { const cf = cofactor(xf); n = [cf[0] * n[0] + cf[3] * n[1] + cf[6] * n[2], cf[1] * n[0] + cf[4] * n[1] + cf[7] * n[2], cf[2] * n[0] + cf[5] * n[1] + cf[8] * n[2]]; }
        cb(t, I[X[k]], norm3(n));
      }
    };
    test(o, d, 0, g.staticCount, null);
    for (const gr of g.groups) {
      const w = V.scene.world[gr.node], inv = M.invert(w);
      if (!inv) continue;
      test(M.apply(inv, o), M.applyDir(inv, d), gr.start, gr.count, w);
    }
  }
  function raycast(o, d) {
    let best = null;
    raycastEach(o, d, (t, node, n) => { if (!best || t < best.t) best = { t, node, n }; });
    if (!best) return null;
    const facing = best.n[0] * d[0] + best.n[1] * d[1] + best.n[2] * d[2] > 0 ? best.n.map((v) => -v) : best.n;
    return { t: best.t, node: best.node, normal: facing, p: [o[0] + d[0] * best.t, o[1] + d[1] * best.t, o[2] + d[2] * best.t] };
  }
  // the floor under (x, z): the lowest upward-facing surface, else the bottom of the model
  function floorAt(x, z) {
    const top = V.bbox[1][1] + 1;
    let y = null;
    raycastEach([x, top, z], [0, -1, 0], (t, node, n) => { if (n[1] > 0.5) { const h = top - t; if (y == null || h < y) y = h; } });
    return y == null ? V.bbox[0][1] : y;
  }

  // ---- modes ----------------------------------------------------------------------------------
  function setMode(mode) {
    if (!st.model || !V.geo) return;
    if (mode === "avatar") {  // go back to the character; already with it (or none yet): place it
      if (V.mode === "avatar" || !V.av) startPlacing(); else enterAvatar();
      return;
    }
    if (V.placing) { V.placing = false; renderModeUI(); }
    if (mode === V.mode) return;
    if (V.av) V.av.aimMode = false;
    stopTour();
    V.keys.clear();
    const A = V.mode === "avatar" ? V.av : null;
    if (mode === "walk") {
      // stand where the orbit was looking, on the floor, eyes at 1.70 m, looking straight ahead
      // (from the character: through its eyes)
      const c = V.cam, yaw = A ? A.yaw : c.yaw, pitch = A && A.view === "first" ? A.pitch : 0;
      const eye = A ? [A.pos[0], A.pos[1] + V.eyeH, A.pos[2]] : [c.target[0], floorAt(c.target[0], c.target[2]) + V.eyeH, c.target[2]];
      const d = dirOf(yaw, pitch);
      V.mode = "walk";
      animateTo({ target: [eye[0] - d[0] * WALK_D, eye[1] - d[1] * WALK_D, eye[2] - d[2] * WALK_D], dist: WALK_D, yaw, pitch }, 900);
    } else if (A) {
      // orbit around the character (it stays in the scene)
      V.mode = "orbit";
      animateTo({ target: [A.pos[0], A.pos[1] + V.eyeH * 0.55, A.pos[2]], dist: Math.max(4, Math.min(V.radius, 12)), yaw: A.yaw, pitch: 0.45 }, 800);
    } else {
      // orbit around what is ahead (the eye does not move)
      const e = eyeOf(V.cam), f = fwdOf(V.cam), hit = raycast(e, f);
      const dist = hit && hit.t < V.radius * 3 ? Math.max(hit.t, 0.5) : Math.max(3, V.radius * 0.3);
      V.mode = "orbit";
      Object.assign(V.cam, { target: [e[0] + f[0] * dist, e[1] + f[1] * dist, e[2] + f[2] * dist], dist });
      kick();
    }
    renderModeUI();
  }

  function moveWalk(dt) {
    const sp = V.speed * (V.run ? 3 : 1) * dt, y = V.cam.yaw;
    const fw = [-Math.sin(y), 0, -Math.cos(y)], rt = [Math.cos(y), 0, -Math.sin(y)];
    const v = [0, 0, 0];
    const add = (a, s) => { v[0] += a[0] * s; v[1] += a[1] * s; v[2] += a[2] * s; };
    if (V.keys.has("f")) add(fw, 1);
    if (V.keys.has("b")) add(fw, -1);
    if (V.keys.has("r")) add(rt, 1);
    if (V.keys.has("l")) add(rt, -1);
    if (V.keys.has("u")) v[1] += 1;
    if (V.keys.has("d")) v[1] -= 1;
    const l = Math.hypot(v[0], v[1], v[2]);
    if (!l) return;
    V.cam.target = V.cam.target.map((c, k) => c + v[k] / l * sp);
  }

  // visit: double-click = go there (a floor: stand on it; a wall or an object: stop 1 m before it)
  function goToPoint(x, y) {
    const ray = screenRay(x, y), hit = raycast(ray.o, ray.d);
    if (!hit) return false;
    let eye;
    if (hit.normal[1] > 0.7) eye = [hit.p[0], hit.p[1] + V.eyeH, hit.p[2]];
    else {
      const hz = norm3([ray.d[0], 0, ray.d[2]]), cur = eyeOf(V.cam);
      eye = [hit.p[0] - hz[0], cur[1], hit.p[2] - hz[2]];
    }
    const d = dirOf(V.cam.yaw, V.cam.pitch);
    animateTo({ target: [eye[0] - d[0] * WALK_D, eye[1] - d[1] * WALK_D, eye[2] - d[2] * WALK_D], dist: WALK_D, yaw: V.cam.yaw, pitch: V.cam.pitch }, 800);
    return true;
  }

  // ---- character: a mannequin placed on a floor and walked through the scene, eyes at V.eyeH ------------
  // P (or the "Character" button) then a click on a floor places it, facing the way the camera looks.
  // It stands on the floors of the model (steps up to STEP_UP, follows stairs down, falls from an edge,
  // the grid plane under the model is a floor too), is stopped by walls (horizontal rays at knee, hip,
  // chest and head height, then slides along them) and is seen through its eyes (1st person) or followed
  // from behind (3rd person, the camera comes closer when a wall is in between). Collisions use a grid
  // index of the fixed triangles in plan (x, z), built on first use; animated objects are tested directly.
  const STEP_UP = 0.4, BODY_R = 0.25, GRAV = 9.81, EYE_KEY = "electra.insight.eye";
  try { const e = Number(localStorage.getItem(EYE_KEY)); if (e >= 1 && e <= 2.2) V.eyeH = e; } catch (e) { /* default 1.70 m */ }

  // ---- spatial index of the fixed triangles: a bounding volume hierarchy (BVH), built on first use ----------
  // (a plan grid put every triangle of a detailed cabinet in the same few columns: each ray of the character
  // -- floor, walls, what it touches or looks at, the field of view -- tested them all, at every frame)
  function buildIndex() {
    const g = V.geo;
    if (!g) return null;
    const P = g.P, X = g.X, nt = g.staticCount / 3;
    const tmin = new Float32Array(nt * 3), tmax = new Float32Array(nt * 3), cen = new Float32Array(nt * 3), ids = new Uint32Array(nt);
    for (let t = 0; t < nt; t++) {
      const a = X[t * 3] * 3, b = X[t * 3 + 1] * 3, c = X[t * 3 + 2] * 3;
      for (let k = 0; k < 3; k++) {
        const lo = Math.min(P[a + k], P[b + k], P[c + k]), hi = Math.max(P[a + k], P[b + k], P[c + k]);
        tmin[t * 3 + k] = lo; tmax[t * 3 + k] = hi; cen[t * 3 + k] = (lo + hi) / 2;
      }
      ids[t] = t;
    }
    let cap = Math.max(16, Math.ceil(nt / 2)), n = 0;
    let bb = new Float32Array(cap * 6), lft = new Int32Array(cap), cnt = new Int32Array(cap);  // leaf: lft = first, cnt > 0; inner: lft = left child (right = lft + 1)
    const grow = () => {
      cap *= 2;
      const b2 = new Float32Array(cap * 6); b2.set(bb); bb = b2;
      const l2 = new Int32Array(cap); l2.set(lft); lft = l2;
      const c2 = new Int32Array(cap); c2.set(cnt); cnt = c2;
    };
    const alloc = () => { if (n >= cap) grow(); return n++; };
    const LEAF = 6;
    const root = alloc(), stack = [[root, 0, nt, 0]];
    while (stack.length) {
      const [nd, s0, s1, depth] = stack.pop();
      let x0 = Infinity, y0 = Infinity, z0 = Infinity, x1 = -Infinity, y1 = -Infinity, z1 = -Infinity;
      let cx0 = Infinity, cy0 = Infinity, cz0 = Infinity, cx1 = -Infinity, cy1 = -Infinity, cz1 = -Infinity;
      for (let i = s0; i < s1; i++) {
        const t = ids[i] * 3;
        if (tmin[t] < x0) x0 = tmin[t]; if (tmin[t + 1] < y0) y0 = tmin[t + 1]; if (tmin[t + 2] < z0) z0 = tmin[t + 2];
        if (tmax[t] > x1) x1 = tmax[t]; if (tmax[t + 1] > y1) y1 = tmax[t + 1]; if (tmax[t + 2] > z1) z1 = tmax[t + 2];
        if (cen[t] < cx0) cx0 = cen[t]; if (cen[t + 1] < cy0) cy0 = cen[t + 1]; if (cen[t + 2] < cz0) cz0 = cen[t + 2];
        if (cen[t] > cx1) cx1 = cen[t]; if (cen[t + 1] > cy1) cy1 = cen[t + 1]; if (cen[t + 2] > cz1) cz1 = cen[t + 2];
      }
      bb.set([x0, y0, z0, x1, y1, z1], nd * 6);
      const count = s1 - s0;
      if (count <= LEAF || depth > 60) { lft[nd] = s0; cnt[nd] = count; continue; }
      const ex = cx1 - cx0, ey = cy1 - cy0, ez = cz1 - cz0, ax = ex >= ey && ex >= ez ? 0 : ey >= ez ? 1 : 2;
      const mid = ax === 0 ? (cx0 + cx1) / 2 : ax === 1 ? (cy0 + cy1) / 2 : (cz0 + cz1) / 2;
      let i = s0, j = s1 - 1;
      while (i <= j) {
        if (cen[ids[i] * 3 + ax] < mid) i++;
        else { const tt = ids[i]; ids[i] = ids[j]; ids[j] = tt; j--; }
      }
      let m = i;
      if (m === s0 || m === s1) {  // all centres at the same place along every axis: split the list in two
        if (count <= 64) { lft[nd] = s0; cnt[nd] = count; continue; }
        m = (s0 + s1) >> 1;
      }
      const l = alloc(); alloc();  // the right child is l + 1
      lft[nd] = l; cnt[nd] = 0;
      stack.push([l, s0, m, depth + 1], [l + 1, m, s1, depth + 1]);
    }
    return { bb, lft, cnt, ids, nodes: n, stack: new Int32Array(256) };
  }

  // every triangle hit along o + t d, 0 < t <= maxT: cb(t, rawNormalWorld, node); cb may return a smaller
  // maxT (the nearest hit kept so far): farther boxes are then skipped
  function idxHits(o, d, maxT, cb) {
    const g = V.geo;
    if (!g) return;
    const ix = V.idx || (V.idx = buildIndex());
    if (!ix) return;
    const P = g.P, X = g.X;
    let lim = maxT;
    const hf = V.hidFlags;
    const tri = (o, d, k, xf) => {
      if (hf && hf[g.I[X[k]]]) return;  // a hidden object
      const a = X[k] * 3, b = X[k + 1] * 3, c = X[k + 2] * 3;
      const e1x = P[b] - P[a], e1y = P[b + 1] - P[a + 1], e1z = P[b + 2] - P[a + 2];
      const e2x = P[c] - P[a], e2y = P[c + 1] - P[a + 1], e2z = P[c + 2] - P[a + 2];
      const px = d[1] * e2z - d[2] * e2y, py = d[2] * e2x - d[0] * e2z, pz = d[0] * e2y - d[1] * e2x;
      const det = e1x * px + e1y * py + e1z * pz;
      if (Math.abs(det) < 1e-12) return;
      const inv = 1 / det, tx = o[0] - P[a], ty = o[1] - P[a + 1], tz = o[2] - P[a + 2];
      const u = (tx * px + ty * py + tz * pz) * inv;
      if (u < 0 || u > 1) return;
      const qx = ty * e1z - tz * e1y, qy = tz * e1x - tx * e1z, qz = tx * e1y - ty * e1x;
      const v = (d[0] * qx + d[1] * qy + d[2] * qz) * inv;
      if (v < 0 || u + v > 1) return;
      const t = (e2x * qx + e2y * qy + e2z * qz) * inv;
      if (t <= 1e-6 || t > lim) return;
      let n = [e1y * e2z - e1z * e2y, e1z * e2x - e1x * e2z, e1x * e2y - e1y * e2x];
      if (xf) { const cf = cofactor(xf); n = [cf[0] * n[0] + cf[3] * n[1] + cf[6] * n[2], cf[1] * n[0] + cf[4] * n[1] + cf[7] * n[2], cf[2] * n[0] + cf[5] * n[1] + cf[8] * n[2]]; }
      const r = cb(t, norm3(n), g.I[X[k]]);
      if (typeof r === "number" && r < lim) lim = r;
    };
    if (ix.nodes) {
      const bb = ix.bb, lft = ix.lft, cnt = ix.cnt, ids = ix.ids;
      const idx = 1 / d[0], idy = 1 / d[1], idz = 1 / d[2];
      // entry distance of the ray into node k's box, or Infinity
      const enter = (k) => {
        const q = k * 6;
        let t0 = (bb[q] - o[0]) * idx, t1 = (bb[q + 3] - o[0]) * idx;
        if (t0 > t1) { const w = t0; t0 = t1; t1 = w; }
        let u0 = (bb[q + 1] - o[1]) * idy, u1 = (bb[q + 4] - o[1]) * idy;
        if (u0 > u1) { const w = u0; u0 = u1; u1 = w; }
        if (u0 > t0) t0 = u0; if (u1 < t1) t1 = u1;
        let v0 = (bb[q + 2] - o[2]) * idz, v1 = (bb[q + 5] - o[2]) * idz;
        if (v0 > v1) { const w = v0; v0 = v1; v1 = w; }
        if (v0 > t0) t0 = v0; if (v1 < t1) t1 = v1;
        if (t0 !== t0) t0 = 0; if (t1 !== t1) t1 = Infinity;  // 0 * Infinity (ray in a face plane)
        return t1 >= Math.max(t0, 0) && t0 <= lim ? Math.max(t0, 0) : Infinity;
      };
      let stack = ix.stack, sp = 0;
      if (enter(0) !== Infinity) stack[sp++] = 0;
      while (sp) {
        const k = stack[--sp];
        if (cnt[k] > 0) { for (let i = lft[k], e = lft[k] + cnt[k]; i < e; i++) tri(o, d, ids[i] * 3, null); continue; }
        const a = lft[k], b = a + 1, ta = enter(a), tb = enter(b);
        if (sp + 2 >= stack.length) { const s2 = new Int32Array(stack.length * 2); s2.set(stack); stack = ix.stack = s2; }
        if (ta <= tb) { if (tb !== Infinity) stack[sp++] = b; if (ta !== Infinity) stack[sp++] = a; }  // the nearer box first
        else { if (ta !== Infinity) stack[sp++] = a; stack[sp++] = b; }
      }
    }
    for (const gr of g.groups) {
      const w = V.scene.world[gr.node], inv = M.invert(w);
      if (!inv) continue;
      const lo = M.apply(inv, o), ld = M.applyDir(inv, d);
      for (let k = gr.start; k < gr.start + gr.count; k += 3) tri(lo, ld, k, w);
    }
  }
  // nearest hit within maxT (normal turned against the ray), optionally filtered on that normal
  function idxRay(o, d, maxT, accept) {
    let best = null;
    idxHits(o, d, maxT, (t, n, node) => {
      if (best && t >= best.t) return undefined;
      const f = n[0] * d[0] + n[1] * d[1] + n[2] * d[2] > 0 ? [-n[0], -n[1], -n[2]] : n;
      if (!accept || accept(f)) { best = { t, n: f, node: Math.round(node) }; return t; }
      return undefined;
    });
    return best;
  }
  const baseY = () => (V.bbox ? V.bbox[0][1] : 0);
  // the floor under the feet: the highest walkable surface at most STEP_UP above y, else the grid plane
  function groundAt(x, y, z) {
    const top = y + STEP_UP, base = baseY();
    const hit = idxRay([x, top, z], [0, -1, 0], Math.max(0, top - base) + 0.01, (n) => n[1] > 0.5);
    return hit ? Math.max(top - hit.t, base) : base;
  }
  // nearest wall along dir (horizontal, unit) within len, probed at body heights (steps and ramps let through)
  function wallAhead(p, dir, len) {
    const s = V.eyeH / 1.7, rt = [-dir[2], 0, dir[0]];
    let best = null;
    for (const [off, hgt] of [[0, STEP_UP + 0.02], [0, 0.9 * s], [0, 1.45 * s], [0, 1.78 * s], [0.18, 0.95 * s], [-0.18, 0.95 * s]]) {
      const hit = idxRay([p[0] + rt[0] * off, p[1] + hgt, p[2] + rt[2] * off], dir, len, (n) => n[1] < 0.6);
      if (hit && (!best || hit.t < best.t)) best = hit;
    }
    return best;
  }
  // horizontal move [dx, dz] with collisions: stop BODY_R before a wall and slide along it
  function slideMove(p, mx, mz) {
    let x = p[0], z = p[2];
    for (let pass = 0; pass < 2; pass++) {
      const len = Math.hypot(mx, mz);
      if (len < 1e-6) break;
      const hit = wallAhead([x, p[1], z], [mx / len, 0, mz / len], len + BODY_R);
      if (!hit) { x += mx; z += mz; break; }
      const k = Math.min(len, Math.max(0, hit.t - BODY_R)) / len;
      x += mx * k; z += mz * k;
      const nl = Math.hypot(hit.n[0], hit.n[2]);
      if (nl < 1e-6) break;
      const nx = hit.n[0] / nl, nz = hit.n[2] / nl, rx = mx * (1 - k), rz = mz * (1 - k), dot = rx * nx + rz * nz;
      mx = rx - nx * dot; mz = rz - nz * dot;
    }
    return [x, z];
  }
  function settle(A, dt) {  // feet on the floor: stairs up and down, fall from an edge
    const g = groundAt(A.pos[0], A.pos[1], A.pos[2]);
    if (!A.vy && g >= A.pos[1] - STEP_UP) { A.pos[1] = g; return false; }
    A.vy -= GRAV * dt;
    A.pos[1] += A.vy * dt;
    if (A.pos[1] <= g) { A.pos[1] = g; A.vy = 0; return false; }
    return true;
  }

  // one frame of the character: left / right turn it (body and view), so it always walks ahead;
  // forward / back along where it faces; or walking to a double-clicked point
  const TURN = 1.8;  // rad/s (about 100°/s), × 1.5 with Shift
  function stepAvatar(dt) {
    const A = V.av;
    if (A.aimMode) {  // laser mode: the character stays, the keys (or the mouse) aim the laser
      if (A.aimScreen) { aimAtScreen(A, A.aimScreen[0], A.aimScreen[1]); A.aimScreen = null; A.touchDirty = true; }
      const aiming = stepAim(A, dt);
      if (A.touchDirty) { A.touchDirty = false; updateTouch(A); }
      const armMoving = stepArm(A, dt);
      if (A.camYaw == null) A.camYaw = A.yaw;
      return aiming || armMoving;
    }
    const k = V.keys;
    const look = (k.has("d") ? 1 : 0) - (k.has("u") ? 1 : 0);  // R / F, Page up / down: look up / down
    if (look && dt > 0) {
      if (A.view === "first") A.pitch = Math.max(-1.4, Math.min(1.4, A.pitch + look * 1.0 * dt));
      else A.pitch3 = Math.max(-0.35, Math.min(1.35, A.pitch3 + look * 1.0 * dt));
      A.touchDirty = true;
    }
    const turn = (k.has("l") ? 1 : 0) - (k.has("r") ? 1 : 0);
    if (turn) A.yaw += turn * TURN * (V.run ? 1.5 : 1) * dt;
    let dx = 0, dz = 0;
    const fw = [-Math.sin(A.yaw), -Math.cos(A.yaw)];
    if (k.has("f")) { dx += fw[0]; dz += fw[1]; }
    if (k.has("b")) { dx -= fw[0]; dz -= fw[1]; }
    const keyed = !!(dx || dz) || !!turn || !!look;
    if (keyed) { A.goal = null; A.path = null; A.goalYaw = null; }
    else if (A.goal) {
      const gx = A.goal[0] - A.pos[0], gz = A.goal[2] - A.pos[2], gd = Math.hypot(gx, gz);
      if (gd < 0.1) {  // reached: the next point of the path, or the end (facing the object)
        A.goal = A.path && A.path.length ? A.path.shift() : null;
        if (!A.goal && A.goalYaw != null) {
          A.yaw = A.goalYaw; A.camYaw = A.goalYaw; A.goalYaw = null; A.touchDirty = true;
          if (A.goalPitch != null && A.view === "first") A.pitch = A.goalPitch;
          A.goalPitch = null;
        }
      }
      else {  // turn towards it, walk once roughly facing it
        let dy = Math.atan2(-gx, -gz) - A.yaw;
        dy = ((dy + Math.PI) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI) - Math.PI;
        A.yaw += Math.sign(dy) * Math.min(Math.abs(dy), 3.5 * dt);
        if (Math.abs(dy) < 0.6) { dx = gx; dz = gz; }
      }
    }
    if (dt > 0 && (dx || dz)) {
      const l = Math.hypot(dx, dz);
      let step = V.speed * (V.run ? 2.5 : 1) * dt;
      if (!keyed && A.goal) step = Math.min(step, Math.hypot(A.goal[0] - A.pos[0], A.goal[2] - A.pos[2]));
      const [nx, nz] = slideMove(A.pos, dx / l * step, dz / l * step);
      const moved = Math.hypot(nx - A.pos[0], nz - A.pos[2]);
      A.pos[0] = nx; A.pos[2] = nz;
      if (!keyed && A.goal) {  // blocked on the way: give up
        A.stuck = moved < step * 0.2 ? A.stuck + dt : 0;
        if (A.stuck > 0.5) { A.goal = null; A.path = null; A.goalYaw = null; A.stuck = 0; }
      }
      settle(A, dt);
    } else if (dt > 0 && A.vy) settle(A, dt);
    if (keyed || A.goal || A.vy || A.touchDirty) {
      // what it touches / looks at / sees: about 12 times a second while it moves, at once when it stops
      const now = performance.now(), moving = keyed || !!A.goal || !!A.vy;
      if (!moving || !A.lastTouch || now - A.lastTouch > 80) { A.touchDirty = false; A.lastTouch = now; updateTouch(A); }
      else A.touchDirty = true;
    }
    const armMoving = stepArm(A, dt);
    // 3rd person: the camera follows the heading with a short delay, so the character is seen pivoting
    if (A.camYaw == null) A.camYaw = A.yaw;
    const lag = ((A.yaw - A.camYaw + Math.PI) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI) - Math.PI;
    A.camYaw = Math.abs(lag) < 1e-3 ? A.yaw : A.camYaw + lag * (1 - Math.exp(-dt * 3.5));
    return keyed || !!A.goal || !!A.vy || Math.abs(lag) >= 1e-3 || armMoving || !!A.touchDirty;
  }

  // the camera from the character: its eyes, or behind it looking at its head
  function avatarPose() {
    const A = V.av, head = [A.pos[0], A.pos[1] + V.eyeH, A.pos[2]];
    if (A.view === "first") {
      const d = dirOf(A.yaw, A.pitch);
      return { target: [head[0] - d[0] * WALK_D, head[1] - d[1] * WALK_D, head[2] - d[2] * WALK_D], dist: WALK_D, yaw: A.yaw, pitch: A.pitch };
    }
    const cy = A.camYaw == null ? A.yaw : A.camYaw;
    const d = dirOf(cy, A.pitch3), hit = idxRay(head, d, A.dist3, null);
    return { target: head, dist: hit ? Math.max(0.35, hit.t - 0.2) : A.dist3, yaw: cy, pitch: A.pitch3 };
  }
  function syncAvatarCam() { if (V.av) Object.assign(V.cam, avatarPose()); }
  function enterAvatar(ms) {
    stopTour();
    if (V.av) V.av.aimMode = false;
    clearTimeout(flashHint.t);
    $("in-hint").classList.remove("err", "note");
    V.keys.clear();
    V.placing = false;
    V.mode = "avatar";
    animateTo(avatarPose(), ms == null ? 900 : ms);
    renderModeUI();
  }
  function setAvatarView(v) {
    if (!V.av) return;
    V.av.view = v;
    V.av.touchDirty = true;
    if (V.mode === "avatar") animateTo(avatarPose(), 500);
    renderModeUI();
  }
  function avatarWheel(deltaY, ctrl) {
    const A = V.av;
    // Ctrl + wheel: a step forward / back, through its eyes or seen from behind; the wheel alone: the camera
    // distance behind it (3rd person), or a step through its eyes when the laser is hidden
    if (!ctrl && A.view === "third") { A.dist3 = Math.max(1, Math.min(15, A.dist3 * Math.exp(deltaY * 0.0012))); syncAvatarCam(); return; }
    if (V.showLaser && !ctrl) return;
    const step = -Math.sign(deltaY) * Math.max(0.25, V.speed * 0.5);
    [A.pos[0], A.pos[2]] = slideMove(A.pos, -Math.sin(A.yaw) * step, -Math.cos(A.yaw) * step);
    settle(A, 0.05);
    A.touchDirty = true;
    syncAvatarCam();
    kick();
  }

  // a point on the floor under a canvas point: a floor hit, just before a wall / an object, or the grid plane
  function floorPointAt(x, y) {
    const ray = screenRay(x, y), hit = raycast(ray.o, ray.d);
    if (hit && hit.normal[1] > 0.5) return hit.p;
    if (hit) {
      const hz = norm3([ray.d[0], 0, ray.d[2]]), m = BODY_R + 0.15;
      return [hit.p[0] - hz[0] * m, hit.p[1], hit.p[2] - hz[2] * m];
    }
    if (ray.d[1] < -1e-6) {
      const t = (baseY() - ray.o[1]) / ray.d[1];
      const q = [ray.o[0] + ray.d[0] * t, baseY(), ray.o[2] + ray.d[2] * t], [lo, hi] = V.bbox;
      const m = Math.max(5, 0.3 * Math.max(hi[0] - lo[0], hi[2] - lo[2]));  // on the grid, not at the horizon
      if (t > 0 && q[0] > lo[0] - m && q[0] < hi[0] + m && q[2] > lo[2] - m && q[2] < hi[2] + m) return q;
    }
    return null;
  }
  // take the character away: the view stays where it is, in orbit around the place it stood
  function removeAvatar() {
    const A = V.av;
    if (!A) return;
    if (A.screen) closeScreen(true);
    if (LIA.open) closeLiasse();
    V.placing = false; V.keys.clear();
    if (V.mode === "avatar") {
      V.mode = "orbit";
      animateTo({ target: [A.pos[0], A.pos[1] + V.eyeH * 0.55, A.pos[2]], dist: Math.max(4, Math.min(V.radius, 12)), yaw: A.yaw, pitch: 0.45 }, 600);
    }
    V.av = null;
    $("in-touch").hidden = true;
    $("in-tags").innerHTML = ""; $("in-tags")._objs = [];
    view.classList.remove("over-screen");
    renderModeUI(); renderStage(); kick();
    if ($("in-sel") && st.model) $("in-sel").innerHTML = selHtml();
    flashHint(tr("in.av.removed"), true);
  }
  function startPlacing() {
    if (!st.model || !V.geo) return;
    stopTour();
    V.keys.clear();
    if (!V.idx) V.idx = buildIndex();
    V.placing = true;
    renderModeUI();
    $("in-canvas").focus();
  }
  function cancelPlacing() {
    if (!V.placing) return;
    V.placing = false;
    renderModeUI();
  }
  function flashHint(msg, note) {  // a short message over the view (an error, or a note)
    const el = $("in-hint");
    el.textContent = msg; el.hidden = false; el.classList.remove("err", "note"); el.classList.add(note ? "note" : "err");
    clearTimeout(flashHint.t);
    flashHint.t = setTimeout(() => { el.classList.remove("err", "note"); renderModeUI(); }, note ? 1500 : 2500);
  }
  function placeAt(x, y) {
    const p = floorPointAt(x, y);
    if (!p) { flashHint(tr("in.av.noground")); return; }
    const prev = V.av;
    V.av = { pos: [p[0], 0, p[2]], yaw: V.cam.yaw, pitch: 0, pitch3: prev ? prev.pitch3 : 0.3, dist3: prev ? prev.dist3 : 3.5,
      vy: 0, view: prev ? prev.view : "first", goal: null, stuck: 0, arm: 0, armT: 0, touch: null, focus: null, touchDirty: true };
    V.av.pos[1] = groundAt(p[0], p[1] + 0.05, p[2]);
    renderTouchLabel();
    enterAvatar(900);
  }
  // double-click (laser hidden, or Ctrl held): the character is put there at once, no walk; it keeps its heading
  function walkTo(x, y) {
    const A = V.av, p = A && floorPointAt(x, y);
    if (!p) return;
    A.goal = null; A.path = null; A.goalYaw = null; A.stuck = 0; A.vy = 0;
    A.pos = [p[0], groundAt(p[0], p[1] + 0.05, p[2]), p[2]];
    A.touchDirty = true;
    V.camAnim = null;
    syncAvatarCam();
    kick();
  }

  // the mannequin (1 unit = 1 m for eyes at 1.70 m, feet at the origin, facing -Z), with a ring on the floor
  function avatarMesh() {  // { body, arm }: the right arm is apart, it pivots at the shoulder
    let P = [], N = [], C = [], X = [];
    const pack = () => ({ P: new Float32Array(P), N: new Float32Array(N), C: new Float32Array(C), X: new Uint16Array(X) });
    const vtx = (p, n, c) => { P.push(p[0], p[1], p[2]); N.push(n[0], n[1], n[2]); C.push(c[0], c[1], c[2]); return P.length / 3 - 1; };
    const tube = (x, z, y0, y1, rx0, rz0, rx1, rz1, col, caps = true, seg = 16) => {
      const b = P.length / 3, slope = ((rx0 - rx1) + (rz0 - rz1)) / 2 / (y1 - y0);
      for (let i = 0; i <= seg; i++) {
        const a = i / seg * 2 * Math.PI, ca = Math.cos(a), sa = Math.sin(a);
        const n = norm3([ca / (rx0 + rx1), slope / (rx0 + rz0 + rx1 + rz1), sa / (rz0 + rz1)]);
        vtx([x + ca * rx0, y0, z + sa * rz0], n, col); vtx([x + ca * rx1, y1, z + sa * rz1], n, col);
      }
      for (let i = 0; i < seg; i++) { const a = b + i * 2; X.push(a, a + 2, a + 1, a + 1, a + 2, a + 3); }
      if (caps) for (const [y, rx, rz, ny] of [[y0, rx0, rz0, -1], [y1, rx1, rz1, 1]]) {
        const c = vtx([x, y, z], [0, ny, 0], col);
        for (let i = 0; i <= seg; i++) { const a = i / seg * 2 * Math.PI; vtx([x + Math.cos(a) * rx, y, z + Math.sin(a) * rz], [0, ny, 0], col); }
        for (let i = 0; i < seg; i++) X.push(c, c + 1 + i, c + 2 + i);
      }
    };
    const blob = (cx, cy, cz, rx, ry, rz, col, lat1 = Math.PI, seg = 16, rings = 10) => {
      const b = P.length / 3;
      for (let j = 0; j <= rings; j++) {
        const th = lat1 * j / rings, s = Math.sin(th), c = Math.cos(th);
        for (let i = 0; i <= seg; i++) {
          const a = i / seg * 2 * Math.PI, ux = s * Math.cos(a), uz = s * Math.sin(a);
          vtx([cx + ux * rx, cy + c * ry, cz + uz * rz], norm3([ux / rx, c / ry, uz / rz]), col);
        }
      }
      for (let j = 0; j < rings; j++) for (let i = 0; i < seg; i++) { const a = b + j * (seg + 1) + i, d = a + seg + 1; X.push(a, d, a + 1, a + 1, d, d + 1); }
    };
    const box = (x0, y0, z0, x1, y1, z1, col) => {
      for (const [n, q] of [[[1, 0, 0], [[x1, y0, z0], [x1, y1, z0], [x1, y1, z1], [x1, y0, z1]]], [[-1, 0, 0], [[x0, y0, z0], [x0, y0, z1], [x0, y1, z1], [x0, y1, z0]]],
        [[0, 1, 0], [[x0, y1, z0], [x0, y1, z1], [x1, y1, z1], [x1, y1, z0]]], [[0, -1, 0], [[x0, y0, z0], [x1, y0, z0], [x1, y0, z1], [x0, y0, z1]]],
        [[0, 0, 1], [[x0, y0, z1], [x1, y0, z1], [x1, y1, z1], [x0, y1, z1]]], [[0, 0, -1], [[x0, y0, z0], [x0, y1, z0], [x1, y1, z0], [x1, y0, z0]]]]) {
        const b = P.length / 3;
        for (const p of q) vtx(p, n, col);
        X.push(b, b + 1, b + 2, b, b + 2, b + 3);
      }
    };
    const VEST = [1.0, 0.5, 0.08], TROU = [0.16, 0.22, 0.36], SHIRT = [0.24, 0.34, 0.52], SKIN = [0.86, 0.68, 0.55],
      DARK = [0.12, 0.12, 0.14], HAT = [0.96, 0.96, 0.93], BAND = [0.86, 0.88, 0.9], RING = [0.15, 0.45, 0.95];
    // position ring and heading arrow on the floor
    const rb = P.length / 3, seg = 32;
    for (let i = 0; i <= seg; i++) {
      const a = i / seg * 2 * Math.PI;
      vtx([Math.cos(a) * 0.3, 0.012, Math.sin(a) * 0.3], [0, 1, 0], RING); vtx([Math.cos(a) * 0.36, 0.012, Math.sin(a) * 0.36], [0, 1, 0], RING);
    }
    for (let i = 0; i < seg; i++) { const a = rb + i * 2; X.push(a, a + 2, a + 1, a + 1, a + 2, a + 3); }
    X.push(vtx([0, 0.012, -0.6], [0, 1, 0], RING), vtx([-0.11, 0.012, -0.42], [0, 1, 0], RING), vtx([0.11, 0.012, -0.42], [0, 1, 0], RING));
    for (const sx of [-1, 1]) {
      box(sx * 0.1 - 0.05, 0, -0.15, sx * 0.1 + 0.05, 0.08, 0.07, DARK);                 // shoe
      tube(sx * 0.1, 0, 0.07, 0.88, 0.062, 0.068, 0.085, 0.09, TROU);                     // leg
      blob(sx * 0.215, 1.37, 0, 0.068, 0.068, 0.068, VEST);                              // shoulder
      box(sx * 0.035 - 0.012, 1.688, -0.1, sx * 0.035 + 0.012, 1.702, -0.086, DARK);     // eye
    }
    tube(0, 0, 0.82, 1.0, 0.17, 0.11, 0.18, 0.115, TROU);                                 // hips
    tube(0, 0, 1.0, 1.42, 0.18, 0.115, 0.2, 0.12, VEST);                                  // torso (hi-vis vest)
    tube(0, 0, 1.1, 1.15, 0.187, 0.121, 0.19, 0.123, BAND, false);                        // reflective band
    blob(0, 1.42, 0, 0.2, 0.06, 0.12, VEST, Math.PI / 2);                                 // shoulders
    tube(0, 0, 1.44, 1.56, 0.05, 0.05, 0.05, 0.05, SKIN, false);                          // neck
    blob(0, 1.665, 0, 0.095, 0.115, 0.105, SKIN);                                         // head
    box(-0.012, 1.645, -0.115, 0.012, 1.675, -0.095, [0.8, 0.6, 0.48]);                   // nose
    blob(0, 1.71, 0, 0.118, 0.1, 0.128, HAT, Math.PI / 2);                                // hard hat
    tube(0, -0.025, 1.7, 1.714, 0.135, 0.155, 0.135, 0.155, HAT);                         // its brim, longer in front
    const arm = (sx) => {
      tube(sx * 0.235, 0, 0.93, 1.38, 0.045, 0.045, 0.058, 0.058, SHIRT);                 // arm
      blob(sx * 0.235, 0.88, 0, 0.045, 0.058, 0.045, SKIN);                              // hand
    };
    arm(-1);
    const body = pack();
    P = []; N = []; C = []; X = [];
    arm(1);                                                                             // right arm (the character faces -Z: right = +X)
    return { body, arm: pack() };
  }
  const SHOULDER = [0.235, 1.4, 0];  // pivot of the right arm (mannequin units)
  function drawAvatar(gl, uM, uN) {
    const A = V.av, e = eyeOf(V.cam);
    // seen through its eyes: no body, only the right arm when it reaches out
    const inside = Math.hypot(e[0] - A.pos[0], e[1] - A.pos[1] - V.eyeH, e[2] - A.pos[2]) < 0.45;
    if (inside && !(A.arm > 0.3)) return;
    if (!V.avVao) {
      const mk = (m) => {
        const vao = gl.createVertexArray();
        gl.bindVertexArray(vao);
        attr(gl, V.prog, "aPos", m.P, 3);
        attr(gl, V.prog, "aNor", m.N, 3);
        attr(gl, V.prog, "aCol", m.C, 3);
        attr(gl, V.prog, "aId", new Float32Array(m.P.length / 3), 1);
        const ib = gl.createBuffer();
        gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ib);
        gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, m.X, gl.STATIC_DRAW);
        return { vao, count: m.X.length };
      };
      const m = avatarMesh();
      V.avBody = mk(m.body); V.avArm = mk(m.arm);
      V.avVao = V.avBody.vao;
    }
    const s = V.eyeH / 1.7, c = Math.cos(A.yaw), sn = Math.sin(A.yaw);
    const w = new Float32Array([c * s, 0, -sn * s, 0, 0, s, 0, 0, sn * s, 0, c * s, 0, A.pos[0], A.pos[1], A.pos[2], 1]);
    // right arm: rotation about the shoulder's x axis (0 = hanging, PI/2 = straight ahead)
    // and a little outwards (about z) in 3rd person, so that the raised arm is seen from behind
    const a = A.arm || 0, ca = Math.cos(a), sa = Math.sin(a), [sx, sy] = SHOULDER;
    const bz = inside ? 0 : 0.35 * Math.min(1, a / 1.2), cb = Math.cos(bz), sb = Math.sin(bz);
    const toS = new Float32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, sx, sy, 0, 1]), fromS = new Float32Array([1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, -sx, -sy, 0, 1]);
    const rz = new Float32Array([cb, sb, 0, 0, -sb, cb, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]), rx = new Float32Array([1, 0, 0, 0, 0, ca, sa, 0, 0, -sa, ca, 0, 0, 0, 0, 1]);
    const wa = M.mul(w, M.mul(toS, M.mul(rz, M.mul(rx, fromS))));
    gl.uniform1i(gl.getUniformLocation(V.prog, "uNoSel"), 1);
    for (const [part, m] of inside ? [[V.avArm, wa]] : [[V.avBody, w], [V.avArm, wa]]) {
      gl.uniformMatrix4fv(uM, false, m);
      gl.uniformMatrix3fv(uN, false, cofactor(m));
      gl.bindVertexArray(part.vao);
      gl.drawElements(gl.TRIANGLES, part.count, gl.UNSIGNED_SHORT, 0);
    }
    gl.uniform1i(gl.getUniformLocation(V.prog, "uNoSel"), 0);
  }

  // ---- touching an object: the right hand reaches it, its label shows; middle click = schematics ------
  const REACH = 0.45;  // from the body surface
  function probeTouch(A) {
    const s = V.eyeH / 1.7, dir = [-Math.sin(A.yaw), 0, -Math.cos(A.yaw)];
    let best = null, bh = 0;  // the highest point within reach: the hand goes there
    for (const hgt of [0.8, 1.1, 1.4, 1.65]) {
      const hit = idxRay([A.pos[0], A.pos[1] + hgt * s, A.pos[2]], dir, BODY_R + REACH);
      if (hit && hit.node != null) { best = hit; bh = hgt * s; }
    }
    if (!best) return null;
    return { node: best.node, t: best.t, p: [A.pos[0] + dir[0] * best.t, A.pos[1] + bh, A.pos[2] + dir[2] * best.t] };
  }
  // the object shown for a touched triangle: its node, or the nearest ancestor with a name
  function touchedEntry(node) {
    let e = nodeEntry(node);
    for (let k = 0; e && !(e.name || "").trim() && e.parent != null && e.parent >= 0 && k < 64; k++) e = nodeEntry(e.parent) || e;
    return e || nodeEntry(node);
  }
  // the object looked at (label from LOOK_D away): through its eyes, the view direction; behind it, its
  // heading at eye height; then a little lower each time (a floor ahead does not count)
  const LOOK_D = 6;
  function probeLook(A) {
    const eye = [A.pos[0], A.pos[1] + V.eyeH, A.pos[2]];
    const p0 = A.view === "first" ? A.pitch : 0;  // where it looks, then a little lower (objects below eye height)
    for (const pitch of [p0, p0 + 0.22, p0 + 0.45]) {
      const d = dirOf(A.yaw, pitch).map((v) => -v), hit = idxRay(eye, d, LOOK_D, null);
      if (hit && hit.node != null && hit.n[1] < 0.7) return { node: hit.node, t: hit.t, p: [eye[0] + d[0] * hit.t, eye[1] + d[1] * hit.t, eye[2] + d[2] * hit.t] };
    }
    return null;
  }
  function updateTouch(A) {
    // the mouse directs the laser while the keys walk the character (laser shown, pointer over the view)
    A.mouseAim = !A.aimMode && !!A.mouse && !!V.showLaser;
    if (A.mouseAim) aimAtScreen(A, A.mouse[0], A.mouse[1]);
    const tc = A.aimMode ? null : probeTouch(A), was = A.focus;
    A.touch = tc;
    let lf = A.aimMode || A.mouseAim ? probeAim(A) : null;
    if (A.mouseAim && A.aimOnScreen && A.aimP) { A.aimHit = A.aimP; lf = null; }  // the laser on the screen
    A.focus = A.aimMode ? lf : lf || (tc ? Object.assign({ touching: true }, tc) : probeLook(A));
    const fc = A.focus;
    if (V.showFov) { A.field = scanField(A); renderTags(); } else if (A.field) { A.field = null; renderTags(); }
    if (A.aimMode) A.armT = Math.max(0.6, Math.min(2.6, Math.PI / 2 - A.aimPitch - (A.view === "first" ? A.pitch : 0)));  // the arm points the laser
    else if (tc) {  // aim the hand at the contact point
      const s = V.eyeH / 1.7, dy = tc.p[1] - (A.pos[1] + SHOULDER[1] * s);
      // the hand is raised (at least about horizontal; higher through its eyes, so that it is seen)
      A.armT = Math.max(A.view === "first" ? 1.85 : 1.25, Math.min(2.6, Math.atan2(Math.max(0.05, tc.t), -dy)));
    } else A.armT = 0;
    if ((fc && fc.node) !== (was && was.node) || !!(fc && fc.touching) !== !!(was && was.touching)) {
      renderTouchLabel();
      if (fc) { const e = touchedEntry(fc.node); if (e && st.selected !== e.index) select(e.index, false); }
    }
  }
  function stepArm(A, dt) {  // the arm eases towards its target; true while it moves
    const t = A.armT || 0, a = A.arm || 0;
    if (Math.abs(t - a) < 0.005) { A.arm = t; return false; }
    A.arm = a + (t - a) * (1 - Math.exp(-dt * 9));
    return true;
  }
  function renderTouchLabel() {
    const el = $("in-touch"), A = V.av;
    const e = A && A.focus ? touchedEntry(A.focus.node) : null;
    if (!e) { el.hidden = true; return; }
    const path = typeof pathOf === "function" ? pathOf(e.index) : "";
    const lk = linkedModel(e);
    el.innerHTML = `<strong>${h(nodeName(e))}</strong>${path && path !== nodeName(e) ? `<small>${h(path)}</small>` : ""}
      <span class="in-touch-act" data-act="liasse">${h(tr("in.touch.hint"))}</span>
      <span class="in-touch-act" data-act="glb">${h(lk ? tr("in.touch.glb", { name: lk.model.name }) : tr("in.touch.link"))}</span>`;
    el.classList.toggle("far", !A.focus.touching);
    el.hidden = false;
  }
  // keep the label next to the touched point (called after each frame)
  function placeTouchLabel(view, proj) {
    const el = $("in-touch"), A = V.av;
    if (el.hidden || !A || !A.focus || V.mode !== "avatar") { if (!el.hidden && (!A || !A.focus || V.mode !== "avatar")) el.hidden = true; return; }
    const lift = A.focus.touching ? 0.5 : 0.35;
    const p = [A.focus.p[0], A.focus.p[1] + lift, A.focus.p[2], 1], m = M.mul(proj, view);
    const x = m[0] * p[0] + m[4] * p[1] + m[8] * p[2] + m[12], y = m[1] * p[0] + m[5] * p[1] + m[9] * p[2] + m[13], w = m[3] * p[0] + m[7] * p[1] + m[11] * p[2] + m[15];
    const cv = $("in-canvas");
    let sx = cv.clientWidth / 2, sy = cv.clientHeight * 0.3;
    if (w > 0.05) { sx = (x / w * 0.5 + 0.5) * cv.clientWidth; sy = (0.5 - y / w * 0.5) * cv.clientHeight; }
    if (V.av.view === "first" && A.focus.touching) { sx = cv.clientWidth / 2; sy = cv.clientHeight * 0.42; }  // within reach, through its eyes: in front of you
    sx = Math.max(90, Math.min(cv.clientWidth - 90, sx)); sy = Math.max(70, Math.min(cv.clientHeight - 60, sy));
    el.style.left = `${sx}px`; el.style.top = `${sy}px`;
  }

  // ---- field of view: a laser to the object looked at, the field on the floor, the names of what is seen ------
  // The field is FOV_H either side of the heading, LOOK_D deep, clipped by walls (chest-height rays). Rays at eye
  // height (view pitch, then lower) collect the objects seen in it: their names are shown as small tags.
  // Toggle: button "Field of view" / key X, remembered on this computer.
  const FOV_H = 0.52, FOV_N = 12, FOV_KEY = "electra.insight.fov";
  try { V.showFov = localStorage.getItem(FOV_KEY) !== "0"; } catch (e) { V.showFov = true; }
  function scanField(A) {
    const s = V.eyeH / 1.7, eye = [A.pos[0], A.pos[1] + V.eyeH, A.pos[2]], chest = [A.pos[0], A.pos[1] + 1.2 * s, A.pos[2]];
    const p0 = A.view === "first" ? A.pitch : 0, radii = [], seen = new Map();
    for (let i = 0; i <= FOV_N; i++) {
      const yaw = A.yaw + FOV_H - 2 * FOV_H * i / FOV_N;  // left to right
      const hd = [-Math.sin(yaw), 0, -Math.cos(yaw)], wall = idxRay(chest, hd, LOOK_D, (n) => n[1] < 0.6);
      radii.push(wall ? wall.t : LOOK_D);
      for (const dp of [0, 0.22, 0.45]) {
        const d = dirOf(yaw, p0 + dp).map((v) => -v), hit = idxRay(eye, d, LOOK_D, null);
        if (!hit || hit.node == null || hit.n[1] >= 0.7) continue;
        const e = touchedEntry(hit.node);
        if (!e) continue;
        const prev = seen.get(e.index);
        if (!prev || hit.t < prev.t) seen.set(e.index, { index: e.index, t: hit.t, p: [eye[0] + d[0] * hit.t, eye[1] + d[1] * hit.t, eye[2] + d[2] * hit.t] });
      }
    }
    return { radii, objs: [...seen.values()].sort((a, b) => a.t - b.t).slice(0, 8) };
  }
  function renderTags() {
    const box = $("in-tags"), A = V.av, F = A && A.field;
    const fe = A && A.focus ? touchedEntry(A.focus.node) : null;
    const objs = V.showFov && F ? F.objs.filter((o) => !fe || o.index !== fe.index) : [];
    box.innerHTML = objs.map((o, k) => { const e = nodeEntry(o.index); return `<span class="in-tag" data-k="${k}">${h(e ? nodeName(e) : "")}</span>`; }).join("");
    box._objs = objs;
  }
  function placeTags(m) {
    const box = $("in-tags"), objs = box._objs || [], cv = $("in-canvas");
    const show = V.mode === "avatar" && V.showFov;
    box.hidden = !show || !objs.length;
    if (box.hidden) return;
    box.querySelectorAll(".in-tag").forEach((el) => {
      const o = objs[Number(el.dataset.k)], p = [o.p[0], o.p[1] + 0.2, o.p[2]];
      const x = m[0] * p[0] + m[4] * p[1] + m[8] * p[2] + m[12], y = m[1] * p[0] + m[5] * p[1] + m[9] * p[2] + m[13], w = m[3] * p[0] + m[7] * p[1] + m[11] * p[2] + m[15];
      if (w <= 0.05) { el.style.display = "none"; return; }
      const sx = (x / w * 0.5 + 0.5) * cv.clientWidth, sy = (0.5 - y / w * 0.5) * cv.clientHeight;
      el.style.display = sx < 0 || sy < 0 || sx > cv.clientWidth || sy > cv.clientHeight ? "none" : "";
      el.style.left = `${sx}px`; el.style.top = `${sy}px`;
    });
  }
  function setShowFov(on) {
    V.showFov = !!on;
    try { localStorage.setItem(FOV_KEY, V.showFov ? "1" : "0"); } catch (e) { /* this session only */ }
    if (V.av) V.av.touchDirty = true;
    renderModeUI(); renderTags(); kick();
  }
  // ---- laser mode (key T): the movement keys aim the laser (left / right, up / down) instead of moving the
  // character; T or Esc gives the character back. The laser can be shown / hidden apart (key X).
  const AIM_D = 15, LASER_KEY = "electra.insight.laser", LASERW_KEY = "electra.insight.laserw";
  const LASER_W = [0.001, 0.003, 0.008, 0.016, 0.03];  // beam widths offered (m), "+" / "-" step through them
  try { V.showLaser = localStorage.getItem(LASER_KEY) !== "0"; } catch (e) { V.showLaser = true; }
  V.laserW = 0.016;
  try { const w = Number(localStorage.getItem(LASERW_KEY)); if (LASER_W.includes(w)) V.laserW = w; } catch (e) { /* default */ }
  // aiming precision: how fast the held keys turn the laser (degrees per second), finest first; keys 1 to 5
  const AIM_RATES = [2, 6, 20, 50, 100], AIMRATE_KEY = "electra.insight.aimrate";
  V.aimRate = 50;
  try { const r = Number(localStorage.getItem(AIMRATE_KEY)); if (AIM_RATES.includes(r)) V.aimRate = r; } catch (e) { /* default */ }
  function setAimRate(r, say) {
    V.aimRate = AIM_RATES.includes(r) ? r : 50;
    try { localStorage.setItem(AIMRATE_KEY, String(V.aimRate)); } catch (e) { /* this session only */ }
    $("in-aim-rate").value = String(V.aimRate);
    if (say) flashHint(`${tr("in.av.aimrate")} : ${V.aimRate} °/s`, true);
  }
  function setLaserW(w) {
    V.laserW = LASER_W.includes(w) ? w : 0.016;
    try { localStorage.setItem(LASERW_KEY, String(V.laserW)); } catch (e) { /* this session only */ }
    $("in-laser-w").value = String(V.laserW);
    kick();
  }
  const aimed = (A) => !!(A.aimMode || A.mouseAim);
  const aimDir = (A) => dirOf(A.yaw + (aimed(A) ? A.aimYaw : 0), (A.view === "first" ? A.pitch : 0) + (aimed(A) ? A.aimPitch : 0)).map((v) => -v);
  function probeAim(A) {
    const eye = [A.pos[0], A.pos[1] + V.eyeH, A.pos[2]], d = aimDir(A), hit = idxRay(eye, d, AIM_D, null);
    A.aimHit = hit ? [eye[0] + d[0] * hit.t, eye[1] + d[1] * hit.t, eye[2] + d[2] * hit.t] : null;
    // the floor is not an object: the impact shows, no label
    return hit && hit.node != null && hit.n[1] < 0.7 ? { node: hit.node, t: hit.t, p: A.aimHit, aimed: true } : null;
  }
  function setAimMode(on) {
    const A = V.av;
    if (!A || V.mode !== "avatar") return;
    A.aimMode = !!on;
    A.aimYaw = 0; A.aimPitch = 0; A.aimHit = null;
    V.keys.clear();
    A.touchDirty = true;
    renderModeUI(); kick();
  }
  function setShowLaser(on) {
    V.showLaser = !!on;
    try { localStorage.setItem(LASER_KEY, V.showLaser ? "1" : "0"); } catch (e) { /* this session only */ }
    flashHint(tr(V.showLaser ? "in.av.laser.on" : "in.av.laser.off"), true);
    if (V.av) V.av.touchDirty = true;
    renderModeUI(); kick();
  }
  // laser mode, mouse: the point under the cursor (first surface, else 15 m along the view ray) becomes the
  // target; the laser direction is then taken from the character's eyes towards it
  function aimAtScreen(A, x, y) {
    const ray = screenRay(x, y), hit = idxRay(ray.o, ray.d, 80, null), sh = screenHitAt(x, y);
    A.aimOnScreen = !!sh && (!hit || sh.t < hit.t);  // the pointer on the character's screen: the laser ends on it
    const t = A.aimOnScreen ? sh.t : hit ? hit.t : AIM_D + Math.hypot(ray.o[0] - A.pos[0], ray.o[2] - A.pos[2]);
    const P = [0, 1, 2].map((k) => ray.o[k] + ray.d[k] * t), eye = [A.pos[0], A.pos[1] + V.eyeH, A.pos[2]];
    A.aimP = P;
    const d = norm3([P[0] - eye[0], P[1] - eye[1], P[2] - eye[2]]);
    let dy = Math.atan2(-d[0], -d[2]) - A.yaw;
    dy = ((dy + Math.PI) % (2 * Math.PI) + 2 * Math.PI) % (2 * Math.PI) - Math.PI;
    A.aimYaw = Math.max(-1.5, Math.min(1.5, dy));
    A.aimPitch = Math.max(-1.2, Math.min(1.3, Math.asin(Math.max(-1, Math.min(1, -d[1]))) - (A.view === "first" ? A.pitch : 0)));
  }
  function stepAim(A, dt) {  // laser mode: the movement keys turn the laser; true while a key is held
    const k = V.keys, sp = V.aimRate * Math.PI / 180 * (V.run ? 2.5 : 1) * dt;
    const dy = (k.has("l") ? 1 : 0) - (k.has("r") ? 1 : 0), dp = (k.has("b") ? 1 : 0) - (k.has("f") ? 1 : 0);
    if (!dy && !dp) return false;
    A.aimYaw = Math.max(-1.5, Math.min(1.5, A.aimYaw + dy * sp));
    A.aimPitch = Math.max(-1.2, Math.min(1.3, A.aimPitch + dp * sp));
    A.touchDirty = true;
    return true;
  }

  // the laser, its impact and the field on the floor (translucent, flat colour, after the scene)
  function drawFov(gl, view, proj) {
    const A = V.av, F = A && V.showFov ? A.field : null, laser = !!A && (V.showLaser || A.aimMode);
    if (!A || (!F && !laser) || V.mode !== "avatar" || !V.gprog) return;
    const s = V.eyeH / 1.7, c = [A.pos[0], A.pos[1] + 0.03, A.pos[2]], n = F ? F.radii.length : 0;
    // an annular sector from R0 ahead of the feet (no vertex under the eye: it would sit on the camera plane)
    const R0 = 0.4, onArc = (r, i) => { const yaw = A.yaw + FOV_H - 2 * FOV_H * i / (n - 1); return [c[0] - Math.sin(yaw) * r, c[1], c[2] - Math.cos(yaw) * r]; };
    const fill = [], edge = [];
    if (F) {
      const arc = F.radii.map((r, i) => onArc(Math.max(R0 + 0.05, r), i)), inner = F.radii.map((r, i) => onArc(R0, i));
      for (let i = 0; i < n - 1; i++) fill.push(...inner[i], ...arc[i], ...arc[i + 1], ...inner[i], ...arc[i + 1], ...inner[i + 1]);
      edge.push(...inner[0], ...arc[0]);
      for (let i = 0; i < n - 1; i++) edge.push(...arc[i], ...arc[i + 1]);
      edge.push(...arc[n - 1], ...inner[n - 1]);
    }
    // laser: from beside the head, on the right (seen from behind), or from just under the eyes, to the object
    const fw = [-Math.sin(A.yaw), 0, -Math.cos(A.yaw)], rt = [Math.cos(A.yaw), 0, -Math.sin(A.yaw)];
    const eye = [A.pos[0], A.pos[1] + V.eyeH, A.pos[2]];
    const o = A.view === "first" ? [0, 1, 2].map((k) => eye[k] + rt[k] * 0.14 + fw[k] * 0.3) : [0, 1, 2].map((k) => eye[k] + rt[k] * 0.16 + fw[k] * 0.1);
    o[1] -= (A.view === "first" ? 0.16 : 0.08) * s;
    // laser mode: where it is aimed (it may end on the floor); otherwise the object looked at, or LOOK_D ahead
    const dd = aimDir(A), far = aimed(A) ? AIM_D : LOOK_D;
    const tgt = aimed(A) ? (A.aimHit || [0, 1, 2].map((k) => eye[k] + dd[k] * far)) : A.focus ? A.focus.p : [0, 1, 2].map((k) => eye[k] + dd[k] * far);
    const hitSomething = aimed(A) ? !!A.aimHit : !!A.focus;
    const ce = eyeOf(V.cam), mid = [0, 1, 2].map((k) => (o[k] + tgt[k]) / 2);
    // beam width: the "fineness" setting (V.laserW, metres), never thinner than about one pixel on screen
    const cv = $("in-canvas"), pxAt = (q) => 2 * Math.hypot(q[0] - ce[0], q[1] - ce[1], q[2] - ce[2]) * Math.tan(V.cam.fov / 2) / Math.max(1, cv.clientHeight);
    const hwO = Math.max(V.laserW / 2, 0.6 * pxAt(o)), hwT = Math.max(V.laserW / 2, 0.6 * pxAt(tgt));
    const sd = norm3(cross([tgt[0] - o[0], tgt[1] - o[1], tgt[2] - o[2]], [mid[0] - ce[0], mid[1] - ce[1], mid[2] - ce[2]]));
    const so = sd.map((v) => v * hwO), st2 = sd.map((v) => v * hwT);
    const beam = !laser ? [] : [...o.map((v, k) => v - so[k]), ...o.map((v, k) => v + so[k]), ...tgt.map((v, k) => v + st2[k]),
      ...o.map((v, k) => v - so[k]), ...tgt.map((v, k) => v + st2[k]), ...tgt.map((v, k) => v - st2[k])];
    const dot = [], dr = Math.max(0.015, V.laserW * 3, 2.5 * pxAt(tgt)) * (A.aimMode ? 1.4 : 1);
    if (laser && hitSomething) {  // impact: a small disc facing the camera
      const toC = norm3([ce[0] - tgt[0], ce[1] - tgt[1], ce[2] - tgt[2]]), r1 = norm3(cross(toC, [0, 1, 0])), u1 = cross(r1, toC);
      const base = tgt.map((v, k) => v + toC[k] * Math.max(0.02, dr * 1.1));  // off the surface, so it is not cut by it
      for (let i = 0; i < 16; i++) {
        const a0 = i / 16 * 2 * Math.PI, a1 = (i + 1) / 16 * 2 * Math.PI;
        dot.push(...base, ...[0, 1, 2].map((k) => base[k] + (r1[k] * Math.cos(a0) + u1[k] * Math.sin(a0)) * dr),
          ...[0, 1, 2].map((k) => base[k] + (r1[k] * Math.cos(a1) + u1[k] * Math.sin(a1)) * dr));
      }
    }
    const all = new Float32Array([...fill, ...edge, ...beam, ...dot]);
    if (!V.fxVao) {
      V.fxVao = gl.createVertexArray();
      gl.bindVertexArray(V.fxVao);
      V.fxBuf = gl.createBuffer();
      gl.bindBuffer(gl.ARRAY_BUFFER, V.fxBuf);
      const loc = gl.getAttribLocation(V.gprog, "aPos");
      gl.enableVertexAttribArray(loc);
      gl.vertexAttribPointer(loc, 3, gl.FLOAT, false, 0, 0);
    }
    gl.useProgram(V.gprog);
    gl.uniformMatrix4fv(gl.getUniformLocation(V.gprog, "uView"), false, view);
    gl.uniformMatrix4fv(gl.getUniformLocation(V.gprog, "uProj"), false, proj);
    gl.bindVertexArray(V.fxVao);
    gl.bindBuffer(gl.ARRAY_BUFFER, V.fxBuf);
    gl.bufferData(gl.ARRAY_BUFFER, all, gl.DYNAMIC_DRAW);
    const uC = gl.getUniformLocation(V.gprog, "uColor");
    gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
    gl.depthMask(false);
    let at = 0;
    const run = (mode, count, col) => { if (count) { gl.uniform4fv(uC, col); gl.drawArrays(mode, at, count); } at += count; };
    run(gl.TRIANGLES, fill.length / 3, [0.15, 0.45, 0.95, 0.14]);
    run(gl.LINES, edge.length / 3, [0.15, 0.45, 0.95, 0.6]);
    run(gl.TRIANGLES, beam.length / 3, A.aimMode ? [1, 0.05, 0.05, 0.95] : hitSomething ? [1, 0.1, 0.08, 0.85] : [1, 0.1, 0.08, 0.3]);
    run(gl.TRIANGLES, dot.length / 3, A.aimMode ? [1, 0.85, 0.1, 0.98] : [1, 0.15, 0.1, 0.95]);
    gl.depthMask(true);
    gl.disable(gl.BLEND);
    gl.bindVertexArray(null);
  }

  // ---- detailed model of an object: links object -> another model of the base, drill-down and back ------
  // A link is saved with the model on the server ({node, name, model_id}); an older server that does not
  // know links yet: kept on this computer. Without a link, a model whose name is the object's (or one of
  // its parents') name is used.
  const LINKS_KEY = "electra.insight.links", LINK = { open: false, entry: null };
  const localLinks = () => { try { return JSON.parse(localStorage.getItem(LINKS_KEY) || "{}") || {}; } catch (e) { return {}; } };
  function modelLinks() {
    if (!st.model) return [];
    const srv = Array.isArray(st.model.links) ? st.model.links : [], loc = localLinks()[st.model.id] || [];
    return srv.concat(loc.filter((l) => !srv.some((x) => x.node === l.node)));
  }
  const normName = (v) => String(v || "").toLowerCase().replace(/\.glb$/, "").normalize("NFD").replace(/[^a-z0-9]+/g, "");
  function linkedModel(e) {
    if (!e || !st.model) return null;
    const all = st.allModels || [];
    const ln = modelLinks().find((l) => l.node === e.index);
    if (ln) { const m = all.find((x) => x.id === ln.model_id); if (m) return { model: m, how: "link" }; }
    for (let x = e, k = 0; x && k < 4; k++, x = x.parent != null && x.parent >= 0 ? nodeEntry(x.parent) : null) {
      const n = normName(x.name);
      if (n.length < 3) continue;
      const m = all.find((y) => y.id !== st.model.id && normName(y.name) === n);
      if (m) return { model: m, how: "name" };
    }
    return null;
  }
  async function openLinked(node) {
    const e = touchedEntry(node);
    if (!e) return;
    const lk = linkedModel(e);
    if (lk) await drillTo(lk.model.id); else openLinkPicker(e);
  }
  async function drillTo(id) {
    if (!st.model || id === st.model.id) return;
    const A = V.av;
    V.trail.push({ id: st.model.id, name: st.model.name, av: A ? { pos: A.pos.slice(), yaw: A.yaw, view: A.view, pitch: A.pitch, pitch3: A.pitch3, dist3: A.dist3 } : null });
    if (LIA.open) closeLiasse();
    await openModel(id, true);
    renderBack();
  }
  async function goBack() {
    const t = V.trail.pop();
    if (!t) return;
    await openModel(t.id, true);
    if (t.av && V.geo && st.model && st.model.id === t.id) {  // back with the character, where it was
      V.av = Object.assign({ vy: 0, goal: null, stuck: 0, arm: 0, armT: 0, touch: null, focus: null, touchDirty: true }, t.av, { pos: t.av.pos.slice() });
      enterAvatar(0);
    }
    renderBack();
  }
  function renderBack() {
    const b = $("in-back"), t = V.trail[V.trail.length - 1];
    b.hidden = !t;
    if (t) { b.textContent = `← ${t.name}`; b.title = tr("in.back.tip", { name: t.name }); }
  }
  function openLinkPicker(e, toScreen) {
    LINK.open = true; LINK.entry = e; LINK.toScreen = !!toScreen;
    V.keys.clear();
    $("in-link").hidden = false;
    $("in-link-title").textContent = tr("in.link.title", { obj: nodeName(e) });
    $("in-link-sub").textContent = st.model ? st.model.name : "";
    $("in-link-q").value = "";
    $("in-link-q").placeholder = tr("in.link.search");
    $("in-link-unlink").textContent = tr("in.link.unlink");
    renderLinkList();
    $("in-link-q").focus();
  }
  function closeLinkPicker() {
    LINK.open = false;
    $("in-link").hidden = true;
    $("in-canvas").focus();
  }
  function renderLinkList() {
    const e = LINK.entry, q = normName($("in-link-q").value), cur = modelLinks().find((l) => l.node === e.index);
    const list = (st.allModels || []).filter((m) => st.model && m.id !== st.model.id && (!q || normName(m.name).includes(q)));
    $("in-link-unlink").hidden = !cur;
    $("in-link-list").innerHTML = list.length ? list.map((m) => `<li><button type="button" data-mid="${h(m.id)}" class="${cur && cur.model_id === m.id ? "on" : ""}">
        <strong>${h(m.name)}</strong>${m.project_title ? `<small>${h(m.project_title)}</small>` : ""}</button></li>`).join("")
      : `<li class="hint">${h(tr("in.link.none"))}</li>`;
    $("in-link-list").querySelectorAll("[data-mid]").forEach((b) => {
      b.onclick = async () => {
        const ent = LINK.entry, toScreen = LINK.toScreen && V.mode === "avatar" && V.av;
        closeLinkPicker();
        await saveLink(ent, b.dataset.mid);
        if (toScreen) await showScreen("glb", ent.index); else await drillTo(b.dataset.mid);
      };
    });
  }
  async function saveLink(e, mid) {
    if (!st.model) return;
    const list = (Array.isArray(st.model.links) ? st.model.links : []).filter((l) => l.node !== e.index);
    if (mid) list.push({ node: e.index, name: e.name || "", model_id: mid });
    let r = null;
    try { r = await postJSON(`/insight/models/${st.model.id}`, { links: list }); } catch (err) { r = null; }
    const all = localLinks(), loc = (all[st.model.id] || []).filter((l) => l.node !== e.index);
    if (r && r.ok && r.model && Array.isArray(r.model.links)) st.model.links = r.model.links;
    else {  // server without links: on this computer
      if (mid) loc.push({ node: e.index, name: e.name || "", model_id: mid });
      flashHint(tr("in.link.local"));
    }
    if (loc.length) all[st.model.id] = loc; else delete all[st.model.id];
    try { localStorage.setItem(LINKS_KEY, JSON.stringify(all)); } catch (err) { /* nothing more */ }
    renderTouchLabel();
  }
  (function wireLinks() {
    $("in-link-close").onclick = closeLinkPicker;
    $("in-link-q").oninput = renderLinkList;
    $("in-link-q").onkeydown = (ev) => { if (ev.key === "Escape") { closeLinkPicker(); ev.preventDefault(); } };
    $("in-link-unlink").onclick = async () => { const ent = LINK.entry; closeLinkPicker(); await saveLink(ent, null); };
    $("in-link").addEventListener("pointerdown", (ev) => { if (ev.target.id === "in-link") closeLinkPicker(); });
    $("in-back").onclick = () => goBack();
  })();

  // ---- the schematic set (liasse) of the project associated with the model ------------------------------
  const LIA = { open: false, pid: null, folios: [], i: 0, zoom: 1, tx: 0, ty: 0, obj: "" };
  const folioUrl = (pid, did) => `/projects/${encodeURIComponent(pid)}/export?format=svg&diagram_id=${encodeURIComponent(did)}`;
  async function openLiasse(node) {
    const e = node != null ? touchedEntry(node) : null;
    LIA.obj = e ? nodeName(e) : "";
    LIA.open = true; LIA.folios = []; LIA.i = 0; LIA.pid = null;
    V.keys.clear();
    const pid = st.model && st.model.project_id;
    $("in-liasse").hidden = false;
    if (LIA.placeBox) LIA.placeBox();
    $("in-lia-obj").textContent = LIA.obj ? `${tr("in.lia.title")} — ${LIA.obj}` : tr("in.lia.title");
    $("in-lia-proj").textContent = pid ? (projTitle(pid) || st.model.project_title || pid) : "";
    renderLiasse(tr("in.lia.loading"));
    if (!pid) { renderLiasse(tr("in.lia.noproj")); return; }
    if (!isDesignProject(pid)) { renderLiasse(tr("in.lia.manage")); return; }
    try {
      const r = await getJSON(`/projects/${encodeURIComponent(pid)}`);
      if (!LIA.open) return;
      LIA.pid = pid;
      LIA.folios = ((r && r.data && r.data.diagrams) || []).map((d, k) => ({ id: d.id, title: d.title || `${k + 1}` }));
      renderLiasse(LIA.folios.length ? "" : tr("in.lia.empty"));
    } catch (err) { renderLiasse(tr("in.lia.error", { msg: String(err.message || err) })); }
  }
  function closeLiasse() {
    LIA.open = false;
    $("in-liasse").hidden = true;
    $("in-canvas").focus();
  }
  function renderLiasse(msg) {
    const list = $("in-lia-list"), page = $("in-lia-view"), n = LIA.folios.length;
    $("in-lia-page").textContent = n ? tr("in.lia.page", { i: LIA.i + 1, n }) : "";
    for (const id of ["in-lia-prev", "in-lia-next", "in-lia-fit", "in-lia-print"]) $(id).disabled = !n;
    $("in-lia-prev").disabled = !n || LIA.i <= 0; $("in-lia-next").disabled = !n || LIA.i >= n - 1;
    list.innerHTML = LIA.folios.map((f, k) => `<li><button type="button" data-lia="${k}" class="${k === LIA.i ? "on" : ""}">${k + 1}. ${h(f.title)}</button></li>`).join("");
    list.querySelectorAll("[data-lia]").forEach((b) => { b.onclick = () => goFolio(Number(b.dataset.lia)); });
    if (msg || !n) { page.innerHTML = `<p class="in-lia-msg">${h(msg || "")}</p>`; return; }
    LIA.zoom = 1; LIA.tx = 0; LIA.ty = 0;
    page.innerHTML = `<img id="in-lia-img" alt="${h(LIA.folios[LIA.i].title)}" src="${folioUrl(LIA.pid, LIA.folios[LIA.i].id)}" draggable="false">`;
    const on = list.querySelector(".on");
    if (on && on.scrollIntoView) on.scrollIntoView({ block: "nearest" });
  }
  function goFolio(k) {
    if (!LIA.folios.length) return;
    LIA.i = Math.max(0, Math.min(LIA.folios.length - 1, k));
    renderLiasse("");
  }
  function zoomFolio() {
    const img = $("in-lia-img");
    if (img) img.style.transform = `translate(${LIA.tx}px, ${LIA.ty}px) scale(${LIA.zoom})`;
  }
  function printLiasse() {  // every folio, one per landscape page: print or save as PDF from the browser
    if (!LIA.folios.length) return;
    const w = window.open("", "_blank");
    if (!w) return;
    const title = `${projTitle(LIA.pid) || "EtapX"} — ${tr("in.lia.title")}`;
    w.document.write(`<!doctype html><html><head><meta charset="utf-8"><title>${h(title)}</title><style>
      @page { size: A3 landscape; margin: 8mm; } html, body { margin: 0; background: #fff; }
      .pg { page-break-after: always; break-after: page; height: 100vh; display: flex; align-items: center; justify-content: center; }
      .pg:last-child { page-break-after: auto; break-after: auto; } img { max-width: 100%; max-height: 100%; }
      </style></head><body>${LIA.folios.map((f) => `<div class="pg"><img src="${location.origin}${folioUrl(LIA.pid, f.id)}" alt="${h(f.title)}"></div>`).join("")}
      <script>Promise.all([...document.images].map((i) => i.complete ? 0 : new Promise((r) => { i.onload = i.onerror = r; }))).then(() => setTimeout(() => print(), 200));<\/script></body></html>`);
    w.document.close();
  }
  (function wireLiasse() {
    $("in-lia-close").onclick = closeLiasse;
    // the viewer's size: resize from the bottom-right corner, ⛶ or a double-click on the header = full size
    const box = $("in-liasse").querySelector(".in-lia-box"), SIZE_KEY = "electra.insight.liasize";
    try { const z = JSON.parse(localStorage.getItem(SIZE_KEY) || "null"); if (z && z.w > 200 && z.h > 200) { box.style.width = `${z.w}px`; box.style.height = `${z.h}px`; } } catch (e) { /* default size */ }
    const setMax = (on) => { box.classList.toggle("max", on); $("in-lia-max").setAttribute("aria-pressed", on ? "true" : "false"); if (LIA.placeBox) LIA.placeBox(); };
    $("in-lia-max").onclick = () => setMax(!box.classList.contains("max"));
    box.querySelector(".in-lia-head").addEventListener("dblclick", (ev) => { if (!ev.target.closest("button")) setMax(!box.classList.contains("max")); });
    // moving the viewer: drag its title bar (kept on screen; full size puts it back in the middle)
    const POS_KEY = "electra.insight.liapos";
    let pos = { x: 0, y: 0 };
    try { const q = JSON.parse(localStorage.getItem(POS_KEY) || "null"); if (q && isFinite(q.x) && isFinite(q.y)) pos = q; } catch (e) { /* centred */ }
    const placeBox = () => {
      if (box.classList.contains("max")) { box.style.transform = ""; return; }
      const r = box.getBoundingClientRect(), cx = r.left - (box._tx || 0), cy = r.top - (box._ty || 0);  // where it sits untranslated
      const minX = -cx - r.width + 120, maxX = window.innerWidth - cx - 120, minY = -cy, maxY = window.innerHeight - cy - 40;
      pos.x = Math.max(minX, Math.min(maxX, pos.x)); pos.y = Math.max(minY, Math.min(maxY, pos.y));
      box._tx = pos.x; box._ty = pos.y;
      box.style.transform = `translate(${pos.x}px, ${pos.y}px)`;
    };
    LIA.placeBox = placeBox;
    const head = box.querySelector(".in-lia-head");
    let mv = null;
    head.addEventListener("pointerdown", (ev) => {
      if (ev.button !== 0 || ev.target.closest("button") || box.classList.contains("max")) return;
      mv = { x: ev.clientX, y: ev.clientY, px: pos.x, py: pos.y };
      head.setPointerCapture(ev.pointerId); head.classList.add("moving");
      ev.preventDefault();
    });
    head.addEventListener("pointermove", (ev) => {
      if (!mv) return;
      pos.x = mv.px + ev.clientX - mv.x; pos.y = mv.py + ev.clientY - mv.y;
      placeBox();
    });
    const endMove = () => {
      if (!mv) return;
      mv = null; head.classList.remove("moving");
      try { localStorage.setItem(POS_KEY, JSON.stringify(pos)); } catch (e) { /* this session only */ }
    };
    head.addEventListener("pointerup", endMove);
    head.addEventListener("pointercancel", endMove);
    if (typeof ResizeObserver === "function") {
      let t = 0;
      new ResizeObserver(() => {
        if (!LIA.open || box.classList.contains("max")) return;
        clearTimeout(t);
        t = setTimeout(() => { try { localStorage.setItem(SIZE_KEY, JSON.stringify({ w: box.offsetWidth, h: box.offsetHeight })); } catch (e) { /* this session only */ } }, 300);
      }).observe(box);
    }
    $("in-lia-prev").onclick = () => goFolio(LIA.i - 1);
    $("in-lia-next").onclick = () => goFolio(LIA.i + 1);
    $("in-lia-fit").onclick = () => { LIA.zoom = 1; LIA.tx = 0; LIA.ty = 0; zoomFolio(); };
    $("in-lia-print").onclick = printLiasse;
    $("in-liasse").addEventListener("pointerdown", (ev) => { if (ev.target.id === "in-liasse") closeLiasse(); });
    const pg = $("in-lia-view");
    pg.addEventListener("wheel", (ev) => {
      if (!$("in-lia-img")) return;
      ev.preventDefault();
      const r = pg.getBoundingClientRect(), cx = ev.clientX - r.left - r.width / 2, cy = ev.clientY - r.top - r.height / 2;
      const z = Math.max(1, Math.min(12, LIA.zoom * Math.exp(-ev.deltaY * 0.0015))), k = z / LIA.zoom;
      LIA.tx = cx - (cx - LIA.tx) * k; LIA.ty = cy - (cy - LIA.ty) * k; LIA.zoom = z;
      if (z === 1) { LIA.tx = 0; LIA.ty = 0; }
      zoomFolio();
    }, { passive: false });
    let drag = null;
    // moving the folio: only zoomed in, and only with the right or middle button (the left button never moves it)
    pg.addEventListener("contextmenu", (ev) => ev.preventDefault());
    pg.addEventListener("mousedown", (ev) => { if (ev.button === 1) ev.preventDefault(); });
    pg.addEventListener("pointerdown", (ev) => {
      if (!$("in-lia-img") || LIA.zoom <= 1 || (ev.button !== 1 && ev.button !== 2)) return;
      ev.preventDefault();
      drag = { x: ev.clientX, y: ev.clientY }; pg.setPointerCapture(ev.pointerId); pg.classList.add("panning");
    });
    pg.addEventListener("pointermove", (ev) => {
      if (!drag) return;
      LIA.tx += ev.clientX - drag.x; LIA.ty += ev.clientY - drag.y; drag = { x: ev.clientX, y: ev.clientY };
      zoomFolio();
    });
    pg.addEventListener("pointerup", () => { drag = null; pg.classList.remove("panning"); });
    pg.addEventListener("pointercancel", () => { drag = null; pg.classList.remove("panning"); });
    pg.addEventListener("dblclick", () => { LIA.zoom = LIA.zoom > 1 ? 1 : 2.5; if (LIA.zoom === 1) { LIA.tx = 0; LIA.ty = 0; } zoomFolio(); });
    $("in-touch").addEventListener("click", (ev) => {
      if (!V.av || !V.av.focus) return;
      const act = ev.target.closest && ev.target.closest("[data-act]");
      if (act && act.dataset.act === "glb") actGlb(V.av.focus.node); else actLiasse(V.av.focus.node);
    });
    $("in-touch").addEventListener("auxclick", (ev) => { if (ev.button === 1 && V.av && V.av.focus) { ev.preventDefault(); actLiasse(V.av.focus.node); } });
  })();

  // ---- the character's screen: the schematic set or the detailed 3D model of the object, shown on a large
  // screen (TV / projector) floating in the scene, ahead of the character, slightly to its right and up. A click
  // on that screen opens the full viewer (folio viewer, or the model itself). N / B: next / previous folio;
  // Esc closes it. Liasse: the folio (SVG) drawn into a 2D canvas, used as a texture; model: rendered each frame
  // into a framebuffer texture, turning slowly.
  // the screen is switched off (user's choice): L / G open the folio viewer / the model directly
  const USE_SCREEN = false;
  const actLiasse = (node) => (USE_SCREEN ? showScreen("liasse", node) : openLiasse(node));
  const actGlb = (node) => (USE_SCREEN ? showScreen("glb", node) : openLinked(node));
  const SCR_W = 1.9, SCR_H = 1.07, SCR_TEX = [1600, 900], SCR_NAV = { side: 80, r: 60, bw: 120, bar: 92 };
  const TVS = `#version 300 es
in vec3 aPos; in vec2 aUv; uniform mat4 uView; uniform mat4 uProj; out vec2 vUv;
void main() { vUv = aUv; gl_Position = uProj * uView * vec4(aPos, 1.0); }`;
  const TFS = `#version 300 es
precision highp float; in vec2 vUv; uniform sampler2D uTex; out vec4 o;
void main() { o = vec4(texture(uTex, vUv).rgb, 1.0); }`;
  function screenFrame(A) {  // where the screen stands, facing the character
    const s = V.eyeH / 1.7, fw = [-Math.sin(A.yaw), 0, -Math.cos(A.yaw)], rt = [Math.cos(A.yaw), 0, -Math.sin(A.yaw)];
    // far enough to be seen whole, even through the character's eyes
    const c = [A.pos[0] + fw[0] * 3.2 + rt[0] * 0.6, A.pos[1] + V.eyeH + 0.3 * s, A.pos[2] + fw[2] * 3.2 + rt[2] * 0.6];
    const eye = [A.pos[0], A.pos[1] + V.eyeH, A.pos[2]];
    const n = norm3([eye[0] - c[0], 0, eye[2] - c[2]]);  // facing the character, upright
    const right = norm3(cross([0, 1, 0], n)), up = cross(n, right);
    // tilted a little towards the eyes (it hangs above them)
    const tilt = Math.atan2(c[1] - eye[1], Math.hypot(eye[0] - c[0], eye[2] - c[2])) * 0.8, ct = Math.cos(tilt), st2 = Math.sin(tilt);
    const n2 = norm3([n[0] * ct, -st2, n[2] * ct]), up2 = norm3(cross(n2, right));
    return { c, n: n2, right, up: up2 };
  }
  function screenTexFromCanvas(cv2) {
    const gl = V.gl, S = V.av && V.av.screen;
    if (!gl || !S) return;
    if (!S.tex) S.tex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, S.tex);
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, true);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, cv2);
    gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    kick();
  }
  // a 2D page for the screen: a message, or a folio image with its caption
  function paintScreen(S, img, title, sub) {
    const cv2 = document.createElement("canvas");
    [cv2.width, cv2.height] = SCR_TEX;
    const g = cv2.getContext("2d"), W = cv2.width, H = cv2.height, bar = 92;
    g.fillStyle = "#ffffff"; g.fillRect(0, 0, W, H);
    if (img && img.naturalWidth) {
      const k = Math.min((W - 40) / img.naturalWidth, (H - bar - 30) / img.naturalHeight);
      const w = img.naturalWidth * k, h = img.naturalHeight * k;
      try { g.drawImage(img, (W - w) / 2, (H - bar - h) / 2 + 5, w, h); } catch (e) { /* not drawable */ }
    }
    g.fillStyle = "#14202e"; g.fillRect(0, H - bar, W, bar);
    g.fillStyle = "#e4002b"; g.fillRect(0, H - bar, 10, bar);
    g.fillStyle = "#ffffff"; g.font = "bold 34px Segoe UI, Arial, sans-serif"; g.textBaseline = "middle";
    const tw = S.kind === "liasse" && S.folios.length > 1 ? W - SCR_NAV.bw * 2 - 90 : W - 60;
    g.fillText(title || "", 30, H - bar + 30, tw);
    g.fillStyle = "#b8c4d2"; g.font = "24px Segoe UI, Arial, sans-serif";
    g.fillText(sub || "", 30, H - bar + 68, tw);
    if (!img) { g.fillStyle = "#33414f"; g.font = "36px Segoe UI, Arial, sans-serif"; g.textAlign = "center"; g.fillText(S.msg || "", W / 2, (H - bar) / 2, W - 80); g.textAlign = "left"; }
    // folio navigation, drawn on the screen and clickable (see screenNav): round arrows on both sides and
    // ◀ / ▶ buttons in the bar, greyed at the first / last folio
    if (S.kind === "liasse" && S.folios.length > 1) {
      const n = S.folios.length, can = [S.i > 0, S.i < n - 1];
      for (const [k, cx] of [[0, SCR_NAV.side], [1, W - SCR_NAV.side]]) {
        const cy = (H - bar) / 2;
        g.beginPath(); g.arc(cx, cy, SCR_NAV.r, 0, 2 * Math.PI);
        g.fillStyle = can[k] ? "rgba(20, 32, 46, 0.78)" : "rgba(20, 32, 46, 0.18)"; g.fill();
        g.beginPath();
        const d = k ? 1 : -1;
        g.moveTo(cx + d * 22, cy); g.lineTo(cx - d * 14, cy - 30); g.lineTo(cx - d * 14, cy + 30); g.closePath();
        g.fillStyle = can[k] ? "#ffffff" : "rgba(255, 255, 255, 0.5)"; g.fill();
      }
      for (const [k, x0] of [[0, W - SCR_NAV.bw * 2 - 40], [1, W - SCR_NAV.bw - 25]]) {
        g.fillStyle = can[k] ? "#e4002b" : "#3a4654";
        g.fillRect(x0, H - bar + 14, SCR_NAV.bw, bar - 28);
        g.fillStyle = "#ffffff"; g.font = "bold 40px Segoe UI, Arial, sans-serif"; g.textAlign = "center"; g.textBaseline = "middle";
        g.fillText(k ? "▶" : "◀", x0 + SCR_NAV.bw / 2, H - bar / 2 + 2);
      }
      g.textAlign = "left";
    }
    screenTexFromCanvas(cv2);
  }
  async function showScreen(kind, node) {
    const A = V.av;
    if (!A || !V.gl) return;
    closeScreen(true);
    const e = node != null ? touchedEntry(node) : null;
    const S = A.screen = Object.assign({ kind, node, obj: e ? nodeName(e) : "", i: 0, folios: [], pid: null, msg: "" }, screenFrame(A));
    if (kind === "liasse") {
      const pid = st.model && st.model.project_id;
      S.msg = tr("in.lia.loading"); paintScreen(S, null, `${tr("in.lia.title")}${S.obj ? " — " + S.obj : ""}`, "");
      if (!pid || !isDesignProject(pid)) { S.msg = tr(pid ? "in.lia.manage" : "in.lia.noproj"); paintScreen(S, null, tr("in.lia.title"), tr("in.scr.hint")); return; }
      try {
        const r = await getJSON(`/projects/${encodeURIComponent(pid)}`);
        if (A.screen !== S) return;
        S.pid = pid;
        S.folios = ((r && r.data && r.data.diagrams) || []).map((d, k) => ({ id: d.id, title: d.title || `${k + 1}` }));
        if (!S.folios.length) { S.msg = tr("in.lia.empty"); paintScreen(S, null, tr("in.lia.title"), ""); return; }
        screenFolio(0);
      } catch (err) { S.msg = tr("in.lia.error", { msg: String(err.message || err) }); paintScreen(S, null, tr("in.lia.title"), ""); }
    } else {
      const lk = e ? linkedModel(e) : null;
      if (!lk) { closeScreen(true); if (e) openLinkPicker(e, true); return; }
      S.modelId = lk.model.id; S.modelName = lk.model.name;
      S.msg = tr("in.loading"); paintScreen(S, null, lk.model.name, tr("in.scr.hint"));
      loadScreenModel(S).catch((err) => { if (A.screen === S) { S.msg = String(err.message || err); paintScreen(S, null, lk.model.name, ""); } });
    }
    renderScreenTag();
  }
  function screenFolio(i) {
    const S = V.av && V.av.screen;
    if (!S || S.kind !== "liasse" || !S.folios.length) return;
    S.i = Math.max(0, Math.min(S.folios.length - 1, i));
    const f = S.folios[S.i], img = new Image(), cap = `${tr("in.lia.page", { i: S.i + 1, n: S.folios.length })} — ${f.title}`;
    paintScreen(S, null, cap, tr("in.scr.hint"));
    img.onload = () => { if (V.av && V.av.screen === S && S.folios[S.i] === f) paintScreen(S, img, cap, tr("in.scr.hint")); };
    img.src = folioUrl(S.pid, f.id);
    renderScreenTag();
  }
  // the detailed model, in its own buffers (its frame detected like any model), drawn into a texture
  async function loadScreenModel(S) {
    const gl = V.gl, id = S.modelId;
    const [info, res] = await Promise.all([getJSON(`/insight/models/${id}`), fetch(`/insight/models/${id}/glb`)]);
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const buf = await res.arrayBuffer();
    if (!V.av || V.av.screen !== S) return;
    const { doc, bin } = parseGlb(buf), geo = buildScene(doc, bin);
    const forced = frameStore()[id] || {}, auto = detectFrame(geo, doc), T = frameMatrix({ up: forced.up || auto.up, unit: forced.unit || auto.unit });
    const P = geo.P, N = geo.N, n = geo.staticVerts, rot = T[9] !== 0;
    const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
    for (let k = 0; k < n * 3; k += 3) {
      const x = P[k], y = P[k + 1], z = P[k + 2];
      P[k] = T[0] * x; P[k + 1] = rot ? T[9] * z : T[5] * y; P[k + 2] = rot ? T[6] * y : T[10] * z;
      if (rot) { const ny = N[k + 1]; N[k + 1] = N[k + 2]; N[k + 2] = -ny; }
      for (let j = 0; j < 3; j++) { const v = P[k + j]; if (v < lo[j]) lo[j] = v; if (v > hi[j]) hi[j] = v; }
    }
    if (!isFinite(lo[0])) throw new Error(tr("in.scr.empty"));
    const vao = gl.createVertexArray(), bufs = [];
    gl.bindVertexArray(vao);
    for (const [name, data, size] of [["aPos", P, 3], ["aNor", N, 3], ["aCol", geo.C, 3], ["aId", geo.I, 1]]) {
      const loc = gl.getAttribLocation(V.prog, name);
      if (loc < 0) continue;
      const b = gl.createBuffer(); bufs.push(b);
      gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
      gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, size, gl.FLOAT, false, 0, 0);
    }
    const ib = gl.createBuffer(); bufs.push(ib);
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ib); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, geo.X.subarray(0, geo.staticCount), gl.STATIC_DRAW);
    gl.bindVertexArray(null);
    // the framebuffer the model is drawn into
    const fb = gl.createFramebuffer(), tex = gl.createTexture(), rb = gl.createRenderbuffer(), [tw, th] = [1280, 720];
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, tw, th, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE); gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    gl.bindRenderbuffer(gl.RENDERBUFFER, rb);
    gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT24, tw, th);
    gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
    gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, rb);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
    if (S.tex) gl.deleteTexture(S.tex);
    const c = [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2], r = Math.max(Math.hypot(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]) / 2, 1e-3);
    Object.assign(S, { tex, fb, rb, vao, bufs, count: geo.staticCount, tw, th, mc: c, mr: r, t0: performance.now(), ready: true });
    renderScreenTag();
    kick();
  }
  function renderScreenModel(gl) {  // into the screen's framebuffer: the model turning slowly
    const S = V.av && V.av.screen;
    if (!S || !S.ready || !S.fb) return;
    const yaw = 0.7 + (performance.now() - S.t0) / 1000 * 0.35, pitch = 0.42, fov = 0.8;
    const d = S.mr / Math.sin(fov / 2) * 0.8, dir = dirOf(yaw, pitch);
    const eye = [S.mc[0] + dir[0] * d, S.mc[1] + dir[1] * d, S.mc[2] + dir[2] * d];
    gl.bindFramebuffer(gl.FRAMEBUFFER, S.fb);
    gl.viewport(0, 0, S.tw, S.th);
    gl.clearColor(0.86, 0.9, 0.95, 1);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    gl.enable(gl.DEPTH_TEST);
    gl.useProgram(V.prog);
    gl.uniformMatrix4fv(gl.getUniformLocation(V.prog, "uView"), false, M.lookAt(eye, S.mc, [0, 1, 0]));
    gl.uniformMatrix4fv(gl.getUniformLocation(V.prog, "uProj"), false, M.perspective(fov, S.tw / S.th, d * 0.01, d + S.mr * 4));
    gl.uniformMatrix4fv(gl.getUniformLocation(V.prog, "uModel"), false, IDENT4);
    gl.uniformMatrix3fv(gl.getUniformLocation(V.prog, "uNorm"), false, IDENT3);
    gl.uniform1i(gl.getUniformLocation(V.prog, "uPick"), 0);
    gl.uniform1i(gl.getUniformLocation(V.prog, "uNoSel"), 1);
    gl.uniform3fv(gl.getUniformLocation(V.prog, "uHi"), [1.0, 0.55, 0.1]);
    gl.uniform1f(gl.getUniformLocation(V.prog, "uHiK"), 0.55);
    // texture unit 0 must not hold the screen texture being drawn into (a feedback loop: nothing would be drawn)
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, V.selTex);
    gl.uniform1i(gl.getUniformLocation(V.prog, "uSel"), 0);
    gl.uniform1i(gl.getUniformLocation(V.prog, "uSelW"), V.selWidth || 1);
    gl.bindVertexArray(S.vao);
    gl.drawElements(gl.TRIANGLES, S.count, gl.UNSIGNED_INT, 0);
    gl.bindVertexArray(null);
    gl.uniform1i(gl.getUniformLocation(V.prog, "uNoSel"), 0);
    gl.bindFramebuffer(gl.FRAMEBUFFER, null);
  }
  function closeScreen(quiet) {
    const A = V.av, S = A && A.screen, gl = V.gl;
    if (!S) return;
    if (gl) {
      if (S.tex) gl.deleteTexture(S.tex);
      if (S.fb) gl.deleteFramebuffer(S.fb);
      if (S.rb) gl.deleteRenderbuffer(S.rb);
      if (S.vao) gl.deleteVertexArray(S.vao);
      for (const b of S.bufs || []) gl.deleteBuffer(b);
    }
    A.screen = null;
    renderScreenTag();
    if (!quiet) kick();
  }
  // the camera ray through a canvas point hits the screen? -> distance along the ray, or null
  function screenHitAt(x, y) {
    const S = V.av && V.av.screen;
    if (!S || V.mode !== "avatar") return null;
    const ray = screenRay(x, y), den = ray.d[0] * S.n[0] + ray.d[1] * S.n[1] + ray.d[2] * S.n[2];
    if (Math.abs(den) < 1e-6) return null;
    const t = ((S.c[0] - ray.o[0]) * S.n[0] + (S.c[1] - ray.o[1]) * S.n[1] + (S.c[2] - ray.o[2]) * S.n[2]) / den;
    if (t <= 0) return null;
    const p = [0, 1, 2].map((k) => ray.o[k] + ray.d[k] * t), q = [0, 1, 2].map((k) => p[k] - S.c[k]);
    const u = (q[0] * S.right[0] + q[1] * S.right[1] + q[2] * S.right[2]) / (SCR_W / 2), v = (q[0] * S.up[0] + q[1] * S.up[1] + q[2] * S.up[2]) / (SCR_H / 2);
    return Math.abs(u) <= 1.04 && Math.abs(v) <= 1.04 ? { t, p, tx: (u + 1) / 2 * SCR_TEX[0], ty: (1 - v) / 2 * SCR_TEX[1] } : null;
  }
  // a click on the screen's navigation (arrows, ◀ / ▶): change folio; true when it was one
  function screenNav(hit) {
    const S = V.av && V.av.screen;
    if (!S || S.kind !== "liasse" || S.folios.length < 2 || !hit) return false;
    const [W, H] = SCR_TEX, bar = SCR_NAV.bar, x = hit.tx, y = hit.ty, cy = (H - bar) / 2;
    const near = (cx) => Math.hypot(x - cx, y - cy) <= SCR_NAV.r * 1.3;
    const inBtn = (x0) => x >= x0 - 6 && x <= x0 + SCR_NAV.bw + 6 && y >= H - bar + 6;
    if (near(SCR_NAV.side) || inBtn(W - SCR_NAV.bw * 2 - 40)) { screenFolio(S.i - 1); return true; }
    if (near(W - SCR_NAV.side) || inBtn(W - SCR_NAV.bw - 25)) { screenFolio(S.i + 1); return true; }
    return false;
  }
  // the full viewer, from the screen
  function openScreenViewer() {
    const S = V.av && V.av.screen;
    if (!S) return;
    if (S.kind === "liasse") {
      const i = S.i;
      openLiasse(S.node).then(() => { if (LIA.open && LIA.folios.length) goFolio(i); });
    } else if (S.modelId) { const id = S.modelId; closeScreen(); drillTo(id); }
  }
  function drawScreen(gl, view, proj) {
    const S = V.av && V.av.screen;
    if (!S || V.mode !== "avatar" || !S.tex) return;
    if (!V.tprog) { V.tprog = compile(gl, TVS, TFS); }
    const corner = (u, v, k = 1, off = 0) => [0, 1, 2].map((j) => S.c[j] + S.right[j] * u * SCR_W / 2 * k + S.up[j] * v * SCR_H / 2 * k - S.n[j] * off);
    const a = corner(-1, -1), b = corner(1, -1), c = corner(1, 1), d = corner(-1, 1);
    const quad = new Float32Array([...a, 0, 0, ...b, 1, 0, ...c, 1, 1, ...a, 0, 0, ...c, 1, 1, ...d, 0, 1]);
    // the bezel: a dark frame a little larger, just behind (blue when the pointer is on the screen)
    const e1 = corner(-1, -1, 1.05, 0.01), e2 = corner(1, -1, 1.05, 0.01), e3 = corner(1, 1, 1.05, 0.01), e4 = corner(-1, 1, 1.05, 0.01);
    const bezel = new Float32Array([...e1, ...e2, ...e3, ...e1, ...e3, ...e4]);
    if (!V.scrVao) {
      V.scrVao = gl.createVertexArray(); gl.bindVertexArray(V.scrVao);
      V.scrBuf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, V.scrBuf);
      const lp = gl.getAttribLocation(V.tprog, "aPos"), lu = gl.getAttribLocation(V.tprog, "aUv");
      gl.enableVertexAttribArray(lp); gl.vertexAttribPointer(lp, 3, gl.FLOAT, false, 20, 0);
      gl.enableVertexAttribArray(lu); gl.vertexAttribPointer(lu, 2, gl.FLOAT, false, 20, 12);
      V.bezVao = gl.createVertexArray(); gl.bindVertexArray(V.bezVao);
      V.bezBuf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, V.bezBuf);
      const lg = gl.getAttribLocation(V.gprog, "aPos");
      gl.enableVertexAttribArray(lg); gl.vertexAttribPointer(lg, 3, gl.FLOAT, false, 0, 0);
    }
    gl.useProgram(V.gprog);
    gl.uniformMatrix4fv(gl.getUniformLocation(V.gprog, "uView"), false, view);
    gl.uniformMatrix4fv(gl.getUniformLocation(V.gprog, "uProj"), false, proj);
    gl.uniform4fv(gl.getUniformLocation(V.gprog, "uColor"), S.hover ? [0.15, 0.45, 0.95, 1] : [0.07, 0.08, 0.1, 1]);
    gl.bindVertexArray(V.bezVao); gl.bindBuffer(gl.ARRAY_BUFFER, V.bezBuf); gl.bufferData(gl.ARRAY_BUFFER, bezel, gl.DYNAMIC_DRAW);
    gl.drawArrays(gl.TRIANGLES, 0, 6);
    gl.useProgram(V.tprog);
    gl.uniformMatrix4fv(gl.getUniformLocation(V.tprog, "uView"), false, view);
    gl.uniformMatrix4fv(gl.getUniformLocation(V.tprog, "uProj"), false, proj);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, S.tex);
    gl.uniform1i(gl.getUniformLocation(V.tprog, "uTex"), 0);
    gl.bindVertexArray(V.scrVao); gl.bindBuffer(gl.ARRAY_BUFFER, V.scrBuf); gl.bufferData(gl.ARRAY_BUFFER, quad, gl.DYNAMIC_DRAW);
    gl.drawArrays(gl.TRIANGLES, 0, 6);
    gl.bindVertexArray(null);
  }
  // a small caption above the screen (what it shows, how to open it)
  function renderScreenTag() {
    const el = $("in-scr-tag"), S = V.av && V.av.screen;
    if (!S) { el.hidden = true; return; }
    el.innerHTML = `<strong>${h(S.kind === "liasse" ? tr("in.lia.title") : (S.modelName || ""))}</strong><span>${h(tr(S.kind === "liasse" ? "in.scr.tip.lia" : "in.scr.tip.glb"))}</span>`;
    el.hidden = false;
  }
  function placeScreenTag(m) {
    const el = $("in-scr-tag"), S = V.av && V.av.screen;
    if (el.hidden || !S || V.mode !== "avatar") { if (!el.hidden && (!S || V.mode !== "avatar")) el.style.display = "none"; return; }
    const p = [0, 1, 2].map((j) => S.c[j] + S.up[j] * (SCR_H / 2 + 0.08));
    const x = m[0] * p[0] + m[4] * p[1] + m[8] * p[2] + m[12], y = m[1] * p[0] + m[5] * p[1] + m[9] * p[2] + m[13], w = m[3] * p[0] + m[7] * p[1] + m[11] * p[2] + m[15];
    const cv = $("in-canvas");
    if (w <= 0.05) { el.style.display = "none"; return; }
    el.style.display = "";
    el.style.left = `${(x / w * 0.5 + 0.5) * cv.clientWidth}px`; el.style.top = `${(0.5 - y / w * 0.5) * cv.clientHeight}px`;
  }

  // ---- "go to": put the character in front of an object or a location, or walk it there -----------------
  // A name typed in "📍 Go to…" (an object of the tree, or a location +CODE of EtapX Model linked to
  // this model) or the "selected object" buttons: "place in front" (at once) or "walk there" (a path found on
  // a floor grid around the character: A* over cells where the floor is at its level and nothing stands at
  // body height, then followed point by point with the usual collisions).
  const GOTO = { locs: [], pid: null, model: null };
  async function loadGotoLocs() {
    const pid = st.model && st.model.project_id;
    GOTO.locs = []; GOTO.model = st.model ? st.model.id : null;
    renderGotoList();  // the objects at once, the locations when they come
    if (!pid || !isDesignProject(pid)) return;
    try {
      const r = await getJSON(`/warehouse/projects/${encodeURIComponent(pid)}/locations`);
      if (!st.model || GOTO.model !== st.model.id) return;
      if (r && r.ok !== false && r.scene && r.scene.model && r.scene.model.id === st.model.id) {
        GOTO.locs = [...(r.locations || []), ...(r.plants || [])].filter((l) => l.object && Number.isInteger(l.object.index))
          .map((l) => ({ code: (l.kind === "plant" ? "=" : "+") + l.code, label: l.label || "", node: l.object.index }));
      }
    } catch (e) { /* no EtapX Model locations: objects only */ }
    if (st.model && GOTO.model === st.model.id) renderGotoList();
  }
  function renderGotoList() {
    const dl = $("in-goto-list");
    if (!dl) return;
    const seen = new Set(), opts = [];
    for (const l of GOTO.locs) { const v = `${l.code}${l.label ? " — " + l.label : ""}`; if (!seen.has(v)) { seen.add(v); opts.push(v); } }
    for (const e of (st.model && st.model.summary.nodes) || []) {
      const n = (e.name || "").trim();
      if (n && !seen.has(n) && opts.length < 3000) { seen.add(n); opts.push(n); }
    }
    dl.innerHTML = opts.map((v) => `<option value="${h(v)}"></option>`).join("");
  }
  const gnorm = (v) => String(v || "").toLowerCase().normalize("NFD").replace(/[̀-ͯ]/g, "").replace(/\s+/g, " ").trim();
  function resolveGoto(text) {  // -> node index, or null
    const q = gnorm(String(text || "").split(" — ")[0]), qf = gnorm(text);
    if (!q) return null;
    const bare = q.replace(/^[+=]/, "");
    for (const l of GOTO.locs) if (gnorm(l.code) === q || gnorm(l.code).slice(1) === bare || gnorm(l.label) === qf || gnorm(l.label) === q) return l.node;
    const nodes = (st.model && st.model.summary.nodes) || [];
    let e = nodes.find((x) => gnorm(x.name) === q);
    if (!e) e = nodes.find((x) => gnorm(x.name).includes(q));
    if (e) return e.index;
    const l = GOTO.locs.find((x) => gnorm(x.code).includes(bare) || gnorm(x.label).includes(q));
    return l ? l.node : null;
  }
  // the floor point in front of an object, on its side nearest to `from`, facing it: {pos, yaw} or null
  function frontOf(node, from) {
    const e = nodeEntry(node), bb = e && xfBox(e.subtree_bbox || e.bbox);
    if (!bb) return null;
    const [lo, hi] = bb, c = [(lo[0] + hi[0]) / 2, (lo[2] + hi[2]) / 2], hx = (hi[0] - lo[0]) / 2, hz = (hi[2] - lo[2]) / 2;
    const cands = [];
    for (const gap of [0.9, 1.4, 2.0]) {
      cands.push([c[0] + hx + gap, c[1]], [c[0] - hx - gap, c[1]], [c[0], c[1] + hz + gap], [c[0], c[1] - hz - gap]);
    }
    const f = from || [c[0], 0, c[1] + hz + 3];
    let best = null;
    for (const [x, z] of cands) {
      const y = groundAt(x, Math.max(lo[1], baseY()) + 0.3, z);
      if (!standable(x, y, z)) continue;
      const d = Math.hypot(x - f[0], z - f[2]) + Math.abs(y - (from ? from[1] : y)) * 4;
      if (!best || d < best.d) best = { d, pos: [x, y, z], yaw: Math.atan2(-(c[0] - x), -(c[1] - z)), dist: Math.hypot(c[0] - x, c[1] - z) };
    }
    if (!best) {  // nothing clear around: the nearest side anyway
      const x = c[0], z = c[1] + hz + 1, y = groundAt(x, lo[1] + 0.3, z);
      best = { pos: [x, y, z], yaw: Math.atan2(0, 1) };
    }
    // looking at the object's middle (its eyes go down to a low cabinet, up to a high one)
    const cy = (lo[1] + hi[1]) / 2;
    best.pitch = Math.max(-0.6, Math.min(0.9, Math.atan2(best.pos[1] + V.eyeH - cy, Math.max(0.3, best.dist || 1))));
    return best;
  }
  // a character can stand at (x, y, z): nothing between the knees and above the head, at the centre and around
  function standable(x, y, z) {
    const s = V.eyeH / 1.7;
    for (const [dx, dz] of [[0, 0], [0.22, 0], [-0.22, 0], [0, 0.22], [0, -0.22]]) {
      if (idxRay([x + dx, y + 1.85 * s, z + dz], [0, -1, 0], 1.85 * s - STEP_UP, null)) return false;
    }
    return true;
  }
  function placeInFront(node) {
    if (!st.model || !V.geo) return false;
    if (!V.idx) V.idx = buildIndex();
    const A = V.av, fr = frontOf(node, A ? A.pos : null);
    if (!fr) { flashHint(tr("in.goto.none")); return false; }
    const prev = V.av;
    V.av = { pos: fr.pos.slice(), yaw: fr.yaw, pitch: fr.pitch || 0, pitch3: prev ? prev.pitch3 : 0.3, dist3: prev ? prev.dist3 : 3.5, vy: 0,
      view: prev ? prev.view : "first", goal: null, path: null, stuck: 0, arm: 0, armT: 0, touch: null, focus: null, touchDirty: true };
    if (prev && prev.screen) V.av.screen = prev.screen;
    V.av.placedFor = node;  // "Place in front" of this object: clicked again, the character goes away
    renderTouchLabel();
    enterAvatar(800);
    if ($("in-sel") && st.model) $("in-sel").innerHTML = selHtml();
    return true;
  }
  // A* on a grid of the floor at the character's level, around the character and the target
  function findPath(from, to) {
    const cs = 0.4, pad = 8, y0 = from[1];
    const x0 = Math.min(from[0], to[0]) - pad, z0 = Math.min(from[2], to[2]) - pad;
    let nx = Math.ceil((Math.max(from[0], to[0]) + pad - x0) / cs), nz = Math.ceil((Math.max(from[2], to[2]) + pad - z0) / cs);
    if (nx * nz > 200 * 200) return null;  // too far for a walk: the caller places directly
    const ok = new Int8Array(nx * nz).fill(-1);  // -1 unknown, 0 blocked, 1 walkable (computed on demand)
    const walk = (i, j) => {
      if (i < 0 || j < 0 || i >= nx || j >= nz) return false;
      const k = j * nx + i;
      if (ok[k] < 0) {
        const x = x0 + (i + 0.5) * cs, z = z0 + (j + 0.5) * cs, g = groundAt(x, y0, z);
        ok[k] = Math.abs(g - y0) <= STEP_UP + 0.05 && standable(x, g, z) ? 1 : 0;
      }
      return ok[k] === 1;
    };
    const cell = (p) => [Math.max(0, Math.min(nx - 1, Math.floor((p[0] - x0) / cs))), Math.max(0, Math.min(nz - 1, Math.floor((p[2] - z0) / cs)))];
    const [si, sj] = cell(from), [ti, tj] = cell(to);
    const key = (i, j) => j * nx + i, open = [[0, si, sj]], gs = new Float32Array(nx * nz).fill(Infinity), par = new Int32Array(nx * nz).fill(-1);
    const hh = (i, j) => Math.hypot(i - ti, j - tj);
    gs[key(si, sj)] = 0;
    let found = false, iter = 0;
    // a binary heap on f = g + h
    const push = (it) => { open.push(it); let k = open.length - 1; while (k > 0) { const q = (k - 1) >> 1; if (open[q][0] <= open[k][0]) break; [open[q], open[k]] = [open[k], open[q]]; k = q; } };
    const pop = () => {
      const top = open[0], last = open.pop();
      if (open.length) {
        open[0] = last;
        for (let k = 0; ;) {
          const l = 2 * k + 1, r = l + 1;
          let m = k;
          if (l < open.length && open[l][0] < open[m][0]) m = l;
          if (r < open.length && open[r][0] < open[m][0]) m = r;
          if (m === k) break;
          [open[m], open[k]] = [open[k], open[m]]; k = m;
        }
      }
      return top;
    };
    while (open.length && iter++ < 60000) {
      const [, i, j] = pop();
      if (i === ti && j === tj) { found = true; break; }
      for (const [di, dj] of [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1]]) {
        const a = i + di, b = j + dj;
        if (!walk(a, b) && !(a === ti && b === tj)) continue;
        if (di && dj && (!walk(i + di, j) || !walk(i, j + dj))) continue;  // no corner cutting
        const g = gs[key(i, j)] + (di && dj ? Math.SQRT2 : 1);
        if (g < gs[key(a, b)]) { gs[key(a, b)] = g; par[key(a, b)] = key(i, j); push([g + hh(a, b), a, b]); }
      }
    }
    if (!found) return null;
    const pts = [];
    for (let k = key(ti, tj); k >= 0 && k !== key(si, sj); k = par[k]) pts.unshift([x0 + ((k % nx) + 0.5) * cs, y0, z0 + (Math.floor(k / nx) + 0.5) * cs]);
    // keep only the turns (fewer, straighter legs)
    const out = [];
    for (let k = 0; k < pts.length; k++) {
      const a = out.length ? out[out.length - 1] : from, b = pts[k], c = pts[k + 1];
      if (!c) { out.push(b); break; }
      const d1 = [b[0] - a[0], b[2] - a[2]], d2 = [c[0] - b[0], c[2] - b[2]];
      if (Math.abs(d1[0] * d2[1] - d1[1] * d2[0]) > 1e-6) out.push(b);
    }
    out[out.length - 1] = to.slice();
    return out;
  }
  function walkToNode(node) {
    if (!st.model || !V.geo) return;
    if (!V.av || V.mode !== "avatar") { placeInFront(node); return; }  // no character yet: placed there
    if (!V.idx) V.idx = buildIndex();
    const A = V.av, fr = frontOf(node, A.pos);
    if (!fr) { flashHint(tr("in.goto.none")); return; }
    const path = findPath(A.pos, fr.pos);
    if (!path || !path.length) { flashHint(tr("in.goto.nopath"), true); placeInFront(node); return; }
    A.path = path; A.goal = A.path.shift(); A.goalYaw = fr.yaw; A.goalPitch = fr.pitch; A.stuck = 0;
    V.camAnim = null;
    flashHint(tr("in.goto.walking", { name: nodeName(nodeEntry(node)) }), true);
    kick();
  }
  function gotoText(text, walkIt) {
    const node = resolveGoto(text);
    if (node == null) { flashHint(tr("in.goto.unknown", { q: text })); return; }
    const e = nodeEntry(node);
    if (e) select(e.index, false);
    if (walkIt) walkToNode(node); else placeInFront(node);
  }
  (function wireGoto() {
    const inp = $("in-goto");
    inp.addEventListener("keydown", (ev) => {
      if (ev.key === "Enter") { ev.preventDefault(); gotoText(inp.value, ev.shiftKey); $("in-canvas").focus(); }
      else if (ev.key === "Escape") { inp.value = ""; $("in-canvas").focus(); }
      ev.stopPropagation();
    });
    $("in-goto-place").onclick = () => { if (inp.value.trim()) { gotoText(inp.value, false); $("in-canvas").focus(); } else inp.focus(); };
    $("in-goto-walk").onclick = () => { if (inp.value.trim()) { gotoText(inp.value, true); $("in-canvas").focus(); } else inp.focus(); };
    $("in-detail-body").addEventListener("change", (ev) => {
      const cs = ev.target && ev.target.dataset && ev.target.dataset.connShow;
      if (cs) {  // the wires shown: all / leaving (From) / arriving (To)
        const on = ev.target.checked;
        if (cs === "all") connShow = { from: on, to: on }; else connShow = { ...connShow, [cs]: on };
        try { localStorage.setItem(CONN_SHOW_KEY, JSON.stringify(connShow)); } catch (e) { /* session */ }
        // shown in the view: isolate (else nothing would change on the screen -- the wires are hidden inside the cabinet)
        if (V.look === "all" && (connShow.from || connShow.to)) setLook("isolate"); else { updateSelTex(); kick(); }
        if ($("in-sel") && st.model) $("in-sel").innerHTML = selHtml();
        return;
      }
      if (!ev.target || ev.target.id !== "in-spread") return;
      spreadOn = ev.target.checked;
      try { localStorage.setItem(SPREAD_KEY, spreadOn ? "1" : "0"); } catch (e) { /* session */ }
      updateSelTex(); kick();
      if ($("in-sel") && st.model) $("in-sel").innerHTML = selHtml();
    });
    $("in-detail-body").addEventListener("click", (ev) => {
      const me = ev.target.closest && ev.target.closest("[data-mo-edit]");
      if (me) { editMounted(Number(me.dataset.moEdit)); return; }
      const pk = ev.target.closest && ev.target.closest("[data-pick-node]");
      if (pk) { const n = Number(pk.dataset.pickNode); select(n, false); locate(n, zoomOnPick); return; }
      const b = ev.target.closest && ev.target.closest("[data-goto]");
      if (!b || st.selected == null) return;
      if (b.dataset.goto === "locate") { locate(st.selected, true); return; }
      if (b.dataset.goto === "isolate" || b.dataset.goto === "xray") { setLook(V.look === b.dataset.goto ? "all" : b.dataset.goto); return; }
      if (b.dataset.goto === "hide") { toggleHidden(st.selected); return; }
      if (b.dataset.goto === "ends") { if (V.ends && V.ends.node === st.selected) closeEnds(); else openEnds(st.selected); $("in-sel").innerHTML = selHtml(); return; }
      if (b.dataset.goto === "walk") walkToNode(st.selected);
      else if (V.av && V.av.placedFor === st.selected) removeAvatar();  // the same button again: the character goes away
      else placeInFront(st.selected);
      $("in-canvas").focus();
    });
  })();

  // ---- keyboard (visit mode): physical keys, so Z Q S D (AZERTY) = W A S D (QWERTY) ------------------
  const MOVE = { KeyW: "f", ArrowUp: "f", KeyS: "b", ArrowDown: "b", KeyA: "l", ArrowLeft: "l", KeyD: "r", ArrowRight: "r",
    KeyR: "u", PageUp: "u", KeyF: "d", PageDown: "d" };
  // typing in a field: a text input or a text area; a list (select) keeps only the keys it uses itself (arrows,
  // Enter, Space...), so that the shortcuts (X, C, P...) still work after a choice in the toolbar
  const typing = (e) => {
    const a = document.activeElement;
    if (!a) return false;
    if (a.tagName === "TEXTAREA" || a.isContentEditable) return true;
    if (a.tagName === "INPUT") return a.type !== "range" && a.type !== "checkbox" && a.type !== "button";
    if (a.tagName === "SELECT") return !e || /^(Arrow|Enter|NumpadEnter|Space|Page|Home|End|Tab)/.test(e.code);
    return false;
  };
  // a dialog really open (shown on screen), not a hidden one left in the page
  const dialogOpen = () => [...document.querySelectorAll(".modal, #fn-backdrop")].some((el) => !el.hidden && el.getClientRects().length > 0);
  window.addEventListener("keydown", (e) => {
    if (LINK.open && !view.hidden) {
      if (e.code === "Escape") { closeLinkPicker(); e.preventDefault(); }
      return;
    }
    if (LIA.open && !view.hidden) {
      if (e.code === "Escape") { closeLiasse(); e.preventDefault(); }
      else if (e.code === "ArrowRight" || e.code === "PageDown") { goFolio(LIA.i + 1); e.preventDefault(); }
      else if (e.code === "ArrowLeft" || e.code === "PageUp") { goFolio(LIA.i - 1); e.preventDefault(); }
      return;
    }
    if (view.hidden || !st.model || typing(e) || e.ctrlKey || e.metaKey || e.altKey) return;
    const scr = V.mode === "avatar" && V.av ? V.av.screen : null;
    if (scr && e.code === "Escape") { closeScreen(); e.preventDefault(); return; }
    if (scr && scr.kind === "liasse" && (e.code === "KeyN" || e.code === "KeyB") && !e.repeat) { screenFolio(scr.i + (e.code === "KeyN" ? 1 : -1)); e.preventDefault(); return; }
    const focus = V.mode === "avatar" && V.av ? V.av.focus : null;
    if ((e.code === "KeyL" || e.code === "Enter" || e.code === "NumpadEnter") && focus && !e.repeat) { actLiasse(focus.node); e.preventDefault(); return; }
    if (e.code === "KeyG" && focus && !e.repeat) {  // Shift + G: choose / change / remove the linked model
      if (e.shiftKey) { const en = touchedEntry(focus.node); if (en) openLinkPicker(en); } else actGlb(focus.node);
      e.preventDefault(); return;
    }
    if (e.code === "Backspace" && V.trail.length && !e.repeat) { goBack(); e.preventDefault(); return; }
    if (dialogOpen()) return;
    if (document.activeElement && document.activeElement.tagName === "SELECT") document.activeElement.blur();
    V.run = e.shiftKey;
    if (e.code === "Escape" && V.placing) { cancelPlacing(); return; }
    if (e.code === "KeyV" && !e.repeat) { setMode(V.mode === "walk" ? "orbit" : "walk"); e.preventDefault(); return; }
    if (e.code === "KeyP" && !e.repeat) { if (e.shiftKey) removeAvatar(); else startPlacing(); e.preventDefault(); return; }
    if (e.code === "KeyI" && !e.repeat) { setLook(V.look === "isolate" ? "all" : "isolate"); e.preventDefault(); return; }
    if (e.code === "KeyJ" && !e.repeat) { setLook(V.look === "xray" ? "all" : "xray"); e.preventDefault(); return; }
    if (e.code === "KeyH" && !e.repeat) { if (e.shiftKey) showAll(); else toggleHidden(st.selected); e.preventDefault(); return; }
    if (e.code === "Escape" && V.look !== "all" && !V.placing) { setLook("all"); e.preventDefault(); return; }
    if ((e.code === "KeyX" || (e.key || "").toLowerCase() === "x") && !e.repeat && V.mode === "avatar") {  // X: laser shown / hidden; Shift + X: field of view
      if (e.shiftKey) setShowFov(!V.showFov); else setShowLaser(!V.showLaser);
      e.preventDefault(); return;
    }
    if ((e.key === "+" || e.key === "-" || e.code === "NumpadAdd" || e.code === "NumpadSubtract") && V.mode === "avatar") {  // laser: thicker / finer
      const i = LASER_W.indexOf(V.laserW), up = e.key === "+" || e.code === "NumpadAdd";
      setLaserW(LASER_W[Math.max(0, Math.min(LASER_W.length - 1, (i < 0 ? 3 : i) + (up ? 1 : -1)))]);
      flashHint(`${tr("in.av.laserw")} : ${Math.round(V.laserW * 1000)} mm`, true);
      e.preventDefault(); return;
    }

    if (e.code === "Escape" && V.mode === "avatar" && V.av && V.av.aimMode) { setAimMode(false); e.preventDefault(); return; }
    if (e.code === "KeyC" && !e.repeat && V.mode === "avatar" && V.av) { setAvatarView(V.av.view === "first" ? "third" : "first"); e.preventDefault(); return; }
    if (e.code === "Escape" && V.mode !== "orbit") { setMode("orbit"); return; }
    if (V.mode !== "orbit" && MOVE[e.code]) {
      e.preventDefault();
      stopTour();
      V.camAnim = null;
      V.keys.add(MOVE[e.code]);
      kick();
    }
  });
  // Ctrl held in character mode: the mouse is the scene's (grab cursor), not the laser's
  const ctrlMode = (on) => view.classList.toggle("scene-mouse", !!on && V.mode === "avatar");
  window.addEventListener("keydown", (e) => { if (e.key === "Control") ctrlMode(true); });
  window.addEventListener("keyup", (e) => { if (e.key === "Control") ctrlMode(false); });
  window.addEventListener("blur", () => ctrlMode(false));
  window.addEventListener("keyup", (e) => { V.run = e.shiftKey; if (MOVE[e.code]) V.keys.delete(MOVE[e.code]); });
  window.addEventListener("blur", () => V.keys.clear());

  // ---- animations of the file: playback -------------------------------------------------------
  function animList() {
    const all = (V.scene && V.scene.anims) || [];
    return V.anim.sel < 0 ? all : all.filter((a) => a.index === V.anim.sel);
  }
  const animDuration = () => animList().reduce((m, a) => Math.max(m, a.duration), 0);
  function updateWorld(ov) {
    const sc = V.scene;
    for (const i of sc.order) {
      if (!sc.dynamic.has(i)) continue;
      const local = ov && ov.has(i) ? M.local(ov.get(i)) : sc.restLocal[i];
      const p = sc.parent[i];
      sc.world[i] = p >= 0 ? M.mul(sc.world[p], local) : (V.rootM ? M.mul(V.rootM, local) : local);
    }
  }
  function applyAnim() {
    const sc = V.scene;
    if (!sc) return;
    const ov = new Map();
    for (const a of animList()) {
      const t = Math.min(V.anim.time, a.duration);
      for (const ch of a.channels) {
        const n = sc.nodes[ch.node];
        let o = ov.get(ch.node);
        if (!o) { o = { translation: n.translation || [0, 0, 0], rotation: n.rotation || [0, 0, 0, 1], scale: n.scale || [1, 1, 1] }; ov.set(ch.node, o); }
        o[ch.path] = sampleChannel(ch, t);
      }
    }
    updateWorld(ov);
    kick();
  }
  function stepAnim(dt) {
    const D = animDuration();
    V.anim.time += dt;
    if (V.anim.time > D) {
      if (V.anim.loop && D > 0) V.anim.time %= D;
      else { V.anim.time = D; V.anim.playing = false; }
    }
    applyAnim();
    renderAnimTime();
  }
  function setAnimTime(t) {
    V.anim.time = Math.max(0, Math.min(animDuration(), t));
    applyAnim();
    renderAnimTime();
  }
  function playAnim(on) {
    if (!animList().length) return;
    if (on && V.anim.time >= animDuration()) V.anim.time = 0;
    V.anim.playing = !!on;
    V.last = 0;
    renderAnimBar();
    kick();
  }

  function renderAnimBar() {
    const bar = $("in-anim");
    const all = (V.scene && V.scene.anims) || [];
    bar.hidden = !st.model || !all.length;
    if (bar.hidden) return;
    const label = (a) => a.name || tr("in.anim.n", { n: a.index + 1 });
    const opts = (all.length > 1 ? [[-1, tr("in.anim.all")]] : []).concat(all.map((a) => [a.index, label(a)]));
    if (all.length === 1) V.anim.sel = all[0].index;
    $("in-anim-sel").innerHTML = opts.map(([v, l]) => `<option value="${v}"${v === V.anim.sel ? " selected" : ""}>${h(l)}</option>`).join("");
    const pb = $("in-anim-play");
    pb.textContent = V.anim.playing ? "⏸" : "▶";
    pb.title = tr(V.anim.playing ? "in.anim.pause" : "in.anim.play");
    pb.setAttribute("aria-label", pb.title);
    $("in-anim-loop").checked = V.anim.loop;
    $("in-anim-loop-lbl").textContent = tr("in.anim.loop");
    renderAnimTime();
  }
  function renderAnimTime() {
    const D = animDuration();
    $("in-anim-time").value = D > 0 ? Math.round(V.anim.time / D * 1000) : 0;
    $("in-anim-t").textContent = `${V.anim.time.toFixed(1)} / ${D.toFixed(1)} s`;
    const pb = $("in-anim-play");
    if (pb.textContent !== (V.anim.playing ? "⏸" : "▶")) renderAnimBar();
  }
  $("in-anim-sel").addEventListener("change", (e) => { V.anim.sel = Number(e.target.value); V.anim.time = 0; applyAnim(); renderAnimBar(); });
  $("in-anim-play").addEventListener("click", () => playAnim(!V.anim.playing));
  $("in-anim-loop").addEventListener("change", (e) => { V.anim.loop = e.target.checked; });
  $("in-anim-time").addEventListener("input", (e) => setAnimTime(Number(e.target.value) / 1000 * animDuration()));

  // ---- viewpoints (saved with the model) and guided tour ---------------------------------------
  const views = () => (st.model && st.model.views) || [];
  function camView() {
    let c = V.cam;
    if (V.mode === "avatar" && c.dist > WALK_D * 2) {  // behind the character: kept as a visit view from that eye
      const e = eyeOf(c), d = dirOf(c.yaw, c.pitch);
      c = { target: [e[0] - d[0] * WALK_D, e[1] - d[1] * WALK_D, e[2] - d[2] * WALK_D], dist: WALK_D, yaw: c.yaw, pitch: c.pitch, fov: c.fov };
    }
    return { mode: V.mode === "orbit" ? "orbit" : "walk", target: c.target.map((v) => +v.toFixed(4)), dist: +c.dist.toFixed(4),
      yaw: +c.yaw.toFixed(5), pitch: +c.pitch.toFixed(5), fov: +c.fov.toFixed(5) };
  }
  async function saveViews(list) {
    const r = await postJSON(`/insight/models/${st.model.id}`, { views: list });
    if (!r || !r.ok) { setStatus((r && r.errors && r.errors[0] && r.errors[0].message) || "error", true); return false; }
    st.model.views = r.model.views;
    renderViews();
    return true;
  }
  async function addView(name) {
    if (!st.model) return;
    if (name == null) name = window.prompt(tr("in.view.ask"), tr("in.view.def", { n: views().length + 1 }));
    if (name == null) return;
    const v = Object.assign({ id: `v${Date.now().toString(36)}`, name: name.trim() || tr("in.view.def", { n: views().length + 1 }) }, camView());
    await saveViews(views().concat([v]));
  }
  function goView(v, ms, done) {
    if (!v) return;
    if (v.mode !== V.mode) { V.mode = v.mode; V.keys.clear(); renderModeUI(); }
    animateTo(Object.assign({}, v, { fov: v.fov || FOV0 }), ms == null ? 1000 : ms, done);
  }

  // ---- cameras stored in the GLB (glTF "cameras" on nodes) ---------------------------------------
  // A glTF camera looks down its node's local -Z, +Y up; perspective: yfov (vertical, radians);
  // orthographic: xmag / ymag (half extents). Mapped onto the orbit camera: the eye and the direction
  // are kept, the vertical field of view too (an orthographic view gets the framing of its ymag at
  // the default lens). The roll cannot be kept: the viewer keeps the vertical upright.
  function glbCameras(doc) {
    const out = [], sc = V.scene, cams = doc.cameras || [];
    if (!sc || !cams.length) return out;
    for (const i of sc.order) {
      const n = (doc.nodes || [])[i];
      if (!n || !Number.isInteger(n.camera) || !cams[n.camera]) continue;
      const c = cams[n.camera], w = sc.world[i];
      if (!w) continue;
      const eye = [w[12], w[13], w[14]], raw = [-w[8], -w[9], -w[10]];
      if (!raw.every(Number.isFinite) || Math.hypot(raw[0], raw[1], raw[2]) < 1e-9) continue;
      const f = norm3(raw);
      const toC = [0, 1, 2].map((k) => V.center[k] - eye[k]);
      let d = toC[0] * f[0] + toC[1] * f[1] + toC[2] * f[2];  // pivot: in front of the camera, at the model's depth
      if (!(d > V.radius * 0.05)) d = V.radius;
      d = Math.min(d, V.radius * 50);
      const target = [0, 1, 2].map((k) => eye[k] + f[k] * d);
      let fov = FOV0, dist = d;
      if (c.type === "orthographic" && c.orthographic && c.orthographic.ymag > 0) {
        dist = c.orthographic.ymag * (V.frame ? UNITS[V.frame.unit] || 1 : 1) / Math.tan(FOV0 / 2);
      } else if (c.perspective && c.perspective.yfov > 0) {
        fov = Math.min(3, Math.max(0.05, c.perspective.yfov));
      }
      const back = [-f[0], -f[1], -f[2]];  // dirOf(yaw, pitch) points from the target to the eye
      let yaw = Math.atan2(back[0], back[2]);
      if (Math.hypot(back[0], back[2]) < 0.02) {
        // looking straight down / up: the heading comes from the camera's own up axis (local +Y), so a
        // plan view keeps its orientation (the orbit camera's screen-up is then -(sin yaw, cos yaw))
        const up = [w[4], w[5], w[6]];
        if (Math.hypot(up[0], up[2]) > 1e-6) yaw = back[1] > 0 ? Math.atan2(-up[0], -up[2]) : Math.atan2(up[0], up[2]);
      }
      // the orbit camera stays a hair off the vertical (same bound as the mouse)
      const pitch = Math.max(-1.55, Math.min(1.55, Math.asin(Math.max(-1, Math.min(1, back[1])))));
      out.push({ id: `cam${i}`, node: i, name: (c.name || n.name || "").trim() || tr("in.cam.def", { n: out.length + 1 }),
        ortho: c.type === "orthographic", mode: "orbit", target, dist, fov, yaw, pitch });
    }
    return out;
  }
  async function renameView(i) {
    const v = views()[i];
    const name = window.prompt(tr("in.view.ask"), v.name);
    if (!name || !name.trim()) return;
    await saveViews(views().map((x, k) => (k === i ? Object.assign({}, x, { name: name.trim() }) : x)));
  }
  async function moveView(i, d) {
    const list = views().slice(), j = i + d;
    if (j < 0 || j >= list.length) return;
    [list[i], list[j]] = [list[j], list[i]];
    await saveViews(list);
  }
  async function deleteView(i) {
    if (!window.confirm(tr("in.view.del.ask", { name: views()[i].name }))) return;
    await saveViews(views().filter((_, k) => k !== i));
  }
  function startTour() {
    if (!views().length) return;
    V.tour = { i: -1, holdUntil: 0 };
    nextTourStep();
    renderViews();
  }
  function nextTourStep() {
    if (!V.tour) return;
    V.tour.i += 1;
    if (V.tour.i >= views().length) { stopTour(); return; }
    const tour = V.tour;
    goView(views()[tour.i], 2200, () => { if (V.tour === tour) tour.holdUntil = performance.now() + 1500; });
    renderViews();
  }
  function stopTour() {
    if (!V.tour) return;
    V.tour = null;
    renderViews();
  }
  function renderViews() {
    const sec = $("in-views-sec");
    if (!sec || !st.model) return;
    const list = views(), cur = V.tour ? V.tour.i : -1;
    const tourBtn = list.length ? (V.tour
      ? `<button type="button" class="in-mini on" id="in-tour" title="${h(tr("in.tour.stop"))}">■ ${h(tr("in.tour.stop"))}</button>`
      : `<button type="button" class="in-mini" id="in-tour" title="${h(tr("in.tour.play"))}">▶ ${h(tr("in.tour.play"))}</button>`) : "";
    sec.innerHTML = `<h4 class="in-views-h"><span>${h(tr("in.views"))}</span>${tourBtn}
        <button type="button" class="in-mini" id="in-view-add" title="${h(tr("in.view.add"))}">+ ${h(tr("in.view.add"))}</button></h4>
      ${list.length ? `<ol class="in-views">${list.map((v, i) => `<li class="${i === cur ? "on" : ""}">
          <button type="button" class="in-view-go" data-view="${i}" title="${h(v.name)}"><span class="in-view-mode">${v.mode === "walk" ? "🚶" : "⟳"}</span><span>${h(v.name)}</span></button>
          <button type="button" class="in-model-act" data-vact="up" data-i="${i}" title="${h(tr("in.view.up"))}"${i ? "" : " disabled"}>↑</button>
          <button type="button" class="in-model-act" data-vact="down" data-i="${i}" title="${h(tr("in.view.down"))}"${i < list.length - 1 ? "" : " disabled"}>↓</button>
          <button type="button" class="in-model-act" data-vact="ren" data-i="${i}" title="${h(tr("in.rename"))}">✎</button>
          <button type="button" class="in-model-act" data-vact="del" data-i="${i}" title="${h(tr("in.delete"))}">×</button></li>`).join("")}</ol>`
        : `<p class="hint">${h(tr("in.view.none"))}</p>`}
      <h4 class="in-views-h"><span>${h(tr("in.cams"))}</span></h4>${(V.cams || []).length ? `<ol class="in-views in-cams">${V.cams.map((c, i) => `<li>
          <button type="button" class="in-view-go" data-cam="${i}" title="${h(tr("in.cam.tip"))}"><span class="in-view-mode">📷</span><span>${h(c.name)}${c.ortho ? " <small>(ortho)</small>" : ""}</span></button></li>`).join("")}</ol>`
        : `<p class="hint" id="in-cams-none">${h(tr("in.cams.none"))}</p>`}`;
    sec.querySelectorAll("[data-cam]").forEach((b) => { b.onclick = () => { stopTour(); goView(V.cams[Number(b.dataset.cam)]); }; });
    $("in-view-add").onclick = () => addView();
    if ($("in-tour")) $("in-tour").onclick = () => (V.tour ? stopTour() : startTour());
    sec.querySelectorAll("[data-view]").forEach((b) => { b.onclick = () => { stopTour(); goView(views()[Number(b.dataset.view)]); }; });
    sec.querySelectorAll("[data-vact]").forEach((b) => {
      const i = Number(b.dataset.i);
      b.onclick = () => ({ up: () => moveView(i, -1), down: () => moveView(i, 1), ren: () => renameView(i), del: () => deleteView(i) })[b.dataset.vact]();
    });
  }

  function renderModeUI() {
    for (const m of ["orbit", "walk", "avatar"]) {
      $(`in-mode-${m}`).classList.toggle("on", V.mode === m);
      $(`in-mode-${m}`).setAttribute("aria-pressed", V.mode === m ? "true" : "false");
    }
    $("in-mode-avatar").classList.toggle("placing", V.placing);
    $("in-speed-box").hidden = V.mode === "orbit";
    $("in-eye-box").hidden = V.mode === "orbit" && !V.placing;
    $("in-laser-box").hidden = V.mode !== "avatar";
    $("in-aimrate-box").hidden = true;
    $("in-aim-rate").value = String(V.aimRate);
    $("in-laser-w").value = String(V.laserW);
    $("in-eye").value = String(V.eyeH);
    const third = !!V.av && V.av.view === "third";
    $("in-av-remove").hidden = !V.av;  // the character placed (followed or not): it can be taken away
    $("in-av-remove").textContent = tr("in.av.remove");
    $("in-av-remove").title = tr("in.av.remove.tip");
    $("in-av-view").hidden = V.mode !== "avatar";
    $("in-av-fov").hidden = V.mode !== "avatar";
    $("in-av-laser").hidden = V.mode !== "avatar";
    $("in-av-laser").textContent = tr(V.showLaser ? "in.av.laser.btn.on" : "in.av.laser.btn.off");
    $("in-av-laser").classList.toggle("on", !!V.showLaser);
    $("in-av-laser").setAttribute("aria-pressed", V.showLaser ? "true" : "false");
    $("in-av-laser").title = tr("in.av.laser.tip");
    const aim = V.mode === "avatar" && !!V.av && !!V.av.aimMode;
    $("in-av-aim").hidden = true;  // keyboard laser mode removed: the arrows walk, the mouse aims
    $("in-av-aim").textContent = tr("in.av.aim");
    $("in-av-aim").classList.toggle("on", aim);
    $("in-av-aim").setAttribute("aria-pressed", aim ? "true" : "false");
    view.classList.toggle("aiming", aim);
    $("in-av-fov").textContent = tr("in.av.fov");
    $("in-av-fov").classList.toggle("on", !!V.showFov);
    $("in-av-fov").setAttribute("aria-pressed", V.showFov ? "true" : "false");
    $("in-av-view").textContent = tr(third ? "in.av.third" : "in.av.first");
    $("in-av-view").classList.toggle("on", third);
    $("in-help").textContent = tr(V.mode === "avatar" ? "in.help.avatar" : V.mode === "walk" ? "in.help.walk" : "in.help");
    const hint = $("in-hint");
    if (!hint.classList.contains("err") && !hint.classList.contains("note")) {
      const aimOn = V.mode === "avatar" && V.av && V.av.aimMode;
      hint.hidden = !V.placing && !aimOn;
      hint.textContent = tr(V.placing ? "in.av.place" : "in.av.aim.hint");
      hint.classList.toggle("aim", !V.placing && !!aimOn);
    }
    view.classList.toggle("walking", V.mode !== "orbit");
    view.classList.toggle("placing", V.placing);
  }
  $("in-mode-orbit").addEventListener("click", () => setMode("orbit"));
  $("in-mode-walk").addEventListener("click", () => setMode("walk"));
  $("in-mode-avatar").addEventListener("click", () => setMode("avatar"));
  $("in-av-fov").addEventListener("click", () => { setShowFov(!V.showFov); $("in-canvas").focus(); });
  $("in-av-laser").addEventListener("click", () => { setShowLaser(!V.showLaser); $("in-canvas").focus(); });
  $("in-aim-rate").addEventListener("change", (e) => { setAimRate(Number(e.target.value)); $("in-canvas").focus(); });
  $("in-laser-w").addEventListener("change", (e) => { setLaserW(Number(e.target.value)); $("in-canvas").focus(); });
  $("in-av-aim").addEventListener("click", () => { if (V.av) setAimMode(!V.av.aimMode); $("in-canvas").focus(); });
  $("in-av-view").addEventListener("click", () => { if (V.av) setAvatarView(V.av.view === "first" ? "third" : "first"); $("in-canvas").focus(); });
  $("in-eye").addEventListener("change", (e) => {
    V.eyeH = Number(e.target.value) || 1.7;
    try { localStorage.setItem(EYE_KEY, String(V.eyeH)); } catch (err) { /* this session only */ }
    if (V.mode === "avatar" && V.av) animateTo(avatarPose(), 300);
    redraw();
    $("in-canvas").focus();
  });
  $("in-speed").addEventListener("change", (e) => { V.speed = Number(e.target.value) || 1.4; $("in-canvas").focus(); });


  // ---- right panel: "Model" (information, tree) and "etap AI assistant" tabs. The assistant is the editor's own
  // panel (#panel-assistant), moved here while 3DInsight is shown (as EtapX Manage and EtapX Model do) -----------
  const RTAB_KEY = "electra.insight.rtab";
  const rtabOf = (t) => (t === "ai" || t === "sel" ? t : "info");  // etap AI assistant | Model | Selected object
  try { st.rtab = rtabOf(localStorage.getItem(RTAB_KEY)); } catch (e) { st.rtab = "info"; }
  let aiHome = null;
  const aiObjName = () => { const e = st.selected != null ? nodeEntry(st.selected) : null; return e ? nodeName(e) : ""; };
  const aiHostObj = {
    module: "insight",
    projectId: () => (st.model && st.model.project_id && !st.model.project_archived ? st.model.project_id : null),
    welcome: () => tr(st.model && st.model.project_id ? "in.ai.welcome" : "in.ai.welcome.noproj", { model: st.model ? st.model.name : "" }),
    suggestions: () => {
      const o = aiObjName(), out = [];
      if (o) out.push(tr("in.ai.sug.obj", { obj: o }));
      out.push(tr("in.ai.sug.proj"), tr("in.ai.sug.folios"), tr("in.ai.sug.check"));
      return out;
    },
  };
  function aiTexts() {
    const mine = window.aiHost === aiHostObj;
    const w = document.querySelector("#panel-assistant .ai-welcome"), i = document.getElementById("ai-input");
    if (w) w.textContent = mine ? aiHostObj.welcome() : tr("ai.welcome");
    if (i) i.placeholder = tr(mine ? "in.ai.ph" : "ai.input.ph");
  }
  function mountAI() {
    const p = document.getElementById("panel-assistant"), slot = $("in-ai-slot");
    if (!p || !slot || view.hidden) return;
    if (p.parentNode !== slot) {
      if (!aiHome) aiHome = { parent: p.parentNode, next: p.nextSibling, hidden: p.hidden };
      slot.appendChild(p);
    }
    p.hidden = false;
    p.classList.add("in-docked");
    window.aiHost = aiHostObj;
    aiTexts();
    if (typeof window.aiUseProject === "function") { try { window.aiUseProject(aiHostObj.projectId()); } catch (e) { /* later */ } }
    if (typeof aiSuggestions === "function" && document.getElementById("ai-suggestions")) { try { aiSuggestions(); } catch (e) { /* not ready */ } }
  }
  function unmountAI() {
    const p = document.getElementById("panel-assistant");
    if (aiHome && p) {
      aiHome.parent.insertBefore(p, aiHome.next && aiHome.next.parentNode === aiHome.parent ? aiHome.next : null);
      p.classList.remove("in-docked");
      p.hidden = !!aiHome.hidden;
    }
    aiHome = null;
    if (window.aiHost === aiHostObj) window.aiHost = null;
    aiTexts();
    if (typeof aiSuggestions === "function" && document.getElementById("ai-suggestions")) { try { aiSuggestions(); } catch (e) { /* editor not ready */ } }
  }
  function renderRTabs() {
    $("in-rtab-info").textContent = tr("in.rtab.info");
    $("in-rtab-sel").textContent = tr("in.rtab.sel");
    $("in-rtab-sel").classList.toggle("has-sel", st.selected != null);
    for (const b of view.querySelectorAll("[data-rtab]")) {
      const on = b.dataset.rtab === st.rtab;
      b.classList.toggle("on", on); b.setAttribute("aria-selected", on ? "true" : "false");
    }
    $("in-detail-body").hidden = st.rtab === "ai";
    $("in-side").hidden = st.rtab !== "info";
    // Model and Selected object share the body: one shows the model sections (and the tree docked right), the other #in-sel
    $("in-detail-body").classList.toggle("rtab-sel", st.rtab === "sel");
    $("in-ai-slot").hidden = st.rtab !== "ai";
    if (st.rtab === "ai") mountAI();
  }
  function setRTab(t) {
    st.rtab = rtabOf(t);
    try { localStorage.setItem(RTAB_KEY, st.rtab); } catch (e) { /* this session only */ }
    renderDetail();
    if (st.rtab === "ai") { const i = document.getElementById("ai-input"); if (i) i.focus(); }
  }
  view.querySelectorAll("[data-rtab]").forEach((b) => { b.onclick = () => setRTab(b.dataset.rtab); });

  // ---- object identification (Model section): deterministic rules (scene_identify.py, the same proposal as
  // EtapX Model), the etap AI assistant, or both (the rules, then the AI on what they did not recognise).
  // Nothing is written without the person: the rules' proposal is a checklist, the AI's a proposal to apply ----------
  const ID_PROMPT = {
    fr: { ai: "Identifie les fonctions (=) et les localisations (+) des objets de la scène 3D « {model} » et propose leur création.",
      both: "Les règles déterministes n'ont pas reconnu ces objets de la scène 3D « {model} » : {list}. Identifie-les (fonction = ou localisation +) d'après leur nom et leur place dans l'arborescence, et propose leur création." },
    en: { ai: "Identify the functions (=) and locations (+) of the objects of the 3D scene “{model}” and propose creating them.",
      both: "The deterministic rules did not recognise these objects of the 3D scene “{model}”: {list}. Identify them (function = or location +) from their name and place in the tree, and propose creating them." },
  };
  const idLang = () => (typeof PREFS !== "undefined" && PREFS.lang) || "fr";
  function identHtml() {
    const pid = aiHostObj.projectId(), dis = pid ? "" : " disabled";
    // launch buttons (an action starts): play icon, accent outline; "etap AI assistant" keeps its colours (red "etap")
    const etap = `<em class="in-etap">etap</em> AI assistant`;
    const lbl = { rules: h(tr("in.id.rules")), ai: etap, both: `${h(tr("in.id.both"))} ${etap}` };
    const b = (m) => `<button type="button" class="in-id-go in-id-${m}" data-ident="${m}" title="${h(tr(pid ? `in.id.${m}.tip` : "in.id.noproj"))}"${dis}>
        <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M5 3.5v9l7-4.5z"/></svg><span>${lbl[m]}</span></button>`;
    return `<div class="in-sel-tools in-ident" role="group" aria-label="${h(tr("in.id.lbl"))}"><span class="in-sg-l">${h(tr("in.id.lbl"))}</span>
        <div class="in-id-btns">${b("rules")}${b("ai")}${b("both")}<button type="button" class="in-id-reset" data-ident-reset title="${h(tr("in.id.reset.tip"))}"${st.modelId ? "" : " disabled"}>↺ <span>${h(tr("in.id.reset"))}</span></button></div></div>
      ${pid ? "" : `<small class="in-ident-hint">${h(tr("in.id.noproj"))}</small>`}
      ${st.idMsg ? `<div class="cat-msg ${st.idMsg.kind} in-ident-msg">${h(st.idMsg.text)}</div>` : ""}`;
  }
  function askAI(text) {
    setRTab("ai");
    if (typeof window.aiSend !== "function") { st.idMsg = { kind: "err", text: tr("in.id.noai") }; return; }
    setTimeout(() => { try { window.aiSend(text, "ui"); } catch (e) { /* the assistant shows its own error */ } }, 0);
  }
  function idPrompt(kind, vars) {
    const P = ID_PROMPT[idLang() === "fr" ? "fr" : "en"][kind];  // the assistant's offline planner reads French / English
    return P.replace(/\{(\w+)\}/g, (m, k) => (vars[k] != null ? vars[k] : m));
  }
  function idClose() { const m = document.getElementById("fn-backdrop"); if (m) m.remove(); }
  function idModal(title, body, okLabel, onOk) {
    idClose();
    const bd = document.createElement("div");
    bd.id = "fn-backdrop";
    bd.innerHTML = `<div class="modal fn-modal wh-id-modal" role="dialog" aria-modal="true" aria-labelledby="fn-title">
        <h3 id="fn-title">${h(title)}</h3><div id="in-id-body">${body}</div>
        <div class="cat-msg err" id="fn-error" hidden></div>
        <div class="modal-actions"><button type="button" id="fn-cancel">${h(tr("wh.cancel"))}</button>
          ${onOk ? `<button type="button" class="primary" id="fn-ok">${h(okLabel)}</button>` : ""}</div></div>`;
    document.body.appendChild(bd);
    bd.addEventListener("click", (e) => { if (e.target === bd) idClose(); });
    bd.addEventListener("keydown", (e) => { if (e.key === "Escape") { e.stopPropagation(); idClose(); } });
    bd.querySelector("#fn-cancel").onclick = idClose;
    if (onOk) {
      const ok = bd.querySelector("#fn-ok");
      ok.onclick = async () => {
        ok.disabled = true;
        const err = await onOk(bd);
        ok.disabled = false;
        if (err) { const el = bd.querySelector("#fn-error"); el.hidden = false; el.textContent = err; } else idClose();
      };
    }
    (bd.querySelector("#fn-ok") || bd.querySelector("#fn-cancel")).focus();
    return bd;
  }
  let identBusy = false;
  // the model as if no rule had been applied to it (user request 2026-12-05): refused by the server while released
  function resetModel() {
    const mid = st.modelId;
    if (!mid) return;
    idModal(tr("in.id.reset.title", { m: st.model ? st.model.name : "" }),
      `<p>${h(tr("in.id.reset.body"))}</p><label style="display:flex;align-items:flex-start;gap:8px;margin-top:8px;cursor:pointer"><input type="checkbox" id="in-reset-sync" style="width:auto;flex:none;margin:3px 0 0"><span>${h(tr("in.id.reset.sync"))}</span></label>`,
      tr("in.id.reset.ok"), async (bd) => {
        const sync = !!bd.querySelector("#in-reset-sync").checked;
        let r = null;
        try { r = await postJSON(`/insight/models/${encodeURIComponent(mid)}/reset`, { sync }); } catch (e) { r = null; }
        if (!r || !r.ok) { const e0 = r && r.errors && r.errors[0]; return (e0 && e0.message) || "error"; }
        st.idMsg = { kind: "ok", text: tr("in.id.reset.done", { o: r.objects, d: r.deleted.length, k: r.kept.length, s: r.syncs }) };
        if (st.model && st.modelId === mid) { st.enrich = {}; await loadEnrich(mid); clsEnv.model = null; loadClsEnv(); }
        window.dispatchEvent(new CustomEvent("electra:model-changed", { detail: { model_id: mid, from: "insight" } }));  // EtapX Model reads the model again
        renderDetail();
        return null;
      });
  }
  // a model reset / classified in EtapX Model: the explorer reads it again, without F5 (user report 2026-12-05)
  window.addEventListener("electra:model-changed", async (e) => {
    const d = e.detail || {};
    if (d.from === "insight" || !st.model || st.model.id !== d.model_id) { if (d.from !== "insight" && clsEnv.model === d.model_id) clsEnv.model = null; return; }
    st.enrich = {}; await loadEnrich(d.model_id);
    clsEnv.model = null; loadClsEnv();
    renderDetail();
  });
  async function runIdentify(mode) {
    const pid = aiHostObj.projectId();
    if (!pid || identBusy) return;
    st.idMsg = null;
    const model = st.model ? st.model.name : "";
    if (mode === "ai") { askAI(idPrompt("ai", { model })); return; }
    const both = mode === "both", url = `/warehouse/projects/${encodeURIComponent(pid)}`;
    const bd = idModal(tr("in.id.title"), `<p class="hint">${h(tr("wh.id.loading"))}</p>`, "", null);
    identBusy = true;
    let r = null;
    try { r = await postJSON(`${url}/identify`, { lang: idLang() }); } catch (e) { r = null; } finally { identBusy = false; }
    if (!document.body.contains(bd)) return;
    if (!r || !r.ok) {
      const e0 = r && r.errors && r.errors[0];
      bd.querySelector("#in-id-body").innerHTML = `<div class="cat-msg err">${h(e0 && e0.code === "NOT_FOUND" ? tr("wh.id.noscene") : (e0 && e0.message) || "error")}</div>`;
      return;
    }
    const fr = idLang() === "fr", items = r.items || [], unrec = r.unrecognized || [];
    const refName = (c) => (c ? (fr ? c.name : c.name_en || c.name) : "");
    const badge = (it) => (it.origin === "reference" ? `<span class="cat-badge wh-ref">${h(tr("wh.origin.ref"))}</span>`
      : it.origin === "project" ? `<span class="cat-badge wh-proj">${h(tr("wh.origin.proj"))}</span>` : "");
    const row = (it) => {
      const stb = it.status === "new" ? "" : `<span class="cat-badge none">${h(tr(it.status === "linked" ? "wh.id.st.linked" : "wh.id.st.exists"))}</span>`;
      const cands = it.kind === "plant" && it.origin !== "reference" && (it.candidates || []).length
        ? `<small class="wh-id-cands">${h(tr("wh.id.cands"))} : ${it.candidates.slice(0, 3).map((c) => `${h(refName(c))} (${Math.round(c.score * 100)} %)`).join(", ")}</small>` : "";
      return `<li class="wh-id-row" data-key="${h(it.key)}">
        <input type="checkbox" class="wh-id-check" aria-label="${h(it.code)}"${it.status === "new" ? " checked" : ""}${it.status === "linked" ? " disabled" : ""}>
        <div class="wh-id-main">
          <div class="wh-id-line"><input type="text" class="wh-id-code wh-code" maxlength="100" value="${h(it.code)}"${it.status === "new" ? "" : " readonly"}>
            <strong>${h(fr ? it.label : it.label_en || it.label)}</strong>${it.kind === "plant" && it.status === "new" ? badge(it) : ""}${stb}</div>
          <small>${h([it.object ? tr("wh.id.obj", { name: it.object.name }) : "", it.location ? tr("wh.id.loc", { code: it.location }) : ""].filter(Boolean).join(" · "))}</small>
          ${cands}
          <details class="wh-id-why"><summary>${h(tr("wh.id.why"))}</summary><p>${h(fr ? it.justification : it.justification_en || it.justification)}</p></details>
        </div></li>`;
    };
    const fns = items.filter((i) => i.kind === "plant"), locs = items.filter((i) => i.kind === "location");
    // the objects the rules classify: validated with it -- the explorer reads the model (user request 2026-12-05)
    const objs = (r.objects || []).filter((o) => o.status !== "validated");
    // a main chapter (Functions, Locations): its box selects / deselects its items, its title folds it
    const chapter = (id, title, rows) => `<section class="in-id-ch" data-ch="${id}">
        <h4 class="in-id-h"><input type="checkbox" class="in-id-chk" aria-label="${h(tr("wh.id.all"))} — ${h(title)}">
          <button type="button" class="in-id-fold" aria-expanded="true"><span class="in-id-tw">▾</span>${h(title)} <em>${rows.length}</em></button></h4>
        <ul class="wh-id-list">${rows.map(row).join("")}</ul></section>`;
    const sm = r.scene && r.scene.model ? r.scene.model : {};
    const list = (a, n) => a.slice(0, n).join(", ") + (a.length > n ? "…" : "");
    const rs = r.rules || {};
    const srcTxt = rs.source === "environment" ? tr("in.cls.src.env", { env: rs.env_code || rs.env_name || "", n: rs.count || 0 }) : tr("in.cls.src.def");
    const body = `<p class="cat-sub">${h(tr("wh.id.intro", { name: sm.name || model, pct: Math.round((r.threshold || 0.85) * 100) }))}</p>` +
      `<p class="hint in-id-src${rs.source === "environment" ? " env" : ""}">${h(srcTxt)}</p>` +
      (st.model && sm.id && sm.id !== st.model.id ? `<div class="cat-msg warn">${h(tr("in.id.other", { name: sm.name }))}</div>` : "") +
      (objs.length ? `<div class="cat-msg info">${h(tr("in.id.objs", { n: objs.length }))}</div>` : "") +
      (items.length ? `<div class="in-id-bar" role="toolbar">
          <button type="button" data-idall="1">${h(tr("wh.id.all"))}</button><button type="button" data-idall="0">${h(tr("wh.id.clear"))}</button>
          <span class="in-id-sep"></span><button type="button" data-idfold="1">${h(tr("xs.foldAll"))}</button><button type="button" data-idfold="0">${h(tr("xs.unfoldAll"))}</button>
          <span class="in-id-cnt" aria-live="polite"></span></div>` +
        (fns.length ? chapter("fns", tr("wh.id.fns"), fns) : "") + (locs.length ? chapter("locs", tr("wh.id.locs"), locs) : "")
        : `<div class="cat-msg info">${h(tr("wh.id.none"))}</div>`) +
      ((r.cables || []).length ? `<p class="hint wh-id-unrec">${h(tr("wh.id.cables", { n: r.cables.length, list: list(r.cables, 12) }))}</p>` : "") +
      (unrec.length ? `<p class="hint wh-id-unrec">${h(tr("wh.id.unrec", { list: list(unrec, 20) }))}</p>` : "") +
      (both ? `<div class="cat-msg info">${h(unrec.length ? tr("in.id.next", { n: unrec.length }) : tr("in.id.allrec"))}</div>` : "");
    const canApply = items.some((i) => i.status !== "linked") || objs.length > 0;
    const thenAI = both && unrec.length > 0;
    const okLabel = canApply ? tr(thenAI ? "in.id.apply.ai" : "wh.id.apply") : thenAI ? tr("in.id.go.ai") : "";
    const mb = idModal(tr("in.id.title"), body, okLabel, okLabel ? async (b) => {
      if (canApply) {
        const keys = [], codes = {};
        b.querySelectorAll(".wh-id-row").forEach((li) => {
          if (!li.querySelector(".wh-id-check").checked) return;
          keys.push(li.dataset.key);
          const it = items.find((i) => i.key === li.dataset.key), v = li.querySelector(".wh-id-code").value.trim();
          if (it && v && v !== it.code) codes[it.key] = v;
        });
        keys.unshift(...objs.map((o) => o.key));  // the objects first, the functions / locations after
        if (keys.length) {
          let r2 = null;
          try { r2 = await postJSON(`${url}/identify/apply`, { keys, codes, lang: idLang() }); } catch (e) { r2 = null; }
          if (!r2 || !r2.ok) return (r2 && r2.errors && r2.errors[0] && r2.errors[0].message) || "error";
          st.idMsg = { kind: "ok", text: tr("wh.id.done", { c: (r2.created || []).length, u: (r2.updated || []).length }) +
            ((r2.validated || []).length ? " " + tr("in.id.objs.done", { n: r2.validated.length }) : "") };
          if (st.model) { clsEnv.model = null; loadClsEnv(); window.dispatchEvent(new CustomEvent("electra:model-changed", { detail: { model_id: st.model.id, from: "insight" } })); }  // the explorer (and EtapX Model) read the model again
        } else if (!thenAI) return tr("wh.id.nosel");
      }
      if (thenAI) { idClose(); askAI(idPrompt("both", { model: sm.name || model, list: list(unrec, 80) })); }
      else renderDetail();
      return null;
    } : null);
    // select all / none, chapter by chapter or everything; fold / unfold the chapters
    const boxes = (root) => [...root.querySelectorAll(".wh-id-check")].filter((c) => !c.disabled);
    const sync = () => {
      mb.querySelectorAll(".in-id-ch").forEach((ch) => {
        const cs = boxes(ch), n = cs.filter((c) => c.checked).length, gb = ch.querySelector(".in-id-chk");
        gb.checked = cs.length > 0 && n === cs.length; gb.indeterminate = n > 0 && n < cs.length; gb.disabled = !cs.length;
      });
      const all = boxes(mb), cnt = mb.querySelector(".in-id-cnt");
      if (cnt) cnt.textContent = `${all.filter((c) => c.checked).length} / ${all.length}`;
    };
    mb.querySelectorAll(".in-id-chk").forEach((gb) => { gb.onchange = () => { boxes(gb.closest(".in-id-ch")).forEach((c) => { c.checked = gb.checked; }); sync(); }; });
    mb.querySelectorAll("[data-idall]").forEach((bt) => { bt.onclick = () => { boxes(mb).forEach((c) => { c.checked = bt.dataset.idall === "1"; }); sync(); }; });
    const fold = (ch, f) => { ch.classList.toggle("folded", f); ch.querySelector(".in-id-fold").setAttribute("aria-expanded", String(!f)); };
    mb.querySelectorAll(".in-id-fold").forEach((bt) => { bt.onclick = () => { const ch = bt.closest(".in-id-ch"); fold(ch, !ch.classList.contains("folded")); }; });
    mb.querySelectorAll("[data-idfold]").forEach((bt) => { bt.onclick = () => mb.querySelectorAll(".in-id-ch").forEach((ch) => fold(ch, bt.dataset.idfold === "1")); });
    mb.addEventListener("change", (e) => { if (e.target.classList && e.target.classList.contains("wh-id-check")) sync(); });
    sync();
  }


  // ---- data ----------------------------------------------------------------------------------
  const nodeEntry = (i) => (st.model ? st.model.summary.nodes.find((e) => e.index === i) : null);
  // the name of an object: the one the synchronised raw data give it (a tag, a wire's From / To), else its own
  const nodeName = (e) => ((st.enrich && st.enrich[e.index] && st.enrich[e.index].name) || e.name || (typeof seeCableOf === "function" && seeCableOf(e.index)) || tr("in.unnamed", { i: e.index }));
  async function loadEnrich(id) {
    let r = null;
    try { r = await getJSON(`/insight/models/${id}/enrichment`); } catch (e) { r = null; }
    if (st.modelId !== id || !r || !r.ok) return;
    st.enrich = r.nodes || {};
    if (!Object.keys(st.enrich).length) return;
    // the wires' ends and "is it a wire" depend on the synchronised From / To: measured again, the selection shown again
    if (V.geo) wireCaches.delete(V.geo);
    cacheReset();
    renderDetail();
    if (st.selected != null) select(st.selected);
  }
  function frameNode(i) { const e = nodeEntry(i); if (e) frame(xfBox(e.subtree_bbox || e.bbox)); }
  // several objects in one view: the box around all of them (a terminal strip and its terminals)
  function frameGroup(list) {
    let lo = null, hi = null;
    for (const i of list) {
      const e = nodeEntry(i), b = e ? xfBox(e.subtree_bbox || e.bbox) : null;
      if (!b) continue;
      if (!lo) { lo = b[0].slice(); hi = b[1].slice(); continue; }
      for (let k = 0; k < 3; k++) { lo[k] = Math.min(lo[k], b[0][k]); hi[k] = Math.max(hi[k], b[1][k]); }
    }
    if (lo) frame([lo, hi]);
  }
  // ---- locate an object (tree, search): zoom on it in the orbit view, make it blink, ring it --------------------
  const ZOOMSEL_KEY = "electra.insight.zoomsel";
  let zoomOnPick = true;
  try { zoomOnPick = localStorage.getItem(ZOOMSEL_KEY) !== "0"; } catch (e) { /* default: on */ }
  const LOCATE_MS = 2600;
  function locate(i, zoom) {
    const e = nodeEntry(i);
    if (!e) return;
    // the visit and the character keep their own camera: there the object only blinks and is ringed
    if (zoom && V.mode === "orbit") {
      // centred on the object; the zoom of the moment is kept when it is closer than the default one (1.9 x the
      // object's size), else the default zoom is taken
      let bb = xfBox(e.subtree_bbox || e.bbox);
      // a wire: its From and To ends in the same view, with the equipment at each end (its whole route)
      const R = bb && wireLike(i) ? endsOf(i) : null;
      if (R) {
        const lo = bb[0].slice(), hi = bb[1].slice(), grow = (b2) => { if (b2) for (let k = 0; k < 3; k++) { lo[k] = Math.min(lo[k], b2[0][k]); hi[k] = Math.max(hi[k], b2[1][k]); } };
        for (const q of R.near) { const ne = q != null ? nodeEntry(q) : null; if (ne) grow(xfBox(ne.subtree_bbox || ne.bbox)); }
        bb = [lo, hi];
      }
      if (bb) {
        const [lo, hi] = bb, r = Math.max(Math.hypot(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]) / 2, 1e-3);
        const def = r / Math.sin(V.cam.fov / 2) * (R ? 1.25 : 1.9);
        stopTour();
        // a wire is always framed whole (both ends seen); another object keeps a closer zoom of the moment
        animateTo({ target: [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2], dist: R ? def : Math.min(V.cam.dist, def), yaw: V.cam.yaw, pitch: V.cam.pitch });
      }
    }
    V.blink = { node: i, t0: performance.now(), until: performance.now() + LOCATE_MS + (zoom && V.mode === "orbit" ? 500 : 0) };
    V.locMark = i;  // the ring and the name stay until a click in the 3D view
    kick();
  }
  // ---- what is shown: hidden objects (per model, remembered on this computer), isolate / X-ray on the selection
  const HID_KEY = "electra.insight.hidden";
  V.look = "all";
  const hidStore = () => { try { return JSON.parse(localStorage.getItem(HID_KEY) || "{}") || {}; } catch (e) { return {}; } };
  let hidCache = { id: null, set: new Set() };
  function hiddenSet() {
    const id = st.model ? st.model.id : null;
    if (hidCache.id !== id) hidCache = { id, set: new Set(id ? (hidStore()[id] || []) : []) };
    return hidCache.set;
  }
  function saveHidden() {
    const id = st.model && st.model.id;
    if (!id) return;
    const all = hidStore(), list = [...hiddenSet()];
    if (list.length) all[id] = list; else delete all[id];
    try { localStorage.setItem(HID_KEY, JSON.stringify(all)); } catch (e) { /* this session only */ }
  }
  function setHidden(i, on) {
    const hs = hiddenSet();
    if (on) hs.add(i); else hs.delete(i);
    saveHidden(); updateSelTex(); paintTreeHidden(); renderLook();
    if ($("in-sel") && st.model) $("in-sel").innerHTML = selHtml();
    if (V.av) V.av.touchDirty = true;
    kick();
  }
  // hide / show again (the "Hide" button, the H key): an object hidden by itself or by a parent is shown again
  // (its hidden parents are shown again too: otherwise it would stay out of sight)
  const isHidden = (i) => !!(V.hidFlags && V.hidFlags[i]);
  function toggleHidden(i) {
    if (i == null) return;
    if (!isHidden(i)) { setHidden(i, true); return; }
    const hs = hiddenSet();
    for (let e = nodeEntry(i); e; e = e.parent != null && e.parent >= 0 ? nodeEntry(e.parent) : null) hs.delete(e.index);
    setHidden(i, false);
  }
  function showAll() {
    hiddenSet().clear();
    saveHidden(); updateSelTex(); paintTreeHidden(); renderLook();
    if ($("in-sel") && st.model) $("in-sel").innerHTML = selHtml();
    if (V.av) V.av.touchDirty = true;
    kick();
  }
  function setLook(look) {
    V.look = look === "isolate" || look === "xray" ? look : "all";
    if (V.look !== "all" && st.selected == null) flashHint(tr("in.look.nosel"), true);
    updateSelTex();  // isolate / X-ray: the wires of the selected object (found by the geometry if need be)
    renderLook();
    if ($("in-sel") && st.model) $("in-sel").innerHTML = selHtml();
    kick();
  }
  // the tree: eye of each row, rows hidden (by themselves or by a parent) greyed, "Show all (n)"
  function paintTreeHidden() {
    const box = view;  // the tree is in the inspector, the left bar or its own window
    if (!box) return;
    const hs = hiddenSet(), hf = V.hidFlags;
    box.querySelectorAll(".in-tree [data-eye]").forEach((b) => {
      const i = Number(b.dataset.eye);
      b.classList.toggle("off", hs.has(i));
      b.textContent = hs.has(i) ? "◌" : "👁";
      b.title = tr(hs.has(i) ? "in.look.show.tip" : "in.look.hide.tip");
    });
    box.querySelectorAll(".in-tree .in-node").forEach((b) => b.classList.toggle("hid", !!(hf && hf[Number(b.dataset.node)])));
    const sa = $("in-showall");
    if (sa) { sa.hidden = !hs.size; sa.textContent = tr("in.look.showall", { n: hs.size }); }
  }
  // a pill over the view while something is hidden / isolated / in X-ray
  function renderLook() {
    let el = $("in-look");
    if (!el) {
      el = document.createElement("div");
      el.id = "in-look"; el.className = "in-look";
      $("in-canvas").parentElement.appendChild(el);
      el.addEventListener("click", (e) => {
        const b = e.target.closest("[data-lk]");
        if (!b) return;
        if (b.dataset.lk === "all") setLook("all"); else if (b.dataset.lk === "show") showAll();
      });
    }
    const parts = [];
    if (V.look !== "all") parts.push(`<span>${h(tr(V.look === "isolate" ? "in.look.isolate.on" : "in.look.xray.on"))}</span><button type="button" data-lk="all" title="${h(tr("in.look.back.tip"))}">×</button>`);
    const n = st.model ? hiddenSet().size : 0;
    if (n) parts.push(`<span>${h(tr("in.look.hidden", { n }))}</span><button type="button" data-lk="show">${h(tr("in.look.showall.short"))}</button>`);
    el.innerHTML = parts.join('<i class="in-look-sep"></i>');
    el.hidden = !parts.length;
  }

  // ---- cable from / to: two views beside the scene, each zoomed on one end of the selected object ------------
  // The ends are the two farthest points of the object's geometry (its sub-tree); near each one, the closest
  // equipment of the model (not a floor, wall or room) names the end. Which end is "from" is a guess: ⇄ swaps.
  function subtreeIds(node) {
    const ids = new Set(), stack = [node];
    while (stack.length) { const i = stack.pop(); if (ids.has(i)) continue; ids.add(i); const e = nodeEntry(i); if (e) stack.push(...e.children); }
    return ids;
  }
  // The two ends of a cable = the two points farthest apart ALONG it (geodesic), not in a straight line: a cable
  // that goes up to a tray, along it and comes back down near where it started has its ends close to each other.
  // Its surface is sampled (points along every triangle edge), neighbouring points are linked, separate pieces
  // of the same object are bridged at their closest points, then two Dijkstra sweeps find the farthest pair.
  // the fixed triangles of each object (built once per model): an object's triangles without scanning the scene
  const triIndexes = new WeakMap();
  function trisOf(node) {
    const g = V.geo;
    if (!g) return [];
    let ix = triIndexes.get(g);
    if (!ix) {
      const nt = g.staticCount / 3, nn = g.nodeCount || 1, cnt = new Uint32Array(nn + 1), X = g.X, I = g.I;
      for (let t = 0; t < nt; t++) cnt[(I[X[t * 3]] | 0) + 1]++;
      for (let k = 1; k <= nn; k++) cnt[k] += cnt[k - 1];
      const fill = cnt.slice(0, nn), list = new Uint32Array(nt);
      for (let t = 0; t < nt; t++) list[fill[I[X[t * 3]] | 0]++] = t;
      ix = { start: cnt, list };
      triIndexes.set(g, ix);
    }
    const out = [];
    for (const n of subtreeIds(node)) for (let k = ix.start[n]; k < ix.start[n + 1]; k++) out.push(ix.list[k] * 3);
    return out;
  }
  // The two ends of a cable = the two points farthest apart ALONG it (geodesic), not in a straight line: a cable
  // that goes up to a tray, along it and comes back down near where it started has its ends close to each other.
  // Its surface is sampled into small cubes (voxels, at most ~60 000), neighbouring cubes are linked, separate
  // pieces of the same object are bridged at their closest points, then two Dijkstra sweeps find the farthest pair.
  // (Points linked within a radius made the memory explode on detailed objects: a page crash.)
  function cableEnds(node) {
    const g = V.geo;
    if (!g || !st.model) return null;
    const P = g.P, X = g.X, tris = trisOf(node);
    if (!tris.length || tris.length > 60000 * 3) return null;
    const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
    let totE = 0;
    const len = (a, b) => Math.hypot(P[b] - P[a], P[b + 1] - P[a + 1], P[b + 2] - P[a + 2]);
    for (const k of tris) {
      for (let j = 0; j < 3; j++) { const a = X[k + j] * 3; for (let q = 0; q < 3; q++) { lo[q] = Math.min(lo[q], P[a + q]); hi[q] = Math.max(hi[q], P[a + q]); } }
      totE += len(X[k] * 3, X[k + 1] * 3) + len(X[k + 1] * 3, X[k + 2] * 3) + len(X[k + 2] * 3, X[k] * 3);
    }
    const D = Math.hypot(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]);
    if (!(D > 1e-4)) return null;
    let h = Math.max(D / 1500, totE / 30000), vox = null;
    for (let attempt = 0; attempt < 6; attempt++) {  // coarser cubes until there are not too many
      const map = new Map(), sums = [];
      let over = false;
      const add = (x, y, z) => {
        const key = `${Math.floor((x - lo[0]) / h)},${Math.floor((y - lo[1]) / h)},${Math.floor((z - lo[2]) / h)}`;
        let id = map.get(key);
        if (id === undefined) { id = sums.length / 4; map.set(key, id); sums.push(0, 0, 0, 0); if (id > 60000) over = true; }
        sums[id * 4] += x; sums[id * 4 + 1] += y; sums[id * 4 + 2] += z; sums[id * 4 + 3]++;
      };
      for (const k of tris) {
        for (let j = 0; j < 3 && !over; j++) {
          const a = X[k + j] * 3, b = X[k + (j + 1) % 3] * 3, n = Math.max(1, Math.ceil(len(a, b) / (h * 0.7)));
          for (let i = 0; i < n; i++) { const t = i / n; add(P[a] + (P[b] - P[a]) * t, P[a + 1] + (P[b + 1] - P[a + 1]) * t, P[a + 2] + (P[b + 2] - P[a + 2]) * t); }
        }
        if (over) break;
      }
      if (!over) { vox = { map, sums }; break; }
      h *= 1.8;
    }
    if (!vox) return null;
    const N = vox.sums.length / 4, pts = new Float64Array(N * 3);
    for (let i = 0; i < N; i++) { const c = vox.sums[i * 4 + 3]; pts[i * 3] = vox.sums[i * 4] / c; pts[i * 3 + 1] = vox.sums[i * 4 + 1] / c; pts[i * 3 + 2] = vox.sums[i * 4 + 2] / c; }
    if (N < 2) return null;
    const d3 = (i, j) => Math.hypot(pts[i * 3] - pts[j * 3], pts[i * 3 + 1] - pts[j * 3 + 1], pts[i * 3 + 2] - pts[j * 3 + 2]);
    const adj = Array.from({ length: N }, () => []);
    for (const [key, i] of vox.map) {
      const [cx, cy, cz] = key.split(",").map(Number);
      for (let dx = -1; dx <= 1; dx++) for (let dy = -1; dy <= 1; dy++) for (let dz = -1; dz <= 1; dz++) {
        if (dx < 0 || (dx === 0 && (dy < 0 || (dy === 0 && dz <= 0)))) continue;  // each pair once
        const j = vox.map.get(`${cx + dx},${cy + dy},${cz + dz}`);
        if (j === undefined) continue;
        const d = d3(i, j); adj[i].push(j, d); adj[j].push(i, d);
      }
    }
    vox.map.clear();
    // separate pieces of the object: bridged at their closest points (Kruskal on the pieces)
    const par = Int32Array.from({ length: N }, (_, i) => i), find = (x) => { while (par[x] !== x) { par[x] = par[par[x]]; x = par[x]; } return x; };
    for (let i = 0; i < N; i++) for (let k = 0; k < adj[i].length; k += 2) { const a2 = find(i), b2 = find(adj[i][k]); if (a2 !== b2) par[a2] = b2; }
    const comps = new Map();
    for (let i = 0; i < N; i++) { const c = find(i); let a2 = comps.get(c); if (!a2) comps.set(c, (a2 = [])); a2.push(i); }
    if (comps.size > 1) {
      const cl = [...comps.values()];
      if (cl.length > 40) return null;
      const samp = cl.map((a2) => (a2.length > 300 ? a2.filter((_, i) => i % Math.ceil(a2.length / 300) === 0) : a2));
      const cand = [];
      for (let x = 0; x < cl.length; x++) for (let y = x + 1; y < cl.length; y++) {
        let bd = Infinity, bi = -1, bj = -1;
        for (const i of samp[x]) for (const j of samp[y]) { const d = d3(i, j); if (d < bd) { bd = d; bi = i; bj = j; } }
        cand.push([bd, x, y, bi, bj]);
      }
      cand.sort((u, v) => u[0] - v[0]);
      const cp = cl.map((_, i) => i), cf = (x) => { while (cp[x] !== x) x = cp[x] = cp[cp[x]]; return x; };
      for (const [d, x, y, i, j] of cand) { const a2 = cf(x), b2 = cf(y); if (a2 === b2) continue; cp[a2] = b2; adj[i].push(j, d); adj[j].push(i, d); }
    }
    // Dijkstra (binary heap)
    const sweep = (src) => {
      const dist = new Float64Array(N).fill(Infinity), hp = [];
      const push = (d, i) => { hp.push([d, i]); let c = hp.length - 1; while (c > 0) { const p2 = (c - 1) >> 1; if (hp[p2][0] <= hp[c][0]) break; [hp[p2], hp[c]] = [hp[c], hp[p2]]; c = p2; } };
      const pop = () => { const top = hp[0], last = hp.pop(); if (hp.length) { hp[0] = last; let c = 0; for (;;) { const l = 2 * c + 1, rr = l + 1; let m = c; if (l < hp.length && hp[l][0] < hp[m][0]) m = l; if (rr < hp.length && hp[rr][0] < hp[m][0]) m = rr; if (m === c) break; [hp[m], hp[c]] = [hp[c], hp[m]]; c = m; } } return top; };
      dist[src] = 0; push(0, src);
      while (hp.length) {
        const [d, i] = pop();
        if (d > dist[i]) continue;
        const a2 = adj[i];
        for (let k = 0; k < a2.length; k += 2) { const nd = d + a2[k + 1]; if (nd < dist[a2[k]]) { dist[a2[k]] = nd; push(nd, a2[k]); } }
      }
      let far = src;
      for (let i = 0; i < N; i++) if (dist[i] < Infinity && dist[i] > dist[far]) far = i;
      return { dist, far };
    };
    const ia = sweep(0).far, sa = sweep(ia), ib = sa.far, sb = sweep(ib), Lg = sa.dist[ib];
    if (!(Lg > 1e-4)) return null;
    const pt = (i) => [pts[i * 3], pts[i * 3 + 1], pts[i * 3 + 2]];
    // the cable's direction near each end: the points within 10 % of its length along it
    const inward = (i, dist) => {
      const E = pt(i), s2 = [0, 0, 0];
      let m = 0;
      for (let j = 0; j < N; j++) if (dist[j] < 0.1 * Lg) { s2[0] += pts[j * 3] - E[0]; s2[1] += pts[j * 3 + 1] - E[1]; s2[2] += pts[j * 3 + 2] - E[2]; m++; }
      const l = Math.hypot(s2[0], s2[1], s2[2]);
      return m && l > 1e-9 ? s2.map((x) => x / l) : [1, 0, 0];
    };
    // the connection point: the centre of the cable's end (not a point on its rim), and the cable's thickness there
    const tip = (i, dist, dir) => {
      const lim = Math.min(0.3, 0.03 * Lg), E = pt(i), c = [0, 0, 0];
      let m = 0;
      for (let j = 0; j < N; j++) if (dist[j] <= lim) { c[0] += pts[j * 3]; c[1] += pts[j * 3 + 1]; c[2] += pts[j * 3 + 2]; m++; }
      if (!m) return { p: E, thick: 0.02 };
      c[0] /= m; c[1] /= m; c[2] /= m;
      let r = 0;
      for (let j = 0; j < N; j++) if (dist[j] <= lim) {
        const v = [pts[j * 3] - c[0], pts[j * 3 + 1] - c[1], pts[j * 3 + 2] - c[2]], a = v[0] * dir[0] + v[1] * dir[1] + v[2] * dir[2];
        r = Math.max(r, Math.hypot(v[0] - a * dir[0], v[1] - a * dir[1], v[2] - a * dir[2]));
      }
      // the end itself: back from the centre of that last stretch to the tip, along the cable
      const back = (E[0] - c[0]) * dir[0] + (E[1] - c[1]) * dir[1] + (E[2] - c[2]) * dir[2];
      return { p: [c[0] + dir[0] * back, c[1] + dir[1] * back, c[2] + dir[2] * back], thick: Math.max(0.005, 2 * r) };
    };
    const da = inward(ia, sa.dist), db = inward(ib, sb.dist), ta = tip(ia, sa.dist, da), tb = tip(ib, sb.dist, db);
    const A = ta.p, B = tb.p;
    // the insertion direction: the LAST straight stretch of the wire before its end (a few diameters, 2 cm at
    // least), not the mean over 10 % of its length -- a wire that turns just before the pin goes in along that
    // last stretch (the arrow of the end views must be collinear with it)
    // measured from the CENTRE of the end (the tip, on the wire's axis) to the centroid of a short stretch behind
    // it (on the axis too): a rim vertex as origin would tilt the direction by the wire's radius
    const lastStretch = (i, dist, thick, tipP, wide) => {
      const lim = Math.min(0.1 * Lg, Math.max(0.015, 6 * thick)), lo = Math.min(lim * 0.3, 1.5 * thick), c = [0, 0, 0];
      let m = 0;
      for (let j = 0; j < N; j++) if (dist[j] >= lo && dist[j] <= lim) { c[0] += pts[j * 3]; c[1] += pts[j * 3 + 1]; c[2] += pts[j * 3 + 2]; m++; }
      if (m < 3) return wide;
      const v = [c[0] / m - tipP[0], c[1] / m - tipP[1], c[2] / m - tipP[2]], l = Math.hypot(v[0], v[1], v[2]);
      return l > 1e-9 ? v.map((x) => x / l) : wide;
    };
    const res = { node, L: Lg, pts: [A, B], dirs: [da, db], ins: [lastStretch(ia, sa.dist, ta.thick, A, da), lastStretch(ib, sb.dist, tb.thick, B, db)],
      thick: [ta.thick, tb.thick], near: [nearEquipment(A, node, Lg), nearEquipment(B, node, Lg)] };
    orientByName(res);
    return res;
  }
  // the tags of a wire's ends, read in its name: "FIL_1859_+ARM-F065_vers_+ARM085K06:13" -> +ARM-F065 / +ARM085K06:13
  function wireTags(name) {
    const m = /^(.*?)[\s_]+(?:vers|to|->|→)[\s_]+(.+)$/i.exec(String(name || ""));
    if (!m) return null;
    const pick = (x) => { const k = x.search(/[+=][A-Za-z0-9]/); return (k >= 0 ? x.slice(k) : x).replace(/^[\s_]+|[\s_]+$/g, ""); };
    const a = pick(m[1]), b = pick(m[2]);
    return a && b ? [a, b] : null;
  }
  // ---- the synchronised wires (raw data of EtapX Manage, .s3d): their From / To, and the objects these designate --
  // (the SEE wires of a GLB have no name: their ends are known by the synchronised data only)
  function syncEnds(i) {
    const en = st.enrich && st.enrich[i];
    return en && en.kind === "wire" && (en.from || en.to) ? [String(en.from || ""), String(en.to || "")] : null;
  }
  // an accessory: an object mounted on the device whose tag it carries (SEE: the auxiliary contacts GVAE11 of the
  // breaker =CAB+L1-Q1 are "=CAB+L1-Q1" too, mounted on =CAB+L1-Q1 -- user request 2026-12-05: under Q1)
  const selfMounted = (v) => !!(v && v.parent && String(v.parent).trim() === String(v.name || "").trim());
  function accessoryOf(i) {
    const v = st.enrich && st.enrich[i];
    if (!selfMounted(v)) return null;
    const p = syncNode(v.parent);
    return p != null && p !== i ? p : null;
  }
  let tagNodes = null;  // {en, sm, m: Map(tag -> node)}: the objects by their tag (synchronised, else the GLB's name)
  function tagMap() {
    const en = st.enrich || {}, sm = st.model ? st.model.summary : null;
    if (tagNodes && tagNodes.en === en && tagNodes.sm === sm) return tagNodes.m;
    const m = new Map();
    // a tag carried by several objects: the device's, not that of an accessory mounted on it under the same tag
    for (const acc of [false, true]) for (const [k, v] of Object.entries(en)) {
      const t = v && v.kind !== "wire" && v.kind !== "route" && String(v.name || "").trim();
      if (t && !m.has(t) && selfMounted(v) === acc) m.set(t, Number(k));
    }
    if (sm) for (const e of sm.nodes) { const t = String(e.name || "").trim(); if (t && !m.has(t) && !(en[e.index] && en[e.index].kind === "wire")) m.set(t, e.index); }
    tagNodes = { en, sm, m };
    return m;
  }
  // the object an end designates: the equipment or the terminal by its tag, without its pin / side
  // ("=CAB+L1-T1:L1" -> the equipment =CAB+L1-T1, "=CAB+L1-X0:1:a" -> the terminal =CAB+L1-X0:1; a terminal of several
  // levels: "=CAB+L1-X2:1.EMG1:a" -> the terminal =CAB+L1-X2:1)
  function syncNode(tag) {
    let t = String(tag || "").trim();
    const m = tagMap();
    while (t) {
      if (m.has(t)) return m.get(t);
      const lv = t.replace(/\.[^.:]*$/, "");  // without its level
      if (lv !== t && m.has(lv)) return m.get(lv);
      const k = t.lastIndexOf(":");
      if (k <= 0) break;
      t = t.slice(0, k).trim();
    }
    return null;
  }
  let syncIx = null;  // {en, sm, from: Map(node -> [wire]), to: Map(node -> [wire])}
  function syncIndex() {
    const en = st.enrich || {}, sm = st.model ? st.model.summary : null;
    if (syncIx && syncIx.en === en && syncIx.sm === sm) return syncIx;
    const ix = { en, sm, from: new Map(), to: new Map() };
    for (const k of Object.keys(en)) {
      const w = Number(k), se = syncEnds(w);
      if (!se) continue;
      se.forEach((t, j) => {
        const q = syncNode(t);
        if (q == null || q === w) return;
        const mp = j ? ix.to : ix.from;
        let a = mp.get(q); if (!a) mp.set(q, (a = [])); a.push(w);
      });
    }
    syncIx = ix;
    return ix;
  }
  // the tag of a wire = its own mark, without the From / To designations: "FIL_1859_+ARM-X1:3_vers_+ARM-K6:13" -> 1859,
  // "W12 +A1-K1:2 -> +A1-X1:4" -> W12 ("W" kept when it is the whole mark), "FIL_C-04_…" -> C-04
  function wireTagNo(name) {
    let head = String(name || "").replace(/__\d+$/, "").split(/[\s_]+(?:vers|to|->|→)[\s_]+/i)[0];
    const k = head.search(/[+=][A-Za-z0-9]/);
    if (k > 0) head = head.slice(0, k);
    head = head.replace(/^[\s_\-:.]+|[\s_\-:.]+$/g, "");
    const m = /^(?:fils?|wires?|c[aâ]bles?|cbl|conducteurs?|conductors?)[\s_\-:.]*(.+)$/i.exec(head);
    const t = (m ? m[1] : head).replace(/^[\s_\-:.]+|[\s_\-:.]+$/g, "");
    return t && t.length <= 40 ? t : "";
  }
  const normTag = (x) => String(x || "").toUpperCase().replace(/[^A-Z0-9]/g, "");
  function commonRun(a, b) {  // the longest run of characters the two have in common
    let best = 0;
    for (let i = 0; i < a.length; i++) for (let j = 0; j < b.length; j++) {
      let k = 0;
      while (i + k < a.length && j + k < b.length && a[i + k] === b[j + k]) k++;
      if (k > best) best = k;
    }
    return best;
  }
  // From is the end named first in the wire's name: the ends are swapped when the equipment found at each end
  // matches the other tag better (the geometry alone cannot tell which end is the start)
  function orientByName(r) {
    // a synchronised wire: its From / To are known, and the objects they designate -- the geometric end nearer to the
    // From object is From; these objects are its ends' equipment (whole: an equipment, a terminal)
    const se = syncEnds(r.node);
    if (se) {
      r.tags = se;
      const q = se.map(syncNode), box = (i) => { const e = i != null ? nodeEntry(i) : null; return e ? xfBox(e.subtree_bbox || e.bbox) : null; };
      const dist = (p, bb) => { if (!bb) return 0; let s = 0; for (let k = 0; k < 3; k++) { const v = p[k] < bb[0][k] ? bb[0][k] - p[k] : p[k] > bb[1][k] ? p[k] - bb[1][k] : 0; s += v * v; } return Math.sqrt(s); };
      const b0 = box(q[0]), b1 = box(q[1]);
      if (b0 || b1) {
        const keep = dist(r.pts[0], b0) + dist(r.pts[1], b1), swap = dist(r.pts[1], b0) + dist(r.pts[0], b1);
        if (swap < keep - 1e-9) for (const k of ["pts", "dirs", "ins", "thick", "near"]) if (r[k]) r[k].reverse();
      }
      r.near = [q[0] != null ? q[0] : r.near[0], q[1] != null ? q[1] : r.near[1]];
      return;
    }
    const e = nodeEntry(r.node), tags = e ? wireTags(nodeName(e)) : null;
    r.tags = tags || [null, null];
    if (!tags || r.near[0] == null || r.near[1] == null) return;
    const n0 = normTag(nodeName(nodeEntry(r.near[0]))), n1 = normTag(nodeName(nodeEntry(r.near[1]))), t0 = normTag(tags[0]), t1 = normTag(tags[1]);
    const keep = commonRun(t0, n0) + commonRun(t1, n1), swap = commonRun(t0, n1) + commonRun(t1, n0);
    if (swap > keep) for (const k of ["pts", "dirs", "ins", "thick", "near"]) if (r[k]) r[k].reverse();
  }
  // the wires connected to an object (an equipment, a terminal, a terminal strip...): by the names of the wires
  // ("FIL_12_+ARM-X1:3_vers_+ARM-K6:13": From = X1:3, To = K6 pin 13), else -- isolate / X-ray only, it costs
  // more -- by the geometry (a wire whose end lies on the object). {from: [wire], to: [wire], via "name"|"geo"|""}
  const connCache = new WeakMap();  // summary -> Map(node -> result)
  const wireIdx = new WeakMap();  // summary -> the wires by the forms of their end tags (connOf)
  function connOf(node, geo) {
    const sm = st.model.summary;
    let m = connCache.get(sm);
    if (!m || m.en !== st.enrich) { m = new Map(); m.en = st.enrich; connCache.set(sm, m); }  // synchronised data arrived: again
    const key = `${node}:${geo ? 1 : 0}`;
    if (m.has(key)) return m.get(key);
    const strip = (x) => String(x || "").replace(/__\d+$/, "");
    // the names of the object and of what it holds (a terminal strip and its terminals)
    const own = subtreeIds(node), names = new Set();
    for (const i of own) { const e = nodeEntry(i); if (e && e.name) names.add(normTag(strip(e.name))); if (names.size > 400) break; }
    names.delete("");
    // the forms of a tag compared with them: "+ARM-K6:13" -> ARMK613, ARMK6, K613, K6
    const forms = (tag) => {
      const t = String(tag || ""), noPin = t.replace(/:[^:]*$/, ""), dash = t.lastIndexOf("-");
      const dev = dash >= 0 ? t.slice(dash + 1) : t.replace(/^[+=][A-Za-z0-9_.]*?(?=[A-Za-z]+\d)/, "");
      return [t, noPin, dev, dev.replace(/:[^:]*$/, "")].map(normTag).filter((x) => x.length >= 2);
    };
    const res = { from: [], to: [], via: "" };
    // the wires by the forms of their From / To tags, read ONCE per model: an object's wires are then looked up
    // instead of every node of the model read again for each object (a terminal strip and its terminals, each
    // selection): the selection from EtapX Model shows at once (user report 2026-11-14)
    let ix = wireIdx.get(sm);
    if (!ix) {
      ix = { from: new Map(), to: new Map(), pos: new Map() };
      sm.nodes.forEach((e, k) => {
        const tg = e.name ? wireTags(strip(e.name)) : null;
        if (!tg) return;
        ix.pos.set(e.index, k);
        for (const [end, key] of [[tg[0], "from"], [tg[1], "to"]]) {
          for (const f of new Set(forms(end))) { let a = ix[key].get(f); if (!a) ix[key].set(f, (a = [])); a.push(e.index); }
        }
      });
      wireIdx.set(sm, ix);
    }
    const fromS = new Set(), toS = new Set();
    // the synchronised wires first: their From / To designate the object (or a terminal it holds) exactly
    const sx = syncIndex();
    for (const i of own) for (const w of sx.from.get(i) || []) if (!own.has(w)) fromS.add(w);
    for (const i of own) for (const w of sx.to.get(i) || []) if (!own.has(w) && !fromS.has(w)) toS.add(w);
    const bySync = fromS.size + toS.size;
    for (const nm of names) for (const w of ix.from.get(nm) || []) if (!own.has(w)) fromS.add(w);
    for (const nm of names) for (const w of ix.to.get(nm) || []) if (!own.has(w) && !fromS.has(w)) toS.add(w);
    const ord = (a, b) => (ix.pos.has(a) ? ix.pos.get(a) : a) - (ix.pos.has(b) ? ix.pos.get(b) : b);
    res.from = [...fromS].sort(ord);
    res.to = [...toS].sort(ord);
    if (bySync) res.via = "sync";
    else if (res.from.length || res.to.length) res.via = "name";
    else if (geo) {
      // a wire (by its name, or already measured) whose box meets the object's: its end on the object
      const ob = xfBox(nodeEntry(node) && (nodeEntry(node).subtree_bbox || nodeEntry(node).bbox));
      if (ob) {
        const mg = Math.max(0.01, 0.02 * Math.hypot(ob[1][0] - ob[0][0], ob[1][1] - ob[0][1], ob[1][2] - ob[0][2]));
        const near = (p) => p && [0, 1, 2].every((k) => p[k] >= ob[0][k] - mg && p[k] <= ob[1][k] + mg);
        let tried = 0;
        for (const e of sm.nodes) {
          if (own.has(e.index) || tried >= 40) continue;
          if (!(WIRE_RE.test(nodeName(e)) || wireCache.wire.get(e.index) === true)) continue;
          const wb = xfBox(e.subtree_bbox || e.bbox);
          if (!wb || [0, 1, 2].some((k) => wb[1][k] < ob[0][k] - mg || wb[0][k] > ob[1][k] + mg)) continue;
          tried++;
          const r = endsOf(e.index);
          if (!r) continue;
          const at0 = (r.near && own.has(r.near[0])) || near(r.pts[0]), at1 = (r.near && own.has(r.near[1])) || near(r.pts[1]);
          if (at0) res.from.push(e.index); else if (at1) res.to.push(e.index);
        }
        if (res.from.length || res.to.length) res.via = "geo";
      }
    }
    m.set(key, res);
    return res;
  }
  function nearEquipment(p, node, L) {
    const sm = st.model.summary, own = subtreeIds(node), anc = new Set();
    for (let e = nodeEntry(node); e && e.parent != null; e = nodeEntry(e.parent)) anc.add(e.parent);
    const diag = V.radius * 2, lim = Math.max(1.0, 0.1 * L);
    let best = null, bd = Infinity, bs = Infinity;
    for (const e of sm.nodes) {
      if (own.has(e.index) || anc.has(e.index) || !e.bbox) continue;
      if (WIRE_RE.test(nodeName(e)) || (st.enrich && st.enrich[e.index] && ["wire", "cable"].includes(st.enrich[e.index].kind))) continue;  // another wire
      const bb = xfBox(e.bbox);
      if (!bb) continue;
      const sz = Math.hypot(bb[1][0] - bb[0][0], bb[1][1] - bb[0][1], bb[1][2] - bb[0][2]);
      if (sz > diag * 0.35) continue;  // a floor, a wall, a room, the building: not an equipment
      let q = 0;
      for (let k = 0; k < 3; k++) { const v = p[k] < bb[0][k] ? bb[0][k] - p[k] : p[k] > bb[1][k] ? p[k] - bb[1][k] : 0; q += v * v; }
      const d = Math.sqrt(q);
      if (d > lim) continue;
      if (d < bd - 1e-6 || (Math.abs(d - bd) <= 1e-6 && sz < bs)) { bd = d; bs = sz; best = e; }
    }
    return best ? best.index : null;
  }
  function endCam(E, dir, L, thick) {
    // close on the connection point (25 times the wire's thickness, 10 cm to 1 m), seen the way the main
    // view sees the installation: same orientation, so that left / right / up / down match from one view to the
    // other; in X-ray the cabinet's panels and the other wires do not hide the end
    const dist = Math.max(0.06, Math.min(0.8, 12 * (thick || 0.01)));  // a 2.5 mm wire: 6 cm away
    const yaw = V.mode === "orbit" ? V.cam.yaw : (V.av ? V.av.yaw : V.cam.yaw);
    const pitch = V.mode === "orbit" ? Math.max(-1.2, Math.min(1.2, V.cam.pitch)) : 0.35;
    return { target: E.slice(), yaw, pitch, dist };
  }
  // a wire, a cable, a tray: by its name, else by its shape (long and thin along its own path)
  const WIRE_RE = /^\s*(fil|fils|wire|wires|c[aâ]ble|cable|conducteur|conductor|w)[\s_\-.:0-9]/i;
  // ends and "is it a wire" of an object, computed once per model
  const wireCaches = new WeakMap();  // geometry -> {ends, wire}; an old model's geometry can be freed
  let wireCache = { ends: new Map(), wire: new Map() };
  function cacheReset() {
    if (!V.geo) { wireCache = { ends: new Map(), wire: new Map() }; return; }
    if (!wireCaches.has(V.geo)) wireCaches.set(V.geo, { ends: new Map(), wire: new Map(), info: new Map(), mount: new Map() });
    wireCache = wireCaches.get(V.geo);
  }
  // the wires of the selected object (isolate / X-ray): at each end "From · tag — equipment" in green,
  // "To · tag — equipment" in red, as for a selected wire (the wires keep their own colours)
  const CONN_ENDS_MAX = 30;
  // the wires moved apart side by side on the screen: built again when the view has turned (after a short pause)
  let spreadTimer = 0;
  frameHooks.push(() => {
    const sp = V.spread;
    if (!sp || V.look === "all") return;
    const turned = Math.abs(sp.yaw - V.cam.yaw) > 0.2 || Math.abs(sp.pitch - V.cam.pitch) > 0.2;
    if (!turned || spreadTimer) return;
    spreadTimer = setTimeout(() => { spreadTimer = 0; const s2 = V.spread; if (s2 && s2.key) { buildSpread(s2.key.split(",").map(Number), true); kick(); } }, 250);
  });
  function connMarks(box, pv) {
    const cv = $("in-canvas"), list = V.connEnds;
    if (box.dataset.conn !== String(st.selected) || box.children.length !== list.length * 2) {
      box.dataset.conn = String(st.selected);
      box.innerHTML = list.map(() => '<b class="in-end-mark a"></b><b class="in-end-mark b"></b>').join("");
    }
    list.forEach(({ node, r }, j) => {
      for (let k = 0; k < 2; k++) {
        const el = box.children[j * 2 + k], c = r.pts[k];
        const who = endWho((r.tags && r.tags[k]) || "", r.near ? r.near[k] : null);
        // the tag only: green / red already tell From / To (the words take room for nothing -- user request 2026-11-30)
        const tx = who || tr(k === 0 ? "in.ends.a" : "in.ends.b");
        if (el.textContent !== tx) { el.textContent = tx; el.title = `${nodeName(nodeEntry(node) || { index: node })} — ${tr(k === 0 ? "in.ends.a" : "in.ends.b")} · ${tx}`; }
        const x = pv[0] * c[0] + pv[4] * c[1] + pv[8] * c[2] + pv[12], y = pv[1] * c[0] + pv[5] * c[1] + pv[9] * c[2] + pv[13],
          w = pv[3] * c[0] + pv[7] * c[1] + pv[11] * c[2] + pv[15];
        if (w <= 0.05) { el.style.display = "none"; continue; }
        el.style.display = "";
        placeMark(el, (x / w * 0.5 + 0.5) * cv.clientWidth, (0.5 - y / w * 0.5) * cv.clientHeight);
      }
    });
  }
  // superposed wires (a bundle, a duct, two wires on the same terminal): drawn moved apart where they run
  // together -- each wire is pushed away from the others, a little (about 1.2 times its thickness), only along
  // the stretch they share, with a soft transition at its ends (a light distortion: the pins stay in place).
  // A copy of their triangles, displaced, drawn instead of them in isolate / X-ray (option of the TREE panel)
  const SPREAD_KEY = "electra.insight.spread";
  let spreadOn = true;
  try { spreadOn = localStorage.getItem(SPREAD_KEY) !== "0"; } catch (e) { /* default: on */ }
  function freeSpread() {
    if (V.spread && V.spread.vao && V.gl) { V.gl.deleteVertexArray(V.spread.vao); for (const b of V.spread.bufs) V.gl.deleteBuffer(b); }
    V.spread = null;
  }
  function buildSpread(wires, force) {
    const g = V.geo, gl = V.gl;
    const key = wires && spreadOn ? wires.slice().sort((a, b) => a - b).join(",") : "";
    if (!force && V.spread && V.spread.key === key && V.spread.geo === g) return;
    // the line of sight now (the wires are moved apart across it): from the camera's angles
    const vdir = norm3(dirOf(V.cam.yaw, V.cam.pitch)), vref = norm3(cross(vdir, [0, 1, 0]).every((x) => Math.abs(x) < 1e-6) ? [1, 0, 0] : cross([0, 1, 0], vdir));
    freeSpread();
    if (!key || !g || !gl || wires.length < 2) return;
    const P = g.P, N = g.N, C = g.C, I = g.I, X = g.X, ws = wires.slice(0, 60);
    // the wires' vertices (static geometry only: world coordinates), their thickness
    const verts = new Map(), thick = new Map();
    let tsum = 0, tn = 0;
    for (const w of ws) {
      const tris = trisOf(w);
      if (!tris.length || tris.length > 60000) continue;
      const set = new Set();
      for (const t of tris) for (let k = 0; k < 3; k++) { const v = X[t + k]; if (v < g.staticVerts) set.add(v); }
      verts.set(w, { tris, set });
      const r = endsOf(w), th = r && r.thick ? Math.min(...r.thick) : 0.005;
      thick.set(w, th); tsum += th; tn++;
    }
    if (verts.size < 2) return;
    const hcell = Math.max(0.003, 1.6 * (tsum / Math.max(1, tn)));
    const ck = (x, y, z) => `${Math.floor(x / hcell)},${Math.floor(y / hcell)},${Math.floor(z / hcell)}`;
    // per cell: the points of each wire in it (sum, count); the cells shared by two wires or more
    const cells = new Map();
    for (const [w, { set }] of verts) for (const v of set) {
      const c = ck(P[v * 3], P[v * 3 + 1], P[v * 3 + 2]);
      let o = cells.get(c); if (!o) cells.set(c, (o = new Map()));
      let q = o.get(w); if (!q) o.set(w, (q = [0, 0, 0, 0]));
      q[0] += P[v * 3]; q[1] += P[v * 3 + 1]; q[2] += P[v * 3 + 2]; q[3]++;
    }
    const shared = new Set([...cells].filter(([, o]) => o.size > 1).map(([c]) => c));
    if (!shared.size) return;
    // a fixed side per wire, across its run, used when the wires lie exactly on each other
    const side = new Map();
    ws.forEach((w, k) => {
      const r = endsOf(w);
      let d = r ? [r.pts[1][0] - r.pts[0][0], r.pts[1][1] - r.pts[0][1], r.pts[1][2] - r.pts[0][2]] : [1, 0, 0];
      d = norm3(d);
      let u = cross(d, [0, 1, 0]); if (Math.hypot(u[0], u[1], u[2]) < 1e-3) u = cross(d, [1, 0, 0]);
      u = norm3(u); const vv = cross(d, u), an = (k * 2 * Math.PI) / Math.max(2, ws.length);
      side.set(w, [Math.cos(an) * u[0] + Math.sin(an) * vv[0], Math.cos(an) * u[1] + Math.sin(an) * vv[1], Math.cos(an) * u[2] + Math.sin(an) * vv[2]]);
    });
    // the push of a wire around a point: the WHOLE wire section moves the same way (from the centre of the other
    // wires to its own centre in the shared cells nearby), so the wire is moved, not inflated
    const disp = new Map();  // vertex -> [dx, dy, dz]
    for (const [w, { set }] of verts) {
      const amt = 1.2 * Math.max(thick.get(w), 0.002);
      const cache = new Map();
      for (const v of set) {
        const px = P[v * 3], py = P[v * 3 + 1], pz = P[v * 3 + 2];
        const ix = Math.floor(px / hcell), iy = Math.floor(py / hcell), iz = Math.floor(pz / hcell), ckey = `${ix},${iy},${iz}`;
        let dv = cache.get(ckey);
        if (dv === undefined) {
          let sh = 0, dx = 0, dy = 0, dz = 0;
          // the wire's local run direction: principal axis of its centres in the neighbouring cells -- the push is
          // kept ACROSS the wire (a push along it would move nothing)
          const pts3 = [];
          for (let a = -2; a <= 2; a++) for (let b = -2; b <= 2; b++) for (let d = -2; d <= 2; d++) {
            const o = cells.get(`${ix + a},${iy + b},${iz + d}`), me = o && o.get(w);
            if (me) pts3.push([me[0] / me[3], me[1] / me[3], me[2] / me[3]]);
          }
          let ax = null;
          if (pts3.length >= 2) {
            const m0 = [0, 1, 2].map((j) => pts3.reduce((t, q) => t + q[j], 0) / pts3.length);
            const cv = [[0, 0, 0], [0, 0, 0], [0, 0, 0]];
            for (const q of pts3) for (let i = 0; i < 3; i++) for (let j = 0; j < 3; j++) cv[i][j] += (q[i] - m0[i]) * (q[j] - m0[j]);
            let e = [1, 0.7, 0.3];
            for (let it = 0; it < 12; it++) e = norm3([0, 1, 2].map((i) => cv[i][0] * e[0] + cv[i][1] * e[1] + cv[i][2] * e[2]));
            if (e.every(Number.isFinite)) ax = e;
          }
          if (!ax) { const r = endsOf(w); ax = r ? norm3([r.pts[1][0] - r.pts[0][0], r.pts[1][1] - r.pts[0][1], r.pts[1][2] - r.pts[0][2]]) : [1, 0, 0]; }
          // the wires running together here (shared cells nearby) and their centres
          const near = new Map();
          for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) for (let d = -1; d <= 1; d++) {
            const c = `${ix + a},${iy + b},${iz + d}`;
            if (!shared.has(c)) continue;
            const o = cells.get(c);
            if (!o.get(w)) continue;
            sh++;
            for (const [w2, q] of o) { let t = near.get(w2); if (!t) near.set(w2, (t = [0, 0, 0, 0])); t[0] += q[0]; t[1] += q[1]; t[2] += q[2]; t[3] += q[3]; }
          }
          if (!sh || near.size < 2) dv = null;
          else {
            // moved apart ACROSS the wire and ACROSS the line of sight (side by side on the screen), in their order
            // along that direction (no crossing), centred on the bundle: -1/2, +1/2 / -1, 0, +1 ... wire widths
            let sd = norm3(cross(ax, vdir));
            if (Math.hypot(...cross(ax, vdir)) < 0.15) sd = norm3(cross(ax, Math.abs(ax[1]) < 0.9 ? [0, 1, 0] : [1, 0, 0]));
            if (sd[0] * vref[0] + sd[1] * vref[1] + sd[2] * vref[2] < 0) sd = sd.map((x) => -x);  // the same side all along
            const order = [...near].map(([w2, t]) => [w2, (t[0] * sd[0] + t[1] * sd[1] + t[2] * sd[2]) / t[3], ws.indexOf(w2)])
              .sort((u, v2) => u[1] - v2[1] || u[2] - v2[2]);
            const rank = order.findIndex((x) => x[0] === w), m2 = order.length;
            const f = amt * (rank - (m2 - 1) / 2) * Math.min(1, sh / 6);  // soft at the ends of the shared stretch
            dv = [sd[0] * f, sd[1] * f, sd[2] * f];
          }
          cache.set(ckey, dv);
        }
        if (dv) disp.set(v, dv);
      }
    }
    // the copy: their triangles with the vertices moved
    let nt = 0;
    for (const { tris } of verts.values()) nt += tris.length;
    const nv = nt * 3;  // (nt triangles, 3 vertices each)
    const p2 = new Float32Array(nv * 3), n2 = new Float32Array(nv * 3), c2 = new Float32Array(nv * 3), i2 = new Float32Array(nv);
    let o = 0;
    for (const { tris } of verts.values()) for (const t of tris) for (let k = 0; k < 3; k++, o++) {
      const v = X[t + k], dv = disp.get(v);
      p2[o * 3] = P[v * 3] + (dv ? dv[0] : 0); p2[o * 3 + 1] = P[v * 3 + 1] + (dv ? dv[1] : 0); p2[o * 3 + 2] = P[v * 3 + 2] + (dv ? dv[2] : 0);
      n2[o * 3] = N[v * 3]; n2[o * 3 + 1] = N[v * 3 + 1]; n2[o * 3 + 2] = N[v * 3 + 2];
      c2[o * 3] = C[v * 3]; c2[o * 3 + 1] = C[v * 3 + 1]; c2[o * 3 + 2] = C[v * 3 + 2]; i2[o] = I[v];
    }
    const vao = gl.createVertexArray(), bufs = [];
    gl.bindVertexArray(vao);
    for (const [name, data, size] of [["aPos", p2, 3], ["aNor", n2, 3], ["aCol", c2, 3], ["aId", i2, 1]]) {
      const loc = gl.getAttribLocation(V.prog, name);
      if (loc < 0) continue;
      const b = gl.createBuffer(); bufs.push(b);
      gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
      gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, size, gl.FLOAT, false, 0, 0);
    }
    gl.bindVertexArray(null);
    let maxd = 0; for (const d of disp.values()) maxd = Math.max(maxd, Math.hypot(d[0], d[1], d[2]));
    V.spread = { key, geo: g, vao, bufs, count: o, wires: [...verts.keys()], moved: disp.size, maxd, hcell, yaw: V.cam.yaw, pitch: V.cam.pitch };
  }
  function endsOf(i) {
    cacheReset();
    if (!wireCache.ends.has(i)) wireCache.ends.set(i, cableEnds(i));
    return wireCache.ends.get(i);
  }
  function wireLike(i) {
    cacheReset();
    if (!wireCache.wire.has(i)) wireCache.wire.set(i, wireLikeNow(i));
    return wireCache.wire.get(i);
  }
  // ---- the support an object is mounted on (mounting plate, DIN rail, back of a cabinet…): from the faces of
  // its box, short rays go out (centre and four points of each face); the first other object they meet within a
  // few centimetres, larger than the object itself, is a candidate; the one met by most rays wins, a rail /
  // plate / back named as such first. Read from the geometry: an indication, the 3D model has no "mounted on".
  const SUPPORT_RE = /(rail|din|plaque|platine|fond|chassis|châssis|mounting|plate|panel|panneau|profil|montant|goulotte|tôle|tole|back)/i;
  const DOOR_RE = /(porte|door|capot|cover|couvercle|vantail|portillon|\blid\b|trappe|hatch)/i;
  function doorLike(i) {  // by its name or the words of its properties (semantique.libelle = "Porte Droite"...)
    const e = nodeEntry(i);
    if (!e) return false;
    if (DOOR_RE.test(nodeName(e))) return true;
    // only the properties that name the object (not a free text, a path or a parent that mentions a door)
    const pr = e.props || {};
    for (const [k, v] of Object.entries(pr)) {
      if (typeof v === "string" && v.length < 80 && /(libel|label|name|nom|d[ée]sig|type|cat[ée]g|famil)/i.test(k.split(".").pop()) && DOOR_RE.test(v)) return true;
    }
    return false;
  }
  function boxesOverlap(a, b, tol) {  // two [lo, hi] boxes intersect (tol: margin, m)
    for (let k = 0; k < 3; k++) if (a[0][k] > b[1][k] + tol || b[0][k] > a[1][k] + tol) return false;
    return true;
  }
  function mountedOn(i) {
    const e = nodeEntry(i), bb = e && xfBox(e.subtree_bbox || e.bbox);
    if (!bb || !V.geo) return null;
    cacheReset();
    const mm = wireCache.mount || (wireCache.mount = new Map());
    if (mm.has(i)) return mm.get(i);
    const own = subtreeIds(i), [lo, hi] = bb, size = [0, 1, 2].map((k) => hi[k] - lo[k]);
    const vol = Math.max(1e-12, size[0] * size[1] * size[2]), diag = Math.hypot(size[0], size[1], size[2]);
    const reach = Math.max(0.03, diag * 0.15), votes = new Map();
    for (let ax = 0; ax < 3; ax++) for (const sg of [-1, 1]) {
      const d = [0, 0, 0]; d[ax] = sg;
      const u = (ax + 1) % 3, w = (ax + 2) % 3;
      for (const [fu, fw] of [[0.5, 0.5], [0.2, 0.2], [0.8, 0.2], [0.2, 0.8], [0.8, 0.8]]) {
        const o = [0, 0, 0];
        o[ax] = sg > 0 ? hi[ax] - 1e-4 : lo[ax] + 1e-4;
        o[u] = lo[u] + size[u] * fu; o[w] = lo[w] + size[w] * fw;
        let best = null;
        idxHits(o, d, reach, (t, n, node) => { const nd = Math.round(node); if (!own.has(nd) && (!best || t < best.t)) best = { t, node: nd }; });
        if (!best) continue;
        const he = touchedEntry(best.node);
        if (!he || own.has(he.index)) continue;
        const hb = xfBox(he.subtree_bbox || he.bbox);
        const hv = hb ? Math.max(1e-12, (hb[1][0] - hb[0][0]) * (hb[1][1] - hb[0][1]) * (hb[1][2] - hb[0][2])) : 0;
        const hs = hb ? Math.max(hb[1][0] - hb[0][0], hb[1][1] - hb[0][1], hb[1][2] - hb[0][2]) : 0;
        if (hv < vol && hs < diag * 1.5) continue;  // smaller than the object: a neighbour, not its support
        const v = votes.get(he.index) || { n: 0, gap: Infinity, ax, sg, axes: 0 };
        v.n++; v.gap = Math.min(v.gap, best.t); v.axes |= 1 << ax;
        votes.set(he.index, v);
      }
    }
    // a door, a cover, a lid moves: it holds only what touches it (a button, a screen on the door) -- a bracket a few
    // centimetres behind it is not mounted on it (user report 2026-11-16: "R04 cannot be mounted on MC-P2")
    // ... or what goes through it (a pilot light, a button, a screen in its cut-out: their boxes intersect), even with
    // its body a few centimetres behind (user report 2026-11-16: U103, U105, PL03 lost their "Mounted on")
    for (const [idx, v] of [...votes]) {
      if (v.gap < 0.003 || !doorLike(idx)) continue;
      const de = nodeEntry(idx), db = de && xfBox(de.subtree_bbox || de.bbox);
      // met across the door's thickness (its smallest extent): the object faces the leaf at a distance -- not on it
      const ds = db ? [0, 1, 2].map((k) => db[1][k] - db[0][k]) : null;
      const thin = ds ? ds.indexOf(Math.min(...ds)) : -1;
      if (!db || !boxesOverlap(bb, db, 0.002) || !(v.axes & ~(1 << thin))) votes.delete(idx);
    }
    // the nearest first (what the object rests against), then -- at the same distance, within 5 mm -- a support named
    // as such, then the number of rays
    let minGap = Infinity;
    for (const v of votes.values()) minGap = Math.min(minGap, v.gap);
    let out = null, bs = -Infinity;
    for (const [idx, v] of votes) {
      if (v.gap > minGap + 0.005) continue;
      const sc = (SUPPORT_RE.test(nodeName(nodeEntry(idx))) ? 100 : 0) + v.n - v.gap / reach;
      if (sc > bs) { bs = sc; out = { node: idx, gap: v.gap, ax: v.ax, sg: v.sg }; }
    }
    // every support met, nearest first: the mounting rules of EtapX Admin choose among them by kind (a rail on its
    // mounting plate rather than on the duct beside it -- user rule 2026-11-16)
    if (out) out.cands = [...votes.entries()].sort((a, b) => a[1].gap - b[1].gap || b[1].n - a[1].n).slice(0, 6).map(([k]) => k);
    if (out) {  // the face of the object against its support: its two other dimensions
      const u = (out.ax + 1) % 3, w = (out.ax + 2) % 3;
      out.face = [size[u], size[w]];
    }
    mm.set(i, out);
    return out;
  }
  function surfaceOf(i) {  // the area of an object's surface (m²)
    const g = V.geo;
    if (!g) return 0;
    const P = g.P, X = g.X;
    let area = 0;
    for (const k of trisOf(i)) {
      const a = X[k] * 3, b = X[k + 1] * 3, c = X[k + 2] * 3;
      const ux = P[b] - P[a], uy = P[b + 1] - P[a + 1], uz = P[b + 2] - P[a + 2], vx = P[c] - P[a], vy = P[c + 1] - P[a + 1], vz = P[c + 2] - P[a + 2];
      area += Math.hypot(uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx) / 2;
    }
    return area;
  }
  // a wire's length (along it) and cross-section: the section given by the model (GLB properties of the node or
  // its mesh), else written in its name ("… 1,5 mm² …"), else estimated from the modelled diameter (to check)
  const SEC_KEY = /(section|cross.?sect|csa|querschnitt|secci[oó]n|sezione|mm2|mm²)/i;
  function sectionIn(obj, depth) {
    if (!obj || typeof obj !== "object" || depth > 4) return null;
    for (const [k, v] of Object.entries(obj)) {
      if (SEC_KEY.test(k) && (typeof v === "number" || typeof v === "string")) {
        const m = /(\d+(?:[.,]\d+)?)/.exec(String(v));
        if (m) return Number(m[1].replace(",", "."));
      }
      if (v && typeof v === "object") { const r = sectionIn(v, depth + 1); if (r != null) return r; }
    }
    return null;
  }
  function wireInfo(i) {
    if (i == null || !wireLike(i)) return null;
    cacheReset();
    const im = wireCache.info || (wireCache.info = new Map());
    if (im.has(i)) return im.get(i);
    const r = endsOf(i), e = nodeEntry(i);
    let sec = null, src = null;
    const doc = V.glbDoc, nd = doc && doc.nodes ? doc.nodes[i] : null, mesh = nd && doc.meshes && nd.mesh != null ? doc.meshes[nd.mesh] : null;
    sec = sectionIn(nd && nd.extras, 0);
    if (sec == null) sec = sectionIn(mesh && mesh.extras, 0);
    if (sec != null) src = "glb";
    if (sec == null && e) {
      const m = /(\d+(?:[.,]\d+)?)\s*(?:mm2|mm²|mmq|qmm)/i.exec(nodeName(e));
      if (m) { sec = Number(m[1].replace(",", ".")); src = "name"; }
    }
    const d = r ? surfaceOf(i) / (Math.PI * r.L) : 0;
    const out = { L: r ? r.L : null, sec, src, d, est: d <= 0.02 ? Math.PI * d * d / 4 * 1e6 : null };  // > 20 mm: a tray, a duct
    im.set(i, out);
    return out;
  }
  const fmtSec = (v) => `${Number(v) >= 10 ? Math.round(v) : Math.round(v * 10) / 10} mm²`;
  function wireSecText(w) {
    if (!w) return "";
    if (w.sec != null) return `${fmtSec(w.sec)} ${tr(w.src === "glb" ? "in.w.src.glb" : "in.w.src.name")}`;
    if (w.est == null) return "—";
    return tr("in.w.sec.est", { s: fmtSec(w.est), d: (w.d * 1000).toFixed(1) });
  }
  const NOT_WIRE_RE = /(rail|din|profil|plaque|platine|montant|tôle|tole|plate|panel|panneau)/i;
  function wireLikeNow(i) {
    const e = nodeEntry(i);
    if (!e) return false;
    if (st.enrich && st.enrich[i] && (st.enrich[i].kind === "wire" || st.enrich[i].kind === "cable")) return true;  // a wire / cable of the synchronised raw data
    if (NOT_WIRE_RE.test(nodeName(e)) && !WIRE_RE.test(nodeName(e))) return false;  // a rail, a plate: long, not a wire
    if (WIRE_RE.test(nodeName(e))) return true;
    if ((e.subtree_triangles || 0) > 20000) return false;  // a cabinet, a room: not a wire (and too long to measure)
    // a wire's surface is small next to its extent (pi x d x length, d tiny); a box, a device: about its extent²
    const bb0 = xfBox(e.subtree_bbox || e.bbox);
    if (bb0) {
      const dg = Math.hypot(bb0[1][0] - bb0[0][0], bb0[1][1] - bb0[0][1], bb0[1][2] - bb0[0][2]);
      if (dg > 0 && surfaceOf(i) / (dg * dg) > 0.12) return false;
    }
    const r = endsOf(i), g = V.geo;
    if (!r || !g) return false;
    // its mean diameter from its surface (a tube: area = pi x d x length); a wire is far longer than thick
    const d = surfaceOf(i) / (Math.PI * r.L);
    return r.L > 12 * Math.max(d, 1e-4);
  }
  function openEnds(node) {
    const r = cableEnds(node);
    if (!r) { flashHint(tr("in.ends.fail")); return; }
    r.cams = [endCam(r.pts[0], r.dirs[0], r.L, r.thick[0]), endCam(r.pts[1], r.dirs[1], r.L, r.thick[1])];
    r.home = r.cams.map((c) => Object.assign({}, c, { target: c.target.slice() }));
    V.ends = r;
    if (V.look === "all") { V.endsLook = true; V.look = "xray"; renderLook(); }
    updateSelTex();
    view.classList.add("ends-on");
    renderEnds();
    const e = nodeEntry(node);
    if (e && V.mode === "orbit") frame(xfBox(e.subtree_bbox || e.bbox), undefined, 1.25);  // the main view: the whole route
    kick();
  }
  function closeEnds() {
    V.ends = null; V.endPick = null;
    V.selEnds = st.selected != null && wireLike(st.selected) ? endsOf(st.selected) : null;
    updateSelTex();
    if (V.endsLook) { V.endsLook = false; if (V.look === "xray") { V.look = "all"; renderLook(); } }
    view.classList.remove("end-picking");
    view.classList.remove("ends-on");
    $("in-ends").hidden = true;
    kick();
  }
  function renderEnds() {
    const R = V.ends, box = $("in-ends");
    box.hidden = !R;
    if (!R) return;
    const e = nodeEntry(R.node);
    $("in-ends-title").textContent = tr("in.ends.title", { obj: e ? nodeName(e) : "", len: fmtLen(R.L) });
    $("in-ends-title").title = tr("in.ends.hint");
    $("in-ends-swap").title = tr("in.ends.swap"); $("in-ends-close").title = tr("in.ends.close");
    box.querySelectorAll(".in-end").forEach((el) => {
      const k = Number(el.dataset.end), nn = R.near[k] != null ? nodeEntry(R.near[k]) : null;
      el.querySelector(".in-end-tag").textContent = tr(k === 0 ? "in.ends.a" : "in.ends.b");
      const tag = R.tags && R.tags[k];
      el.querySelector(".in-end-near").textContent = (tag ? tag + " · " : "") + (nn ? tr("in.ends.near", { obj: nodeName(nn) }) : tr("in.ends.none"));
      el.title = tr("in.ends.hint");
      const pk = el.querySelector(".in-end-pick");
      pk.title = tr("in.ends.pick.tip");
      pk.classList.toggle("on", V.endPick === k);
    });
    view.classList.toggle("end-picking", V.endPick != null);
  }
  // 📍 then a click in the main view: that end is put on the clicked point (its view, its equipment follow)
  function setEndAt(x, y) {
    const R = V.ends, k = V.endPick;
    V.endPick = null;
    if (!R || k == null) { renderEnds(); return; }
    const ray = screenRay(x, y), hit = raycast(ray.o, ray.d);
    if (hit) {
      R.pts[k] = hit.p;
      const other = R.pts[1 - k], dv = norm3([other[0] - hit.p[0], other[1] - hit.p[1], other[2] - hit.p[2]]);
      R.dirs[k] = dv;
      if (R.ins) R.ins[k] = dv;
      R.near[k] = nearEquipment(hit.p, R.node, R.L);
      updateSelTex();
      R.cams[k] = endCam(hit.p, dv, R.L, R.thick[k]);
      R.home[k] = Object.assign({}, R.cams[k], { target: R.cams[k].target.slice() });
    }
    renderEnds(); kick();
  }
  function drawEnds(gl) {
    const R = V.ends, cv = $("in-canvas"), cr = cv.getBoundingClientRect(), dpr = cv.width / Math.max(1, cv.clientWidth);
    $("in-ends").querySelectorAll(".in-end").forEach((el) => {
      const k = Number(el.dataset.end), c = R.cams[k], b = el.querySelector(".in-end-body").getBoundingClientRect();
      const x = Math.round((b.left - cr.left) * dpr), y = Math.round((cr.bottom - b.bottom) * dpr), w = Math.round(b.width * dpr), hh = Math.round(b.height * dpr);
      if (w < 4 || hh < 4) return;
      const dir = dirOf(c.yaw, c.pitch), eye = [c.target[0] + dir[0] * c.dist, c.target[1] + dir[1] * c.dist, c.target[2] + dir[2] * c.dist];
      const viewM = M.lookAt(eye, c.target, [0, 1, 0]), projM = M.perspective(0.9, w / hh, Math.max(0.005, c.dist * 0.01), c.dist + V.radius * 4);
      paintInsertion(el, (R.ins && R.ins[k]) || R.dirs[k], dir, { pv: M.mul(projM, viewM), tip: R.pts[k], len: c.dist * 0.12, bw: b.width, bh: b.height });
      gl.enable(gl.SCISSOR_TEST);
      gl.viewport(x, y, w, hh); gl.scissor(x, y, w, hh);
      const th = document.documentElement.dataset.theme, dark = th === "dark" || th === "etap";
      gl.clearColor(dark ? 0.1 : 0.95, dark ? 0.11 : 0.96, dark ? 0.13 : 0.98, 1);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      gl.useProgram(V.prog);
      gl.uniformMatrix4fv(gl.getUniformLocation(V.prog, "uView"), false, M.lookAt(eye, c.target, [0, 1, 0]));
      gl.uniformMatrix4fv(gl.getUniformLocation(V.prog, "uProj"), false, M.perspective(0.9, w / hh, Math.max(0.005, c.dist * 0.01), c.dist + V.radius * 4));
      gl.uniform1i(gl.getUniformLocation(V.prog, "uPick"), 0);
      gl.uniform1i(gl.getUniformLocation(V.prog, "uNoSel"), 0);
      gl.uniform3fv(gl.getUniformLocation(V.prog, "uHi"), [1.0, 0.55, 0.1]);
      gl.uniform1f(gl.getUniformLocation(V.prog, "uHiK"), 0.55);
      gl.uniform1i(gl.getUniformLocation(V.prog, "uMode"), 0); gl.uniform1i(gl.getUniformLocation(V.prog, "uGhost"), 0);
      gl.bindVertexArray(V.vao);
      const uM = gl.getUniformLocation(V.prog, "uModel"), uN = gl.getUniformLocation(V.prog, "uNorm");
      const uMd = gl.getUniformLocation(V.prog, "uMode"), uGh = gl.getUniformLocation(V.prog, "uGhost");
      const uGr = gl.getUniformLocation(V.prog, "uGrow"), uFl = gl.getUniformLocation(V.prog, "uFlat");
      const pass = (mode, ghost) => {
        gl.uniform1i(uMd, mode); gl.uniform1i(uGh, ghost ? 1 : 0);
        gl.uniformMatrix4fv(uM, false, IDENT4); gl.uniformMatrix3fv(uN, false, IDENT3);
        if (V.staticCount) gl.drawElements(gl.TRIANGLES, V.staticCount, gl.UNSIGNED_INT, 0);
        for (const g of V.groups) {
          const wm = V.scene.world[g.node];
          gl.uniformMatrix4fv(uM, false, wm); gl.uniformMatrix3fv(uN, false, cofactor(wm));
          gl.drawElements(gl.TRIANGLES, g.count, gl.UNSIGNED_INT, g.start * 4);
        }
      };
      if (V.look === "xray" && st.selected === R.node) {
        gl.enable(gl.BLEND); gl.blendFuncSeparate(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA, gl.ONE, gl.ONE_MINUS_SRC_ALPHA); gl.depthMask(false);
        pass(2, true);
        gl.uniform1f(uGr, Math.max(0.0015, c.dist * 0.006)); gl.uniform4fv(uFl, [1.0, 0.82, 0.1, 0.55]);
        pass(1, false);
        gl.uniform1f(uGr, 0); gl.uniform4fv(uFl, [0, 0, 0, 0]);
        gl.depthMask(true); gl.disable(gl.BLEND);
        gl.uniform3fv(gl.getUniformLocation(V.prog, "uHi"), [1.0, 0.3, 0.0]); gl.uniform1f(gl.getUniformLocation(V.prog, "uHiK"), 0.9);
        pass(1, false);
      } else if (V.look === "isolate" && st.selected === R.node) {
        // isolated: the wire and the equipment at its ends only, as in the main view
        gl.uniform3fv(gl.getUniformLocation(V.prog, "uHi"), [1.0, 0.3, 0.0]); gl.uniform1f(gl.getUniformLocation(V.prog, "uHiK"), 0.9);
        pass(1, false);
      } else pass(0, false);
      gl.uniform1i(uMd, 0); gl.uniform1i(uGh, 0);
      gl.bindVertexArray(null);
      gl.disable(gl.SCISSOR_TEST);
    });
    gl.viewport(0, 0, cv.width, cv.height);
  }
  // how the wire goes into its pin, seen in the end view: an arrow drawn on the connection point (pointing the
  // way the wire is pushed in) and a text "the wire arrives from the top / left / front…", in the view's frame
  // (left / right / front as seen on the screen, top / bottom true vertical)
  function paintInsertion(el, inward, camDir, proj) {
    const box = el.querySelector(".in-ins"), txt = el.querySelector(".in-ins-txt");
    if (!box || !inward) return;
    const fwd = [-camDir[0], -camDir[1], -camDir[2]];  // the view's direction (into the screen)
    let right = cross(fwd, [0, 1, 0]);
    if (Math.hypot(right[0], right[1], right[2]) < 1e-6) right = [1, 0, 0];
    right = norm3(right);
    const up = cross(right, fwd);
    const ins = [-inward[0], -inward[1], -inward[2]];  // the push into the pin: from the wire towards its end
    const sx = ins[0] * right[0] + ins[1] * right[1] + ins[2] * right[2], sy = ins[0] * up[0] + ins[1] * up[1] + ins[2] * up[2];
    const sz = ins[0] * fwd[0] + ins[1] * fwd[1] + ins[2] * fwd[2];
    let ang = Math.atan2(-sy, sx) * 180 / Math.PI, flat = Math.hypot(sx, sy) < 0.35;  // mostly along the view: ⊗ / ⊙
    // exact: the tip and a point of the wire behind it, projected by the view's own matrices -> the arrow lies on
    // the wire's image at the tip (tangent), placed on the tip (the view may have been panned / zoomed)
    if (proj) {
      const P = proj.tip, Q = [P[0] + inward[0] * proj.len, P[1] + inward[1] * proj.len, P[2] + inward[2] * proj.len];
      const scr = (X) => { const m = proj.pv, x = m[0] * X[0] + m[4] * X[1] + m[8] * X[2] + m[12], y = m[1] * X[0] + m[5] * X[1] + m[9] * X[2] + m[13], w = m[3] * X[0] + m[7] * X[1] + m[11] * X[2] + m[15];
        return w > 1e-6 ? [(x / w * 0.5 + 0.5) * proj.bw, (0.5 - y / w * 0.5) * proj.bh] : null; };
      const a = scr(P), q = scr(Q);
      if (a && q) {
        const dx = a[0] - q[0], dy = a[1] - q[1];  // from the wire towards the tip, on the screen
        if (Math.hypot(dx, dy) > 2) ang = Math.atan2(dy, dx) * 180 / Math.PI;
        flat = Math.hypot(dx, dy) < 6;  // the wire comes straight at / away from the viewer: ⊗ / ⊙
        box.style.left = `${a[0]}px`; box.style.top = `${a[1]}px`;
      }
    }
    const svg = box.querySelector(".in-ins-arrow"), dp = box.querySelector(".in-ins-depth");
    const tf = `rotate(${ang.toFixed(1)}deg)`;
    if (svg.style.transform !== tf) svg.style.transform = tf;
    svg.style.display = flat ? "none" : "";
    const sym = flat ? (sz > 0 ? "⊗" : "⊙") : "";
    if (dp.textContent !== sym) dp.textContent = sym;
    // where it arrives from = the wire's direction near its end (inward), by its main components
    const parts = [], wy = inward[1], wr = inward[0] * right[0] + inward[1] * right[1] + inward[2] * right[2];
    const hf = norm3([fwd[0], 0, fwd[2]]);  // horizontal: a vertical wire is not "front" because the view looks down
    const wf = -(inward[0] * hf[0] + inward[2] * hf[2]);  // towards the viewer = front
    const comps = [[Math.abs(wy), wy > 0 ? "in.ins.top" : "in.ins.bottom"], [Math.abs(wr), wr > 0 ? "in.ins.right" : "in.ins.left"],
      [Math.abs(wf), wf > 0 ? "in.ins.front" : "in.ins.back"]].sort((a, b) => b[0] - a[0]);
    parts.push(tr(comps[0][1]));
    if (comps[1][0] > 0.5 * comps[0][0]) parts.push(tr(comps[1][1]));
    const t = tr("in.ins.text", { from: parts.join(` ${tr("in.ins.and")} `) });
    if (txt.textContent !== t) txt.textContent = t;
  }
  // the From / To labels must not hide one another: those that overlap are moved apart (up or down, the nearest free
  // place), each joined to its point by a thin line (user request 2026-11-30)
  function declutterMarks(boxes) {
    const cv = $("in-canvas");
    let svg = $("in-ends-leads");
    if (!svg) {
      svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      svg.id = "in-ends-leads";
      boxes[0].parentElement.insertBefore(svg, boxes[0]);
    }
    const items = [];
    for (const el of boxes.flatMap((b) => [...b.children])) {
      if (el.style.display === "none" || !el.style.left) continue;
      const x = parseFloat(el.dataset.x), y = parseFloat(el.dataset.y);
      if (!isFinite(x) || !isFinite(y)) continue;
      // its size, measured once per text
      if (el.dataset.mt !== el.textContent) { el.dataset.mt = el.textContent; el.dataset.mw = el.offsetWidth; el.dataset.mh = el.offsetHeight; }
      items.push({ el, x, y, w: Number(el.dataset.mw) || 60, h: Number(el.dataset.mh) || 16, below: el.dataset.below === "1" });
    }
    // from the top of the screen down: each label at its place, else the nearest free place above or below it
    items.sort((a, b) => a.y - b.y || a.x - b.x);
    const placed = [], pad = 2, lines = [];
    const hits = (l, t, w, h) => placed.some((p) => l < p.l + p.w + pad && p.l < l + w + pad && t < p.t + p.h + pad && p.t < t + h + pad);
    for (const it of items) {
      // a label above its point (an end), or under it (a device's name, under the device)
      const l = it.x - it.w / 2, t0 = it.below ? it.y + 0.3 * it.h : it.y - 1.3 * it.h, step = it.h + pad;
      let dy = 0;
      for (let k = 1; k <= 24 && hits(l, t0 + dy, it.w, it.h); k++) dy = (k % 2 ? -1 : 1) * Math.ceil(k / 2) * step;
      placed.push({ l, t: t0 + dy, w: it.w, h: it.h });
      it.el.style.top = `${it.y + dy}px`;
      it.el.style.left = `${it.x}px`;
      const cl = it.el.classList.contains("a") ? "a" : it.el.classList.contains("b") ? "b" : "d";
      const lt = t0 + dy;  // the label's top: the line goes to its edge facing the point
      if (dy) lines.push(`<line x1="${it.x}" y1="${it.y}" x2="${it.x}" y2="${lt > it.y ? lt : lt + it.h}" class="${cl}"/><circle cx="${it.x}" cy="${it.y}" r="2.5" class="${cl}"/>`);
    }
    const html = lines.join("");
    if (svg.dataset.h !== html) { svg.dataset.h = html; svg.innerHTML = html; }
    svg.setAttribute("width", cv.clientWidth); svg.setAttribute("height", cv.clientHeight);
  }
  // the text of an end's label, without what is already shown: the tag of the selected object (equipment, terminal,
  // terminal strip -- its name in black) is not repeated, only its pin ("=CAB+L1-Q1:1" -> ":1"); the equipment at the
  // end is not repeated when the tag already names it ("=CAB+L1-Q2:13 — =CAB+L1-Q2" -> "=CAB+L1-Q2:13")
  function endWho(tag, nearIdx) {
    const shown = new Set(), selIds = new Set();
    for (const i of [st.selected, ...(st.group || [])]) {
      if (i == null) continue;
      for (const j of subtreeIds(i)) selIds.add(j);
      const e = nodeEntry(i); if (e) shown.add(nodeName(e));
    }
    // a terminal strip shown: its tag only -- the terminal's number stays ("=CAB+L1-X0:1:a" -> ":1:a")
    if (st.stripSel) { shown.clear(); shown.add(st.stripSel); }
    const at = (t, s) => s && t.startsWith(s) && (t.length === s.length || t[s.length] === ":" || t[s.length] === ".");
    // the device at the end has its name in black under it (devMarks): not repeated either -- its pin only
    // (user report 2026-11-30: "=CAB+L1-Q1:5" beside "=CAB+L1-Q1" -> ":5")
    const nn = nearIdx != null ? nodeEntry(nearIdx) : null;
    if (nn && !selIds.has(nearIdx)) shown.add(nodeName(nn));
    const t = String(tag || "");
    const own = [...shown].sort((a, b) => b.length - a.length).find((s) => at(t, s));
    return own ? t.slice(own.length) || t : t;
  }
  // the label of an end at (x, y) of the view: its point kept, the label placed by declutterMarks
  function placeMark(el, x, y) { el.dataset.x = x; el.dataset.y = y; el.style.left = `${x}px`; el.style.top = `${y}px`; }
  // the ends in the main view: "A" / "B" markers (with the overlays)
  function endMarks(pv) {
    endMarksNow(pv);
    devMarks(pv);
    const box = $("in-ends-marks"), dbox = $("in-dev-marks");
    if (box && dbox) declutterMarks([dbox, box]);
  }
  // the names of the devices, in black, kept as long as the selection lasts: the selected object (equipment, terminal,
  // terminal strip) and the devices at the other ends of its wires shown -- or, a wire selected, the devices at its two
  // ends (user request 2026-11-30: "show the From device and the To devices, not wiped a few seconds later")
  function devMarks(pv) {
    let box = $("in-dev-marks");
    if (!box) {
      box = document.createElement("div"); box.id = "in-dev-marks";
      $("in-canvas").parentElement.appendChild(box);
    }
    const devs = new Map();  // node -> name
    const R = V.ends || V.selEnds;
    if (R && R.node === st.selected) {
      for (const q of R.near || []) if (q != null && nodeEntry(q)) devs.set(q, nodeName(nodeEntry(q)));
    } else if (st.selected != null && V.connEnds && V.connEnds.length && V.look !== "all") {
      const selIds = new Set();
      for (const i of [st.selected, ...(st.group || [])]) for (const j of subtreeIds(i)) selIds.add(j);
      devs.set(st.selected, st.stripSel || nodeName(nodeEntry(st.selected)));
      for (const { r } of V.connEnds) for (const q of r.near || []) {
        if (q != null && !selIds.has(q) && !devs.has(q) && nodeEntry(q) && devs.size < 40) devs.set(q, nodeName(nodeEntry(q)));
      }
    }
    V.devMarks = devs.size > 0;
    const keys = [...devs.keys()];
    if (box.dataset.k !== keys.join(",")) {
      box.dataset.k = keys.join(",");
      box.innerHTML = keys.map(() => '<b class="in-end-mark d"></b>').join("");
    }
    const cv = $("in-canvas");
    // under the device: the bottom of its box on the screen, at its middle (user request 2026-11-30)
    const scr = (c) => {
      const x = pv[0] * c[0] + pv[4] * c[1] + pv[8] * c[2] + pv[12], y = pv[1] * c[0] + pv[5] * c[1] + pv[9] * c[2] + pv[13],
        w = pv[3] * c[0] + pv[7] * c[1] + pv[11] * c[2] + pv[15];
      return w <= 0.05 ? null : [(x / w * 0.5 + 0.5) * cv.clientWidth, (0.5 - y / w * 0.5) * cv.clientHeight];
    };
    keys.forEach((q, j) => {
      const el = box.children[j], e = nodeEntry(q), bb = e && xfBox(e.subtree_bbox || e.bbox), tx = devs.get(q);
      if (el.textContent !== tx) { el.textContent = tx; el.title = tx; }
      const c = objectAnchor(q), mid = c && scr(c);
      if (!mid) { el.style.display = "none"; return; }
      let bottom = mid[1];
      if (bb) for (let m = 0; m < 8; m++) {
        const p = scr([bb[m & 1][0], bb[(m >> 1) & 1][1], bb[(m >> 2) & 1][2]]);
        if (p && p[1] > bottom) bottom = p[1];
      }
      el.style.display = "";
      el.dataset.below = "1";
      placeMark(el, mid[0], Math.min(bottom, cv.clientHeight - 4));
    });
  }
  function endMarksNow(pv) {
    const box = $("in-ends-marks") || (() => { const d = document.createElement("div"); d.id = "in-ends-marks"; $("in-canvas").parentElement.appendChild(d); return d; })();
    // the from / to views open: their ends; else the selected wire's ends (labels only)
    if (V.selEnds && V.selEnds.node !== st.selected) V.selEnds = null;
    const R = V.ends || V.selEnds;
    if (!R && V.connEnds && V.connEnds.length && V.look !== "all") { connMarks(box, pv); return; }
    if (box.dataset.conn) { box.innerHTML = ""; delete box.dataset.conn; }
    if (!R) { if (box.innerHTML) box.innerHTML = ""; return; }
    const cv = $("in-canvas");
    if (box.children.length !== 2) box.innerHTML = '<b class="in-end-mark a"></b><b class="in-end-mark b"></b>';
    [...box.children].forEach((el, k) => {
      const c = R.pts[k];
      const x = pv[0] * c[0] + pv[4] * c[1] + pv[8] * c[2] + pv[12], y = pv[1] * c[0] + pv[5] * c[1] + pv[9] * c[2] + pv[13],
        w = pv[3] * c[0] + pv[7] * c[1] + pv[11] * c[2] + pv[15];
      const nn = R.near && R.near[k] != null ? nodeEntry(R.near[k]) : null, tag = (R.tags && R.tags[k]) || (nn ? nodeName(nn) : "");
      // a selected wire: its ends' pins, the devices' names being in black under them (green / red: From / To)
      const tx = (R.tags && R.tags[k] ? endWho(R.tags[k], R.near ? R.near[k] : null) : "") || tag || tr(k === 0 ? "in.ends.a" : "in.ends.b");
      if (el.textContent !== tx) el.textContent = tx;
      if (w <= 0.05) { el.style.display = "none"; return; }
      el.style.display = "";
      placeMark(el, (x / w * 0.5 + 0.5) * cv.clientWidth, (0.5 - y / w * 0.5) * cv.clientHeight);
    });
  }
  // ---- the From / To views can be moved: each by its header (and resized by its corner), both together by the
  // title bar; double-click a header / the bar: back to its place. Remembered by the browser -----------------
  (function wireEndsMove() {
    const KEY = "electra.insight.endspos", box = $("in-ends");
    let pos = {};
    try { pos = JSON.parse(localStorage.getItem(KEY) || "{}") || {}; } catch (e) { pos = {}; }
    const save = () => { try { localStorage.setItem(KEY, JSON.stringify(pos)); } catch (e) { /* session */ } };
    const ends = () => [...box.querySelectorAll(".in-end")];
    function apply() {
      const g = pos.group;
      if (g) Object.assign(box.style, { left: `${g.x}px`, top: `${g.y}px`, right: "auto", bottom: "auto", height: `${g.h}px` });
      else Object.assign(box.style, { left: "", top: "", right: "", bottom: "", height: "" });
      ends().forEach((el) => {
        const p = pos[el.dataset.end];
        el.classList.toggle("floating", !!p);
        if (p) Object.assign(el.style, { left: `${p.x}px`, top: `${p.y}px`, width: `${p.w}px`, height: `${p.h}px` });
        else Object.assign(el.style, { left: "", top: "", width: "", height: "" });
      });
      kick();
    }
    const drag = (e, onMove, onEnd) => {
      e.preventDefault();
      const x0 = e.clientX, y0 = e.clientY;
      document.body.classList.add("in-ends-moving");
      const mv = (ev) => { onMove(ev.clientX - x0, ev.clientY - y0); kick(); };
      const up = () => { document.removeEventListener("pointermove", mv); document.removeEventListener("pointerup", up); document.body.classList.remove("in-ends-moving"); onEnd(); save(); };
      document.addEventListener("pointermove", mv); document.addEventListener("pointerup", up);
    };
    // one view, by its header
    ends().forEach((el) => {
      const head = el.querySelector(".in-end-head"), k = el.dataset.end;
      head.addEventListener("pointerdown", (e) => {
        if (e.button !== 0 || e.target.closest("button")) return;
        const br = box.getBoundingClientRect(), r = el.getBoundingClientRect();
        const start = pos[k] || { x: r.left - br.left, y: r.top - br.top, w: r.width, h: r.height };
        drag(e, (dx, dy) => { pos[k] = { ...start, x: start.x + dx, y: start.y + dy }; apply(); }, () => {});
      });
      head.addEventListener("dblclick", (e) => { if (e.target.closest("button")) return; delete pos[k]; save(); apply(); });
      // resized by its corner (floating): remembered
      if (window.ResizeObserver) new ResizeObserver(() => {
        if (!pos[k] || !el.classList.contains("floating")) { kick(); return; }
        const w = el.offsetWidth, hh = el.offsetHeight;
        if (w && hh && (Math.abs(w - pos[k].w) > 2 || Math.abs(hh - pos[k].h) > 2)) { pos[k].w = w; pos[k].h = hh; save(); }
        kick();
      }).observe(el);
    });
    // both, by the title bar
    const bar = box.querySelector(".in-ends-bar");
    bar.addEventListener("pointerdown", (e) => {
      if (e.button !== 0 || e.target.closest("button")) return;
      const sr = box.offsetParent.getBoundingClientRect(), r = box.getBoundingClientRect();
      const start = pos.group || { x: r.left - sr.left, y: r.top - sr.top, h: r.height };
      drag(e, (dx, dy) => { pos.group = { ...start, x: start.x + dx, y: start.y + dy }; apply(); }, () => {});
    });
    bar.addEventListener("dblclick", (e) => { if (e.target.closest("button")) return; pos = {}; save(); apply(); });
    bar.title = tr("in.ends.move.bar"); ends().forEach((el) => { el.querySelector(".in-end-head").title = tr("in.ends.move.one"); });
    apply();
  })();
  (function wireEnds() {
    $("in-ends-close").onclick = closeEnds;
    $("in-ends-swap").onclick = () => {
      const R = V.ends; if (!R) return;
      for (const k of ["pts", "dirs", "ins", "thick", "near", "cams", "home", "tags"]) if (R[k]) R[k].reverse();
      renderEnds(); updateSelTex(); kick();
    };
    $("in-ends").querySelectorAll(".in-end").forEach((el) => {
      const k = Number(el.dataset.end);
      el.querySelector(".in-end-pick").addEventListener("pointerdown", (e) => e.stopPropagation());
      el.querySelector(".in-end-pick").addEventListener("click", (e) => { e.stopPropagation(); V.endPick = V.endPick === k ? null : k; renderEnds(); });
      let drag = null;
      el.addEventListener("pointerdown", (e) => { e.stopPropagation(); if (!V.ends) return; drag = { x: e.clientX, y: e.clientY }; el.setPointerCapture(e.pointerId); });
      el.addEventListener("pointermove", (e) => {
        if (!drag || !V.ends) return;
        const c = V.ends.cams[k];
        c.yaw -= (e.clientX - drag.x) * 0.008;
        c.pitch = Math.max(-1.45, Math.min(1.45, c.pitch + (e.clientY - drag.y) * 0.008));
        drag = { x: e.clientX, y: e.clientY };
        kick();
      });
      el.addEventListener("pointerup", () => { drag = null; });
      el.addEventListener("wheel", (e) => {
        e.preventDefault(); e.stopPropagation();
        if (!V.ends) return;
        const c = V.ends.cams[k];
        c.dist = Math.max(0.05, Math.min(V.radius * 4, c.dist * Math.pow(1.0015, e.deltaY)));
        kick();
      }, { passive: false });
      el.addEventListener("dblclick", (e) => {
        e.stopPropagation();
        if (!V.ends) return;
        const hcam = V.ends.home[k];
        V.ends.cams[k] = Object.assign({}, hcam, { target: hcam.target.slice() });
        kick();
      });
      el.addEventListener("contextmenu", (e) => { e.preventDefault(); e.stopPropagation(); });
    });
  })();
  // a point ON the object, to pin a marker to: its geometry's vertex nearest to the centre of its vertices
  // (the centre of the box of a wire running from one cabinet to another is in empty space)
  const anchors = new WeakMap();  // geometry -> (node -> point); an old model's geometry can be freed
  function objectAnchor(i) {
    const g = V.geo, e = nodeEntry(i);
    if (!g || !e) return null;
    if (!anchors.has(g)) anchors.set(g, new Map());
    const amap = anchors.get(g);
    if (amap.has(i)) return amap.get(i);
    const P = g.P, X = g.X, tris = trisOf(i);
    let cx = 0, cy = 0, cz = 0, m = 0;
    for (const k of tris) for (let j = 0; j < 3; j++) { const v = X[k + j] * 3; cx += P[v]; cy += P[v + 1]; cz += P[v + 2]; m++; }
    let out = null;
    if (m) {
      cx /= m; cy /= m; cz /= m;
      let bd = Infinity;
      for (const k of tris) for (let j = 0; j < 3; j++) {
        const v = X[k + j] * 3, d = (P[v] - cx) ** 2 + (P[v + 1] - cy) ** 2 + (P[v + 2] - cz) ** 2;
        if (d < bd) { bd = d; out = [P[v], P[v + 1], P[v + 2]]; }
      }
    } else {  // an animated object: the centre of its box
      const bb = xfBox(e.subtree_bbox || e.bbox);
      if (bb) out = [0, 1, 2].map((k) => (bb[0][k] + bb[1][k]) / 2);
    }
    amap.set(i, out);
    return out;
  }
  function locateRing(pv) {
    let el = $("in-locate");
    if (!el) {
      el = document.createElement("div");
      el.id = "in-locate"; el.className = "in-locate"; el.hidden = true;
      el.innerHTML = '<span class="in-locate-ring"></span><span class="in-locate-ring r2"></span><b class="in-locate-name"></b>';
      $("in-canvas").parentElement.appendChild(el);
    }
    const mk = V.blink ? V.blink.node : V.locMark, e = mk != null ? nodeEntry(mk) : null, c = e && objectAnchor(mk);
    if (!c) { el.hidden = true; return; }
    const cv = $("in-canvas");
    const x = pv[0] * c[0] + pv[4] * c[1] + pv[8] * c[2] + pv[12], y = pv[1] * c[0] + pv[5] * c[1] + pv[9] * c[2] + pv[13],
      w = pv[3] * c[0] + pv[7] * c[1] + pv[11] * c[2] + pv[15];
    if (w <= 0.05) { el.hidden = true; return; }
    const sx = (x / w * 0.5 + 0.5) * cv.clientWidth, sy = (0.5 - y / w * 0.5) * cv.clientHeight;
    el.hidden = sx < -40 || sy < -40 || sx > cv.clientWidth + 40 || sy > cv.clientHeight + 40;
    el.style.left = `${sx}px`; el.style.top = `${sy}px`;
    const nm = el.querySelector(".in-locate-name"), wi = wireInfo(mk);
    const label = nodeName(e) + (wi ? ` · ≈ ${fmtLen(wi.L)}${wi.sec != null ? " · " + fmtSec(wi.sec) : wi.est != null ? " · ≈ " + fmtSec(wi.est) : ""}` : "");
    if (nm.textContent !== label) nm.textContent = label;
    nm.hidden = !!V.devMarks;  // the devices' names are shown, lasting (devMarks): not twice
    el.classList.toggle("wire", !!wi);
  }

  // the project lists, grouped by type: EtapX Schematic projects (schematic), then management projects
  const isDesignProject = (id) => { const p = st.projects.find((x) => x.id === id); return !p || p.type !== "manage"; };
  // the projects as in the project explorer: their order (newest first, as the server lists them), each
  // sub-project under its parent, indented by level; schematic (EtapX Schematic) or not shown by a mark
  // only the installation engineering projects: theirs are the 3D models (raw 3D data of EtapX Manage)
  const isInstallation = (p) => !!p && p.category === "installation";
  function projGroups(cur) {
    const list = (st.projects || []).filter(isInstallation), byId = new Map(list.map((p) => [p.id, p])), kids = new Map();
    for (const p of list) {
      const par = p.parent_id && p.parent_id !== p.id && byId.has(p.parent_id) ? p.parent_id : "";
      if (!kids.has(par)) kids.set(par, []);
      kids.get(par).push(p);
    }
    const out = [], seen = new Set();
    const walk = (p, depth) => {
      if (seen.has(p.id)) return;
      seen.add(p.id);
      const manage = p.type === "manage", pad = "\u00a0\u00a0\u00a0\u00a0".repeat(depth) + (depth ? "└\u00a0" : "");
      out.push(`<option value="${h(p.id)}"${p.id === cur ? " selected" : ""} class="${manage ? "in-opt-manage" : "in-opt-design"}">${pad}${manage ? "○" : "▣"}\u00a0${h(p.title || p.id)}${
        manage ? ` — ${h(tr("in.grp.manage.tag"))}` : ""}</option>`);
      for (const c of kids.get(p.id) || []) walk(c, depth + 1);
    };
    for (const p of kids.get("") || []) walk(p, 0);
    for (const p of list) walk(p, 0);  // a loop in the parents: still listed
    return out.length ? `<optgroup label="${h(tr("in.grp.tree"))}">${out.join("")}</optgroup>` : "";
  }
  async function loadProjects() {
    const r = await getJSON("/projects?include_manage=1");  // EtapX Schematic and management projects, with their type
    st.projects = (r && r.projects) || [];
    if (!["all", "none"].includes(st.projectFilter) && !st.projects.some((p) => p.id === st.projectFilter)) st.projectFilter = "all";
  }
  // a project and its sub-projects at any depth (EtapX Manage parent_id), as EtapX Model shows them
  function scopeOf(pid) {
    const out = new Set([pid]);
    for (let grew = true; grew;) {
      grew = false;
      for (const p of st.projects || []) if (p.parent_id && out.has(p.parent_id) && !out.has(p.id)) { out.add(p.id); grew = true; }
    }
    return out;
  }
  async function loadModels(hint) {
    const all = ((await getJSON("/insight/models")) || {}).models || [];
    st.total = all.length;
    st.allModels = all;
    // no "every project" any more: the list is one project's models (an installation engineering project) or the
    // models without a project. "all" (a model to show wherever it is) -> that model's project, else the
    // open one's / the last opened one's, else the first installation project
    if (st.projectFilter === "all" || (st.projectFilter !== "none" && !st.projects.some((p) => p.id === st.projectFilter))) {
      let last = null;
      try { last = localStorage.getItem(MODEL_KEY); } catch (e) { last = null; }
      const m = [hint, st.modelId, last].map((id) => id && all.find((x) => x.id === id)).find(Boolean);
      const first = (st.projects || []).find(isInstallation);
      st.projectFilter = m && m.project_id && st.projects.some((p) => p.id === m.project_id) ? m.project_id
        : first ? first.id : "none";
    }
    const f = st.projectFilter;
    const scope = f === "all" || f === "none" ? null : scopeOf(f);
    st.models = f === "all" ? all : all.filter((m) => (f === "none" ? !m.project_id : scope.has(m.project_id)));
  }
  const projTitle = (id) => { const p = st.projects.find((x) => x.id === id); return p ? (p.title || p.id) : null; };

  // the project of the model opened becomes the last active project of the modules (catalog_module.js), so
  // that the module comes back to this model: the project filter itself when it holds the model (a parent
  // project picked stays picked), else the model's own project
  function noteActiveProject(id) {
    const m = id && (st.allModels || []).find((x) => x.id === id);
    if (!m || !m.project_id || typeof window.electraSetActiveProject !== "function") return;
    const f = st.projectFilter, inF = f && f !== "all" && f !== "none" && scopeOf(f).has(m.project_id);
    window.electraSetActiveProject(inF ? f : m.project_id);
  }
  // remember the model as the last one opened for its project -- and for the project shown in the list when the
  // model is one of its sub-projects' (a parent project opened from EtapX Manage comes back to it too)
  function noteLastOfProject(id) {
    const m = id && (st.allModels || []).find((x) => x.id === id);
    if (!m || !m.project_id) return;
    const all = lastByProject(), f = st.projectFilter;
    all[m.project_id] = id;
    if (f && f !== "all" && f !== "none" && f !== m.project_id && scopeOf(f).has(m.project_id)) all[f] = id;
    try { localStorage.setItem(LAST_BY_PROJECT_KEY, JSON.stringify(all)); } catch (e) { /* this session only */ }
  }
  async function openModel(id, keepTrail) {
    if (!keepTrail) { V.trail = []; if (typeof renderBack === "function") renderBack(); }
    st.modelId = id; st.model = null; st.selected = null; st.error = "";
    if (V.ends) closeEnds();
    V.look = "all"; V.selEnds = null; V.locMark = null; V.blink = null;
    stopTour();
    V.cams = []; V.glbDoc = null; V.rootM = null; V.frame = null;
    freeModelGL();
    V.vao = null; V.gvao = null; V.geo = null; V.count = 0; V.scene = null; V.groups = []; V.staticCount = 0;
    V.mode = "orbit"; V.keys.clear(); V.camAnim = null;
    if (V.av) closeScreen(true);
    view.classList.remove("over-screen");
    V.av = null; V.placing = false; V.idx = null;
    if (LIA.open) closeLiasse();
    $("in-touch").hidden = true;
    $("in-tags").innerHTML = ""; $("in-tags")._objs = [];
    V.anim = { sel: -1, time: 0, playing: false, loop: true };
    try { localStorage.setItem(MODEL_KEY, id || ""); } catch (e) { /* this session only */ }
    noteActiveProject(id);
    noteLastOfProject(id);
    renderSide(); renderDetail(); renderStage();
    if (!id) return;
    setStatus(tr("in.loading"));
    try {
      const info = await getJSON(`/insight/models/${id}`);
      if (!info.ok) throw new Error((info.errors && info.errors[0] && info.errors[0].message) || "error");
      const res = await fetch(`/insight/models/${id}/glb`);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const buf = await res.arrayBuffer();
      if (st.modelId !== id) return;  // another model was chosen meanwhile
      st.model = info.model;
      st.enrich = {};
      loadEnrich(id);  // the data given by the synchronised raw files (names, From / To...): when it comes
      if (initGL()) {
        const { doc, bin } = parseGlb(buf);
        const geo = buildScene(doc, bin);
        const auto = detectFrame(geo, doc), forced = frameStore()[id] || {};
        V.frame = { auto, up: forced.up || auto.up, unit: forced.unit || auto.unit, forced };
        applyFrame(geo, frameMatrix(V.frame));
        upload(geo);
        V.glbDoc = doc;
        V.bbox = xfBox(st.model.summary.bbox || [[-1, -1, -1], [1, 1, 1]]);
        const [lo, hi] = V.bbox;
        V.center = [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2];
        V.radius = Math.max(Math.hypot(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]) / 2, 1e-3);
        buildGrid(V.bbox);
        V.cams = glbCameras(doc);
        if (V.cams.length) {  // the view the model was exported with
          if (V.mode !== "orbit") { V.mode = "orbit"; V.keys.clear(); }
          animateTo(V.cams[0], 0);
        } else {
          V.cam.yaw = 0.8; V.cam.pitch = 0.5; V.cam.fov = FOV0;
          fitAll(0);
        }
      }
      setStatus("");
    } catch (e) {
      st.error = String(e.message || e);
      setStatus("");
    }
    renderSide(); renderDetail(); renderStage(); renderAnimBar(); renderModeUI();
    if (st.model) loadGotoLocs();
    if (st.model && V.geo) storeMounted(id);
  }
  // ---- "Mounted on" of every object, computed here (rays on the surfaces, as the panel of the selected object
  // shows it) and STORED with the model's project when the model is loaded: EtapX Model's tree and analysis use it
  // (user decision 2026-11-16: "computed by 3DInsight and stored, at the loading of the model, no button")
  const MOUNTED_VER = 5;  // 2: a door holds only what touches it; the nearest support first; 3: or what goes through it; 4: named groups too; 5: the supports met (cands) (2026-11-16)  // the version of the method: a stored result of another version is computed again
  // "Mounted on" typed by hand in the panel (user request 2026-11-16): an input in place of the value; Enter / leaving
  // it saves (with the project, read by EtapX Model first), Escape cancels, empty = back to the calculation
  function editMounted(idx) {
    const cell = $("in-mo-cell"), pid = st.model && st.model.project_id;
    if (!cell || !pid) return;
    const key = `object:${idx}`, mo = mountedOn(idx);
    const sugg = [...new Set(((mo && mo.cands) || []).map((k) => nodeName(nodeEntry(k))).filter(Boolean))];
    cell.innerHTML = `<input id="in-mo-input" class="in-mo-input" list="in-mo-list" maxlength="200" spellcheck="false" placeholder="${h(tr("in.mount.ph"))}"
      value="${h((st.mountedManual || {})[key] || (mo ? nodeName(nodeEntry(mo.node)) : ""))}"><datalist id="in-mo-list">${sugg.map((x) => `<option value="${h(x)}">`).join("")}</datalist>`;
    const inp = $("in-mo-input");
    let done = false;
    const finish = async (save) => {
      if (done) return;
      done = true;
      if (save) {
        const v = inp.value.trim(), auto = mo ? nodeName(nodeEntry(mo.node)) : "";
        const val = v === auto && !(st.mountedManual || {})[key] ? "" : v;  // the calculation confirmed: nothing to keep
        try {
          const r = await postJSON(`/warehouse/projects/${encodeURIComponent(pid)}/mounted3d`, { manual: { [key]: val } });
          if (r && r.ok) st.mountedManual = r.manual || {};
        } catch (e) { /* kept as it was */ }
      }
      if ($("in-sel") && st.model) $("in-sel").innerHTML = selHtml();
    };
    inp.addEventListener("keydown", (ev) => {
      ev.stopPropagation();
      if (ev.key === "Enter") { ev.preventDefault(); finish(true); } else if (ev.key === "Escape") { ev.preventDefault(); finish(false); }
    });
    inp.addEventListener("blur", () => finish(true));
    inp.focus();
    inp.select();
  }

  async function storeMounted(id) {
    const pid = st.model && st.model.project_id;
    st.mountedManual = {};  // the values typed by hand: those of this model's project
    if (!pid || !V.geo) return;
    const url = `/warehouse/projects/${encodeURIComponent(pid)}/mounted3d`;
    try {
      const cur = await getJSON(url);
      if (cur && cur.ok) {
        st.mountedManual = cur.manual || {};
        if ($("in-sel") && st.model && st.selected != null) $("in-sel").innerHTML = selHtml();
      }
      if (cur && cur.ok && cur.model_id === id && cur.version === MOUNTED_VER) return;  // done already for this model
    } catch (e) { return; }
    // the objects: named nodes with a geometry of their own or under them -- an equipment exported as a named group of
    // unnamed meshes (U103, PL03...) is computed on the group, the one EtapX Model reads (user report 2026-11-16)
    const nodes = (st.model.summary.nodes || []).filter((e) => {
      if (!(e.mesh != null || e.triangles || e.subtree_bbox)) return false;
      if (!(e.name || "").trim() && e.mesh == null) return false;
      return !WIRE_RE.test(nodeName(e));
    }).slice(0, 8000);
    const out = {}, cands = {};
    let k = 0;
    const step = () => new Promise((res) => setTimeout(res, 0));
    while (k < nodes.length) {
      if (st.modelId !== id || !V.geo) return;  // another model opened meanwhile: dropped
      const t0 = performance.now();
      while (k < nodes.length && performance.now() - t0 < 25) {  // in slices: the 3D view stays fluid
        const e = nodes[k++];
        let mo = null;
        try { mo = mountedOn(e.index); } catch (er) { mo = null; }
        const se = mo ? nodeEntry(mo.node) : null;
        if (se) out[e.index] = nodeName(se);
        if (mo && mo.cands && mo.cands.length > 1) cands[e.index] = mo.cands.map((k) => nodeName(nodeEntry(k))).filter(Boolean);
      }
      await step();
    }
    if (st.modelId !== id) return;
    try { await postJSON(url, { model_id: id, version: MOUNTED_VER, mounted: out, cands }); } catch (e) { /* computed again next time */ }
  }

  async function importFile(file) {
    if (!file) return;
    if (!/\.glb$/i.test(file.name)) { setStatus(tr("in.onlyglb"), true); return; }
    st.busy = true;
    renderSide();
    setStatus(tr("in.importing", { name: file.name }));
    try {
      const pq = ["all", "none"].includes(st.projectFilter) ? "" : `?project_id=${encodeURIComponent(st.projectFilter)}`;
      const res = await fetch(`/insight/models${pq}`, { method: "POST", body: file,
        headers: { "Content-Type": "model/gltf-binary", "X-File-Name": encodeURIComponent(file.name) } });
      const r = await res.json();
      if (!r.ok) throw new Error((r.errors && r.errors[0] && r.errors[0].message) || `HTTP ${res.status}`);
      await loadModels();
      st.busy = false;
      setStatus("");
      // the imported model is shown: the overview (mosaic of the models) would otherwise stay over it
      if (st.overview) showOverview(false);
      await openModel(r.model.id);
    } catch (e) {
      st.busy = false;
      renderSide();
      setStatus(String(e.message || e), true);
    }
  }

  function setStatus(msg, isErr) {
    const el = $("in-status");
    el.textContent = msg || "";
    el.classList.toggle("err", !!isErr);
  }

  async function renameModel(m) {
    const name = window.prompt(tr("in.rename.ask"), m.name);
    if (!name || !name.trim() || name.trim() === m.name) return;
    await postJSON(`/insight/models/${m.id}`, { name: name.trim() });
    await loadModels();
    if (st.model && st.model.id === m.id) st.model.name = name.trim();
    renderSide(); renderDetail();
  }

  async function deleteModel(m) {
    if (!window.confirm(tr("in.delete.ask", { name: m.name }))) return;
    await fetch(`/insight/models/${m.id}`, { method: "DELETE" });
    await loadModels();
    if (st.modelId === m.id) await openModel(st.models.length ? st.models[0].id : null);
    else renderSide();
  }

  // ---- synchronisation of the project's raw data: a model (GLB) enriched with another raw file (.s3d) ----------
  // choose the model, the source and what to synchronise; a preview (nothing written) then apply (raw_sync.py)
  // opened from EtapX Manage, on the top-level project (its first parent): the models and S3D files of the whole tree
  // (user request 2026-12-01: the synchronisation moves from 3DInsight to EtapX Manage); the dialog belongs to the page
  async function openSync(pid) {
    if (!pid || pid === "all" || pid === "none") return;
    let dlg = $("in-sync");
    if (!dlg) { dlg = document.createElement("dialog"); dlg.id = "in-sync"; dlg.className = "in-sync"; document.body.appendChild(dlg); }
    const c = await getJSON(`/insight/sync?project_id=${encodeURIComponent(pid)}`);
    if (!c || !c.ok) { setStatus((c && c.errors && c.errors[0] && c.errors[0].message) || "error", true); return; }
    // several projects in the tree: each model / file with its project
    const many = new Set([...c.models, ...c.sources].map((x) => x.project_id)).size > 1;
    const opt = (list, cur) => list.map((x) => `<option value="${h(x.id)}"${x.id === cur ? " selected" : ""}>${h(x.name)}${many && x.project ? ` — ${h(x.project)}` : ""}</option>`).join("");
    const curModel = c.models.some((m) => m.id === st.modelId) ? st.modelId : (c.models[0] || {}).id;
    dlg.innerHTML = `<form method="dialog" class="in-sync-f">
      <h3>${h(tr("in.sync.title"))} — ${h(c.root_title || projTitle(pid) || "")}</h3><p class="hint">${h(tr("in.sync.help"))}</p>
      ${c.models.length ? `<label><span>${h(tr("in.sync.model"))}</span><select id="in-sync-model">${opt(c.models, curModel)}</select></label>
      <label><span>${h(tr("in.sync.source"))}</span><select id="in-sync-src">${opt(c.sources, (c.sources[0] || {}).id)}<option value="model"${c.sources.length ? "" : " selected"}>${h(tr("in.sync.src.model"))}</option></select></label>
      ${c.sources.length ? "" : `<p class="cat-msg warn">${h(tr("in.sync.none"))}</p>`}
      <fieldset><legend>${h(tr("in.sync.what"))}</legend>
        <label class="in-chk2"><input type="checkbox" id="in-sync-dev" checked> ${h(tr("in.sync.devices"))}</label>
        <label class="in-chk2"><input type="checkbox" id="in-sync-wir" checked> ${h(tr("in.sync.wires"))}</label>
        <label class="in-chk2" id="in-sync-cmp-l" title="${h(tr("in.sync.complete.tip"))}"><input type="checkbox" id="in-sync-cmp"> ${h(tr("in.sync.complete"))}</label></fieldset>
      <div class="in-sync-res" id="in-sync-res"></div>
      <div class="in-sync-act"><button type="button" id="in-sync-prev">${h(tr("in.sync.preview"))}</button>
        <button type="button" class="primary" id="in-sync-apply" disabled>${h(tr("in.sync.apply"))}</button>
        <button type="submit">${h(tr("in.sync.close"))}</button></div>`
        : `<p class="cat-msg warn">${h(tr("in.sync.none"))}</p><div class="in-sync-act"><button type="submit">${h(tr("in.sync.close"))}</button></div>`}
      ${c.syncs.length ? `<h4>${h(tr("in.sync.done"))}</h4><ul class="in-sync-list">${c.syncs.map((s) => `<li><span>${h(s.model)} ⇄ ${h(s.source_id === "model" ? tr("in.sync.src.model") : s.source)}
          <small>${h(syncSummary(s.stats))}</small></span><button type="button" data-unsync="${h(s.model_id)}|${h(s.source_id)}">${h(tr("in.sync.remove"))}</button></li>`).join("")}</ul>` : ""}
    </form>`;
    const body = () => ({ model_id: $("in-sync-model").value, source_id: $("in-sync-src").value,
      what: [$("in-sync-dev").checked ? "devices" : null, $("in-sync-wir").checked ? "wires" : null,
        $("in-sync-cmp").checked && $("in-sync-src").value !== "model" ? "complete" : null].filter(Boolean) });
    // the model as its source: its own data, the completion is the synchronisation itself
    const srcMode = () => { const m = $("in-sync-src") && $("in-sync-src").value === "model"; if ($("in-sync-cmp-l")) $("in-sync-cmp-l").hidden = m; };
    const show = (r, applied) => {
      const box = $("in-sync-res");
      if (!r || !r.ok) { box.innerHTML = `<p class="cat-msg warn">${h((r && r.errors && r.errors[0] && r.errors[0].message) || "error")}</p>`; return false; }
      const s = r.stats, lines = [];
      if (s.devices) {
        lines.push(tr("in.sync.res.devices", { m: s.devices.matched, s: s.devices.source }));
        if (s.devices.only_source.length) lines.push(tr("in.sync.res.onlySrc", { l: s.devices.only_source.slice(0, 8).join(", ") }));
      }
      if (s.strips) {  // the terminal strips by the tag and by AssemblyId: the same groups of terminals?
        lines.push(tr("in.sync.res.strips", { t: s.strips.by_tag, a: s.strips.by_assembly,
          r: tr(s.strips.same_grouping === false ? "in.sync.res.strips.diff" : "in.sync.res.strips.same") }));
        lines.push(tr("in.sync.res.strips.codes", { l: (s.strips.codes || []).map((c) => `${c[0]} ↔ ${c[1] || "—"}`).join(" ; ") }));
      }
      if (s.wires) {
        lines.push(tr("in.sync.res.wires", { m: s.wires.matched, s: s.wires.source, f: s.wires.frame || "—", g: s.wires.gap_median != null ? `${s.wires.gap_median}` : "—" }));
        if (s.wires.by_id != null) lines.push(tr("in.sync.res.by", { i: s.wires.by_id, p: s.wires.by_path }));
        if (s.wires.only_source.length) lines.push(tr("in.sync.res.onlySrc", { l: s.wires.only_source.slice(0, 8).join(", ") }));
        if (s.wires.colour_warnings.length) lines.push(tr("in.sync.res.colour", { n: s.wires.colour_warnings.length }));
      }
      // the S3D against the model: the objects of the model it does not describe (user decision 2026-12-01: the S3D is the reference)
      const dOnly = s.devices ? s.devices.only_model_n || 0 : 0, wOnly = s.wires ? s.wires.only_model || 0 : 0;
      const dCmp = s.devices ? s.devices.from_glb || 0 : 0, wCmp = s.wires ? s.wires.from_glb || 0 : 0;
      let warn = "";
      if (s.model_source) lines.push(tr("in.sync.res.modelsrc", { d: dCmp, w: wCmp }));
      else {
        if (dOnly || wOnly) {
          lines.push(tr("in.sync.res.onlyModel", { d: dOnly, w: wOnly }));
          if (!s.complete) warn = tr("in.sync.res.incoherent", { d: dOnly, w: wOnly });
        }
        if (s.complete && (dCmp || wCmp)) lines.push(tr("in.sync.res.completed", { d: dCmp, w: wCmp }));
      }
      if (s.routes && s.routes.segments) lines.push(tr(s.routes.from_glb ? "in.sync.res.routes.done" : "in.sync.res.routes", { n: s.routes.segments, p: s.routes.paths }));
      if (applied) lines.push(tr("in.sync.applied", { n: r.written }));
      box.innerHTML = `${warn ? `<p class="cat-msg warn">${h(warn)}</p>` : ""}<ul>${lines.map((l) => `<li>${h(l)}</li>`).join("")}</ul>${!applied && r.sample && r.sample.length ? `<details><summary>${h(tr("in.sync.sample"))}</summary>
        <ul class="in-sync-sample">${r.sample.slice(0, 12).map((x) => `<li><b>${h(x.name)}</b> <small>${h(x.fields.map((f) => f[1]).slice(1, 5).join(" · "))}</small></li>`).join("")}</ul></details>` : ""}`;
      return true;
    };
    const prev = $("in-sync-prev");
    if (prev) {
      const reset = () => { $("in-sync-apply").disabled = true; $("in-sync-res").innerHTML = ""; };
      ["in-sync-model", "in-sync-src", "in-sync-dev", "in-sync-wir", "in-sync-cmp"].forEach((id) => { $(id).onchange = () => { reset(); srcMode(); }; });
      srcMode();
      prev.onclick = async () => {
        prev.disabled = true; $("in-sync-res").textContent = tr("in.loading");
        const r = await postJSON("/insight/sync/preview", body());
        prev.disabled = false;
        $("in-sync-apply").disabled = !show(r, false);
      };
      $("in-sync-apply").onclick = async () => {
        const b = body();
        $("in-sync-apply").disabled = true;
        const r = await postJSON("/insight/sync/apply", b);
        show(r, true);
        if (r && r.ok && st.model && b.model_id === st.modelId) await loadEnrich(st.modelId);
        if (r && r.ok) setTimeout(() => openSync(pid), 1200);  // the list of the synchronisations applied, up to date
      };
    }
    dlg.querySelectorAll("[data-unsync]").forEach((b) => {
      b.onclick = async () => {
        const [model_id, source_id] = b.dataset.unsync.split("|");
        const r = await postJSON("/insight/sync/remove", { model_id, source_id });
        if (r && !r.ok) { const e0 = r.errors && r.errors[0]; flashHint((e0 && e0.message) || "error", true); return; }  // a released model
        if (st.model && model_id === st.modelId) { st.enrich = {}; await loadEnrich(st.modelId); renderDetail(); }
        openSync(pid);
      };
    });
    // the window moved by its title (it hides the page behind it otherwise); double-click: back to the centre. Its place
    // kept while the page is open (the dialog is rebuilt, not its position -- user request 2026-12-01)
    const place = () => { if (dlg._pos) Object.assign(dlg.style, { margin: "0", left: `${dlg._pos.x}px`, top: `${dlg._pos.y}px`, right: "auto", bottom: "auto" }); else Object.assign(dlg.style, { margin: "", left: "", top: "", right: "", bottom: "" }); };
    const hd = dlg.querySelector(".in-sync-f h3");
    if (hd) {
      hd.title = tr("in.sync.move");
      hd.onpointerdown = (e) => {
        if (e.button !== 0) return;
        const r = dlg.getBoundingClientRect(), dx = e.clientX - r.left, dy = e.clientY - r.top;
        hd.setPointerCapture(e.pointerId);
        hd.onpointermove = (ev) => {
          dlg._pos = { x: Math.max(0, Math.min(window.innerWidth - 120, ev.clientX - dx)), y: Math.max(0, Math.min(window.innerHeight - 40, ev.clientY - dy)) };
          place();
        };
        hd.onpointerup = hd.onpointercancel = () => { hd.onpointermove = null; };
        e.preventDefault();
      };
      hd.ondblclick = () => { dlg._pos = null; place(); };
    }
    place();
    if (!dlg.open) dlg.showModal();
  }
  const syncSummary = (s) => [s.devices ? tr("in.sync.res.devices", { m: s.devices.matched, s: s.devices.source }) : "",
    s.wires ? tr("in.sync.res.wires.short", { m: s.wires.matched, s: s.wires.source }) : "",
    ((s.devices && s.devices.from_glb) || (s.wires && s.wires.from_glb)) ? tr("in.sync.res.completed.short", { n: ((s.devices && s.devices.from_glb) || 0) + ((s.wires && s.wires.from_glb) || 0) }) : ""].filter(Boolean).join(" · ");

  // associate the open model with a project (or none); the list follows it
  async function associate(projectId) {
    if (!st.model) return;
    const r = await postJSON(`/insight/models/${st.model.id}`, { project_id: projectId });
    if (!r || !r.ok) { setStatus((r && r.errors && r.errors[0] && r.errors[0].message) || "error", true); return; }
    st.model.project_id = r.model.project_id;
    clsEnv.model = null;  // another project, maybe another environment: its rules for the TREE filter
    st.model.project_title = r.model.project_title;
    st.model.project_archived = r.model.project_archived;
    if (st.projectFilter !== "all") st.projectFilter = projectId || "none";
    await loadModels();
    renderSide(); renderDetail();
  }

  // ---- rendering -------------------------------------------------------------------------------
  const fmtBytes = (n) => (n >= 1048576 ? `${(n / 1048576).toFixed(1)} Mo` : `${Math.max(1, Math.round(n / 1024))} ko`);
  const fmtNum = (n) => Number(n || 0).toLocaleString(typeof PREFS !== "undefined" && PREFS.lang ? PREFS.lang : "fr");
  const fmtLen = (v) => `${Number(v).toFixed(Math.abs(v) >= 100 ? 1 : 2)} m`;

  function renderSide() {
    view.querySelector(".in-h").textContent = tr("in.models");
    $("in-project-lbl").textContent = tr("in.project");
    const opt = (v, l, cur) => `<option value="${h(v)}"${v === cur ? " selected" : ""}>${h(l)}</option>`;
    // the installation engineering projects; the project shown when it is of another type (a model opened from
    // EtapX Model), flagged; the models without a project when there are some (imported before)
    const f = st.projectFilter, fp = (st.projects || []).find((p) => p.id === f);
    const other = fp && !isInstallation(fp) ? opt(f, `${fp.title || f} (${tr("in.proj.notInst")})`, f) : "";
    const orphans = (st.allModels || []).some((m) => !m.project_id) || f === "none" ? opt("none", tr("in.proj.none"), f) : "";
    $("in-project").innerHTML = projGroups(f) + other + orphans;
    // its customer environment (EtapX Admin), for information
    const env = fp && fp.env;
    $("in-project-env").textContent = fp ? `${tr("in.proj.env")} : ${env ? `${env.code ? env.code + " — " : ""}${env.name || ""}` : tr("in.proj.env.none")}` : "";
    // synchronise the project's raw data (a model enriched with its .s3d): a project with a model
    const sb = $("in-sync-btn");
    sb.hidden = true;  // the synchronisation is in EtapX Manage, on the top-level project
    sb.textContent = `⇄ ${tr("in.sync.btn")}`;
    sb.title = tr("in.sync.tip");
    $("in-import-into").textContent = "";
    const ul = $("in-models");
    if (!st.models.length) {
      const others = st.total - st.models.length;
      ul.innerHTML = `<li class="hint">${h(tr(st.projectFilter === "all" ? "in.nomodels" : "in.nomodels.proj"))}${others > 0 ? `<br>${h(tr("in.others", { n: others }))}` : ""}</li>`;
      return;
    }
    ul.innerHTML = st.models.map((m) => `<li class="in-model${m.id === st.modelId ? " on" : ""}" data-model="${h(m.id)}">
        <button type="button" class="in-model-open" data-open="${h(m.id)}"><svg class="cat-ico" viewBox="0 0 24 24" aria-hidden="true">${ICON}</svg>
          <span><strong>${h(m.name)}</strong><small>${h(fmtBytes(m.size))} · ${h(fmtNum((m.counts || {}).triangles))} ${h(tr("in.f.tris").toLowerCase())}</small>
          ${(st.projectFilter === "all" || m.project_id !== st.projectFilter) && m.project_id ? `<small class="in-model-proj">${h(m.project_title || m.project_id)}${m.project_archived ? ` (${h(tr("in.archived"))})` : ""}</small>` : ""}</span></button></li>`).join("");
    // added, renamed and deleted in EtapX Manage (raw 3D data of the project): no such action here
    ul.querySelectorAll("[data-open]").forEach((b) => { b.onclick = () => { showOverview(false); if (b.dataset.open !== st.modelId) openModel(b.dataset.open); }; });
  }

  function renderStage() {
    $("in-fit").textContent = tr("in.fit");
    renderFaces();
    $("in-grid-lbl").textContent = tr("in.grid");
    $("in-mode-orbit").textContent = tr("in.mode.orbit");
    $("in-mode-walk").textContent = tr("in.mode.walk");
    $("in-mode-orbit").title = tr("in.mode.orbit.tip");
    $("in-mode-walk").title = tr("in.mode.walk.tip");
    $("in-mode-avatar").textContent = tr("in.mode.avatar");
    $("in-mode-avatar").title = tr("in.mode.avatar.tip");
    $("in-av-view").title = tr("in.av.view.tip");
    $("in-av-fov").title = tr("in.av.fov.tip");
    $("in-av-aim").title = tr("in.av.aim.tip");
    $("in-eye-lbl").textContent = tr("in.av.eye");
    $("in-goto").placeholder = tr("in.goto.ph"); $("in-goto").title = tr("in.goto.tip");
    $("in-goto-place").textContent = "📍"; $("in-goto-place").title = tr("in.goto.place");
    $("in-goto-walk").textContent = "🚶"; $("in-goto-walk").title = tr("in.goto.walk");
    $("in-laser-lbl").textContent = tr("in.av.laserw");
    $("in-aimrate-lbl").textContent = tr("in.av.aimrate");
    $("in-aimrate-box").title = tr("in.av.aimrate.tip");
    $("in-laser-box").title = tr("in.av.laserw.tip");
    $("in-lia-fit").textContent = tr("in.lia.fit");
    $("in-lia-print").textContent = tr("in.lia.print");
    $("in-lia-prev").title = tr("in.lia.prev"); $("in-lia-next").title = tr("in.lia.next"); $("in-lia-close").title = tr("in.lia.close");
    $("in-lia-max").title = tr("in.lia.max");
    $("in-speed-lbl").textContent = tr("in.speed");
    renderModeUI();
    $("in-drop").textContent = tr("in.drop");
    const empty = $("in-empty");
    let msg = "";
    if (!initGL()) msg = `<strong>${h(tr("in.nogl"))}</strong>`;
    else if (st.error) msg = `<strong>${h(st.error)}</strong>`;
    else if (!st.modelId) msg = `<svg class="in-empty-ico" viewBox="0 0 24 24" aria-hidden="true">${ICON}</svg><strong>${h(tr("in.empty.title"))}</strong><p>${h(tr("in.empty.text"))}</p>`;
    empty.innerHTML = msg;
    empty.hidden = !msg;
    view.classList.toggle("has-model", !!st.model);
    redraw();
  }


  // ---- object classes (TREE filter): from the object names, deterministic rules -- electrical (wires, cables,
  // trays, busbars, terminals, cabinets, equipment, accessories), mechanical (rails, plates, doors, fixings,
  // structure) or unidentified. The order of the rules matters (a "serre-câble" is an accessory, not a cable) --
  // DEFAULT rules -- used only when the environment of the model's project (EtapX Admin) has no rule; else the
  // classes come from the environment's rules (GET /insight/models/{id}/classes, scene_identify.model_classes).
  // Same vocabulary as EtapX Admin: domain electric (el) / mechanic (me) / system (sy), kinds of the domain.
  const CLS_RULES = [
    ["ac", "accessory", /(?:^|[^a-z])(butees?|end ?stops?|embouts?|ferrules?|etiquettes?|labels?|reperes?|markers?|caches?|presse.?etoupes?|glands?|serre.?cables?|colliers?|cable ?ties?|separateurs?|cloisons?|peignes?|shunts?|plaques? d.extremite|end ?plates?)(?![a-z])/],
    ["me", "duct", /(chemins? de cables?|cable ?trays?|(?:^|[^a-z])trays?(?![a-z])|goulottes?|trunking|(?:^|[^a-z])ducts?(?![a-z])|caniveaux?|dalles? marines?|(?:^|[^a-z])conduits?(?![a-z])|(?:^|[^a-z])gaines?(?![a-z])|tubes? irl|cable ?ladders?)/],
    ["el", "wire", /(?:^|[^a-z])(fils?|wires?|conducteurs?|conductors?|brins?|jumpers?|ponts?|straps?|fileries?)(?![a-z])/],
    ["el", "cable", /(cables?|cablages?|(?:^|[^a-z])(h0[57][a-z0-9-]*|u1000|r2v|xlpe|nyy|awg|harness(es)?)(?![a-z])|\d+ ?mm2|(?:^|[^a-z])w\d)/],
    ["el", "connector", /(connecteurs?|connectors?|(?:^|[^a-z])(fiches?|plugs?|embases?)(?![a-z]))/],
    ["el", "equipment", /(jeux? de barres|busbars?|bus ?bars?|barres? (cuivre|de distribution)|repartiteurs?)/],
    ["el", "terminal_strip", /(borniers?|(?:^|[^a-z])bornes?(?![a-z])|terminal ?(blocks?|strips?)|(?:^|[^a-z])terminals?(?![a-z])|xti|wago|klemme|(?:^|[^a-z0-9])x\d)/],
    ["me", "mounting_plate", /(fonds? (d.)?(armoire|coffret)|back ?plates?|mounting ?plates?|plaques? de montage)/],  // before "armoire"
    ["me", "rail", /(?:^|[^a-z])(rails?|din|omega|ts ?35)(?![a-z])/],
    ["me", "mounting_plate", /(plaques?|platines?|(?:^|[^a-z])toles?(?![a-z])|(?:^|[^a-z])pl\d)/],
    ["ac", "accessory", /(?:^|[^a-z])(portes?|doors?|panneaux?|capots?|covers?|toits?|roofs?|flancs?|joues?|habillages?|side ?panels?|vitres?|hublots?|vis|screws?|ecrous?|nuts?|rondelles?|washers?|boulons?|bolts?|rivets?|chevilles?|inserts?|charnieres?|hinges?|poignees?|handles?|serrures?|locks?|chassis|frames?|profiles?|profils?|montants?|traverses?|structures?|poutres?|beams?|supports?|equerres?|brackets?|socles?|plinthes?|pieds?|feet|consoles?)(?![a-z])/],
    ["el", "equipment", /(disjoncteurs?|contacteurs?|relais|relays?|breakers?|contactors?|fusibles?|fuses?|sectionneurs?|interrupteurs?|switch(es)?|automates?|(?:^|[^a-z])(plc|api|ups|psu|mcb|mccb|acb|rcd|vfd|hmi|io)(?![a-z])|variateurs?|drives?|inverters?|onduleurs?|alimentations?|power ?suppl|transfo|transformers?|moteurs?|motors?|voyants?|boutons?|push ?buttons?|capteurs?|sensors?|modules?|coupleurs?|routeurs?|routers?|compteurs?|meters?|parafoudres?|surge|differentiels?|prises?|sockets?|eclairages?|lamps?|luminaires?|ventilateurs?|fans?|thermostats?|centrales?|controleurs?|controllers?|ecrans?|displays?)/],
    // IEC 81346 / 61346 letter codes Q, K, F, T, M, S, H, P, G, A, B, E + a number, as a product designation only:
    // at the start of the name ("K1", "QF3") or after "-" that starts the name or follows a "=" / "+" designation
    // ("-Q3", "=PU1-K3", "+ARM16-X1"). Not inside a word: "ARM491A01", "MC-P1" stay unidentified without a rule
    ["el", "equipment", /(?:^|^-|[=+][a-z0-9_.]*-)(q[afmb]?|k[afmt]?|f[aucb]?|t[abfm]?|ma?|s[bfj]?|hl?|p[fg]?|ga?|a[bcf]?|bg?|e)\d/],
  ];
  // no System domain in the TREE: a location / a function is not an object of the model (user request 2026-11-05)
  // Accessories: a domain of its own, at the level of Mechanical (user request 2026-11-05)
  // Electromechanical: a domain at the level of Electrical (user request 2026-12-01)
  const CLS_CATS = { el: ["equipment", "terminal_strip", "terminal", "cable", "wire", "connector"], em: ["electromech"], me: ["rail", "mounting_plate", "duct"], ac: ["accessory"] };
  const CLS_DOM = { electric: "el", electromech: "em", mechanic: "me", accessory: "ac" };
  // + the sub-categories of the organisation (EtapX Admin, {domain: [{id "x_…", label}]}), after the built-in kinds
  const subKinds = (d) => (((clsEnv.data && clsEnv.data.kinds) || {})[{ el: "electric", em: "electromech", me: "mechanic", ac: "accessory" }[d]] || []);
  const catsOf = (d) => [...(CLS_CATS[d] || []), ...subKinds(d).map((k) => k.id)];
  function catLabel(k) {
    for (const d of ["el", "em", "me", "ac"]) { const x = subKinds(d).find((y) => y.id === k); if (x) return ((x.names || {})[(typeof PREFS !== "undefined" && PREFS.lang) || "fr"] || x.label); }
    return tr(`in.cat.${k}`);
  }
  const clsCache = new WeakMap();  // model summary -> Map(node index -> {dom, cat, rule} | null (a group))
  // the classes of the environment's rules, per model: {source, env, count, classes} (null: not loaded yet)
  const clsEnv = { model: null, data: null };
  async function loadClsEnv() {
    const id = st.model && st.model.id;
    if (!id) return;
    clsEnv.model = id; clsEnv.data = null;
    let r = null;
    try { r = await getJSON(`/insight/models/${id}/classes`); } catch (e) { r = null; }
    if (!st.model || st.model.id !== id) return;
    clsEnv.data = r && r.ok ? r : { source: "default", env: null, count: 0, classes: {} };
    if (st.model.summary) clsCache.delete(st.model.summary);
    renderDetail();
  }
  const clsFromEnv = () => !!(clsEnv.data && clsEnv.data.source === "environment" && st.model && clsEnv.model === st.model.id);
  function clsNorm(name) {
    return String(name || "").replace(/__\d+$/, "").replace(/([a-z])([A-Z])/g, "$1 $2").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/²/g, "2");
  }
  // why a default rule classified an object (tooltip of the TREE): the keyword found, or the IEC letter code
  // a rule of the environment: its number, how it matches, and the {location} / {function} value that made it
  // match, with the object that gave that value ("Règle E2 : contient « {Function(=)} » → « P1 » (objet « =P1 »)")
  function envWhy(c) {
    let t = tr("in.cls.rule", { r: c[2] });
    if (c[4] && c[5]) t += ` : ${tr(`in.why.m.${c[4]}`)} « ${c[5].replace("{location}", "{Location(+)}").replace("{function}", "{Function(=)}")} »`;
    if (c[6]) t += " " + tr("in.why.val", { v: c[6] }) + (c[7] ? " " + tr("in.why.src", { o: c[7] }) : "");
    return t;
  }
  function clsWhy(rule, n) {
    const m = rule[2].exec(n);
    if (!m) return "";
    if (rule === CLS_RULES[CLS_RULES.length - 1]) {  // the IEC letter codes
      const code = m[1].toUpperCase(), L = code[0];
      return tr("in.why.iec", { c: code, m: tr(`in.iec.${L.toLowerCase()}`) });
    }
    return tr("in.why.kw", { w: m[0].replace(/^[^a-z0-9]+/i, "").trim() });
  }
  // the information point of a SEE project (one point carrying the project's aspects, drawing data and part numbers, node
  // 974 of the Simple example): not an object of the plant -- shown in the model's information (user request 2026-12-01)
  function seeProjectInfo() {
    const d = V.glbDoc;
    if (!d || !d.nodes || !d.meshes) return null;
    if (d._seeInfo !== undefined) return d._seeInfo;
    d._seeInfo = null;
    d.nodes.forEach((n, i) => {
      const m = n && typeof n.mesh === "number" ? d.meshes[n.mesh] : null, ex = m && m.extras;
      if (d._seeInfo || !ex || !(ex.AspectDefinitionsList || ex.PartNumberList)) return;
      const asp = (id) => ((ex.AspectDefinitionsList || []).find((a) => a.Id === id) || {}).Aspects || [];
      d._seeInfo = { node: i, fns: asp("=").map((a) => a.NameWithPrefix || a.Name), locs: asp("+").map((a) => a.NameWithPrefix || a.Name),
        parts: (ex.PartNumberList || []).length };
    });
    return d._seeInfo;
  }
  // a SEE cable's sheath (mesh extras type "SeeDbCable"): its tag ("-W1"), known from the GLB itself -- a cable even
  // before the synchronisation gives it its data (user report 2026-12-01: "the sheath is not unidentified, it is a cable")
  function seeCableOf(i) {
    if (st.enrich && st.enrich[i] && st.enrich[i].kind === "cable") return String(st.enrich[i].cable || st.enrich[i].name || "");
    const d = V.glbDoc, n = d && d.nodes ? d.nodes[i] : null, m = n && typeof n.mesh === "number" && d.meshes ? d.meshes[n.mesh] : null, ex = m && m.extras;
    return ex && ex.type === "SeeDbCable" ? String(ex.FullTag || ex.Tag || "") : "";
  }
  function objClass(i) {
    const sm = st.model && st.model.summary;
    if (!sm) return null;
    const si = seeProjectInfo();
    if (si && si.node === i) return null;  // the SEE project's information: no object
    if (st.model.id !== clsEnv.model) loadClsEnv();  // (first use for this model)
    let m = clsCache.get(sm);
    if (!m) { m = new Map(); clsCache.set(sm, m); }
    if (m.has(i)) return m.get(i);
    const e = nodeEntry(i);
    let r = null;
    if (e) {
      const leaf = e.mesh != null || !(e.children || []).length;
      // 1. the server's classes: the environment's rules (EtapX Admin) and, for the kinds without rules there,
      // the server's default rules (cable names, keywords); 2. the viewer's default rules, only in the kinds
      // the environment has no rule for (a wire rule exists: no wire by the default rules)
      // a model reset: unclassified until "By rules" again -- not even the viewer's default rules (user report 2026-12-05)
      // the explorer reads the model (user request 2026-12-05): a model never classified, or reset, has no class
      if (clsEnv.data && clsEnv.model === st.model.id && (clsEnv.data.reset || clsEnv.data.unclassified)) {
        const rr = leaf ? { dom: "un", cat: "", why: tr(clsEnv.data.reset ? "in.why.reset" : "in.why.unclassified") } : null;
        m.set(i, rr); return rr;
      }
      const c = clsEnv.data && clsEnv.model === st.model.id ? clsEnv.data.classes[i] : null;
      const cov = new Set((clsEnv.data && clsEnv.data.covered) || []);
      const FULL = { el: "electric", em: "electromech", me: "mechanic", ac: "accessory" };
      const n = clsNorm(e.name);
      const sc = c && CLS_DOM[c[0]] ? c : null;  // (electrical / mechanical classes only)
      const hit = !sc && n && CLS_RULES.find(([d, k, re]) => !cov.has(`${FULL[d]}:${k}`) && re.test(n));
      const sheath = !sc ? seeCableOf(i) : "";
      if (sheath) r = { dom: "el", cat: "cable", cable: sheath, why: tr("in.why.cable", { s: sheath }) };  // a SEE cable (GLB)
      else if (sc) {
        r = { dom: CLS_DOM[sc[0]], cat: sc[1], rule: sc[2] || "", why: sc[2] ? envWhy(sc) : tr("in.why.srv", { k: catLabel(sc[1]) }) };
        if (sc[8]) { r.strip = sc[8]; r.why += ` — ${tr("in.why.strip", { s: sc[8] })}`; }  // a terminal: its terminal strip
        if (sc[9] && ROUTE_CATS.includes(sc[1])) { r.route = sc[9]; r.why += ` — ${tr("in.why.route", { s: sc[9] })}`; }  // a segment: its route path
        else if (sc[9]) { r.cable = sc[9]; r.why += ` — ${tr("in.why.cable", { s: sc[9] })}`; }  // a core: its cable
      }
      else if (hit) r = { dom: hit[0], cat: hit[1], why: clsWhy(hit, n) };
      else if (!cov.has("electric:wire") && wireCache.wire.get(i) === true) r = { dom: "el", cat: "wire", why: tr("in.why.shape") };  // a wire already measured (From / To)
      else if (leaf) r = { dom: "un", cat: "", why: tr("in.why.none") };  // a group with no name rule: not counted
    }
    m.set(i, r);
    return r;
  }
  const CLS_KEY = "electra.insight.cls";
  let clsSel = { dom: "", cat: "" };
  try { Object.assign(clsSel, JSON.parse(localStorage.getItem(CLS_KEY) || "{}") || {}); } catch (e) { /* default: everything */ }
  if (clsSel.dom && !["el", "em", "me", "ac", "un"].includes(clsSel.dom)) clsSel = { dom: "", cat: "" };
  const clsOn = () => !!clsSel.dom;
  // "Terminal strips": the objects that are one, and the terminals of the strips deduced from their terminals (a strip
  // that is no 3D object of its own: SEE exports the terminals only -- user request 2026-11-27)
  const clsOk = (i) => {
    if (!clsOn()) return true;
    const c = objClass(i);
    return !!c && c.dom === clsSel.dom && (!clsSel.cat || c.cat === clsSel.cat || (clsSel.cat === "terminal_strip" && !!c.strip));
  };
  function clsHtml() {
    const nodes = st.model.summary.nodes, cnt = { el: 0, em: 0, me: 0, ac: 0, un: 0 }, cc = {}, strips = new Set(), cables = new Set();
    let coreless = 0;  // cable objects of no cable code: each one a cable
    for (const e of nodes) {
      const c = objClass(e.index); if (!c) continue; cnt[c.dom]++; if (c.cat) cc[c.dom + ":" + c.cat] = (cc[c.dom + ":" + c.cat] || 0) + 1;
      if (c.strip) strips.add(c.strip);
      if (c.dom === "el" && c.cat === "cable") { if (c.cable) cables.add(c.cable); else coreless++; }
    }
    // "Cables": counted as cables, not as their cores -- 1 cable of 4 wires (user report 2026-11-30)
    if (cables.size) cc["el:cable"] = cables.size + coreless;
    if (strips.size) {
      cc["el:terminal_strip"] = (cc["el:terminal_strip"] || 0) + strips.size;  // counted as strips, not terminals
      // the terminals of the strips are shown under their strip: no "Terminals" chip of their own (user request 2026-11-27)
      const loose = nodes.filter((e) => { const c = objClass(e.index); return c && c.dom === "el" && c.cat === "terminal" && !c.strip; }).length;
      if (loose) cc["el:terminal"] = loose; else delete cc["el:terminal"];
      if (clsSel.dom === "el" && clsSel.cat === "terminal" && !loose) clsSel = { dom: "el", cat: "terminal_strip" };
    }
    const chip = (attr, v, on, label, n, cls) => `<button type="button" class="in-cls-chip${on ? " on" : ""}${cls ? " " + cls : ""}" ${attr}="${v}" aria-pressed="${on}">${label}${n != null ? ` <em>${h(fmtNum(n))}</em>` : ""}</button>`;
    const doms = chip("data-cls-dom", "", !clsSel.dom, h(tr("in.cls.all")), null, "") +
      [["el", "⚡"], ["em", "⛭"], ["me", "⚙"], ["ac", "🔩"], ["un", "?"]]
        .map(([d, ic]) => chip("data-cls-dom", d, clsSel.dom === d, `<span class="in-cls-ic">${ic}</span>${h(tr(`in.dom.${d}`))}`, cnt[d], `d-${d}`)).join("");
    const dc = clsSel.dom ? catsOf(clsSel.dom) : [];
    const cats = dc.length > 1 ? `<div class="in-cls-row in-cls-cats">${chip("data-cls-cat", "", !clsSel.cat, h(tr("in.cls.all")), cnt[clsSel.dom], "")}${
      dc.filter((k) => cc[clsSel.dom + ":" + k]).map((k) => chip("data-cls-cat", k, clsSel.cat === k, h(catLabel(k)), cc[clsSel.dom + ":" + k], k.startsWith("x_") ? "sub" : "")).join("")}</div>` : "";
    const env = clsFromEnv() ? clsEnv.data : null;
    const src = env ? tr("in.cls.src.env", { env: (env.env && (env.env.code || env.env.name)) || "", n: env.count }) : tr("in.cls.src.def");
    return `<div class="in-cls" role="group" aria-label="${h(tr("in.cls.lbl"))}" title="${h(tr("in.cls.tip") + " " + src)}"><div class="in-cls-row">${doms}</div>${cats}
      <small class="in-cls-src${env ? " env" : ""}">${h(src)}</small></div>`;
  }
  function setCls(dom, cat) {
    clsSel = { dom: dom || "", cat: dom ? cat || "" : "" };
    try { localStorage.setItem(CLS_KEY, JSON.stringify(clsSel)); } catch (e) { /* session */ }
    renderDetail();
  }
  // the terminal strips deduced from their terminals (code -> terminal nodes), and the strips that are 3D objects
  function stripsOf() {
    const ded = new Map(), own = [];
    for (const e of st.model.summary.nodes) {
      const c = objClass(e.index);
      if (!c || c.dom !== "el") continue;
      if (c.strip) { if (!ded.has(c.strip)) ded.set(c.strip, []); ded.get(c.strip).push(e.index); }
      else if (c.cat === "terminal_strip") own.push(e.index);
    }
    return { ded, own };
  }
  // the cables made of cores (cable code -> core nodes), and the cable objects of no code (a cable on its own)
  function cablesOf() {
    const ded = new Map(), own = [];
    for (const e of st.model.summary.nodes) {
      const c = objClass(e.index);
      if (!c || c.dom !== "el" || c.cat !== "cable") continue;
      if (c.cable) { if (!ded.has(c.cable)) ded.set(c.cable, []); ded.get(c.cable).push(e.index); }
      else own.push(e.index);
    }
    return { ded, own };
  }
  // the cable route paths made of segments (path code "RP3" -> segment nodes; user request 2026-12-01)
  const ROUTE_CATS = ["x_route_paths"];
  function routesOf() {
    const ded = new Map(), own = [];
    for (const e of st.model.summary.nodes) {
      const c = objClass(e.index);
      if (!c || !ROUTE_CATS.includes(c.cat)) continue;
      if (c.route) { if (!ded.has(c.route)) ded.set(c.route, []); ded.get(c.route).push(e.index); }
      else own.push(e.index);
    }
    return { ded, own };
  }
  // the segments of a route path: its members but a group node over them (a path exported as a group)
  const routeSegs = (list) => { const s = new Set(list); return list.filter((i) => { const e = nodeEntry(i); return !(e && e.children.some((k) => s.has(k))); }); };
  const stripsMode = () => clsOn() && clsSel.dom === "el" && clsSel.cat === "terminal_strip";
  const cablesMode = () => clsOn() && clsSel.dom === "el" && clsSel.cat === "cable";
  // the groups shown in the explorer: terminal strips (their terminals) and cables (their cores)
  const GROUPS = {
    strip: { of: () => stripsOf(), icon: "▦", n: "in.strip.n", tip: "in.strip.tip", why: "in.why.strip" },
    cable: { of: () => cablesOf(), icon: "〰", n: "in.cable.n", tip: "in.cable.tip", why: "in.why.cable" },
    route: { of: () => routesOf(), icon: "⤳", n: "in.route.n", tip: "in.route.tip", why: "in.why.route" },
  };
  // "Terminal strips" chosen: the explorer lists the strips, not their terminals; a strip deduced from its terminals is
  // one row standing for all of them (user request 2026-11-27) -- "Cables" likewise: each cable, its cores under it
  function stripTreeHtml(kind) {
    const G = GROUPS[kind || "strip"];
    const q = st.filter.trim().toLowerCase();
    const { ded, own } = G.of();
    const cmp = (a, b) => a.localeCompare(b, undefined, { numeric: true });
    const rows = [];
    // each strip a branch holding its terminals (user request 2026-11-27); folded but for the strip selected or searched
    for (const code of [...ded.keys()].sort(cmp)) {
      const terms = ded.get(code).map((i) => nodeEntry(i)).filter(Boolean)
        .sort((a, b) => cmp(nodeName(a), nodeName(b)));
      const codeHit = !q || code.toLowerCase().includes(q);
      const shown = codeHit ? terms : terms.filter((e) => nodeName(e).toLowerCase().includes(q));
      if (!shown.length) continue;
      const n = kind === "route" ? routeSegs(terms.map((e) => e.index)).length : terms.length, on = !!st.group && st.stripSel === code && (st.groupKind || "strip") === (kind || "strip");
      const open = on || (q && !codeHit) || terms.some((e) => e.index === st.selected);
      const kids = shown.map((e) => `<li><button type="button" class="in-node${e.index === st.selected || (on && st.group.includes(e.index)) ? " on" : ""}" data-node="${e.index}">
          <span class="in-node-name">${h(nodeName(e))}</span></button></li>`).join("");
      rows.push(`<li><details${open ? " open" : ""}><summary><button type="button" class="in-node in-strip hit${on ? " on" : ""}" data-strip="${h(code)}" data-gk="${kind || "strip"}" title="${h(tr(G.tip, { s: code, n }))}">
          <span class="in-node-name">${G.icon} ${h(code)}</span><em>${h(tr(G.n, { n }))}</em></button></summary><ul>${kids}</ul></details></li>`);
    }
    for (const i of own) {
      const e = nodeEntry(i);
      if (!e || (q && !nodeName(e).toLowerCase().includes(q))) continue;
      rows.push(`<li><button type="button" class="in-node hit${i === st.selected ? " on" : ""}" data-node="${i}"><span class="in-node-name">${h(nodeName(e))}</span></button></li>`);
    }
    return rows.length ? `<ul class="in-tree" id="in-tree">${rows.join("")}</ul>` : `<p class="hint in-cls-none" id="in-tree">${h(tr("xs.none"))}</p>`;
  }
  // a strip clicked: all its terminals selected together (highlighted, framed), the strip shown in the selection
  function showStrip(code, kind) {
    const list = (GROUPS[kind || "strip"].of().ded.get(code) || []).filter((i) => nodeEntry(i));
    if (!list.length) return;
    st.group = list;
    st.stripSel = code;
    st.groupKind = kind || "strip";
    select(list[0], true);
    if (zoomOnPick && V.mode === "orbit") frameGroup(list);
    V.blink = { node: list[0], t0: performance.now(), until: performance.now() + LOCATE_MS + 500 };
    kick();
  }
  function stripSelHtml() {
    if (!st.group || !st.stripSel) return "";
    // a cable: its cores listed and counted, not its sheath (the cable itself, lit with them)
    const list = st.groupKind === "route" ? routeSegs(st.group) : st.group.filter((i) => !seeCableOf(i));
    const items = list.map((i) => { const e = nodeEntry(i); return e ? `<button type="button" class="cat-link${i === st.selected ? " on" : ""}" data-pick-node="${i}">${h(nodeName(e))}</button>` : ""; }).join(" ");
    const G = GROUPS[st.groupKind || "strip"];
    return `<div class="in-strip-sel"><b>${G.icon} ${h(tr(G.why, { s: st.stripSel }))}</b> <small>${h(tr(G.n, { n: list.length }))}</small><div>${items}</div></div>`;
  }
  // ---- the explorer (user request 2026-11-30): a filter tree Domain › Category › Sub-category -- ticked: in the list,
  // its eye: in the model (visible / X-ray / hidden) -- and the list organised by Mounted on, Category, Function or File
  const FAC_KEY = "electra.insight.facets", ORG_KEY = "electra.insight.org";
  let fac = { off: ["un:"], vis: {}, model3d: false, open: { el: true } };
  try { Object.assign(fac, JSON.parse(localStorage.getItem(FAC_KEY) || "{}") || {}); } catch (e) { /* default */ }
  if (!Array.isArray(fac.off)) fac.off = ["un:"];
  if (!fac.vis || typeof fac.vis !== "object") fac.vis = {};
  if (!fac.open || typeof fac.open !== "object") fac.open = { el: true };
  let orgBy = "mount";
  try { const v = localStorage.getItem(ORG_KEY); if (["mount", "cat", "fn", "glb"].includes(v)) orgBy = v; } catch (e) { /* default */ }
  const saveFac = () => { try { localStorage.setItem(FAC_KEY, JSON.stringify(fac)); } catch (e) { /* session */ } };
  // the category of an object: its domain and kind -- the terminals of a strip are in "Terminal strips"
  const ownKey = (c) => (c ? `${c.dom}:${c.dom === "el" && c.strip ? "terminal_strip" : c.cat || ""}` : "");
  // the category of each node: its own, else that of the object it belongs to (the meshes of a motor are the motor's)
  const effCache = new WeakMap();  // summary -> {data: clsEnv.data, key: Map(node -> key), obj: Map(node -> object node)}
  function effOf() {
    const sm = st.model.summary;
    let r = effCache.get(sm);
    if (r && r.data === clsEnv.data && r.enrich === st.enrich) return r;
    r = { data: clsEnv.data, enrich: st.enrich, key: new Map(), obj: new Map() };
    const byIdx = new Map(sm.nodes.map((e) => [e.index, e]));
    const walk = (i, inh, inhObj, d) => {
      const e = byIdx.get(i);
      if (!e || d > 128) return;
      const c = objClass(i), own = c && c.dom !== "un" ? ownKey(c) : "";
      const key = inh || own || (c ? "un:" : "");
      const ob = inhObj != null ? inhObj : own ? i : (c ? i : null);
      if (key) r.key.set(i, key);
      if (ob != null) r.obj.set(i, ob);
      for (const k of e.children) walk(k, inh || own, inhObj != null ? inhObj : own ? i : null, d + 1);
    };
    for (const root of sm.roots) walk(root, "", null, 0);
    effCache.set(sm, r);
    return r;
  }
  const facOff = (key) => fac.off.includes(key);
  // the theoretical paths: hidden in the model by default (user request 2026-12-05), shown by their eye
  const facDef = (key) => (ROUTE_CATS.includes(key.slice(key.indexOf(":") + 1)) ? "h" : "v");
  const facVis = (key) => fac.vis[key] || facDef(key);
  // the objects of the list: the nodes of a category of their own (not inside another object); unidentified: leaves only
  function exObjects() {
    const ef = effOf(), out = [];
    for (const e of st.model.summary.nodes) if (ef.obj.get(e.index) === e.index) out.push(e.index);
    return out;
  }
  // the 3D state of the categories: {hidden: [node], ghost: [node]} (ghost: X-ray; unticked + "the rest in X-ray" too)
  function facVisMap() {
    const hidden = [], ghost = [];
    const anyVis = Object.values(fac.vis).some((v) => v !== "v") || [...effOf().key.values()].some((k) => !fac.vis[k] && facDef(k) !== "v");
    if (!anyVis && !(fac.model3d && fac.off.length)) return { hidden, ghost };
    const keep = new Set(st.selected != null ? [st.selected, ...(st.group || [])] : []);
    for (const [i, key] of effOf().key) {
      const v = facVis(key);
      if (v === "h") { if (!keep.has(i)) hidden.push(i); }
      else if (v === "x" || (fac.model3d && facOff(key))) ghost.push(i);
    }
    return { hidden, ghost };
  }
  // the filter tree: Electrical (Equipment › its sub-categories, Terminal strips, Cables, Wires…), Mechanical,
  // Accessories, Unidentified -- each with its number of objects
  function facTree() {
    const counts = new Map();
    for (const i of exObjects()) { const k = effOf().key.get(i); if (k && accessoryOf(i) == null) counts.set(k, (counts.get(k) || 0) + 1); }
    // a terminal strip of terminals counts once (its terminals are one strip)
    const strips = new Set(), cables = new Set();
    for (const i of exObjects()) { const c = objClass(i); if (c && c.strip) strips.add(c.strip); if (c && c.cable) cables.add(c.cable); }
    const nStrip = (counts.get("el:terminal_strip") || 0), loose = exObjects().filter((i) => { const c = objClass(i); return c && c.strip; }).length;
    if (strips.size) counts.set("el:terminal_strip", nStrip - loose + strips.size);
    const coreN = exObjects().filter((i) => { const c = objClass(i); return c && c.cable; }).length;
    if (cables.size) counts.set("el:cable", (counts.get("el:cable") || 0) - coreN + cables.size);
    const rseg = new Map();  // a route path counts once (its segments are one path), in whatever domain its rule puts it
    for (const i of exObjects()) { const c = objClass(i); if (c && c.route) { const k = `${c.dom}:${c.cat}`; if (!rseg.has(k)) rseg.set(k, []); rseg.get(k).push(c.route); } }
    for (const [k, rs] of rseg) counts.set(k, (counts.get(k) || 0) - rs.length + new Set(rs).size);
    const leaf = (d, k, label) => ({ key: `${d}:${k}`, label: label || catLabel(k), n: counts.get(`${d}:${k}`) || 0, leaf: true });
    const out = [];
    const ICON = { el: "⚡", em: "⛭", me: "⚙", ac: "🔩", un: "?" };
    for (const d of ["el", "em", "me", "ac"]) {
      // the electrical sub-categories are kinds of equipment (under Equipment), but the route paths: theoretical paths of
      // the cables, beside Cables and Wires (user request 2026-12-01)
      const ROUTE = ["x_route_paths"];
      const all = subKinds(d).map((k) => k.id), subs = d === "el" ? all.filter((s) => !ROUTE.includes(s)) : all, kids = [];
      for (const k of CLS_CATS[d] || []) {
        if (d === "el" && k === "terminal") continue;  // the terminals: in their strips
        if (d === "el" && k === "equipment" && subs.length) {  // the electrical sub-categories under Equipment
          const sk = [...subs.map((s) => leaf(d, s)), leaf(d, k, tr("in.fac.other"))].filter((x) => x.n);
          if (sk.length) kids.push({ key: `${d}:equipment*`, label: catLabel(k), kids: sk, n: sk.reduce((t, x) => t + x.n, 0) });
          continue;
        }
        kids.push(leaf(d, k));
      }
      if (d !== "el") for (const s of subs) kids.push(leaf(d, s));
      else for (const s of all.filter((x) => ROUTE.includes(x))) kids.push(leaf(d, s));
      // a kind met in the model but in no list (a rule of another environment): kept, not lost
      for (const [key] of counts) if (key.startsWith(d + ":") && !kids.some((x) => x.key === key || (x.kids || []).some((y) => y.key === key))) kids.push(leaf(d, key.slice(3)));
      const kk = kids.filter((x) => x.n);
      if (kk.length) out.push({ key: d, label: tr(`in.dom.${d}`), ic: ICON[d], kids: kk, n: kk.reduce((t, x) => t + x.n, 0) });
    }
    if (counts.get("un:")) out.push({ key: "un", label: tr("in.dom.un"), ic: ICON.un, kids: [{ key: "un:", label: tr("in.dom.un"), n: counts.get("un:"), leaf: true }], n: counts.get("un:"), flat: true });
    return out;
  }
  const VIS_IC = { v: "👁", x: "🩻", h: "🙈", m: "◐" };
  const facLeaves = (n) => (n.leaf ? [n.key] : n.kids.flatMap(facLeaves));
  function facetHtml() {
    const T = facTree();
    const row = (n, lvl, fold) => {
      const ks = facLeaves(n), on = ks.filter((k) => !facOff(k)).length, vs = new Set(ks.map(facVis));
      const v = vs.size === 1 ? [...vs][0] : "m";
      return `<div class="in-fac-row" style="padding-left:${lvl * 14}px">${fold ? `<button type="button" class="in-fac-fold" data-fac-fold="${h(n.key)}">${fac.open[n.key] ? "▾" : "▸"}</button>` : `<span class="in-fac-fold"></span>`}
        <label><input type="checkbox" data-fac="${h(ks.join(","))}"${on === ks.length ? " checked" : ""}${on && on < ks.length ? ' data-ind="1"' : ""}><span>${n.ic ? `<b class="in-fac-ic">${n.ic}</b>` : ""}${h(n.label)}</span></label>
        <em>${h(fmtNum(n.n))}</em><button type="button" class="in-fac-eye v-${v}" data-fac-vis="${h(ks.join(","))}" title="${h(tr("in.fac.vis.tip"))}">${VIS_IC[v]}</button></div>`;
    };
    const rows = T.map((d) => {
      if (d.flat) return row({ ...d.kids[0], ic: d.ic }, 0, false);
      const kids = fac.open[d.key] ? d.kids.map((k) => row(k, 1, false) + (k.kids ? k.kids.map((s) => row(s, 2, false)).join("") : "")).join("") : "";
      return row(d, 0, true) + kids;
    }).join("");
    const filtered = fac.off.length || Object.keys(fac.vis).some((k) => fac.vis[k] !== facDef(k));
    return `<div class="in-fac"><div class="in-fac-head"><span>${h(tr("in.fac.lbl"))}</span>
        <label class="in-fac-3d" title="${h(tr("in.fac.3d.tip"))}"><input type="checkbox" id="in-fac-3d"${fac.model3d ? " checked" : ""}> ${h(tr("in.fac.3d"))}</label>
        ${filtered ? `<button type="button" class="cat-link" id="in-fac-reset">${h(tr("in.fac.reset"))}</button>` : ""}</div>${rows}</div>
      <div class="in-org" role="group" aria-label="${h(tr("in.org.lbl"))}"><span>${h(tr("in.org.lbl"))}</span>${["mount", "cat", "fn", "glb"].map((k) =>
        `<button type="button" data-org="${k}"${orgBy === k ? ' class="on"' : ""}>${h(tr(`in.org.${k}`))}</button>`).join("")}</div>`;
  }
  function wireFacets(root) {
    root.querySelectorAll("[data-fac]").forEach((b) => {
      if (b.dataset.ind) b.indeterminate = true;
      b.onchange = () => {
        const ks = b.dataset.fac.split(","), all = ks.every((k) => !facOff(k));
        fac.off = all ? [...new Set([...fac.off, ...ks])] : fac.off.filter((k) => !ks.includes(k));
        saveFac(); updateSelTex(); renderDetail(); kick();
      };
    });
    root.querySelectorAll("[data-fac-vis]").forEach((b) => {
      b.onclick = (ev) => {  // visible -> X-ray -> hidden -> visible
        ev.preventDefault();
        const ks = b.dataset.facVis.split(","), vs = new Set(ks.map(facVis)), cur = vs.size === 1 ? [...vs][0] : "m";
        const nx = cur === "v" ? "x" : cur === "x" ? "h" : "v";
        for (const k of ks) { if (nx === facDef(k)) delete fac.vis[k]; else fac.vis[k] = nx; }
        saveFac(); updateSelTex(); renderDetail(); kick();
      };
    });
    root.querySelectorAll("[data-fac-fold]").forEach((b) => { b.onclick = () => { fac.open[b.dataset.facFold] = !fac.open[b.dataset.facFold]; saveFac(); renderDetail(); }; });
    root.querySelectorAll("[data-org]").forEach((b) => { b.onclick = () => { orgBy = b.dataset.org; try { localStorage.setItem(ORG_KEY, orgBy); } catch (e) { /* session */ } renderDetail(); }; });
    const m3 = root.querySelector("#in-fac-3d");
    if (m3) m3.onchange = () => { fac.model3d = m3.checked; saveFac(); updateSelTex(); kick(); };
    const rs = root.querySelector("#in-fac-reset");
    if (rs) rs.onclick = () => { fac.off = []; fac.vis = {}; saveFac(); updateSelTex(); renderDetail(); kick(); };
  }
  // ---- the list, organised: items {node | group (strip, cable) | head, label, sub, badge, kids}
  const objOk = (i) => { const k = effOf().key.get(i); return !!k && !facOff(k); };
  function exItems() {
    const acc = new Map();  // accessory node -> its device's node
    for (const i of exObjects()) { const p = accessoryOf(i); if (p != null) acc.set(i, effOf().obj.get(p) ?? p); }
    const objs = exObjects().filter((i) => objOk(i) && !acc.has(i)), q = st.filter.trim().toLowerCase();
    const item = (i) => {
      const e = nodeEntry(i), c = objClass(i);
      const cn = c && (c.dom === "el" || c.dom === "em") && !["wire", "cable", "terminal"].includes(c.cat) && !c.strip ? connOf(i, false) : null;
      const nw = cn ? cn.from.length + cn.to.length : 0;
      return { node: i, label: nodeName(e), sub: c && c.cat ? catLabel(c.cat) : "", badge: nw ? tr("in.org.nwires", { n: nw }) : "", kids: [] };
    };
    // the terminals of a strip and the cores of a cable: one group item each
    const groups = new Map(), items = new Map(), loose = [];
    for (const i of objs) {
      const c = objClass(i), g = c && c.strip ? ["strip", c.strip] : c && c.cable ? ["cable", c.cable] : c && c.route ? ["route", c.route] : null;
      if (g) {
        const k = g.join(":");
        // its category key (filter tree): a route path in the domain and category its rule gives it
        const ck = g[0] === "route" ? `${c.dom}:${c.cat}` : `el:${g[0] === "strip" ? "terminal_strip" : "cable"}`;
        if (!groups.has(k)) groups.set(k, { gk: g[0], ck, code: g[1], label: g[1], sub: catLabel(ck.slice(3)), members: [], kids: [] });
        groups.get(k).members.push(i);
        continue;
      }
      items.set(i, item(i));
    }
    for (const [a, p] of acc) {
      const host = items.get(p);
      if (!host) continue;  // its device filtered out: the accessory with it
      const v = st.enrich[a], eq = ((v.fields || []).find((f) => f[0] === "Equipment") || [])[1];
      host.kids.push({ ...item(a), label: eq ? `${nodeName(nodeEntry(a))} · ${eq}` : nodeName(nodeEntry(a)), sub: tr("in.acc.sub"), acc: true });
    }
    const sheath = (i) => !!seeCableOf(i);  // a cable itself (its sheath): the group stands for it
    const rded = [...groups.values()].some((g) => g.gk === "route") ? routesOf().ded : null;
    for (const g of groups.values()) {
      // a route path: all its segments (those inside a group node are not objects of the list), the group node not one
      if (g.gk === "route" && rded && rded.get(g.code)) g.members = [...new Set([...g.members, ...rded.get(g.code)])];
      g.members.sort((a, b) => nodeName(nodeEntry(a)).localeCompare(nodeName(nodeEntry(b)), undefined, { numeric: true }));
      g.kids = (g.gk === "route" ? routeSegs(g.members) : g.members.filter((i) => !sheath(i))).map((i) => ({ ...item(i), sub: "" }));
      g.badge = tr(GROUPS[g.gk].n, { n: g.kids.length });
    }
    const all = [...items.values(), ...groups.values()];
    const isWire = (it) => it.gk === "cable" || (it.node != null && (() => { const c = objClass(it.node); return c && c.dom === "el" && (c.cat === "wire" || c.cat === "cable"); })());
    const head = (label, kids) => ({ head: true, label, kids, badge: fmtNum(kids.length) });
    const byName = (a, b) => String(a.label).localeCompare(String(b.label), undefined, { numeric: true });
    // whatever the organisation, the objects of one level under the headings of their categories, in the order of the
    // filter tree (user request 2026-12-01): "⚡ Protections: F1, Q1", "⚙ Rails: U105, U106"… -- one object: no heading
    const facOrder = [], facInfo = new Map();
    for (const d of facTree()) for (const k of facLeaves(d)) {
      facOrder.push(k);
      const leaf = (function find(n) { if (n.leaf) return n.key === k ? n : null; for (const c of n.kids) { const r = find(c); if (r) return r; } return null; })(d);
      facInfo.set(k, { label: leaf ? leaf.label : k, ic: d.ic || "" });
    }
    const catOf = (it) => (it.gk ? it.ck : it.node != null ? effOf().key.get(it.node) || "" : "");
    const byCat = (list) => {
      list.sort(byName);
      for (const x of list) if (x.kids && x.kids.length && !x.members && !x.head) x.kids = byCat(x.kids);
      const keys = [...new Set(list.map(catOf))];
      if (list.length < 2 || list.some((x) => x.head)) return list;
      return keys.sort((a, b) => facOrder.indexOf(a) - facOrder.indexOf(b)).map((k) => {
        const fi = facInfo.get(k) || { label: k === "un:" ? tr("in.dom.un") : catLabel(k.slice(3)), ic: "" };
        const hd = head(`${fi.ic ? fi.ic + " " : ""}${fi.label}`, list.filter((x) => catOf(x) === k).map((x) => ({ ...x, sub: "" })));
        hd.cat = true;
        return hd;
      });
    };
    if (orgBy === "cat") {
      const sec = new Map();
      for (const it of all) {
        const k = it.gk ? it.ck : effOf().key.get(it.node);
        if (!sec.has(k)) sec.set(k, []);
        sec.get(k).push(it);
      }
      // the hierarchy of the filter tree: Domain › Category › Sub-category › objects (Electrical › Equipment › Protections…)
      // -- the category is that of the branch, not repeated on each row (user request 2026-12-01)
      const count = (x) => (x.head ? x.kids.reduce((t, k) => t + count(k), 0) : 1);
      const build = (n) => {
        if (n.leaf) { const list = (sec.get(n.key) || []).map((it) => ({ ...it, sub: "" })).sort(byName); return list.length ? head(n.label, list) : null; }
        const kids = n.kids.map(build).filter(Boolean);
        if (!kids.length) return null;
        // a domain of one category of its own name (Accessories › Accessories, Unidentified): its objects directly
        const k1 = kids.length === 1 && kids[0].label === n.label ? kids[0].kids : kids;
        const hd = head(n.label, k1);
        hd.badge = fmtNum(count(hd));
        return hd;
      };
      return facTree().map((d) => build(d.flat ? { ...d.kids[0], label: d.label } : d)).filter(Boolean)
        .map((x) => { x.badge = fmtNum(count(x)); return x; });
    }
    if (orgBy === "fn") {
      const sec = new Map(), wires = [];
      for (const it of all) {
        if (isWire(it)) { wires.push(it); continue; }
        const n = it.node != null ? it.node : it.members[0], a = (st.enrich && st.enrich[n] && st.enrich[n].attrs) || {};
        const k = [a.Function || "", a.Location || ""].filter(Boolean).join(" ") || "";
        if (!sec.has(k)) sec.set(k, []);
        sec.get(k).push(it);
      }
      const out = [...sec.entries()].sort((a, b) => (a[0] === "") - (b[0] === "") || a[0].localeCompare(b[0], undefined, { numeric: true }))
        .map(([k, list]) => head(k || tr("in.org.nofn"), byCat(list)));
      if (wires.length) out.push(head(tr("in.org.wires"), byCat(wires)));
      return out;
    }
    // Mounted on: the synchronised parent (S3D), else the support typed by hand, else the one found by the geometry
    // (models of a few hundred objects: it casts rays); cables and wires apart
    const nodeOfItem = new Map();
    for (const it of all) { if (it.node != null) nodeOfItem.set(it.node, it); else for (const m of it.members) nodeOfItem.set(m, it); }
    const geo = objs.length <= 300;
    const parentOf = (it) => {
      const n = it.node != null ? it.node : it.members[0];
      const en = st.enrich && st.enrich[n];
      let p = en && en.parent ? syncNode(en.parent) : null;
      if (p == null) {
        const hand = (st.mountedManual || {})[`object:${n}`];
        if (hand) { const he = st.model.summary.nodes.find((x) => nodeName(x) === hand); if (he) p = he.index; }
      }
      if (p == null && geo && !it.gk) { const mo = mountedOn(n); if (mo) p = mo.node; }
      if (p == null) return null;
      const po = effOf().obj.get(p);
      const pit = nodeOfItem.get(po != null ? po : p);
      return pit && pit !== it ? pit : null;
    };
    const roots = [], wires = [];
    for (const it of all) {
      if (isWire(it)) { wires.push(it); continue; }
      let p = parentOf(it);
      for (let x = p, k = 0; x && k < 64; x = x._p, k++) if (x === it) { p = null; break; }  // no loop
      it._p = p;
    }
    for (const it of all) {
      if (wires.includes(it)) continue;
      if (it._p) it._p.kids.push(it); else roots.push(it);
    }
    const out = byCat(roots);
    if (wires.length) out.push(head(tr("in.org.wires"), byCat(wires)));
    void q;
    return out;
  }
  // the list: the search keeps an item when it or one of its children matches (the parents of a match shown dimmed)
  function explorerHtml() {
    if (orgBy === "glb") return treeHtml();
    const q = st.filter.trim().toLowerCase(), items = exItems();
    const match = (it) => !q || String(it.label).toLowerCase().includes(q) || (it.code && it.code.toLowerCase().includes(q));
    const keep = (it) => match(it) || (it.kids || []).some(keep);
    let rows = 0;
    const MAX = 1500;
    const selIn = (it) => (it.node != null && it.node === st.selected) || (it.members && it.members.includes(st.selected)) || (it.kids || []).some(selIn);
    const li = (it, depth) => {
      if (!keep(it) || rows > MAX) return "";
      rows++;
      const kids = (it.kids || []).filter(keep);
      const on = it.node != null ? (it.node === st.selected || !!(st.group && st.group.includes(it.node)))
        : !!(it.gk && st.group && st.stripSel === it.code && st.groupKind === it.gk);
      const attrs = it.node != null ? `data-node="${it.node}"` : it.gk ? `data-strip="${h(it.code)}" data-gk="${it.gk}"` : "";
      const eye = it.node != null ? `<button type="button" class="in-eye" data-eye="${it.node}" aria-label="${h(tr("in.look.hide.tip"))}">👁</button>` : `<span class="in-eye-sp"></span>`;
      const ic = it.gk ? `${GROUPS[it.gk].icon} ` : "";
      const tip = it.node != null ? (() => { const oc = objClass(it.node); return oc && oc.why ? ` title="${h(`${it.label} — ${oc.why}`)}"` : ""; })() : it.gk ? ` title="${h(tr(GROUPS[it.gk].tip, { s: it.code, n: it.gk === "route" ? it.kids.length : it.members.length }))}"` : "";
      const nObj = (x) => (x.head ? (x.kids || []).reduce((t, k) => t + nObj(k), 0) : 1);
      const label = it.head ? `<span class="ex-head${it.cat ? " ex-cathead" : ""}">${h(it.label)}<em>${h(fmtNum(nObj(it)))}</em></span>`
        : `${eye}<button type="button" class="in-node ex-row${on ? " on" : ""}${q && match(it) ? " hit" : ""}${q && !match(it) ? " dim" : ""}" ${attrs}${tip}>
          <span class="in-node-name">${ic}${h(it.label)}</span>${it.sub ? `<small class="ex-cat">${h(it.sub)}</small>` : ""}${it.badge ? `<em>${h(it.badge)}</em>` : ""}</button>`;
      if (!kids.length) return `<li>${label}</li>`;
      // a category heading: open with its parent, the depth unchanged (the headings do not push the objects down)
      const open = !!q || depth < 2 || (it.head && depth < 3) || it.cat || selIn(it) || on;
      return `<li><details${open ? " open" : ""}><summary>${label}</summary><ul>${kids.map((k) => li(k, depth + (it.cat ? 0 : 1))).join("")}</ul></details></li>`;
    };
    const out = items.map((it) => li(it, 0)).join("");
    return out ? `<ul class="in-tree in-ex" id="in-tree">${out}</ul>${rows > MAX ? `<p class="hint">${h(tr("in.org.more"))}</p>` : ""}`
      : `<p class="hint in-cls-none" id="in-tree">${h(tr("xs.none"))}</p>`;
  }
  function treeHtml() {
    const sm = st.model.summary;
    const byIdx = new Map(sm.nodes.map((e) => [e.index, e]));
    const q = st.filter.trim().toLowerCase();
    const keep = new Map();  // a node is shown if it or a descendant matches the filter
    const matches = (i) => {
      if (keep.has(i)) return keep.get(i);
      keep.set(i, false);
      const e = byIdx.get(i);
      if (!e) return false;
      let ok = (!q || nodeName(e).toLowerCase().includes(q)) && (!fac.off.length || objOk(i));
      for (const c of e.children) if (matches(c)) ok = true;
      keep.set(i, ok);
      return ok;
    };
    const item = (i, depth) => {
      const e = byIdx.get(i);
      if (!e || !matches(i) || depth > 64) return "";
      const kids = e.children.filter(matches);
      const hit = (q || fac.off.length) && (!q || nodeName(e).toLowerCase().includes(q)) && (!fac.off.length || objOk(i));
      // the reason of its class, on hover: a rule of the environment ("Règle E1…") or a default rule (keyword, IEC code)
      const oc = objClass(i), why = oc ? (oc.why || (oc.rule ? tr("in.cls.rule", { r: oc.rule }) : "")) : "";
      const ruleTip = why ? ` title="${h(`${nodeName(e)} — ${why}`)}"` : "";
      const eye = `<button type="button" class="in-eye" data-eye="${i}" aria-label="${h(tr("in.look.hide.tip"))}">👁</button>`;
      const label = eye + `<button type="button" class="in-node${i === st.selected || (st.group && st.group.includes(i)) ? " on" : ""}${hit ? " hit" : ""}" data-node="${i}"${ruleTip}>
          <span class="in-node-name">${h(nodeName(e))}</span>${e.subtree_triangles ? `<em>${h(fmtNum(e.subtree_triangles))}</em>` : ""}</button>`;
      if (!kids.length) return `<li>${label}</li>`;
      return `<li><details open><summary>${label}</summary><ul>${kids.map((c) => item(c, depth + 1)).join("")}</ul></details></li>`;
    };
    const out = sm.roots.map((r) => item(r, 0)).join("");
    return out ? `<ul class="in-tree" id="in-tree">${out}</ul>` : `<p class="hint in-cls-none" id="in-tree">${h(tr("xs.none"))}</p>`;
  }

  function pathOf(i) {
    const out = [];
    let e = nodeEntry(i);
    while (e && out.length < 64) { out.unshift(nodeName(e)); e = e.parent == null ? null : nodeEntry(e.parent); }
    return out.join(" › ");
  }

  function renderDetail() {
    const box = $("in-detail-body");
    renderRTabs();
    if (!st.model) { box.innerHTML = ""; view.classList.add("has-detail"); placeTree(); return; }
    view.classList.add("has-detail");
    const sm = st.model.summary, c = sm.counts || {};
    const facts = [
      [tr("in.f.file"), h(st.model.name)], [tr("in.f.size"), h(fmtBytes(st.model.size))],
      V.bbox ? [tr("in.f.dims"), h([0, 1, 2].map((k) => fmtLen(V.bbox[1][k] - V.bbox[0][k])).join(" × "))]
        : sm.size ? [tr("in.f.dims"), h(sm.size.map(fmtLen).join(" × "))] : null,
      [tr("in.f.nodes"), h(fmtNum(c.nodes))], [tr("in.f.meshes"), h(fmtNum(c.meshes))],
      [tr("in.f.tris"), h(fmtNum(c.triangles))], [tr("in.f.mats"), h(fmtNum(c.materials))],
      sm.generator ? [tr("in.f.gen"), h(sm.generator)] : null,
      seeProjectInfo() ? [tr("in.f.seeinfo"), h(tr("in.f.seeinfo.v", { f: seeProjectInfo().fns.join(", ") || "—", l: seeProjectInfo().locs.join(", ") || "—", n: seeProjectInfo().parts }))] : null,
      (sm.animations || []).length ? [tr("in.f.anims"), h(fmtNum(sm.animations.length))] : null,
    ].filter(Boolean);
    const warns = [];
    if (sm.unsupported && sm.unsupported.length) warns.push(tr("in.unsupported", { what: sm.unsupported.join(", ") }));
    if (c.textures) warns.push(tr("in.textures"));
    const pid = st.model.project_id;
    const opt = (v, l) => `<option value="${h(v)}"${v === (pid || "") ? " selected" : ""}>${h(l)}</option>`;
    const gone = pid && !st.projects.some((p) => p.id === pid) ? opt(pid, `${st.model.project_title || pid} (${tr("in.archived")})`) : "";
    // a model whose file is in EtapX Manage: its project is set there (read only here); a model without a project
    // (imported before) may be associated with an installation engineering project -- its file then moves there
    const pp = pid && st.projects.find((p) => p.id === pid);
    const notInst = pp && !isInstallation(pp) ? opt(pid, `${pp.title || pid} (${tr("in.proj.notInst")})`) : "";
    const managed = !!st.model.managed;
    const assoc = `<div class="in-assoc"><label><span>${h(tr("in.f.project"))}</span><select id="in-model-project"${managed ? ` disabled title="${h(tr("in.managed"))}"` : ""}>${opt("", tr("in.proj.unset"))}${projGroups(pid || "")}${notInst}${gone}</select></label>
        ${managed ? `<small class="in-managed">${h(tr("in.managed"))}</small>` : ""}
        ${pid && !st.model.project_archived && isDesignProject(pid) ? `<button type="button" class="in-open-design" id="in-open-design">${h(tr("in.openDesign"))}</button>`
          : pid && !st.model.project_archived ? `<span class="in-proj-kind">${h(tr("in.grp.manage.one"))}</span>` : ""}</div>`;
    const fr = V.frame, fsel = (key, opts) => !fr ? "" : `<label><span>${h(tr(`in.fr.${key}`))}</span><select id="in-fr-${key}">
        <option value="auto"${fr.forced[key] ? "" : " selected"}>${h(tr("in.fr.auto", { v: tr(`in.fr.${key}.${fr.auto[key]}`) }))}</option>
        ${opts.map((o) => `<option value="${o}"${fr.forced[key] === o ? " selected" : ""}>${h(tr(`in.fr.${key}.${o}`))}</option>`).join("")}</select></label>`;
    const frameUi = fr ? `<div class="in-assoc in-frame" title="${h(tr("in.fr.tip"))}">${fsel("up", ["y", "z"])}${fsel("unit", ["m", "cm", "mm", "in", "ft"])}</div>` : "";
    // the tree section rebuilt below replaces the one moved out to the left column / floating window: that one
    // goes first, else $("in-tree-search") & co. (same ids, earlier in the page) would find the old elements
    for (const host of [$("in-tree-left"), $("in-tree-float")]) if (host) host.querySelectorAll(".in-tree-sec").forEach((x) => x.remove());
    box.innerHTML = `<section><h4>${h(tr("in.info"))}</h4>${assoc}${frameUi}<dl class="cat-facts">${facts.map(([k, v]) => `<dt>${h(k)}</dt><dd>${v}</dd>`).join("")}</dl>
        ${warns.map((w) => `<div class="cat-msg warn">${h(w)}</div>`).join("")}
        <p class="in-ai-note">${h(tr("in.ai.note"))}</p>${identHtml()}</section>
      <section class="in-views-sec" id="in-views-sec"></section>
      <section class="in-tree-sec"><h4 class="in-tree-h"><span>${h(tr("in.tree"))}</span><span class="in-tdock-btns">
          <button type="button" data-tdock="left" title="${h(tr("in.tdock.left"))}"${tdMode() === "left" ? ' class="on"' : ""}>⇤</button>
          <button type="button" data-tdock="right" title="${h(tr("in.tdock.right"))}"${tdMode() === "right" ? ' class="on"' : ""}>⇥</button>
          <button type="button" data-tdock="float" title="${h(tr("in.tdock.float"))}"${tdMode() === "float" ? ' class="on"' : ""}>⧉</button></span></h4>
        <input type="text" class="palette-search" id="in-tree-search" placeholder="${h(tr("in.tree.search"))}" value="${h(st.filter)}" title="${h(tr("in.loc.enter"))}">
        ${facetHtml()}
        <div class="in-tree-opts"><label class="in-zoomsel" title="${h(tr("in.loc.zoom.tip"))}"><input type="checkbox" id="in-zoomsel"${zoomOnPick ? " checked" : ""}><span>🎯 ${h(tr("in.loc.zoom"))}</span></label>
          <button type="button" class="in-mini" id="in-showall" hidden></button></div>
        ${explorerHtml()}</section>
      <section id="in-sel">${selHtml()}</section>`;
    box.querySelectorAll("[data-ident]").forEach((b) => { b.onclick = () => runIdentify(b.dataset.ident); });
    box.querySelectorAll("[data-ident-reset]").forEach((b) => { b.onclick = () => resetModel(); });
    box.querySelectorAll("[data-node]").forEach((b) => {
      // a row clicked: that object alone -- a terminal of the strip selected is no longer lost in its strip (user report 2026-11-30)
      b.onclick = (ev) => { ev.preventDefault(); const n = Number(b.dataset.node); st.group = null; select(n, true); locate(n, zoomOnPick); };
      b.ondblclick = (ev) => { ev.preventDefault(); frameNode(Number(b.dataset.node)); };
    });
    box.querySelectorAll("[data-strip]").forEach((b) => {
      b.onclick = (ev) => { ev.preventDefault(); showStrip(b.dataset.strip, b.dataset.gk); const d = b.closest("details"); if (d) d.open = true; };
      b.ondblclick = (ev) => { ev.preventDefault(); frameGroup(GROUPS[b.dataset.gk || "strip"].of().ded.get(b.dataset.strip) || []); };
    });
    renderViews();
    $("in-model-project").onchange = (ev) => associate(ev.target.value || null);
    if ($("in-fr-up")) $("in-fr-up").onchange = (ev) => setFrame("up", ev.target.value);
    if ($("in-fr-unit")) $("in-fr-unit").onchange = (ev) => setFrame("unit", ev.target.value);
    if ($("in-open-design")) $("in-open-design").onclick = () => { if (window.electraSetModule) window.electraSetModule("design"); };
    box.querySelectorAll("[data-eye]").forEach((b) => {
      b.onclick = (ev) => { ev.preventDefault(); ev.stopPropagation(); const i = Number(b.dataset.eye); setHidden(i, !hiddenSet().has(i)); };
    });
    $("in-showall").onclick = () => showAll();
    wireFacets(box);
    paintTreeHidden(); renderLook();
    $("in-zoomsel").onchange = (ev) => { zoomOnPick = ev.target.checked; try { localStorage.setItem(ZOOMSEL_KEY, zoomOnPick ? "1" : "0"); } catch (e) { /* session */ } };
    const inp = $("in-tree-search");
    inp.onkeydown = (ev) => {  // Enter: the first object whose name matches -- selected, zoomed on, blinking
      if (ev.key !== "Enter") return;
      ev.preventDefault();
      const b = view.querySelector(".in-tree .in-node.hit") || view.querySelector(".in-tree .in-node");
      if (!b) return;
      if (b.dataset.strip) { showStrip(b.dataset.strip, b.dataset.gk); return; }
      const n = Number(b.dataset.node);
      select(n, false); locate(n, true);
    };
    inp.oninput = () => {
      st.filter = inp.value;
      const pos = inp.selectionStart;
      renderDetail();
      const again = $("in-tree-search");
      again.focus(); again.setSelectionRange(pos, pos);
    };
    placeTree();
  }

  // ---- the object tree: docked on the left (below the models), in the Model inspector, or in its own window
  // (moved by its title, resized by its corner); its place and the window's are remembered by the browser
  const TDOCK_KEY = "electra.insight.treedock";
  var treeDock = { mode: "left", x: null, y: null, w: 340, h: 460 };
  try { Object.assign(treeDock, JSON.parse(localStorage.getItem(TDOCK_KEY) || "{}") || {}); } catch (e) { /* default */ }
  // left: a column of its own on the left (user request 2026-12-06 -- the old left bar, under the models, is gone)
  if (!["left", "right", "float"].includes(treeDock.mode)) treeDock.mode = "right";
  const saveTreeDock = () => { try { localStorage.setItem(TDOCK_KEY, JSON.stringify(treeDock)); } catch (e) { /* session */ } };
  function tdMode() { return (treeDock && treeDock.mode) || "right"; }  // (the tree may render before this part of the module ran)
  function placeTree() {
    const body = $("in-detail-body"), left = $("in-leftcol"), fl = $("in-tree-float");
    if (!body || !left || !fl || !treeDock) return;
    let sec = body.querySelector(":scope > .in-tree-sec");
    const mode = treeDock.mode;
    // a tree already moved out and not rebuilt (no model): the hosts are emptied
    if (!sec && !st.model) { left.innerHTML = ""; fl.innerHTML = ""; left.hidden = true; fl.hidden = true; view.classList.remove("tree-out", "tree-col"); return; }
    if (!sec) sec = left.querySelector(".in-tree-sec") || fl.querySelector(".in-tree-sec");
    if (!sec) return;
    const host = mode === "left" ? left : mode === "float" ? fl : null;
    for (const hh of [left, fl]) if (hh !== host) { for (const c of [...hh.children]) if (c !== sec) c.remove(); }
    if (host) {
      for (const c of [...host.children]) if (c !== sec) c.remove();
      if (sec.parentNode !== host) host.appendChild(sec);
    } else if (sec.parentNode !== body) {
      const at = $("in-sel");
      body.insertBefore(sec, at && at.parentNode === body ? at : null);
    }
    left.hidden = mode !== "left"; fl.hidden = mode !== "float";
    view.classList.toggle("tree-out", mode !== "right");
    view.classList.toggle("tree-col", mode === "left");
    sec.querySelectorAll("[data-tdock]").forEach((b) => b.classList.toggle("on", b.dataset.tdock === mode));
    if (mode === "float") {
      const vr = view.getBoundingClientRect();
      treeDock.w = Math.max(240, Math.min(treeDock.w || 340, vr.width - 20));
      treeDock.h = Math.max(200, Math.min(treeDock.h || 460, vr.height - 20));
      if (treeDock.x == null) { treeDock.x = Math.max(10, vr.width - treeDock.w - 380); treeDock.y = 60; }
      treeDock.x = Math.max(0, Math.min(treeDock.x, vr.width - 80)); treeDock.y = Math.max(0, Math.min(treeDock.y, vr.height - 40));
      Object.assign(fl.style, { left: `${treeDock.x}px`, top: `${treeDock.y}px`, width: `${treeDock.w}px`, height: `${treeDock.h}px` });
    }
  }
  function setTreeDock(mode) {
    treeDock.mode = mode;
    saveTreeDock();
    placeTree();
  }
  view.addEventListener("click", (ev) => {
    const b = ev.target.closest && ev.target.closest("[data-tdock]");
    if (!b) return;
    ev.preventDefault(); ev.stopPropagation();
    setTreeDock(b.dataset.tdock);
  });

  // ---- resizable columns: drag the border of the left column (models, tree) or of the inspector;
  // double-click: back to the default width; the widths are remembered by this browser ---------------------
  (function wireColumns() {
    const KEY = "electra.insight.cols", DEF = { l: 250, r: 340 };
    let w = Object.assign({}, DEF);
    try { Object.assign(w, JSON.parse(localStorage.getItem(KEY) || "{}") || {}); } catch (e) { /* defaults */ }
    const clamp = (k, v) => {
      const vw = view.getBoundingClientRect().width || window.innerWidth;
      const other = k === "l" ? (view.classList.contains("has-detail") ? w.r : 0) : w.l;
      return Math.round(Math.max(k === "l" ? 180 : 260, Math.min(v, vw - other - 320, k === "l" ? 640 : 760)));
    };
    const apply = () => { view.style.setProperty("--in-lw", `${w.l}px`); view.style.setProperty("--in-rw", `${w.r}px`); };
    const save = () => { try { localStorage.setItem(KEY, JSON.stringify(w)); } catch (e) { /* session */ } };
    apply();
    view.querySelectorAll(".in-colsplit").forEach((sp) => {
      const k = sp.dataset.col;
      sp.title = tr("in.col.tip");
      sp.addEventListener("pointerdown", (e) => {
        if (e.button !== 0) return;
        e.preventDefault();
        const x0 = e.clientX, v0 = w[k];
        sp.classList.add("drag"); document.body.classList.add("in-col-resizing");
        sp.setPointerCapture(e.pointerId);
        const move = (ev) => { w[k] = clamp(k, k === "l" ? v0 + ev.clientX - x0 : v0 - (ev.clientX - x0)); apply(); };
        const up = () => {
          sp.classList.remove("drag"); document.body.classList.remove("in-col-resizing");
          sp.removeEventListener("pointermove", move); sp.removeEventListener("pointerup", up); sp.removeEventListener("pointercancel", up);
          save(); if (typeof placeTree === "function") placeTree();
        };
        sp.addEventListener("pointermove", move); sp.addEventListener("pointerup", up); sp.addEventListener("pointercancel", up);
      });
      sp.addEventListener("dblclick", () => { w[k] = DEF[k]; apply(); save(); });
    });
  })();
  (function wireTreeFloat() {
    // drag the TREE header (as the explorers of EtapX Schematic, dock.js): a docked tree detaches once the
    // pointer has moved; a floating tree dropped on the left column or on the inspector docks there
    // (the zone under the pointer is outlined while dragging). Document listeners: moving the section
    // to another host drops a pointer capture
    const fl = $("in-tree-float");
    let drag = null;
    const zoneAt = (x, y) => {
      const vr = view.getBoundingClientRect();
      if (x >= vr.left && x <= vr.left + 60 && y >= vr.top && y <= vr.bottom) return "left";
      for (const [mode, el] of [["right", $("in-detail")]]) {
        if (!el || el.hidden) continue;
        const r = el.getBoundingClientRect();
        if (x >= r.left && x <= r.right && y >= r.top && y <= r.bottom) return mode;
      }
      return null;
    };
    const hint = (mode) => {
      const R = $("in-detail");
      view.classList.toggle("drop-left", mode === "left");
      if (R) R.classList.toggle("drop-hint", mode === "right");
    };
    view.addEventListener("pointerdown", (e) => {
      const hd = e.target.closest && e.target.closest(".in-tree-h");
      if (!hd || e.button !== 0 || e.target.closest("button")) return;
      drag = { x: e.clientX, y: e.clientY, ox: treeDock.x, oy: treeDock.y, floating: tdMode() === "float", moved: false, zone: null };
      e.preventDefault();
    });
    document.addEventListener("pointermove", (e) => {
      if (!drag) return;
      const dx = e.clientX - drag.x, dy = e.clientY - drag.y;
      if (!drag.moved && Math.hypot(dx, dy) < 6) return;
      drag.moved = true;
      const vr = view.getBoundingClientRect();
      if (!drag.floating) {  // detach: the header follows the pointer
        drag.floating = true;
        treeDock.mode = "float";
        drag.ox = e.clientX - vr.left - 60; drag.oy = e.clientY - vr.top - 12; drag.x = e.clientX; drag.y = e.clientY;
        treeDock.x = drag.ox; treeDock.y = drag.oy;
        placeTree();
      }
      treeDock.x = drag.ox + e.clientX - drag.x; treeDock.y = drag.oy + e.clientY - drag.y;
      fl.style.left = `${treeDock.x}px`; fl.style.top = `${treeDock.y}px`;
      // the floating window itself is under the pointer: look at the zones by their boxes only
      drag.zone = zoneAt(e.clientX, e.clientY);
      hint(drag.zone);
      document.body.classList.add("in-tree-dragging");
    });
    const end = () => {
      if (!drag) return;
      const d = drag;
      drag = null;
      hint(null);
      document.body.classList.remove("in-tree-dragging");
      if (!d.moved) return;
      // the click that ends a drag does not fold the TREE chapter
      const eat = (ev) => { ev.stopPropagation(); ev.preventDefault(); };
      document.addEventListener("click", eat, { capture: true, once: true });
      setTimeout(() => document.removeEventListener("click", eat, { capture: true }), 0);
      if (d.zone) {
        if (d.zone === "right" && st.rtab !== "info") setRTab("info");
        setTreeDock(d.zone);
      } else { placeTree(); saveTreeDock(); }
    };
    document.addEventListener("pointerup", end);
    document.addEventListener("pointercancel", end);
    fl.addEventListener("dblclick", (e) => { if (e.target.closest(".in-tree-h") && !e.target.closest("button")) setTreeDock("left"); });
    if (window.ResizeObserver) new ResizeObserver(() => {
      if (fl.hidden || treeDock.mode !== "float") return;
      const w = fl.offsetWidth, hh = fl.offsetHeight;
      if (w && hh && (Math.abs(w - treeDock.w) > 2 || Math.abs(hh - treeDock.h) > 2)) { treeDock.w = w; treeDock.h = hh; saveTreeDock(); }
    }).observe(fl);
  })();

  function selHtml() {
    const sm = st.model.summary;
    let sel = `<p class="hint">${h(tr("in.sel.none"))}</p>`;
    const e = st.selected != null ? nodeEntry(st.selected) : null;
    if (e) {
      const bb = xfBox(e.subtree_bbox || e.bbox);
      const mats = (e.materials || []).map((mi) => (sm.materials[mi] && sm.materials[mi].name) || `#${mi}`);
      const sf = [
        [tr("in.f.path"), h(pathOf(e.index))],
        bb ? [tr("in.f.dims"), h([0, 1, 2].map((k) => fmtLen(bb[1][k] - bb[0][k])).join(" × "))] : null,
        bb ? [tr("in.f.pos"), h([0, 1, 2].map((k) => ((bb[0][k] + bb[1][k]) / 2).toFixed(2)).join(" ; "))] : null,
        [tr("in.f.tris"), h(fmtNum(e.subtree_triangles))],
        mats.length ? [tr("in.f.mat"), h(mats.join(", "))] : null,
      ].filter(Boolean);
      const wi = wireInfo(e.index), wr = wi ? (V.ends && V.ends.node === e.index ? V.ends : endsOf(e.index)) : null;
      const mo = wi ? null : mountedOn(e.index), moE = mo ? nodeEntry(mo.node) : null;
      // "Mounted on": the calculation, or -- not computed, or wrong -- a value typed by hand, kept with the project and
      // winning over the rules of EtapX Model (user request 2026-11-16)
      const canHand = !wi && st.model && st.model.project_id;
      const hand = canHand ? (st.mountedManual || {})[`object:${e.index}`] : "";
      const editB = canHand ? ` <button type="button" class="cat-link in-mo-edit" data-mo-edit="${e.index}" title="${h(tr("in.mount.edit"))}">✎</button>` : "";
      const mmTxt = (v) => `${Math.round(v * 1000)} mm`;
      if (hand) {
        const he = (st.model.summary.nodes || []).find((x) => nodeName(x) === hand);
        sf.splice(1, 0, [tr("in.mount.on"), `<span id="in-mo-cell">${he ? `<button type="button" class="cat-link" data-pick-node="${he.index}">${h(hand)}</button>` : `<b>${h(hand)}</b>`} <small>(${h(tr("in.mount.manual"))})</small>${editB}</span>`]);
      } else if (moE) {
        sf.splice(1, 0, [tr("in.mount.on"), `<span id="in-mo-cell"><button type="button" class="cat-link" data-pick-node="${moE.index}">${h(nodeName(moE))}</button>${mo.gap > 0.002 ? ` <small>(${h(tr("in.mount.gap", { g: mmTxt(mo.gap) }))})</small>` : ""}${editB}</span>`],
          [tr("in.mount.face"), h(`${mmTxt(mo.face[0])} × ${mmTxt(mo.face[1])} ≈ ${(mo.face[0] * mo.face[1] * 1e4).toFixed(1)} cm²`)]);
      } else if (canHand) {
        sf.splice(1, 0, [tr("in.mount.on"), `<span id="in-mo-cell"><small class="hint">— ${h(tr("in.mount.none"))}</small>${editB}</span>`]);
      }
      // the wires connected to this object: leaving it (From) in green, arriving (To) in red (isolate / X-ray)
      const cn = wi ? null : (V.conn && st.selected === e.index ? V.conn : connOf(e.index, false));
      if (cn && (cn.from.length || cn.to.length)) {
        const lst = (a, cls) => a.slice(0, 40).map((i) => { const we = nodeEntry(i); return we ? `<button type="button" class="cat-link in-conn ${cls}" data-pick-node="${i}" title="${h(nodeName(we))}">${h(nodeName(we))}</button>` : ""; }).join("")
          + (a.length > 40 ? ` <small>+${a.length - 40}</small>` : "");
        sf.splice(1, 0, [tr("in.conn.lbl"), `<span class="in-conn-sum">${h(tr("in.conn.sum", { f: cn.from.length, t: cn.to.length }))}${cn.via === "geo" ? ` <small>(${h(tr("in.conn.geo"))})</small>` : ""}</span>
          ${V.look === "all" ? `<small class="in-conn-hint">${h(tr("in.conn.hint"))}</small>`
            : `<label class="in-conn-opt"><input type="checkbox" id="in-spread"${spreadOn ? " checked" : ""}> ${h(tr("in.conn.spread"))}${V.spread && V.spread.moved ? ` <small>(${h(tr("in.conn.spread.n", { n: V.spread.wires.length }))})</small>` : ""}</label>`}
          ${cn.from.length ? `<span class="in-conn-grp"><b class="in-conn-k from">▶ ${h(tr("in.conn.from"))}</b>${lst(cn.from, "from")}</span>` : ""}
          ${cn.to.length ? `<span class="in-conn-grp"><b class="in-conn-k to">◀ ${h(tr("in.conn.to"))}</b>${lst(cn.to, "to")}</span>` : ""}`]);
      }
      const en = st.enrich && st.enrich[e.index];
      if (wi) {
        // From / To: those of the synchronised raw data (the real terminals), else guessed from the geometry
        const tagOf = (k) => (en && en.kind === "wire" && (k ? en.to : en.from)) || (wr && wr.tags && wr.tags[k]) || (wr && wr.near[k] != null && nodeEntry(wr.near[k]) ? nodeName(nodeEntry(wr.near[k])) : "—");
        const wt = en ? "" : wireTagNo(e.name || nodeName(e));
        if (wt) sf.unshift([tr("in.w.tag"), `<b class="in-w-tag">${h(wt)}</b>`]);  // the wire's own tag first (the path stays the tree's)
        sf.splice(wt ? 2 : 1, 0, [tr("in.w.len"), `≈ ${h(fmtLen(wi.L))}`], [tr("in.w.sec"), h(wireSecText(wi))],
          [tr("in.w.from"), h(tagOf(0))], [tr("in.w.to"), h(tagOf(1))]);
      }
      sel = `<h3 class="in-sel-name">${h(nodeName(e))}</h3>
        <div class="in-sel-tools"><span class="in-sg-l">${h(tr("in.sg.view"))}</span><div class="in-sg"><button type="button" class="in-mini" data-goto="locate" title="${h(tr("in.loc.btn.tip"))}">🎯 ${h(tr("in.loc.btn"))}</button>
          <button type="button" class="in-mini${V.ends && V.ends.node === st.selected ? " in-mini-act" : ""}" data-goto="ends" title="${h(tr("in.ends.btn.tip"))}">🔀 ${h(tr("in.ends.btn"))}</button></div>
        <span class="in-sg-l">${h(tr("in.sg.look"))}</span><div class="in-sg"><button type="button" class="in-mini${V.look === "isolate" ? " in-mini-act" : ""}" data-goto="isolate" title="${h(tr("in.look.isolate.tip"))}">◎ ${h(tr("in.look.isolate"))}</button>
          <button type="button" class="in-mini${V.look === "xray" ? " in-mini-act" : ""}" data-goto="xray" title="${h(tr("in.look.xray.tip"))}">🩻 ${h(tr("in.look.xray"))}</button>
          ${isHidden(st.selected) ? `<button type="button" class="in-mini in-mini-act" data-goto="hide" title="${h(tr("in.look.showsel.tip"))}">👁 ${h(tr("in.look.showsel"))}</button>`
            : `<button type="button" class="in-mini" data-goto="hide" title="${h(tr("in.look.hidesel.tip"))}">🙈 ${h(tr("in.look.hidesel"))}</button>`}</div>
          ${cn && (cn.from.length || cn.to.length) ? `<span class="in-sg-l">${h(tr("in.sg.wires"))}</span><div class="in-sg in-conn-show" title="${h(tr("in.conn.show.tip"))}">
            <label><input type="checkbox" data-conn-show="all"${connShow.from && connShow.to ? " checked" : ""}> ${h(tr("in.conn.all"))} <small>(${cn.from.length + cn.to.length})</small></label>
            <label class="from"><input type="checkbox" data-conn-show="from"${connShow.from ? " checked" : ""}> ▶ ${h(tr("in.conn.from"))} <small>(${cn.from.length})</small></label>
            <label class="to"><input type="checkbox" data-conn-show="to"${connShow.to ? " checked" : ""}> ◀ ${h(tr("in.conn.to"))} <small>(${cn.to.length})</small></label></div>` : ""}
          <span class="in-sg-l">${h(tr("in.sg.av"))}</span><div class="in-sg">${V.av && V.av.placedFor === st.selected ? `<button type="button" class="in-mini in-mini-act" data-goto="place" title="${h(tr("in.av.remove.tip"))}">✕ ${h(tr("in.av.remove.short"))}</button>`
            : `<button type="button" class="in-mini" data-goto="place">📍 ${h(tr("in.goto.place.short"))}</button>`}
          <button type="button" class="in-mini" data-goto="walk">🚶 ${h(tr("in.goto.walk.short"))}</button></div></div>
        <dl class="cat-facts">${sf.map(([k, v]) => `<dt>${h(k)}</dt><dd>${v}</dd>`).join("")}</dl>${modelHtml(e.index)}${syncedHtml(en)}${glbInfoHtml(e.index)}`;
    }
    return `<h4>${h(tr("in.sel"))}</h4>${stripSelHtml()}${sel}`;
  }
  const I18N_HAS = (k) => tr(k) !== k;
  // what the model (EtapX Model) says of the selected 3D object: its type, its function / location / support, the
  // objects related to it, its project of origin, its history -- the 3D view reads the model (user request 2026-12-11)
  let MDL = {};  // "<mock-up>:<index>" -> object of the model | null (not in it) | "…" (being read)
  window.addEventListener("electra:model-changed", () => { MDL = {}; });
  function modelHtml(i) {
    const pid = st.model && st.model.project_id;
    if (!pid) return "";
    const key = `${st.model.id}:${i}`, got = MDL[key];
    const box = (inner) => `<section class="in-synced in-mdl"><h5 title="${h(tr("in.mdl.tip"))}">${h(tr("in.mdl.title"))}</h5>${inner}</section>`;
    if (got === undefined) {
      MDL[key] = "…";
      // the node clicked, then its parents: a click on a piece (a mesh of the object) shows the object of the model
      const links = [];
      for (let e = nodeEntry(i), k = 0; e && k < 12; k++, e = e.parent != null && e.parent >= 0 ? nodeEntry(e.parent) : null) links.push(`m3d:${st.model.id}:${e.index}`);
      getJSON(`/model/projects/${encodeURIComponent(pid)}/objects?links=${encodeURIComponent(links.join(","))}`)
        .then((r) => { MDL[key] = r && r.ok && r.object ? { ...r.object, _via: r.link !== links[0] ? Number(String(r.link).split(":").pop()) : null } : null; }, () => { MDL[key] = null; })
        .then(() => { if (st.selected === i && $("in-sel") && st.model) $("in-sel").innerHTML = selHtml(); });
    }
    if (got === undefined || got === "…") return box(`<p class="hint">${h(tr("in.mdl.loading"))}</p>`);
    if (!got) return box(`<p class="hint">${h(tr("in.mdl.none"))}</p>`);
    const d = got.data || {}, rel = got.related || {};
    const kindLbl = (k) => (typeof catLabel === "function" ? catLabel(k) : I18N_HAS(`in.cat.${k}`) ? tr(`in.cat.${k}`) : k);
    const end = (id) => {
      const o = rel[id];
      if (!o) return h(id);
      const lbl = o.label + (o.name && o.name !== o.label ? ` · ${o.name}` : "");
      return o.mockup_id === st.model.id && /^\d+$/.test(String(o.node || ""))
        ? `<button type="button" class="cat-link" data-pick-node="${h(o.node)}">${h(lbl)}</button>` : `<b>${h(lbl)}</b>`;
    };
    const rows = [[tr("in.mdl.kind"), h(kindLbl(d.class || got.kind))]];
    if (got._via != null && nodeEntry(got._via)) {  // the object of the model is a parent of the piece clicked
      rows.unshift([tr("in.mdl.via"), `<button type="button" class="cat-link" data-pick-node="${got._via}">${h(nodeName(nodeEntry(got._via)))}</button>`]);
    }
    const by = {};
    for (const r of got.relations || []) {
      const out = r.source === got.id, k = (out ? "in.mdl.r." : "in.mdl.ri.") + r.kind;
      (by[k] = by[k] || []).push(end(out ? r.target : r.source) + (r.data && r.data.end ? ` <small>(${h(r.data.end)})</small>` : ""));
    }
    for (const [k, v] of Object.entries(by)) rows.push([I18N_HAS(k) ? tr(k) : k, v.slice(0, 30).join(" ") + (v.length > 30 ? ` <small>+${v.length - 30}</small>` : "")]);
    rows.push([tr("in.mdl.origin"), h(projTitle(got.origin_project_id) || got.origin_project_id)]);
    const hist = got.history || [];
    if (hist.length) rows.push([tr("in.mdl.hist"), h(tr("in.mdl.hist.n", { n: hist.length, d: new Date(hist[hist.length - 1].at * 1000).toLocaleString() }))]);
    return box(`<dl class="cat-facts">${rows.map(([k, v]) => `<dt>${h(k)}</dt><dd>${v}</dd>`).join("")}</dl>`);
  }
  // the data of the object given by a synchronised raw file (raw_sync.py: SEE 3D data .s3d)
  function syncedHtml(en) {
    if (!en || !(en.fields || []).length) return "";
    const lbl = (k) => (I18N_HAS(`in.sync.f.${k}`) ? tr(`in.sync.f.${k}`) : k);
    const fromModel = en.origin === "model" ? ` <span class="in-sync-origin" title="${h(tr("in.sync.origin.tip"))}">${h(tr("in.sync.origin"))}</span>` : "";
    return `<section class="in-synced"><h5>${h(tr("in.sync.data"))} <small title="${h(tr("in.sync.src.tip"))}">${h(en.source || (en.source_id === "model" ? tr("in.sync.src.model") : ""))}</small>${fromModel}</h5>
      <dl class="cat-facts">${en.fields.map(([k, v]) => `<dt>${h(lbl(k))}</dt><dd>${h(v)}</dd>`).join("")}</dl></section>`;
  }


  // ---- everything the GLB file says about the selected object (glTF JSON of the model): its node (transform,
  // extras = the custom properties of the CAD export, extensions), its mesh and primitives (attributes, vertices,
  // triangles), their materials (colour, metal / roughness, transparency, textures) -- read only ---------------------
  const GLB_OPEN_KEY = "electra.insight.glbinfo";
  let glbOpen = {};
  try { glbOpen = JSON.parse(localStorage.getItem(GLB_OPEN_KEY) || "{}") || {}; } catch (e) { glbOpen = {}; }
  function glbInfoHtml(i) {
    const doc = V.glbDoc, nd = doc && doc.nodes ? doc.nodes[i] : null;
    if (!nd) return "";
    const fmt = (v) => (typeof v === "number" ? (Number.isInteger(v) ? String(v) : String(+v.toFixed(6))) : String(v));
    const vec = (a) => `[${a.map(fmt).join(", ")}]`;
    // custom properties: flattened ("a.b.c"), arrays of plain values joined, at most 300 rows
    const flat = (obj, pre, out, d) => {
      if (obj == null || out.length >= 300) return out;
      if (typeof obj !== "object") { out.push([pre || "—", fmt(obj)]); return out; }
      if (Array.isArray(obj)) {
        if (obj.every((x) => x == null || typeof x !== "object")) { out.push([pre || "—", obj.map(fmt).join(", ")]); return out; }
        obj.forEach((x, k) => flat(x, `${pre}[${k}]`, out, d + 1));
        return out;
      }
      for (const [k, v] of Object.entries(obj)) {
        if (d >= 5) { out.push([pre ? `${pre}.${k}` : k, JSON.stringify(v).slice(0, 200)]); continue; }
        flat(v, pre ? `${pre}.${k}` : k, out, d + 1);
      }
      return out;
    };
    const rows = (list) => list.filter(Boolean).map(([k, v, raw]) => `<dt>${h(k)}</dt><dd${raw ? "" : ' class="in-glb-v"'}>${raw ? v : h(v)}</dd>`).join("");
    const props = (obj) => { const f = flat(obj, "", [], 0); return f.length ? `<dl class="cat-facts in-glb-x">${rows(f)}</dl>` : ""; };
    const ext = (obj) => (obj && Object.keys(obj).length ? [tr("in.glb.ext"), Object.keys(obj).join(", ")] : null);
    const sub = (key, title, inner) => (inner ? `<details class="in-glb-sub" data-glb="${key}"${glbOpen[key] ? " open" : ""}><summary>${h(title)}</summary>${inner}</details>` : "");
    // the node
    const tf = nd.matrix ? [[tr("in.glb.matrix"), vec(nd.matrix)]] : [
      nd.translation ? [tr("in.glb.t"), vec(nd.translation)] : null, nd.rotation ? [tr("in.glb.r"), vec(nd.rotation)] : null,
      nd.scale ? [tr("in.glb.s"), vec(nd.scale)] : null];
    const nodeRows = [[tr("in.glb.index"), String(i)], [tr("in.glb.name"), nd.name || "—"], ...tf,
      (nd.children || []).length ? [tr("in.glb.children"), String(nd.children.length)] : null,
      nd.camera != null ? [tr("in.glb.camera"), (doc.cameras && doc.cameras[nd.camera] && doc.cameras[nd.camera].name) || `#${nd.camera}`] : null,
      nd.skin != null ? [tr("in.glb.skin"), `#${nd.skin}`] : null, nd.weights ? [tr("in.glb.weights"), vec(nd.weights)] : null, ext(nd.extensions)];
    let html = sub("node", tr("in.glb.node"), `<dl class="cat-facts">${rows(nodeRows)}</dl>`);
    // the mesh, its primitives and their materials
    const mesh = nd.mesh != null && doc.meshes ? doc.meshes[nd.mesh] : null;
    if (mesh) {
      const acc = (k) => (doc.accessors && k != null ? doc.accessors[k] : null);
      const MODES = ["points", "lines", "line loop", "line strip", "triangles", "triangle strip", "triangle fan"];
      const prims = (mesh.primitives || []).map((pr, k) => {
        const pos = acc(pr.attributes && pr.attributes.POSITION), ix = acc(pr.indices), mode = pr.mode == null ? 4 : pr.mode;
        const tri = mode === 4 ? Math.floor((ix ? ix.count : pos ? pos.count : 0) / 3) : null;
        const attrs = Object.entries(pr.attributes || {}).map(([a, v]) => `${a}${acc(v) ? ` (${acc(v).type})` : ""}`).join(", ");
        const mat = pr.material != null && doc.materials ? doc.materials[pr.material] : null, pbr = (mat && mat.pbrMetallicRoughness) || {};
        const col = pbr.baseColorFactor, sw = col ? `<span class="in-glb-sw" style="background:rgba(${Math.round(col[0] * 255)},${Math.round(col[1] * 255)},${Math.round(col[2] * 255)},${col[3] == null ? 1 : col[3]})"></span>` : "";
        const tex = mat ? ["baseColorTexture", "metallicRoughnessTexture"].filter((t) => pbr[t]).concat(["normalTexture", "occlusionTexture", "emissiveTexture"].filter((t) => mat[t])) : [];
        const mrows = mat ? [[tr("in.glb.name"), mat.name || `#${pr.material}`], col ? [tr("in.glb.color"), `${sw} ${h(vec(col))}`, true] : null,
          [tr("in.glb.mr"), `${fmt(pbr.metallicFactor == null ? 1 : pbr.metallicFactor)} / ${fmt(pbr.roughnessFactor == null ? 1 : pbr.roughnessFactor)}`],
          mat.alphaMode && mat.alphaMode !== "OPAQUE" ? [tr("in.glb.alpha"), `${mat.alphaMode}${mat.alphaCutoff != null ? ` (${fmt(mat.alphaCutoff)})` : ""}`] : null,
          mat.doubleSided ? [tr("in.glb.double"), tr("in.glb.yes")] : null, mat.emissiveFactor && mat.emissiveFactor.some((x) => x) ? [tr("in.glb.emissive"), vec(mat.emissiveFactor)] : null,
          tex.length ? [tr("in.glb.tex"), tex.join(", ")] : null, ext(mat.extensions)] : [];
        const prow = [[tr("in.glb.mode"), MODES[mode] || String(mode)], [tr("in.glb.verts"), pos ? fmtNum(pos.count) : "—"],
          tri != null ? [tr("in.f.tris"), fmtNum(tri)] : null, [tr("in.glb.attrs"), attrs || "—"],
          (pr.targets || []).length ? [tr("in.glb.targets"), String(pr.targets.length)] : null, ext(pr.extensions),
          pos && pos.min && pos.max ? [tr("in.glb.bounds"), `${vec(pos.min)} → ${vec(pos.max)}`] : null];
        return `<div class="in-glb-prim"><b>${h(tr("in.glb.prim"))} ${k + 1}</b><dl class="cat-facts">${rows(prow)}</dl>
          ${mat ? `<b>${h(tr("in.glb.material"))}</b><dl class="cat-facts">${rows(mrows)}</dl>${props(mat.extras)}` : ""}${props(pr.extras)}</div>`;
      }).join("");
      const mrows = [[tr("in.glb.index"), String(nd.mesh)], [tr("in.glb.name"), mesh.name || "—"], [tr("in.glb.prims"), String((mesh.primitives || []).length)],
        mesh.weights ? [tr("in.glb.weights"), vec(mesh.weights)] : null, ext(mesh.extensions)];
      html += sub("mesh", tr("in.glb.mesh"), `<dl class="cat-facts">${rows(mrows)}</dl>${props(mesh.extras)}${prims}`);
    }
    // the custom properties of the object, shown first and open: the node's extras, then those of its mesh
    // (exporters put them on one or the other), else -- a group node -- those of its only child holding a mesh,
    // else the properties kept by the server in the model summary
    const own = flat(nd.extras, "", [], 0), seen = new Set(own.map(([k]) => k));
    const fromMesh = mesh ? flat(mesh.extras, "", [], 0).filter(([k]) => !seen.has(k)) : [];
    let list = own.map(([k, v]) => [k, v, "node"]).concat(fromMesh.map(([k, v]) => [k, v, "mesh"]));
    // the CAD exporters often put the properties on the PARENT node of the mesh node (the object, its geometry
    // below it: SEE Electrical, eHouse...): those of the nearest ancestor holding extras, for the keys not found yet
    let parentName = "";
    {
      const par = new Map();
      (doc.nodes || []).forEach((n2, k2) => (n2.children || []).forEach((c) => par.set(c, k2)));
      let a = par.get(i), depth = 0;
      while (a != null && depth < 8) {
        const an = doc.nodes[a];
        if (an && an.extras && typeof an.extras === "object" && Object.keys(an.extras).length) {
          const have = new Set(list.map(([k]) => k));
          const add = flat(an.extras, "", [], 0).filter(([k]) => !have.has(k));
          if (add.length) { list = list.concat(add.map(([k, v]) => [k, v, "parent"])); parentName = an.name || `#${a}`; }
          break;
        }
        a = par.get(a); depth++;
      }
    }
    if (!list.length && (nd.children || []).length) {
      const kids = nd.children.map((c) => doc.nodes[c]).filter((c) => c && (c.extras || (c.mesh != null && doc.meshes[c.mesh] && doc.meshes[c.mesh].extras)));
      if (kids.length === 1) {
        const c = kids[0], cm = c.mesh != null ? doc.meshes[c.mesh] : null, a = flat(c.extras, "", [], 0), sa = new Set(a.map(([k]) => k));
        list = a.concat(cm ? flat(cm.extras, "", [], 0).filter(([k]) => !sa.has(k)) : []).map(([k, v]) => [k, v, "child"]);
      }
    }
    if (!list.length) {
      const se = nodeEntry(i);
      if (se && se.props) list = Object.entries(se.props).map(([k, v]) => [k, String(v), "node"]);
    }
    const tagOf = (o) => (o === "mesh" ? ` <small class="in-glb-o">${h(tr("in.glb.o.mesh"))}</small>` : o === "child" ? ` <small class="in-glb-o">${h(tr("in.glb.o.child"))}</small>`
      : o === "parent" ? ` <small class="in-glb-o" title="${h(parentName)}">${h(tr("in.glb.o.parent"))}</small>` : "");
    const parentNote = parentName ? `<p class="hint in-glb-pnote">${h(tr("in.glb.o.pnote", { n: parentName }))}</p>` : "";
    const propsHtml = list.length ? `${parentNote}<dl class="cat-facts in-glb-x">${list.map(([k, v, o]) => `<dt>${h(k)}${tagOf(o)}</dt><dd class="in-glb-v">${h(v)}</dd>`).join("")}</dl>`
      : `<p class="hint">${h(tr("in.glb.noextras"))}</p>`;
    const propsOpen = glbOpen.extras !== false;  // open unless the person closed it
    return `<details class="in-glb in-glb-props" data-glb="extras"${propsOpen ? " open" : ""}><summary>${h(tr("in.glb.extras"))} (${list.length})</summary>${propsHtml}</details>
      <details class="in-glb" data-glb="all"${glbOpen.all ? " open" : ""}><summary>${h(tr("in.glb.title"))}</summary>${html}</details>`;
  }
  // the open / closed parts are remembered
  document.addEventListener("toggle", (e) => {
    const d = e.target;
    if (!d || !d.matches || !d.matches("#insight-view details[data-glb]")) return;
    glbOpen[d.dataset.glb] = d.open;
    try { localStorage.setItem(GLB_OPEN_KEY, JSON.stringify(glbOpen)); } catch (er) { /* session */ }
  }, true);
  // selection: only the highlighted row and the "selected object" section change (the tree is not
  // rebuilt, so a double-click on a row still reaches it)
  function select(i, fromTree) {
    if (st.group && !st.group.includes(i)) st.group = null;  // another object: the group shown is let go
    st.selected = i == null || !nodeEntry(i) ? null : i;
    // the from / to views open: another wire (or cable, tray) selected -> the views move to its ends
    if (V.ends && st.selected != null && st.selected !== V.ends.node && wireLike(st.selected)) openEnds(st.selected);
    V.selEnds = !V.ends && st.selected != null && wireLike(st.selected) ? endsOf(st.selected) : null;
    updateSelTex();
    const box = view;  // the tree rows, wherever the tree is
    if (!st.model || !$("in-sel")) { renderDetail(); return; }
    $("in-sel").innerHTML = selHtml();
    $("in-rtab-sel").classList.toggle("has-sel", st.selected != null);  // the tab shows a dot while an object is selected
    box.querySelectorAll(".in-node.on").forEach((b) => b.classList.remove("on"));
    if (st.selected != null) box.querySelectorAll(`.in-node[data-node="${st.selected}"]`).forEach((b) => b.classList.add("on"));
    if (st.group) for (const g of st.group) box.querySelectorAll(`.in-node[data-node="${g}"]`).forEach((b) => b.classList.add("on"));
    if (!st.group) st.stripSel = null;
    box.querySelectorAll(".in-node[data-strip]").forEach((b) => b.classList.toggle("on", !!st.group && b.dataset.strip === st.stripSel));
    // picked in the 3D view: its row shown in the explorer -- its branch opened, scrolled to (the object it belongs to
    // when the mesh clicked has no row of its own)
    if (!fromTree && st.selected != null && st.model) {
      let row = null;
      for (let i = st.selected, k = 0; i != null && i >= 0 && !row && k < 64; k++) {
        row = box.querySelector(`.in-tree .in-node[data-node="${i}"]`);
        if (!row) { const e = nodeEntry(i); i = e ? e.parent : null; }
      }
      if (row) {
        row.classList.add("on");
        for (let d = row.closest("details"); d; d = d.parentElement && d.parentElement.closest("details")) d.open = true;
        row.scrollIntoView({ block: "nearest" });
      }
    }
    if (!fromTree && st.selected != null) {
      const b = box.querySelector(`[data-node="${st.selected}"]`);
      if (b && b.scrollIntoView) b.scrollIntoView({ block: "nearest" });
    }
  }

  // ---- import: button, file input, drag and drop ----------------------------------------------
  // the 3D models are added in EtapX Manage (raw 3D data of an installation engineering project): no import here
  $("in-project").addEventListener("change", async (e) => {
    st.projectFilter = e.target.value || "all";
    await loadModels();
    renderSide();
    showOverview(false);
    // the project's model opened last, else the one open if it is the project's, else the newest -- or the empty stage
    const last = lastByProject()[st.projectFilter];
    const want = last && st.models.some((m) => m.id === last) ? last
      : st.models.some((m) => m.id === st.modelId) ? st.modelId : st.models.length ? st.models[0].id : null;
    if (want !== st.modelId || !st.model) await openModel(want);
  });
  // EtapX Manage opens the synchronisation of a project tree (its top-level project)
  window.electraRawSync = (pid) => openSync(pid);
  $("in-av-remove").addEventListener("click", () => removeAvatar());
  $("in-fit").addEventListener("click", () => fitAll());
  $("in-faces").addEventListener("click", (e) => { const b = e.target.closest("[data-face]"); if (b) viewFace(b.dataset.face); });
  $("in-grid").addEventListener("change", (e) => { V.showGrid = e.target.checked; redraw(); });

  // ---- entry point (called by the module switcher) ----------------------------------------
  // ---- overview: every model of the scope in its own zone, grouped by project (tree order) -------------
  const thumbs = new Map();  // model id + size -> data URL (or "" when it failed)
  let thumbQueue = Promise.resolve();
  function showOverview(on) {
    st.overview = !!on && st.models.length > 0;
    view.classList.toggle("overview", st.overview);
    renderSide();
    renderOverview();
    if (!st.overview) redraw();
  }
  function ovProjects() {  // the projects of the scope, parents first, with their depth
    const list = st.projects || [], byId = new Map(list.map((p) => [p.id, p])), out = [], seen = new Set();
    const kids = (id) => list.filter((p) => (p.parent_id || "") === id && p.id !== id);
    const walk = (p, d) => { if (seen.has(p.id)) return; seen.add(p.id); out.push({ p, d }); kids(p.id).forEach((c) => walk(c, d + 1)); };
    const f = st.projectFilter;
    if (byId.has(f)) walk(byId.get(f), 0);
    else list.filter((p) => !p.parent_id || !byId.has(p.parent_id)).forEach((p) => walk(p, 0));
    list.forEach((p) => walk(p, 0));
    return out;
  }
  function renderOverview() {
    const box = $("in-mosaic");
    box.hidden = !st.overview;
    if (!st.overview) { box.innerHTML = ""; return; }
    const f = st.projectFilter, scopeName = f === "all" ? tr("in.ov.all") : f === "none" ? tr("in.ov.none") : (projTitle(f) || f);
    // a tile: the model (opens it) and, over its image, a delete button (shown on hover / focus)
    const card = (m) => `<div class="in-ov-cell"><button type="button" class="in-ov-card${m.id === st.modelId ? " on" : ""}" data-ov="${h(m.id)}"
        title="${h(tr("in.ov.open", { p: m.project_id ? (projTitle(m.project_id) || m.project_id) : tr("in.ov.none") }))}">
        <span class="in-ov-img" data-thumb="${h(m.id)}"><em>${h(tr("in.ov.thumb"))}</em></span>
        <strong title="${h(m.name)}">${h(m.name).replace(/([_.\-])/g, "$1<wbr>")}</strong><small>${h(fmtBytes(m.size))} · ${h(fmtNum((m.counts || {}).triangles))} ${h(tr("in.f.tris").toLowerCase())}</small></button>
        <button type="button" class="in-ov-del" data-ov-del="${h(m.id)}" title="${h(tr("in.delete"))} — ${h(m.name)}" aria-label="${h(tr("in.delete"))} ${h(m.name)}">
          <svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3 4.5h10M6.5 4.5V3h3v1.5M4.5 4.5l.7 8.5h5.6l.7-8.5M7 7v4M9 7v4"/></svg></button></div>`;
    let html = "";
    const groups = [];
    for (const { p, d } of ovProjects()) {
      const ms = st.models.filter((m) => m.project_id === p.id);
      if (ms.length) groups.push({ title: p.title || p.id, d, ms, manage: p.type === "manage" });
    }
    const loose = st.models.filter((m) => !m.project_id || !(st.projects || []).some((p) => p.id === m.project_id));
    if (loose.length) groups.push({ title: tr("in.ov.none"), d: 0, ms: loose });
    html += `<header class="in-ov-head"><strong>${h(tr("in.ov.title", { p: scopeName }))}</strong><span>${h(tr("in.ov.n", { n: st.models.length }))}</span>
        ${st.modelId ? `<button type="button" class="in-ov-x" id="in-ov-close" title="${h(tr("in.ov.close"))}" aria-label="${h(tr("in.ov.close"))}">×</button>` : ""}</header>`;
    html += groups.map((g) => `<section class="in-ov-zone" style="--d:${g.d}"><h4>${g.d ? `<span class="in-ov-sub">${h(tr("in.ov.sub"))}</span>` : ""}${g.manage ? "○" : "▣"} ${h(g.title)}</h4>
        <div class="in-ov-grid">${g.ms.map(card).join("")}</div></section>`).join("");
    box.innerHTML = html;
    if ($("in-ov-close")) $("in-ov-close").onclick = () => showOverview(false);
    box.querySelectorAll("[data-ov]").forEach((b) => { b.onclick = () => pickFromOverview(b.dataset.ov); });
    box.querySelectorAll("[data-ov-del]").forEach((b) => { b.onclick = (ev) => { ev.stopPropagation(); deleteFromOverview(b.dataset.ovDel); }; });
    for (const m of st.models) {
      const key = `${m.id}:${m.size}`;
      if (thumbs.has(key)) { putThumb(m.id, thumbs.get(key)); continue; }
      thumbQueue = thumbQueue.then(() => (st.overview ? makeThumb(m).then((u) => { thumbs.set(key, u); putThumb(m.id, u); }) : null)).catch(() => {});
    }
  }
  // delete a model from its tile (confirmation first, as in the list); the overview stays open on what is left
  async function deleteFromOverview(id) {
    const m = st.models.find((x) => x.id === id);
    if (!m) return;
    const before = st.models.length;
    await deleteModel(m);
    if (st.models.length === before) return;  // cancelled
    for (const k of [...thumbs.keys()]) if (k.startsWith(`${id}:`)) thumbs.delete(k);
    if (st.models.length) showOverview(true); else showOverview(false);
  }
  function putThumb(id, url) {
    const el = $("in-mosaic").querySelector(`[data-thumb="${CSS.escape(id)}"]`);
    if (!el) return;
    el.innerHTML = url ? `<img alt="" src="${url}">` : `<em>${h(tr("in.ov.nothumb"))}</em>`;
  }
  // a model chosen in the overview: it opens, and its project becomes the active one (filter, assistant, annotations)
  async function pickFromOverview(id) {
    const m = st.models.find((x) => x.id === id);
    if (!m) return;
    showOverview(false);
    if (m.project_id && (st.projects || []).some((p) => p.id === m.project_id) && st.projectFilter !== m.project_id) {
      st.projectFilter = m.project_id;
      await loadModels();
      renderSide();
    }
    if (id !== st.modelId || !st.model) await openModel(id);
    if (typeof window.aiUseProject === "function" && window.aiHost === aiHostObj) { try { window.aiUseProject(m.project_id || null); } catch (e) { /* later */ } }
  }
  // a still image of a model, drawn once with the viewer's own program into an off-screen framebuffer
  async function makeThumb(m) {
    const gl = initGL();
    if (!gl) return "";
    try {
      const res = await fetch(`/insight/models/${m.id}/glb`);
      if (!res.ok) return "";
      const { doc, bin } = parseGlb(await res.arrayBuffer()), geo = buildScene(doc, bin);
      const forced = frameStore()[m.id] || {}, auto = detectFrame(geo, doc), T = frameMatrix({ up: forced.up || auto.up, unit: forced.unit || auto.unit });
      const P = geo.P, N = geo.N, n = geo.staticVerts, rot = T[9] !== 0;
      const lo = [Infinity, Infinity, Infinity], hi = [-Infinity, -Infinity, -Infinity];
      for (let k = 0; k < n * 3; k += 3) {
        const x = P[k], y = P[k + 1], z = P[k + 2];
        P[k] = T[0] * x; P[k + 1] = rot ? T[9] * z : T[5] * y; P[k + 2] = rot ? T[6] * y : T[10] * z;
        if (rot) { const ny = N[k + 1]; N[k + 1] = N[k + 2]; N[k + 2] = -ny; }
        for (let j = 0; j < 3; j++) { const v = P[k + j]; if (v < lo[j]) lo[j] = v; if (v > hi[j]) hi[j] = v; }
      }
      if (!isFinite(lo[0]) || !geo.staticCount) return "";
      const tw = 480, th = 300, bufs = [], vao = gl.createVertexArray();
      gl.bindVertexArray(vao);
      for (const [name, data, size] of [["aPos", P, 3], ["aNor", N, 3], ["aCol", geo.C, 3], ["aId", geo.I, 1]]) {
        const loc = gl.getAttribLocation(V.prog, name);
        if (loc < 0) continue;
        const b = gl.createBuffer(); bufs.push(b);
        gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW);
        gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, size, gl.FLOAT, false, 0, 0);
      }
      const ib = gl.createBuffer(); bufs.push(ib);
      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, ib); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, geo.X.subarray(0, geo.staticCount), gl.STATIC_DRAW);
      gl.bindVertexArray(null);
      const fb = gl.createFramebuffer(), rbC = gl.createRenderbuffer(), rbD = gl.createRenderbuffer();
      gl.bindRenderbuffer(gl.RENDERBUFFER, rbC); gl.renderbufferStorage(gl.RENDERBUFFER, gl.RGBA8, tw, th);
      gl.bindRenderbuffer(gl.RENDERBUFFER, rbD); gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT24, tw, th);
      gl.bindFramebuffer(gl.FRAMEBUFFER, fb);
      gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.RENDERBUFFER, rbC);
      gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, rbD);
      const c = [(lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, (lo[2] + hi[2]) / 2], r = Math.max(Math.hypot(hi[0] - lo[0], hi[1] - lo[1], hi[2] - lo[2]) / 2, 1e-3);
      const fov = 0.8, d = r / Math.sin(fov / 2) * 0.9, dir = dirOf(0.8, 0.5), eye = [c[0] + dir[0] * d, c[1] + dir[1] * d, c[2] + dir[2] * d];
      gl.viewport(0, 0, tw, th);
      gl.clearColor(0.93, 0.95, 0.98, 1);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      gl.enable(gl.DEPTH_TEST);
      gl.useProgram(V.prog);
      gl.uniformMatrix4fv(gl.getUniformLocation(V.prog, "uView"), false, M.lookAt(eye, c, [0, 1, 0]));
      gl.uniformMatrix4fv(gl.getUniformLocation(V.prog, "uProj"), false, M.perspective(fov, tw / th, d * 0.01, d + r * 4));
      gl.uniformMatrix4fv(gl.getUniformLocation(V.prog, "uModel"), false, IDENT4);
      gl.uniformMatrix3fv(gl.getUniformLocation(V.prog, "uNorm"), false, IDENT3);
      gl.uniform1i(gl.getUniformLocation(V.prog, "uPick"), 0);
      gl.uniform1i(gl.getUniformLocation(V.prog, "uNoSel"), 1);
      gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, V.selTex);
      gl.uniform1i(gl.getUniformLocation(V.prog, "uSel"), 0);
      gl.bindVertexArray(vao);
      gl.drawElements(gl.TRIANGLES, geo.staticCount, gl.UNSIGNED_INT, 0);
      gl.bindVertexArray(null);
      gl.uniform1i(gl.getUniformLocation(V.prog, "uNoSel"), 0);
      const px = new Uint8Array(tw * th * 4);
      gl.readPixels(0, 0, tw, th, gl.RGBA, gl.UNSIGNED_BYTE, px);
      gl.bindFramebuffer(gl.FRAMEBUFFER, null);
      gl.deleteFramebuffer(fb); gl.deleteRenderbuffer(rbC); gl.deleteRenderbuffer(rbD); gl.deleteVertexArray(vao);
      bufs.forEach((b) => gl.deleteBuffer(b));
      const cv = document.createElement("canvas");
      cv.width = tw; cv.height = th;
      const cx = cv.getContext("2d"), img = cx.createImageData(tw, th);
      for (let y = 0; y < th; y++) img.data.set(px.subarray((th - 1 - y) * tw * 4, (th - y) * tw * 4), y * tw * 4);  // GL rows start at the bottom
      cx.putImageData(img, 0, 0);
      kick();
      return cv.toDataURL("image/jpeg", 0.85);
    } catch (e) {
      return "";
    }
  }

  // ---- the model sheet: every chapter (Model, Viewpoints, Model cameras, Tree, Selection, Annotations) folds
  const FOLD_KEY = "electra.insight.folds";
  let folds = {};
  try { folds = JSON.parse(localStorage.getItem(FOLD_KEY) || "{}") || {}; } catch (e) { folds = {}; }
  function foldHeads(box) {
    const out = [];
    [...box.children].forEach((sec, si) => {
      if (sec.tagName !== "SECTION") return;
      const sk = sec.id || [...sec.classList].find((c) => c !== "in-sec-shut") || `s${si}`;  // (not the fold state class)
      let k = 0;
      [...sec.children].forEach((ch) => { if (ch.tagName === "H4") out.push([ch, `${sk}:${k++}`]); });
      sec.querySelectorAll(".an-sec > .an-sec-head").forEach((hd) => out.push([hd, "annotations"]));
    });
    return out;
  }
  function applyFolds() {
    const box = $("in-detail-body");
    if (!box) return;
    for (const [hd, key] of foldHeads(box)) {
      const shut = !!folds[key];
      if (!hd.classList.contains("in-fold")) { hd.classList.add("in-fold"); hd.title = tr("in.fold.tip"); }
      if (hd.dataset.fold !== key) hd.dataset.fold = key;
      if (hd.classList.contains("shut") !== shut) hd.classList.toggle("shut", shut);
      if (hd.getAttribute("aria-expanded") !== String(!shut)) hd.setAttribute("aria-expanded", String(!shut));
      for (let n = hd.nextElementSibling; n && n.tagName !== "H4"; n = n.nextElementSibling) {
        if (n.classList.contains("in-folded") !== shut) n.classList.toggle("in-folded", shut);
      }
    }
    // a folded chapter takes no room: the tree no longer stretches between its title and the selected object
    for (const sec of box.children) {
      const hs = [...sec.children].filter((c) => c.tagName === "H4");
      const shut = hs.length > 0 && hs.every((x) => x.classList.contains("shut"));
      if (sec.classList.contains("in-sec-shut") !== shut) sec.classList.toggle("in-sec-shut", shut);
    }
  }
  // the object tree with the keyboard: ↑ / ↓ go to the previous / next object shown (from the filter field too),
  // which is selected and located like with a click; the arrows then do not move the character / the visit
  view.addEventListener("keydown", (ev) => {
    if (ev.key !== "ArrowDown" && ev.key !== "ArrowUp") return;
    const t = ev.target, inSearch = t && t.id === "in-tree-search";
    if (!inSearch && !(t && t.closest && t.closest(".in-tree"))) return;
    const box = view;
    const rows = [...box.querySelectorAll(".in-tree .in-node")].filter((b) => b.offsetParent !== null);  // not in a folded branch
    if (!rows.length) return;
    ev.preventDefault(); ev.stopPropagation();
    const down = ev.key === "ArrowDown";
    let k = rows.findIndex((b) => b.classList.contains("on"));
    if (inSearch && k < 0) k = down ? 0 : rows.length - 1;
    else k = Math.max(0, Math.min(rows.length - 1, k + (down ? 1 : -1)));
    const b = rows[k], n = Number(b.dataset.node);
    if (b.dataset.strip) { if (!(st.group && st.stripSel === b.dataset.strip)) showStrip(b.dataset.strip, b.dataset.gk); }
    else if (n !== st.selected || st.group) { st.group = null; select(n, true); locate(n, zoomOnPick); }
    b.focus({ preventScroll: true });
    b.scrollIntoView({ block: "nearest" });
  });
  {
    const box = $("in-detail-body");
    if (box) {
      let pend = false;
      new MutationObserver(() => { if (pend) return; pend = true; queueMicrotask(() => { pend = false; applyFolds(); }); })
        .observe(box, { childList: true, subtree: true });
      box.addEventListener("click", (e) => {
        const hd = e.target.closest(".in-fold");
        if (!hd || !box.contains(hd) || e.target.closest("button, input, select, a, label")) return;
        const key = hd.dataset.fold;
        if (folds[key]) delete folds[key]; else folds[key] = 1;
        try { localStorage.setItem(FOLD_KEY, JSON.stringify(folds)); } catch (err) { /* this session only */ }
        applyFolds();
      });
    }
  }

  async function enter(designProjectId) {
    // EtapX Model shows an object of the model already open: no reloading of the projects / models nor rebuilding of
    // the panels -- the object is selected and framed at once (user report 2026-11-14: "several seconds, sometimes
    // nothing")
    if (st.showNext && st.model && st.showNext === st.modelId && !st.showProjectNext && !st.overview) {
      st.showNext = null;
      try { showRequested(); } catch (e) { console.error(e); }
      redraw();
      return;
    }
    renderSide(); renderStage();
    try { await enterIn(designProjectId); } catch (e) {
      console.error(e);
      renderSide(); renderStage();
      setStatus(tr("in.err.load", { msg: String((e && e.message) || e) }), true);
    }
  }
  async function enterIn(designProjectId) {
    await loadProjects();
    // coming from EtapX Schematic with another project open: show that project's models
    if (designProjectId && designProjectId !== st.lastDesignPid && st.projects.some((p) => p.id === designProjectId)) {
      st.projectFilter = designProjectId;
    }
    st.lastDesignPid = designProjectId || st.lastDesignPid;
    const forProject = st.showProjectNext && st.projects.some((p) => p.id === st.showProjectNext) ? st.showProjectNext : null;
    st.showProjectNext = null;
    if (forProject) st.projectFilter = forProject;
    await loadModels();
    if (st.overview) renderOverview();  // an overview left open: it shows the scope of now (project filter, new models)
    let want = st.modelId;
    if (forProject) {
      // opened from EtapX Manage: the project's models are listed; the one opened last for it is shown,
      // else the one already open if it is the project's, else the newest -- or none (ready to import)
      const last = lastByProject()[forProject];
      if (last && st.models.some((m) => m.id === last)) want = last;
      else if (!st.models.some((m) => m.id === want)) want = st.models.length ? st.models[0].id : null;
      if (!want && st.modelId) st.modelId = undefined;  // -> openModel(null) below: the empty stage, ready to import
    }
    if (st.showNext) {  // EtapX Model: the 3D scene of an installation / location
      want = st.showNext;
      st.showNext = null;
      if (!st.models.some((m) => m.id === want)) { st.projectFilter = "all"; await loadModels(want); }
    }
    if (!want && !forProject) {
      try { want = localStorage.getItem(MODEL_KEY) || null; } catch (e) { want = null; }
      // the last model opened, shown with its project: when the filter does not hold it (the filter
      // came from an older active project, or none), the filter follows the model
      const lm = want && (st.allModels || []).find((m) => m.id === want);
      if (lm && !st.models.some((m) => m.id === want) && (!designProjectId || !st.projects.some((p) => p.id === designProjectId))) {
        st.projectFilter = lm.project_id && st.projects.some((p) => p.id === lm.project_id) ? lm.project_id : "all";
        await loadModels(want);
      }
    }
    if (want && !st.models.some((m) => m.id === want)) want = null;
    if (!want && st.models.length) want = st.models[0].id;
    renderSide(); renderStage();
    if (want !== st.modelId || (want && !st.model)) await openModel(want || null);
    else { renderDetail(); redraw(); }
    showRequested();
  }
  // EtapX Model: the object of the scene that shows the installation / location / business object
  function showRequested() {
    const node = st.showNode, group = st.showGroup;
    st.showNode = null; st.showGroup = null;
    // as a pick in the list of 3DInsight (user request 2026-11-14): its row opened and shown in the tree, the object
    // zoomed on, blinking and ringed in the 3D view
    const reveal = (i) => {
      const b = view.querySelector(`.in-tree .in-node[data-node="${i}"]`);
      if (!b) return;
      // its ancestors opened (its own branch: as the person left it)
      const own = b.closest("summary") ? b.closest("summary").parentElement : null;
      for (let d = b.closest("details"); d; d = d.parentElement && d.parentElement.closest("details")) if (d !== own) d.open = true;
      if (b.scrollIntoView) b.scrollIntoView({ block: "center" });
    };
    if (group && group.length && st.model) {  // several objects at once (a terminal strip and its terminals)
      st.group = group.filter((i) => nodeEntry(i));
      st.stripSel = null;
      const first = st.group.includes(node) ? node : st.group[0];
      if (first != null) select(first, false);
      else st.group = null;
      if (st.group && st.group.length) {
        frameGroup(st.group);
        reveal(first);
        V.blink = { node: first, t0: performance.now(), until: performance.now() + LOCATE_MS + 500 };
        V.locMark = first;
        kick();
      }
    } else if (node != null && st.model && nodeEntry(node)) {
      st.group = null;
      select(node, false);
      reveal(node);
      locate(node, true);
    }
  }

  window.electraInsight = {
    // open this model the next time the module is entered (EtapX Model scenes)
    // (and select / frame the object `node` of it: a node index of the model summary)
    show: (id, node, group) => {
      st.showNext = id || null; st.showNode = Number.isInteger(node) ? node : null;
      // group: node indices shown and highlighted together (EtapX Model: the terminals of a terminal strip)
      st.showGroup = Array.isArray(group) ? group.filter((i) => Number.isInteger(i)) : null;
    },
    group: () => (st.group ? st.group.slice() : []),
    // open the module on a project's 3D models the next time it is entered (EtapX Manage: digital twin projects);
    // with no model yet, the list stays filtered on the project, so an import goes into it
    showProject: (pid) => { st.showProjectNext = pid || null; },
    // the From / To views open: their ends (tests, diagnostics) -- dirs: mean direction, ins: insertion (last stretch)
    flags: (ids) => ids.map((i) => (V.selData ? V.selData[i] : null)),
    spread: () => (V.spread ? { count: V.spread.count, moved: V.spread.moved, wires: V.spread.wires, maxd: V.spread.maxd, hcell: V.spread.hcell } : null),
    ends: () => (V.ends ? { pts: V.ends.pts, dirs: V.ends.dirs, ins: V.ends.ins, thick: V.ends.thick } : null),
    state: () => ({ projectFilter: st.projectFilter, projectId: st.model ? st.model.project_id : null, modelId: st.modelId, selected: st.selected, models: st.models.length, gl: !!V.gl, triangles: V.count / 3,
      cam: Object.assign({}, V.cam, { target: V.cam.target.slice() }), error: st.error }),
    pickAt, select: (i) => select(i, true), importFile, fitAll,
    // overlays (annotation pins): a hook per frame, the world centre of an object, the canvas, a redraw
    onFrame: (fn) => { if (typeof fn === "function" && !frameHooks.includes(fn)) frameHooks.push(fn); kick(); },
    nodeCenter: (i) => (st.model ? objectAnchor(i) : null),  // a point on the object (annotation pins)
    canvas: () => $("in-canvas"), redraw: () => kick(), frameNode: (i) => frameNode(i),
    model: () => (st.model ? { id: st.model.id, name: st.model.name, project_id: st.model.project_id || null } : null),
    nav: () => ({ mode: V.mode, eye: eyeOf(V.cam), yaw: V.cam.yaw, pitch: V.cam.pitch, moving: !!V.camAnim, touring: V.tour ? V.tour.i : null,
      views: views().length, anim: { count: ((V.scene && V.scene.anims) || []).length, sel: V.anim.sel, time: V.anim.time,
        playing: V.anim.playing, duration: animDuration() } }),
    setMode, setAnimTime, playAnim, addView, goView: (i) => goView(views()[i]), startTour, stopTour,
    cameras: () => (V.cams || []).map((c) => ({ name: c.name, ortho: c.ortho, fov: c.fov, yaw: c.yaw, pitch: c.pitch, target: c.target, dist: c.dist })),
    nodeWorld: (i) => (V.scene && V.scene.world[i] ? Array.from(V.scene.world[i]) : null),
    floorAt: (x, z) => floorAt(x, z),
    // character: state, placing it at a world point (x, z), walking it to a point, 1st / 3rd person
    avatar: () => (V.av ? { pos: V.av.pos.slice(), yaw: V.av.yaw, view: V.av.view, walking: !!V.av.goal, eyeH: V.eyeH, arm: V.av.arm,
      touch: V.av.touch ? V.av.touch.node : null, focus: V.av.focus ? V.av.focus.node : null } : null),
    trail: () => V.trail.map((t) => t.id),
    gotoText: (t, w) => gotoText(t, w), path: () => (V.av && V.av.path ? V.av.path.length : null),
    screen: () => (V.av && V.av.screen ? { kind: V.av.screen.kind, i: V.av.screen.i, n: V.av.screen.folios.length, ready: !!V.av.screen.ready, model: V.av.screen.modelId || null, c: V.av.screen.c } : null),
    showScreen: (k, node) => showScreen(k, node), screenHitAt: (x, y) => !!screenHitAt(x, y),
    aim: () => (V.av ? { on: !!V.av.aimMode, yaw: V.av.aimYaw, pitch: V.av.aimPitch, hit: V.av.aimHit, laser: V.showLaser } : null), openLinked: (node) => openLinked(node), goBack: () => goBack(),
    placeAvatar: (x, z, yaw) => {
      if (!V.geo) return null;
      V.av = { pos: [x, 0, z], yaw: yaw || 0, pitch: 0, pitch3: 0.3, dist3: 3.5, vy: 0, view: V.av ? V.av.view : "first", goal: null, stuck: 0,
        arm: 0, armT: 0, touch: null, focus: null, touchDirty: true };
      V.av.pos[1] = groundAt(x, V.bbox[1][1], z);
      enterAvatar(0);
      return V.av.pos.slice();
    },
    avatarWalkTo: (x, z) => { if (V.av) { V.av.goal = [x, V.av.pos[1], z]; V.av.stuck = 0; kick(); } },
    setAvatarView, startPlacing,
    frame: () => (V.frame ? { up: V.frame.up, unit: V.frame.unit, auto: V.frame.auto, bbox: V.bbox } : null),
  };
  if (window.electraRegisterModule) {
    window.electraRegisterModule({
      id: "insight", name: "EtapX 3DInsight", desc: "mod.insight.desc", tagline: "tbar.tagline.insight",
      viewId: "insight-view", icon: ICON, enter, leave: unmountAI,
      // back to EtapX Schematic: open the project associated with the model shown
      // only an EtapX Schematic project opens in the editor
      projectId: () => (st.model && st.model.project_id && !st.model.project_archived && isDesignProject(st.model.project_id) ? st.model.project_id : null),
    });
  }
  if (typeof onLanguageChange === "function") onLanguageChange(() => { if (!view.hidden) { renderSide(); renderStage(); renderDetail(); renderAnimBar(); } });

  (function injectStyles() {
    const css = document.createElement("style");
    css.textContent = `
body[data-module="insight"] #toolbar, body[data-module="insight"] > main { display: none; }
body[data-module="insight"] .prefs-menu .pref-row:has(#pref-toolbar),
body[data-module="insight"] .prefs-menu .pref-row:has(#pref-junction),
body[data-module="insight"] #dock-reset { display: none; }
#insight-view { flex: 1; min-height: 0; display: grid; grid-template-columns: minmax(0, 1fr) 0; background: var(--bg); position: relative; }
#insight-view.has-detail { grid-template-columns: minmax(0, 1fr) var(--in-rw, 340px); }
#insight-view .in-colsplit[data-col="l"] { display: none; }
#insight-view.tree-col { grid-template-columns: var(--in-lw, 250px) minmax(0, 1fr) 0; }
#insight-view.tree-col.has-detail { grid-template-columns: var(--in-lw, 250px) minmax(0, 1fr) var(--in-rw, 340px); }
#insight-view.tree-col .in-colsplit[data-col="l"] { display: block; }
#insight-view .in-leftcol { min-width: 0; min-height: 0; display: flex; flex-direction: column; padding: 10px 12px; border-right: 1px solid var(--line); background: var(--panel, #fff); overflow: hidden; }
#insight-view .in-leftcol[hidden] { display: none; }
#insight-view .in-leftcol .in-tree-sec { flex: 1 1 auto; min-height: 0; display: flex; flex-direction: column; margin: 0; }
#insight-view .in-leftcol .in-tree { flex: 1; min-height: 0; overflow: auto; }
#insight-view .in-leftcol .in-tree-h { margin: 0 0 6px; font-size: 12px; text-transform: uppercase; letter-spacing: .04em; color: var(--ink-soft); }
#insight-view.drop-left::before { content: ""; position: absolute; top: 0; bottom: 0; left: 0; width: 60px; z-index: 24; background: color-mix(in srgb, var(--accent) 18%, transparent); border-right: 2px solid var(--accent); pointer-events: none; }
/* the project block at the top of the "3D model" tab */
#insight-view .in-detail > .in-side { flex: none; display: flex; flex-direction: column; gap: 8px; padding: 12px 16px 10px; border-bottom: 1px solid var(--line); max-height: 40%; overflow: auto; }
#insight-view .in-detail > .in-side[hidden] { display: none; }
#insight-view .in-colsplit { position: absolute; top: 0; bottom: 0; width: 8px; margin-left: -4px; z-index: 30; cursor: col-resize; touch-action: none; }
#insight-view .in-colsplit::after { content: ""; position: absolute; top: 0; bottom: 0; left: 3px; width: 2px; background: transparent; transition: background .12s; }
#insight-view .in-colsplit:hover::after, #insight-view .in-colsplit.drag::after { background: var(--accent); }
#insight-view .in-colsplit[data-col="l"] { left: var(--in-lw, 250px); }
#insight-view .in-colsplit[data-col="r"] { right: var(--in-rw, 340px); margin-left: 0; margin-right: -4px; }
#insight-view:not(.has-detail) .in-colsplit[data-col="r"] { display: none; }
body.in-col-resizing, body.in-col-resizing * { cursor: col-resize !important; user-select: none !important; }
#insight-view[hidden] { display: none; }
:root[data-theme="etap"] #insight-view { background: transparent; }
#insight-view .in-side { gap: 10px; }
#insight-view .in-side .cat-head { margin: 0; }
#insight-view .in-h { margin: 0; font-size: 15px; }
#insight-view .in-import { display: inline-flex; align-items: center; justify-content: center; gap: 8px; }
#insight-view .in-import svg { width: 16px; height: 16px; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; }
#insight-view .in-proj-kind { font-size: 11.5px; color: #6b4fbb; }
#insight-view .in-proj-filter { display: flex; flex-direction: column; gap: 3px; font-size: 11px; color: var(--ink-soft); }
#insight-view .in-proj-filter select { width: 100%; }
#insight-view .in-proj-env { margin: -2px 0 0; font-size: 11px; color: var(--ink-soft); }
#insight-view .in-managed { display: block; margin-top: 4px; font-size: 11px; color: var(--ink-soft); }
/* synchronisation of the raw data */
#insight-view .in-sync-btn { padding: 6px 10px; border: 1px solid var(--accent); border-radius: 6px; background: var(--panel); color: var(--accent); font: inherit; font-size: 12.5px; font-weight: 600; cursor: pointer; text-align: left; }
#insight-view .in-sync-btn[hidden] { display: none; }
#insight-view .in-sync-btn:hover { background: var(--accent); color: #fff; }
dialog.in-sync { width: min(620px, 92vw); max-height: 86vh; overflow: auto; border: 1px solid var(--line); border-radius: 10px; padding: 18px 20px; background: var(--panel); color: var(--ink); }
dialog.in-sync::backdrop { background: rgba(15, 20, 30, .35); }
dialog.in-sync .in-sync-f h3 { margin: 0 0 6px; font-size: 16px; cursor: move; user-select: none; touch-action: none; }
dialog.in-sync .in-sync-f > label { display: flex; flex-direction: column; gap: 3px; margin: 10px 0; font-size: 12px; color: var(--ink-soft); }
dialog.in-sync .in-sync-f select { font: inherit; font-size: 13px; padding: 5px 6px; }
dialog.in-sync .in-sync-f fieldset { border: 1px solid var(--line); border-radius: 8px; margin: 10px 0; padding: 6px 10px 8px; font-size: 13px; }
dialog.in-sync .in-sync-f legend { font-size: 12px; color: var(--ink-soft); padding: 0 4px; }
dialog.in-sync .in-chk2 { display: flex; gap: 6px; align-items: center; margin: 4px 0; }
dialog.in-sync .in-sync-res { font-size: 13px; min-height: 8px; }
dialog.in-sync .in-sync-res ul { margin: 6px 0; padding-left: 18px; }
dialog.in-sync .in-sync-sample { font-size: 12px; max-height: 220px; overflow: auto; }
dialog.in-sync .in-sync-act { display: flex; gap: 8px; justify-content: flex-end; margin-top: 12px; }
dialog.in-sync .in-sync-act button { padding: 6px 14px; border: 1px solid var(--line); border-radius: 6px; background: var(--panel); color: var(--ink); font: inherit; font-size: 13px; cursor: pointer; }
dialog.in-sync .in-sync-act button.primary { background: var(--accent); border-color: var(--accent); color: #fff; }
dialog.in-sync .in-sync-act button:disabled { opacity: .5; cursor: default; }
dialog.in-sync .in-sync-list { list-style: none; padding: 0; margin: 6px 0 0; font-size: 13px; }
dialog.in-sync .in-sync-list li { display: flex; justify-content: space-between; align-items: center; gap: 8px; padding: 5px 0; border-top: 1px solid var(--line); }
dialog.in-sync .in-sync-list small { display: block; color: var(--ink-soft); }
#insight-view .in-synced { margin: 10px 0; padding: 8px 10px; border: 1px solid color-mix(in srgb, var(--accent) 35%, var(--line)); border-radius: 8px; background: color-mix(in srgb, var(--accent) 5%, transparent); }
#insight-view .in-synced h5 { margin: 0 0 4px; font-size: 12.5px; }
#insight-view .in-synced h5 small { font-weight: 400; color: var(--ink-soft); }
#insight-view .in-proj-env:empty { display: none; }
#insight-view .in-import-into { margin: -4px 0 0; font-size: 11px; color: var(--ink-soft); }
#insight-view .in-import-into:empty { display: none; }
#insight-view .in-model-open small.in-model-proj { color: var(--accent); }
#insight-view .in-assoc { display: flex; flex-wrap: wrap; align-items: flex-end; gap: 8px; margin: 0 0 10px; }
#insight-view .in-assoc label { display: flex; flex-direction: column; gap: 3px; flex: 1 1 160px; min-width: 0; font-size: 11px; color: var(--ink-soft); }
#insight-view .in-assoc select { width: 100%; }
#insight-view .in-frame label { flex: 1 1 120px; }
#insight-view .in-open-design { padding: 5px 10px; border: 1px solid var(--line); border-radius: 6px; background: var(--field); color: var(--ink); font: inherit; font-size: 12px; cursor: pointer; }
#insight-view .in-open-design:hover { background: var(--hover); }
#insight-view .in-status { margin: 0; font-size: 12px; color: var(--ink-soft); }
#insight-view .in-status:empty { display: none; }
#insight-view .in-status.err { color: var(--error, #c0392b); }
#insight-view .in-models { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 2px; }
#insight-view .in-model { display: flex; align-items: center; gap: 2px; border-radius: 6px; }
#insight-view .in-model:hover { background: var(--hover); }
#insight-view .in-model.on { background: var(--accent-soft); }
#insight-view .in-model-open { flex: 1; min-width: 0; display: flex; align-items: center; gap: 8px; padding: 7px 6px; border: none; background: none; color: var(--ink); text-align: left; cursor: pointer; font: inherit; }
#insight-view .in-model-open span { display: flex; flex-direction: column; min-width: 0; }
#insight-view .in-model-open strong { font-weight: 600; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
#insight-view .in-model-open small { color: var(--ink-soft); font-size: 11px; }
#insight-view .in-model-act { flex: none; width: 24px; height: 24px; border: none; border-radius: 4px; background: none; color: var(--ink-soft); cursor: pointer; opacity: 0; }
#insight-view .in-model:hover .in-model-act, #insight-view .in-model.on .in-model-act { opacity: 1; }
#insight-view .in-model-act:hover { background: var(--hover); color: var(--ink); }
#insight-view .in-stage { position: relative; min-width: 0; min-height: 0; overflow: hidden;
  background: radial-gradient(ellipse at 50% 30%, var(--panel, #fff), var(--bg, #eef1f5)); }
#insight-view #in-canvas { position: absolute; inset: 0; width: 100%; height: 100%; display: block; outline: none; touch-action: none; cursor: grab; }
#insight-view #in-canvas:active { cursor: grabbing; }
#insight-view:not(.has-model) .in-tools, #insight-view:not(.has-model) .in-help { display: none; }
/* standard views: a column of icons on the left of the view */
/* the standard views: a horizontal bar at the bottom right of the 3D view (user request 2026-11-30) */
#insight-view .in-faces { position: absolute; right: 10px; bottom: 34px; z-index: 4; display: flex; flex-direction: row; gap: 2px;
  padding: 3px; border: 1px solid var(--line); border-radius: 8px; background: var(--panel); box-shadow: 0 1px 3px rgba(0,0,0,.08); }
#insight-view:not(.has-model) .in-faces, #insight-view.overview .in-faces { display: none; }
#insight-view .in-faces button { width: 32px; height: 32px; display: inline-flex; align-items: center; justify-content: center; padding: 0;
  border: none; border-radius: 6px; background: transparent; color: var(--ink-soft); cursor: pointer; }
#insight-view .in-faces button:hover, #insight-view .in-faces button:focus-visible { background: var(--hover, rgba(0,0,0,.06)); color: var(--accent); outline: none; }
#insight-view .in-faces button[data-face="iso"] { margin-left: 4px; border-left: 1px solid var(--line); border-radius: 0 6px 6px 0; }
#insight-view .in-faces svg { width: 22px; height: 22px; stroke: currentColor; stroke-width: 1.3; stroke-linejoin: round; }
#insight-view .in-faces .f { fill: currentColor; fill-opacity: .4; stroke: none; }
#insight-view .in-faces .f.h { fill-opacity: .25; }
#insight-view .in-faces .f.t { fill-opacity: .2; } #insight-view .in-faces .f.r { fill-opacity: .6; }
/* the toolbar wraps on several rows instead of running off the left of the view (buttons hidden under the side panel) */
#insight-view .in-tools { position: absolute; top: 10px; right: 10px; left: 10px; display: flex; flex-wrap: wrap; justify-content: flex-end; gap: 6px; align-items: center; pointer-events: none; }
#insight-view .in-tools > * { pointer-events: auto; }
#insight-view .in-tools > button.in-back { order: -1; margin-right: auto; }
#insight-view .in-tools > button, #insight-view .in-chk { padding: 5px 10px; border: 1px solid var(--line); border-radius: 6px; background: var(--panel); color: var(--ink); font: inherit; font-size: 12px; cursor: pointer; }
#insight-view .in-chk { display: inline-flex; align-items: center; gap: 6px; }
#insight-view .in-seg { display: inline-flex; padding: 2px; gap: 2px; border: 1px solid var(--line); border-radius: 7px; background: var(--panel); }
#insight-view .in-seg button { padding: 4px 10px; border: none; border-radius: 5px; background: transparent; color: var(--ink-soft); font: inherit; font-size: 12px; font-weight: 600; cursor: pointer; }
#insight-view .in-seg button.on { background: var(--accent); color: #fff; }
#insight-view .in-speed[hidden] { display: none; }
#insight-view .in-speed select { font: inherit; font-size: 12px; border: none; background: transparent; color: var(--ink); }
#insight-view.walking #in-canvas { cursor: crosshair; }
#insight-view.placing #in-canvas { cursor: copy; }
#insight-view .in-seg button.placing { outline: 2px dashed var(--accent); outline-offset: -2px; background: var(--accent-soft); color: var(--ink); }
#insight-view #in-av-view[hidden] { display: none; }
#insight-view #in-av-view { white-space: nowrap; }
#insight-view #in-av-view.on { border-color: var(--accent); color: var(--accent); }
#insight-view .in-hint { position: absolute; bottom: 44px; left: 50%; transform: translateX(-50%); max-width: calc(100% - 24px); margin: 0; padding: 6px 12px;
  border: 1px solid var(--accent); border-radius: 8px; background: var(--panel); color: var(--ink); font-size: 12.5px; box-shadow: 0 4px 14px rgba(0,0,0,.12); pointer-events: none; }
#insight-view .in-hint[hidden] { display: none; }
#insight-view .in-touch { position: absolute; transform: translate(-50%, -100%); display: flex; flex-direction: column; gap: 2px; max-width: 280px; padding: 6px 10px;
  border: 1px solid var(--accent); border-radius: 8px; background: var(--panel); color: var(--ink); font-size: 12px; box-shadow: 0 4px 14px rgba(0,0,0,.18); cursor: pointer; }
#insight-view .in-touch[hidden] { display: none; }
#insight-view .in-touch strong { font-size: 13px; overflow-wrap: anywhere; }
#insight-view .in-touch small { color: var(--ink-soft); font-size: 10.5px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
#insight-view .in-touch-act { color: var(--accent); font-weight: 600; font-size: 11px; }
#insight-view .in-touch-act:hover { text-decoration: underline; }
#insight-view .in-touch.far { border-style: dashed; opacity: .92; }
#insight-view .in-scr-tag { position: absolute; transform: translate(-50%, -100%); display: flex; flex-direction: column; align-items: center; gap: 1px; max-width: 320px; padding: 4px 10px;
  border-radius: 6px; background: rgba(20, 32, 46, .88); color: #fff; font-size: 11.5px; pointer-events: none; text-align: center; }
#insight-view .in-scr-tag[hidden] { display: none !important; }
#insight-view .in-scr-tag span { color: #b8c4d2; font-size: 10.5px; }
#insight-view.over-screen #in-canvas { cursor: pointer; }
#insight-view.scene-mouse #in-canvas { cursor: grab; }
#insight-view.scene-mouse #in-canvas:active { cursor: grabbing; }
#insight-view .in-tags { position: absolute; inset: 0; pointer-events: none; overflow: hidden; }
#insight-view .in-tags[hidden] { display: none; }
#insight-view .in-tag { position: absolute; transform: translate(-50%, -100%); max-width: 160px; padding: 1px 6px; border-radius: 4px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;
  background: color-mix(in srgb, var(--panel) 82%, transparent); border: 1px solid color-mix(in srgb, #2673f2 55%, transparent); color: var(--ink); font-size: 10.5px; }
#insight-view #in-av-fov[hidden], #insight-view #in-av-aim[hidden], #insight-view #in-av-laser[hidden] { display: none; }
#insight-view #in-av-laser { white-space: nowrap; }
#insight-view .in-goto { display: inline-flex; align-items: center; gap: 3px; padding: 2px 4px 2px 8px; border: 1px solid var(--line); border-radius: 6px; background: var(--panel); font-size: 12px; }
#insight-view .in-goto input { width: 170px; border: none; background: transparent; color: var(--ink); font: inherit; font-size: 12px; outline: none; }
#insight-view .in-goto button { padding: 2px 6px; border: 1px solid transparent; border-radius: 5px; background: none; cursor: pointer; font-size: 13px; }
#insight-view .in-goto button:hover { border-color: var(--line); background: var(--hover); }
#insight-view:not(.has-model) .in-goto { display: none; }
#insight-view .in-sel-go { display: flex; gap: 6px; flex-wrap: wrap; margin: 0 0 8px; }
#insight-view .in-sel-tools { display: flex; flex-direction: column; gap: 3px; margin: 0 0 10px; padding: 8px;
  border: 1px solid var(--line); border-radius: 8px; background: color-mix(in srgb, var(--field) 60%, transparent); }
#insight-view .in-sg-l { font-size: 10px; font-weight: 600; letter-spacing: .05em; text-transform: uppercase; color: var(--ink-soft); }
#insight-view .in-sg-l:not(:first-child) { margin-top: 5px; }
#insight-view .in-sg { display: flex; min-width: 0; }
#insight-view .in-conn-show { gap: 4px; flex-wrap: wrap; }
#insight-view .in-conn-show > label { flex: 1 1 0; display: flex; align-items: center; justify-content: center; gap: 4px; padding: 4px 6px;
  border: 1px solid var(--line); border-radius: 6px; font-size: 12px; cursor: pointer; white-space: nowrap; }
#insight-view .in-conn-show > label.from { color: #2e7d32; }
#insight-view .in-conn-show > label.to { color: #c62828; }
#insight-view .in-sg > .in-mini { flex: 1 1 0; min-width: 0; text-align: center; border-radius: 0; margin-left: -1px; padding: 4px 6px;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
#insight-view .in-sg > .in-mini:first-child { border-radius: 6px 0 0 6px; margin-left: 0; }
#insight-view .in-sg > .in-mini:last-child { border-radius: 0 6px 6px 0; }
#insight-view .in-sg > .in-mini:only-child { border-radius: 6px; }
#insight-view .in-sg > .in-mini.in-mini-act { position: relative; z-index: 1; }
#insight-view #in-av-laser.on { background: #d32f2f; border-color: #d32f2f; color: #fff; }
#insight-view #in-av-aim { white-space: nowrap; }
#insight-view #in-av-aim.on { background: #d32f2f; border-color: #d32f2f; color: #fff; }
#insight-view .in-hint.aim { border-color: #d32f2f; }
#insight-view.aiming #in-canvas { cursor: crosshair; }
#insight-view #in-av-fov { white-space: nowrap; }
#insight-view #in-av-fov.on { border-color: var(--accent); color: var(--accent); }
#insight-view .in-tools > button.in-back { max-width: 220px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; border-color: var(--accent); color: var(--accent); font-weight: 600; }
#insight-view .in-tools > button.in-back[hidden] { display: none; }
.in-link-box { width: min(520px, 92vw); max-height: 80vh; display: flex; flex-direction: column; border-radius: 10px; overflow: hidden; background: var(--panel, #fff); color: var(--ink, #123); box-shadow: 0 20px 60px rgba(0,0,0,.35); }
.in-link-q { margin: 10px 10px 6px; padding: 6px 8px; border: 1px solid var(--line, #ccc); border-radius: 6px; background: var(--field, #fff); color: var(--ink, #123); font: inherit; }
.in-link-list { flex: 1; min-height: 80px; margin: 0; padding: 0 6px 6px; list-style: none; overflow: auto; }
.in-link-list button { width: 100%; display: flex; flex-direction: column; align-items: flex-start; gap: 1px; padding: 6px 8px; border: none; border-radius: 5px; background: none; color: var(--ink, #123); text-align: left; font: inherit; font-size: 12.5px; cursor: pointer; }
.in-link-list button:hover { background: var(--hover, #eef); }
.in-link-list button.on { background: var(--accent-soft, #dbe6ff); }
.in-link-list small { color: var(--ink-soft, #567); font-size: 11px; }
.in-link-list .hint { padding: 12px; color: var(--ink-soft, #567); font-size: 12px; }
.in-link-foot { display: flex; justify-content: flex-end; padding: 8px 10px; border-top: 1px solid var(--line, #ddd); }
.in-link-foot button { padding: 4px 10px; border: 1px solid var(--line, #ccc); border-radius: 6px; background: var(--field, #fff); color: var(--ink, #123); font: inherit; font-size: 12px; cursor: pointer; }
.in-link-foot button[hidden] { display: none; }
#insight-view .in-touch::after { content: ""; position: absolute; left: 50%; bottom: -6px; width: 10px; height: 10px; transform: translateX(-50%) rotate(45deg);
  background: var(--panel); border-right: 1px solid var(--accent); border-bottom: 1px solid var(--accent); }
.in-liasse { position: fixed; inset: 0; z-index: 1000; display: flex; align-items: center; justify-content: center; background: rgba(10, 16, 24, .55); }
.in-liasse[hidden] { display: none; }
.in-lia-box { width: min(1400px, 94vw); height: 90vh; display: flex; flex-direction: column; border-radius: 10px; overflow: hidden; background: var(--panel, #fff); color: var(--ink, #123); box-shadow: 0 20px 60px rgba(0,0,0,.35);
  resize: both; min-width: 520px; min-height: 340px; max-width: 99vw; max-height: 98vh; }
.in-lia-box.max { width: 99vw !important; height: 98vh !important; resize: none; border-radius: 4px; }
.in-lia-head { cursor: move; user-select: none; touch-action: none; }
.in-lia-head button { cursor: pointer; }
.in-lia-head.moving { cursor: grabbing; }
.in-lia-head { display: flex; align-items: center; gap: 6px; padding: 8px 10px; border-bottom: 1px solid var(--line, #ddd); }
.in-lia-head button { padding: 4px 10px; border: 1px solid var(--line, #ccc); border-radius: 6px; background: var(--field, #fff); color: var(--ink, #123); font: inherit; font-size: 12px; cursor: pointer; }
.in-lia-head button:disabled { opacity: .4; cursor: default; }
.in-lia-head .in-lia-x { font-size: 18px; line-height: 1; padding: 2px 10px; }
.in-lia-title { flex: 1; min-width: 0; display: flex; flex-direction: column; }
.in-lia-title strong { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.in-lia-title span { font-size: 11px; color: var(--ink-soft, #567); }
.in-lia-pg { min-width: 90px; text-align: center; font-size: 12px; font-variant-numeric: tabular-nums; }
.in-lia-body { flex: 1; min-height: 0; display: grid; grid-template-columns: 220px minmax(0, 1fr); }
.in-lia-list { margin: 0; padding: 6px; list-style: none; overflow: auto; border-right: 1px solid var(--line, #ddd); }
.in-lia-list button { width: 100%; padding: 5px 8px; border: none; border-radius: 5px; background: none; color: var(--ink, #123); text-align: left; font: inherit; font-size: 12px; cursor: pointer; }
.in-lia-list button:hover { background: var(--hover, #eef); }
.in-lia-list button.on { background: var(--accent-soft, #dbe6ff); font-weight: 600; }
.in-lia-view { position: relative; overflow: hidden; display: flex; align-items: center; justify-content: center; background: #fff; cursor: default; touch-action: none; }
.in-lia-view.panning { cursor: grabbing; }
.in-lia-view img { max-width: 100%; max-height: 100%; transform-origin: center center; user-select: none; }
.in-lia-msg { max-width: 520px; padding: 24px; text-align: center; color: #456; line-height: 1.5; }
@media (max-width: 700px) { .in-lia-body { grid-template-columns: 1fr; } .in-lia-list { display: none; } }
#insight-view .in-hint.err { border-color: var(--error, #c0392b); color: var(--error, #c0392b); }
#insight-view .in-anim { position: absolute; left: 50%; bottom: 30px; transform: translateX(-50%); display: flex; align-items: center; gap: 8px;
  max-width: calc(100% - 24px); padding: 6px 10px; border: 1px solid var(--line); border-radius: 8px; background: var(--panel); box-shadow: 0 4px 14px rgba(0,0,0,.12); font-size: 12px; }
#insight-view .in-anim[hidden] { display: none; }
#insight-view .in-anim select { max-width: 180px; font: inherit; font-size: 12px; }
#insight-view #in-anim-play { width: 30px; height: 26px; border: 1px solid var(--line); border-radius: 6px; background: var(--accent); color: #fff; cursor: pointer; }
#insight-view #in-anim-time { width: 200px; min-width: 60px; flex: 1 1 200px; }
#insight-view .in-anim-t { flex: none; width: 92px; text-align: right; white-space: nowrap; font-variant-numeric: tabular-nums; color: var(--ink-soft); }
#insight-view .in-anim-loop { display: inline-flex; align-items: center; gap: 4px; color: var(--ink-soft); white-space: nowrap; }
#insight-view .in-views-h { display: flex; align-items: center; gap: 6px; }
#insight-view .in-views-h > span { flex: 1; }
#insight-view .in-mini { padding: 2px 8px; border: 1px solid var(--line); border-radius: 5px; background: var(--field); color: var(--ink); font: inherit; font-size: 11px;
  font-weight: 500; text-transform: none; letter-spacing: 0; cursor: pointer; white-space: nowrap; }
#insight-view .in-mini:hover { background: var(--hover); }
#insight-view .in-mini.on { background: var(--accent); border-color: var(--accent); color: #fff; }
#insight-view .in-views { list-style: none; margin: 0; padding: 0; max-height: 150px; overflow: auto; display: flex; flex-direction: column; gap: 1px; }
#insight-view .in-views li { display: flex; align-items: center; gap: 1px; border-radius: 5px; }
#insight-view .in-views li:hover { background: var(--hover); }
#insight-view .in-views li.on { background: var(--accent-soft); }
#insight-view .in-views li .in-model-act { width: 22px; height: 22px; }
#insight-view .in-views li:hover .in-model-act { opacity: 1; }
#insight-view .in-views li .in-model-act:disabled { opacity: 0 !important; cursor: default; }
#insight-view .in-view-go { flex: 1; min-width: 0; display: flex; align-items: center; gap: 6px; padding: 4px 6px; border: none; background: none; color: var(--ink); text-align: left; font: inherit; font-size: 12.5px; cursor: pointer; }
#insight-view .in-view-go span:last-child { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
#insight-view .in-view-mode { width: 16px; flex: none; text-align: center; color: var(--ink-soft); }
#insight-view .in-help { position: absolute; left: 10px; bottom: 6px; max-width: calc(100% - 20px); margin: 0; padding: 2px 6px; border-radius: 4px; font-size: 11px; color: var(--ink-soft); pointer-events: none; background: color-mix(in srgb, var(--panel) 80%, transparent); }
#insight-view .in-empty { position: absolute; inset: 24px; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 8px; padding: 32px;
  border: 1px dashed var(--line, #d8dee6); border-radius: 12px; text-align: center; color: var(--ink-soft, #5b6675); background: var(--panel); }
#insight-view .in-empty[hidden] { display: none; }
#insight-view .in-ov-btn { display: inline-flex; align-items: center; justify-content: center; gap: 6px; padding: 6px 10px; border: 1px solid var(--line);
  border-radius: 8px; background: var(--field); color: var(--ink); font: inherit; font-size: 12.5px; cursor: pointer; }
#insight-view .in-ov-btn[hidden] { display: none; }
#insight-view .in-ov-btn svg { width: 15px; height: 15px; fill: none; stroke: currentColor; stroke-width: 1.8; }
#insight-view .in-ov-btn.on { border-color: var(--accent); color: var(--accent); }
#insight-view .in-mosaic { position: absolute; inset: 0; z-index: 30; overflow: auto; padding: 14px 16px 24px; background: var(--bg, #f6f8fb); }
#insight-view .in-mosaic[hidden] { display: none; }
#insight-view .in-ov-head { position: sticky; top: -14px; z-index: 1; display: flex; align-items: center; gap: 10px; margin: -14px -16px 10px; padding: 12px 16px;
  background: var(--bg, #f6f8fb); border-bottom: 1px solid var(--line); }
#insight-view .in-ov-head span { color: var(--ink-soft); font-size: 12px; }
#insight-view .in-ov-x { margin-left: auto; border: none; background: transparent; font-size: 20px; line-height: 1; color: var(--ink-soft); cursor: pointer; }
#insight-view .in-ov-zone { margin: 0 0 16px calc(var(--d, 0) * 18px); padding: 10px 12px 12px; border: 1px solid var(--line); border-radius: 10px; background: var(--panel, #fff); }
#insight-view .in-ov-zone h4 { margin: 0 0 8px; font-size: 13px; display: flex; align-items: center; gap: 6px; }
#insight-view .in-ov-sub { font-size: 10.5px; font-weight: 600; padding: 1px 6px; border-radius: 999px; background: var(--hover); color: var(--ink-soft); }
#insight-view .in-ov-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); gap: 10px; }
#insight-view .in-ov-card { min-width: 0; width: 100%; height: 100%; }
#insight-view .in-ov-cell { position: relative; min-width: 0; display: flex; }
#insight-view .in-ov-del { position: absolute; top: 12px; right: 12px; width: 30px; height: 30px; display: inline-flex; align-items: center; justify-content: center;
  border: 1px solid var(--line); border-radius: 6px; background: var(--panel, #fff); color: var(--ink-soft); cursor: pointer; opacity: 0;
  box-shadow: 0 1px 3px rgba(0,0,0,.15); transition: opacity .12s, color .12s, border-color .12s; }
#insight-view .in-ov-del svg { width: 16px; height: 16px; fill: none; stroke: currentColor; stroke-width: 1.5; stroke-linecap: round; stroke-linejoin: round; }
#insight-view .in-ov-cell:hover .in-ov-del, #insight-view .in-ov-del:focus-visible { opacity: 1; }
#insight-view .in-ov-del:hover { color: var(--error, #c0392b); border-color: var(--error, #c0392b); }
@media (hover: none) { #insight-view .in-ov-del { opacity: 1; } }
/* long file names (no spaces) wrap inside the tile: after _ . - first, anywhere if needed */
#insight-view .in-ov-card strong { display: block; overflow-wrap: anywhere; word-break: break-word; line-height: 1.3; }
#insight-view .in-ov-card { display: flex; flex-direction: column; gap: 4px; padding: 6px 6px 8px; border: 1px solid var(--line); border-radius: 8px;
  background: var(--field); color: var(--ink); font: inherit; text-align: left; cursor: pointer; }
#insight-view .in-ov-card:hover, #insight-view .in-ov-card.on { border-color: var(--accent); box-shadow: 0 0 0 1px var(--accent); }
#insight-view .in-ov-card small { color: var(--ink-soft); font-size: 11px; }
#insight-view .in-ov-img { display: flex; align-items: center; justify-content: center; aspect-ratio: 8 / 5; border-radius: 6px; overflow: hidden; background: #eef2f7; }
#insight-view .in-ov-img img { width: 100%; height: 100%; object-fit: cover; display: block; }
#insight-view .in-ov-img em { font-size: 11px; color: var(--ink-soft); }
#insight-view .in-fold { cursor: pointer; user-select: none; }
#insight-view .in-fold::before { content: ""; display: inline-block; width: 0; height: 0; margin-right: 6px; vertical-align: middle; flex: none;
  border-left: 4px solid transparent; border-right: 4px solid transparent; border-top: 5px solid currentColor; transition: transform .15s; }
#insight-view .in-fold.shut::before { transform: rotate(-90deg); }
#insight-view .in-folded { display: none !important; }
#insight-view .in-tree-h .in-tdock-btns { flex: none !important; display: inline-flex; gap: 2px; margin-left: auto; }
#insight-view .in-tdock-btns button { border: 1px solid transparent; background: transparent; color: var(--ink-soft); border-radius: 5px; padding: 0 5px; font: inherit; font-size: 12px; cursor: pointer; line-height: 18px; }
#insight-view .in-tdock-btns button:hover { border-color: var(--line); color: var(--ink); }
#insight-view .in-tdock-btns button.on { border-color: var(--accent); color: var(--accent); }
#insight-view .in-tree-h { display: flex; align-items: center; gap: 6px; }
/* the tree on the left, below the models: the models list keeps a part, the tree takes the rest */
#insight-view.tree-left .in-side { overflow: hidden; }
/* the list of the models: never squeezed below its own rows (one model shown whole), up to 45 % of the panel, then a
   scroll -- user request 2026-11-16 ("enlarge this area") */
#insight-view .in-mo-input { width: 100%; min-width: 0; box-sizing: border-box; font: inherit; font-size: 12.5px; padding: 3px 6px;
  border: 1px solid var(--accent); border-radius: 6px; background: var(--panel); color: var(--ink); }
#insight-view .in-mo-edit { margin-left: 4px; text-decoration: none; }
/* the models: the height of their rows only (one model: no empty band above the tree -- user request 2026-11-30) */
#insight-view.tree-left .in-side .in-models { flex: 0 0 auto; min-height: 0; max-height: 45%; overflow: auto; }
#insight-view .in-tree-left { flex: 1 1 auto; min-height: 160px; display: flex; flex-direction: column; border-top: 1px solid var(--line); padding-top: 8px; }
#insight-view .in-tree-left[hidden], #insight-view .in-tree-float[hidden] { display: none; }
#insight-view .in-tree-left .in-tree-sec, #insight-view .in-tree-float .in-tree-sec { flex: 1 1 auto; min-height: 0; display: flex; flex-direction: column; margin: 0; }
#insight-view .in-tree-left .in-tree, #insight-view .in-tree-float .in-tree { flex: 1; min-height: 0; overflow: auto; }
#insight-view .in-tree-left .in-tree-h, #insight-view .in-tree-float .in-tree-h { margin: 0 0 6px; font-size: 12px; text-transform: uppercase; letter-spacing: .04em; color: var(--ink-soft); }
#insight-view .in-tree-float { position: absolute; z-index: 25; display: flex; flex-direction: column; padding: 8px 10px 10px; background: var(--panel, #fff);
  border: 1px solid var(--line); border-radius: 10px; box-shadow: 0 8px 28px rgba(0, 0, 0, .22); resize: both; overflow: hidden; min-width: 240px; min-height: 200px; }
#insight-view .in-tree-float .in-tree-h, #insight-view .in-tree-h { cursor: move; user-select: none; touch-action: none; }
body.in-tree-dragging #insight-view .in-tree-float { opacity: .85; box-shadow: 0 12px 32px rgba(0,0,0,.25); }
/* the tree out of the inspector: the selected object and its annotations take the room */
#insight-view.tree-out .in-detail-body > #in-sel { flex: 1 1 auto; max-height: none; }
#insight-view .in-av-remove[hidden] { display: none; }
#insight-view .in-tree-opts { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
#insight-view .in-tree-opts .in-mini[hidden] { display: none; }
#insight-view .in-tree li { display: flex; align-items: center; }
#insight-view .in-tree li > details { flex: 1; min-width: 0; }
#insight-view .in-tree li > .in-eye { margin-left: 12px; }
#insight-view .in-tree li > .in-node, #insight-view .in-tree summary > .in-node { flex: 1; min-width: 0; }
#insight-view .in-tree li > .in-node { margin-left: 0 !important; width: auto !important; }
#insight-view .in-eye { flex: none; }
#insight-view .in-eye { width: 22px; height: 20px; margin-right: 2px; padding: 0; border: none; background: transparent; cursor: pointer; font-size: 11px; line-height: 20px; opacity: .45; }
#insight-view .in-eye:hover { opacity: 1; }
#insight-view .in-eye.off { opacity: 1; color: var(--ink-soft); }
#insight-view .in-node.hid { opacity: .45; text-decoration: line-through; }
#insight-view .in-look { position: absolute; z-index: 8; left: 12px; top: 12px; display: flex; align-items: center; gap: 6px; padding: 4px 6px 4px 10px; border-radius: 999px;
  background: rgba(17, 24, 39, .85); color: #fff; font-size: 12px; font-weight: 600; box-shadow: 0 2px 8px rgba(0, 0, 0, .25); }
#insight-view .in-look[hidden] { display: none; }
#insight-view .in-look button { border: none; border-radius: 999px; padding: 1px 8px; background: rgba(255, 255, 255, .18); color: #fff; font: inherit; cursor: pointer; }
#insight-view .in-look-sep { width: 1px; height: 14px; background: rgba(255, 255, 255, .35); margin: 0 4px; }
#insight-view .in-ends { position: absolute; z-index: 7; top: 52px; right: 10px; bottom: 34px; width: min(34%, 460px); display: flex; flex-direction: column; gap: 8px; pointer-events: none; }
#insight-view .in-ends[hidden] { display: none; }
#insight-view .in-ends-bar { pointer-events: auto; display: flex; align-items: center; gap: 6px; padding: 4px 6px 4px 10px; border: 1px solid var(--line); border-radius: 8px;
  background: var(--panel, #fff); font-size: 12px; box-shadow: 0 2px 8px rgba(0, 0, 0, .12); }
#insight-view .in-ends-bar strong { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
#insight-view .in-ends-bar button { border: 1px solid var(--line); background: var(--field); color: var(--ink); border-radius: 6px; padding: 1px 8px; cursor: pointer; font: inherit; }
#insight-view .in-end { pointer-events: auto; flex: 1; min-height: 0; display: flex; flex-direction: column; border: 2px solid var(--line); border-radius: 10px; overflow: hidden;
  box-shadow: 0 4px 14px rgba(0, 0, 0, .18); cursor: grab; touch-action: none; }
#insight-view .in-ends-bar, #insight-view .in-end-head { cursor: move; user-select: none; touch-action: none; }
#insight-view .in-ends-bar button, #insight-view .in-end-head button { cursor: pointer; }
#insight-view .in-end.floating { position: absolute; flex: none; resize: both; z-index: 8; min-width: 180px; min-height: 140px; box-shadow: 0 8px 24px rgba(0,0,0,.22); }
body.in-ends-moving, body.in-ends-moving * { user-select: none !important; cursor: move !important; }
#insight-view .in-end-head { display: flex; align-items: center; gap: 8px; padding: 4px 8px; background: var(--panel, #fff); font-size: 12px; border-bottom: 1px solid var(--line); }
#insight-view .in-end-head .in-end-near { color: var(--ink-soft); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
#insight-view .in-end-body { flex: 1; min-height: 0; background: transparent; position: relative; }
#insight-view .in-ins { position: absolute; left: 50%; top: 50%; width: 120px; height: 120px; margin: -60px 0 0 -60px; pointer-events: none; }
#insight-view .in-end-body { position: relative; }
#insight-view .in-ins-arrow { width: 120px; height: 120px; fill: none; stroke: #22c55e; stroke-width: 5; stroke-linecap: round; stroke-linejoin: round;
  filter: drop-shadow(0 0 2px rgba(0, 0, 0, .7)); transform-origin: 50% 50%; }
#insight-view .in-ins-depth { position: absolute; left: 50%; top: 50%; transform: translate(-50%, -50%); font-size: 34px; line-height: 1; color: #22c55e;
  text-shadow: 0 0 3px rgba(0, 0, 0, .8); }
#insight-view .in-ins-txt { position: absolute; left: 6px; right: 6px; bottom: 6px; padding: 3px 8px; border-radius: 6px; background: rgba(17, 24, 39, .82); color: #fff;
  font-size: 11.5px; font-weight: 600; text-align: center; pointer-events: none; }
#insight-view .in-end-body::after { content: ""; position: absolute; left: 50%; top: 50%; width: 22px; height: 22px; margin: -11px 0 0 -11px; border-radius: 50%;
  border: 2px solid rgba(250, 204, 21, .95); box-shadow: 0 0 0 1px rgba(0, 0, 0, .45); pointer-events: none; }
#insight-view .in-end-tag, #insight-view .in-end-mark { padding: 1px 7px; border-radius: 999px; color: #fff; font-size: 11px; font-weight: 700; }
#insight-view .in-end-tag.a, #insight-view .in-end-mark.a { background: #16a34a; }
#insight-view .in-end-tag.b, #insight-view .in-end-mark.b { background: #dc2626; }
#insight-view .in-end[data-end="0"] { border-color: #16a34a; }
#insight-view .in-end[data-end="1"] { border-color: #dc2626; }
#insight-view #in-ends-marks, #insight-view #in-dev-marks { position: absolute; inset: 0; pointer-events: none; z-index: 5; }
#insight-view .in-end-mark.d { background: #111827; border: 1px solid rgba(255, 255, 255, .35); transform: translate(-50%, 30%); }
#insight-view #in-ends-leads .d { stroke: #111827; fill: #111827; }
#insight-view #in-ends-leads { position: absolute; left: 0; top: 0; pointer-events: none; z-index: 5; overflow: visible; }
#insight-view #in-ends-leads line { stroke-width: 1.2; }
#insight-view #in-ends-leads .a { stroke: #16a34a; fill: #16a34a; }
#insight-view #in-ends-leads .b { stroke: #dc2626; fill: #dc2626; }
#insight-view .in-end-mark { position: absolute; transform: translate(-50%, -130%); box-shadow: 0 1px 4px rgba(0, 0, 0, .4); white-space: nowrap; }
#insight-view .in-end-pick { margin-left: auto; border: 1px solid var(--line); background: var(--field); border-radius: 6px; padding: 0 6px; cursor: pointer; font-size: 12px; }
#insight-view .in-end-pick.on { border-color: var(--accent); background: color-mix(in srgb, var(--accent) 18%, transparent); }
#insight-view.end-picking #in-canvas { cursor: crosshair; }
#insight-view .in-mini.in-mini-act { border-color: var(--accent); color: var(--accent); background: color-mix(in srgb, var(--accent) 10%, transparent); }
#insight-view .in-zoomsel { display: flex; align-items: center; gap: 6px; margin: 6px 0 2px; font-size: 12px; color: var(--ink-soft); cursor: pointer; }
#insight-view .in-node.hit .in-node-name { font-weight: 700; color: var(--accent); }
#insight-view .in-locate { position: absolute; z-index: 6; width: 0; height: 0; pointer-events: none; }
#insight-view .in-locate[hidden] { display: none; }
#insight-view .in-locate-ring { position: absolute; left: -28px; top: -28px; width: 56px; height: 56px; border-radius: 50%; border: 3px solid #facc15;
  box-shadow: 0 0 0 2px rgba(0, 0, 0, .35), 0 0 14px rgba(250, 204, 21, .8); animation: in-loc-pulse 1s ease-out infinite; }
#insight-view .in-locate-ring.r2 { animation-delay: .5s; }
#insight-view .in-locate.wire .in-locate-name { top: -58px; }
#insight-view .in-locate-name[hidden] { display: none; }
#insight-view .in-locate-name { position: absolute; left: 0; top: 34px; transform: translateX(-50%); white-space: nowrap; padding: 2px 8px; border-radius: 6px;
  background: rgba(17, 24, 39, .85); color: #fff; font-size: 12px; font-weight: 600; }
@keyframes in-loc-pulse { 0% { transform: scale(.45); opacity: 1; } 100% { transform: scale(1.6); opacity: 0; } }
/* every chapter title: same height, same spacing, same left edge (Viewpoints / Model cameras included) */
#insight-view #in-detail-body > section { margin-top: 0; margin-bottom: 0; }
#insight-view #in-detail-body > #in-sel { margin-top: 0; padding-top: 0; }
/* a little air after an open chapter's content, before the next title (folded chapters stay packed) */
#insight-view #in-detail-body > section:not(.in-sec-shut) + section:not(#in-sel) { margin-top: 10px; }
#insight-view #in-detail-body > section > :not(h4):not(.in-folded) + h4.in-fold { margin-top: 10px; }
#insight-view .in-detail-body .in-fold { display: flex; align-items: center; gap: 0; box-sizing: border-box; min-height: 32px; margin: 0; padding: 4px 0; }
#insight-view .in-detail-body .in-fold > span { flex: 1; }
#insight-view .in-detail-body .in-fold > button { margin-left: 6px; }
#insight-view .in-detail-body .in-fold:not(.shut) { margin-bottom: 6px; }
#insight-view .in-detail-body .an-sec-head.in-fold { padding: 4px 0; }
#insight-view .in-detail-body > .in-tree-sec.in-sec-shut { flex: 0 0 auto; min-height: 0; margin-bottom: 0; }
/* the tree folded: the selected object and its annotations take all the room left (no scroll bar while it fits) */
#insight-view .in-detail-body > .in-tree-sec.in-sec-shut ~ #in-sel { flex: 1 1 auto; min-height: 0; max-height: none; margin-top: 4px; padding-top: 8px; }
#insight-view .in-empty strong { color: var(--ink, #1c2530); font-size: 15px; }
#insight-view .in-empty p { max-width: 560px; margin: 0; line-height: 1.5; }
#insight-view .in-empty-ico { width: 48px; height: 48px; fill: none; stroke: var(--accent, #2563eb); stroke-width: 1.4; stroke-linejoin: round; }
#insight-view .in-drop { display: none; position: absolute; inset: 12px; border: 2px dashed var(--accent); border-radius: 12px; background: color-mix(in srgb, var(--accent) 10%, transparent);
  align-items: center; justify-content: center; font-weight: 600; color: var(--accent); pointer-events: none; }
#insight-view.dropping .in-drop { display: flex; }
#insight-view .in-detail { padding: 0; display: flex; flex-direction: column; overflow: hidden; }
#insight-view .in-rtabs { flex: none; display: flex; gap: 2px; padding: 6px 8px 0; border-bottom: 1px solid var(--line); }
#insight-view .in-rtabs button { padding: 7px 12px; border: none; border-bottom: 2px solid transparent; background: none; color: var(--ink-soft); font: inherit; font-size: 12.5px; font-weight: 600; cursor: pointer; }
#insight-view .in-rtabs button.on { color: var(--accent); border-bottom-color: var(--accent); }
#insight-view .in-etap { font-style: normal; font-weight: 700; color: #e4002b; }
#insight-view .in-detail-body { flex: 1; min-height: 0; padding: 14px 16px 0; display: flex; flex-direction: column; overflow: hidden; }
#insight-view .in-detail-body[hidden], #insight-view .in-ai-slot[hidden] { display: none; }
/* "Selected object" tab: only #in-sel, over the whole height; "Model" tab: everything but #in-sel */
#insight-view #in-detail-body.rtab-sel > section:not(#in-sel) { display: none; }
#insight-view #in-detail-body:not(.rtab-sel) > #in-sel { display: none; }
#insight-view #in-detail-body.rtab-sel > #in-sel { flex: 1 1 auto; min-height: 0; max-height: none; overflow: auto; margin: 0 -16px; padding: 0 16px 14px; border-top: none; }
#insight-view.tree-out #in-detail-body:not(.rtab-sel) { overflow-y: auto; }
#insight-view .in-rtabs #in-rtab-sel.has-sel::after { content: ""; display: inline-block; width: 6px; height: 6px; margin-left: 6px; border-radius: 50%; background: var(--accent); vertical-align: middle; }
#insight-view .in-ai-slot { flex: 1; min-height: 0; display: flex; flex-direction: column; }
#insight-view #panel-assistant.in-docked { display: flex; flex-direction: column; flex: 1; min-height: 0; padding: 0; }
#insight-view .in-detail-body > section { flex: none; }
#insight-view .in-detail section + section { margin-top: 14px; }
/* the tree scrolls on its own; the selected object is pinned below it, so selecting never moves the rows */
#insight-view .in-detail-body > .in-tree-sec { flex: 1 1 auto; min-height: 140px; display: flex; flex-direction: column; }
#insight-view .in-tree-sec .in-tree { flex: 1; min-height: 0; overflow: auto; }
/* in the inspector: the list keeps room for its rows -- the chips of the categories (several rows with the sub-categories)
   took all the section's height, the list was crushed to nothing (user report 2026-11-30: "I no longer see the explorer") */
#insight-view .in-detail-body > .in-tree-sec .in-tree { min-height: 180px; }
#insight-view:not(.tree-out) #in-detail-body:not(.rtab-sel) { overflow-y: auto; }
#insight-view .in-detail-body > #in-sel { max-height: 45%; overflow: auto; margin: 10px -16px 0; padding: 10px 16px 14px; border-top: 1px solid var(--line); }
#insight-view .in-detail h4 { margin: 0 0 8px; }
#insight-view .in-sel-name { margin: 0 0 6px; font-size: 15px; word-break: break-word; }
#insight-view .in-ai-note { margin: 8px 0 0; font-size: 12px; color: var(--ink-soft); }
#insight-view .in-ident { margin: 8px 0 0; }
#insight-view .in-cls { display: flex; flex-direction: column; gap: 4px; margin: 6px 0 2px; }
#insight-view .in-cls-row { display: flex; flex-wrap: wrap; gap: 4px; }
#insight-view .in-cls-cats { padding-left: 8px; border-left: 2px solid var(--line); }
#insight-view .in-cls-chip { display: inline-flex; align-items: center; gap: 4px; padding: 2px 8px; border: 1px solid var(--line); border-radius: 999px;
  background: var(--field); color: var(--ink); font: inherit; font-size: 11px; line-height: 18px; cursor: pointer; white-space: nowrap; }
#insight-view .in-cls-chip em { font-style: normal; color: var(--ink-soft); font-size: 10.5px; }
#insight-view .in-cls-chip:hover { border-color: var(--accent); }
#insight-view .in-cls-chip.on { border-color: var(--accent); background: color-mix(in srgb, var(--accent) 14%, var(--panel)); color: var(--accent); font-weight: 600; }
#insight-view .in-cls-chip.on em { color: inherit; }
#insight-view .in-cls-chip.sub { border-style: dashed; }
#insight-view .in-conn-grp { display: flex; flex-wrap: wrap; align-items: baseline; gap: 2px 8px; margin-top: 3px; }
#insight-view .in-conn-k { font-size: 11px; white-space: nowrap; }
#insight-view .in-conn-k.from, #insight-view .in-conn.from { color: #15803d; }
#insight-view .in-conn-k.to, #insight-view .in-conn.to { color: #b91c1c; }
#insight-view .in-conn { max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; font-size: 11.5px; }
#insight-view .in-conn-hint { display: block; color: var(--ink-soft); font-size: 11px; }
#insight-view .in-glb { margin-top: 8px; border-top: 1px solid var(--line); padding-top: 6px; }
#insight-view .in-glb > summary, #insight-view .in-glb-sub > summary { cursor: pointer; font-size: 12px; font-weight: 600; color: var(--ink-soft); padding: 3px 0; }
#insight-view .in-glb > summary { text-transform: uppercase; letter-spacing: .04em; font-size: 11px; }
#insight-view .in-glb-sub { margin: 2px 0 2px 8px; }
/* keys limited to 45 % of the width (long flattened keys wrap), values take the rest and wrap at word boundaries first */
#insight-view .in-glb .cat-facts { grid-template-columns: minmax(64px, max-content) minmax(0, 1fr); gap: 3px 10px; margin: 4px 0; }
#insight-view .in-glb .cat-facts dt { max-width: 45cqw; overflow-wrap: anywhere; word-break: normal; }
#insight-view .in-glb .cat-facts dd { min-width: 0; overflow-wrap: break-word; word-break: normal; white-space: normal; }
#insight-view .in-glb { container-type: inline-size; }
/* the facts of the selected object: the values never push out of the panel */
#insight-view #in-sel .cat-facts { grid-template-columns: max-content minmax(0, 1fr); }
#insight-view #in-sel .cat-facts dd { min-width: 0; overflow-wrap: break-word; }
#insight-view #in-sel .in-conn-grp { min-width: 0; }
#insight-view #in-sel .in-conn { display: block; }
#insight-view .in-glb-v { font-family: Consolas, "SFMono-Regular", monospace; font-size: 11.5px; }
#insight-view .in-glb-x { padding-left: 6px; border-left: 2px solid var(--line); }
#insight-view .in-glb-prim { margin: 6px 0; padding: 6px 8px; border: 1px solid var(--line); border-radius: 6px; }
#insight-view .in-glb-prim > b { display: block; font-size: 11.5px; margin: 2px 0; }
#insight-view .in-glb-pnote { margin: 2px 0 4px; font-size: 11px; }
#insight-view .in-glb-o { font-size: 10px; color: var(--ink-soft); font-weight: 400; }
#insight-view .in-glb-sw { display: inline-block; width: 12px; height: 12px; border-radius: 3px; border: 1px solid var(--line); vertical-align: -2px; }
#insight-view .in-w-tag { font-family: Consolas, "SFMono-Regular", monospace; font-size: 13px; }
#insight-view .in-conn-opt { display: flex; align-items: center; gap: 5px; font-size: 11.5px; margin-top: 3px; cursor: pointer; }
#insight-view .in-cls-ic { font-size: 11px; }
#insight-view .in-cls-chip.d-el .in-cls-ic { color: #d18a00; }
#insight-view .in-cls-chip.d-em .in-cls-ic { color: #be123c; }
#insight-view .in-cls-chip.d-un .in-cls-ic { font-weight: 700; color: var(--ink-soft); }
#insight-view .in-cls-none { margin: 8px 0; }
#insight-view .in-cls-src { font-size: 10.5px; color: var(--ink-soft); }
#insight-view .in-cls-src.env { color: var(--accent); }
.wh-id-modal .in-id-src.env { color: var(--accent); }
.wh-id-modal .in-id-bar { position: sticky; top: -20px; z-index: 1; display: flex; flex-wrap: wrap; align-items: center; gap: 6px; padding: 6px 0; background: var(--panel); border-bottom: 1px solid var(--line); margin-bottom: 4px; }
.wh-id-modal .in-id-bar button { padding: 3px 10px; border: 1px solid var(--line); border-radius: 6px; background: var(--field); color: var(--ink); font: inherit; font-size: 12px; cursor: pointer; }
.wh-id-modal .in-id-bar button:hover { border-color: var(--accent); }
.wh-id-modal .in-id-sep { width: 1px; height: 18px; background: var(--line); margin: 0 2px; }
.wh-id-modal .in-id-cnt { margin-left: auto; font-size: 12px; color: var(--ink-soft); }
.wh-id-modal .in-id-h { display: flex; align-items: center; gap: 8px; margin: 14px 0 6px; }
.wh-id-modal .in-id-fold { display: inline-flex; align-items: center; gap: 6px; border: none; background: none; padding: 0; font: inherit; font-weight: 700; color: var(--ink); cursor: pointer; }
.wh-id-modal .in-id-fold em { font-style: normal; font-weight: 400; color: var(--ink-soft); }
.wh-id-modal .in-id-tw { display: inline-block; width: 12px; transition: transform .12s; }
.wh-id-modal .in-id-ch.folded .in-id-tw { transform: rotate(-90deg); }
.wh-id-modal .in-id-ch.folded > .wh-id-list { display: none; }
#insight-view .in-id-btns { display: grid; grid-template-columns: 1fr 1fr; gap: 6px; }
#insight-view .in-id-go { display: inline-flex; align-items: center; justify-content: center; gap: 6px; min-width: 0; padding: 6px 10px;
  border: 1.5px solid var(--accent); border-radius: 6px; background: var(--panel); color: var(--accent); font: inherit; font-size: 12px; font-weight: 600;
  cursor: pointer; box-shadow: 0 1px 2px rgba(0,0,0,.08); transition: background .12s, box-shadow .12s, transform .06s; }
#insight-view .in-id-go span { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; color: var(--ink); }
#insight-view .in-id-go svg { flex: none; width: 12px; height: 12px; fill: currentColor; }
#insight-view .in-id-go:hover:not([disabled]) { background: color-mix(in srgb, var(--accent) 12%, var(--panel)); box-shadow: 0 2px 6px rgba(0,0,0,.14); }
#insight-view .in-id-go:active:not([disabled]) { transform: translateY(1px); }
#insight-view .in-id-go:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
#insight-view .in-id-go.in-id-both { grid-column: 1 / -1; }
#insight-view .in-id-reset { grid-column: 1 / -1; display: inline-flex; align-items: center; justify-content: center; gap: 6px; padding: 5px 10px; border: 1px solid var(--line, #cbd5e1); border-radius: 6px; background: var(--panel); color: var(--ink-soft); font: inherit; font-size: 12px; cursor: pointer; }
#insight-view .in-id-reset:hover:not([disabled]) { color: #b91c1c; border-color: #b91c1c; }
#insight-view .in-id-reset[disabled] { opacity: .45; cursor: not-allowed; }
#insight-view .in-id-go[disabled] { opacity: .45; cursor: not-allowed; box-shadow: none; }
#insight-view .in-ident-hint { display: block; margin-top: 4px; font-size: 11.5px; color: var(--ink-soft); }
#insight-view .in-ident-msg { margin-top: 6px; }
#insight-view .in-tree, #insight-view .in-tree ul { list-style: none; margin: 0; padding: 0; }
#insight-view .in-tree { margin-top: 8px; }
#insight-view .in-fac { margin: 8px 0 4px; border: 1px solid var(--line); border-radius: 8px; padding: 4px 6px; max-height: 30vh; overflow: auto; }
#insight-view .in-fac-head { display: flex; align-items: center; gap: 8px; font-size: 11px; color: var(--ink-soft); padding: 2px 0 4px; flex-wrap: wrap; }
#insight-view .in-fac-head > span { font-weight: 600; text-transform: uppercase; letter-spacing: .04em; }
#insight-view .in-fac-3d { display: inline-flex; align-items: center; gap: 4px; cursor: pointer; }
#insight-view .in-fac-head .cat-link { margin-left: auto; font-size: 11px; }
#insight-view .in-fac-row { display: flex; align-items: center; gap: 4px; min-height: 24px; font-size: 12.5px; border-radius: 6px; }
#insight-view .in-fac-row:hover { background: var(--hover, rgba(0,0,0,.05)); }
#insight-view .in-fac-row label { display: flex; align-items: center; gap: 6px; flex: 1; min-width: 0; cursor: pointer; }
#insight-view .in-fac-row label span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
#insight-view .in-fac-row em { font-style: normal; font-size: 11px; color: var(--ink-soft); }
#insight-view .in-fac-ic { font-weight: 400; margin-right: 4px; }
#insight-view .in-fac-fold { width: 16px; flex: none; border: none; background: none; padding: 0; color: var(--ink-soft); cursor: pointer; font-size: 11px; }
#insight-view .in-fac-eye { flex: none; border: none; background: none; padding: 0 3px; cursor: pointer; font-size: 13px; line-height: 1; }
#insight-view .in-fac-eye.v-h { opacity: .55; }
#insight-view .in-org { display: flex; flex-wrap: wrap; align-items: center; gap: 0; margin: 6px 0 2px; font-size: 11.5px; }
#insight-view .in-org > span { flex: 0 0 100%; color: var(--ink-soft); margin-bottom: 3px; font-size: 11px; }
#insight-view .in-org button { flex: 1 1 0; min-width: 0; overflow: hidden; text-overflow: ellipsis; padding: 3px 4px; border: 1px solid var(--line); margin-left: -1px; background: var(--field); color: inherit; font: inherit; cursor: pointer; white-space: nowrap; }
#insight-view .in-org button:first-of-type { border-radius: 6px 0 0 6px; margin-left: 0; }
#insight-view .in-org button:last-of-type { border-radius: 0 6px 6px 0; }
#insight-view .in-org button.on { background: color-mix(in srgb, var(--accent) 16%, transparent); border-color: var(--accent); color: var(--accent); position: relative; }
#insight-view .in-ex .ex-row { display: flex; align-items: baseline; gap: 6px; min-width: 0; }
#insight-view .in-ex .ex-row .in-node-name { flex: 0 1 auto; min-width: 3em; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
#insight-view .in-ex .ex-cat { flex: 1 1 0; min-width: 0; font-size: 11px; color: var(--ink-soft); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
#insight-view .in-ex .ex-row em { flex: none; margin-left: auto; white-space: nowrap; }
#insight-view .in-ex .ex-row.dim { opacity: .55; }
#insight-view .in-ex .ex-head { display: inline-flex; gap: 6px; align-items: baseline; font-size: 11.5px; font-weight: 600; color: var(--ink-soft); padding: 3px 0; }
#insight-view .in-ex .ex-head em { font-style: normal; font-weight: 400; }
#insight-view .in-sync-origin, .in-sync-origin { font-size: 11px; font-weight: 500; padding: 1px 6px; border-radius: 999px; background: color-mix(in srgb, #d97706 18%, transparent); color: #b45309; }
#insight-view .in-ex .ex-cathead { font-weight: 500; font-size: 11px; }
#insight-view .in-eye-sp { display: inline-block; width: 18px; }
#insight-view .in-tree ul { padding-left: 14px; }
#insight-view .in-tree summary { list-style: none; display: flex; align-items: center; cursor: pointer; }
#insight-view .in-tree summary::-webkit-details-marker { display: none; }
#insight-view .in-tree summary::before { content: "▸"; width: 12px; flex: none; color: var(--ink-soft); font-size: 10px; }
#insight-view .in-tree details[open] > summary::before { content: "▾"; }
#insight-view .in-tree li > .in-node { margin-left: 12px; width: calc(100% - 12px); }
#insight-view .in-node { flex: 1; min-width: 0; display: flex; align-items: center; gap: 6px; padding: 3px 6px; border: none; border-radius: 4px; background: none; color: var(--ink); text-align: left; cursor: pointer; font: inherit; font-size: 12.5px; }
#insight-view .in-node:hover { background: var(--hover); }
#insight-view .in-node.on { background: var(--accent-soft); font-weight: 600; }
#insight-view .in-node-name { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
#insight-view .in-strip-sel { margin: 0 0 8px; padding: 6px 8px; border: 1px solid var(--accent); border-radius: 6px; }
#insight-view .in-strip-sel div { margin-top: 4px; display: flex; flex-wrap: wrap; gap: 4px 8px; }
#insight-view .in-strip-sel .cat-link.on { font-weight: 700; text-decoration: underline; }
#insight-view .in-node em { font-style: normal; font-size: 11px; color: var(--ink-soft); }
@media (max-width: 900px) {
  #insight-view .in-colsplit { display: none; }
  #insight-view, #insight-view.has-detail, #insight-view.tree-col, #insight-view.tree-col.has-detail { grid-template-columns: 1fr; grid-template-rows: auto 60vh auto; overflow-y: auto; }
  #insight-view .in-leftcol { border-right: 0; border-bottom: 1px solid var(--line); max-height: 40vh; }
  #insight-view .in-detail { overflow: visible; }
}
`;
    document.head.appendChild(css);
  })();
})();
