# Note de conception : un référentiel par client

Statut : **validée le 06/12/2026** (décisions au § 8). Développement par lots (§ 9).

## 1. Besoin

Le référentiel (types d'équipements, signaux, règles, modèles, lexique, dictionnaire des E/S, correspondances) doit
être personnalisé **selon le client**, puis servir à **tous les projets de ce client**. Les projets d'un autre client
ne doivent subir aucune de ces personnalisations.

## 2. Situation actuelle (constatée dans le code)

| Élément | Aujourd'hui |
| --- | --- |
| Référentiel de travail | **Un seul par installation** : `catalogue.json` et `referentiel_modeles.json` dans le dossier de données. À défaut, le référentiel livré (`catalogue_defaut.json`) sert de point de départ. |
| Cycle de vie | Brouillon, contrôle, validation, publication, révisions numérotées, restauration en brouillon (`Depot`, un seul dépôt `Referentiel/` par installation). |
| Ouvrage | Garde une **copie figée** du référentiel (`catalogue_snapshot`, `modeles_snapshot`). Ne suit jamais une nouvelle révision sans **adoption contrôlée** (aperçu, confirmation, sauvegarde, retour arrière, adresses conservées). |
| Client | Représenté par un **standard d'ingénierie** (charte de nommage, plan d'adressage, chaîne d'outils), copié dans l'ouvrage à la création. Sa brique « référentiel » est **fixe** : « Référentiel publié de l'atelier ». |
| Autres éléments par client | Gammes de matériel, formats d'export appris, modèles de livrables : propres à l'installation, pas au client. |

Conséquence : pour deux clients aux référentiels différents, il faut aujourd'hui **deux dossiers de données**
(variable `SOREP_DATA_DIR`), donc deux espaces séparés pour tout, sans bascule simple.

Le code ne dépend d'aucune clé du référentiel livré (vérifié par recherche des clés `TM_FRQ`, `TM_TMP`, `TS_DEF_CAPT`,
`TM_PRE_DIF`, `TM_INT_UV`, `TM_VAL` dans `genvar/` et `sorep_web/`). Un référentiel propre à un client est donc
techniquement possible sans toucher aux moteurs de génération.

## 3. Options étudiées

### Option A : un dossier de données par client (existant, aucun développement)

