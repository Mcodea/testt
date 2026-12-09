"""Nommage des variables, réglable par standard (lot O2, 07/12/2026 ; docs/AUDIT_OUVERTURE.md § 6).

Une brique « nommage » du standard décrit comment se forment les noms des variables de l'ouvrage :
- un GABARIT par nature de nom : variable d'échange, entrée / sortie physique, variable interne. Un gabarit est une
  suite d'éléments : des jetons entre accolades ({famille}, {repere}, {code}…) et du texte fixe (lettres et
  chiffres). Le SÉPARATEUR de la brique se place entre deux éléments ; un élément vide (ex. {organe} d'une E/S sans
  organe) est omis, comme un segment vide d'une charte ;
- des PRÉFIXES par famille (TS → DI…) et par nature d'E/S (ET → I…) : une famille absente garde son code ;
- la CASSE du nom (conservée, majuscules, minuscules) ;
- la LONGUEUR MAXIMALE d'un nom et d'un libellé de supervision, fixées PAR LE STANDARD (décision de l'utilisateur :
  « le standard fixe sa longueur, l'export signale »). La limite propre à chaque logiciel cible (32 caractères par
  nom pour Control Expert, 40 pour un libellé TOPKAPI) est une autre notion : genvar/cibles.py ; chaque export
  signale son dépassement, sans jamais tronquer en silence.

NOMMAGE_EXEMPLE est la brique livrée (« Nommage d'exemple OGIAS ») : elle décrit EXACTEMENT le format d'avant
(TS_<repère>_FER, ET_<repère>_FDC_FER…). Un ouvrage sans brique, ou dont la brique a cette structure, garde le
chemin de code d'avant, à l'octet près (de_ouvrage renvoie None), comme la charte d'exemple (charte.de_ouvrage).
Un ouvrage n'est jamais renommé quand le standard évolue : la brique est copiée dans l'ouvrage à sa création.
"""
from __future__ import annotations

import copy
import functools
import re

from . import identifiants
from .catalogue import FAMILLES, FAMILLES_INTERNES

NATURES = {"echange": "variables d'échange", "es": "entrées / sorties physiques", "interne": "variables internes"}
JETONS = {
    "famille": "famille du signal (préfixe du standard), ex. TS",
    "point": "nature de l'E/S (préfixe du standard), ex. ET",
    "repere": "repère de l'équipement dans le nom (avec ou sans le lieu, selon l'ouvrage)",
    "repere_complet": "repère complet de l'équipement",
    "lieu": "code du lieu",
    "ouvrage": "type et numéro de l'ouvrage, ex. RV01",
    "sous_ensemble": "sous-ensemble de l'équipement",
    "equipement": "code et numéro de l'équipement, ex. PM01",
    "code": "code du signal du référentiel, ex. FER",
    "organe": "organe de l'E/S, ex. FDC (vide s'il n'y en a pas)",
    "suffixe": "suffixe de l'E/S : organe et code (ex. FDC_FER), ou suffixe du référentiel",
}
# Lot O5 (09/12/2026) : les segments d'ouvrage du catalogue élargi de la charte (lot O3) sont aussi des champs du
# gabarit. Leur valeur est celle portée par l'ouvrage (`Ouvrage.segments`) ; un segment absent de la charte de
# l'ouvrage serait toujours vide : le standard qui l'emploie est refusé (verifier_avec_charte). Les gabarits existants
# n'emploient aucun de ces champs : leurs noms ne changent pas.
JETONS_SEGMENTS = {
    "site": "site / installation (segment de la charte), ex. USI",
    "unite": "unité de process (segment de la charte), ex. 10",
    "zone": "zone / atelier (segment de la charte), ex. ZA",
    "ligne": "ligne / train / file (segment de la charte), ex. A",
    "fonction": "fonction / procédé (segment de la charte), ex. POM",
    "niveau": "niveau / étage (segment de la charte), ex. R1",
    "annee": "année du lot de travaux (segment de la charte), ex. 26",
}
JETONS.update(JETONS_SEGMENTS)
_COMMUNS = ("famille", "repere", "repere_complet", "lieu", "ouvrage", "sous_ensemble", "equipement", "code",
            *JETONS_SEGMENTS)
