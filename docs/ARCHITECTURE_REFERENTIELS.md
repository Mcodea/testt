# Architecture des référentiels (lots 1 à 3 du référentiel par client)

Référence : `docs/NOTE_CONCEPTION_REFERENTIEL_CLIENT.md` (option B validée le 06/12/2026, § 8 et § 9).
Ce document décrit ce qui est livré par le **lot 1** (§ 1 à 10 : stockage par référentiel, migration de l'existant,
modèle de données préparé à l'héritage, cycle de vie complet avec archivage et immutabilité, journal de traçabilité,
abstraction de stockage) et par le **lot 2** (§ 11 : lien standard, référentiel et ouvrage, référence explicite,
adoption par référentiel, migration contrôlée) et par le **lot 3** (§ 13 : bibliothèques et listes à deux niveaux,
socle et périmètre de chaque référentiel, copie explicite avec provenance). Les lots suivants (packages d'échange,
interface) s'appuient sur cette base.

## 1. Vocabulaire

| Terme | Sens |
| --- | --- |
| Référentiel | Jeu complet et autonome : catalogue (types, signaux, règles), référentiel des modèles (modèles, lexique, dictionnaire des E/S, correspondances) et son dépôt versionné (brouillon, révisions publiées, tête, journal). |
| Socle | Le référentiel livré avec le programme (`genvar/data/catalogue_defaut.json`, `genvar/data/referentiel_modeles.json`). Toujours en lecture seule. |
| Atelier (par défaut) | Le référentiel de l'installation existante, identifiant `atelier`. Ses fichiers restent à leur emplacement historique. |
| Registre | Liste des référentiels du dossier de données (`referentiels.json`). |
| Révision publiée | Instantané numéroté (`revisions/Rnnnn.json`) d'un référentiel, immuable. |

## 2. Modules

| Module | Rôle |
| --- | --- |
| `genvar/stockage.py` | Interface `Stockage` (protocole) et implémentation `StockageLocal` (fichiers locaux). |
| `genvar/referentiels.py` | Registre : création par copie, consultation, renommage, archivage, accès au dépôt, au catalogue et aux modèles d'un référentiel. |
| `genvar/referentiel_depot.py` | `Depot(base, referentiel)` : cycle brouillon, validation, publication, restauration ; contrôles d'intégrité ; journal. |
| `genvar/chemins.py` | Disposition des fichiers d'un référentiel (`cle_referentiel`, `cle_catalogue`, `cle_modeles`, `valider_identifiant`). |
| `genvar/catalogue.py`, `genvar/modeles.py` | `Catalogue.charger(referentiel=…)`, `modeles.charger(referentiel=…)` : chargement pour un référentiel donné ; sans paramètre, comportement historique (Atelier). |
| `genvar/perimetres.py` | Lot 3 : périmètres des bibliothèques (socle, Atelier, référentiel), lecture et écriture par catégorie sur le stockage abstrait, copie explicite avec provenance (§ 13). |

Les moteurs de génération (adressage, exports, cartes, formats appris) ne changent pas : ils reçoivent un catalogue.
Depuis le lot 2, `genvar/rattachement.py` relie l'ouvrage à son référentiel ; `genvar/session.py`, `genvar/standards.py`
et `sorep_web/serveur.py` lisent le référentiel de l'ouvrage ouvert (§ 11). L'interface (lot 5) n'a pas changé.

## 3. Stockage

```
<dossier de données>/
  catalogue.json                   Atelier : catalogue en service (emplacement historique, inchangé)
  referentiel_modeles.json         Atelier : modèles en service (emplacement historique, inchangé)
  referentiels.json                registre des référentiels (+ referentiels.json.bak : état précédent)
  Referentiel/                     Atelier : dépôt historique
    head.json, brouillon.json, revisions/R0001.json…, brouillons_supprimes/
    journal_tracabilite.json       journal de traçabilité de l'Atelier (nouveau)
    clients/
      <identifiant>/               un référentiel créé par copie
        catalogue.json
        referentiel_modeles.json
        head.json, brouillon.json, revisions/R0001.json…, brouillons_supprimes/
        journal_tracabilite.json
```

Toutes les lectures et écritures du dépôt et du registre passent par l'interface `Stockage`, adressée par des clés
relatives écrites avec « / » (par exemple `Referentiel/clients/<id>/head.json`) :