Avantage : disponible tout de suite. Inconvénients : la bascule est manuelle (variable d'environnement), tout est
cloisonné (ouvrages, listes, gammes, formats appris), rien n'est partagé entre clients, aucune comparaison.

### Option B : un référentiel par client dans la même installation (recommandée)

Un **référentiel client** est un jeu complet et autonome, avec son propre cycle brouillon, contrôle, publication et ses
propres révisions. Il est rattaché au **standard** du client par la brique « référentiel », aujourd'hui fixe.

- **Socle OGIAS** : le référentiel livré, en lecture seule, jamais modifié par l'utilisateur.
- **Référentiel client** : créé par copie du socle (ou d'un autre client), puis personnalisé.
- **Ouvrage** : à la création, il reçoit le standard du client, donc le référentiel de ce client, et en garde la copie
  figée comme aujourd'hui. Il mémorise aussi sa référence : client et numéro de révision.
- **Propagation** : quand le client publie une révision, ses ouvrages affichent « une version plus récente existe ». Rien
  ne change sans adoption contrôlée, avec le mécanisme actuel (aperçu, correspondances ancienne vers nouvelle,
  sauvegarde, retour arrière). Le rapport d'impact multi-ouvrages existant indique les ouvrages concernés.

### Option C : héritage (socle plus écarts propres au client)

Le référentiel client ne contient que ses **différences** avec le socle. Avantage : les évolutions du socle arrivent
seules. Inconvénients : résolution de conflits, historique plus difficile à lire, risque de changement silencieux chez
un client. À étudier plus tard, une fois l'option B en service.

## 4. Conception de l'option B

### 4.1 Stockage

```
<dossier de données>/
  Referentiel/                       (aujourd'hui : un seul dépôt)
    clients/
      <identifiant client>/
        catalogue.json               types, signaux, règles
        referentiel_modeles.json     modèles, lexique, dictionnaire, correspondances
        brouillon.json, revisions/R0001.json…, head.json
```

Les fichiers actuels deviennent le client **« Atelier (par défaut) »**, sans déplacement ni modification de contenu :
les ouvrages existants s'ouvrent exactement comme avant.

### 4.2 Modules touchés

| Module | Changement |
| --- | --- |
| `genvar/chemins.py` | Chemins du référentiel paramétrés par client. |
| `genvar/catalogue.py`, `genvar/modeles.py` | Chargement et enregistrement par client (aujourd'hui un fichier global). |
| `genvar/referentiel_depot.py` | Un dépôt par client (la racine est déjà un paramètre). |
| `genvar/standards.py` | La brique « référentiel » devient choisissable (client). `reference()` mémorise client et révision. |
| `genvar/session.py` | Le référentiel commun est celui du client de l'ouvrage, plus un référentiel global unique. |
| `sorep_web/serveur.py` et interface | Sélecteur de client sur l'écran Référentiel, création, copie et suppression d'un référentiel client. |
| Documentation | Manuel, `ADOPTION_REFERENTIEL.md`, `REFERENTIEL.md`. |

Les moteurs de génération (adressage, exports, cartes, formats appris) ne changent pas : ils reçoivent déjà un catalogue
en paramètre.

### 4.3 Règles de conception

1. **Source unique de vérité par client** : un projet ne lit jamais le référentiel d'un autre client.
2. **Le socle livré n'est jamais modifié**. Une nouvelle version du socle ne touche aucun référentiel client. Le client
   la compare ensuite au sien et importe ce qu'il veut (aperçu et correspondances, comme pour l'adoption).
3. **Aucun renommage ni changement silencieux** : toute évolution d'un projet passe par l'adoption contrôlée.
4. **Migration idempotente** : au premier lancement, l'existant devient le client « Atelier (par défaut) ». Un second
   lancement ne change rien.
5. **Échange entre postes** : un référentiel client s'exporte et s'importe (JSON et Excel, outils existants), avec
   contrôle d'intégrité. Aucune synchronisation automatique.
6. **Aucune règle métier nouvelle** : cette évolution ne change que l'endroit où le référentiel est stocké et choisi.

### 4.4 Tests de non-régression à prévoir

- Un ouvrage créé avant la migration s'ouvre à l'identique (octet pour octet tant qu'on ne l'enregistre pas).
- Modifier le référentiel du client A ne change ni le client B ni le socle.
- Un ouvrage du client A reste sur sa copie figée après publication d'une révision A ; adoption et retour arrière
  fonctionnent par client.
- La migration est idempotente.
- Export puis import d'un référentiel client : identique.
- Les moteurs de génération donnent des résultats identiques pour le client « Atelier (par défaut) ».

## 5. Découpage proposé (si l'option B est validée)

| Lot | Contenu | Taille |
| --- | --- | --- |
| 1 | Stockage par client, migration, chargement par client, tests d'isolation | Moyenne |
| 2 | Lien standard, client et ouvrage ; référence client et révision dans l'ouvrage ; adoption par client | Moyenne |
| 3 | Interface : sélecteur, création par copie, import et export d'un référentiel client | Moyenne |
| 4 | Propagation : bandeau, rapport d'impact par client, comparaison au socle livré | Petite |
| 5 | Documentation, manuel, recette | Petite |

Chaque lot est livré avec des tests et laisse l'outil utilisable.

## 6. Risques

- **Dérive entre clients** : plus il y a de référentiels, plus la maintenance augmente. Atténuation : comparaison au
  socle et export Excel des écarts.
- **Listes communes** (lieux, types d'ouvrage) : à trancher, voir question 3.
- **Droits** : OGIAS n'a pas de gestion d'utilisateurs. N'importe qui sur le poste peut modifier un référentiel client.
  Atténuation possible : publication après validation tracée (déjà en place), sauvegarde des révisions.
- **Éléments non rattachés au client** : gammes de matériel, formats appris et modèles de livrables restent par
  installation tant qu'on ne décide pas autrement (question 4).

## 7. Décisions à prendre

1. **Option** : B (recommandée), A (statu quo avec un dossier par client) ou C (héritage) ?
2. **Un client = un standard** : un client a-t-il un seul standard et un seul référentiel, ou plusieurs référentiels par
   client (par exemple selon le site) ?
3. **Listes communes** (lieux, types d'ouvrage, attributs) : partagées entre clients ou propres à chacun ?
4. **Formats appris, gammes de matériel, modèles de livrables** : par client ou par installation ?
5. **Changement de client d'un ouvrage existant** : autorisé (avec aperçu, comme une adoption) ou interdit ?
6. **Partage entre postes** : échange par fichier (export et import) suffisant, ou dossier réseau commun nécessaire ?
7. **Héritage** (option C) : à prévoir dès maintenant dans le format de stockage, ou plus tard ?

## 8. Décisions de l'utilisateur (06/12/2026)

1. **Option B validée** : référentiels complets par client, versionnés, rattachés aux standards d'ingénierie. Le référentiel
   livré reste en lecture seule (socle). Moteurs communs, aucune règle propre à un client codée en dur.
2. **Plusieurs référentiels et standards par client possibles**, un seul par défaut. Chaque projet est explicitement associé
   à un référentiel et à une version publiée. Pas de référentiel imposé par site quand le standard est le même.
3. **Listes** : deux niveaux, socle universel et listes personnalisables par client ou standard. Lieux physiques et données
   d'ouvrage restent rattachés à leur périmètre. Aucune propagation implicite entre clients.
4. **Bibliothèques** : bibliothèques universelles de matériels et constructeurs ; gammes autorisées ou préférées, formats
   d'import et d'export, modèles de livrables, conventions de nommage et règles d'ingénierie : par client. Réutilisation d'un
   modèle commun **explicite**. Les formats appris d'un client ne sont jamais accessibles aux autres automatiquement.
5. **Changement de client d'un ouvrage** : seulement par migration contrôlée (écarts, incompatibilités, aperçu, confirmation,
   historique, sauvegarde). Duplication privilégiée si l'ouvrage a des livrables publiés ou des essais validés. Aucune
   modification silencieuse de repères, variables, adresses, équipements ou essais.
6. **Échanges** : architecture locale, import et export de **packages** structurés et versionnés (référentiels, standards,
   projets, modèles), intégrité et compatibilité contrôlées, conflits de versions détectés, aucun écrasement silencieux.
   Pas de client-serveur ni de base partagée pour l'instant ; abstractions de stockage préparées.
7. **Héritage** : modèle de données préparé (identifiants stables, provenance, versions sources, dérivation), moteur d'héritage
   **non** implémenté. Une évolution du socle ne modifie jamais un référentiel client ni un projet.
8. **Cycle de vie** : brouillon, validation, publication, révision, archivage. Version publiée **immuable**. Projet figé sur sa
   version ; adoption volontaire, avec analyse d'impact et historique. Traçabilité des modifications et publications. Limites de
   sécurité liées à l'absence de droits utilisateurs documentées.
9. **FAT** : le cycle de vie des fichiers FAT (génération depuis une version identifiée, identifiants stables des essais,
   document de référence conservé, export, réimport, comparaison à la version de référence initiale, rapport de conformité
   documentaire) doit rester possible avec cette architecture. La conformité documentaire n'est jamais une preuve de
   conformité fonctionnelle.
10. **Exigences** : migration sans perte, isolation des clients, identifiants techniques stables, générations reproductibles,
    exports existants compatibles, aucune régression, interface simple, tests des cas nominaux et d'erreur. Pas de refonte
    générale. Lots cohérents, CI vérifiée, arbitrage demandé seulement pour les décisions métier structurantes, les
    incompatibilités majeures et les opérations destructives. Aucun lot déclaré terminé sans preuves.
11. **Politique de sélection des matériels** (décision complémentaire du 06/12/2026) : quatre statuts configurables par
    référentiel client : **Préférée** (proposée en priorité), **Autorisée** (disponible normalement), **Déconseillée**
    (sélection possible avec avertissement), **Interdite** (sélection bloquée pour les nouvelles affectations). Par défaut
    toutes les gammes compatibles livrées avec OGIAS sont autorisées ; aucune exclusion arbitraire. Le masquage dans
    l'interface est un filtre d'affichage indépendant du statut (préférence locale, sans effet sur les générations).
    Catalogue universel en lecture seule, jamais de suppression physique d'une gamme ; politiques gérées au niveau du
    référentiel client et versionnées avec lui ; ouvrages existants préservés intégralement même si leur gamme devient
    déconseillée ou interdite ; écarts au standard signalés par les contrôles qualité sans empêcher consultation,
    maintenance ni reproduction des livrables historiques ; compatibilité technique distincte de l'autorisation par le
    client ; isolation entre clients ; générations reproductibles.

## 9. Lots

| Lot | Contenu |
| --- | --- |
| L1 | Stockage par référentiel, migration de l'existant, modèle de données (identifiants stables, provenance, dérivation), cycle de vie complet y compris archivage et immutabilité, abstraction de stockage |
| L2 | Lien standard, référentiel et ouvrage (référence explicite, révision figée), adoption par référentiel, changement de client par migration contrôlée ou duplication |
| L3 | Listes, gammes, formats appris, modèles de livrables par client ; réutilisation explicite d'un modèle commun |
| L3b | Politique de sélection des matériels par référentiel client (décision § 8.11) |
| L4 | Packages d'échange (export, import, intégrité, compatibilité, conflits) |
| L5 | Interface : sélection, création, copie, archivage, migration |
| L6 | Documentation d'architecture, modèle de données, préparation FAT (identifiants stables, référence de version), recette |

### État des lots

| Lot | État |
| --- | --- |
| L1 | **Livré** (06/12/2026) : registre des référentiels (`genvar/referentiels.py`, `referentiels.json`), migration de l'existant en « Atelier (par défaut) » sans changement d'octet, création par copie du socle ou d'un référentiel avec provenance, archivage et désarchivage, immutabilité des révisions publiées (écriture exclusive, empreintes), journal de traçabilité par référentiel, abstraction de stockage (`genvar/stockage.py`). Session, standards et interface restent sur l'Atelier, comportement inchangé. Détails : `docs/ARCHITECTURE_REFERENTIELS.md` ; tests : `tests/test_referentiels_lot1.py`. |
| L2 | **Livré** (06/12/2026) : brique « référentiel » choisissable dans un standard (standards existants : Atelier, inchangés) ; référence explicite dans l'ouvrage (identifiant, révision publiée, empreinte ; champ facultatif, ouvrage ancien lu comme Atelier sans réécriture) ; session et serveur sur le référentiel de l'ouvrage (Atelier sans ouvrage, comportement inchangé), isolation entre référentiels ; adoption par référentiel avec historique et rapport d'impact restreint ; migration contrôlée (analyse, blocages, confirmation, sauvegarde, retour arrière ; duplication par défaut si livrables, essais ou affectations validées), API et actions serveur sans écran. Détails : `docs/ARCHITECTURE_REFERENTIELS.md` § 11, `docs/ADOPTION_REFERENTIEL.md` ; tests : `tests/test_referentiels_lot2.py`. |
| L3 | **Livré** (06/12/2026) : bibliothèques et listes à deux niveaux (`genvar/perimetres.py`). Socle livré visible partout en lecture seule (matériels et constructeurs, gammes livrées, listes par défaut, briques initiales des standards) ; périmètre par référentiel pour les formats appris, modèles de livrables, profils d'import, gammes déclarées, attributs, listes techniques de la fiche ouvrage (types d'ouvrage, sources, protocoles, supervisions, IHM) et briques des standards. Lieux physiques communs ; données d'ouvrage inchangées. Bibliothèques créées pendant qu'un ouvrage d'un client est ouvert : dans le périmètre de son référentiel. Copie explicite `copier_depuis` (aperçu, provenance, refus d'écrasement sans confirmation par empreinte), jamais déclenchée par le programme. Existant = Atelier, sans déplacement ni changement d'octet. Détails : `docs/ARCHITECTURE_REFERENTIELS.md` § 13 ; tests : `tests/test_referentiels_lot3.py`. |
| L4 | **Livré** (06/12/2026) : packages d'échange entre postes (`genvar/packages.py`), architecture locale. Archive .zip à manifeste versionné (format, version, identifiant, date, auteur, version d'OGIAS, contenu typé, SHA-256 par entrée, empreinte globale) ; référentiel avec toutes ses révisions publiées (octets conservés), provenance et journal ; bibliothèques, standards et briques sur demande ; standard ; ouvrages d'un même référentiel avec référence et copie figée ; jamais de données d'un autre client. Contrôle d'intégrité et de compatibilité complet avant toute écriture (zip piégé, chemins dangereux, entrées manquantes ou en trop, version de format inconnue refusés). Import en deux temps (aperçu sans écriture, puis confirmation élément par élément) ; conflits détectés (révision de même numéro et autre empreinte bloquante, archivé ou plus récent localement) ; jamais d'écrasement : création, prolongation de l'historique ou copie sous nouvel identifiant avec provenance ; identique non dupliqué ; tout ou rien par élément ; journaux tenus. API session et actions serveur sous jeton, sans écran (lot 5). Interface de stockage collaboratif documentée, non implémentée. Détails : `docs/ARCHITECTURE_REFERENTIELS.md` § 14 ; tests : `tests/test_referentiels_lot4.py`. |
| L3b | **Livré** (06/12/2026) : politique de sélection des matériels par référentiel client (`genvar/politique_materiel.py`, décision § 8.11). Quatre statuts par gamme et, facultativement, par référence du catalogue de la gamme ; absence d'entrée = Autorisée. Politique dans le contenu versionné du référentiel (clé facultative `politique_materiel` du référentiel des modèles) : brouillon, contrôles, validation, publication, révisions immuables, empreintes, copies et packages sans changement de format ni d'octet pour l'existant. Fonction unique de décision `politique_gamme` selon la révision de référence de l'ouvrage ; compatibilité technique distincte (`gammes_compatibles`) ; propositions classées (Préférée d'abord, carte préférée retenue par défaut) ; Déconseillée avec avertissement ; Interdite refusée pour les seules nouvelles affectations (gamme à la création et à chaque changement, cartes, processeur, alimentation, communication). Ouvrages existants conservés, rouverts, régénérés et exportés à l'identique ; écart signalé par la règle R-MAT-01 (alerte, recette). Masquage : préférence d'affichage locale du poste. API session et actions serveur sans écran (lot 5). Détails : `docs/ARCHITECTURE_REFERENTIELS.md` § 15 ; tests : `tests/test_referentiels_lot3b.py`. |
| L5 | **Livré** (06/12/2026) : interface. Usage par défaut inchangé (un seul référentiel « Atelier » : aucun sélecteur, aucune étape en plus). « Gérer les référentiels » : liste, création par copie, renommage, archivage et désarchivage (motif et confirmation), journal ; sélecteur discret du référentiel affiché à partir de deux référentiels, ouvrage fermé seulement (`Session.consulter_referentiel`) ; standard créé dans le référentiel affiché. Création d'ouvrage : référentiel du standard en lecture seule ; fiche : référence figée (nom, révision, empreinte courte) et bandeau de révision plus récente. Assistant de migration en quatre étapes (blocages, avertissements, aperçu, duplication recommandée, confirmation renforcée, motif, sauvegarde, annulation). Packages sous Fichier et Outils › « Échanger des packages… » : export au choix, import en deux temps, conflit jamais écrasé. Onglet « Gammes de matériel » (statut, motif, compatibilité, masquage local distinct), source d'acquisition annotée, avertissement et refus visibles. Adoption d'une révision qui ne change aucun type utilisé (politique, modèles) : aperçu, confirmation, sauvegarde, retour arrière (`Session.apercu_adoption_revision`, `adopter_revision`). Détails : `docs/ARCHITECTURE_REFERENTIELS.md` § 16 ; tests : `tests/test_referentiels_lot5.py`, `tests_web/test_referentiels_interface.py`. |
| L6 | **Livré, avec un reste documenté** (07/12/2026). Préparation FAT (`genvar/essais_reference.py`, décision § 8.9) : à chaque édition d'un cahier d'essais (FAT, et SAT par le même mécanisme), document de référence figé (identifiant de génération, date, auteur, référentiel : identifiant, révision, empreinte ; version de l'ouvrage : indice, empreinte du contenu ; essais avec identifiants stables) et classeur conservé à l'octet, en création exclusive ; identifiants d'essai dérivés de l'équipement, de la clé du signal et de la nature du point, indépendants de l'ordre et des libellés, jamais réattribués (registre par ouvrage) ; cahier rendu comparé à SA référence initiale, jamais au projet courant (modifié, supprimé, manquant, ajouté, doublon, résultat renseigné ou non, réserves) ; rapport de conformité documentaire et de suivi (aperçu du report, classeur téléchargeable), avec la mention qu'il ne prouve pas la conformité fonctionnelle ; retours archivés sans écriture dans les résultats de l'ouvrage. Solde de la revue du 06/12 : nom de feuille Excel et réglages des formats appris trop longs refusés au lieu d'être coupés, encodage d'un format appris choisi à l'écran (réserve des adresses orphelines, libellé court et R-VAR-10, numéro « 00 », R-TEL-02 : déjà corrigés, tests de régression complétés). Documentation : vue d'ensemble, modèle de données consolidé, invariants, migration, limites de sécurité. **Reste** (non livré) : écran d'historique des éditions et retours, report des résultats à partir du document de référence avec décision par essai, cycle de levée des réserves, transport des documents de référence par package, signature, modèles de cahiers par client ; héritage (option C), comparaison au socle, stockage collaboratif. Détails : `docs/ARCHITECTURE_REFERENTIELS.md` § 17 à § 23 ; tests : `tests/test_referentiels_lot6.py`. |

Précision du lot 1 sur le § 4.1 : les fichiers en service d'un référentiel client (`catalogue.json`,
`referentiel_modeles.json`) et son dépôt sont réunis dans `Referentiel/clients/<identifiant>/` ; l'identifiant est un
uuid stable, le nom affiché est modifiable. Le référentiel par défaut ne s'archive pas.