JETONS_PERMIS = {
    "echange": _COMMUNS,
    "es": tuple(JETONS),
    "interne": _COMMUNS,
}
JETONS_EQUIPEMENT = ("repere", "repere_complet", "equipement")
CASSES = {"conserver": "conservée", "majuscules": "majuscules", "minuscules": "minuscules"}
SEPARATEURS = {"_": "« _ »", "": "aucun"}       # un nom d'automate n'admet que lettres, chiffres et « _ »
FAMILLES_PREFIXABLES = (*FAMILLES, "ES", *FAMILLES_INTERNES)
POINTS = ("ET", "ST", "EA", "SA")
LONGUEUR_NOM = (8, 32)      # plafond commun à toutes les cibles (décision du 08/12 : 32 caractères au plus)
LONGUEUR_LIBELLE = (10, 60)      # plafond : le texte écrit dans le fichier TOPKAPI est de 60 caractères (décision du 08/12)
RE_TEXTE = re.compile(r"[A-Za-z0-9]{1,12}")
RE_PREFIXE = re.compile(r"[A-Za-z][A-Za-z0-9]{0,7}")
RE_NOM = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")      # conservé ; règles complètes : genvar/identifiants.py (lot O4)

NOMMAGE_EXEMPLE: dict = {
    "modeles": {"echange": "{famille}{repere}{code}", "es": "{point}{repere}{suffixe}",
                "interne": "{famille}{repere}{code}"},
    "prefixes": {"familles": {}, "points": {}},
    "separateur": "_",
    "casse": "conserver",
    "longueur_nom": 32,
    "longueur_libelle": 40,
}
STRUCTURE = tuple(NOMMAGE_EXEMPLE)
IDENT_EXEMPLE = "nommage-exemple"
NOM_EXEMPLE = "Nommage d'exemple OGIAS (FAMILLE_REPÈRE_CODE)"


def brique_exemple() -> dict:
    return {"ident": IDENT_EXEMPLE, "nom": NOM_EXEMPLE, **copy.deepcopy(NOMMAGE_EXEMPLE)}


def est_exemple(b) -> bool:
    """Vrai pour la structure du nommage d'exemple : noms fabriqués par le chemin de code d'avant le lot O2."""
    return {k: (b or {}).get(k) for k in STRUCTURE} == NOMMAGE_EXEMPLE


def de_ouvrage(ouvrage) -> dict | None:
    """Brique de nommage copiée dans l'ouvrage depuis son standard ; None si l'ouvrage n'en a pas (ouvrage antérieur
    au lot O2) ou suit le nommage d'exemple : il garde alors exactement le comportement d'avant."""
    b = ((getattr(ouvrage, "standard", None) or {}).get("briques") or {}).get("nommage")
    if not b or "modeles" not in b or est_exemple(b):
        return None
    return b


# --- Contrôle d'une brique saisie ------------------------------------------------------------------------------

def _erreur(message: str):
    from .session import RegleMetier
    return RegleMetier(message)


@functools.lru_cache(maxsize=256)
def _elements(gabarit: str, nature: str) -> tuple:
    return tuple(analyser(gabarit, nature))