| Opération | Garantie de `StockageLocal` |
| --- | --- |
| `lire_json`, `lire_octets`, `existe`, `lister` | Lecture ; `lister` d'un dossier absent rend une liste vide. |
| `ecrire_json`, `ecrire_octets` | Écriture atomique : fichier provisoire dans le même dossier, `fsync`, puis `os.replace`. `remplacer=False` refuse d'écraser un fichier existant. |
| `deplacer`, `supprimer` | Déplacement d'un seul coup ; suppression sans erreur si le fichier est déjà absent. |
| `verrou` | Verrou d'opération exclusif (création exclusive d'un fichier) ; `FileExistsError` s'il est déjà pris. |
| `chemin` | Une clé ne sort jamais de la racine : « .. », chemin absolu et lecteur sont refusés. |

Aucun réseau ni base partagée n'est introduit (décision § 8.6) : l'interface prépare seulement un autre support. Les
tests font tourner le cycle complet sur un stockage en mémoire pour vérifier que rien ne contourne l'interface.
Aucun lien symbolique ni droit de fichier propre à un système n'est utilisé (Windows et Linux).

## 4. Modèle de données du registre

`referentiels.json` :

```json
{
  "format": "ogias-registre-referentiels",
  "version": 1,
  "par_defaut": "atelier",
  "identifiants_attribues": ["atelier", "3f2b…"],
  "referentiels": [
    {
      "ident": "atelier",
      "nom": "Atelier (par défaut)",
      "client": "",
      "statut": "actif",
      "cree_le": "2026-12-06 10:00:00",
      "cree_par": "",
      "emplacement": "Referentiel",
      "stockage": "historique",
      "provenance": {
        "origine": "existant",
        "libelle": "référentiel de l'atelier repris à la migration",
        "source": null, "source_nom": "", "source_revision": 3, "source_version": "R0003 du …",
        "source_empreinte": "<sha256 du référentiel en service à la migration>",
        "derive_de": null
      },
      "archive_le": "", "archive_par": "", "motif_archivage": ""
    }
  ]
}
```

