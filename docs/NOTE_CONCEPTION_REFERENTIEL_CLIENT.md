# Note de conception : un référentiel par client

Statut : **à valider**. Rien n'est développé. Date : 06/12/2026.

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