def analyser(gabarit, nature: str) -> list[tuple[str, str]]:
    """Éléments d'un gabarit : [("jeton", nom) | ("texte", valeur)], ou RegleMetier avec un message clair."""
    quoi = f"Gabarit des {NATURES[nature]}"
    texte = str(gabarit or "").strip()
    if not texte:
        raise _erreur(f"{quoi} : gabarit vide.")
    if len(texte) > 120:
        raise _erreur(f"{quoi} : 120 caractères au plus.")
    elements: list[tuple[str, str]] = []
    pos = 0
    for m in re.finditer(r"\{([^{}]*)\}", texte):
        if m.start() > pos:
            elements.append(("texte", texte[pos:m.start()]))
        elements.append(("jeton", m.group(1).strip()))
        pos = m.end()
    if pos < len(texte):
        elements.append(("texte", texte[pos:]))
    permis = JETONS_PERMIS[nature]
    vus: set[str] = set()
    for genre, valeur in elements:
        if genre == "texte":
            if "{" in valeur or "}" in valeur:
                raise _erreur(f"{quoi} : accolade non fermée (« {valeur} »). Un jeton s'écrit entre accolades, "
                              "ex. {code}.")
            if not RE_TEXTE.fullmatch(valeur):
                raise _erreur(f"{quoi} : texte fixe « {valeur} » refusé : 1 à 12 lettres ou chiffres (ni tiret « - », "
                              "ni point, ni espace, ni accent). Le séparateur s'ajoute de lui-même entre deux "
                              "éléments ; ne l'écrivez pas dans le gabarit.")
            continue
        if valeur not in JETONS:
            raise _erreur(f"{quoi} : champ inconnu « {{{valeur}}} ». Champs permis : "
                          + ", ".join(f"{{{j}}}" for j in permis) + ".")
        if valeur not in permis:
            raise _erreur(f"{quoi} : le champ « {{{valeur}}} » ne s'applique qu'aux entrées / sorties physiques.")
        if valeur in vus:
            raise _erreur(f"{quoi} : le champ « {{{valeur}}} » figure deux fois.")
        vus.add(valeur)
    if not vus & set(JETONS_EQUIPEMENT):
        raise _erreur(f"{quoi} : il faut {{repere}}, {{repere_complet}} ou {{equipement}} pour distinguer les "
                      "équipements (sinon deux équipements produiraient le même nom).")
    signal = ("suffixe", "code") if nature == "es" else ("code",)
    if not vus & set(signal):
        raise _erreur(f"{quoi} : il faut " + " ou ".join(f"{{{j}}}" for j in signal)
                      + " pour distinguer les signaux d'un même équipement.")
    return elements


def _prefixes(table, permis, quoi: str, inconnu: str) -> dict:
    if table in (None, ""):
        return {}
    if not isinstance(table, dict):
        raise _erreur(f"Préfixes des {quoi} : table attendue.")
    sortie = {}
    for cle, valeur in table.items():
        cle = str(cle).strip().upper()
        valeur = str(valeur or "").strip()
        if cle not in permis:
            raise _erreur(f"Préfixe d'{inconnu} inconnue « {cle} » ; permises : " + ", ".join(permis) + ".")
        if not valeur or valeur == cle:
            continue                                # vide ou identique : le code lui-même (rien à enregistrer)
        if not RE_PREFIXE.fullmatch(valeur):
            raise _erreur(f"Préfixe de {cle} « {valeur} » : 1 à 8 lettres ou chiffres, commençant par une lettre "
                          "(ni tiret « - », ni point, ni espace, ni accent : il entre dans un nom de variable).")
        sortie[cle] = valeur
    return dict(sorted(sortie.items()))


def _entier(valeur, bornes, quoi: str) -> int:
    try:
        n = int(str(valeur).strip())
    except (TypeError, ValueError):
        raise _erreur(f"{quoi} : nombre entier attendu.") from None
    if not bornes[0] <= n <= bornes[1]:
        raise _erreur(f"{quoi} : de {bornes[0]} à {bornes[1]} caractères.")
    return n


