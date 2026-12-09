# Audit d'ouverture d'OGIAS (lots O1 à O5) — du propre à un client à l'exemple

Établi le 07/12/2026 sur le commit `7b65850`, puis mis à jour avec la neutralisation du lot O1 (même date).

## 1. Principe

OGIAS est un outil **ouvert**, indépendant des clients, exploitants, intégrateurs et constructeurs. Ce qui est livré
est un **exemple**, nommé et présenté comme tel (standard « Exemple OGIAS »), jamais « la » norme. Chacun définit
**son** standard : codification des ouvrages et des équipements, format des variables, longueurs, préfixes, listes.

Demande de l'utilisateur (verbatim) : « Je veux un outil professionnel sur lequel définir le format des variables,
codifier les équipements. Donc logiquement au début juste un exemple, mais que chacun fait son standard selon ce qu'il
veut choisir. Là on a intégré plein de choses propres à un seul client alors que l'outil doit être ouvert. »

Classes utilisées dans le tableau :

- **(a)** à retirer des défauts ;
- **(b)** à rendre configurable par standard ;
- **(c)** à garder comme **exemple** nommé ;
- **(d)** légitime : format d'un constructeur ou d'un outil (adaptateur), pas un défaut client.

État : **fait O1** (neutralisé dans ce lot), **O2** (prévu au lot O2, nommage des variables), **plus tard** (laissé,
avec la raison), **conservé** (compatibilité ou légitime).

Méthode : `grep -rIniE "ESB|RESO|SOREP|Athis|Morangis|Cachan|Arcueil|Ivry|TOPKAPI|régie"` sur `genvar`, `sorep_web`,
`docs`, `*.md`, `tests`, `tests_web`, puis lecture des constantes par défaut (charte, plan mémoire, outils, longueurs,
noms de variables) et de leurs usages. Les mentions de TOPKAPI sont presque toutes des règles de l'outil TOPKAPI
(classe d) ; seules celles qui en font un **défaut** sont listées.

## 2. Tableau d'audit