| Champ | Règle |
| --- | --- |
| `ident` | Identifiant technique stable : `atelier`, ou un uuid de 32 caractères hexadécimaux. Jamais modifié, jamais réutilisé (tous les identifiants attribués restent dans `identifiants_attribues`). Minuscules, chiffres et tirets seulement : jamais un chemin. |
| `nom` | Nom affiché, modifiable (`renommer`), unique sans tenir compte de la casse, 80 caractères au plus. |
| `client` | Texte libre facultatif, modifiable. Plusieurs référentiels peuvent avoir le même client (décision § 8.2). |
| `statut` | `actif` ou `archivé`. |
| `emplacement`, `stockage` | Dossier du dépôt (clé relative) ; `historique` pour l'Atelier, `client` pour les autres. |
| `provenance.origine` | `existant` (Atelier migré), `socle` (copie du socle livré), `copie` (copie d'une révision publiée d'un référentiel), `package` (réservé à l'import du lot 4). |
| `provenance.source`, `source_nom`, `source_revision`, `source_version`, `source_empreinte` | D'où vient le contenu initial : identifiant et nom de la source (`socle` pour le socle), numéro de révision copié, version du catalogue, empreinte SHA-256 du contenu copié. L'empreinte de la révision R0001 d'une copie est égale à `source_empreinte` : la fidélité de la copie se vérifie. |
| `provenance.derive_de` | Réservé à l'héritage (option C, décision § 8.7). Toujours `null` au lot 1 : aucun moteur d'héritage. |

## 5. Migration de l'existant

Au premier accès au registre (`Registre().lister()`, `obtenir`, `depot_de`…), si l'Atelier n'est pas inscrit :

1. le registre est créé avec la seule entrée « Atelier (par défaut) », qui pointe vers les fichiers historiques ;
2. l'empreinte et le numéro de la révision en service sont notés dans sa provenance ;
3. une entrée « migration » est ajoutée au journal de l'Atelier.

Aucun fichier existant n'est déplacé, réécrit ni renommé : `catalogue.json`, `referentiel_modeles.json` et
`Referentiel/` gardent leurs octets (vérifié par test, fichier par fichier). Seuls `referentiels.json` et
`Referentiel/journal_tracabilite.json` apparaissent. Un second accès ne change rien (idempotence, vérifiée par test).
La migration ne démarre pas le cycle de révisions : une installation vierge reste sur le socle tant que rien n'est
publié, comme avant.

Dossier de données en lecture seule : le registre est tenu en mémoire (Atelier seul), rien n'est écrit, aucune erreur
au démarrage ; seules les opérations qui écrivent (création, renommage, archivage) sont refusées avec un message clair.
Un registre illisible n'est jamais écrasé : l'opération est refusée et `referentiels.json.bak` garde l'état précédent.

`Depot()` sans paramètre, `Catalogue.charger()` et `modeles.charger()` désignent toujours l'Atelier et gardent leur
comportement historique, y compris le repli sur le socle tant qu'aucun fichier n'existe. Un autre référentiel
n'emprunte jamais le socle ni un autre référentiel : un fichier manquant est une erreur.

## 6. Socle, copie et isolation

- Le socle livré n'est jamais écrit. Un référentiel se crée par **copie** : `Registre().creer_par_copie(nom, source,
  client, revision, auteur, motif)`, avec `source="socle"` ou l'identifiant d'un référentiel (sa dernière révision
  publiée, ou la révision `revision`, dont l'empreinte est contrôlée avant la copie ; un référentiel archivé peut servir
  de source).
- La copie devient la révision R0001 du nouveau référentiel (auteur et motif tracés). La source n'est jamais modifiée ;
  son journal note la copie.
- Une nouvelle version du socle (mise à jour du programme) ne touche aucun référentiel existant : chacun garde ses
  propres fichiers. La comparaison au socle viendra au lot 4.
- Isolation : chaque référentiel a son dossier, son brouillon, ses révisions, son verrou et son journal. Modifier ou
  publier dans A ne change ni B, ni l'Atelier, ni le socle (vérifié par test, octet par octet).

## 7. Cycle de vie

```
révision publiée ──créer──▶ brouillon ──modifier──▶ contrôler ──valider──▶ publier ▶ révision n+1
        ▲                                                                       │
        └──────────── restaurer une ancienne révision en NOUVEAU brouillon ◀────┘
actif ──archiver (motif)──▶ archivé ──désarchiver (motif)──▶ actif
```

- Brouillon, validation, publication, restauration : mécanisme existant du `Depot`, inchangé, désormais par
  référentiel.
- **Archivage** (`archiver(ident, motif)`) : refusé pour le référentiel par défaut et quand un brouillon est en cours.
  Un référentiel archivé reste lisible (révisions, catalogue, modèles, copie) pour rouvrir ou figer des ouvrages
  existants, mais refuse tout nouveau brouillon (création, restauration, récupération) et ne se choisit plus pour un
  nouvel ouvrage (`exiger_choisissable`, utilisé à partir du lot 2). **Désarchivage** explicite, motif obligatoire.
- **Immutabilité d'une révision publiée** : une révision s'écrit en création exclusive (`remplacer=False`) et n'est
  jamais réécrite ; un numéro déjà présent bloque la publication sans rien modifier. Toute altération est détectée
  par empreinte : `revision(n)` refuse une révision altérée, `verifier_revisions()` contrôle tout l'historique et la
  tête, et une tête altérée bloque tout nouveau brouillon. Un fichier en service modifié hors du cycle reste détecté
  comme avant.

## 8. Journal de traçabilité

Un journal par référentiel (`journal_tracabilite.json` dans son dossier). Chaque entrée : numéro, date, auteur
(`auteur_par_defaut()` si aucun n'est donné), action, motif, révision, empreinte, et `precedent` (empreinte de l'entrée
précédente). Actions tracées : `migration`, `initialisation`, `création`, `copie`, `brouillon`, `restauration`,
`validation`, `publication`, `abandon`, `récupération`, `renommage`, `archivage`, `désarchivage`. Le détail des
modifications d'un brouillon reste dans le journal du brouillon, et chaque révision garde auteur, date et motif.

`verifier_journal()` signale une entrée modifiée, retirée ou insérée (rupture du chaînage). Le journal est écrit au
mieux : s'il ne peut pas l'être, l'opération déjà faite n'est pas annulée.

## 9. Limites de sécurité

- **Aucune gestion de droits** : OGIAS n'a pas de comptes utilisateurs. Toute personne qui a accès au poste et au
  dossier de données peut créer, modifier, publier, archiver ou désarchiver un référentiel. L'« auteur » est le nom de
  session du système (`USERNAME`) ou celui saisi : il n'est pas authentifié.
- **Traçabilité non infalsifiable** : le journal et les empreintes détectent une modification accidentelle ou
  maladroite, pas une falsification délibérée (il suffit de recalculer les empreintes). Ce ne sont ni une signature
  ni une preuve d'intégrité opposable.
- **Pas de verrou réseau** : le verrou d'opération protège contre deux opérations simultanées sur le même poste ou un
  dossier partagé simple, pas contre une synchronisation de fichiers (OneDrive, etc.) qui recopierait des versions
  anciennes.

Conseils : placer le dossier de données sur un emplacement dont les droits du système d'exploitation limitent
l'écriture aux personnes habilitées ; sauvegarder régulièrement le dossier de données entier ; contrôler
`verifier_revisions()` et `verifier_journal()` avant une livraison ; conserver hors du poste les révisions publiées qui
servent de référence contractuelle (FAT, décision § 8.9).

## 10. API Python (lots 1 et 2)

```python
from genvar.referentiels import Registre, SOCLE, ATELIER

