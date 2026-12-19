# OGIAS — Manuel de l'utilisateur

OGIAS est un logiciel d'ingénierie en automatisme, télégestion et supervision. À partir de l'inventaire des
équipements d'un ouvrage (réservoir, station de pompage…), il établit la liste des entrées et sorties, propose le
matériel automate, attribue les adresses des variables, contrôle la cohérence de l'ensemble et produit les livrables :
fichiers pour l'automate et la supervision, documents d'études, cahier de recette entrées-sorties et matériel
automatismes (FAT et SAT).

Les captures de ce manuel sont prises sur un ouvrage **fictif** (lieu XTST). Ce manuel décrit la version indiquée
dans Aide › À propos ; les évolutions sont consignées dans `CHANGELOG.md`.

## 1. Démarrer

Double-cliquez sur `OGIAS.bat`. OGIAS s'ouvre sur **Mes ouvrages**.

![Mes ouvrages](docs/manuel/captures/01_mes_ouvrages.png)

- **Nouvel ouvrage neuf** (menu Fichier) : un ouvrage à concevoir. Choisissez le standard d'ingénierie du client,
  puis renseignez la fiche : lieu, type et numéro d'ouvrage, libellé, automate, révision.
  À la première utilisation, le seul standard proposé est **« Exemple OGIAS »** et le seul lieu est **EXPL** « Lieu
  d'exemple » : ce sont des exemples pour démarrer tout de suite, pas une norme (voir § 5).
- **Reprendre un ouvrage existant** : un ouvrage dont le programme automate existe déjà. Ses noms et adresses d'origine
  sont conservés ; OGIAS ne les recalcule jamais.
- Cliquez un ouvrage de la liste pour l'ouvrir.

Si un ouvrage est déjà ouvert par un collègue, OGIAS l'indique (poste, utilisateur, heure). Vous pouvez le reprendre
après confirmation : son poste ne pourra plus enregistrer, prévenez-le.

## 2. L'écran

