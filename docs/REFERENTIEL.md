# Référentiel métier d'exemple livré avec OGIAS — 2026-11-11 référentiel V2 (noms physiques, CT consolidé dans FT, règles documentaires, profil VANNE_MV) + A1 (38 renommages approuvés, 39 clés renommées, 48 ajouts) + décisions du 06/12/2026

Ce référentiel (types d'équipements, signaux, codes, règles) est un EXEMPLE pour démarrer, pas une norme : chaque utilisateur crée, adapte et publie son propre référentiel (Outils › Référentiel métier, référentiels par client).

56 types · 474 signaux · 119 règles. Document généré par `outils/documenter_referentiel.py` : ne pas modifier à la main.

Lecture : **ES** = E/S physique (ET/ST/EA/SA) ; un signal fonctionnel avec « ← ES_x » est acquis ou commandé par cette E/S. Présence **Règle** : proposé seulement par une règle. ⚙ = logique automate à programmer (générer la variable ne programme pas la fonction).

## Sommaire

- **Hydraulique** : CL Clapet, CU Cuve (réservoir, bâche), DA Cuve de stockage, EV Électrovanne, FQ Compteur d’achat d’eau en gros, FV Vanne de régulation, HV Vanne manuelle, MV Vanne motorisée, PD Pompe doseuse, PE Pompe d’épuisement, PM Pompe, RP Régulateur / réducteur de pression, RT Rétention, SP Groupe de surpression, SV Vanne de trop-plein, XV Vanne de sécurité, AB Ballon anti-bélier
- **Instrumentation** : AT Analyseur de qualité, FS Contrôleur de circulation, FT Débitmètre, LH Détecteur de niveau (contact), LS Poires de niveau, LT Capteur de niveau, PS Pressostat, PT Capteur de pression, TT Capteur de température
- **Traitement** : CG Chloration gazeuse, FI Filtre, UV Réacteur ultraviolet
- **Électricité et automatisme** : AL Alimentation 24 V CC, AR Armoire électrique, AU Automate programmable, DJ Disjoncteur, EL Électricité, GE Groupe électrogène, IS Interrupteur-sectionneur, IV Inverseur de source, KM Contacteur / départ moteur, LI Liaison de communication, OD Onduleur, TR Transformateur, VV Variateur de vitesse, CE Compteur d’énergie électrique
- **Bâtiment et sécurité** : CH Chauffage, CM Climatisation, DE Déshumidificateur, EX Extracteur d’air, GA Gestion d’accès, IC Incendie, IN Inondation, VE Ventilateur d’air, XT Détecteur TOR (contact), DG Détecteur de gaz
- **Structure** : AP Source, OU Ouvrage (site), UF Unité fonctionnelle

## AP — Source

*Structure* · options : Réarmement général, Mise à l’heure par télécommande

Automate ou poste de télégestion. La perte de communication est élaborée par SOREP (§ 2.4) : pas de variable dans la source. Code proposé, à valider.

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| TM | MDV | Mot de vie | INT |  |  | Par défaut |  |
| TC | REARM | Réarmement des défauts | BOOL |  |  | Option (Réarmement général) |  |
| TC | MAH | Mise à l’heure | BOOL |  |  | Option (Mise à l’heure par télécommande) |  |

## OU — Ouvrage (site)

*Structure* · options : Détection incendie, Intrusion, Porte ouverte

Informations du site, sans équipement précis. Code proposé, à valider.

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| ES | INTRUS | Intrusion (Intrusion détectée) | EBOOL |  | ET | Option (Intrusion) |  |
| ES | PORTE | Porte ouverte (Porte d'accès ouverte) | EBOOL |  | ET | Option (Porte ouverte) |  |
| TS | INTRUS | Intrusion (Intrusion détectée) | BOOL |  | ← ES_INTRUS | Règle |  |
| TS | PORTE | Porte d'accès ouverte | BOOL |  | ← ES_PORTE | Règle |  |

**Règles**

- `OU-01` *auto* — Intrusion → TS intrusion (Intrusion détectée) : si ES_INTRUS → TS_INTRUS
- `OU-02` *auto* — Porte ouverte → TS porte d'accès ouverte : si ES_PORTE → TS_PORTE

## UF — Unité fonctionnelle

*Structure* · options : Mode commandable, Réarmement par UF

Mode de conduite et état de service portés par l’en-tête du cadre (§ 3.3).

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| TS | AUTO | Mode automatique | BOOL |  |  | Par défaut |  |
| TS | MANU | Mode manuel | BOOL |  |  | Par défaut |  |
| TS | HS | Hors service | BOOL |  |  | Par défaut | ⚙ |
| TC | AUTO | Passage en automatique | BOOL |  |  | Option (Mode commandable) |  |
| TC | MANU | Passage en manuel | BOOL |  |  | Option (Mode commandable) |  |
| TC | HS | Mise hors service | BOOL |  |  | Option (Mode commandable) | ⚙ |
| TC | ES | Remise en service | BOOL |  |  | Option (Mode commandable) |  |
| TC | REARM | Réarmement des défauts | BOOL |  |  | Option (Réarmement par UF) |  |

## CL — Clapet

*Hydraulique* · options : Fin de course

Clapet anti-retour, éventuellement équipé d'un fin de course.

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| TS | OUV | Clapet ouvert | BOOL |  | ET | Option (Fin de course) |  |
| TS | DEF | Défaut clapet | BOOL |  |  | Option (Fin de course) | ⚙ |

## CU — Cuve (réservoir, bâche)

*Hydraulique* · options : Mesure de niveau, Contacts de niveau, Trop-plein, Seuils réglables

Équipement fonctionnel : niveaux, seuils, volume calculé et défauts selon l'instrumentation réellement installée.

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| ES | NIV | Mesure de niveau (4-20 mA) | INT |  | EA | Option (Mesure de niveau) |  |
| ES | NIV_TB | Contact de niveau très bas | EBOOL |  | ET | Option (Contacts de niveau) |  |
| ES | NIV_B | Contact de niveau bas | EBOOL |  | ET | Option (Contacts de niveau) |  |
| ES | NIV_H | Contact de niveau haut | EBOOL |  | ET | Option (Contacts de niveau) |  |
| ES | NIV_TH | Contact de niveau très haut | EBOOL |  | ET | Option (Contacts de niveau) |  |
| ES | NIV_TP | Détection de trop-plein | EBOOL |  | ET | Option (Trop-plein) |  |
| TM | NIV | Niveau mesuré | REAL | m | ← ES_NIV | Règle | ⚙ |
| TM | VOL | Volume calculé | REAL | m3 |  | Règle | ⚙ |
| TS | TB | Niveau très bas | BOOL |  | ← ES_NIV_TB | Règle | ⚙ |
| TS | B | Niveau bas | BOOL |  | ← ES_NIV_B | Règle | ⚙ |
| TS | H | Niveau haut | BOOL |  | ← ES_NIV_H | Règle | ⚙ |
| TS | TH | Niveau très haut | BOOL |  | ← ES_NIV_TH | Règle | ⚙ |
| TS | TP | Trop-plein | BOOL |  | ← ES_NIV_TP | Règle |  |
| TS | DEFMES | Défaut mesure de niveau | BOOL |  |  | Règle | ⚙ |
| TS | DISCMES | Discordance mesure / contacts | BOOL |  |  | Règle | ⚙ |
| TS | INCOH | Incohérence des contacts de niveau | BOOL |  |  | Règle | ⚙ |
| TS | HS | Cuve hors service | BOOL |  |  | Par défaut | ⚙ |
| TR | SH | Consigne de seuil haut | REAL | m |  | Option (Seuils réglables) |  |
| RTR | SH | Retour de consigne de seuil haut | REAL | m |  | Règle |  |
| TR | SB | Consigne de seuil bas | REAL | m |  | Option (Seuils réglables) |  |
| RTR | SB | Retour de consigne de seuil bas | REAL | m |  | Règle |  |

**Règles**

- `CU-01` *auto* — Mesure analogique → TM niveau : si ES_NIV → TM_NIV
- `CU-02` *proposition* — Mesure analogique → seuils calculés : si ES_NIV → TS_TB, TS_B, TS_H, TS_TH
- `CU-03` *auto* — Mesure analogique → défaut de mesure : si ES_NIV → TS_DEFMES
- `CU-04` *proposition* — Mesure analogique → volume calculé : si ES_NIV → TM_VOL
- `CU-05` *auto* — Contact très bas → TS très bas : si ES_NIV_TB → TS_TB
- `CU-06` *auto* — Contact bas → TS bas : si ES_NIV_B → TS_B
- `CU-07` *auto* — Contact haut → TS haut : si ES_NIV_H → TS_H
- `CU-08` *auto* — Contact très haut → TS très haut : si ES_NIV_TH → TS_TH
- `CU-09` *auto* — Détection trop-plein → TS trop-plein : si ES_NIV_TP → TS_TP
- `CU-10` *proposition* — Mesure + contact haut → discordance : si ES_NIV + ES_NIV_H → TS_DISCMES
- `CU-11` *proposition* — Contacts bas + haut → incohérence : si ES_NIV_B + ES_NIV_H → TS_INCOH

## DA — Cuve de stockage

*Hydraulique* · options : aucune

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| TM | NIV | Niveau | REAL | m | EA | Par défaut |  |
| TS | TB | Niveau très bas | BOOL |  |  | Par défaut |  |
| TS | B | Niveau bas | BOOL |  |  | Par défaut |  |
| TS | H | Niveau haut | BOOL |  |  | Par défaut |  |
| TS | TH | Niveau très haut | BOOL |  |  | Par défaut |  |
| TS | DEF | Défaut capteur | BOOL |  |  | Règle | ⚙ |

**Règles**

- `DA-01` *auto* — Mesure analogique → défaut capteur : si TM_NIV → TS_DEF

## EV — Électrovanne

*Hydraulique* · options : Télécommandée, Boutons locaux

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| ES | BP_OUV | Bouton local Ouvrir | EBOOL |  | ET | Option (Boutons locaux) |  |
| ES | BP_FER | Bouton local Fermer | EBOOL |  | ET | Option (Boutons locaux) |  |
| TS | OUV | Ouverte | BOOL |  | ET | Par défaut |  |
| TS | FER | Fermée | BOOL |  | ET | Par défaut |  |
| TS | DEF | Défaut général | BOOL |  | ET | Par défaut |  |
| TS | DISC | Discordance de position | BOOL |  |  | Règle | ⚙ |
| TS | DEFTPS | Temps de manœuvre dépassé | BOOL |  |  | Règle | ⚙ |
| TS | DISPO | Disponible | BOOL |  |  | Par défaut | ⚙ |
| TS | HS | Hors service | BOOL |  |  | Par défaut | ⚙ |
| TS | AUTO | Mode automatique | BOOL |  |  | Par défaut |  |
| TS | MANU | Mode manuel | BOOL |  |  | Par défaut |  |
| TS | LOC | Mode local | BOOL |  | ET | Par défaut |  |
| TC | AUTO | Passage en automatique | BOOL |  |  | Option (Télécommandée) |  |
| TC | MANU | Passage en manuel | BOOL |  |  | Option (Télécommandée) |  |
| TC | OUV | Commande ouverture | BOOL |  | ST | Option (Télécommandée) |  |
| TC | FER | Commande fermeture | BOOL |  | ST | Option (Télécommandée) |  |

**Règles**

- `EV-01` *proposition* — Deux retours de position → discordance : si TS_OUV + TS_FER → TS_DISC
- `EV-02` *proposition* — Ordre d'ouverture + retour ouvert → surveillance de manœuvre : si TC_OUV + TS_OUV → TS_DEFTPS
- `EV-03` *proposition* — Ordre de fermeture + retour fermé → surveillance de manœuvre : si TC_FER + TS_FER → TS_DEFTPS

## FQ — Compteur d’achat d’eau en gros

*Hydraulique* · options : Calcul dans la source, Seuils d’alarme

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| TM | DEB | Débit instantané | REAL | m³/h | EA | Par défaut |  |
| CP | IDX | Index cumulé | DINT | m³ |  | Par défaut |  |
| TS | DEF | Défaut capteur | BOOL |  |  | Par défaut |  |
| TS | HS | Hors service | BOOL |  |  | Par défaut | ⚙ |
| TM | VOLJ | Volume du jour | REAL | m³ |  | Option (Calcul dans la source) |  |
| TM | DEBN | Débit de nuit | REAL | m³/h |  | Option (Calcul dans la source) |  |
| TS | B | Débit bas | BOOL |  |  | Option (Seuils d’alarme) |  |
| TS | H | Débit haut | BOOL |  |  | Option (Seuils d’alarme) |  |

## FV — Vanne de régulation

*Hydraulique* · options : Télécommandée

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| ES | POS | Position (Recopie de position (0–100 %)) | INT |  | EA | Par défaut |  |
| ES | DEF | Défaut général (Défaut actionneur) | EBOOL |  | ET | Par défaut |  |
| ES | FDC_FER | Fin de course fermée | EBOOL |  | ET | Par défaut |  |
| ES | FDC_OUV | Fin de course ouverte | EBOOL |  | ET | Par défaut |  |
| ES | LOC | Sélecteur en local (Mode local) | EBOOL |  | ET | Par défaut |  |
| ES | CONS_POS | Consigne de position (0–100 %) | INT |  | SA | Option (Télécommandée) |  |
| TM | POS | Position mesurée | REAL | % | ← ES_POS | Règle |  |
| TS | DEF | Défaut actionneur | BOOL |  | ← ES_DEF | Règle |  |
| TS | FER | Fermée | BOOL |  | ← ES_FDC_FER | Règle |  |
| TS | OUV | Ouverte | BOOL |  | ← ES_FDC_OUV | Règle |  |
| TS | LOC | Sélecteur en local (Mode local) | BOOL |  | ← ES_LOC | Règle |  |
| TR | POS | Consigne de position | REAL | % | ← ES_CONS_POS | Règle |  |
| RTR | POS | Retour de consigne de position | REAL | % |  | Règle |  |
| TS | DEF_CAPT | Défaut capteur de position | BOOL |  |  | Règle | ⚙ |

**Règles**

- `FV-01` *auto* — Position → TM position mesurée : si ES_POS → TM_POS
- `FV-02` *auto* — Défaut général → TS défaut actionneur : si ES_DEF → TS_DEF
- `FV-03` *auto* — Fin de course fermé → TS fermée : si ES_FDC_FER → TS_FER
- `FV-04` *auto* — Fin de course ouvert → TS ouverte : si ES_FDC_OUV → TS_OUV
- `FV-05` *auto* — Sélecteur en local → TS sélecteur en local (Mode local) : si ES_LOC → TS_LOC
- `FV-06` *auto* — Consigne de position → TR consigne de position : si ES_CONS_POS → TR_POS
- `FV-07` *proposition* — Entrée analogique ES_POS → défaut capteur (optionnel) : si ES_POS → TS_DEF_CAPT

## HV — Vanne manuelle

*Hydraulique* · options : aucune

Vanne à manœuvre manuelle, avec ou sans fins de course.

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| ES | FDC_OUV | Fin de course ouverte | EBOOL |  | ET | Par défaut |  |
| ES | FDC_FER | Fin de course fermée | EBOOL |  | ET | Par défaut |  |
| TS | OUV | Ouverte | BOOL |  | ← ES_FDC_OUV | Règle |  |
| TS | FER | Fermée | BOOL |  | ← ES_FDC_FER | Règle |  |
| TS | DISC | Discordance de position | BOOL |  |  | Règle | ⚙ |
| TS | INT | Position intermédiaire | BOOL |  |  | Règle | ⚙ |

**Règles**

- `HV-01` *auto* — Fin de course ouverte → TS ouverte : si ES_FDC_OUV → TS_OUV
- `HV-02` *auto* — Fin de course fermée → TS fermée : si ES_FDC_FER → TS_FER
- `HV-03` *proposition* — Deux fins de course → discordance et position intermédiaire : si ES_FDC_OUV + ES_FDC_FER → TS_DISC, TS_INT

## MV — Vanne motorisée

*Hydraulique* · options : Télécommandée, Modulante, Complément, Boutons locaux, Arrêt dédié câblé, Défauts de manœuvre détaillés, Variables internes

Fins de course, commandes, recopie de position. Retirer une fin de course absente : les informations qui en dépendent disparaissent ou restent à proposer.

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| ES | FDC_OUV | Fin de course ouverte | EBOOL |  | ET | Par défaut |  |
| ES | FDC_FER | Fin de course fermée | EBOOL |  | ET | Par défaut |  |
| ES | DEF | Contact de défaut actionneur | EBOOL |  | ET | Par défaut |  |
| ES | LOC | Sélecteur local / distance | EBOOL |  | ET | Par défaut |  |
| ES | OUV | Commande d'ouverture | EBOOL |  | ST | Option (Télécommandée) |  |
| ES | FER | Commande de fermeture | EBOOL |  | ST | Option (Télécommandée) |  |
| ES | POS | Recopie de position | INT |  | EA | Option (Modulante) |  |
| ES | CONS_POS | Consigne de position | INT |  | SA | Option (Modulante) |  |
| ES | BP_OUV | Bouton local ouvrir | EBOOL |  | ET | Option (Boutons locaux) |  |
| ES | BP_FER | Bouton local fermer | EBOOL |  | ET | Option (Boutons locaux) |  |
| ES | BP_AR | Bouton local arrêt | EBOOL |  | ET | Option (Boutons locaux) |  |
| ES | ARR | Commande d'arrêt | EBOOL |  | ST | Option (Arrêt dédié câblé) |  |
| TS | OUV | Ouverte | BOOL |  | ← ES_FDC_OUV | Règle |  |
| TS | FER | Fermée | BOOL |  | ← ES_FDC_FER | Règle |  |
| TS | DEF | Défaut actionneur | BOOL |  | ← ES_DEF | Règle |  |
| TS | LOC | Mode local | BOOL |  | ← ES_LOC | Règle |  |
| TS | DISC | Discordance de position | BOOL |  |  | Règle | ⚙ |
| TS | INT | Position intermédiaire | BOOL |  |  | Règle | ⚙ |
| TS | MNV | En manœuvre | BOOL |  |  | Règle | ⚙ |
| TS | DEFTPS | Temps de manœuvre dépassé | BOOL |  |  | Règle | ⚙ |
| TS | DEFMNV | Défaut de manœuvre (commande sans effet) *(court : Défaut de manœuvre)* | BOOL |  |  | Règle | ⚙ |
| TS | DOV | Défaut d'ouverture | BOOL |  |  | Option (Défauts de manœuvre détaillés) |  |
| TS | DFE | Défaut de fermeture | BOOL |  |  | Option (Défauts de manœuvre détaillés) |  |
| TM | TPS | Temps de manœuvre | INT | s |  | Règle | ⚙ |
| TS | DEFCPL | Défaut couple | BOOL |  |  | Option (Complément) | ⚙ |
| TS | DISPO | Disponible | BOOL |  |  | Par défaut | ⚙ |
| TS | HS | Hors service | BOOL |  |  | Par défaut | ⚙ |
| TS | AUTO | Mode automatique | BOOL |  |  | Par défaut | ⚙ |
| TS | MANU | Mode manuel | BOOL |  |  | Par défaut | ⚙ |
| TC | OUV | Commande ouverture | BOOL |  | ← ES_OUV | Règle |  |
| TC | FER | Commande fermeture | BOOL |  | ← ES_FER | Règle |  |
| TC | AR | Commande arrêt | BOOL |  |  | Option (Télécommandée) | ⚙ |
| TC | AUTO | Passage en automatique | BOOL |  |  | Option (Télécommandée) | ⚙ |
| TC | MANU | Passage en manuel | BOOL |  |  | Option (Télécommandée) | ⚙ |
| TM | POS | Position mesurée | REAL | % | ← ES_POS | Règle | ⚙ |
| TR | POS | Consigne de position | REAL | % | ← ES_CONS_POS | Règle |  |
| RTR | POS | Retour de consigne de position | REAL | % |  | Règle |  |
| BI | OUV | Ouverte | BOOL |  |  | Option (Variables internes) |  |
| BI | FER | Fermée | BOOL |  |  | Option (Variables internes) |  |
| BI | DOV | Défaut d'ouverture | BOOL |  |  | Option (Variables internes) |  |
| BI | DFE | Défaut de fermeture | BOOL |  |  | Option (Variables internes) |  |
| BI | DEF | Défaut actionneur | BOOL |  |  | Option (Variables internes) |  |
| BI | DIS | Disponible | BOOL |  |  | Option (Variables internes) |  |
| BI | DSC | Discordance de position | BOOL |  |  | Option (Variables internes) |  |

**Règles**

- `MV-01` *auto* — Fin de course ouverte → TS ouverte : si ES_FDC_OUV → TS_OUV
- `MV-02` *auto* — Fin de course fermée → TS fermée : si ES_FDC_FER → TS_FER
- `MV-03` *auto* — Contact de défaut → TS défaut : si ES_DEF → TS_DEF
- `MV-04` *auto* — Sélecteur local → TS mode local : si ES_LOC → TS_LOC
- `MV-05` *proposition* — Deux fins de course → discordance et position intermédiaire : si ES_FDC_OUV + ES_FDC_FER → TS_DISC, TS_INT
- `MV-06` *proposition* — Commande d'ouverture + retour ouvert → surveillance de manœuvre : si ES_OUV + ES_FDC_OUV → TS_MNV, TS_DEFTPS, TS_DEFMNV, TM_TPS
- `MV-07` *proposition* — Commande de fermeture + retour fermé → surveillance de manœuvre : si ES_FER + ES_FDC_FER → TS_MNV, TS_DEFTPS, TS_DEFMNV, TM_TPS
- `MV-08` *auto* — Sortie de commande ouverture → TC ouverture : si ES_OUV → TC_OUV
- `MV-09` *auto* — Sortie de commande fermeture → TC fermeture : si ES_FER → TC_FER
- `MV-10` *auto* — Recopie de position → TM position : si ES_POS → TM_POS
- `MV-11` *auto* — Consigne analogique → TR position : si ES_CONS_POS → TR_POS

## PD — Pompe doseuse

*Hydraulique* · options : Télécommandée, Taux réglable, Boutons locaux, Bac de réactif

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| ES | BP_MA | Bouton local Marche | EBOOL |  | ET | Option (Boutons locaux) |  |
| ES | BP_AR | Bouton local Arrêt | EBOOL |  | ET | Option (Boutons locaux) |  |
| ES | NIV_B | Niveau bas du bac de réactif | EBOOL |  | ET | Option (Bac de réactif) |  |
| ES | NIV_TB | Niveau très bas du bac (arrêt dosage) | EBOOL |  | ET | Option (Bac de réactif) |  |
| TS | MA | En marche | BOOL |  | ET | Par défaut |  |
| TS | DEF | Défaut général | BOOL |  | ET | Par défaut |  |
| TS | DISPO | Disponible | BOOL |  |  | Par défaut | ⚙ |
| TS | HS | Hors service | BOOL |  |  | Par défaut | ⚙ |
| TS | AUTO | Mode automatique | BOOL |  |  | Par défaut |  |
| TS | MANU | Mode manuel | BOOL |  |  | Par défaut |  |
| TS | LOC | Mode local | BOOL |  | ET | Par défaut |  |
| TC | AUTO | Passage en automatique | BOOL |  |  | Option (Télécommandée) |  |
| TC | MANU | Passage en manuel | BOOL |  |  | Option (Télécommandée) |  |
| TM | TAU | Taux de sortie | REAL | % | EA | Par défaut |  |
| TR | TAU | Consigne de taux | REAL | % | SA | Option (Taux réglable) |  |
| RTR | TAU | Retour de consigne de taux | REAL | % |  | Option (Taux réglable) |  |
| TC | MA | Commande marche | BOOL |  | ST | Option (Télécommandée) |  |
| TC | AR | Commande arrêt | BOOL |  | ST | Option (Télécommandée) |  |
| TS | NIV_B | Niveau bas bac de réactif | BOOL |  | ← ES_NIV_B | Règle |  |
| TS | NIV_TB | Niveau très bas bac de réactif | BOOL |  | ← ES_NIV_TB | Règle |  |

**Règles**

- `PD-01` *auto* — Niveau bas → TS niveau bas bac de réactif : si ES_NIV_B → TS_NIV_B
- `PD-02` *auto* — Niveau très bas → TS niveau très bas bac de réactif : si ES_NIV_TB → TS_NIV_TB

## PE — Pompe d’épuisement

*Hydraulique* · options : aucune

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| TS | MA | En marche | BOOL |  | ET | Par défaut |  |
| TS | DEF | Défaut général | BOOL |  | ET | Par défaut |  |
| TS | DISPO | Disponible | BOOL |  |  | Par défaut | ⚙ |
| TS | HS | Hors service | BOOL |  |  | Par défaut | ⚙ |

## PM — Pompe

*Hydraulique* · options : Télécommandée, Variateur, Complément, Boutons locaux, Démarreur progressif, Pompe immergée, Réarmement à distance

Démarrage direct par défaut ; option Variateur pour une pompe à vitesse variable.

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| ES | MA | Retour de marche (contacteur) | EBOOL |  | ET | Par défaut |  |
| ES | DEF_TH | Relais thermique / protection moteur | EBOOL |  | ET | Par défaut |  |
| ES | LOC | Sélecteur local / distance | EBOOL |  | ET | Par défaut |  |
| ES | CMD_MA | Commande de marche | EBOOL |  | ST | Option (Télécommandée) |  |
| ES | CMD_AR | Commande d'arrêt | EBOOL |  | ST | Option (Télécommandée) |  |
| ES | INT | Mesure d'intensité | INT |  | EA | Option (Complément) |  |
| ES | DEF_VAR | Défaut variateur | EBOOL |  | ET | Option (Variateur) |  |
| ES | FRQ | Retour de fréquence variateur | INT |  | EA | Option (Variateur) |  |
| ES | CONS_FRQ | Consigne de fréquence variateur | INT |  | SA | Option (Variateur) |  |
| ES | BP_MA | Bouton local marche | EBOOL |  | ET | Option (Boutons locaux) |  |
| ES | BP_AR | Bouton local arrêt | EBOOL |  | ET | Option (Boutons locaux) |  |
| ES | DEF_DEM | Défaut démarreur progressif | EBOOL |  | ET | Option (Démarreur progressif) |  |
| ES | DEF_HUM | Humidité moteur (sonde d'étanchéité) | EBOOL |  | ET | Option (Pompe immergée) |  |
| ES | DEF_PTC | Température moteur (sondes PTC) | EBOOL |  | ET | Option (Pompe immergée) |  |
| ES | CMD_ACQ | Réarmement des défauts | EBOOL |  | ST | Option (Réarmement à distance) |  |
| TS | MA | En marche | BOOL |  | ← ES_MA | Règle |  |
| TS | DEFTH | Défaut thermique | BOOL |  | ← ES_DEF_TH | Règle |  |
| TS | LOC | Mode local | BOOL |  | ← ES_LOC | Règle |  |
| TS | DEFVAR | Défaut variateur | BOOL |  | ← ES_DEF_VAR | Règle |  |
| TS | DEF | Défaut général | BOOL |  |  | Par défaut | ⚙ |
| TS | DISC | Discordance de marche | BOOL |  |  | Règle | ⚙ |
| TS | DEFDEM | Défaut démarrage | BOOL |  |  | Règle | ⚙ |
| TS | DISPO | Disponible | BOOL |  |  | Par défaut | ⚙ |
| TS | HS | Hors service | BOOL |  |  | Par défaut | ⚙ |
| TS | AUTO | Mode automatique | BOOL |  |  | Par défaut | ⚙ |
| TS | MANU | Mode manuel | BOOL |  |  | Par défaut | ⚙ |
| TS | DEFINT | Intensité anormale | BOOL |  |  | Règle | ⚙ |
| TC | MA | Commande marche | BOOL |  | ← ES_CMD_MA | Règle |  |
| TC | AR | Commande arrêt | BOOL |  | ← ES_CMD_AR | Règle |  |
| TC | AUTO | Passage en automatique | BOOL |  |  | Option (Télécommandée) | ⚙ |
| TC | MANU | Passage en manuel | BOOL |  |  | Option (Télécommandée) | ⚙ |
| CP | HF | Heures de fonctionnement | DINT | h |  | Règle | ⚙ |
| CP | NDEM | Nombre de démarrages | DINT |  |  | Règle | ⚙ |
| TM | INT | Intensité moteur | REAL | A | ← ES_INT | Règle | ⚙ |
| TM | FRQ | Fréquence moteur | REAL | Hz | ← ES_FRQ | Règle | ⚙ |
| TR | FRQ | Consigne de fréquence | REAL | Hz | ← ES_CONS_FRQ | Règle |  |
| RTR | FRQ | Retour de consigne de fréquence | REAL | Hz |  | Règle |  |
| TS | DEF_DEM | Défaut démarreur progressif | BOOL |  | ← ES_DEF_DEM | Règle |  |
| TS | DEF_HUM | Défaut humidité moteur | BOOL |  | ← ES_DEF_HUM | Règle |  |
| TS | DEF_PTC | Défaut sondes PTC moteur | BOOL |  | ← ES_DEF_PTC | Règle |  |
| TC | ACQ | Réarmement des défauts | BOOL |  | ← ES_CMD_ACQ | Règle |  |

**Règles**

- `PM-01` *auto* — Retour de marche → TS en marche : si ES_MA → TS_MA
- `PM-02` *auto* — Relais thermique → TS défaut thermique : si ES_DEF_TH → TS_DEFTH
- `PM-03` *auto* — Sélecteur local → TS mode local : si ES_LOC → TS_LOC
- `PM-04` *auto* — Défaut variateur → TS défaut variateur : si ES_DEF_VAR → TS_DEFVAR
- `PM-05` *auto* — Retour de marche → compteurs : si ES_MA → CP_HF, CP_NDEM
- `PM-06` *proposition* — Commande + retour de marche → discordance et défaut démarrage : si ES_CMD_MA + ES_MA → TS_DISC, TS_DEFDEM
- `PM-07` *auto* — Sortie de marche → TC marche : si ES_CMD_MA → TC_MA
- `PM-08` *auto* — Sortie d'arrêt → TC arrêt : si ES_CMD_AR → TC_AR
- `PM-09` *auto* — Mesure d'intensité → TM intensité : si ES_INT → TM_INT
- `PM-10` *proposition* — Intensité + marche → intensité anormale : si ES_INT + ES_MA → TS_DEFINT
- `PM-11` *auto* — Retour de fréquence → TM fréquence : si ES_FRQ → TM_FRQ
- `PM-12` *auto* — Consigne de fréquence → TR fréquence : si ES_CONS_FRQ → TR_FRQ
- `PM-13` *auto* — Défaut démarreur progressif → TS défaut démarreur progressif : si ES_DEF_DEM → TS_DEF_DEM
- `PM-14` *auto* — Défaut humidité moteur → TS défaut humidité moteur : si ES_DEF_HUM → TS_DEF_HUM
- `PM-15` *auto* — Défaut sondes PTC moteur → TS défaut sondes PTC moteur : si ES_DEF_PTC → TS_DEF_PTC
- `PM-16` *auto* — Commande réarmement → TC réarmement des défauts : si ES_CMD_ACQ → TC_ACQ

## RP — Régulateur / réducteur de pression

*Hydraulique* · options : Pression amont, Pression aval

Détendeur ou régulateur de pression ; mesures amont / aval si instrumenté.

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| TM | PRE_AM | Pression amont | REAL | bar | EA | Option (Pression amont) |  |
| TM | PRE_AV | Pression aval | REAL | bar | EA | Option (Pression aval) |  |
| TS | DEF | Défaut régulation | BOOL |  |  | Par défaut | ⚙ |

## RT — Rétention

*Hydraulique* · options : aucune

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| TS | FUITE | Fuite rétention | BOOL |  | ET | Par défaut |  |
| TS | HS | Hors service | BOOL |  |  | Par défaut | ⚙ |

## SP — Groupe de surpression

*Hydraulique* · options : Télécommandée

Ensemble de pompes et régulation de pression livré en skid ; informations transmises par le coffret.

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| TS | MA | En marche | BOOL |  | ET | Par défaut |  |
| TS | DEF | Défaut général | BOOL |  | ET | Par défaut |  |
| TS | MQ_EAU | Manque d'eau | BOOL |  | ET | Par défaut |  |
| TS | DISPO | Disponible | BOOL |  |  | Par défaut | ⚙ |
| TM | PRE | Pression de refoulement | REAL | bar | EA | Par défaut |  |
| TC | MA | Commande marche | BOOL |  | ST | Option (Télécommandée) |  |
| TC | AR | Commande arrêt | BOOL |  | ST | Option (Télécommandée) |  |

## SV — Vanne de trop-plein

*Hydraulique* · options : Télécommandée, Complément, Boutons locaux

Mêmes informations que la vanne motorisée.

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| ES | BP_OUV | Bouton local Ouvrir | EBOOL |  | ET | Option (Boutons locaux) |  |
| ES | BP_FER | Bouton local Fermer | EBOOL |  | ET | Option (Boutons locaux) |  |
| ES | BP_AR | Bouton local Arrêt | EBOOL |  | ET | Option (Boutons locaux) |  |
| TS | OUV | Ouverte | BOOL |  | ET | Par défaut |  |
| TS | FER | Fermée | BOOL |  | ET | Par défaut |  |
| TS | MNV | En manœuvre | BOOL |  |  | Règle | ⚙ |
| TS | DEF | Défaut général | BOOL |  |  | Par défaut |  |
| TS | DISC | Discordance de position | BOOL |  |  | Règle | ⚙ |
| TS | DEFTPS | Temps de manœuvre dépassé | BOOL |  |  | Règle | ⚙ |
| TS | DEF_CPL | Défaut couple | BOOL |  | ET | Option (Complément) |  |
| TS | DISPO | Disponible | BOOL |  |  | Par défaut | ⚙ |
| TS | HS | Hors service | BOOL |  |  | Par défaut | ⚙ |
| TS | AUTO | Mode automatique | BOOL |  |  | Par défaut |  |
| TS | MANU | Mode manuel | BOOL |  |  | Par défaut |  |
| TS | LOC | Mode local | BOOL |  | ET | Par défaut |  |
| TC | AUTO | Passage en automatique | BOOL |  |  | Option (Télécommandée) |  |
| TC | MANU | Passage en manuel | BOOL |  |  | Option (Télécommandée) |  |
| TM | TPS | Temps de manœuvre | INT | s |  | Option (Complément) |  |
| TC | OUV | Commande ouverture | BOOL |  | ST | Option (Télécommandée) |  |
| TC | FER | Commande fermeture | BOOL |  | ST | Option (Télécommandée) |  |
| TC | AR | Commande arrêt | BOOL |  | ST | Option (Télécommandée) |  |

**Règles**

- `SV-01` *proposition* — Deux retours de position → discordance : si TS_OUV + TS_FER → TS_DISC
- `SV-02` *proposition* — Ordre d'ouverture + retour ouvert → surveillance de manœuvre : si TC_OUV + TS_OUV → TS_DEFTPS, TS_MNV
- `SV-03` *proposition* — Ordre de fermeture + retour fermé → surveillance de manœuvre : si TC_FER + TS_FER → TS_DEFTPS, TS_MNV

## XV — Vanne de sécurité

*Hydraulique* · options : Télécommandée, Complément, Boutons locaux

Mêmes informations que la vanne motorisée ; autres informations à définir.

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| ES | BP_OUV | Bouton local Ouvrir | EBOOL |  | ET | Option (Boutons locaux) |  |
| ES | BP_FER | Bouton local Fermer | EBOOL |  | ET | Option (Boutons locaux) |  |
| ES | BP_AR | Bouton local Arrêt | EBOOL |  | ET | Option (Boutons locaux) |  |
| TS | OUV | Ouverte | BOOL |  | ET | Par défaut |  |
| TS | FER | Fermée | BOOL |  | ET | Par défaut |  |
| TS | MNV | En manœuvre | BOOL |  |  | Règle | ⚙ |
| TS | DEF | Défaut général | BOOL |  |  | Par défaut |  |
| TS | DISC | Discordance de position | BOOL |  |  | Règle | ⚙ |
| TS | DEFTPS | Temps de manœuvre dépassé | BOOL |  |  | Règle | ⚙ |
| TS | DEF_CPL | Défaut couple | BOOL |  | ET | Option (Complément) |  |
| TS | DISPO | Disponible | BOOL |  |  | Par défaut | ⚙ |
| TS | HS | Hors service | BOOL |  |  | Par défaut | ⚙ |
| TS | AUTO | Mode automatique | BOOL |  |  | Par défaut |  |
| TS | MANU | Mode manuel | BOOL |  |  | Par défaut |  |
| TS | LOC | Mode local | BOOL |  | ET | Par défaut |  |
| TC | AUTO | Passage en automatique | BOOL |  |  | Option (Télécommandée) |  |
| TC | MANU | Passage en manuel | BOOL |  |  | Option (Télécommandée) |  |
| TM | TPS | Temps de manœuvre | INT | s |  | Option (Complément) |  |
| TC | OUV | Commande ouverture | BOOL |  | ST | Option (Télécommandée) |  |
| TC | FER | Commande fermeture | BOOL |  | ST | Option (Télécommandée) |  |
| TC | AR | Commande arrêt | BOOL |  | ST | Option (Télécommandée) |  |

**Règles**

- `XV-01` *proposition* — Deux retours de position → discordance : si TS_OUV + TS_FER → TS_DISC
- `XV-02` *proposition* — Ordre d'ouverture + retour ouvert → surveillance de manœuvre : si TC_OUV + TS_OUV → TS_DEFTPS, TS_MNV
- `XV-03` *proposition* — Ordre de fermeture + retour fermé → surveillance de manœuvre : si TC_FER + TS_FER → TS_DEFTPS, TS_MNV

## AT — Analyseur de qualité

*Instrumentation* · options : Seuils réglables

Chlore, ozone, pH, conductivité, turbidité, CO2… : préciser la grandeur et l'unité dans le libellé de l'équipement (un seul code pour la fonction « analyseur »).

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| ES | VAL | Mesure de valeur (4-20 mA) | INT |  | EA | Par défaut |  |
| TM | VAL | Valeur mesurée | REAL |  | ← ES_VAL | Règle | ⚙ |
| TS | DEF | Défaut capteur | BOOL |  |  | Règle | ⚙ |
| TS | HS | Hors service | BOOL |  |  | Par défaut | ⚙ |
| TS | B | Seuil bas | BOOL |  |  | Par défaut | ⚙ |
| TS | H | Seuil haut | BOOL |  |  | Par défaut | ⚙ |
| TR | SH | Consigne de seuil haut | REAL |  |  | Option (Seuils réglables) |  |
| RTR | SH | Retour de consigne de seuil haut | REAL |  |  | Règle |  |
| TR | SB | Consigne de seuil bas | REAL |  |  | Option (Seuils réglables) |  |
| RTR | SB | Retour de consigne de seuil bas | REAL |  |  | Règle |  |

**Règles**

- `AT-01` *auto* — Entrée analogique → TM valeur : si ES_VAL → TM_VAL
- `AT-02` *auto* — Entrée analogique → défaut capteur : si ES_VAL → TS_DEF

## FS — Contrôleur de circulation

*Instrumentation* · options : aucune

Contact de présence de débit (débitmètre à seuil, palette).

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| TS | CIRC | Circulation présente | BOOL |  | ET | Par défaut |  |
| TS | DEFCIRC | Défaut de circulation | BOOL |  |  | Par défaut | ⚙ |

## FT — Débitmètre

*Instrumentation* · options : Seuils d’alarme, Seuils réglables, Avec totalisateur, Sortie impulsions câblée, Contact défaut TOR, Sens d’écoulement TOR

Débitmètre : capteur de mesure non commandé. Les E/S câblées possibles sont la mesure analogique, le défaut TOR, les impulsions de volume et le sens TOR (selon référence). Aucun ordre physique ST prévu. Échelles et poids d’impulsion à paramétrer dans chaque ouvrage.

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| ES | DEB | Mesure de débit (4-20 mA) | INT |  | EA | Par défaut |  |
| ES | IMP | Impulsions de comptage (si sortie câblée disponible) | EBOOL |  | ET | Option (Sortie impulsions câblée) |  |
| ES | DEF | Contact de défaut du débitmètre (si sortie TOR disponible) | EBOOL |  | ET | Option (Contact défaut TOR) |  |
| ES | SENS | Indication du sens d’écoulement (si sortie TOR disponible) | EBOOL |  | ET | Option (Sens d’écoulement TOR) |  |
| TM | DEB | Débit instantané | REAL | m3/h | ← ES_DEB | Règle | ⚙ |
| TS | DEF | Défaut capteur | BOOL |  |  | Règle | ⚙ |
| TS | HS | Hors service | BOOL |  |  | Par défaut | ⚙ |
| TS | B | Débit bas | BOOL |  |  | Option (Seuils d’alarme) | ⚙ |
| TS | H | Débit haut | BOOL |  |  | Option (Seuils d’alarme) | ⚙ |
| TR | SH | Consigne de seuil haut | REAL | m3/h |  | Option (Seuils réglables) |  |
| RTR | SH | Retour de consigne de seuil haut | REAL | m3/h |  | Règle |  |
| TR | SB | Consigne de seuil bas | REAL | m3/h |  | Option (Seuils réglables) |  |
| RTR | SB | Retour de consigne de seuil bas | REAL | m3/h |  | Règle |  |
| CP | VOL | Volume totalisé | DINT | m3 | ← ES_IMP | Règle | ⚙ |
| TS | ABSIMP | Absence d'impulsions | BOOL |  |  | Règle | ⚙ |
| TS | DEF_EXT | Défaut externe du débitmètre | BOOL |  | ← ES_DEF | Règle | ⚙ |
| TS | SENS | Sens d’écoulement | BOOL |  | ← ES_SENS | Règle | ⚙ |

**Règles**

- `FT-01` *auto* — Entrée analogique → TM débit : si ES_DEB → TM_DEB
- `FT-02` *auto* — Entrée analogique → défaut capteur : si ES_DEB → TS_DEF
- `FT-03` *auto* — Impulsions de comptage → CP volume : si ES_IMP → CP_VOL
- `FT-04` *proposition* — Mesure de débit → volume par intégration : si ES_DEB → CP_VOL
- `FT-05` *proposition* — Mesure + impulsions → absence d'impulsions : si ES_DEB + ES_IMP → TS_ABSIMP
- `FT-06` *auto* — Contact défaut câblé → TS défaut externe : si ES_DEF → TS_DEF_EXT
- `FT-07` *auto* — Contact sens câblé → TS sens : si ES_SENS → TS_SENS

## LH — Détecteur de niveau (contact)

*Instrumentation* · options : aucune

Détecteur TOR de niveau (rétention, fuite, bâche).

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| TS | NIV | Niveau atteint | BOOL |  | ET | Par défaut |  |

## LS — Poires de niveau

*Instrumentation* · options : 3 poires, 5 poires

Par défaut : 2 poires.

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| TS | NIV_ARP | Poire arrêt pompes | BOOL |  | ET | Par défaut |  |
| TS | NIV_MAP1 | Poire marche pompe | BOOL |  | ET | Par défaut |  |
| TS | NIV_H | Niveau haut | BOOL |  | ET | Option (3 poires) |  |
| TS | NIV_MAP2 | Poire marche pompe 2 | BOOL |  | ET | Option (5 poires) |  |
| TS | NIV_TH | Niveau très haut | BOOL |  | ET | Option (5 poires) |  |
| TS | NIV_TB | Niveau très bas | BOOL |  | ET | Option (5 poires) |  |

## LT — Capteur de niveau

*Instrumentation* · options : Seuils réglables, Contact de sécurité

Transmetteur de niveau ; seuils calculés par l'automate.

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| ES | NIV | Mesure de niveau (4-20 mA) | INT |  | EA | Par défaut |  |
| ES | NIV_TB | Niveau très bas (contact de sécurité) | EBOOL |  | ET | Option (Contact de sécurité) |  |
| ES | NIV_TH | Niveau très haut (contact de sécurité) | EBOOL |  | ET | Option (Contact de sécurité) |  |
| TM | NIV | Niveau mesuré | REAL | m | ← ES_NIV | Règle | ⚙ |
| TS | DEF | Défaut capteur | BOOL |  |  | Règle | ⚙ |
| TS | HS | Hors service | BOOL |  |  | Par défaut | ⚙ |
| TS | TB | Niveau très bas | BOOL |  |  | Par défaut | ⚙ |
| TS | B | Niveau bas | BOOL |  |  | Par défaut | ⚙ |
| TS | H | Niveau haut | BOOL |  |  | Par défaut | ⚙ |
| TS | TH | Niveau très haut | BOOL |  |  | Par défaut | ⚙ |
| TR | SH | Consigne de seuil haut | REAL | m |  | Option (Seuils réglables) |  |
| RTR | SH | Retour de consigne de seuil haut | REAL | m |  | Règle |  |
| TR | SB | Consigne de seuil bas | REAL | m |  | Option (Seuils réglables) |  |
| RTR | SB | Retour de consigne de seuil bas | REAL | m |  | Règle |  |
| TS | NIV_TB | Niveau très bas (contact) | BOOL |  | ← ES_NIV_TB | Règle |  |
| TS | NIV_TH | Niveau très haut (contact) | BOOL |  | ← ES_NIV_TH | Règle |  |

**Règles**

- `LT-01` *auto* — Entrée analogique → TM niveau : si ES_NIV → TM_NIV
- `LT-02` *auto* — Entrée analogique → défaut capteur : si ES_NIV → TS_DEF
- `LT-03` *auto* — Niveau très bas → TS niveau très bas (contact) : si ES_NIV_TB → TS_NIV_TB
- `LT-04` *auto* — Niveau très haut → TS niveau très haut (contact) : si ES_NIV_TH → TS_NIV_TH

## PS — Pressostat

*Instrumentation* · options : aucune

Contact de seuil de pression.

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| TS | SEUIL | Seuil de pression atteint | BOOL |  | ET | Par défaut |  |

## PT — Capteur de pression

*Instrumentation* · options : Seuils réglables

Transmetteur de pression.

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| ES | PRE | Mesure de pression (4-20 mA) | INT |  | EA | Par défaut |  |
| TM | PRE | Pression mesurée | REAL | bar | ← ES_PRE | Règle | ⚙ |
| TS | DEF | Défaut capteur | BOOL |  |  | Règle | ⚙ |
| TS | HS | Hors service | BOOL |  |  | Par défaut | ⚙ |
| TS | B | Pression basse | BOOL |  |  | Par défaut | ⚙ |
| TS | H | Pression haute | BOOL |  |  | Par défaut | ⚙ |
| TR | SH | Consigne de seuil haut | REAL | bar |  | Option (Seuils réglables) |  |
| RTR | SH | Retour de consigne de seuil haut | REAL | bar |  | Règle |  |
| TR | SB | Consigne de seuil bas | REAL | bar |  | Option (Seuils réglables) |  |
| RTR | SB | Retour de consigne de seuil bas | REAL | bar |  | Règle |  |

**Règles**

- `PT-01` *auto* — Entrée analogique → TM pression : si ES_PRE → TM_PRE
- `PT-02` *auto* — Entrée analogique → défaut capteur : si ES_PRE → TS_DEF

## TT — Capteur de température

*Instrumentation* · options : Seuils d’alarme, Seuils réglables

Sonde de température (armoire, local, process).

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| ES | TMP | Mesure de température (4-20 mA) | INT |  | EA | Par défaut |  |
| TM | TMP | Température mesurée | REAL | °C | ← ES_TMP | Règle | ⚙ |
| TS | DEF | Défaut capteur | BOOL |  |  | Règle | ⚙ |
| TS | HS | Hors service | BOOL |  |  | Par défaut | ⚙ |
| TS | B | Température basse | BOOL |  |  | Option (Seuils d’alarme) | ⚙ |
| TS | H | Température haute | BOOL |  |  | Option (Seuils d’alarme) | ⚙ |
| TR | SH | Consigne de seuil haut | REAL | °C |  | Option (Seuils réglables) |  |
| RTR | SH | Retour de consigne de seuil haut | REAL | °C |  | Règle |  |
| TR | SB | Consigne de seuil bas | REAL | °C |  | Option (Seuils réglables) |  |
| RTR | SB | Retour de consigne de seuil bas | REAL | °C |  | Règle |  |

**Règles**

- `TT-01` *auto* — Entrée analogique → TM température : si ES_TMP → TM_TMP
- `TT-02` *auto* — Entrée analogique → défaut capteur : si ES_TMP → TS_DEF

## AL — Alimentation 24 V CC

*Électricité et automatisme* · options : Redondante

Alimentation de commande, avec contact de défaut.

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| ES | DEF_SEC | Défaut alimentation secours | EBOOL |  | ET | Option (Redondante) |  |
| TS | DEF | Défaut alimentation | BOOL |  | ET | Par défaut |  |
| TS | DEF_SEC | Défaut alimentation secours | BOOL |  | ← ES_DEF_SEC | Règle |  |

**Règles**

- `AL-01` *auto* — Défaut alimentation de secours → TS défaut alimentation secours : si ES_DEF_SEC → TS_DEF_SEC

## AR — Armoire électrique

*Électricité et automatisme* · options : Ventilation, Parafoudre, Porte ouverte

Défauts communs de l'armoire.

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| ES | PORTE | Porte ouverte (Porte d'armoire ouverte) | EBOOL |  | ET | Option (Porte ouverte) |  |
| TS | MQ_U | Manque tension réseau | BOOL |  | ET | Par défaut |  |
| TS | MQ_24V | Manque 24 V commande | BOOL |  | ET | Par défaut |  |
| TS | DEF_ISOL | Défaut d'isolement | BOOL |  | ET | Par défaut |  |
| TS | DEF_PARAF | Défaut parafoudre | BOOL |  | ET | Option (Parafoudre) |  |
| TS | DEF_VENT | Défaut ventilation | BOOL |  | ET | Option (Ventilation) |  |
| TM | TMP | Température armoire | REAL | °C | EA | Option (Ventilation) |  |
| TS | PORTE | Porte d'armoire ouverte | BOOL |  | ← ES_PORTE | Règle |  |

**Règles**

- `AR-01` *auto* — Porte ouverte → TS porte d'armoire ouverte : si ES_PORTE → TS_PORTE

## AU — Automate programmable

*Électricité et automatisme* · options : Redondance

Diagnostic de l'automate.

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| TS | DEFCPU | Défaut automate | BOOL |  |  | Par défaut | ⚙ |
| TS | DEFES | Défaut de module d'E/S | BOOL |  |  | Par défaut | ⚙ |
| TS | PILE | Défaut pile | BOOL |  |  | Par défaut | ⚙ |
| TM | MDV | Mot de vie | INT |  |  | Par défaut | ⚙ |
| TS | REDOK | Redondance opérationnelle | BOOL |  |  | Option (Redondance) | ⚙ |

## DJ — Disjoncteur

*Électricité et automatisme* · options : aucune

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| TS | FER | Fermé | BOOL |  | ET | Par défaut |  |
| TS | DECL | Disjoncteur déclenché | BOOL |  | ET | Par défaut |  |
| TS | DISPO | Disponible | BOOL |  |  | Par défaut | ⚙ |
| TS | HS | Hors service | BOOL |  |  | Par défaut | ⚙ |

## EL — Électricité

*Électricité et automatisme* · options : aucune

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| TS | DEF_ALIM | Défaut alimentation | BOOL |  | ET | Par défaut |  |

## GE — Groupe électrogène

*Électricité et automatisme* · options : Télécommandé

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| TS | MA | En marche | BOOL |  | ET | Par défaut |  |
| TS | DEF | Défaut groupe électrogène | BOOL |  | ET | Par défaut |  |
| TS | DISPO | Disponible | BOOL |  |  | Par défaut | ⚙ |
| TS | HS | Hors service | BOOL |  |  | Par défaut | ⚙ |
| TS | AUTO | Mode automatique | BOOL |  |  | Par défaut |  |
| TS | MANU | Mode manuel | BOOL |  |  | Par défaut |  |
| TS | LOC | Mode local | BOOL |  | ET | Par défaut |  |
| TC | AUTO | Passage en automatique | BOOL |  |  | Option (Télécommandé) |  |
| TC | MANU | Passage en manuel | BOOL |  |  | Option (Télécommandé) |  |
| TC | MA | Commande marche | BOOL |  | ST | Option (Télécommandé) |  |
| TC | AR | Commande arrêt | BOOL |  | ST | Option (Télécommandé) |  |

## IS — Interrupteur-sectionneur

*Électricité et automatisme* · options : aucune

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| TS | FER | Fermé | BOOL |  | ET | Par défaut |  |
| TS | DECL | Déclenché | BOOL |  | ET | Par défaut |  |
| TS | HS | Hors service | BOOL |  |  | Par défaut | ⚙ |

## IV — Inverseur de source

*Électricité et automatisme* · options : aucune

Code provisoire : IN est utilisé deux fois dans le standard (inondation et inverseur). À valider.

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| TS | POS_RES | Position réseau | BOOL |  | ET | Par défaut |  |
| TS | POS_SEC | Position secours | BOOL |  | ET | Par défaut |  |
| TS | DISC | Discordance inverseur | BOOL |  |  | Règle | ⚙ |
| TS | DISPO | Disponible | BOOL |  |  | Par défaut | ⚙ |
| TS | HS | Hors service | BOOL |  |  | Par défaut | ⚙ |

**Règles**

- `IV-01` *proposition* — Deux positions de l'inverseur → discordance : si TS_POS_RES + TS_POS_SEC → TS_DISC

## KM — Contacteur / départ moteur

*Électricité et automatisme* · options : Télécommandé

Départ moteur hors pompe (agitateur, ventilateur…).

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| TS | MA | En marche | BOOL |  | ET | Par défaut |  |
| TS | DEF | Défaut départ (thermique) | BOOL |  | ET | Par défaut |  |
| TC | MA | Commande marche | BOOL |  | ST | Option (Télécommandé) |  |
| TC | AR | Commande arrêt | BOOL |  | ST | Option (Télécommandé) |  |
| CP | HF | Heures de fonctionnement | DINT | h |  | Par défaut | ⚙ |

## LI — Liaison de communication

*Électricité et automatisme* · options : aucune

Liaison vers un équipement communicant (skid, télétransmetteur, variateur).

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| TS | DEFCOM | Défaut de communication | BOOL |  |  | Par défaut | ⚙ |

## OD — Onduleur

*Électricité et automatisme* · options : Complément

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| TS | SUR_BAT | Onduleur sur batterie | BOOL |  | ET | Par défaut |  |
| TS | DEF | Défaut onduleur | BOOL |  | ET | Par défaut |  |
| TS | DISPO | Disponible | BOOL |  |  | Par défaut | ⚙ |
| TS | HS | Hors service | BOOL |  |  | Par défaut | ⚙ |
| TM | AUTON | Autonomie | REAL | min |  | Option (Complément) |  |

## TR — Transformateur

*Électricité et automatisme* · options : aucune

Même code que la famille TR (téléréglage) : la position dans le nom les distingue.

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| TS | PRES_U | Sous tension | BOOL |  | ET | Par défaut |  |
| TS | DEF_TMP | Défaut température | BOOL |  | ET | Par défaut |  |
| TS | DISPO | Disponible | BOOL |  |  | Par défaut | ⚙ |
| TS | HS | Hors service | BOOL |  |  | Par défaut | ⚙ |

## VV — Variateur de vitesse

*Électricité et automatisme* · options : Retour de fréquence, Mesure d'intensité, Commandé en câblé

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| ES | FRQ | Fréquence (Fréquence de sortie) | INT |  | EA | Option (Retour de fréquence) |  |
| ES | INT | Intensité (Courant moteur) | INT |  | EA | Option (Mesure d'intensité) |  |
| ES | DEF | Défaut général (Défaut variateur) | EBOOL |  | ET | Par défaut |  |
| ES | DISPO | Disponible / prêt (Variateur prêt) | EBOOL |  | ET | Par défaut |  |
| ES | MA | En marche (Variateur en marche) | EBOOL |  | ET | Par défaut |  |
| ES | CONS_FRQ | Consigne de vitesse | INT |  | SA | Option (Commandé en câblé) |  |
| ES | CMD_ACQ | Commande réarmement (Réarmement défaut) | EBOOL |  | ST | Option (Commandé en câblé) |  |
| ES | CMD_MA | Commande marche (Commande de marche) | EBOOL |  | ST | Option (Commandé en câblé) |  |
| TM | FRQ | Fréquence (Fréquence de sortie) | REAL | Hz | ← ES_FRQ | Règle |  |
| TM | INT | Intensité (Courant moteur) | REAL | A | ← ES_INT | Règle |  |
| TS | DEF | Défaut variateur | BOOL |  | ← ES_DEF | Règle |  |
| TS | DISPO | Variateur prêt | BOOL |  | ← ES_DISPO | Règle |  |
| TS | MA | En marche (Variateur en marche) | BOOL |  | ← ES_MA | Règle |  |
| TR | FRQ | Consigne de fréquence | REAL | Hz | ← ES_CONS_FRQ | Règle |  |
| RTR | FRQ | Retour de consigne de fréquence | REAL | Hz |  | Règle |  |
| TC | ACQ | Réarmement défaut | BOOL |  | ← ES_CMD_ACQ | Règle |  |
| TC | MA | Commande marche | BOOL |  | ← ES_CMD_MA | Règle |  |
| TS | DEF_CAPT_FRQ | Défaut capteur de fréquence | BOOL |  |  | Règle | ⚙ |
| TS | DEF_CAPT_INT | Défaut capteur d'intensité | BOOL |  |  | Règle | ⚙ |

**Règles**

- `VV-01` *auto* — Fréquence → TM fréquence (Fréquence de sortie) : si ES_FRQ → TM_FRQ
- `VV-02` *auto* — Intensité → TM intensité (Courant moteur) : si ES_INT → TM_INT
- `VV-03` *auto* — Défaut général → TS défaut variateur : si ES_DEF → TS_DEF
- `VV-04` *auto* — Disponible / prêt → TS variateur prêt : si ES_DISPO → TS_DISPO
- `VV-05` *auto* — En marche → TS en marche (Variateur en marche) : si ES_MA → TS_MA
- `VV-06` *auto* — Consigne de fréquence → TR consigne de fréquence : si ES_CONS_FRQ → TR_FRQ
- `VV-07` *auto* — Commande réarmement → TC réarmement défaut : si ES_CMD_ACQ → TC_ACQ
- `VV-08` *auto* — Commande marche → TC commande marche : si ES_CMD_MA → TC_MA
- `VV-09` *proposition* — Entrée analogique ES_FRQ → défaut capteur (optionnel) : si ES_FRQ → TS_DEF_CAPT_FRQ
- `VV-10` *proposition* — Entrée analogique ES_INT → défaut capteur (optionnel) : si ES_INT → TS_DEF_CAPT_INT

## CH — Chauffage

*Bâtiment et sécurité* · options : aucune

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| TS | MA | En marche | BOOL |  | ET | Par défaut |  |
| TS | DEF | Défaut général | BOOL |  | ET | Par défaut |  |
| TS | DISPO | Disponible | BOOL |  |  | Par défaut | ⚙ |
| TS | HS | Hors service | BOOL |  |  | Par défaut | ⚙ |

## CM — Climatisation

*Bâtiment et sécurité* · options : aucune

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| TS | MA | En marche | BOOL |  | ET | Par défaut |  |
| TS | DEF | Défaut général | BOOL |  | ET | Par défaut |  |
| TS | DISPO | Disponible | BOOL |  |  | Par défaut | ⚙ |
| TS | HS | Hors service | BOOL |  |  | Par défaut | ⚙ |

## DE — Déshumidificateur

*Bâtiment et sécurité* · options : aucune

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| TS | MA | En marche | BOOL |  | ET | Par défaut |  |
| TS | DEF | Défaut général | BOOL |  | ET | Par défaut |  |
| TS | DISPO | Disponible | BOOL |  |  | Par défaut | ⚙ |
| TS | HS | Hors service | BOOL |  |  | Par défaut | ⚙ |

## EX — Extracteur d’air

*Bâtiment et sécurité* · options : Disponibilité câblée

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| ES | DISPO | Disponible | BOOL |  | ET | Option (Disponibilité câblée) |  |
| TS | MA | En marche | BOOL |  | ET | Par défaut |  |
| TS | DEF | Défaut général | BOOL |  | ET | Par défaut |  |
| TS | DISPO | Disponible | BOOL |  | ← ES_DISPO | Par défaut | ⚙ |
| TS | HS | Hors service | BOOL |  |  | Par défaut | ⚙ |

## GA — Gestion d’accès

*Bâtiment et sécurité* · options : aucune

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| TS | INTR | Intrusion | BOOL |  | ET | Par défaut |  |
| TS | PORTE | Porte ouverte | BOOL |  | ET | Par défaut |  |

## IC — Incendie

*Bâtiment et sécurité* · options : Détection incendie

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| TS | INCEN | Détection incendie | BOOL |  | ET | Option (Détection incendie) |  |

## IN — Inondation

*Bâtiment et sécurité* · options : aucune

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| TS | INOND | Inondation | BOOL |  | ET | Par défaut |  |

## VE — Ventilateur d’air

*Bâtiment et sécurité* · options : Deux vitesses

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| TS | MA | En marche | BOOL |  | ET | Par défaut |  |
| TS | MA_PV | Marche petite vitesse | BOOL |  | ET | Option (Deux vitesses) |  |
| TS | MA_GV | Marche grande vitesse | BOOL |  | ET | Option (Deux vitesses) |  |
| TS | DEF | Défaut général | BOOL |  | ET | Par défaut |  |
| TS | DISPO | Disponible | BOOL |  |  | Par défaut | ⚙ |
| TS | HS | Hors service | BOOL |  |  | Par défaut | ⚙ |

## XT — Détecteur TOR (contact)

*Bâtiment et sécurité* · options : aucune

Contact de détection générique (intrusion, porte, fuite).

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| TS | DET | Détection | BOOL |  | ET | Par défaut |  |

## AB — Ballon anti-bélier

*Hydraulique* · options : Compresseur, Contacts de niveau

Type ajouté par la décision A1 du 23/11/2026 (bibliothèque V1) : à valider.

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| ES | PRE | Pression (Pression du ballon) | INT |  | EA | Par défaut |  |
| ES | DEF_COMP | Défaut compresseur | EBOOL |  | ET | Option (Compresseur) |  |
| ES | MA_COMP | Compresseur en marche | EBOOL |  | ET | Option (Compresseur) |  |
| ES | NIV_B | Niveau bas (Niveau d'eau bas) | EBOOL |  | ET | Option (Contacts de niveau) |  |
| ES | NIV_H | Niveau haut (Niveau d'eau haut) | EBOOL |  | ET | Option (Contacts de niveau) |  |
| TM | PRE | Pression (Pression du ballon) | REAL | bar | ← ES_PRE | Règle |  |
| TS | DEF_COMP | Défaut compresseur | BOOL |  | ← ES_DEF_COMP | Règle |  |
| TS | MA_COMP | Compresseur en marche | BOOL |  | ← ES_MA_COMP | Règle |  |
| TS | NIV_B | Niveau bas (Niveau d'eau bas) | BOOL |  | ← ES_NIV_B | Règle |  |
| TS | NIV_H | Niveau haut (Niveau d'eau haut) | BOOL |  | ← ES_NIV_H | Règle |  |
| TS | DEF | Défaut capteur | BOOL |  |  | Règle | ⚙ |

**Règles**

- `AB-01` *auto* — Pression → TM pression (Pression du ballon) : si ES_PRE → TM_PRE
- `AB-02` *auto* — Défaut compresseur → TS défaut compresseur : si ES_DEF_COMP → TS_DEF_COMP
- `AB-03` *auto* — Compresseur en marche → TS compresseur en marche : si ES_MA_COMP → TS_MA_COMP
- `AB-04` *auto* — Niveau bas → TS niveau bas (Niveau d'eau bas) : si ES_NIV_B → TS_NIV_B
- `AB-05` *auto* — Niveau haut → TS niveau haut (Niveau d'eau haut) : si ES_NIV_H → TS_NIV_H
- `AB-06` *auto* — Entrée analogique → défaut capteur : si ES_PRE → TS_DEF

## CE — Compteur d’énergie électrique

*Électricité et automatisme* · options : aucune

Type ajouté par la décision A1 du 23/11/2026 (bibliothèque V1) : à valider.

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| ES | IMP | Impulsions d'énergie active (kWh) | EBOOL |  | ET | Par défaut |  |
| CP | ENER | Énergie active | DINT | kWh | ← ES_IMP | Règle |  |

**Règles**

- `CE-01` *auto* — Impulsions de comptage → CP énergie active : si ES_IMP → CP_ENER

## CG — Chloration gazeuse

*Traitement* · options : Inverseur

Type ajouté par la décision A1 du 23/11/2026 (bibliothèque V1) : à valider.

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| ES | DEF | Défaut général (Défaut chloromètre) | EBOOL |  | ET | Par défaut |  |
| ES | FUITE | Détection de fuite de chlore | EBOOL |  | ET | Obligatoire |  |
| ES | INV | Inverseur sur bouteille de réserve | EBOOL |  | ET | Option (Inverseur) |  |
| ES | VIDE | Bouteille en service vide | EBOOL |  | ET | Par défaut |  |
| TS | DEF | Défaut chloromètre | BOOL |  | ← ES_DEF | Règle |  |
| TS | FUITE | Fuite de chlore | BOOL |  | ← ES_FUITE | Règle |  |
| TS | INV | Inversion sur réserve | BOOL |  | ← ES_INV | Règle |  |
| TS | VIDE | Bouteille en service vide | BOOL |  | ← ES_VIDE | Règle |  |

**Règles**

- `CG-01` *auto* — Défaut général → TS défaut chloromètre : si ES_DEF → TS_DEF
- `CG-02` *auto* — Fuite détectée → TS fuite de chlore : si ES_FUITE → TS_FUITE
- `CG-03` *auto* — Inversion sur réserve → TS inversion sur réserve : si ES_INV → TS_INV
- `CG-04` *auto* — Réservoir en service vide → TS bouteille en service vide : si ES_VIDE → TS_VIDE

## DG — Détecteur de gaz

*Bâtiment et sécurité* · options : Mesure de concentration

Type ajouté par la décision A1 du 23/11/2026 (bibliothèque V1) : à valider.

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| ES | VAL | Concentration mesurée | INT |  | EA | Option (Mesure de concentration) |  |
| ES | DEF | Défaut général (Défaut détecteur) | EBOOL |  | ET | Par défaut |  |
| ES | SEUIL_1 | Seuil 1 atteint | EBOOL |  | ET | Par défaut |  |
| ES | SEUIL_2 | Seuil 2 atteint | EBOOL |  | ET | Par défaut |  |
| TM | VAL | Concentration mesurée | REAL | à choisir (ppm, % LIE, % vol ou autre) | ← ES_VAL | Règle |  |
| TS | DEF | Défaut détecteur | BOOL |  | ← ES_DEF | Règle |  |
| TS | SEUIL_1 | Seuil 1 atteint | BOOL |  | ← ES_SEUIL_1 | Règle |  |
| TS | SEUIL_2 | Seuil 2 atteint | BOOL |  | ← ES_SEUIL_2 | Règle |  |
| TS | DEF_CAPT | Défaut capteur de concentration | BOOL |  |  | Règle | ⚙ |

**Règles**

- `DG-01` *auto* — Valeur de l'analyseur / détecteur → TM concentration mesurée : si ES_VAL → TM_VAL
- `DG-02` *auto* — Défaut général → TS défaut détecteur : si ES_DEF → TS_DEF
- `DG-03` *auto* — Seuil 1 atteint → TS seuil 1 atteint : si ES_SEUIL_1 → TS_SEUIL_1
- `DG-04` *auto* — Seuil 2 atteint → TS seuil 2 atteint : si ES_SEUIL_2 → TS_SEUIL_2
- `DG-05` *proposition* — Entrée analogique ES_VAL → défaut capteur (optionnel) : si ES_VAL → TS_DEF_CAPT

## FI — Filtre

*Traitement* · options : Pression différentielle, Lavage automatique

Type ajouté par la décision A1 du 23/11/2026 (bibliothèque V1) : à valider.

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| ES | PRE_DIF | Pression différentielle | INT |  | EA | Option (Pression différentielle) |  |
| ES | COLMAT | Colmatage (Filtre colmaté) | EBOOL |  | ET | Par défaut |  |
| ES | LAVAGE | Lavage en cours | EBOOL |  | ET | Option (Lavage automatique) |  |
| TM | PRE_DIF | Pression différentielle | REAL | bar (bar, mbar, Pa, kPa ou autre) | ← ES_PRE_DIF | Règle |  |
| TS | COLMAT | Colmatage (Filtre colmaté) | BOOL |  | ← ES_COLMAT | Règle |  |
| TS | LAVAGE | Lavage en cours | BOOL |  | ← ES_LAVAGE | Règle |  |
| TS | DEF | Défaut capteur | BOOL |  |  | Règle | ⚙ |

**Règles**

- `FI-01` *auto* — Pression différentielle → TM pression différentielle : si ES_PRE_DIF → TM_PRE_DIF
- `FI-02` *auto* — Colmatage → TS colmatage (Filtre colmaté) : si ES_COLMAT → TS_COLMAT
- `FI-03` *auto* — Lavage en cours → TS lavage en cours : si ES_LAVAGE → TS_LAVAGE
- `FI-04` *auto* — Entrée analogique → défaut capteur : si ES_PRE_DIF → TS_DEF

## UV — Réacteur ultraviolet

*Traitement* · options : Télécommandé

Type ajouté par la décision A1 du 23/11/2026 (bibliothèque V1) : à valider.

| Famille | Code | Information | Type | Unité | E/S | Présence | ⚙ |
|---|---|---|---|---|---|---|---|
| ES | INT_UV | Intensité UV (Intensité UV mesurée) | INT |  | EA | Par défaut |  |
| ES | DEF | Défaut général (Défaut réacteur) | EBOOL |  | ET | Par défaut |  |
| ES | DEF_LAMP | Défaut lampe | EBOOL |  | ET | Par défaut |  |
| ES | MA | En marche (Réacteur en marche) | EBOOL |  | ET | Par défaut |  |
| ES | CMD_MA | Commande marche (Commande de marche) | EBOOL |  | ST | Option (Télécommandé) |  |
| TM | INT_UV | Intensité UV mesurée | REAL | W/m² (W/m², mW/cm², % ou autre) | ← ES_INT_UV | Règle |  |
| TS | DEF | Défaut réacteur | BOOL |  | ← ES_DEF | Règle |  |
| TS | DEF_LAMP | Défaut lampe | BOOL |  | ← ES_DEF_LAMP | Règle |  |
| TS | MA | En marche (Réacteur en marche) | BOOL |  | ← ES_MA | Règle |  |
| TC | MA | Commande marche | BOOL |  | ← ES_CMD_MA | Règle |  |
| TS | DEF_CAPT | Défaut capteur UV | BOOL |  |  | Règle | ⚙ |

**Règles**

- `UV-01` *auto* — Intensité UV → TM intensité UV mesurée : si ES_INT_UV → TM_INT_UV
- `UV-02` *auto* — Défaut général → TS défaut réacteur : si ES_DEF → TS_DEF
- `UV-03` *auto* — Défaut lampe → TS défaut lampe : si ES_DEF_LAMP → TS_DEF_LAMP
- `UV-04` *auto* — En marche → TS en marche (Réacteur en marche) : si ES_MA → TS_MA
- `UV-05` *auto* — Commande marche → TC commande marche : si ES_CMD_MA → TC_MA
- `UV-06` *auto* — Entrée analogique → défaut capteur : si ES_INT_UV → TS_DEF_CAPT

## Règles communes à tous les types

- `GEN-01` *auto* — Téléréglage → retour de téléréglage : 