reg = Registre()                                   # migration au premier accès
reg.lister(inclure_archives=True)                  # [{ident, nom, client, statut, provenance, …}]
r = reg.creer_par_copie("Client A", SOCLE, client="Client A", auteur="…", motif="…")
reg.renommer(r["ident"], nom="Client A (eau)", client="…")
depot = reg.depot_de(r["ident"])                   # Depot : creer_brouillon, valider, publier, journal…
cat = reg.catalogue_de(r["ident"]); mod = reg.modeles_de(r["ident"])
reg.archiver(r["ident"], "motif"); reg.desarchiver(r["ident"], "motif")
reg.exiger_choisissable(r["ident"])                # refus si archivé (nouvel ouvrage, lot 2)

# lot 2
st = standards.creer_standard("Standard client A", "", {"charte": "charte-ogias", "adressage": "adressage-defaut",
                                                        "outils": "outils-topkapi", "referentiel": r["ident"]})
s = Session(); s.nouveau(); s.lier_referentiel(r["ident"])   # création : référence explicite
s.etat_rattachement()                              # {ident, nom, revision, revision_publiee, plus_recente, anomalies}
a = s.analyser_migration(autre, standard="")       # rien n'est modifié
s.migrer_referentiel(autre, a["empreinte"], confirmer=True, motif="…", mode="duplication" | "en_place",
                     renommages_confirmes=…, confirmation_renforcee=…)
