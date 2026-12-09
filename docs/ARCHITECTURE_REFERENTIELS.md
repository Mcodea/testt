# Architecture des référentiels (lots 1 à 6 du référentiel par client)

Référence : `docs/NOTE_CONCEPTION_REFERENTIEL_CLIENT.md` (option B validée le 06/12/2026, § 8 et § 9).
Ce document décrit ce qui est livré par le **lot 1** (§ 1 à 10 : stockage par référentiel, migration de l'existant,
modèle de données préparé à l'héritage, cycle de vie complet avec archivage et immutabilité, journal de traçabilité,
abstraction de stockage) et par le **lot 2** (§ 11 : lien standard, référentiel et ouvrage, référence explicite,
adoption par référentiel, migration contrôlée) et par le **lot 3** (§ 13 : bibliothèques et listes à deux niveaux,
socle et périmètre de chaque référentiel, copie explicite avec provenance) et par le **lot 4** (§ 14 : packages
d'échange entre postes, intégrité, compatibilité, conflits) et par le **lot 3b** (§ 15 : politique de sélection des
matériels par référentiel client), l'interface (lot 5, § 16) et le **lot 6** : préparation FAT (§ 17), vue
d'ensemble (§ 18), modèle de données consolidé (§ 19), invariants (§ 20), migration et compatibilité (§ 21), limites
de sécurité consolidées (§ 22) et ce qui reste à faire (§ 23).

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
| `genvar/packages.py` | Lot 4 : packages d'échange (export, lecture contrôlée, aperçu, application élément par élément), § 14. |
| `genvar/politique_materiel.py` | Lot 3b : politique de sélection des matériels (statuts, compatibilité technique, classement, contrôle des nouvelles affectations, écarts R-MAT-01, préférence d'affichage), § 15. |
| `genvar/essais_reference.py` | Lot 6 : préparation FAT (documents de référence des cahiers d'essais, identifiants d'essai stables, comparaison d'un cahier rendu à sa référence initiale, rapport documentaire), § 17. |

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
| `provenance.origine` | `existant` (Atelier migré), `socle` (copie du socle livré), `copie` (copie d'une révision publiée d'un référentiel), `package` (import d'un package, lot 4 : la provenance porte en plus `package`, voir § 14.5). |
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
  propres fichiers. La comparaison au socle n'est pas encore proposée (hors lots 1 à 4).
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

## 12. Hors lots 1 à 4

Interface : lot 5 (§ 16) ; préparation FAT : lot 6 (§ 17). Les packages d'échange sont traités au § 14. Aucune suppression de référentiel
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
| Briques des standards (chartes, plans d'adressage, chaînes d'outils, nommages des variables — lot O2) | `standards_ingenierie.json` (`bibliotheque`) | Socle : briques initiales (`charte-ogias`, `adressage-defaut`, `outils-topkapi`, `nommage-exemple` ; cette dernière est ajoutée en mémoire à un fichier d'avant O2, sans écriture). Les autres appartiennent au périmètre pour lequel elles sont créées (champ `perimetre`, absent = Atelier). Un standard n'emploie qu'une brique du socle ou de son référentiel. | `genvar/standards.py` |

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

- Les gammes livrées (socle) restent visibles et décrites pour tous les référentiels ; ce que chaque client préfère,
  déconseille ou interdit est sa politique de sélection, versionnée avec son référentiel (lot 3b, § 15).
- Un standard créé au lot 2 pour un client avec une brique de l'Atelier la garde (rien n'est modifié) ; une nouvelle
  version qui choisirait une AUTRE brique de l'Atelier est refusée.
- L'écran Standards et « Gérer les listes » travaillent sur le périmètre de l'ouvrage ouvert ; le choix explicite d'un
  périmètre et l'action « copier depuis… » viennent avec l'interface (lot 5). Les packages d'échange (lot 4, § 14)
  transportent les bibliothèques d'un périmètre (sauf les listes techniques de la fiche ouvrage, § 14.10).
- `ouvrages_utilisant()` et `standards.utilisation()` comptent toujours tous les référentiels.

## 14. Lot 4 : packages d'échange entre postes

Décision appliquée : note de conception § 8.6 (architecture locale, packages structurés et versionnés, intégrité et
compatibilité contrôlées, conflits détectés, aucun écrasement silencieux, pas de client-serveur ni de base partagée).
Module : `genvar/packages.py`. Tests : `tests/test_referentiels_lot4.py`.

### 14.1 Contenu transporté

| Type d'élément | Contenu | Identité (clé de l'aperçu) |
| --- | --- | --- |
| `referentiel` | TOUTES les révisions publiées (`revisions/Rnnnn.json`, octets d'origine), tête, version, nom, client, statut, provenance d'origine, journal de traçabilité du poste d'origine | `referentiel:<identifiant>` |
| `bibliotheque` | Un élément d'une bibliothèque du périmètre (formats appris, modèles de livrables, profils d'import, gammes déclarées, attributs) et ses fichiers (gabarit Excel, modèle) | `bibliotheque:<référentiel>:<catégorie>:<identifiant>` |
| `brique` | Une brique de standard (charte, plan d'adressage, chaîne d'outils, nommage des variables ; une brique de nommage est contrôlée à l'import) ; les briques livrées (socle) ne voyagent pas | `brique:<famille>:<identifiant>` |
| `standard` | Un standard d'ingénierie (version, historique, briques copiées) | `standard:<identifiant>` |
| `ouvrage` | Le fichier `.ouvrage.json` à l'octet : référence de référentiel, copies figées (`catalogue_snapshot`, `modeles_snapshot`), journaux | `ouvrage:<ident_projet>` |

Sélections d'export (`packages.exporter(selection)`, `Session.exporter_package`) :

| `contenu` | Ce qui est mis dans le package |
| --- | --- |
| `referentiel` | Le référentiel ; avec `bibliotheques: true`, ses cinq bibliothèques, ses standards et toutes ses briques. |
| `standard` | Le standard, ses briques propres (dépendances nécessaires) et son référentiel ; ses bibliothèques sur demande. |
| `ouvrages` | Un ou plusieurs ouvrages d'UN SEUL référentiel et ce référentiel (révisions publiées) ; bibliothèques et standards du référentiel sur demande seulement. |
| `ouvrage_ouvert` (session, serveur) | L'ouvrage ouvert, enregistré, et son référentiel. |

**Confidentialité** : un package ne contient les données que d'un référentiel. Des ouvrages de deux référentiels ne
partent pas ensemble (refus explicite). Un ouvrage n'embarque que son référentiel et sa copie figée ; aucune
bibliothèque sans demande explicite, jamais celles d'un autre périmètre (vérifié par test : ni identifiant, ni nom, ni
contenu du client B dans un package de A). Une brique de l'Atelier employée par le standard d'un client (standard du
lot 2) voyage avec lui comme dépendance et arrive dans le périmètre du référentiel du standard.

Contrôles à l'export : révisions publiées intègres (`verifier_revisions`), tête égale à la dernière révision, au moins
une révision publiée, référence de chaque ouvrage égale à une révision publiée transportée. L'export est noté au
journal du référentiel (« export de package »).

### 14.2 Format et manifeste

Archive `.zip` (`OGIAS_package_<nom>_<date>.zip`) : `manifeste.json` et des entrées aux noms générés
(`referentiels/0001/revisions/R0001.json`, `referentiels/0001/journal_tracabilite.json`,
`bibliotheques/0002/element.json`, `bibliotheques/0002/annexe-0.bin`, `briques/0003.json`, `standards/0004.json`,
`ouvrages/0005.ouvrage.json`).

```json
{
  "format": "ogias-package",
  "version_format": 1,
  "ident": "<uuid hexadécimal, 32 caractères>",
  "cree_le": "2026-12-06T10:00:00+00:00",
  "auteur": "…", "motif": "…",
  "ogias_version": "0.32",
  "ogias_version_min": "0.32",
  "selection": {"contenu": "ouvrages", "referentiel": "<id>", "referentiel_nom": "Client A", "bibliotheques": false},
  "contenu": [
    {"type": "referentiel", "cle": "referentiel:<id>", "ident": "<id>", "nom": "Client A", "client": "A",
     "statut": "actif", "provenance": {…}, "tete": 3, "empreinte": "<sha256 de R0003>", "version": "R0003 du …",
     "revisions": [{"numero": 1, "empreinte": "…", "date": "…", "auteur": "…", "motif": "…",
                    "entree": "referentiels/0001/revisions/R0001.json"}, …],
     "journal": "referentiels/0001/journal_tracabilite.json"},
    {"type": "bibliotheque", "cle": "bibliotheque:<id>:formats_appris:<ident>", "categorie": "formats_appris",
     "referentiel": "<id>", "ident": "<ident>", "nom": "…", "empreinte": "…",
     "entree": "bibliotheques/0002/element.json", "annexes": ["bibliotheques/0002/annexe-0.bin"]},
    {"type": "brique", "cle": "brique:adressage:<ident>", "famille": "adressage", "ident": "…", "nom": "…",
     "referentiel": "<id>", "empreinte": "…", "entree": "briques/0003.json"},
    {"type": "standard", "cle": "standard:<ident>", "ident": "…", "nom": "…", "version": 1, "referentiel": "<id>",
     "empreinte": "…", "entree": "standards/0004.json", "briques": ["adressage:<ident>"]},
    {"type": "ouvrage", "cle": "ouvrage:<ident_projet>", "ident": "…", "nom": "…", "repere": "XTSTRV01",
     "fichier": "XTSTRV01.ouvrage.json", "referentiel": "<id>", "revision": 3, "empreinte": "…",
     "modifie_le": "…", "entree": "ouvrages/0005.ouvrage.json"}
  ],
  "entrees": {"<nom d'entrée>": {"sha256": "<sha256 des octets>", "taille": 1234}, …},
  "empreinte_globale": "<sha256 du manifeste canonique sans ce champ>"
}
```

Empreintes de contenu : révision = empreinte du dépôt (`referentiel_depot.empreinte`) ; élément de bibliothèque =
`perimetres.empreinte_element` (contenu sans provenance, et fichiers) ; brique = contenu sans identifiant, date,
périmètre ni provenance ; standard = contenu sans date de création ni provenance ; ouvrage = contenu sans
`modifie_le` ni provenance. Le manifeste canonique est le JSON trié, sans espaces, en UTF-8.

**Compatibilité** : `version_format` doit être lue par ce programme (`FORMATS_LUS = (1,)`), sinon refus « Version du
format de package inconnue… mettez OGIAS à jour » ; `ogias_version_min` ne doit pas dépasser la version installée ;
un type de contenu ou une catégorie inconnus refusent le package entier. Une évolution du format incrémente
`version_format` ; un ajout compatible garde la version et ajoute des champs facultatifs.

### 14.3 Lecture : intégrité avant toute écriture (`packages.lire`)

Dans l'ordre, chaque défaut refuse le package ENTIER (`PackageRefuse`, message en français) sans rien écrire :

| Contrôle | Limite ou règle |
| --- | --- |
| Taille de l'archive | 30 Mo (le serveur accepte 50 Mo de requête en base64) |
| Archive lisible | signature « PK », archive non corrompue (CRC contrôlé à la lecture de chaque entrée) |
| Nombre d'entrées | 5 000 |
| Nom d'entrée | segments `[A-Za-z0-9_][A-Za-z0-9_.-]*`, 8 niveaux au plus : ni chemin absolu, ni « .. », ni lecteur (`C:`), ni barre oblique inverse, ni caractère de contrôle, ni nom caché ; pas de dossier, pas de doublon, pas de lien symbolique, pas d'archive chiffrée |
| Décompression | 100 Mo en tout, 30 Mo par entrée, taux de compression au plus 100 au-delà de 1 Mo (archive piégée) ; les tailles déclarées bornent la lecture |
| Manifeste | présent, 5 Mo au plus, JSON, format `ogias-package`, compatibilité (§ 14.2), identifiant valide, entrées décrites (SHA-256, taille) |
| Empreinte globale | recalculée et comparée : manifeste modifié refusé |
| Entrées | ni manquante, ni en trop, ni altérée (taille et SHA-256 de chacune) ; chacune rattachée à un seul élément |
| Contenu | révisions consécutives depuis R0001, numéro et empreinte de chaque révision, tête ; élément, brique, standard et ouvrage bien formés et conformes à leur empreinte ; identifiants valides (jamais un chemin) ; chaque élément relève d'un référentiel transporté ; brique de chaque standard et révision de référence de chaque ouvrage présentes |

Le package n'est jamais décompressé sur le disque : il est lu en mémoire, puis seules ses données contrôlées sont
écrites, par le stockage abstrait.

### 14.4 Import en deux temps

**(a) Aperçu** (`packages.analyser`, `Session.apercu_import_package`) : contrôle complet, puis état de chaque élément
face aux données du poste. Rien n'est écrit (ni registre, ni fichier des standards, ni dossier « Projets » : lecture
sans migration ni création ; vérifié par test sur un poste vierge).

| État | Quand | Actions possibles (proposée en gras) |
| --- | --- | --- |
| `nouveau` | identifiant inconnu du poste | **importer**, ignorer |
| `identique` | même identifiant et même empreinte (référentiel : mêmes révisions) | **ignorer** (rien n'est dupliqué) |
| `mise_a_jour` | référentiel : révisions communes identiques, le package en a de plus récentes | **importer** (ajout des seules nouvelles révisions), copie, ignorer |
| `plus_recent_local` | référentiel : le poste a déjà des révisions plus récentes ; standard : version locale plus récente ; ouvrage : modifié plus tard sur le poste | **ignorer**, copie |
| `conflit` | même identifiant et autre contenu ; **révision publiée de même numéro et autre empreinte (bloquant)** ; référentiel archivé, brouillon en cours, Atelier sans historique ou révision locale altérée ; nom ou code déjà pris avec un autre contenu ; code partagé avec le socle | copie (si le type le permet), **ignorer** |
| `bloque` | périmètre cible non inscriptible (référentiel archivé) | **ignorer** |

Quand le référentiel d'un élément peut être importé comme copie, l'élément accepte en plus « importer »
(bibliothèque) ou « copie » (brique, standard identique) : il peut ainsi être placé dans la copie ; face au référentiel
d'origine, « importer » ne remplace toujours rien (échec si un élément différent y est présent).

L'aperçu rend aussi le résumé du package (identifiant, auteur, date, versions, empreinte globale), la compatibilité,
les motifs, l'élément local concerné, les dépendances et une **empreinte d'aperçu** (package + états).

**(b) Application** (`packages.appliquer`, `Session.appliquer_import_package`) : exige `confirmer=True`, l'empreinte
de l'aperçu (sinon « aperçu périmé », rien n'est importé) et une décision par élément parmi ses actions possibles ; un
élément sans décision est IGNORÉ. Le package est relu et recontrôlé. Ordre : référentiels, bibliothèques, briques,
standards, ouvrages. L'état de chaque élément est réévalué au moment de l'écrire : un conflit apparu depuis l'aperçu
fait échouer « importer » au lieu de remplacer.

| Action | Effet |
| --- | --- |
| importer (référentiel nouveau) | Référentiel inscrit sous son identifiant d'origine (identifiants stables entre postes), révisions écrites telles quelles en création exclusive, tête et fichiers en service = dernière révision ; nom suffixé « (import) » s'il est déjà pris. |
| importer (mise à jour) | `Depot.importer_revisions` : seules les révisions qui prolongent l'historique sont ajoutées ; aucune révision existante n'est réécrite. Refusé si archivé, brouillon en cours, historique incohérent. |
| importer (autre élément) | Créé sous son identifiant dans le périmètre du référentiel correspondant ; refusé si un élément de même identifiant ou de même nom est apparu. |
| copie | Nouvel identifiant local (référentiel, élément, brique, standard, `ident_projet` d'un ouvrage), nom suffixé « (copie importée) » ou « (import) » si nécessaire, provenance. Impossible pour une gamme ou un attribut (code partagé par les ouvrages et les modèles). Les éléments qui dépendent d'un référentiel copié vont dans la copie ; un ouvrage rattaché est ré-associé à la copie (même révision, même empreinte). |
| ignorer | Rien. Un référentiel ignoré mais présent sur le poste reste la cible de ses éléments ; une brique ignorée identique à une brique locale est réutilisée par les standards. |

Un ouvrage n'est importé que si la révision de référence existe sur le poste avec la même empreinte dans le
référentiel cible : jamais d'ouvrage rattaché à un référentiel divergent (importer alors le référentiel comme copie).
Le fichier d'un ouvrage nouveau est écrit à l'octet ; il n'est réécrit (provenance, référence) que pour une copie ou
une ré-association. Le fichier écrit doit s'ouvrir, sinon l'élément est défait.

### 14.5 Provenance et traçabilité

- Registre : `provenance.origine = "package"`, `source` (identifiant d'origine), `source_nom`, `source_revision`,
  `source_version`, `source_empreinte` (tête), et `package` : identifiant, auteur, date, empreinte globale, version
  d'OGIAS, date et auteur de l'import, mode (« identifiant conservé » ou « copie »), provenance d'origine.
- Élément de bibliothèque, brique, standard, ouvrage réécrit : champ `provenance` (`origine: "package"`, package,
  auteur et date du package, empreinte du package et de l'élément, élément source, date, auteur et motif de l'import,
  mode, `provenance_anterieure` s'il en avait une).
- Journal du référentiel cible : « import de package » (création, mise à jour, éléments importés). Le journal du poste
  d'origine est gardé tel quel (`<dossier du référentiel>/imports/<package>/journal_tracabilite.json`).
- Journal des imports du poste : `Packages/journal_imports.json` (une entrée par application, chaînée par empreinte :
  package, empreinte, auteurs, dates, décision et résultat de chaque élément, échecs compris).
- Ouvrage réécrit : entrée « import de package » dans `journal_referentiel`.

### 14.6 Tout ou rien par élément

Chaque élément s'écrit à travers une transaction (`_Transaction`, implémentation de l'interface `Stockage`) qui garde
l'état d'avant de chaque clé écrite. En cas d'échec (disque plein, contrôle métier, fichier illisible, erreur
inattendue), toutes les écritures de l'élément sont défaites (fichiers créés supprimés, fichiers modifiés rétablis), le
résultat de l'élément est « échec » avec son motif, et les éléments qui en dépendent ne sont pas importés. Les autres
éléments sont appliqués. Une coupure de courant n'est pas défaite, mais chaque fichier est écrit de façon atomique (le
stockage ne laisse jamais de fichier à moitié écrit).

### 14.7 API et actions du serveur (sans écran)

```python
from genvar import packages
nom, octets = packages.exporter({"contenu": "referentiel", "referentiel": ident, "bibliotheques": True}, auteur="…")
ap = packages.analyser(octets)                                  # rien n'est écrit
r = packages.appliquer(octets, {"referentiel:<id>": "importer", "ouvrage:<id>": "copie"}, ap["empreinte"],
                       confirmer=True, auteur="…", motif="…")    # r["resultats"], r["resume"]
s.exporter_package({"contenu": "ouvrage_ouvert"}); s.apercu_import_package(octets)
s.appliquer_import_package(octets, decisions, ap["empreinte"], confirmer=True)   # relit le référentiel s'il a changé
```

| Route | Action | Règle |
| --- | --- | --- |
| `GET /api/packages` | `packages_web` | Référentiels, standards, ouvrages de « Mes ouvrages » (identifiants), 20 derniers imports, limites. |
| `POST /api/packages/export` | `export_package` | Prépare le package : `contenu`, `referentiel`, `standard`, `ouvrages` (identifiants `ident_projet`, jamais un chemin : seuls ceux de « Mes ouvrages »), `bibliotheques`, `motif`. Rend un jeton. |
| `GET /api/export?quoi=package&jeton=…` | export existant | Téléchargement du package préparé (`application/zip`, nom assaini, `Content-Disposition` sûr) ; réservé à l'interface d'OGIAS (`Sec-Fetch-Site`). |
| `POST /api/packages/import/apercu` | `apercu_import_package` | `contenu` en base64 strict ; aperçu + jeton (un seul aperçu en attente). |
| `POST /api/packages/import/appliquer` | `appliquer_import_package` | `jeton`, `decisions`, `empreinte`, `confirmer: true`, `motif` ; l'aperçu n'est pas réutilisable. |

Toutes ces routes exigent le jeton d'accès du lancement (en-tête `X-OGIAS-Jeton` ou cookie), JSON en POST, origine
locale ; les en-têtes de sécurité (CSP comprise) s'appliquent. Elles n'entrent pas dans l'annulation Ctrl+Z.

### 14.8 Stockage et future collaboration multiposte

Le registre, le dépôt de chaque référentiel, les bibliothèques et les packages écrivent par l'interface `Stockage`
(`genvar/stockage.py`) ; `ecrire_octets` accepte désormais `remplacer=False` (création exclusive des révisions
importées). Seul le fichier historique des standards (`standards_ingenierie.json`) est écrit par `genvar/standards.py`
directement ; l'import le protège par la même transaction (état d'avant sauvegardé puis rétabli en cas d'échec).

Rien n'est construit pour le réseau. L'interface à implémenter pour une collaboration multiposte est décrite par le
protocole `StockageCollaboratif` (sans implémentation) :

| Besoin | Méthode attendue | Règle |
| --- | --- | --- |
| Verrouillage | `verrou_a_bail(cle, limite)` (durée du bail en secondes), `detenteur_verrou(cle)` | Verrou à durée bornée, renouvelé pendant l'opération, repris d'office à expiration ; détenteur lisible (poste, utilisateur, depuis). |
| Versions | `lire_avec_version(cle)` | Chaque clé porte une version (compteur ou empreinte). |
| Écriture sans écrasement | `ecrire_si_version(cle, octets, version)` (version lue) | Échoue si la clé a changé depuis la lecture (écriture conditionnelle), au lieu d'écraser. |
| Résolution des conflits | (règles des packages, § 14.4) | Révision publiée immuable ; même numéro et autre empreinte = conflit bloquant ; copie sous nouvel identifiant avec provenance ; jamais de fusion automatique. |

### 14.9 Sécurité

- Aucun fichier du package n'est extrait sur le disque ; les noms d'entrées ne deviennent jamais des chemins : toutes
  les clés écrites sont construites par le programme à partir d'identifiants validés (référentiel :
  `chemins.valider_identifiant` ; élément : 12 caractères hexadécimaux pour les éléments à fichiers ; ouvrage : nom
  assaini, « Mes ouvrages » seulement, création exclusive).
