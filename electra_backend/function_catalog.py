"""Reference catalog of standard functions of an electrical installation (EtapX Catalog).

What this is: the usual *functions* found in IEC-world installations (low-voltage
buildings and industrial / machine equipment), classified by family, each with:
  - its IEC 81346-2 class letter (the main object's class: Q switching, K signal
    processing, F protection, M motor, T conversion, X connection...) -- indicative,
    to be confirmed against the project's own designation rules;
  - its typical components and the standards it usually falls under
    (IEC 60364 for installations, IEC 60204-1 for machines, IEC 61439 for
    assemblies...), as pointers, not compliance statements;
  - the generator recipe that draws it, when one exists (assistant/recipes*.py).
  - whether it can be deduced from the digital twin (``twin``): "yes" when an object
    of the 3D scene is enough to know the function exists (a transformer, a UPS, a
    luminaire), "partial" when the load is visible but not the way it is fed or
    controlled (a pump, not its starter), "no" when it is the content of a board or
    an invisible circuit (feeders, protections, earthing, control, automation): it
    must come from the content (an existing schematic, an imported list, the
    specification, a declaration). Engineering judgement, to be reviewed by the
    business experts; ``twin_note`` / ``twin_note_en`` say why.

Functions without a recipe are listed anyway ("sans schéma"): the catalog is the
vocabulary of the installation, and a schematic can be attached later by saving
a selection as a library function that references the entry.

Written from the standards' usual content (no external file); names / families
are editable by the user through their own library entries, not here.
"""

from __future__ import annotations

FAMILIES = [
    ("incoming", "Arrivée et distribution", "Incoming supply and distribution"),
    ("protection", "Protections", "Protection"),
    ("earthing", "Mise à la terre et liaisons", "Earthing and bonding"),
    ("motors", "Moteurs et entraînements", "Motors and drives"),
    ("lighting", "Éclairage", "Lighting"),
    ("sockets", "Prises et circuits dédiés", "Socket outlets and dedicated circuits"),
    ("hvac", "Chauffage, ventilation, climatisation", "Heating, ventilation, air conditioning"),
    ("safety", "Sécurité machine et des personnes", "Machine and personal safety"),
    ("control", "Commande et signalisation", "Control and signalling"),
    ("automation", "Automatisme, mesure et communication", "Automation, measurement and communication"),
    ("backup", "Alimentations de secours", "Backup and standby supplies"),
    ("energy", "Énergie et comptage", "Energy and metering"),
]

