# Journal des modifications

Toutes les évolutions notables d'OGIAS sont consignées ici. Format : [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/).
Numérotation : `MAJEUR.MINEUR.CORRECTIF` à partir de la version 1.0.0 (cahier des charges § 10).

## [Non publié]

Le numéro de version (`genvar/__init__.py`) est encore 0.32 ; il passera à 1.0.0 à la livraison (V1-10-19).

### Ajouté — depuis la fusion du 23/11/2026
- **Allègement des vues, lot O11 (19/12/2026)** (`docs/AUDIT_VUES.md` § 6, lots V1, V2, V4, V3, V7 partiel) :
  tableau de bord avec **points à traiter groupés par règle** (169 constats → 2 lignes, « N constats », « Détail »
  vers la Recette filtrée, « Afficher les N autres règles »), « N règles en défaut sur M contrôlées » au lieu de
  l'anneau de pourcentage, bandeau de synthèse (étape bloquée, motif, une action), « Ouvrages récents » retiré et
  activité récente repliée ; **colonnes entièrement vides masquées** automatiquement dans les tableaux (mention et
  bouton « Afficher ») et compteurs nuls masqués ; **un seul bouton plein par écran** ; « Étape suivante » et
  « Livrer l'indice » **désactivés avec motif affiché** quand ils sont bloqués (« Livrer malgré tout… » avec case à
  cocher pour une diffusion provisoire) ; fiche ouvrage : avis référentiel sur une ligne (détail sous « Détails »),
  « Outils d'ingénierie » et « Répartition par domaine » repliables avec résumé ; Recette : contrôles consolidés en
  tête, une action « Corriger : ouvrir <étape> », livrables non applicables repliés ; messages techniques bruts
  traduits en phrases claires (texte d'origine sous « détails techniques » dans le Journal). Présentation seulement :
  données, exports, moteur et empreintes O1/O2 inchangés. Tests : `tests_web/test_allegement_vues_o11.py`,
  `tests/test_garde_fous_vues_o11.py` ; essais existants adaptés (Outils dépliés avant usage, livraison bloquée,
  activité dépliée, livrables non applicables affichés).
- **Cahier de recette : regroupement par carte, logo par client, matériel du site, lot O10 (09/12/2026)**
  (`docs/AUDIT_OUVERTURE.md` § 15) : FAT **« Regrouper par : équipement / carte et voie »** (ordre de câblage, une
  section ou feuille par carte, colonne Équipement), réglage enregistré avec l'ouvrage et suivi par le Word, le PDF et
  le classeur, identifiants d'essai et comparaison à la référence initiale inchangés. **Fiche client** (Outils ›
  Gérer les référentiels › Fiche client…) : logo, couleur et pied de page chargés une seule fois par client, rangés
  avec son référentiel, versionnés et tracés à son journal (hors révisions publiées : empreintes inchangées), repris
  automatiquement par le cahier de chaque ouvrage du référentiel ; réglages du poste en repli (Atelier) ; transportée
  et contrôlée par les packages d'échange (une fiche locale différente n'est jamais écrasée). SAT : **matériel propre
  au site** (désignation, repère, fabricant / référence, quantité, observation) modifiable sur place, enregistré
  avec l'ouvrage, repris dans le cahier SAT (Word, PDF, feuille « Matériel site »), « Vider le tableau… » avec
  confirmation. **Tous les livrables** : le zip contient le cahier en Word et PDF en plus des classeurs, un seul
  document de référence par nature. Empreintes O1/O2 et exports inchangés. Tests : `tests/test_ouverture_o10.py`,
  `tests_web/test_recette_o10.py`. Manuel : capture « Fiche client ».