- Un package n'est pas signé : l'empreinte globale détecte une altération accidentelle ou une archive incohérente, pas
  une falsification délibérée (il suffit de recalculer les empreintes). Comme pour le lot 1 (§ 9), ce n'est ni une
  signature ni une preuve opposable : échanger les packages par un canal de confiance.
- L'auteur est celui de la session du poste d'origine, non authentifié.

### 14.10 Limites du lot 4

- Les listes techniques de la fiche ouvrage (types d'ouvrage, sources, protocoles, supervisions, IHM) ne sont pas
  transportées ; elles se recréent ou se copient localement (`copier_depuis`). Les lieux restent communs à chaque poste.
- Pas de remplacement d'un élément existant par celui du package, même confirmé : copie ou ignorer (règle « aucun
  écrasement »). La seule évolution en place est l'ajout de révisions publiées qui prolongent l'historique.
- Un ouvrage de la corbeille n'est pas pris en compte pour détecter un identifiant déjà présent.
- Un package exporté contient un seul référentiel ; le format en accepte plusieurs (réservé).
- Le contenu métier d'un élément importé est contrôlé comme une copie explicite (`copier_depuis`) : forme et empreinte
  pour tous, règles de reconnaissance rejouées pour une gamme ; une révision publiée n'est pas recontrôlée (elle a été
  validée à sa publication, son empreinte garantit qu'elle n'a pas changé).
