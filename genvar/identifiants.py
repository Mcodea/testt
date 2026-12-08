"""Règles d'un identifiant de variable d'automate (lot O4, 08/12/2026 ; docs/AUDIT_OUVERTURE.md § 9).

Décision de l'utilisateur : tout ce qui est interdit dans un identifiant de variable est interdit dans les noms
qu'OGIAS fabrique, d'après les règles de la norme IEC 61131-3 et de Control Expert (Schneider Electric). Règles
retenues (la plus stricte des deux sources quand elles diffèrent) :

1. caractères : lettres ASCII (A à Z, a à z), chiffres (0 à 9) et tiret bas « _ » seulement. Interdits : tiret « - »
   (Control Expert le refuse : c'est l'opérateur de soustraction), point « . » (accès à un champ de structure),
   espace, lettre accentuée (admise par Control Expert seulement avec l'option « jeu de caractères étendu », non
   supposée), tout autre signe ;
2. premier caractère : une lettre (IEC 61131-3 admet aussi « _ » en tête, et Control Expert un chiffre avec l'option
   « chiffres en tête » ; aucune des deux n'est supposée) ;
3. pas de « __ » (deux tirets bas de suite, interdits par IEC 61131-3 et par Control Expert sans l'option
   « tirets bas multiples ») ni de « _ » final (IEC 61131-3) ;
4. pas de mot réservé du langage (liste MOTS_RESERVES ci-dessous), comparé sans tenir compte de la casse ;
5. longueur : 32 caractères au plus (limite d'un nom de variable dans Control Expert) ;
6. unicité sans tenir compte de la casse (IEC 61131-3 : « les identifiants ne sont pas sensibles à la casse » ;
   Control Expert refuse deux variables qui ne diffèrent que par la casse) : `cle`.

Sources (consultées pour établir la liste ; aucune n'est reproduite) :
- IEC 61131-3 éd. 2 (2003) § 2.1.2 « Identificateurs », § 2.1.3 et annexe C « Mots-clés » ; éd. 3 (2013) § 6.1.2,
  § 6.1.3 et annexe « Mots-clés réservés » (mots-clés textuels, types de données élémentaires et génériques,
  opérateurs du langage IL, qualificatifs d'action SFC, noms des fonctions et blocs fonctions standard) ;
- EcoStruxure Control Expert, « Langages de programmation et structure, manuel de référence », annexe « Mots-clés
  réservés » et chapitre « Syntaxe des identificateurs » (types propres à Control Expert : EBOOL, ANY_* ;
  opérateurs IL conditionnels : JMPC, RETC, CALC…).
La liste est volontairement PRUDENTE (plus large que le strict minimum) : un nom égal à l'un de ces mots est refusé
par au moins un des deux logiciels, ou se heurte au nom d'une fonction ou d'un bloc standard. Elle ne s'applique qu'à
un NOM COMPLET : un préfixe ou un code qui ENTRE dans un nom (ex. ST, ET) n'est pas un nom à lui seul.
"""
from __future__ import annotations

import re

LONGUEUR_MAX = 32                                   # nom de variable Control Expert
RE_CARACTERES = re.compile(r"[A-Za-z0-9_]+")        # classes explicites : ASCII seulement (jamais \w)
RE_FRAGMENT = re.compile(r"[A-Za-z0-9]+")           # code, préfixe ou segment qui entre dans un nom