def controler(b) -> dict:
    """Brique de nommage contrôlée et normalisée, ou RegleMetier (message en français). Vérifie les champs des
    gabarits, les préfixes, puis les noms produits pour un ouvrage fictif : longueur fixée par le standard,
    caractères permis et noms en double."""
    if not isinstance(b, dict):
        raise _erreur("Nommage des variables attendu.")
    modeles: dict = b["modeles"] if isinstance(b.get("modeles"), dict) else {}
    inconnues = sorted(set(modeles) - set(NATURES))
    if inconnues:
        raise _erreur(f"Gabarit d'une nature inconnue : {', '.join(inconnues)}.")
    normale_modeles = {}
    for nature in NATURES:
        analyser(modeles.get(nature), nature)
        normale_modeles[nature] = str(modeles.get(nature)).strip()
    prefixes: dict = b["prefixes"] if isinstance(b.get("prefixes"), dict) else {}
    sep = b.get("separateur", "_")
    if sep not in SEPARATEURS:
        # Lot O4 : règles d'un identifiant IEC 61131-3 / Control Expert (genvar/identifiants.py).
        quoi = {"-": "le tiret « - » est interdit dans un nom de variable (Control Expert le refuse : c'est "
                     "l'opérateur de soustraction)",
                ".": "le point « . » est interdit dans un nom de variable (il désigne le champ d'une structure)",
                " ": "l'espace est interdit dans un nom de variable"}.get(str(sep),
                                                                     f"« {sep} » est interdit dans un nom de variable")
        raise _erreur(f"Séparateur refusé : {quoi}. Choisissez « _ » ou aucun séparateur (un nom de variable "
                      "n'admet que lettres, chiffres et « _ », règles IEC 61131-3 et Control Expert).")
    casse = b.get("casse", "conserver")
    if casse not in CASSES:
        raise _erreur("Casse : conservée, majuscules ou minuscules.")
    normale = {
        "modeles": normale_modeles,
        "prefixes": {"familles": _prefixes(prefixes.get("familles"), FAMILLES_PREFIXABLES, "familles",
                                             "une famille"),
                     "points": _prefixes(prefixes.get("points"), POINTS, "natures d'E/S", "une nature d'E/S")},
        "separateur": sep, "casse": casse,
        "longueur_nom": _entier(b.get("longueur_nom", 32), LONGUEUR_NOM, "Longueur maximale d'un nom"),
        "longueur_libelle": _entier(b.get("longueur_libelle", 40), LONGUEUR_LIBELLE,
                                    "Longueur maximale d'un libellé de supervision"),
    }
    probleme = verifier_exemples(normale)
    if probleme:
        raise _erreur(probleme)
    return normale


# --- Fabrication d'un nom --------------------------------------------------------------------------------------

def construire(b: dict, nature: str, valeurs: dict) -> str:
    """Nom selon le gabarit `nature` de la brique `b`, à partir des valeurs des jetons (préfixes non appliqués)."""
    morceaux = []
    for genre, valeur in _elements(str(b["modeles"][nature]), nature):
        if genre == "texte":
            morceaux.append(valeur)
            continue
        v = str(valeurs.get(valeur) or "")
        if valeur == "famille":
            v = b.get("prefixes", {}).get("familles", {}).get(v, v)
        elif valeur == "point":
            v = b.get("prefixes", {}).get("points", {}).get(v, v)
        if v:
            morceaux.append(v)
    nom = b.get("separateur", "_").join(morceaux)
    casse = b.get("casse", "conserver")
    return nom.upper() if casse == "majuscules" else nom.lower() if casse == "minuscules" else nom


def valeurs_equipement(ouvrage, eq) -> dict:
    """Valeurs des jetons communs à tous les noms d'un équipement (lot O5 : segments élargis de l'ouvrage compris)."""
    segments = getattr(ouvrage, "segments", None) or {}
    return {"repere": ouvrage.repere_nom(eq), "repere_complet": ouvrage.repere(eq), "lieu": ouvrage.lieu,
            "ouvrage": f"{ouvrage.code_ouvrage}{ouvrage.numero_ouvrage}", "sous_ensemble": eq.sous_ensemble,
            "equipement": eq.code_court(), **{t: str(segments.get(t, "") or "") for t in JETONS_SEGMENTS}}


def nom_variable(b: dict, ouvrage, eq, famille: str, code: str) -> str:
    """Nom d'une variable d'échange ou interne (selon la famille) selon la brique `b`."""
    from .catalogue import est_interne
    nature = "interne" if est_interne(famille) else "echange"
    return construire(b, nature, {**valeurs_equipement(ouvrage, eq), "famille": famille, "code": code})


def nom_es(b: dict, ouvrage, eq, point: str, signal: dict) -> str:
    """Nom d'une entrée / sortie physique selon la brique `b` (signal du référentiel ou E/S propre)."""
    from .modele import suffixe_physique
    organe = signal.get("organe", "") if point == "ET" else ""
    return construire(b, "es", {**valeurs_equipement(ouvrage, eq), "famille": signal.get("famille", ""),
                                "point": point, "code": signal.get("code", ""), "organe": organe,
                                "suffixe": suffixe_physique(signal)})


