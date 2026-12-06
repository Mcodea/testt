# Notes des versions V0.24 à V0.28 (archive)

## Nouveautés V0.28

- **Une seule base** : V0.27, plus le Module 1 (import contrôlé) et le Module 2 (référentiel versionné).
- **Référentiel** : le cycle brouillon → validation → publication couvre tout le référentiel (types, signaux,
  règles, modèles). La révision publiée est en lecture seule ; les modifications se font dans un brouillon, à l'écran
  ou par Excel. Historique et restauration sous forme de brouillon. Détail : `docs/COMPTE_RENDU_V028.md`.

## Nouveautés V0.27

- **Adressage automatique** (Variables › Adressage automatique) : un seul moteur pour les voies, la table
  %MW et les points de télétransmission. Aperçu chiffré par niveau, conflits bloquants, simulation des cartes
  manquantes, réservations, conventions déclarées, application tout ou rien après sauvegarde, validation
  tracée (date, auteur, règle). Détail et scénarios : `docs/COMPTE_RENDU_V027.md`.
- **Référentiel ↔ Excel** (écran Référentiel) : export complet, modification, contrôle, aperçu des différences,
  application, révisions et restauration.
- **TOPKAPI** : lecture et écriture des fichiers d'import `.$$t` (format relevé sur un projet réel) ; export non
  qualifié depuis l'écran Adressage.

## Nouveautés V0.26

- **Informations fonctionnelles** dans la fiche de chaque équipement : TS, TM, CP, TC, TR, RTR avec leur
  état (retenue, à décider, écartée, non retenue), leur provenance (modèle, option, règle) et leur justification
  (E/S sources + logique à programmer). Une information **proposée** par une règle (ex. discordance d'une vanne
  à deux fins de course) se **retient** ou s'**écarte avec un motif écrit** : l'équipement ne peut pas être validé
  avant, et la recette signale toute information attendue non décidée.
- **États des équipements** partout (arbre, tableaux, fiche) : validé, prêt à valider, incomplet, en erreur,
  avec la raison ; les contrôles de l'équipement s'affichent dans sa fiche.
- **Référentiel V1.2** : vanne manuelle HV (discordance + position intermédiaire), électrovannes et vannes
  EV / SV / XV (plus de défaut de manœuvre sans ordre), inverseur IV, cuve DA (défaut de mesure). Détail :
  `docs/AUDIT_REFERENTIEL.md`.
- **Contrôle de conception du référentiel** (écran Référentiel) : informations calculées sans source, défaut de
  manœuvre sans ordre, entrée analogique sans défaut de mesure, seuils d'office, options sans effet, doublons,
  règles inapplicables.
- **Référentiel figé par ouvrage** : un ouvrage enregistré garde son référentiel ; la fiche de l'ouvrage signale
  une version plus récente et ne l'applique qu'après accord (équipements concernés à revalider, adresses conservées).
- **Recette** classée par étape, avec accès direct à la fiche ou à l'étape à corriger.
- E/S câblées portées par une information (contacts des types « disjoncteur », « électrovanne »…) visibles
  dans le paramétrage des E/S.
- TOPKAPI : fichiers à fournir et procédure dans `docs/TOPKAPI_FICHIERS_A_FOURNIR.md`.

## Nouveautés V0.25

- Parcours en 5 étapes : Équipements → Liste des E/S → **Matériel** → Variables → Recette.
- Liste des E/S : validation du **contenu** (nature, sens, désignation), distincte de la validation de la voie.
- Matériel : racks et cartes **calculés** depuis les E/S validées, rack visuel avec jauges de remplissage
  (vert réserve respectée, orange sous la réserve, rouge dépassement), implantation, validation.
- Exports XSY et TXT au format exact de Control Expert V14.1, voies de réserve « RESERVE » comprises.
- Lecture des exports Control Expert XSY, TXT et SCY (`genvar/formats_control_expert.py`).
- Catalogue SOFREL S4W intégré (proposition indicative de poste).

## Nouveautés V0.24

- Charte ESB / RESO appliquée : codes lieu par règle, proposition automatique, doublons refusés,
  repère d'équipement sur 12 caractères.
- Barre d'étapes lisible (libellés courts, états) et pied d'étape commun sur chaque écran.
- Corrections : écrans Variables et Recette qui ne s'affichaient pas (erreur « ind is not defined ») ;
  message d'erreur d'un écran qui restait affiché sur le suivant ; niveaux Erreur / Alerte en couleurs distinctes.
- Fenêtre d'application et raccourci Windows avec l'icône OGIAS ; un seul lanceur (OGIAS.bat).
- Notes des versions précédentes rangées dans `docs/historique/`.

## Vérifications faites / à faire

- Faites (V0.26) : 274 tests automatiques dont 13 scénarios industriels (signaux attendus écrits avant
  génération) ; parcours navigateur des informations fonctionnelles sans erreur JavaScript.
- Faites (V0.25) : 257 tests automatiques ; parcours complet dans un navigateur (création d'ouvrage, 8 équipements,
  validation des E/S, calcul du matériel, implantation, exports, variables) sans erreur JavaScript ; captures relues à 1440 et 1280 px.
- À faire : essai sur poste Windows (fenêtre d'application, raccourci) ; import réel dans Control Expert,
  S4W-Tools et TOPKAPI 6.3.
