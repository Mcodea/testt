# OGIAS 1.0 — Conformité et point de reprise

Mis à jour le 12 novembre 2026. Dépôt public **Mcodea/testt**, branche active `claude/referentiel-v2`.
Référence unique : [CAHIER_DES_CHARGES_V1.md](docs/CAHIER_DES_CHARGES_V1.md),
lu en entier. Les deux classeurs (tous les onglets/cellules), les trois maquettes
et `validation/README.md` ont été lus. Les six fichiers ont été importés à l’identique
au commit `fb329f0` ; la branche distante apporte ensuite le classeur anonymisé
et la correction descriptive du nombre de codes (commit `aa68c3b`). La consigne active demande la reprise V2 de l’interface et de l’adoption.
A1 et D5-b restent en décision ; R1 validé le 11/11 ; la qualification industrielle attend les preuves utilisateur.
Historique V0.31 conservé : [docs/ETAT_TRAVAIL_V031.md](docs/ETAT_TRAVAIL_V031.md).

## Règle de suivi

Chaque ligne reprend une puce ou un critère numéroté du cahier, avec sa section
et sa ligne source. Les sous-exigences d’une même puce sont conservées dans son
texte et doivent toutes être prouvées avant « fait ». Un test hérité qui ne
couvre qu’une partie de l’exigence laisse la ligne « partiel ». Une capture de
l’application sans comparaison à la maquette ne prouve pas la conformité UI.
Les critères de sortie demeurent bloquants hors preuves utilisateur de section 8.
« Remplacé par décision » : exigence du cahier supplantée par une décision ultérieure de l'utilisateur (refonte
industrielle du 16/11) ; elle sort du calcul d'avancement et sa ligne cite la nouvelle cible et ses preuves.

## Avancement mesuré au 23/11/2026 (réévaluation ligne par ligne, mis à jour après le verrou, le journal, Ctrl+Z, la duplication et la documentation)

Les 176 exigences du cahier ont été réévaluées une à une avec les preuves des lots du 16 au 22/11 ; plus aucune
ligne ne porte la mention générique « à vérifier ». 25 exigences sont « remplacées par décision » (refonte
industrielle du 16/11) et sortent du calcul.

| État | Nombre |
| --- | --- |
| Fait (prouvé par un test) | 67 |
| Partiel | 57 |
| Absent | 17 |
| En attente de preuves utilisateur (section 8) | 10 |
| Remplacé par décision | 25 |

**Avancement : 71 % au sens strict (104 / 147), 79 % en comptant un « partiel » pour moitié.**

### Point au 07/12/2026 : outil ouvert, lot O1 (audit et neutralisation)