- Pas d'écran : choix du contenu, aperçu et décisions viennent avec l'interface (lot 5).

## 15. Lot 3b : politique de sélection des matériels par référentiel client

Décision de l'utilisateur du 06/12/2026 (note de conception § 8, point 11). Module : `genvar/politique_materiel.py`.
Tests : `tests/test_referentiels_lot3b.py`.

### 15.1 Statuts

| Statut (identifiant) | Effet sur une NOUVELLE affectation | Effet sur un ouvrage existant |
| --- | --- | --- |
| Préférée (`preferee`) | Proposée en premier ; une carte préférée est retenue par défaut dans la proposition de matériel pour une nature sans carte choisie | Aucun |
| Autorisée (`autorisee`) | Disponible normalement. **Statut de tout ce qui n'a pas d'entrée** : par défaut toutes les gammes compatibles livrées avec OGIAS sont autorisées, aucune exclusion arbitraire | Aucun |
| Déconseillée (`deconseillee`) | Sélection possible, avec un avertissement rendu à l'API (`avertissements_politique`) | Alerte R-MAT-01 |
| Interdite (`interdite`) | Sélection refusée (`RegleMetier` avec le référentiel, la révision et le motif) | Alerte R-MAT-01 ; l'ouvrage est conservé intégralement |

Une « nouvelle affectation » est le choix ou le changement volontaire : de la gamme d'un ouvrage (champ Automate, à la
création au rattachement, puis à chaque changement de gamme ; un autre libellé de la même gamme n'en est pas un), d'une
carte (`ajouter_module`, changement de référence par `modifier_module`, cartes de `definir_config_materiel`, cartes de
la proposition appliquée par `appliquer_materiel`), d'un processeur, d'une alimentation ou d'un module de communication
(`definir_config_materiel`, `installer_communication`). Rouvrir, consulter, régénérer, exporter, recalculer les adresses
d'un ouvrage ne sont jamais des affectations. Le statut d'une référence est le sien seul : les cartes d'une gamme
interdite restent autorisées pour la maintenance d'un ouvrage existant (c'est le choix de la gamme qui est refusé).
La reprise des réglages d'un ouvrage existant (`reprendre_reglages`) n'est pas contrôlée : elle documente l'installé.

### 15.2 Modèle de données

La politique est une clé facultative du référentiel des modèles (`referentiel_modeles.json`, donc `donnees.modeles` du
brouillon et de chaque révision) :

```json
"politique_materiel": {"version": 1, "regles": [
  {"gamme": "M580", "reference": "", "statut": "interdite", "motif": "Standard 2027 : M340 seulement"},
  {"gamme": "M340", "reference": "BMX DDI 3202K", "statut": "preferee", "motif": ""}]}
```