# --- Longueurs fixées par le standard ---------------------------------------------------------------------------

def longueur_nom(ouvrage) -> int:
    """Longueur maximale d'un nom fixée par le standard de l'ouvrage (R-NOM-01) ; 32 pour le nommage d'exemple."""
    b = de_ouvrage(ouvrage)
    if b is None:
        from .modele import LONGUEUR_MAX_NOM
        return LONGUEUR_MAX_NOM
    return int(b["longueur_nom"])


def longueur_libelle(ouvrage) -> int | None:
    """Longueur maximale d'un libellé de supervision proposé et contrôlé (R-VAR-10). Nommage d'exemple : comportement
    d'avant, 40 si la supervision est TOPKAPI et aucune limite sinon (genvar/outils.py)."""
    b = de_ouvrage(ouvrage)
    if b is None:
        from .outils import libelle_max
        return libelle_max(ouvrage)
    return int(b["longueur_libelle"])


def longueur_libelle_saisie(ouvrage) -> int:
    """Longueur maximale d'un libellé saisi à la main : 40 pour le nommage d'exemple (comportement d'avant)."""
    b = de_ouvrage(ouvrage)
    if b is None:
        from .modele import LONGUEUR_MAX_LIBELLE
        return LONGUEUR_MAX_LIBELLE
    return int(b["longueur_libelle"])


# --- Aperçu et vérification sur un ouvrage fictif ---------------------------------------------------------------

class _OuvrageFictif:
    """Ouvrage d'aperçu (lieu XTST, réservoir RV01, sous-ensemble 11) : repère XTSTRV0111PM01 / RV0111PM01.
    Lot O5 : valeurs fictives des segments élargis, pour l'aperçu des gabarits qui les emploient (l'unité commence
    par une lettre : une unité en chiffres placée en tête du nom est refusée avec la charte, au standard)."""
    lieu, code_ouvrage, numero_ouvrage = "XTST", "RV", "01"
    segments = {"site": "USI", "unite": "U1", "zone": "ZA", "ligne": "A", "fonction": "POM", "niveau": "R1",
                "annee": "26"}

    def repere(self, eq):
        return f"XTSTRV01{eq.sous_ensemble}{eq.code_court()}"

    def repere_nom(self, eq):
        return f"RV01{eq.sous_ensemble}{eq.code_court()}"


class _EquipementFictif:
    def __init__(self, code):
        self.sous_ensemble, self._code = "11", code
        self.type, self.numero = code[:2], code[2:]          # lot O4 : segments « code » et « numéro » d'une charte

    def code_court(self):
        return self._code


class _OuvrageCharte:
    """Lot O4 : ouvrage d'aperçu dont les repères suivent une charte composée (valeurs d'exemple de la charte)."""
    def __init__(self, c, lieu_dans_le_nom):
        from . import charte
        self._c, self.lieu_dans_le_nom = c, lieu_dans_le_nom
        valeurs = {s["type"]: charte._valeur_exemple(s) for s in c["ouvrage"] if s["type"] != "texte"}
        self.lieu = valeurs.get("lieu", "")
        self.code_ouvrage = valeurs.get("type_ouvrage", "")
        self.numero_ouvrage = valeurs.get("numero_ouvrage", "")
        self.segments = {t: v for t, v in valeurs.items() if t in charte.SEGMENTS_LIBRES}

    def repere(self, eq):
        from . import charte
        return charte.repere(self._c, self, eq)

    def repere_nom(self, eq):
        from . import charte
        return self.repere(eq) if self.lieu_dans_le_nom else charte.repere(self._c, self, eq, avec_lieu=False)


ECHANTILLON: dict[str, list] = {
    "echange": [("TS", "DEF"), ("TM", "DEF"), ("TC", "MA"), ("TR", "CONS"), ("RTR", "CONS"), ("CP", "DEF")],
    "interne": [("BI", "DEF"), ("MI", "DEF")],
    "es": [("ET", {"famille": "TS", "code": "FER", "organe": "FDC", "es": "ET"}),
           ("ET", {"famille": "TS", "code": "DEF", "es": "ET"}), ("ST", {"famille": "TC", "code": "MA", "es": "ST"}),
           ("EA", {"famille": "TM", "code": "DEF", "es": "EA"}), ("SA", {"famille": "TR", "code": "CONS", "es": "SA"})],
}


