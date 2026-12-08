# Règles de nommage OGIAS

Document généré par `outils/documenter_regles_nommage.py` depuis le code et le référentiel livrés (« 2026-11-11 référentiel V2 (noms physiques, CT consolidé dans FT, règles documentaires, profil VANNE_MV) + A1 (38 renommages approuvés, 39 clés renommées, 48 ajouts) + décisions du 06/12/2026 ») : ne pas modifier à la main. Les exemples sont fictifs (lieu XTST).

## 1. Repères

La charte de nommage est un réglage propre à chaque utilisateur (Outils › Standards d'ingénierie). OGIAS livre seulement une charte d'EXEMPLE (standard « Exemple OGIAS »), à copier et adapter ; ce n'est pas une norme :

- lieu : 4 lettres ou chiffres
- type d'ouvrage : 2 lettres
- numéro d'ouvrage sur 2 chiffre(s)
- code et numéro d'équipement (référentiel métier)
- séparateur : aucun

Exemple : ouvrage **XTSTRV01**, équipement **XTSTRV01PM01** (longueur maximale d'un repère : 32 caractères).

Chaque client compose son propre format (Outils › Standards › « Nouveau standard… » › « Composer le format du repère… ») en choisissant ses segments dans le catalogue ci-dessous, dans l'ordre voulu, avec un séparateur et une longueur exacte par segment ; le repère ne dépasse jamais 32 caractères :

| Segment | Partie | Longueur réglable | Caractères | Valeur |
|---|---|---|---|---|
| Lieu | ouvrage | 1 à 8 | lettres ou chiffres, lettres, chiffres | liste de codes gérée par le client |
| Site / installation | ouvrage | 1 à 8 | lettres ou chiffres, lettres, chiffres | liste de codes gérée par le client, saisie libre contrôlée |
| Unité de process | ouvrage | 1 à 6 | chiffres, lettres ou chiffres, lettres | liste de codes gérée par le client, saisie libre contrôlée |
| Zone / atelier | ouvrage | 1 à 6 | lettres ou chiffres, lettres, chiffres | liste de codes gérée par le client, saisie libre contrôlée |
| Ligne / train / file | ouvrage | 1 à 3 | lettres ou chiffres, lettres, chiffres | saisie libre contrôlée, liste de codes gérée par le client |
| Fonction / procédé | ouvrage | 1 à 6 | lettres, lettres ou chiffres | liste de codes gérée par le client, saisie libre contrôlée |
| Niveau / étage | ouvrage | 1 à 3 | lettres ou chiffres, lettres, chiffres | saisie libre contrôlée, liste de codes gérée par le client |
| Type d'ouvrage | ouvrage | 1 à 8 | lettres, lettres ou chiffres, chiffres | liste de codes gérée par le client |
| Numéro d'ouvrage | ouvrage | 1 à 4 | chiffres | saisie libre contrôlée |
| Année du lot de travaux | ouvrage | 2 à 4 | chiffres | saisie libre contrôlée |
| Texte fixe | ouvrage ou équipement | 1 à 8 | lettres ou chiffres | texte saisi dans la charte |
| Sous-ensemble | équipement | 1 à 4 | lettres ou chiffres | saisie libre contrôlée |
| Famille / fonction d'équipement | équipement | 1 à 4 | lettres, lettres ou chiffres | table famille → types d'équipement (figée dans la charte) |
| Code du type d'équipement | équipement | 2 | lettres ou chiffres | référentiel métier |
| Numéro d'équipement | équipement | 2 à 4 | chiffres | numérotation d'OGIAS |
| Code et numéro d'équipement | équipement | 4 | lettres ou chiffres | référentiel métier |

## 2. Noms de variables

Avec le nommage d'EXEMPLE livré, une variable se nomme **FAMILLE_REPÈRE_CODE** : la famille, le repère court de l'équipement dans l'ouvrage (sans le lieu), puis le code du signal du référentiel. Ce format, ses préfixes et ses longueurs se règlent par standard (brique « Nommage des variables » : gabarits, préfixes par famille et par nature d'E/S, séparateur, casse, longueurs ; voir `docs/AUDIT_OUVERTURE.md` § 6). Gabarits de l'exemple :

- variable d'échange : {famille}{repere}{code}
- entrée / sortie : {point}{repere}{suffixe}
- variable interne : {famille}{repere}{code}
- séparateur : « _ » · casse : conservée
- préfixes de familles : les codes des familles
- préfixes des E/S : ET, ST, EA, SA
- nom : 32 caractères au plus · libellé : 40 caractères au plus

Exemple, pompe XTSTRV01PM01 :

| Famille | Signification | Nom produit |
|---|---|---|
| CP | Télécomptage | `CP_RV01PM01_HF` |
| TS | Télésignalisation | `TS_RV01PM01_MA` |

Avec l'exemple, un nom de variable fait au plus **32 caractères**, n'emploie que des lettres, des chiffres et le tiret bas simple `_`, et est unique dans l'ouvrage. Le libellé de supervision fait au plus 40 caractères. Ces longueurs sont celles du STANDARD ; la limite de chaque logiciel cible est distincte et signalée à l'export : 32 caractères par nom pour Control Expert (export refusé au-delà, noms cités), 40 caractères par libellé pour TOPKAPI (avertissement). Aucun nom n'est tronqué en silence.

OGIAS ne renomme jamais une variable de lui-même : un nom en collision est signalé, pas modifié.

### Règles d'un identifiant de variable (IEC 61131-3, Control Expert)

Quel que soit le standard, un nom de variable produit par OGIAS respecte les règles d'un identifiant (`genvar/identifiants.py`, lot O4) :

- lettres ASCII, chiffres et « _ » seulement (ni tiret « - », ni point, ni espace, ni accent) ;
- une lettre en tête ;
- ni « __ » ni « _ » final ;
- pas de mot réservé du langage (IEC 61131-3, Control Expert) ;
- 32 caractères au plus ;
- unique sans tenir compte de la casse.

Ces règles s'appliquent au gabarit, aux préfixes et au séparateur du nommage (séparateur « - » ou « . » refusé), aux codes qui entrent dans un nom, et aux noms produits (R-NOM-01 à R-NOM-03, R-NOM-06). Un standard dont la charte et le nommage produiraient ensemble un nom refusé (séparateur « - » ou « . » du repère repris par {repere}, repère commençant par un chiffre en tête du nom) est refusé : le repère n'est jamais transformé en silence.

Mots réservés (227, comparés sans tenir compte de la casse ; sources : IEC 61131-3 éd. 2 et 3, mots-clés, types, opérateurs IL, qualificatifs SFC, fonctions et blocs standard ; Control Expert, mots-clés réservés) : `ABS`, `ABSTRACT`, `ACOS`, `ACTION`, `ADD`, `AND`, `ANDN`, `ANY`, `ANY_ARRAY`, `ANY_BIT`, `ANY_CHAR`, `ANY_CHARS`, `ANY_DATE`, `ANY_DERIVED`, `ANY_DURATION`, `ANY_ELEMENTARY`, `ANY_INT`, `ANY_MAGNITUDE`, `ANY_NUM`, `ANY_REAL`, `ANY_SIGNED`, `ANY_STRING`, `ANY_UNSIGNED`, `ARRAY`, `ASIN`, `AT`, `ATAN`, `BOOL`, `BY`, `BYTE`, `CAL`, `CALC`, `CALCN`, `CASE`, `CHAR`, `CLASS`, `CONCAT`, `CONFIGURATION`, `CONSTANT`, `CONTINUE`, `COS`, `CTD`, `CTU`, `CTUD`, `D`, `DATE`, `DATE_AND_TIME`, `DELETE`, `DINT`, `DIV`, `DO`, `DS`, `DT`, `DWORD`, `EBOOL`, `ELSE`, `ELSIF`, `EN`, `END_ACTION`, `END_CASE`, `END_CLASS`, `END_CONFIGURATION`, `END_FOR`, `END_FUNCTION`, `END_FUNCTION_BLOCK`, `END_IF`, `END_INTERFACE`, `END_METHOD`, `END_NAMESPACE`, `END_PROGRAM`, `END_PROPERTY`, `END_REPEAT`, `END_RESOURCE`, `END_STEP`, `END_STRUCT`, `END_TRANSITION`, `END_TYPE`, `END_VAR`, `END_WHILE`, `ENO`, `EQ`, `EXIT`, `EXP`, `EXPT`, `EXTENDS`, `FALSE`, `FINAL`, `FIND`, `FOR`, `FROM`, `FUNCTION`, `FUNCTION_BLOCK`, `F_EDGE`, `F_TRIG`, `GE`, `GT`, `IF`, `IMPLEMENTS`, `INITIAL_STEP`, `INSERT`, `INT`, `INTERFACE`, `INTERNAL`, `JMP`, `JMPC`, `JMPCN`, `L`, `LD`, `LDATE`, `LDN`, `LDT`, `LE`, `LEFT`, `LEN`, `LIMIT`, `LINT`, `LN`, `LOG`, `LREAL`, `LT`, `LTIME`, `LTOD`, `LWORD`, `MAX`, `METHOD`, `MID`, `MIN`, `MOD`, `MOVE`, `MUL`, `MUX`, `N`, `NAMESPACE`, `NE`, `NON_RETAIN`, `NOT`, `NULL`, `OF`, `ON`, `OR`, `ORN`, `OVERLAP`, `OVERRIDE`, `P`, `P0`, `P1`, `PRIVATE`, `PROGRAM`, `PROPERTY`, `PROTECTED`, `PUBLIC`, `R`, `R1`, `READ_ONLY`, `READ_WRITE`, `REAL`, `REF`, `REF_TO`, `REPEAT`, `REPLACE`, `RESOURCE`, `RET`, `RETAIN`, `RETC`, `RETCN`, `RETURN`, `RIGHT`, `ROL`, `ROR`, `RS`, `R_EDGE`, `R_TRIG`, `S`, `S1`, `SD`, `SEL`, `SHL`, `SHR`, `SIN`, `SINT`, `SL`, `SQRT`, `SR`, `ST`, `STEP`, `STN`, `STRING`, `STRUCT`, `SUB`, `SUPER`, `TAN`, `TASK`, `THEN`, `THIS`, `TIME`, `TIME_OF_DAY`, `TO`, `TOD`, `TOF`, `TON`, `TP`, `TRANSITION`, `TRUE`, `TRUNC`, `TYPE`, `UDINT`, `UINT`, `ULINT`, `UNTIL`, `USING`, `USINT`, `VAR`, `VAR_ACCESS`, `VAR_CONFIG`, `VAR_EXTERNAL`, `VAR_GLOBAL`, `VAR_INPUT`, `VAR_IN_OUT`, `VAR_OUTPUT`, `VAR_TEMP`, `WCHAR`, `WHILE`, `WITH`, `WORD`, `WSTRING`, `XOR`, `XORN`.

## 3. Règles de contrôle sur les noms

| Règle | Titre | Gravité | Où corriger |
|---|---|---|---|
| R-OUV-01 | Identification de l'ouvrage incomplète | Erreur | Compléter la fiche de l'ouvrage. |
| R-OUV-02 | Lieu mal formé | Erreur | Saisir 4 caractères (lettres majuscules ou chiffres) dans la fiche de l'ouvrage. |
| R-OUV-03 | Code d'ouvrage mal formé | Erreur | Saisir 2 lettres majuscules dans la fiche de l'ouvrage. |
| R-OUV-04 | Numéro d'ouvrage invalide | Erreur | Saisir un numéro de 01 à 99, ou le laisser vide pour un ouvrage historique. |
| R-OUV-05 | Sous-ensemble mal formé | Erreur | Saisir 2 caractères (lettres majuscules ou chiffres). |
| R-OUV-06 | Sous-ensemble déclaré deux fois | Erreur | Supprimer ou renommer le doublon dans la fiche de l'ouvrage. |
| R-OUV-07 | Repère non conforme à la charte composée | Erreur | Renseigner le segment dans la fiche de l'ouvrage, ou ranger le type d'équipement dans une famille d'une nouvelle charte ; jamais corrigé par OGIAS. |
| R-EQ-06 | Numéro d'équipement mal formé | Erreur | Saisir 2 chiffres (01 à 99). |
| R-EQ-07 | Repère en double | Erreur | Renuméroter l'un des deux équipements. |
| R-NOM-01 | Nom trop long | Erreur | Raccourcir le code du signal ou du repère, ou le gabarit de nommage du standard. |
| R-NOM-02 | Caractères non autorisés dans un nom | Erreur | N'utiliser que lettres, chiffres et _ simple : corriger le code, le préfixe, le segment ou le séparateur du standard qui introduit le caractère (aucun renommage automatique). |
| R-NOM-03 | Nom en double | Erreur | Renommer l'un des signaux ou renuméroter l'équipement. |
| R-NOM-04 | Ouvrages du même programme en collision de noms | Erreur | Mettre le lieu dans les noms ou renuméroter l'un des ouvrages (aucun renommage automatique). |
| R-NOM-05 | Ouvrages sans programme déclaré aux noms identiques | Alerte | Déclarer le nom du programme automate de chaque ouvrage (aucun renommage automatique). |
| R-NOM-06 | Nom égal à un mot réservé du langage | Erreur | Changer le code du signal ou le gabarit de nommage du standard (aucun renommage automatique). |

## 4. Types d'équipement du référentiel

56 types.

**Hydraulique** : `CL` Clapet, `CU` Cuve (réservoir, bâche), `DA` Cuve de stockage, `EV` Électrovanne, `FQ` Compteur d’achat d’eau en gros, `FV` Vanne de régulation, `HV` Vanne manuelle, `MV` Vanne motorisée, `PD` Pompe doseuse, `PE` Pompe d’épuisement, `PM` Pompe, `RP` Régulateur / réducteur de pression, `RT` Rétention, `SP` Groupe de surpression, `SV` Vanne de trop-plein, `XV` Vanne de sécurité, `AB` Ballon anti-bélier

**Instrumentation** : `AT` Analyseur de qualité, `FS` Contrôleur de circulation, `FT` Débitmètre, `LH` Détecteur de niveau (contact), `LS` Poires de niveau, `LT` Capteur de niveau, `PS` Pressostat, `PT` Capteur de pression, `TT` Capteur de température

**Traitement** : `CG` Chloration gazeuse, `FI` Filtre, `UV` Réacteur ultraviolet

**Électricité et automatisme** : `AL` Alimentation 24 V CC, `AR` Armoire électrique, `AU` Automate programmable, `DJ` Disjoncteur, `EL` Électricité, `GE` Groupe électrogène, `IS` Interrupteur-sectionneur, `IV` Inverseur de source, `KM` Contacteur / départ moteur, `LI` Liaison de communication, `OD` Onduleur, `TR` Transformateur, `VV` Variateur de vitesse, `CE` Compteur d’énergie électrique

**Bâtiment et sécurité** : `CH` Chauffage, `CM` Climatisation, `DE` Déshumidificateur, `EX` Extracteur d’air, `GA` Gestion d’accès, `IC` Incendie, `IN` Inondation, `VE` Ventilateur d’air, `XT` Détecteur TOR (contact), `DG` Détecteur de gaz

**Structure** : `AP` Source, `OU` Ouvrage (site), `UF` Unité fonctionnelle