| Champ | Règle |
| --- | --- |
| `gamme` | Identifiant stable de la gamme : son code (`M340`, `M580`, `STB`, `S4W`, `S7-1500`, ou le code d'une gamme déclarée du périmètre, déjà l'identité d'une gamme au lot 4). |
| `reference` | Vide : la gamme. Sinon une référence du catalogue de la gamme (carte d'E/S, processeur, alimentation, module de communication), écrite comme dans le catalogue ; comparaison sans espaces ni casse. |
| `statut` | `preferee`, `deconseillee`, `interdite` (une entrée `autorisee` est acceptée en lecture ; l'édition retire l'entrée). |
| `motif` | Texte facultatif, une ligne, 200 caractères au plus. |

- Absence de la clé ou d'une entrée = Autorisée. Un référentiel existant n'a pas la clé : **aucun octet ne change**
  (registre, fichiers en service, révisions, empreintes, ouvrages ; vérifié par test). Remettre la dernière entrée à
  « Autorisée » retire la clé : le brouillon redevient identique à l'octet à la révision publiée.
- La politique suit tout le cycle sans code propre : brouillon, contrôle, validation, publication, révisions immuables,
  restauration, empreinte de révision, copie d'un référentiel, packages (les révisions voyagent à l'octet). Le
  classeur Excel du référentiel ne la contient pas ; son import la conserve telle quelle (`referentiel_excel.construire`).
- Contrôles du brouillon (`Depot.controler`) : structure, version, statut valide, doublon (même gamme et même
  référence) = **erreurs** bloquantes ; gamme non décrite pour ce référentiel ou référence absente du catalogue de la
  gamme = **alertes** (l'entrée est alors sans effet ; cas d'une gamme déclarée supprimée ou d'un package reçu sans ses
  bibliothèques). `Depot.differences` liste les écarts de politique (« politique de sélection »).
- Édition (`politique_materiel.modifier_brouillon`, `Session.definir_politique_materiel`) : brouillon exigé ; refus
  pour un référentiel archivé, un statut inconnu, une gamme ni livrée ni déclarée dans le périmètre, une référence hors
  du catalogue de la gamme, un motif invalide. Chaque modification est tracée dans le journal du brouillon ; la
  publication est tracée dans le journal du référentiel.

### 15.3 Moteur de sélection

| Fonction | Rôle |
| --- | --- |
| `gammes_compatibles(referentiel)` | COMPATIBILITÉ TECHNIQUE : gammes décrites dans OGIAS pour ce référentiel (livrées, puis déclarées de son périmètre ; jamais celles d'un autre). |
| `references_gamme(code, referentiel)` | Références du catalogue de la gamme (compatibilité d'une carte, d'un processeur…). |
| `politique_de_session(session)` | Politique applicable à l'ouvrage ouvert : celle de **sa révision de référence** (`Ouvrage.referentiel.revision`, lot 2), jamais celle d'un autre référentiel ni d'une révision plus récente non adoptée. Révision non identifiable (ouvrage antérieur au lot 2, adoption partielle, cycle non démarré) : celle du référentiel de l'ouvrage en service. |
| `politique_gamme(session, gamme, reference="")` | **Fonction unique de décision** : statut, libellé, motif, compatibilité, référentiel, révision source. |
| `controler_affectation(session, gamme, reference)` | Nouvelle affectation : `RegleMetier` si interdite, texte d'avertissement si déconseillée. |
| `selection_gammes(session, automates)` | Liste classée (compatibles d'abord, puis Préférée, Autorisée, Déconseillée, Interdite) ; `propositions` = compatibles et non interdites ; une gamme non décrite n'est jamais proposée, même préférée ; sources d'acquisition de la fiche annotées de la même façon. |
| `selection_references(session)` | Références de la gamme de l'ouvrage, annotées et classées. |
| `ecarts(session)` | Écarts R-MAT-01 de l'ouvrage. |

Les moteurs de génération (variables, adresses, exports, cartes, nomenclature, formats appris) ne lisent jamais la
politique : une génération ne dépend que du contenu figé de l'ouvrage. Seule la PROPOSITION de matériel (suggestion,
non livrable) retient la carte préférée d'une nature sans choix explicite et note les cartes déconseillées ou
interdites ; sans politique, elle est inchangée. Vérifié par test : un ouvrage dont la gamme et une carte deviennent
interdites dans sa révision de référence se rouvre sans réécriture, ses variables, E/S, XSY, TXT, nomenclature et
liste des E/S sont identiques à l'octet avec ou sans politique, la recette ne gagne que des alertes R-MAT-01 et l'état
des livrables ne change pas.

### 15.4 Contrôle qualité R-MAT-01

Règle de cohérence « Gamme ou matériel déconseillé ou interdit par le standard du référentiel » (gravité Alerte, étape
« Liste des E/S et matériel ») : une ligne pour la gamme de l'ouvrage, une par référence employée (cartes, processeur,
alimentation, modules de communication) avec le nombre d'emplois, le statut, le motif, le référentiel et la révision.
Elle figure dans la recette (`/api/recette`) et n'est pas ajoutée aux contrôles qui accompagnent les livrables
(table d'échange Excel) : un livrable historique se reproduit à l'identique. Aucun export n'est empêché.

### 15.5 Préférence d'affichage « masquer »

`Session.masquer_gamme(gamme, masquee)` : préférence LOCALE au poste (`preferences_affichage.json` dans le dossier de
données, par référentiel, hors de tout référentiel, jamais transportée par un package). Elle ne change ni le statut,
ni la politique, ni les propositions, ni les contrôles, ni les générations : `selection_gammes` rend `masquee` pour
chaque gamme et `affichees` (propositions moins les gammes masquées), pour l'écran du lot 5. Une gamme masquée reste
sélectionnable.

### 15.6 API et actions du serveur (sans écran)

```python
s.definir_politique_materiel("M580", "Interdite", motif="Standard 2027")      # brouillon du référentiel lu
s.definir_politique_materiel("M340", "preferee", reference="BMX DDI 3202K")
s.politique_referentiel("brouillon" | "publie" | "R3")                       # règles, statuts, gammes compatibles
s.politique_gamme("M580")            # {gamme, reference, statut, libelle, motif, compatible, referentiel, revision, source}
s.selection_gammes(["Sch - M580", "Sie - S7-1500"]); s.selection_references()
s.prendre_avertissements_selection(); s.anomalies_politique(); s.masquer_gamme("STB", True)
```

| Route | Action | Règle |
| --- | --- | --- |
| `GET /api/materiel/gammes` | `selection_gammes_web` | Gammes avec compatibilité, statut, préférence d'affichage, propositions ; sources de la fiche annotées ; références de la gamme de l'ouvrage. |
| `GET /api/materiel/gamme?gamme=…&reference=…` | `etat_gamme_web` | État d'une gamme ou d'une référence pour l'ouvrage ouvert. |
| `GET /api/referentiel/politique-materiel?source=publie\|brouillon\|R<n>` | `politique_materiel_web` | Politique du référentiel de l'ouvrage ouvert (l'Atelier sans ouvrage). |
| `POST /api/referentiel/politique-materiel/action` | `politique_materiel_action` | `gamme`, `statut`, `motif`, `reference` : écrit dans le brouillon. |
| `POST /api/materiel/masquage` | `masquer_gamme_web` | `gamme`, `masquer` : préférence d'affichage. |

Les réponses de `definir`, `identifier_selection`, `fiche_ouvrage`, `materiel_action` et `modules_action` portent
`avertissements_politique` seulement quand une sélection déconseillée a été faite (sinon réponse inchangée). Pendant la
création d'un ouvrage (fiche en conception, sans référentiel), le choix de la gamme est contrôlé au rattachement, selon
la politique du référentiel du standard choisi (`lier_referentiel`), jamais selon celle de l'Atelier.

### 15.7 Isolation et sécurité

La politique d'un client est dans SON référentiel : elle ne s'applique à aucun autre (vérifié par test), un package
n'en transporte que celle du référentiel exporté. Mêmes limites que le § 9 : sans gestion de droits, toute personne qui
peut publier le référentiel peut changer la politique ; la traçabilité est celle du brouillon et des révisions.

### 15.8 Limites du lot 3b

- Une révision qui ne change que la politique (catalogue identique) ne s'adopte pas par l'adoption type par type
  (aucun écart de type à adopter) : l'ouvrage reste sur sa révision de référence et continue d'appliquer sa politique.
  Il prend la nouvelle politique en adoptant une révision qui comporte aussi des écarts de catalogue, ou à sa
  création. **Levée au lot 5** (§ 16.3) : adoption « de révision » quand aucun type utilisé ne change.
- La suppression d'une gamme déclarée (lot 3) reste possible ; une entrée de politique sur une gamme supprimée devient
  sans effet (alerte au contrôle du brouillon). Pour écarter une gamme sans toucher aux ouvrages, l'interdire.
- Les références autres que celles du catalogue de la gamme (racks, embases, saisies libres) ne portent pas de statut.
- Écrans livrés au lot 5 (§ 16) : édition de la politique, affichage des statuts et masquage.

## 16. Lot 5 : interface

Aucun écran imposé ni étape ajoutée tant qu'il n'existe que l'Atelier : le sélecteur de référentiel n'apparaît
qu'à partir de deux référentiels ; seuls le bouton « Gérer les référentiels » (ruban du Référentiel métier), l'onglet
« Gammes de matériel » et « Échanger des packages… » (menus Fichier et Outils) s'ajoutent. Script :
`sorep_web/static/referentiels-client.js` ; tests : `tests/test_referentiels_lot5.py`,
`tests_web/test_referentiels_interface.py`.

### 16.1 Référentiel affiché

`Session.consulter_referentiel(ident)` : sans ouvrage (ni fichier, ni équipement, ni référence), la session lit le
référentiel choisi, archivé compris ; refusé dès qu'un ouvrage est en cours (un ouvrage ne lit que le sien).
`nouveau()` et la fermeture reviennent à l'Atelier. `Application._perimetre()` rend le référentiel de l'ouvrage
ouvert, sinon le référentiel affiché : bibliothèques, listes et standards créés suivent donc l'écran. Un standard
créé sans brique « référentiel » explicite reçoit le référentiel affiché.

### 16.2 Gestion des référentiels

| Route | Méthode | Rôle |
| --- | --- | --- |
| `GET /api/referentiels` | `referentiels_web` | Liste (archivés compris) : nom, client, statut, dernière révision publiée, empreinte courte, provenance ; référentiel affiché ; consultation possible |
| `GET /api/referentiels/journal?ident=` | `journal_referentiel_web` | Journal (200 dernières entrées, la plus récente d'abord) et contrôle du chaînage |
| `POST /api/referentiels/action` | `referentiels_action` | `creer` (copie du socle ou d'un référentiel), `renommer`, `archiver` / `desarchiver` (confirmation `confirmer: true` et motif de 5 caractères au moins), `choisir` (ouvrage fermé) |

Le référentiel de l'ouvrage ouvert ne peut pas être archivé. Rien n'est supprimé.

### 16.3 Adoption d'une révision sans écart de type

`Session.apercu_adoption_revision()` : adoptable si l'ouvrage a une révision de référence identifiée, si une révision
plus récente est publiée et si aucun type utilisé (type, signaux, règles) ni aucune règle commune ne change ; sinon,
la raison renvoie à l'adoption type par type. L'aperçu donne les changements de politique (`differences`), les types
non utilisés modifiés, les modèles figés conservés, les alertes R-MAT-01 avant et après (calculées avec la politique
de la révision cible) et une empreinte. `adopter_revision(empreinte, confirmer, motif)` exige l'empreinte de
l'aperçu, la confirmation et un fichier enregistré ; sauvegarde du fichier, catalogue figé fusionné sur les seuls
types utilisés (inchangés), référence mise à jour (révision, empreinte), entrée « adoption de révision » au journal
de l'ouvrage ; retour arrière par `annuler_adoption`. Routes : `GET /api/referentiel/adoption-revision`,
`POST /api/referentiel/adopter-revision` (le serveur enregistre avant et après). Le matériel existant n'est jamais
modifié : un écart reste signalé par R-MAT-01.

### 16.4 Écrans

- Fiche de l'ouvrage : référence figée (nom, révision, empreinte courte), bandeau « version plus récente de votre
  référentiel », assistant de migration en quatre étapes (cible, analyse, confirmation, compte rendu ; duplication
  recommandée pour un ouvrage protégé, confirmation renforcée du changement en place).
- Création d'un ouvrage : référentiel déterminé par le standard, en lecture seule.
- Packages : export au choix du contenu ; import en deux temps (aperçu avec décision par élément, confirmation,
  compte rendu) ; jamais d'option d'écrasement pour un conflit.
- Gammes de matériel : compatibilité, statut et motif (brouillon), règles par référence, masquage local distinct ;
  source d'acquisition de la fiche annotée (préférée en tête de sa famille, interdite marquée, masquées retirées de
  la liste) ; avertissement « Déconseillée » affiché en notification d'alerte.
- Fenêtres : `role="dialog"`, `aria-modal`, focus piégé, Échap ; couleurs par jetons `--o-*` seulement, thèmes
  clair et sombre, 1366 × 768.

## 17. Lot 6 : préparation FAT

Décision appliquée : note de conception § 8.9. Module : `genvar/essais_reference.py` (s'appuie sur les cahiers
d'essais existants, `genvar/essais.py`). Tests : `tests/test_referentiels_lot6.py`.

> **Lot O9 (09/12/2026)** : les cahiers d'essais s'appellent désormais « Cahier de recette entrées-sorties et matériel
> automatismes » (FAT · recette en usine, SAT · recette sur site) : vérification des E/S et du matériel déclarés, pas
> un test fonctionnel. Ils s'éditent aussi en Word et en PDF (`genvar/cahier_recette*.py`) ; chaque édition passe par
> `generer` ci-dessous (même document de référence, mêmes identifiants) et est tracée au journal (« édition Word /
> PDF », `tracer_edition`). Identifiants, formats et comparaison à la référence initiale inchangés
> (`docs/AUDIT_OUVERTURE.md` § 14).

### 17.1 Existant réutilisé

| Élément existant | Rôle dans le lot 6 |
| --- | --- |
| `essais.points(session, nature)` | Liste des essais : FAT = une ligne par E/S physique câblée (voie, module), SAT = une ligne par variable de télétransmission. Clé technique `<ident équipement>\|<clé du signal>`. |
| `essais.exporter` | Classeur du cahier (sommaire, une feuille par équipement). Paramètre facultatif `reference` ajouté : sans lui, classeur identique à celui d'avant. |
| `Ouvrage.essais` | Résultats reportés `{"FAT"\|"SAT": {clé: {resultat, remarque, date, visa, adresse}}}`. **Inchangé** : le lot 6 n'y écrit rien. |
| `essais.lire` / `essais.reporter`, route `POST /api/essais/reporter` | Report des résultats dans l'ouvrage (aperçu, confirmation, copie de sécurité). Conservé ; l'aperçu reçoit en plus la comparaison au document de référence. |
| `packages.empreinte_ouvrage` | Empreinte du contenu de l'ouvrage (même calcul que les packages). |
| `Ouvrage.referentiel` (lot 2) | Référence du référentiel (identifiant, révision, empreinte) recopiée dans le document de référence. |
| `StockageLocal` (lot 1) | Écriture atomique et exclusive des documents de référence et des retours. |

### 17.2 Cycle de vie livré

```
ouvrage (version identifiée) ──éditer le cahier──▶ classeur .xlsx  +  document de référence figé (Essais/…)
                                                         │                       ▲
                                                 rempli hors d'OGIAS            │ comparaison (jamais au projet courant)
                                                         ▼                       │
                                         cahier rendu ──reporter (aperçu)──▶ rapport documentaire + suivi
                                                         └─confirmer──▶ retour archivé (fichier rendu à l'octet, rapport)
                                                                         + résultats reportés dans l'ouvrage (existant)
```

1. **Génération** (`essais_reference.generer`, appelée par l'export `essais_fat` / `essais_sat`, unitaire ou dans la
   génération groupée) : le serveur enregistre d'abord l'ouvrage s'il a des modifications non enregistrées ; le
   document de référence note la version utilisée (indice, statut, fichier, date d'enregistrement, empreinte du
   contenu, `enregistree`) et la référence du référentiel (identifiant, nom, révision, empreinte, version du
   catalogue ; `identifiee: false` quand la révision n'est pas identifiable : elle n'est jamais devinée).
2. **Identifiants stables** (§ 17.3).
3. **Conservation** : `reference.json` et le classeur édité `cahier.xlsx` (à l'octet, SHA-256 noté) en création
   exclusive. Une nouvelle édition crée un nouveau document ; aucun n'est réécrit ni supprimé par le programme.
4. **Export** : le classeur porte en plus, dans le sommaire, l'identifiant de génération, le référentiel et la version
   de l'ouvrage, et la mention « sa conformité documentaire ne prouve pas la conformité fonctionnelle » ; chaque
   ligne porte son identifiant d'essai (dernière colonne « Identifiant d'essai (ne pas modifier) »).
5. **Réimport** : le cahier rendu est comparé au document de référence dont il porte l'identifiant de génération
   (`analyser_retour`, `comparer`), contrôlé avant usage (empreinte du document, SHA-256 du classeur conservé, même
   ouvrage). Jamais au projet courant, jamais à la dernière révision du référentiel : un projet modifié depuis
   l'édition ne change pas le rapport (vérifié par test).
6. **Détection** (état documentaire de chaque essai de la référence) :

   | État | Sens |
   | --- | --- |
   | `inchangé` | Ligne présente, contenu descriptif identique (Nom, Désignation, Nature, Adresse, Module/Registre, Voie/Libellé, À vérifier, Clé). |
   | `modifié` | Ligne présente, au moins un de ces champs modifié dans le fichier (champ, valeur de référence, valeur lue). |
   | `supprimé` | Ligne absente alors que la feuille de son équipement est rendue. |
   | `manquant` | Feuille de l'équipement absente du fichier rendu. |

   S'y ajoutent les lignes **ajoutées** (identifiant absent ou inconnu de la référence) et **en double**, et pour le
   suivi : résultat renseigné (Conforme, Non conforme, Sans objet) ou non, résultat illisible (erreur), réserves
   (essais Non conformes, avec remarque, date et visa), `termine` quand tous les essais ont un résultat lisible.
7. **Rapport** de conformité DOCUMENTAIRE et de suivi des essais : dans l'aperçu du report (écran « Reporter le
   cahier rempli »), et en classeur (`exporter_rapport` ; feuilles Synthèse, Essais, Réserves, Ajouts et doublons ;
   téléchargement `GET /api/export?quoi=rapport_essais&generation=<id>&retour=<n>`, lien « Rapport documentaire du
   retour n° » sur la carte du cahier). L'avertissement `AVERTISSEMENT` figure en tête de chaque rapport, dans
   l'aperçu et dans le sommaire du cahier : **la conformité documentaire n'est jamais une preuve de conformité
   fonctionnelle**.
8. **Archivage du retour** à la confirmation du report : `retours/<nnnn>/cahier_rendu.xlsx` (octets reçus) et
   `rapport.json`, numérotés, en création exclusive (un retour n'en remplace jamais un autre).

Un cahier édité avant le lot 6 (sans identifiant de génération) reste reportable comme avant ; l'aperçu indique
« comparaison documentaire impossible » avec le motif.

### 17.3 Identifiants d'essai stables

- Forme : `<nature>-<identifiant interne de l'équipement>-<clé du signal>-<nature du point>`, par exemple
  `FAT-695c257e-ES_FDC_FER-ET`. L'identifiant interne de l'équipement (`Equipement.ident`) ne change ni avec le
  repère, ni avec le numéro, ni avec le libellé ; la clé du signal est `FAMILLE_CODE`. Ni l'ordre, ni le repère, ni le
  nom, ni la désignation n'entrent dans l'identifiant (vérifié par test : renumérotation, libellés et ordre changés).
- Registre de l'ouvrage `Essais/<ident_projet>/identifiants.json` : identifiant → définition (nature, équipement,
  clé, point, type d'équipement), date et génération de la première attribution. Il ne fait que grandir : un
  identifiant retiré de l'ouvrage y reste. Une même définition retrouve toujours son identifiant ; une autre
  définition qui dériverait un identifiant déjà pris (identifiant interne repris par un équipement d'un autre type)
  reçoit `~2`, `~3`… : **un identifiant n'est jamais réattribué**.
- La clé technique historique `<ident>|<clé>` des résultats (`Ouvrage.essais`) est conservée telle quelle ; le
  document de référence porte les deux.

### 17.4 Stockage

```
<dossier de données>/Essais/<ident_projet>/
  identifiants.json                        registre des identifiants d'essai attribués (ne fait que grandir)
  journal.json                             journal chaîné : génération, réimport
  references/<identifiant de génération>/
    reference.json                         document de référence figé (création exclusive)
    cahier.xlsx                            classeur édité, à l'octet (création exclusive)
    retours/0001/cahier_rendu.xlsx         cahier rendu, à l'octet
    retours/0001/rapport.json              rapport de la comparaison
  .essais.lock                             verrou d'opération (pendant une édition seulement)
```

L'identifiant de l'ouvrage (`ident_projet`, hexadécimal) et l'identifiant de génération (uuid, 32 caractères
hexadécimaux) sont contrôlés avant de former une clé : jamais un chemin fourni par l'utilisateur.

### 17.5 Ce qui est fait, ce qui reste (préparation, pas un module FAT complet)

Fait et testé : document de référence figé, conservation du classeur édité, identifiants stables jamais réattribués,
comparaison au document de référence initial (modifié, supprimé, manquant, ajouté, doublon, résultat renseigné ou
non, réserves), rapport documentaire et de suivi (aperçu et classeur), archivage des retours, aucune écriture dans les
résultats de l'ouvrage par la comparaison, rétro-compatibilité des cahiers et des ouvrages.

**Reste à faire** (non livré, à ne pas présenter comme terminé) :

- Écran dédié à l'historique des éditions et des retours (seule la dernière édition et son dernier retour sont
  affichés sur la carte du cahier ; l'API `lister_references` et `journal` rendent tout).
- Report des résultats à partir du document de référence : le report dans l'ouvrage reste celui des cahiers (clé
  technique, comparaison au point courant, résultat remplacé après aperçu et confirmation, copie de sécurité). Un
  résultat déjà reporté et différent est remplacé après confirmation (l'état d'avant est dans la copie de sécurité et
  le retour archivé) ; une validation explicite par essai (« garder l'ancien » / « prendre le nouveau ») n'est pas
  faite.
- Levée des réserves (cycle réserve ouverte, levée, contre-essai) : les réserves sont listées, pas suivies dans le
  temps.
- Les documents de référence ne voyagent pas dans les packages (lot 4) ni dans une duplication d'ouvrage : ils
  restent sur le poste qui a édité le cahier. Un cahier rendu sur un autre poste se reporte, sans comparaison.
- Pas de signature : comme les révisions et les packages, un document de référence est protégé par empreinte contre
  l'altération accidentelle, pas contre la falsification (§ 22).
- Modèles de cahiers personnalisés par client (gabarit Word ou Excel d'un client) : non traités.

## 18. Vue d'ensemble

```
                    ┌──────────────────────────── poste (dossier de données) ───────────────────────────┐
  Socle livré       │  Registre (referentiels.json)                                                      │
  (lecture seule) ──┼─copie─▶ Référentiel « Atelier » ┐   Référentiel client A ┐   Référentiel client B …   │
                    │         dépôt : brouillon,      │   (même structure)      │                           │
                    │         révisions R0001… immuab.│                         │                           │
                    │         politique_materiel      │                         │                           │
                    │         journal chaîné          │                         │                           │
                    │   Périmètre (bibliothèques) ────┤   Périmètre A ──────────┤   (jamais partagé)        │
                    │   Standards ──brique référentiel┘   Standards A ──────────┘                           │
                    │        │ création                                                                    │
                    │        ▼                                                                             │
                    │   Ouvrage : copie figée + référence {référentiel, révision, empreinte} + provenance    │
                    │        │ adoption / migration contrôlées          │ édition d'un cahier             │
                    │        ▼                                          ▼                                  │
                    │   (aperçu, confirmation, sauvegarde,     Essais/<ouvrage>/ : documents de référence, │
                    │    retour arrière, journal de l'ouvrage)  identifiants, retours, rapports            │
                    └───────────────────┬──────────────────────────────────────────────────────────────────┘
                                        │ packages .zip (manifeste, empreintes) : référentiel, bibliothèques,
                                        ▼ standards, ouvrages d'UN référentiel ; import en deux temps
                                    autre poste
```

| Élément | Où | Portée | Section |
| --- | --- | --- | --- |
| Registre | `referentiels.json` | poste | § 4 |
| Référentiel et révisions | `Referentiel/` (Atelier), `Referentiel/clients/<id>/` | référentiel | § 3, § 7 |
| Standards | `standards_ingenierie.json` | référentiel désigné par la brique « référentiel » | § 11.1 |
| Bibliothèques (formats, modèles, profils, gammes, attributs, listes) | emplacements historiques (Atelier), `Referentiel/clients/<id>/bibliotheques/` | socle + référentiel | § 13 |
| Politique de matériel | dans le contenu versionné du référentiel | révision | § 15 |
| Ouvrage | `Projets/*.ouvrage.json` | ouvrage, figé sur sa révision | § 11.2 |
| Packages | `.zip` échangés, `Packages/journal_imports.json` | échange | § 14 |
| Documents FAT | `Essais/<ident_projet>/` | ouvrage, figés par édition | § 17 |

## 19. Modèle de données consolidé

### 19.1 Registre (`referentiels.json`)

| Champ | Type | Règle |
| --- | --- | --- |
| `format`, `version` | texte, entier | `ogias-registre-referentiels`, 1 |
| `par_defaut` | identifiant | `atelier` |
| `identifiants_attribues` | liste | tous les identifiants jamais attribués (jamais réutilisés) |
| `referentiels[].ident` | identifiant | `atelier` ou uuid hexadécimal ; immuable |
| `referentiels[].nom`, `client` | texte | modifiables ; nom unique (80 caractères) |
| `referentiels[].statut` | `actif` / `archivé` | archivé : lisible, pas de brouillon, pas de nouvel ouvrage |
| `referentiels[].emplacement`, `stockage` | clé, texte | dossier du dépôt ; `historique` ou `client` |
| `referentiels[].provenance` | objet | `origine` (`existant`, `socle`, `copie`, `package`), `source`, `source_nom`, `source_revision`, `source_version`, `source_empreinte`, `derive_de` (réservé à l'héritage, `null`), `package` (import) |
| `cree_le`, `cree_par`, `archive_le`, `archive_par`, `motif_archivage` | texte | traçabilité |

### 19.2 Ouvrage : `referentiel` et `provenance` (facultatifs)

| Champ | Type | Règle |
| --- | --- | --- |
| `referentiel.ident` | identifiant | absent : lu comme `atelier`, révision inconnue (sans réécriture) |
| `referentiel.nom` | texte | nom au moment du rattachement |
| `referentiel.revision`, `empreinte` | entier, SHA-256 | révision publiée de la copie figée ; `null` / vide si non identifiable |
| `referentiel.le`, `partielle` | texte, booléen | date ; adoption partielle |
| `provenance.ident_projet`, `fichier`, `referentiel`, `revision`, `le`, `motif` | | ouvrage né d'une duplication vers un autre référentiel |
| `provenance.origine = "package"` … | | ouvrage importé comme copie (§ 14.5) |

La copie figée (`catalogue_snapshot`, `modeles_snapshot`) reste la source de vérité ; `essais` (résultats) est
inchangé par le lot 6.

### 19.3 Politique de matériel (`politique_materiel`, clé facultative du référentiel des modèles)

| Champ | Type | Règle |
| --- | --- | --- |
| `version` | entier | 1 |
| `regles[].gamme` | code | gamme livrée ou déclarée dans le périmètre |
| `regles[].reference` | texte | vide = la gamme ; sinon une référence du catalogue de la gamme |
| `regles[].statut` | `preferee` / `deconseillee` / `interdite` | absence d'entrée = Autorisée |
| `regles[].motif` | texte | 200 caractères au plus |

### 19.4 Manifeste de package (`manifeste.json`)

| Champ | Type | Règle |
| --- | --- | --- |
| `format`, `version_format` | texte, entier | `ogias-package`, 1 (lu : `FORMATS_LUS`) |
| `ident`, `cree_le`, `auteur`, `motif` | | identifiant uuid ; auteur non authentifié |
| `ogias_version`, `ogias_version_min` | texte | refus si la version installée est plus ancienne |
| `selection` | objet | contenu demandé |
| `contenu[]` | objets typés | `referentiel`, `bibliotheque`, `brique`, `standard`, `ouvrage` (§ 14.2) |
| `entrees` | objet | nom d'entrée → `{sha256, taille}` |
| `empreinte_globale` | SHA-256 | du manifeste canonique sans ce champ |

### 19.5 Document de référence FAT (`Essais/<ident_projet>/references/<id>/reference.json`)

| Champ | Type | Règle |
| --- | --- | --- |
| `format`, `version_format` | texte, entier | `ogias-reference-essais`, 1 |
| `ident` | uuid hexadécimal (32) | identifiant de génération, écrit dans le sommaire du cahier |
| `nature`, `titre` | `FAT` / `SAT`, texte | |
| `cree_le`, `auteur`, `ogias_version` | texte | auteur = session du système ou saisi, non authentifié |
| `ouvrage` | objet | `ident_projet`, `repere`, `libelle`, `indice`, `statut`, `fichier`, `modifie_le`, `enregistree`, `empreinte_contenu` (calcul des packages) |
| `referentiel` | objet | `ident`, `nom`, `revision`, `empreinte`, `partielle`, `identifiee`, `version_catalogue` |
| `colonnes` | objet | champ → en-tête du cahier (contenu descriptif comparé) |
| `essais[]` | objets | `id` (stable), `cle` (clé technique historique), `eq`, `repere`, `libelle_eq`, `feuille`, `nom`, `designation`, `nature`, `adresse`, `complement1`, `complement2`, `verifier`, `prerempli` (résultat déjà reporté écrit dans le cahier) |
| `cahier` | objet | `fichier`, `sha256`, `taille` du classeur conservé |
| `empreinte` | SHA-256 | du document canonique sans ce champ |

Registre des identifiants (`identifiants.json`) : `format` `ogias-identifiants-essais`, `version`, `ident_projet`,
`identifiants` : identifiant → `{definition: [nature, équipement, clé, point, type d'équipement], attribue_le,
generation, repere, nom}`. Rapport d'un retour (`rapport.json`) : `format` `ogias-retour-essais`, `generation`,
`reference` (résumé), `compare_le`, `avertissement`, `documentaire` (`conforme`, `ecarts`, `inchangé`, `modifié`,
`supprimé`, `manquant`, `ajoutés`, `doublons`), `suivi` (comptes par résultat, `renseignés`, `total`, `termine`),
`reserves`, `essais`, `ajoutes`, `doublons`, `erreurs`, `retour`, `fichier_rendu`, `sha256_fichier_rendu`,
`enregistre_par`.

## 20. Invariants

| Invariant | Garantie | Vérification |
| --- | --- | --- |
| Immuabilité | Révision publiée, document de référence FAT, classeur conservé et retour : création exclusive, jamais réécrits ; altération détectée par empreinte et refusée. | lots 1, 4, 6 (tests d'altération) |
| Identifiants stables | Référentiel (uuid jamais réutilisé, `identifiants_attribues`), ouvrage (`ident_projet`), équipement (`ident`), essai (dérivé, registre qui ne fait que grandir) ; noms affichés modifiables sans effet sur l'identité. | lots 1, 4, 6 |
| Isolation | Un ouvrage ne lit que son référentiel ; bibliothèques, politique et standards d'un client invisibles des autres ; un package ne contient qu'un référentiel. | lots 1 à 4, 3b |
| Aucun écrasement silencieux | Conflits de package bloquants ou copie ; copie de bibliothèque avec confirmation par empreinte ; adoption et migration avec aperçu, confirmation, sauvegarde ; nom de feuille Excel et réglages de formats appris trop longs refusés au lieu d'être coupés ; libellé de supervision trop long gardé entier et signalé (R-VAR-10) ; comparaison FAT sans écriture dans les résultats. | tous les lots, revue du 06/12 |
| Reproductibilité | Les moteurs ne lisent que la copie figée de l'ouvrage ; politique, registre et documents FAT n'entrent dans aucune génération ; un ouvrage existant régénère des livrables identiques à l'octet. Le cahier d'essais n'est pas reproductible à l'octet (date d'édition) : c'est le classeur conservé qui fait foi. | lots 2, 3b, 6 |
| Traçabilité | Journaux chaînés : référentiel, ouvrage (`journal_referentiel`), imports de packages, cahiers d'essais. | `verifier_journal`, `essais_reference.journal` |

## 21. Migration et compatibilité

- Aucune étape de migration pour le lot 6 : un ouvrage n'est ni lu autrement ni réécrit ; le dossier `Essais/`
  n'apparaît qu'à la première édition d'un cahier.
- Fichiers : un cahier sans identifiant de génération (antérieur) se reporte comme avant ; le classeur édité gagne
  quatre lignes de sommaire et une colonne finale, lues par nom d'en-tête (le report historique les ignore).
  `essais.exporter` sans document de référence produit le classeur d'avant.
- Les lots 1 à 5 sont inchangés : migration idempotente de l'existant en « Atelier (par défaut) » sans changement
  d'octet (§ 5, § 13.6), ouvrages antérieurs lus comme Atelier (§ 11.2), politique absente = Autorisée (§ 15.2).
- Version des formats : registre 1, package 1, document de référence 1, registre des identifiants 1. Une évolution
  incompatible incrémente la version et un programme plus ancien refuse explicitement.

## 22. Limites de sécurité (consolidées)

- **Aucune gestion de droits utilisateurs** : toute personne ayant accès au poste et au dossier de données peut créer,
  publier, archiver un référentiel, changer une politique, importer un package, éditer un cahier ou reporter des
  résultats. L'auteur noté n'est pas authentifié.
- **Journaux chaînés non infalsifiables** : les empreintes et le chaînage détectent une modification accidentelle ou
  maladroite, pas une falsification délibérée (il suffit de recalculer les empreintes).
- **Packages non signés** ; **documents de référence FAT non signés** : l'empreinte n'est ni une signature ni une
  preuve opposable. Échanger par un canal de confiance ; conserver hors du poste les révisions et documents de
  référence qui servent de base contractuelle.
- **Conformité documentaire ≠ conformité fonctionnelle** : un rapport sans écart dit seulement que le cahier rendu
  correspond au document de référence ; il ne prouve ni que les essais ont été faits, ni que l'installation fonctionne.
- **Pas de verrou réseau** ; le cloisonnement des clients protège contre la réutilisation involontaire, pas contre un
  accès délibéré au dossier de données.

## 23. Ce qui reste après le lot 6

- Préparation FAT : voir § 17.5 (historique à l'écran, report à partir du document de référence avec décision par
  essai, cycle des réserves, transport des documents de référence par package, signature).
- Héritage (option C) : modèle préparé (`derive_de`), moteur non implémenté (décision § 8.7).
- Comparaison d'un référentiel client au socle livré : non proposée (§ 6).
- Stockage collaboratif multiposte : interface documentée (§ 14.8), non implémentée.
- Listes techniques de la fiche ouvrage non transportées par les packages (§ 14.10).
- `ouvrages_utilisant()` et `standards.utilisation()` comptent tous les référentiels (§ 11.6, § 13.7).

## 24. Lot O1 : outil ouvert, réglages livrés présentés comme un exemple (07/12/2026)

Audit et plan complets : `docs/AUDIT_OUVERTURE.md`. Principe : OGIAS n'embarque la norme d'aucun client ; ce qui est
livré est un exemple nommé, chacun définit son standard.

- **Socle des listes de la fiche ouvrage** (`sorep_web/referentiel_ouvrage.py`) : `DEFAUT["lieux"]` ne contient plus
  que `LIEU_EXEMPLE` (EXPL, fictif). Les 15 communes historiques (`COMMUNES_HISTORIQUES`) ne servent plus qu'à la
  compatibilité. Lecture sans fichier (`_sans_fichier`) : aucun ouvrage → listes livrées, rien d'écrit ; des ouvrages
  (projets et corbeille) → liste historique si l'un d'eux emploie un de ses codes (ou un code du 6 novembre), sinon
  listes livrées, et dans les deux cas la liste est **enregistrée** pour ne plus jamais basculer. Un fichier enregistré
  n'est jamais modifié par ce lot ; s'il n'a pas de clé `lieux`, la liste historique s'applique. Les lieux restent
  communs à tous les référentiels (§ 13).
- **Regroupement d'un lieu** : la clé `regie` est conservée, mais sa valeur est libre (1 à 40 caractères) au lieu de
  l'énumération ESB / RESO / AUTRE.
- **Standards** (`genvar/standards.py`) : le standard livré `standard-initial` s'appelle « Exemple OGIAS », ses
  briques « … d'exemple » ; identifiants inchangés. Renommage d'affichage d'un fichier existant par
  `_presenter_exemple`, seulement sur les noms et la description d'origine, sans écriture à la lecture. Les ouvrages
  gardent la référence copiée à leur création.
- **Codification** (`genvar/codification.py`) : règle d'abréviation conservée comme exemple ; aucune exception livrée.
- **Inchangé** : moteurs de génération (empreintes à l'octet, `tests/test_ouverture_o1.py`), charte d'exemple et
  format « 12 », dossier de données `SOREP/GenerateurVariables_Atelier` et `SOREP_DATA_DIR` (noms historiques gardés
  pour retrouver les données).
- **Lot O2** (prévu) : brique « nommage des variables » du standard (modèles à jetons, préfixes, séparateur, casse,
  longueurs par outil cible, collisions), défaut identique à l'octet au nommage actuel (`docs/AUDIT_OUVERTURE.md` § 4).

## 25. Lot O3 : format du repère composé par le client (08/12/2026)

Détail : `docs/AUDIT_OUVERTURE.md` § 8.

- **Catalogue** (`genvar/charte.py`, `CATALOGUE`, `catalogue()`) : seize segments (ouvrage : lieu, site, unité, zone,
  ligne, fonction, niveau, type, numéro, année ; équipement : sous-ensemble, famille, code du type, numéro, code et
  numéro ; texte fixe dans les deux). Chaque segment : partie, libellé, bornes de longueur, caractères permis,
  sources de valeur (`SOURCES` : liste, saisie, correspondance, référentiel, numérotation). Longueur exacte par
  segment. Les six segments historiques (`HISTORIQUES`) gardent leur forme normalisée d'avant.
- **Moteur** : `charte.valeur(segment, ouvrage, eq)` est la seule source des valeurs (aucune valeur client codée) ;
  `prefixe`, `repere`, `decouper` (import d'inventaire) et `ecarts_segments` (R-OUV-07) s'appuient dessus. Une charte
  d'exemple ou absente garde le chemin de code d'avant (`de_ouvrage` → `None`).
- **Modèle de données** :

| Champ | Type | Règle |
| --- | --- | --- |
| `ouvrage.segments` | {type: code} | valeurs des segments élargis ; **absent** du fichier quand vide (octets inchangés) |
| `charte.ouvrage[i].source` | `liste` \| `saisie` | segments élargis seulement |
| `charte.equipement[i].valeurs` | [{code, libelle, types}] | segment famille : table figée dans la charte copiée dans l'ouvrage |
| `referentiel_identification.json` → `valeurs_segments` | {type: [{code, libelle[, types]}]} | listes communes par segment ; clé absente = listes vides, lue sans écriture |

- **API** : `/api/standards` (`charte_meta.catalogue`, `sources` ; `motifs.segments` par standard),
  `/api/standards/charte-apercu` (`bilan`, charte normalisée), `/api/standards/action` (renvoie `brique`, identifiant
  de la brique créée), `/api/listes-ouvrage` (`valeurs_segments`, `segments_listes`), `/api/listes-ouvrage/action`
  (groupe `segment:<type>`, `types` pour une famille), `/api/listes-ouvrage/importer` (tout ou rien),
  `/api/fiche-ouvrage` (`identification.segments`).
- **Invariants** : aucun renommage silencieux (valeurs copiées dans l'ouvrage, table des familles figée, charte d'un
  ouvrage équipé inchangeable, changement de segment soumis à confirmation) ; plafond de 32 caractères du repère.

## 26. Lot O8 : référentiel et standards modifiables facilement, dans OGIAS ou dans Excel (09/12/2026)

Détail et audit : `docs/AUDIT_OUVERTURE.md` § 13.

- **Un seul moteur pour l'Excel et l'éditeur** (`genvar/standards_excel.py`, format `OGIAS-STANDARD-1`) :
  `exporter` (un classeur par standard, un onglet par brique, validations de données, identifiants stables, empreinte
  du standard et des listes), `lire` (proposition + erreurs par onglet et ligne ; `StandardInvalide` pour un classeur
  étranger ; formules et macros refusées par `classeur_sain`), `analyser` (normalise chaque brique par
  `charte.controler`, `nommage.controler`, `controler_plages`, listes des outils ; `nommage.verifier_avec_charte` ;
  différences {objet, id, action, champs, conséquence} ; rien n'est écrit), `appliquer` (tout ou rien : nouvelles
  briques — ou reprise d'une brique identique de la bibliothèque —, puis `reviser_standard` avec motif ou
  `creer_standard`, puis listes ; le fichier des standards est restauré sur exception).
- **Immuabilité** : une brique ne se modifie jamais ; un standard publié non plus (nouvelle version ou nouveau
  standard) ; le standard d'exemple se copie en nouveau standard. Un ouvrage garde sa copie.
- **Listes de valeurs** : `referentiel_ouvrage.appliquer_changements` (suppressions explicites, modifications, ajouts ;
  fichiers commun et de périmètre restaurés si un changement est refusé). Une valeur absente du classeur n'est jamais
  supprimée (alerte) ; renommer un code est refusé (supprimer puis ajouter).
- **API** (`/api/standards/action`) : `proposition` (contenu modifiable d'un standard pour l'éditeur),
  `importer_apercu` (classeur), `edition_apercu` (proposition de l'éditeur), `appliquer_modifications` (exige
  `confirmer: true`, l'empreinte de l'aperçu, aucune erreur de lecture, et une nouvelle analyse identique) ;
  `/api/export?quoi=standard&ident=…`.
- **Référentiel** : `analyser_classeur_referentiel` compare à la révision publiée quand il n'y a pas de brouillon
  (`brouillon_cree`) ; `integrer_classeur_referentiel` crée alors le brouillon à l'intégration, après avoir vérifié
  qu'aucun brouillon n'est apparu et que la révision publiée n'a pas changé. L'édition en place de l'interface emploie
  la modification élémentaire existante `editer` (`modifier_signal`, `ajouter_signal`, `supprimer_signal`).
- **Compatibilité** : lecture des standards, référentiels et listes sans écriture ; empreintes O1/O2 inchangées ;
  composeur O7 inchangé (paramètre facultatif `chartePartie` pour partir du format en cours).

## 27. Lot O10 : fiche client du référentiel, regroupement et matériel du site du cahier de recette (09/12/2026)

Détail et audit : `docs/AUDIT_OUVERTURE.md` § 15.

- **Fiche client** (`genvar/fiche_client.py`, format `ogias-fiche-client`) : présentation du cahier de recette
  propre au client — couleur d'accent, pied de page, logo. Rangée dans le dossier du référentiel du client par le
  stockage abstrait : `Referentiel/clients/<id>/fiche_client/fiche.json` et `logo.png` (clés calculées, jamais un
  chemin fourni). Le nom du client reste le champ `client` du registre. L'Atelier n'a pas de fiche.
- **Versionnement** : compteur `version` propre à la fiche, empreinte SHA-256 du contenu (couleur, pied,
  `logo_sha256`), entrée « fiche client » au journal chaîné du référentiel à chaque changement (aucune écriture si
  rien ne change). La fiche est **hors des révisions publiées** : elle ne modifie ni leur contenu ni leur empreinte,
  ni le cycle brouillon / publication (une donnée de présentation ne fait pas bouger une référence d'ingénierie).
  Référentiel archivé : fiche en lecture seule.
- **Résolution** (`pour_ouvrage`) : référentiel de l'ouvrage → fiche si présente et valide, sinon réglages du poste
  (`genvar/personnalisation.py`, lot O9) ; entreprise toujours du poste. Lue à l'édition, jamais copiée dans
  l'ouvrage ; l'édition trace la source et l'empreinte de la présentation (`essais_reference.tracer_edition`).
- **Packages** : élément `referentiel` + champ facultatif `fiche_client` {`entree`
  `referentiels/<k>/fiche_client.json`, `logo` `referentiels/<k>/logo_client.png` ou vide, `empreinte`}, absent sans
  fiche. Lecture : format, empreinte, logo re-normalisé, sinon package refusé. Aperçu : `nouvelle` (importée, y
  compris pour un référentiel identique, qui passe en `mise_a_jour`), `identique`, `différente` (conservée, jamais
  écrasée). Écriture dans la transaction du package, tracée au journal du référentiel.
- **Ouvrage** : clé facultative `recette` (`genvar/recette_ouvrage.py`) — `regroupement_fat` (`carte` ; défaut
  `equipement` non écrit) et `materiel_site` (lignes contrôlées) ; omise quand vide, donc un ouvrage existant garde
  ses octets. Le regroupement ne change que l'ordre et les feuilles ; les identifiants d'essai et la comparaison à la
  référence initiale sont inchangés.
- **Génération groupée** : classeur, Word et PDF d'une même nature issus d'un seul document de référence
  (`cahier_recette.editer_jeu`).