- **Cahier de recette entrées-sorties et matériel automatismes en Word et PDF, lot O9 (09/12/2026)**
  (`docs/AUDIT_OUVERTURE.md` § 14) : le « cahier d'essais FAT / SAT » est renommé **« Cahier de recette
  entrées-sorties et matériel automatismes »** (FAT · recette en usine, SAT · recette sur site) et dit son périmètre :
  vérification des E/S et du matériel automatismes déclarés, **pas un test fonctionnel** (cahier de test issu de
  l'analyse fonctionnelle : hors périmètre). Nouveaux exports **Word (.docx)** et **PDF**, synthétiques : page de
  garde (titre, ouvrage, client, standard, référentiel, indice, date, référence, visas), sommaire, objet et périmètre,
  matériel déclaré (racks, alimentation, processeur, communication, cartes), E/S par équipement en tableaux denses
  (carte, voie, adresse, cases C / NC / SO, visa), réserves, synthèse et signatures ; en-tête et pied de page avec
  titre, référence et « Page X / Y ». **Personnaliser (logo, nom)** : logo PNG / JPEG contrôlé et réécrit en PNG,
  entreprise, client, couleur d'accent, pied de page, rangés sur le poste et jamais envoyés ailleurs ; aperçu de la
  page de garde. Chaque édition fige son document de référence (identifiants d'essai stables, journal « édition Word
  / PDF ») ; le classeur Excel devient le « classeur de report » (format et reprise inchangés). Dépendances livrées :
  ReportLab 5.1.3 (BSD) et Pillow 13.0.0 (MIT-CMU). Empreintes O1/O2 inchangées. Tests : `tests/test_ouverture_o9.py`,
  `tests_web/test_coque_bureau.py`. Manuel : deux captures.
- **Référentiel et standards modifiables facilement, lot O8 (09/12/2026)** (`docs/AUDIT_OUVERTURE.md` § 13) :
  **standards** — « Modifier ce standard » ouvre un éditeur en place (un onglet par brique, cellules modifiables,
  ajout de ligne en un clic, suppression avec confirmation, « Annuler la dernière modification », recherche, contrôle
  serveur en direct, différences, enregistrement en un geste comme nouvelle version motivée ou nouveau standard) ;
  « Exporter pour modifier (Excel) » (classeur `OGIAS-STANDARD-1`, un onglet par brique, listes déroulantes, aide,
  identifiants stables, empreinte) et « Importer le fichier modifié » (contrôle complet sans écriture, erreurs par
  onglet et ligne, aperçu des différences, application seulement confirmée, suppression seulement explicite) ;
  nouvelles briques, jamais de brique, de standard publié ni d'ouvrage modifiés (`genvar/standards_excel.py`).
  **Référentiel** — tableaux « E/S physiques » et « Informations fonctionnelles » modifiables en place dans le
  brouillon (libellé, présence, option, type, logique), ligne d'ajout, filtre des lignes, annulation ; boutons
  « Exporter pour modifier (Excel) » et « Importer le fichier modifié » visibles, import possible depuis la révision
  publiée (brouillon créé à l'intégration). Empreintes O1/O2 inchangées. Tests : `tests/test_ouverture_o8.py`,
  `tests_web/test_edition_facile.py`. Manuel : deux captures.
- **Composeur du format du repère sur un seul écran, lot O7 (09/12/2026)** (`docs/AUDIT_OUVERTURE.md` § 12) : le
  parcours en quatre étapes est remplacé par un écran unique, inspiré des codifications usuelles (KKS, AKZ, ISA-88,
  ISA-5.1, IEC 81346). Grand aperçu du repère en haut, segments colorés avec leur légende, repère d'un équipement
  d'exemple et nom de variable obtenu, recalculé par le serveur à chaque clic ; cinq modèles prêts à l'emploi (simple,
  site, exemple OGIAS, sous-ensemble, site + unité + fonction) ; segments en pastilles (glisser-déposer ou flèches,
  longueur « − / + », ajout par liste), séparateur en boutons ; format incomplet signalé en orangé avec « Compléter
  automatiquement » ; réglages avancés repliés ; enregistrement en un clic. Validation, catalogue, règles de nommage,
  plafonds, unicité et fichiers inchangés (empreintes O1/O2 identiques). Manuel et capture mis à jour.
- **Lieu de `/api/definir` aligné sur les segments (09/12/2026)** : confirmation si l'ouvrage a des équipements et
  contrôle d'unicité d'un ouvrage créé (`docs/AUDIT_OUVERTURE.md` § 11).
- **Outil ouvert, lot O5 (09/12/2026)** (`docs/AUDIT_OUVERTURE.md` § 10) : finitions décidées le 09/12. Une valeur de
  segment qui produirait un nom de variable commençant par un chiffre (repère ou champ du segment en tête du nom) est
  refusée dès la saisie, avec un message en français qui cite le nom : fiche de l'ouvrage, `/api/definir`, listes de
  valeurs et import collé (code refusé dès qu'un standard actif place ce segment en tête). `/api/definir` accepte les
  segments élargis (site, unité, zone, ligne, fonction, niveau, année) avec les contrôles de la fiche (motif, liste,
  confirmation d'un ouvrage équipé, unicité). Champs `{site}`, `{unite}`, `{zone}`, `{ligne}`, `{fonction}`,
  `{niveau}`, `{annee}` dans les gabarits de nommage (standard refusé si le format n'a pas le segment ; aperçu avec un
  format de la bibliothèque). Avertissements des cibles (TOPKAPI, refus Control Expert) repris dans le journal de la
  génération groupée et le sommaire du dossier de recette. Liste des 227 mots réservés publiée pour relecture.
  Écriture XSY non resserrée. Manuel : captures du parcours du format du repère et du nommage, PDF régénéré.
  Empreintes O1/O2 inchangées ; ouvrages et listes existants jamais modifiés.
- **Outil ouvert, lot O4 (08/12/2026)** (`docs/AUDIT_OUVERTURE.md` § 9) : trois décisions sur le lot O3.
  Unicité d'un ouvrage sur TOUS les segments de sa charte (`charte.cle_unicite` ; exemple : lieu + type + numéro,
  inchangé), numéro proposé selon la même clé. Lieu facultatif quand la charte n'a pas de segment lieu (fiche,
  création, recette R-OUV-01/02, ajout d'équipement, import, numéro proposé) ; obligatoire sinon. Noms de variables
  conformes aux règles d'un identifiant IEC 61131-3 / Control Expert (`genvar/identifiants.py`, sources documentées) :
  ASCII, lettre en tête, ni « __ » ni « _ » final, 32 caractères, mots réservés (nouvelle règle R-NOM-06), unicité
  sans tenir compte de la casse (R-NOM-03, collisions entre ouvrages) ; séparateur « - » / « . » du nommage refusé
  avec un message clair ; standard refusé si sa charte et son nommage produiraient un nom invalide (repère jamais
  transformé). Ouvrages existants et charte d'exemple identiques à l'octet (empreintes O1, O2) ; un ouvrage existant
  hors règle est signalé, jamais modifié. `REGLES_DE_NOMMAGE.md` régénéré.
- **Outil ouvert, lot O3 (08/12/2026)** (`docs/AUDIT_OUVERTURE.md` § 8) : le client compose le format de son repère.
  Catalogue de seize segments (`genvar/charte.py`) : lieu, site / installation, unité de process, zone / atelier,
  ligne / train, fonction / procédé, niveau, type et numéro d'ouvrage, année, texte fixe, sous-ensemble, famille
  d'équipement (table famille → types figée dans la charte), code du type et numéro d'équipement, code et numéro
  d'équipement ; longueur exacte, caractères et source (liste du client ou saisie contrôlée) par segment. Listes de
  valeurs par segment, communes comme les lieux (« Gérer les listes », import collé tout ou rien). Validation en
  français (doublons, repère identifiable, longueur, plafond de 32) et règle R-OUV-07. Parcours guidé en quatre
  étapes dans Outils › Standards › « Nouveau standard… » › « Composer le format du repère… », aperçu contrôlé par le
  serveur, format retenu dans le standard ; la fiche ouvrage demande les segments du format. Charte d'exemple,
  chartes enregistrées et ouvrages existants inchangés à l'octet (empreintes O1 et O2) ; fichiers relus sans
  écriture ; un ouvrage équipé ne change jamais de charte.
- **Plafond de 32 caractères (08/12/2026)** : un nom de variable et un repère font 32 caractères au plus, quel que soit
  le standard (réglable de 8 à 32). Plus petit plafond commun aux cibles ; PcVue et InTouch sont décrits à titre indicatif.
  Le libellé de supervision est plafonné à 60 caractères (40 par défaut).
- **Outil ouvert, lot O2 (08/12/2026)** (`docs/AUDIT_OUVERTURE.md` § 6) : nommage des variables réglable par
  standard. Nouvelle famille de briques « Nommage des variables » (`genvar/nommage.py`) : gabarits par nature de nom
  (échange, E/S, interne) en champs `{famille}`, `{repere}`, `{code}`… et texte fixe, préfixes par famille et par
  nature d'E/S, séparateur, casse, longueurs maximales du nom et du libellé fixées par le standard. Validation à la
  saisie avec messages en français (champ inconnu ou hors de sa nature, accolade, séparateur écrit dans le gabarit,
  unicité, noms en double, longueur). Décision « le standard fixe sa longueur, l'export signale » : limites des
  logiciels cibles distinctes (`genvar/cibles.py`) ; l'export Control Expert (XSY, TXT, E/S) refuse en citant les noms
  de plus de 32 caractères, l'export TOPKAPI avertit (en-tête `X-OGIAS-Avertissements`, message dans l'interface) des
  libellés de plus de 40 caractères et de ceux écrits raccourcis à 60 (écriture d'avant conservée). Codification :
  longueur du sous-ensemble (1 à 4) et longueur maximale du repère réglables par la charte. Interface : bibliothèque
  et fenêtre de saisie avec aperçu dans Outils › Standards ; choix du nommage dans un standard. Appliquer un autre
  nommage à un ouvrage équipé est refusé (aucun renommage). Défaut « Nommage d'exemple OGIAS » : ouvrages existants et
  exports identiques à l'octet (empreintes de tous les exports, `tests/test_ouverture_o2.py`).
- **Outil ouvert, lot O1 (07/12/2026)** (`docs/AUDIT_OUVERTURE.md`) : audit du propre à un client codé dans le
  produit, puis neutralisation sans risque pour l'existant. Installation neuve : plus aucune commune d'un client ; un
  seul lieu fictif « EXPL — Lieu d'exemple (à remplacer par vos lieux) ». Installation existante : lieux enregistrés
  jamais modifiés ; la liste présentée d'office par les versions antérieures est conservée (et enregistrée) dès qu'un
  ouvrage en emploie un code. Le standard livré s'appelle « Exemple OGIAS » (identifiant `standard-initial`
  inchangé), décrit comme un exemple à copier et adapter ; ses briques sont « … d'exemple ». Le « regroupement » d'un
  lieu (ancienne régie ESB / RESO / Autre) est libre. Aucune exception de codification d'un client n'est livrée ; la
  règle d'abréviation est présentée comme un exemple. Interface : avis « exemple livré, définissez votre standard »
  sous le choix du standard et en tête des Standards d'ingénierie, sans étape obligatoire. Textes, docstrings,
  `LISEZ-MOI.md`, manuel, `REGLES_DE_NOMMAGE.md` et `docs/REFERENTIEL.md` reformulés ; historique non réécrit.
  Sorties des ouvrages existants identiques à l'octet (empreintes relevées avant le lot). Le format des noms de
  variables reste figé : plan du lot O2 documenté.
- **Référentiel par client, lot 6 (07/12/2026)** (`docs/ARCHITECTURE_REFERENTIELS.md` § 17 à § 23) : préparation
  FAT (`genvar/essais_reference.py`). Chaque édition d'un cahier d'essais FAT ou SAT enregistre un document de
  référence figé dans `Essais/<ouvrage>/references/<génération>/` (identifiant de génération, date, auteur, référence
  du référentiel avec révision et empreinte, version de l'ouvrage avec empreinte du contenu, essais) et conserve le
  classeur édité à l'octet ; rien n'est réécrit. Identifiants d'essai stables (`FAT-<équipement>-<clé>-<point>`),
  indépendants de l'ordre et des libellés, jamais réattribués (registre `identifiants.json`). Le cahier porte
  l'identifiant de génération (sommaire) et celui de chaque essai (dernière colonne). Au report d'un cahier rendu,
  comparaison à SON document de référence initial, jamais au projet courant : essais modifiés, supprimés, manquants,
  ajoutés, en double, résultats renseignés ou non, réserves ; retour archivé à la confirmation ; rapport de conformité
  documentaire et de suivi téléchargeable (`/api/export?quoi=rapport_essais`). La conformité documentaire est
  présentée partout comme ne prouvant pas la conformité fonctionnelle. Un cahier antérieur se reporte comme avant.
  Reste documenté (§ 17.5) : historique à l'écran, report par décision d'essai, levée des réserves, transport par
  package, signature.
- **Référentiel par client, lot 5 (06/12/2026)** (`docs/ARCHITECTURE_REFERENTIELS.md` § 16) : interface. Avec le
  seul référentiel « Atelier », l'usage reste identique (aucun sélecteur, aucune étape en plus). « Gérer les
  référentiels » (ruban du Référentiel métier) : liste, création par copie du socle ou d'un référentiel, renommage,
  archivage et désarchivage avec motif et confirmation, journal consultable. Sélecteur discret du référentiel
  affiché à partir de deux référentiels, ouvrage fermé seulement ; les standards créés suivent le référentiel affiché.
  Création d'ouvrage : référentiel déterminé par le standard, en lecture seule ; fiche : référence figée (nom,
  révision, empreinte courte) et bandeau « version plus récente de votre référentiel ». Assistant « Changer de
  référentiel ou de client » en quatre étapes (analyse avec blocages et avertissements, aperçu, duplication
  recommandée pour un ouvrage protégé, confirmation renforcée du changement en place, motif, sauvegarde, annulation).
  « Échanger des packages… » (Fichier, Outils) : export au choix du contenu, import en deux temps (aperçu avec une
  décision par élément, confirmation, compte rendu), jamais d'écrasement silencieux. Onglet « Gammes de matériel » :
  compatibilité, statut et motif, masquage local présenté à part ; source d'acquisition annotée (préférée en tête,
  interdite refusée, déconseillée avec avertissement). Adoption d'une révision qui ne change aucun type utilisé
  (politique de sélection, modèles) : `Session.apercu_adoption_revision` / `adopter_revision`, routes
  `/api/referentiel/adoption-revision` et `/api/referentiel/adopter-revision` ; routes `/api/referentiels`,
  `/api/referentiels/journal`, `/api/referentiels/action`. Nouveau script `sorep_web/static/referentiels-client.js`.
  Manuel § 5 « Un référentiel par client » ; recette R60 à R69.
- **Référentiel par client, lot 3b (06/12/2026)** (`docs/ARCHITECTURE_REFERENTIELS.md` § 15, décision § 8.11 de la
  note de conception) : politique de sélection des matériels par référentiel client (`genvar/politique_materiel.py`).
  Quatre statuts par gamme et, facultativement, par référence de son catalogue (carte, processeur, alimentation,
  communication) : Préférée (proposée en premier, carte préférée retenue par défaut dans la proposition de matériel),
  Autorisée (statut par défaut de tout ce qui n'a pas d'entrée : toutes les gammes compatibles livrées restent
  disponibles), Déconseillée (sélection possible, avertissement `avertissements_politique` rendu à l'API), Interdite
  (refus pour une nouvelle affectation seulement). Politique versionnée avec le référentiel (clé facultative
  `politique_materiel` du référentiel des modèles : brouillon, contrôles, publication, révisions immuables, empreintes,
  packages ; un référentiel sans politique garde ses octets). Un ouvrage applique la politique de sa révision de
  référence : les ouvrages existants sont conservés, rouverts, régénérés et exportés à l'identique ; un écart est
  signalé par la nouvelle règle de cohérence R-MAT-01 (alerte, recette). Compatibilité technique distincte de
  l'autorisation ; isolation entre clients. Masquage d'une gamme : préférence d'affichage locale au poste
  (`preferences_affichage.json`), sans effet sur les statuts ni les générations. API de session et routes
  `/api/materiel/gammes`, `/api/materiel/gamme`, `/api/referentiel/politique-materiel`,
  `/api/referentiel/politique-materiel/action`, `/api/materiel/masquage`. Écran au lot 5.
- **Référentiel par client, lot 4 (06/12/2026)** (`docs/ARCHITECTURE_REFERENTIELS.md` § 14) : packages d'échange
  entre postes (`genvar/packages.py`), architecture locale, sans réseau ni base partagée. Un package est une archive .zip
  avec un manifeste versionné (format `ogias-package` v1, identifiant, date, auteur, version d'OGIAS et version
  minimale, contenu typé, SHA-256 de chaque entrée, empreinte globale). Il transporte un référentiel avec TOUTES ses
  révisions publiées (octets d'origine), sa provenance et son journal ; sur demande ses bibliothèques (formats appris,
  modèles de livrables, profils d'import, gammes, attributs), ses standards et leurs briques ; un standard ; un ou
  plusieurs ouvrages d'un même référentiel avec leur référence et leur copie figée. Jamais de données d'un autre client.
  Lecture avec contrôle d'intégrité complet avant toute écriture (taille, nombre d'entrées, noms d'entrées sans chemin
  absolu ni « .. », taux de compression, manifeste, empreintes, entrées manquantes ou en trop, cohérence, version du
  format, version d'OGIAS). Import en deux temps : aperçu sans écriture (nouveau, identique, mise à jour, plus récent
  localement, conflit, bloqué), puis application confirmée élément par élément : création, ajout des seules révisions
  qui prolongent l'historique, ou import comme copie sous un nouvel identifiant avec provenance ; jamais d'écrasement,
  révision de même numéro et autre empreinte = conflit bloquant, élément identique non dupliqué, tout ou rien par
  élément, origine « package », journal du référentiel et journal des imports (`Packages/journal_imports.json`).
  API de session et actions serveur sous jeton d'accès (`/api/packages`, `/api/packages/export`,
  `/api/packages/import/apercu`, `/api/packages/import/appliquer`) ; téléchargement par l'export existant
  (`/api/export?quoi=package&jeton=…`). Interface de stockage collaboratif documentée, non implémentée. Écran au lot 5.
- **Référentiel par client, lot 3 (06/12/2026)** (`docs/ARCHITECTURE_REFERENTIELS.md` § 13) : bibliothèques et
  listes à deux niveaux (`genvar/perimetres.py`). Le socle livré (matériels et constructeurs, gammes livrées, listes par
  défaut, briques initiales des standards) est visible partout en lecture seule. Formats appris, modèles de livrables,
  profils d'import, gammes déclarées, attributs d'équipement, listes techniques de la fiche ouvrage (types d'ouvrage,
  sources, protocoles, supervisions, IHM) et briques des standards appartiennent au périmètre d'un référentiel : ceux
  d'un client ne sont jamais visibles ni employés pour un autre, et ce qui est créé pendant qu'un ouvrage d'un client
  est ouvert va dans le périmètre de son référentiel. Les lieux restent communs. Réutilisation seulement par copie
  explicite (`copier_depuis` : aperçu, provenance source, date et empreinte, aucun écrasement sans confirmation).
  L'existant devient le périmètre « Atelier (par défaut) » sans déplacement ni changement d'octet. Écran au lot 5.
- **Référentiel par client, lot 2 (06/12/2026)** (`docs/ARCHITECTURE_REFERENTIELS.md` § 11,
  `docs/ADOPTION_REFERENTIEL.md`) : un standard choisit son référentiel dans le registre (les standards existants
  restent sur l'Atelier, sans modification) ; l'ouvrage mémorise sa référence (identifiant du référentiel, révision
  publiée, empreinte ; champs `referentiel` et `provenance` facultatifs, un ouvrage ancien s'ouvre à l'identique comme
  « Atelier, révision inconnue » et n'est pas réécrit). La session et le serveur lisent le référentiel de l'ouvrage
  ouvert (l'Atelier sans ouvrage) : un ouvrage du client A ne lit jamais le référentiel du client B. Le bandeau et
  l'adoption comparent à la dernière révision publiée de SON référentiel ; l'adoption met à jour la référence et trace
  référentiel et révisions dans le journal de l'ouvrage ; le rapport d'impact se limite au référentiel concerné.
  Référentiel archivé refusé pour un nouvel ouvrage, utilisable pour les existants. Changement de client par migration
  contrôlée (`/api/referentiel/migration/analyse`, `/appliquer`, `/annuler`) : analyse des écarts et blocages,
  confirmation, motif, sauvegarde et retour arrière ; duplication par défaut (ancien ouvrage intact, lien de
  provenance) quand l'ouvrage a des livrables, des essais ou des affectations validées. Écran au lot 5.
- **Référentiel par client, lot 1 (06/12/2026)** (`docs/ARCHITECTURE_REFERENTIELS.md`) : plusieurs référentiels
  complets dans la même installation, recensés par un registre (`referentiels.json`, sauvegarde `.bak`). Le référentiel
  existant devient « Atelier (par défaut) » au premier accès, sans qu'aucun fichier soit déplacé ni modifié (migration
  idempotente ; dossier en lecture seule : comportement inchangé). Création par copie du socle livré (jamais modifié) ou
  d'une révision publiée d'un autre référentiel, avec identifiant stable jamais réutilisé et provenance (source,
  révision, empreinte ; champ `derive_de` réservé à l'héritage). Archivage et désarchivage (un référentiel archivé reste
  lisible mais ne reçoit plus de brouillon). Révisions publiées immuables (écriture exclusive, altération détectée par
  empreinte, `verifier_revisions`). Journal de traçabilité par référentiel, chaîné par empreinte. Abstraction de
  stockage (`genvar/stockage.py`). Les ouvrages, la session, les standards et l'interface restent sur l'Atelier : rien
  ne change pour l'utilisateur tant que les lots 2 et 5 ne sont pas livrés.
- **Décisions du référentiel du 06/12/2026** (`validation/referentiel/decision_2026-12-06.json`, générées par
  `outils/brouillon_a1.py` puis publiées) :
  - **Unité au choix par équipement** : FI.TM_PRE_DIF en bar par défaut (bar, mbar, Pa, kPa), UV.TM_INT_UV en W/m²
    (W/m², mW/cm², %), DG.TM_VAL sans défaut (ppm, % LIE, % vol). Le référentiel déclare `unites_possibles` (contrôlé) ;
    la fiche de l'équipement propose la liste et accepte une saisie libre ; l'unité choisie alimente les variables et la
    télétransmission. Aucune valeur n'est convertie : une échelle analogique déjà saisie dans une autre unité bloque le
    changement ; une mesure sans unité prend celle de son échelle. Contrôle R-VAR-12 « unité de mesure à choisir ».
  - **Renommages FREQ → FRQ et TEMP → TMP** : PM.TM_FREQ, TR_FREQ, RTR_FREQ → TM_FRQ, TR_FRQ, RTR_FRQ ; TT.TM_TEMP →
    TM_TMP. Correspondances déclarées : un ouvrage existant s'ouvre inchangé et reprend les nouvelles clés par l'adoption
    contrôlée (aperçu, confirmation, sauvegarde, retour arrière, adresses, voies et commentaires conservés).
  - **Défauts capteur optionnels** des mesures DG (TS_DEF_CAPT), VV (TS_DEF_CAPT_FRQ, TS_DEF_CAPT_INT) et FV
    (TS_DEF_CAPT) : proposés seulement si l'entrée analogique est retenue, jamais retenus d'office ; clés et libellés
    distincts du défaut équipement (TS_DEF).
  - **Libellé court** (`libelle_court`, facultatif, contrôlé, éditable, colonnes Excel du référentiel) : utilisé quand un
    libellé de supervision dépasse la limite de l'outil. Le libellé TOPKAPI proposé n'est plus jamais tronqué : sans
    libellé court, il reste complet et R-VAR-10 le signale.
- **Annuler / rétablir** (Ctrl+Z, Ctrl+Y, menu Édition) : 30 dernières modifications de l'ouvrage, enregistrées dans
  le fichier ; un indice livré n'est jamais annulé.
- **Copies de sauvegarde** consultables et restaurables : Fichier › Copies de sauvegarde.
- **Verrou d'ouvrage** : un ouvrage n'est jamais modifié par deux OGIAS à la fois ; reprise explicite d'un ouvrage
  ouvert sur un autre poste, qui ne peut alors plus enregistrer.
- **Journal technique** tournant, consultable par Aide › Journal technique.
- **Dupliquer un équipement** au ruban : numéro libre suivant, aucune adresse ni voie reprise.
- **Type de signal analogique (23/11/2026)** : l'échelle d'une E/S analogique peut être en courant (4-20 mA, défaut) ou en tension
  (0-10 V) ; l'unité suit dans la fiche, la liste des E/S et l'export des cartes. Les échelles existantes sont inchangées.
- **Icônes (23/11/2026)** : jeu hybride. Les commandes courantes de la coque reprennent les géométries Lucide (ISC) ; les symboles métier
  (fil de l'information, équipement, E/S, matériel, variables, supervision, recette) restent dessinés pour OGIAS.
- **Publication A1 (23/11/2026)** : les 38 renommages approuvés (39 clés) sont publiés dans le référentiel livré ; PD.SA.TAUX devient
  `CONS_TAU` et PM.SA.CONS_FREQ `CONS_FRQ` (suffixe_es). Les ouvrages existants gardent leur référentiel figé et adoptent la révision
  volontairement, adresses conservées. Les ajouts approuvés (48 sur 49, types AB, CE, CG, DG, FI, UV créés, statut « À valider ») sont publiés ; `TT.EA.TMP.2` (sonde PT100) est refusé : la température est toujours en 4-20 mA ou 0-10 V. État d'avant : `validation/referentiel/avant_a1/`.
- **Aperçu A1** des 57 renommages et 49 ajouts du référentiel à approuver (`docs/APERCU_A1_A_APPROUVER.md` et `.xlsx`, générés par
  `outils/apercu_a1.py`) : rien n'est appliqué sans accord.
- **Ouvrage d'exemple fictif** livré à part (`exemples/`, généré par `outils/generer_exemple.py`).
- Installation vierge : le référentiel livré est publié comme révision R0001 dès le premier démarrage.
- Avancement de la recette au tableau de bord : « n règle(s) respectée(s) sur N ».
- Retour visible de chaque action : indicateur « En cours… » pour les opérations lentes et message clair si le serveur ne répond plus.
- Détail d'une variable : **Déverrouiller…** (motif obligatoire, l'adresse ne change pas) et **Réserver…** (mot %MW).
- **Écran Rapprochement** (projets existants) : équipements détectés à déclarer, variable proposée pour chaque information
  attendue avec son niveau de confiance et sa raison, confirmation une par une ou en lot (annulable), accès TOPKAPI,
  information non accessible (motif obligatoire) et points restant avant la clôture.
- Table Variables : quand « Valider les propositions » est désactivé, la raison s'affiche avec un lien vers la correction.
- **Profils d'import** : un fichier aux colonnes inconnues se décrit une fois (Importer › Décrire les colonnes), le profil
  est ensuite proposé pour chaque import de même nature ; l'aperçu avant import reste obligatoire.
- **Activité récente** au tableau de bord (indices livrés, copies avant opérations lourdes, validations d'adresses) et
  **sens des variables** (lecture, commande, consigne, retour) affiché et filtrable dans la table Variables.
- **Recherche globale** (Ctrl K) étendue aux variables, aux adresses et aux libellés, en plus des repères.
- **REGLES_DE_NOMMAGE.md** générée depuis le référentiel et le code (`outils/documenter_regles_nommage.py`), vérifiée à jour
  par un test.
- **Création en série** : le champ « Quantité » de la fenêtre Nouvel équipement crée n équipements d'un même type aux
  numéros libres (tout ou rien, annulable en un pas).
- **Onglet « Apprentissage des formats »** (menu Outils, explorateur) : exporter depuis l'outil du constructeur, importer
  le fichier, dire de quel format il s'agit, qualifier. Les formats appris n'apparaissent plus dans Standards.
- **Ordre d'export des variables** par équipement (ruban › Ordre d'export) : suivi par toutes les tables exportées,
  sans jamais changer une adresse.
- **Ancienne interface Qt retirée** (`genvar_qt`, `lancer_qt.py`, PySide6) : OGIAS s'ouvre par `OGIAS.bat` ou
  `python -m sorep_web`. Plus aucune bibliothèque LGPL livrée.
- **Licences** : la lecture des PDF PL7 passe de PyMuPDF (AGPL-3.0) à pdfminer.six (MIT), inventaires identiques.
- **Indices de livraison** et **liste des modifications** entre deux indices (Excel, « Tous les livrables »).
- Documentation : guide de l'administrateur, manuel de l'utilisateur, licences tierces, ce journal.

### Corrigé
- **Revue du moteur, solde (07/12/2026)** : plus aucune troncature silencieuse côté exports. Un nom de feuille
  Excel de plus de 31 caractères est refusé par l'écriture des classeurs au lieu d'être coupé ; les feuilles d'un
  cahier d'essais raccourcies sont annoncées dans son sommaire. Les réglages d'un format appris trop longs (règle
  d'adresse au-delà de 60 caractères, type, sens ou valeur d'alarme au-delà de 40) sont refusés avec un message au lieu
  d'être coupés. L'encodage du fichier produit par un format appris texte se choisit à l'écran (UTF-8, UTF-8 avec BOM,
  Windows-1252), l'encodage supposé n'étant confirmé que par un choix explicite. Vérifiés et couverts par des tests de
  régression : réserve des adresses orphelines selon le catalogue propre à l'équipement, libellé court et alerte
  R-VAR-10 avec la limite réelle, numéro « 00 » refusé (R-EQ-06), R-TEL-02 en projet neuf comme existant.
- Un identifiant de format ou de modèle qui n'était pas du texte provoquait une erreur interne au lieu d'un refus.
- La duplication d'un équipement reprenait la carte et la voie de chaque E/S : deux équipements pouvaient revendiquer
  les mêmes voies physiques.
- Une valeur nulle (décalage Modbus 0) apparaissait vide dans la photo d'un indice.

### Ajouté — fusionné dans `release/1.0` le 23/11/2026 (e031ef1), sans nouveau numéro de version
- **Refonte industrielle de l'interface** : menus, ruban, explorateur, panneau de sortie, écrans refondus,
  accessibilité WCAG AA vérifiée sur chaque écran, de 1366 × 768 à 2560 × 1440.
- **Chartes de nommage** construites dans OGIAS ; standards d'ingénierie par client (charte, plan d'adressage,
  chaîne d'outils).
- **Livrables** : modèles de livrables à variables, assistant « créer depuis un export », modèles rangés par logiciel
  cible, génération groupée de tous les livrables avec journal, cahiers d'essais FAT / SAT, grille d'ingénierie,
  attributs d'équipement, aller-retour Excel de la liste des équipements.
- **Formats d'export appris** : liste des E/S physiques, télétransmission et IHM de tout constructeur, appris depuis
  un fichier CSV, TXT ou un classeur Excel (tables TIA Portal) ; chaque export est relu ; qualification après un
  premier essai réel.
- **Gammes de matériel** déclarées par l'atelier pour tout automate ; gamme **Siemens S7-1500** livrée (références
  vérifiées sur le catalogue Siemens).
- Règles de cohérence nommées (R-…) et constats de recette groupés par règle ; alerte d'homonymes entre ouvrages sans
  programme automate déclaré (R-NOM-05).

## [0.32] — 12/11/2026

### Ajouté
- Référentiel V2 : adoption contrôlée d'une nouvelle révision, noms physiques alignés, règles documentaires,
  lexique et dictionnaire des codes, gestion des profils.
- Rapprochement des projets existants avec seuil de confiance et confirmation en lot annulable.
- Copies horodatées avant chaque opération lourde.
- Détail : `docs/NOTES_VERSION_0.32.md`.
