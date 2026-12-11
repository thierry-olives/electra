"use strict";
/* EtapX Admin — the organisation's settings: customer environments, users and roles, project
 * placement, company referentials, AI assistant, audit log. Everything is stored in the database
 * (admin.py, routes /admin/*); this page only shows it and sends the changes.
 *
 * - Left: the sections. Middle: the list of the section. Right: the sheet of the selected
 *   environment / user, edited in place and sent with Save (nothing is sent field by field).
 * - Roles are declared, not enforced yet (no sign-in: the IdP comes in a later lot); the actor of
 *   the audit log is the identity of the title bar (window.electraIdentity).
 * Uses catalog_module.js: window.electraRegisterModule / electraSetModule.
 */
(function () {
  const tr = (k, p) => (typeof t === "function" ? t(k, p) : k);
  const h = (v) => String(v == null ? "" : v).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const $ = (id) => document.getElementById(id);

  // ---- resizable columns (user request 2026-11-12): every table of EtapX Admin (drag the right edge of a
  // header; double-click: back to the automatic width) and the two columns of the rules; kept per browser
  const COLS_KEY = "electra.admin.cols", SPLIT_KEY = "electra.admin.rulesSplit";
  const colStore = { get() { try { return JSON.parse(localStorage.getItem(COLS_KEY) || "{}") || {}; } catch (e) { return {}; } },
    set(v) { try { localStorage.setItem(COLS_KEY, JSON.stringify(v)); } catch (e) { /* session only */ } } };
  function tableKey(t) {  // the section and the headers: the same table finds its widths again
    const heads = [...t.querySelectorAll("thead th")].map((th) => (th.dataset.col || th.textContent || "").trim().slice(0, 20));
    return (document.querySelector("#admin-view .cat-cat.on") || {}).dataset?.sec + "|" + heads.length + "|" + heads.join("¦");
  }
  function sizeTable(t) {
    const ths = [...t.querySelectorAll("thead tr:first-child > th")];
    if (!ths.length || t.dataset.colsReady) return;
    t.dataset.colsReady = "1";
    const key = tableKey(t), saved = colStore.get()[key];
    if (saved && saved.length === ths.length) { ths.forEach((th, i) => { if (saved[i]) th.style.width = saved[i] + "px"; }); t.classList.add("ad-sized"); }
    ths.forEach((th, i) => {
      if (i === ths.length - 1) return;  // the last column takes what is left
      const g = document.createElement("span");
      g.className = "ad-colgrip"; g.title = tr("ad.col.tip"); g.setAttribute("aria-hidden", "true");
      g.addEventListener("mousedown", (ev) => {
        ev.preventDefault(); ev.stopPropagation();
        if (!t.classList.contains("ad-sized")) {  // freeze the current widths, then the table follows the person
          const ws = ths.map((x) => x.getBoundingClientRect().width);
          ths.forEach((x, k) => { x.style.width = ws[k] + "px"; });
          t.classList.add("ad-sized");
        }
        const x0 = ev.clientX, w0 = th.getBoundingClientRect().width;
        g.classList.add("on"); document.body.classList.add("ad-resizing");
        const move = (e) => { th.style.width = Math.max(40, w0 + e.clientX - x0) + "px"; };
        const up = () => {
          document.removeEventListener("mousemove", move); document.removeEventListener("mouseup", up);
          g.classList.remove("on"); document.body.classList.remove("ad-resizing");
          const all = colStore.get(); all[key] = ths.map((x) => Math.round(x.getBoundingClientRect().width)); colStore.set(all);
        };
        document.addEventListener("mousemove", move); document.addEventListener("mouseup", up);
      });
      g.addEventListener("dblclick", (ev) => {
        ev.preventDefault(); ev.stopPropagation();
        ths.forEach((x) => { x.style.width = ""; }); t.classList.remove("ad-sized");
        const all = colStore.get(); delete all[key]; colStore.set(all);
      });
      g.addEventListener("click", (ev) => ev.stopPropagation());  // not a sort / a selection of the header
      th.appendChild(g);
    });
  }
  function wireSplit() {
    const bar = document.getElementById("ad-rules-split"), grid = bar && bar.parentElement;
    if (!bar || bar.dataset.ready) return;
    bar.dataset.ready = "1";
    let saved = 0;
    try { saved = Number(localStorage.getItem(SPLIT_KEY)) || 0; } catch (e) { /* none */ }
    const setL = (px) => {
      const max = grid.getBoundingClientRect().width - 280 - 24;
      if (!px) { grid.style.removeProperty("--ad-rules-l"); return 0; }
      px = Math.round(Math.max(320, Math.min(px, max)));
      grid.style.setProperty("--ad-rules-l", px + "px");
      return px;
    };
    const keep = (px) => { try { if (px) localStorage.setItem(SPLIT_KEY, String(px)); else localStorage.removeItem(SPLIT_KEY); } catch (e) { /* session */ } };
    if (saved) setL(saved);
    bar.addEventListener("mousedown", (ev) => {
      ev.preventDefault();
      const left = grid.firstElementChild.getBoundingClientRect(), x0 = ev.clientX, w0 = left.width;
      bar.classList.add("on"); document.body.classList.add("ad-resizing");
      let last = w0;
      const move = (e) => { last = setL(w0 + e.clientX - x0); };
      const up = () => {
        document.removeEventListener("mousemove", move); document.removeEventListener("mouseup", up);
        bar.classList.remove("on"); document.body.classList.remove("ad-resizing"); keep(last);
      };
      document.addEventListener("mousemove", move); document.addEventListener("mouseup", up);
    });
    bar.addEventListener("dblclick", () => { setL(0); keep(0); });
    bar.addEventListener("keydown", (e) => {  // the arrows move the bar (accessibility)
      if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
      e.preventDefault();
      const w = grid.firstElementChild.getBoundingClientRect().width + (e.key === "ArrowLeft" ? -24 : 24);
      keep(setL(w));
    });
  }
  // every table shown in the module gets its grips; the bar of the rules is wired when it appears
  function watchColumns() {
    const root = document.getElementById("admin-view");
    if (!root || root.dataset.colsWatch) return;
    root.dataset.colsWatch = "1";
    const scan = () => { root.querySelectorAll("table.ad-table:not([data-cols-ready])").forEach(sizeTable); wireSplit(); };
    new MutationObserver(scan).observe(root, { childList: true, subtree: true });
    scan();
  }

  // ---- labels (French and English; the other languages fall back to English) -------------------
  const TXT = {
    fr: {
      "mod.admin.desc": "Administration : environnements clients, utilisateurs, rôles, référentiels",
      "tbar.tagline.admin": "Les réglages de l'organisation, au même endroit.",
      "ad.dock": "Administration",
      "ad.g.org": "Organisation", "ad.g.gov": "Gouvernance", "ad.g.platform": "Plateforme",
      "ad.todo": "À traiter", "ad.todo.none": "Rien à traiter : chaque environnement a un administrateur, chaque projet est rangé.",
      "ad.todo.noadmin": "{code} n'a pas d'administrateur actif", "ad.todo.noadmin.do": "Nommer un administrateur",
      "ad.todo.unplaced": "{n} projet(s) sur {t} ne sont rangés dans aucun environnement", "ad.todo.unplaced.do": "Ranger depuis EtapX Manage",
      "ad.todo.nomember": "{n} utilisateur(s) actif(s) sans environnement", "ad.todo.nomember.do": "Voir les utilisateurs",
      "ad.todo.suspended": "{code} est suspendu", "ad.todo.suspended.do": "Ouvrir la fiche",
      "ad.summary": "{envs} environnement(s) actif(s) · {users} utilisateur(s) actif(s) · {placed}/{projects} projet(s) rangé(s) · dernière modification {last}",
      "ad.fs.tags": "Analyse des tags de la maquette numérique",
      "ad.tags.help": "Quand le repérage est libre ou que les tags du modèle 3D ne respectent pas la norme, ces règles disent comment reconnaître ses objets, par domaine : Système (localisations, fonctions), Électrique (équipements, borniers, câbles, fils, connecteurs), Mécanique (rails, plaques de montage, goulottes), Accessoires. Le tag est d'abord lu comme désignations IEC 81346 (si la case est cochée), puis les règles affinent chaque partie (une règle de localisation sur la partie +…, une règle de fonction sur la partie =…), dans l'ordre : la première qui correspond l'emporte (EtapX Model, « Identifier depuis la maquette »).",
      "ad.tags.iec": "Lire les désignations IEC 81346 dans les noms (=FONCTION, +LIEU)", "ad.tags.kw": "Les règles par défaut (mots-clés intégrés : pompe, armoire, salle… ; noms de câbles, de fils et de chemins de câbles ; classement de l'arborescence 3D) s'appliquent type par type : un type d'objet (fil, câble, localisation, fonction…) qui n'a aucune règle active ici garde les règles par défaut ; dès qu'il a une règle, seules les règles de l'environnement sont utilisées pour ce type.",
      "ad.tags.add": "+ Ajouter une règle", "ad.tags.none": "Aucune règle : lecture par défaut (désignations IEC 81346 puis mots-clés).",
      "ad.tags.on": "Active", "ad.tags.kind": "Reconnaître comme", "ad.tags.match": "Si le tag", "ad.tags.pattern": "Motif", "ad.tags.code": "Code",
      "ad.tags.mnemonic": "Mnémonique", "ad.tags.ref": "Fonction de référence", "ad.tags.ref.none": "— selon les mots-clés —", "ad.tags.note": "Commentaire",
      "ad.tags.k.location": "Localisation (+)", "ad.tags.k.function": "Fonction (=)", "ad.tags.k.component": "Composant (sous sa fonction)", "ad.tags.k.ignore": "Objet à ignorer",
      "ad.tags.k.equipment": "Équipement / appareil", "ad.tags.k.terminal_strip": "Bornier", "ad.tags.k.terminal": "Borne", "ad.tags.k.cable": "Câble", "ad.tags.k.wire": "Fil", "ad.tags.k.connector": "Connecteur",
      "ad.tags.k.rail": "Rail", "ad.tags.k.mounting_plate": "Plaque de montage", "ad.tags.k.duct": "Goulotte", "ad.tags.k.accessory": "Accessoire",
      "ad.pot.title": "Électrique › Équipotentielles",
      "ad.hier.title": "Localisation hiérarchique", "ad.hier.help": "Deux règles pour ranger les localisations les unes dans les autres et dire sur quoi chaque objet est monté. Dans EtapX Model, l'analyse montre le résultat et chaque lien peut être corrigé à la main (le choix manuel l'emporte).",
      "ad.hier.contains": "Inclus dans", "ad.hier.contains.help": "Une localisation est incluse dans une autre (salle dans un bâtiment, armoire dans une salle). La propriété « parent » donne le code ou le nom de la localisation qui la contient.",
      "ad.hier.mounted": "Monté sur", "ad.hier.mounted.help": "Un objet métier ou une localisation est monté sur un autre objet ou une localisation (appareil sur un rail, rail sur une plaque, armoire sur un socle). La propriété donne le nom ou le code du support.",
      "ad.hier.prop": "Propriété du jumeau numérique", "ad.hier.prop.ph.contains": "ex. semantique.parent", "ad.hier.prop.ph.mounted": "ex. semantique.support",
      "ad.hier.tree": "sinon, l'arborescence de la maquette 3D (l'élément au-dessus)", "ad.hier.on": "Règle active",
      "ad.pot.help": "Calcul des équipotentielles à partir des tags des fils et câbles de la maquette, comme EtapX Schematic le fait sur le schéma : les fils qui se touchent forment un potentiel, un potentiel ne traverse jamais un appareil. Les règles lisent le numéro de fil, les extrémités, les ponts et le nom du potentiel ; un type sans règle garde sa règle par défaut (ex. FIL_1713_+ARMX/K1:1_vers_+ARMX/X1:5).",
      "ad.pot.always": "Toujours : deux fils sur la même borne forment un seul potentiel.",
      "ad.pot.same": "Même numéro de fil = même potentiel (tronçons d'un même fil)", "ad.pot.feed": "Borne de bornier traversante : ses deux côtés (X1:5.A / X1:5.B) forment un seul potentiel",
      "ad.pot.k.number": "Numéro de fil", "ad.pot.k.endpoints": "Extrémités (de → vers)", "ad.pot.k.bridge": "Pont / shunt / peigne", "ad.pot.k.name": "Nom du potentiel",
      "ad.pot.kh.number": "Groupe (?P<num>…) ou la correspondance entière", "ad.pot.kh.endpoints": "Expression régulière avec (?P<from>…) et (?P<to>…) : appareil:borne, éventuellement +LOC/…",
      "ad.pot.kh.bridge": "Reconnaît l'objet ; ses extrémités : groupes from / to, sinon les règles Extrémités", "ad.pot.kh.name": "Le nom donné au potentiel des fils reconnus",
      "ad.pot.name": "Nom", "ad.pot.add": "+ Ajouter une règle d'équipotentielle", "ad.pot.none": "Aucune règle : règles par défaut (numéro FIL_n, extrémités « _vers_ », ponts PONT / SHUNT / PEIGNE, noms PE, N, L1…).",
      "ad.pot.res": "{n} équipotentielle(s) · {w} fil(s) · {b} pont(s) · {i} anomalie(s)", "ad.pot.c.pot": "Potentiel", "ad.pot.c.wires": "Fils", "ad.pot.c.terms": "Bornes",
      "ad.pot.c.issues": "Anomalies", "ad.pot.via.P": "règle {n}", "ad.pot.via.default": "règle par défaut", "ad.pot.via.builtin": "nom reconnu dans les tags", "ad.pot.via.number": "numéro de fil majoritaire", "ad.pot.via.id": "aucun nom trouvé",
      "ad.pot.why.name": "Nom : {n} ({v})", "ad.pot.why.alone": "Fil seul (aucune borne partagée)",
      "ad.tags.d.system": "Système", "ad.tags.d.electric": "Électrique", "ad.tags.d.mechanic": "Mécanique", "ad.tags.d.accessory": "Accessoires",
      "ad.tags.dh.accessory": "Accessoires (butées, embouts, repères, presse-étoupes, visserie, portes, capots…) : un domaine au même niveau que Mécanique, écarté de l'identification des fonctions et localisations. Appliquées après les règles Mécanique, dans l'ordre A1, A2…, aux objets pas encore qualifiés ; {Localisation(+)} / {Fonction(=)} comme en Électrique.",
      "ad.tags.dh.system": "Localisations (+) et fonctions (=), et objets à ignorer. Appliquées en premier, à chaque partie IEC 81346 du tag : un objet qualifié ici n'est plus vu par les règles Électrique et Mécanique.",
      "ad.tags.dh.electric": "Équipements, borniers, câbles, fils, connecteurs : jamais une fonction ni une localisation (un équipement est un composant de sa fonction). Appliquées en dernier, après les règles Mécanique et Accessoire, aux objets pas encore qualifiés, dans l'ordre E1, E2… : un objet qualifié par une règle n'est plus vu par les suivantes. Dans le motif, {Localisation(+)} / {Fonction(=)} = le nom d'une localisation / fonction trouvée.",
      "ad.tags.dh.mechanic": "Rails, plaques de montage, goulottes : écartés de l'identification des fonctions et localisations. Appliquées en premier après les règles Système, dans l'ordre M1, M2…, aux objets pas encore qualifiés ; {Localisation(+)} / {Fonction(=)} comme en Électrique.",
      "ad.tags.ph.location": "Localisation(+)", "ad.tags.ph.function": "Fonction(=)", "ad.tags.ph.ins": "Insérer {x} : le nom de l'une des localisations / fonctions trouvées par les règles Système",
      "ad.tags.ph.value": "{p} = {v}",
      "ad.tags.err.empty": "Règle {n} ({d}) : le motif est obligatoire.",
      "ad.tags.err.empty.short": "Le motif est obligatoire.",
      "ad.tags.src.tag": "Tag", "ad.tags.src.prop": "Propriété du jumeau numérique",
      "ad.tags.op.and": "ET", "ad.tags.op.or": "OU", "ad.tags.cond.add": "+ Condition (ET / OU)", "ad.tags.cond.del": "Supprimer cette condition",
      "ad.tags.cond.tip": "Combiner plusieurs conditions : ET avant OU, comme d'habitude ; les parenthèses changent l'ordre",
      "ad.tags.paren.l": "Parenthèses ouvrantes avant la condition", "ad.tags.paren.r": "Parenthèses fermantes après la condition",
      "ad.tags.paren.bad": "Parenthèses : {o} « ( » pour {c} « ) »", "ad.tags.src.tip": "Ce que la règle lit : le nom (tag) de l'objet, ou une propriété de l'objet dans le jumeau numérique (extras glTF du GLB)",
      "ad.tags.prop.ph": "semantique.typeObjet", "ad.tags.prop.tip": "Chemin de la propriété dans le GLB (extras glTF, clés séparées par des points ; majuscules ignorées)",
      "ad.tags.prop.why": "propriété du jumeau numérique {p} = « {v} »", "ad.tags.prop.none": "propriétés du jumeau numérique : {p}",
      "ad.tags.add.in": "+ Ajouter une règle {d}",
      "ad.tags.sub": "Sous-catégories", "ad.tags.sub.ph": "Nouvelle sous-catégorie (ex. Disjoncteurs)", "ad.tags.sub.add": "+ Ajouter", "ad.tags.k.new": "+ Nouvelle catégorie…", "ad.tags.k.new.prompt": "Nom de la nouvelle catégorie (domaine {d}) :",
      "ad.tags.sub.tip": "Sous-catégorie de l'organisation : ses propres règles (choisissez-la dans « Reconnaître comme ») ; {n} règle(s). Double-clic : renommer.",
      "ad.tags.sub.del": "Supprimer la sous-catégorie", "ad.tags.sub.used": "Utilisée par des règles : changez d'abord leur catégorie",
      "ad.tags.sub.dup": "Cette sous-catégorie existe déjà", "ad.tags.sub.rename": "Nouveau nom de la sous-catégorie :",
      "ad.tags.m.prefix": "commence par", "ad.tags.m.suffix": "finit par", "ad.tags.m.contains": "contient", "ad.tags.m.regex": "expression régulière",
      "ad.tags.c.tag": "repris du tag", "ad.tags.c.prop": "propriété du jumeau numérique",
      "ad.tags.strip": "Bornier", "ad.tags.strip.expr": "expression sur le tag", "ad.tags.strip.prop": "propriété du jumeau numérique",
      "ad.tags.strip.prop.ph": "ex. semantique.groupeAssemblage", "ad.tags.strip.ph": "expression, ex. \\+ARM(?P<strip>[A-Z]\\d+-\\d+)-",
      "ad.tags.strip.tip": "Expression régulière sur le tag de la borne : le groupe « strip » (ou le 1er groupe) donne son bornier. Les bornes d'un même bornier le font proposer dans l'identification s'il n'existe pas dans la maquette.",
      "ad.tags.strip.why": "bornier « {s} »",
      "ad.tags.c.prop.tip": "Propriété du jumeau numérique dont la valeur devient le code de l'objet (sans cette propriété : le tag)", "ad.tags.c.why": "code : propriété {p} = « {v} »", "ad.tags.c.generate": "généré",
      "ad.tags.pattern.ph": "ex. LOC-, _MTR, pompe, ^F_(?P<code>[A-Z]+\\d+)", "ad.tags.regex.help": "Expression régulière : le groupe nommé « code » (ou le 1er groupe) donne le code.",
      "ad.tags.up": "Monter", "ad.tags.down": "Descendre", "ad.tags.del": "Supprimer la règle",
      "ad.tags.test": "Tester les règles", "ad.tags.test.help": "Teste les règles affichées (même non enregistrées) sur des tags saisis, un par ligne, ou sur la maquette 3D d'un projet de l'environnement.",
      "ad.tags.test.names": "Tags à tester", "ad.tags.test.project": "ou la maquette d'un projet", "ad.tags.test.typed": "— les tags saisis —", "ad.tags.test.run": "Tester",
      "ad.tags.r.tag": "Tag", "ad.tags.r.kind": "Reconnu comme", "ad.tags.r.code": "Code", "ad.tags.r.via": "Par",
      "ad.tags.v.rule": "règle {n}", "ad.tags.v.iec": "IEC 81346", "ad.tags.v.keyword": "mot-clé « {k} »", "ad.tags.v.parent": "sous « {p} »", "ad.tags.v.cable": "câble (jamais une fonction ni une localisation)", "ad.tags.r.why": "Justification", "ad.tags.r.why.short": "Pourquoi",
      "ad.tags.j.iec": "IEC 81346 : partie {p}", "ad.tags.j.iecrule": "IEC 81346 : partie {p} → règle {n} ({r}) → {c}", "ad.tags.j.rule": "règle {n} ({r})",
      "ad.tags.k.unrecognized": "non reconnu", "ad.tags.code.auto": "(généré)",
      "ad.tags.counts": "{total} tag(s) : {location} localisation(s), {function} fonction(s), {electric} objet(s) électrique(s), {mechanic} objet(s) mécanique(s), {accessory} accessoire(s), {component} composant(s), {ignore} ignoré(s), {unrecognized} non reconnu(s)",
      "ad.s.rules": "Règles", "ad.s.rules_twin": "Mise à jour du modèle",
      "ad.split.tip": "Glisser pour élargir l'une ou l'autre colonne · double-clic : largeurs d'origine", "ad.col.tip": "Glisser pour changer la largeur · double-clic : largeur d'origine",
      "ad.rcat.model": "Modèle", "ad.rcat.model.tip": "Règles d'EtapX Model", "ad.rcat.manufacturing": "Fabrication", "ad.rcat.manufacturing.tip": "Règles d'EtapX Manufacturing",
      "ad.rcat.empty": "Aucune règle pour l'instant",
      "ad.sub.rules_twin": "Comment lire les tags des maquettes 3D d'un environnement : localisations et fonctions, objets électriques et mécaniques, équipotentielles. Les règles sont propres à chaque environnement et s'appliquent à ses projets.",
      "ad.rules.env": "Environnement", "ad.rules.envlink.pre": "Analyse des tags de la maquette numérique : {n} règle(s) active(s), définies dans",
      "ad.fold.tip": "Plier / déplier", "ad.fs.identity": "Identité", "ad.fs.standards": "Normes et unités", "ad.fs.hosting": "Hébergement et contact", "ad.fs.access": "Accès",
      "ad.s.overview": "Vue d'ensemble", "ad.s.environments": "Environnements", "ad.s.users": "Utilisateurs",
      "ad.s.projects": "Projets", "ad.s.roles": "Rôles et droits", "ad.s.referentials": "Référentiels",
      "ad.s.ai": "Assistant IA", "ad.s.audit": "Journal d'audit",
      "ad.sub.overview": "Les environnements clients, leurs utilisateurs et leurs projets. Les préférences personnelles (thème, langue, affichage) restent dans la roue dentée de la barre de titre.",
      "ad.sub.environments": "Un environnement par client (ou interne, démo, test) : ses réglages s'appliquent à ses projets.",
      "ad.sub.users": "Une personne = une adresse e-mail, avec un rôle par environnement.",
      "ad.sub.projects": "Chaque projet est rangé dans un environnement client.",
      "ad.sub.roles": "Les rôles de l'organisation et leurs droits par module : créez-en, modifiez-les, supprimez ceux qui ne servent pas. Ils sont déclarés : ils seront appliqués avec la connexion (IdP / SSO).",
      "ad.sub.referentials": "Ce sur quoi s'appuie le travail de l'organisation. Chaque référentiel se modifie dans son module.",
      "ad.sub.ai": "Moteur et clés de l'assistant. Les clés ne sont jamais affichées ni renvoyées au navigateur.",
      "ad.sub.audit": "Chaque modification d'administration : qui, quand, quoi (avant → après).",
      "ad.declared": "Pas encore de connexion : les rôles sont déclarés, pas appliqués. Le journal enregistre l'identité saisie dans la barre de titre.",
      "ad.t.envs": "Environnements actifs", "ad.t.users": "Utilisateurs actifs", "ad.t.placed": "Projets rangés", "ad.t.last": "Dernière modification",
      "ad.you": "Vous", "ad.you.none": "Votre identité ({email}) n'a pas encore de compte.", "ad.you.noid": "Saisissez votre identité (avatar de la barre de titre) pour vous retrouver ici.",
      "ad.you.create": "Créer mon compte",
      "ad.new.env": "Nouvel environnement", "ad.new.user": "Nouvel utilisateur", "ad.new.role": "Nouveau rôle",
      "ad.role.name": "Nom du rôle", "ad.role.desc": "Description", "ad.role.id": "ID du rôle",
      "ad.role.id.help": "Identifiant technique : a-z, chiffres, - ou _ (ex. cableur). Il ne change plus après la création.",
      "ad.role.id.fixed": "Immuable : les adhésions et le journal y font référence.", "ad.role.names": "Nom", "ad.role.names.help": "Le nom se saisit dans la langue courante ({l}) et se modifie sans toucher à l'ID ; les autres langues sont facultatives.", "ad.role.names.req": "Donnez un nom au rôle.", "ad.role.langs.tip": "Langues renseignées — {l}", "ad.role.copy": "Partir des droits de", "ad.role.copy.none": "— aucun droit —",
      "ad.role.rights": "Droits par module", "ad.role.members": "Attribué à {n} membre(s)", "ad.role.system": "Rôle système : tous les droits, toujours présent (il gère EtapX Admin). Seuls son nom et sa description se modifient.",
      "ad.role.used": "Attribué à des membres : donnez-leur un autre rôle avant de le supprimer.", "ad.role.edit.tip": "Ouvrir la fiche du rôle",
      "ad.confirm.delete.role": "Supprimer le rôle {name} ?", "ad.role.builtin": "Rôle de départ",
      "ad.env.projects.hint": "Un projet se range dans un environnement depuis sa fiche dans EtapX Manage (avec, au choix, tous ses sous-projets).",
      "ad.c.code": "Code", "ad.c.name": "Nom", "ad.c.kind": "Type", "ad.c.status": "Statut", "ad.c.projects": "Projets",
      "ad.c.members": "Membres", "ad.c.admins": "Admins", "ad.c.email": "E-mail", "ad.c.envs": "Environnements",
      "ad.c.project": "Projet", "ad.c.env": "Environnement", "ad.c.module": "Module", "ad.c.when": "Quand", "ad.c.who": "Qui",
      "ad.c.what": "Action", "ad.c.target": "Objet", "ad.c.detail": "Détail",
      "ad.kind.client": "Client", "ad.kind.internal": "Interne", "ad.kind.demo": "Démo", "ad.kind.test": "Test",
      "ad.st.active": "Actif", "ad.st.suspended": "Suspendu", "ad.st.archived": "Archivé", "ad.st.disabled": "Désactivé",
      "ad.f.language": "Langue par défaut", "ad.f.units": "Unités", "ad.f.standard": "Normes", "ad.f.designation": "Repérage",
      "ad.f.region": "Hébergement des données", "ad.f.contact": "Contact", "ad.f.contact_email": "E-mail du contact", "ad.f.notes": "Notes",
      "ad.f.modules": "Modules ouverts", "ad.f.ai": "Assistant IA autorisé",
      "ad.units.metric": "Métriques (mm, mm²)", "ad.units.imperial": "Impériales (in, AWG)",
      "ad.std.iec": "IEC / EN", "ad.std.nfpa": "NFPA 79 / UL", "ad.std.iec_nfpa": "IEC + NFPA",
      "ad.des.iec81346": "IEC 81346 (=, +, -)", "ad.des.din40719": "DIN 40719", "ad.des.free": "Libre",
      "ad.reg.eu": "Europe", "ad.reg.us": "États-Unis", "ad.reg.apac": "Asie-Pacifique", "ad.reg.onprem": "Sur site (client)",
      "ad.role.admin": "Administrateur", "ad.role.lead": "Responsable de projet", "ad.role.engineer": "Ingénieur",
      "ad.role.reviewer": "Relecteur", "ad.role.viewer": "Lecteur",
      "ad.lvl.none": "Aucun accès", "ad.lvl.read": "Lecture", "ad.lvl.write": "Écriture", "ad.lvl.admin": "Administration",
      "ad.m.annotations": "Annotations", "ad.m.admin": "EtapX Admin",
      "ad.memberships": "Rôles par environnement", "ad.add.membership": "+ Ajouter un environnement", "ad.remove": "Retirer",
      "ad.env.members": "Membres", "ad.env.projects": "Projets", "ad.env.none.members": "Aucun membre.", "ad.env.none.projects": "Aucun projet.",
      "ad.env.add.project": "Ranger un projet ici…",
      "ad.dirty": "Modifications non enregistrées", "ad.save": "Enregistrer", "ad.cancel": "Annuler", "ad.create": "Créer",
      "ad.delete": "Supprimer", "ad.archive": "Archiver", "ad.close": "Fermer",
      "ad.confirm.delete.env": "Supprimer l'environnement {code} ? Il est vide (aucun projet, aucun membre).",
      "ad.confirm.delete.user": "Supprimer le compte de {name} ? Le journal garde la trace de ses modifications.",
      "ad.confirm.leave": "Des modifications ne sont pas enregistrées. Les abandonner ?",
      "ad.saved": "Enregistré.", "ad.created": "Créé.", "ad.deleted": "Supprimé.", "ad.placed": "Projet rangé dans {env}.", "ad.unplaced": "Projet retiré de son environnement.",
      "ad.none": "Aucun", "ad.noenv": "— aucun —", "ad.empty.envs": "Aucun environnement. Créez le premier.", "ad.empty.users": "Aucun utilisateur.",
      "ad.empty.audit": "Aucune modification pour l'instant.", "ad.search": "Rechercher…",
      "ad.ref.functions": "Fonctions de référence", "ad.ref.userfns": "Mes fonctions", "ad.ref.parts": "Références matériel",
      "ad.ref.templates": "Modèles de projets", "ad.ref.drc": "Règles DRC ({v})", "ad.ref.open.catalog": "Ouvrir EtapX Catalog",
      "ad.ref.open.manage": "Ouvrir EtapX Manage", "ad.ref.packs": "Bibliothèques",
      "ad.ai.backend": "Moteur", "ad.ai.model": "Modèle", "ad.ai.key": "Clé Anthropic", "ad.ai.key.yes": "configurée ({src})", "ad.ai.key.no": "non configurée",
      "ad.ai.litellm": "LiteLLM", "ad.ai.whisper": "Dictée (Whisper)", "ad.ai.configured": "configuré", "ad.ai.notconfigured": "non configuré",
      "ad.ai.where": "Emplacement actuel : {file} — sur le serveur, hors de la base. Pour le cloud, ces secrets iront dans un coffre par environnement (lot suivant).",
      "ad.ai.open": "Modifier les réglages de l'assistant",
      "ad.act.created": "Création", "ad.act.updated": "Modification", "ad.act.deleted": "Suppression", "ad.act.placed": "Rangement",
      "ad.k.environment": "Environnement", "ad.k.user": "Utilisateur", "ad.k.project": "Projet", "ad.k.role": "Rôle", "ad.k.all": "Tout",
      "ad.err": "Erreur : {msg}", "ad.stale": "Modifié entre-temps par quelqu'un d'autre : la fiche a été rechargée.",
    },
    en: {
      "mod.admin.desc": "Administration: customer environments, users, roles, referentials",
      "tbar.tagline.admin": "The organisation's settings, in one place.",
      "ad.dock": "Administration",
      "ad.g.org": "Organisation", "ad.g.gov": "Governance", "ad.g.platform": "Platform",
      "ad.todo": "To do", "ad.todo.none": "Nothing to do: every environment has an administrator, every project is filed.",
      "ad.todo.noadmin": "{code} has no active administrator", "ad.todo.noadmin.do": "Name an administrator",
      "ad.todo.unplaced": "{n} of {t} project(s) are filed in no environment", "ad.todo.unplaced.do": "File them from EtapX Manage",
      "ad.todo.nomember": "{n} active user(s) without an environment", "ad.todo.nomember.do": "See the users",
      "ad.todo.suspended": "{code} is suspended", "ad.todo.suspended.do": "Open the sheet",
      "ad.summary": "{envs} active environment(s) · {users} active user(s) · {placed}/{projects} project(s) filed · last change {last}",
      "ad.fs.tags": "Digital twin tag analysis",
      "ad.tags.help": "When the designation is free, or the tags of the 3D model do not follow the standard, these rules say how to recognise its objects, by domain: System (locations, functions), Electric (equipment, terminal strips, cables, wires, connectors), Mechanic (rails, mounting plates, cable channels), Accessories. The tag is first read as IEC 81346 designations (if ticked), then the rules refine each part (a location rule on the +… part, a function rule on the =… part), in order: the first one that matches wins (EtapX Model, “Identify from the model”).",
      "ad.tags.iec": "Read IEC 81346 designations in names (=FUNCTION, +LOCATION)", "ad.tags.kw": "The default rules (built-in keywords: pump, cabinet, room…; cable, wire and cable tray names; classes of the 3D tree) apply kind by kind: a kind of object (wire, cable, location, function…) with no active rule here keeps the default rules; as soon as it has one, only the rules of the environment are used for that kind.",
      "ad.tags.add": "+ Add a rule", "ad.tags.none": "No rule: default reading (IEC 81346 designations, then keywords).",
      "ad.tags.on": "Active", "ad.tags.kind": "Recognise as", "ad.tags.match": "If the tag", "ad.tags.pattern": "Pattern", "ad.tags.code": "Code",
      "ad.tags.mnemonic": "Mnemonic", "ad.tags.ref": "Reference function", "ad.tags.ref.none": "— from the keywords —", "ad.tags.note": "Comment",
      "ad.tags.k.location": "Location (+)", "ad.tags.k.function": "Function (=)", "ad.tags.k.component": "Component (under its function)", "ad.tags.k.ignore": "Object to ignore",
      "ad.tags.k.equipment": "Equipment / device", "ad.tags.k.terminal_strip": "Terminal strip", "ad.tags.k.terminal": "Terminal", "ad.tags.k.cable": "Cable", "ad.tags.k.wire": "Wire", "ad.tags.k.connector": "Connector",
      "ad.tags.k.rail": "Rail", "ad.tags.k.mounting_plate": "Mounting plate", "ad.tags.k.duct": "Cable channel", "ad.tags.k.accessory": "Accessory",
      "ad.pot.title": "Electric › Equipotentials",
      "ad.hier.title": "Hierarchical location", "ad.hier.help": "Two rules to nest the locations in one another and say what each object is mounted on. In EtapX Model, the analysis shows the result and each link can be corrected by hand (the manual choice wins).",
      "ad.hier.contains": "Included in", "ad.hier.contains.help": "A location is included in another one (room in a building, cabinet in a room). The “parent” property gives the code or the name of the location that contains it.",
      "ad.hier.mounted": "Mounted on", "ad.hier.mounted.help": "A business object or a location is mounted on another object or a location (device on a rail, rail on a plate, cabinet on a plinth). The property gives the name or the code of the support.",
      "ad.hier.prop": "Digital Twin property", "ad.hier.prop.ph.contains": "e.g. semantique.parent", "ad.hier.prop.ph.mounted": "e.g. semantique.support",
      "ad.hier.tree": "else, the tree of the 3D model (the element above)", "ad.hier.on": "Rule enabled",
      "ad.pot.help": "Computes the equipotentials from the tags of the wires and cables of the model, as EtapX Schematic does on the schematic: wires that touch are one potential, a potential never runs through a device. The rules read the wire number, the ends, the bridges and the name of the potential; a kind with no rule keeps its default rule (e.g. FIL_1713_+ARMX/K1:1_vers_+ARMX/X1:5).",
      "ad.pot.always": "Always: two wires on the same terminal are one potential.",
      "ad.pot.same": "Same wire number = same potential (segments of one wire)", "ad.pot.feed": "Feed-through terminal of a terminal strip: its two sides (X1:5.A / X1:5.B) are one potential",
      "ad.pot.k.number": "Wire number", "ad.pot.k.endpoints": "Ends (from → to)", "ad.pot.k.bridge": "Bridge / shunt / comb", "ad.pot.k.name": "Potential name",
      "ad.pot.kh.number": "Group (?P<num>…) or the whole match", "ad.pot.kh.endpoints": "Regular expression with (?P<from>…) and (?P<to>…): device:terminal, optionally +LOC/…",
      "ad.pot.kh.bridge": "Recognises the object; its ends: groups from / to, else the Ends rules", "ad.pot.kh.name": "The name given to the potential of the wires recognised",
      "ad.pot.name": "Name", "ad.pot.add": "+ Add an equipotential rule", "ad.pot.none": "No rule: default rules (number FIL_n, ends “_vers_”, bridges PONT / SHUNT / PEIGNE, names PE, N, L1…).",
      "ad.pot.res": "{n} equipotential(s) · {w} wire(s) · {b} bridge(s) · {i} issue(s)", "ad.pot.c.pot": "Potential", "ad.pot.c.wires": "Wires", "ad.pot.c.terms": "Terminals",
      "ad.pot.c.issues": "Issues", "ad.pot.via.P": "rule {n}", "ad.pot.via.default": "default rule", "ad.pot.via.builtin": "name found in the tags", "ad.pot.via.number": "most frequent wire number", "ad.pot.via.id": "no name found",
      "ad.pot.why.name": "Name: {n} ({v})", "ad.pot.why.alone": "Single wire (no shared terminal)",
      "ad.tags.d.system": "System", "ad.tags.d.electric": "Electric", "ad.tags.d.mechanic": "Mechanic", "ad.tags.d.accessory": "Accessories",
      "ad.tags.dh.accessory": "Accessories (end stops, ferrules, markers, cable glands, screws, doors, covers…): a domain at the level of Mechanic, left out of the identification of functions and locations. Applied after the Mechanic rules, in the order A1, A2…, to the objects not qualified yet; {Location(+)} / {Function(=)} as in Electric.",
      "ad.tags.dh.system": "Locations (+) and functions (=), and objects to ignore. Applied first, to each IEC 81346 part of the tag: an object qualified here is no longer seen by the Electric and Mechanic rules.",
      "ad.tags.dh.electric": "Equipment, terminal strips, cables, wires, connectors: never a function nor a location (an equipment is a component of its function). Applied last, after the Mechanic and Accessory rules, to the objects not qualified yet, in the order E1, E2…: an object qualified by a rule is no longer seen by the next ones. In the pattern, {Location(+)} / {Function(=)} = the name of a location / function found.",
      "ad.tags.dh.mechanic": "Rails, mounting plates, cable channels: left out of the identification of functions and locations. Applied first after the System rules, in the order M1, M2…, to the objects not qualified yet; {Location(+)} / {Function(=)} as in Electric.",
      "ad.tags.ph.location": "Location(+)", "ad.tags.ph.function": "Function(=)", "ad.tags.ph.ins": "Insert {x}: the name of one of the locations / functions found by the System rules",
      "ad.tags.ph.value": "{p} = {v}",
      "ad.tags.err.empty": "Rule {n} ({d}): the pattern is required.",
      "ad.tags.err.empty.short": "The pattern is required.",
      "ad.tags.src.tag": "Tag", "ad.tags.src.prop": "Digital Twin property",
      "ad.tags.op.and": "AND", "ad.tags.op.or": "OR", "ad.tags.cond.add": "+ Condition (AND / OR)", "ad.tags.cond.del": "Remove this condition",
      "ad.tags.cond.tip": "Combine several conditions: AND before OR, as usual; parentheses change the order",
      "ad.tags.paren.l": "Opening parentheses before the condition", "ad.tags.paren.r": "Closing parentheses after the condition",
      "ad.tags.paren.bad": "Parentheses: {o} “(” for {c} “)”", "ad.tags.src.tip": "What the rule reads: the name (tag) of the object, or a property of the object in the digital twin (glTF extras of the GLB)",
      "ad.tags.prop.ph": "semantique.typeObjet", "ad.tags.prop.tip": "Path of the property in the GLB (glTF extras, keys separated by dots; letter case ignored)",
      "ad.tags.prop.why": "Digital Twin property {p} = “{v}”", "ad.tags.prop.none": "Digital Twin properties: {p}",
      "ad.tags.add.in": "+ Add a {d} rule",
      "ad.tags.sub": "Sub-categories", "ad.tags.sub.ph": "New sub-category (e.g. Circuit breakers)", "ad.tags.sub.add": "+ Add", "ad.tags.k.new": "+ New category…", "ad.tags.k.new.prompt": "Name of the new category ({d} domain):",
      "ad.tags.sub.tip": "Sub-category of the organisation: rules of its own (pick it in “Recognise as”); {n} rule(s). Double-click: rename.",
      "ad.tags.sub.del": "Remove the sub-category", "ad.tags.sub.used": "Used by rules: change their category first",
      "ad.tags.sub.dup": "This sub-category already exists", "ad.tags.sub.rename": "New name of the sub-category:",
      "ad.tags.m.prefix": "starts with", "ad.tags.m.suffix": "ends with", "ad.tags.m.contains": "contains", "ad.tags.m.regex": "regular expression",
      "ad.tags.c.tag": "taken from the tag", "ad.tags.c.prop": "Digital Twin property",
      "ad.tags.strip": "Terminal strip", "ad.tags.strip.expr": "expression on the tag", "ad.tags.strip.prop": "Digital Twin property",
      "ad.tags.strip.prop.ph": "e.g. semantique.groupeAssemblage", "ad.tags.strip.ph": "expression, e.g. \\+ARM(?P<strip>[A-Z]\\d+-\\d+)-",
      "ad.tags.strip.tip": "Regular expression on the tag of the terminal: the group “strip” (or the 1st group) gives its terminal strip. The terminals of one strip have it proposed by the identification when the model has no object for it.",
      "ad.tags.strip.why": "terminal strip “{s}”",
      "ad.tags.c.prop.tip": "Digital Twin property whose value becomes the code of the object (without this property: the tag)", "ad.tags.c.why": "code: property {p} = “{v}”", "ad.tags.c.generate": "generated",
      "ad.tags.pattern.ph": "e.g. LOC-, _MTR, pump, ^F_(?P<code>[A-Z]+\\d+)", "ad.tags.regex.help": "Regular expression: the named group “code” (or the 1st group) gives the code.",
      "ad.tags.up": "Move up", "ad.tags.down": "Move down", "ad.tags.del": "Delete the rule",
      "ad.tags.test": "Test the rules", "ad.tags.test.help": "Tests the rules shown (even unsaved) on typed tags, one per line, or on the 3D model of a project of the environment.",
      "ad.tags.test.names": "Tags to test", "ad.tags.test.project": "or the model of a project", "ad.tags.test.typed": "— the typed tags —", "ad.tags.test.run": "Test",
      "ad.tags.r.tag": "Tag", "ad.tags.r.kind": "Recognised as", "ad.tags.r.code": "Code", "ad.tags.r.via": "By",
      "ad.tags.v.rule": "rule {n}", "ad.tags.v.iec": "IEC 81346", "ad.tags.v.keyword": "keyword “{k}”", "ad.tags.v.parent": "under “{p}”", "ad.tags.v.cable": "cable (never a function nor a location)", "ad.tags.r.why": "Justification", "ad.tags.r.why.short": "Why",
      "ad.tags.j.iec": "IEC 81346: part {p}", "ad.tags.j.iecrule": "IEC 81346: part {p} → rule {n} ({r}) → {c}", "ad.tags.j.rule": "rule {n} ({r})",
      "ad.tags.k.unrecognized": "not recognised", "ad.tags.code.auto": "(generated)",
      "ad.tags.counts": "{total} tag(s): {location} location(s), {function} function(s), {electric} electrical object(s), {mechanic} mechanical object(s), {accessory} accessory(ies), {component} component(s), {ignore} ignored, {unrecognized} not recognised",
      "ad.s.rules": "Rules", "ad.s.rules_twin": "Model update",
      "ad.split.tip": "Drag to widen one column or the other · double-click: original widths", "ad.col.tip": "Drag to change the width · double-click: original width",
      "ad.rcat.model": "Model", "ad.rcat.model.tip": "Rules of EtapX Model", "ad.rcat.manufacturing": "Manufacturing", "ad.rcat.manufacturing.tip": "Rules of EtapX Manufacturing",
      "ad.rcat.empty": "No rules yet",
      "ad.sub.rules_twin": "How the tags of the 3D models of an environment are read: locations and functions, electrical and mechanical objects, equipotentials. The rules belong to each environment and apply to its projects.",
      "ad.rules.env": "Environment", "ad.rules.envlink.pre": "Digital twin tag analysis: {n} active rule(s), defined in",
      "ad.fold.tip": "Fold / unfold", "ad.fs.identity": "Identity", "ad.fs.standards": "Standards and units", "ad.fs.hosting": "Hosting and contact", "ad.fs.access": "Access",
      "ad.s.overview": "Overview", "ad.s.environments": "Environments", "ad.s.users": "Users",
      "ad.s.projects": "Projects", "ad.s.roles": "Roles and rights", "ad.s.referentials": "Referentials",
      "ad.s.ai": "AI assistant", "ad.s.audit": "Audit log",
      "ad.sub.overview": "Customer environments, their users and their projects. Personal preferences (theme, language, display) stay in the gear of the title bar.",
      "ad.sub.environments": "One environment per customer (or internal, demo, test): its settings apply to its projects.",
      "ad.sub.users": "One person = one e-mail address, with one role per environment.",
      "ad.sub.projects": "Each project is filed in a customer environment.",
      "ad.sub.roles": "The organisation's roles and their rights per module: create some, change them, delete the unused ones. They are declared: they will be enforced with sign-in (IdP / SSO).",
      "ad.sub.referentials": "What the organisation's work is built on. Each referential is edited in its module.",
      "ad.sub.ai": "Engine and keys of the assistant. Keys are never shown nor sent back to the browser.",
      "ad.sub.audit": "Every administrative change: who, when, what (before → after).",
      "ad.declared": "No sign-in yet: roles are declared, not enforced. The log records the identity entered in the title bar.",
      "ad.t.envs": "Active environments", "ad.t.users": "Active users", "ad.t.placed": "Projects filed", "ad.t.last": "Last change",
      "ad.you": "You", "ad.you.none": "Your identity ({email}) has no account yet.", "ad.you.noid": "Enter your identity (avatar of the title bar) to find yourself here.",
      "ad.you.create": "Create my account",
      "ad.new.env": "New environment", "ad.new.user": "New user", "ad.new.role": "New role",
      "ad.role.name": "Role name", "ad.role.desc": "Description", "ad.role.id": "Role ID",
      "ad.role.id.help": "Technical identifier: a-z, digits, - or _ (e.g. wiring_tech). It never changes after creation.",
      "ad.role.id.fixed": "Immutable: memberships and the log refer to it.", "ad.role.names": "Name", "ad.role.names.help": "The name is typed in the current language ({l}) and changes without touching the ID; the other languages are optional.", "ad.role.names.req": "Give the role a name.", "ad.role.langs.tip": "Languages filled in — {l}", "ad.role.copy": "Start from the rights of", "ad.role.copy.none": "— no right —",
      "ad.role.rights": "Rights per module", "ad.role.members": "Given to {n} member(s)", "ad.role.system": "System role: every right, always there (it manages EtapX Admin). Only its name and description can change.",
      "ad.role.used": "Given to members: give them another role before deleting it.", "ad.role.edit.tip": "Open the role sheet",
      "ad.confirm.delete.role": "Delete the role {name}?", "ad.role.builtin": "Starting role",
      "ad.env.projects.hint": "A project is filed in an environment from its sheet in EtapX Manage (optionally with all its sub-projects).",
      "ad.c.code": "Code", "ad.c.name": "Name", "ad.c.kind": "Type", "ad.c.status": "Status", "ad.c.projects": "Projects",
      "ad.c.members": "Members", "ad.c.admins": "Admins", "ad.c.email": "E-mail", "ad.c.envs": "Environments",
      "ad.c.project": "Project", "ad.c.env": "Environment", "ad.c.module": "Module", "ad.c.when": "When", "ad.c.who": "Who",
      "ad.c.what": "Action", "ad.c.target": "Object", "ad.c.detail": "Detail",
      "ad.kind.client": "Customer", "ad.kind.internal": "Internal", "ad.kind.demo": "Demo", "ad.kind.test": "Test",
      "ad.st.active": "Active", "ad.st.suspended": "Suspended", "ad.st.archived": "Archived", "ad.st.disabled": "Disabled",
      "ad.f.language": "Default language", "ad.f.units": "Units", "ad.f.standard": "Standards", "ad.f.designation": "Designation",
      "ad.f.region": "Data hosting", "ad.f.contact": "Contact", "ad.f.contact_email": "Contact e-mail", "ad.f.notes": "Notes",
      "ad.f.modules": "Modules open", "ad.f.ai": "AI assistant allowed",
      "ad.units.metric": "Metric (mm, mm²)", "ad.units.imperial": "Imperial (in, AWG)",
      "ad.std.iec": "IEC / EN", "ad.std.nfpa": "NFPA 79 / UL", "ad.std.iec_nfpa": "IEC + NFPA",
      "ad.des.iec81346": "IEC 81346 (=, +, -)", "ad.des.din40719": "DIN 40719", "ad.des.free": "Free",
      "ad.reg.eu": "Europe", "ad.reg.us": "United States", "ad.reg.apac": "Asia-Pacific", "ad.reg.onprem": "On premises (customer)",
      "ad.role.admin": "Administrator", "ad.role.lead": "Project lead", "ad.role.engineer": "Engineer",
      "ad.role.reviewer": "Reviewer", "ad.role.viewer": "Viewer",
      "ad.lvl.none": "No access", "ad.lvl.read": "Read", "ad.lvl.write": "Write", "ad.lvl.admin": "Administer",
      "ad.m.annotations": "Annotations", "ad.m.admin": "EtapX Admin",
      "ad.memberships": "Roles per environment", "ad.add.membership": "+ Add an environment", "ad.remove": "Remove",
      "ad.env.members": "Members", "ad.env.projects": "Projects", "ad.env.none.members": "No member.", "ad.env.none.projects": "No project.",
      "ad.env.add.project": "File a project here…",
      "ad.dirty": "Unsaved changes", "ad.save": "Save", "ad.cancel": "Cancel", "ad.create": "Create",
      "ad.delete": "Delete", "ad.archive": "Archive", "ad.close": "Close",
      "ad.confirm.delete.env": "Delete the environment {code}? It is empty (no project, no member).",
      "ad.confirm.delete.user": "Delete the account of {name}? The log keeps the trace of their changes.",
      "ad.confirm.leave": "Some changes are not saved. Discard them?",
      "ad.saved": "Saved.", "ad.created": "Created.", "ad.deleted": "Deleted.", "ad.placed": "Project filed in {env}.", "ad.unplaced": "Project taken out of its environment.",
      "ad.none": "None", "ad.noenv": "— none —", "ad.empty.envs": "No environment. Create the first one.", "ad.empty.users": "No user.",
      "ad.empty.audit": "No change yet.", "ad.search": "Search…",
      "ad.ref.functions": "Reference functions", "ad.ref.userfns": "My functions", "ad.ref.parts": "Parts",
      "ad.ref.templates": "Project templates", "ad.ref.drc": "DRC rules ({v})", "ad.ref.open.catalog": "Open EtapX Catalog",
      "ad.ref.open.manage": "Open EtapX Manage", "ad.ref.packs": "Libraries",
      "ad.ai.backend": "Engine", "ad.ai.model": "Model", "ad.ai.key": "Anthropic key", "ad.ai.key.yes": "configured ({src})", "ad.ai.key.no": "not configured",
      "ad.ai.litellm": "LiteLLM", "ad.ai.whisper": "Dictation (Whisper)", "ad.ai.configured": "configured", "ad.ai.notconfigured": "not configured",
      "ad.ai.where": "Current location: {file} — on the server, outside the database. For the cloud, these secrets will go to a vault per environment (next lot).",
      "ad.ai.open": "Edit the assistant settings",
      "ad.act.created": "Created", "ad.act.updated": "Changed", "ad.act.deleted": "Deleted", "ad.act.placed": "Filed",
      "ad.k.environment": "Environment", "ad.k.user": "User", "ad.k.project": "Project", "ad.k.role": "Role", "ad.k.all": "All",
      "ad.err": "Error: {msg}", "ad.stale": "Changed by someone else in the meantime: the sheet was reloaded.",
    },
  };
  // the other languages of the interface (the rest of EtapX Admin falls back to English): the menu, the
  // categories, the domains and the types of the rules, shown in the current language
  const TXT_MORE = {"de": {"ad.pot.title": "Elektrik › Äquipotentiale", "ad.s.rules": "Regeln", "ad.s.rules_twin": "Modellaktualisierung", "ad.g.gov": "Governance", "ad.rcat.model": "Modell", "ad.rcat.model.tip": "Regeln von EtapX Model", "ad.rcat.manufacturing": "Fertigung", "ad.rcat.manufacturing.tip": "Regeln von EtapX Manufacturing", "ad.rcat.empty": "Noch keine Regeln", "ad.tags.d.system": "System", "ad.tags.d.electric": "Elektrik", "ad.tags.d.mechanic": "Mechanik", "ad.tags.d.accessory": "Zubehör", "ad.tags.k.location": "Ort (+)", "ad.tags.k.function": "Funktion (=)", "ad.tags.k.component": "Komponente (unter ihrer Funktion)", "ad.tags.k.ignore": "Zu ignorierendes Objekt", "ad.tags.k.equipment": "Betriebsmittel / Gerät", "ad.tags.k.terminal_strip": "Klemmleiste", "ad.tags.k.terminal": "Klemme", "ad.tags.k.cable": "Kabel", "ad.tags.k.wire": "Ader", "ad.tags.k.connector": "Steckverbinder", "ad.tags.k.rail": "Schiene", "ad.tags.k.mounting_plate": "Montageplatte", "ad.tags.k.duct": "Kabelkanal", "ad.tags.k.accessory": "Zubehör", "ad.tags.k.new": "+ Neue Kategorie…", "ad.tags.k.new.prompt": "Name der neuen Kategorie (Bereich {d}):", "ad.tags.k.unrecognized": "nicht erkannt", "ad.tags.src.tag": "Tag", "ad.tags.src.prop": "Eigenschaft des digitalen Zwillings"},
    "es": {"ad.pot.title": "Eléctrico › Equipotenciales", "ad.s.rules": "Reglas", "ad.s.rules_twin": "Actualización del modelo", "ad.g.gov": "Gobernanza", "ad.rcat.model": "Modelo", "ad.rcat.model.tip": "Reglas de EtapX Model", "ad.rcat.manufacturing": "Fabricación", "ad.rcat.manufacturing.tip": "Reglas de EtapX Manufacturing", "ad.rcat.empty": "Aún no hay reglas", "ad.tags.d.system": "Sistema", "ad.tags.d.electric": "Eléctrico", "ad.tags.d.mechanic": "Mecánico", "ad.tags.d.accessory": "Accesorios", "ad.tags.k.location": "Ubicación (+)", "ad.tags.k.function": "Función (=)", "ad.tags.k.component": "Componente (bajo su función)", "ad.tags.k.ignore": "Objeto a ignorar", "ad.tags.k.equipment": "Equipo / aparato", "ad.tags.k.terminal_strip": "Regleta", "ad.tags.k.terminal": "Borne", "ad.tags.k.cable": "Cable", "ad.tags.k.wire": "Hilo", "ad.tags.k.connector": "Conector", "ad.tags.k.rail": "Carril", "ad.tags.k.mounting_plate": "Placa de montaje", "ad.tags.k.duct": "Canaleta", "ad.tags.k.accessory": "Accesorio", "ad.tags.k.new": "+ Nueva categoría…", "ad.tags.k.new.prompt": "Nombre de la nueva categoría (dominio {d}):", "ad.tags.k.unrecognized": "no reconocido", "ad.tags.src.tag": "Tag", "ad.tags.src.prop": "Propiedad del gemelo digital"},
    "it": {"ad.pot.title": "Elettrico › Equipotenziali", "ad.s.rules": "Regole", "ad.s.rules_twin": "Aggiornamento del modello", "ad.g.gov": "Governance", "ad.rcat.model": "Modello", "ad.rcat.model.tip": "Regole di EtapX Model", "ad.rcat.manufacturing": "Produzione", "ad.rcat.manufacturing.tip": "Regole di EtapX Manufacturing", "ad.rcat.empty": "Ancora nessuna regola", "ad.tags.d.system": "Sistema", "ad.tags.d.electric": "Elettrico", "ad.tags.d.mechanic": "Meccanico", "ad.tags.d.accessory": "Accessori", "ad.tags.k.location": "Ubicazione (+)", "ad.tags.k.function": "Funzione (=)", "ad.tags.k.component": "Componente (sotto la sua funzione)", "ad.tags.k.ignore": "Oggetto da ignorare", "ad.tags.k.equipment": "Apparecchiatura / dispositivo", "ad.tags.k.terminal_strip": "Morsettiera", "ad.tags.k.terminal": "Morsetto", "ad.tags.k.cable": "Cavo", "ad.tags.k.wire": "Filo", "ad.tags.k.connector": "Connettore", "ad.tags.k.rail": "Guida", "ad.tags.k.mounting_plate": "Piastra di montaggio", "ad.tags.k.duct": "Canalina", "ad.tags.k.accessory": "Accessorio", "ad.tags.k.new": "+ Nuova categoria…", "ad.tags.k.new.prompt": "Nome della nuova categoria (dominio {d}):", "ad.tags.k.unrecognized": "non riconosciuto", "ad.tags.src.tag": "Tag", "ad.tags.src.prop": "Proprietà del gemello digitale"},
    "ja": {"ad.pot.title": "電気 › 等電位", "ad.s.rules": "ルール", "ad.s.rules_twin": "モデルの更新", "ad.g.gov": "ガバナンス", "ad.rcat.model": "モデル", "ad.rcat.model.tip": "EtapX Model のルール", "ad.rcat.manufacturing": "製造", "ad.rcat.manufacturing.tip": "EtapX Manufacturing のルール", "ad.rcat.empty": "ルールはまだありません", "ad.tags.d.system": "システム", "ad.tags.d.electric": "電気", "ad.tags.d.mechanic": "機械", "ad.tags.d.accessory": "付属品", "ad.tags.k.location": "場所 (+)", "ad.tags.k.function": "機能 (=)", "ad.tags.k.component": "構成要素（機能の下）", "ad.tags.k.ignore": "無視するオブジェクト", "ad.tags.k.equipment": "機器 / 装置", "ad.tags.k.terminal_strip": "端子台", "ad.tags.k.terminal": "端子", "ad.tags.k.cable": "ケーブル", "ad.tags.k.wire": "電線", "ad.tags.k.connector": "コネクタ", "ad.tags.k.rail": "レール", "ad.tags.k.mounting_plate": "取付板", "ad.tags.k.duct": "配線ダクト", "ad.tags.k.accessory": "付属品", "ad.tags.k.new": "+ 新しいカテゴリ…", "ad.tags.k.new.prompt": "新しいカテゴリの名前（{d}）:", "ad.tags.k.unrecognized": "未認識", "ad.tags.src.tag": "タグ", "ad.tags.src.prop": "デジタルツインのプロパティ"},
    "zh": {"ad.pot.title": "电气 › 等电位", "ad.s.rules": "规则", "ad.s.rules_twin": "模型更新", "ad.g.gov": "治理", "ad.rcat.model": "模型", "ad.rcat.model.tip": "EtapX Model 的规则", "ad.rcat.manufacturing": "制造", "ad.rcat.manufacturing.tip": "EtapX Manufacturing 的规则", "ad.rcat.empty": "暂无规则", "ad.tags.d.system": "系统", "ad.tags.d.electric": "电气", "ad.tags.d.mechanic": "机械", "ad.tags.d.accessory": "附件", "ad.tags.k.location": "位置 (+)", "ad.tags.k.function": "功能 (=)", "ad.tags.k.component": "组件（在其功能下）", "ad.tags.k.ignore": "忽略的对象", "ad.tags.k.equipment": "设备 / 装置", "ad.tags.k.terminal_strip": "端子排", "ad.tags.k.terminal": "端子", "ad.tags.k.cable": "电缆", "ad.tags.k.wire": "导线", "ad.tags.k.connector": "连接器", "ad.tags.k.rail": "导轨", "ad.tags.k.mounting_plate": "安装板", "ad.tags.k.duct": "线槽", "ad.tags.k.accessory": "附件", "ad.tags.k.new": "+ 新类别…", "ad.tags.k.new.prompt": "新类别的名称（{d}）：", "ad.tags.k.unrecognized": "未识别", "ad.tags.src.tag": "标签", "ad.tags.src.prop": "数字孪生属性"}};
  const OPS_MORE = { de: ["UND", "ODER", "+ Bedingung (UND / ODER)"], es: ["Y", "O", "+ Condición (Y / O)"], it: ["E", "O", "+ Condizione (E / O)"],
    ja: ["AND", "OR", "+ 条件 (AND / OR)"], zh: ["且", "或", "+ 条件（且 / 或）"] };
  const CODE_MORE = {"de": ["übernommen aus dem Tag", "generiert", "Eigenschaft des digitalen Zwillings"], "es": ["tomado del tag", "generado", "Propiedad del gemelo digital"], "it": ["ripreso dal tag", "generato", "Proprietà del gemello digitale"], "ja": ["タグから取得", "自動生成", "デジタルツインのプロパティ"], "zh": ["取自标签", "自动生成", "数字孪生属性"]};
  const STRIP_MORE = { de: "Klemmleiste", es: "Regleta", it: "Morsettiera", ja: "端子台", zh: "端子排" };
  for (const [l, v] of Object.entries(STRIP_MORE)) TXT_MORE[l]["ad.tags.strip"] = v;
  for (const [l, [tg, gen, pr]] of Object.entries(CODE_MORE)) Object.assign(TXT_MORE[l], { "ad.tags.c.tag": tg, "ad.tags.c.generate": gen, "ad.tags.c.prop": pr });
  for (const [l, [a, o, add]] of Object.entries(OPS_MORE)) Object.assign(TXT_MORE[l], { "ad.tags.op.and": a, "ad.tags.op.or": o, "ad.tags.cond.add": add });
  // the Description of a rule, on the same principle as the Code (user request 2026-11-16)
  const TXT_DESC = {
    fr: { "ad.tags.desc": "Description", "ad.tags.desc.tip": "Texte affiché sous le repère sur les tuiles d'EtapX Model : aucun, le tag, ou la valeur d'une propriété du jumeau numérique", "ad.tags.desc.ph": "ex. semantique.descriptionMateriel", "ad.tags.ds.": "aucune", "ad.tags.ds.tag": "reprise du tag", "ad.tags.ds.prop": "propriété du jumeau numérique" },
    en: { "ad.tags.desc": "Description", "ad.tags.desc.tip": "Text shown under the reference on the tiles of EtapX Model: none, the tag, or the value of a Digital Twin property", "ad.tags.desc.ph": "e.g. semantique.descriptionMateriel", "ad.tags.ds.": "none", "ad.tags.ds.tag": "taken from the tag", "ad.tags.ds.prop": "Digital Twin property" },
    de: { "ad.tags.desc": "Beschreibung", "ad.tags.desc.tip": "Text unter dem Kennzeichen auf den Kacheln von EtapX Model: keiner, der Tag oder der Wert einer Eigenschaft des digitalen Zwillings", "ad.tags.desc.ph": "z. B. semantique.descriptionMateriel", "ad.tags.ds.": "keine", "ad.tags.ds.tag": "aus dem Tag", "ad.tags.ds.prop": "Eigenschaft des digitalen Zwillings" },
    es: { "ad.tags.desc": "Descripción", "ad.tags.desc.tip": "Texto bajo el código en las fichas de EtapX Model: ninguno, el tag o el valor de una propiedad del gemelo digital", "ad.tags.desc.ph": "p. ej. semantique.descriptionMateriel", "ad.tags.ds.": "ninguna", "ad.tags.ds.tag": "tomada del tag", "ad.tags.ds.prop": "propiedad del gemelo digital" },
    it: { "ad.tags.desc": "Descrizione", "ad.tags.desc.tip": "Testo sotto il codice sulle schede di EtapX Model: nessuno, il tag o il valore di una proprietà del gemello digitale", "ad.tags.desc.ph": "es. semantique.descriptionMateriel", "ad.tags.ds.": "nessuna", "ad.tags.ds.tag": "presa dal tag", "ad.tags.ds.prop": "proprietà del gemello digitale" },
    ja: { "ad.tags.desc": "説明", "ad.tags.desc.tip": "EtapX Model のタイルで記号の下に表示：なし、タグ、またはデジタルツインのプロパティ値", "ad.tags.desc.ph": "例：semantique.descriptionMateriel", "ad.tags.ds.": "なし", "ad.tags.ds.tag": "タグから", "ad.tags.ds.prop": "デジタルツインのプロパティ" },
    zh: { "ad.tags.desc": "描述", "ad.tags.desc.tip": "在 EtapX Model 卡片上代号下方显示：无、标签或数字孪生属性的值", "ad.tags.desc.ph": "例如 semantique.descriptionMateriel", "ad.tags.ds.": "无", "ad.tags.ds.tag": "取自标签", "ad.tags.ds.prop": "数字孪生属性" },
  };
  for (const [l, v] of Object.entries(TXT_DESC)) Object.assign(TXT_MORE[l] || TXT[l], v);
  const HIER_MORE = { de: ["Hierarchischer Ort", "Enthalten in", "Montiert auf"], es: ["Ubicación jerárquica", "Incluido en", "Montado sobre"],
    it: ["Ubicazione gerarchica", "Incluso in", "Montato su"], ja: ["階層的な場所", "含まれる場所", "取付先"], zh: ["层级位置", "包含于", "安装于"] };
  for (const [l, [t, c, m]] of Object.entries(HIER_MORE)) Object.assign(TXT_MORE[l], { "ad.hier.title": t, "ad.hier.contains": c, "ad.hier.mounted": m });
  const TXT_GEO = {
    fr: { "ad.hier.geo": "sinon, la géométrie de la maquette 3D (la face en contact, comme « Monté sur » dans EtapX 3DInsight)", "ad.hier.geo.tip": "L'objet plus grand qu'il touche par une de ses faces, à quelques centimètres près ; un rail, une plaque ou un fond nommé comme tel d'abord. Lu dans la géométrie : une indication." },
    en: { "ad.hier.geo": "else, the geometry of the 3D model (the face in contact, as “Mounted on” in EtapX 3DInsight)", "ad.hier.geo.tip": "The larger object one of its faces touches, within a few centimetres; a rail, plate or back named as such first. Read from the geometry: an indication." },
    de: { "ad.hier.geo": "sonst die Geometrie des 3D-Modells (die berührende Fläche, wie „Montiert auf“ in EtapX 3DInsight)", "ad.hier.geo.tip": "Das größere Objekt, das eine seiner Flächen auf wenige Zentimeter berührt; eine so benannte Schiene, Platte oder Rückwand zuerst." },
    es: { "ad.hier.geo": "si no, la geometría de la maqueta 3D (la cara en contacto, como «Montado sobre» en EtapX 3DInsight)", "ad.hier.geo.tip": "El objeto más grande que toca una de sus caras, a pocos centímetros; primero un carril, placa o fondo con ese nombre." },
    it: { "ad.hier.geo": "altrimenti, la geometria del modello 3D (la faccia a contatto, come «Montato su» in EtapX 3DInsight)", "ad.hier.geo.tip": "L'oggetto più grande che una delle sue facce tocca, a pochi centimetri; prima una guida, piastra o fondo così chiamati." },
    ja: { "ad.hier.geo": "それ以外は 3D モデルの形状（接している面、EtapX 3DInsight の「取付先」と同じ）", "ad.hier.geo.tip": "いずれかの面が数センチ以内で接する、より大きな物体。レール・板・背面と名付けられたものを優先。" },
    zh: { "ad.hier.geo": "否则，按 3D 模型的几何（接触的面，与 EtapX 3DInsight 中的“安装于”相同）", "ad.hier.geo.tip": "其某一面在几厘米内接触的更大对象；优先名为导轨、板或背板的对象。" },
  };
  for (const [l, v] of Object.entries(TXT_GEO)) Object.assign(TXT_MORE[l] || TXT[l], v);
  // the mounting rules by kind (scene_hierarchy.DEFAULT_KINDS): user rule 2026-11-16
  const TXT_KINDS = {
    fr: { "ad.hier.kinds": "Règles de montage par type", "ad.hier.kinds.help": "Sur quel type de support chaque type d'objet est monté, par ordre de priorité. Une règle définie ici l'emporte pour les types qu'elle cite ; la règle par défaut s'applique aux autres. Sans support du type attendu à proximité, la géométrie s'applique telle quelle. Types : equipment, terminal_strip, rail, mounting_plate, duct, enclosure, location ou le libellé d'une sous-catégorie.", "ad.hier.kinds.obj": "Objets (types)", "ad.hier.kinds.on": "montés sur (par priorité)", "ad.hier.kinds.add": "Ajouter une règle", "ad.hier.kinds.del": "Supprimer", "ad.hier.kinds.def": "Règle par défaut :" },
    en: { "ad.hier.kinds": "Mounting rules by type", "ad.hier.kinds.help": "Which type of support each type of object is mounted on, in order of priority. A rule defined here wins for the types it names; the default rule applies to the others. With no support of the expected type nearby, the geometry applies as it is. Types: equipment, terminal_strip, rail, mounting_plate, duct, enclosure, location or the label of a sub-category.", "ad.hier.kinds.obj": "Objects (types)", "ad.hier.kinds.on": "mounted on (by priority)", "ad.hier.kinds.add": "Add a rule", "ad.hier.kinds.del": "Remove", "ad.hier.kinds.def": "Default rule:" },
    de: { "ad.hier.kinds": "Montageregeln nach Typ", "ad.hier.kinds.obj": "Objekte (Typen)", "ad.hier.kinds.on": "montiert auf (nach Priorität)", "ad.hier.kinds.add": "Regel hinzufügen", "ad.hier.kinds.del": "Entfernen", "ad.hier.kinds.def": "Standardregel:" },
    es: { "ad.hier.kinds": "Reglas de montaje por tipo", "ad.hier.kinds.obj": "Objetos (tipos)", "ad.hier.kinds.on": "montados sobre (por prioridad)", "ad.hier.kinds.add": "Añadir una regla", "ad.hier.kinds.del": "Eliminar", "ad.hier.kinds.def": "Regla por defecto:" },
    it: { "ad.hier.kinds": "Regole di montaggio per tipo", "ad.hier.kinds.obj": "Oggetti (tipi)", "ad.hier.kinds.on": "montati su (per priorità)", "ad.hier.kinds.add": "Aggiungi una regola", "ad.hier.kinds.del": "Rimuovi", "ad.hier.kinds.def": "Regola predefinita:" },
    ja: { "ad.hier.kinds": "種類別の取付ルール", "ad.hier.kinds.obj": "物体（種類）", "ad.hier.kinds.on": "取付先（優先順）", "ad.hier.kinds.add": "ルールを追加", "ad.hier.kinds.del": "削除", "ad.hier.kinds.def": "既定のルール：" },
    zh: { "ad.hier.kinds": "按类型的安装规则", "ad.hier.kinds.obj": "对象（类型）", "ad.hier.kinds.on": "安装于（按优先级）", "ad.hier.kinds.add": "添加规则", "ad.hier.kinds.del": "删除", "ad.hier.kinds.def": "默认规则：" },
  };
  for (const [l, v] of Object.entries(TXT_KINDS)) Object.assign(TXT_MORE[l] || TXT[l], v);
  for (const [lang, d] of Object.entries(TXT_MORE)) TXT[lang] = Object.assign({}, TXT.en, d);
  // Rules > Manufacturing > Operations (manufacturing_ops.py): the operations an environment uses
  const TXT_OPS = {
    fr: { "ad.s.rules_ops": "Opérations de fabrication",
      "ad.sub.rules_ops": "Les opérations que l'atelier réalise pour les projets d'un environnement, par métier. Partez des opérations du catalogue (EtapX Catalog › Opérations), enlevez celles qui ne servent pas, ajoutez celles de l'environnement.",
      "ad.ops.default": "Cet environnement n'a pas encore choisi : il utilise les {n} opérations par défaut du catalogue. Modifiez la liste pour la personnaliser.",
      "ad.ops.custom": "Liste propre à cet environnement : {n} opération(s).", "ad.ops.reset": "Revenir aux opérations par défaut",
      "ad.ops.reset.ask": "Remplacer la liste de cet environnement par les opérations par défaut du catalogue ?",
      "ad.ops.add": "+ Ajouter depuis le catalogue…", "ad.ops.add.none": "(toutes les opérations du catalogue sont déjà prises)",
      "ad.ops.own": "+ Opération propre à l'environnement", "ad.ops.own.prompt": "Nom de la nouvelle opération ({c}) :", "ad.ops.rename.prompt": "Nom de l'opération :",
      "ad.ops.empty": "Aucune opération.", "ad.ops.o.reference": "Par défaut", "ad.ops.o.catalog": "Organisation", "ad.ops.o.environment": "Environnement",
      "ad.ops.up": "Monter", "ad.ops.down": "Descendre", "ad.ops.remove": "Enlever de l'environnement", "ad.ops.rename": "Renommer",
      "ad.ops.missing": "{n} opération(s) supprimée(s) du catalogue depuis ne sont plus affichées.", "ad.ops.catalog": "Gérer le catalogue d'opérations",
      "ad.ops.envlink.pre": "Opérations de fabrication : {what}, définies dans", "ad.ops.envlink.default": "celles par défaut", "ad.ops.envlink.n": "{n} opération(s)",
      "ad.ref.ops": "Opérations de fabrication", "ad.ops.cat.mechanical": "Mécanique", "ad.ops.cat.electrical": "Électrique", "ad.ops.cat.assembly": "Assemblage" },
    en: { "ad.s.rules_ops": "Manufacturing operations",
      "ad.sub.rules_ops": "The operations the workshop carries out for the projects of an environment, by trade. Start from the catalog operations (EtapX Catalog › Operations), remove those not needed, add the environment's own.",
      "ad.ops.default": "This environment has not chosen yet: it uses the {n} default operations of the catalog. Change the list to customise it.",
      "ad.ops.custom": "List of this environment: {n} operation(s).", "ad.ops.reset": "Back to the default operations",
      "ad.ops.reset.ask": "Replace this environment's list with the default operations of the catalog?",
      "ad.ops.add": "+ Add from the catalog…", "ad.ops.add.none": "(every catalog operation is already taken)",
      "ad.ops.own": "+ Operation of this environment", "ad.ops.own.prompt": "Name of the new operation ({c}):", "ad.ops.rename.prompt": "Name of the operation:",
      "ad.ops.empty": "No operation.", "ad.ops.o.reference": "Default", "ad.ops.o.catalog": "Organisation", "ad.ops.o.environment": "Environment",
      "ad.ops.up": "Move up", "ad.ops.down": "Move down", "ad.ops.remove": "Remove from the environment", "ad.ops.rename": "Rename",
      "ad.ops.missing": "{n} operation(s) deleted from the catalog since are no longer shown.", "ad.ops.catalog": "Manage the operations catalog",
      "ad.ops.envlink.pre": "Manufacturing operations: {what}, defined in", "ad.ops.envlink.default": "the default ones", "ad.ops.envlink.n": "{n} operation(s)",
      "ad.ref.ops": "Manufacturing operations", "ad.ops.cat.mechanical": "Mechanical", "ad.ops.cat.electrical": "Electrical", "ad.ops.cat.assembly": "Assembly" },
    de: { "ad.s.rules_ops": "Fertigungsarbeitsgänge", "ad.ops.cat.mechanical": "Mechanik", "ad.ops.cat.electrical": "Elektrik", "ad.ops.cat.assembly": "Montage",
      "ad.ops.add": "+ Aus dem Katalog hinzufügen…", "ad.ops.own": "+ Eigener Arbeitsgang der Umgebung", "ad.ops.reset": "Zurück zu den Standardarbeitsgängen",
      "ad.ops.o.reference": "Standard", "ad.ops.o.catalog": "Organisation", "ad.ops.o.environment": "Umgebung" },
    es: { "ad.s.rules_ops": "Operaciones de fabricación", "ad.ops.cat.mechanical": "Mecánica", "ad.ops.cat.electrical": "Eléctrica", "ad.ops.cat.assembly": "Montaje",
      "ad.ops.add": "+ Añadir desde el catálogo…", "ad.ops.own": "+ Operación propia del entorno", "ad.ops.reset": "Volver a las operaciones por defecto",
      "ad.ops.o.reference": "Por defecto", "ad.ops.o.catalog": "Organización", "ad.ops.o.environment": "Entorno" },
    it: { "ad.s.rules_ops": "Operazioni di produzione", "ad.ops.cat.mechanical": "Meccanica", "ad.ops.cat.electrical": "Elettrica", "ad.ops.cat.assembly": "Assemblaggio",
      "ad.ops.add": "+ Aggiungi dal catalogo…", "ad.ops.own": "+ Operazione propria dell'ambiente", "ad.ops.reset": "Torna alle operazioni predefinite",
      "ad.ops.o.reference": "Predefinita", "ad.ops.o.catalog": "Organizzazione", "ad.ops.o.environment": "Ambiente" },
    ja: { "ad.s.rules_ops": "製造作業", "ad.ops.cat.mechanical": "機械", "ad.ops.cat.electrical": "電気", "ad.ops.cat.assembly": "組立",
      "ad.ops.add": "+ カタログから追加…", "ad.ops.own": "+ この環境独自の作業", "ad.ops.reset": "既定の作業に戻す",
      "ad.ops.o.reference": "既定", "ad.ops.o.catalog": "組織", "ad.ops.o.environment": "環境" },
    zh: { "ad.s.rules_ops": "制造工序", "ad.ops.cat.mechanical": "机械", "ad.ops.cat.electrical": "电气", "ad.ops.cat.assembly": "装配",
      "ad.ops.add": "+ 从目录添加…", "ad.ops.own": "+ 本环境专用工序", "ad.ops.reset": "恢复默认工序",
      "ad.ops.o.reference": "默认", "ad.ops.o.catalog": "组织", "ad.ops.o.environment": "环境" },
  };
  for (const [lang, d] of Object.entries(TXT_OPS)) TXT[lang] = Object.assign({}, TXT[lang] || {}, lang === "fr" || lang === "en" ? {} : TXT_OPS.en, d);
  // rules proposed from a project's synchronised model (raw_sync.propose_rules)
  const TXT_PROP = {
    fr: { "ad.prop.btn": "✦ Proposer des règles…", "ad.prop.tip": "Proposer des règles à partir de la maquette synchronisée d'un projet (données brutes synchronisées dans EtapX 3DInsight)",
      "ad.prop.title": "Proposer des règles depuis le modèle synchronisé", "ad.prop.help": "Choisissez un projet dont la maquette a été synchronisée avec ses autres données brutes (EtapX 3DInsight › Synchroniser les données brutes). Les objets sont regroupés par type ; une règle est proposée par type, qui lit les propriétés synchronisées (sync.type, sync.tag…). Rien n'est enregistré : les règles cochées s'ajoutent à l'éditeur, à relire puis à enregistrer.",
      "ad.prop.project": "Projet", "ad.prop.pick": "Choisir un projet…", "ad.prop.run": "Analyser", "ad.prop.add": "Ajouter aux règles", "ad.prop.cancel": "Fermer",
      "ad.prop.objects": "{n} objet(s)", "ad.prop.hier": "H2 Monté sur : lire la propriété sync.mounted_on ({n} objets)", "ad.prop.dup": "déjà dans les règles",
      "ad.prop.src": "Source : {s} — {m} maquette(s)", "ad.prop.wires": "{n} fils synchronisés : pas de règle (l'identification écarte les fils ; leurs données s'affichent dans EtapX 3DInsight).",
      "ad.prop.strips": "Borniers déduits des bornes : {t} par le repère, {a} par AssemblyId — {r}", "ad.prop.strips.same": "mêmes regroupements de bornes", "ad.prop.strips.diff": "regroupements différents, à vérifier", "ad.prop.strips.codes": "Codes (repère ↔ AssemblyId) : {l}",
      "ad.prop.fill": "à compléter : bornier lu dans {p}", "ad.prop.added": "{n} règle(s) ajoutée(s) : relisez-les puis enregistrez.", "ad.prop.cats": "Catégories proposées d'après les types d'objets — cochez celles à créer : la catégorie (sous-catégorie de l'environnement) et sa règle sont ajoutées, ses types quittent la règle standard", "ad.prop.cat.new": "nouvelle catégorie", "ad.prop.cat.have": "catégorie existante", "ad.prop.cat.instead": "au lieu de {k}" },
    en: { "ad.prop.btn": "✦ Propose rules…", "ad.prop.tip": "Propose rules from the synchronised model of a project (raw data synchronised in EtapX 3DInsight)",
      "ad.prop.title": "Propose rules from the synchronised model", "ad.prop.help": "Choose a project whose model was synchronised with its other raw data (EtapX 3DInsight › Synchronise the raw data). The objects are grouped by type; one rule is proposed per type, reading the synchronised properties (sync.type, sync.tag…). Nothing is saved: the rules ticked are added to the editor, to review then save.",
      "ad.prop.project": "Project", "ad.prop.pick": "Choose a project…", "ad.prop.run": "Analyse", "ad.prop.add": "Add to the rules", "ad.prop.cancel": "Close",
      "ad.prop.objects": "{n} object(s)", "ad.prop.hier": "H2 Mounted on: read the property sync.mounted_on ({n} objects)", "ad.prop.dup": "already in the rules",
      "ad.prop.src": "Source: {s} — {m} model(s)", "ad.prop.wires": "{n} synchronised wires: no rule (the identification sets the wires aside; their data are shown in EtapX 3DInsight).",
      "ad.prop.strips": "Terminal strips deduced from the terminals: {t} by the tag, {a} by AssemblyId — {r}", "ad.prop.strips.same": "same groups of terminals", "ad.prop.strips.diff": "different groups, to check", "ad.prop.strips.codes": "Codes (tag ↔ AssemblyId): {l}",
      "ad.prop.fill": "to complete: terminal strip read in {p}", "ad.prop.added": "{n} rule(s) added: review them, then save.", "ad.prop.cats": "Categories proposed from the object types — tick the ones to create: the category (a sub-category of the environment) and its rule are added, its types leave the standard rule", "ad.prop.cat.new": "new category", "ad.prop.cat.have": "existing category", "ad.prop.cat.instead": "instead of {k}" },
    de: { "ad.prop.btn": "✦ Regeln vorschlagen…", "ad.prop.tip": "Regeln aus dem synchronisierten Modell eines Projekts vorschlagen (in EtapX 3DInsight synchronisierte Rohdaten)",
      "ad.prop.title": "Regeln aus dem synchronisierten Modell vorschlagen", "ad.prop.help": "Wählen Sie ein Projekt, dessen Modell mit seinen anderen Rohdaten synchronisiert wurde (EtapX 3DInsight › Rohdaten synchronisieren). Die Objekte werden nach Typ gruppiert; pro Typ wird eine Regel vorgeschlagen, die die synchronisierten Eigenschaften liest (sync.type, sync.tag…). Nichts wird gespeichert: die angehakten Regeln werden dem Editor hinzugefügt, zum Prüfen und Speichern.",
      "ad.prop.project": "Projekt", "ad.prop.pick": "Projekt wählen…", "ad.prop.run": "Analysieren", "ad.prop.add": "Zu den Regeln hinzufügen", "ad.prop.cancel": "Schließen",
      "ad.prop.objects": "{n} Objekt(e)", "ad.prop.hier": "H2 Montiert auf: Eigenschaft sync.mounted_on lesen ({n} Objekte)", "ad.prop.dup": "bereits in den Regeln",
      "ad.prop.src": "Quelle: {s} — {m} Modell(e)", "ad.prop.wires": "{n} synchronisierte Leitungen: keine Regel (die Identifizierung lässt Leitungen beiseite; ihre Daten erscheinen in EtapX 3DInsight).",
      "ad.prop.strips": "Aus den Klemmen abgeleitete Klemmleisten: {t} über das Kennzeichen, {a} über AssemblyId — {r}", "ad.prop.strips.same": "gleiche Klemmengruppen", "ad.prop.strips.diff": "unterschiedliche Gruppen, zu prüfen", "ad.prop.strips.codes": "Codes (Kennzeichen ↔ AssemblyId): {l}",
      "ad.prop.fill": "zu ergänzen: Klemmleiste aus {p}", "ad.prop.added": "{n} Regel(n) hinzugefügt: prüfen, dann speichern.", "ad.prop.cats": "Aus den Objekttypen vorgeschlagene Kategorien — die zu erstellenden ankreuzen: die Kategorie (Unterkategorie der Umgebung) und ihre Regel werden hinzugefügt, ihre Typen verlassen die Standardregel", "ad.prop.cat.new": "neue Kategorie", "ad.prop.cat.have": "vorhandene Kategorie", "ad.prop.cat.instead": "statt {k}" },
    es: { "ad.prop.btn": "✦ Proponer reglas…", "ad.prop.tip": "Proponer reglas a partir de la maqueta sincronizada de un proyecto (datos brutos sincronizados en EtapX 3DInsight)",
      "ad.prop.title": "Proponer reglas desde el modelo sincronizado", "ad.prop.help": "Elija un proyecto cuya maqueta se sincronizó con sus otros datos brutos (EtapX 3DInsight › Sincronizar los datos brutos). Los objetos se agrupan por tipo; se propone una regla por tipo, que lee las propiedades sincronizadas (sync.type, sync.tag…). No se guarda nada: las reglas marcadas se añaden al editor, para revisarlas y guardarlas.",
      "ad.prop.project": "Proyecto", "ad.prop.pick": "Elegir un proyecto…", "ad.prop.run": "Analizar", "ad.prop.add": "Añadir a las reglas", "ad.prop.cancel": "Cerrar",
      "ad.prop.objects": "{n} objeto(s)", "ad.prop.hier": "H2 Montado en: leer la propiedad sync.mounted_on ({n} objetos)", "ad.prop.dup": "ya en las reglas",
      "ad.prop.src": "Origen: {s} — {m} maqueta(s)", "ad.prop.wires": "{n} hilos sincronizados: sin regla (la identificación aparta los hilos; sus datos se muestran en EtapX 3DInsight).",
      "ad.prop.strips": "Regletas deducidas de los bornes: {t} por la referencia, {a} por AssemblyId — {r}", "ad.prop.strips.same": "mismos grupos de bornes", "ad.prop.strips.diff": "grupos diferentes, a revisar", "ad.prop.strips.codes": "Códigos (referencia ↔ AssemblyId): {l}",
      "ad.prop.fill": "a completar: regleta leída en {p}", "ad.prop.added": "{n} regla(s) añadida(s): revíselas y guarde.", "ad.prop.cats": "Categorías propuestas según los tipos de objetos — marque las que desea crear: se añaden la categoría (subcategoría del entorno) y su regla, y sus tipos salen de la regla estándar", "ad.prop.cat.new": "nueva categoría", "ad.prop.cat.have": "categoría existente", "ad.prop.cat.instead": "en lugar de {k}" },
    it: { "ad.prop.btn": "✦ Proponi regole…", "ad.prop.tip": "Proporre regole dal modello sincronizzato di un progetto (dati grezzi sincronizzati in EtapX 3DInsight)",
      "ad.prop.title": "Proponi regole dal modello sincronizzato", "ad.prop.help": "Scegli un progetto il cui modello è stato sincronizzato con gli altri dati grezzi (EtapX 3DInsight › Sincronizza i dati grezzi). Gli oggetti sono raggruppati per tipo; per ogni tipo è proposta una regola che legge le proprietà sincronizzate (sync.type, sync.tag…). Nulla viene salvato: le regole spuntate si aggiungono all'editor, da rileggere e poi salvare.",
      "ad.prop.project": "Progetto", "ad.prop.pick": "Scegli un progetto…", "ad.prop.run": "Analizza", "ad.prop.add": "Aggiungi alle regole", "ad.prop.cancel": "Chiudi",
      "ad.prop.objects": "{n} oggetto/i", "ad.prop.hier": "H2 Montato su: leggere la proprietà sync.mounted_on ({n} oggetti)", "ad.prop.dup": "già nelle regole",
      "ad.prop.src": "Origine: {s} — {m} modello/i", "ad.prop.wires": "{n} fili sincronizzati: nessuna regola (l'identificazione esclude i fili; i loro dati sono mostrati in EtapX 3DInsight).",
      "ad.prop.strips": "Morsettiere dedotte dai morsetti: {t} dalla sigla, {a} da AssemblyId — {r}", "ad.prop.strips.same": "stessi gruppi di morsetti", "ad.prop.strips.diff": "gruppi diversi, da verificare", "ad.prop.strips.codes": "Codici (sigla ↔ AssemblyId): {l}",
      "ad.prop.fill": "da completare: morsettiera letta in {p}", "ad.prop.added": "{n} regola/e aggiunta/e: rileggile e poi salva.", "ad.prop.cats": "Categorie proposte dai tipi di oggetti — spunta quelle da creare: la categoria (sottocategoria dell'ambiente) e la sua regola vengono aggiunte, i suoi tipi escono dalla regola standard", "ad.prop.cat.new": "nuova categoria", "ad.prop.cat.have": "categoria esistente", "ad.prop.cat.instead": "invece di {k}" },
    ja: { "ad.prop.btn": "✦ ルールを提案…", "ad.prop.tip": "プロジェクトの同期済みモデルからルールを提案します（EtapX 3DInsight で同期した生データ）",
      "ad.prop.title": "同期済みモデルからルールを提案", "ad.prop.help": "他の生データと同期済みのモデルを持つプロジェクトを選択してください（EtapX 3DInsight › 生データを同期）。オブジェクトを種類ごとにまとめ、種類ごとに同期済みプロパティ（sync.type、sync.tag など）を読むルールを提案します。保存はされません。チェックしたルールがエディターに追加されるので、確認してから保存してください。",
      "ad.prop.project": "プロジェクト", "ad.prop.pick": "プロジェクトを選択…", "ad.prop.run": "分析", "ad.prop.add": "ルールに追加", "ad.prop.cancel": "閉じる",
      "ad.prop.objects": "{n} 個のオブジェクト", "ad.prop.hier": "H2 取付先：プロパティ sync.mounted_on を読む（{n} 個）", "ad.prop.dup": "既にルールにあります",
      "ad.prop.src": "元データ：{s} — モデル {m} 件", "ad.prop.wires": "同期済みの電線 {n} 本：ルールなし（識別では電線を除外します。データは EtapX 3DInsight に表示されます）。",
      "ad.prop.strips": "端子から推定した端子台：記号で {t} 件、AssemblyId で {a} 件 — {r}", "ad.prop.strips.same": "端子のまとまりは同じ", "ad.prop.strips.diff": "まとまりが異なります（要確認）", "ad.prop.strips.codes": "コード（記号 ↔ AssemblyId）：{l}",
      "ad.prop.fill": "補完：端子台を {p} から読む", "ad.prop.added": "{n} 件のルールを追加しました。確認してから保存してください。", "ad.prop.cats": "物体の種類から提案されたカテゴリ — 作成するものにチェック：カテゴリ（環境のサブカテゴリ）とそのルールが追加され、その種類は標準ルールから外れます", "ad.prop.cat.new": "新しいカテゴリ", "ad.prop.cat.have": "既存のカテゴリ", "ad.prop.cat.instead": "{k} の代わりに" },
    zh: { "ad.prop.btn": "✦ 建议规则…", "ad.prop.tip": "根据项目的同步模型建议规则（在 EtapX 3DInsight 中同步的原始数据）",
      "ad.prop.title": "根据同步模型建议规则", "ad.prop.help": "选择一个其模型已与其他原始数据同步的项目（EtapX 3DInsight › 同步原始数据）。对象按类型分组；每种类型建议一条读取同步属性（sync.type、sync.tag…）的规则。不会保存任何内容：勾选的规则会添加到编辑器中，请检查后保存。",
      "ad.prop.project": "项目", "ad.prop.pick": "选择项目…", "ad.prop.run": "分析", "ad.prop.add": "添加到规则", "ad.prop.cancel": "关闭",
      "ad.prop.objects": "{n} 个对象", "ad.prop.hier": "H2 安装于：读取属性 sync.mounted_on（{n} 个对象）", "ad.prop.dup": "已在规则中",
      "ad.prop.src": "来源：{s} — {m} 个模型", "ad.prop.wires": "{n} 条已同步导线：无规则（识别会排除导线；其数据显示在 EtapX 3DInsight 中）。",
      "ad.prop.strips": "由端子推断的端子排：按标识 {t} 个，按 AssemblyId {a} 个 — {r}", "ad.prop.strips.same": "端子分组相同", "ad.prop.strips.diff": "分组不同，需检查", "ad.prop.strips.codes": "代码（标识 ↔ AssemblyId）：{l}",
      "ad.prop.fill": "待补充：从 {p} 读取端子排", "ad.prop.added": "已添加 {n} 条规则：请检查后保存。", "ad.prop.cats": "根据对象类型建议的类别 — 勾选要创建的类别：将添加该类别（环境的子类别）及其规则，其类型将移出标准规则", "ad.prop.cat.new": "新类别", "ad.prop.cat.have": "已有类别", "ad.prop.cat.instead": "代替 {k}" } };
  Object.assign(TXT_PROP.fr, { "ad.prop.none": "Aucun projet de cet environnement n'a de maquette synchronisée : synchronisez-la d'abord dans EtapX 3DInsight › Synchroniser les données brutes." });
  Object.assign(TXT_PROP.en, { "ad.prop.none": "No project of this environment has a synchronised model: synchronise one first in EtapX 3DInsight › Synchronise the raw data." });
  Object.assign(TXT_PROP.de, { "ad.prop.none": "Kein Projekt dieser Umgebung hat ein synchronisiertes Modell: synchronisieren Sie zuerst eines in EtapX 3DInsight › Rohdaten synchronisieren." });
  Object.assign(TXT_PROP.es, { "ad.prop.none": "Ningún proyecto de este entorno tiene una maqueta sincronizada: sincronice una primero en EtapX 3DInsight › Sincronizar los datos brutos." });
  Object.assign(TXT_PROP.it, { "ad.prop.none": "Nessun progetto di questo ambiente ha un modello sincronizzato: sincronizzane prima uno in EtapX 3DInsight › Sincronizza i dati grezzi." });
  Object.assign(TXT_PROP.ja, { "ad.prop.none": "この環境には同期済みモデルを持つプロジェクトがありません。まず EtapX 3DInsight › 生データを同期 で同期してください。" });
  Object.assign(TXT_PROP.zh, { "ad.prop.none": "此环境中没有项目具有同步模型：请先在 EtapX 3DInsight › 同步原始数据 中同步。" });
  for (const [lang, d] of Object.entries(TXT_PROP)) TXT[lang] = Object.assign({}, TXT[lang] || {}, d);
  // environment templates (admin.create_environment from_template), as the project templates of EtapX Manage
  const TXT_TPL = {
    fr: { "ad.tpl.badge": "Modèle", "ad.tpl.mark": "Modèle d'environnement", "ad.tpl.mark.tip": "Un modèle sert de point de départ aux nouveaux environnements : ses réglages, ses règles d'analyse du jumeau numérique, leurs sous-catégories et ses opérations de fabrication sont recopiés.",
      "ad.tpl.pick": "Créer à partir du modèle", "ad.tpl.pick.none": "Aucun (réglages par défaut)", "ad.tpl.pick.hint": "Le type, les normes, l'hébergement, les modules, les règles d'analyse du jumeau numérique, leurs sous-catégories et les opérations de fabrication du modèle sont recopiés — ni ses membres, ni ses projets, ni son contact, ni ses notes. Le modèle n'est pas modifié.",
      "ad.tpl.use": "Créer un environnement à partir de ce modèle", "ad.tpl.new.title": "Nouvel environnement depuis « {n} »" },
    en: { "ad.tpl.badge": "Template", "ad.tpl.mark": "Environment template", "ad.tpl.mark.tip": "A template is the starting point of new environments: its settings, its digital twin analysis rules, their sub-categories and its manufacturing operations are copied.",
      "ad.tpl.pick": "Create from template", "ad.tpl.pick.none": "None (default settings)", "ad.tpl.pick.hint": "The type, standards, hosting, modules, digital twin analysis rules, their sub-categories and the manufacturing operations of the template are copied — not its members, projects, contact or notes. The template does not change.",
      "ad.tpl.use": "Create an environment from this template", "ad.tpl.new.title": "New environment from “{n}”" },
    de: { "ad.tpl.badge": "Vorlage", "ad.tpl.mark": "Umgebungsvorlage", "ad.tpl.mark.tip": "Eine Vorlage ist der Ausgangspunkt neuer Umgebungen: ihre Einstellungen, ihre Analyseregeln des digitalen Zwillings, deren Unterkategorien und ihre Fertigungsvorgänge werden kopiert.",
      "ad.tpl.pick": "Aus Vorlage erstellen", "ad.tpl.pick.none": "Keine (Standardeinstellungen)", "ad.tpl.pick.hint": "Typ, Normen, Hosting, Module, Analyseregeln des digitalen Zwillings, deren Unterkategorien und die Fertigungsvorgänge der Vorlage werden kopiert — nicht ihre Mitglieder, Projekte, Kontakt oder Notizen. Die Vorlage bleibt unverändert.",
      "ad.tpl.use": "Umgebung aus dieser Vorlage erstellen", "ad.tpl.new.title": "Neue Umgebung aus „{n}“" },
    es: { "ad.tpl.badge": "Plantilla", "ad.tpl.mark": "Plantilla de entorno", "ad.tpl.mark.tip": "Una plantilla es el punto de partida de nuevos entornos: se copian sus ajustes, sus reglas de análisis del gemelo digital, sus subcategorías y sus operaciones de fabricación.",
      "ad.tpl.pick": "Crear a partir de la plantilla", "ad.tpl.pick.none": "Ninguna (ajustes por defecto)", "ad.tpl.pick.hint": "Se copian el tipo, las normas, el alojamiento, los módulos, las reglas de análisis del gemelo digital, sus subcategorías y las operaciones de fabricación de la plantilla — no sus miembros, proyectos, contacto ni notas. La plantilla no cambia.",
      "ad.tpl.use": "Crear un entorno a partir de esta plantilla", "ad.tpl.new.title": "Nuevo entorno desde «{n}»" },
    it: { "ad.tpl.badge": "Modello", "ad.tpl.mark": "Modello di ambiente", "ad.tpl.mark.tip": "Un modello è il punto di partenza di nuovi ambienti: vengono copiate le sue impostazioni, le regole di analisi del gemello digitale, le loro sottocategorie e le operazioni di produzione.",
      "ad.tpl.pick": "Crea dal modello", "ad.tpl.pick.none": "Nessuno (impostazioni predefinite)", "ad.tpl.pick.hint": "Vengono copiati tipo, norme, hosting, moduli, regole di analisi del gemello digitale, loro sottocategorie e operazioni di produzione del modello — non i suoi membri, progetti, contatto o note. Il modello non viene modificato.",
      "ad.tpl.use": "Crea un ambiente da questo modello", "ad.tpl.new.title": "Nuovo ambiente da «{n}»" },
    ja: { "ad.tpl.badge": "テンプレート", "ad.tpl.mark": "環境テンプレート", "ad.tpl.mark.tip": "テンプレートは新しい環境の出発点です。設定、デジタルツインの解析ルール、そのサブカテゴリ、製造工程がコピーされます。",
      "ad.tpl.pick": "テンプレートから作成", "ad.tpl.pick.none": "なし（既定の設定）", "ad.tpl.pick.hint": "テンプレートの種類、規格、ホスティング、モジュール、デジタルツインの解析ルール、そのサブカテゴリ、製造工程がコピーされます。メンバー、プロジェクト、連絡先、メモはコピーされません。テンプレートは変更されません。",
      "ad.tpl.use": "このテンプレートから環境を作成", "ad.tpl.new.title": "「{n}」からの新しい環境" },
    zh: { "ad.tpl.badge": "模板", "ad.tpl.mark": "环境模板", "ad.tpl.mark.tip": "模板是新环境的起点：将复制其设置、数字孪生分析规则及其子类别和制造工序。",
      "ad.tpl.pick": "从模板创建", "ad.tpl.pick.none": "无（默认设置）", "ad.tpl.pick.hint": "将复制模板的类型、标准、托管、模块、数字孪生分析规则及其子类别和制造工序——不复制其成员、项目、联系人或备注。模板本身不会改变。",
      "ad.tpl.use": "从此模板创建环境", "ad.tpl.new.title": "从“{n}”新建环境" } };
  // why an environment cannot be deleted (it still holds projects or members)
  const TXT_DEL = {
    fr: { "ad.env.del.why": "Suppression impossible tant que l'environnement contient des projets ou des membres ({p} projet(s), {m} membre(s)) : rangez ses projets dans un autre environnement depuis leur fiche dans EtapX Manage, et retirez-le des appartenances de ses membres (Utilisateurs).", "ad.env.del.archive": "Pour ne plus l'utiliser sans rien déplacer, archivez-le." },
    en: { "ad.env.del.why": "Cannot be deleted while the environment holds projects or members ({p} project(s), {m} member(s)): file its projects in another environment from their sheet in EtapX Manage, and remove it from the memberships of its members (Users).", "ad.env.del.archive": "To stop using it without moving anything, archive it." },
    de: { "ad.env.del.why": "Löschen nicht möglich, solange die Umgebung Projekte oder Mitglieder enthält ({p} Projekt(e), {m} Mitglied(er)): ordnen Sie ihre Projekte über ihr Blatt in EtapX Manage einer anderen Umgebung zu und entfernen Sie sie aus den Mitgliedschaften ihrer Mitglieder (Benutzer).", "ad.env.del.archive": "Um sie nicht mehr zu verwenden, ohne etwas zu verschieben, archivieren Sie sie." },
    es: { "ad.env.del.why": "No se puede eliminar mientras el entorno contenga proyectos o miembros ({p} proyecto(s), {m} miembro(s)): coloque sus proyectos en otro entorno desde su ficha en EtapX Manage y quítelo de las pertenencias de sus miembros (Usuarios).", "ad.env.del.archive": "Para dejar de usarlo sin mover nada, archívelo." },
    it: { "ad.env.del.why": "Impossibile eliminare finché l'ambiente contiene progetti o membri ({p} progetto/i, {m} membro/i): sposta i suoi progetti in un altro ambiente dalla loro scheda in EtapX Manage e rimuovilo dalle appartenenze dei suoi membri (Utenti).", "ad.env.del.archive": "Per non usarlo più senza spostare nulla, archivialo." },
    ja: { "ad.env.del.why": "環境にプロジェクトまたはメンバーがある間は削除できません（プロジェクト {p} 件、メンバー {m} 人）。EtapX Manage の各プロジェクトのシートからプロジェクトを別の環境に移し、メンバーの所属（ユーザー）からこの環境を外してください。", "ad.env.del.archive": "何も移さずに使用をやめるには、アーカイブしてください。" },
    zh: { "ad.env.del.why": "环境中仍有项目或成员时无法删除（{p} 个项目，{m} 名成员）：请在 EtapX Manage 中从项目表单将其项目归入其他环境，并在成员的所属关系（用户）中移除此环境。", "ad.env.del.archive": "若不移动任何内容而停止使用，请将其归档。" } };
  // the menu on the left: folded to its icons, width dragged by its edge
  const TXT_SIDE = {
    fr: { "ad.side.fold": "Réduire le menu (icônes seules)", "ad.side.unfold": "Déplier le menu", "ad.side.grip": "Faire glisser pour élargir ou rétrécir le menu — double-clic : largeur par défaut" },
    en: { "ad.side.fold": "Collapse the menu (icons only)", "ad.side.unfold": "Expand the menu", "ad.side.grip": "Drag to widen or narrow the menu — double-click: default width" },
    de: { "ad.side.fold": "Menü einklappen (nur Symbole)", "ad.side.unfold": "Menü ausklappen", "ad.side.grip": "Ziehen, um das Menü zu verbreitern oder zu verschmälern — Doppelklick: Standardbreite" },
    es: { "ad.side.fold": "Contraer el menú (solo iconos)", "ad.side.unfold": "Desplegar el menú", "ad.side.grip": "Arrastre para ensanchar o estrechar el menú — doble clic: ancho por defecto" },
    it: { "ad.side.fold": "Comprimi il menu (solo icone)", "ad.side.unfold": "Espandi il menu", "ad.side.grip": "Trascina per allargare o restringere il menu — doppio clic: larghezza predefinita" },
    ja: { "ad.side.fold": "メニューを折りたたむ（アイコンのみ）", "ad.side.unfold": "メニューを展開", "ad.side.grip": "ドラッグしてメニューの幅を変更 — ダブルクリック：既定の幅" },
    zh: { "ad.side.fold": "收起菜单（仅图标）", "ad.side.unfold": "展开菜单", "ad.side.grip": "拖动以加宽或缩窄菜单 — 双击：默认宽度" } };
  for (const [lang, d] of Object.entries(TXT_SIDE)) TXT[lang] = Object.assign({}, TXT[lang] || {}, d);
  // the publication right of a role (Yes / No), apart from the rights per module (user decision 2026-12-08)
  const TXT_PUB = {
    fr: { "ad.role.publish": "Droit de publication", "ad.role.publish.help": "Peut publier les versions du modèle et des contributions des projets (passage à l'état publié de leur cycle de vie).", "ad.yes": "Oui", "ad.no": "Non" },
    en: { "ad.role.publish": "Publication right", "ad.role.publish.help": "May publish the versions of the model and of the projects' contributions (the published state of their lifecycle).", "ad.yes": "Yes", "ad.no": "No" },
    de: { "ad.role.publish": "Veröffentlichungsrecht", "ad.role.publish.help": "Darf die Versionen des Modells und der Projektbeiträge veröffentlichen (veröffentlichter Zustand ihres Lebenszyklus).", "ad.yes": "Ja", "ad.no": "Nein" },
    es: { "ad.role.publish": "Derecho de publicación", "ad.role.publish.help": "Puede publicar las versiones del modelo y de las contribuciones de los proyectos (estado publicado de su ciclo de vida).", "ad.yes": "Sí", "ad.no": "No" },
    it: { "ad.role.publish": "Diritto di pubblicazione", "ad.role.publish.help": "Può pubblicare le versioni del modello e dei contributi dei progetti (stato pubblicato del loro ciclo di vita).", "ad.yes": "Sì", "ad.no": "No" },
    ja: { "ad.role.publish": "公開権限", "ad.role.publish.help": "モデルおよびプロジェクトのコントリビューションのバージョンを公開できます（ライフサイクルの公開状態）。", "ad.yes": "はい", "ad.no": "いいえ" },
    zh: { "ad.role.publish": "发布权限", "ad.role.publish.help": "可以发布模型及项目贡献的版本（其生命周期的已发布状态）。", "ad.yes": "是", "ad.no": "否" } };
  for (const [lang, d] of Object.entries(TXT_PUB)) TXT[lang] = Object.assign({}, TXT[lang] || {}, d);
  for (const [lang, d] of Object.entries(TXT_DEL)) TXT[lang] = Object.assign({}, TXT[lang] || {}, d);
  for (const [lang, d] of Object.entries(TXT_TPL)) TXT[lang] = Object.assign({}, TXT[lang] || {}, d);
  // Electromechanical: a domain at the level of Electric (user request 2026-12-01)
  for (const [lang, [d, k]] of Object.entries({"fr": ["Électromécanique", "Appareil électromécanique"], "en": ["Electromechanical", "Electromechanical device"], "de": ["Elektromechanik", "Elektromechanisches Gerät"], "es": ["Electromecánica", "Aparato electromecánico"], "it": ["Elettromeccanica", "Apparecchio elettromeccanico"], "ja": ["電気機械", "電気機械機器"], "zh": ["机电", "机电设备"]})) TXT[lang] = Object.assign({}, TXT[lang] || {}, { "ad.tags.d.electromech": d, "ad.tags.k.electromech": k });
  if (typeof I18N !== "undefined") for (const [lang, d] of Object.entries(TXT)) if (I18N[lang]) Object.assign(I18N[lang], d);

  const SECTIONS = ["overview", "environments", "users", "roles", "lifecycles", "rules_twin", "rules_ops", "referentials", "ai", "audit"];
  // sections shown under a parent entry of the menu (no page of its own: a click opens its first sub-section)
  const SUB_OF = { rules_twin: "rules", rules_ops: "rules" };
  // the categories of the rules, by module (user request 2026-11-12): Model (EtapX Model), Manufacturing (EtapX
  // Manufacturing); a rule section belongs to one of them; a category with no section yet is shown empty
  const RULE_CATS = ["model", "manufacturing"];
  const RULE_CAT_OF = { rules_twin: "model", rules_ops: "manufacturing" };
  const RULES_ENV_KEY = "electra.admin.rulesEnv";
  const KINDS = ["client", "internal", "demo", "test"];
  const ENV_ST = ["active", "suspended", "archived"];
  const LANGS = ["fr", "en", "de", "es", "it", "ja", "zh"];
  const LANG_NAMES = { fr: "Français", en: "English", de: "Deutsch", es: "Español", it: "Italiano", ja: "日本語", zh: "中文" };
  const MODS = ["design", "catalog", "warehouse", "insight", "manage", "manufacturing", "trace", "admin"];
  const MOD_NAMES = { design: "EtapX Schematic", catalog: "EtapX Catalog", warehouse: "EtapX Model", insight: "EtapX 3DInsight",
    manage: "EtapX Manage", manufacturing: "EtapX Manufacturing", trace: "EtapX Trace", admin: "EtapX Admin" };
  // roles: the organisation's own (GET /admin/roles -> st.roles.roles); projects are filed from EtapX Manage
  const roleList = () => (st.roles && st.roles.roles) || [];
  const uiLang = () => (typeof PREFS !== "undefined" && PREFS.lang) || "fr";
  // the name of a role in the language of the interface (then English, French, any), else its ID
  const roleName = (id) => {
    const r = roleList().find((x) => x.id === id), n = (r && r.names) || {};
    return n[uiLang()] || n.en || n.fr || Object.values(n).find((v) => v) || (r && r.name) || id;
  };
  const roleOpts = (cur) => roleList().map((r) => `<option value="${h(r.id)}"${r.id === cur ? " selected" : ""}>${h(roleName(r.id))}</option>`).join("")
    + (cur && !roleList().some((r) => r.id === cur) ? `<option value="${h(cur)}" selected>${h(cur)}</option>` : "");
  const defaultRole = () => { const l = roleList(); return (l.find((r) => r.id === "engineer") || l.filter((r) => !r.system).pop() || l[0] || { id: "admin" }).id; };
  const SEC_KEY = "electra.admin.section";

  const ICONS = {
    rules: '<path d="M5 4h14v4H5zM5 10h9v4H5zM5 16h12v4H5z"/>',
    rules_twin: '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9z"/><path d="M12 12l8-4.5M12 12v9M12 12L4 7.5"/>',
    rules_ops: '<path d="M14.5 4.5a4 4 0 0 0-5 5L4 15l2 2 1.5 1.5L13 13a4 4 0 0 0 5-5l-2.5 2.5-2-.5-.5-2z"/>',
    overview: '<rect x="4" y="4" width="7" height="7" rx="1.5"/><rect x="13" y="4" width="7" height="7" rx="1.5"/><rect x="4" y="13" width="7" height="7" rx="1.5"/><rect x="13" y="13" width="7" height="7" rx="1.5"/>',
    environments: '<path d="M4 20V8l8-4 8 4v12"/><path d="M9 20v-6h6v6M4 20h16"/>',
    users: '<circle cx="9" cy="8" r="3.5"/><path d="M3 20c.8-3.4 3.2-5 6-5s5.2 1.6 6 5"/><circle cx="17" cy="9" r="2.5"/><path d="M16 14.5c2.3.2 4 1.6 4.8 4"/>',
    projects: '<path d="M4 6a2 2 0 0 1 2-2h4l2 2h6a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2z"/>',
    roles: '<path d="M12 3l7 3v5c0 4.5-3 8.2-7 10-4-1.8-7-5.5-7-10V6z"/><path d="M9 12l2 2 4-4"/>',
    referentials: '<path d="M5 4h11l3 3v13H5z"/><path d="M9 9h7M9 13h7M9 17h4"/>',
    ai: '<path d="M12 3l1.8 4.7L18.5 9.5l-4.7 1.8L12 16l-1.8-4.7L5.5 9.5l4.7-1.8z"/><path d="M18 15l.8 2.2L21 18l-2.2.8L18 21l-.8-2.2L15 18l2.2-.8z"/>',
    audit: '<circle cx="12" cy="12" r="8"/><path d="M12 7.5V12l3 2"/>',
    lifecycles: '<circle cx="5" cy="12" r="2.5"/><circle cx="12" cy="6" r="2.5"/><circle cx="19" cy="12" r="2.5"/><path d="M7 10.6l3-3M14 7.4l3 3M7.5 13.5c2.5 3 6.5 3 9 0"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    go: '<path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5"/>',
  };
  const icon = (k, cls) => `<svg class="${cls || "cat-ico"}" viewBox="0 0 24 24" aria-hidden="true">${ICONS[k] || ICONS.overview}</svg>`;
  const MOD_ICON = '<circle cx="12" cy="12" r="3"/><path d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3M5.3 5.3l2.1 2.1M16.6 16.6l2.1 2.1M5.3 18.7l2.1-2.1M16.6 7.4l2.1-2.1"/><path d="M12 8.5V6M15.5 12H18"/>';

  // ---- the view ------------------------------------------------------------------------------------
  const view = document.createElement("section");
  view.id = "admin-view";
  view.hidden = true;
  const anchor = $("trace-view") || $("manufacturing-view") || $("catalog-view");
  if (anchor) anchor.after(view); else document.body.appendChild(view);
  view.innerHTML = `
  <nav class="cat-side dock-panel cat-dock ad-dock" aria-label="Admin">
    <header class="dock-head"><span class="dock-title" id="ad-dock-title"></span></header>
    <div class="dock-body cat-dock-body"><button type="button" class="ad-side-toggle" id="ad-side-toggle"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M15 6l-6 6 6 6"/></svg></button><ul id="ad-sections" class="cat-categories"></ul></div>
    <div class="ad-side-grip" id="ad-side-grip" role="separator" aria-orientation="vertical" tabindex="0"></div>
  </nav>
  <div class="cat-main ad-main">
    <header class="cat-head cat-head-row">
      <div><h2 id="ad-title"></h2><p class="cat-sub" id="ad-sub"></p></div>
      <div class="ad-head-btns" id="ad-head-btns"></div>
    </header>
    <div id="ad-msg" aria-live="polite"></div>
    <div id="ad-body"></div>
  </div>
  <aside id="ad-right" class="ad-right" hidden><div id="ad-sheet"></div></aside>`;

  const st = { section: "overview", envs: [], users: [], projects: [], roles: null, audit: [], auditKind: "", q: "",
    sel: null, sheet: null, dirty: false, msg: null };
  try { const s = localStorage.getItem(SEC_KEY); if (SECTIONS.includes(s)) st.section = s; } catch (e) { /* default */ }

  const me = () => (window.electraIdentity ? window.electraIdentity() : { name: "", email: "" });
  async function api(method, url, body) {
    try {
      const r = await fetch(url, { method, headers: body ? { "Content-Type": "application/json" } : {}, body: body ? JSON.stringify(body) : undefined });
      return await r.json();
    } catch (e) { return { ok: false, errors: [{ code: "NETWORK", message: String(e) }] }; }
  }
  const errOf = (r) => ((r && r.errors && r.errors[0]) || {}).message || "?";
  const codeOf = (r) => ((r && r.errors && r.errors[0]) || {}).code || "";
  function say(text, kind) {
    st.msg = text ? { text, kind: kind || "ok" } : null;
    $("ad-msg").innerHTML = st.msg ? `<div class="cat-msg ${h(st.msg.kind)}">${h(st.msg.text)}</div>` : "";
    if (text && typeof window.electraNotify === "function" && kind === "err") window.electraNotify(text, "error");
  }
  const when = (ts) => { if (!ts) return "—"; try { return new Date(ts * 1000).toLocaleString(typeof currentLocale === "function" ? currentLocale() : undefined, { dateStyle: "short", timeStyle: "short" }); } catch (e) { return ""; } };
  const opts = (list, cur, key) => list.map((x) => `<option value="${h(x)}"${x === cur ? " selected" : ""}>${h(key ? tr(key + x) : x)}</option>`).join("");
  const badge = (s) => `<span class="cat-badge ad-st ad-st-${h(s)}">${h(tr("ad.st." + s))}</span>`;
  const tplBadge = () => `<span class="cat-badge mine ad-tpl" title="${h(tr("ad.tpl.mark.tip"))}">${h(tr("ad.tpl.badge"))}</span>`;
  const leaveOk = () => { if (!st.dirty) return true; if (!window.confirm(tr("ad.confirm.leave"))) return false; st.dirty = false; return true; };

  // ---- loading ---------------------------------------------------------------------------------------
  async function load(what) {
    const need = what || st.section;
    const jobs = [];
    if (["overview", "environments", "users", "projects"].includes(need) || !st.envs.length) jobs.push(api("GET", "/admin/environments").then((r) => { if (r.ok) st.envs = r.environments; }));
    if (["overview", "users", "environments"].includes(need)) jobs.push(api("GET", "/admin/users").then((r) => { if (r.ok) st.users = r.users; }));
    if (need === "roles" || !st.roles) jobs.push(api("GET", "/admin/roles").then((r) => { if (r.ok) st.roles = r; }));
    if (need === "audit") jobs.push(api("GET", `/admin/audit?limit=300${st.auditKind ? "&kind=" + encodeURIComponent(st.auditKind) : ""}`).then((r) => { if (r.ok) st.audit = r.entries; }));
    if (need === "overview") {
      jobs.push(api("GET", "/admin/overview").then((r) => { if (r.ok) st.overview = r; }));
      const em = me().email;
      jobs.push((em ? api("GET", `/admin/whoami?email=${encodeURIComponent(em)}`) : Promise.resolve({ ok: true, user: null })).then((r) => { st.whoami = r.ok ? r.user : null; }));
    }
    if (need === "referentials") jobs.push(api("GET", "/admin/referentials").then((r) => { if (r.ok) st.refs = r; }));
    if (need === "lifecycles" && window.electraLifecycle) jobs.push(window.electraLifecycle.overview(true).then((r) => { st.lc = r; }).catch(() => { st.lc = null; }));
    if (need === "ai") jobs.push(api("GET", "/assistant/settings").then((r) => { st.ai = r; }));
    await Promise.all(jobs);
    if (need === "rules_twin" || need === "rules_ops") await loadRulesEnv();
    if (need === "rules_ops") { const r = await api("GET", "/library/operations"); st.opsCat = r.ok ? r : { categories: [], operations: [] }; st.opsWork = null; }
  }

  // the environment whose digital twin rules are shown (Rules > Model update): remembered per browser
  async function loadRulesEnv(id) {
    if (!st.envs.length) { const r = await api("GET", "/admin/environments"); if (r.ok) st.envs = r.environments; }
    let want = id || st.rulesEnv;
    if (!want) { try { want = localStorage.getItem(RULES_ENV_KEY) || ""; } catch (e) { want = ""; } }
    const live = st.envs.filter((e) => e.status !== "archived");
    if (!st.envs.some((e) => e.id === want)) want = (live[0] || st.envs[0] || {}).id || "";
    st.rulesEnv = want;
    try { localStorage.setItem(RULES_ENV_KEY, want); } catch (e) { /* session */ }
    st.rulesData = null;
    if (want) { const r = await api("GET", `/admin/environments/${want}`); if (r.ok) st.rulesData = r.environment; }
  }

  // ---- left: sections --------------------------------------------------------------------------------
  function renderSide() {
    $("ad-dock-title").textContent = tr("ad.dock");
    const n = { environments: st.envs.filter((e) => e.status !== "archived").length, users: st.users.filter((u) => u.status === "active").length };
    // the sections in three groups; a section not listed in a group (added later) goes in the last one
    const GROUPS = [["org", ["overview", "environments", "users"]], ["gov", ["roles", "lifecycles", "rules_twin", "rules_ops", "audit"]], ["platform", ["referentials", "ai"]]];
    const placed = new Set(GROUPS.flatMap((g) => g[1]));
    GROUPS[GROUPS.length - 1][1].push(...SECTIONS.filter((x) => !placed.has(x)));
    const item = (s) => `<li><button type="button" class="cat-cat${s === st.section ? " on" : ""}${SUB_OF[s] ? " ad-subsec" : ""}" data-sec="${s}" title="${h(tr("ad.s." + s))}"${s === st.section ? ' aria-current="page"' : ""}>
      ${icon(s)}<span>${h(tr("ad.s." + s))}</span><em>${n[s] != null && n[s] ? n[s] : ""}</em></button></li>`;
    // a parent entry ("Rules") before the first of its sub-sections
    const parent = (s, list, i) => (SUB_OF[s] && (i === 0 || SUB_OF[list[i - 1]] !== SUB_OF[s])
      ? `<li><button type="button" class="cat-cat ad-parent${SUB_OF[st.section] === SUB_OF[s] ? " open" : ""}" data-sec="${s}" title="${h(tr("ad.s." + SUB_OF[s]))}">${icon(SUB_OF[s])}<span>${h(tr("ad.s." + SUB_OF[s]))}</span><em></em></button></li>` : "");
    // the Rules: their parent entry, then each category (Model, Manufacturing) with its sections
    const rulesBlock = (items) => {
      const own = items.filter((x) => SUB_OF[x] === "rules");
      return parent(own[0], own, 0) + RULE_CATS.map((c) => {
        const secs = own.filter((x) => (RULE_CAT_OF[x] || "model") === c);
        return `<li class="ad-rcat" role="presentation" title="${h(tr("ad.rcat." + c + ".tip"))}">${h(tr("ad.rcat." + c))}</li>`
          + (secs.length ? secs.map(item).join("") : `<li class="ad-rcat-empty" role="presentation">${h(tr("ad.rcat.empty"))}</li>`);
      }).join("");
    };
    $("ad-sections").innerHTML = GROUPS.map(([g, list]) => {
      const items = list.filter((x) => SECTIONS.includes(x));
      let rulesDone = false;
      return items.length ? `<li class="ad-group" role="presentation">${h(tr("ad.g." + g))}</li>${items.map((x, i) => {
        if (SUB_OF[x] !== "rules") return parent(x, items, i) + item(x);
        if (rulesDone) return "";
        rulesDone = true;
        return rulesBlock(items);
      }).join("")}` : "";
    }).join("");
    $("ad-sections").querySelectorAll("[data-sec]").forEach((b) => { b.onclick = () => setSection(b.dataset.sec); });
    sideLabels();
  }

  // ---- the menu on the left: folded (icons only) / unfolded, and its width dragged by its right edge
  // (double-click on the edge: default width); both remembered per browser
  const SIDE_KEY = "electra.admin.side";
  const SIDE_DEF = 240, SIDE_MIN = 180, SIDE_MAX = 420;
  let side = { folded: false, w: 0 };
  try { side = Object.assign(side, JSON.parse(localStorage.getItem(SIDE_KEY) || "{}") || {}); } catch (e) { /* defaults */ }
  const saveSide = () => { try { localStorage.setItem(SIDE_KEY, JSON.stringify(side)); } catch (e) { /* session */ } };
  function applySide() {
    view.classList.toggle("ad-side-folded", !!side.folded);
    if (side.w) view.style.setProperty("--ad-side-w", side.w + "px"); else view.style.removeProperty("--ad-side-w");
    sideLabels();
  }
  function sideLabels() {
    const b = $("ad-side-toggle"), g = $("ad-side-grip");
    if (!b) return;
    const t = tr(side.folded ? "ad.side.unfold" : "ad.side.fold");
    b.title = t; b.setAttribute("aria-label", t); b.setAttribute("aria-expanded", String(!side.folded));
    g.title = tr("ad.side.grip");
    g.hidden = !!side.folded;
  }
  $("ad-side-toggle").onclick = () => { side.folded = !side.folded; applySide(); saveSide(); };
  (() => {
    const grip = $("ad-side-grip"), nav = view.querySelector(".ad-dock");
    const clamp = (w) => Math.round(Math.max(SIDE_MIN, Math.min(SIDE_MAX, view.clientWidth - 360, w)));
    grip.addEventListener("pointerdown", (e) => {
      if (e.button !== 0 || side.folded) return;
      e.preventDefault();
      const x0 = e.clientX, w0 = nav.getBoundingClientRect().width;
      grip.setPointerCapture(e.pointerId);
      grip.classList.add("on"); document.body.classList.add("ad-resizing");
      const move = (ev) => { side.w = clamp(w0 + ev.clientX - x0); applySide(); };
      const up = () => {
        grip.removeEventListener("pointermove", move); grip.removeEventListener("pointerup", up); grip.removeEventListener("pointercancel", up);
        grip.classList.remove("on"); document.body.classList.remove("ad-resizing"); saveSide();
      };
      grip.addEventListener("pointermove", move); grip.addEventListener("pointerup", up); grip.addEventListener("pointercancel", up);
    });
    grip.addEventListener("dblclick", () => { side.w = 0; applySide(); saveSide(); });
    grip.addEventListener("keydown", (e) => {  // the arrows move the edge (accessibility)
      if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
      e.preventDefault();
      side.w = clamp(nav.getBoundingClientRect().width + (e.key === "ArrowLeft" ? -20 : 20)); applySide(); saveSide();
    });
  })();
  applySide();
  async function setSection(s) {
    if (!leaveOk()) return;
    st.section = s;
    st.sel = null; st.sheet = null;
    try { localStorage.setItem(SEC_KEY, s); } catch (e) { /* session */ }
    say("");
    renderSide();
    renderHead();
    $("ad-body").innerHTML = `<p class="hint">…</p>`;
    renderRight();
    await load(s);
    render();
  }

  function renderHead() {
    $("ad-title").textContent = SUB_OF[st.section] ? [tr("ad.s." + SUB_OF[st.section]), ...(RULE_CAT_OF[st.section] ? [tr("ad.rcat." + RULE_CAT_OF[st.section])] : []), tr("ad.s." + st.section)].join(" › ") : tr("ad.s." + st.section);
    $("ad-sub").textContent = tr("ad.sub." + st.section);
    const btns = $("ad-head-btns");
    btns.innerHTML = st.section === "environments" ? `<button type="button" class="primary cat-new" id="ad-new">${icon("plus", "")}<span>${h(tr("ad.new.env"))}</span></button>`
      : st.section === "users" ? `<button type="button" class="primary cat-new" id="ad-new">${icon("plus", "")}<span>${h(tr("ad.new.user"))}</span></button>`
      : st.section === "roles" ? `<button type="button" class="primary cat-new" id="ad-new">${icon("plus", "")}<span>${h(tr("ad.new.role"))}</span></button>`
      : st.section === "lifecycles" ? `<button type="button" class="primary cat-new" id="ad-lc-open">${icon("lifecycles", "")}<span>${h(tr("lc.openEditor"))}</span></button>` : "";
    if ($("ad-lc-open")) $("ad-lc-open").onclick = () => window.electraLifecycle && window.electraLifecycle.openEditor();
    if ($("ad-new")) $("ad-new").onclick = () => { if (!leaveOk()) return; openSheet({ environments: "env", users: "user", roles: "role" }[st.section], null); };
  }

  // ---- middle: one renderer per section ---------------------------------------------------------------
  function render() {
    renderSide();
    renderHead();
    const fn = { overview: renderOverview, environments: renderEnvs, users: renderUsers, roles: renderRoles,
      referentials: renderRefs, ai: renderAI, audit: renderAudit, lifecycles: renderLifecycles, rules_twin: renderRulesTwin, rules_ops: renderRulesOps }[st.section];
    fn();
    renderRight();
  }
  const tile = (n, label, cls) => `<div class="ad-tile${cls ? " " + cls : ""}"><strong>${h(n)}</strong><span>${h(label)}</span></div>`;

  // Rules > Model update: the tag analysis rules of one environment (scene_identify / scene_potentials),
  // edited in the middle view and sent with Save; the test of the rules beside them
  function renderRulesTwin() {
    const e = st.rulesData;
    if (!st.envs.length) { $("ad-body").innerHTML = `<p class="hint">${h(tr("ad.empty.envs"))}</p>`; return; }
    // st.rulesDraft: rules shown but not saved yet (a proposal added to the editor)
    const tagRules = st.rulesDraft || JSON.parse(JSON.stringify((e && e.settings && e.settings.tag_rules) || { iec_explicit: true, keywords: true, rules: [] }));
    const draft = !!st.rulesDraft;
    st.rulesDraft = null;
    $("ad-body").innerHTML = `<div class="ad-rules-bar"><label class="ad-field ad-rules-env"><span>${h(tr("ad.rules.env"))}</span>
        <select id="ad-rules-env">${st.envs.map((x) => `<option value="${h(x.id)}"${x.id === st.rulesEnv ? " selected" : ""}>${h(x.code)} — ${h(x.name)}${x.status === "archived" ? " (" + h(tr("ad.st.archived")) + ")" : ""}</option>`).join("")}</select></label>
        ${e ? `<span class="hint ad-rules-des">${h(tr("ad.f.designation"))} : ${h(tr("ad.des." + ((e.settings || {}).designation || "iec81346")))}</span>` : ""}
        ${e ? `<button type="button" class="ad-btn" id="ad-rules-propose" title="${h(tr("ad.prop.tip"))}">${h(tr("ad.prop.btn"))}</button>` : ""}
        <span class="ad-spacer"></span>
        <span class="ad-rules-save" id="ad-rules-save" hidden><span class="ad-dirty-t">${h(tr("ad.dirty"))}</span>
          <button type="button" class="ad-btn" id="ad-rules-cancel">${h(tr("ad.cancel"))}</button><button type="button" class="primary" id="ad-rules-ok">${h(tr("ad.save"))}</button></span></div>
      ${e ? `<div class="ad-rules-grid">
        <form class="ad-form ad-rules-form" id="ad-form" autocomplete="off">
          <div class="ad-tags" id="ad-tags">
            <p class="hint">${h(tr("ad.tags.help"))}</p>
            <label class="ad-chk"><input type="checkbox" name="tag_iec"${tagRules.iec_explicit ? " checked" : ""}> ${h(tr("ad.tags.iec"))}</label>
            <p class="hint ad-tags-builtin">${h(tr("ad.tags.kw"))}</p>
            <div id="ad-tag-rules"></div>
            <div id="ad-pot-rules"></div>
            <div id="ad-hier-rules"></div>
          </div></form>
        <div class="ad-rules-split" id="ad-rules-split" role="separator" aria-orientation="vertical" tabindex="0" title="${h(tr("ad.split.tip"))}"></div>
        <aside class="ad-rules-test"><h4 class="ad-h4">${h(tr("ad.tags.test"))}</h4>
          <p class="hint">${h(tr("ad.tags.test.help"))}</p>
          <label class="ad-field"><span>${h(tr("ad.tags.test.names"))}</span><textarea id="ad-tag-names" rows="6" spellcheck="false" class="ad-mono"
            placeholder="LOC-B12 Salle pompes&#10;F_PU101 Pompe de relevage&#10;P101_MTR ; semantique.typeObjet=Equipement"></textarea></label>
          <div class="ad-row"><select id="ad-tag-proj"><option value="">${h(tr("ad.tags.test.typed"))}</option>${projectOptions(instProjects(e), tr("ad.tags.test.project"))}</select>
            <button type="button" class="ad-btn" id="ad-tag-run">${h(tr("ad.tags.test.run"))}</button></div>
          <div id="ad-tag-res"></div></aside></div>` : ""}`;
    $("ad-rules-env").onchange = async (ev) => {
      if (!leaveOk()) { ev.target.value = st.rulesEnv; return; }
      await loadRulesEnv(ev.target.value); renderRulesTwin();
    };
    if (!e) return;
    const form = $("ad-form");
    const mark = () => { st.dirty = true; $("ad-rules-save").hidden = false; };
    form.addEventListener("input", mark);
    form.addEventListener("change", mark);
    form.addEventListener("submit", (ev) => ev.preventDefault());
    wireTagRules(tagRules);
    if (draft) mark();  // the proposal added: to save (or cancel)
    $("ad-rules-propose").onclick = () => openPropose(e);
    $("ad-rules-cancel").onclick = async () => { st.dirty = false; await loadRulesEnv(st.rulesEnv); renderRulesTwin(); };
    $("ad-rules-ok").onclick = async () => {
      const empty = emptyRuleError();
      if (empty) { say(empty.msg, "err"); markRuleError(empty.key); return; }
      const r = await api("POST", `/admin/environments/${e.id}`, { settings: { tag_rules: readTagRules() }, version: e.version, author: me() });
      if (!r.ok) {
        if (codeOf(r) === "CONCURRENT_MODIFICATION") { st.dirty = false; say(tr("ad.stale"), "warn"); await loadRulesEnv(st.rulesEnv); return renderRulesTwin(); }
        say(tr("ad.err", { msg: errOf(r) }), "err"); markRuleError(errOf(r)); return;
      }
      markRuleError("");
      st.dirty = false; say(tr("ad.saved"));
      st.rulesData = r.environment;
      const i = st.envs.findIndex((x) => x.id === r.environment.id); if (i >= 0) st.envs[i] = { ...st.envs[i], version: r.environment.version };
      renderRulesTwin();
    };
  }

  // rules proposed from a project's synchronised model: the project chosen, the proposal analysed by the server, the
  // rules ticked added to the editor (not saved: the person reviews them, then saves)
  function openPropose(e) {
    let dlg = $("ad-prop");
    if (!dlg) { dlg = document.createElement("dialog"); dlg.id = "ad-prop"; dlg.className = "ad-prop"; document.body.appendChild(dlg); }
    dlg.innerHTML = `<form method="dialog" class="ad-prop-f"><h3>${h(tr("ad.prop.title"))}</h3><p class="hint">${h(tr("ad.prop.help"))}</p>
      <label class="ad-field"><span>${h(tr("ad.prop.project"))}</span><select id="ad-prop-proj"><option value="">${h(tr("ad.prop.pick"))}</option>${projectOptions(syncedProjects(e), tr("ad.prop.project"))}</select></label>
      ${syncedProjects(e).length ? "" : `<p class="hint ad-prop-none">${h(tr("ad.prop.none"))}</p>`}
      <div id="ad-prop-res"></div>
      <div class="ad-prop-act"><button type="button" class="ad-btn" id="ad-prop-run" disabled>${h(tr("ad.prop.run"))}</button>
        <button type="button" class="primary" id="ad-prop-add" disabled>${h(tr("ad.prop.add"))}</button><button type="submit" class="ad-btn">${h(tr("ad.prop.cancel"))}</button></div></form>`;
    let prop = null;
    const rkey = (x) => `${x.domain}|${x.kind}|${x.prop || ""}|${x.pattern}`;
    // the rule pattern of a list of S3D types, as the server writes it (raw_sync._type_pattern)
    const typePattern = (types) => `^(?:${types.map((t) => t.replace(/[.*+?^${}()|[\]\\\-#&~]/g, "\\$&")).join("|")})$`;
    // the environment's sub-category standing for a proposed one: the same id, or the same name
    const sameKind = (c) => (tagKinds[c.domain] || []).find((x) => x.id === c.id || (x.label || "").toLowerCase() === c.label.toLowerCase());
    const sel = $("ad-prop-proj");
    sel.onchange = () => { $("ad-prop-run").disabled = !sel.value; $("ad-prop-add").disabled = true; $("ad-prop-res").innerHTML = ""; };
    $("ad-prop-run").onclick = async () => {
      $("ad-prop-res").textContent = "…";
      const r = await api("GET", `/admin/tag-rules/propose?project_id=${encodeURIComponent(sel.value)}&lang=${encodeURIComponent((typeof PREFS !== "undefined" && PREFS.lang) || "fr")}`);
      if (!r.ok) { $("ad-prop-res").innerHTML = `<p class="ad-msg err">${h(errOf(r))}</p>`; return; }
      prop = r;
      const key = (x) => `${x.domain}|${x.kind}|${x.prop || ""}|${x.pattern}`;
      const haveRules = readTagRules().rules;
      const rows = r.rules.map((x, i) => {
        const ex = haveRules.find((y) => key(y) === key(x)), c = r.counts[i];
        // the same rule, but without the terminal strip the proposal reads: completed (not added twice)
        const fill = !!(ex && x.strip_prop && !ex.strip_prop && !ex.strip);
        const dup = !!ex && !fill;
        return `<label class="ad-prop-row${dup ? " dup" : ""}"><input type="checkbox" data-pi="${i}"${fill ? ' data-fill="1"' : ""}${dup ? "" : " checked"}>
          <span><b>${h(tr("ad.tags.d." + x.domain))} › ${h(kindName(x.kind))}</b> — ${h(tr("ad.prop.objects", { n: c.objects }))}${dup ? ` <em>(${h(tr("ad.prop.dup"))})</em>` : ""}${
            fill ? ` <em>(${h(tr("ad.prop.fill", { p: x.strip_prop }))})</em>` : ""}
          <small>${h([...Object.keys(c.types), ...Object.entries(c.by || {}).flatMap(([k, v]) => Object.keys(v).map((x) => `${k} = ${x}`))].join(", "))}${
            c.examples.length ? " · " + h(c.examples.join(", ")) : ""}</small></span></label>`;
      }).join("");
      // the categories proposed besides (Doors, Relays…): not ticked -- the person chooses (user request 2026-11-27)
      const catRows = (r.categories || []).map((c, i) => {
        const have = sameKind(c);
        // already there: ALL its rules (a category of the environment may lack the rules reading the objects' data --
        // ticked, only the missing ones are added)
        const ex = (c.rules || [c.rule]).every((x) => haveRules.some((y) => key(y) === key({ ...x, kind: have ? have.id : c.id })));
        const bases = [...new Set(Object.values(c.base).map((b) => kindName(b[1])))].join(", ");
        return `<label class="ad-prop-row${ex ? " dup" : ""}"><input type="checkbox" data-ci="${i}"${ex ? " disabled" : ""}>
          <span><b>${h(tr("ad.tags.d." + c.domain))} › ${h(have ? subLabel(have) : c.label)}</b> — ${h(tr("ad.prop.objects", { n: c.objects }))}
          <em>(${h(ex ? tr("ad.prop.dup") : have ? tr("ad.prop.cat.have") : tr("ad.prop.cat.new"))})</em> ${bases ? `<em>${h(tr("ad.prop.cat.instead", { k: bases }))}</em>` : ""}
          <small>${h([...Object.keys(c.types), ...Object.entries(c.by || {}).flatMap(([k, v]) => Object.keys(v).map((x) => `${k} = ${x}`))].join(", "))}${
            c.examples.length ? " · " + h(c.examples.join(", ")) : ""}</small></span></label>`;
      }).join("");
      $("ad-prop-res").innerHTML = `<p class="hint">${h(tr("ad.prop.src", { s: r.sources.join(", "), m: r.models }))}</p><div class="ad-prop-list">${rows}</div>
        ${catRows ? `<p class="hint ad-prop-cats">${h(tr("ad.prop.cats"))}</p><div class="ad-prop-list">${catRows}</div>` : ""}
        ${r.hierarchy ? `<label class="ad-prop-row"><input type="checkbox" id="ad-prop-hier" checked><span><b>${h(tr("ad.prop.hier", { n: r.hierarchy.mounted_objects }))}</b></span></label>` : ""}
        ${r.strips ? `<p class="hint ad-prop-strips">${h(tr("ad.prop.strips", { t: r.strips.by_tag, a: r.strips.by_assembly,
            r: tr(r.strips.same_grouping === false ? "ad.prop.strips.diff" : "ad.prop.strips.same") }))}<br>${h(tr("ad.prop.strips.codes", {
            l: r.strips.codes.map((c) => `${c[0]} ↔ ${c[1] || "—"} (${c[2]})`).join(" ; ") }))}</p>` : ""}
        ${r.wires && !r.rules.some((x) => x.kind === "wire") ? `<p class="hint">${h(tr("ad.prop.wires", { n: r.wires }))}</p>` : ""}`;
      $("ad-prop-add").disabled = false;
    };
    $("ad-prop-add").onclick = () => {
      if (!prop) return;
      const cur = readTagRules();
      const boxes = [...dlg.querySelectorAll("[data-pi]:checked")];
      const picked = boxes.map((b) => prop.rules[Number(b.dataset.pi)]);
      boxes.forEach((b, k) => {
        const r = picked[k];
        if (b.dataset.fill) {  // the rule already there: its terminal strip read in the property
          const ex = cur.rules.find((y) => `${y.domain}|${y.kind}|${y.prop || ""}|${y.pattern}` === `${r.domain}|${r.kind}|${r.prop || ""}|${r.pattern}`);
          if (ex) { ex.strip_prop = r.strip_prop; ex._strip = "prop"; return; }
        }
        const nr = { ...r, _src: "prop", ...(r.strip_prop ? { _strip: "prop" } : {}) };
        // a Cable rule before the Wire rules already there: the first rule met wins, the cores of a cable would stay
        // wires otherwise (user report 2026-11-30: "the 4-core cable is not in the explorer")
        const wi = r.kind === "cable" ? cur.rules.findIndex((y) => (y.domain || "system") === r.domain && y.kind === "wire") : -1;
        if (wi >= 0) cur.rules.splice(wi, 0, nr); else cur.rules.push(nr);
      });
      // the categories ticked: the sub-category created (or the environment's own of that name), its rule added, its
      // types taken out of the standard rule they were in (the one proposed, or the same rule already there)
      const out = new Map();  // key of a standard rule -> its types leaving it
      const catAdd = {};  // domain -> the rules of its categories ticked, in the order proposed
      let nCat = 0;
      for (const b of dlg.querySelectorAll("[data-ci]:checked")) {
        const c = prop.categories[Number(b.dataset.ci)];
        cur.kinds = cur.kinds || {};
        const list = cur.kinds[c.domain] || (cur.kinds[c.domain] = []);
        let k = list.find((x) => x.id === c.id || (x.label || "").toLowerCase() === c.label.toLowerCase());
        if (!k) { k = { id: c.id, label: c.label, names: c.names }; list.push(k); }
        // before the other rules of its domain: the first rule that matches wins, and a door read in its description
        // is also a "Mounting Plate" by its type -- the categories in the order proposed (their keywords' priority: a
        // relay "de protection" is a relay), one block per domain (user request 2026-12-01)
        const add = (c.rules || [c.rule]).map((x) => ({ ...x, kind: k.id, _src: "prop" }))
          .filter((x) => !cur.rules.some((y) => `${y.domain}|${y.kind}|${y.prop || ""}|${y.pattern}` === `${x.domain}|${x.kind}|${x.prop || ""}|${x.pattern}`));
        (catAdd[c.domain] = catAdd[c.domain] || []).push(...add);
        nCat++;
        for (const [t, bk] of Object.entries(c.base)) {
          // (a standard kind of many types is split in several rules: the one holding this type)
          const i = prop.rules.findIndex((x, j) => x.domain === bk[0] && x.kind === bk[1] && t in (prop.counts[j].types || {}));
          if (i < 0) continue;
          const kk = rkey(prop.rules[i]);
          if (!out.has(kk)) out.set(kk, { types: Object.keys(prop.counts[i].types), gone: new Set() });
          out.get(kk).gone.add(t);
        }
      }
      for (const [dom, add] of Object.entries(catAdd)) {
        const at = cur.rules.findIndex((y) => y.domain === dom);
        cur.rules.splice(at < 0 ? cur.rules.length : at, 0, ...add);
      }
      for (const [kk, o] of out) {
        const left = o.types.filter((t) => !o.gone.has(t));
        cur.rules = cur.rules.filter((y) => {
          if (rkey(y) !== kk) return true;
          if (!left.length) return false;
          y.pattern = typePattern(left);
          return true;
        });
      }
      if (prop.hierarchy && $("ad-prop-hier") && $("ad-prop-hier").checked) {
        cur.hierarchy = cur.hierarchy || {};
        cur.hierarchy.mounted = { ...(cur.hierarchy.mounted || {}), ...prop.hierarchy.mounted };
      }
      dlg.close();
      st.rulesDraft = cur;
      renderRulesTwin();
      say(tr("ad.prop.added", { n: picked.length + nCat }));
    };
    dlg.showModal();
  }

  // Rules > Manufacturing > Operations: the operations of one environment (settings.operations), by trade.
  // st.opsWork: the list being edited, null = the environment's saved one ({items} or null = the defaults)
  const OPS_CATS = ["mechanical", "electrical", "assembly"];
  function renderRulesOps() {
    const e = st.rulesData, catalog = (st.opsCat && st.opsCat.operations) || [];
    if (!st.envs.length) { $("ad-body").innerHTML = `<p class="hint">${h(tr("ad.empty.envs"))}</p>`; return; }
    const saved = e && e.settings ? e.settings.operations : null;
    if (st.opsWork === null || st.opsWork === undefined) st.opsWork = { items: saved && saved.items ? JSON.parse(JSON.stringify(saved.items)) : null };
    const work = st.opsWork;
    const byId = Object.fromEntries(catalog.map((o) => [o.id, o]));
    const fr = uiLang() === "fr";
    const opName = (o) => (!fr && o.name_en ? o.name_en : o.name);
    // the items shown: the list, or the default operations when the environment never chose
    const items = work.items || catalog.filter((o) => !o.editable).map((o) => ({ op: o.id }));
    const view = (it) => (it.op ? (byId[it.op] ? { ...byId[it.op], key: it.op } : null)
      : { id: it.id, key: it.id || it._k, category: it.category, name: it.name, description: it.description, origin: "environment" });
    const missing = items.filter((it) => it.op && !byId[it.op]).length;
    const taken = new Set(items.filter((it) => it.op).map((it) => it.op));
    $("ad-body").innerHTML = `<div class="ad-rules-bar"><label class="ad-field ad-rules-env"><span>${h(tr("ad.rules.env"))}</span>
        <select id="ad-rules-env">${st.envs.map((x) => `<option value="${h(x.id)}"${x.id === st.rulesEnv ? " selected" : ""}>${h(x.code)} — ${h(x.name)}${x.status === "archived" ? " (" + h(tr("ad.st.archived")) + ")" : ""}</option>`).join("")}</select></label>
        <span class="ad-spacer"></span>
        <button type="button" class="ad-btn" id="ad-ops-catalog">${h(tr("ad.ops.catalog"))}</button>
        ${work.items ? `<button type="button" class="ad-btn" id="ad-ops-reset">${h(tr("ad.ops.reset"))}</button>` : ""}
        <span class="ad-rules-save" id="ad-rules-save"${st.dirty ? "" : " hidden"}><span class="ad-dirty-t">${h(tr("ad.dirty"))}</span>
          <button type="button" class="ad-btn" id="ad-rules-cancel">${h(tr("ad.cancel"))}</button><button type="button" class="primary" id="ad-rules-ok">${h(tr("ad.save"))}</button></span></div>
      ${e ? `<p class="hint ad-ops-state">${h(work.items ? tr("ad.ops.custom", { n: items.length - missing }) : tr("ad.ops.default", { n: items.length }))}
          ${missing ? `<br>${h(tr("ad.ops.missing", { n: missing }))}` : ""}</p>
        <div class="ad-ops-grid">${OPS_CATS.map((c) => {
          const rows = items.map((it, i) => ({ it, i, o: view(it) })).filter((x) => x.o && x.o.category === c);
          const free = catalog.filter((o) => o.category === c && !taken.has(o.id));
          return `<section class="ad-ops-col" data-cat="${c}"><h4 class="ad-h4">${h(tr("ad.ops.cat." + c))} <em>${rows.length}</em></h4>
            <ol class="ad-ops-list">${rows.map(({ it, i, o }, k) => `<li data-i="${i}"><span class="ad-ops-name" title="${h(fr || !o.description_en ? o.description || "" : o.description_en)}">${h(opName(o))}</span>
              ${o.origin === "reference" ? "<span></span>" : `<span class="cat-badge ad-ops-o ad-ops-o-${h(o.origin)}">${h(tr("ad.ops.o." + o.origin))}</span>`}
              <span class="ad-ops-btns">${o.origin === "environment" ? `<button type="button" class="ad-ops-b" data-act="rename" title="${h(tr("ad.ops.rename"))}" aria-label="${h(tr("ad.ops.rename"))}">✎</button>` : ""}
                <button type="button" class="ad-ops-b" data-act="up" title="${h(tr("ad.ops.up"))}" aria-label="${h(tr("ad.ops.up"))}"${k ? "" : " disabled"}>↑</button>
                <button type="button" class="ad-ops-b" data-act="down" title="${h(tr("ad.ops.down"))}" aria-label="${h(tr("ad.ops.down"))}"${k < rows.length - 1 ? "" : " disabled"}>↓</button>
                <button type="button" class="ad-ops-b ad-ops-x" data-act="remove" title="${h(tr("ad.ops.remove"))}" aria-label="${h(tr("ad.ops.remove"))}">×</button></span></li>`).join("")
              || `<li class="hint ad-ops-none">${h(tr("ad.ops.empty"))}</li>`}</ol>
            <select class="ad-ops-add" data-cat="${c}"><option value="">${h(tr("ad.ops.add"))}</option>${free.length ? free.map((o) =>
              `<option value="${h(o.id)}">${h(opName(o))}${o.editable ? " — " + h(tr("ad.ops.o.catalog")) : ""}</option>`).join("") : `<option value="" disabled>${h(tr("ad.ops.add.none"))}</option>`}</select>
            <button type="button" class="ad-link ad-ops-own" data-cat="${c}">${h(tr("ad.ops.own"))}</button></section>`;
        }).join("")}</div>` : ""}`;
    $("ad-rules-env").onchange = async (ev) => {
      if (!leaveOk()) { ev.target.value = st.rulesEnv; return; }
      await loadRulesEnv(ev.target.value); st.opsWork = null; renderRulesOps();
    };
    $("ad-ops-catalog").onclick = () => {
      if (!leaveOk()) return;
      if (typeof window.electraSetModule !== "function") return;
      window.electraSetModule("catalog");
      setTimeout(() => { if (window.electraCatalogUI) window.electraCatalogUI.setTab("ops"); }, 200);
    };
    if (!e) return;
    // every change starts from the items shown (the defaults become the environment's own list)
    const change = (fn) => { const list = items.map((x) => ({ ...x })); fn(list); st.opsWork = { items: list }; st.dirty = true; renderRulesOps(); };
    if ($("ad-ops-reset")) $("ad-ops-reset").onclick = () => {
      if (!window.confirm(tr("ad.ops.reset.ask"))) return;
      st.opsWork = { items: null }; st.dirty = true; renderRulesOps();
    };
    $("ad-body").querySelectorAll(".ad-ops-list [data-act]").forEach((b) => {
      b.onclick = () => {
        const li = b.closest("li"), i = Number(li.dataset.i), c = li.closest(".ad-ops-col").dataset.cat;
        const same = items.map((it, j) => ({ j, o: view(it) })).filter((x) => x.o && x.o.category === c).map((x) => x.j);
        const pos = same.indexOf(i);
        if (b.dataset.act === "remove") return change((l) => l.splice(i, 1));
        if (b.dataset.act === "rename") {
          const v = window.prompt(tr("ad.ops.rename.prompt"), items[i].name || "");
          if (v && v.trim()) change((l) => { l[i].name = v.trim(); });
          return;
        }
        const k = same[pos + (b.dataset.act === "up" ? -1 : 1)];
        if (k == null) return;
        change((l) => { const tmp = l[i]; l[i] = l[k]; l[k] = tmp; });
      };
    });
    $("ad-body").querySelectorAll(".ad-ops-add").forEach((sel) => {
      sel.onchange = () => { if (sel.value) { const id = sel.value; change((l) => l.push({ op: id })); } };
    });
    $("ad-body").querySelectorAll(".ad-ops-own").forEach((b) => {
      b.onclick = () => {
        const v = window.prompt(tr("ad.ops.own.prompt", { c: tr("ad.ops.cat." + b.dataset.cat) }), "");
        if (v && v.trim()) change((l) => l.push({ category: b.dataset.cat, name: v.trim(), description: "" }));
      };
    });
    $("ad-rules-cancel").onclick = async () => { st.dirty = false; st.opsWork = null; await loadRulesEnv(st.rulesEnv); renderRulesOps(); };
    $("ad-rules-ok").onclick = async () => {
      const ops = work.items ? { items: work.items.map((x) => (x.op ? { op: x.op } : { id: x.id, category: x.category, name: x.name, description: x.description || "" })) } : null;
      const r = await api("POST", `/admin/environments/${e.id}`, { settings: { operations: ops }, version: e.version, author: me() });
      if (!r.ok) {
        if (codeOf(r) === "CONCURRENT_MODIFICATION") { st.dirty = false; st.opsWork = null; say(tr("ad.stale"), "warn"); await loadRulesEnv(st.rulesEnv); return renderRulesOps(); }
        say(tr("ad.err", { msg: errOf(r) }), "err"); return;
      }
      st.dirty = false; st.opsWork = null; say(tr("ad.saved"));
      st.rulesData = r.environment;
      const j = st.envs.findIndex((x) => x.id === r.environment.id); if (j >= 0) st.envs[j] = { ...st.envs[j], version: r.environment.version };
      renderRulesOps();
    };
  }

  function renderOverview() {
    const o = st.overview || { environments: {}, users: {}, projects: 0, projects_placed: 0 };
    const w = st.whoami, id = me();
    const you = !id.email ? `<p class="hint">${h(tr("ad.you.noid"))}</p>`
      : w ? `<p><strong>${h(w.name || w.email)}</strong> · ${h(w.email)} ${badge(w.status)}</p><ul class="ad-plain">${w.memberships.map((m) => `<li>${h(m.env_code)} — ${h(m.env_name)} : <b>${h(roleName(m.role))}</b></li>`).join("") || `<li class="hint">${h(tr("ad.none"))}</li>`}</ul>`
        : `<p class="hint">${h(tr("ad.you.none", { email: id.email }))}</p><button type="button" class="ad-btn" id="ad-me-create">${h(tr("ad.you.create"))}</button>`;
    // what needs an administrator's attention, each with its way out
    const todo = [];
    for (const e of st.envs) {
      if (e.status === "active" && e.members && !e.admins) todo.push({ kind: "err", text: tr("ad.todo.noadmin", { code: e.code }), act: tr("ad.todo.noadmin.do"), go: () => openSheet("env", e.id) });
      if (e.status === "suspended") todo.push({ kind: "warn", text: tr("ad.todo.suspended", { code: e.code }), act: tr("ad.todo.suspended.do"), go: () => openSheet("env", e.id) });
    }
    if (o.projects > o.projects_placed) todo.push({ kind: "warn", text: tr("ad.todo.unplaced", { n: o.projects - o.projects_placed, t: o.projects }), act: tr("ad.todo.unplaced.do"),
      go: () => window.electraSetModule && window.electraSetModule("manage") });
    const lonely = st.users.filter((u) => u.status === "active" && !u.memberships.length).length;
    if (lonely) todo.push({ kind: "warn", text: tr("ad.todo.nomember", { n: lonely }), act: tr("ad.todo.nomember.do"), go: () => setSection("users") });
    const summary = tr("ad.summary", { envs: o.environments.active || 0, users: o.users.active || 0, placed: o.projects_placed, projects: o.projects, last: when(o.last_change) });
    $("ad-body").innerHTML = `
      <p class="ad-summary">${h(summary)}</p>
      <section class="ad-todo" aria-labelledby="ad-todo-h"><h3 class="ad-h3" id="ad-todo-h">${h(tr("ad.todo"))}${todo.length ? ` <span class="ad-count">${todo.length}</span>` : ""}</h3>
        ${todo.length ? `<ul class="ad-todo-list">${todo.map((x, i) => `<li class="ad-todo-${x.kind}"><span class="ad-todo-dot" aria-hidden="true"></span><span class="ad-todo-text">${h(x.text)}</span>
          <button type="button" class="ad-link" data-todo="${i}">${h(x.act)} →</button></li>`).join("")}</ul>` : `<p class="hint ad-todo-none">${h(tr("ad.todo.none"))}</p>`}</section>
      <p class="hint ad-declared">${h(tr("ad.declared"))}</p>
      <h3 class="ad-h3">${h(tr("ad.you"))}</h3>${you}
      <h3 class="ad-h3">${h(tr("ad.s.environments"))}</h3>${envTable(st.envs.filter((e) => e.status !== "archived"))}`;
    if ($("ad-me-create")) $("ad-me-create").onclick = () => openSheet("user", null, { email: id.email, name: id.name });
    $("ad-body").querySelectorAll("[data-todo]").forEach((b) => { b.onclick = () => { if (leaveOk()) todo[Number(b.dataset.todo)].go(); }; });
    wireEnvRows();
  }

  function envTable(list) {
    if (!list.length) return `<p class="hint">${h(tr("ad.empty.envs"))}</p>`;
    return `<div class="ad-table-wrap"><table class="ad-table"><thead><tr><th>${h(tr("ad.c.code"))}</th><th>${h(tr("ad.c.name"))}</th><th>${h(tr("ad.c.kind"))}</th>
      <th>${h(tr("ad.c.status"))}</th><th class="num">${h(tr("ad.c.projects"))}</th><th class="num">${h(tr("ad.c.members"))}</th><th class="num">${h(tr("ad.c.admins"))}</th></tr></thead><tbody>
      ${list.map((e) => `<tr data-env="${h(e.id)}" class="${st.sel === e.id ? "on" : ""}"><td class="ad-code">${h(e.code)}</td><td>${h(e.name)}${e.is_template ? ` ${tplBadge()}` : ""}</td><td>${h(tr("ad.kind." + e.kind))}</td>
        <td>${badge(e.status)}</td><td class="num">${e.projects}</td><td class="num">${e.members}</td><td class="num${e.members && !e.admins ? " ad-warn" : ""}">${e.admins}</td></tr>`).join("")}</tbody></table></div>`;
  }
  function wireEnvRows() { $("ad-body").querySelectorAll("tr[data-env]").forEach((tr_) => { tr_.onclick = () => { if (leaveOk()) openSheet("env", tr_.dataset.env); }; }); }
  function renderEnvs() { $("ad-body").innerHTML = envTable(st.envs); wireEnvRows(); }

  function renderUsers() {
    const text = st.q.trim().toLowerCase();
    const list = st.users.filter((u) => !text || `${u.name} ${u.email} ${u.memberships.map((m) => m.env_code).join(" ")}`.toLowerCase().includes(text));
    $("ad-body").innerHTML = `<input type="search" id="ad-q" class="palette-search ad-search" placeholder="${h(tr("ad.search"))}" value="${h(st.q)}">` +
      (list.length ? `<div class="ad-table-wrap"><table class="ad-table"><thead><tr><th>${h(tr("ad.c.name"))}</th><th>${h(tr("ad.c.email"))}</th><th>${h(tr("ad.c.status"))}</th><th>${h(tr("ad.c.envs"))}</th></tr></thead><tbody>
        ${list.map((u) => `<tr data-user="${h(u.id)}" class="${st.sel === u.id ? "on" : ""}${u.status === "disabled" ? " off" : ""}"><td>${h(u.name || "—")}</td><td>${h(u.email)}</td><td>${badge(u.status)}</td>
          <td>${u.memberships.map((m) => `<span class="ad-chip">${h(m.env_code)} · ${h(roleName(m.role))}</span>`).join(" ") || "—"}</td></tr>`).join("")}</tbody></table></div>`
        : `<p class="hint">${h(tr("ad.empty.users"))}</p>`);
    $("ad-q").oninput = (e) => { st.q = e.target.value; const pos = e.target.selectionStart; renderUsers(); $("ad-q").focus(); $("ad-q").setSelectionRange(pos, pos); };
    $("ad-body").querySelectorAll("tr[data-user]").forEach((r) => { r.onclick = () => { if (leaveOk()) openSheet("user", r.dataset.user); }; });
  }

  function envOptions(cur, withNone) {
    const live = st.envs.filter((e) => e.status !== "archived" || e.id === cur);
    return (withNone ? `<option value="">${h(tr("ad.noenv"))}</option>` : "") + live.map((e) => `<option value="${h(e.id)}"${e.id === cur ? " selected" : ""}>${h(e.code)} — ${h(e.name)}</option>`).join("");
  }
  // a right shown as a 3-step scale (none / read / write / administer) plus its word
  const LVL_N = { none: 0, read: 1, write: 2, admin: 3 };
  const lvlMark = (l) => `<span class="ad-scale" data-n="${LVL_N[l] || 0}" aria-hidden="true"><i></i><i></i><i></i></span><span class="ad-lvl-t">${h(tr("ad.lvl." + (l || "none")))}</span>`;
  function renderRoles() {
    const R = st.roles;
    if (!R) { $("ad-body").innerHTML = ""; return; }
    const modName = (m) => (m === "annotations" ? tr("ad.m.annotations") : MOD_NAMES[m] || m);
    $("ad-body").innerHTML = `<div class="cat-msg info">${h(tr("ad.declared"))}</div><div class="ad-table-wrap"><table class="ad-table ad-matrix"><thead><tr><th>${h(tr("ad.c.module"))}</th>
      ${R.roles.map((r) => `<th class="ad-role-h${st.sel === r.id ? " ad-col-on" : ""}" data-role="${h(r.id)}" title="${h(tr("ad.role.edit.tip"))}">${h(roleName(r.id))}<small class="ad-role-id">${h(r.id)}</small><small>${h(tr("ad.role.members", { n: r.members || 0 }))}</small></th>`).join("")}</tr></thead><tbody>
      ${R.modules.map((m) => `<tr><td>${h(modName(m))}</td>${R.roles.map((r) => `<td class="ad-lvl ad-lvl-${h(r.rights[m])}${st.sel === r.id ? " ad-col-on" : ""}" data-role="${h(r.id)}">${lvlMark(r.rights[m])}</td>`).join("")}</tr>`).join("")}
      <tr class="ad-pub-row"><td title="${h(tr("ad.role.publish.help"))}"><b>${h(tr("ad.role.publish"))}</b></td>${R.roles.map((r) => `<td class="ad-lvl${st.sel === r.id ? " ad-col-on" : ""}" data-role="${h(r.id)}"><b>${h(tr(r.publish ? "ad.yes" : "ad.no"))}</b></td>`).join("")}</tr></tbody></table></div>`;
    $("ad-body").querySelectorAll("[data-role]").forEach((c) => { c.onclick = () => { if (leaveOk()) openSheet("role", c.dataset.role); }; });
  }


  function renderRefs() {
    const R = st.refs;
    if (!R) { $("ad-body").innerHTML = ""; return; }
    $("ad-body").innerHTML = `<div class="ad-tiles">${tile(R.functions.reference, tr("ad.ref.functions"))}${tile(R.functions.user, tr("ad.ref.userfns"))}
        ${tile(R.parts, tr("ad.ref.parts"))}${tile(R.templates, tr("ad.ref.templates"))}${tile(R.drc.rules.length, tr("ad.ref.drc", { v: R.drc.ruleset_version }))}
        ${R.operations ? tile(R.operations.reference + R.operations.user, tr("ad.ref.ops")) : ""}</div>
      <div class="ad-actions"><button type="button" class="ad-btn" data-open="catalog">${icon("go", "ad-btn-ico")}<span>${h(tr("ad.ref.open.catalog"))}</span></button>
        <button type="button" class="ad-btn" data-open="manage">${icon("go", "ad-btn-ico")}<span>${h(tr("ad.ref.open.manage"))}</span></button></div>
      ${R.functions.packs && R.functions.packs.length ? `<h3 class="ad-h3">${h(tr("ad.ref.packs"))}</h3><ul class="ad-plain">${R.functions.packs.map((p) => `<li>${h(p.title || p.id)} <span class="hint">(${p.count})</span></li>`).join("")}</ul>` : ""}
      <h3 class="ad-h3">${h(tr("ad.ref.drc", { v: R.drc.ruleset_version }))}</h3><ul class="ad-plain ad-cols">${R.drc.rules.map((x) => `<li><code>${h(x)}</code></li>`).join("")}</ul>`;
    $("ad-body").querySelectorAll("[data-open]").forEach((b) => { b.onclick = () => window.electraSetModule && window.electraSetModule(b.dataset.open); });
  }

  // object lifecycles (lifecycle.py / lifecycle.js): the list and the assignments; the editor is a dialog
  function renderLifecycles() {
    const LC = window.electraLifecycle, ov = st.lc;
    if (!LC || !ov) { $("ad-body").innerHTML = `<p class="hint">${h(tr("ad.none"))}</p>`; return; }
    const name = (l) => LC.label({ labels: l.names, label: l.name });
    $("ad-body").innerHTML = `<div class="ad-table-wrap"><table class="ad-table ad-lc"><thead><tr><th>${h(tr("lc.cycle"))}</th><th>${h(tr("lc.states"))}</th>
        <th class="num">${h(tr("lc.c.trans"))}</th><th>${h(tr("lc.usedBy"))}</th></tr></thead><tbody>
      ${ov.lifecycles.map((l) => `<tr data-lc="${h(l.id)}"><td><strong>${h(name(l))}</strong><div class="hint">${h(LC.label({ labels: l.descriptions, label: l.description }))}</div></td>
        <td><span class="ad-lc-states">${l.states.map((x) => LC.chip(x)).join('<span class="ad-lc-arr">›</span>')}</span></td><td class="num">${l.transitions.length}</td>
        <td>${l.used_by.length ? h(l.used_by.map(LC.typeLabel).join(", ")) : `<span class="hint">${h(tr("lc.unused"))}</span>`}</td></tr>`).join("")}</tbody></table></div>
      <h3 class="ad-h3">${h(tr("lc.assign"))}</h3>
      <div class="ad-table-wrap"><table class="ad-table"><thead><tr><th>${h(tr("lc.type"))}</th><th>${h(tr("lc.cycle"))}</th></tr></thead><tbody>
      ${ov.types.map((x) => { const l = ov.lifecycles.find((y) => y.id === ov.assignments[x.key]);
        // a type with a lifecycle: the click opens that lifecycle (user request 2026-11-13); without one: the assignments
        return `<tr data-asg="1"${l ? ` data-asg-lc="${h(l.id)}"` : ""}><td>${h(LC.typeLabel(x.key))}</td><td>${l ? `<a href="#" class="ad-lc-open" data-open-lc="${h(l.id)}">${h(name(l))}</a>` : `<span class="hint">${h(tr("lc.own"))}</span>`}</td></tr>`; }).join("")}</tbody></table></div>
      <div class="ad-actions"><button type="button" class="ad-btn" id="ad-lc-asg">${icon("lifecycles", "ad-btn-ico")}<span>${h(tr("lc.editAssign"))}</span></button></div>`;
    $("ad-body").querySelectorAll("tr[data-lc]").forEach((r) => { r.onclick = () => LC.openEditor({ lifecycle: r.dataset.lc }); });
    $("ad-body").querySelectorAll("tr[data-asg]").forEach((r) => { r.onclick = (e) => {
      e.preventDefault();
      if (r.dataset.asgLc) LC.openEditor({ lifecycle: r.dataset.asgLc }); else LC.openEditor({ tab: "asg" });
    }; });
    $("ad-lc-asg").onclick = () => LC.openEditor({ tab: "asg" });
  }
  // the editor saved something: the section is read again
  document.addEventListener("electra:lifecycle", () => { if (!view.hidden && st.section === "lifecycles") load("lifecycles").then(render); });

  function renderAI() {
    const a = st.ai || {};
    const yes = (b) => h(tr(b ? "ad.ai.configured" : "ad.ai.notconfigured"));
    const src = a.key_source === "env" ? "ANTHROPIC_API_KEY" : a.key_source || "";
    $("ad-body").innerHTML = `<dl class="ad-dl">
        <dt>${h(tr("ad.ai.backend"))}</dt><dd>${h(a.backend || "auto")}</dd>
        <dt>${h(tr("ad.ai.model"))}</dt><dd>${h(a.model || "—")}</dd>
        <dt>${h(tr("ad.ai.key"))}</dt><dd>${a.key_configured ? h(tr("ad.ai.key.yes", { src })) : h(tr("ad.ai.key.no"))}</dd>
        <dt>${h(tr("ad.ai.litellm"))}</dt><dd>${yes(a.litellm && a.litellm.configured)}${a.litellm && a.litellm.model ? " · " + h(a.litellm.model) : ""}</dd>
        <dt>${h(tr("ad.ai.whisper"))}</dt><dd>${yes(a.whisper && a.whisper.configured)}</dd></dl>
      <p class="hint">${h(tr("ad.ai.where", { file: a.config_file || "?" }))}</p>
      <div class="ad-actions"><button type="button" class="ad-btn" id="ad-ai-open">${icon("go", "ad-btn-ico")}<span>${h(tr("ad.ai.open"))}</span></button></div>`;
    $("ad-ai-open").onclick = async () => {
      if (window.electraSetModule) await window.electraSetModule("design");
      const b = $("ai-settings-btn");
      if (b) { const f = b.closest("#panel-assistant") || document; b.click(); f.scrollIntoView && f.scrollIntoView({ block: "nearest" }); }
    };
  }

  function auditDetail(e) {
    const d = e.data || {};
    return Object.entries(d).filter(([, v]) => v && typeof v === "object" && "to" in v).map(([k, v]) =>
      `<span class="ad-diff"><b>${h(k.replace(/^settings\./, ""))}</b> ${h(fmt(v.from))} → ${h(fmt(v.to))}</span>`).join(" ");
  }
  const fmt = (v) => (v == null || v === "" ? "∅" : Array.isArray(v) ? v.map((x) => (x && typeof x === "object" ? Object.values(x).join(":") : x)).join(", ") : typeof v === "object" ? JSON.stringify(v) : String(v));
  function renderAudit() {
    $("ad-body").innerHTML = `<div class="ad-row"><select id="ad-audit-kind">${["", "environment", "user", "role", "project"].map((k) => `<option value="${k}"${k === st.auditKind ? " selected" : ""}>${h(tr("ad.k." + (k || "all")))}</option>`).join("")}</select></div>` +
      (st.audit.length ? `<div class="ad-table-wrap"><table class="ad-table"><thead><tr><th>${h(tr("ad.c.when"))}</th><th>${h(tr("ad.c.who"))}</th><th>${h(tr("ad.c.what"))}</th><th>${h(tr("ad.c.target"))}</th><th>${h(tr("ad.c.detail"))}</th></tr></thead><tbody>
        ${st.audit.map((e) => `<tr><td class="ad-nowrap">${h(when(e.at))}</td><td>${h(e.actor.name || e.actor.email || "—")}</td><td>${h(tr("ad.act." + e.action))}</td>
          <td>${h(tr("ad.k." + e.target_kind))} · ${h(e.label)}</td><td class="ad-small">${auditDetail(e)}</td></tr>`).join("")}</tbody></table></div>`
        : `<p class="hint">${h(tr("ad.empty.audit"))}</p>`);
    $("ad-audit-kind").onchange = async (e) => { st.auditKind = e.target.value; await load("audit"); renderAudit(); };
  }

  // ---- right: the sheet of an environment or a user (Save sends everything at once) --------------
  async function openSheet(kind, id, preset) {
    st.dirty = false;
    st.sel = id;
    if (id) {
      const r = await api("GET", kind === "env" ? `/admin/environments/${id}` : kind === "role" ? `/admin/roles/${id}` : `/admin/users/${id}`);
      if (!r.ok) { say(tr("ad.err", { msg: errOf(r) }), "err"); return; }
      st.sheet = { kind, data: kind === "env" ? r.environment : kind === "role" ? r.role : r.user };
    } else {
      st.sheet = { kind, data: null, preset: preset || {} };
      if (!st.envs.length) await load("environments");
    }
    render();
  }
  function closeSheet() { if (!leaveOk()) return; st.sheet = null; st.sel = null; render(); }

  // ---- chapters of a sheet folded / unfolded, as in the other modules (EtapX 3DInsight): a click on the
  // title of a chapter (h4.ad-fs / h4.ad-h4); the state is remembered per kind of sheet and chapter
  const FOLD_KEY = "electra.admin.folds";
  let folds = {};
  try { folds = JSON.parse(localStorage.getItem(FOLD_KEY) || "{}") || {}; } catch (e) { folds = {}; }
  const isFoldHead = (n) => n && n.tagName === "H4" && (n.classList.contains("ad-fs") || n.classList.contains("ad-h4"));
  function applyFolds() {
    const S = st.sheet, form = $("ad-form");
    if (!S || !form) return;
    let k = 0;
    form.querySelectorAll(":scope > h4.ad-fs, :scope > h4.ad-h4").forEach((hd) => {
      const key = `${S.kind}:${hd.dataset.fk || k}`;
      k++;
      const shut = !!folds[key];
      if (!hd.classList.contains("ad-fold")) {
        hd.classList.add("ad-fold"); hd.tabIndex = 0; hd.setAttribute("role", "button"); hd.title = tr("ad.fold.tip");
      }
      hd.dataset.fold = key;
      hd.classList.toggle("shut", shut);
      hd.setAttribute("aria-expanded", String(!shut));
      // the chapter: what follows its title, up to the next title or the save bar
      for (let n = hd.nextElementSibling; n && !isFoldHead(n) && n.tagName !== "H4" && !n.classList.contains("ad-savebar") && !n.classList.contains("ad-danger-row"); n = n.nextElementSibling) {
        n.classList.toggle("ad-folded", shut);
      }
    });
  }
  function toggleFold(hd) {
    const key = hd.dataset.fold;
    if (!key) return;
    if (folds[key]) delete folds[key]; else folds[key] = 1;
    try { localStorage.setItem(FOLD_KEY, JSON.stringify(folds)); } catch (err) { /* this session only */ }
    applyFolds();
  }
  $("ad-sheet").addEventListener("click", (e) => {
    const hd = e.target.closest(".ad-fold");
    if (hd && $("ad-sheet").contains(hd)) toggleFold(hd);
  });
  $("ad-sheet").addEventListener("keydown", (e) => {
    const hd = e.target.closest && e.target.closest(".ad-fold");
    if (hd && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); toggleFold(hd); }
  });

  function renderRight() {
    const box = $("ad-right");
    const S = st.sheet;
    view.classList.toggle("right-on", !!S);
    box.hidden = !S;
    if (!S) { $("ad-sheet").innerHTML = ""; return; }
    if (S.kind === "env") envSheet(S); else if (S.kind === "role") roleSheet(S); else userSheet(S);
    applyFolds();
  }
  function sheetFrame(title, inner, isNew, extraBtns) {
    return `<header class="ad-sheet-head"><h3>${h(title)}</h3><button type="button" class="cat-close" id="ad-sheet-close" title="${h(tr("ad.close"))}" aria-label="${h(tr("ad.close"))}"><span aria-hidden="true">×</span></button></header>
      <form class="ad-form" id="ad-form" autocomplete="off">${inner}
        <div class="ad-savebar" id="ad-savebar"${isNew ? "" : " hidden"}><span>${isNew ? "" : h(tr("ad.dirty"))}</span><span class="ad-spacer"></span>
          ${isNew ? "" : `<button type="button" id="ad-cancel">${h(tr("ad.cancel"))}</button>`}
          <button type="submit" class="primary" id="ad-save">${h(tr(isNew ? "ad.create" : "ad.save"))}</button></div>
        ${extraBtns || ""}</form>`;
  }
  function wireForm(onSave) {
    const form = $("ad-form");
    $("ad-sheet-close").onclick = closeSheet;
    const mark = () => { if (!st.sheet || !st.sheet.data) return; st.dirty = true; $("ad-savebar").hidden = false; };
    form.addEventListener("input", mark);
    form.addEventListener("change", mark);
    form.addEventListener("submit", (e) => { e.preventDefault(); onSave(); });
    form.addEventListener("keydown", (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); onSave(); } });
    if ($("ad-cancel")) $("ad-cancel").onclick = () => { st.dirty = false; openSheet(st.sheet.kind, st.sheet.data.id); };
  }
  const field = (label, html, wide) => `<label class="ad-field${wide ? " wide" : ""}"><span>${h(label)}</span>${html}</label>`;

  // the projects of an environment as the tree of EtapX Manage (sub-projects under their parent; a project
  // whose parent is in another environment, or in none, is shown at the top level)
  function projectTree(list) {
    if (!list || !list.length) return `<ul class="ad-plain"><li class="hint">${h(tr("ad.env.none.projects"))}</li></ul>`;
    const ids = new Set(list.map((p) => p.id)), kids = new Map();
    const sorted = list.slice().sort((a, b) => ((a.order ?? 1e9) - (b.order ?? 1e9)) || String(a.title || "").localeCompare(String(b.title || "")));
    for (const p of sorted) { const k = p.parent_id && ids.has(p.parent_id) && p.parent_id !== p.id ? p.parent_id : ""; if (!kids.has(k)) kids.set(k, []); kids.get(k).push(p); }
    const seen = new Set();
    const node = (p) => {
      if (seen.has(p.id)) return "";
      seen.add(p.id);
      const sub = (kids.get(p.id) || []).map(node).join("");
      return `<li><span class="ad-ptree-t${p.archived_at ? " off" : ""}">${h(p.title || p.id)}</span>${sub ? `<ul>${sub}</ul>` : ""}</li>`;
    };
    return `<ul class="ad-ptree">${(kids.get("") || []).map(node).join("")}</ul>`;
  }
  // the same tree as options of a list ("— " per level)
  // the projects whose 3D model the rules read: installation engineering projects only (the rule tester, the proposal)
  // (admin.get_environment: models = its 3D models, synced = one of them synchronised with raw data) -- whatever the
  // type of the project: installation engineering projects, and any other project that has a 3D model
  const instProjects = (e) => ((e && e.project_list) || []).filter((p) => !p.archived_at && (p.category === "installation" || p.models > 0));
  // "Propose rules" reads a synchronised model: the projects with one, whatever their type
  const syncedProjects = (e) => ((e && e.project_list) || []).filter((p) => !p.archived_at && p.synced);
  function projectOptions(list, prefix) {
    const ids = new Set((list || []).map((p) => p.id)), kids = new Map();
    for (const p of list || []) { const k = p.parent_id && ids.has(p.parent_id) && p.parent_id !== p.id ? p.parent_id : ""; if (!kids.has(k)) kids.set(k, []); kids.get(k).push(p); }
    const out = [], seen = new Set();
    const walk = (p, d) => { if (seen.has(p.id)) return; seen.add(p.id);
      out.push(`<option value="${h(p.id)}">${h(prefix)} : ${"\u00a0\u00a0".repeat(d)}${d ? "└ " : ""}${h(p.title || p.id)}</option>`);
      (kids.get(p.id) || []).forEach((c) => walk(c, d + 1)); };
    (kids.get("") || []).forEach((p) => walk(p, 0));
    return out.join("");
  }

  function envSheet(S) {
    // a new environment may start from a template (preset.from_template): its kind and settings fill the form
    const P = S.preset || {}, templates = st.envs.filter((x) => x.is_template && x.status !== "archived");
    const tpl = !S.data && P.from_template ? st.envs.find((x) => x.id === P.from_template && x.is_template) : null;
    const e = S.data || (tpl ? { code: P.code || "", name: P.name || "", kind: tpl.kind, status: "active", is_template: false,
      settings: { ...tpl.settings, contact_name: "", contact_email: "", notes: "" } }
      : { code: P.code || "", name: P.name || "", kind: "client", status: "active", settings: { language: "fr", units: "metric", standard: "iec", designation: "iec81346",
      region: "eu", contact_name: "", contact_email: "", notes: "", modules: MODS.slice(), ai_enabled: true } });
    const s = e.settings, isNew = !S.data;
    const inner = `<h4 class="ad-fs" data-fk="identity">${h(tr("ad.fs.identity"))}</h4><div class="ad-grid">
        ${isNew && templates.length ? field(tr("ad.tpl.pick"), `<select name="from_template" id="ad-env-tpl"><option value="">${h(tr("ad.tpl.pick.none"))}</option>${templates.map((x) => `<option value="${h(x.id)}"${tpl && tpl.id === x.id ? " selected" : ""}>${h(x.code)} — ${h(x.name)}</option>`).join("")}</select>`, true) : ""}
        ${tpl ? `<p class="hint wide ad-tpl-hint">${h(tr("ad.tpl.pick.hint"))}</p>` : ""}
        ${field(tr("ad.c.code"), `<input name="code" required maxlength="32" value="${h(e.code)}" placeholder="ACME-FR" spellcheck="false" autocomplete="off" translate="no" class="ad-mono">`)}
        ${field(tr("ad.c.name"), `<input name="name" required maxlength="160" value="${h(e.name)}" autocomplete="off">`)}
        ${field(tr("ad.c.kind"), `<select name="kind">${opts(KINDS, e.kind, "ad.kind.")}</select>`)}
        ${isNew ? "" : field(tr("ad.c.status"), `<select name="status">${opts(ENV_ST, e.status, "ad.st.")}</select>`)}
        <label class="ad-chk wide" title="${h(tr("ad.tpl.mark.tip"))}"><input type="checkbox" name="is_template"${e.is_template ? " checked" : ""}> ${h(tr("ad.tpl.mark"))}</label>
      </div>
      ${!isNew && e.is_template && e.status !== "archived" ? `<p class="ad-row"><button type="button" class="ad-btn" id="ad-env-from-tpl">${icon("plus", "")}<span>${h(tr("ad.tpl.use"))}</span></button></p>` : ""}
      <h4 class="ad-fs" data-fk="standards">${h(tr("ad.fs.standards"))}</h4><div class="ad-grid">
        ${field(tr("ad.f.language"), `<select name="language">${LANGS.map((x) => `<option value="${x}"${x === s.language ? " selected" : ""}>${h(LANG_NAMES[x])}</option>`).join("")}</select>`)}
        ${field(tr("ad.f.units"), `<select name="units">${opts(["metric", "imperial"], s.units, "ad.units.")}</select>`)}
        ${field(tr("ad.f.standard"), `<select name="standard">${opts(["iec", "nfpa", "iec_nfpa"], s.standard, "ad.std.")}</select>`)}
        ${field(tr("ad.f.designation"), `<select name="designation">${opts(["iec81346", "din40719", "free"], s.designation, "ad.des.")}</select>`)}
      </div>
      ${isNew ? "" : `<p class="hint ad-env-rules">${h(tr("ad.rules.envlink.pre", { n: ((s.tag_rules || {}).rules || []).filter((x) => x.enabled !== false).length }))}
        <a href="#" id="ad-env-rules">${h(tr("ad.s.rules"))} › ${h(tr("ad.rcat.model"))} › ${h(tr("ad.s.rules_twin"))}</a></p>
        <p class="hint ad-env-rules">${h(tr("ad.ops.envlink.pre", { what: s.operations && s.operations.items ? tr("ad.ops.envlink.n", { n: s.operations.items.length }) : tr("ad.ops.envlink.default") }))}
        <a href="#" id="ad-env-ops">${h(tr("ad.s.rules"))} › ${h(tr("ad.rcat.manufacturing"))} › ${h(tr("ad.s.rules_ops"))}</a></p>`}
      <h4 class="ad-fs" data-fk="hosting">${h(tr("ad.fs.hosting"))}</h4><div class="ad-grid">
        ${field(tr("ad.f.region"), `<select name="region">${opts(["eu", "us", "apac", "onprem"], s.region, "ad.reg.")}</select>`)}
        ${field(tr("ad.f.contact"), `<input name="contact_name" maxlength="120" value="${h(s.contact_name)}">`)}
        ${field(tr("ad.f.contact_email"), `<input name="contact_email" type="email" maxlength="200" value="${h(s.contact_email)}" autocomplete="email" spellcheck="false">`)}
        ${field(tr("ad.f.notes"), `<textarea name="notes" rows="3" maxlength="4000">${h(s.notes)}</textarea>`, true)}
      </div>
      <h4 class="ad-fs" data-fk="access">${h(tr("ad.fs.access"))}</h4>
      <fieldset class="ad-mods"><legend>${h(tr("ad.f.modules"))}</legend>${MODS.map((m) => `<label class="ad-chk"><input type="checkbox" name="mod" value="${m}"${(s.modules || []).includes(m) ? " checked" : ""}${m === "admin" ? " disabled" : ""}> ${h(MOD_NAMES[m])}</label>`).join("")}</fieldset>
      <label class="ad-chk"><input type="checkbox" name="ai_enabled"${s.ai_enabled ? " checked" : ""}> ${h(tr("ad.f.ai"))}</label>`;
    // an environment holding projects or members is not deleted (admin.delete_environment): say why and what to do
    const delWhy = isNew || !(e.projects || e.member_list.length) ? "" : tr("ad.env.del.why", { p: e.projects, m: e.member_list.length })
      + (e.status !== "archived" ? " " + tr("ad.env.del.archive") : "");
    const extra = isNew ? "" : `
      <h4 class="ad-fs" data-fk="members">${h(tr("ad.env.members"))} (${e.member_list.length})</h4>
      <ul class="ad-plain">${e.member_list.map((m) => `<li><a href="#" data-user="${h(m.user_id)}">${h(m.name || m.email)}</a> · ${h(roleName(m.role))}${m.status === "disabled" ? " " + badge("disabled") : ""}</li>`).join("") || `<li class="hint">${h(tr("ad.env.none.members"))}</li>`}</ul>
      <h4 class="ad-fs" data-fk="projects">${h(tr("ad.env.projects"))} (${e.project_list.length})</h4>
      ${projectTree(e.project_list)}
      <p class="hint">${h(tr("ad.env.projects.hint"))}</p>
      <div class="ad-danger-row">${e.status !== "archived" ? `<button type="button" class="ad-btn" id="ad-env-archive">${h(tr("ad.archive"))}</button>` : ""}
        <button type="button" class="ad-btn ad-danger" id="ad-env-del"${delWhy ? ` disabled title="${h(delWhy)}"` : ""}>${h(tr("ad.delete"))}</button></div>
      ${delWhy ? `<p class="hint ad-del-why">${h(delWhy)}</p>` : ""}`;
    $("ad-sheet").innerHTML = sheetFrame(isNew ? (tpl ? tr("ad.tpl.new.title", { n: tpl.code }) : tr("ad.new.env")) : `${e.code} — ${e.name}`, inner, isNew, extra);
    wireForm(async () => {
      const f = $("ad-form"), v = (n) => f.elements[n] ? f.elements[n].value : undefined;
      const body = { code: v("code"), name: v("name"), kind: v("kind"), author: me(),
        settings: { language: v("language"), units: v("units"), standard: v("standard"), designation: v("designation"), region: v("region"),
          contact_name: v("contact_name"), contact_email: v("contact_email"), notes: v("notes"),
          modules: [...f.querySelectorAll('input[name="mod"]:checked')].map((x) => x.value), ai_enabled: f.elements.ai_enabled.checked },
        is_template: f.elements.is_template.checked };
      if (isNew && tpl) body.from_template = tpl.id;  // the rules, sub-categories and operations come from the template
      if (!isNew) { body.status = v("status"); body.version = e.version; }
      const r = await api("POST", isNew ? "/admin/environments" : `/admin/environments/${e.id}`, body);
      return afterSave(r, "env", r.environment);
    });
    if ($("ad-env-tpl")) $("ad-env-tpl").onchange = (ev) => {  // start from another template (code and name typed are kept)
      const f = $("ad-form");
      openSheet("env", null, { from_template: ev.target.value, code: f.elements.code.value, name: f.elements.name.value });
    };
    if ($("ad-env-from-tpl")) $("ad-env-from-tpl").onclick = () => { if (leaveOk()) openSheet("env", null, { from_template: e.id }); };
    if ($("ad-env-rules")) $("ad-env-rules").onclick = async (ev) => {  // the rules of this environment
      ev.preventDefault();
      if (!leaveOk()) return;
      st.rulesEnv = e.id;
      try { localStorage.setItem(RULES_ENV_KEY, e.id); } catch (err) { /* session */ }
      setSection("rules_twin");
    };
    if ($("ad-env-ops")) $("ad-env-ops").onclick = async (ev) => {  // the manufacturing operations of this environment
      ev.preventDefault();
      if (!leaveOk()) return;
      st.rulesEnv = e.id;
      try { localStorage.setItem(RULES_ENV_KEY, e.id); } catch (err) { /* session */ }
      setSection("rules_ops");
    };
    $("ad-sheet").querySelectorAll("a[data-user]").forEach((a) => { a.onclick = (ev) => { ev.preventDefault(); if (!leaveOk()) return; st.section = "users"; renderSide(); openSheet("user", a.dataset.user).then(() => load("users").then(render)); }; });
    if ($("ad-env-archive")) $("ad-env-archive").onclick = async () => {
      const r = await api("POST", `/admin/environments/${e.id}`, { status: "archived", version: e.version, author: me() });
      afterSave(r, "env", r.environment);
    };
    if ($("ad-env-del")) $("ad-env-del").onclick = async () => {
      if (!window.confirm(tr("ad.confirm.delete.env", { code: e.code }))) return;
      const r = await api("DELETE", `/admin/environments/${e.id}`, { author: me() });
      if (!r.ok) { say(tr("ad.err", { msg: errOf(r) }), "err"); return; }
      st.dirty = false; st.sheet = null; st.sel = null;
      say(tr("ad.deleted"));
      await load("environments"); render();
    };
  }

  // ---- tag analysis rules (environment sheet) ----------------------------------------------------------
  // the rules by domain (scene_identify.TAG_DOMAINS): same mechanism, kinds of the domain; numbered S1, E1, M1...
  const TAG_DOMAINS = { system: ["location", "function", "ignore"], electric: ["equipment", "terminal_strip", "terminal", "cable", "wire", "connector"],
    electromech: ["electromech"],  // Electromechanical: a domain at the level of Electric (user request 2026-12-01)
    mechanic: ["rail", "mounting_plate", "duct"], accessory: ["accessory"] };  // Accessory: a domain at the level of Mechanic
  const DOM_LETTER = { system: "S", electric: "E", electromech: "EM", mechanic: "M", accessory: "A" };
  const phShow = (pat) => String(pat || "").replace(/\{location\}/g, `{${tr("ad.tags.ph.location")}}`).replace(/\{function\}/g, `{${tr("ad.tags.ph.function")}}`);
  const ruleNo = (rl) => (rl ? `${DOM_LETTER[rl.domain || "system"] || "S"}${rl.n}` : "");
  const domOf = (r) => (r.kind === "accessory" ? "accessory" : r.kind === "electromech" ? "electromech" : r.domain) || (r.kind === "component" ? "electric" : Object.keys(TAG_DOMAINS).find((d) => TAG_DOMAINS[d].includes(r.kind)) || "system");
  const TAG_MATCH = ["prefix", "suffix", "contains", "regex"], TAG_CODE = ["tag", "generate"];
  const tagDomOpen = new Set(["system", "electric", "electromech", "mechanic", "accessory"]);
  let refFns = null;  // reference functions of the catalogue (GET /library), for a function rule
  // sub-categories of the organisation in the object domains ({domain: [{id "x_…", label}]}): kinds of its own,
  // with their own rules (scene_identify.clean_kinds) -- edited here, saved with the rules
  let tagKinds = {};
  const OBJ_DOMS = ["electric", "electromech", "mechanic", "accessory"];
  const kindsOf = (d) => [...TAG_DOMAINS[d], ...((tagKinds[d] || []).map((k) => k.id))];
  // a sub-category: its name in the current language (names {lang: name}), else its first name (label)
  const subLabel = (k) => ((k.names || {})[uiLang()] || k.label);
  const kindName = (id) => { for (const d of OBJ_DOMS) { const k = (tagKinds[d] || []).find((x) => x.id === id); if (k) return subLabel(k); } return tr("ad.tags.k." + id); };
  // a new sub-category of a domain: {id} or {err} (a name already used)
  function addKind(d, raw) {
    const label = String(raw || "").replace(/\s+/g, " ").trim().slice(0, 60);
    if (!label) return { err: "" };
    const list = tagKinds[d] || (tagKinds[d] = []);
    const same = list.find((k) => k.label.toLowerCase() === label.toLowerCase() || subLabel(k).toLowerCase() === label.toLowerCase());
    if (same) return { id: same.id, existing: true };
    if (TAG_DOMAINS[d].some((k) => tr("ad.tags.k." + k).toLowerCase() === label.toLowerCase())) {
      return { id: TAG_DOMAINS[d].find((k) => tr("ad.tags.k." + k).toLowerCase() === label.toLowerCase()), existing: true };
    }
    let id = kindSlug(label), n = 2;
    const base = id;
    while (kindsOf(d).includes(id)) id = `${base.slice(0, 37)}_${n++}`;
    list.push({ id, label, names: { [uiLang()]: label } });
    return { id };
  }
  const kindSlug = (label) => "x_" + (label.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_+|_+$/g, "").slice(0, 40) || "cat");
  function tagRuleRow(r, i, k, kn) {  // i: index in the list, k / kn: number / count in its domain
    const fn = r.kind === "function", sel = (name, list, cur, key) => `<select data-t="${name}">${list.map((x) => `<option value="${x}"${x === cur ? " selected" : ""}>${h(tr(key + x))}</option>`).join("")}</select>`;
    const refOpts = `<option value="">${h(tr("ad.tags.ref.none"))}</option>` + (refFns || (r.reference_id ? [{ id: r.reference_id, name: r.reference_id }] : []))
      .map((f) => `<option value="${h(f.id)}"${f.id === r.reference_id ? " selected" : ""}>${h(uiLang() === "fr" ? f.name : f.name_en || f.name)}</option>`).join("");
    const dom = domOf(r), kinds = kindsOf(dom);
    const more = OBJ_DOMS.includes(dom) ? (r.more || []) : [];
    const par = (attr, key, n, ch) => `<select ${attr} class="ad-tpar" title="${h(tr(key))}">${[0, 1, 2, 3].map((x) => `<option value="${x}"${x === Number(n || 0) ? " selected" : ""}>${x ? ch.repeat(x) : "·"}</option>`).join("")}</select>`;
    const srcSel = (attr, c) => `<select ${attr} class="ad-tsrc" title="${h(tr("ad.tags.src.tip"))}">${["tag", "prop"].map((x) => `<option value="${x}"${((c.prop || c._src === "prop") ? "prop" : "tag") === x ? " selected" : ""}>${h(tr("ad.tags.src." + x))}</option>`).join("")}</select>`;
    const condRow = (c, j) => `<div class="ad-tcond" data-ci="${j}">
        <select data-c="op" class="ad-top">${["and", "or"].map((x) => `<option value="${x}"${(c.op || "and") === x ? " selected" : ""}>${h(tr("ad.tags.op." + x))}</option>`).join("")}</select>
        ${par('data-c="lp"', "ad.tags.paren.l", c.lp, "(")}${srcSel('data-c="src"', c)}${c.prop || c._src === "prop" ? `<input data-c="prop" class="ad-mono ad-tprop" maxlength="120" spellcheck="false" value="${h(c.prop || "")}" placeholder="${h(tr("ad.tags.prop.ph"))}" title="${h(tr("ad.tags.prop.tip"))}">` : ""}
        <select data-c="match">${TAG_MATCH.map((x) => `<option value="${x}"${x === (c.match || "contains") ? " selected" : ""}>${h(tr("ad.tags.m." + x))}</option>`).join("")}</select>
        <input data-c="pattern" class="ad-mono" maxlength="200" spellcheck="false" value="${h(phShow(c.pattern || ""))}" placeholder="${h(tr("ad.tags.pattern.ph"))}">
        ${par('data-c="rp"', "ad.tags.paren.r", c.rp, ")")}<button type="button" class="ad-link" data-crm title="${h(tr("ad.tags.cond.del"))}">×</button></div>`;
    return `<div class="ad-trule${r.enabled === false ? " off" : ""}${more.length ? " ad-multi" : ""}" data-i="${i}" data-dom="${dom}">
      <div class="ad-trule-l1"><b class="ad-trule-n">${DOM_LETTER[dom]}${k}</b><input type="checkbox" data-t="enabled" title="${h(tr("ad.tags.on"))}"${r.enabled === false ? "" : " checked"}>
        <select data-t="kind">${kinds.map((x) => `<option value="${x}"${x === (kinds.includes(r.kind) ? r.kind : kinds[0]) ? " selected" : ""}>${h(kindName(x))}</option>`).join("")}${OBJ_DOMS.includes(dom) ? `<option value="__new">${h(tr("ad.tags.k.new"))}</option>` : ""}</select>${more.length ? par('data-t="lp"', "ad.tags.paren.l", r.lp, "(") : ""}${dom !== "system" || r.kind === "location" || r.kind === "function" ? `<select data-t="src" class="ad-tsrc" title="${h(tr("ad.tags.src.tip"))}">${["tag", "prop"].map((x) => `<option value="${x}"${(r.prop !== undefined && r.prop !== null && (r.prop || r._src === "prop") ? "prop" : "tag") === x ? " selected" : ""}>${h(tr("ad.tags.src." + x))}</option>`).join("")}</select>${r.prop || r._src === "prop" ? `<input data-t="prop" class="ad-mono ad-tprop" maxlength="120" spellcheck="false" value="${h(r.prop || "")}" placeholder="${h(tr("ad.tags.prop.ph"))}" title="${h(tr("ad.tags.prop.tip"))}">` : ""}` : ""}${sel("match", TAG_MATCH, r.match, "ad.tags.m.")}
        <input data-t="pattern" class="ad-mono" maxlength="200" spellcheck="false" value="${h(phShow(r.pattern))}" placeholder="${h(tr("ad.tags.pattern.ph"))}" title="${h(r.match === "regex" ? tr("ad.tags.regex.help") : tr("ad.tags.pattern"))}">${more.length ? par('data-t="rp"', "ad.tags.paren.r", r.rp, ")") : ""}
        ${dom !== "system" ? ["location", "function"].map((x) => `<button type="button" class="ad-ph" data-ph="${x}" title="${h(tr("ad.tags.ph.ins", { x: `{${tr("ad.tags.ph." + x)}}` }))}">{${h(tr("ad.tags.ph." + x).replace(/\(.*$/, ""))}}</button>`).join("") : ""}
        <span class="ad-trule-btns"><button type="button" class="ad-link" data-mv="-1" title="${h(tr("ad.tags.up"))}"${k > 1 ? "" : " disabled"}>↑</button><button type="button" class="ad-link" data-mv="1" title="${h(tr("ad.tags.down"))}"${k < kn ? "" : " disabled"}>↓</button><button type="button" class="ad-link" data-rmrule title="${h(tr("ad.tags.del"))}">×</button></span></div>
      ${more.map(condRow).join("")}${more.length ? parenCheck(r) : ""}
      <div class="ad-trule-l2">${OBJ_DOMS.includes(dom) ? `<button type="button" class="ad-link ad-cadd" data-cadd title="${h(tr("ad.tags.cond.tip"))}">${h(tr("ad.tags.cond.add"))}</button>` : ""}${r.kind !== "ignore" ? `<label>${h(tr("ad.tags.code"))} ${sel("code", OBJ_DOMS.includes(dom) || r.kind === "location" || r.kind === "function" ? [...TAG_CODE, "prop"] : TAG_CODE, r.code || "tag", "ad.tags.c.")}</label>${r.kind === "terminal" ? `<label class="ad-tstrip" title="${h(tr("ad.tags.strip.tip"))}">${h(tr("ad.tags.strip"))} <select data-t="strip_src">${["expr", "prop"].map((x) => `<option value="${x}"${(r.strip_prop || r._strip === "prop" ? "prop" : "expr") === x ? " selected" : ""}>${h(tr("ad.tags.strip." + x))}</option>`).join("")}</select>${r.strip_prop || r._strip === "prop" ? `<input data-t="strip_prop" class="ad-mono" maxlength="120" spellcheck="false" value="${h(r.strip_prop || "")}" placeholder="${h(tr("ad.tags.strip.prop.ph"))}">` : `<input data-t="strip" class="ad-mono" maxlength="200" spellcheck="false" value="${h(r.strip || "")}" placeholder="${h(tr("ad.tags.strip.ph"))}">`}</label>` : ""}${r.code === "prop" && (OBJ_DOMS.includes(dom) || r.kind === "location" || r.kind === "function") ? `<input data-t="code_prop" class="ad-mono ad-tprop" maxlength="120" spellcheck="false" value="${h(r.code_prop || "")}" placeholder="${h(tr("ad.tags.prop.ph"))}" title="${h(tr("ad.tags.c.prop.tip"))}">` : ""}<label title="${h(tr("ad.tags.desc.tip"))}">${h(tr("ad.tags.desc"))} ${sel("desc", ["", "tag", "prop"], r.desc || "", "ad.tags.ds.")}</label>${r.desc === "prop" ? `<input data-t="desc_prop" class="ad-mono ad-tprop" maxlength="120" spellcheck="false" value="${h(r.desc_prop || "")}" placeholder="${h(tr("ad.tags.desc.ph"))}" title="${h(tr("ad.tags.desc.tip"))}">` : ""}` : ""}
        ${fn ? `<label>${h(tr("ad.tags.mnemonic"))} <input data-t="mnemonic" class="ad-mono ad-mnem" maxlength="8" value="${h(r.mnemonic || "")}" placeholder="PU"></label>
          <label>${h(tr("ad.tags.ref"))} <select data-t="reference_id" class="ad-tref">${refOpts}</select></label>` : ""}
        <input data-t="note" maxlength="200" value="${h(r.note || "")}" placeholder="${h(tr("ad.tags.note"))}" class="ad-tnote"></div></div>`;
  }
  // the parentheses of a rule with several conditions: a warning while they are not balanced
  function parenCheck(r) {
    const all = [r, ...(r.more || [])];
    const o = all.reduce((a, c) => a + Number(c.lp || 0), 0), c = all.reduce((a, x) => a + Number(x.rp || 0), 0);
    return o === c ? "" : `<div class="ad-terr-msg">${h(tr("ad.tags.paren.bad", { o, c }))}</div>`;
  }
  // the conditions of a rule as text (test justification): "(prop … contains X OR starts with Y) AND …"
  function condsText(rl, first) {
    if (!rl || !rl.more || !rl.more.length) return first;
    const q = uiLang() === "fr" ? ["« ", " »"] : ["“", "”"];
    const one = (c) => (c.prop ? `${tr("ad.tags.src.prop")} ${c.prop} : ` : "") + `${tr("ad.tags.m." + c.match)} ${q[0]}${phShow(c.pattern)}${q[1]}`;
    return "(".repeat(rl.lp || 0) + first + ")".repeat(rl.rp || 0)
      + rl.more.map((c) => ` ${tr("ad.tags.op." + c.op)} ${"(".repeat(c.lp || 0)}${one(c)}${")".repeat(c.rp || 0)}`).join("");
  }
  // a rule in error: its card is outlined, its domain opened and shown ("tag rule E3 (electric): ..." from the server)
  function markRuleError(msg) {
    document.querySelectorAll("#ad-tag-rules .ad-trule.ad-terr").forEach((x) => x.classList.remove("ad-terr"));
    document.querySelectorAll("#ad-tag-rules .ad-terr-msg").forEach((x) => x.remove());
    const m = /\brule ([SEMA])(\d+)\b/.exec(msg || "");
    if (!m) return null;
    const dom = Object.keys(DOM_LETTER).find((d) => DOM_LETTER[d] === m[1]);
    const card = document.querySelectorAll(`#ad-tag-rules .ad-trule[data-dom="${dom}"]`)[Number(m[2]) - 1];
    if (!card) return null;
    card.classList.add("ad-terr");
    const txt = (msg || "").replace(/^.*?\brule [SEMA]\d+(?: \([a-z]+\))?[,:]?\s*/, "").replace(/^pattern$/, "");
    const line = document.createElement("div"); line.className = "ad-terr-msg"; line.textContent = txt || tr("ad.tags.err.empty.short");
    card.appendChild(line);
    const dt = card.closest("details"); if (dt) dt.open = true;
    card.scrollIntoView({ block: "center", behavior: "smooth" });
    const f = card.querySelector(/pattern/.test(msg) ? '[data-t="pattern"]' : /Digital Twin property/.test(msg) ? '[data-t="prop"]' : '[data-t="pattern"]');
    if (f) f.focus({ preventScroll: true });
    return card;
  }
  // the rules with no pattern (checked here, before the server): "Règle E3 (Électrique) : le motif est obligatoire."
  function emptyRuleError() {
    const n = {};
    for (const row of document.querySelectorAll("#ad-tag-rules .ad-trule")) {
      const d = row.dataset.dom; n[d] = (n[d] || 0) + 1;
      const p = row.querySelector('[data-t="pattern"]');
      if (p && !p.value.trim()) return { msg: tr("ad.tags.err.empty", { n: DOM_LETTER[d] + n[d], d: tr("ad.tags.d." + d) }), key: `rule ${DOM_LETTER[d]}${n[d]} pattern` };
      const cp = [...row.querySelectorAll('.ad-tcond [data-c="pattern"]')].find((x) => !x.value.trim());
      if (cp) { cp.focus(); return { msg: tr("ad.tags.err.empty", { n: DOM_LETTER[d] + n[d], d: tr("ad.tags.d." + d) }), key: `rule ${DOM_LETTER[d]}${n[d]} pattern` }; }
    }
    return null;
  }
  // the rules as shown (the source of truth until Save)
  function readTagRules() {
    const f = $("ad-form");
    const rules = [...document.querySelectorAll("#ad-tag-rules .ad-trule")].map((row) => {
      const g = (k) => row.querySelector(`[data-t="${k}"]`);
      const r = { domain: row.dataset.dom, kind: g("kind").value, match: g("match").value, pattern: g("pattern").value.trim(), enabled: g("enabled").checked, note: g("note").value.trim() };
      if (g("code")) r.code = g("code").value;
      if (r.code === "prop") r.code_prop = g("code_prop") ? g("code_prop").value.trim() : "";
      if (g("desc") && g("desc").value) { r.desc = g("desc").value; if (r.desc === "prop") r.desc_prop = g("desc_prop") ? g("desc_prop").value.trim() : ""; }
      if (g("strip") && g("strip").value.trim()) r.strip = g("strip").value.trim();
      if (g("strip_src") && g("strip_src").value === "prop") { r._strip = "prop"; if (g("strip_prop") && g("strip_prop").value.trim()) r.strip_prop = g("strip_prop").value.trim(); }
      if (g("mnemonic")) r.mnemonic = g("mnemonic").value.trim();
      if (g("reference_id")) r.reference_id = g("reference_id").value;
      if (g("src") && g("src").value === "prop") { r.prop = g("prop") ? g("prop").value.trim() : ""; r._src = "prop"; }
      const conds = [...row.querySelectorAll(".ad-tcond")];
      if (conds.length) {
        r.lp = Number((g("lp") || {}).value || 0); r.rp = Number((g("rp") || {}).value || 0);
        r.more = conds.map((cr) => {
          const c = (k) => cr.querySelector(`[data-c="${k}"]`);
          const x = { op: c("op").value, lp: Number(c("lp").value), rp: Number(c("rp").value), match: c("match").value, pattern: c("pattern").value.trim() };
          if (c("src").value === "prop") { x.prop = c("prop") ? c("prop").value.trim() : ""; x._src = "prop"; }
          return x;
        });
      }
      return r;
    });
    const kinds = {};
    for (const d of OBJ_DOMS) if ((tagKinds[d] || []).length) kinds[d] = tagKinds[d].map((k) => ({ id: k.id, label: k.label, ...(k.names ? { names: k.names } : {}) }));
    return { iec_explicit: !!(f && f.elements.tag_iec && f.elements.tag_iec.checked), keywords: true /* built-in rules: only without rules of the environment (scene_identify.project_tag_rules) */, rules, kinds,
      potentials: readPotRules(), hierarchy: readHierRules() };
  }
  function kindsHtml(d, rules) {
    const list = tagKinds[d] || [];
    const chip = (k) => {
      const used = rules.filter((r) => r.kind === k.id).length;
      return `<span class="ad-kchip" data-kren="${d}|${h(k.id)}" title="${h(tr("ad.tags.sub.tip", { n: used }))}">${h(subLabel(k))}${used ? ` <em>${used}</em>` : ""}
        <button type="button" class="ad-link" data-kdel="${d}|${h(k.id)}" title="${h(tr(used ? "ad.tags.sub.used" : "ad.tags.sub.del"))}"${used ? " disabled" : ""}>×</button></span>`;
    };
    return `<div class="ad-kinds"><span class="ad-kinds-l">${h(tr("ad.tags.sub"))}</span>
      <span class="ad-kbuilt">${TAG_DOMAINS[d].map((k) => `<span class="ad-kchip built">${h(tr("ad.tags.k." + k))}</span>`).join("")}</span>${list.map(chip).join("")}
      <span class="ad-kadd"><input data-kname="${d}" maxlength="60" placeholder="${h(tr("ad.tags.sub.ph"))}" aria-label="${h(tr("ad.tags.sub.ph"))}">
        <button type="button" class="ad-link" data-kadd="${d}">${h(tr("ad.tags.sub.add"))}</button></span></div>`;
  }
  // ---- Electric > Equipotentials (scene_potentials.py): rules P1, P2... and two options ------------------
  const POT_KINDS = ["number", "endpoints", "bridge", "name"];
  let potOpen = true, hierOpen = true;
  // ---- hierarchical location (scene_hierarchy.py): "Included in" (locations), "Mounted on" (objects / locations)
  const HIER_DEF = { contains: { enabled: true, prop: "", tree: true }, mounted: { enabled: true, prop: "", tree: false, geo: true } };
  function readHierRules() {
    const box = $("ad-hier-rules");
    if (!box || !box.querySelector(".ad-hier")) return undefined;
    const out = {};
    for (const k of ["contains", "mounted"]) {
      const q = (t) => box.querySelector(`[data-h="${k}"] [data-t="${t}"]`);
      out[k] = { enabled: q("enabled").checked, prop: q("prop").value.trim(), tree: q("tree").checked };
      if (q("geo")) out[k].geo = q("geo").checked;
    }
    const split = (v) => v.split(",").map((x) => x.trim()).filter(Boolean);
    out.mounted.kinds = [...box.querySelectorAll(".ad-hk-row")].map((r) => ({ kinds: split(r.querySelector('[data-k="kinds"]').value), on: split(r.querySelector('[data-k="on"]').value) }))
      .filter((r) => r.kinds.length && r.on.length);
    return out;
  }
  const HIER_KINDS_DEF = [{ kinds: ["equipment", "terminal_strip"], on: ["rail"] }, { kinds: ["rail"], on: ["mounting_plate", "enclosure"] },
    { kinds: ["duct"], on: ["enclosure"] }, { kinds: ["mounting_plate"], on: ["enclosure"] }];
  const hkRow = (r) => `<div class="ad-hk-row"><input data-k="kinds" class="ad-mono" list="ad-hk-types" maxlength="200" spellcheck="false" value="${h((r.kinds || []).join(", "))}" placeholder="rail">
      <span aria-hidden="true">→</span><input data-k="on" class="ad-mono" list="ad-hk-types" maxlength="200" spellcheck="false" value="${h((r.on || []).join(", "))}" placeholder="mounting_plate, enclosure">
      <button type="button" class="ad-hk-del cat-link" title="${h(tr("ad.hier.kinds.del"))}">✕</button></div>`;
  function wireHierRules(init) {
    const box = $("ad-hier-rules");
    if (!box) return;
    const v = { contains: { ...HIER_DEF.contains, ...((init || {}).contains || {}) }, mounted: { ...HIER_DEF.mounted, ...((init || {}).mounted || {}) } };
    const card = (k, n) => `<div class="ad-trule${v[k].enabled ? "" : " off"}" data-h="${k}">
        <div class="ad-trule-l1"><b class="ad-trule-n">H${n}</b><input type="checkbox" data-t="enabled" title="${h(tr("ad.hier.on"))}"${v[k].enabled ? " checked" : ""}>
          <b class="ad-hier-name">${h(tr("ad.hier." + k))}</b></div>
        <p class="hint">${h(tr("ad.hier." + k + ".help"))}</p>
        <div class="ad-trule-l2"><label class="ad-tstrip">${h(tr("ad.hier.prop"))} <input data-t="prop" class="ad-mono" maxlength="120" spellcheck="false" value="${h(v[k].prop || "")}" placeholder="${h(tr("ad.hier.prop.ph." + k))}"></label></div>
        <div class="ad-trule-l2"><label class="ad-chk"><input type="checkbox" data-t="tree"${v[k].tree ? " checked" : ""}> ${h(tr("ad.hier.tree"))}</label></div>
        ${k === "mounted" ? `<div class="ad-trule-l2"><label class="ad-chk" title="${h(tr("ad.hier.geo.tip"))}"><input type="checkbox" data-t="geo"${v[k].geo !== false ? " checked" : ""}> ${h(tr("ad.hier.geo"))}</label></div>
        <div class="ad-hk"><b>${h(tr("ad.hier.kinds"))}</b><p class="hint">${h(tr("ad.hier.kinds.help"))}</p>
          <div class="ad-hk-head"><span>${h(tr("ad.hier.kinds.obj"))}</span><span></span><span>${h(tr("ad.hier.kinds.on"))}</span></div>
          <div class="ad-hk-rows">${(v.mounted.kinds || []).map(hkRow).join("")}</div>
          <button type="button" class="cat-link ad-hk-add">+ ${h(tr("ad.hier.kinds.add"))}</button>
          <p class="hint ad-hk-def">${h(tr("ad.hier.kinds.def"))} ${HIER_KINDS_DEF.map((r) => `${h(r.kinds.join(", "))} → ${h(r.on.join(", "))}`).join(" · ")}</p>
          <datalist id="ad-hk-types">${["equipment", "terminal_strip", "connector", "rail", "mounting_plate", "duct", "accessory", "enclosure", "location"].map((x) => `<option value="${x}">`).join("")}</datalist></div>` : ""}</div>`;
    box.innerHTML = `<details class="ad-tdom d-system ad-hier"${hierOpen ? " open" : ""}><summary><b>${h(tr("ad.hier.title"))}</b> <span class="ad-tdom-n">2</span></summary>
      <p class="hint">${h(tr("ad.hier.help"))}</p>${card("contains", 1)}${card("mounted", 2)}</details>`;
    box.querySelector("details").addEventListener("toggle", (e) => { hierOpen = e.target.open; });
    box.querySelectorAll('[data-t="enabled"]').forEach((el) => { el.onchange = () => el.closest(".ad-trule").classList.toggle("off", !el.checked); });
    const rows = box.querySelector(".ad-hk-rows");
    const wireDel = () => rows.querySelectorAll(".ad-hk-del").forEach((b) => { b.onclick = () => b.closest(".ad-hk-row").remove(); });
    box.querySelector(".ad-hk-add").onclick = () => { rows.insertAdjacentHTML("beforeend", hkRow({})); wireDel(); rows.lastElementChild.querySelector("input").focus(); };
    wireDel();
  }
  function potRuleRow(r, i, n) {
    const sel = (name, list, cur, key) => `<select data-t="${name}">${list.map((x) => `<option value="${x}"${x === cur ? " selected" : ""}>${h(tr(key + x))}</option>`).join("")}</select>`;
    const matches = r.kind === "endpoints" ? ["regex"] : TAG_MATCH;
    return `<div class="ad-trule ad-prule${r.enabled === false ? " off" : ""}" data-i="${i}">
      <div class="ad-trule-l1"><b class="ad-trule-n">P${i + 1}</b><input type="checkbox" data-t="enabled" title="${h(tr("ad.tags.on"))}"${r.enabled === false ? "" : " checked"}>
        ${sel("kind", POT_KINDS, r.kind, "ad.pot.k.")}${sel("match", matches, matches.includes(r.match) ? r.match : "regex", "ad.tags.m.")}
        <input data-t="pattern" class="ad-mono" maxlength="300" spellcheck="false" value="${h(r.pattern || "")}" title="${h(tr("ad.pot.kh." + r.kind))}" placeholder="${h(tr("ad.pot.kh." + r.kind))}">
        <span class="ad-trule-btns"><button type="button" class="ad-link" data-mv="-1" title="${h(tr("ad.tags.up"))}"${i ? "" : " disabled"}>↑</button><button type="button" class="ad-link" data-mv="1" title="${h(tr("ad.tags.down"))}"${i < n - 1 ? "" : " disabled"}>↓</button><button type="button" class="ad-link" data-rmrule title="${h(tr("ad.tags.del"))}">×</button></span></div>
      <div class="ad-trule-l2">${r.kind === "name" ? `<label>${h(tr("ad.pot.name"))} <input data-t="pname" class="ad-mono ad-mnem" maxlength="30" value="${h(r.name || "")}" placeholder="PE"></label>` : ""}
        <input data-t="note" maxlength="200" value="${h(r.note || "")}" placeholder="${h(tr("ad.tags.note"))}" class="ad-tnote"></div></div>`;
  }
  function readPotRules() {
    const box = $("ad-pot-rules");
    if (!box || !box.querySelector(".ad-tdom")) return undefined;
    const rules = [...box.querySelectorAll(".ad-prule")].map((row) => {
      const g = (k) => row.querySelector(`[data-t="${k}"]`);
      const r = { kind: g("kind").value, match: g("match").value, pattern: g("pattern").value.trim(), enabled: g("enabled").checked, note: g("note").value.trim() };
      if (g("pname")) r.name = g("pname").value.trim();
      return r;
    });
    return { same_number: box.querySelector('[data-popt="same_number"]').checked, feedthrough: box.querySelector('[data-popt="feedthrough"]').checked, rules };
  }
  function wirePotRules(init) {
    const box = $("ad-pot-rules");
    const st0 = init || { same_number: true, feedthrough: true, rules: [] };
    let rules = (st0.rules || []).slice(), opts = { same_number: st0.same_number !== false, feedthrough: st0.feedthrough !== false };
    const dirty = () => $("ad-form").dispatchEvent(new Event("change"));
    const paint = () => {
      box.innerHTML = `<details class="ad-tdom d-electric ad-pot"${potOpen ? " open" : ""}><summary><b>${h(tr("ad.pot.title"))}</b> <span class="ad-tdom-n">${rules.length}</span></summary>
        <p class="hint">${h(tr("ad.pot.help"))}</p>
        <p class="hint">${h(tr("ad.pot.always"))}</p>
        <label class="ad-chk"><input type="checkbox" data-popt="same_number"${opts.same_number ? " checked" : ""}> ${h(tr("ad.pot.same"))}</label>
        <label class="ad-chk"><input type="checkbox" data-popt="feedthrough"${opts.feedthrough ? " checked" : ""}> ${h(tr("ad.pot.feed"))}</label>
        ${rules.length ? rules.map((r, i) => potRuleRow(r, i, rules.length)).join("") : `<p class="hint">${h(tr("ad.pot.none"))}</p>`}
        <button type="button" class="ad-link" data-padd>${h(tr("ad.pot.add"))}</button></details>`;
      const reread = () => { const x = readPotRules(); rules = x.rules; opts = { same_number: x.same_number, feedthrough: x.feedthrough }; };
      box.querySelector("details").addEventListener("toggle", (e) => { potOpen = e.target.open; });
      box.querySelectorAll("[data-popt]").forEach((el) => { el.onchange = () => { reread(); }; });
      box.querySelector("[data-padd]").onclick = () => { reread(); rules.push({ kind: "number", match: "regex", pattern: "", enabled: true, note: "" }); paint(); dirty();
        const last = box.querySelectorAll(".ad-prule [data-t='pattern']"); if (last.length) last[last.length - 1].focus(); };
      box.querySelectorAll(".ad-prule").forEach((row) => {
        const i = Number(row.dataset.i);
        row.querySelectorAll("[data-t]").forEach((el) => { el.addEventListener("change", () => {
          reread();
          if (el.dataset.t === "kind") { if (rules[i].kind === "endpoints") rules[i].match = "regex"; paint(); }
          else if (el.dataset.t === "enabled") paint();
        }); });
        row.querySelector("[data-rmrule]").onclick = () => { reread(); rules.splice(i, 1); paint(); dirty(); };
        row.querySelectorAll("[data-mv]").forEach((b) => { b.onclick = () => {
          reread(); const j = i + Number(b.dataset.mv);
          if (j < 0 || j >= rules.length) return;
          [rules[i], rules[j]] = [rules[j], rules[i]]; paint(); dirty();
        }; });
      });
    };
    paint();
  }
  // the equipotentials found by the test (one row per potential; wires, reasons and issues in bubbles)
  function potResults(P) {
    if (!P || (!P.potentials.length && !P.wires)) return "";
    const L = uiLang() === "fr" ? "fr" : "en";
    const viaTxt = (p) => (p.name_via && /^P\d+$/.test(p.name_via) ? tr("ad.pot.via.P", { n: p.name_via }) : tr("ad.pot.via." + (p.name_via || "id")));
    const icon = (txt, cls) => (txt ? `<button type="button" class="ad-why${cls ? " " + cls : ""}" data-tip="${h(txt)}" aria-label="${h(txt)}">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 3h9l4 4v14H6z"/><path d="M14 3v5h5M9 12h7M9 16h5"/></svg></button>` : "");
    const warn = (txt) => (txt ? `<button type="button" class="ad-why ad-warn-ico" data-tip="${h(txt)}" aria-label="${h(txt)}">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3l10 18H2z"/><path d="M12 10v5M12 18v.5"/></svg></button>` : "");
    return `<h4 class="ad-h4">${h(tr("ad.pot.title"))}</h4><p class="hint">${h(tr("ad.pot.res", { n: P.potentials.length, w: P.wires, b: P.bridges, i: P.issues }))}</p>
      <div class="ad-table-wrap"><table class="ad-table ad-tag-tbl ad-pot-tbl"><thead><tr><th>${h(tr("ad.pot.c.pot"))}</th><th>${h(tr("ad.pot.c.wires"))}</th><th>${h(tr("ad.pot.c.terms"))}</th>
        <th class="ad-why-h">!</th><th class="ad-why-h" title="${h(tr("ad.tags.r.why"))}">${h(tr("ad.tags.r.why.short"))}</th></tr></thead><tbody>
      ${P.potentials.slice(0, 500).map((p) => {
        const why = [tr("ad.pot.why.name", { n: p.name, v: viaTxt(p) })].concat(p.why.length ? p.why.map((w) => w[L]) : [tr("ad.pot.why.alone")]).join(" · ");
        return `<tr class="ad-tag-first${p.issues.length ? " ad-pot-bad" : ""}"><td class="ad-mono"><b>${h(p.name)}</b>${p.name !== p.id ? ` <small class="hint">${h(p.id)}</small>` : ""}</td>
          <td class="ad-mono" title="${h(p.wires.map((w) => w.tag).join("\n"))}">${p.wires.length} <small class="hint">${h(p.numbers.join(", "))}</small></td>
          <td class="ad-mono ad-small">${h(p.terminals.slice(0, 4).join(" · "))}${p.terminals.length > 4 ? ` <small class="hint">+${p.terminals.length - 4}</small>` : ""}</td>
          <td>${warn(p.issues.map((x) => x[L]).join(" · "))}</td><td>${icon(why)}</td></tr>`;
      }).join("")}</tbody></table></div>`;
  }

  function wireTagRules(init) {
    let rules = init.rules.slice();
    tagKinds = JSON.parse(JSON.stringify(init.kinds || {}));
    const box = $("ad-tag-rules");
    const dirty = () => $("ad-form").dispatchEvent(new Event("change"));
    const paint = () => {
      // the order shown (user request 2026-11-14): System, Mechanic, Accessories, then Electric -- display only, the
      // rules keep their numbers (E1, M1...) and their reading order (scene_identify)
      const order = ["system", "mechanic", "accessory", "electromech", "electric"].filter((d) => TAG_DOMAINS[d]);
      rules = rules.map((r) => ({ ...r, domain: domOf(r), kind: r.kind === "component" ? "equipment" : r.kind }))
        .sort((a, b) => order.indexOf(a.domain) - order.indexOf(b.domain));  // grouped by domain (stable)
      box.innerHTML = (rules.length ? "" : `<p class="hint">${h(tr("ad.tags.none"))}</p>`) + order.map((d) => {
        const mine = rules.map((r, i) => [r, i]).filter(([r]) => r.domain === d);
        return `<details class="ad-tdom d-${d}" data-dom="${d}"${tagDomOpen.has(d) ? " open" : ""}><summary><b>${h(tr("ad.tags.d." + d))}</b> <span class="ad-tdom-n">${mine.length}</span></summary>
          <p class="hint">${h(tr("ad.tags.dh." + d))}</p>
          ${OBJ_DOMS.includes(d) ? kindsHtml(d, rules) : ""}
          ${mine.map(([r, i], k) => tagRuleRow(r, i, k + 1, mine.length)).join("")}
          <button type="button" class="ad-link" data-add="${d}">${h(tr("ad.tags.add.in", { d: tr("ad.tags.d." + d).toLowerCase() }))}</button></details>`;
      }).join("");
      // sub-categories: add (name), rename (double-click), remove (not used by a rule)
      box.querySelectorAll("[data-kadd]").forEach((b) => {
        const d = b.dataset.kadd, inp = box.querySelector(`[data-kname="${d}"]`);
        const add = () => {
          const label = inp.value.replace(/\s+/g, " ").trim().slice(0, 60);
          if (!label) { inp.focus(); return; }
          const list = tagKinds[d] || (tagKinds[d] = []);
          if (list.some((k) => k.label.toLowerCase() === label.toLowerCase()) || TAG_DOMAINS[d].some((k) => tr("ad.tags.k." + k).toLowerCase() === label.toLowerCase())) {
            inp.setCustomValidity(tr("ad.tags.sub.dup")); inp.reportValidity(); return;
          }
          let id = kindSlug(label), n = 2;
          const base = id;
          while (kindsOf(d).includes(id)) id = `${base.slice(0, 37)}_${n++}`;
          rules = readTagRules().rules;
          list.push({ id, label });
          paint(); dirty();
          const again = box.querySelector(`[data-kname="${d}"]`); if (again) again.focus();
        };
        b.onclick = add;
        inp.onkeydown = (e) => { inp.setCustomValidity(""); if (e.key === "Enter") { e.preventDefault(); add(); } };
      });
      box.querySelectorAll("[data-kdel]").forEach((b) => { b.onclick = () => {
        const [d, id] = b.dataset.kdel.split("|");
        rules = readTagRules().rules;
        if (rules.some((r) => r.kind === id)) return;
        tagKinds[d] = (tagKinds[d] || []).filter((k) => k.id !== id);
        paint(); dirty();
      }; });
      box.querySelectorAll("[data-kren]").forEach((el) => { el.ondblclick = () => {
        const [d, id] = el.dataset.kren.split("|"), k = (tagKinds[d] || []).find((x) => x.id === id);
        if (!k) return;
        const v = window.prompt(tr("ad.tags.sub.rename"), subLabel(k));
        if (!v || !v.trim() || v.trim() === subLabel(k)) return;
        rules = readTagRules().rules;
        // the name in the current language (the id stays: the rules keep their sub-category)
        k.names = Object.assign({}, k.names || {}, { [uiLang()]: v.replace(/\s+/g, " ").trim().slice(0, 60) });
        if (!Object.keys(k.names).some((l) => l !== uiLang()) || uiLang() === "fr") k.label = k.names[uiLang()];
        paint(); dirty();
      }; });
      box.querySelectorAll("details.ad-tdom").forEach((dt) => { dt.addEventListener("toggle", () => { if (dt.open) tagDomOpen.add(dt.dataset.dom); else tagDomOpen.delete(dt.dataset.dom); }); });
      box.querySelectorAll("[data-add]").forEach((b) => { b.onclick = () => {
        rules = readTagRules().rules;
        const d = b.dataset.add, at = rules.reduce((a, r, i) => (r.domain === d ? i + 1 : a), -1);
        const add = { domain: d, kind: TAG_DOMAINS[d][0], match: "prefix", pattern: "", code: "tag", enabled: true, note: "" };
        if (at < 0) rules.push(add); else rules.splice(at, 0, add);
        tagDomOpen.add(d); paint(); dirty();
        const rows = box.querySelectorAll(`.ad-trule[data-dom="${d}"] [data-t='pattern']`); if (rows.length) rows[rows.length - 1].focus();
      }; });
      box.querySelectorAll(".ad-trule").forEach((row) => {
        const i = Number(row.dataset.i);
        row.querySelectorAll("[data-t]").forEach((el) => {
          if (el.dataset.t === "kind") el.dataset.prev = el.value;
          el.addEventListener("change", () => {
            if (el.dataset.t === "kind" && el.value === "__new") {  // "+ New category…": named here, chosen for this rule
              const d = row.dataset.dom, label = window.prompt(tr("ad.tags.k.new.prompt", { d: tr("ad.tags.d." + d) }), "");
              el.value = el.dataset.prev || kindsOf(d)[0];
              rules = readTagRules().rules;
              if (label === null || !label.trim()) return;
              const res = addKind(d, label);
              if (!res.id) return;
              rules[i].kind = res.id; tagDomOpen.add(d);
              paint(); dirty();
              return;
            }
            rules = readTagRules().rules;
            if (el.dataset.t === "kind" || el.dataset.t === "match" || el.dataset.t === "enabled" || el.dataset.t === "src" || el.dataset.t === "lp" || el.dataset.t === "rp" || el.dataset.t === "code" || el.dataset.t === "desc" || el.dataset.t === "strip_src") {  // the fields shown depend on them
              paint();
              if (el.dataset.t === "src") { const p = box.querySelector(`.ad-trule[data-i="${i}"] [data-t="prop"]`); if (p) p.focus(); }
              if (el.dataset.t === "code") { const p = box.querySelector(`.ad-trule[data-i="${i}"] [data-t="code_prop"]`); if (p) p.focus(); }
              if (el.dataset.t === "desc") { const p = box.querySelector(`.ad-trule[data-i="${i}"] [data-t="desc_prop"]`); if (p) p.focus(); }
            }
          });
        });
        row.querySelectorAll("[data-ph]").forEach((b) => { b.onclick = () => {
          const inp = row.querySelector('[data-t="pattern"]'), ins = `{${tr("ad.tags.ph." + b.dataset.ph)}}`;
          const a = inp.selectionStart != null ? inp.selectionStart : inp.value.length, z = inp.selectionEnd != null ? inp.selectionEnd : a;
          inp.value = inp.value.slice(0, a) + ins + inp.value.slice(z);
          inp.focus(); inp.setSelectionRange(a + ins.length, a + ins.length);
          inp.dispatchEvent(new Event("input", { bubbles: true })); inp.dispatchEvent(new Event("change", { bubbles: true }));
        }; });
        row.querySelector("[data-rmrule]").onclick = () => { rules = readTagRules().rules; rules.splice(i, 1); paint(); dirty(); };
        const cadd = row.querySelector("[data-cadd]");
        if (cadd) cadd.onclick = () => {
          rules = readTagRules().rules;
          rules[i].more = [...(rules[i].more || []), { op: "and", match: "contains", pattern: "", lp: 0, rp: 0 }];
          paint(); dirty();
          const ps = box.querySelectorAll(`.ad-trule[data-i="${i}"] .ad-tcond [data-c="pattern"]`); if (ps.length) ps[ps.length - 1].focus();
        };
        row.querySelectorAll(".ad-tcond").forEach((cr) => {
          const j = Number(cr.dataset.ci);
          cr.querySelector("[data-crm]").onclick = () => { rules = readTagRules().rules; rules[i].more.splice(j, 1); if (!rules[i].more.length) { delete rules[i].more; rules[i].lp = rules[i].rp = 0; } paint(); dirty(); };
          cr.querySelectorAll("[data-c]").forEach((el) => el.addEventListener("change", () => {
            rules = readTagRules().rules;
            if (["src", "lp", "rp"].includes(el.dataset.c)) {
              paint();
              if (el.dataset.c === "src") { const p = box.querySelector(`.ad-trule[data-i="${i}"] .ad-tcond[data-ci="${j}"] [data-c="prop"]`); if (p) p.focus(); }
            }
          }));
        });
        row.querySelectorAll("[data-mv]").forEach((b) => { b.onclick = () => {
          rules = readTagRules().rules; const j = i + Number(b.dataset.mv);
          if (j < 0 || j >= rules.length || rules[j].domain !== rules[i].domain) return;  // within its domain
          [rules[i], rules[j]] = [rules[j], rules[i]]; paint(); dirty();
        }; });
      });
    };
    paint();
    wirePotRules(init.potentials);
    wireHierRules(init.hierarchy);
    if (!refFns) api("GET", "/library").then((r) => {
      if (!r || !r.functions) return;
      refFns = r.functions.filter((f) => String(f.id).startsWith("ref.")).sort((a, b) => String(a.name).localeCompare(String(b.name)));
      if (box.isConnected) { rules = readTagRules().rules; paint(); }
    });
    $("ad-tag-run").onclick = async () => {
      const pid = $("ad-tag-proj").value;
      const body = { tag_rules: readTagRules() };
      if (pid) body.project_id = pid; else body.names = $("ad-tag-names").value.split(/\r?\n/).map((x) => x.trim()).filter(Boolean);
      const r = await api("POST", "/admin/tag-rules/test", body);
      if (!r.ok) { $("ad-tag-res").innerHTML = `<div class="cat-msg err">${h(errOf(r))}</div>`; markRuleError(errOf(r)); return; }
      markRuleError("");
      const c = Object.assign({ location: 0, function: 0, component: 0, ignore: 0, unrecognized: 0 }, r.counts, { total: r.total,
        electric: r.results.filter((x) => x.domain === "electric").length, mechanic: r.results.filter((x) => x.domain === "mechanic").length,
        accessory: r.results.filter((x) => x.domain === "accessory").length });
      // one row per result of the tag: its location, then its function, each with its justification
      // (IEC 81346 part -> rule n (pattern) -> code — comment); other kinds (ignored, component...): one row
      const aspectWhy = (a) => {
        const q = uiLang() === "fr" ? ["« ", " »"] : ["“", "”"];
        const rl = a.rule, pat = rl ? `${tr("ad.tags.m." + rl.match)} ${q[0]}${phShow(rl.pattern)}${q[1]}`
          + (rl.value ? ` ; ${tr("ad.tags.ph.value", { p: /\{function\}/.test(rl.pattern) && !/\{location\}/.test(rl.pattern) ? `{${tr("ad.tags.ph.function")}}` : `{${tr("ad.tags.ph.location")}}`, v: rl.value })}` : "") : "";
        const note = (rl && rl.strip_value ? ` ; ${tr("ad.tags.strip.why", { s: rl.strip_value })}` : "") + (rl && rl.code_prop ? ` ; ${tr("ad.tags.c.why", { p: rl.code_prop, v: rl.code_value || "" })}` : "") + (rl && rl.note ? ` — ${rl.note}` : "");
        if (rl && rl.prop && a.via === "rule") return tr("ad.tags.j.rule", { n: ruleNo(rl), r: condsText(rl, `${tr("ad.tags.prop.why", { p: rl.prop, v: rl.prop_value == null ? "" : rl.prop_value })} : ${pat}`) }) + note;
        if (rl && rl.more && a.via === "rule") return tr("ad.tags.j.rule", { n: ruleNo(rl), r: condsText(rl, pat) }) + note;
        if (a.via === "iec+rule") return tr("ad.tags.j.iecrule", { p: a.part, n: ruleNo(rl), r: pat, c: a.code || tr("ad.tags.code.auto") }) + note;
        if (a.via === "rule") return tr("ad.tags.j.rule", { n: ruleNo(rl), r: pat }) + note;
        if (a.via === "cable") return tr("ad.tags.v.cable");
        if (a.via === "iec") return tr("ad.tags.j.iec", { p: a.part });
        return a.keyword ? tr("ad.tags.v.keyword", { k: a.keyword }) : "";
      };
      const whyIcon = (txt) => (txt ? `<button type="button" class="ad-why" data-tip="${h(txt)}" aria-label="${h(txt)}">
          <svg viewBox="0 0 24 24" aria-hidden="true"><path d="M6 3h9l4 4v14H6z"/><path d="M14 3v5h5M9 12h7M9 16h5"/></svg></button>` : "");
      const tagRows = (x) => {
        const as = x.aspects || [];
        const props = x.props && Object.keys(x.props).length ? `<div class="ad-tprops">${h(Object.entries(x.props).map(([k, v]) => `${k}=${v}`).join(" · "))}</div>` : "";
        if (!as.length) return `<tr class="k-${h(x.kind)} ad-tag-first"><td class="ad-mono">${h(x.name)}${props}</td><td class="ad-tk">${h(kindName(x.kind))}</td>
          <td class="ad-mono"></td><td>${whyIcon(via(x))}</td></tr>`;
        const kindLabel = (a) => (a.domain === "electric" || a.domain === "mechanic" || (a.domain === "accessory" && a.kind !== "accessory") ? `${tr("ad.tags.d." + a.domain)} · ` : "") + kindName(a.kind);  // (Accessory: the kind says it)
        return as.map((a, i) => `<tr class="k-${h(a.kind)} d-${h(a.domain || "")}${i ? "" : " ad-tag-first"}">${i ? "" : `<td class="ad-mono" rowspan="${as.length}">${h(x.name)}${props}</td>`}
          <td class="ad-tk">${h(kindLabel(a))}</td><td class="ad-mono">${h(a.code || (a.kind === "location" || a.kind === "function" ? tr("ad.tags.code.auto") : ""))}</td><td>${whyIcon(aspectWhy(a))}</td></tr>`).join("");
      };
      // both aspects read: "=FUNC +ARM15" (the function is in that location); the main one first
      const tagCodes = (x) => {
        if (x.kind !== "location" && x.kind !== "function") return "";
        const cs = x.codes || {}, main = x.code || tr("ad.tags.code.auto");
        const other = x.kind === "location" ? cs.function : cs.location;
        return other ? `${main} · ${other}` : main;
      };
      // the reading chain: IEC 81346 first (if the tag can be read so), then the rule that refines it
      // each part refined by its rule: "+ARM15 → règle 1"
      const ruleSteps = (x) => (x.rules && x.rules.length ? x.rules : [x.rule]).map((r) => (r.part ? `${r.part} → ` : "") + tr("ad.tags.v.rule", { n: ruleNo(r) })).join(" ; ");
      const via = (x) => x.via === "iec+rule" ? `${tr("ad.tags.v.iec")}, ${ruleSteps(x)}` : x.via === "rule" ? ruleSteps(x) : x.via === "cable" ? tr("ad.tags.v.cable") :
        x.via === "rule" ? tr("ad.tags.v.rule", { n: x.rule.n }) : x.via === "iec" ? tr("ad.tags.v.iec") : x.via === "parent" ? tr("ad.tags.v.parent", { p: x.parent }) : x.via === "keyword" ? tr("ad.tags.v.keyword", { k: x.keyword }) : "";
      $("ad-tag-res").innerHTML = `<p class="hint">${h(tr("ad.tags.counts", c))}</p><div class="ad-table-wrap"><table class="ad-table ad-tag-tbl"><thead><tr><th>${h(tr("ad.tags.r.tag"))}</th><th>${h(tr("ad.tags.r.kind"))}</th><th>${h(tr("ad.tags.r.code"))}</th><th class="ad-why-h" title="${h(tr("ad.tags.r.why"))}">${h(tr("ad.tags.r.why.short"))}</th></tr></thead><tbody>
        ${r.results.slice(0, 500).map(tagRows).join("")}</tbody></table></div>${potResults(r.potentials)}`;
    };
  }

  // ---- bubble of a justification icon (.ad-why[data-tip]): on hover and on keyboard focus ------------
  const tip = document.createElement("div");
  tip.className = "ad-tip"; tip.setAttribute("role", "tooltip"); tip.hidden = true;
  document.body.appendChild(tip);
  const showTip = (el) => {
    tip.textContent = el.dataset.tip; tip.hidden = false;
    const r = el.getBoundingClientRect(), w = Math.min(360, window.innerWidth - 16);
    tip.style.maxWidth = w + "px";
    const tw = tip.offsetWidth, th = tip.offsetHeight;
    let x = Math.min(Math.max(8, r.left + r.width / 2 - tw / 2), window.innerWidth - tw - 8);
    let y = r.top - th - 8;
    if (y < 8) y = r.bottom + 8;  // no room above: below the icon
    tip.style.left = x + "px"; tip.style.top = y + "px";
  };
  const hideTip = () => { tip.hidden = true; };
  view.addEventListener("mouseover", (e) => { const el = e.target.closest && e.target.closest(".ad-why[data-tip]"); if (el) showTip(el); });
  view.addEventListener("mouseout", (e) => { if (e.target.closest && e.target.closest(".ad-why[data-tip]")) hideTip(); });
  view.addEventListener("focusin", (e) => { const el = e.target.closest && e.target.closest(".ad-why[data-tip]"); if (el) showTip(el); });
  view.addEventListener("focusout", hideTip);
  view.addEventListener("scroll", hideTip, true);
  window.addEventListener("keydown", (e) => { if (e.key === "Escape") hideTip(); });

  function membershipRows(list) {
    return list.map((m, i) => `<div class="ad-mrow" data-i="${i}"><select name="m_env">${envOptions(m.env_id, false)}</select>
      <select name="m_role">${roleOpts(m.role)}</select><button type="button" class="ad-link" data-rm="${i}">${h(tr("ad.remove"))}</button></div>`).join("");
  }
  function userSheet(S) {
    const u = S.data || { email: (S.preset && S.preset.email) || "", name: (S.preset && S.preset.name) || "", status: "active", memberships: [] };
    const isNew = !S.data;
    let ms = u.memberships.map((m) => ({ env_id: m.env_id, role: m.role }));
    const inner = `<div class="ad-grid">
        ${field(tr("ad.c.email"), `<input name="email" type="email" required maxlength="200" value="${h(u.email)}" autocomplete="email" spellcheck="false">`)}
        ${field(tr("ad.c.name"), `<input name="name" maxlength="120" value="${h(u.name)}">`)}
        ${isNew ? "" : field(tr("ad.c.status"), `<select name="status">${opts(["active", "disabled"], u.status, "ad.st.")}</select>`)}
      </div>
      <fieldset class="ad-mods"><legend>${h(tr("ad.memberships"))}</legend><div id="ad-ms"></div>
        <button type="button" class="ad-link" id="ad-ms-add"${st.envs.length ? "" : " disabled"}>${h(tr("ad.add.membership"))}</button></fieldset>`;
    const extra = isNew ? "" : `<div class="ad-danger-row"><button type="button" class="ad-btn ad-danger" id="ad-user-del">${h(tr("ad.delete"))}</button></div>`;
    $("ad-sheet").innerHTML = sheetFrame(isNew ? tr("ad.new.user") : u.name || u.email, inner, isNew, extra);
    const paint = () => {
      $("ad-ms").innerHTML = membershipRows(ms);
      $("ad-ms").querySelectorAll(".ad-mrow").forEach((row) => {
        const i = Number(row.dataset.i);
        row.querySelector('[name="m_env"]').onchange = (e) => { ms[i].env_id = e.target.value; };
        row.querySelector('[name="m_role"]').onchange = (e) => { ms[i].role = e.target.value; };
      });
      $("ad-ms").querySelectorAll("[data-rm]").forEach((b) => { b.onclick = () => { ms.splice(Number(b.dataset.rm), 1); paint(); $("ad-form").dispatchEvent(new Event("change")); }; });
    };
    paint();
    $("ad-ms-add").onclick = () => {
      const free = st.envs.find((e) => e.status !== "archived" && !ms.some((m) => m.env_id === e.id));
      if (!free) return;
      ms.push({ env_id: free.id, role: defaultRole() });
      paint();
      $("ad-form").dispatchEvent(new Event("change"));
    };
    wireForm(async () => {
      const f = $("ad-form");
      const body = { email: f.elements.email.value, name: f.elements.name.value, memberships: ms, author: me() };
      if (!isNew) { body.status = f.elements.status.value; body.version = u.version; }
      const r = await api("POST", isNew ? "/admin/users" : `/admin/users/${u.id}`, body);
      return afterSave(r, "user", r.user);
    });
    if ($("ad-user-del")) $("ad-user-del").onclick = async () => {
      if (!window.confirm(tr("ad.confirm.delete.user", { name: u.name || u.email }))) return;
      const r = await api("DELETE", `/admin/users/${u.id}`, { author: me() });
      if (!r.ok) { say(tr("ad.err", { msg: errOf(r) }), "err"); return; }
      st.dirty = false; st.sheet = null; st.sel = null;
      say(tr("ad.deleted"));
      await load("users"); render();
    };
  }

  function roleSheet(S) {
    const R = st.roles || { modules: [], levels: [] };
    const ro = S.data || { id: "", names: {}, description: "", rights: {}, members: 0, system: false, builtin: false };
    const isNew = !S.data, sys = !!ro.system;
    // ID + Name, as for the states and transitions of a lifecycle: the Name is typed in the current language,
    // the other languages already given are kept (badge n/7)
    const lg = uiLang(), names = Object.assign({}, ro.names || {});
    const filled = LANGS.filter((x) => names[x]);
    const langBadge = isNew ? "" : `<b class="ad-langs" title="${h(tr("ad.role.langs.tip", { l: filled.map((x) => `${LANG_NAMES[x]} : ${names[x]}`).join(" · ") || "—" }))}">${filled.length}/${LANGS.length}</b>`;
    const modName = (m) => (m === "annotations" ? tr("ad.m.annotations") : MOD_NAMES[m] || m);
    const lvlSel = (m, cur) => `<select name="r_${h(m)}"${sys ? " disabled" : ""}>${R.levels.map((l) => `<option value="${h(l)}"${l === (cur || "none") ? " selected" : ""}>${h(tr("ad.lvl." + l))}</option>`).join("")}</select>`;
    const inner = `<div class="ad-grid">
        ${isNew ? field(tr("ad.role.id"), `<input name="role_id" required maxlength="32" pattern="[a-zA-Z][a-zA-Z0-9_\\-]{1,31}" placeholder="cableur" title="${h(tr("ad.role.id.help"))}">`)
          : field(tr("ad.role.id"), `<input name="role_id" value="${h(ro.id)}" readonly class="ad-ro" title="${h(tr("ad.role.id.fixed"))}">`)}
        <label class="ad-field"><span>${h(tr("ad.role.names"))} (${h(lg)}) ${langBadge}</span><input name="role_name" maxlength="80" lang="${h(lg)}" value="${h(names[lg] || "")}"
          placeholder="${h(names[lg] ? "" : roleName(ro.id) === ro.id ? "" : roleName(ro.id))}"></label>
        <p class="hint wide">${h(tr(isNew ? "ad.role.id.help" : "ad.role.id.fixed"))} ${h(tr("ad.role.names.help", { l: LANG_NAMES[lg] || lg }))}</p>
        ${isNew ? field(tr("ad.role.copy"), `<select name="copy_of"><option value="">${h(tr("ad.role.copy.none"))}</option>${roleList().map((r) => `<option value="${h(r.id)}">${h(roleName(r.id))}</option>`).join("")}</select>`) : ""}
      </div>
      <div class="ad-grid">${field(tr("ad.role.desc"), `<textarea name="description" rows="2" maxlength="400">${h(ro.description || "")}</textarea>`, true)}</div>
      ${sys ? `<div class="cat-msg info">${h(tr("ad.role.system"))}</div>` : ""}
      <h4 class="ad-h4">${h(tr("ad.role.rights"))}</h4>
      <table class="ad-table ad-rights"><tbody>${R.modules.map((m) => `<tr><td>${h(modName(m))}</td><td>${lvlSel(m, ro.rights[m])}</td></tr>`).join("")}
        <tr><td title="${h(tr("ad.role.publish.help"))}"><b>${h(tr("ad.role.publish"))}</b></td><td><select name="publish"${sys ? " disabled" : ""}>
          <option value="no"${ro.publish ? "" : " selected"}>${h(tr("ad.no"))}</option><option value="yes"${ro.publish || sys ? " selected" : ""}>${h(tr("ad.yes"))}</option></select></td></tr></tbody></table>
      <p class="hint">${h(tr("ad.role.publish.help"))}</p>`;
    const extra = isNew ? "" : `<p class="hint">${h(tr("ad.role.members", { n: ro.members || 0 }))}${ro.builtin ? " · " + h(tr("ad.role.builtin")) : ""}</p>
      ${sys ? "" : `<div class="ad-danger-row"><button type="button" class="ad-btn ad-danger" id="ad-role-del"${ro.members ? ` disabled title="${h(tr("ad.role.used"))}"` : ""}>${h(tr("ad.delete"))}</button></div>`}`;
    $("ad-sheet").innerHTML = sheetFrame(isNew ? tr("ad.new.role") : roleName(ro.id), inner, isNew, extra);
    const f = $("ad-form");
    if (isNew) f.elements.copy_of.onchange = (e) => {  // start from an existing role: its rights fill the grid
      const src = roleList().find((r) => r.id === e.target.value);
      R.modules.forEach((m) => { f.elements["r_" + m].value = src ? src.rights[m] || "none" : "none"; });
      f.elements.publish.value = src && src.publish ? "yes" : "no";
    };
    wireForm(async () => {
      const v = f.elements.role_name.value.trim();
      if (!v && !LANGS.some((x) => x !== lg && names[x])) { say(tr("ad.role.names.req"), "err"); f.elements.role_name.focus(); return; }
      const body = { names: { [lg]: v }, description: f.elements.description.value, author: me() };
      if (isNew) body.id = f.elements.role_id.value.trim().toLowerCase();
      if (!sys) body.rights = Object.fromEntries(R.modules.map((m) => [m, f.elements["r_" + m].value]));
      if (!sys) body.publish = f.elements.publish.value === "yes";
      if (!isNew) body.version = ro.version;
      const r = await api("POST", isNew ? "/admin/roles" : `/admin/roles/${ro.id}`, body);
      return afterSave(r, "role", r.role);
    });
    if ($("ad-role-del")) $("ad-role-del").onclick = async () => {
      if (!window.confirm(tr("ad.confirm.delete.role", { name: roleName(ro.id) }))) return;
      const r = await api("DELETE", `/admin/roles/${ro.id}`, { author: me() });
      if (!r.ok) { say(tr("ad.err", { msg: errOf(r) }), "err"); return; }
      st.dirty = false; st.sheet = null; st.sel = null;
      say(tr("ad.deleted"));
      st.roles = null; await load("roles"); render();
    };
  }

  async function afterSave(r, kind, obj) {
    if (!r.ok) {
      if (codeOf(r) === "CONCURRENT_MODIFICATION" && st.sheet && st.sheet.data) {
        st.dirty = false;
        say(tr("ad.stale"), "warn");
        return openSheet(kind, st.sheet.data.id);
      }
      say(tr("ad.err", { msg: errOf(r) }), "err");
      return;
    }
    const created = !(st.sheet && st.sheet.data);
    st.dirty = false;
    say(tr(created ? "ad.created" : "ad.saved"));
    if (kind === "role") { st.roles = null; await load("roles"); } else await load(kind === "env" ? "environments" : "users");
    if (kind === "env") await load("users");
    return openSheet(kind, obj.id);
  }

  // ---- entry point (module switcher) ----------------------------------------------------------------
  async function enter() {
    renderSide();
    renderHead();
    await load(st.section);
    render();
  }
  function leave() { /* unsaved sheet: kept as is (the module comes back to it) */ }
  window.addEventListener("beforeunload", (e) => { if (st.dirty) { e.preventDefault(); e.returnValue = ""; } });
  watchColumns();
  window.electraAdmin = { enter, setSection, openSheet, state: () => ({ section: st.section, sel: st.sel, dirty: st.dirty, sheet: st.sheet && st.sheet.kind, msg: st.msg }) };
  if (window.electraRegisterModule) {
    window.electraRegisterModule({ id: "admin", name: "EtapX Admin", desc: "mod.admin.desc", tagline: "tbar.tagline.admin", viewId: "admin-view", enter, leave, icon: MOD_ICON });
  }
  if (typeof onLanguageChange === "function") onLanguageChange(() => { if (!view.hidden && !st.dirty) render(); });

  (function injectStyles() {
    const css = document.createElement("style");
    css.textContent = `
body[data-module="admin"] #toolbar, body[data-module="admin"] > main { display: none; }
body[data-module="admin"] .prefs-menu .pref-row:has(#pref-junction), body[data-module="admin"] #dock-reset { display: none; }
#admin-view { flex: 1; min-height: 0; display: grid; grid-template-columns: var(--ad-side-cur) minmax(0, 1fr) 0; background: var(--bg);
  --ad-side-cur: var(--ad-side-w, 240px); }
#admin-view.ad-side-folded { --ad-side-cur: 56px; }
#admin-view[hidden] { display: none; }
#admin-view .ad-matrix th.ad-role-h { cursor: pointer; }
#admin-view .ad-matrix th.ad-role-h small { display: block; font-weight: 400; opacity: .65; font-size: 11px; }
#admin-view .ad-matrix [data-role] { cursor: pointer; }
#admin-view .ad-matrix th.ad-role-h:hover, #admin-view .ad-matrix .ad-col-on { background: rgba(37, 99, 235, .09); }
#admin-view .ad-h4 { margin: 14px 0 6px; font-size: 13px; }
#admin-view .ad-matrix th.ad-role-h small.ad-role-id { text-transform: none; font-family: ui-monospace, monospace; opacity: .8; }
#admin-view .ad-grid > .hint.wide { grid-column: 1 / -1; margin: 0; }
#admin-view .ad-langs { margin-left: 6px; padding: 0 5px; border-radius: 8px; background: var(--field); font-size: 10px; font-weight: 600; cursor: help; }
#admin-view input.ad-ro { background: var(--field); color: var(--ink-soft); font-family: ui-monospace, monospace; }
#admin-view .ad-rights td { padding: 4px 8px; }
#admin-view .ad-rights td:last-child { text-align: right; }
#admin-view .ad-rights select { min-width: 150px; }
#admin-view.right-on { grid-template-columns: var(--ad-side-cur) minmax(0, 1fr) minmax(340px, 420px); }
:root[data-theme="etap"] #admin-view { background: transparent; }
#admin-view .ad-dock { padding: 0; gap: 0; overflow: hidden; position: relative; }
#admin-view .ad-side-toggle { display: flex; align-items: center; justify-content: center; width: 28px; height: 24px; margin: -4px 0 0 auto; padding: 0;
  border: 1px solid transparent; border-radius: 6px; background: transparent; color: var(--ink-soft); cursor: pointer; }
#admin-view .ad-side-toggle:hover { background: var(--hover); color: var(--ink); border-color: var(--line); }
#admin-view .ad-side-toggle svg { width: 16px; height: 16px; fill: none; stroke: currentColor; stroke-width: 2; stroke-linecap: round; stroke-linejoin: round; transition: transform .15s; }
#admin-view.ad-side-folded .ad-side-toggle { margin: 0 auto 6px; }
#admin-view.ad-side-folded .ad-side-toggle svg { transform: rotate(180deg); }
#admin-view .ad-side-grip { position: absolute; top: 0; right: 0; bottom: 0; width: 6px; cursor: col-resize; z-index: 2; touch-action: none; }
#admin-view .ad-side-grip:hover, #admin-view .ad-side-grip.on, #admin-view .ad-side-grip:focus-visible { background: var(--accent-soft, rgba(0,0,0,.08)); outline: none; }
body.ad-resizing { cursor: col-resize; user-select: none; }
/* folded: the icons only (the name of each section in its tooltip) */
#admin-view.ad-side-folded .ad-dock .cat-dock-body { padding: 12px 6px; overflow-x: hidden; }
#admin-view.ad-side-folded .ad-rcat, #admin-view.ad-side-folded .ad-rcat-empty { display: none; }
#admin-view.ad-side-folded .ad-group { height: 1px; margin: 8px 6px; font-size: 0; overflow: hidden; background: var(--line); }  /* a line between the groups */
#admin-view.ad-side-folded .ad-group:first-child { display: none; }
#admin-view.ad-side-folded .cat-cat { justify-content: center; padding: 8px 0 !important; gap: 0; position: relative; }
#admin-view.ad-side-folded .cat-cat > span, #admin-view.ad-side-folded .cat-cat > em { display: none; }
#admin-view.ad-side-folded .ad-subsec svg { width: 18px; height: 18px; }
#admin-view .ad-dock .cat-dock-body { flex: 1; padding: 10px; overflow-y: auto; }
#admin-view .cat-cat em { font-style: normal; font-size: 11px; color: var(--ink-soft); }
#admin-view .ad-main { min-width: 0; }
#admin-view .cat-head-row { display: flex; gap: 12px; align-items: flex-start; flex-wrap: wrap; }
#admin-view .cat-head-row > div:first-child { flex: 1 1 280px; min-width: 0; }
#admin-view .ad-tiles { display: grid; grid-template-columns: repeat(auto-fill, minmax(160px, 1fr)); gap: 10px; margin: 0 0 14px; }
#admin-view .ad-tile { display: flex; flex-direction: column; gap: 2px; padding: 10px 12px; border: 1px solid var(--line); border-radius: 10px; background: var(--panel); }
#admin-view .ad-tile strong { font-size: 20px; font-variant-numeric: tabular-nums; }
#admin-view .ad-tile.small strong { font-size: 14px; padding: 4px 0; }
#admin-view .ad-tile.warn strong { color: var(--warn, #b7791f); }
#admin-view .ad-tile span { font-size: 11.5px; color: var(--ink-soft); }
#admin-view .ad-h3 { margin: 20px 0 6px; font-size: 15px; }
#admin-view .ad-table-wrap { overflow-x: auto; border: 1px solid var(--line); border-radius: 10px; background: var(--panel); margin-top: 8px; }
#admin-view .ad-table { width: 100%; border-collapse: collapse; font-size: 13px; }
#admin-view .ad-table th { text-align: left; font-size: 11px; text-transform: uppercase; letter-spacing: .04em; color: var(--ink-soft); padding: 8px 10px; border-bottom: 1px solid var(--line); }
#admin-view .ad-table td { padding: 7px 10px; border-bottom: 1px solid var(--line); vertical-align: middle; }
#admin-view .ad-table tr:last-child td { border-bottom: none; }
#admin-view .ad-table tbody tr[data-env], #admin-view .ad-table tbody tr[data-user], #admin-view .ad-table tbody tr[data-lc], #admin-view .ad-table tbody tr[data-asg] { cursor: pointer; }
#admin-view .ad-table tbody tr[data-env]:hover, #admin-view .ad-table tbody tr[data-user]:hover, #admin-view .ad-table tbody tr[data-lc]:hover, #admin-view .ad-table tbody tr[data-asg]:hover { background: var(--hover); }
#admin-view .ad-lc-states { display: inline-flex; flex-wrap: wrap; align-items: center; gap: 3px; }
#admin-view .ad-lc-arr { color: var(--ink-soft); font-size: 12px; }
#admin-view .ad-lc .hint { font-size: 12px; margin-top: 2px; }
#admin-view .ad-table tr.on { background: var(--accent-soft); }
#admin-view .ad-table tr.off td { color: var(--ink-soft); }
#admin-view .ad-table .num { text-align: right; font-variant-numeric: tabular-nums; }
#admin-view .ad-warn { color: var(--error, #c0392b); font-weight: 700; }
#admin-view .ad-code { font-family: Consolas, "SFMono-Regular", monospace; font-weight: 600; }
#admin-view .ad-nowrap { white-space: nowrap; }
#admin-view .ad-small { font-size: 12px; }
#admin-view .ad-diff { display: inline-block; margin: 1px 6px 1px 0; }
#admin-view .ad-chip { display: inline-block; padding: 1px 8px; border-radius: 10px; background: var(--hover); font-size: 11.5px; margin: 1px 0; }
#admin-view .ad-st-active { background: var(--ok-bg); color: var(--ok); }
#admin-view .ad-st-suspended { background: var(--warn-bg); color: var(--warn); }
#admin-view .ad-st-archived, #admin-view .ad-st-disabled { background: var(--hover); color: var(--ink-soft); }
#admin-view .ad-matrix td.ad-lvl { text-align: center; font-size: 12px; }
#admin-view .ad-lvl-admin { color: var(--accent); font-weight: 700; }
#admin-view .ad-lvl-write { color: var(--ok); font-weight: 600; }
#admin-view .ad-lvl-read { color: var(--ink); }
#admin-view .ad-lvl-none { color: var(--ink-soft); }
#admin-view .ad-plain { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 3px; font-size: 13px; }
#admin-view .ad-cols { display: grid; grid-template-columns: repeat(auto-fill, minmax(260px, 1fr)); }
#admin-view .ad-actions, #admin-view .ad-row { display: flex; gap: 8px; flex-wrap: wrap; margin: 8px 0; }
#admin-view .ad-search { max-width: 360px; margin-bottom: 4px; }
#admin-view .ad-btn { display: inline-flex; align-items: center; gap: 6px; padding: 6px 12px; border: 1px solid var(--line); border-radius: 6px;
  background: var(--field); color: var(--ink); cursor: pointer; font: inherit; font-weight: 600; }
#admin-view .ad-btn:hover { background: var(--hover); }
#admin-view .ad-btn:disabled { opacity: .5; cursor: not-allowed; }
#admin-view .ad-btn-ico { width: 16px; height: 16px; fill: none; stroke: currentColor; stroke-width: 1.8; stroke-linejoin: round; stroke-linecap: round; }
#admin-view .ad-danger { color: var(--error, #c0392b); border-color: currentColor; background: none; }
#admin-view .ad-link { border: none; background: none; color: var(--accent); cursor: pointer; font: inherit; font-size: 12px; padding: 2px 0; }
#admin-view .ad-dl { display: grid; grid-template-columns: max-content 1fr; gap: 6px 16px; margin: 0 0 12px; font-size: 13px; }
#admin-view .ad-dl dt { color: var(--ink-soft); }
#admin-view .ad-dl dd { margin: 0; }
#admin-view .ad-right { display: flex; flex-direction: column; min-width: 0; min-height: 0; border-left: 1px solid var(--line); background: var(--panel); overflow-y: auto; }
#admin-view .ad-right[hidden] { display: none; }
:root[data-theme="etap"] #admin-view .ad-right { background: #0b0b0b; border-color: #1c1c1c; }
#admin-view .ad-sheet-head { display: flex; align-items: center; gap: 8px; padding: 12px 14px; border-bottom: 1px solid var(--line); position: sticky; top: 0; background: var(--panel, var(--bg, #fff)); z-index: 2; }
#admin-view .ad-sheet-head h3 { flex: 1; margin: 0; font-size: 15px; }
#admin-view .ad-form { display: flex; flex-direction: column; gap: 12px; padding: 12px 14px 0; }
#admin-view .ad-form h4 { margin: 8px 0 0; font-size: 11px; text-transform: uppercase; letter-spacing: .05em; color: var(--ink-soft); }
#admin-view .ad-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
#admin-view .ad-field { display: flex; flex-direction: column; gap: 3px; font-size: 12px; color: var(--ink-soft); min-width: 0; }
#admin-view .ad-field.wide { grid-column: 1 / -1; }
#admin-view .ad-grid > .ad-chk.wide { grid-column: 1 / -1; }
#admin-view .ad-tpl { margin-left: 6px; vertical-align: 1px; }
#admin-view .ad-del-why { margin: -6px 0 12px; text-align: right; }
#admin-view .ad-field input, #admin-view .ad-field select, #admin-view .ad-field textarea, #admin-view .ad-mrow select, #admin-view #ad-env-addproj,
#admin-view .ad-row select, #admin-view .ad-table select { font: inherit; font-size: 13px; color: var(--ink); width: 100%; box-sizing: border-box;
  padding: 6px 8px; border: 1px solid var(--line); border-radius: 6px; background: var(--field); min-height: 32px; }
#admin-view .ad-row select { width: auto; min-width: 180px; }
#admin-view .ad-field textarea { resize: vertical; min-height: 60px; }
#admin-view .ad-field input:focus, #admin-view .ad-field select:focus, #admin-view .ad-field textarea:focus { outline: 2px solid var(--accent-soft); border-color: var(--accent); }
#admin-view .ad-savebar button, #admin-view .ad-sheet-head .cat-close { font: inherit; }
#admin-view .ad-savebar button:not(.primary) { padding: 6px 12px; border: 1px solid var(--line); border-radius: 6px; background: var(--field); color: var(--ink); cursor: pointer; font-weight: 600; }
#admin-view .ad-mods { border: 1px solid var(--line); border-radius: 8px; padding: 8px 10px; display: flex; flex-wrap: wrap; gap: 6px 14px; margin: 0; }
#admin-view .ad-fold { cursor: pointer; user-select: none; }
#admin-view .ad-fold::before { content: ""; display: inline-block; width: 0; height: 0; margin-right: 6px; vertical-align: middle;
  border-left: 4px solid transparent; border-right: 4px solid transparent; border-top: 5px solid currentColor; transition: transform .15s; }
#admin-view .ad-fold.shut::before { transform: rotate(-90deg); }
#admin-view .ad-fold:focus-visible { outline: 2px solid var(--accent, #2563eb); outline-offset: 2px; border-radius: 4px; }
#admin-view .ad-folded { display: none !important; }
#admin-view .ad-pot-tbl tr.ad-pot-bad td:first-child b { color: #b45309; }
#admin-view .ad-warn-ico { color: #b45309; }
#admin-view .ad-pot > .ad-chk { font-size: 12px; }
#admin-view .ad-hier .ad-trule p.hint { margin: 2px 0 4px; font-size: 11.5px; }
#admin-view .ad-hier-name { font-size: 13px; }
#admin-view .ad-hk { margin: 8px 0 2px; padding-top: 6px; border-top: 1px dashed var(--line); }
#admin-view .ad-hk-head, #admin-view .ad-hk-row { display: grid; grid-template-columns: minmax(0, 1fr) auto minmax(0, 1.4fr) auto; gap: 6px; align-items: center; }
#admin-view .ad-hk-head { font-size: 11.5px; color: var(--ink-soft); margin: 4px 0 2px; }
#admin-view .ad-hk-row { margin-bottom: 4px; }
#admin-view .ad-hk-row input { min-width: 0; }
#admin-view .ad-hk-def { margin-top: 4px; }
#admin-view .ad-ptree, #admin-view .ad-ptree ul { list-style: none; margin: 0; padding: 0; }
#admin-view .ad-ptree ul { margin-left: 9px; padding-left: 12px; border-left: 1px solid var(--line); }
#admin-view .ad-ptree li { padding: 2px 0; font-size: 13px; }
#admin-view .ad-ptree ul > li { position: relative; }
#admin-view .ad-ptree ul > li::before { content: ""; position: absolute; left: -12px; top: 11px; width: 9px; border-top: 1px solid var(--line); }
#admin-view .ad-ptree-t.off { color: var(--ink-soft); text-decoration: line-through; }
#admin-view .ad-subsec { padding-left: 50px !important; font-size: 13px; }
#admin-view .ad-rcat { list-style: none; position: relative; padding: 5px 12px 3px 34px; font-size: 13px; font-weight: 600; color: var(--ink, #222); }
#admin-view .ad-rcat::before { content: ""; position: absolute; left: 22px; top: 9px; width: 0; height: 0; border-left: 4px solid transparent;
  border-right: 4px solid transparent; border-top: 5px solid var(--ink-soft, #888); }
#admin-view .ad-rcat-empty { list-style: none; padding: 2px 12px 6px 50px; font-size: 12px; font-style: italic; color: var(--ink-soft, #999); }
#admin-view .ad-subsec svg { width: 15px; height: 15px; }
#admin-view .ad-parent em { display: none; }
#admin-view .ad-ops-state { margin: 0 0 12px; }
#admin-view .ad-ops-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(260px, 1fr)); gap: 14px; align-items: start; }
#admin-view .ad-ops-col { display: flex; flex-direction: column; gap: 8px; padding: 12px; border: 1px solid var(--line); border-radius: 8px; background: var(--panel); min-width: 0; }
#admin-view .ad-ops-col .ad-h4 { margin: 0; display: flex; gap: 6px; align-items: baseline; }
#admin-view .ad-ops-col .ad-h4 em { font-style: normal; font-weight: 500; font-size: 11.5px; color: var(--ink-soft); }
#admin-view .ad-ops-list { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 2px; }
#admin-view .ad-ops-list li { display: grid; grid-template-columns: 1fr auto auto; align-items: center; gap: 6px; padding: 4px 4px 4px 6px; border-radius: 6px; font-size: 12.5px; }
#admin-view .ad-ops-list li:hover { background: var(--hover); }
#admin-view .ad-ops-name { min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
#admin-view .ad-ops-o { font-size: 10.5px; }
#admin-view .ad-ops-btns { display: inline-flex; gap: 2px; opacity: .55; }
#admin-view .ad-ops-list li:hover .ad-ops-btns, #admin-view .ad-ops-list li:focus-within .ad-ops-btns { opacity: 1; }
#admin-view .ad-ops-b { width: 24px; height: 24px; padding: 0; border: 1px solid transparent; border-radius: 5px; background: none; color: var(--ink-soft); cursor: pointer; font-size: 13px; line-height: 1; }
#admin-view .ad-ops-b:hover:not(:disabled) { border-color: var(--line); color: var(--ink); background: var(--field); }
#admin-view .ad-ops-b:disabled { opacity: .3; cursor: default; }
#admin-view .ad-ops-x:hover:not(:disabled) { color: var(--danger, #b42318); }
#admin-view .ad-ops-add { width: 100%; }
#admin-view .ad-ops-own { align-self: flex-start; }
#admin-view .ad-rules-bar { display: flex; align-items: flex-end; gap: 12px; flex-wrap: wrap; margin: 0 0 12px; position: sticky; top: 0; z-index: 3;
  background: var(--bg, #fff); padding: 6px 0 8px; border-bottom: 1px solid var(--line); }
/* rules proposed from a synchronised model (a dialog on the page) */
dialog.ad-prop { width: min(680px, 94vw); max-height: 86vh; overflow: auto; border: 1px solid var(--line); border-radius: 10px; padding: 18px 20px; background: var(--panel, #fff); color: var(--ink); }
dialog.ad-prop::backdrop { background: rgba(15, 20, 30, .35); }
dialog.ad-prop h3 { margin: 0 0 6px; font-size: 16px; }
dialog.ad-prop .ad-field { display: flex; flex-direction: column; gap: 3px; margin: 10px 0; font-size: 12px; }
dialog.ad-prop select { font: inherit; font-size: 13px; padding: 5px 6px; }
dialog.ad-prop .ad-prop-list { display: flex; flex-direction: column; gap: 2px; margin: 6px 0; }
dialog.ad-prop .ad-prop-row { display: flex; gap: 8px; align-items: flex-start; padding: 6px 8px; border: 1px solid var(--line); border-radius: 7px; font-size: 13px; cursor: pointer; }
dialog.ad-prop .ad-prop-row.dup { opacity: .6; }
dialog.ad-prop .ad-prop-row small { display: block; color: var(--ink-soft); margin-top: 2px; word-break: break-word; }
dialog.ad-prop .ad-prop-act { display: flex; gap: 8px; justify-content: flex-end; margin-top: 12px; }
dialog.ad-prop .ad-prop-act button { padding: 6px 14px; border-radius: 6px; font: inherit; font-size: 13px; cursor: pointer; }
dialog.ad-prop .ad-prop-act button.primary { background: var(--accent); border: 1px solid var(--accent); color: #fff; }
dialog.ad-prop .ad-prop-act button:disabled { opacity: .5; cursor: default; }
#admin-view .ad-rules-env { min-width: 280px; margin: 0; }
#admin-view .ad-rules-des { padding-bottom: 8px; }
#admin-view .ad-rules-save { display: inline-flex; align-items: center; gap: 8px; }
#admin-view .ad-rules-save[hidden] { display: none; }
#admin-view .ad-rules-save .ad-dirty-t { color: #b45309; font-size: 12px; }
#admin-view .ad-rules-grid { display: grid; grid-template-columns: minmax(0, var(--ad-rules-l, 1.25fr)) 12px minmax(280px, 1fr); gap: 6px; align-items: start; }
#admin-view .ad-rules-split { align-self: stretch; cursor: col-resize; position: relative; min-height: 120px; border-radius: 4px; outline: none; }
#admin-view .ad-rules-split::after { content: ""; position: absolute; top: 0; bottom: 0; left: 5px; width: 2px; background: var(--line); border-radius: 2px; }
#admin-view .ad-rules-split:hover::after, #admin-view .ad-rules-split.on::after, #admin-view .ad-rules-split:focus-visible::after { background: var(--accent, #2563eb); }
#admin-view table.ad-table th { position: relative; }
#admin-view table.ad-table.ad-sized { table-layout: fixed; }
#admin-view .ad-colgrip { position: absolute; top: 0; right: -4px; width: 8px; height: 100%; cursor: col-resize; z-index: 2; user-select: none; }
#admin-view .ad-colgrip:hover, #admin-view .ad-colgrip.on { background: linear-gradient(90deg, transparent 3px, var(--accent, #2563eb) 3px, var(--accent, #2563eb) 5px, transparent 5px); }
body.ad-resizing, body.ad-resizing * { cursor: col-resize !important; user-select: none !important; }
#admin-view .ad-rules-form { padding: 0; }
#admin-view .ad-rules-test { position: sticky; top: 64px; max-height: calc(100vh - 160px); overflow: auto; border: 1px solid var(--line); border-radius: 8px;
  padding: 10px 12px; background: var(--panel, transparent); }
#admin-view .ad-rules-test .ad-h4 { margin-top: 0; }
@media (max-width: 1100px) { #admin-view .ad-rules-grid { grid-template-columns: 1fr; } #admin-view .ad-rules-test { position: static; max-height: none; }
  #admin-view .ad-rules-split { display: none; } }
#admin-view .ad-tdom { border: 1px solid var(--line); border-radius: 8px; padding: 4px 8px 8px; margin: 2px 0; display: flex; flex-direction: column; gap: 6px; }
#admin-view .ad-tdom > summary { cursor: pointer; font-size: 12px; text-transform: uppercase; letter-spacing: .04em; padding: 4px 0; }
#admin-view .ad-tdom > p.hint { margin: 0; font-size: 12px; }
#admin-view .ad-tdom-n { display: inline-block; min-width: 18px; padding: 0 5px; border-radius: 8px; background: var(--field); font-size: 10px; text-align: center; color: var(--ink-soft); }
#admin-view .ad-tdom.d-system > summary b { color: #2563eb; }
#admin-view .ad-tdom.d-electric > summary b { color: #b45309; }
#admin-view .ad-tdom.d-mechanic > summary b { color: #7c3aed; }
#admin-view .ad-tdom.d-electromech > summary b { color: #be123c; }
#admin-view .ad-tdom.d-accessory > summary b { color: #0f766e; }
#admin-view .ad-kinds { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 6px; padding: 4px 0 2px; font-size: 12px; }
#admin-view .ad-kinds-l { font-size: 10.5px; font-weight: 600; text-transform: uppercase; letter-spacing: .04em; color: var(--ink-soft); margin-right: 2px; }
#admin-view .ad-kbuilt { display: contents; }
#admin-view .ad-kchip { display: inline-flex; align-items: center; gap: 3px; padding: 1px 4px 1px 8px; border: 1px solid var(--accent); border-radius: 999px; background: var(--field); cursor: default; }
#admin-view .ad-kchip.built { padding: 1px 8px; border-color: var(--line); color: var(--ink-soft); }
#admin-view .ad-kchip em { font-style: normal; font-size: 10px; color: var(--ink-soft); }
#admin-view .ad-kchip .ad-link { padding: 0 4px; }
#admin-view .ad-kadd { display: inline-flex; gap: 4px; align-items: center; }
#admin-view .ad-kadd input { padding: 3px 6px; border: 1px solid var(--line); border-radius: 6px; background: var(--field); color: var(--ink); font: inherit; font-size: 12px; width: 220px; }
#admin-view .ad-tdom > .ad-link { align-self: center; }
#admin-view .ad-tag-tbl tr.d-electric .ad-tk { color: #b45309; }
#admin-view .ad-tag-tbl tr.d-mechanic .ad-tk { color: #7c3aed; }
#admin-view .ad-tag-tbl tr.d-electromech .ad-tk { color: #be123c; }
#admin-view .ad-tag-tbl tr.d-accessory .ad-tk { color: #0f766e; }
#admin-view .ad-tags { display: flex; flex-direction: column; gap: 6px; }
#admin-view .ad-trule { border: 1px solid var(--line); border-radius: 8px; padding: 6px 8px; display: flex; flex-direction: column; gap: 5px; background: var(--panel, transparent); }
#admin-view .ad-trule.off { opacity: .55; }
#admin-view .ad-trule input:not([type=checkbox]), #admin-view .ad-trule select { padding: 4px 6px; border: 1px solid var(--line); border-radius: 6px; background: var(--field); color: var(--ink); font: inherit; font-size: 12px; }
#admin-view .ad-trule-l1, #admin-view .ad-trule-l2 { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; font-size: 12px; }
#admin-view .ad-trule-l1 [data-t="pattern"] { flex: 1 1 140px; min-width: 120px; }
#admin-view .ad-ph { padding: 1px 5px; border: 1px dashed var(--line); border-radius: 5px; background: transparent; color: var(--ink-soft);
  font: 11px ui-monospace, monospace; cursor: pointer; }
#admin-view .ad-ph:hover { color: var(--ink); border-style: solid; }
#admin-view .ad-trule-l2 label { display: inline-flex; align-items: center; gap: 4px; color: var(--ink-soft); }
#admin-view .ad-trule-n { min-width: 16px; color: var(--ink-soft); font-size: 11px; }
#admin-view .ad-trule-btns { margin-left: auto; display: inline-flex; gap: 2px; }
#admin-view .ad-mnem { width: 64px; }
#admin-view .ad-tref { max-width: 190px; }
#admin-view .ad-tnote { flex: 1 1 120px; min-width: 100px; }
#admin-view .ad-tsrc { max-width: 150px; }
#admin-view .ad-tstrip { display: inline-flex; align-items: center; gap: 6px; flex: 1 1 260px; }
#admin-view .ad-tstrip input { flex: 1 1 auto; min-width: 140px; }
#admin-view .ad-tcond { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin: 6px 0 0 26px; padding-left: 8px; border-left: 2px solid var(--line); }
#admin-view .ad-tcond [data-c="pattern"] { flex: 1 1 160px; min-width: 120px; }
#admin-view .ad-top { font-weight: 600; width: auto; }
#admin-view .ad-tpar { width: 52px; font-family: ui-monospace, monospace; padding-left: 4px; padding-right: 2px; }
#admin-view .ad-cadd { margin-right: 10px; white-space: nowrap; }
#admin-view .ad-tcond { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; margin: 6px 0 0 26px; padding-left: 8px; border-left: 2px solid var(--line); }
#admin-view .ad-tcond [data-c="pattern"] { flex: 1 1 100px; min-width: 90px; width: auto; }
#admin-view .ad-tcond select { width: auto; flex: 0 0 auto; }
#admin-view .ad-tcond .ad-tsrc, #admin-view .ad-tcond [data-c="match"] { max-width: 135px; }
#admin-view .ad-tcond .ad-tprop { flex: 0 1 150px; min-width: 100px; }
#admin-view .ad-top { font-weight: 600; width: auto; }
#admin-view .ad-tpar { width: 52px; font-family: ui-monospace, monospace; padding-left: 4px; padding-right: 2px; }
#admin-view .ad-cadd { margin-right: 10px; white-space: nowrap; }
#admin-view .ad-terr-msg { color: var(--danger, #c0392b); font-size: 12px; margin-top: 4px; }
#admin-view .ad-trule.ad-terr { outline: 2px solid var(--danger, #c0392b); outline-offset: 1px; background: color-mix(in srgb, var(--danger, #c0392b) 7%, transparent); }
#admin-view .ad-tprop { flex: 0 1 170px; min-width: 120px; }
#admin-view .ad-tprops { font-size: 11px; color: var(--muted, #888); font-family: inherit; margin-top: 2px; }
#admin-view .ad-tag-test { margin-top: 4px; }
#admin-view .ad-tag-test summary { cursor: pointer; font-size: 13px; font-weight: 600; }
#admin-view .ad-tag-tbl td { font-size: 12px; padding: 3px 6px; vertical-align: top; }
#admin-view .ad-tag-tbl .ad-why-h { width: 1%; white-space: nowrap; text-align: center; }
#admin-view .ad-tag-tbl td:last-child { text-align: center; }
#admin-view .ad-why { display: inline-flex; align-items: center; justify-content: center; width: 22px; height: 22px; padding: 0; border: none;
  border-radius: 5px; background: transparent; color: var(--ink-soft); cursor: help; }
#admin-view .ad-why:hover, #admin-view .ad-why:focus-visible { background: var(--field); color: var(--ink); outline: none; }
#admin-view .ad-why svg { width: 15px; height: 15px; fill: none; stroke: currentColor; stroke-width: 1.7; stroke-linecap: round; stroke-linejoin: round; }
.ad-tip { position: fixed; z-index: 1000; padding: 6px 9px; border-radius: 6px; background: #1f2937; color: #fff; font-size: 12px; line-height: 1.4;
  box-shadow: 0 4px 14px rgba(0, 0, 0, .18); pointer-events: none; white-space: normal; word-break: break-word; }
.ad-tip[hidden] { display: none; }
#admin-view .ad-tag-tbl tr.ad-tag-first td { border-top: 1px solid var(--line); }
#admin-view .ad-tag-tbl tr:not(.ad-tag-first) td { border-top: 1px dashed var(--line); }
#admin-view .ad-tag-tbl tr.k-unrecognized .ad-tk { color: var(--ink-soft); }
#admin-view .ad-tag-tbl tr.k-location .ad-tk { color: #2563eb; }
#admin-view .ad-tag-tbl tr.k-function .ad-tk { color: #16a34a; }
#admin-view .ad-mods legend { font-size: 12px; color: var(--ink-soft); padding: 0 4px; }
#admin-view .ad-chk { display: inline-flex; align-items: center; gap: 6px; font-size: 13px; }
#admin-view .ad-mrow { display: grid; grid-template-columns: 1fr 1fr auto; gap: 6px; width: 100%; margin-bottom: 4px; }
#admin-view .ad-savebar { position: sticky; bottom: 0; margin: 0 -14px; padding: 10px 14px; display: flex; align-items: center; gap: 8px;
  background: var(--panel); border-top: 1px solid var(--line); box-shadow: 0 -4px 10px rgba(0, 0, 0, .06); z-index: 2; }
#admin-view .ad-savebar[hidden] { display: none; }
#admin-view .ad-savebar > span:first-child { font-size: 12px; font-weight: 600; color: var(--warn, #b26a00); }
#admin-view .ad-spacer { flex: 1; }
#admin-view .ad-danger-row { display: flex; gap: 8px; justify-content: flex-end; padding: 8px 0 14px; border-top: 1px solid var(--line); margin-top: 6px; }
#admin-view #ad-env-addproj { width: 100%; }
@media (max-width: 900px) { #admin-view, #admin-view.right-on { grid-template-columns: 1fr; } #admin-view .ad-dock { max-height: 40vh; } }

/* ---- structure (every theme) ---- */
#admin-view .ad-group { list-style: none; margin: 14px 8px 4px; font-size: 10.5px; font-weight: 700; letter-spacing: .07em; text-transform: uppercase; color: var(--ink-soft); }
#admin-view .ad-group:first-child { margin-top: 2px; }
#admin-view .ad-summary { margin: -6px 0 18px; color: var(--ink-soft); font-variant-numeric: tabular-nums; }
#admin-view .ad-todo { margin: 0 0 20px; }
#admin-view .ad-todo .ad-h3 { margin-top: 0; display: flex; align-items: center; gap: 8px; }
#admin-view .ad-count { display: inline-grid; place-items: center; min-width: 20px; height: 20px; padding: 0 6px; border-radius: 10px; font-size: 11.5px;
  background: var(--warn-bg); color: var(--warn); font-variant-numeric: tabular-nums; }
#admin-view .ad-todo-list { list-style: none; margin: 0; padding: 0; border: 1px solid var(--line); border-radius: 8px; background: var(--panel); }
#admin-view .ad-todo-list li { display: grid; grid-template-columns: 10px 1fr auto; align-items: center; gap: 12px; padding: 10px 14px; }
#admin-view .ad-todo-list li + li { border-top: 1px solid var(--line); }
#admin-view .ad-todo-dot { width: 8px; height: 8px; border-radius: 50%; background: var(--warn); }
#admin-view .ad-todo-err .ad-todo-dot { background: var(--error); }
#admin-view .ad-todo-list .ad-link { font-size: 13px; font-weight: 600; white-space: nowrap; }
#admin-view .ad-todo-none { padding: 10px 14px; border: 1px dashed var(--line); border-radius: 8px; margin: 0; }
#admin-view .ad-declared { margin: 0 0 8px; font-size: 12px; }
#admin-view .ad-fs { margin: 6px 0 -2px; font-size: 11px; font-weight: 700; letter-spacing: .06em; text-transform: uppercase; color: var(--ink-soft); }
#admin-view .ad-form .ad-fs:first-child { margin-top: 0; }
#admin-view .ad-mono, #admin-view .ad-code { font-family: var(--mono, Consolas, ui-monospace, monospace); }
#admin-view .ad-scale { display: inline-flex; gap: 2px; vertical-align: middle; margin-right: 8px; }
#admin-view .ad-scale i { width: 6px; height: 12px; border-radius: 1.5px; background: var(--line); }
#admin-view .ad-scale[data-n="1"] i:nth-child(-n+1), #admin-view .ad-scale[data-n="2"] i:nth-child(-n+2), #admin-view .ad-scale[data-n="3"] i { background: var(--ink-soft); }
#admin-view .ad-lvl-admin .ad-scale i { background: var(--accent); }
#admin-view .ad-matrix td.ad-lvl { text-align: left; white-space: nowrap; }
#admin-view .ad-lvl .ad-lvl-t { font-size: 12.5px; }
#admin-view .ad-lvl-none .ad-lvl-t { color: var(--ink-soft); }
#admin-view .ad-lvl-read, #admin-view .ad-lvl-write { color: var(--ink); font-weight: 400; }
#admin-view .ad-lvl-admin { color: var(--ink); font-weight: 600; }
#admin-view .ad-table thead th { position: sticky; top: 0; background: var(--panel); z-index: 1; }
#admin-view .ad-table tbody tr { transition: background-color .12s ease-out; }
#admin-view .ad-table tr.on { position: relative; }
#admin-view .cat-head h2 { text-wrap: balance; }

/* ---- theme "Cuivre": quieter surfaces, copper only where it means something ---- */
:root[data-theme="copper"] #admin-view { background: var(--bg); }
:root[data-theme="copper"] #admin-view .ad-dock { background: var(--panel-2); border-right: 1px solid var(--line); }
:root[data-theme="copper"] #admin-view .ad-dock .dock-head { background: transparent; border-bottom: none; padding-top: 12px; }
:root[data-theme="copper"] #admin-view .ad-main { padding: 22px 32px; }
:root[data-theme="copper"] #admin-view .cat-head h2 { font-size: 22px; font-weight: 600; letter-spacing: -.01em; margin: 0 0 4px; }
:root[data-theme="copper"] #admin-view .cat-sub { max-width: 72ch; }
:root[data-theme="copper"] #admin-view .ad-table-wrap, :root[data-theme="copper"] #admin-view .ad-todo-list { border-radius: 8px; border-color: var(--line); background: var(--panel); box-shadow: 0 1px 2px rgba(27, 31, 36, .04); }
:root[data-theme="copper"] #admin-view .ad-table th { font-size: 10.5px; letter-spacing: .07em; padding: 9px 12px; background: var(--panel-2); border-bottom-color: var(--line); }
:root[data-theme="copper"] #admin-view .ad-table td { padding: 9px 12px; border-bottom-color: #e9e5dc; }
:root[data-theme="copper"] #admin-view .ad-table tbody tr:hover { background: #f4f1ea; }
:root[data-theme="copper"] #admin-view .ad-table tr.on { background: var(--accent-soft); }
:root[data-theme="copper"] #admin-view .ad-table tr.on td:first-child { box-shadow: inset 1px 0 0 var(--accent); }
:root[data-theme="copper"] #admin-view .ad-table tr.on td:first-child::before {
  content: ""; display: inline-block; width: 7px; height: 7px; margin: 0 8px 1px -2px; border-radius: 50%; background: var(--accent); vertical-align: middle; }
:root[data-theme="copper"] #admin-view .ad-code { color: var(--ink); font-weight: 600; font-size: 12.5px; letter-spacing: .01em; }
:root[data-theme="copper"] #admin-view .cat-badge.ad-st { border-radius: 4px; font-weight: 600; padding: 1px 7px; }
:root[data-theme="copper"] #admin-view .ad-st-active { background: var(--ok-bg); color: var(--ok); }
:root[data-theme="copper"] #admin-view .ad-chip { background: var(--chip-bg); border: 1px solid var(--chip-line); border-radius: 4px; color: var(--ink); }
:root[data-theme="copper"] #admin-view .ad-right { background: var(--panel); border-left-color: var(--line); box-shadow: -1px 0 0 rgba(27, 31, 36, .02); }
:root[data-theme="copper"] #admin-view .ad-sheet-head { background: var(--panel); border-bottom-color: var(--line); padding: 14px 18px; }
:root[data-theme="copper"] #admin-view .ad-sheet-head h3 { font-size: 16px; font-weight: 600; }
:root[data-theme="copper"] #admin-view .ad-form { padding: 14px 18px 0; gap: 12px; }
:root[data-theme="copper"] #admin-view .ad-mods { border-color: var(--line); border-radius: 6px; background: var(--panel-2); }
:root[data-theme="copper"] #admin-view .ad-savebar { background: var(--panel); margin: 0 -18px; padding: 10px 18px; box-shadow: 0 -1px 0 var(--line), 0 -6px 14px rgba(27, 31, 36, .06); border-top: none; }
:root[data-theme="copper"] #admin-view .ad-savebar > span:first-child { color: var(--accent-ink); }
:root[data-theme="copper"] #admin-view .ad-btn { border-radius: 6px; background: var(--panel); }
:root[data-theme="copper"] #admin-view .ad-btn:hover { background: var(--hover); border-color: var(--btn-hover-line); }
:root[data-theme="copper"] #admin-view .ad-link { color: var(--accent-ink); }
:root[data-theme="copper"] #admin-view .ad-link:hover { text-decoration: underline; text-underline-offset: 2px; }
:root[data-theme="copper"] #admin-view .ad-count { background: var(--accent-soft); color: var(--accent-ink); }
:root[data-theme="copper"] #admin-view .ad-matrix th.ad-role-h:hover, :root[data-theme="copper"] #admin-view .ad-matrix .ad-col-on { background: rgba(160, 74, 22, .07); }
:root[data-theme="copper"] #admin-view .ad-scale[data-n="1"] i:nth-child(-n+1), :root[data-theme="copper"] #admin-view .ad-scale[data-n="2"] i:nth-child(-n+2),
:root[data-theme="copper"] #admin-view .ad-scale[data-n="3"] i { background: #6b6259; }
:root[data-theme="copper"] #admin-view .ad-lvl-admin .ad-scale i { background: var(--accent); }
:root[data-theme="copper"] #admin-view .cat-new { border-radius: 6px; }
#admin-view .ad-dock .dock-head { display: none; }  /* the module name already says it; the groups name the sections */
#admin-view .ad-dock .cat-dock-body { padding-top: 12px; }
`;
    document.head.appendChild(css);
  })();
})();
