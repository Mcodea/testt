# Audit des vues : surcharge d'information et divulgation progressive

*Audit en lecture seule, 09/12/2026, OGIAS 0.32. Aucun fichier de code n'a été modifié.*

Retour de l'utilisateur : « il faut améliorer les vues : parfois il y a plein d'informations et
l'utilisateur est submergé, ce n'est pas bon ». Ce document identifie, écran par écran, ce qui
surcharge l'opérateur (ingénieur d'études ou automaticien) et propose une refonte concrète fondée sur la
**divulgation progressive** : l'essentiel visible d'emblée, le détail à la demande.

## 0. Méthode et jeu de données

- Serveur réel lancé avec `SOREP_DATA_DIR` dans un dossier temporaire, à partir de
  `exemples/OGIAS_exemple_XTSTRV01.ouvrage.json` enrichi par l'API : **25 équipements**, tous
  validés (échelles analogiques renseignées), **51 E/S** validées, matériel calculé et implanté mais
  pas encore validé, **168 variables** proposées et non validées, plus 2 ouvrages courts (3 équipements).
  C'est l'état typique d'un ouvrage « au milieu du parcours » : c'est là que la surcharge apparaît.
- Captures Chromium (Playwright, `deviceScaleFactor` 2) en thème clair et sombre, à 1440 × 900 et
  1024 × 768, de 17 vues, plus des captures « défilées » pour le contenu sous la ligne de flottaison.
  Captures : `/tmp/claude-0/-home-user-testt/99b96e75-ba05-588a-b038-dc769e7ae52f/scratchpad/vues/`
  (nommage `NN-ecran_largeur_theme.png`, `NN-ecran_defilN.png`, métriques dans `metriques.json`).
- Mesures automatiques dans chaque vue (1440 px, clair) : boutons visibles, champs, colonnes et lignes
  des tableaux, alertes, mots affichés, hauteur de contenu.
- Le thème sombre ne change pas la densité : il n'est mentionné que là où il aggrave un problème.

### Mesures de densité (1440 × 900, thème clair)