def exemples(b: dict, o=None) -> list[tuple[str, str, str]]:
    """Noms produits pour deux pompes fictives (PM01, PM02) : [(nature, origine, nom)]."""
    o = o or _OuvrageFictif()
    sortie = []
    for code in ("PM01", "PM02"):
        eq = _EquipementFictif(code)
        for nature in ("echange", "interne"):
            for fam, c in ECHANTILLON[nature]:
                sortie.append((nature, f"{code} {fam} {c}", nom_variable(b, o, eq, fam, c)))
        for point, s in ECHANTILLON["es"]:
            sortie.append(("es", f"{code} {point} {s.get('organe', '')} {s['code']}".replace("  ", " "),
                           nom_es(b, o, eq, point, s)))
    return sortie


def verifier_exemples(b: dict) -> str:
    """Premier problème des noms produits pour l'ouvrage fictif (chaîne vide si aucun) : longueur fixée par le
    standard, caractères permis (R-NOM-02), noms en double (comparés sans tenir compte de la casse, comme Control
    Expert)."""
    vus: dict[str, str] = {}
    for nature, origine, nom in exemples(b):
        if len(nom) > b["longueur_nom"]:
            return (f"Gabarit des {NATURES[nature]} : l'exemple « {nom} » ({origine}) fait {len(nom)} caractères ; "
                    f"le standard en fixe {b['longueur_nom']} au plus. Raccourcissez le gabarit ou les préfixes, ou "
                    "augmentez la longueur maximale d'un nom.")
        probleme = identifiants.probleme_caracteres(nom)
        if probleme:
            return (f"Gabarit des {NATURES[nature]} : l'exemple « {nom} » ({origine}) n'est pas un nom permis : "
                    f"{probleme} (une lettre en tête, puis lettres, chiffres et « _ » simple).")
        if identifiants.mot_reserve(nom):
            return (f"Gabarit des {NATURES[nature]} : l'exemple « {nom} » ({origine}) est un mot réservé du langage "
                    "(IEC 61131-3, Control Expert).")
        cle = identifiants.cle(nom)
        if cle in vus:
            return (f"Le nommage produit des noms en double : « {nom} » pour {vus[cle]} et pour {origine}. "
                    "Gardez {famille} ou {point} dans les gabarits, ou distinguez les préfixes.")
        vus[cle] = origine
    return ""


def verifier_avec_charte(b: dict | None, c: dict | None) -> str:
    """Lot O4 : premier nom de variable non permis que produiraient ENSEMBLE la brique de nommage `b` (None : nommage
    d'exemple) et la charte `c` (None : charte d'exemple) d'un standard, chaîne vide si aucun. Le repère entre dans
    les noms par {repere} / {repere_complet} : un séparateur « - » ou « . » de la charte, ou un repère qui commence
    par un chiffre placé en tête du nom, produit un nom refusé (IEC 61131-3, Control Expert). Le standard est alors
    refusé : OGIAS ne transforme jamais un repère en silence. La longueur relève de R-NOM-01 (signalée, pas refusée)."""
    from . import charte
    b = b if b is not None and "modeles" in b else NOMMAGE_EXEMPLE
    # Lot O5 : un champ de segment élargi ({site}, {unite}…) n'a de valeur que si la charte contient ce segment.
    presents = {s["type"] for s in (c or charte.CHARTE_OGIAS)["ouvrage"]}
    for nature in NATURES:
        for genre, jeton in _elements(str(b["modeles"][nature]), nature):
            if genre == "jeton" and jeton in JETONS_SEGMENTS and jeton not in presents:
                return (f"Standard refusé : le gabarit des {NATURES[nature]} emploie le champ {{{jeton}}}, mais le "
                        f"format du repère n'a pas de segment « {charte.CATALOGUE[jeton]['libelle']} » : ce champ "
                        "serait toujours vide. Ajoutez ce segment au format du repère, ou retirez le champ du gabarit.")
    if c is None or charte.est_ogias(c):
        return ""                                # charte d'exemple : déjà vérifiée par verifier_exemples (XTST…)
    for avec_lieu in (False, True):
        for nature, origine, nom in exemples(b, _OuvrageCharte(c, avec_lieu)):
            probleme = identifiants.probleme_caracteres(nom)
            if not probleme and not identifiants.mot_reserve(nom):
                continue
            sep = c.get("separateur", "")
            if sep in charte.SEPARATEURS_HORS_NOMS and sep in nom:
                conseil = (f"Le séparateur « {sep} » de la charte entre dans les noms par le repère ({{repere}}) : "
                           "choisissez une charte au séparateur « _ » ou sans séparateur, ou un nommage qui ne reprend "
                           "pas le repère (ex. {famille}{ouvrage}{equipement}{code}).")
            else:
                conseil = ("Un segment du repère placé en tête du nom ne commence pas par une lettre : mettez "
                           "{famille} ou {point} en tête du gabarit, ou changez l'ordre ou les caractères des "
                           "segments de la charte.")
            return (f"Standard refusé : la charte et le nommage des variables produiraient le nom « {nom} » "
                    f"({NATURES[nature]}, {origine}), qui n'est pas un nom de variable permis : "
                    f"{probleme or 'mot réservé du langage'} (IEC 61131-3, Control Expert). {conseil} "
                    "Le repère n'est jamais transformé en silence.")
    return ""


