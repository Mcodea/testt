# OGIAS 1.0 : feuille de recette sur Windows

Critère de sortie n° 5 du cahier des charges : installation sur un Windows propre depuis l'artefact, ouvrage neuf
jusqu'à la recette, reprise d'un projet existant fictif, ouverture d'un ouvrage créé en V0.30. Captures d'écran.

**Durée prévue : environ 1 h 30.** Aucune donnée réelle : tout se fait avec des ouvrages fictifs. Aucun logiciel
constructeur n'est nécessaire.

## Avant de commencer

- Un PC Windows 10 ou 11 (64 bits), idéalement **sans** Python ni outil de développement, et **sans droits administrateur**.
- Le paquet `OGIAS-<version>-windows-x64.zip` et son fichier `.sha256`, issus du job « Construction portable Windows » de
  l'intégration continue (ou de la release).
- Un navigateur Edge ou Chrome (pour la fenêtre de l'application).
- Un dossier vide pour les captures d'écran. Nommez-les `R01.png`, `R02.png`… d'après les numéros ci-dessous.

Pour chaque ligne : cochez **OK** ou **KO**. Pour un **KO**, notez le texte exact du message et joignez la capture.

## 1. Installation

| N° | Action | Résultat attendu | OK | KO |
| --- | --- | --- | --- | --- |
| R01 | Dans PowerShell : `Get-FileHash .\OGIAS-<version>-windows-x64.zip -Algorithm SHA256` | L'empreinte est identique à celle du fichier `.sha256` | ☐ | ☐ |
| R02 | Extraire l'archive dans un **nouveau dossier** (par exemple `C:\OGIAS`) | Le dossier contient `OGIAS.bat`, `runtime`, `genvar`, `sorep_web`, `exemples`, `BUILD.json` | ☐ | ☐ |
| R03 | Double-cliquer `OGIAS.bat` | Une fenêtre OGIAS s'ouvre sur « Mes ouvrages », sans demande de droits administrateur et sans erreur | ☐ | ☐ |
| R04 | Lire la ligne « Version … » sous la liste de « Mes ouvrages », puis Aide, « À propos d'OGIAS » | La version affichée est celle de l'archive | ☐ | ☐ |
| R05 | Menu Affichage, « Thème clair ou sombre » | Le thème change, les textes restent lisibles dans les deux thèmes | ☐ | ☐ |
| R06 | Fermer puis rouvrir OGIAS | L'application redémarre, le thème choisi est conservé | ☐ | ☐ |

## 2. Ouvrage neuf, de la fiche à la recette

Utilisez le lieu fictif **XTST** (Gérer les listes, Lieux). Si le lieu n'existe pas, ajoutez-le.

| N° | Action | Résultat attendu | OK | KO |
| --- | --- | --- | --- | --- |
| R10 | Fichier, « Nouvel ouvrage neuf… » : lieu XTST, ouvrage RV, numéro 01, libellé « Essai de recette », automate M580 | La fiche est acceptée, le repère de l'ouvrage est `XTSTRV01` | ☐ | ☐ |
| R11 | Étape 1 : ajouter une pompe (PM 01), une vanne motorisée (MV 01) et une sonde de température (TT 01) ; retenir les informations proposées | Les trois équipements apparaissent avec leurs informations | ☐ | ☐ |
| R12 | Sur TT 01, ouvrir l'échelle analogique : choisir « Tension (0-10 V) », points 0 et 10 V, valeurs 0 et 50, unité °C | Les libellés passent en « V » ; l'échelle s'enregistre | ☐ | ☐ |
| R13 | Sur la pompe, ajouter l'option « Variateur » | Une E/S de consigne apparaît : son nom physique se termine par `CONS_FRQ` | ☐ | ☐ |
| R14 | Valider le paramétrage des trois équipements | Aucune erreur bloquante | ☐ | ☐ |
| R15 | Étape 2, Liste des E/S : valider le contenu de toutes les E/S | La liste montre la sonde avec « 0–10 V → 0–50 °C » | ☐ | ☐ |
| R16 | Étape 3, Matériel : laisser OGIAS calculer, valider, puis implanter | Racks et cartes proposés, voies attribuées, aucune voie en conflit | ☐ | ☐ |
| R17 | Étape 4, Variables : valider les adresses | Une table de variables est affichée, sans adresse en double | ☐ | ☐ |
| R18 | Étape 5, Recette : lire les contrôles consolidés | Aucune erreur ; les alertes éventuelles sont lisibles | ☐ | ☐ |
| R19 | Exporter chaque livrable proposé (liste d'E/S, variables, télétransmission) | Chaque fichier se crée et s'ouvre (Excel ou texte) ; il est marqué « non qualifié » | ☐ | ☐ |
| R20 | Ctrl Z après une modification, puis fermer et rouvrir l'ouvrage | L'annulation fonctionne ; tout est retrouvé à la réouverture | ☐ | ☐ |

## 3. Reprise d'un projet existant fictif

| N° | Action | Résultat attendu | OK | KO |
| --- | --- | --- | --- | --- |
| R30 | Copier `exemples\OGIAS_exemple_XTSTRV01.ouvrage.json` dans le dossier des ouvrages indiqué sur « Mes ouvrages » | L'ouvrage `XTSTRV01` apparaît dans la liste | ☐ | ☐ |
| R31 | L'ouvrir | Il s'ouvre avec ses sept équipements, sans erreur | ☐ | ☐ |
| R32 | Fichier, « Reprendre un ouvrage existant… » avec un fichier d'import fictif fourni par vous | Les noms et adresses d'origine sont conservés, jamais recalculés | ☐ | ☐ |
| R33 | Ouvrage, Rapprochement | La page s'affiche ; les écarts sont listés sans modifier l'ouvrage | ☐ | ☐ |

## 4. Ouvrage créé en V0.30

Il faut pour cela un ouvrage enregistré avec la V0.30, **fictif** (aucune donnée réelle).

| N° | Action | Résultat attendu | OK | KO |
| --- | --- | --- | --- | --- |
| R40 | Copier cet ouvrage V0.30 dans le dossier des ouvrages | Il apparaît dans « Mes ouvrages » | ☐ | ☐ |
| R41 | L'ouvrir | Il s'ouvre sans erreur ; ses repères, adresses et variables sont inchangés | ☐ | ☐ |
| R42 | Examiner les mises à jour du référentiel proposées, **sans les appliquer** | L'aperçu liste les renommages A1 type par type ; rien ne change tant qu'on ne confirme pas | ☐ | ☐ |
| R43 | Appliquer l'adoption sur un seul type, avec sauvegarde | Les adresses %MW, les voies et les commentaires sont conservés ; un retour arrière est proposé | ☐ | ☐ |

Si aucun ouvrage V0.30 n'est disponible, notez « non réalisé : pas d'ouvrage V0.30 fictif » : ce point reste alors à faire.

## 5. Contrôles généraux

| N° | Action | Résultat attendu | OK | KO |
| --- | --- | --- | --- | --- |
| R50 | Parcourir les menus, le ruban et l'explorateur | Les icônes s'affichent partout ; aucun carré vide ni caractère étrange | ☐ | ☐ |
| R51 | Réduire la fenêtre à 1366 × 768 | Aucun texte coupé, aucun défilement horizontal de la page | ☐ | ☐ |
| R52 | Menu Outils, « Apprentissage des formats » | L'onglet s'ouvre ; importer un petit fichier CSV fictif propose de reconnaître son format | ☐ | ☐ |
| R53 | Regarder le dossier d'installation après usage | Aucun fichier de données réelles ; les ouvrages sont dans le dossier Projets | ☐ | ☐ |

## Retour

Renvoyez-moi ce fichier rempli (ou la liste des numéros **KO** avec leur message) et les captures. Pour chaque KO, je
corrige, je relance la CI et je vous redonne un paquet. Quand tout est **OK**, je passe à la version 1.0.0 :
numéro de version, chiffres du compte rendu, étiquette `v1.0.0` et release avec le paquet et son empreinte SHA-256.

Les essais sur les logiciels constructeur (TIA Portal, Control Expert, TOPKAPI, S4W-Tools) ne font **pas** partie de
cette recette : ils sont reportés, et les exports restent marqués « non qualifiés ».