# Mots réservés (voir les sources ci-dessus), en majuscules.
_MOTS_CLES = """
ACTION END_ACTION ARRAY OF AT CASE ELSE END_CASE CONFIGURATION END_CONFIGURATION CONSTANT EN ENO EXIT FALSE TRUE
F_EDGE R_EDGE FOR TO BY DO END_FOR FUNCTION END_FUNCTION FUNCTION_BLOCK END_FUNCTION_BLOCK IF THEN ELSIF END_IF
INITIAL_STEP STEP END_STEP NOT MOD AND OR XOR PROGRAM WITH END_PROGRAM READ_ONLY READ_WRITE REPEAT UNTIL END_REPEAT
RESOURCE ON END_RESOURCE RETAIN NON_RETAIN RETURN STRUCT END_STRUCT TASK TRANSITION FROM END_TRANSITION TYPE
END_TYPE VAR END_VAR VAR_INPUT VAR_OUTPUT VAR_IN_OUT VAR_TEMP VAR_EXTERNAL VAR_ACCESS VAR_CONFIG VAR_GLOBAL WHILE
END_WHILE CLASS END_CLASS INTERFACE END_INTERFACE METHOD END_METHOD NAMESPACE END_NAMESPACE USING EXTENDS IMPLEMENTS
PUBLIC PRIVATE PROTECTED INTERNAL FINAL ABSTRACT OVERRIDE THIS SUPER REF REF_TO NULL CONTINUE OVERLAP PROPERTY
END_PROPERTY
"""
_TYPES = """
BOOL EBOOL SINT INT DINT LINT USINT UINT UDINT ULINT REAL LREAL TIME LTIME DATE LDATE TIME_OF_DAY TOD LTOD
DATE_AND_TIME DT LDT STRING WSTRING CHAR WCHAR BYTE WORD DWORD LWORD ANY ANY_DERIVED ANY_ELEMENTARY ANY_MAGNITUDE
ANY_NUM ANY_REAL ANY_INT ANY_UNSIGNED ANY_SIGNED ANY_DURATION ANY_BIT ANY_CHARS ANY_STRING ANY_CHAR ANY_DATE
ANY_ARRAY
"""
_OPERATEURS_IL_ET_SFC = """
LD LDN ST STN S R S1 R1 ANDN ORN XORN ADD SUB MUL DIV GT GE EQ NE LE LT JMP JMPC JMPCN CAL CALC CALCN RET RETC
RETCN N P P0 P1 D DS L SD SL
"""
_FONCTIONS_STANDARD = """
ABS SQRT LN LOG EXP SIN COS TAN ASIN ACOS ATAN EXPT MOVE SHL SHR ROL ROR SEL MAX MIN LIMIT MUX TRUNC LEN LEFT RIGHT
MID CONCAT INSERT DELETE REPLACE FIND SR RS R_TRIG F_TRIG CTU CTD CTUD TP TON TOF
"""
MOTS_RESERVES = frozenset((_MOTS_CLES + _TYPES + _OPERATEURS_IL_ET_SFC + _FONCTIONS_STANDARD).split())

REGLES = (
    "lettres ASCII, chiffres et « _ » seulement (ni tiret « - », ni point, ni espace, ni accent)",
    "une lettre en tête",
    "ni « __ » ni « _ » final",
    "pas de mot réservé du langage (IEC 61131-3, Control Expert)",
    f"{LONGUEUR_MAX} caractères au plus",
    "unique sans tenir compte de la casse",
)


def cle(nom: str) -> str:
    """Clé d'unicité d'un nom : sans tenir compte de la casse (IEC 61131-3, Control Expert)."""
    return str(nom or "").upper()


def _interdits(nom: str) -> str:
    vus = []
    for c in nom:
        if not RE_CARACTERES.fullmatch(c) and c not in vus:
            vus.append(c)
    noms = {"-": "tiret « - »", ".": "point « . »", " ": "espace"}
    return ", ".join(noms.get(c, f"« {c} »") for c in vus)


def probleme_caracteres(nom: str) -> str:
    """Premier écart du nom aux règles d'écriture (R-NOM-02), en français ; chaîne vide si le nom est permis.
    Les mots réservés relèvent de `mot_reserve` (R-NOM-06), la longueur de R-NOM-01."""
    nom = str(nom or "")
    if not nom:
        return "nom vide"
    if not RE_CARACTERES.fullmatch(nom):
        return f"caractère(s) interdit(s) : {_interdits(nom)} (lettres ASCII, chiffres et « _ » seulement)"
    if not ("A" <= nom[0].upper() <= "Z"):
        return "doit commencer par une lettre"
    if "__" in nom:
        return "« __ » interdit (un seul « _ » de suite)"
    if nom.endswith("_"):
        return "« _ » final interdit"
    return ""


def mot_reserve(nom: str) -> bool:
    return cle(nom) in MOTS_RESERVES


def problemes(nom: str, longueur_max: int = LONGUEUR_MAX) -> list[str]:
    """Tous les écarts d'un nom aux règles d'un identifiant (hors unicité), en français."""
    sortie = []
    p = probleme_caracteres(nom)
    if p:
        sortie.append(p)
    if mot_reserve(nom):
        sortie.append("mot réservé du langage (IEC 61131-3, Control Expert)")
    if len(str(nom or "")) > longueur_max:
        sortie.append(f"{len(str(nom))} caractères, {longueur_max} au plus")
    return sortie


def fragment_permis(valeur: str) -> bool:
    """Vrai pour un code, un préfixe ou un segment qui peut entrer dans un nom : lettres ASCII et chiffres."""
    return bool(RE_FRAGMENT.fullmatch(str(valeur or "")))