# (id, family, IEC 81346-2 class, name fr, name en, description fr, description en, components fr, standards, recipe)
_F = [
    # ------------------------------------------------------------ incoming / distribution
    ("main_incomer", "incoming", "Q", "Arrivée générale", "Main incomer",
     "Point de raccordement au réseau et appareil de coupure / protection général de l'installation ou de l'armoire.",
     "Connection to the supply and main switching / protective device of the installation or panel.",
     "Bornes d'arrivée, disjoncteur ou interrupteur-sectionneur général, bornier de distribution",
     "IEC 60364-5-53, IEC 60204-1 §5.3, IEC 61439", "main_incomer"),
    ("main_switch", "incoming", "Q", "Sectionneur général cadenassable", "Lockable main disconnector",
     "Dispositif de sectionnement de l'alimentation, condamnable en position ouverte pour les interventions.",
     "Supply disconnecting device, lockable in the open position for maintenance.",
     "Interrupteur-sectionneur 3P / 4P, poignée cadenassable", "IEC 60204-1 §5.3, IEC 60947-3", None),
    ("busbar_distribution", "incoming", "W", "Distribution par jeu de barres", "Busbar distribution",
     "Répartition de l'énergie vers les départs par jeu de barres ou répartiteur.",
     "Power distribution to the outgoing feeders through a busbar system or distribution block.",
     "Jeu de barres, répartiteur, peignes", "IEC 61439-1/-2", None),
    ("subboard_feeder", "incoming", "Q", "Départ tableau divisionnaire", "Sub-distribution board feeder",
     "Départ protégé alimentant un tableau divisionnaire, avec sélectivité vis-à-vis de l'amont.",
     "Protected feeder supplying a sub-distribution board, selective with the upstream device.",
     "Disjoncteur, câble, tableau divisionnaire", "IEC 60364-4-43, IEC 60364-5-52", None),
    ("lv_transformer", "incoming", "T", "Transformateur HTA/BT", "MV/LV transformer",
     "Transformation de la moyenne tension en basse tension et protection côté BT.",
     "Medium- to low-voltage transformation and LV-side protection.",
     "Transformateur, protection HTA, disjoncteur général BT", "IEC 60076, IEC 62271, IEC 60364", None),
    ("distribution_diagram", "incoming", "A", "Schéma de distribution (unifilaire)", "Distribution single-line diagram",
     "Vue unifilaire de l'arrivée, du jeu de barres et des départs, avec renvois vers les schémas développés.",
     "Single-line view of incomer, busbar and feeders, with references to the detailed schematics.",
     "Arrivée, jeu de barres, départs, tableaux divisionnaires", "IEC 61082-1", None),
    # ------------------------------------------------------------ protection
    ("feeder_breaker", "protection", "Q", "Départ protégé par disjoncteur", "Circuit-breaker feeder",
     "Protection d'un circuit contre les surcharges et courts-circuits par disjoncteur.",
     "Overload and short-circuit protection of a circuit by circuit breaker.",
     "Disjoncteur modulaire ou boîtier moulé", "IEC 60364-4-43, IEC 60898-1 / IEC 60947-2", "feeder_breaker"),
    ("fuse_feeder", "protection", "F", "Départ protégé par fusibles", "Fused feeder",
     "Protection d'un circuit par fusibles, souvent sur sectionneur porte-fusibles.",
     "Circuit protection by fuses, often on a fuse-switch disconnector.",
     "Sectionneur porte-fusibles, fusibles gG / aM", "IEC 60269, IEC 60947-3", None),
    ("rcd_protection", "protection", "F", "Protection différentielle", "Residual-current protection",
     "Protection des personnes contre les contacts indirects / directs par dispositif différentiel (30 mA, 300 mA…).",
     "Protection against indirect / direct contact by residual-current device (30 mA, 300 mA…).",
     "Interrupteur ou disjoncteur différentiel", "IEC 60364-4-41, IEC 61008 / IEC 61009", None),
    ("surge_protection", "protection", "F", "Protection contre les surtensions (parafoudre)", "Surge protection (SPD)",
     "Limitation des surtensions transitoires d'origine atmosphérique ou de manœuvre.",
     "Limitation of transient overvoltages from lightning or switching.",
     "Parafoudre type 1 / 2, protection amont dédiée", "IEC 60364-4-44 / -5-534, IEC 61643-11", None),
    ("insulation_monitoring", "protection", "B", "Contrôleur permanent d'isolement (IT)", "Insulation monitoring (IT system)",
     "Surveillance de l'isolement d'un réseau IT et signalisation du premier défaut.",
     "Insulation monitoring of an IT system and first-fault signalling.",
     "CPI, limiteur de surtension, signalisation", "IEC 61557-8, IEC 60364-4-41", None),
    ("arc_fault_detection", "protection", "F", "Détection de défaut d'arc", "Arc-fault detection (AFDD)",
     "Détection des arcs électriques en série / parallèle sur les circuits terminaux.",
     "Detection of series / parallel arcs on final circuits.",
     "Dispositif de détection de défaut d'arc", "IEC 62606, IEC 60364-4-42", None),
    ("earth_fault_relay", "protection", "F", "Relais de protection terre", "Earth-fault relay",
     "Détection d'un courant de défaut à la terre par tore et relais, avec déclenchement de l'appareil associé.",
     "Earth-fault current detection by toroid and relay, tripping the associated device.",
     "Tore, relais différentiel, bobine de déclenchement", "IEC 60947-2 annexe M, IEC 60364", None),
    # ------------------------------------------------------------ earthing
    ("main_earthing_terminal", "earthing", "X", "Borne principale de terre", "Main earthing terminal",
     "Point de raccordement du conducteur de terre, des conducteurs de protection et des liaisons équipotentielles.",
     "Connection point of the earthing conductor, protective conductors and bonding.",
     "Barrette de terre, conducteur de terre, prise de terre", "IEC 60364-5-54", None),
    ("equipotential_bonding", "earthing", "W", "Liaisons équipotentielles", "Equipotential bonding",
     "Mise au même potentiel des masses et éléments conducteurs (principale et supplémentaire).",
     "Bonding of exposed and extraneous conductive parts (main and supplementary).",
     "Conducteurs d'équipotentialité, bornes", "IEC 60364-4-41 / -5-54", None),
    ("cabinet_pe", "earthing", "X", "Circuit de protection d'armoire (PE)", "Panel protective circuit (PE)",
     "Raccordement au PE des masses de l'armoire, des portes et des appareils.",
     "PE connection of the panel's exposed parts, doors and equipment.",
     "Barre PE, tresses de masse", "IEC 60204-1 §8, IEC 61439-1", None),
    # ------------------------------------------------------------ motors
    ("dol_starter", "motors", "Q", "Démarrage direct", "Direct-on-line starter",
     "Départ moteur triphasé à pleine tension : protection, contacteur, relais thermique, commande marche / arrêt.",
     "Full-voltage three-phase motor feeder: protection, contactor, overload relay, start / stop control.",
     "Disjoncteur moteur, contacteur, relais thermique, moteur, boutons", "IEC 60947-4-1, IEC 60204-1", "dol_starter"),
    ("reversing_starter", "motors", "Q", "Inverseur de sens de marche", "Reversing starter",
     "Départ moteur deux sens par permutation de deux phases, verrouillages électrique et mécanique.",
     "Two-direction motor feeder by swapping two phases, electrical and mechanical interlocks.",
     "2 contacteurs verrouillés, relais thermique", "IEC 60947-4-1", "reversing_starter"),
    ("star_delta_starter", "motors", "Q", "Démarrage étoile-triangle", "Star-delta starter",
     "Démarrage sous tension réduite par couplage étoile puis triangle temporisé.",
     "Reduced-voltage start by star then timed delta connection.",
     "3 contacteurs, temporisation, relais thermique, moteur 6 bornes", "IEC 60947-4-1", "star_delta_starter"),
    ("soft_starter", "motors", "T", "Démarreur progressif", "Soft starter",
     "Démarrage / arrêt progressif par gradateur électronique, contacteur de bypass éventuel.",
     "Gradual start / stop by electronic soft starter, optional bypass contactor.",
     "Démarreur progressif, contacteur de ligne / bypass, protection", "IEC 60947-4-2", None),
    ("vfd_drive", "motors", "T", "Variateur de fréquence", "Variable-frequency drive",
     "Commande en vitesse variable d'un moteur asynchrone par variateur de fréquence.",
     "Variable-speed control of an induction motor by frequency drive.",
     "Disjoncteur, contacteur de ligne, variateur, filtre CEM, câble blindé", "IEC 61800-5-1, IEC 61800-3",
     "vfd_drive"),
    ("two_speed_motor", "motors", "Q", "Moteur deux vitesses", "Two-speed motor",
     "Moteur à deux vitesses (Dahlander ou enroulements séparés) avec commande verrouillée.",
     "Two-speed motor (Dahlander or separate windings) with interlocked control.",
     "Contacteurs petite / grande vitesse, pont étoile, relais thermiques", "IEC 60947-4-1", "two_speed_dahlander"),
    ("single_phase_motor", "motors", "Q", "Moteur monophasé", "Single-phase motor",
     "Départ moteur monophasé avec contacteur et commande marche / arrêt.",
     "Single-phase motor feeder with contactor and start / stop control.",
     "Disjoncteur 1P+N, contacteur, moteur", "IEC 60947-4-1", "single_phase_motor"),
    ("motor_brake", "motors", "M", "Moteur frein", "Brake motor",
     "Commande d'un frein électromagnétique de moteur (alimentation et coupure côté AC ou DC).",
     "Control of a motor's electromagnetic brake (AC- or DC-side switching).",
     "Moteur frein, redresseur de frein, contacteur", "IEC 60204-1 §9.3", None),
    ("motor_thermistor", "motors", "B", "Protection moteur par sondes PTC", "PTC thermistor motor protection",
     "Surveillance de la température des enroulements par sondes CTP et relais de protection.",
     "Winding temperature monitoring by PTC thermistors and protection relay.",
     "Sondes CTP, relais thermistance", "IEC 60947-8", None),
    ("pump_level_control", "motors", "K", "Pompe commandée par niveaux", "Level-controlled pump",
     "Marche / arrêt automatique d'une pompe sur niveaux haut / bas, sélecteur Auto / 0 / Manu.",
     "Automatic pump start / stop on high / low levels, Auto / 0 / Manual selector.",
     "Départ moteur, flotteurs, sélecteur", "IEC 60204-1", "pump_level_control"),
    ("booster_pump", "motors", "K", "Surpresseur sur pressostat", "Pressure-switch booster pump",
     "Mise en marche d'une pompe de surpression sur seuil de pression, protection manque d'eau.",
     "Booster pump started on pressure threshold, dry-run protection.",
     "Départ moteur, pressostat, protection manque d'eau", "IEC 60204-1", None),
    ("conveyor_limit", "motors", "S", "Convoyeur avec fins de course", "Conveyor with limit switches",
     "Mouvement deux sens arrêté en fin de course dans chaque direction.",
     "Two-direction movement stopped by a limit switch in each direction.",
     "Inverseur, fins de course NF", "IEC 60204-1", None),
    # ------------------------------------------------------------ lighting
    ("lighting_circuit", "lighting", "E", "Circuit d'éclairage", "Lighting circuit",
     "Circuit d'éclairage commandé par interrupteur.", "Switch-controlled lighting circuit.",
     "Disjoncteur, interrupteur, luminaires", "IEC 60364-5-55, IEC 60364-7-715", "lighting"),
    ("lighting_impulse", "lighting", "K", "Éclairage par télérupteur", "Lighting by impulse relay",
     "Commande d'éclairage depuis plusieurs points par boutons poussoirs et télérupteur.",
     "Lighting controlled from several points by push buttons and impulse relay.",
     "Télérupteur, boutons poussoirs, luminaires", "IEC 60669-2-2", "lighting_impulse"),
    ("two_way_switching", "lighting", "S", "Va-et-vient", "Two-way switching",
     "Commande d'un éclairage depuis deux points par interrupteurs va-et-vient.",
     "Lighting controlled from two points with two-way switches.",
     "2 interrupteurs va-et-vient, luminaires", "IEC 60669-1", None),
    ("staircase_timer", "lighting", "K", "Minuterie d'éclairage", "Staircase lighting timer",
     "Allumage temporisé par boutons poussoirs (minuterie).", "Timed lighting by push buttons.",
     "Minuterie, boutons poussoirs", "IEC 60669-2-3", None),
    ("twilight_switch", "lighting", "K", "Interrupteur crépusculaire / horloge", "Twilight switch / time switch",
     "Commande d'éclairage extérieur selon la luminosité ou un programme horaire.",
     "Outdoor lighting control by light level or time program.",
     "Interrupteur crépusculaire, horloge, contacteur", "IEC 60669-2-1", None),
    ("presence_detection", "lighting", "B", "Éclairage sur détection de présence", "Presence-detection lighting",
     "Allumage automatique sur détection de présence / mouvement.", "Automatic switching on presence / movement detection.",
     "Détecteur de présence, luminaires", "IEC 60669-2-1", None),
    ("emergency_lighting", "lighting", "E", "Éclairage de sécurité", "Emergency lighting",
     "Éclairage d'évacuation et d'ambiance en cas de défaillance de l'éclairage normal.",
     "Escape and anti-panic lighting on failure of normal lighting.",
     "Blocs autonomes ou source centrale, télécommande", "IEC 60364-5-56, IEC 60598-2-22, EN 1838", None),
    ("dali_dimming", "lighting", "K", "Gradation d'éclairage (DALI / 1-10 V)", "Dimmable lighting (DALI / 1-10 V)",
     "Variation et pilotage des luminaires par bus DALI ou signal 1-10 V.",
     "Luminaire dimming and control by DALI bus or 1-10 V signal.",
     "Ballasts / drivers gradables, contrôleur DALI", "IEC 62386", None),
    # ------------------------------------------------------------ sockets / dedicated
    ("socket_circuit", "sockets", "X", "Circuit prises de courant", "Socket-outlet circuit",
     "Circuit de prises 2P+T protégé par différentiel 30 mA.", "2P+E socket circuit protected by a 30 mA RCD.",
     "Différentiel 30 mA, disjoncteur, prises", "IEC 60364-4-41, IEC 60364-5-55", "socket_circuit"),
    ("socket_3ph", "sockets", "X", "Prise triphasée", "Three-phase socket outlet",
     "Prise 3P+T ou 3P+N+T pour appareils triphasés.", "3P+E or 3P+N+E socket for three-phase equipment.",
     "Disjoncteur, différentiel, prise industrielle", "IEC 60309, IEC 60364-4-41", "socket_3ph"),
    ("cabinet_service_socket", "sockets", "X", "Prise de service en armoire", "Panel service socket",
     "Prise de maintenance dans l'armoire, alimentée en amont du sectionneur général si nécessaire.",
     "Maintenance socket inside the panel, supplied upstream of the main switch when required.",
     "Disjoncteur différentiel 1P+N, prise rail DIN", "IEC 60204-1 §5.3.5 / §15.1", None),
    ("dedicated_circuit", "sockets", "Q", "Circuit spécialisé (four, lave-linge, plaque…)", "Dedicated appliance circuit",
     "Circuit dédié à un appareil de forte puissance.", "Circuit dedicated to a high-power appliance.",
     "Disjoncteur, différentiel, boîte de connexion ou prise dédiée", "IEC 60364-5-52 / -55", None),
    ("ev_charging", "sockets", "Q", "Recharge de véhicule électrique", "Electric-vehicle charging",
     "Point de charge pour véhicule électrique avec protections dédiées.",
     "Electric-vehicle charging point with dedicated protection.",
     "Borne de recharge, disjoncteur, différentiel type A-EV / B", "IEC 61851, IEC 60364-7-722", None),
    # ------------------------------------------------------------ hvac
    ("heating_thermostat", "hvac", "E", "Chauffage régulé par thermostat", "Thermostat-controlled heating",
     "Résistances chauffantes commandées par contacteur et thermostat.",
     "Heaters switched by contactor under thermostat control.",
     "Disjoncteur, contacteur, thermostat, résistances", "IEC 60364-7-753", "heating_thermostat"),
    ("cabinet_fan", "hvac", "M", "Ventilation d'armoire", "Panel ventilation",
     "Ventilateur d'armoire commandé par thermostat.", "Thermostat-controlled panel fan.",
     "Thermostat, ventilateur, filtre", "IEC 61439-1 (échauffement)", "cabinet_fan"),
    ("anti_condensation", "hvac", "E", "Résistance anti-condensation", "Anti-condensation heater",
     "Chauffage d'armoire ou de moteur à l'arrêt contre la condensation, sur hygrostat / thermostat.",
     "Panel or motor standstill heating against condensation, on hygrostat / thermostat.",
     "Résistance, hygrostat / thermostat NF", "IEC 61439-1", None),
    ("water_heater", "hvac", "E", "Chauffe-eau (heures creuses)", "Water heater (off-peak)",
     "Alimentation d'un chauffe-eau avec contacteur jour / nuit.", "Water-heater supply with day / night contactor.",
     "Contacteur heures creuses, disjoncteur, chauffe-eau", "IEC 60364", None),
    ("trace_heating", "hvac", "E", "Traçage électrique hors gel", "Frost-protection trace heating",
     "Câbles chauffants de protection hors gel des canalisations, régulés par thermostat.",
     "Heating cables protecting pipes against frost, thermostat-controlled.",
     "Câble chauffant, thermostat, différentiel 30 mA", "IEC 62395, IEC 60364-7-753", None),
    ("hvac_unit_feeder", "hvac", "Q", "Alimentation groupe CVC / pompe à chaleur", "HVAC unit / heat pump feeder",
     "Départ d'alimentation d'un groupe de climatisation ou d'une pompe à chaleur.",
     "Supply feeder of an air-conditioning unit or heat pump.",
     "Disjoncteur, interrupteur de proximité, câble", "IEC 60364-5-53, IEC 60335-2-40", "hvac_unit_feeder"),
    # ------------------------------------------------------------ safety
    ("emergency_stop", "safety", "S", "Arrêt d'urgence", "Emergency stop",
     "Arrêt de la machine en cas d'urgence par boutons coup de poing et relais / module de sécurité.",
     "Machine stop in an emergency by mushroom buttons and safety relay / module.",
     "Boutons AU, module de sécurité, contacteurs redondants", "IEC 60204-1 §10.7, ISO 13850, ISO 13849-1",
     "emergency_stop"),
    ("emergency_switching_off", "safety", "Q", "Coupure d'urgence", "Emergency switching off",
     "Coupure de l'alimentation d'une installation ou d'une zone en cas de danger électrique.",
     "Switching off the supply of an installation or zone in case of electrical hazard.",
     "Coup de poing, bobine à manque / à émission, appareil de coupure", "IEC 60364-5-53 §536, IEC 60204-1 §10.7", None),
    ("safety_door", "safety", "B", "Interverrouillage de protecteur (porte)", "Guard interlocking (door)",
     "Arrêt / interdiction de démarrage à l'ouverture d'un protecteur mobile.",
     "Stop / start prevention when a movable guard is opened.",
     "Interrupteur de sécurité à clé / sans contact, module de sécurité", "ISO 14119, ISO 13849-1", None),
    ("light_curtain", "safety", "B", "Barrière immatérielle", "Safety light curtain",
     "Détection d'intrusion dans une zone dangereuse par barrière optoélectronique.",
     "Intrusion detection in a hazardous zone by optoelectronic light curtain.",
     "Barrière immatérielle, module de sécurité, muting éventuel", "IEC 61496, ISO 13855", None),
    ("two_hand_control", "safety", "S", "Commande bimanuelle", "Two-hand control",
     "Commande exigeant l'action simultanée des deux mains.", "Control requiring simultaneous action of both hands.",
     "2 boutons, module bimanuel", "ISO 13851", None),
    ("safe_torque_off", "safety", "T", "Suppression sûre du couple (STO)", "Safe torque off (STO)",
     "Coupure sûre du couple moteur par la fonction de sécurité du variateur.",
     "Safe removal of motor torque by the drive's safety function.",
     "Variateur avec entrée STO, module de sécurité", "IEC 61800-5-2, ISO 13849-1", None),
    ("fire_safety_interface", "safety", "K", "Asservissement incendie", "Fire-alarm interface",
     "Arrêt ou maintien d'équipements sur ordre du système de sécurité incendie.",
     "Stopping or keeping equipment running on order of the fire-safety system.",
     "Relais d'interface, contacts SSI, circuits résistants au feu", "IEC 60364-5-56, réglementation locale", None),
    # ------------------------------------------------------------ control / signalling
    ("control_transformer", "control", "T", "Transformateur de commande", "Control transformer",
     "Alimentation des circuits de commande par transformateur à enroulements séparés.",
     "Control-circuit supply through a separate-winding transformer.",
     "Fusibles, transformateur, borne reliée au PE", "IEC 60204-1 §9.1, IEC 61558", "control_transformer"),
    ("psu_24vdc", "control", "T", "Alimentation 24 VDC", "24 VDC power supply",
     "Alimentation continue 24 V des circuits de commande et de l'automatisme.",
     "24 V DC supply of control and automation circuits.",
     "Disjoncteur, alimentation à découpage, fusible / disjoncteurs électroniques", "IEC 61204, IEC 60204-1",
     "psu_24vdc"),
    ("fault_alarm", "control", "P", "Signalisation de défaut", "Fault signalling",
     "Report d'un défaut par voyant et avertisseur sonore, avec acquittement.",
     "Fault reporting by lamp and horn, with acknowledgement.",
     "Relais, voyant, avertisseur, bouton d'acquittement", "IEC 60204-1 §10.3, IEC 60073", "fault_alarm"),
    ("auto_manual_selector", "control", "S", "Sélecteur Auto / 0 / Manu", "Auto / 0 / Manual selector",
     "Choix du mode de fonctionnement d'un équipement.", "Selection of an equipment's operating mode.",
     "Commutateur 3 positions, voyants de mode", "IEC 60204-1 §9.2.3", None),
    ("lamp_test", "control", "S", "Test des voyants", "Lamp test",
     "Allumage simultané des voyants pour vérification.", "Simultaneous lamp lighting for checking.",
     "Bouton test, diodes / relais", "IEC 60204-1", None),
    ("stack_light", "control", "P", "Colonne lumineuse", "Stack light",
     "Signalisation d'état machine par colonne lumineuse et sonore.", "Machine status signalling by stack light and buzzer.",
     "Colonne lumineuse, sorties automate", "IEC 60073, IEC 60204-1 §10.3", None),
    ("hour_counter", "control", "P", "Compteur horaire", "Hour counter",
     "Comptage du temps de fonctionnement d'un équipement.", "Running-time counting of equipment.",
     "Compteur horaire", "—", None),
    # ------------------------------------------------------------ automation
    ("plc_inputs", "automation", "K", "Entrées TOR automate", "PLC digital inputs",
     "Acquisition de signaux tout-ou-rien (boutons, capteurs) par carte d'entrées.",
     "Acquisition of on/off signals (buttons, sensors) by input card.",
     "Carte d'entrées, capteurs, bornier", "IEC 61131-2", "plc_inputs"),
    ("plc_outputs", "automation", "K", "Sorties TOR automate", "PLC digital outputs",
     "Commande de charges (relais, voyants, vannes) par carte de sorties.",
     "Load control (relays, lamps, valves) by output card.",
     "Carte de sorties, relais d'interface, bornier", "IEC 61131-2", "plc_outputs"),
    ("analog_input", "automation", "B", "Entrée analogique 4-20 mA", "4-20 mA analog input",
     "Mesure d'une grandeur (pression, niveau, débit) par capteur 4-20 mA.",
     "Measurement of a quantity (pressure, level, flow) by a 4-20 mA transmitter.",
     "Capteur 2 / 3 / 4 fils, carte analogique, câble blindé", "IEC 61131-2, IEC 60381-1", None),
    ("temperature_measurement", "automation", "B", "Mesure de température (Pt100 / thermocouple)",
     "Temperature measurement (Pt100 / thermocouple)",
     "Mesure de température par sonde Pt100 ou thermocouple et convertisseur.",
     "Temperature measurement by Pt100 or thermocouple and converter.",
     "Sonde, convertisseur / carte, câble blindé", "IEC 60751, IEC 60584", None),
    ("solenoid_valve", "automation", "Q", "Électrovanne", "Solenoid valve",
     "Commande de vannes à bobine (24 VDC ou 230 VAC).", "Control of coil-operated valves (24 VDC or 230 VAC).",
     "Électrovanne, interrupteur ou sortie automate, protection", "IEC 60204-1", "solenoid_valve"),
    ("fieldbus_network", "automation", "W", "Réseau de terrain (Profinet / Modbus / EtherNet/IP)",
     "Fieldbus network (Profinet / Modbus / EtherNet/IP)",
     "Liaison de communication entre automate, variateurs, E/S déportées et IHM.",
     "Communication link between PLC, drives, remote I/O and HMI.",
     "Switch, câbles blindés, terminaisons", "IEC 61158, IEC 61784", None),
    ("remote_io", "automation", "K", "Entrées / sorties déportées", "Remote I/O",
     "Station d'E/S déportée sur réseau de terrain.", "Remote I/O station on a fieldbus.",
     "Coupleur réseau, cartes d'E/S, alimentation 24 V", "IEC 61131-2", None),
    ("hmi", "automation", "P", "Interface homme-machine (IHM)", "Human-machine interface (HMI)",
     "Pupitre ou écran de conduite et de diagnostic.", "Operator panel or screen for operation and diagnostics.",
     "Écran tactile, alimentation 24 V, réseau", "IEC 60204-1 §10", None),
    ("energy_meter_comm", "automation", "P", "Comptage communicant", "Communicating energy meter",
     "Mesure des énergies et puissances avec remontée sur réseau.", "Energy and power measurement reported over a network.",
     "Centrale de mesure, transformateurs de courant, Modbus", "IEC 62053, IEC 61557-12", None),
    # ------------------------------------------------------------ backup
    ("ups", "backup", "G", "Alimentation sans interruption (onduleur)", "Uninterruptible power supply (UPS)",
     "Maintien de l'alimentation des charges sensibles en cas de coupure réseau.",
     "Keeping sensitive loads supplied during a mains failure.",
     "Onduleur, batteries, by-pass de maintenance", "IEC 62040", "ups"),
    ("dc_ups_24v", "backup", "G", "Alimentation 24 VDC secourue", "Backed-up 24 VDC supply",
     "Alimentation 24 V avec module batterie / supercondensateurs pour l'automatisme.",
     "24 V supply with battery / supercapacitor module for automation.",
     "Alimentation, module de secours, batterie", "IEC 61204", None),
    ("generator_ats", "backup", "Q", "Groupe électrogène et inverseur de sources", "Generator set and transfer switch",
     "Basculement automatique réseau / groupe électrogène.", "Automatic mains / generator changeover.",
     "Groupe électrogène, inverseur de sources motorisé, automate de couplage", "IEC 60947-6-1, IEC 60364-5-55", "generator_ats"),
    # ------------------------------------------------------------ energy
    ("energy_metering", "energy", "P", "Comptage d'énergie", "Energy metering",
     "Comptage de l'énergie consommée par départ ou par usage.", "Energy metering per feeder or per use.",
     "Compteur, transformateurs de courant", "IEC 62053", None),
    ("power_factor_correction", "energy", "C", "Compensation d'énergie réactive", "Power-factor correction",
     "Relèvement du facteur de puissance par batterie de condensateurs.",
     "Power-factor improvement by capacitor bank.",
     "Batterie de condensateurs, régulateur varmétrique, protection", "IEC 60831, IEC 61921", None),
    ("load_shedding", "energy", "K", "Délestage", "Load shedding",
     "Coupure temporaire de charges non prioritaires pour limiter la puissance appelée.",
     "Temporary disconnection of non-priority loads to limit demand.",
     "Délesteur, contacteurs", "IEC 60364-8-1", None),
    ("pv_installation", "energy", "G", "Installation photovoltaïque", "Photovoltaic installation",
     "Production photovoltaïque raccordée : générateur PV, onduleur, protections AC / DC.",
     "Grid-connected PV production: PV array, inverter, AC / DC protection.",
     "Modules, boîte de jonction, onduleur, parafoudres, sectionneurs", "IEC 60364-7-712, IEC 62548", None),
    ("battery_storage", "energy", "G", "Stockage par batteries", "Battery energy storage",
     "Stockage d'énergie électrique et restitution via convertisseur.",
     "Electrical energy storage and release through a converter.",
     "Batteries, convertisseur bidirectionnel, protections DC", "IEC 62933, IEC 62619", None),
]

