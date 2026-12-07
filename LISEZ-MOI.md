# OGIAS — Ingénierie, Automatisme, Supervision

OGIAS part de l'inventaire codé des équipements d'un ouvrage pour produire, par règles écrites, les E/S
physiques, les cartes, les variables automate et les informations de télétransmission. Aucune
intelligence artificielle, rien d'inventé : l'outil propose, l'automaticien valide.

## Nouveautés V1.0 (version de travail V0.32, candidate 1.0)

Référentiel V2 publié (renommages A1 type par type, 48 informations ajoutées, 6 nouveaux types), signal analogique en
courant (4-20 mA) ou en tension (0-10 V), adoption contrôlée du référentiel avec sauvegarde et retour arrière,
adresses conservées. Les exports sont **non qualifiés** tant que les essais dans les logiciels constructeur ne sont
pas faits. Détail : `CHANGELOG.md`, `docs/COMPTE_RENDU_V1.0.md`, recette : `docs/FEUILLE_DE_RECETTE_V1.md`.

## Interface

Fenêtre locale au style OGIAS : ruban contextuel, onglets de documents, arborescence et inspecteur repliables,
thème clair/sombre mémorisé. Icônes SVG et polices incluses dans les fichiers locaux ; aucune requête réseau.

## Démarrer

1. Extraire l'archive dans un **nouveau dossier** (garder une copie de la version précédente et de ses données).
2. Double-cliquer **OGIAS.bat** (l'archive portable embarque Python ; sinon Python 3.11 ou plus récent).
   OGIAS s'ouvre dans sa propre fenêtre (Edge ou Chrome en mode application), à défaut dans un onglet.
3. Une seule fois : **CREER_RACCOURCI_OGIAS.bat** crée un raccourci OGIAS avec son icône sur le Bureau et
   dans le menu Démarrer ; clic droit sur le raccourci > *Épingler à la barre des tâches*.

Les ouvrages sont enregistrés automatiquement dans le dossier *Projets* indiqué sur la page « Mes ouvrages ».

## Parcours d'un projet neuf (5 étapes)

| Étape | Ce qu'on fait | Terminé quand |
| --- | --- | --- |
| 1 Équipements | fiche ouvrage, UF, équipements, modèles ; validation du paramétrage | tous les équipements validés |
| 2 Liste des E/S | contenu des E/S physiques : nature, sens du contact, désignation | toutes les E/S validées |
| 3 Matériel | OGIAS **calcule** racks et cartes (réserve 20 %) ; ajustement, validation ; implantation sur les voies ; exports de la liste d'E/S | matériel validé, voies validées |
| 4 Variables | table d'échange automate ; onglet Télétransmission et supervision | adresses validées |
| 5 Recette | contrôles consolidés, livrables | aucune erreur |

La barre d'étapes montre l'état de chaque étape (✓ validée, orange en cours, gris à faire) ; chaque écran
se termine par « précédent / étape suivante » avec ce qui reste à faire.

## Matériel (étape 3)

- **Plateforme** prise dans la fiche ouvrage (champ Automate) : M340 (défaut), M580, ou SOFREL S4W.
- **Schneider M340 / M580** : densité par défaut 64 voies TOR / 8 voies analogiques (BMX DDI 6402K,
  DDO 6402K, AMI 0810, AMO 0802), modifiable (32/8, 16/4). Voies utiles = 80 % de la carte ; rack le plus
  court contenant le CPU et les cartes ; racks d'extension au-delà. Catalogue : `genvar/data/materiel_schneider.json`
  (références à confirmer).
- **SOFREL S4W** : boîtier le plus petit (Small, Medium, Large) dont les voies intégrées et les extensions
  couvrent le besoin, d'après votre catalogue (`genvar/data/materiel_sofrel_s4w.json`, fiche LACROIX DC54).
  Proposition **indicative** : l'implantation et l'export S4W-Tools attendent un fichier S4W-Tools de référence.
- Les cartes se modifient en cliquant dessus ; toute modification remet le matériel « à valider ».

## Codification : un exemple, votre standard

OGIAS est un outil **ouvert** : il ne porte la norme d'aucun client, exploitant, intégrateur ou constructeur. Ce qui
est livré n'est qu'un **exemple** (standard « Exemple OGIAS »), à copier et adapter ; chacun définit son propre
standard dans *Outils › Standards d'ingénierie* (charte de nommage, plan d'adressage, chaîne d'outils) et ses propres
listes dans la fiche ouvrage (*Gérer les listes…* : lieux, types d'ouvrage, sources, protocoles).

Charte d'exemple livrée (première charte réelle appliquée, conservée comme exemple) :

- **Lieu** = 4 caractères. Une installation neuve ne contient qu'un lieu fictif, **EXPL** « Lieu d'exemple », à
  remplacer par vos lieux. Dans *Gérer les listes… > Lieux*, un code est proposé à partir du nom (règle d'abréviation
  d'exemple, ex. « Le Mont-Saint-Éloi » → MSEL) ; vous restez libre de saisir le vôtre ; un code déjà pris est refusé
  avec des variantes libres. Chaque lieu peut porter un **regroupement** libre (exploitant, secteur…).
- **Code ouvrage** = lieu + type d'ouvrage + numéro : EXPLRV01.
- **Repère d'équipement** = code ouvrage + type + numéro, **12 caractères, sans sous-ensemble** : EXPLRV01HV01.
  Le numéro est unique par type dans l'ouvrage ; le sous-ensemble reste un regroupement facultatif.
- **Noms automate** (sans le lieu, 32 caractères au plus) : ET_RV01HV01_FDC_OUV, TS_RV01HV01_OUV. Le format des noms
  de variables est encore celui de l'exemple (réglable par standard au lot O2 : `docs/AUDIT_OUVERTURE.md`).
- Les ouvrages enregistrés avant la charte gardent leurs repères : **aucun renommage automatique**.
- **Installations existantes** : les lieux déjà enregistrés ne changent jamais. Une installation qui utilisait la
  liste de lieux présentée d'office par les versions antérieures, sans l'avoir enregistrée, la conserve telle quelle
  dès qu'un de ses ouvrages en emploie un code.

## Statut des exports

| Export | Statut |
| --- | --- |
| E/S pour Control Expert (XSY, TXT), voies de réserve comprises | format appris, **non qualifié** : import à essayer |
| Variables (XSY) | même format ; import à essayer |
| Liste d'E/S, cartes d'E/S, table des variables (Excel) | documents de travail |
| SOFREL S4W-Tools, TOPKAPI 6.3 (SOFTLINK) | **non qualifiés** : il faut un essai sur le logiciel |

Vérification faite sur vos exports du 9 novembre (XSY, TXT, SCY ; le XVM est chiffré) : relus sans perte,
le TXT régénéré par OGIAS est identique octet pour octet, les lignes de variables du XSY sont identiques.
