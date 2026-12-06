# Architecture des référentiels (lot 1 du référentiel par client)

Référence : `docs/NOTE_CONCEPTION_REFERENTIEL_CLIENT.md` (option B validée le 06/12/2026, § 8 et § 9).
Ce document décrit ce qui est livré par le **lot 1** : stockage par référentiel, migration de l'existant, modèle de
données préparé à l'héritage, cycle de vie complet avec archivage et immutabilité, journal de traçabilité, abstraction
de stockage. Les lots suivants (lien avec le standard et l'ouvrage, listes et bibliothèques par client, packages
d'échange, interface) s'appuient sur cette base.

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

Les moteurs de génération (adressage, exports, cartes, formats appris) ne changent pas : ils reçoivent un catalogue.
`genvar/session.py`, les standards et l'interface ne sont pas encore branchés (lots 2 et 5) : ils utilisent l'Atelier,
exactement comme avant.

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

## 10. API Python (lot 1)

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
```

## 11. Hors lot 1

Lien standard, référentiel et ouvrage, adoption par référentiel (lot 2) ; listes, gammes, formats appris et modèles de
livrables par client (lot 3) ; packages d'échange (lot 4) ; interface (lot 5) ; recette et préparation FAT (lot 6).
Aucune suppression de référentiel n'est proposée : l'archivage la remplace.