# ------------------------------------------------------------ deducible from the digital twin
# A twin knows the locations and the large visible equipment, not the content of the boards.
TWIN_LEVELS = ("yes", "partial", "no")
_TN = {  # reason id -> (fr, en)
    "equipment": ("Équipement visible dans la maquette 3D : l'objet suffit à savoir que la fonction existe "
                  "(puissance et calibre restent à préciser).",
                  "Equipment visible in the 3D model: the object is enough to know the function exists "
                  "(power and rating still to be given)."),
    "terminal": ("Terminaux visibles (luminaires, prises, bornes) : la fonction existe, son regroupement en circuits "
                 "reste à préciser.",
                 "Visible terminals (luminaires, sockets, chargers): the function exists, its grouping into circuits "
                 "is still to be given."),
    "motor": ("On voit la charge (pompe, ventilateur, convoyeur), pas son mode de démarrage ni sa commande.",
              "The load is visible (pump, fan, conveyor), not its starting method nor its control."),
    "lighting_ctl": ("On voit les luminaires, pas leur mode de commande.",
                     "The luminaires are visible, not the way they are controlled."),
    "heating_ctl": ("On voit l'émetteur ou le traçage, pas sa régulation.",
                    "The heater or the tracing is visible, not its control."),
    "board": ("On voit le tableau ou la source, pas son arrivée, ses départs ni son inverseur : c'est le contenu "
              "du tableau.",
              "The board or the source is visible, not its incomer, its feeders nor its transfer switch: that is "
              "the content of the board."),
    "machine": ("Visible seulement si la maquette de la machine est détaillée.",
                "Visible only when the model of the machine is detailed."),
    "content": ("Contenu d'un tableau ou circuit invisible dans un jumeau : à tirer d'un schéma existant, d'une liste "
                "importée, du CCTP ou d'une déclaration.",
                "Content of a board or circuit invisible in a twin: to be taken from an existing schematic, an "
                "imported list, the specification or a declaration."),
    "document": ("Document (schéma unifilaire), pas une fonction de l'installation.",
                 "A document (single-line diagram), not a function of the installation."),
}
_TWIN_GROUPS = {
    ("yes", "equipment"): "lv_transformer ups pv_installation battery_storage hvac_unit_feeder water_heater "
                          "ev_charging power_factor_correction",
    ("yes", "terminal"): "lighting_circuit emergency_lighting socket_circuit socket_3ph",
    ("partial", "motor"): "dol_starter reversing_starter star_delta_starter soft_starter vfd_drive two_speed_motor "
                          "single_phase_motor pump_level_control booster_pump conveyor_limit",
    ("partial", "lighting_ctl"): "lighting_impulse two_way_switching staircase_timer twilight_switch "
                                 "presence_detection dali_dimming",
    ("partial", "heating_ctl"): "heating_thermostat trace_heating",
    ("partial", "board"): "main_incomer subboard_feeder generator_ats",
    ("partial", "machine"): "emergency_stop safety_door light_curtain two_hand_control solenoid_valve",
    ("no", "content"): "main_switch busbar_distribution feeder_breaker fuse_feeder rcd_protection surge_protection "
                       "insulation_monitoring arc_fault_detection earth_fault_relay main_earthing_terminal "
                       "equipotential_bonding cabinet_pe motor_brake motor_thermistor emergency_switching_off "
                       "safe_torque_off fire_safety_interface control_transformer psu_24vdc fault_alarm "
                       "auto_manual_selector lamp_test stack_light hour_counter plc_inputs plc_outputs analog_input "
                       "temperature_measurement fieldbus_network remote_io hmi energy_meter_comm dc_ups_24v "
                       "energy_metering load_shedding cabinet_fan anti_condensation cabinet_service_socket "
                       "dedicated_circuit",
    ("no", "document"): "distribution_diagram",
}
TWIN = {fid: (lvl, why) for (lvl, why), ids in _TWIN_GROUPS.items() for fid in ids.split()}


def _twin(fid: str) -> dict:
    lvl, why = TWIN[fid]
    return {"twin": lvl, "twin_note": _TN[why][0], "twin_note_en": _TN[why][1]}


FUNCTIONS = [
    {"id": f"ref.{fid}", "kind": "reference", "family": fam, "iec_class": cls, "name": nfr, "name_en": nen,
     "description": dfr, "description_en": den, "components": comp, "standards": std, "recipe": rec, **_twin(fid)}
    for fid, fam, cls, nfr, nen, dfr, den, comp, std, rec in _F
]


def families() -> list:
    return [{"id": i, "name": fr, "name_en": en} for i, fr, en in FAMILIES]


def get(function_id: str):
    return next((f for f in FUNCTIONS if f["id"] == function_id), None)