| N° | Élément | Fichier | Classe | Action | Risque de compatibilité |
|---|---|---|---|---|---|
| L-1 | 15 communes ESB / RESO préremplies (codes ARCL… VSGR, champ « régie ») comme liste de lieux par défaut | `sorep_web/referentiel_ouvrage.py` (`COMMUNES_DEFAUT`, `DEFAUT["lieux"]`) | a | **fait O1** : une installation neuve ne propose qu'un lieu fictif `EXPL` « Lieu d'exemple (à remplacer par vos lieux) » (`LIEU_EXEMPLE`). La liste est renommée `COMMUNES_HISTORIQUES`, marquée « COMPATIBILITÉ SEULEMENT », et ne sert plus qu'aux installations existantes et aux migrations. Elle n'est **pas** proposée comme package d'exemple : ce sont les lieux réels d'un client, pas un exemple neutre | Élevé si mal fait. Traité : (1) un fichier `referentiel_identification.json` enregistré n'est jamais modifié ; un fichier sans clé `lieux` reprend la liste historique ; (2) une installation qui n'avait jamais enregistré ses listes mais dont un ouvrage (brouillons et corbeille compris) emploie un code historique (ou un code du 6 novembre) garde la liste historique, alors **enregistrée** pour ne plus jamais basculer ; (3) aucune suppression ni migration destructive |
| L-2 | Migrations des versions 1 à 3 du fichier des lieux (ajout des communes, codes du 6 novembre → charte du 9 novembre) | idem (`ANCIENS_CODES`, `_migrer_codes_charte`, migration `version < 2`) | conservé | inchangé, sur `COMMUNES_HISTORIQUES` | aucun : comportement identique pour un ancien fichier |
| L-3 | « Régie » d'un lieu limitée à ESB, RESO ou Autre (validation serveur, liste déroulante, regroupement « Régie Eau Seine & Bièvre ») | `referentiel_ouvrage.py` (`modifier`), `sorep_web/static/app.js` (`selectListe`, `modaleListes`) | a → b | **fait O1** : « Regroupement » libre (1 à 40 caractères, sans `,` ni `;`, rangé en majuscules ; vide = aucun). Les lieux se regroupent dans la liste par les valeurs réellement présentes ; « Autres lieux » en dernier. Clé JSON `regie` conservée | aucun : ESB, RESO et AUTRE restent valides ; seule une valeur auparavant refusée est désormais acceptée |
| L-4 | Exception de codification « Cachan → CACH » | `genvar/codification.py` (`EXCEPTIONS`) | a | **fait O1** : `EXCEPTIONS = {}` ; le mécanisme reste | aucun sur les données : seule la proposition de code pour le nom « Cachan » change (saisie à la main). Les lieux enregistrés gardent leur code |
| L-5 | Règle d'abréviation d'une commune en 4 lettres (charte ESB / RESO, section 2) | `genvar/codification.py` | c | **fait O1** : présentée comme « règle d'abréviation d'exemple », aide à la saisie jamais imposée (textes de l'interface et docstring) | aucun |
| L-6 | Exemples de saisie « ex. ATMS », « ex. Athis-Mons », « 4 lettres (charte OGIAS) » | `genvar/charte.py`, `genvar/modele.py` (R-OUV-02), `sorep_web/serveur.py`, `app.js` | a | **fait O1** : « ex. EXPL », « ex. nom de la commune ou du site », « code selon votre charte (exemple : 4 caractères) » | aucun : ces messages ne sortent que pour une saisie non conforme ; aucune sortie d'ouvrage valide ne change (empreintes, § 3) |
| S-1 | Standard livré « Standard initial », décrit comme « les réglages d'OGIAS » | `genvar/standards.py` | c | **fait O1** : nom « Exemple OGIAS », description « Exemple livré avec OGIAS, à copier et adapter : ce n'est pas une norme… ». Identifiant `standard-initial` **inchangé** | faible. Fichier existant : renommage **à l'affichage** seulement si le nom (et, pour la description, le texte) sont encore exactement ceux d'origine (`_presenter_exemple`) ; rien n'est écrit à la lecture. Les ouvrages gardent la référence copiée (nom d'origine). Un package exporté avant O1 qui contient ce standard est vu « en conflit » (empreinte du nom) au lieu d'« identique » : rien n'est remplacé, signalé seulement |
| S-2 | Briques livrées « Charte OGIAS (lieu 4, type 2, numéro 2) », « Plan mémoire par défaut », « Supervision TOPKAPI » | `genvar/standards.py` (`_briques_initiales`) | c | **fait O1** : « Charte d'exemple OGIAS (…) », « Plan mémoire d'exemple », « Supervision TOPKAPI (exemple) » ; identifiants `charte-ogias`, `adressage-defaut`, `outils-topkapi` inchangés | idem S-1 |
| S-3 | Charte par défaut `CHARTE_OGIAS` = lieu 4 + type 2 + numéro 2, sans séparateur | `genvar/charte.py` | c (déjà b) | **fait O1** (textes) : nommée « charte d'exemple » ; elle était déjà réglable par standard (chartes de nommage). Nom de constante conservé | aucun |
| S-4 | Format de repère « 12 » (sans sous-ensemble) imposé à tout nouvel ouvrage, commenté « charte ESB/RESO » | `genvar/session.py` (`nouveau`), `genvar/modele.py` (`format_repere`, `charte_12`), `sorep_web/serveur.py` (`_equipement_depuis` : sous-ensemble « 00 »), `genvar/inventaire.py` | c → b | **fait O1** (textes) : « format compact à 12 caractères, celui de l'exemple ». **O2** : longueur du sous-ensemble et longueur maximale du repère portées par la charte ; le format « 12 » des nouveaux ouvrages de la charte d'exemple reste figé (§ 6.6) | élevé si on change la valeur : non modifiée |
| S-5 | Plan mémoire par défaut (`PLAN_DEFAUT` : TR 100-499, TS 1000-1999…) | `genvar/modele.py` | c (déjà b) | conservé comme exemple ; déjà réglable par standard (brique plan d'adressage) | aucun |
| S-6 | Supervision TOPKAPI supposée (`Ouvrage.supervision = "TOPKAPI"`, `outils.SUPERVISION_DEFAUT`) et libellé 40 caractères | `genvar/modele.py`, `genvar/outils.py` | c / d | **plus tard** : la règle de 40 caractères est celle de l'outil TOPKAPI (d) ; le défaut d'un ouvrage sans champ doit rester TOPKAPI, sinon les anciens ouvrages changeraient de libellés. Un nouvel ouvrage prend la supervision de son standard (brique outils) | élevé si on change le défaut de la classe |
| S-7 | Automate « M580 » par défaut de la classe `Ouvrage` ; calcul du matériel « M340 retenu » si l'automate est absent ou inconnu | `genvar/modele.py`, `genvar/materiel.py` | c | **plus tard** : la fiche ouvrage n'impose aucun automate (vérifié par `test_identification_listes`) ; le défaut de classe ne sert qu'aux anciens fichiers. Le repli M340 du calcul est annoncé à l'utilisateur (« à vérifier ») | élevé si on change le défaut de classe (anciens ouvrages) |
| S-8 | Listes techniques livrées : types d'ouvrage d'eau potable (RV, SP…), sources Schneider / SOFREL / Siemens, protocoles, supervision TOPKAPI, IHM Vijeo Designer | `referentiel_ouvrage.py` (`TYPES_DEFAUT`, `SOURCES_DEFAUT`, …) | c / d | conservé comme socle d'exemple, déjà personnalisable par référentiel (lot 3) ; produits de constructeurs = d | aucun |
| N-1 | Format du nom d'une variable d'échange `FAMILLE_REPÈRE_CODE`, d'une E/S `POINT_REPÈRE_[ORGANE_]CODE`, d'une variable interne | `genvar/modele.py` (`generer`, `generer_points`, `generer_internes`) | b | **fait O2** (§ 6) : gabarits de la brique « nommage » du standard ; défaut identique à l'octet | élevé : moteur de génération |
| N-2 | Préfixes de familles TS_, TM_, TC_, TR_, RTR_, CP_ (référentiel) et de points ET_, ST_, EA_, SA_ (moteur) | catalogue (`genvar/data/catalogue_defaut.json`, champ `famille`), `genvar/modele.py` (`TYPES_POINT`, `_point_de`) | b | **fait O2** : préfixes par famille et par nature d'E/S dans la brique « nommage » (codes du référentiel inchangés) | élevé |
| N-3 | Longueur maximale d'un nom : 32 (`LONGUEUR_MAX_NOM`, « Control Expert ») | `genvar/modele.py`, `genvar/session.py`, `genvar/formats_appris.py` | d → b | **fait O2** : longueur fixée par le standard (`longueur_nom`, R-NOM-01) ; limite de la cible Control Expert (32) distincte, vérifiée par l'export (`genvar/cibles.py`) | moyen |
| N-4 | Longueur maximale d'un libellé : 40 (`LONGUEUR_MAX_LIBELLE`, « standard de supervision ») | `genvar/modele.py`, `genvar/session.py`, `genvar/outils.py` | b | **fait O2** : `longueur_libelle` du standard (proposition, R-VAR-10, saisie) ; limite de la cible TOPKAPI (40) signalée par l'export | moyen |
| N-5 | Caractères permis d'un nom `RE_NOM` (lettre puis lettres, chiffres, `_`) | `genvar/modele.py` | d | conservé (contrainte des outils cibles) | aucun |
| R-1 | Docstring du paquet : « outil … des régies ESB et RESO » | `genvar/__init__.py` | a | **fait O1** : « outil ouvert … indépendant des clients … les réglages livrés ne sont qu'un exemple » | aucun |
| R-2 | Mentions « référentiel SOREP », « à valider par SOREP », « format SOREP », « SOREP les reprend » | `genvar/modeles.py`, `genvar/modele.py`, `genvar/inventaire.py`, `genvar/session.py`, `genvar/existant.py`, `sorep_web/__init__.py`, `genvar/chemins.py` | a | **fait O1** : « référentiel métier », « OGIAS ». Note : la ligne « Issu du référentiel métier du type » n'est écrite que dans un **nouveau** modèle de supervision | aucun sur les ouvrages existants |
| R-3 | Dossier de données `SOREP/GenerateurVariables_Atelier`, variable `SOREP_DATA_DIR`, paquet `sorep_web` | `genvar/chemins.py`, `GUIDE_ADMINISTRATEUR.md` | conservé | **conservé** à l'identique (les installations existantes retrouvent leurs données) ; docstring : « nom historique, n'implique aucun client » | changer le nom perdrait les données : exclu |
| R-4 | Titre « ANALYSE DOCUMENTAIRE PDF — SOREP » du bilan de l'outil annexe d'analyse PL7 | `genvar/analyse_pdf_pl7.py` | a | **plus tard** : c'est une sortie, comparée aux résultats de `validation/pdf_pl7/` ; à renommer avec ces références | faible |
| R-5 | Référentiel livré (types PM, HV…, clés de signaux, règles) présenté comme « Référentiel SOREP livré » | `outils/documenter_referentiel.py`, `docs/REFERENTIEL.md` | c | **fait O1** : « Référentiel métier d'exemple livré avec OGIAS », avec la phrase « un EXEMPLE pour démarrer, pas une norme » ; documentation régénérée (seul l'en-tête change) | aucun |
| R-6 | Remarques du catalogue « élaborée par SOREP (§ 2.4) », « calculé par SOREP » | `genvar/data/catalogue_defaut.json` | c | **plus tard** (liste blanche du test O1) : modifier le catalogue change les données livrées et leur empreinte ; à reformuler à la prochaine révision publiée du référentiel d'exemple | faible |
| R-7 | Règles de nommage documentées « Charte OGIAS par défaut » | `outils/documenter_regles_nommage.py`, `REGLES_DE_NOMMAGE.md` | c | **fait O1** : « OGIAS livre seulement une charte d'EXEMPLE… ce n'est pas une norme » ; format des noms annoncé comme non encore réglable (O2) ; document régénéré | aucun |
| U-1 | Textes d'interface : « charte ESB / RESO » (aide du sous-ensemble, commentaires), en-têtes « Commune », « Régie » | `sorep_web/static/app.js` | a | **fait O1** : « format à 12 caractères », « Nom du lieu », « Regroupement » | aucun (aucun test d'interface ne lisait ces libellés) |
| U-2 | Premier lancement : rien ne dit que les réglages livrés sont un exemple | `app.js` (création d'ouvrage, Standards d'ingénierie) | — | **fait O1** : sous le choix du standard, « Exemple livré avec OGIAS, à copier et adapter : définissez votre propre standard… » (lien Outils › Standards d'ingénierie) ; en tête des Standards, un paragraphe « OGIAS est un outil ouvert… ». Aucune étape obligatoire ajoutée : le lieu d'exemple permet de créer un ouvrage tout de suite | aucun |
| D-1 | `LISEZ-MOI.md` : « Codification (charte ESB / RESO du 9 novembre 2026) », « Les 15 communes sont préremplies » | `LISEZ-MOI.md` | a | **fait O1** : section « Codification : un exemple, votre standard » | aucun |
| D-2 | Comptes rendus datés, CHANGELOG, `docs/historique/` (mentions ESB / RESO) | docs | conservé | **non réécrits** (historique) | — |
| D-3 | `docs/CAHIER_DES_CHARGES_V1.md` (« régies et intégrateurs de l'eau » : cible commerciale, générique) | docs | conservé | **non modifié** (empreinte vérifiée par `tests/test_references_v1.py`) | — |
| F-1 | Formats appris et adaptateurs : Control Expert (XSY/TXT), TOPKAPI 6.3 (SOFTLINK), SOFREL S4W, matériels Schneider / SOFREL / STB | `genvar/formats_*.py`, `genvar/data/materiel_*.json`, `genvar/data/gammes_livrees.json` | d | conservé (formats de constructeurs, pas un défaut client) | — |
| T-1 | Tests qui supposaient les 15 communes, l'exception Cachan, le nom « Standard initial » | `tests/` (§ 5) | — | **fait O1** : adaptés un par un, avec la raison dans le test | — |

## 3. Preuve : ouvrages existants inchangés

`tests/test_ouverture_o1.py::TestOuvragesAnciensIdentiques` calcule l'empreinte SHA-256 des sorties du moteur
(variables d'échange, E/S, variables internes, contrôles, repères, XSY à date fixée, TXT) pour trois ouvrages
anciens : l'exemple livré (`exemples/OGIAS_exemple_XTSTRV01.ouvrage.json`), une variante historique (lieu ATMS,
sous-ensemble dans le repère, lieu dans le nom) et une variante au format compact « 12 » (lieu MRGS). Les empreintes
ont été relevées sur le commit `7b65850` (copie de travail séparée, même fonction) et sont identiques après le lot.

## 4. Ce qui restait figé après O1 et plan du lot O2 (nommage des variables)

Plan d'origine, conservé pour mémoire ; ce qui a été réalisé (et ce qui en diffère) est au § 6.

### 4.1 Où se construisent les noms aujourd'hui

- **Repère** d'un équipement : `genvar/modele.py`, `Ouvrage.prefixe`, `repere`, `repere_nom` (l. ~245-280) ; pour une
  charte client, `genvar/charte.py` (`prefixe`, `repere`, `decouper`). `repere_nom` retire le lieu si
  `lieu_dans_le_nom` est faux. Le format « 12 » (`charte_12`) retire le sous-ensemble.
- **Variable d'échange** : `genvar/modele.py`, `generer` (l. ~577-632) : `nom = f"{fam}_{rep_nom}_{code}"`, où `fam`
  est la famille du signal du référentiel (TS, TM, TC, TR, RTR, CP) et `code` son code.
- **E/S physique** : `generer_points` (l. ~635-705) : `nom = f"{es}_{rep_nom}_{suffixe}"`, `es` ∈ ET, ST, EA, SA
  (`TYPES_POINT`), `suffixe = suffixe_physique(s)` (organe + code, ou `suffixe_es` du référentiel en cas de collision) ;
  même construction pour `v.nom_es` dans `generer` (l. ~620-626).
- **Variable interne** : `generer_internes` (l. ~710-730) : `f"{fam}_{rep_nom}_{code}"`.
- **Libellé de supervision** : `libelle_propose` (l. ~560) : `"<repère court> — <information>"`, limité par
  `outils.libelle_max` (40 pour TOPKAPI).
- **Contrôles** : `controler` (R-NOM-01, `LONGUEUR_MAX_NOM` = 32, `RE_NOM`), `coherence.py` (R-VAR-10, collisions),
  `session.py` (l. ~2283 libellé, ~3470 nom d'E/S), `formats_appris.py` (l. ~734).

### 4.2 Brique « nommage des variables » du standard (proposition)

Une cinquième famille de briques, `nommage`, choisie par standard et **copiée dans l'ouvrage** à sa création comme les
autres (un ouvrage n'est jamais modifié quand le standard évolue) :

```json
{"ident": "nommage-exemple", "nom": "Nommage d'exemple OGIAS",
 "modeles": {"echange": "{famille}_{repere}_{code}", "es": "{point}_{repere}_{suffixe}",
             "interne": "{famille}_{repere}_{code}"},
 "prefixes": {"familles": {"TS": "TS", "TM": "TM", "TC": "TC", "TR": "TR", "RTR": "RTR", "CP": "CP"},
              "points": {"ET": "ET", "ST": "ST", "EA": "EA", "SA": "SA"}},
 "separateur": "_", "casse": "conserver",
 "longueur_max": {"Control Expert": 32, "TOPKAPI": null}, "libelle_max": {"TOPKAPI": 40},
 "collisions": "signaler"}
```

- **Jetons** : `{famille}`, `{point}`, `{repere}` (repère dans le nom, selon `lieu_dans_le_nom`), `{repere_complet}`,
  `{lieu}`, `{ouvrage}`, `{sous_ensemble}`, `{equipement}` (type + numéro), `{code}`, `{suffixe}`, `{organe}`,
  texte fixe. Un modèle est validé à la saisie (jetons connus, au moins `{repere}` ou `{equipement}` et `{code}` ou
  `{suffixe}` pour garantir l'unicité, caractères permis par `RE_NOM` une fois remplacés).
- **Préfixes par famille et par nature** : table de correspondance (ex. `TS` → `DI`, `ET` → `I`), vide = la famille.
- **Séparateur** et **casse** (`conserver`, `majuscules`) appliqués à l'assemblage.
- **Longueur maximale par outil cible** : contrôle R-NOM-01 paramétré par l'outil de l'ouvrage (automate,
  supervision) ; la limite de l'outil (d) reste un plancher non contournable.
- **Collisions** : le moteur ne renomme jamais ; deux noms identiques sont signalés (règle existante), avec la clé
  `suffixe_es` du référentiel comme aujourd'hui.

### 4.3 Rétro-compatibilité exacte

- Le **défaut** est la brique « Nommage d'exemple OGIAS » ci-dessus, dont la sortie doit être **identique à l'octet**
  à celle d'aujourd'hui : les empreintes de `tests/test_ouverture_o1.py` servent de garde-fou, à étendre aux autres
  exports (TOPKAPI, Excel, cartes d'E/S).
- Un ouvrage **sans** brique `nommage` (tous les ouvrages existants) garde le chemin de code actuel, comme pour la
  charte (`de_ouvrage` renvoie `None` pour la charte d'exemple) : aucune migration, aucun renommage.
- Un ouvrage « Existant » (repris d'un programme automate) ne voit jamais ses noms recalculés (règle inchangée).
- La brique est exportable en package comme les autres (empreinte, provenance, périmètre du référentiel).

### 4.4 Autres réglages restant figés après O1

Format « 12 » des nouveaux ouvrages de la charte d'exemple (S-4), sous-ensemble sur 2 caractères pour toutes les
chartes (`charte._segment`), longueur maximale d'un repère 32 (`LONGUEUR_MAX_REPERE`), défauts de classe
`Ouvrage.automate` et `Ouvrage.supervision` (S-6, S-7), titre de l'analyse PDF (R-4), remarques du catalogue (R-6).

## 5. Tests adaptés (justification)

| Test | Changement | Raison |
|---|---|---|
| `tests/test_lieux_communes.py` | 15 communes → lieu d'exemple + intégrité de `COMMUNES_HISTORIQUES` ; repère sur EXPL ; regroupement libre (au lieu du refus d'une régie inconnue) ; suppression de l'exemple ; ORLY déclaré avant usage | L-1, L-3 ; même couverture (liste, repère, ajout, refus, migration v1 inchangée, suppression, ancienne valeur) |
| `tests/test_charte_codes_lieux.py` | Cachan hors de la table des codes par règle ; exception vérifiée avec une exception posée par le test ; `COMMUNES_HISTORIQUES` ; ORLY déclaré pour le doublon HTTP | L-4 ; migrations des codes du 6 novembre inchangées |
| `tests/test_identification_listes.py` | 15 lieux → `[LIEU_EXEMPLE]` | L-1 |
| `tests/test_interface_web.py` | liste HTTP : le seul lieu EXPL, aucun regroupement ESB/RESO ; le lieu de l'essai (XTSZ) est déclaré par l'API | L-1 |
| `tests/test_confirmation_fiche_ouvrage.py`, `tests/test_codification_ogias.py` | lieu MRGS → lieu fictif XTST déclaré dans `setUp` | L-1 (le lieu n'est plus livré) ; mêmes assertions |
| `tests/test_standards.py` | nom « Exemple OGIAS » ; doublon de nom de brique testé sur « Plan mémoire d'exemple » | S-1, S-2 |
| `tests_web/test_coque_bureau.py` | texte attendu « Exemple OGIAS » | S-1 |
| `tests/test_ouverture_o1.py` (nouveau) | installation neuve, installation existante, standard d'exemple, ouvrages anciens à l'octet, non-régression des motifs client | lot O1 |
| `tests/test_standards.py` (`test_bibliotheque_initiale`) | `emplois_briques` compte aussi `nommage:nommage-exemple` | lot O2 : cinquième famille de briques, employée par le standard livré |
| `tests/test_ouverture_o2.py` (nouveau) | empreintes de toutes les sorties (noms, contrôles, XSY, TXT, E/S, classeurs, TOPKAPI, télétransmission) de cinq ouvrages, gabarits, cibles, standards, codification | lot O2 |
| `tests_web/test_coque_bureau.py` (`test_charte_de_nommage_construite_dans_ogias`) | la charte se compose par le parcours guidé (boutons « Suivant », « + Texte fixe ») au lieu de l'ancien formulaire d'un seul tenant ; mêmes réglages, mêmes repères et noms attendus | lot O3 : un seul parcours de création du format |
| `tests/test_ouverture_o3.py`, `tests_web/test_format_repere.py` (nouveaux) | catalogue, validation, compatibilité à l'octet (empreintes O1 et O2), listes de valeurs, repères et noms produits, R-OUV-07, aucun renommage, import d'inventaire, limite de cible, parcours dans le navigateur | lot O3 |

## 6. Lot O2 réalisé (08/12/2026) : nommage des variables et codification réglables

Décision de l'utilisateur : « le standard fixe sa longueur, l'export signale ».

### 6.1 Brique « Nommage des variables » (`genvar/nommage.py`)

Cinquième famille de briques (`standards.CHOISISSABLES`), copiée dans l'ouvrage à sa création comme les autres. Contenu :
`modeles` (`echange`, `es`, `interne`), `prefixes` (`familles`, `points` ; famille absente = son code), `separateur`
(`_` ou aucun), `casse` (`conserver`, `majuscules`, `minuscules`), `longueur_nom` (8 à 32, plafond fixé le 08/12), `longueur_libelle` (10 à 60, plafond fixé le 08/12 ; anciennement 10 à
255). Écart avec le plan du § 4.2 : un gabarit ne contient PAS le séparateur ; c'est une suite de champs et de texte
fixe, joints par le séparateur (comme les segments d'une charte), ce qui rend le séparateur réellement réglable.
Champs : `{famille}`, `{point}`, `{repere}`, `{repere_complet}`, `{lieu}`, `{ouvrage}`, `{sous_ensemble}`,
`{equipement}`, `{code}`, `{organe}`, `{suffixe}` (les trois derniers seulement pour les E/S, `{point}` aussi).
Validation (`nommage.controler`, messages en français) : champ inconnu ou hors de sa nature, champ en double, accolade
non fermée, texte fixe non alphanumérique (séparateur écrit dans le gabarit), unicité garantie (`{repere}` /
`{repere_complet}` / `{equipement}` et `{code}` / `{suffixe}`), préfixes (famille inconnue, forme), puis noms produits
pour deux pompes fictives : longueur du standard, caractères (R-NOM-02), noms en double sans tenir compte de la casse.

### 6.2 Rétro-compatibilité

Brique livrée « Nommage d'exemple OGIAS » (`nommage-exemple`, socle). Un ouvrage sans brique ou au nommage d'exemple
prend le chemin de code d'avant (`nommage.de_ouvrage` renvoie `None`), comme la charte d'exemple. Fichier de standards
d'avant O2 : la brique d'exemple est ajoutée à la bibliothèque EN MÉMOIRE (rien n'est écrit à la lecture) ; un
standard sans brique `nommage` suit le nommage d'exemple (révision, emplois, écarts en tiennent compte). Empreintes de
toutes les sorties de cinq ouvrages relevées sur le commit d3e9692 (`tests/test_ouverture_o2.py`), identiques après
le lot, avec ou sans la brique d'exemple copiée ; empreintes du lot O1 inchangées.

### 6.3 Limites des cibles (`genvar/cibles.py`)

Longueur du standard (recette : R-NOM-01, R-VAR-10, saisie d'un libellé, ajout d'une E/S, formats appris) et limite
du logiciel cible sont distinctes. Control Expert (XSY complet, XSY et TXT des E/S) : un nom de plus de 32 caractères
rendrait le fichier inimportable ; l'export est refusé avec la liste des noms et la longueur du standard (jamais de
troncature). TOPKAPI : avertissement non bloquant (libellés de plus de 40 caractères, et ceux écrits raccourcis à 60
dans le `.$$t`, écriture d'avant conservée pour l'identité à l'octet), transmis par l'en-tête
`X-OGIAS-Avertissements` et affiché par l'interface. Classeurs Excel, modèles de livrables, formats appris : aucune
limite de cible connue, rien à signaler au-delà de la recette.

### 6.4 Codification des équipements

Charte : longueur du sous-ensemble 1 à 4 (2 par défaut ; contrôles R-OUV-05, saisie, import d'inventaire), longueur
maximale du repère 8 à 32 (`longueur_max_repere`, absente = 32). Le nommage d'un ouvrage équipé ne change jamais :
appliquer un standard au nommage différent est refusé, comme pour la charte.

### 6.5 Interface

Outils › Standards : bibliothèque « Nommages des variables », fenêtre « Nouveau nommage des variables… » (gabarits,
séparateur, casse, longueurs, préfixes, aperçu contrôlé par le serveur `/api/standards/nommage-apercu`), choix du
nommage dans un standard ; charte : longueur maximale du repère (la longueur du sous-ensemble se saisit sur son
segment). Message d'avertissement après un export qui dépasse la limite de sa cible.

### 6.6 Reste à faire (non traité en O2)

- Numéro d'équipement sur 2 chiffres et code d'équipement de 4 caractères (`repere_fin`, R-EQ-06) : figés.
- Format « 12 » imposé aux nouveaux ouvrages de la charte d'exemple (S-4) : inchangé.
- Noms génériques des aperçus d'adoption de référentiel (`adoption.noms`, « <repère> ») et mnémoniques des modèles de
  supervision (`session.informations`) : toujours au format d'exemple (affichage seulement).
- Le texte `.$$t` TOPKAPI reste écrit sur 60 caractères au plus (désormais signalé) : décider s'il faut refuser.
- Les avertissements de cible ne sont pas repris dans le journal de la génération groupée ni du dossier de recette.
- Import de package : une brique de nommage est contrôlée (`nommage.controler`) ; un package exporté avant O2 est
  inchangé (pas de brique `nommage`).
- Aucune capture du manuel n'a été refaite pour la nouvelle fenêtre.

## 7. Supervision choisie par ouvrage (08/12/2026)

OGIAS ne dépend d'aucun constructeur. `genvar/cibles.py` décrit désormais les supervisions connues
(`SUPERVISIONS`) : PcVue (nom de variable 255 caractères, branche comprise), InTouch/AVEVA (nom 128, commentaire 160,
versions récentes) et TOPKAPI (libellé 40, inchangé). Une supervision non décrite n'impose rien. Le choix reste libre
par ouvrage ; la limite du nom apparaît dans les contraintes de l'ouvrage. Non établi en ligne : limites TOPKAPI du nom
et du libellé au-delà de la valeur relevée, limite de libellé PcVue. À confirmer sur les manuels des versions utilisées.

### 7.1 Plafond commun de 32 caractères (08/12/2026)

Décision : un nom de variable ou un repère fait 32 caractères au plus, quel que soit le standard. C'est le plus petit
plafond commun aux cibles (Control Expert, anciennes versions d'InTouch). Le standard règle sa longueur de 8 à 32 ;
le libellé reste réglé séparément. Les limites supérieures de PcVue (255) et d'InTouch récent (128) ne servent plus
de plafond : elles restent décrites dans le catalogue à titre d'information.

### 7.2 Plafond du libellé de supervision : 60 caractères (08/12/2026)

Le libellé se règle de 10 à 60 caractères (40 par défaut, inchangé). 60 est le texte que le fichier TOPKAPI écrit déjà :
plus aucun libellé n'y est raccourci en silence. L'avertissement TOPKAPI reste à 40. Réserve : les anciennes versions
d'InTouch (≤ 9.x) n'acceptent que 50 caractères de commentaire (source non officielle).

## 8. Lot O3 réalisé (08/12/2026) : le client compose le format de son repère

Demande de l'utilisateur : dans « Nouveau standard », le client compose son format en choisissant dans une LISTE
COMPLÈTE de segments (lieu, unité, fonction, équipement…) ; une fois défini, le format s'applique (repères, noms,
exports).

### 8.1 Catalogue des segments (`genvar/charte.py`, `CATALOGUE`)

| Segment | Partie | Longueur réglable | Caractères | Valeur |
|---|---|---|---|---|
| Lieu | ouvrage | 1 à 8 | lettres/chiffres | liste des lieux (inchangée) |
| Site / installation | ouvrage | 1 à 8 | au choix | liste du client ou saisie contrôlée |
| Unité de process | ouvrage | 1 à 6 | au choix | liste ou saisie |
| Zone / atelier | ouvrage | 1 à 6 | au choix | liste ou saisie |
| Ligne / train / file | ouvrage | 1 à 3 | au choix | saisie ou liste |
| Fonction / procédé | ouvrage | 1 à 6 | lettres, lettres/chiffres | liste ou saisie |
| Niveau / étage | ouvrage | 1 à 3 | au choix | saisie ou liste |
| Type d'ouvrage | ouvrage | 1 à 8 | au choix | liste des types (inchangée) |
| Numéro d'ouvrage | ouvrage | 1 à 4 | chiffres | proposé par OGIAS |
| Année du lot de travaux | ouvrage | 2 ou 4 | chiffres | saisie |
| Texte fixe | les deux | 1 à 8 | lettres/chiffres | écrit dans la charte |
| Sous-ensemble | équipement | 1 à 4 | lettres/chiffres | déclaré dans l'ouvrage |
| Famille / fonction d'équipement | équipement | 1 à 4 | lettres, lettres/chiffres | table famille → types, figée dans la charte |
| Code du type d'équipement | équipement | 2 | — | référentiel métier |
| Numéro d'équipement | équipement | 2 à 4 | chiffres | numérotation d'OGIAS (01 → 001) |
| Code et numéro d'équipement | équipement | 4 | — | motif du référentiel (inchangé) |

Non retenu : la révision documentaire (elle change au fil des indices, un repère doit rester stable). Chaque segment a
une longueur EXACTE : le repère se relit sans séparateur (import d'inventaire) et sa longueur se calcule d'avance.
Les six segments historiques gardent exactement leur forme enregistrée (`HISTORIQUES`).

### 8.2 Valeurs

- Segments d'ouvrage élargis : valeurs portées par l'ouvrage (`Ouvrage.segments`, clé absente du fichier quand elle
  est vide : un ouvrage existant s'écrit à l'octet comme avant). Saisies sur la fiche de l'ouvrage (création et
  modification), contrôlées par le motif de la charte et, pour une valeur de liste, par la liste du client.
- Listes de valeurs par segment : généralisation des lieux (`sorep_web/referentiel_ouvrage.py`, clé
  `valeurs_segments` du fichier de l'Atelier, communes à tous les standards et référentiels comme les lieux). Clé
  absente : listes vides, rien n'est écrit à la lecture. Gestion : « Gérer les listes » (un onglet par segment
  employé) et import collé « CODE;Libellé » tout ou rien (`importer`, route `/api/listes-ouvrage/importer`).
- Famille d'équipement : table famille → types d'équipement FIGÉE dans la charte (copiée dans l'ouvrage) ; changer la
  liste commune ne renomme donc jamais un équipement. Un type absent de la table est signalé (R-OUV-07).

### 8.3 Validation (`charte.controler`, messages en français)

Segment inconnu, segment en double (hors texte fixe), longueur hors bornes, caractères non permis, source inconnue,
table de familles vide ou type rangé dans deux familles ; repère identifiable : l'ouvrage contient son type ou son
numéro, l'équipement « code et numéro » OU « code du type » ET « numéro » (jamais les deux formes à la fois) ;
longueur de l'exemple ≤ longueur maximale de la charte ≤ 32 (plafond commun du 08/12). Bilan lisible des contrôles
réussis (`charte.bilan`), avec un avertissement si le séparateur (« - », « . ») ne peut entrer dans un nom de
variable (R-NOM-02). Nouvelle règle R-OUV-07 « Repère non conforme à la charte composée » : segment d'ouvrage manquant
ou mal formé, type sans famille, numéro trop long, repère plus long que la charte.

### 8.4 Compatibilité

Charte d'exemple, chartes enregistrées avant O3 (normalisation identique, vérifiée), ouvrages existants : mêmes
repères, noms et exports ; empreintes SHA-256 des lots O1 et O2 inchangées (`tests/test_ouverture_o3.py` les
recalcule). Fichier des standards et fichier des listes relus sans écriture. Un ouvrage équipé ne change jamais de
charte (règle du 19/11 inchangée) ; changer un segment d'un ouvrage équipé demande la même confirmation que le lieu.

### 8.5 Interface

Outils › Standards › « Nouveau standard… » › « Composer le format du repère… » (aussi « Nouvelle charte de
nommage… ») : parcours en quatre étapes (remplacé au lot O7 par un composeur sur un seul écran, § 12) — segments (catalogue complet, cases à cocher, partir d'une charte existante
ou d'un format vide), ordre et longueurs (flèches, longueur, caractères, liste ou saisie, séparateur, longueur
maximale), listes de valeurs (aperçu des listes, import collé, table des familles), aperçu et enregistrement (nom,
bilan des contrôles). Aperçu contrôlé par le serveur à chaque changement. À l'enregistrement, le format est retenu dans
le standard en cours (nom et autres choix conservés). La fiche d'un ouvrage créé selon ce standard demande les
segments du format et affiche le repère en direct.

### 8.6 Restes et questions (non tranchés)

Les trois premiers points sont tranchés par l'utilisateur et réalisés au lot O4 (§ 9).

- Unicité inter-ouvrages : un même lieu + type + numéro reste réservé quelle que soit la charte (décision du 19/11) ;
  deux ouvrages RV01 de deux unités différentes ne peuvent donc pas coexister avec le même lieu. À trancher.
- Le lieu reste obligatoire à la création, même si la charte ne le contient pas (comportement du 19/11).
- Un séparateur « - » ou « . » produit des noms de variables refusés (R-NOM-02) : signalé, pas interdit.
- Les segments élargis ne sont pas des champs du gabarit de nommage (`{repere}` les contient déjà).
- La saisie champ par champ (`/api/definir`) ne couvre pas les segments élargis (la fiche les enregistre).
- Aucune nouvelle capture du manuel PDF ; le PDF n'est pas régénéré.

## 9. Lot O4 réalisé (08/12/2026) : unicité, lieu facultatif, noms conformes à la norme

Trois décisions de l'utilisateur sur les restes du lot O3 (§ 8.6).

### 9.1 Unicité d'un ouvrage sur tous les segments

`charte.cle_unicite(c, ouvrage)` : couples (segment, valeur) de TOUS les segments d'ouvrage de la charte (lieu, site,
unité, zone, ligne, fonction, niveau, type, numéro, année, texte fixe), triés. Charte d'exemple (ou ouvrage sans
standard) : lieu + type + numéro, exactement la clé d'avant. Le registre (`projets.FicheProjet.cle_unicite`, retirée
de la réponse de l'accueil) porte la clé de chaque ouvrage selon SA charte. À la création ou la modification
(`fiche_ouvrage`), un ouvrage est refusé si son repère est déjà employé (règle d'avant) ou si sa clé est celle d'un
autre ouvrage, archives comprises. Le numéro proposé (`/api/numero-ouvrage`, paramètres `seg_<segment>` envoyés par
la fiche) suit la même clé, hors numéro. Deux RV01 de deux unités différentes coexistent ; un ouvrage d'une charte
composée et un ouvrage de l'exemple aux mêmes lieu + type + numéro n'ont pas la même clé (segments différents) ;
deux chartes aux mêmes segments (séparateurs différents) partagent leurs clés.

### 9.2 Lieu facultatif

`charte.lieu_requis(c)` : vrai pour l'exemple et toute charte qui contient un segment lieu, faux sinon. Endroits
revus : fiche ouvrage (création, modification, message), unicité, numéro proposé, recette R-OUV-01 et R-OUV-02
(`modele.controler` : un lieu vide est accepté, un lieu saisi reste contrôlé), enregistrement automatique et nom du
fichier (`Ouvrage.identifie`), ajout d'équipement (un ou en série), message de l'import d'inventaire
(`charte.decouper`), interface (`lieuRequis`, `lieuAccepte`, `ouvrageIdentifie` dans app.js : « Lieu
(facultatif) », état de l'étape Ouvrage, ajout d'équipement). Exports, listes et chemins : le lieu n'y est qu'une
valeur affichée (colonne « Lieu » vide, jeton `{lieu}` omis comme un segment vide) ; les fichiers d'un ouvrage portent
son repère. Inchangés et toujours sous lieu obligatoire : chemins propres à la charte d'exemple (import d'inventaire
OGIAS, `inbound/validation._ogias`, `inventaire.appliquer` qui déduit le lieu d'un repère à 12 ou 14 caractères).

### 9.3 Noms conformes aux règles d'un identifiant (IEC 61131-3, Control Expert)

`genvar/identifiants.py` (sources documentées dans le module) : lettres ASCII, chiffres et « _ » seulement (le tiret
« - » est refusé par Control Expert, le point désigne un champ de structure, accents non supposés) ; une lettre en
tête ; ni « __ » ni « _ » final ; 32 caractères ; mots réservés (liste prudente de 227 mots : mots-clés, types
élémentaires et génériques, opérateurs IL, qualificatifs SFC, fonctions et blocs standard, types propres à Control
Expert), comparés sans tenir compte de la casse ; unicité sans tenir compte de la casse. Application :

- (a) brique de nommage : séparateur « - », « . », espace refusés avec un message qui dit pourquoi ; préfixes et texte
  fixe du gabarit (lettres et chiffres, préfixe commençant par une lettre) ; exemples produits contrôlés par les
  règles complètes, mots réservés compris ;
- (b) recette : R-NOM-02 (message qui cite le caractère ou la règle), R-NOM-03 sans tenir compte de la casse, nouvelle
  règle **R-NOM-06** « Nom égal à un mot réservé du langage » ; mêmes refus pour les formats appris
  (`formats_appris._controler_noms`) ; collisions entre ouvrages (R-NOM-04/05) sans tenir compte de la casse ;
- (c) saisies qui entrent dans un nom : codes des listes, sous-ensembles, texte fixe de charte, codes d'E/S propres :
  déjà limités à des lettres majuscules et chiffres ASCII (vérifié, inchangé) ;
- repères : une charte au séparateur « - » ou « . » reste enregistrable (son bilan le dit clairement), mais un
  standard dont la charte et le nommage produiraient ensemble un nom refusé est REFUSÉ
  (`nommage.verifier_avec_charte`, appelé par `standards._assembler` à la création et à la révision) : séparateur du
  repère repris par `{repere}`, ou repère commençant par un chiffre placé en tête du nom. Le message dit quoi changer ;
  le repère n'est jamais transformé. Libellés des séparateurs de charte : « (interdit dans les noms de variables) ».

### 9.4 Compatibilité

Charte et nommage d'exemple inchangés ; empreintes SHA-256 des lots O1 et O2 inchangées (`tests/test_ouverture_o4.py`
les recalcule, comme `_o3`). Un ouvrage existant qui violerait une règle nouvelle (ex. charte copiée au séparateur
« - ») est ouvert, ses noms sont signalés (R-NOM-02), son fichier et ses repères ne changent pas (testé). L'écriture
XSY (`formats_control_expert`) garde sa règle plus large (jeu étendu de Control Expert) pour ne refuser aucun export
existant ; la recette, elle, signale.

### 9.5 Tests et restes

`tests/test_ouverture_o4.py` : chaque règle d'identifiant, liste des mots réservés, séparateurs, préfixes et texte
fixe refusés, standard refusé (séparateur, chiffre en tête) ou accepté (nommage sans repère), R-NOM-02/03/06,
formats appris, clé d'exemple inchangée, unicité étendue et numéro proposé, lieu facultatif de bout en bout (création,
équipement, recette, modification, export), lieu obligatoire avec segment lieu, compatibilité à l'octet. Aucun test
existant modifié.

Restes : une valeur de segment saisie sur la fiche qui commencerait par un chiffre alors que le repère est en tête du
nom n'est pas refusée à la saisie (signalée par R-NOM-02 à la recette ; le standard ne la laisse passer que si
l'exemple de la charte commence par une lettre). La longueur d'un nom produite par une charte longue reste signalée
(R-NOM-01, export Control Expert), pas refusée au standard (décision du lot O2). Pas de nouvelle capture du manuel.

## 10. Lot O5 réalisé (09/12/2026) : finitions de l'ouverture

Décisions de l'utilisateur du 09/12 sur les restes des lots O2 à O4 (§ 6.6, § 8.6, § 9.5).

### 10.1 Valeur de segment en tête d'un nom : refusée dès la saisie

Avant : signalée seulement par R-NOM-02 à la recette. Désormais, une valeur qui produirait un nom de variable
commençant par un chiffre est **refusée** avec un message en français qui cite le nom produit, la règle (une lettre en
tête, IEC 61131-3, Control Expert) et quoi changer. Règle (`nommage.nom_en_tete`, `nommage.refus_en_tete`) : on
fabrique les noms d'exemple de l'ouvrage (deux pompes fictives, toutes natures) en donnant aux AUTRES segments une
valeur de lettres et au segment saisi sa valeur ; si un nom commence par cette valeur et par un chiffre, elle est en
tête du nom (repère en tête du gabarit, ou champ `{lieu}`, `{ouvrage}`, `{site}`… en tête), quel que soit l'ordre de
saisie. Le lieu n'est en tête que s'il entre dans le nom (`lieu_dans_le_nom`). Nommage d'exemple : `{famille}` en
tête, aucune valeur n'est jamais refusée (comportement d'avant inchangé). Endroits :

- fiche de l'ouvrage (création, brouillon, modification) : lieu, type, numéro et segments élargis, selon la charte et
  le nommage du standard choisi (création) ou copiés dans l'ouvrage (`_charte_cible`, `_nommage_cible`) ;
- `/api/definir` : lieu, code et numéro d'ouvrage, segments élargis (§ 10.3) ;
- listes de valeurs (lieux, types d'ouvrage, listes des segments, ajout, modification du code, import collé tout ou
  rien) : les listes étant communes à tous les standards, un code commençant par un chiffre est refusé dès qu'UN
  standard actif place ce segment en tête du nom (`standards.refus_valeur_liste`, `nommage.segments_en_tete`, avec
  et sans lieu dans le nom). Le message nomme le standard.

Un ouvrage ou une liste existants ne sont jamais modifiés : une valeur déjà enregistrée dans l'ouvrage reste acceptée
quand la fiche est réenregistrée sans la changer (signalée par R-NOM-02), un code déjà présent dans une liste y reste.

### 10.2 Écriture XSY non resserrée (décision)

`formats_control_expert` garde sa règle plus large (jeu étendu de Control Expert) : aucun export qui passait n'est
refusé. Seules la recette (R-NOM-02, R-NOM-03, R-NOM-06) et la saisie (§ 10.1) appliquent les règles strictes. Aucun
changement de code.

### 10.3 `/api/definir` et les segments élargis

`champ` peut valoir `site`, `unite`, `zone`, `ligne`, `fonction`, `niveau` ou `annee` (`charte.SEGMENTS_LIBRES`).
Contrôles identiques à la fiche (`_definir_segment`) : segment demandé par la charte de l'ouvrage, motif (longueur,
caractères), valeur de la liste du client pour un segment « liste » (mise en majuscules), valeur en tête d'un nom
(§ 10.1), confirmation `confirmer_changement` quand l'ouvrage a des équipements (le repère change), unicité d'un ouvrage
créé sur tous les segments (`_controler_unicite`, extrait de la fiche sans changement), valeur obligatoire d'un ouvrage
créé. La valeur est rangée dans `Ouvrage.segments` (`Session.definir_segments`) puis l'ouvrage est enregistré. Les
autres champs de `/api/definir` gardent leurs contrôles d'avant.

### 10.4 Segments élargis, champs du gabarit de nommage

Nouveaux champs `{site}`, `{unite}`, `{zone}`, `{ligne}`, `{fonction}`, `{niveau}`, `{annee}`
(`nommage.JETONS_SEGMENTS`), permis dans les trois natures ; valeur portée par l'ouvrage. Validation de la brique :
comme les autres champs (inconnu, en double, noms d'exemple : `{annee}` en tête est refusé, toujours un chiffre).
Valeurs d'aperçu fictives : USI, U1, ZA, A, POM, R1, 26. Au standard (`verifier_avec_charte`) : un champ dont la charte
n'a pas le segment serait toujours vide, le standard est refusé avec un message clair. Aperçu : la fenêtre « Nouveau
nommage des variables… » liste ces champs à part, avec leur aide, et propose « Aperçu avec le format » (charte de la
bibliothèque) ; le serveur (`/api/standards/nommage-apercu`, paramètre `charte`) calcule l'aperçu selon ce format et
dit d'avance le refus qu'aurait un standard qui les associe. Gabarits existants et sorties inchangés (aucun n'emploie
ces champs ; empreintes O1/O2 identiques).

### 10.5 Avertissements de cible dans les dossiers

`cibles.prendre(session)` relève les avertissements laissés par chaque export et `cibles.refus_de_cible` reconnaît un
refus dû à la limite d'une cible. Génération groupée : chaque pièce produite porte ses avertissements (« Limite du
logiciel cible : … » dans le motif du CSV et du HTML), chaque refus Control Expert (noms de plus de 32 caractères) y
figure déjà comme motif ; le journal HTML a une section « Limites des logiciels cibles », pièce par pièce (ou « Aucun
dépassement… »). Dossier de recette : même reprise dans le tableau des pièces et une section « Limites des logiciels
cibles » du sommaire ; le manifeste porte `limites_cibles`. Dans les deux cas l'interface reçoit la liste
(`X-OGIAS-Avertissements`). Le XSY de la génération groupée passe d'abord par le contrôle de la recette : sur un
ouvrage aux noms trop longs, il peut être refusé par ce contrôle (erreurs de recette) avant la limite de la cible,
comme avant ; le dossier de recette, qui appelle l'export directement, reprend le refus de la cible.

### 10.6 Mots réservés : liste à relire

La liste reste volontairement large (décision du 09/12). Elle est définie dans `genvar/identifiants.py`
(`MOTS_RESERVES`, 227 mots, comparés sans tenir compte de la casse, appliqués à un nom COMPLET seulement : R-NOM-06,
brique de nommage, formats appris). Sources consultées : IEC 61131-3 éd. 2 (2003) § 2.1.2, § 2.1.3 et annexe C
« Mots-clés » ; éd. 3 (2013) § 6.1.2, § 6.1.3 et annexe « Mots-clés réservés » ; EcoStruxure Control Expert,
« Langages de programmation et structure, manuel de référence », annexe « Mots-clés réservés » et chapitre « Syntaxe
des identificateurs ». La liste n'a pas été confrontée à une installation de Control Expert : **à relire par
l'utilisateur** : mots manquants, et mots peut-être acceptés par Control Expert comme nom de variable, à vérifier en
particulier pour les mots d'une ou deux lettres (`D`, `L`, `N`, `P`, `S`, `R`, `DT`) et les noms de fonctions (`LEN`,
`MID`…).

- **Mots-clés du langage (texte structuré, déclarations, POO de l'éd. 3)** (100) : `ACTION`, `END_ACTION`, `ARRAY`, `OF`, `AT`, `CASE`, `ELSE`, `END_CASE`, `CONFIGURATION`, `END_CONFIGURATION`, `CONSTANT`, `EN`, `ENO`, `EXIT`, `FALSE`, `TRUE`, `F_EDGE`, `R_EDGE`, `FOR`, `TO`, `BY`, `DO`, `END_FOR`, `FUNCTION`, `END_FUNCTION`, `FUNCTION_BLOCK`, `END_FUNCTION_BLOCK`, `IF`, `THEN`, `ELSIF`, `END_IF`, `INITIAL_STEP`, `STEP`, `END_STEP`, `NOT`, `MOD`, `AND`, `OR`, `XOR`, `PROGRAM`, `WITH`, `END_PROGRAM`, `READ_ONLY`, `READ_WRITE`, `REPEAT`, `UNTIL`, `END_REPEAT`, `RESOURCE`, `ON`, `END_RESOURCE`, `RETAIN`, `NON_RETAIN`, `RETURN`, `STRUCT`, `END_STRUCT`, `TASK`, `TRANSITION`, `FROM`, `END_TRANSITION`, `TYPE`, `END_TYPE`, `VAR`, `END_VAR`, `VAR_INPUT`, `VAR_OUTPUT`, `VAR_IN_OUT`, `VAR_TEMP`, `VAR_EXTERNAL`, `VAR_ACCESS`, `VAR_CONFIG`, `VAR_GLOBAL`, `WHILE`, `END_WHILE`, `CLASS`, `END_CLASS`, `INTERFACE`, `END_INTERFACE`, `METHOD`, `END_METHOD`, `NAMESPACE`, `END_NAMESPACE`, `USING`, `EXTENDS`, `IMPLEMENTS`, `PUBLIC`, `PRIVATE`, `PROTECTED`, `INTERNAL`, `FINAL`, `ABSTRACT`, `OVERRIDE`, `THIS`, `SUPER`, `REF`, `REF_TO`, `NULL`, `CONTINUE`, `OVERLAP`, `PROPERTY`, `END_PROPERTY`.
- **Types de données élémentaires et génériques (dont EBOOL, propre à Control Expert)** (46) : `BOOL`, `EBOOL`, `SINT`, `INT`, `DINT`, `LINT`, `USINT`, `UINT`, `UDINT`, `ULINT`, `REAL`, `LREAL`, `TIME`, `LTIME`, `DATE`, `LDATE`, `TIME_OF_DAY`, `TOD`, `LTOD`, `DATE_AND_TIME`, `DT`, `LDT`, `STRING`, `WSTRING`, `CHAR`, `WCHAR`, `BYTE`, `WORD`, `DWORD`, `LWORD`, `ANY`, `ANY_DERIVED`, `ANY_ELEMENTARY`, `ANY_MAGNITUDE`, `ANY_NUM`, `ANY_REAL`, `ANY_INT`, `ANY_UNSIGNED`, `ANY_SIGNED`, `ANY_DURATION`, `ANY_BIT`, `ANY_CHARS`, `ANY_STRING`, `ANY_CHAR`, `ANY_DATE`, `ANY_ARRAY`.
- **Opérateurs du langage IL (dont les variantes conditionnelles de Control Expert) et qualificatifs d'action SFC** (39) : `LD`, `LDN`, `ST`, `STN`, `S`, `R`, `S1`, `R1`, `ANDN`, `ORN`, `XORN`, `ADD`, `SUB`, `MUL`, `DIV`, `GT`, `GE`, `EQ`, `NE`, `LE`, `LT`, `JMP`, `JMPC`, `JMPCN`, `CAL`, `CALC`, `CALCN`, `RET`, `RETC`, `RETCN`, `N`, `P`, `P0`, `P1`, `D`, `DS`, `L`, `SD`, `SL`.
- **Fonctions et blocs fonctions standard** (42) : `ABS`, `SQRT`, `LN`, `LOG`, `EXP`, `SIN`, `COS`, `TAN`, `ASIN`, `ACOS`, `ATAN`, `EXPT`, `MOVE`, `SHL`, `SHR`, `ROL`, `ROR`, `SEL`, `MAX`, `MIN`, `LIMIT`, `MUX`, `TRUNC`, `LEN`, `LEFT`, `RIGHT`, `MID`, `CONCAT`, `INSERT`, `DELETE`, `REPLACE`, `FIND`, `SR`, `RS`, `R_TRIG`, `F_TRIG`, `CTU`, `CTD`, `CTUD`, `TP`, `TON`, `TOF`.

### 10.7 Interface, manuel et tests

Interface : fenêtre du nommage (champs des segments, aperçu avec un format). Manuel : `outils/construire_manuel.py`
prend désormais aussi la capture du parcours « Composer le format du repère » (`12_format_repere.png`, étape 4 :
bilan et aperçu, format fictif site + unité + type + numéro, famille + code + numéro) et de la fenêtre du nommage
(`13_nommage_variables.png`) ; toutes les captures et `MANUEL_UTILISATEUR.pdf` sont régénérées. Tests :
`tests/test_ouverture_o5.py` (refus en tête : règle, fiche, valeur déjà enregistrée, lieu, `/api/definir`, listes et
import ; `/api/definir` des segments ; champs du nommage, standard refusé, noms produits, interface ; journal de la
génération groupée et dossier de recette ; liste des mots réservés de ce paragraphe ; empreintes O1/O2). Aucun test
existant modifié, supprimé ou ignoré.

Restes : la longueur d'un nom produite par une charte longue reste signalée (R-NOM-01, export Control Expert), pas
refusée au standard (décision du lot O2). Le texte `.$$t` TOPKAPI reste écrit sur 60 caractères au plus (signalé).


## 11. Lot O6 : décisions du 09/12/2026

- Liste des 227 mots réservés (§ 10.6) : validée telle quelle par l'utilisateur.
- Un code commençant par un chiffre reste refusé pour tous les standards dès qu'un standard actif place ce segment en
  tête du nom (refus strict des listes communes).
- Le lieu de `/api/definir` est aligné sur les segments de la charte : confirmation si l'ouvrage a des équipements et
  contrôle d'unicité d'un ouvrage créé (`tests/test_ouverture_o6.py`).

## 12. Lot O7 réalisé (09/12/2026) : composeur du format du repère sur un seul écran

Retour de l'utilisateur après essai sous Windows : le parcours en quatre étapes (deux colonnes de cases à cocher) était
« une usine à gaz, illisible pour un opérateur » ; l'aperçu devait être EN TEMPS RÉEL et EN GRAND.

### 12.1 Pratiques de codification consultées (recherche du 09/12/2026)

| Pratique | Structure retenue | Ce que nous en retenons |
|---|---|---|
| KKS (VGB, centrales ; « Kraftwerk-Kennzeichensystem ») | niveaux 0 à 3 : installation → système → unité d'équipement → composant, de gauche à droite du plus grand au plus petit | lecture par niveaux, du lieu vers l'équipement ; longueur exacte de chaque niveau |
| AKZ (Anlagenkennzeichnung, SIMATIC PCS 7 / COMOS) | hiérarchie technologique en dossiers imbriqués ; un niveau désigné « zone » | le repère suit la hiérarchie de l'installation ; noms bornés en longueur |
| ISA-88 / IEC 61512 (modèle physique) | entreprise → site → zone → cellule de procédé → unité → module d'équipement → module de commande | segments « site », « zone », « unité » du catalogue ; un modèle « site + unité + fonction + équipement » |
| ISA-5.1 (instrumentation) | [zone]-lettres de fonction-numéro de boucle-[suffixe], ex. 12-FC-135A ; tirets facultatifs | préfixe de zone facultatif, code de fonction puis numéro ; séparateur au choix (le tiret reste interdit dans un nom de variable, § 9.3) |
| ISO/IEC 81346 (ex-IEC 61346) | aspects préfixés : fonction « = », produit « - », emplacement « + », type « % » (2022) | un repère combine où (emplacement) et quoi (fonction, produit) ; OGIAS n'emploie pas les signes préfixes (interdits dans les noms) |
| Repérage des ouvrages d'eau (SANDRE, pratique des exploitants) | station / site → ouvrage (réservoir, poste…) → équipement | modèles « site + type + numéro » et « lieu + type + numéro » |
| Schneider (Control Expert, EcoStruxure) | aucune convention de repère imposée trouvée pour PES ; identifiants IEC 61131-3 | rien de plus que les règles d'identifiant déjà appliquées (§ 9.3) |

Sources : VGB/KKS, présentations publiques du KKS (documents de projet, non normatifs) ; Siemens SCE « PCS 7 Plant
hierarchy » (supports de formation V7 à V9) ; ISA-88 (Wikipédia et résumés Yokogawa) ; ANSI/ISA-5.1-2024 (résumés
ANSI, control.com) ; IEC 81346-1 éd. 2 (2022, sommaires IEC/VDE/DIN) ; SANDRE, référentiel des systèmes de traitement
des eaux usées. Les textes normatifs complets n'ont pas été consultés : à vérifier avant d'en faire une norme client.
Ce que nous en retenons : 1) un repère se lit par NIVEAUX, du plus grand au plus petit (site → unité → fonction →
équipement → numéro) ; 2) chaque bureau d'études part d'un MODÈLE connu qu'il ajuste ; 3) la légende de chaque niveau
doit être visible ; 4) la longueur de chaque niveau est fixe.

### 12.2 Composeur sur un seul écran (`sorep_web/static/app.js`, `modaleFormatRepere`)

- En haut, toujours visible (collé en haut de la fenêtre sur un écran de bureau) : GRAND aperçu du repère, segments
  séparés et colorés (repère de l'ouvrage / suite pour un équipement), légende courte sous chacun (« Site · Unité ·
  Fonction · N° ouvrage… »), séparateur affiché, jauge « n / 32 caractères » ; puis le repère de l'ouvrage, celui de
  l'équipement d'exemple (« pompe n° 1 ») et le nom de variable obtenu avec le nommage d'exemple. Recalculé par le
  serveur à CHAQUE clic (et 80 ms après une frappe), sans bouton ; seule la dernière réponse s'affiche.
- Modèles en un clic (`charte.MODELES`) : « Simple : type + numéro » (RV01PM01), « Site + type + numéro »
  (USI_RV_01_PM01), « Exemple OGIAS » (XTSTRV01PM01), « Lieu + type + numéro + sous-ensemble » (XTSTRV0100PM01),
  « Site + unité + fonction + équipement (type KKS / ISA-88) » (USI_12_POM_01_PM_001) ; le modèle reconnu est marqué.
  « Ou reprendre un format de la bibliothèque » reste possible.
- Segments en pastilles, une rangée pour l'ouvrage, une pour l'équipement : glisser-déposer ou flèches ← →, « − » /
  « + » pour la longueur, croix pour retirer, liste « + Ajouter un segment… » (segments absents, texte fixe) ;
  séparateur en boutons (aucun, « _ », « - », « . » avec la mention « interdit dans les noms »).
- Format incomplet : message orangé « Format à compléter » (le message de validation, inchangé) et bouton « Compléter
  automatiquement : ajouter le code et le numéro d'équipement (ex. PM01) » (`charte.completer`) ; plus aucun refus
  rouge pendant la composition. Format complet : « prêt à enregistrer » et, repliés, contrôles réussis et description.
- Réglages avancés repliés : longueur maximale, caractères et origine (liste / saisie) de chaque segment, listes de
  valeurs (import collé), table des familles (ouverte d'elle-même quand elle est vide).
- Pied : nom du format et « Enregistrer le format » (un clic ; un refus du serveur s'affiche dans la fenêtre).
- Thèmes clair et sombre, largeur de bureau (1440) et étroite (390, aperçu non collé, pastilles et tableau repliés) :
  vérifiés par captures Playwright à l'échelle 2 ; seuls les jetons de couleur existants sont employés.

### 12.3 Une seule source de vérité (`genvar/charte.py`, `sorep_web/serveur.py`)

Ajouts sans effet sur l'existant : `COURTS` (légendes), `EXEMPLE_LIBELLE`, `MODELES` / `modeles()` / `modele_de()`,
`segment_neuf()` (réglages par défaut d'un segment ajouté, transmis à l'interface par `charte_meta.neufs`),
`decomposer()` (segments du grand aperçu, même pour un format incomplet : « ? » pour un segment mal réglé),
`completer()` (complétion proposée, jamais appliquée sans clic). `/api/standards/charte-apercu` garde ses clés et
ajoute `partiel`, `exemple_libelle`, `noms`, `avis_noms` (refus qu'aurait un standard avec le nommage d'exemple, dit
d'avance), `modele` ; en cas de refus, `partiel` et `completer`. `charte.controler`, le catalogue, les règles R-NOM-*,
les plafonds 32/60, l'unicité et les fichiers sont inchangés ; empreintes O1/O2 identiques
(`tests/test_ouverture_o7.py`).

### 12.4 Tests et restes

`tests/test_ouverture_o7.py` (modèles valides et reconnus, segments neufs, aperçu partiel, complétion, réponses du
serveur, interface sans règle recopiée, jetons, empreintes O1/O2). `tests_web/test_format_repere.py` : même format et
même résultat qu'au lot O3 composés sur un seul écran, plus deux essais (aperçu changé à chaque clic : modèle,
longueur, flèche, séparateur, glisser-déposer, retrait ; chaque modèle appliqué, complétion automatique, nom manquant,
enregistrement). Adaptés (gestes seulement, mêmes attentes) : `test_format_repere.test_composer_le_format_puis_creer_un_ouvrage`
et `test_coque_bureau.test_charte_de_nommage_construite_dans_ogias` (le parcours en quatre étapes n'existe plus). Aucun
test supprimé ni ignoré. Manuel : capture `12_format_repere.png` refaite (modèle « site + unité + fonction »).

Restes : le glisser-déposer se fait dans une même rangée (ouvrage ou équipement), pas d'une rangée à l'autre (un
segment n'appartient qu'à une partie). Les modèles sont livrés par OGIAS ; des modèles propres au client (au-delà des
formats de la bibliothèque) ne sont pas prévus.

## 13. Lot O8 réalisé (09/12/2026) : référentiel et standards modifiables FACILEMENT

Demande : « le référentiel pourra être exporté, modifié puis importé ; il pourra également être modifié directement dans
OGIAS, et ça doit être FACILE à modifier. Pareil pour les standards. »

### 13.1 Audit (avant le lot)

| Besoin | Référentiel métier | Standards d'ingénierie |
|---|---|---|
| Export Excel | oui (`referentiel_excel`, `OGIAS-REFERENTIEL-1`), bouton « Exporter vers Excel » | **non** |
| Import contrôlé | oui, mais **seulement depuis un brouillon** (bouton caché dans « Autres actions » puis au ruban) ; erreurs par onglet/ligne, aperçu, intégration au brouillon | **non** |
| Édition dans l'outil | oui, mais **une fenêtre par signal** (« Modifier », « + Ajouter… ») : aucune cellule modifiable, aucune annulation, pas de filtre des lignes | **non** : « Nouvelle version… » ne fait que **choisir** des briques existantes ; changer une plage ou un gabarit exige de créer une brique complète dans une fenêtre, puis une version |
| Listes de valeurs | « Gérer les listes » (fiche ouvrage), une valeur à la fois | idem, hors du standard |
| Garde-fous | brouillon → contrôle → publication motivée ; ouvrages figés | briques immuables, versions motivées, ouvrages figés |

Manquait donc : aller-retour Excel des standards ; édition en place des deux ; boutons visibles ; import du
référentiel sans créer d'abord un brouillon à la main.

### 13.2 Standards en Excel (`genvar/standards_excel.py`)

- Classeur `OGIAS_standard_<nom>_v<n>_<date>.xlsx` : Lisez-moi (format, identifiant, version, **empreinte**, règles),
  Standard (nom, description, motif, noms des briques), Format du repère (réglages + un segment par ligne, **ID
  segment** stable gris, ordre, longueur, caractères, origine, texte fixe, Supprimer), Familles d'équipement, Nommage
  des variables (gabarits, séparateur, casse, plafonds, préfixes), Plan d'adressage, Chaîne d'outils, Listes de
  valeurs (**ID valeur** « groupe:code »), Valeurs (listes des menus déroulants). En-têtes en français, aide par
  réglage, listes déroulantes (validations de données).
- Import : `lire` refuse un classeur étranger, une formule, une macro ; chaque erreur cite « onglet, ligne n » ; un ID
  inconnu ou un segment absent sans « Supprimer : Oui » bloque. `analyser` réemploie `charte.controler` (et
  `charte._segment` ligne par ligne), `nommage.controler` (plafonds 32 / 60), `controler_plages`,
  `controler_decalage`, `nommage.verifier_avec_charte`, `standards.refus_valeur_liste`. Rien n'est écrit.
- Différences : brique par brique, valeur de liste par valeur ; alertes : empreinte d'export périmée, nom de brique
  changé sans contenu, valeur absente du classeur (gardée).
- Application (`appliquer_modifications`) : seulement avec `confirmer: true` et l'empreinte de l'aperçu, sans erreur
  de lecture, après une nouvelle analyse identique ; nouvelles briques (nom donné, ou « <standard> v<n> »), puis
  **nouvelle version** (motif ≥ 5 caractères) ou **nouveau standard** (obligatoire pour l'exemple livré) ; listes
  ensuite ; tout ou rien. Jamais d'écrasement : un nom de brique déjà pris par un autre contenu est refusé ; une
  brique identique de la bibliothèque est reprise.

### 13.3 Édition facile dans OGIAS (`sorep_web/static/app.js`)

- Standards : bouton **« Modifier ce standard »** → éditeur plein écran (onglets par brique ; cellules en place ;
  ↑ ↓, « Retirer », « + Ajouter un segment… » ; « + Ajouter une valeur » ; « Supprimer » confirmé, ligne barrée,
  « Rétablir » ; recherche ; **« Annuler la dernière modification »** ; « Composer avec le grand aperçu… » réutilise
  le composeur O7 en partant du format en cours). Chaque saisie part au serveur (`edition_apercu`, 250 ms) : le pied
  (collé en bas) affiche erreurs, « n changement(s) prêt(s) », différences, et **un seul bouton** « Enregistrer la
  version n » / « Créer le standard ». Seul le pied est redessiné : la saisie garde le focus. Quitter avec des
  changements demande confirmation.
- Référentiel (brouillon) : tableaux E/S et informations fonctionnelles **en place** (information, présence, option,
  type logique, logique) par la modification élémentaire `editer` existante, enregistrée à la sortie de la cellule ;
  ligne d'ajout en pied de tableau (famille, code, information, Entrée) ; « Supprimer » confirmé ; pile
  d'annulation (modification, ajout, suppression) ; filtre des lignes ; focus rendu après chaque enregistrement.
  « Modifier » devient « Détails… » (tous les champs).
- Boutons visibles **« Exporter pour modifier (Excel) »** et **« Importer le fichier modifié »** sur les deux écrans
  (standard sélectionné, éditeur, bandeau et ruban du référentiel, y compris en révision publiée).

### 13.4 Compatibilité, tests et restes

Aucune donnée réécrite à la lecture ; standard livré, briques, ouvrages et sorties inchangés ; empreintes O1/O2
identiques ; composeur O7 inchangé (4ᵉ paramètre facultatif). Tests : `tests/test_ouverture_o8.py` (aller-retour,
erreurs par onglet et ligne sans écriture, plafonds, recouvrement, classeur étranger ou avec formule, absence ≠
suppression, confirmation et empreinte, nom pris, éditeur, référentiel depuis la révision publiée, compatibilité,
jetons de couleur), `tests_web/test_edition_facile.py` (éditeur de standard en place et enregistrement, quitter sans
enregistrer, référentiel en place / ajout / suppression / annulation ; captures clair et sombre). Les attentes des
tests existants sont inchangées (identifiants des boutons conservés).

Restes / questions métier :
1. Référentiel : l'édition en place couvre les signaux ; règles, modèles et types restent en fenêtres (« Détails… »).
2. Les listes de valeurs sont communes à tous les standards : les modifier depuis un standard les change pour tous
   (dit à l'écran). Faut-il des listes propres à chaque standard ?
3. Un classeur importé d'un standard inconnu sur ce poste crée un nouveau standard ; faut-il plutôt passer par les
   packages (`Échanger des packages`) entre postes ?

## 14. Lot O9 réalisé (09/12/2026) : cahier de recette entrées-sorties et matériel automatismes (Word et PDF)

Demande : « Le cahier de recette FAT et SAT doit être exporté en Word et PDF, avec la possibilité de le personnaliser
avec l'ajout d'un logo, et il doit être synthétique et bien structuré. En plus ça doit s'appeler “Cahier de recette
entrées-sorties et matériel automatismes”, car on ne teste pas le fonctionnel mais plutôt les entrées-sorties et le
matériel automatismes qui est déclaré. Ça se fait en usine. Le vrai cahier de test FAT et SAT se fait à partir d'une
analyse fonctionnelle. »

### 14.1 Audit (avant le lot)

| Élément | Avant | Après |
|---|---|---|
| Nom | « Cahier d'essais FAT / SAT », « Essais en atelier / sur site » | **« Cahier de recette entrées-sorties et matériel automatismes »** (FAT · recette en usine, SAT · recette sur site) : code (`essais.TITRE`, `NATURES`), écran, classeur, génération groupée, manuel |
| Formats | classeur Excel seulement (sommaire + une feuille par équipement) | **Word (.docx) et PDF**, plus le classeur, renommé « classeur de report » (format inchangé) |
| Périmètre | non dit | dit partout : vérification des E/S et du matériel **déclarés** ; **pas un test fonctionnel** (cahier de test issu de l'analyse fonctionnelle : hors périmètre) ; règles conservées : conformité documentaire ≠ preuve fonctionnelle, exports non qualifiés |
| Matériel | absent du cahier | tableau compact : racks, alimentation, processeur (double largeur fusionnée), communication, cartes (voies utilisées / total), cases C / NC |
| Personnalisation | aucune | logo, entreprise, client, couleur d'accent, pied de page ; réglages du **poste** |

### 14.2 Ce qui est livré

- `genvar/cahier_recette.py` : contenu unique du cahier (`contenu`) mis en page par `cahier_recette_docx.py` (WordprocessingML
  écrit sans bibliothèque, comme `export_xlsx`) et `cahier_recette_pdf.py` (ReportLab). Structure : page de garde
  (logo, entreprise, titre exact, FAT/SAT, encadré de périmètre, identification : ouvrage, client, automate,
  standard, référentiel, indice et empreinte, référence `CR-ES-<ouvrage>-<FAT|SAT>-<indice>`, identifiant de
  génération, date ; visas rédigé / vérifié / accepté), sommaire (PDF : numéros de page ; Word : champ TOC mis à
  jour par F9), 1. objet et périmètre (tableau de 7 lignes courtes), 2. matériel déclaré, 3. entrées-sorties par
  équipement (N°, nom + identifiant d'essai, désignation, nature, adresse, carte, voie, C / NC / SO, visa ; SAT :
  registre Modbus et libellé supervision ; légende « à vérifier » une seule fois), 4. réserves (non-conformités et
  points « à refaire » déjà connus + lignes vierges), 5. synthèse et signatures. En-tête (logo ou entreprise, titre,
  FAT/SAT, référence) et pied (texte personnalisé ou titre + référence, « Page X / Y ») à partir de la page 2. A4
  portrait, marges 12 mm, tableaux à largeur fixe de 186 mm, en-têtes de tableau répétés, lignes insécables.
- Chaque édition Word ou PDF passe par `essais_reference.generer` : **document de référence figé**, identifiants
  stables `FAT-<équipement>-<clé>-<point>` (registre inchangé), classeur conservé ; le journal chaîné reçoit
  « édition Word » / « édition PDF » avec l'empreinte du fichier remis (`tracer_edition`). Le cahier imprimé porte
  l'identifiant de génération. Les résultats déjà reportés sont pré-cochés ; une adresse changée depuis l'essai
  remet le point à blanc et le porte en réserve (« à refaire »).
- `genvar/personnalisation.py` : `<dossier de données>/Personnalisation/cahier_recette.json` et `logo.png`. Logo :
  PNG ou JPEG (signature et décodage), 1 Mo, 16 à 4000 px de côté (lus dans l'en-tête avant décodage), puis
  **réécrit en PNG** (métadonnées retirées, 1200 px au plus) ; recontrôlé à chaque lecture. Texte : longueurs
  bornées (80 / 80 / 120), aucun caractère de contrôle ; couleur `#RRGGBB`, texte d'en-tête de tableau blanc ou encre
  selon la luminance. Rien n'est envoyé hors du poste.
- Serveur : exports `cahier_recette_{fat|sat}_{docx|pdf}` (dans `EXPORTS_A_EFFET` : jamais lancés par un simple
  lien), types MIME Word et PDF ; `GET /api/personnalisation` (réglages + aperçu du logo en `data:`),
  `POST /api/personnalisation/action` (`enregistrer`, `logo`, `retirer_logo`). Nom des fichiers :
  `<ouvrage>_cahier_recette_es_materiel_<FAT|SAT>.<xlsx|docx|pdf>`.
- Écran Recette et livrables : section « Cahier de recette entrées-sorties et matériel automatismes » avec le
  périmètre, boutons **Cahier de recette (Word)**, **Cahier de recette (PDF)**, **Classeur de report (Excel)**,
  **Reporter un cahier rempli…** par nature, et **Personnaliser (logo, nom)…** (champs, téléversement et retrait du
  logo, aperçu simplifié de la page de garde, papier blanc dans les deux thèmes : jetons `--o-papier`).

### 14.3 Bibliothèques

PDF : **ReportLab 5.1.3** (BSD-3-Clause, pur Python) et sa dépendance **Pillow 13.0.0** (MIT-CMU), qui sert aussi au
contrôle du logo ; `charset-normalizer` était déjà livré. Choix : production directe du PDF, sans Word ni
LibreOffice installé, reproductible (`invariant`), polices standard du PDF (aucun fichier de police embarqué ; un
caractère hors Windows-1252 est remplacé lisiblement, « ? » en dernier recours). Word : aucun ajout (XML écrit à la
main ; python-docx et lxml évités). Versions épinglées dans `requirements-runtime.lock` et `requirements-ci.lock`
(Pillow 12.3.0 écarté : vulnérabilités connues, corrigées en 13.0.0) ; `pip-audit --strict` : aucune vulnérabilité
connue. Portable : `construire_portable.py` installe le verrou runtime (roues Windows `pillow-13.0.0-cp312-win_amd64`
et `reportlab-5.1.3-py3-none-any` disponibles) et vérifie désormais `import PIL, reportlab` dans le runtime isolé ;
audit des données d'un runtime simulé (roues Windows) : 0 détection. `LICENCES_TIERCES.md` à jour.

### 14.4 Compatibilité

- Identifiants techniques inchangés : natures `FAT` / `SAT`, clés `<équipement>|<clé>`, identifiants d'essai,
  colonnes « Clé OGIAS (ne pas modifier) » et « Identifiant d'essai (ne pas modifier) », libellé « Identifiant de
  génération », exports `essais_fat` / `essais_sat`, dossier `05_Essais/` de la génération groupée.
- Reprise d'un cahier réimporté : toujours comparé à **sa** référence initiale, même après des éditions Word / PDF
  postérieures (test). Un document de référence existant garde son ancien titre (il n'est jamais réécrit).
- Le classeur de report gagne une ligne « Périmètre » au sommaire et son titre change ; ni les colonnes ni la lecture
  ne changent. Les sorties d'exports XLSX, XSY, TXT, TOPKAPI et les empreintes O1 / O2 sont identiques.
- **Ancien dossier de recette (zip + `00_sommaire.html`)** : conservé tel quel et fonctionnel. C'est le dossier des
  **livrables** (équipements, E/S, cartes, variables, formats cibles avec empreintes), pas le cahier de recette : il
  n'est ni renommé ni remplacé ; il n'embarque pas le cahier Word / PDF (pour ne pas créer de documents de
  référence à chaque dossier ni changer ses pièces).

### 14.5 Tests adaptés (justification)

| Test | Changement | Justification |
|---|---|---|
| `tests/test_referentiels_lot6.py::test_cahier_sans_reference_inchange` | phrase « Reporter ensuite le cahier : Recette et livrables > **Cahier de recette entrées-sorties et matériel automatismes**. » au lieu de « > Essais. » | le mode d'emploi du classeur cite le chemin d'écran, renommé à la demande de l'utilisateur ; le test vérifie toujours la même chose (pas de colonne d'identifiant ni de génération sans référence) |

Aucun test supprimé ni ignoré. Nouveaux : `tests/test_ouverture_o9.py` (20 essais : titre exact, périmètre, aucun
texte fonctionnel hors mentions du périmètre, structure Word et PDF, en-tête / pied / « Page X / Y » / sommaire,
mêmes octets pour le même contenu, identifiants stables identiques au classeur, reprise comparée à la référence
initiale, journal, pré-cochage et réserves, logo présent / absent / refusé (vide, texte, GIF, PNG tronqué, trop petit,
trop grand, trop lourd, SVG), JPEG et transparence réécrits en PNG, réglages contrôlés, routes et exports du
serveur, dépendances épinglées et embarquées, interface) et
`tests_web/test_coque_bureau.py::test_cahier_de_recette_word_pdf_et_personnalisation` (boutons visibles,
téléchargements Word et PDF, logo refusé puis accepté avec aperçu, logo dans le Word, retrait).

### 14.6 Restes et questions métier

1. Regroupement des E/S : par équipement (comme le classeur et les identifiants). Faut-il, pour la FAT en usine, une
   variante **par carte puis voie** (ordre de câblage) ?
2. Réglages du **poste** : faut-il aussi un logo / client par **standard** ou par **ouvrage** (client différent d'un
   ouvrage à l'autre) ? Aujourd'hui le champ « Client » est celui du poste.
3. SAT : contrôle de présence du matériel repris ; faut-il un tableau matériel propre au site (armoire, télégestion,
   alimentation secourue) hors catalogue OGIAS ?
4. La génération groupée (« Tous les livrables ») contient les classeurs de report, pas encore le Word / PDF.
5. Sommaire Word : les numéros de page s'affichent après « Mettre à jour le champ » (F9) dans Word ; le PDF les porte
   directement.

Points 1 à 4 tranchés par l'utilisateur et réalisés au lot O10 (§ 15).

## 15. Lot O10 réalisé (09/12/2026) : cahier de recette regroupé par carte, logo par client, matériel du site

Décisions de l'utilisateur sur les questions du § 14.6 : (1) FAT regroupable **par carte puis par voie** (ordre de
câblage), en plus du regroupement par équipement, réglage simple dans l'écran de recette, valable en Word, PDF et
Excel, sans changer les identifiants d'essai ni la comparaison à la référence initiale ; (2) le logo, le nom du
client, la couleur et le pied de page appartiennent au **client** : chargés une seule fois là où l'on trouve sa
version (référentiel), repris automatiquement par le cahier de chaque ouvrage, réglages du poste en repli ; (3) SAT :
tableau du **matériel propre au site** enregistré avec l'ouvrage ; (4, ajout) le zip « Tous les livrables » contient
le cahier en **Word et PDF** en plus des classeurs.

### 15.1 Audit (avant le lot)

| Élément | Avant (O9) | Après (O10) |
|---|---|---|
| Regroupement des E/S | par équipement seulement | réglage « Regrouper par : équipement / carte et voie » (FAT), enregistré dans l'ouvrage ; Word, PDF et classeur suivent |
| Logo, client, couleur, pied | réglages du **poste** pour tous les ouvrages | **fiche client** du référentiel (une fois par client) ; poste = repli (Atelier, ouvrage sans fiche) ; entreprise toujours du poste |
| Matériel du site (SAT) | absent | tableau modifiable sur place, enregistré dans l'ouvrage, repris dans le cahier SAT |
| « Tous les livrables » | classeurs de report seulement | classeur + Word + PDF par nature, **une seule référence par nature** |

### 15.2 Regroupement par carte et voie (`genvar/recette_ouvrage.py`)

- `Ouvrage.recette` (nouvelle clé facultative, **omise** de l'ouvrage enregistré quand elle est vide : un ouvrage
  existant relu puis réenregistré sans changement garde les mêmes octets). `regroupement_fat` = `equipement` (défaut, non
  écrit) ou `carte` ; le réglage ne vaut que pour la FAT (la SAT regroupe les variables par équipement).
- `grouper(points, mode)` : `equipement` = ordre historique ; `carte` = tri (carte, voie, repère, nom), cartes en ordre
  naturel (0.2 avant 0.10), points sans carte en fin (« Sans carte »). Les identifiants d'essai
  `FAT-<équipement>-<clé>-<point>` sont calculés comme avant ; seul l'ordre et l'en-tête de groupe changent.
- Document de référence : chaque essai garde sa feuille (déjà au lot 6) ; la référence porte `regroupement: carte`
  seulement hors défaut (référence par équipement octet pour octet inchangée). La reprise compare toujours par
  identifiant à **la** référence initiale : un cahier édité par carte puis réimporté après repassage par équipement
  et un classeur par équipement édité avant
  le passage par carte restent chacun comparés à leur propre référence, sans écart (test).
- Classeur : en mode carte, une feuille par carte (« Carte 0.2 »), colonne « Équipement » ajoutée, ligne
  « Regroupement » au sommaire ; Word / PDF : tableau à 9 colonnes (N°, Voie, Nom, Équipement, Désignation, Nat.,
  Adresse, C/NC/SO, Visa) sous chaque en-tête de carte (référence et nature de la carte), ligne « Regroupement des
  E/S » en identification.

### 15.3 Fiche client (`genvar/fiche_client.py`) : emplacement et versionnement

- **Où** : `Referentiel/clients/<identifiant>/fiche_client/fiche.json` + `logo.png`, dans le dossier du référentiel
  du client — c'est là que l'on trouve sa version (Outils › Gérer les référentiels, action **Fiche client…**, badge
  « logo vN » / « fiche vN » dans la colonne Client). Le **nom du client** est le champ `client` du registre (pas de
  doublon) ; la fiche porte la couleur, le pied de page et le logo.
- **Versionnée avec le référentiel, hors des révisions publiées** : compteur de version propre à la fiche + entrée
  « fiche client » au journal chaîné du référentiel (empreinte SHA-256 du contenu, logo compris) ; rien n'est écrit si
  le contenu ne change pas. Justification : mettre le logo dans une révision publiée imposerait brouillon, contrôle
  et publication pour changer une image, et ferait bouger l'empreinte des révisions, référence contractuelle des
  ouvrages et des cahiers (lot 6) ; une donnée de présentation ne doit pas modifier une référence d'ingénierie.
- **Reprise** : `pour_ouvrage(ouvrage)` lit, au moment d'éditer, la fiche du référentiel de l'ouvrage ; sans fiche
  (ou ouvrage de l'Atelier, qui n'en a pas), les réglages du poste (O9). L'édition est tracée avec la source et
  l'empreinte de la présentation (`tracer_edition(..., personnalisation=…)`). Aucun ouvrage n'est réécrit.
- **Contrôles** : logo comme au lot O9 (PNG / JPEG, 1 Mo, 16 à 4000 px, réécrit en PNG sans métadonnées, 1200 px
  au plus, recontrôlé à chaque lecture et rattaché à la fiche par son empreinte) ; couleur `#RRGGBB` ; pied borné ;
  référentiel archivé : fiche en lecture seule. **Rien n'est envoyé hors du poste.**
- Remplacer / retirer le logo / supprimer la fiche (avec confirmation) dans la même fenêtre ; « Personnaliser (logo,
  nom)… » de l'écran Recette dit d'où vient la présentation de l'ouvrage ouvert et ouvre la fiche.

### 15.4 Packages d'échange (`genvar/packages.py`)

- Export : l'élément référentiel porte `fiche_client` (`entree`, `logo`, `empreinte`) **seulement** si une fiche
  existe (package sans fiche : identique à avant). Contrôle du contenu à la lecture : format, empreinte, logo
  re-normalisé (un logo piégé — SVG, PNG tronqué, mauvaise empreinte — refuse le package), jamais pour l'Atelier.
- Aperçu : `nouvelle` (importée), `identique`, `différente` (**conservée, aucun écrasement**, motif affiché) ; un
  référentiel identique dont seule la fiche est nouvelle passe en « mise à jour » (importer / ignorer). Écriture dans
  la transaction du package, journal « fiche client » (« Fiche client vN reçue du package … »).
- Limite : un OGIAS antérieur à ce lot refuse un package qui contient une fiche (entrées non rattachées à un élément
  qu'il connaît) ; un package sans fiche reste lisible partout.

### 15.5 Matériel propre au site (SAT)

- `Ouvrage.recette["materiel_site"]` : lignes {désignation (obligatoire, 120), repère (40), fabricant / référence
  (80), quantité (entier 1 à 9999, 1 par défaut), observation (200)} ; lignes vides ignorées, 200 lignes au plus,
  caractères de contrôle refusés. Lecture tolérante (une ligne abîmée est ignorée, rien n'est réécrit).
- Écran Recette, carte SAT : « Saisir / Modifier le matériel du site… » (tableau modifiable sur place, ajout et
  retrait de ligne), **Vider le tableau…** avec confirmation ; enregistrement annulable (Ctrl Z, « réglage du cahier
  de recette »). Routes `POST /api/recette/action` (`regroupement`, `materiel_site`, `vider_materiel_site`).
- Cahier SAT : sous-tableau « Matériel propre au site (hors catalogue OGIAS) » en section 2 (Word, PDF) et feuille
  « Matériel site » du classeur (avec colonnes Constat / Remarque à remplir). Ces constats ne sont **pas** repris par
  « Reporter un cahier rempli… » (pas d'identifiant d'essai : question métier ci-dessous).

### 15.6 Génération groupée

`PIECES` gagne `cahier_recette_{fat|sat}_{docx|pdf}` après chaque classeur. `cahier_recette.editer_jeu` produit
classeur, Word et PDF à partir d'**un seul** `essais_reference.generer` par nature (mis en cache pendant la
génération) : le zip contient 2 documents de référence (FAT, SAT) au lieu de 6. Le journal de génération porte
« Identifiant de génération X : classeur, Word et PDF de la même édition (un seul document de référence) » ; un
refus (aucun point) est motivé une fois pour les trois pièces de la nature.

### 15.7 Compatibilité

- Empreintes O1 / O2 et exports XLSX, XSY, TXT, TOPKAPI inchangés (tests existants verts) ; ouvrages existants lus
  sans écriture (`recette` absente = défaut) ; référence et classeur par équipement identiques à O9 ; ouvrage de
  l'Atelier : cahier identique à O9 (réglages du poste).
- Aucun test existant modifié, supprimé ni ignoré. Nouveaux : `tests/test_ouverture_o10.py` (19 essais :
  regroupement et stabilité des identifiants, reprise de classeurs des deux regroupements, fiche client et versions,
  journal, archivé, Atelier refusé, reprise par l'ouvrage et repli poste, packages avec fiche nouvelle / identique /
  différente et logo piégé refusé, matériel du site contrôlé, génération groupée 2 références / 6 pièces et refus
  motivé, routes, interface) et `tests_web/test_recette_o10.py` (fiche client via Gérer les référentiels puis
  téléchargement Word avec le logo ; regroupement, matériel du site ajouté / modifié / vidé ; captures clair et
  sombre). Manuel : capture 18 « Fiche client », captures 16 et 17 régénérées.

### 15.8 Restes et questions métier

1. Fiche **différente** à l'import d'un package : conservée sans écrasement. Faut-il proposer « remplacer par celle
   du package » (avec confirmation) ?
2. Le PNG réécrit dépend de la version de Pillow : deux postes de versions différentes peuvent voir une même fiche
   comme « différente » (sans conséquence : conservée).
3. Un OGIAS antérieur refuse un package contenant une fiche client : diffuser cette version avant d'échanger des
   référentiels avec fiche.
4. SAT : les constats du matériel du site ne sont pas reportés dans OGIAS ; faut-il des identifiants d'essai pour
   ces lignes ?
5. Le regroupement est un réglage de l'ouvrage (partagé par tous les postes qui l'ouvrent) ; le faut-il par défaut
   au niveau du standard ?