s.annuler_migration()                              # après une migration en place
```

## 11. Lot 2 : standard, référentiel et ouvrage

### 11.1 Brique « référentiel » d'un standard

La brique `briques.referentiel` d'un standard désigne un référentiel du registre par son identifiant stable
(`source`). Les standards existants gardent la brique fixe `{"ident": "referentiel-atelier", "nom": "Référentiel publié
de l'atelier", "source": "atelier"}` : aucun fichier de standards n'est réécrit, aucun standard ne change. Un nouveau
standard choisit son référentiel par `choix["referentiel"]` (`creer_standard`) ; la brique vaut alors
`{"ident": "referentiel-<id>", "nom": "Référentiel « <nom> »", "source": "<id>"}`. Une nouvelle version sans choix garde
le référentiel du standard. Un référentiel archivé ou inconnu ne se choisit pas (`exiger_choisissable`).
`standards.referentiel_du_standard(standard)` rend l'identifiant (« atelier » à défaut). `standards.ecarts` signale
un ouvrage dont le référentiel diffère de celui du standard ; `appliquer_standard` (serveur) refuse un standard d'un
autre référentiel : c'est une migration.

### 11.2 Modèle de données de l'ouvrage

Deux champs facultatifs (sérialisation rétro-compatible : un fichier qui ne les a pas s'ouvre à l'identique) :

```json
"referentiel": {"ident": "3f2b…", "nom": "Client A", "revision": 2, "empreinte": "<sha256 de la révision R0002>",
                "le": "2026-12-06T10:00:00+00:00", "partielle": true},
"provenance":  {"ident_projet": "<ouvrage d'origine>", "fichier": "XTSTRV01.ouvrage.json", "referentiel": "atelier",
                "revision": 3, "le": "…", "motif": "…"}
```

| Champ | Règle |
| --- | --- |
| `referentiel.ident` | Identifiant stable du registre. Absent (ouvrage antérieur) : lu comme `atelier`, révision inconnue, sans réécrire le fichier. |
| `referentiel.revision`, `empreinte` | Révision publiée d'où vient la copie figée et son empreinte. `null` / vide : révision non identifiable (cycle non démarré : socle ; adoption partielle ; catalogue figé qui ne correspond à aucune révision). |
| `referentiel.partielle` | Présent après une adoption qui laisse des types sur leur copie figée. |
| `provenance` | Rempli seulement dans un ouvrage né d'une duplication vers un autre référentiel. |

La copie figée (`catalogue_snapshot`, `modeles_snapshot`) reste la source de vérité de l'ouvrage : la référence dit
d'où elle vient. À l'ouverture, `rattachement.verifier` contrôle la référence : révision absente, révision altérée
(empreinte du fichier de révision) ou empreinte différente de celle notée sont signalées dans
`avertissement_ouverture` ; l'ouvrage s'ouvre sur sa copie figée et rien n'est modifié. Un référentiel inconnu du poste
refuse l'ouverture (session inchangée) : l'ouvrage ne doit jamais être lu avec le référentiel d'un autre client.

### 11.3 Session et serveur

| Élément | Règle |
| --- | --- |
| `Session._referentiel` | Référentiel lu : celui de l'ouvrage ouvert, l'Atelier sans ouvrage (`nouveau`, `fermer`). |
| `_catalogue_commun`, `modeles` | Ceux de ce référentiel, et d'aucun autre (`rattachement.charger`). Atelier : `Catalogue.charger()` et `modeles.charger()`, sans accès au registre, exactement comme avant. |
| `depot_referentiel()` | `Depot()` pour l'Atelier, `Registre().depot_de(id)` sinon. Utilisé par les révisions, l'export et l'import Excel, la synchronisation, les versions de profils, le rapport d'impact et l'éditeur des modèles. Le serveur (`_depot()`) passe par lui : l'écran Référentiel travaille sur le référentiel de l'ouvrage ouvert. |
| `ouvrir`, `restaurer_copie`, annulation Ctrl+Z | Chargent le référentiel de l'ouvrage rouvert ou rétabli. |
| `lier_referentiel(id)` | À la création (serveur, `fiche_ouvrage` « creer ») : référentiel du standard choisi, révision publiée courante (socle si aucune). Refusé pour un référentiel archivé, et pour un ouvrage équipé ou déjà rattaché ailleurs (migration). Journal : « association ». |
| `etat_rattachement()` | Référence, dernière révision publiée de son référentiel, « plus récente », anomalies ; dans `/api/ouvrage` (`referentiel.rattachement`) et `GET /api/referentiel/rattachement` (avec les référentiels choisissables). |

### 11.4 Migration contrôlée

Voir `docs/ADOPTION_REFERENTIEL.md` (« Changer le client ou le référentiel d'un ouvrage ») : analyse préalable sans
effet (réutilise `adoption.apercu` avec le catalogue et les correspondances de la cible, plus charte et plan
d'adressage du standard cible, modèles figés, données protégées), blocages, empreinte, confirmation, motif ; voie
« duplication » par défaut pour un ouvrage avec livrables, indices, essais ou affectations validées (nouvel ouvrage,
ancien intact, provenance) ; voie « en place » avec sauvegarde horodatée, retour arrière à l'octet et, pour un ouvrage
protégé, confirmation renforcée. Les migrations ne passent pas par l'annulation Ctrl+Z (historique vidé après une
migration ou son retour arrière).

### 11.5 Traçabilité

Le journal de l'ouvrage (`journal_referentiel`) reçoit : « association » (création), les entrées d'adoption existantes
enrichies de `referentiel`, `revision_avant`, `revision_apres`, et « migration » / « migration (duplication) »
(`referentiel_avant`, `revision_avant`, `referentiel`, `revision_apres`, `mode`, `sauvegarde`, `empreinte_analyse`).
Le journal de traçabilité d'un référentiel (§ 8) est inchangé : il ne note que les opérations sur le référentiel.
Comme pour l'adoption, un retour arrière restaure le fichier à l'octet sans ajouter d'entrée ; la copie de l'état
annulé reste la trace.

### 11.6 Limites du lot 2

- Les correspondances d'une migration sont celles déclarées dans le référentiel cible.
- `referentiel_depot.ouvrages_utilisant()` (refus de supprimer un type employé) compte encore les ouvrages de tous les
  référentiels : il refuse plus souvent, jamais moins.
- Un ouvrage ouvert ne relit pas son référentiel quand un autre OGIAS y publie : la publication faite par ce serveur
  recharge le référentiel ; sinon, rouvrir l'application.
- Pas d'écran (lot 5) ; les listes, gammes, formats appris et modèles de livrables étaient encore par installation
  (traités au lot 3, § 13).

## 12. Hors lots 1 à 3

Packages d'échange (lot 4) ; interface (lot 5) ; recette et préparation FAT (lot 6). Aucune suppression de référentiel
n'est proposée : l'archivage la remplace.

## 13. Lot 3 : bibliothèques et listes à deux niveaux

Décisions appliquées : note de conception § 8.3 et § 8.4. Module : `genvar/perimetres.py`. Tests :
`tests/test_referentiels_lot3.py`.

### 13.1 Inventaire : où vivait chaque élément, quelle portée il a désormais

| Élément | Stockage avant le lot 3 (installation) | Portée depuis le lot 3 | Module |
| --- | --- | --- | --- |
| Lieux physiques (« Gérer les listes », groupe `lieux`) | `referentiel_identification.json` | **Communs** à tous les référentiels (décision de l'utilisateur) : toujours lus et écrits dans le fichier de l'Atelier, quel que soit le référentiel demandé ; jamais copiés. | `sorep_web/referentiel_ouvrage.py` |
| Données propres aux ouvrages | `Projets/*.ouvrage.json` | Inchangé : chaque ouvrage garde sa copie figée et sa référence de référentiel (lot 2). Rien n'est cloisonné ni déplacé. | `genvar/modele.py`, `genvar/rattachement.py` |
| Types d'ouvrage, sources d'acquisition (automates), protocoles, supervisions, IHM | `referentiel_identification.json` | Socle : listes livrées (`DEFAUT`). Atelier : fichier historique. Autre référentiel : ses listes personnalisées (`listes_ouvrage.json`), le socle pour une liste qu'il n'a pas personnalisée. | `sorep_web/referentiel_ouvrage.py` |
| Équipements types (types, signaux, règles), modèles, lexique, dictionnaire des E/S, correspondances | `catalogue.json`, `referentiel_modeles.json`, `Referentiel/` | Déjà par référentiel depuis le lot 1 (versionné, publié). Inchangé. | `genvar/referentiels.py` |
| Attributs d'équipement | `attributs_equipements.json` | Périmètre du référentiel. Les contrôles d'un équipement (R-ATT-01, R-ATT-02), la grille, l'aller-retour Excel, l'import et les modèles (`<#ATTR_…#>`) lisent ceux du référentiel de l'ouvrage. | `genvar/attributs.py` |
| Bibliothèques de matériels et constructeurs livrées | `genvar/data/materiel_*.json`, `genvar/data/gammes_livrees.json` | **Socle universel**, lecture seule, visible partout. | `genvar/materiel.py`, `genvar/gammes_materiel.py` |
| Gammes de matériel déclarées (gammes autorisées / préférées du client, cartes par défaut) | `gammes_materiel/index.json` | Périmètre du référentiel : une gamme déclarée pour un client n'est reconnue que pour les ouvrages de ce référentiel (calcul du matériel, adressage, parcours, livrables). | `genvar/gammes_materiel.py` |
| Formats d'import et d'export appris | `formats_appris/index.json`, `formats_appris/<id>.xlsx` | Périmètre du référentiel ; un format appris pendant qu'un ouvrage d'un client est ouvert va dans le périmètre de son référentiel et n'est **jamais** visible d'un autre. | `genvar/formats_appris.py` |
| Formats livrés (Control Expert XSY / TXT, TOPKAPI…) | code des moteurs | Socle (code), partout, inchangé. | `genvar/export_*.py`, `genvar/formats_*.py` |
| Modèles de livrables | `modeles_livrables/index.json`, `modeles_livrables/<id>.modele` | Périmètre du référentiel. | `genvar/modeles_livrables.py` |
| Profils d'import | `profils_import/index.json` | Périmètre du référentiel. | `genvar/profils_import.py` |
| Standards (conventions de nommage et règles d'ingénierie) | `standards_ingenierie.json` (`standards`) | Un standard appartient au référentiel désigné par sa brique « référentiel » (lot 2) ; `standards.du_referentiel(id)`. Fichier unique, inchangé. | `genvar/standards.py` |
| Briques des standards (chartes, plans d'adressage, chaînes d'outils) | `standards_ingenierie.json` (`bibliotheque`) | Socle : briques initiales (`charte-ogias`, `adressage-defaut`, `outils-topkapi`). Les autres appartiennent au périmètre pour lequel elles sont créées (champ `perimetre`, absent = Atelier). Un standard n'emploie qu'une brique du socle ou de son référentiel. | `genvar/standards.py` |

### 13.2 Stockage

Le périmètre « atelier » est l'emplacement historique de chaque bibliothèque : **aucun fichier n'est déplacé, réécrit
ni renommé** par le lot 3 (vérifié par test, fichier par fichier, avant et après la création du registre et de deux
référentiels clients). Un autre référentiel range ses bibliothèques sous la même disposition relative :

```
<dossier de données>/
  formats_appris/  modeles_livrables/  profils_import/  gammes_materiel/     Atelier (inchangés)
  attributs_equipements.json  referentiel_identification.json  standards_ingenierie.json
  Referentiel/clients/<identifiant>/bibliotheques/
    formats_appris/index.json, <id>.xlsx
    modeles_livrables/index.json, <id>.modele
    profils_import/index.json
    gammes_materiel/index.json
    attributs_equipements.json
    listes_ouvrage.json                listes techniques personnalisées et leur provenance (pas les lieux)
    .bibliotheques.lock                verrou d'opération (pendant une écriture seulement)
```

Les lectures et écritures passent par le stockage abstrait du lot 1 (`StockageLocal`) : écriture atomique, verrou
d'opération par périmètre (réentrant dans un même fil ; un verrou laissé par un processus disparu de ce poste est
repris ; sinon attente brève puis refus « bibliothèque occupée »). La sérialisation de chaque index est celle d'avant
le lot 3, à l'octet (`{"version": 1, <liste>: […]}`, même indentation, saut de ligne final ; vérifié par test).

### 13.3 Règles de visibilité

| Opération | Socle | Atelier | Référentiel actif | Référentiel archivé | Identifiant inconnu ou invalide |
| --- | --- | --- | --- | --- | --- |
| Lire | oui (partout) | oui, sans registre | oui | oui | refus (`PerimetreRefuse`) |
| Écrire, supprimer | refus (lecture seule) | oui | oui | refus | refus |
| Source d'une copie | oui | oui | oui | oui | refus |
| Cible d'une copie | refus | oui | oui | refus | refus |

- `perimetres.lister(categorie, id)` rend les éléments **visibles** : ceux du socle (marqués `perimetre: "socle"`,
  `lecture_seule: true`) puis ceux du référentiel. Jamais ceux d'un autre référentiel.
- Les fonctions des modules prennent un paramètre facultatif `referentiel` (défaut : l'Atelier, comportement d'avant).
  Celles qui reçoivent une session ou un ouvrage lisent le périmètre du référentiel de cet ouvrage
  (`perimetres.de_session`, `perimetres.de_ouvrage` ; ouvrage sans référence : Atelier).
- Serveur : toutes les actions de bibliothèque (formats appris, modèles, profils, attributs, gammes, « Gérer les
  listes », briques des standards) travaillent sur le périmètre de l'ouvrage ouvert, l'Atelier sans ouvrage. Pour un
  ouvrage en création, les listes de la fiche sont celles du référentiel du standard choisi (`standard`).
- Les lieux restent communs ; les données d'un ouvrage restent dans l'ouvrage.

### 13.4 Copie explicite (« copier depuis… »)

```python
from genvar import perimetres
ap = perimetres.apercu_copie("formats_appris", source, ident_element, cible)   # rien n'est modifié
perimetres.copier_depuis("formats_appris", source, ident_element, cible, auteur="…", motif="…")
# élément déjà présent dans la cible (même identifiant ou même nom) : CopieRefusee(apercu) ; pour remplacer :
perimetres.copier_depuis(..., remplacer=True, empreinte_cible=ap["elements_cible"][0]["empreinte"])
```

- Catégories : `formats_appris`, `modeles_livrables`, `profils_import`, `gammes_materiel`, `attributs` (élément :
  identifiant ou code), `listes_ouvrage` (élément : `types_ouvrage`, `automates`, `protocoles`, `supervisions`, `ihm`),
  `briques_standards` (élément : `famille:identifiant`).
- **Jamais déclenchée par le programme** : seule une action de l'utilisateur l'appelle (aucun appel dans les moteurs, la
  session ou le serveur ; l'écran viendra au lot 5).
- **Provenance** enregistrée sur l'élément copié (`provenance` : `origine`, `source`, `source_nom`, `element_source`,
  `empreinte_source` (SHA-256 du contenu et de ses fichiers), `copie_le`, `auteur`, `motif`) et entrée « copie de
  bibliothèque » dans le journal de traçabilité du référentiel cible. La source n'est jamais modifiée ; les fichiers
  (gabarit Excel, modèle) sont copiés à l'octet.
- **Aucun écrasement silencieux** : un élément de même identifiant ou de même nom dans la cible bloque la copie et
  l'aperçu est fourni ; le remplacement exige `remplacer=True` et l'empreinte de l'élément remplacé lue dans l'aperçu
  (confirmation périmée sinon). L'élément remplaçant garde l'identifiant de l'élément remplacé (les ouvrages qui le
  citent le retrouvent). Une brique de standard, immuable, ne se remplace jamais. Un élément du socle ne se copie pas
  (déjà visible partout).
- Contrôles métier rejoués : une gamme copiée ne doit pas rendre la reconnaissance d'un automate ambiguë dans la cible.
- Un format qualifié garde sa qualification : elle est attachée à l'empreinte de sa structure, qui ne change pas.

### 13.5 Confidentialité

Rien ne sort du périmètre d'un référentiel sans action explicite : un format appris à partir des documents d'un client,
ses modèles de livrables, ses profils d'import, ses gammes, ses attributs, ses listes et ses briques ne sont ni lus, ni
proposés, ni employés pour un autre référentiel (ni pour l'Atelier). Les moteurs ne contiennent aucune règle propre à
un client : ils reçoivent seulement l'identifiant du référentiel de l'ouvrage pour lire la bonne bibliothèque. Limite :
comme pour le lot 1 (§ 9), il n'y a pas de droits d'utilisateur ; toute personne qui accède au dossier de données lit
tous les périmètres. Le cloisonnement protège contre la réutilisation involontaire, pas contre un accès délibéré.

### 13.6 Migration de l'existant

Aucune étape : les bibliothèques de l'installation sont, telles quelles, celles du périmètre « Atelier (par défaut) ».
Les installations et ouvrages existants ne changent pas ; tant qu'aucun autre référentiel n'est créé, le comportement
est identique à l'octet près. Seule adaptation d'un test existant : dans `tests/test_referentiels_lot2.py`, la brique
d'adressage employée par le standard du client B est désormais créée dans le périmètre de B (une brique de l'Atelier ne
s'emploie plus dans le standard d'un autre référentiel sans copie explicite, décision § 8.4).

### 13.7 Limites du lot 3

- Les gammes livrées (socle) sont toutes autorisées pour tous les référentiels : aucune liste d'exclusion par client
  (aucun besoin exprimé à ce jour).
- Un standard créé au lot 2 pour un client avec une brique de l'Atelier la garde (rien n'est modifié) ; une nouvelle
  version qui choisirait une AUTRE brique de l'Atelier est refusée.
- L'écran Standards et « Gérer les listes » travaillent sur le périmètre de l'ouvrage ouvert ; le choix explicite d'un
  périmètre et l'action « copier depuis… » viennent avec l'interface (lot 5). Les packages d'échange (lot 4)
  transporteront les bibliothèques d'un périmètre.
- `ouvrages_utilisant()` et `standards.utilisation()` comptent toujours tous les référentiels.