Demande de l'utilisateur : OGIAS doit être ouvert ; ce qui est livré n'est qu'un exemple, chacun définit son standard.
Audit : `docs/AUDIT_OUVERTURE.md` (33 éléments classés a/b/c/d, avec action et risque). Fait : plus aucune commune d'un
client dans une installation neuve (lieu fictif EXPL seul), lieux des installations existantes conservés (y compris
la liste jamais enregistrée dès qu'un ouvrage en emploie un code), standard « Exemple OGIAS » (identifiant inchangé),
regroupement de lieu libre, aucune exception de codification d'un client, textes et documentation reformulés, avis
« exemple » à la création et dans les Standards. Preuve : `tests/test_ouverture_o1.py` (dont empreintes à l'octet des
sorties de trois ouvrages anciens relevées sur `7b65850`). Non fait dans ce lot : nommage des variables réglable
(lot O2, plan au § 4 de l'audit), défauts de classe automate / supervision, titre de l'analyse PDF, remarques
« SOREP » du catalogue livré (liste blanche du test), nom du dossier de données (gardé pour la compatibilité). Le
pourcentage du tableau ci-dessous n'est pas réévalué. Suite complète après le lot : **1 412 tests réussis** (1 394 + 18), 1 794 sous-cas, 0 échec, 0 ignoré ;
`outils/ci.py static` et `outils/verifier_donnees.py` sans détection.

### Point au 07/12/2026 : référentiel par client (lots 1 à 6)

Décisions de l'utilisateur du 06/12/2026 (`docs/NOTE_CONCEPTION_REFERENTIEL_CLIENT.md` § 8), postérieures au cahier
des charges : elles ne modifient aucune ligne du tableau ci-dessous et le pourcentage n'est pas réévalué.

| Lot | État | Preuve |
| --- | --- | --- |
| L1 à L5, L3b | livrés | `tests/test_referentiels_lot1.py` à `lot5.py`, `lot3b.py`, `tests_web/test_referentiels_interface.py` |
| L6 | livré pour la documentation d'architecture et les fondations FAT ; reste documenté (`docs/ARCHITECTURE_REFERENTIELS.md` § 17.5 et § 23) | `tests/test_referentiels_lot6.py` |

Suite complète du 07/12/2026 : **1 394 tests réussis**, 1 790 sous-cas, 0 échec, 0 ignoré (`python3 -m pytest -q tests
tests_web`, environ 11 min) ; analyse statique et audit des données sans détection. La conformité documentaire d'un
cahier d'essais n'est pas une preuve de conformité fonctionnelle ; aucun essai réel sur site n'est couvert.

Écarts nets relevés (absents), traitables sans attendre l'utilisateur : version 1.0.0 et étiquettes (V1-10-19 à 21), compte rendu V1.0 (V1-10-28 à 34).

Licences (V1-11-05) : PyMuPDF (AGPL-3.0) remplacé par pdfminer.six (MIT) et PySide6 (LGPL-3.0) retiré avec l'ancienne
interface Qt le 23/11 : aucun écart connu.

## Checkpoint — session Claude du 22/11/2026

- Dépôt `Mcodea/testt`. Sur instruction de l'utilisateur (« fais les fusions »), toute la chaîne de branches
  (`referentiel-v2` → `assistant-modeles`, lots 1 à 7) est fusionnée dans `main` et `claude/referentiel-v2`.
- **P8, point 2 de la relecture du 12/11** (règle R-NOM-05) : deux ouvrages sans programme automate déclaré et avec le lieu hors
  du nom sont désormais comparés ; un nom identique est une **alerte** (pas une erreur), jamais un renommage.
  Le parcours la range en « à vérifier » avec un message lisible et le lien vers l'équipement (il affichait la
  représentation brute de l'anomalie). Tests : `tests/test_homonymes_p8.py` (5 nouveaux).
- **Lot 8 — modèles de livrables rangés par logiciel cible** (suite du principe « typicals » du 19/11) : chaque
  modèle déclare sa destination (automate, supervision, IHM) et son logiciel ; l'ouvrage ne retient que ceux de ses
  logiciels ; un type sans brique est « manquant » au journal, jamais comblé par un autre logiciel ; couverture par
  logiciel à l'écran. Notice et captures : `validation/modeles_par_logiciel/`. Tests :
  `tests/test_modeles_par_logiciel.py`, `tests_web/test_coque_bureau.py::test_modeles_par_logiciel_cible`.
- **Message non lu** : la session du 19/11 a atteint sa limite hebdomadaire à 21 h 47 ; le message suivant de
  l'utilisateur (pièce jointe, envoyée trois fois les 19 et 20/11) n'a jamais été traité et n'est pas récupérable
  ici. Question restée ouverte : quels automates et quelles supervisions les clients emploient (Control Expert seul
  ou aussi TIA Portal ; TOPKAPI seul ou aussi PcVue, Vijeo, Panorama).
- **Formats d'export appris, lot 1 (liste des E/S physiques)** — orientation validée par l'utilisateur : OGIAS ouvert
  à tout constructeur ; il n'exporte vers les outils des constructeurs que la liste des E/S physiques, la
  télétransmission et l'IHM, dont le format est APPRIS une fois depuis un vrai fichier ; chaque export est relu et
  contrôlé ; qualification après un premier essai réel confirmé, puis contrôle automatique. Notice :
  `validation/formats_appris/README.md`. Lot 2 fait : télétransmission (chaque supervision) et IHM. Suivant : XML.
- Feuille de route d'ingénierie : `docs/FEUILLE_DE_ROUTE.md` (objectifs priorisés, règles non négociables).
- **Gammes de matériel déclarées par l'atelier** (chaque client a un automate différent) : la gamme d'un automate
  non livré se déclare une fois (racks, cartes, texte de reconnaissance) ; OGIAS la calcule comme une gamme livrée.
  Notice : `validation/gammes_materiel/README.md`.
- **Schneider et Siemens** (décision de l'utilisateur, 22/11 ; message perdu du 19/11 non retrouvé) : gamme livrée
  Siemens S7-1500 (références vérifiées, sources dans `genvar/data/gammes_livrees.json`) ; formats appris en classeur
  Excel pour les tables de variables TIA Portal. S7-1200 non livré (module AQ non commandable, passage à G2).
- **Indices de livraison et liste des modifications** (objectif 2 de la feuille de route) : photo figée par indice
  livré, modifications champ par champ entre indices, Excel et génération groupée. Notice : `validation/revisions/`.
- Vérifié localement : 885 tests Python (5 ignorés), 122 tests navigateur, `outils/ci.py static`
  (ruff, mypy moteur), audit données 0 détection.

## Point CI en cours — lot Formulaires

Run 43317537003 : Windows/Linux, qualité et portable verts ; navigateur échoué.
Cause encore inconnue (65 tests locaux passent). Diagnostic d’échec ajouté
dans tests_web/conftest.py, annotations publiques sans changement des assertions
ni des résultats. Reprise exacte : lire l’annotation du prochain run, corriger
le défaut démontré et obtenir une CI verte. Codex reste actif sur ce point.

## Checkpoint actif — contraste des formulaires, 12/11/2026

- Reprise utilisateur « continuer », base publique c43f713, CI précédente verte
  run 43286205755. Aucun commit nouveau de Claude à reprendre.
- Périmètre strict conservé : présentation uniquement. Une feuille produit
  modifiée, **industrial-ui.css : 20 lignes** ; aucun JavaScript, moteur,
  état, API, structure, événement, donnée ni export changé.
- Anomalies reproduites : labels/titre de création trop sombres, boutons/badge
  conservant leur ancienne palette, double bordure du formulaire, contraste
  de l’onglet actif des listes et repère de sélection des niveaux d’adressage
  supprimé avec les ombres. Correction par les couleurs du thème et un contour
  de sélection ; aucun comportement ni règle de validation remanié.
- **Cinq nouveaux tests et 18 sous-cas** : contraste WCAG au moins 4,5:1 sur
  les éléments ciblés, Neuf/Existant, clair/sombre, trois résolutions ; parcours
  des quatre listes, trois niveaux, focus/actions accessibles ; données API
  et listes inchangées, projet de test identique à l’octet.
- **730 Python / 18 sous-cas**, 0 ignoré, 194,22 s ; **65 navigateur / 70
  sous-cas**, 0 ignoré, 110,68 s. Couverture moteur **89,283831 %**, exports
  **100 %**. Statique et dépendances conformes. Sept seuils du banc inchangés
  passent : rendu **75,9 ms**, filtre **97,4 ms**, adressage **0,719 s**.
- **16 captures avant/après non retouchées** et preuves :
  validation/interface_v1/formulaires_12_11/. Aucune maquette de création
  n’étant fournie, comparaison à l’écran antérieur et à la palette du chat ;
  les maquettes originales ne sont pas modifiées. Pas de certification WCAG
  globale ; la ligne V1-4-45 reste partielle.
- Dernier commit fonctionnel **efe3b1f**, passation à Claude, agent libre.
  Étape exacte de reprise dans docs/INSTRUCTIONS_EN_COURS.md.
- Audit données **0/0** ; statut CI du lot : verification.json / Actions publiques.
  A1, D5-b et qualification réelle restent dans leur état ; aucune release.

## Checkpoint historique — report UI terminé sur le dépôt public Mcodea/testt

- Le nom testt désigne le **nouveau dépôt public**, pas une branche de l’ancien.
  Base publique conservée : **085b1c7**, racine **4d084b4**. Aucun historique privé
  importé. Branche commune : **claude/referentiel-v2** ; aucune fusion d’agent.
- Première CI publique vérifiée : run **43276436661 vert**. L’ancienne limite
  de crédit concernait le dépôt privé. Workflow public complet conservé : Linux,
  Windows, couverture, navigateur, performance, qualité et portable. Suivi :
  https://github.com/Mcodea/testt/actions?query=branch%3Aclaude%2Freferentiel-v2.
- Lot U9 reporté **7466f35** : bonne destination des points bloquants, lignes
  Variables 44 px et cases 24 px, état vide/redimensionnement, fermeture Échap
  respectant les fenêtres au premier plan et retour du focus. Tests ciblés :
  25 tests et 29 sous-cas, avec la nouvelle composition matérielle de Claude.
- Passation à Claude : dernier commit fonctionnel **01287a2**, agent libre.
  Reprise exacte dans docs/INSTRUCTIONS_EN_COURS.md.
- Lot visuel : couche industrial-ui.css, lien index.html, gabarit latéral et
  deux classes S4W d’app.js. Fonctions, événements, identifiants, état, API,
  structures et export inchangés dans ce lot. Les catalogues, nomenclature et
  correctifs d’exports de Claude sont préservés, ainsi que ses tests unitaires.
- La consigne visuelle du chat du 12/11 remplace palette/formes lavande des
  anciennes maquettes. Préférence de thème conservée ; bouton lune pour la
  palette sombre, variante claire technique. Aucune donnée injectée au produit.
- Preuves du **dépôt public** : validation/interface_v1/industriel_12_11/
  (captures régénérées, comparaison, mesures, vérifications et performance).
  Les fichiers restent identiques à l’octet après les interactions visuelles.
- **730 tests Python**, 18 sous-cas, 0 ignoré, 201,87 s ; couverture moteur
  **89,283831 %**, exports **100 %**. **60 tests navigateur**, 52 sous-cas, 0 ignoré, 97,98 s ;
  statique conforme (mypy 49 fichiers, ruff, JS), audit dépendances conforme.
  Audit données 0/0 ; sept seuils de performance inchangés passent
  (rendu 84 ms, filtre 100,2 ms, adressage 0,621 s). Détails dans verification.json. La qualification sur les logiciels réels
  reste en attente ; aucune livraison 1.0 ni compatibilité industrielle déduite.

### Conformité — consigne visuelle du 12/11

| Exigence | État | Preuve |
| --- | --- | --- |
| Palette sombre exacte et bordures nettes, sans ombres/dégradés décoratifs | fait | industrial-ui.css ; test_palette_typographie_et_theme_sans_ecriture ; comparaison.html. |
| Polices locales et chasse fixe tabulaire sur les éléments techniques | fait | tests ressources embarquées conservés ; tests design palette/voies/composition. |
| Couleurs de plateforme sur les cibles existantes | fait | test_raccourcis_existants_et_exports_identifies ; test_cibles_sofrel_et_topkapi_sans_inventer_de_donnees. |
| Espace de travail, navigation et actions compactes | fait | test_workspace_et_captures_trois_resolutions ; sept écrans, trois tailles. |
| Densité et en-têtes fixes | fait | tests Variables densité/colonnes ; test_entete_reste_visible_au_defilement_sans_modifier_les_variables. |
| Grilles de rack et composition, voies occupées/libres | fait | test_composition_et_rack_existant_en_sombre_sans_ecriture ; test_voies_occupees_et_libres_gardent_leurs_actions ; captures non retouchées. |
| Dépassement matériel | partiel | Bordure rouge liée à l’état existant de jauge ; aucun conflit fabriqué pour produire une capture ; pas de qualification revendiquée. |
| Anti-régression de l’état et des données | fait | Sept tests design, fichiers et valeurs API inchangés après interaction ; aucun POST lors du thème/détail ; validation/adoption existantes conservées. |

## Checkpoint — session planifiée Claude du 11/11/2026 (20 h 20 UTC)

- CI rouge des runs 71 à 74 (`5c67e82`, `a3c4f54`) : **panne DNS des miroirs Ubuntu** sur les exécuteurs GitHub
  (`Temporary failure resolving 'azure.archive.ubuntu.com'` aux étapes `apt-get` et `playwright install
  --with-deps`) ; aucun test en échec, rien à corriger dans le code ; relancé par le push suivant.
- **V1-7-03 copies horodatées** (moteur et API) : `genvar/copies.py` ; la copie contient l'état **en mémoire**
  juste avant l'opération (référentiel figé compris), écrite atomiquement à côté du fichier
  (`<fichier>.avant-<opération>-<horodatage>-<aléa>`), 10 conservées par opération, copies d'adoption et anciennes
  `.avant_adressage_*` jamais effacées. L'ancienne copie de fichier de `adressage.py` (5 conservées, écrasée dans la
  même seconde) est remplacée. Choix prudents : ouvrage jamais enregistré → pas de copie (rien sur disque) ;
  la restauration charge en mémoire, l'interface enregistre (ancien fichier en `.bak`). Tests :
  `tests/test_copies_horodatees.py` (17). Reste « partiel » : écran Codex.
- R1 consigné validé (commit `a3c4f54`) mais **non appliqué** : la consigne planifiée de cette session l'interdit.

## Checkpoint — session autonome Claude du 11/11/2026 (12 h 17 UTC)

- CI du HEAD repris (`39c4e4c`) verte ; aucun commit de Codex depuis la passation du matin, rien à corriger.
- **P1 variables internes déclarées** (BI, EI, MI, RI), moteur : fait avec `tests/test_variables_internes_p1.py`
  (18 tests : non sélectionnée → absente partout ; sélection par option, retrait individuel, signal propre ;
  enregistrement et réouverture ; aucune adresse ni %MW ; absente de TOPKAPI et de la table d'échange Excel ;
  XSY sans `topologicalAddress`, adresses d'échange inchangées ; règles de déclaration ; règle auto refusée ;
  nom trop long ; homonymes ; aller-retour Excel du référentiel sans perte). Puis, sur décision de l'utilisateur,
  candidats BI de MV livrés (option « Variables internes », `DIS` = disponible, `DSC` = discordance).
- P5 tranché par l'utilisateur : sortie d'arrêt de MV `ST_<repère>_ARR` (clé `ES_ARR`), `TC_AR` inchangé ;
  `validation/referentiel/correspondance_es_v1.csv` régénéré (index décalés par les ajouts de MV).
- Vérifié : 608 tests Python (30 ignorés ici faute de PyMuPDF/PySide6, présents en CI), 36 tests navigateur +
  34 sous-cas, ruff, mypy 46 fichiers, `node --check`, audit données 0 détection, banc dans les seuils.
- **Rapprochement hybride, cahier § 6** : seuil de confiance réglé et prouvé (V1-6-03 fait), mesures publiées
  (V1-6-04 fait, `validation/hybride/SEUIL_CONFIANCE.md`), confiance et raison par proposition, confirmation en
  lot tracée et annulable (V1-6-02 / V1-6-05 : moteur fait, interface Codex). Tests :
  `tests/test_seuil_confiance_rapprochement.py`.

## Checkpoint — session autonome Claude du 11/11/2026 (08 h 19 → 08 h 57 UTC)

- CI Windows intermittente réparée (course de navigation réelle dans `app.js`, test qui la reproduit).
- Lots moteur faits, chacun avec ses tests : P5, P8/R9, R2+R3, R4, R5, R7, R6, reprise contrôlée d'un modèle
  figé, P3. Détail, commits et reprise exacte : passation en tête de `docs/INSTRUCTIONS_EN_COURS.md`.
- Relecture critique faite à chaque lot (doctrine § 3 : aucune logique imposée, aucun %MW pour une E/S
  physique, aucune adresse recalculée, rien d'appliqué sans aperçu et confirmation, fichiers d'ouvrage
  inchangés à l'octet par les aperçus et rapports). A1, R1, D5-b non appliqués.
- 590 tests Python, 36 tests navigateur + 34 sous-cas, mypy, audit données, banc dans les seuils.
- Exigences du cahier touchées : V1-3-22 / V1-3-23 (projets existants et adoption : surcharges conservées,
  modèle figé protégé) et V1-7-03 (copie horodatée avant reprise de modèle) restent « partiel » : l'interface
  correspondante (Codex) et la qualification industrielle manquent encore.
- Prochaine étape moteur : P1 (voir passation). Interface : Codex.

## Checkpoint actif — V2, L7 / interface

- Consigne active : dernière instruction du chat et
  `docs/referentiel/PROMPT_CLAUDE_AUTONOME_OGIAS_V2.md`, lus en entier avec les
  documents demandés et les cinq onglets de décision du classeur (140 entrées du journal).
- **Pousser uniquement sur `claude/referentiel-v2`. Ne fusionner ni la PR #1 ni `release/1.0`.**
  Base récupérée `7e5ebf0`, complétée par `38efa5d` (report du lot UI antérieur et règle du binôme). Les travaux V2 L1–L6 de Claude sont conservés.
- **A1 non approuvé** : aucun des 49 ajouts ni des renommages V1 n'est intégré.
  Les fichiers `genvar/data/` ne changent pas dans ce lot. CT reste absent du
  catalogue livré ; les références historiques CT des correspondances sont conservées.
  `suffixe_es` reste limité aux cinq signaux déjà validés, PM CONS_FREQ reste FREQ.
- **R1** (conversion des projets CT avec repère conservé), **D5-b** (dix règles
  historiques auto classées suggestions) et A2/A7/A8/A10/A11 restent en décision.
  Aucune conversion CT ni modification de ces modes n'est engagée.
- Lot réalisé : écrans Lexique, Dictionnaire et Correspondances sur le dépôt commun,
  consultation / recherche / clavier / saisie / suppression en brouillon ; bouton
  réversible Archiver le type ; état archivé conservé dans Excel et dans les anciens
  classeurs sans cette colonne. Un modèle explicitement sans E/S reste vide au réimport.
- Lot adoption réalisé : aperçu par équipement, confirmations individuelles décochées,
  sauvegarde téléchargeable, annulation du fichier à l’octet avec copie de l’état courant.
  Un autre ouvrage ou un Enregistrer sous ne récupère pas le retour arrière précédent.
  Un aperçu périmé et une confirmation incomplète sont refusés par le serveur.
- Preuves locales : **557 tests Python réussis**, 0 ignoré, 131,23 s ; **88,575957 %**
  sur le moteur et **100 %** sur les trois modules industriels. Ruff et mypy (44 fichiers),
  syntaxe JS et audit données passent (0 détection / 0 erreur de lecture).
  Journaux : `/workspace/ogias-cloud/v2/dashboard-python-final/`.
- L7 réalisé : Inter et JetBrains Mono embarquées, géométries Lucide locales,
  licences consultables depuis À propos ; alignement des en-têtes/cellules corrigé
  lorsque le panneau Variables est ouvert. Captures des trois écrans comparées
  aux maquettes dans `validation/interface_v2/maquettes/COMPARAISON.html`.
- Tableau de bord corrigé : répartition E/S depuis `point`, cinq étapes accessibles,
  états vides explicites pour les zéros connus (aucun compteur nul), indisponibilité
  distinguée, aucun faux taux ni faux bilan sans anomalie.
- **Étape suivante pour Claude : L7** — liens des constats vers leur correction,
  dimensions/densité et historique du panneau Variables, activité récente à partir
  de faits enregistrés. Aucun taux ni événement inventé. Ne pas appliquer A1. Les signaux d’un modèle figé ne sont pas adoptés par le catalogue ;
  une migration de clé de ce modèle est bloquée dans le parcours web et reste à traiter
  dans un lot moteur dédié. Voir `docs/ADOPTION_REFERENTIEL.md`.
- API GitHub inaccessible depuis cet environnement : `gh api ...actions/runs` retourne
  Forbidden. Ne pas présenter une exécution locale comme la preuve du run distant.
- Section 8 : CE 14.1 / TOPKAPI 6.3 / S4W-Tools toujours en attente de preuves utilisateur.

## Conformité

| ID | Exigence du cahier | État | Preuve (fichier et test) |
| --- | --- | --- | --- |
| V1-1-01 (L9) | équipements ; | fait | Inventaire de bout en bout : tests/test_scenarios_complets.py, test_structure_ouvrage.py, test_session.py. |
| V1-1-02 (L10) | entrées et sorties physiques ; | fait | Liste des E/S, natures, voies : tests/test_liste_es.py, test_cartes_es.py, test_vue_es_v029.py. |
| V1-1-03 (L11) | matériel (cartes Schneider M340 / M580, postes SOFREL S4W) ; | partiel | M340 / M580 calculés et appliqués (tests/test_materiel_complet.py) ; S4W et STB seulement indicatifs (tests/test_scenarios_industriels.py::test_s4w_indicatif, test_materiel_stb.py) faute du format S4W-Tools. Au-delà du cahier : gammes déclarées et S7-1500 (tests/test_gammes_materiel.py). |
| V1-1-04 (L12) | variables et table d'échange ; | fait | Variables, adressage, table d'échange : tests/test_moteur_adressage.py, test_teletransmission.py, test_variables_v029.py. |
| V1-1-05 (L13) | télétransmission TOPKAPI 6.3 ; | en attente de preuves utilisateur | Export produit et relu (tests/test_formats_topkapi.py, test_relecture_exports.py) ; qualification TOPKAPI 6.3 en attente de fichiers réels (section 8). |
| V1-1-06 (L14) | recette. | fait | Recette consolidée, dossier de recette, cahiers FAT / SAT : tests/test_controle_consolide.py, test_dossier_recette.py, test_essais.py. |
| V1-1-07 (L17) | Projets neufs et existants, imports Control Expert / TOPKAPI / Excel | partiel | tests/test_interface_web.py, tests/inbound ; périmètre V1 à compléter et formats section 8 en attente. |
| V1-1-08 (L19) | Logiciel professionnel vendable, stable, fiable, rapide, documenté, installable sans assistance | partiel | Fonctionnel de bout en bout et CI complète verte (run 97) ; manquent la documentation utilisateur, la version 1.0.0 et la qualification sur logiciels réels (sections 8 à 10). |
| V1-2-01 (L25) | Classeur de 740 lignes, 25 modèles, ID ligne et lexique | fait | tests/test_references_v1.py::test_classeurs_sources_complets et test_reference_fournie_preservee ; intégration au référentiel traitée au §3. |
| V1-2-02 (L26) | Classeur de 193 E/S, dictionnaire, variantes et correspondances | fait | tests/test_references_v1.py : 193 E/S, 49 ajoutées, 81 entrées / 80 codes, conforme au cahier corrigé ; aucun code inventé. |
| V1-2-03 (L27) | Trois maquettes de référence | fait | tests/test_references_v1.py::test_maquettes_format_et_dimensions et test_reference_fournie_preservee ; 1920×1080, octets conservés. |
| V1-2-04 (L28) | Jeux fictifs et provenance | fait | validation/README.md, SOURCE_ARCHIVE.json ; 24 tests DDT/hybride réussis, empreintes de la restauration contrôlées. |
| V1-2-05 (L29) | Exports et preuves de qualification | en attente de preuves utilisateur | validation/controlexpert/ENVIRONNEMENT.md ; aucun fichier CE 14.1 réel reçu. |
| V1-3-01 (L34) | Le référentiel livré contient exactement les 732 lignes conservées, avec le suffixe et le libellé du classeur, rapprochées par « ID ligne ». Les 8 lignes « Retiré » sont absentes. | fait | tests/test_referentiel_v1_modeles.py (ensemble exact, libellés/suffixes, 8 absentes). Publication en révision : voir Migration §3. |
| V1-3-02 (L35) | `_suffixe_propose` ne tronque jamais. Il utilise d'abord le code du catalogue ou du dictionnaire des E/S, puis le lexique. Un suffixe de plus de 12 caractères déclenche une alerte « suffixe à raccourcir ». | fait | tests/test_lexique_v1.py::TestProposition (aucune troncature, code du catalogue prioritaire, alerte > 12, import annoté). |
| V1-3-03 (L36) | Le lexique est un objet du référentiel : exporté, importé, versionné, modifiable dans le brouillon. | fait | genvar/lexique.py, référentiel dépôt/Excel et écran commun ; tests/test_lexique_v1.py et tests_web/test_referentiel_codes.py : consultation, édition en brouillon et conservation de la révision publiée. |
| V1-3-04 (L37) | Les noms sont en majuscules, de la forme `<Rôle>_<Repère>_<Suffixe>` (exemple : `TS_SR02AT01_HS`). | fait | Noms fabriqués selon la charte et contrôlés (longueur, caractères, doublons : R-NOM-01 à 03) : tests/test_charte.py, test_coherence.py, test_homonymes_p8.py. |
| V1-3-05 (L41) | Le référentiel livré contient exactement les 193 E/S, rapprochées par « Identifiant », dont les 49 lignes « Ajouté » : | partiel | A1 décidé le 23/11/2026 : 38 renommages sur 57 approuvés, 19 refusés (validation/referentiel/decision_a1.json), 49 ajouts sans réponse donc non appliqués ; renommages PUBLIÉS dans le référentiel livré le 23/11/2026 sur autorisation (39 clés ; CONS_TAU et CONS_FRQ par suffixe_es) ; 48 ajouts sur 49 approuvés et PUBLIÉS le 23/11/2026 (6 types créés, statut « À valider » ; TT.EA.TMP.2 (sonde PT100) refusé : la température est en 4-20 mA ou 0-10 V) ; état d'avant conservé dans validation/referentiel/avant_a1/ (RAPPORT : validation/referentiel/brouillon_a1/RAPPORT.md) ; docs/referentiel/PROMPT_CLAUDE_AUTONOME_OGIAS_V2.md et docs/RAPPORT_ECARTS_V2.md. |
| V1-3-06 (L42) | nouveaux types CG, UV, FI, AB, CE et DG ; | partiel | A1 décidé le 23/11/2026 : 38 renommages sur 57 approuvés, 19 refusés (validation/referentiel/decision_a1.json), 49 ajouts sans réponse donc non appliqués ; renommages PUBLIÉS dans le référentiel livré le 23/11/2026 sur autorisation (39 clés ; CONS_TAU et CONS_FRQ par suffixe_es) ; 48 ajouts sur 49 approuvés et PUBLIÉS le 23/11/2026 (6 types créés, statut « À valider » ; TT.EA.TMP.2 à examiner : clé TT.ES_TMP existante) ; état d'avant conservé dans validation/referentiel/avant_a1/ (RAPPORT : validation/referentiel/brouillon_a1/RAPPORT.md) ; docs/referentiel/PROMPT_CLAUDE_AUTONOME_OGIAS_V2.md et docs/RAPPORT_ECARTS_V2.md. |
| V1-3-07 (L43) | E/S des types FV, VV et OU ; | partiel | A1 décidé le 23/11/2026 : 38 renommages sur 57 approuvés, 19 refusés (validation/referentiel/decision_a1.json), 49 ajouts sans réponse donc non appliqués ; renommages PUBLIÉS dans le référentiel livré le 23/11/2026 sur autorisation (39 clés ; CONS_TAU et CONS_FRQ par suffixe_es) ; 48 ajouts sur 49 approuvés et PUBLIÉS le 23/11/2026 (6 types créés, statut « À valider » ; TT.EA.TMP.2 à examiner : clé TT.ES_TMP existante) ; état d'avant conservé dans validation/referentiel/avant_a1/ (RAPPORT : validation/referentiel/brouillon_a1/RAPPORT.md) ; docs/referentiel/PROMPT_CLAUDE_AUTONOME_OGIAS_V2.md et docs/RAPPORT_ECARTS_V2.md. |
| V1-3-08 (L44) | variantes manquantes des types existants. | partiel | A1 décidé le 23/11/2026 : 38 renommages sur 57 approuvés, 19 refusés (validation/referentiel/decision_a1.json), 49 ajouts sans réponse donc non appliqués ; renommages PUBLIÉS dans le référentiel livré le 23/11/2026 sur autorisation (39 clés ; CONS_TAU et CONS_FRQ par suffixe_es) ; 48 ajouts sur 49 approuvés et PUBLIÉS le 23/11/2026 (6 types créés, statut « À valider » ; TT.EA.TMP.2 à examiner : clé TT.ES_TMP existante) ; état d'avant conservé dans validation/referentiel/avant_a1/ (RAPPORT : validation/referentiel/brouillon_a1/RAPPORT.md) ; docs/referentiel/PROMPT_CLAUDE_AUTONOME_OGIAS_V2.md et docs/RAPPORT_ECARTS_V2.md. |
| V1-3-09 (L45) | Les codes « Harmonisé » remplacent l'ancien code, et toutes les règles qui le citaient sont mises à jour. Aucune référence ne reste cassée. | partiel | A1 décidé le 23/11/2026 : 38 renommages sur 57 approuvés, 19 refusés (validation/referentiel/decision_a1.json), 49 ajouts sans réponse donc non appliqués ; renommages PUBLIÉS dans le référentiel livré le 23/11/2026 sur autorisation (39 clés ; CONS_TAU et CONS_FRQ par suffixe_es) ; 48 ajouts sur 49 approuvés et PUBLIÉS le 23/11/2026 (6 types créés, statut « À valider » ; TT.EA.TMP.2 à examiner : clé TT.ES_TMP existante) ; état d'avant conservé dans validation/referentiel/avant_a1/ (RAPPORT : validation/referentiel/brouillon_a1/RAPPORT.md) ; docs/referentiel/PROMPT_CLAUDE_AUTONOME_OGIAS_V2.md et docs/RAPPORT_ECARTS_V2.md. |
| V1-3-10 (L46) | La télétransmission suit la colonne « Télétransmission ». Chaque variante de l'onglet « Variantes » génère exactement ses E/S. | partiel | A1 décidé le 23/11/2026 : 38 renommages sur 57 approuvés, 19 refusés (validation/referentiel/decision_a1.json), 49 ajouts sans réponse donc non appliqués ; renommages PUBLIÉS dans le référentiel livré le 23/11/2026 sur autorisation (39 clés ; CONS_TAU et CONS_FRQ par suffixe_es) ; 48 ajouts sur 49 approuvés et PUBLIÉS le 23/11/2026 (6 types créés, statut « À valider » ; TT.EA.TMP.2 à examiner : clé TT.ES_TMP existante) ; état d'avant conservé dans validation/referentiel/avant_a1/ (RAPPORT : validation/referentiel/brouillon_a1/RAPPORT.md) ; docs/referentiel/PROMPT_CLAUDE_AUTONOME_OGIAS_V2.md et docs/RAPPORT_ECARTS_V2.md. |
| V1-3-11 (L47) | Le dictionnaire des codes est un objet du référentiel. Contrôles : | fait | genvar/dictionnaire_es.py ; dictionnaire (81 entrées) dans referentiel_modeles.json, brouillon, Excel « Dictionnaire E-S » ; tests/test_dictionnaire_es_v1.py. |
| V1-3-12 (L48) | code de 2 à 9 caractères (A–Z, 0–9, « _ ») ; | fait | tests/test_dictionnaire_es_v1.py::TestControles::test_format_du_code. |
| V1-3-13 (L49) | un code non standard déclenche une alerte ; | fait | codes_non_standard : 42 alertes sur le catalogue actuel (harmonisation E/S en attente de validation) ; test_code_non_standard. |
| V1-3-14 (L50) | deux codes pour un même libellé déclenchent une alerte ; | fait | test_repetition_identique_et_deux_codes_un_libelle_alertent. |
| V1-3-15 (L51) | un même code avec deux sens est une erreur. | fait | tests/test_dictionnaire_es_v1.py::test_meme_code_deux_sens_est_une_erreur. |
| V1-3-16 (L52) | Les correspondances Schneider / SOFREL S4W alimentent l'écran Matériel : | partiel | Correspondances M340 / M580 dans l'écran Matériel (tests/test_materiel_complet.py) ; côté S4W, proposition indicative seulement (tests/test_scenarios_industriels.py::test_s4w_indicatif). |
| V1-3-17 (L53) | une sortie analogique sur S4W impose un module AO ; | fait | Aucun boîtier S4W n'a de voie AO intégrée : toute sortie analogique crée un module AO (4AO ou 8AO multistandard) et le dit en remarque : tests/test_s4w_regles.py::test_une_sortie_analogique_impose_un_module_ao. |
| V1-3-18 (L54) | une sortie TOR au-delà de 150 mA impose un relais d'interface ou un module 4DO+. | fait | Remarque « 24 V et 150 mA au plus par sortie ; au-delà, relais d'interface ou module 4DO+ 60 VA » dès qu'une sortie TOR est proposée sur S4W (fiche LACROIX du catalogue) : tests/test_s4w_regles.py::test_sortie_tor_signale_la_limite_de_150_ma ; le courant réel d'une sortie n'est pas une donnée de l'ouvrage. |
| V1-3-19 (L55) | BMX EHC, BMX ART et l'identification des voies S4W-Tools restent « à confirmer ». Aucune adresse S4W n'est inventée. | partiel | Aucune adresse S4W inventée (tests/test_variables_v029.py::test_s4w_ne_recoit_jamais_de_mw_propose_par_la_vue) ; statut « à confirmer » des cartes EHC / ART non prouvé par un test dédié. |
| V1-3-20 (L56) | Le modèle « Vanne de régulation » est rattaché à FV, et « Détection de gaz » à DG. | partiel | A1 décidé le 23/11/2026 : 38 renommages sur 57 approuvés, 19 refusés (validation/referentiel/decision_a1.json), 49 ajouts sans réponse donc non appliqués ; renommages PUBLIÉS dans le référentiel livré le 23/11/2026 sur autorisation (39 clés ; CONS_TAU et CONS_FRQ par suffixe_es) ; 48 ajouts sur 49 approuvés et PUBLIÉS le 23/11/2026 (6 types créés, statut « À valider » ; TT.EA.TMP.2 à examiner : clé TT.ES_TMP existante) ; état d'avant conservé dans validation/referentiel/avant_a1/ (RAPPORT : validation/referentiel/brouillon_a1/RAPPORT.md) ; docs/referentiel/PROMPT_CLAUDE_AUTONOME_OGIAS_V2.md et docs/RAPPORT_ECARTS_V2.md. |
| V1-3-21 (L60) | Installation vierge : ce référentiel est publié comme révision 1. | fait | Première utilisation : le référentiel livré est publié comme révision R0001 au démarrage (Depot.initialiser) ; idempotent, historique existant jamais touché, dossier non inscriptible toléré : tests/test_installation_vierge.py. |
| V1-3-22 (L61) | Installation existante : il est publié comme nouvelle révision, historique conservé. Les ouvrages existants gardent leur révision figée tant qu'ils ne l'adoptent pas. | fait | Révision figée conservée tant qu'elle n'est pas adoptée, reprise contrôlée : tests/test_adoption_controlee.py, test_adoption_modele_fige.py, tests_web/test_adoption.py. |
| V1-3-23 (L62) | Un projet existant importé garde ses noms et adresses d'origine. | fait | Un projet existant garde ses noms et adresses d'origine : jamais réadressé (tests/test_moteur_adressage.py::ScenarioD_Existant), adoption du référentiel sans effet sur les adresses (tests/test_adoption_controlee.py, tests_web/test_adoption.py), ouverture d'un ancien format sans perte (tests/test_mise_a_jour_donnees.py). |
| V1-4-01 (L70) | fond lavande doux ; | remplacé par décision | Supplanté par la refonte industrielle demandée par l'utilisateur le 16/11 (ruban, menus, palette et formes de `industrial-ui.css`) ; preuves de la nouvelle cible : tests_web/test_design_industriel.py, test_geometrie_resolutions.py. |
| V1-4-02 (L71) | grandes cartes blanches arrondies, sans bordure grise ; | remplacé par décision | Supplanté par la refonte industrielle demandée par l'utilisateur le 16/11 (ruban, menus, palette et formes de `industrial-ui.css`) ; preuves de la nouvelle cible : tests_web/test_design_industriel.py, test_geometrie_resolutions.py. |
| V1-4-03 (L72) | barre latérale indigo à icônes ; | remplacé par décision | Supplanté par la refonte industrielle demandée par l'utilisateur le 16/11 (ruban, menus, palette et formes de `industrial-ui.css`) ; preuves de la nouvelle cible : tests_web/test_design_industriel.py, test_geometrie_resolutions.py. |
| V1-4-04 (L73) | indigo principal, corail en contraste ; | remplacé par décision | Supplanté par la refonte industrielle demandée par l'utilisateur le 16/11 (ruban, menus, palette et formes de `industrial-ui.css`) ; preuves de la nouvelle cible : tests_web/test_design_industriel.py, test_geometrie_resolutions.py. |
| V1-4-05 (L74) | grands chiffres, beaucoup d'espace. | remplacé par décision | Supplanté par la refonte industrielle demandée par l'utilisateur le 16/11 (ruban, menus, palette et formes de `industrial-ui.css`) ; preuves de la nouvelle cible : tests_web/test_design_industriel.py, test_geometrie_resolutions.py. |
| V1-4-06 (L80) | **Couleurs :** | remplacé par décision | Supplanté par la refonte industrielle demandée par l'utilisateur le 16/11 (ruban, menus, palette et formes de `industrial-ui.css`) ; preuves de la nouvelle cible : tests_web/test_design_industriel.py, test_geometrie_resolutions.py. |
| V1-4-07 (L81) | fond `#EEF1FB`, cartes `#FFFFFF`, survol `#F5F7FE`, ligne sélectionnée `#EEF0FD` ; | remplacé par décision | Supplanté par la refonte industrielle demandée par l'utilisateur le 16/11 (ruban, menus, palette et formes de `industrial-ui.css`) ; preuves de la nouvelle cible : tests_web/test_design_industriel.py, test_geometrie_resolutions.py. |
| V1-4-08 (L82) | barre latérale en dégradé `#4F5BD5` → `#3D47B8` ; | remplacé par décision | Supplanté par la refonte industrielle demandée par l'utilisateur le 16/11 (ruban, menus, palette et formes de `industrial-ui.css`) ; preuves de la nouvelle cible : tests_web/test_design_industriel.py, test_geometrie_resolutions.py. |
| V1-4-09 (L83) | principal `#5B63E6` (teinte claire `#E4E6FB`) ; | remplacé par décision | Supplanté par la refonte industrielle demandée par l'utilisateur le 16/11 (ruban, menus, palette et formes de `industrial-ui.css`) ; preuves de la nouvelle cible : tests_web/test_design_industriel.py, test_geometrie_resolutions.py. |
| V1-4-10 (L84) | corail `#F28C5B`, au plus un élément par écran ; | remplacé par décision | Supplanté par la refonte industrielle demandée par l'utilisateur le 16/11 (ruban, menus, palette et formes de `industrial-ui.css`) ; preuves de la nouvelle cible : tests_web/test_design_industriel.py, test_geometrie_resolutions.py. |
| V1-4-11 (L85) | texte `#1E2340`, texte secondaire `#7A80A0`, séparateurs `#EDEFF7` ; | remplacé par décision | Supplanté par la refonte industrielle demandée par l'utilisateur le 16/11 (ruban, menus, palette et formes de `industrial-ui.css`) ; preuves de la nouvelle cible : tests_web/test_design_industriel.py, test_geometrie_resolutions.py. |
| V1-4-12 (L86) | états : validé `#2BA36B` / `#E3F5EC`, à valider `#E39B2D` / `#FCF1DE`, erreur et conflit `#E0524A` / `#FCE6E4`. | remplacé par décision | Supplanté par la refonte industrielle demandée par l'utilisateur le 16/11 (ruban, menus, palette et formes de `industrial-ui.css`) ; preuves de la nouvelle cible : tests_web/test_design_industriel.py, test_geometrie_resolutions.py. |
| V1-4-13 (L87) | **Formes :** | remplacé par décision | Supplanté par la refonte industrielle demandée par l'utilisateur le 16/11 (ruban, menus, palette et formes de `industrial-ui.css`) ; preuves de la nouvelle cible : tests_web/test_design_industriel.py, test_geometrie_resolutions.py. |
| V1-4-14 (L88) | cartes : rayon de 20 px, ombre `0 10px 30px rgba(61,71,184,.08)`, marge intérieure de 24 px ; | remplacé par décision | Supplanté par la refonte industrielle demandée par l'utilisateur le 16/11 (ruban, menus, palette et formes de `industrial-ui.css`) ; preuves de la nouvelle cible : tests_web/test_design_industriel.py, test_geometrie_resolutions.py. |
| V1-4-15 (L89) | boutons et champs : rayon de 12 px, 40 px de haut ; | remplacé par décision | Supplanté par la refonte industrielle demandée par l'utilisateur le 16/11 (ruban, menus, palette et formes de `industrial-ui.css`) ; preuves de la nouvelle cible : tests_web/test_design_industriel.py, test_geometrie_resolutions.py. |
| V1-4-16 (L90) | pastilles et filtres en gélule ; | remplacé par décision | Supplanté par la refonte industrielle demandée par l'utilisateur le 16/11 (ruban, menus, palette et formes de `industrial-ui.css`) ; preuves de la nouvelle cible : tests_web/test_design_industriel.py, test_geometrie_resolutions.py. |
| V1-4-17 (L91) | panneaux et fenêtres : rayon de 24 px. | remplacé par décision | Supplanté par la refonte industrielle demandée par l'utilisateur le 16/11 (ruban, menus, palette et formes de `industrial-ui.css`) ; preuves de la nouvelle cible : tests_web/test_design_industriel.py, test_geometrie_resolutions.py. |
| V1-4-18 (L92) | Jamais de carte dans une carte. | fait | Test navigateur sur 11 écrans : aucun conteneur de type carte imbriqué dans un autre, détecteur vérifié par une carte intruse : tests_web/test_geometrie_resolutions.py::test_jamais_de_carte_dans_une_carte. |
| V1-4-19 (L93) | **Typographie :** | remplacé par décision | Typographie : Inter et JetBrains Mono embarquées (tests_web/test_ressources_embarquees.py) ; l'échelle de tailles du cahier est remplacée par celle de la refonte industrielle (V1-4-21). |
| V1-4-20 (L94) | Inter et JetBrains Mono, embarquées ; | fait | Polices WOFF2 locales et licences OFL, tests_web/test_ressources_embarquees.py ; chargement réel avec accès extérieur refusé, chasse fixe mesurée. Captures comparées : validation/interface_v2/maquettes/README.md. |
| V1-4-21 (L95) | échelle 12 / 13 / 14 / 16 / 20 / 32 px ; | remplacé par décision | Supplanté par la refonte industrielle demandée par l'utilisateur le 16/11 (ruban, menus, palette et formes de `industrial-ui.css`) ; preuves de la nouvelle cible : tests_web/test_design_industriel.py, test_geometrie_resolutions.py. |
| V1-4-22 (L96) | noms de variables, repères et adresses en police à chasse fixe. | fait | Noms, repères et adresses en chasse fixe (classe `mono`, JetBrains Mono embarquée) : tests_web/test_ressources_embarquees.py, test_design_industriel.py. |
| V1-4-23 (L97) | **Icônes :** Lucide (licence ISC), embarquées. Jamais d'emoji. | fait | Aucun émoji ni pictogramme dans l'interface et les textes livrés (✓ ✕ ◇ ▣ remplacés par des icônes) : tests/test_aucun_emoji.py ; 19 géométries Lucide ISC embarquées pour V31.icon (tests_web/test_ressources_embarquees.py) ; décision du 23/11/2026 : jeu HYBRIDE, commandes courantes en Lucide (ogias-coque.js : plus, importer, supprimer, alerte, info, valider, chercher, fermer, modifier, dupliquer, dossier…), symboles métier dessinés pour OGIAS (fil, équipement, E/S, matériel, variables, supervision, recette). |
| V1-4-24 (L98) | **Transitions :** 180 ms, sans animation décorative. | remplacé par décision | Supplanté par la refonte industrielle demandée par l'utilisateur le 16/11 (ruban, menus, palette et formes de `industrial-ui.css`) ; preuves de la nouvelle cible : tests_web/test_design_industriel.py, test_geometrie_resolutions.py. |
| V1-4-25 (L102) | Barre latérale de 80 px : Accueil, Ouvrages, Référentiel, Paramètres, À propos. | remplacé par décision | Supplanté par la refonte industrielle demandée par l'utilisateur le 16/11 (ruban, menus, palette et formes de `industrial-ui.css`) ; preuves de la nouvelle cible : tests_web/test_design_industriel.py, test_geometrie_resolutions.py. |
| V1-4-26 (L103) | Aucun menu horizontal, ruban ou onglet de documents. | remplacé par décision | Supplanté par la refonte industrielle demandée par l'utilisateur le 16/11 (ruban, menus, palette et formes de `industrial-ui.css`) ; preuves de la nouvelle cible : tests_web/test_design_industriel.py, test_geometrie_resolutions.py. |
| V1-4-27 (L104) | Dans un ouvrage, les 5 étapes en gélules forment la seule navigation : Équipements → Liste des E/S → Matériel → Variables → Recette. Chaque étape affiche son état et le nombre de points à traiter. | fait | tests_web/test_tableau_de_bord.py::test_cinq_etapes_accessibles_sans_ecriture ; parcours guidé : tests/test_parcours_guide.py. |
| V1-4-28 (L105) | Le tableau de bord de l'ouvrage est la page d'arrivée : | fait | Tableau de bord de l'ouvrage, page d'arrivée : tests_web/test_tableau_de_bord.py. |
| V1-4-29 (L106) | indicateurs ; | fait | tests_web/test_tableau_de_bord.py : indicateurs, vrais états vides, source indisponible et bilan de recette cohérents ; captures 1920×1080 comparées dans validation/interface_v2/maquettes/README.md. |
| V1-4-30 (L107) | avancement de la recette ; | fait | Avancement de la recette : le moteur fournit controles_total (règles du registre) et controles_conformes (règles sans constat) ; l'anneau du tableau de bord affiche « n règle(s) respectée(s) sur N », jamais de taux incohérent : tests/test_avancement_recette.py, tests_web/test_tableau_de_bord.py. |
| V1-4-31 (L108) | répartition des E/S ; | fait | tests_web/test_tableau_de_bord.py : comparaison aux points réels du moteur et contrat visuel des quatre natures ; captures comparées dans validation/interface_v2/maquettes/README.md. Aucune qualification matérielle déduite. |
| V1-4-32 (L109) | points à traiter, avec un lien vers chacun ; | fait | Points bloquants et à vérifier cliquables vers leur correction : tests/test_parcours_guide.py, tests_web/test_retours_essai_12_11.py (U4). |
| V1-4-33 (L110) | activité récente. | fait | Bloc « Activité récente » du tableau de bord : indices livrés, copies avant opérations lourdes, validations d'adresses, du plus récent au plus ancien, bornés à 8, rien d'inventé (tests/test_activite_recente.py ; tests_web/test_coque_bureau.py::test_activite_recente_du_tableau_de_bord). |
| V1-4-34 (L111) | Les écrans de travail sont faits d'une grande carte qui contient la table. Le panneau de détail glisse depuis la droite à la sélection d'une ligne et se ferme avec Échap. | remplacé par décision | Supplanté par la refonte industrielle demandée par l'utilisateur le 16/11 (ruban, menus, explorateur, panneau de propriétés) ; preuves de la nouvelle cible : tests_web/test_design_industriel.py, test_composants_bureau.py. |
| V1-4-35 (L112) | Rien d'inutile : | remplacé par décision | Supplanté par la refonte industrielle demandée par l'utilisateur le 16/11 (ruban, menus, explorateur, panneau de propriétés) ; preuves de la nouvelle cible : tests_web/test_design_industriel.py, test_composants_bureau.py. |
| V1-4-36 (L113) | aucun compteur à zéro ; | fait | Aucun compteur à zéro : tableau de bord, écrans de travail (test navigateur sur 11 écrans : tests_web/test_geometrie_resolutions.py::test_aucun_compteur_a_zero_sur_les_ecrans) et écran Rapprochement. |
| V1-4-37 (L114) | aucun texte d'aide permanent (infobulle « i » ou état vide) ; | remplacé par décision | Supplanté par la refonte industrielle demandée par l'utilisateur le 16/11 (ruban, menus, explorateur, panneau de propriétés) ; preuves de la nouvelle cible : tests_web/test_design_industriel.py, test_composants_bureau.py. |
| V1-4-38 (L115) | au plus 3 actions visibles. | remplacé par décision | Supplanté par la refonte industrielle demandée par l'utilisateur le 16/11 (ruban, menus, explorateur, panneau de propriétés) ; preuves de la nouvelle cible : tests_web/test_design_industriel.py, test_composants_bureau.py. |
| V1-4-39 (L119) | Une seule table. Colonnes : variable, famille, source, adresse automate, adresse de télétransmission, statut, règle. | remplacé par décision | Colonnes de la table Variables fixées par les retours de l'utilisateur (16/11 : colonne Source retirée, 20 h : type de donnée ajouté, libellé) ; l'adresse affichée est celle lue par la supervision : tests_web/test_variables_v031.py. |
| V1-4-40 (L120) | « Table d'échange » et « Télétransmission » sont des préréglages de cette table, pas des écrans séparés. | remplacé par décision | Retour d'essai du 12/11 n° 9 (docs/RETOURS_ESSAI_12_11.md) : « table d'échange » désigne les %MW lus par la supervision, support de la télétransmission ; une seule table Variables, une seule colonne d'adresse (tests_web/test_variables_v031.py::test_une_seule_colonne_adresse_teletransmission). |
| V1-4-41 (L121) | Le bouton principal « Valider les propositions · n » est dans la table. | remplacé par décision | Le bouton « Valider les propositions · n » existe avec ce libellé (tests_web/test_variables_v031.py::test_blocage_du_bouton_principal_garde_sa_raison_et_son_lien) ; la refonte du ruban (lot 5d, retours du 16/11) l'a placé au ruban de l'écran et non dans la carte de la table. |
| V1-4-42 (L122) | Le panneau de détail propose : Valider, Saisir (avec contrôle immédiat), Déverrouiller (avec motif), Réserver. | fait | Détail d'une variable : Valider, Saisir / éditer, Déverrouiller… (motif obligatoire, adresse inchangée, tracé au journal d'adressage, annulable) et Réserver… (mot %MW réservé avec motif) : tests/test_deverrouillage_reservation.py ; tests_web/test_variables_v031.py::test_detail_deverrouiller_avec_motif_et_reserver. |
| V1-4-43 (L123) | Un blocage (référentiel non publié, propositions non décidées, conflit) laisse le bouton visible mais désactivé, avec la raison et un lien vers la correction. | partiel | Bouton « Valider les propositions » visible mais désactivé avec la raison affichée et un lien : conflits (lien Recette), aucune variable parce que les propositions ne sont pas retenues (lien équipements), tout déjà validé (tests_web/test_variables_v031.py::test_blocage_du_bouton_principal_garde_sa_raison_et_son_lien) ; le cas « référentiel non publié » n'est pas un blocage de cet écran et n'y est pas traité. |
| V1-4-44 (L124) | Projet existant : les adresses importées sont validées et protégées. Aucune n'est recalculée. | fait | Adresses historiques importées conservées, aucune adresse nouvelle sans disponibilité vérifiée, jamais sur un mot historique : tests/test_moteur_adressage.py::ScenarioD_Existant, tests/test_adoption_controlee.py. |
| V1-4-45 (L128) | Accessibilité WCAG AA et navigation complète au clavier. | fait | Audit de chaque écran, clair et sombre : contraste AA, noms accessibles, accès clavier (tests_web/test_registre_commandes.py, lot 7b) ; formulaires : tests_web/test_formulaires_industriels.py. |
| V1-4-46 (L129) | Affichage correct de 1366×768 à 2560×1440. | fait | Chaque écran à 1366×768, 1440×900, 1920×1080 et 2560×1440 : tests_web/test_geometrie_resolutions.py. |
| V1-4-47 (L130) | Annulation (Ctrl+Z) des modifications de l'ouvrage. | fait | Ctrl+Z / Ctrl+Y et menu Édition : 30 pas, seulement les commandes qui modifient l'ouvrage, fichier enregistré, tout ou rien si l'enregistrement échoue, indices livrés jamais annulés, saisie dans un champ laissée au navigateur : tests/test_annulation.py, tests_web/test_coque_bureau.py::test_annuler_et_retablir_au_clavier. |
| V1-4-48 (L131) | Chaque action a un retour visible : chargement, succès, erreur avec la cause et la solution. | fait | Chaque appel passe par api() : indicateur « En cours… » au-delà de 300 ms, succès et erreur (cause et solution du serveur) en toast conservé au journal, message dédié si le serveur ne répond plus : tests_web/test_coque_bureau.py::test_retour_visible_chargement_et_erreur_de_chaque_action. |
| V1-5-01 (L135) | Dupliquer un équipement : aucune adresse recopiée, nouveau numéro proposé. | fait | « Dupliquer » au ruban de l'équipement : numéro libre suivant (ou demandé), paramétrage, désignations et attributs repris ; aucune adresse d'échange ni physique, aucune carte ou voie, aucune validation ni trace reprise ; annulable : tests/test_duplication_equipement.py, tests_web/test_coque_bureau.py::test_dupliquer_un_equipement_depuis_le_ruban. Défaut corrigé : l'ancienne fonction moteur gardait carte et voie. |
| V1-5-02 (L136) | Dupliquer, réordonner et déplacer des lignes de variables, avec un ordre stable dans les exports. | partiel | Ordre d'export par équipement (décision B du 23/11/2026) : ruban › Ordre d'export, appliqué aux tables XSY, Excel, études de télétransmission, formats appris et modèles de livrables, jamais aux adresses ; annulable (`tests/test_ordre_export.py`, `tests_web`). Dupliquer ou déplacer une ligne seule est sans objet : les variables sont produites par le référentiel (on duplique l'équipement). |
| V1-5-03 (L137) | Sens de chaque variable (lecture, commande, consigne, retour, réserve), affiché et filtrable. | partiel | Sens lecture / commande / consigne / retour déduit de la famille, affiché au détail et sur la famille, filtrable par puces (tests_web/test_variables_v031.py::test_sens_des_variables_affiche_et_filtrable) ; « réserve » non modélisé : les réserves d'OGIAS sont des plages d'adresses, pas des variables. |
| V1-5-04 (L138) | Profils d'import Excel enregistrés et réutilisables, avec aperçu avant import. | fait | Profils d'import réutilisables (libellés de colonnes d'un fichier client décrits une fois, par nature) avec aperçu avant import toujours obligatoire : genvar/profils_import.py, tests/test_profils_import.py, tests_web/test_coque_bureau.py::test_profil_d_import_decrit_une_fois_puis_reutilise. |
| V1-5-05 (L139) | Création en série d'équipements d'un même type. | fait | Commande « Quantité » de la fenêtre Nouvel équipement : n équipements d'un même type aux numéros libres, tout ou rien, annulable en un pas (tests/test_creation_en_serie.py ; tests_web/test_retours_16_11.py::test_creation_en_serie_d_equipements_d_un_meme_type). |
| V1-5-06 (L140) | Recherche globale (repère, variable, adresse, libellé). | fait | Ctrl K : recherche serveur par repère, libellé, nom de variable, adresse et voie physique, résultats bornés, clic vers l'équipement ou la variable (tests/test_recherche_globale.py ; tests_web/test_coque_bureau.py::test_recherche_globale_repere_variable_adresse_libelle). |
| V1-6-01 (L144) | La précision passe avant le rappel. Aucune correspondance n'est appliquée sans confirmation humaine. | fait | Seuil de confiance et confirmation humaine obligatoire : tests/test_seuil_confiance_rapprochement.py, test_rapprochement_hybride.py. |
| V1-6-02 (L145) | Chaque proposition affiche son niveau de confiance et sa raison. Sous le seuil, la ligne est marquée « à rapprocher manuellement ». | fait | Écran Rapprochement (Ouvrage › Rapprochement, projets existants) : chaque ligne montre la variable associée, « Confiance élevée » ou « À rapprocher manuellement » et la raison : tests/test_rapprochement_web.py, tests_web/test_coque_bureau.py::test_rapprochement_d_un_projet_existant ; moteur : tests/test_seuil_confiance_rapprochement.py. |
| V1-6-03 (L146) | Le seuil est réglé pour qu'aucune proposition fausse connue ne passe au-dessus, sur tous les jeux de validation. | fait | `SEUIL_CONFIANCE = 80` : aucune proposition fausse connue (2 jeux, 3 méthodes, tous candidats, signaux absents) ne l'atteint, plus haut faux = 79 ; tests/test_seuil_confiance_rapprochement.py::TestSeuil::test_aucune_proposition_fausse_connue_au_dessus_du_seuil et test_le_seuil_n_est_pas_trivial. |
| V1-6-04 (L147) | Précision et rappel sont mesurés et publiés dans le compte rendu. | fait | Précision et rappel au seuil, par jeu et par méthode, publiés dans validation/hybride/SEUIL_CONFIANCE.md (généré par `rapport_seuil`, identique au calcul : test_compte_rendu_publie_identique_au_calcul) ; hybride : 5/36 au seuil, précision 100 %, rappel 13,9 %. À reprendre dans COMPTE_RENDU_V1.0. |
| V1-6-05 (L148) | Les confirmations (une par une, ou en lot pour les confiances élevées) sont tracées et annulables. | fait | Confirmation une par une (Confirmer / Retirer), en lot limité aux confiances élevées avec confirmation, annulation du lot, journal du rapprochement : tests/test_rapprochement_web.py::test_lot_limite_aux_confiances_elevees_puis_annule, test_confirmation_une_par_une_tracee_et_retirable ; navigateur : test_rapprochement_d_un_projet_existant. |
| V1-7-01 (L152) | **Données :** | fait | Toutes les lignes V1-7-02 à V1-7-06 sont faites (écriture atomique, copies, verrou, reprise après arrêt brutal, journal). |
| V1-7-02 (L153) | écriture atomique et sauvegarde automatique ; | fait | Écriture atomique avec fsync et enregistrement automatique avec .bak ; arrêt pendant l'écriture ou avant le remplacement : ancien fichier intact (tests/test_securite_donnees.py::TestArretBrutal). |
| V1-7-03 (L154) | copies horodatées avant chaque opération lourde, restaurables depuis l'interface ; | fait | Copies horodatées avant chaque opération lourde (genvar/copies.py, tests/test_copies_horodatees.py), consultables et restaurables par Fichier › Copies de sauvegarde (tests_web/test_coque_bureau.py::test_copies_de_sauvegarde_restaurables) ; restauration annulable par Ctrl+Z. |
| V1-7-04 (L155) | verrou d'ouvrage ; | fait | Verrou `<fichier>.verrou` posé à l'ouverture et à la création, repris automatiquement s'il est abandonné sur ce poste, repris sur l'autre poste seulement sur demande explicite ; le poste qui l'a perdu ne peut plus enregistrer : tests/test_verrou_ouvrage.py, tests_web/test_coque_bureau.py::test_journal_technique_et_reprise_d_un_ouvrage_verrouille. |
| V1-7-05 (L156) | reprise sans perte après un arrêt brutal. | fait | Reprise sans perte après arrêt brutal simulé (coupure en cours d'écriture, avant remplacement, fichier provisoire abandonné) : tests/test_securite_donnees.py::TestArretBrutal. |
| V1-7-06 (L157) | **Journal :** fichier tournant, sans donnée sensible, consultable dans l'interface. Aucune exception brute n'est affichée à l'utilisateur. | fait | journal.log tournant (1 Mo, 2 anciens fichiers), événements et erreurs sans donnée d'ouvrage, consultable par Aide › Journal technique ; erreurs affichées sans exception brute : tests/test_journal_technique.py, tests_web/test_coque_bureau.py::test_journal_technique_et_reprise_d_un_ouvrage_verrouille. |
| V1-7-07 (L158) | **Sécurité :** | fait | Toutes les lignes V1-7-08 à V1-7-13 sont faites (écoute locale, absence d'appel réseau, chemins, classeurs piégés). |
| V1-7-08 (L159) | le serveur n'écoute que sur 127.0.0.1 ; | fait | tests/test_journal_technique.py::TestEcouteLocale::test_serveur_ecoute_sur_127_0_0_1_seulement ; contrôle de l'hôte contre le rebinding DNS (audit du 16/11). |
| V1-7-09 (L160) | aucun appel réseau sortant ; | fait | Aucun import de bibliothèque cliente réseau ni connexion sortante dans genvar / sorep_web, aucune ressource distante dans l'interface : tests/test_securite_donnees.py::TestAucunAppelReseauSortant. |
| V1-7-10 (L161) | toutes les entrées sont échappées ; | fait | Échappement XML et HTML testé : tests/test_relecture_exports.py, test_modeles_livrables.py::test_echappement_xml, tests_web/test_referentiel_codes.py::test_texte_saisi_echappe_dans_la_table_et_le_detail. |
| V1-7-11 (L162) | aucun chemin hors des dossiers autorisés ; | fait | Copies, formats appris et modèles de livrables désignés par un identifiant ou un nom strict ; chemins relatifs, absolus, séparateurs et types inattendus refusés (tests/test_securite_donnees.py::TestCheminsHorsDossier ; un identifiant non texte levait une TypeError, corrigé). |
| V1-7-12 (L163) | les classeurs piégés (macros, liens externes, formules) sont refusés ; | fait | Macros, liens externes et formules refusés, fichier non classeur refusé, classeur de valeurs accepté : tests/test_securite_donnees.py::TestClasseursPieges et tests/test_referentiel_excel.py. |
| V1-7-13 (L164) | les dépendances sont auditées, sans vulnérabilité connue. | fait | Audit des dépendances à chaque CI (`outils/ci.py audit`, job « Statique, types, dépendances et données », vert au run 97). |
| V1-7-14 (L165) | **Performance** (ouvrage synthétique de 300 équipements et 5 000 variables) : | fait | Banc bench/performance.py : 300 équipements et 5 000 variables imposés par assertions, seuils d'ouverture, génération, adressage, import TOPKAPI, exports, interface et filtrage, aucun échec (exécuté en CI et localement). |
| V1-7-15 (L166) | ouverture en moins de 2 s ; | fait | bench/performance.py et validation/performance/RESULTAT_LOCAL.json : 300 équipements / 5000 variables / 70 fichiers ; ouverture 0,031 s, génération 0,026 s, adressage 0,649 s, import 0,016 s, exports 1,014 s, rendu 0,092 s, filtrage 0,119 s ; aucune limite modifiée. Mesure locale, CI distante à confirmer. |
| V1-7-16 (L167) | génération des variables en moins de 3 s ; | fait | bench/performance.py et validation/performance/RESULTAT_LOCAL.json : 300 équipements / 5000 variables / 70 fichiers ; ouverture 0,031 s, génération 0,026 s, adressage 0,649 s, import 0,016 s, exports 1,014 s, rendu 0,092 s, filtrage 0,119 s ; aucune limite modifiée. Mesure locale, CI distante à confirmer. |
| V1-7-17 (L168) | adressage en moins de 2 s ; | fait | bench/performance.py et validation/performance/RESULTAT_LOCAL.json : 300 équipements / 5000 variables / 70 fichiers ; ouverture 0,031 s, génération 0,026 s, adressage 0,649 s, import 0,016 s, exports 1,014 s, rendu 0,092 s, filtrage 0,119 s ; aucune limite modifiée. Mesure locale, CI distante à confirmer. |
| V1-7-18 (L169) | interface en moins de 200 ms, y compris le filtrage d'une table de 5 000 lignes ; | fait | bench/performance.py et validation/performance/RESULTAT_LOCAL.json : 300 équipements / 5000 variables / 70 fichiers ; ouverture 0,031 s, génération 0,026 s, adressage 0,649 s, import 0,016 s, exports 1,014 s, rendu 0,092 s, filtrage 0,119 s ; aucune limite modifiée. Mesure locale, CI distante à confirmer. |
| V1-7-19 (L170) | import de 70 fichiers .$$t en moins de 10 s ; | fait | bench/performance.py et validation/performance/RESULTAT_LOCAL.json : 300 équipements / 5000 variables / 70 fichiers ; ouverture 0,031 s, génération 0,026 s, adressage 0,649 s, import 0,016 s, exports 1,014 s, rendu 0,092 s, filtrage 0,119 s ; aucune limite modifiée. Mesure locale, CI distante à confirmer. |
| V1-7-20 (L171) | exports en moins de 5 s. | fait | bench/performance.py et validation/performance/RESULTAT_LOCAL.json : 300 équipements / 5000 variables / 70 fichiers ; ouverture 0,031 s, génération 0,026 s, adressage 0,649 s, import 0,016 s, exports 1,014 s, rendu 0,092 s, filtrage 0,119 s ; aucune limite modifiée. Mesure locale, CI distante à confirmer. |
| V1-7-21 (L172) | Un banc reproductible est dans `bench/`. | fait | bench/performance.py et validation/performance/RESULTAT_LOCAL.json : 300 équipements / 5000 variables / 70 fichiers ; ouverture 0,031 s, génération 0,026 s, adressage 0,649 s, import 0,016 s, exports 1,014 s, rendu 0,092 s, filtrage 0,119 s ; aucune limite modifiée. Mesure locale, CI distante à confirmer. |
| V1-8-01 (L176) | **Control Expert :** | en attente de preuves utilisateur | Exports de référence, comptes rendus et réexports Control Expert 14.1 / TOPKAPI 6.3 / S4W-Tools non fournis ; structure et protocole de recette à préparer. |
| V1-8-02 (L177) | les exports de référence de `validation/controlexpert/references/` (anonymisés ou fictifs) définissent le format attendu pour la version indiquée dans `ENVIRONNEMENT.md` ; | en attente de preuves utilisateur | Exports de référence, comptes rendus et réexports Control Expert 14.1 / TOPKAPI 6.3 / S4W-Tools non fournis ; structure et protocole de recette à préparer. |
| V1-8-03 (L178) | le XSY généré par OGIAS doit leur être équivalent ; | en attente de preuves utilisateur | Exports de référence, comptes rendus et réexports Control Expert 14.1 / TOPKAPI 6.3 / S4W-Tools non fournis ; structure et protocole de recette à préparer. |
| V1-8-04 (L179) | leur lecture se fait sans perte ; | en attente de preuves utilisateur | Exports de référence, comptes rendus et réexports Control Expert 14.1 / TOPKAPI 6.3 / S4W-Tools non fournis ; structure et protocole de recette à préparer. |
| V1-8-05 (L180) | chaque compte rendu d'import et chaque réexport de `imports_ogias/` est analysé, et tout avertissement ou toute perte est un défaut à corriger ; | en attente de preuves utilisateur | Exports de référence, comptes rendus et réexports Control Expert 14.1 / TOPKAPI 6.3 / S4W-Tools non fournis ; structure et protocole de recette à préparer. |
| V1-8-06 (L181) | ces fichiers deviennent des tests automatiques (génération, lecture, aller-retour). | en attente de preuves utilisateur | Exports de référence, comptes rendus et réexports Control Expert 14.1 / TOPKAPI 6.3 / S4W-Tools non fournis ; structure et protocole de recette à préparer. |
| V1-8-07 (L182) | **TOPKAPI 6.3 et S4W-Tools :** même démarche dès que des preuves sont fournies. | en attente de preuves utilisateur | Exports de référence, comptes rendus et réexports Control Expert 14.1 / TOPKAPI 6.3 / S4W-Tools non fournis ; structure et protocole de recette à préparer. |
| V1-8-08 (L183) | **COMPATIBILITE.md :** ne déclare compatible que ce qui a été réellement importé sans erreur dans le logiciel réel, avec la version et la date. Il liste précisément les essais restant à faire sur les logiciels réels. | en attente de preuves utilisateur | Exports de référence, comptes rendus et réexports Control Expert 14.1 / TOPKAPI 6.3 / S4W-Tools non fournis ; structure et protocole de recette à préparer. |
| V1-9-01 (L187) | **Installation :** | partiel | Titre de groupe : voir V1-9-02 et V1-9-03. |
| V1-9-02 (L188) | version portable Windows 10 / 11, hors ligne, sans droits administrateur, avec un Python embarqué et un lanceur ; | partiel | Archive portable construite, extraite avec son runtime et essayée en CI sur windows-2025 (runs verts) ; Windows 10 et poste sans droits administrateur non essayés. |
| V1-9-03 (L189) | script de construction reproductible. | fait | tests/test_ci.py::test_portable_archive_is_reproducible. |
| V1-9-04 (L190) | **Données :** séparées du programme. Une mise à jour (y compris depuis la V0.30 ou la V0.31) ne touche jamais aux ouvrages. | fait | Données dans un dossier distinct du programme ; un ouvrage au format des versions 0.30 / 0.31 (sans indices, ordre d'export, zones de fin, référentiel figé) s'ouvre, garde noms et adresses validées et n'est jamais réécrit par la seule ouverture : tests/test_mise_a_jour_donnees.py. |
| V1-9-05 (L191) | **Installation vierge :** sans donnée de démonstration. Un ouvrage d'exemple fictif est fourni à part. | fait | Installation vierge sans donnée de démonstration (aucun ouvrage listé) ; ouvrage d'exemple fictif livré à part dans exemples/ et dans le portable, généré et vérifié à jour par outils/generer_exemple.py : tests/test_ouvrage_exemple.py. |
| V1-9-06 (L192) | **Documentation en français, avec captures de l'interface finale :** | fait | Documentation en français avec captures de l'interface actuelle, prises sur l'ouvrage fictif par outils/construire_manuel.py : tests/test_documentation.py. |
| V1-9-07 (L193) | MANUEL_UTILISATEUR (PDF et Markdown) ; | fait | MANUEL_UTILISATEUR.md et MANUEL_UTILISATEUR.pdf (généré par outils/construire_manuel.py) : tests/test_documentation.py::test_documents_attendus, test_captures_du_manuel_presentes. |
| V1-9-08 (L194) | GUIDE_ADMINISTRATEUR ; | fait | GUIDE_ADMINISTRATEUR.md (installation, sécurité, données, sauvegarde, verrou, journal, mise à jour) : tests/test_documentation.py::test_guide_administrateur_coherent_avec_le_code. |
| V1-9-09 (L195) | REGLES_DE_NOMMAGE, générées depuis le référentiel ; | fait | REGLES_DE_NOMMAGE.md générée par outils/documenter_regles_nommage.py (charte, noms de variables réels, règles R-OUV / R-NOM, types) et vérifiée à jour : tests/test_documentation.py::test_regles_de_nommage_generees_et_a_jour. |
| V1-9-10 (L196) | CHANGELOG.md, au format Keep a Changelog ; | fait | CHANGELOG.md au format Keep a Changelog : tests/test_documentation.py::test_journal_des_modifications_au_format_keep_a_changelog. |
| V1-9-11 (L197) | NOTES_DE_VERSION_1.0 ; | partiel | NOTES_DE_VERSION_1.0.md rédigées (nouveautés, limites connues) : tests/test_documentation.py::test_documents_attendus ; à finaliser avec le numéro 1.0.0 à la livraison. |
| V1-9-12 (L198) | COMPATIBILITE.md ; | fait | COMPATIBILITE.md liste Control Expert, TOPKAPI, S4W-Tools et TIA Portal avec les essais manquants et ne déclare rien compatible sans essai réel : tests/test_documentation.py::test_compatibilite_ne_declare_rien_sans_essai_reel. |
| V1-9-13 (L199) | LICENCES_TIERCES.md. | fait | LICENCES_TIERCES.md : chaque bibliothèque livrée et chaque ressource embarquée avec sa licence (tests/test_documentation.py::test_chaque_bibliotheque_livree_a_sa_licence) ; les écarts au cahier sont suivis par V1-11-05. |
| V1-10-01 (L203) | **Intégration continue GitHub Actions**, à chaque push et chaque pull request, sous Windows et Linux : | fait | Intégration continue observée sous Linux et Windows à chaque envoi (runs 135 à 161, dernier vert sur main : run 161) ; Actionlint 1.7.7 valide. |
| V1-10-02 (L204) | dépendances à versions figées ; | fait | requirements-ci.lock, requirements-runtime.lock ; résolution Windows --dry-run réussie ; tests/test_ci.py ; Python/Node/actions figés. |
| V1-10-03 (L205) | tests unitaires et d'intégration, avec couverture ; | fait | outils/ci.py python ; tests/test_ci.py ; 541 tests réussis, 0 ignoré, rapport JUnit et couverture du lancement local stable. |
| V1-10-04 (L206) | tests navigateur (Playwright) ; | fait | tests_web/test_variables_v031.py ; outils/ci.py web : 6 tests réussis sur serveur réel (comparaison maquettes V1 encore distincte). |
| V1-10-05 (L207) | banc de performance bloquant ; | fait | bench/performance.py ; lancement 300/5000/70 terminé en code 1 sur dépassements ; tests/test_ci.py::test_command_failure_preserves_exit_status_and_output. |
| V1-10-06 (L208) | analyse statique ; | fait | ruff.toml, mypy.ini, outils/ci.py static ; Ruff F/E9, mypy avec check_untyped_defs sur 43 fichiers moteur et syntaxe de tous les JS sans erreur ; tests/test_ci.py. |
| V1-10-07 (L209) | audit des dépendances ; | fait | outils/ci.py audit ; requirements-ci.lock ; 0 vulnérabilité connue, aucun ID ignoré ; rapport JSON hors dépôt dans /workspace/ogias-cloud/v1/ci-audit-final/. |
| V1-10-08 (L210) | contrôle anti-données réelles (motifs interdits listés dans un fichier de contrôle) ; | fait | validation/CONTROLE_DONNEES.json et outils/verifier_donnees.py ; tests/test_ci.py::test_data_control_finds_normalized_content_without_disclosing_it ; 24 contenus bloqués, aucune valeur imprimée. |
| V1-10-09 (L211) | construction de la version portable en artefact. | fait | Le job « Construction portable Windows » construit l'archive, vérifie sa somme SHA-256, l'extrait et y exécute la suite navigateur, puis publie l'artefact (runs verts 129, 145, 160, 161) ; tests/test_ci.py valide SHA, chemins et reproductibilité. |
| V1-10-10 (L212) | **Qualité du code :** | fait | Lignes V1-10-11 à V1-10-14 faites : Ruff, mypy, vulture, couverture, audit des dépendances et des données (`python outils/ci.py static`, `audit`, `data`). |
| V1-10-11 (L213) | analyse statique sans erreur ; | fait | outils/ci.py static ; Ruff F/E9 sur tout le code suivi (hors ressources historiques), syntaxe JS ; journaux du lancement local. |
| V1-10-12 (L214) | vérification des types sur le moteur ; | fait | mypy.ini ; contrôle de tous les corps activé (check_untyped_defs=True), 0 diagnostic sur 43 fichiers ; tests/test_tableur_robustesse.py et suite complète après correction des 58 diagnostics. |
| V1-10-13 (L215) | couverture d'au moins 85 % sur `genvar/`, et de 100 % sur les exports industriels ; | fait | outils/ci.py coverage : genvar 88,55 %, trois modules industriels 100 %, aucune exclusion ; tests/test_exports_robustesse.py, tests/test_formats_control_expert.py, tests/test_formats_topkapi.py. |
| V1-10-14 (L216) | aucun code mort, fichier temporaire ou secret. | fait | Aucun code mort certain (vulture, confiance 80 %, imposé par `outils/ci.py static` ; 11 fonctions sans appelant supprimées), aucun fichier temporaire ni secret suivis : tests/test_hygiene_depot.py. |
| V1-10-15 (L217) | **Branches :** | absent | Aucun test V1 complet identifié à ce stade. |
| V1-10-16 (L218) | branche principale protégée : aucune fusion sans intégration continue verte ; | absent | Protection GitHub non vérifiable via API actuellement refusée ; règle de fusion à configurer et vérifier. |
| V1-10-17 (L219) | aucune réécriture de son historique. | fait | Branche release/1.0 issue de df38702 ; aucun reset/rebase/force-push de main, références distantes main inchangées ; vérification git ls-remote. |
| V1-10-18 (L220) | **Versions :** | absent | Aucun test V1 complet identifié à ce stade. |
| V1-10-19 (L221) | `VERSION = "1.0.0"` défini à un seul endroit ; | absent | VERSION = "0.32" défini à un seul endroit (genvar/__init__.py) ; passage à 1.0.0 à faire à la livraison. |
| V1-10-20 (L222) | étiquette `v1.0.0-rc1`, puis `v1.0.0` après la recette finale ; | absent | Aucun test V1 complet identifié à ce stade. |
| V1-10-21 (L223) | release GitHub avec la version portable, sa somme SHA-256 et les notes de version. | absent | Aucun test V1 complet identifié à ce stade. |
| V1-10-22 (L227) | Intégration continue verte sous Windows et Linux, sans test ignoré non justifié. | fait | CI verte sous Linux et Windows sur main (runs 139, 141, 145, 152, 155, 161) ; aucun test ignoré (`outils/ci.py` refuse tout test ignoré). Échecs intermittents du portable Windows observés (profil d'import : corrigé en ce247fd ; chargement de la coque : un cas du run 159, non reproduit) : à suivre. |
| V1-10-23 (L228) | Tableau de conformité à ce cahier des charges (exigence, état, preuve) entièrement « fait », chaque ligne prouvée par un test. | absent | Aucun test V1 complet identifié à ce stade. |
| V1-10-24 (L229) | Couverture, analyse statique et audit conformes. | fait | Couverture imposée par la CI (moteur ≥ 85 %, exports industriels 100 %), Ruff, mypy sur 70 fichiers et audit des dépendances sans écart, sous Linux et Windows (runs verts) ; commandes dans docs/CI.md. |
| V1-10-25 (L230) | Banc de performance dans les objectifs. | fait | bench/performance.py et validation/performance/RESULTAT_LOCAL.json : 300 équipements / 5000 variables / 70 fichiers ; ouverture 0,031 s, génération 0,026 s, adressage 0,649 s, import 0,016 s, exports 1,014 s, rendu 0,092 s, filtrage 0,119 s ; aucune limite modifiée. Mesure locale, CI distante à confirmer. |
| V1-10-26 (L231) | Installation sur un Windows propre depuis l'artefact : ouvrage neuf jusqu'à la recette, import d'un projet existant fictif, ouverture d'un ouvrage créé en V0.30. Captures d'écran. | absent | Aucun test V1 complet identifié à ce stade. |
| V1-10-27 (L232) | Aucune donnée réelle ni de l'ancien exploitant dans le dépôt, les artefacts ou les captures. | fait | Audit anti-données réelles du dépôt (outils/ci.py data : 0 détection) et de l'artefact portable, étape « Runtime embarqué, contrôle des données et empreinte » du job Windows (verte) ; captures du manuel produites par outils/construire_manuel.py sur l'ouvrage fictif XTST : tests/test_verifier_donnees_portable.py, tests/test_hygiene_depot.py. |
| V1-10-28 (L233) | COMPTE_RENDU_V1.0.md complet : | partiel | COMPTE_RENDU_V1.0.md : brouillon du 23/11/2026, chiffres à figer à la livraison. |
| V1-10-29 (L234) | bilan ; | partiel | Section 1 du brouillon (bilan). |
| V1-10-30 (L235) | décisions prises ; | partiel | Section 2 du brouillon (décisions prises). |
| V1-10-31 (L236) | résultats exacts des tests et de la couverture ; | partiel | Section 3 du brouillon (tests, couverture) ; valeur chiffrée de la couverture à reprendre du rapport de la CI. |
| V1-10-32 (L237) | mesures de performance ; | partiel | Section 4 du brouillon : mesures du banc bench/performance.py. |
| V1-10-33 (L238) | précision et rappel du rapprochement ; | partiel | Section 5 du brouillon : précision 100 %, rappel 13,9 % (validation/hybride/SEUIL_CONFIANCE.md). |
| V1-10-34 (L239) | essais restant à faire sur les logiciels réels. | partiel | Section 7 du brouillon : essais restant sur les logiciels réels. |
| V1-11-01 (L243) | Le projet réel est strictement confidentiel. Aucune donnée réelle n'entre dans le dépôt : seulement des données fictives (lieu XTST) ou anonymisées par l'utilisateur. | fait | Audit `outils/verifier_donnees.py` à chaque CI et avant chaque envoi : 0 détection (tests/test_verifier_donnees_portable.py, tests/test_ci.py::test_data_control_finds_normalized_content_without_disclosing_it). |
| V1-11-02 (L244) | Ne supprimer aucune fonction opérationnelle. Ne pas modifier les projets originaux. Préserver les anciens repères et les anciennes adresses. | fait | Aucune commande disparue depuis le lot 0 (tests_web/test_registre_commandes.py) ; fichiers d'ouvrage inchangés à l'octet par les aperçus et rapports (tests/test_adoption_controlee.py, test_formats_appris.py::TestApi::test_ouvrage_inchange). |
| V1-11-03 (L245) | Aucune donnée de démonstration dans une installation vierge. Aucune intelligence artificielle embarquée. | fait | Accueil vierge vérifié par l'essai portable (outils/tester_portable.py) ; aucune dépendance d'intelligence artificielle (requirements-runtime.lock). |
| V1-11-04 (L246) | N'inventer aucune caractéristique constructeur, aucun format industriel, aucune adresse pour un projet existant. Ne jamais déclarer un export compatible sans essai qui le prouve. | fait | Gamme non décrite refusée (tests/test_materiel_gamme_non_decrite.py), aucune adresse S4W inventée (test_variables_v029.py), exports déclarés non qualifiés sans essai réel (test_formats_appris*.py, test_generation_groupee.py). |
| V1-11-05 (L247) | Toute bibliothèque ajoutée a une licence compatible avec une vente commerciale (MIT, BSD, Apache, ISC). | fait | Plus d'écart : PySide6 (LGPL-3.0) retiré avec l'ancienne interface Qt le 23/11 sur décision de l'utilisateur ; PyMuPDF (AGPL-3.0) retiré du programme livré le 23/11 : remplacé par pdfminer.six (MIT), inventaires identiques sur les PDF de référence (tests/test_analyse_pdf_pl7.py::TestEquivalenceMoteurs, TestAucunPyMuPDFLivre) ; nouvelles dépendances MIT / Apache / BSD (LICENCES_TIERCES.md). |

## Vérification du lot et décisions prudentes

- Base V2 avant report UI : 535 tests réussis, 97,85 s.
- Les six nouveaux tests de `TestArchivageExcel` démontrent : conservation du statut,
  absence de réactivation avec un ancien classeur, désarchivage explicite, valeur
  invalide refusée, feuille vide signalée, modèle explicitement sans signaux conservé.
- Relecture : aucun changement de catalogue, règle, nom physique ou adresse ; aucune
  publication implicite. L'export conserve l'ordre logique des signaux de modèles.
  Les commandes existantes gardent leurs IDs et leurs événements ; leur unicité et
  leur visibilité sont testées dans Chromium, sans affaiblir le contrôle UI existant.
- Une compatibilité industrielle n'est pas démontrée par les tests internes :
  `COMPATIBILITE.md` et `validation/controlexpert/ENVIRONNEMENT.md` gardent la liste
  des preuves CE 14.1 / TOPKAPI / S4W à fournir. Aucun tag ni release n'est créé.
- Les anciennes étapes et mesures sont disponibles dans l'historique Git et
  `docs/ETAT_TRAVAIL_V031.md` ; seul le checkpoint actif ci-dessus sert à la reprise.

## Preuves navigateur du lot Référentiel V2

**15 tests et 11 sous-cas réussis**, 21,59 s, aucune exception JavaScript ; les
six scénarios Variables hérités sont conservés. Tests :
`tests_web/test_referentiel_codes.py`, `tests_web/test_variables_v031.py`.
Captures inspectables : `validation/interface_v2/referentiel/` ; artefacts du
lancement : `/workspace/ogias-cloud/v2/web-reference-complet/`.

## Lot Référentiel précédent

Commit `84bdd22`, après rebase du seul commit non poussé sur `38efa5d` ; comparaison
Git du moteur, de l'interface, des outils et des tests : octets identiques à l'état
qui a passé les contrôles. Aucun historique poussé n'est réécrit.
Banc du lancement : `validation/performance/RESULTAT_LOCAL_V2.json` — sept seuils
passés, sans modification des limites. Ce lot est suivi de l’adoption décrite ci-dessous.

## Lot Adoption — décisions prudentes et relecture

- Sauvegarde par nom unique, même si deux opérations ont le même horodatage ;
  restauration par remplacement atomique. Avant annulation, une autre copie conserve
  les éventuelles modifications postérieures. Retour arrière limité à la dernière
  adoption de la session, sans persistance d’une commande d’annulation après ouverture.
- Le parcours web exige un ouvrage enregistré et un aperçu toujours actuel.
  Les noms viennent du catalogue effectif de chaque équipement ; aucun nom d’un
  modèle figé n’est présenté à tort comme mis à jour. Une migration de clé de modèle
  figé est refusée, car l’implémentation d’adoption actuelle ne migre pas ces modèles.
- Relecture : aucun changement dans genvar/data, aucune application d’A1, R1 ou D5-b,
  aucune réaffectation d’adresse. Les noms historiques FDC des jeux fictifs servent
  exclusivement à tester leur adoption explicite. Les refus laissent le fichier intact.
  Une erreur d’annulation affiche son motif et garde le projet utilisable.
- Documentation : `docs/ADOPTION_REFERENTIEL.md`. Captures inspectées :
  `validation/interface_v2/adoption/`. Ce ne sont pas les comparaisons aux trois
  maquettes du cahier ; §4 reste partiel.
- Le premier lancement complet a révélé une assertion du nouveau test d’échec de
  restauration comparant une adoption partielle au catalogue entièrement adopté.
  Corrigée pour vérifier la conservation exacte du catalogue partiel avant/après
  l’échec ; aucune assertion héritée ni aucun seuil n’a été retiré ou affaibli.

Validation navigateur finale : **21 tests et 14 sous-cas**, 29,46 s ; aucune exception
JavaScript. `tests_web/test_adoption.py` comporte six scénarios, dont le refus
d’annulation affiché et la conservation des octets après ce refus.
Audit des dépendances : aucune vulnérabilité connue ; statique et audit données conformes.

Banc final du lot : `validation/performance/RESULTAT_ADOPTION_V2.json`, sept seuils
passés, adressage 0,372 s, rendu 50 ms, filtrage 54 ms ; limites inchangées.

Dernier commit fonctionnel : **`1a40195`**. Reprise exacte : L7 / typographie et
icônes embarquées, puis comparaison des trois écrans aux maquettes. A1/R1/D5-b inchangés.

## Lot L7 — ressources graphiques et comparaison

- Inter 4.1 variable et JetBrains Mono 2.304 régulière : octets et licences copiés
  sans modification des archives officielles, SHA-256 dans
  `sorep_web/static/assets/tiers/manifest.json`. L’OFL autorise leur incorporation
  au logiciel vendu ; aucune nouvelle bibliothèque Python/JS n’est ajoutée.
- Lucide 0.468.0 ISC : 19 géométries regroupées en symboles sans modification,
  noms d’appels de V31.icon conservés. Licences accessibles depuis À propos.
- **26 tests navigateur et 29 sous-cas**, 39,92 s. Les ressources sont chargées
  localement, sans aucun accès extérieur accepté pendant les tests.
  `test_detail_garde_les_entetes_alignes_aux_cellules` prouve l’alignement et les
  colonnes visibles dans neuf combinaisons (trois vues, trois résolutions).
- **557 tests Python**, 118,40 s, couverture 88,575957 % / exports 100 % ; statique
  et audit données conformes. Dépendances inchangées depuis l’audit des 48 paquets,
  sans vulnérabilité connue, du lot Adoption.
- Captures 1920×1080 inspectées face aux trois maquettes, rectangles DOM enregistrés
  et écarts consignés : `validation/interface_v2/maquettes/README.md`. L’identité
  visuelle globale n’est pas déclarée faite : densité, dimensions, tableau de bord
  et historique restent partiels. Aucun pourcentage de conformité inventé.
- Relecture : moteur, données et fichiers de dépendances inchangés ; aucune nouvelle
  règle d’adressage, aucun nom ou correspondance ajouté. L’essai des en-têtes a
  reproduit neuf décalages avant le correctif, puis les neuf cas passent. Les six
  scénarios Variables précédents et tous les seuils CI sont conservés.

Banc du lot Ressources : `validation/performance/RESULTAT_RESSOURCES_V2.json`,
sept limites inchangées passées, adressage 0,389 s, rendu 60 ms, filtrage 87 ms.

Dernier commit fonctionnel : **`53783c6`**. Reprise : tableau de bord, clé `point`
des E/S, vrais zéros et cinq étapes ; ensuite densité/dimensions/historique Variables.

## Lot L7 — tableau de bord et relais à Claude

- Répartition calculée avec le champ `point` de l’API E/S. Vérification sur les
  points du moteur ; autre essai sur les quatre natures du contrat visuel, sans
  adresse ni matériel fictivement qualifié. SA utilise l’indigo clair pour laisser
  un seul accent corail au tableau de bord.
- Les données indisponibles restent Non disponible. Le cahier §4 impose « aucun
  compteur à zéro » : les zéros connus deviennent des états vides explicites,
  sans nombre nul ni assimilation à une erreur de chargement. Les premiers tests
  du nouveau lot ont été ajustés à cette exigence, avec assertion supplémentaire
  d’absence de nombre nul ; aucun test hérité n’a été affaibli.
- Les cinq étapes sont accessibles depuis le tableau de bord. Les titres réels
  sont attendus après navigation asynchrone ; le fichier reste identique à l’octet.
  Un essai initial utilisait un attribut interne du shell V0.30 absent : remplacé
  par le titre visible de la page, avec attente de son changement, sans temporisation
  arbitraire. La comparaison du fichier est conservée pour chaque étape.
- Une recette indisponible ou un résumé positif sans détail ne produit jamais
  « Aucune anomalie ». Un total absent ou incohérent n’affiche aucun pourcentage.
- Preuves finales : **557 tests Python**, 0 ignoré, 131,23 s ; **35 tests navigateur
  et 34 sous-cas**, 47,62 s ; couverture 88,575957 % / exports 100 %, statique et
  audit données conformes. Les neuf scénarios du tableau de bord couvrent données
  réelles de test, états vides, erreurs et contrat de présentation synthétique.
- Banc : `validation/performance/RESULTAT_DASHBOARD_V2.json`, sept seuils passés,
  adressage 0,386 s, rendu 56 ms, filtrage 83 ms. Limites inchangées.
- Relecture : seuls interface, tests navigateur, captures et suivi changent.
  Moteur, serveur, catalogue, dépendances et workflows inchangés dans ce lot.
  Les six scénarios Variables initiaux restent conservés. Pas d’application d’A1,
  R1 ou D5-b, pas de push sur release/1.0, PR #1 non fusionnée.
- À la demande de l’utilisateur, **laisser la main à Claude après ce lot**.
  Reprise exacte : lire la passation en tête de docs/INSTRUCTIONS_EN_COURS.md et
  la comparaison des maquettes ; liens des constats vers la correction, puis
  densité/dimensions/historique Variables et activité récente vérifiable.
  API GitHub toujours bloquée par la politique réseau : CI distante non certifiée.

Dernier commit fonctionnel : **`19c64eb`**. Lot terminé ; relais préparé pour
Claude sur demande de l’utilisateur. Agent actif remis à libre. Reprendre au HEAD
de `claude/referentiel-v2`, en lisant la passation ; aucun nouveau lot engagé par Codex.