# --- Lot O5 : valeur saisie qui se placerait en tête d'un nom -------------------------------------------------------

CHAMPS_SEGMENTS = {"lieu": "lieu", "code_ouvrage": "type_ouvrage", "numero_ouvrage": "numero_ouvrage"}


class _OuvrageSaisi:
    """Ouvrage d'essai pour une valeur saisie : chaque segment d'ouvrage porte une valeur de lettres (« A »), sauf le
    segment essayé, qui porte la valeur saisie. Si un nom produit commence par cette valeur, c'est qu'elle se place
    EN TÊTE du nom, quelles que soient les autres valeurs de l'ouvrage."""
    def __init__(self, c, segment, valeur, lieu_dans_le_nom, reelles=None):
        from . import charte
        self._c, self.lieu_dans_le_nom = c, lieu_dans_le_nom
        valeurs = {"lieu": "AAAA", "type_ouvrage": "AA", "numero_ouvrage": "AA"}
        for s in (c or charte.CHARTE_OGIAS)["ouvrage"]:
            if s["type"] != "texte":
                valeurs[s["type"]] = "A" * int(s.get("longueur") or 1)
        # Valeurs réelles de l'ouvrage (pour un exemple parlant), quand elles sont renseignées.
        valeurs.update({k: str(v) for k, v in (reelles or {}).items() if v and k in valeurs})
        valeurs[segment] = valeur
        self.lieu, self.code_ouvrage = valeurs["lieu"], valeurs["type_ouvrage"]
        self.numero_ouvrage = valeurs["numero_ouvrage"]
        self.segments = {t: v for t, v in valeurs.items() if t in charte.SEGMENTS_LIBRES}

    def repere(self, eq, avec_lieu=True):
        from . import charte
        if self._c is not None:
            return charte.repere(self._c, self, eq, avec_lieu=avec_lieu)
        return f"{self.lieu if avec_lieu else ''}{self.code_ouvrage}{self.numero_ouvrage}{eq.sous_ensemble}{eq.code_court()}"

    def repere_nom(self, eq):
        return self.repere(eq, avec_lieu=self.lieu_dans_le_nom)