- **Menus** (Fichier, Édition, Affichage, Ouvrage, Outils, Aide) et **ruban** des commandes de l'écran courant.
- **Explorateur** à gauche : vos ouvrages, l'ouvrage ouvert et les **cinq étapes** du parcours, avec leur état.
- **Panneau de sortie** en bas : les contrôles (« Pour passer à l'étape suivante » et « À vérifier ») et le journal
  des messages de la session. Chaque point se clique pour aller à l'endroit à corriger.
- Raccourcis utiles : **Ctrl K** rechercher, **Ctrl Z** / **Ctrl Y** annuler / rétablir, **F1** aide,
  **Ctrl /** liste des raccourcis.

Le **tableau de bord** résume l'ouvrage. En tête, un bandeau indique la première étape bloquée, son motif et
**une seule action** (« Ouvrir Matériel »…) ; « Détails » liste les autres points. Les **points à traiter** sont
**groupés par règle** : une ligne par règle en défaut avec son nombre de constats, « Détail » ouvre la Recette sur
ces constats, « Ouvrir <étape> » mène à l'endroit à corriger (au-delà de trois règles : « Afficher les N autres
règles »).

Sur tous les écrans, un seul bouton plein indique l'action principale ; un bouton bloqué reste visible, grisé, avec
son motif écrit à côté (par exemple « Étape suivante bloquée : … »). Les colonnes entièrement vides d'un tableau sont
masquées (« N colonne(s) vide(s) masquée(s) », bouton **Afficher**) et les compteurs à zéro ne sont pas affichés.
Sur la fiche de l'ouvrage, l'avis du référentiel tient en une ligne (« Détails » pour les clés) et les blocs
« Outils d'ingénierie » et « Répartition par domaine » se déplient d'un clic. Une erreur technique est expliquée en
clair ; son texte d'origine reste consultable sous « détails techniques » dans le Journal.

![Tableau de bord](docs/manuel/captures/02_tableau_de_bord.png)

## 3. Le parcours en cinq étapes

### Étape 1 — Équipements

Ajoutez les équipements de l'ouvrage (pompes, vannes, mesures…) à partir des modèles du référentiel, rangez-les en
unités fonctionnelles, puis validez le paramétrage de chacun (options, signaux retenus).

![Équipements](docs/manuel/captures/03_equipements.png)

- **Dupliquer** (ruban de l'équipement) crée une copie au numéro libre suivant, sans aucune adresse ni voie.
- Les informations proposées par une règle se retiennent ou s'écartent (motif obligatoire) : rien n'est ajouté sans
  vous.

### Étape 2 — Liste des E/S

OGIAS déduit les entrées et sorties physiques de chaque équipement. Vérifiez leur nature, leur sens et leur
désignation, puis validez leur contenu.

![Liste des E/S](docs/manuel/captures/04_liste_es.png)

### Étape 3 — Matériel

OGIAS propose les racks et les cartes d'E/S à partir des E/S validées, avec une réserve par carte (20 % au moins) ;
les équipements secourus sont placés sur des cartes distinctes. Implantez ensuite les E/S sur les voies, vérifiez,
puis validez le matériel.

![Matériel](docs/manuel/captures/05_materiel.png)

- Gammes livrées : Schneider Modicon M340, M580, Advantys STB, SOFREL S4W, Siemens S7-1500.
- Pour un autre automate, la gamme se déclare une fois (§ 5) ; OGIAS la calcule alors de la même façon.

### Étape 4 — Variables

OGIAS propose l'adresse automate de chaque variable d'échange selon le plan d'adressage du standard, et le registre de
télétransmission. Validez les propositions ; une adresse validée est protégée.

![Variables](docs/manuel/captures/06_variables.png)

### Étape 5 — Recette et livrables

La recette consolide tous les contrôles, groupés par règle, chacun avec sa correction ; ils sont en tête de l'écran,
sous un bandeau qui propose « Corriger : ouvrir <étape> ». Les livrables se téléchargent ensuite ; ceux qui ne
s'appliquent pas à l'ouvrage sont repliés (« Afficher les N non applicables »).

![Recette et livrables](docs/manuel/captures/07_recette.png)

- **Tous les livrables** : un zip rangé par destination (automate, télégestion, supervision, documents, cahiers de recette,
  modèles) avec un journal de ce qui a été produit et de ce qui ne l'a pas été, et pourquoi.
- **Dossier de recette** : sommaire imprimable en PDF et pièces du dossier.
- **Indices de livraison** : livrez l'indice courant (A, B…) ; OGIAS fige l'ouvrage à cet indice et liste ensuite
  les modifications depuis le dernier indice livré, ou entre deux indices, en Excel.
  Tant qu'il reste des erreurs de recette, « Livrer l'indice » est grisé avec son motif ; « Livrer malgré tout… »
  permet une diffusion provisoire après avoir coché une case de confirmation.

![Indices de livraison](docs/manuel/captures/08_indices.png)

Un export « non qualifié » doit être importé une fois dans le logiciel cible avant d'être utilisé en service.

#### Cahier de recette entrées-sorties et matériel automatismes (FAT et SAT)

Le cahier vérifie les **entrées-sorties et le matériel automatismes déclarés** : en usine (FAT, carte par carte,
voie par voie) puis sur site (SAT, variables de télétransmission vues en supervision). **Ce n'est pas un test
fonctionnel** : le cahier de test FAT / SAT fonctionnel s'établit à partir de l'analyse fonctionnelle, hors d'OGIAS.

![Cahier de recette entrées-sorties et matériel automatismes](docs/manuel/captures/16_cahier_recette.png)

- **Cahier de recette (Word)** et **(PDF)** : document synthétique à imprimer et signer — page de garde (ouvrage,
  client, standard, référentiel, indice, date, visas), sommaire, objet et périmètre, matériel déclaré, entrées-sorties
  par équipement (carte, voie, adresse, cases C / NC / SO, visa), réserves, synthèse et signatures. En-tête et pied de
  page avec le titre, la référence du cahier et « Page X / Y ». Les résultats déjà reportés sont pré-cochés.
- **Classeur de report (Excel)** : mêmes points, mêmes identifiants d'essai ; remplissez-le puis **Reporter un cahier
  rempli…** : OGIAS montre ce qui changera et n'enregistre qu'après confirmation. Chaque édition (Excel, Word ou PDF)
  fige un document de référence ; un cahier rendu est toujours comparé à sa référence initiale. Cette conformité est
  documentaire : elle ne prouve pas la conformité fonctionnelle.
- **Regrouper par (FAT)** : « équipement » (par défaut) ou « carte et voie » (ordre de câblage en usine : carte par
  carte, voie par voie, avec la colonne Équipement). Le réglage est enregistré avec l'ouvrage et vaut pour le Word, le
  PDF et le classeur ; les identifiants d'essai ne changent pas, un cahier rendu reste comparé à sa référence.
- **Matériel propre au site (SAT)** : **Saisir / Modifier le matériel du site…** ouvre un tableau modifiable sur place (désignation, repère,
  fabricant / référence, quantité, observation) pour le matériel hors catalogue OGIAS (armoire, télégestion,
  alimentation secourue…) ; il est enregistré avec l'ouvrage, repris dans le cahier SAT (Word, PDF, feuille « Matériel
  site » du classeur) ; **Vider le tableau…** le remet à zéro après confirmation. Ctrl Z annule.
- **Logo et nom du client : une seule fois, dans la fiche client.** Outils › Gérer les référentiels › **Fiche
  client…** sur la ligne du client : nom du client, couleur d'accent, pied de page et logo (PNG ou JPEG, 1 Mo au plus,
  contrôlé puis réécrit en PNG). Tous les cahiers des ouvrages de ce référentiel reprennent automatiquement cette
  fiche ; la modifier ou retirer le logo vaut pour les éditions suivantes (chaque changement est versionné et inscrit
  au journal du référentiel). La fiche voyage dans les packages d'échange avec le référentiel, jamais ailleurs.
- **Personnaliser (logo, nom)** : indique d'où vient la présentation du cahier de l'ouvrage ouvert (fiche du client
  ou réglages du poste) et ouvre la fiche client. Les réglages du **poste** (entreprise, client, couleur, pied de page,
  logo) servent aux ouvrages sans client (Atelier) ; le nom de l'entreprise vient toujours du poste. Le logo apparaît
  en page de garde et en en-tête, dans le Word comme dans le PDF.

![Personnaliser le cahier de recette](docs/manuel/captures/17_personnaliser_cahier.png)

![Fiche client : logo, couleur et pied de page du client](docs/manuel/captures/18_fiche_client.png)

- **Tous les livrables** (génération groupée) : le zip contient, pour chaque nature produite (FAT, SAT), le classeur
  de report **et** le cahier en Word et en PDF, issus d'une même édition (un seul document de référence par nature).

## 4. Votre travail est protégé

- **Enregistrement automatique** après chaque modification ; la version précédente est gardée.
- **Annuler / rétablir** : Ctrl Z / Ctrl Y ou menu Édition, jusqu'à 30 modifications.
- **Copies de sauvegarde** : avant chaque opération lourde (adressage, implantation, matériel, import…), OGIAS copie
  l'ouvrage. Fichier › Copies de sauvegarde pour les consulter et en restaurer une.
- **Un seul poste à la fois** sur un même ouvrage (verrou, § 1).

## 5. Adapter OGIAS à chaque client

OGIAS est un outil **ouvert** : il n'impose la norme d'aucun client, exploitant, intégrateur ou constructeur. Ce qui
est livré n'est qu'un **exemple** :

- le standard **« Exemple OGIAS »** et ses briques (charte d'exemple lieu 4 + type 2 + numéro 2, plan mémoire
  d'exemple, supervision TOPKAPI) ;
- le lieu fictif **EXPL** « Lieu d'exemple », la règle d'abréviation qui propose un code à partir du nom d'un lieu,
  les listes de types d'ouvrage, de sources et de protocoles ;
- le référentiel métier livré (types d'équipements, signaux, codes).

Pour définir **votre** standard : créez vos briques (charte de nommage, plan d'adressage, chaîne d'outils, nommage
des variables) puis « Nouveau standard… » ; déclarez vos lieux dans la fiche ouvrage (« Gérer les listes… › Lieux » :
code, nom et regroupement libre, par exemple l'exploitant ou le secteur) et retirez le lieu d'exemple ; adaptez votre
référentiel métier (ci-dessous). Rien de cela n'est obligatoire pour commencer.

**Nommage des variables** (« Nouveau nommage des variables… ») : un gabarit par nature de nom (variable d'échange,
entrée / sortie, variable interne) fait de champs entre accolades — `{famille}`, `{point}`, `{repere}`,
`{repere_complet}`, `{lieu}`, `{ouvrage}`, `{sous_ensemble}`, `{equipement}`, `{code}`, `{organe}`, `{suffixe}` — et
de texte fixe ; le séparateur (`_` ou aucun) se place entre deux éléments. S'y ajoutent les préfixes par famille
(TS → DI…) et par nature d'E/S (ET → I…), la casse, et les longueurs maximales d'un nom et d'un libellé **fixées par
votre standard**. L'aperçu refuse un champ inconnu, un gabarit qui produirait des noms en double ou trop longs. La
limite de chaque logiciel cible est une autre chose : l'export Control Expert refuse un nom de plus de 32 caractères
en les citant tous, l'export TOPKAPI avertit d'un libellé de plus de 40 caractères ; aucun nom n'est tronqué en
silence. Dans une charte de nommage, la longueur du sous-ensemble (1 à 4) et la longueur maximale du repère se
règlent aussi. Le nommage d'exemple produit exactement les noms d'avant (`REGLES_DE_NOMMAGE.md`).

**Format du repère** (« Nouveau standard… » › « Composer le format du repère… », ou « Nouvelle charte de
nommage… ») : tout se fait sur un seul écran. Un repère se lit comme une adresse, du plus grand au plus petit :
où (site, unité…), quel ouvrage (type, numéro), puis quel équipement (code, numéro).

- **Aperçu en grand, en haut** : chaque segment de votre repère est affiché en gros caractères avec sa légende
  dessous (« Site · Unité · Type · N° »), en bleu pour l'ouvrage, en vert pour la suite d'un équipement, avec le
  nombre de caractères (32 au plus). Dessous : le repère de l'ouvrage, celui d'un équipement d'exemple (pompe n° 1)
  et le nom de variable obtenu. L'aperçu change à chaque clic, sans bouton à presser.
- **Partir d'un modèle** : un clic sur « Simple : type + numéro », « Site + type + numéro », « Exemple OGIAS »,
  « Lieu + type + numéro + sous-ensemble » ou « Site + unité + fonction + équipement (type KKS / ISA-88) » ; ou
  reprenez un format de la bibliothèque.
- **Ajuster les segments** : chaque segment est une pastille. Glissez-la, ou utilisez ses flèches ← →, pour changer
  l'ordre ; « − » et « + » règlent son nombre de caractères ; la croix la retire ; « + Ajouter un segment… » propose
  les autres (lieu, site, unité, zone, ligne, fonction, niveau, année, sous-ensemble, famille, code et numéro
  d'équipement, texte fixe). Choisissez le séparateur d'un clic (aucun, « _ », « - », « . » ; les deux derniers sont
  interdits dans les noms de variables).
- **Format à compléter** : s'il manque de quoi distinguer deux équipements (ou deux ouvrages), un message orangé le
  dit et le bouton « Compléter automatiquement » ajoute ce qui manque ; rien n'est bloqué pendant que vous composez.
- **Réglages avancés** (repliés) : longueur maximale du repère, caractères permis et origine de la valeur (liste de
  codes ou saisie) de chaque segment, listes de valeurs (collez « CODE;Libellé » depuis Excel), table des familles
  d'équipement (« P;Pompes;PM SU » range les types PM et SU dans la famille P).
- **Enregistrer** : donnez un nom au format en bas de la fenêtre, puis « Enregistrer le format ».

Le format enregistré est retenu dans le standard en cours. À la création d'un
ouvrage selon ce standard, la fiche demande les segments du format (site, unité…) et affiche le repère. Un ouvrage
déjà équipé ne change jamais de format ; une valeur retirée d'une liste reste dans les ouvrages qui l'emploient.

Depuis le 08/12/2026 (lot O4) :

- **Lieu facultatif** : si votre format ne contient pas de segment « Lieu », la fiche de l'ouvrage affiche « Lieu
  (facultatif) » et l'ouvrage se crée sans lieu ; avec un segment « Lieu » (et avec l'exemple), le lieu reste
  obligatoire.
- **Unicité** : deux ouvrages sont le même ouvrage quand TOUS les segments de leur format sont identiques (lieu,
  site, unité, zone, type, numéro…). Deux réservoirs RV01 de deux unités différentes peuvent donc coexister ; le
  numéro proposé tient compte de tous les segments saisis. Avec l'exemple : même lieu, même type, même numéro, comme
  avant.
- **Noms de variables conformes à IEC 61131-3 et Control Expert** : lettres sans accent, chiffres et « _ » seulement
  (ni tiret « - », ni point, ni espace), une lettre en tête, ni « __ » ni « _ » final, 32 caractères au plus, aucun
  mot réservé du langage (IF, BOOL, TON…), et deux noms qui ne diffèrent que par la casse sont en double. Le
  séparateur « - » ou « . » est refusé dans le nommage des variables ; dans un format de repère il reste possible,
  mais un standard dont le nommage reprend le repère (`{repere}`) est alors refusé avec un message qui explique
  quoi changer. OGIAS ne transforme jamais un repère en silence ; un ouvrage existant qui s'écarte de ces règles est
  signalé dans la recette (R-NOM-02, R-NOM-03, R-NOM-06), jamais modifié. Liste complète : `REGLES_DE_NOMMAGE.md`.

![Composer le format du repère](docs/manuel/captures/12_format_repere.png)

Depuis le 09/12/2026 (lot O5) :

- **Valeur qui commencerait un nom par un chiffre** : si votre nommage place le repère (ou le lieu, le site…) en tête
  du nom des variables, une valeur qui commence par un chiffre (ex. un site « 1AB ») est refusée dès la saisie, sur la
  fiche de l'ouvrage comme dans « Gérer les listes » ; le message montre le nom qui serait produit. Choisissez une
  valeur qui commence par une lettre, ou un nommage qui commence par la famille (`{famille}`), comme l'exemple. Une
  valeur déjà enregistrée n'est jamais modifiée.
- **Segments du format dans les noms** : la fenêtre « Nouveau nommage des variables… » accepte aussi les champs
  `{site}`, `{unite}`, `{zone}`, `{ligne}`, `{fonction}`, `{niveau}` et `{annee}` ; « Aperçu avec le format » montre
  les noms produits avec un format de votre bibliothèque et prévient si le standard serait refusé (segment absent du
  format, nom commençant par un chiffre).
- **Limites des logiciels cibles** : le journal de la génération groupée et le sommaire du dossier de recette ont une
  section « Limites des logiciels cibles » (libellés TOPKAPI trop longs ou raccourcis, noms refusés par Control
  Expert), pièce par pièce.

![Nouveau nommage des variables](docs/manuel/captures/13_nommage_variables.png)

Une installation existante garde ses réglages : ses lieux enregistrés ne changent jamais, et le standard livré
s'affiche sous son nouveau nom « Exemple OGIAS » sans autre changement.

Menu Outils › **Standards d'ingénierie**.

![Standards d'ingénierie](docs/manuel/captures/09_standards.png)

- **Standards** : la charte de nommage, le plan d'adressage, la chaîne d'outils (supervision, IHM) et le nommage
  des variables d'un client.
  Choisi à la création d'un ouvrage, un standard y est copié ; une nouvelle version ne modifie jamais un ouvrage
  déjà créé.
- **Modifier un standard facilement** (depuis le 09/12/2026, lot O8) : sélectionnez le standard puis
  **« Modifier ce standard »**. Un onglet par partie (format du repère, nommage des variables, plan d'adressage,
  chaîne d'outils, listes de valeurs, nom et description) ; **cliquez dans une cellule pour la modifier**, Entrée ou
  Tab pour passer à la suivante. Chaque saisie est contrôlée aussitôt : en bas de l'écran, les erreurs en clair ou
  « n changement(s) prêt(s) » et « Voir les différences ». « + Ajouter une valeur » ajoute une ligne en un clic,
  « Supprimer » demande confirmation (la ligne barrée se rétablit), « Rechercher » filtre les listes, « Annuler la
  dernière modification » revient en arrière. **Un seul geste pour enregistrer** : « Enregistrer la version n »
  (avec un motif) ou « Créer le standard » (avec un nom). Le standard d'exemple ne se modifie pas : on en fait un
  nouveau standard. Les ouvrages déjà créés gardent leur copie et ne changent pas.
- **Dans Excel** : **« Exporter pour modifier (Excel) »** produit un classeur, un onglet par partie, en-têtes en
  français, listes déroulantes, aide sur chaque réglage, identifiants gris à ne pas modifier. Modifiez-le, puis
  **« Importer le fichier modifié »** : tout est contrôlé (chaque erreur cite l'onglet et la ligne ; rien n'est
  enregistré tant qu'il en reste), les différences s'affichent, et rien n'est appliqué avant « J'ai relu les
  différences » puis « Appliquer ». Pour retirer une ligne, écrivez « Oui » dans la colonne **Supprimer** : une ligne
  simplement effacée n'est jamais supprimée en silence (segment : import bloqué ; valeur de liste : simple alerte).

![Modifier un standard dans OGIAS](docs/manuel/captures/14_modifier_standard.png)

- **Gammes de matériel** : pour un automate hors des gammes livrées, déclarez sa gamme une fois (texte qui la reconnaît
  dans la fiche de l'ouvrage, racks, cartes). Les listes se collent depuis Excel.
- **Formats d'export appris** : voir l'onglet **Apprentissage des formats** ci-dessous.
- **Modèles de livrables** : un fichier de votre outil où les valeurs sont remplacées par des variables `<#…#>` ;
  « Créer depuis un export » le prépare à partir de l'export d'un seul équipement.

### Un référentiel par client

Par défaut, OGIAS n'a qu'un référentiel, « Atelier » : rien ne change dans ce cas, aucun choix n'est demandé. Quand vos
clients ont des règles différentes, donnez à chacun **son** référentiel :

- **Gérer les référentiels** (ruban de l'écran Référentiel métier) : liste des référentiels du poste, **création par
  copie** (du socle livré ou d'un référentiel existant), renommage, **archivage** et désarchivage (motif obligatoire,
  confirmation), journal de chaque référentiel. Rien n'est jamais supprimé : un référentiel archivé reste lisible.
- **Référentiel affiché** : dès qu'il y en a plusieurs, un sélecteur discret apparaît dans le bandeau de l'écran
  Référentiel métier. Il n'est disponible qu'**ouvrage fermé** : un ouvrage ne lit que son propre référentiel. Les
  standards créés à ce moment appartiennent au référentiel affiché.
- **Création d'un ouvrage** : le standard choisi détermine le référentiel ; son nom s'affiche en lecture seule.
- **Fiche de l'ouvrage** : une ligne rappelle la référence figée (référentiel, révision, empreinte courte). Quand une
  révision plus récente de **votre** référentiel est publiée, un bandeau le signale ; si elle ne change aucun type
  d'équipement utilisé (politique de matériel, modèles), « Examiner la révision… » montre l'analyse d'impact puis
  l'adopte après confirmation, avec une copie de sauvegarde ; « Annuler l'adoption » la défait.
- **Changer de référentiel ou de client** (fiche de l'ouvrage) : assistant en quatre étapes — cible, analyse des écarts
  (blocages en rouge, avertissements), confirmation, compte rendu. La **duplication** (nouvel ouvrage, l'actuel reste
  intact) est recommandée dès que l'ouvrage a été exporté, essayé ou validé ; le changement en place exige alors une
  confirmation renforcée. Une copie de sauvegarde est prise et la migration peut être annulée.
- **Échanger des packages** (Fichier ou Outils) : exporter un référentiel, un standard ou des ouvrages d'un même client
  dans un fichier ; importer en deux temps — aperçu élément par élément avec une décision (importer, importer comme
  copie, ignorer), confirmation, compte rendu. Un élément existant n'est jamais remplacé en silence : un conflit
  s'importe comme copie ou s'ignore.
- **Gammes de matériel** (onglet de l'écran Référentiel métier) : pour chaque gamme, compatibilité technique, **statut**
  (Préférée, Autorisée, Déconseillée, Interdite) et motif, modifiables dans un brouillon puis publiés avec la révision.
  Une gamme préférée est proposée en premier ; une déconseillée reste possible avec un avertissement ; une interdite est
  refusée pour une nouvelle affectation (un ouvrage existant est conservé, l'écart est signalé par l'alerte R-MAT-01 en
  recette). « Masquer sur ce poste » est une simple préférence d'affichage locale, sans effet sur les statuts.

### Apprentissage des formats

Menu Outils › **Apprentissage des formats** (ou l'explorateur). OGIAS n'est lié à aucun constructeur : il apprend le
format de chaque outil à partir d'un fichier que vous exportez. Trois fichiers seulement sont concernés : la liste des
E/S physiques de chaque automate, la télétransmission de chaque supervision et l'IHM.

1. **Exportez**, depuis le logiciel du constructeur (Control Expert, TIA Portal, TOPKAPI…), la table de variables d'un
   projet quelconque.
2. **Importez** le fichier dans OGIAS (CSV, TXT ou classeur Excel) avec « Importer un fichier et apprendre son
   format… ». Rien n'est enregistré à ce stade.
3. **Dites de quel format il s'agit** : nature du fichier, logiciel cible, contenu de chaque colonne, forme des
   adresses. OGIAS vérifie sur l'ouvrage ouvert qu'il relit exactement son propre fichier.
4. **Qualifiez** : après un premier import réel réussi dans l'outil, confirmez-le dans la fiche du format. Le format
   devient **qualifié** et chaque export suivant est contrôlé automatiquement.

![Apprentissage des formats](docs/manuel/captures/11_apprentissage.png)

![Apprendre un format](docs/manuel/captures/10_format_appris.png)

### Rapprochement d'un projet existant

Pour un ouvrage en mode **Existant**, Ouvrage › **Rapprochement** relit le programme importé. OGIAS déclare d'abord les
équipements détectés dans les noms des variables (vous cochez ceux qui existent), construit une ligne par information
à télétransmettre, puis **propose** la variable du programme qui la porte. Chaque proposition affiche son niveau de
confiance (« élevée » ou « à rapprocher manuellement ») et sa raison. Rien n'est appliqué sans votre geste : *Confirmer*
une ligne, ou *Confirmer en lot* pour les seules confiances élevées (le lot est tracé et peut être annulé).
Chaque ligne a aussi son **accès** (adresse ou tag d'acquisition, protocole, « vérifié » une fois essayé dans l'outil de
supervision) et peut être déclarée **non accessible** avec un motif obligatoire. Le bandeau « Avant de valider l'ouvrage »
liste ce qui reste à traiter.

### Ouvrage d'exemple

Un ouvrage entièrement fictif (lieu XTST, réservoir et sept équipements) est livré à part, dans le dossier `exemples`
de la version portable : `OGIAS_exemple_XTSTRV01.ouvrage.json`. Copiez-le dans le dossier des ouvrages pour l'essayer ;
l'installation, elle, ne contient aucune donnée de démonstration.

## 6. Référentiel métier

Menu Outils › **Référentiel métier** : types d'équipements, modèles, lexique, dictionnaire des codes. On le modifie
dans un brouillon, contrôlé puis publié comme nouvelle révision. Un ouvrage garde la révision avec laquelle il a été
conçu tant qu'on ne lui fait pas adopter la nouvelle, après aperçu des différences et confirmation.

**Modifier facilement** (lot O8) : dans le brouillon, les tableaux « E/S physiques » et « Informations
fonctionnelles » se modifient **en place** — libellé, présence, option, type, logique à programmer : cliquez dans la
cellule, la valeur est enregistrée dans le brouillon en la quittant (Échap rend la valeur d'avant). La dernière ligne du
tableau ajoute un signal en un clic (famille, code, information, puis Entrée) ; « Supprimer » demande confirmation ;
« Annuler la dernière modification » défait les gestes un par un ; « Filtrer les lignes » cherche dans le tableau.
« Détails… » ouvre tous les champs d'un signal. Rien n'est publié sans « Contrôler et publier ».

**Dans Excel** : « Exporter pour modifier (Excel) », puis « Importer le fichier modifié », depuis la révision publiée
comme depuis le brouillon. Le classeur est contrôlé et comparé ; rien ne change avant « Intégrer au brouillon ». Sans
brouillon, il est créé à ce moment-là ; la révision publiée et les ouvrages ne changent qu'à la publication.

![Référentiel modifié en place](docs/manuel/captures/15_referentiel_en_place.png)

## 7. Aide

- **F1** : aide d'OGIAS.
- **Aide › Raccourcis clavier**.
- **Aide › Journal technique** : à joindre à une demande d'assistance.
- **Aide › À propos** : version et licences.