| Vue | Boutons visibles | Champs | Tableau principal (col. × lignes) | Mots dans la vue | Hauteur / fenêtre |
|---|---|---|---|---|---|
| Mes ouvrages | 19 | 1 | 6 × 3 | 49 | < 1 |
| Tableau de bord | 31 | 0 | liste de 169 constats | 186 + liste | 1,1 |
| Fiche ouvrage | 29 | 10 | — | 701 | 2,3 |
| Fiche équipement | 40 | 16 | 5 × 11 | 350 | 1 |
| Liste des E/S | 29 | 55 | 9 × 51 | 1 363 | 1 (défilement interne) |
| Matériel | 55 | 56 | 7 × 51 | 862 | 3,6 |
| Variables (table d'échange) | 33 | 152 | 8 × 150 (paginé) | 3 742 | 1 |
| Adressage | 32 | 17 | 9 × 51 + 4 × 6 | 810 | 3,5 |
| Télétransmission | 34 | 3 | 8 × 168 | 1 498 | 1 |
| Recette | 50 | 0 | 5 tableaux + 2 cartes | 737 | 3,5 |
| Standards | 38 | 0 | 7 tableaux | 720 | 3,0 |
| Référentiel | 96 (69 dans la vue) | 2 | liste de 56 types | 343 | 3,7 |
| Grille d'ingénierie | 46 | 105 | 8 × 25 (toutes éditables) | 244 | 1,7 |
| Apprentissage des formats | 22 | 0 | 6 × 2 | 250 | 1 |

**Cadre fixe** (coque de bureau) : barre de titre 34 px + onglets 34 px + ruban 94 px + fil 45 px
(fiche équipement) + panneau de sortie 130 px ouvert + barre d'état 26 px. À 1440 × 900 il reste
**582 px (65 %)** pour le travail, et à peine ~500 px quand le fil et le pied d'étape s'ajoutent.
À 1024 px, l'explorateur prend 232 px (23 % de la largeur).

## 1. Tableau récapitulatif

Gravité : **Élevée** (l'opérateur ne voit plus quoi faire, ou une information prioritaire est noyée) ;
**Moyenne** (effort de lecture inutile, bruit permanent) ; **Faible** (finition).

| # | Écran | Surcharge observée | Gravité | Correction proposée |
|---|---|---|---|---|
| 1 | Tableau de bord | « Points à traiter » liste **169 lignes une par une** (168 fois « pas d'adresse dans la table d'échange ») ; anneau 97 % dont le libellé « 66 règle(s) respectée(s) sur 68 » est coupé par l'anneau ; bloc « Ouvrages récents » (hors sujet sur le tableau de bord *d'un* ouvrage) | Élevée | Regrouper par règle (« 168 variables sans adresse → Variables ») comme le fait déjà la Recette ; 3 groupes max visibles, triés par gravité ; retirer « Ouvrages récents » ; un bandeau « Prochaine action » |
| 2 | Fiche ouvrage | Deux bandeaux orange en tête, dont un **paragraphe de 8 lignes de clés brutes** (`+ES_DEF_SEC, +TS_DEF_SEC · règles AL-01 ; …`) ; le référentiel est mentionné 3 fois ; à 1024 px, les bandeaux occupent tout l'écran et masquent le formulaire | Élevée | Un seul bandeau d'une ligne (« Référentiel : 5 types utilisés ont évolué — Examiner… ») ; liste des clés dans le dialogue d'examen ; sections Identification / Outils / Synthèse repliables, Identification repliée quand l'ouvrage est créé |
| 3 | Matériel | 55 boutons visibles ; ruban à 8 commandes dont 2 grisées ; catalogue toujours ouvert (20 % de la largeur) ; consigne « cliquez… double-cliquez… » sur 2 lignes (8 lignes à 1024 px) ; libellés de cartes qui se chevauchent (« Alimentation » / « CPS ») ; rack coupé à droite ; bouton « Étape suivante : Variables » actif à côté de « Matériel à valider avant les variables » | Élevée | Catalogue en panneau latéral ouvert seulement à l'action « Installer / Changer » ; consigne en infobulle ; une seule action principale selon l'état ; rack en grille qui passe à la ligne ; « Étape suivante » désactivée tant que bloquée |
| 4 | Recette | **13 boutons bleus pleins** (tous les « Télécharger » sont primaires) ; « Livrer l'indice A… » en bouton primaire alors que 168 points bloquent ; la synthèse des contrôles (la plus utile, déjà groupée « Par règle ») est **tout en bas** après 3,5 écrans ; pied « Étape prête ; terminez d'abord Matériel » contradictoire | Élevée | Contrôles consolidés en haut ; livrables en tableau compact (nom, format, état, une action secondaire) groupés et repliés par famille ; « Tous les livrables » seule action primaire ; « Livrer » désactivé avec motif tant qu'il reste des erreurs |
| 5 | Variables (table d'échange) | 168 lignes × 8 colonnes, colonne « Règle » toujours identique et tronquée ; 152 cases à cocher ; badge « proposée » répété sur chaque ligne | Moyenne | Bandeau « 168 proposées — Valider les propositions » ; colonne Règle en détail (survol / panneau) ; regroupement par équipement repliable ; filtre d'état par défaut « à traiter » |
| 6 | Adressage | 3 cartes × 6 compteurs = 18 chiffres, dont les **zéros affichés en rouge** (« 0 non résolue(s) · 0 conflit(s) ») ; 4 boutons d'action dont le primaire est « Recalculer l'aperçu » (pas l'action attendue) ; colonnes « Proposée » et « Justification » vides | Élevée | Masquer les compteurs nuls ; rouge uniquement si > 0 ; une action primaire « Valider les 51 à valider » ; colonnes vides masquées automatiquement |
| 7 | Télétransmission | 5 compteurs dont 4 à 0 ; 2 colonnes entièrement vides (« Adresse source », « Protocole (actuelle) ») ; panneau de détail ouvert par défaut qui tronque le tableau (7ᵉ colonne coupée) ; bandeau de non-qualification permanent | Moyenne | Panneau de détail fermé par défaut ; colonnes vides masquées ; compteurs nuls masqués ; avertissement de qualification en une ligne repliable, ou dans la barre d'état où il figure déjà |
| 8 | Standards d'ingénierie | Page de 3 écrans mêlant ~10 sujets (standards, 4 familles de briques, gammes, modèles de livrables, attributs) ; 2 paragraphes d'introduction ; 6 boutons primaires | Élevée | Sous-onglets (Standards · Briques · Gammes · Modèles · Attributs) ; un seul primaire par onglet ; introductions en « En savoir plus » |
| 9 | Référentiel métier | Liste de 56 types (3,7 écrans) sans regroupement, majoritairement « 0 » ; 69 boutons ; chiffre de droite non légendé ; barre d'état « Référentiel non publié » ailleurs contre « R0001 publiée » ici | Moyenne | Filtre par défaut « Utilisés dans l'ouvrage » ; types groupés par domaine repliables ; légende du compteur ; même libellé d'état partout. *À coordonner : écran en cours de modification par un autre lot.* |
| 10 | Fiche équipement | Empilement de 4 navigations (ruban 10 commandes, fil 5 maillons, 4 onglets numérotés, parcours latéral) ; « Supprimer » à côté de « Dupliquer » dans le ruban | Moyenne | Garder le fil et les onglets ; ruban réduit à 3 commandes visibles + « Plus » ; « Supprimer » dans le menu « Plus » ou le menu contextuel |
| 11 | Grille d'ingénierie | 25 lignes × 4 champs éditables (105 champs) affichés d'un coup ; colonne « Contrôles » en rouge sans légende (1, 4, 5, 7, 10 : nombre de quoi ?) ; colonne « Modèle » vide | Moyenne | Lignes en lecture, édition au double-clic ou après sélection ; colonnes configurables (Modèle masqué si vide) ; « Contrôles » légendé et cliquable |
| 12 | Liste des E/S | 9 colonnes, la colonne « Voie » condense 3 informations (`0.2 · voie 0 · %I0.2.0`) ; une case à cocher par ligne même quand tout est validé | Faible | Masquer « Raccordement » s'il est uniforme ; cases à cocher seulement s'il reste des lignes à valider |
| 13 | Mes ouvrages | Action destructrice « Déplacer vers la corbeille » en rouge **sur chaque ligne**, tronquée ; date sur 2 lignes | Moyenne | Action dans un menu de ligne « … » ; colonnes État / Avancement à la place |
| 14 | Apprentissage des formats | Le même paragraphe d'explication figure deux fois ; colonne « Qualification » vide | Faible | Une explication repliable ; colonne vide masquée |
| 15 | Transverse : coque | 35 % de la hauteur pour le cadre ; onglets de documents qui s'accumulent (10 ouverts, les premiers disparaissent à gauche) ; ruban affiché même vide (Adressage, Télétransmission) | Élevée | Ruban compact (1 ligne d'icônes + libellés) ou masqué quand vide ; panneau de sortie replié par défaut sauf blocage ; limite d'onglets ou onglets « éphémères » remplacés |
| 16 | Transverse : vocabulaire et états | Le même état se dit différemment selon l'écran (parcours « Variables : à faire » alors que la vue dit « en cours » ; « 51 contenus validés » et « 51 E/S non validées » côte à côte, il s'agit de deux validations différentes) ; message JavaScript brut dans le Journal | Moyenne | Lexique d'états unique (à faire / en cours / à valider / validé) ; préciser « contenu » ou « voie » dans les libellés ; message d'erreur traduit |

## 2. Principes transverses

Règle de base pour chaque écran : **1 action principale, 3 à 5 indicateurs, le reste à la demande**.

### P1. Bandeau de synthèse (« où j'en suis, quoi faire »)

Généraliser le composant qui existe déjà : `.prochaine-action` (`pa-etiq`, `pa-texte`, bouton ;
`app.js` l. 3010-3024 pour l'équipement, l. 4686 pour le matériel). Chaque écran du parcours commence
par **une ligne** :

```
[État] 168 adresses proposées, 0 validée        [Valider les propositions]   Détails ▾
```

- Un seul bouton plein (`--o-action-plein`) par écran : celui du bandeau. Les autres boutons
  deviennent secondaires (contour) ou passent dans le ruban.
- Couleur du filet : `--o-ok-filet`, `--o-alerte-filet`, `--o-erreur-filet` selon l'état ; jamais
  plus d'un bandeau coloré à la fois. Les autres avis vont dans « Détails ».
- Il remplace : le bandeau « Prochaine action » du matériel, le bloc sombre « 168 points à régler » de
  la Recette, le bandeau « Terminé » de la fiche équipement et le texte central du pied d'étape.

### P2. Compteurs : n'afficher que ce qui n'est pas nul

Les compteurs à 0 (`0 non résolue(s)`, `0 conflit(s)`, `en conflit 0`, `0 sans objet`) sont du
bruit. Règle : un compteur nul est masqué, sauf le compteur de référence (« 0 / 168 validées »).
Le rouge (`--o-erreur`) ne s'emploie que pour une valeur > 0. Cela concerne Adressage,
Télétransmission, cartes FAT/SAT de la Recette, `v031-variables.js` (tableau de bord).

### P3. Alertes groupées et hiérarchisées

- Une alerte se dit **une fois par cause**, pas une fois par objet : « 168 variables sans adresse »
  et non 168 lignes. Le regroupement existe déjà dans la Recette (« Contrôles consolidés », bascule
  « Par règle / Détail »). Le réutiliser tel quel dans le tableau de bord et le panneau de sortie.
- Ordre : Erreur bloquante > Alerte > À vérifier > Information. Au plus 3 groupes visibles, puis
  « Afficher les N autres ».
- Chaque groupe porte une action de correction : « Ouvrir Variables », « Examiner… ».
- Le panneau de sortie (`pp-bloquants` / `pp-verifier`, `app.js` l. 363-365) suit déjà ce modèle
  (« Pour passer à l'étape suivante (2) », « À vérifier (7) » replié) : c'est la référence.

### P4. Section repliable (`<details>`) standard

Le code utilise déjà `<details>` (19 occurrences) et la grille de propriétés repliable
(`Composants.grille`). Définir un seul style « section repliable » : titre + résumé d'une ligne quand
la section est repliée (ex. « Identification — XTSTRV01, M580, révision A »), état mémorisé par écran
dans `localStorage` (comme `ogias-explorateur`). Défauts : replié pour ce qui est déjà validé ou
rarement modifié, ouvert pour ce qui bloque.

### P5. Tableau à colonnes configurables

`Composants.tableau` (`ogias-composants.js`) apporte déjà tri, filtres par colonne, redimensionnement,
sélection et copie vers Excel. Ajouter :

1. **Masquage automatique des colonnes entièrement vides** (`—` ou vide) avec une mention
   « 2 colonnes vides masquées » cliquable ;
2. **Choix des colonnes** dans le menu contextuel d'en-tête (déjà présent), mémorisé par tableau ;
3. **Regroupement** facultatif par équipement (ligne de groupe repliable avec un compteur par état) ;
4. **Filtre d'état par défaut « à traiter »** sur les tableaux de validation (E/S, voies,
   variables, télétransmission), avec « Tout afficher » à côté.

### P6. « Afficher plus » et résumés avant listes

Toute liste de plus de 10 éléments commence par un résumé (« 12 à traiter sur 80 ») et n'affiche que
les éléments à traiter ; « Afficher les 68 autres » déplie. S'applique à : points à traiter,
types du référentiel, livrables, catalogue matériel, journaux.

### P7. Textes d'aide

Les paragraphes explicatifs (Standards, Apprentissage, Recette, « Comment paramétrer les E/S ? »)
passent derrière un lien « En savoir plus » (le modèle `details` de « Comment paramétrer les E/S ? »
existe déjà). Un écran ne garde visible qu'une phrase de contexte de 15 mots au plus.

### P8. Coque : rendre de la hauteur au travail

- Ruban : masqué quand l'écran n'a pas de commande (Adressage, Télétransmission, Standards) ; à
  terme, mode compact sur une ligne (icône + libellé court) pour gagner ~40 px.
- Panneau de sortie : replié par défaut, il s'ouvre seul quand une étape est bloquée ; son résumé
  (`.o-sortie-resume`) reste visible dans la barre repliée.
- Onglets de documents : un onglet « aperçu » remplacé par le suivant (comme dans un éditeur de
  code) ; il ne devient permanent qu'après une modification. On évite ainsi les 10 onglets ouverts.
- À 1024 px : explorateur replié par défaut (le seuil actuel est 700 px).

### P9. Vocabulaire et états

Un lexique d'états unique, affiché de la même façon partout (`pill` existantes) : **à faire**,
**en cours**, **à valider**, **validé**, **bloqué**. Toujours préciser ce qui est validé : « contenu
validé » ou « voie validée ». Le libellé du référentiel est le même dans la barre d'état, la fiche
ouvrage et l'écran Référentiel.

### Compatibilité avec le code existant

Jetons uniquement (`--o-action*`, `--o-ok*`, `--o-alerte*`, `--o-erreur*`, `--o-e-1…6`,
`--o-ligne`, `--o-texte-2`), aucune couleur en dur. L'audit relève des couleurs en dur à reprendre au
passage (`app.css` l. 396-397 : `#f5f7fb`, `#e8f0fc`). Aucun changement d'API n'est nécessaire pour
P1 à P7 : les données (compteurs, constats, états) sont déjà servies par `/api/recette`,
`/api/parcours`, `/api/adressage`, `/api/supervision`.

## 3. Proposition de refonte par écran

### 3.1 Mes ouvrages

**Constat.** Écran sobre (49 mots). Seul défaut : « Déplacer vers la corbeille » en lien rouge sur
chaque ligne, tronqué à 1440 px. C'est l'élément le plus voyant du tableau alors que c'est l'action la
plus rare et la plus risquée.

**Par défaut** : Repère, Ouvrage, Automate, **Avancement** (étape courante du parcours, ex.
« 3/5 Matériel »), Modifié le (sur une ligne).
**À la demande** : menu « … » par ligne (Ouvrir, Dupliquer, Corbeille) et menu contextuel.
**Action principale** : « Créer un ouvrage neuf » (déjà en place).

### 3.2 Tableau de bord de l'ouvrage — *écran le plus surchargé en volume d'alertes*

**Constats** (capture `02-tableau-de-bord_1440_light.png`) : 169 constats listés un à un, dont 168
identiques au nom de variable près. L'anneau « 97 % » est rassurant alors qu'il reste 168 erreurs
(97 % de *règles* respectées, pas d'objets). Le libellé sous le pourcentage est coupé par l'anneau. Le
bloc « Ouvrages récents » répète « Mes ouvrages ». La carte « E/S par nature » et « Activité
récente » (horodatages ISO bruts) sont secondaires.

**Refonte** :
1. **Bandeau de synthèse** (P1) : « Étape en cours : Matériel — 51 voies à valider »
   [Ouvrir Matériel].
2. **4 indicateurs** (déjà là) : Équipements 25/25 · E/S 51/51 · Voies 0/51 · Variables 0/168. Un
   indicateur par étape, dans l'ordre du parcours, chacun cliquable.
3. **Points à traiter groupés par règle** (P3) : 2 lignes au lieu de 169 :
   - Erreur · R-VAR-02 · 168 variables sans adresse → Variables
   - Alerte · R-ES-01 · E/S non validées → Liste des E/S
4. **Supprimés** : Ouvrages récents (l'explorateur et Mes ouvrages suffisent).
   **En « Détails » repliés** : E/S par nature, activité récente (dates au format `09/12 16:06`).
5. Anneau : afficher « 2 règles en défaut » à la place de « 97 % », ou retirer l'anneau. Un
   pourcentage de règles respectées n'est pas un avancement.

### 3.3 Fiche ouvrage (et bloc Outils d'ingénierie)

**Constats** (`03-fiche-ouvrage_1440_light.png`, `03-fiche-ouvrage_1024_dark.png`,
`_defil1/2`) : en tête, deux bandeaux orange : (a) « Référentiel figé dans cet ouvrage », un
paragraphe de 8 lignes listant clés et règles techniques ; (b) « Une version plus récente… est
publiée ». Plus bas, une 3ᵉ mention du référentiel. Le formulaire d'identification (10 champs) reste
ouvert alors que l'ouvrage est créé et validé. Puis viennent le bloc Outils (4 cartes, 2 boutons, 1
lien, les règles propres), 4 compteurs et la répartition par domaine. À 1024 px, les deux bandeaux
remplissent tout l'écran.

**Refonte** :
- **Un seul avis référentiel**, en une ligne : « Référentiel de l'ouvrage : V2 figée. Une révision
  R0001 modifie 5 types utilisés (AL, FT, LT, MV, PM). [Examiner…] ». Le détail clé par clé va dans
  le dialogue « Examiner et appliquer », qui l'affiche déjà sous forme structurée.
- **Identification** repliée par défaut une fois l'ouvrage créé, avec un résumé d'une ligne
  (« XTSTRV01 · Réservoir fictif d'exemple · Sch - M580 · révision A ») ; elle s'ouvre seule en
  création ou après « Modifier ».
- **Outils d'ingénierie** repliés, résumé : « M580 · TOPKAPI · IHM aucune · 2 règles propres ».
  « Appliquer un standard… » et « Reprendre les réglages… » vont dans un menu « Réglages ».
- **Synthèse** : les 4 compteurs restent ; la répartition par domaine passe en « Détails ».

### 3.4 Équipements (arbre) et fiche équipement

**Constats** (`05-fiche-equipement_1440_light.png`) : la fiche est bien structurée (fil de
l'information, onglets numérotés, bandeau « Terminé ») mais **quatre systèmes de navigation se
superposent** : parcours de l'explorateur, ruban (10 commandes dont « Supprimer » en rouge à côté de
« Dupliquer »), fil à 5 maillons, 4 onglets. Les 4 cases d'options (Télécommandée, Variateur…)
s'affichent même sur un équipement validé. Sans équipement sélectionné, la zone de droite est vide :
ni consigne ni synthèse (capture `04-equipements-liste`, état obtenu en forçant la sélection à vide).

**Refonte** :
- **Sans sélection** : afficher une synthèse de l'inventaire (« 25 équipements · 25 validés · 0 à
  décider ») et la consigne « Choisissez un équipement dans l'arbre ou [Ajouter un équipement] ».
- **Ruban** : Nouvel équipement, Valider/Repasser à contrôler, Importer ; le reste (Dupliquer,
  Ranger dans une UF, Ordre d'export, Exporter, Supprimer) passe dans « Plus » et le menu contextuel
  de l'arbre.
- **Équipement validé** : options et tableau en lecture seule compacte ; « Modifier » rouvre
  l'édition. Les options non cochées sont résumées (« Options : aucune ») au lieu de 4 grandes cases.
- **Arbre** : filtre rapide « À traiter » (non validés, à décider, erreurs) à côté du champ Filtrer.

### 3.5 Liste des E/S

**Constats** (`06-liste-es_1440_light.png`) : écran plutôt bien calibré (pastilles de synthèse,
filtres, tableau). Défauts : 9 colonnes, la colonne « Voie » condense 3 informations, une case par
ligne même quand tout est validé, la colonne « Raccordement » vaut « Câblé » partout.

**Refonte** : filtre d'état par défaut « à valider » quand il en reste, sinon tout afficher avec la
mention « Toutes les E/S sont validées ». Colonnes uniformes masquées (P5). Cases à cocher affichées
seulement en mode « Valider ». L'avertissement « 1 équipement sans E/S physique » devient une pastille
cliquable de la synthèse au lieu d'un bandeau pleine largeur.

### 3.6 Matériel — *écran le plus dense en commandes*

**Constats** (`07-materiel_1440_light.png`, `07-materiel_1024_light.png`) : 55 boutons visibles et 56
champs. Le ruban compte 8 commandes en 3 groupes (dont 2 grisées sans explication visible). S'y
ajoutent le bandeau « Prochaine action », la légende des réserves, la consigne d'usage sur 2 lignes
(8 lignes à 1024 px), le rack (positions coupées à droite, « Alimentation » et « CPS » superposés),
les onglets Propriétés / Rack, le catalogue permanent et le pied d'étape contradictoire (« Étape
suivante : Variables » actif, « Matériel à valider avant les variables » au centre). À 1024 px, le
rack n'a plus de hauteur utile.

**Refonte** :
- **Bandeau de synthèse** unique : « 51 voies proposées à valider · Matériel à valider »
  [Valider les voies] ; après validation des voies, [Valider le matériel].
- **Ruban** limité aux commandes possibles dans l'état courant ; les commandes impossibles sont
  retirées (pas grisées), ou grisées avec un motif en infobulle.
- **Catalogue** fermé par défaut ; il s'ouvre en panneau latéral au clic sur « + installer » ou
  « Changer », filtré sur la catégorie de l'emplacement.
- **Rack** en grille qui passe à la ligne (pas de coupure horizontale) ; libellés d'emplacement sur
  2 lignes fixes sans chevauchement ; consigne déplacée en infobulle du titre « Racks ».
- **Pied d'étape** : « Étape suivante » désactivée tant que le matériel n'est pas validé (comme sur
  la Liste des E/S avec `esSuivantBloque`).

### 3.7 Variables : table d'échange

**Constats** (`08-variables_1440_light.png`) : 168 lignes paginées, 8 colonnes. Le badge
« proposée » se répète sur chaque ligne, la colonne « Règle » contient presque toujours le même texte
tronqué, et le libellé « PM01 — » est répété. L'action principale « Valider les propositions · 168 »
est visible dans le ruban : c'est bien.

**Refonte** : bandeau « 168 adresses proposées, 0 validée » [Valider les 168 propositions]. Tableau
**groupé par équipement** (ligne de groupe « PM01 Pompe de relevage 1 — 10 variables, 10
proposées », repliable), ce qui supprime la répétition « PM01 — ». La colonne Règle passe en
infobulle ou en panneau de détail. Le statut reste en colonne mais le filtre par défaut est « à
traiter ». Avec 168 lignes au moins, le regroupement remplace la pagination.

### 3.8 Adressage

**Constats** (`09-adressage_1440_light.png`) : 3 cartes de synthèse avec 6 compteurs chacune
(18 chiffres) ; les compteurs nuls sont en rouge. 4 boutons en haut : le primaire est « Recalculer
l'aperçu » alors que l'action attendue est « Valider ». Le tableau a 9 colonnes dont « Proposée »
et « Justification » vides. L'onglet s'appelle « Variables » : rien n'indique qu'on est dans
Adressage (aucun sous-onglet visible dans les captures), et il n'y a pas de ruban.

**Refonte** : chaque carte affiche **2 chiffres** (« 0 / 51 validées » et l'anomalie s'il y en a) ;
compteurs nuls masqués (P2). Action primaire : « Valider les 51 affectations » ; « Recalculer » et
« Appliquer » deviennent secondaires, et « Autres actions » reste un menu. Colonnes vides masquées
(P5). Les sous-vues « Table d'échange · Télétransmission · Adressage » prennent un titre de document
distinct ou des sous-onglets visibles (`ongletsVariables()` existe, `app.js` l. 506).

### 3.9 Télétransmission

**Constats** (`10-teletransmission_1440_light.png`) : bandeau de non-qualification en tête (déjà
dans la barre d'état : « Exports industriels non qualifiés »). 5 pastilles d'état dont 4 à 0.
Le panneau « Détail de la télétransmission » est ouvert par défaut : il occupe 20 % de la largeur et
coupe la 7ᵉ colonne. Deux colonnes sont vides sur 168 lignes.

**Refonte** : panneau de détail fermé par défaut ; il s'ouvre à la sélection d'une ligne. Pastilles
nulles masquées. Colonnes vides masquées. Avertissement de qualification réduit à une icône
d'information dans le titre, avec le texte en infobulle ; il est rappelé au moment de l'export.

### 3.10 Recette et livrables — *écran le plus long à parcourir*

**Constats** (`11-recette_1440_light.png`, `_defil1..3`) : 3,5 écrans. Dans l'ordre : bloc sombre
« 168 points à régler », Indices de livraison avec le **bouton primaire « Livrer l'indice A… »** (alors
que 168 erreurs bloquent), puis 4 familles de livrables (Automate, Télégestion, Supervision/IHM,
Documents), dont 13 boutons « Télécharger » bleus pleins et des lignes « Sans objet / Non
disponible ». Viennent ensuite Formats appris (vide), Vos modèles (vide), le cahier de recette
FAT/SAT (8 compteurs dont 6 à 0, 4 boutons primaires) et seulement à la fin les **Contrôles
consolidés**, pourtant l'information décisive.

**Refonte** (*à coordonner avec le lot Recette en cours*) :
1. **Bandeau de synthèse** : « 2 règles en défaut (168 erreurs) — la livraison est bloquée »
   [Voir les contrôles].
2. **Contrôles consolidés** juste dessous, groupés « Par règle » (déjà implémenté).
3. **Livrables** : un tableau compact « Livrable · Format · État · [↓] » ; une famille par groupe
   repliable avec un résumé « Automate : 1 prêt, 1 à régler ». Les livrables « Sans objet » et « Non
   disponible » sont masqués derrière « Afficher les 2 non applicables ». Les boutons de
   téléchargement sont secondaires (contour) ; seul « Tous les livrables » est primaire.
4. **Indices de livraison** : « Livrer l'indice A » désactivé avec son motif tant que des erreurs
   existent ; l'historique vide (« Aucun indice livré ») tient en une ligne.
5. **Cahier de recette** : une ligne par nature (FAT / SAT) avec la progression « 0 / 51 vérifiés »
   et un menu « Éditer (Word, PDF, Excel) » au lieu de 4 boutons.
6. Formats appris et Vos modèles, s'ils sont vides, se réduisent à une ligne « Aucun format appris —
   [Apprendre un format] ».

### 3.11 Standards d'ingénierie

**Constats** (`12-standards_*`) : 3 écrans, deux paragraphes d'introduction, une dizaine de sujets à
la suite (standards, détail du standard sélectionné, chartes, plans d'adressage, chaînes d'outils,
nommages, gammes de matériel, modèles de livrables, attributs). 6 boutons primaires (« Nouveau
standard », « Modifier ce standard », « Déclarer une gamme », « Créer depuis un export », « Nouvel
attribut »…).

**Refonte** : sous-onglets **Standards · Briques · Gammes de matériel · Modèles de livrables ·
Attributs**, sur le modèle des onglets du Référentiel. Dans « Standards », liste à gauche et détail à
droite (déjà le cas), introduction en « En savoir plus ». Un seul bouton primaire par onglet.
« Exporter / Importer pour modifier (Excel) » et « Archiver » vont dans un menu « … ».

### 3.12 Référentiel métier

**Constats** (`13-referentiel_*`) : bandeau sobre avec des onglets clairs. Mais la liste des types
affiche 56 entrées sur 3,7 écrans, sans regroupement, avec un chiffre non légendé (nombre
d'équipements de l'ouvrage, le plus souvent 0). Le détail du type à droite ne suit pas le défilement :
il disparaît quand on descend dans la liste. Le ruban compte 5 commandes et la vue 69 boutons.
Incohérence : la barre d'état affiche « Référentiel non publié » sur d'autres écrans et « Référentiel
R0001 » ici.

**Refonte** (*écran modifié en parallèle par un autre lot : propositions à intégrer à ce lot, pas
en concurrence*) : filtre par défaut « Utilisés dans l'ouvrage (12) » | « Tous (56) » | « À arbitrer
(8) » ; types groupés par domaine (Hydraulique, Électricité, Sûreté…) repliables ; légende du
compteur (« équip. dans l'ouvrage ») ; liste et détail défilant séparément (détail collant).

### 3.13 Grille d'ingénierie

**Constats** (`14-grille_1440_light.png`) : tableau entièrement éditable (105 champs visibles). Les
désignations vides sont montrées comme des champs vides, alors que l'arbre affiche un libellé par
défaut. La colonne « Contrôles » est rouge et non légendée (1, 4, 5, 7, 10). La colonne « Modèle »
est vide. La barre « 0 sélectionné(s) · Colonne · Valeur · Appliquer » est affichée en permanence.

**Refonte** : cellules en lecture, édition au double-clic ou à la touche Entrée (pratique tableur).
Barre d'édition en lot visible **seulement quand une sélection existe**. « Contrôles » renommé
« Constats », cliquable vers la fiche, rouge seulement pour les erreurs. Désignation vide : afficher
le libellé hérité en grisé (`--o-texte-2`).

### 3.14 Apprentissage des formats

**Constats** : le paragraphe « OGIAS n'est lié à aucun constructeur… » apparaît deux fois (en tête et
dans le bloc). La colonne « Qualification » est vide.

**Refonte** : garder les 4 étapes illustrées et le bouton principal, supprimer le second
paragraphe, masquer la colonne vide.

### 3.15 Journal et historique

**Constats** (`17-journal-sortie_*`, `18-journal-technique_*`, `13b-referentiel-historique_*`) : le
Journal du panneau de sortie affiche un message JavaScript brut (« Cannot read properties of null
(reading 'nature') », provoqué ici par l'état de sélection forcé pendant l'audit, mais révélateur : un
message technique arrive sans traduction devant l'opérateur). Le journal technique est lisible. Son
chemin de fichier complet prend 2 lignes.

**Refonte** : journal filtrable par niveau (Erreur / Avertissement / Info) avec le filtre « Erreurs »
par défaut quand il y en a. Les erreurs inattendues sont formulées « Erreur inattendue de l'interface
— détails » et le texte technique va dans un repli. Chemin du fichier en `mono`, sur une ligne, avec un
bouton « Copier ».

## 4. Ordre de mise en oeuvre (lots testables)

Classés par rapport bénéfice / risque. Chaque lot est indépendant, ne touche pas au modèle de données
et se vérifie par la recette web existante (`tests_web/`, captures).

| Lot | Contenu | Écrans | Bénéfice | Risque | Vérification |
|---|---|---|---|---|---|
| **V1** | Points à traiter **groupés par règle** sur le tableau de bord (reprise de la logique « Par règle » de la Recette), 3 groupes visibles + « Afficher plus » ; retrait « Ouvrages récents » ; libellé de l'anneau | Tableau de bord | Très élevé (169 → 2 lignes) | Faible : présentation seule, données de `/api/recette` | Essai : ouvrage avec 168 variables sans adresse → 2 lignes affichées, lien vers Variables |
| **V2** | Compteurs nuls masqués, rouge uniquement > 0 (P2) ; colonnes entièrement vides masquées automatiquement dans `Composants.tableau` (P5-1) | Adressage, Télétransmission, Recette (FAT/SAT), Apprentissage, Grille | Élevé, sur tout le logiciel | Faible | Essai : colonne vide → absente + mention « N colonnes masquées » ; compteur 0 absent |
| **V3** | Avis référentiel de la fiche ouvrage en une ligne, détail dans « Examiner… » ; Identification et Outils repliables avec résumé (P4) | Fiche ouvrage | Élevé (l'écran redevient lisible à 1024 px) | Moyen : coordination avec le lot Référentiel | Essai : ouvrage avec écarts de référentiel → 1 bandeau, détail dans la modale ; formulaire replié après création |
| **V4** | Hiérarchie des boutons : un seul primaire par écran ; « Télécharger » en secondaire ; « Livrer » et « Étape suivante » désactivés avec motif quand bloqués | Recette, Matériel, Standards | Élevé | Faible à moyen (Recette en cours de modification : intégrer au lot Recette) | Essai : nombre de `.prim` visibles ≤ 1 hors pied d'étape ; bouton désactivé + `title` |
| **V5** | Recette réordonnée : bandeau de synthèse, contrôles consolidés en haut, livrables en tableau compact groupé et replié, « Sans objet » masqués | Recette | Élevé | Moyen (à fusionner avec le lot Recette/O10) | Captures avant/après ; hauteur de la vue < 2 écrans |
| **V6** | Matériel : catalogue en panneau à la demande, ruban selon l'état, rack sans coupure ni chevauchement, consigne en infobulle | Matériel | Élevé | Moyen (interactions glisser-déposer à préserver) | Essais existants du matériel + capture 1024 px sans coupure |
| **V7** | Bandeau de synthèse commun (P1) généralisé à partir de `.prochaine-action` sur les 5 étapes du parcours, qui remplace les bandeaux ad hoc | Parcours entier | Élevé (cohérence) | Moyen | Essai : un seul bandeau d'état par écran, action = première action bloquante |
| **V8** | Tableaux de validation : filtre par défaut « à traiter », regroupement par équipement, colonnes choisies et mémorisées | Variables, Liste des E/S, Adressage, Télétransmission | Moyen à élevé | Moyen (sélection et validation par lot à préserver) | Essais de validation existants + essai de regroupement |
| **V9** | Standards en sous-onglets ; textes d'aide en « En savoir plus » | Standards, Apprentissage | Moyen | Faible | Capture : 1 écran par onglet |
| **V10** | Coque : ruban masqué si vide, panneau de sortie replié sauf blocage, onglets aperçu, explorateur replié ≤ 1100 px | Transverse | Moyen (+15 à 20 % de hauteur utile) | Moyen (essais `test_coque_bureau.py`) | Mesure de `#v30-workspace` à 1024 × 768 et 1440 × 900 |
| **V11** | Référentiel : filtre « Utilisés », groupes par domaine, détail collant | Référentiel | Moyen | À planifier **après** le lot Référentiel en cours | Essais `test_referentiels_interface.py` |
| **V12** | Lexique d'états unifié, libellés « contenu / voie validé(e) », journal filtré, menu de ligne dans Mes ouvrages, grille éditable au double-clic | Transverse | Moyen | Faible à moyen | Relecture du lexique + essais d'adoption |

**Ordre conseillé** : V1 → V2 → V4 → V3 → V7 → V6 → V5 (avec le lot Recette) → V8 → V9 → V10 →
V12 → V11 (après le lot Référentiel). V1, V2 et V4 apportent le plus grand allègement perçu pour un
risque minimal : ils changent la présentation sans toucher aux règles métier.

## 5. Captures de référence

Dossier : `/tmp/claude-0/-home-user-testt/99b96e75-ba05-588a-b038-dc769e7ae52f/scratchpad/vues/`
(temporaire, à archiver si besoin).

| Écran | Fichiers |
|---|---|
| Mes ouvrages | `01-mes-ouvrages_{1440,1024}_{light,dark}.png` |
| Tableau de bord | `02-tableau-de-bord_*` |
| Fiche ouvrage | `03-fiche-ouvrage_*`, `03-fiche-ouvrage_defil{0,1,2}.png` |
| Équipements (sans sélection) | `04-equipements-liste_*` |
| Fiche équipement (TOR / analogique) | `05-fiche-equipement_*`, `05b-fiche-equipement-analogique_*` |
| Liste des E/S | `06-liste-es_*` |
| Matériel | `07-materiel_*` |
| Variables / Adressage / Télétransmission | `08-variables_*`, `09-adressage_*`, `10-teletransmission_*` |
| Recette et livrables | `11-recette_*`, `11-recette_defil{0..3}.png` |
| Standards | `12-standards_*`, `12-standards_defil{0..3}.png` |
| Référentiel (+ historique) | `13-referentiel_*`, `13b-referentiel-historique_*` |
| Grille d'ingénierie | `14-grille_*` |
| Apprentissage des formats | `15-apprentissage_*` |
| Outils d'ingénierie (bloc de la fiche ouvrage) | `16-outils_*`, `16-outils_bloc_1440_light.png` |
| Journal (panneau de sortie, journal technique) | `17-journal-sortie_*`, `18-journal-technique_*` |
| Mesures | `metriques.json` |

## 6. État d'avancement par lot

### Lot O11 (19/12/2026) : première vague (V1, V2, V4, V3, V7 partiel)

Présentation seulement : aucune donnée, aucun export, aucun moteur modifié ; empreintes O1/O2 inchangées.
Essais : `tests_web/test_allegement_vues_o11.py` (navigateur réel), `tests/test_garde_fous_vues_o11.py` (garde-fous).

| Lot | État | Réalisé |
|---|---|---|
| **V1** | Fait | Tableau de bord : « Points à traiter » **groupés par règle** (`par_regle` de `/api/recette`, comme « Par règle » de la Recette), erreurs d'abord, 3 règles visibles puis « Afficher les N autres règles » ; chaque ligne : niveau, titre, « N constats », code et exemple, « Détail » (Recette filtrée sur la règle) et « Ouvrir <étape> ». L'anneau de pourcentage (97 % trompeur avec 168 erreurs) est remplacé par « N règles en défaut sur M contrôlées » ; « Ouvrages récents » retiré (déjà dans Mes ouvrages) ; activité récente repliée. Bandeau de synthèse en tête : première étape bloquée, son premier motif, une action. |
| **V2** | Fait | `Composants.tableau` masque les colonnes entièrement vides (cellules vides ou tiret, sans champ ni bouton) avec la mention « N colonne(s) vide(s) masquée(s) : noms » et un bouton **Afficher** ; désactivable par `data-o-colonnes="toutes"`. Compteurs nuls masqués : cartes de l'Adressage (« x / N validées » + compteurs non nuls, rouge seulement > 0), états des variables, badges du cahier de recette. Télétransmission : détail des tables replié par défaut. |
| **V4** | Fait | Un seul bouton plein par écran (mesuré : tableau de bord 1, fiche 1, Matériel 1, Adressage 1, Recette 1 au lieu de 14, Standards 1 au lieu de 5). « Télécharger » des livrables, cahier Word/PDF, dossier de recette en secondaire. **« Étape suivante » désactivée quand l'étape est bloquée**, motif affiché à côté (« Étape suivante bloquée : … », `aria-describedby`). **« Livrer l'indice » désactivé tant qu'il reste des erreurs de recette**, motif affiché ; la diffusion provisoire reste possible par « Livrer malgré tout… » (case à cocher obligatoire). Adressage : « Appliquer » plein seulement s'il est applicable, sinon désactivé avec motif. |
| **V3** | Fait | Fiche ouvrage : avis référentiel **sur une ligne** (types évolués, version plus récente publiée, « Rien n'est appliqué sans votre accord », « Examiner et appliquer… », détail des clés et versions sous « Détails ») au lieu de deux bandeaux à clés brutes ; « Outils d'ingénierie » repliable avec résumé (automate · supervision · IHM · règles propres), état mémorisé sur le poste ; « Répartition par domaine » repliée ; chiffres nuls masqués ; « Enregistrer » plein seulement s'il y a une modification. |
| **V7** | Partiel | Composant commun `bandeauSynthese()` (état, phrase, une action, « Détails ») issu de `.prochaine-action`, utilisé par le tableau de bord ; Recette : bandeau d'état allégé + une action « Corriger : ouvrir <étape> », **contrôles consolidés en tête**, livrables en tableau compact, non applicables repliés (« Afficher les N non applicables ») ; bandeaux Équipement et Matériel alignés sur le même style. Reste : Liste des E/S et Variables (à faire avec V8). |
| Transverse | Fait | Messages techniques bruts (TypeError, « Cannot read properties… », « Failed to fetch », JSON) traduits en phrase claire dans le message et le Journal ; le texte d'origine reste sous « détails techniques ». |

Mesures (1440 × 900, thème clair, ouvrage d'exemple XTSTRV01, `metriques.json` avant/après) :

| Écran | Mots avant → après | Boutons pleins avant → après | Hauteur (écrans) avant → après |
|---|---|---|---|
| Tableau de bord | 186 → 127 | 0 → 1 (action du bandeau) | 0,8 → 0,7 |
| Fiche ouvrage | 701 → 268 | 2 → 1 | 0,7 → 0,7 |
| Adressage | 810 → 727 | 1 → 1 | 1,7 → 1,7 |
| Télétransmission | 1 498 → 939 | 1 → 0 | 1,0 → 1,0 |
| Recette | 765 → 726 | 14 → 1 | 2,5 → 2,0 |
| Standards | 720 → 720 | 5 → 1 | 2,5 → 2,5 |

Non faits dans ce lot : V5 (reste du réordonnancement Recette : livrables groupés repliés), V6, V8 à V12.
