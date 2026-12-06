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

## Codification (charte ESB / RESO du 9 novembre 2026)

- **Lieu** = commune, 4 lettres tirées du nom par règle : Athis-Mons → ATMS, Morangis → MRGS
  (exception écrite : Cachan → CACH). Dans *Gérer les listes… > Lieux*, le code est proposé dès que l'on
  tape le nom de la commune ; un code déjà pris est refusé avec des variantes libres.
- **Code ouvrage** = lieu + type d'ouvrage + numéro : ATMSRV01.
- **Repère d'équipement** = code ouvrage + type + numéro, **12 caractères, sans sous-ensemble** : ATMSRV01HV01.
  Le numéro est unique par type dans l'ouvrage ; le sous-ensemble reste un regroupement facultatif.
- **Noms automate** (sans le lieu, 32 caractères au plus) : ET_RV01HV01_FDC_OUV, TS_RV01HV01_OUV.
- Les ouvrages enregistrés avant la charte gardent leurs repères : **aucun renommage automatique**.
- Les 15 communes sont préremplies avec les codes de la charte. Une installation qui contenait les
  anciennes propositions (ATHM, MORG…) les voit remplacées, **sauf** si un ouvrage enregistré utilise déjà l'ancien code.

Charte complète : document « Charte de codification ESB / RESO ».

## Statut des exports

| Export | Statut |
| --- | --- |
| E/S pour Control Expert (XSY, TXT), voies de réserve comprises | format appris, **non qualifié** : import à essayer |
| Variables (XSY) | même format ; import à essayer |
| Liste d'E/S, cartes d'E/S, table des variables (Excel) | documents de travail |
| SOFREL S4W-Tools, TOPKAPI 6.3 (SOFTLINK) | **non qualifiés** : il faut un essai sur le logiciel |

Vérification faite sur vos exports du 9 novembre (XSY, TXT, SCY ; le XVM est chiffré) : relus sans perte,
le TXT régénéré par OGIAS est identique octet pour octet, les lignes de variables du XSY sont identiques.