def nom_en_tete(b: dict | None, c: dict | None, segment: str, valeur, lieu_dans_le_nom=True, reelles=None) -> str:
    """Lot O5 : nom d'exemple qui commencerait par un chiffre parce que la valeur `valeur` du segment `segment`
    (lieu, type_ouvrage, numero_ouvrage ou segment élargi) se place en tête du nom des variables, selon le nommage
    `b` (None : exemple, {famille} en tête) et la charte `c` (None : exemple) ; chaîne vide sinon."""
    v = str(valeur or "").strip()
    if not v or not v[0].isdigit():
        return ""
    b = b if b is not None and "modeles" in b else NOMMAGE_EXEMPLE
    for _nature, origine, nom in exemples(b, _OuvrageSaisi(c, segment, v, lieu_dans_le_nom)):
        if nom[:1].isdigit() and nom.upper().startswith(v.upper()):
            if reelles:                         # même nom avec les autres valeurs réelles de l'ouvrage (exemple)
                o = _OuvrageSaisi(c, segment, v, lieu_dans_le_nom, reelles)
                nom = next((n for _x, og, n in exemples(b, o) if og == origine), nom)
            return nom
    return ""


def refus_en_tete(b: dict | None, c: dict | None, segment: str, valeur, lieu_dans_le_nom=True, reelles=None) -> str:
    """Lot O5 (décision du 09/12) : message de refus, en français, d'une valeur de segment qui produirait un nom de
    variable commençant par un chiffre (repère, ou champ du segment, en tête du nom) ; chaîne vide si elle est permise.
    Le repère n'est jamais transformé : la valeur est refusée dès la saisie."""
    from . import charte
    nom = nom_en_tete(b, c, segment, valeur, lieu_dans_le_nom, reelles)
    if not nom:
        return ""
    libelle = charte.CATALOGUE.get(segment, {}).get("libelle", segment)
    return (f"{libelle} « {str(valeur).strip()} » refusé : cette valeur commence par un chiffre et se placerait en "
            f"tête du nom des variables (ex. « {nom} »). Un nom de variable doit commencer par une lettre "
            "(IEC 61131-3, Control Expert) ; OGIAS ne transforme jamais un repère. Choisissez une valeur qui commence "
            "par une lettre, ou un standard dont le nommage place {famille} ou {point} en tête.")


def segments_en_tete(b: dict | None, c: dict | None) -> set[str]:
    """Lot O5 : segments d'ouvrage dont une valeur commençant par un chiffre produirait un nom refusé (en tête du nom),
    avec ou sans le lieu dans le nom. Nommage d'exemple : aucun ({famille} en tête)."""
    from . import charte
    if b is None or "modeles" not in b or est_exemple(b):
        return set()
    candidats = {"lieu", "type_ouvrage", "numero_ouvrage",
                 *(s["type"] for s in (c or charte.CHARTE_OGIAS)["ouvrage"] if s["type"] in charte.SEGMENTS_LIBRES)}
    return {t for t in candidats for avec in (False, True) if nom_en_tete(b, c, t, "9Q", avec)}


def apercu(b: dict, c: dict | None = None) -> dict:
    """Aperçu d'une brique contrôlée : un exemple par nature. Lot O5 : avec la charte `c` (format du repère choisi
    dans la fenêtre), les repères et segments de l'exemple suivent ce format (valeurs d'exemple de la charte)."""
    from . import charte
    ex = exemples(b, None if c is None or charte.est_ogias(c) else _OuvrageCharte(c, False))
    choisir = lambda nature, origine: next(n for x, o, n in ex if x == nature and o == origine)
    return {"echange": choisir("echange", "PM01 TS DEF"), "es": choisir("es", "PM01 ET FDC FER"),
            "interne": choisir("interne", "PM01 BI DEF")}


def decrire(b: dict) -> list[str]:
    familles = ", ".join(f"{k} → {v}" for k, v in (b.get("prefixes", {}).get("familles") or {}).items())
    points = ", ".join(f"{k} → {v}" for k, v in (b.get("prefixes", {}).get("points") or {}).items())
    return [f"variable d'échange : {b['modeles']['echange']}", f"entrée / sortie : {b['modeles']['es']}",
            f"variable interne : {b['modeles']['interne']}",
            f"séparateur : {SEPARATEURS[b.get('separateur', '_')]} · casse : {CASSES[b.get('casse', 'conserver')]}",
            f"préfixes de familles : {familles or 'les codes des familles'}",
            f"préfixes des E/S : {points or 'ET, ST, EA, SA'}",
            f"nom : {b['longueur_nom']} caractères au plus · libellé : {b['longueur_libelle']} caractères au plus"]
