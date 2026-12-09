"""Charte de nommage de l'ouvrage, en un seul endroit (19/11/2026).

Ces règles étaient répétées dans une dizaine d'endroits (moteur, serveur, référentiel d'identification). Elles sont
regroupées ici SANS changer leur effet ; elles se règlent par standard (chartes de nommage des Standards d'ingénierie).

CHARTE_OGIAS (identifiant historique conservé) est la charte d'EXEMPLE livrée (lot O1, docs/AUDIT_OUVERTURE.md) :
lieu (4) + code d'ouvrage (2) + numéro (2), ex. EXPL RV 01. Ce n'est pas une norme : chacun crée sa charte.
"""
from __future__ import annotations

import copy
import re

LIEU = r"[A-Z0-9]{4}"                        # lieu : 4 lettres majuscules ou chiffres, ex. EXPL
CODE_OUVRAGE = r"[A-Z]{2}"                   # type d'ouvrage : 2 lettres majuscules, ex. RV
NUMERO_OUVRAGE = r"(?:0[1-9]|[1-9][0-9])"    # numéro : 01 à 99
SOUS_ENSEMBLE = r"[A-Z0-9]{2}"               # sous-ensemble : 2 lettres majuscules ou chiffres
REVISION = r"[A-Z0-9]{1,4}"                  # révision documentaire : 1 à 4 caractères

# Saisie champ par champ (API /api/definir) : plus permissive que le reste, telle qu'elle existait. ÉCART CONNU
# (19/11) : un code d'ouvrage avec chiffres y est accepté, puis signalé par R-OUV-03. Conservé à l'identique.
LIEU_SAISIE = r"[A-Za-z0-9]{4}"
CODE_OUVRAGE_SAISIE = r"[A-Za-z0-9]{2}"


def conforme(motif: str, valeur) -> bool:
    return bool(re.fullmatch(motif, str(valeur or "")))


# --- Chartes réglables par client (19/11, standards d'ingénierie) -------------------------------------------------
# Une charte décrit le repère comme une suite de SEGMENTS. Partie « ouvrage » : lieu, type d'ouvrage, numéro, texte
# fixe, dans l'ordre voulu. Partie « équipement » (après le repère de l'ouvrage) : sous-ensemble éventuel, puis le code
# et le numéro de l'équipement, donnés par le motif du référentiel métier (ex. PM01, A01P). Un séparateur optionnel
# se place entre les segments. Les repères d'un ouvrage sont fabriqués selon la charte copiée de son standard
# (`de_ouvrage`). Un ouvrage à la charte OGIAS (ou antérieur aux standards) garde EXACTEMENT son comportement
# d'avant, formats historiques compris (modele.Ouvrage.prefixe/repere/repere_nom).

CARACTERES = {"lettres": ("A-Z", "lettres"), "chiffres": ("0-9", "chiffres"),
              "lettres_chiffres": ("A-Z0-9", "lettres ou chiffres")}

# --- Catalogue des segments (lot O3, 08/12/2026 ; docs/AUDIT_OUVERTURE.md § 8) ---------------------------------
# OGIAS est un outil ouvert : le client compose le format de SON repère en choisissant ses segments dans ce
# catalogue, dans l'ordre voulu. Le catalogue couvre les codifications usuelles des ouvrages et installations
# industrielles (géographique : lieu, site, niveau ; procédé : unité, zone, ligne, fonction ; ouvrage : type, numéro ;
# équipement : sous-ensemble, famille, code et numéro). Chaque segment décrit :
# - `partie` : repère de l'ouvrage (« ouvrage ») ou suite du repère d'un équipement (« equipement ») ;
# - `longueur` : bornes (min, max) de la longueur réglable, `defaut` sa valeur proposée ; le segment a ensuite une
#   longueur EXACTE (les repères restent relisibles sans séparateur et leur longueur se calcule d'avance) ;
# - `caracteres` : jeux de caractères permis (le premier est proposé) ;
# - `sources` : d'où vient la valeur (la première est proposée) :
#   « liste » : LISTE de codes + libellés gérée par le client (Gérer les listes), commune à tous les standards, comme
#               les lieux ; la valeur choisie est copiée dans l'ouvrage (une liste qui change ne renomme rien) ;
#   « saisie » : saisie libre contrôlée par le motif (longueur exacte, caractères) ;
#   « correspondance » : table famille → types d'équipement FIGÉE dans la charte (copiée dans l'ouvrage) ;
#   « referentiel » / « numerotation » : code du type d'équipement du référentiel métier, numéro attribué par OGIAS.
# Les identifiants historiques (lieu, type_ouvrage, numero_ouvrage, texte, sous_ensemble, equipement) gardent
# exactement leur forme enregistrée : les chartes existantes se relisent et se comparent à l'identique.
# Non retenu : la RÉVISION documentaire (elle change au fil des indices alors qu'un repère doit rester stable).
SOURCES = {"liste": "liste de codes gérée par le client", "saisie": "saisie libre contrôlée",
           "correspondance": "table famille → types d'équipement (figée dans la charte)",
           "referentiel": "référentiel métier", "numerotation": "numérotation d'OGIAS"}
_TOUS = ("lettres_chiffres", "lettres", "chiffres")
CATALOGUE: dict[str, dict] = {
    "lieu": {"partie": "ouvrage", "libelle": "Lieu", "longueur": (1, 8), "defaut": 4, "caracteres": _TOUS,
             "sources": ("liste",), "liste": "lieux",
             "aide": "commune ou site géographique (liste des lieux, commune à tous les standards)"},
    "site": {"partie": "ouvrage", "libelle": "Site / installation", "longueur": (1, 8), "defaut": 3,
             "caracteres": _TOUS, "sources": ("liste", "saisie"),
             "aide": "établissement, usine ou installation qui regroupe plusieurs ouvrages"},
    "unite": {"partie": "ouvrage", "libelle": "Unité de process", "longueur": (1, 6), "defaut": 2,
              "caracteres": ("chiffres", "lettres_chiffres", "lettres"), "sources": ("liste", "saisie"),
              "aide": "unité de production ou de traitement (ex. 10, 20 ; ISA-88 : unité)"},
    "zone": {"partie": "ouvrage", "libelle": "Zone / atelier", "longueur": (1, 6), "defaut": 2,
             "caracteres": _TOUS, "sources": ("liste", "saisie"), "aide": "zone, atelier ou bâtiment"},
    "ligne": {"partie": "ouvrage", "libelle": "Ligne / train / file", "longueur": (1, 3), "defaut": 1,
              "caracteres": _TOUS, "sources": ("saisie", "liste"),
              "aide": "ligne de production, train ou file de traitement (ex. A, B, 1, 2)"},
    "fonction": {"partie": "ouvrage", "libelle": "Fonction / procédé", "longueur": (1, 6), "defaut": 3,
                 "caracteres": ("lettres", "lettres_chiffres"), "sources": ("liste", "saisie"),
                 "aide": "fonction du procédé (ex. POMpage, FILtration, CHLoration)"},
    "niveau": {"partie": "ouvrage", "libelle": "Niveau / étage", "longueur": (1, 3), "defaut": 2,
               "caracteres": _TOUS, "sources": ("saisie", "liste"), "aide": "niveau ou étage (ex. 00, R1, SS)"},
    "type_ouvrage": {"partie": "ouvrage", "libelle": "Type d'ouvrage", "longueur": (1, 8), "defaut": 2,
                     "caracteres": ("lettres", "lettres_chiffres", "chiffres"), "sources": ("liste",),
                     "liste": "types_ouvrage", "aide": "réservoir, station… (liste des types d'ouvrage)"},
    "numero_ouvrage": {"partie": "ouvrage", "libelle": "Numéro d'ouvrage", "longueur": (1, 4), "defaut": 2,
                       "caracteres": ("chiffres",), "sources": ("saisie",),
                       "aide": "numéro proposé par OGIAS, unique pour un même lieu et un même type"},
    "annee": {"partie": "ouvrage", "libelle": "Année du lot de travaux", "longueur": (2, 4), "defaut": 2,
              "caracteres": ("chiffres",), "sources": ("saisie",),
              "aide": "année de l'opération (2 ou 4 chiffres), fixée à la création de l'ouvrage"},
    "texte": {"partie": "les deux", "libelle": "Texte fixe", "longueur": (1, 8), "defaut": 0,
              "caracteres": ("lettres_chiffres",), "sources": (), "aide": "même texte pour tous les repères"},
    "sous_ensemble": {"partie": "equipement", "libelle": "Sous-ensemble", "longueur": (1, 4), "defaut": 2,
                      "caracteres": ("lettres_chiffres",), "sources": ("saisie",),
                      "aide": "sous-ensemble déclaré dans l'ouvrage (ex. 11, E0)"},
    "famille_equipement": {"partie": "equipement", "libelle": "Famille / fonction d'équipement", "longueur": (1, 4),
                           "defaut": 1, "caracteres": ("lettres", "lettres_chiffres"),
                           "sources": ("correspondance",),
                           "aide": "lettre ou code de famille déduit du type (ex. P pour les pompes, V pour les vannes)"},
    "code_equipement": {"partie": "equipement", "libelle": "Code du type d'équipement", "longueur": (2, 2),
                        "defaut": 2, "caracteres": ("lettres_chiffres",), "sources": ("referentiel",),
                        "aide": "code du type dans le référentiel métier (ex. PM, HV)"},
    "numero_equipement": {"partie": "equipement", "libelle": "Numéro d'équipement", "longueur": (2, 4), "defaut": 2,
                          "caracteres": ("chiffres",), "sources": ("numerotation",),
                          "aide": "numéro attribué par OGIAS (01 à 99), écrit sur la longueur choisie (ex. 001)"},
    "equipement": {"partie": "equipement", "libelle": "Code et numéro d'équipement", "longueur": (4, 4), "defaut": 4,
                   "caracteres": ("lettres_chiffres",), "sources": ("referentiel",),
                   "aide": "motif du référentiel métier sur 4 caractères (ex. PM01, A01P)"},
}
HISTORIQUES = ("lieu", "type_ouvrage", "numero_ouvrage", "texte", "sous_ensemble", "equipement")
SEGMENTS_OUVRAGE = {k: v["libelle"] for k, v in CATALOGUE.items() if v["partie"] in ("ouvrage", "les deux")}
SEGMENTS_EQUIPEMENT = {k: v["libelle"] for k, v in CATALOGUE.items() if v["partie"] in ("equipement", "les deux")}
# Segments d'ouvrage dont la valeur est portée par l'ouvrage dans `Ouvrage.segments` (les historiques ont leur champ).
SEGMENTS_LIBRES = tuple(k for k, v in CATALOGUE.items() if v["partie"] == "ouvrage" and k not in HISTORIQUES)
SEPARATEURS = {"": "aucun", "_": "« _ »", "-": "« - » (interdit dans les noms de variables)",
               ".": "« . » (interdit dans les noms de variables)"}
# Lot O4 : « - » et « . » sont interdits dans un nom de variable (IEC 61131-3, Control Expert ; genvar/identifiants.py).
# Une charte qui les emploie reste enregistrable (le repère peut ne pas entrer dans les noms), mais un standard dont
# le nommage reprend le repère ({repere}, {repere_complet}) est refusé (nommage.verifier_avec_charte).
SEPARATEURS_HORS_NOMS = ("-", ".")
LONGUEUR_MAX_REPERE = 32           # plafond commun (décision du 08/12) : jamais dépassé, quel que soit le standard

CHARTE_OGIAS: dict = {
    "ouvrage": [{"type": "lieu", "longueur": 4, "caracteres": "lettres_chiffres"},
                {"type": "type_ouvrage", "longueur": 2, "caracteres": "lettres"},
                {"type": "numero_ouvrage", "longueur": 2}],
    "equipement": [{"type": "equipement"}],
    "separateur": "",
}
STRUCTURE = ("ouvrage", "equipement", "separateur")
RE_TYPE_EQ = re.compile(r"[A-Z0-9]{1,4}")


def catalogue() -> list[dict]:
    """Catalogue des segments pour l'interface : identifiant, libellé, partie, bornes, caractères, sources, aide."""
    return [{"type": k, "libelle": v["libelle"], "partie": v["partie"], "longueur": list(v["longueur"]),
             "defaut": v["defaut"], "caracteres": list(v["caracteres"]), "sources": list(v["sources"]),
             "liste": v.get("liste", f"segment:{k}" if "liste" in v["sources"] else ""), "aide": v["aide"]}
            for k, v in CATALOGUE.items()]


def _longueur(s, t: str):
    from .session import RegleMetier
    nom = CATALOGUE[t]["libelle"]
    mini, maxi = CATALOGUE[t]["longueur"]
    try:
        n = int(s.get("longueur") if s.get("longueur") not in (None, "") else CATALOGUE[t]["defaut"])
    except (TypeError, ValueError):
        raise RegleMetier(f"{nom} : longueur en nombre entier.") from None
    if not mini <= n <= maxi or (t == "annee" and n not in (2, 4)):
        raise RegleMetier(f"{nom} : longueur de {mini} à {maxi}." if t != "annee" else f"{nom} : 2 ou 4 chiffres.")
    return n


def _correspondance(valeurs, n: int, car: str) -> list[dict]:
    """Table famille → types d'équipement (segment « famille d'équipement »), figée dans la charte."""
    from .session import RegleMetier
    if not isinstance(valeurs, list) or not valeurs:
        raise RegleMetier("Famille d'équipement : indiquez au moins une famille et les types d'équipement qu'elle "
                          "regroupe (ex. P — Pompes : PM, SU).")
    sortie: list[dict] = []
    codes: set[str] = set()
    types_vus: dict[str, str] = {}
    for v in valeurs:
        code = str((v or {}).get("code") or "").strip().upper()
        if not re.fullmatch(f"[{CARACTERES[car][0]}]{{{n}}}", code):
            raise RegleMetier(f"Famille d'équipement « {code} » : {n} {CARACTERES[car][1]} attendu(s).")
        if code in codes:
            raise RegleMetier(f"Famille d'équipement « {code} » déclarée deux fois.")
        codes.add(code)
        brut = v.get("types") or []
        types = [str(x).strip().upper() for x in (brut.replace(",", " ").split() if isinstance(brut, str) else brut)]
        types = [x for x in types if x]
        for x in types:
            if not RE_TYPE_EQ.fullmatch(x):
                raise RegleMetier(f"Famille « {code} » : type d'équipement « {x} » mal formé (1 à 4 lettres ou chiffres).")
            if x in types_vus:
                raise RegleMetier(f"Le type d'équipement « {x} » est rangé dans deux familles ({types_vus[x]} et {code}).")
            types_vus[x] = code
        if not types:
            raise RegleMetier(f"Famille « {code} » : indiquez les types d'équipement qu'elle regroupe (ex. PM, SU).")
        sortie.append({"code": code, "libelle": " ".join(str(v.get("libelle") or "").split())[:60],
                       "types": sorted(dict.fromkeys(types))})
    return sortie


def _segment(s, permis: dict, partie: str) -> dict:
    from .session import RegleMetier
    t = str((s or {}).get("type") or "")
    if t not in permis:
        raise RegleMetier(f"Segment inconnu dans la partie {partie}.")
    if t == "texte":
        v = str(s.get("valeur") or "").strip().upper()
        if not re.fullmatch(r"[A-Z0-9]{1,8}", v):
            raise RegleMetier("Texte fixe : 1 à 8 lettres majuscules ou chiffres.")
        return {"type": t, "valeur": v}
    if t == "equipement":
        return {"type": t}
    if t == "sous_ensemble":
        # Lot O2 : longueur réglable par la charte (1 à 4 ; 2 par défaut, codes 00, 11, E0… de l'exemple).
        try:
            n = int(s.get("longueur", 2) if s.get("longueur") not in (None, "") else 2)
        except (TypeError, ValueError):
            raise RegleMetier("Sous-ensemble : longueur en nombre entier.") from None
        if not 1 <= n <= 4:
            raise RegleMetier("Sous-ensemble : longueur de 1 à 4.")
        return {"type": t, "longueur": n, "caracteres": "lettres_chiffres"}
    if t in HISTORIQUES:                                 # lieu, type d'ouvrage, numéro : forme d'avant le lot O3
        try:
            n = int(s.get("longueur"))
        except (TypeError, ValueError):
            raise RegleMetier(f"{permis[t]} : longueur en nombre entier.") from None
        maxi = 4 if t == "numero_ouvrage" else 8
        if not 1 <= n <= maxi:
            raise RegleMetier(f"{permis[t]} : longueur de 1 à {maxi}.")
        if t == "numero_ouvrage":
            return {"type": t, "longueur": n}
        c = s.get("caracteres")
        if c not in CARACTERES:
            raise RegleMetier(f"{permis[t]} : caractères autorisés à préciser.")
        return {"type": t, "longueur": n, "caracteres": c}
    # Segments du catalogue élargi (lot O3)
    cat = CATALOGUE[t]
    if t == "code_equipement":
        return {"type": t}
    n = _longueur(s, t)
    if t in ("numero_equipement", "annee"):
        return {"type": t, "longueur": n}
    c = s.get("caracteres") or cat["caracteres"][0]
    if c not in cat["caracteres"]:
        raise RegleMetier(f"{cat['libelle']} : caractères permis : "
                          + ", ".join(CARACTERES[x][1] for x in cat["caracteres"]) + ".")
    if t == "famille_equipement":
        return {"type": t, "longueur": n, "caracteres": c, "valeurs": _correspondance(s.get("valeurs"), n, c)}
    source = s.get("source") or cat["sources"][0]
    if source not in cat["sources"]:
        raise RegleMetier(f"{cat['libelle']} : valeur « " + " » ou « ".join(SOURCES[x] for x in cat["sources"]) + " ».")
    return {"type": t, "longueur": n, "caracteres": c, "source": source}


def controler(c) -> dict:
    """Charte contrôlée et normalisée (segments connus, longueurs, unicité), ou RegleMetier (message en français).

    Règles (lot O3) : chaque segment, hors texte fixe, figure au plus une fois dans tout le repère ; le repère de
    l'ouvrage contient son type ou son numéro ; celui d'un équipement contient de quoi le distinguer de façon SÛRE
    dans l'ouvrage (« code et numéro d'équipement », ou « code du type » ET « numéro ») ; la longueur du repère,
    calculée d'avance segment par segment, ne dépasse ni la longueur maximale de la charte ni le plafond commun
    de 32 caractères."""
    from .session import RegleMetier
    if not isinstance(c, dict):
        raise RegleMetier("Charte de nommage attendue.")
    ouvrage = [_segment(s, SEGMENTS_OUVRAGE, "ouvrage") for s in c.get("ouvrage") or []]
    equipement = [_segment(s, SEGMENTS_EQUIPEMENT, "équipement") for s in c.get("equipement") or []]
    for partie, liste in (("ouvrage", ouvrage), ("équipement", equipement)):
        for u in {s["type"] for s in liste if s["type"] != "texte"}:
            if sum(s["type"] == u for s in liste) > 1:
                raise RegleMetier(f"Partie {partie} : un seul segment « {CATALOGUE[u]['libelle']} ».")
    if not any(s["type"] in ("type_ouvrage", "numero_ouvrage") for s in ouvrage):
        raise RegleMetier("Le repère de l'ouvrage doit contenir au moins le type d'ouvrage ou son numéro.")
    types_eq = [s["type"] for s in equipement]
    separes = "code_equipement" in types_eq or "numero_equipement" in types_eq
    if separes and "equipement" in types_eq:
        raise RegleMetier("Repère de l'équipement : « Code et numéro d'équipement » contient déjà le code et le numéro ; "
                          "ne l'associez pas à « Code du type d'équipement » ni à « Numéro d'équipement ».")
    if separes and not {"code_equipement", "numero_equipement"} <= set(types_eq):
        raise RegleMetier("Repère de l'équipement : « Code du type d'équipement » et « Numéro d'équipement » vont "
                          "ensemble (la numérotation est propre à chaque type ; sans l'un des deux, deux équipements "
                          "auraient le même repère).")
    if not separes and types_eq.count("equipement") != 1:
        raise RegleMetier("Le repère de l'équipement doit contenir le code et le numéro d'équipement.")
    sep = c.get("separateur", "")
    if sep not in SEPARATEURS:
        raise RegleMetier("Séparateur non pris en charge.")
    normale = {"ouvrage": ouvrage, "equipement": equipement, "separateur": sep}
    # Lot O2 : longueur maximale du repère fixée par la charte (8 à 32 ; 32 par défaut, clé absente).
    maxi = c.get("longueur_max_repere", LONGUEUR_MAX_REPERE)
    try:
        maxi = int(maxi if maxi not in (None, "") else LONGUEUR_MAX_REPERE)
    except (TypeError, ValueError):
        raise RegleMetier("Longueur maximale du repère : nombre entier.") from None
    if not 8 <= maxi <= 32:
        raise RegleMetier("Longueur maximale du repère : de 8 à 32 caractères.")
    if maxi != LONGUEUR_MAX_REPERE:
        normale["longueur_max_repere"] = maxi
    ex = exemple(normale)["equipement"]
    if len(ex) > maxi:
        raise RegleMetier(f"Repère d'équipement trop long : {maxi} caractères au plus (l'exemple {ex} en fait "
                          f"{len(ex)}). Retirez un segment, raccourcissez-en un ou supprimez le séparateur.")
    return normale


def bilan(c) -> list[str]:
    """Vérifications réussies d'une charte contrôlée, en clair, pour l'aperçu du parcours de création (lot O3)."""
    ex = exemple(c)
    maxi = longueur_max_repere(c)
    types = [s["type"] for s in c["equipement"]]
    distingue = ("le code et le numéro d'équipement" if "equipement" in types
                 else "le code du type et le numéro d'équipement")
    lignes = [f"Repère d'équipement : {len(ex['equipement'])} caractères pour {maxi} au plus "
              f"(plafond commun : {LONGUEUR_MAX_REPERE}).",
              f"Repère identifiable : chaque équipement est distingué par {distingue}"
              + (", dans son sous-ensemble." if "sous_ensemble" in types else "."),
              "Aucun segment en double ; chaque segment a une longueur exacte (repère relisible"
              + (" sans séparateur)." if not c.get("separateur") else ").")]
    listes = [CATALOGUE[s["type"]]["libelle"] for s in c["ouvrage"] if s.get("source") == "liste" or
              s["type"] in ("lieu", "type_ouvrage")]
    if listes:
        lignes.append("Valeurs choisies dans les listes du client : " + ", ".join(listes) + ".")
    if c.get("separateur") in SEPARATEURS_HORS_NOMS:
        lignes.append(f"Attention : un nom de variable n'admet que lettres, chiffres et « _ » (IEC 61131-3, Control "
                      f"Expert) ; le séparateur « {c['separateur']} » y est interdit (contrôle R-NOM-02). Un standard "
                      "dont le nommage reprend le repère ({repere}) sera refusé avec ce format ; le repère n'est "
                      "jamais transformé en silence. Préférez « _ » ou aucun séparateur.")
    if not lieu_requis(c):
        lignes.append("Sans segment « Lieu » : le lieu est facultatif sur la fiche des ouvrages de ce format.")
    return lignes


def lieu_requis(c) -> bool:
    """Lot O4 : le lieu est obligatoire sur la fiche d'un ouvrage si sa charte contient un segment « lieu » (charte
    d'exemple ou c=None : toujours, comportement d'avant) ; facultatif sinon."""
    return c is None or any(s.get("type") == "lieu" for s in (c or {}).get("ouvrage", []))


def cle_unicite(c, ouvrage) -> tuple:
    """Lot O4 : clé d'unicité d'un ouvrage, formée de TOUS les segments d'ouvrage de sa charte (lieu, site, unité,
    zone, ligne, fonction, niveau, type, numéro, année, texte fixe…), sous la forme ((segment, valeur), …) triée.
    Charte d'exemple (c=None) : lieu + type + numéro, exactement la clé d'avant. Deux ouvrages sont en conflit si
    leurs clés sont égales (même charte ou chartes aux mêmes segments)."""
    segments = (c or CHARTE_OGIAS)["ouvrage"]
    paires = [(s["type"], s.get("valeur", "")) if s["type"] == "texte" else (s["type"], valeur(s, ouvrage))
              for s in segments]
    return tuple(sorted(paires))


def longueur_max_repere(c) -> int:
    return int((c or {}).get("longueur_max_repere") or LONGUEUR_MAX_REPERE)


def motif_sous_ensemble(c) -> str:
    """Motif d'un code de sous-ensemble : 2 caractères (exemple), ou la longueur du segment de la charte (lot O2)."""
    s = next((x for x in (c or {}).get("equipement", []) if x["type"] == "sous_ensemble"), None)
    n = int(s.get("longueur", 2)) if s else 2
    return SOUS_ENSEMBLE if n == 2 else rf"[A-Z0-9]{{{n}}}"


def longueur_sous_ensemble(c) -> int:
    s = next((x for x in (c or {}).get("equipement", []) if x["type"] == "sous_ensemble"), None)
    return int(s.get("longueur", 2)) if s else 2


EXEMPLES = {"lieu": "XTSTXTST", "type_ouvrage": "RVRVRVRV", "site": "USIUSINE", "unite": "10101010",
            "zone": "ZAZAZAZA", "ligne": "AAA", "fonction": "POMPOMPO", "niveau": "R1R"}


def _valeur_exemple(s) -> str:
    t = s["type"]
    if t == "texte":
        return s["valeur"]
    if t == "equipement":
        return "PM01"
    if t == "code_equipement":
        return "PM"
    if t == "numero_equipement":
        return "1".zfill(s["longueur"])
    if t == "famille_equipement":
        return next((v["code"] for v in s.get("valeurs") or [] if "PM" in v.get("types", [])),
                    (s.get("valeurs") or [{"code": "P" * s["longueur"]}])[0]["code"])
    if t == "numero_ouvrage":
        return "1".zfill(s["longueur"])
    if t == "annee":
        return "2026"[-s["longueur"]:]
    if t == "sous_ensemble":
        return "00".zfill(s.get("longueur", 2))[: s.get("longueur", 2)]
    else:
        base = EXEMPLES[t]
        if s["caracteres"] == "chiffres":
            base = "12345678"
        elif s["caracteres"] == "lettres" and t == "unite":
            base = "UUUUUU"
    return base[: s["longueur"]]


def exemple(c) -> dict:
    """Repères fictifs d'aperçu (lieu XTST, réservoir RV, pompe PM01) selon la charte."""
    sep = c.get("separateur", "")
    ouvrage = sep.join(_valeur_exemple(s) for s in c["ouvrage"])
    return {"ouvrage": ouvrage, "equipement": sep.join([ouvrage, *(_valeur_exemple(s) for s in c["equipement"])])}


def motif_champ(c, champ: str) -> str | None:
    """Motif de saisie d'un champ d'identification selon la charte (None : champ absent de la charte)."""
    s = next((x for x in c.get("ouvrage", []) if x["type"] == champ), None)
    if s is None:
        return None
    if champ == "numero_ouvrage":
        n = s["longueur"]
        return rf"(?!0{{{n}}})[0-9]{{{n}}}"
    if champ == "annee":
        return rf"[0-9]{{{s['longueur']}}}"
    return f"[{CARACTERES[s['caracteres']][0]}]{{{s['longueur']}}}"


def segments_saisis(c) -> list[dict]:
    """Segments d'ouvrage du catalogue élargi (lot O3) que la charte demande de renseigner sur la fiche de l'ouvrage :
    [{type, libelle, motif, consigne, source, liste, longueur}] dans l'ordre de la charte. Charte d'exemple : aucun."""
    sortie = []
    for s in (c or {}).get("ouvrage", []):
        if s["type"] not in SEGMENTS_LIBRES:
            continue
        car = "chiffres" if s["type"] == "annee" else s["caracteres"]
        sortie.append({"type": s["type"], "libelle": CATALOGUE[s["type"]]["libelle"],
                       "motif": motif_champ(c, s["type"]), "longueur": s["longueur"],
                       "consigne": f"{s['longueur']} {CARACTERES[car][1]}",
                       "source": s.get("source", "saisie"), "liste": f"segment:{s['type']}"})
    return sortie


def est_ogias(c) -> bool:
    """Vrai pour la structure de la charte OGIAS : repères fabriqués comme avant les standards, imports d'inventaire
    disponibles, exports dans leur format connu."""
    return {k: c.get(k) for k in STRUCTURE} == CHARTE_OGIAS


def de_ouvrage(ouvrage) -> dict | None:
    """Charte copiée dans l'ouvrage depuis son standard ; None si l'ouvrage suit la charte OGIAS (ou n'a pas de
    standard) : il garde alors exactement le comportement d'avant."""
    c = ((getattr(ouvrage, "standard", None) or {}).get("briques") or {}).get("charte")
    if not c or "ouvrage" not in c or est_ogias(c):
        return None
    return c


def famille_de(s: dict, type_eq: str) -> str:
    """Famille d'un type d'équipement selon la table figée dans la charte ; vide si le type n'y figure pas."""
    return next((v["code"] for v in s.get("valeurs") or [] if type_eq in v.get("types", [])), "")


def numero_sur(numero, n: int) -> str:
    """Numéro d'équipement écrit sur n chiffres (01 → 001) ; jamais raccourci : un numéro trop long reste entier et
    le contrôle R-OUV-07 le signale."""
    v = str(numero or "")
    return str(int(v)).zfill(n) if v.isdigit() else v


def valeur(s: dict, ouvrage, eq=None) -> str:
    """Valeur d'un segment pour un ouvrage (et un équipement) : aucune valeur client n'est écrite ici, tout vient de
    l'ouvrage, de l'équipement ou de la charte copiée dans l'ouvrage."""
    t = s["type"]
    if t == "texte":
        return s.get("valeur", "")
    if t == "lieu":
        return ouvrage.lieu
    if t == "type_ouvrage":
        return ouvrage.code_ouvrage
    if t == "numero_ouvrage":
        return ouvrage.numero_ouvrage
    if t in SEGMENTS_LIBRES:
        return str((getattr(ouvrage, "segments", None) or {}).get(t, ""))
    if eq is None:
        return ""
    if t == "sous_ensemble":
        return getattr(eq, "sous_ensemble", "")
    if t == "equipement":
        return eq.code_court()
    if t == "code_equipement":
        return str(eq.type or "").replace("-", "")
    if t == "numero_equipement":
        return numero_sur(eq.numero, s["longueur"])
    if t == "famille_equipement":
        return famille_de(s, str(eq.type or ""))
    return ""


def _valeurs(c, partie: str, ouvrage, eq=None, avec_lieu=True) -> list[str]:
    valeurs = []
    for s in c[partie]:
        if s["type"] == "lieu" and not avec_lieu:
            continue
        v = valeur(s, ouvrage, eq)
        if v:
            valeurs.append(v)
    return valeurs


def ecarts_segments(c, ouvrage, eq=None) -> list[str]:
    """Segments non renseignés ou non conformes à la charte (R-OUV-07) : pour l'ouvrage (eq None, segments du
    catalogue élargi) ou pour un équipement (famille, code, numéro). Charte d'avant le lot O3 : aucun."""
    sortie = []
    for s in c["ouvrage"] if eq is None else c["equipement"]:
        t = s["type"]
        nom = CATALOGUE[t]["libelle"]
        if eq is None and t in SEGMENTS_LIBRES:
            v = valeur(s, ouvrage)
            if not v:
                sortie.append(f"{nom} non renseigné(e) : la charte de l'ouvrage le demande.")
            elif not conforme(motif_champ(c, t) or "", v):
                sortie.append(f"{nom} « {v} » : {s['longueur']} "
                              f"{CARACTERES['chiffres' if t == 'annee' else s['caracteres']][1]} attendu(s).")
        elif eq is not None and t == "famille_equipement" and not famille_de(s, str(eq.type or "")):
            sortie.append(f"Type {eq.type} absent de la table des familles de la charte : famille d'équipement "
                          "inconnue, repère incomplet.")
        elif eq is not None and t == "numero_equipement" and len(valeur(s, ouvrage, eq)) > s["longueur"]:
            sortie.append(f"Numéro {eq.numero} : plus long que les {s['longueur']} chiffres de la charte.")
        elif eq is not None and t == "code_equipement" and len(valeur(s, ouvrage, eq)) != CATALOGUE[t]["defaut"]:
            sortie.append(f"Code du type {eq.type} : {CATALOGUE[t]['defaut']} caractères attendus par la charte.")
    return sortie


def prefixe(c, ouvrage, avec_lieu=True) -> str:
    """Repère de l'ouvrage selon la charte (segments vides omis : ouvrage pas encore identifié)."""
    return c.get("separateur", "").join(_valeurs(c, "ouvrage", ouvrage, avec_lieu=avec_lieu))


def repere(c, ouvrage, eq, avec_lieu=True) -> str:
    return c.get("separateur", "").join([*_valeurs(c, "ouvrage", ouvrage, avec_lieu=avec_lieu),
                                         *_valeurs(c, "equipement", ouvrage, eq)])


def sous_ensemble_dans_repere(c) -> bool:
    return any(s["type"] == "sous_ensemble" for s in c["equipement"])


# Saisie de l'identification selon la charte. Charte OGIAS : motifs historiques ci-dessus, inchangés. Segment absent
# de la charte : code des listes de l'atelier (1 à 8 lettres majuscules ou chiffres), sans autre contrainte.
CODE_LISTE = r"[A-Z0-9]{1,8}"
CHAMPS = {"lieu": "lieu", "code_ouvrage": "type_ouvrage", "numero_ouvrage": "numero_ouvrage"}


def motif(c, champ: str) -> str:
    """Motif d'un champ d'identification (lieu, code_ouvrage, numero_ouvrage) ; c=None : charte OGIAS."""
    if c is None:
        return {"lieu": LIEU, "code_ouvrage": CODE_OUVRAGE, "numero_ouvrage": NUMERO_OUVRAGE}[champ]
    m = motif_champ(c, CHAMPS[champ])
    return m if m is not None else (r"[0-9]{1,4}" if champ == "numero_ouvrage" else CODE_LISTE)


def consigne(c, champ: str) -> str:
    """Texte de l'attendu pour un champ, pour les messages et l'aide de saisie."""
    if c is None:
        return {"lieu": "4 caractères (lettres majuscules ou chiffres), ex. EXPL",
                "code_ouvrage": "2 lettres majuscules, ex. RV", "numero_ouvrage": "01 à 99"}[champ]
    s = next((x for x in c["ouvrage"] if x["type"] == CHAMPS[champ]), None)
    if s is None:
        return "code de la liste de l'atelier" if champ != "numero_ouvrage" else "1 à 4 chiffres"
    if champ == "numero_ouvrage":
        n = s["longueur"]
        return f"{n} chiffre(s), de {'1'.zfill(n)} à {'9' * n}"
    return f"{s['longueur']} {CARACTERES[s['caracteres']][1]}"


def longueur_numero(c) -> int:
    segments: list = (c or CHARTE_OGIAS)["ouvrage"]
    s = next((x for x in segments if x["type"] == "numero_ouvrage"), None)
    return int(s["longueur"]) if s else 2


def decrire(c) -> list[str]:
    def texte(s):
        if s["type"] == "texte":
            return f"texte fixe « {s['valeur']} »"
        if s["type"] == "equipement":
            return "code et numéro d'équipement (référentiel métier)"
        if s["type"] == "code_equipement":
            return "code du type d'équipement (référentiel métier)"
        nom = CATALOGUE[s["type"]]["libelle"].lower()
        if s["type"] in ("numero_ouvrage", "numero_equipement", "annee"):
            return f"{nom} sur {s['longueur']} chiffre(s)"
        ligne = f"{nom} : {s['longueur']} {CARACTERES[s['caracteres']][1]}"
        if s["type"] == "famille_equipement":
            ligne += " (" + " · ".join(f"{v['code']} = {', '.join(v['types'])}" for v in s.get("valeurs", [])) + ")"
        elif s.get("source"):
            ligne += f" ({SOURCES[s['source']]})"
        return ligne
    lignes = [*(texte(s) for s in c["ouvrage"]), *(texte(s) for s in c["equipement"]),
              f"séparateur : {SEPARATEURS[c.get('separateur', '')]}"]
    if c.get("longueur_max_repere"):
        lignes.append(f"repère de {c['longueur_max_repere']} caractères au plus")
    return lignes


def decouper(c, ouvrage, rep: str):
    """Relire un repère d'équipement selon la charte (import d'inventaire, 19/11).

    Renvoie (sous-ensemble, fin type+numéro sur 4 positions) ou un texte expliquant le refus. Le repère doit
    commencer par le repère de l'ouvrage. Sans séparateur, les segments sont lus par leur longueur : sous-ensemble 2,
    texte fixe sa longueur, code et numéro d'équipement 4 (motif du référentiel métier) ; lot O3 : famille, code du
    type (2) et numéro sur leur longueur, relus en type + numéro. Sous-ensemble absent de la
    charte : « 00 », simple regroupement, comme pour la charte OGIAS à 12 caractères."""
    sep = c.get("separateur", "")
    debut = prefixe(c, ouvrage)
    if not ouvrage.code_ouvrage or not ouvrage.numero_ouvrage:
        return ("ouvrage non identifié : renseignez " + ("le lieu, " if lieu_requis(c) else "")
                + "le type et le numéro avant l'import")
    if not rep.startswith(debut + sep):
        return f"autre ouvrage (le repère ne commence pas par {debut + sep})"
    reste, segments = rep[len(debut + sep):], c["equipement"]
    if sep:
        morceaux = reste.split(sep)
        if len(morceaux) != len(segments):
            return f"repère hors charte : {len(segments)} segment(s) attendu(s) après {debut}"
    else:
        morceaux = []
        for i, s in enumerate(segments):
            n = (int(s.get("longueur", 2)) if s["type"] in ("sous_ensemble", "famille_equipement", "numero_equipement")
                 else len(s.get("valeur", "")) if s["type"] == "texte"
                 else CATALOGUE["code_equipement"]["defaut"] if s["type"] == "code_equipement"
                 else (len(reste) if i == len(segments) - 1 else 4))
            morceaux.append(reste[:n])
            reste = reste[n:]
        if reste:
            return "repère hors charte : caractères en trop"
    se, fin = "0" * longueur_sous_ensemble(c), ""
    for s, m in zip(segments, morceaux):
        if s["type"] == "texte" and m != s["valeur"]:
            return f"repère hors charte : « {s['valeur']} » attendu"
        if s["type"] == "sous_ensemble":
            if not conforme(motif_sous_ensemble(c), m):
                return f"repère hors charte : sous-ensemble de {longueur_sous_ensemble(c)} caractères attendu"
            se = m
        if s["type"] == "equipement":
            if not re.fullmatch(r"[A-Z0-9]{4}", m):
                return "repère hors charte : type et numéro d'équipement sur 4 caractères attendus"
            fin = m
    # Lot O3 : code du type et numéro en segments distincts (famille éventuelle vérifiée contre la table de la charte).
    lus = {s["type"]: m for s, m in zip(segments, morceaux)}
    if "code_equipement" in lus:
        code, numero = lus["code_equipement"], lus.get("numero_equipement", "")
        if not re.fullmatch(r"[A-Z0-9]{2}", code) or not numero.isdigit() or not 1 <= int(numero) <= 99:
            return "repère hors charte : code du type (2 caractères) et numéro d'équipement (01 à 99) attendus"
        fam = next((s for s in segments if s["type"] == "famille_equipement"), None)
        if fam is not None and famille_de(fam, code) != lus["famille_equipement"]:
            return f"repère hors charte : la famille « {lus['famille_equipement']} » ne correspond pas au type {code}"
        fin = f"{code}{int(numero):02d}"
    return se, fin


# --- Lot O7 (09/12/2026) : composeur du format sur un seul écran (docs/AUDIT_OUVERTURE.md § 12) --------------------
# Tout ce qui suit AJOUTE des aides à la composition ; rien ne change la validation (`controler`), les repères, les
# noms ni les fichiers. Le grand aperçu, les modèles prêts à l'emploi et la complétion proposée viennent du serveur :
# l'interface n'a pas de seconde copie de ces règles.

# Libellés courts affichés sous chaque segment du grand aperçu (« Site · Unité · Type · N° »).
COURTS = {"lieu": "Lieu", "site": "Site", "unite": "Unité", "zone": "Zone", "ligne": "Ligne", "fonction": "Fonction",
          "niveau": "Niveau", "type_ouvrage": "Type", "numero_ouvrage": "N° ouvrage", "annee": "Année",
          "texte": "Texte fixe", "sous_ensemble": "Sous-ensemble", "famille_equipement": "Famille",
          "code_equipement": "Code équip.", "numero_equipement": "N° équip.", "equipement": "Équipement"}

# Données fictives de l'aperçu, en langage métier (valeurs de `_valeur_exemple`).
EXEMPLE_LIBELLE = "pompe n° 1 (code PM, numéro 01)"

# Modèles prêts à l'emploi, inspirés des codifications usuelles (§ 12) : du plus simple au plus détaillé. Chacun
# passe `controler` (tests/test_ouverture_o7.py) ; le client le choisit d'un clic puis l'ajuste.
MODELES: list[dict] = [
    {"ident": "simple", "nom": "Simple : type + numéro",
     "aide": "Un seul site : le type et le numéro suffisent à situer l'ouvrage.",
     "charte": {"ouvrage": [{"type": "type_ouvrage", "longueur": 2, "caracteres": "lettres"},
                            {"type": "numero_ouvrage", "longueur": 2}],
                "equipement": [{"type": "equipement"}], "separateur": ""}},
    {"ident": "site", "nom": "Site + type + numéro",
     "aide": "Plusieurs sites (usines, stations) : le code du site vient d'une liste.",
     "charte": {"ouvrage": [{"type": "site", "longueur": 3, "caracteres": "lettres_chiffres", "source": "liste"},
                            {"type": "type_ouvrage", "longueur": 2, "caracteres": "lettres"},
                            {"type": "numero_ouvrage", "longueur": 2}],
                "equipement": [{"type": "equipement"}], "separateur": "_"}},
    {"ident": "exemple", "nom": "Exemple OGIAS : lieu + type + numéro",
     "aide": "Le format d'exemple livré (commune sur 4 caractères), sans séparateur.",
     "charte": CHARTE_OGIAS},
    {"ident": "sous_ensemble", "nom": "Lieu + type + numéro + sous-ensemble",
     "aide": "Comme l'exemple, avec le sous-ensemble de l'équipement (ex. 11, E0).",
     "charte": {"ouvrage": [{"type": "lieu", "longueur": 4, "caracteres": "lettres_chiffres"},
                            {"type": "type_ouvrage", "longueur": 2, "caracteres": "lettres"},
                            {"type": "numero_ouvrage", "longueur": 2}],
                "equipement": [{"type": "sous_ensemble", "longueur": 2, "caracteres": "lettres_chiffres"},
                               {"type": "equipement"}], "separateur": ""}},
    {"ident": "procede", "nom": "Site + unité + fonction + équipement (type KKS / ISA-88)",
     "aide": "Grandes installations : du site à l'équipement, niveau par niveau.",
     "charte": {"ouvrage": [{"type": "site", "longueur": 3, "caracteres": "lettres_chiffres", "source": "liste"},
                            {"type": "unite", "longueur": 2, "caracteres": "chiffres", "source": "saisie"},
                            {"type": "fonction", "longueur": 3, "caracteres": "lettres", "source": "liste"},
                            {"type": "numero_ouvrage", "longueur": 2}],
                "equipement": [{"type": "code_equipement"}, {"type": "numero_equipement", "longueur": 3}],
                "separateur": "_"}},
]


def segment_neuf(t: str) -> dict:
    """Segment `t` réglé par défaut, tel que le composeur l'ajoute (longueur, caractères et source proposés)."""
    s = CATALOGUE[t]
    if t == "texte":
        return {"type": t, "valeur": "X"}
    if t in ("equipement", "code_equipement"):
        return {"type": t}
    if t in ("numero_ouvrage", "numero_equipement", "annee"):
        return {"type": t, "longueur": s["defaut"]}
    if t == "famille_equipement":
        return {"type": t, "longueur": s["defaut"], "caracteres": s["caracteres"][0], "valeurs": []}
    if t in ("sous_ensemble", "lieu", "type_ouvrage"):
        return {"type": t, "longueur": s["defaut"], "caracteres": s["caracteres"][0]}
    return {"type": t, "longueur": s["defaut"], "caracteres": s["caracteres"][0], "source": s["sources"][0]}


def modeles() -> list[dict]:
    """Modèles pour l'interface, avec leur exemple de repère (calculé, jamais écrit à la main)."""
    return [{**m, "charte": copy.deepcopy(m["charte"]), "exemple": exemple(controler(m["charte"]))} for m in MODELES]


def modele_de(c: dict) -> str:
    """Identifiant du modèle dont la charte contrôlée `c` a exactement la structure ; vide sinon (format ajusté)."""
    for m in MODELES:
        if {k: c.get(k) for k in (*STRUCTURE, "longueur_max_repere")} == {
                k: controler(m["charte"]).get(k) for k in (*STRUCTURE, "longueur_max_repere")}:
            return m["ident"]
    return ""


def decomposer(brut) -> dict:
    """Segments du grand aperçu, même pour un format incomplet ou erroné : pour chacun, sa partie, son libellé court,
    sa valeur d'exemple (« ? » répétés si le segment lui-même est mal réglé) et son erreur éventuelle. Renvoie aussi
    les repères d'exemple partiels (ouvrage, équipement) assemblés avec le séparateur saisi."""
    from .session import RegleMetier
    brut = brut if isinstance(brut, dict) else {}
    sep = brut.get("separateur", "")
    sep = sep if sep in SEPARATEURS else ""
    sortie: list[dict] = []
    for partie, permis in (("ouvrage", SEGMENTS_OUVRAGE), ("equipement", SEGMENTS_EQUIPEMENT)):
        for s in brut.get(partie) or []:
            t = str((s or {}).get("type") or "") if isinstance(s, dict) else ""
            if t not in permis:
                continue
            try:
                v, erreur = _valeur_exemple(_segment(s, permis, partie)), ""
            except RegleMetier as exc:
                try:
                    n = int(s.get("longueur") or CATALOGUE[t]["defaut"] or 2)
                except (TypeError, ValueError):
                    n = CATALOGUE[t]["defaut"] or 2
                v, erreur = "?" * max(1, min(n, 8)), str(exc)
            sortie.append({"partie": partie, "type": t, "libelle": CATALOGUE[t]["libelle"], "court": COURTS[t],
                           "valeur": v, "erreur": erreur})
    ouvrage = sep.join(x["valeur"] for x in sortie if x["partie"] == "ouvrage")
    equipement = sep.join([ouvrage, *(x["valeur"] for x in sortie if x["partie"] == "equipement")]) if ouvrage else \
        sep.join(x["valeur"] for x in sortie if x["partie"] == "equipement")
    return {"segments": sortie, "separateur": sep, "ouvrage": ouvrage, "equipement": equipement}


def completer(brut) -> tuple[dict, list[str]]:
    """Complétion proposée d'un format incomplet (jamais appliquée sans le clic du client) : segments qui manquent
    pour que le repère soit identifiable (§ 8.3). Renvoie (format complété, actions en clair) ; aucune action :
    rien à compléter de cette façon. Le format complété passe ensuite par `controler`, comme toute saisie."""
    c = copy.deepcopy(brut) if isinstance(brut, dict) else {}
    ouvrage = [s for s in c.get("ouvrage") or [] if isinstance(s, dict)]
    equipement = [s for s in c.get("equipement") or [] if isinstance(s, dict)]
    actions: list[str] = []
    types_o = {s.get("type") for s in ouvrage}
    if not types_o & {"type_ouvrage", "numero_ouvrage"}:
        ouvrage += [segment_neuf("type_ouvrage"), segment_neuf("numero_ouvrage")]
        actions.append("ajouter le type et le numéro d'ouvrage")
    types_e = [s.get("type") for s in equipement]
    separes = "code_equipement" in types_e or "numero_equipement" in types_e
    if separes and "equipement" in types_e:
        equipement = [s for s in equipement if s.get("type") != "equipement"]
        actions.append("retirer « Code et numéro d'équipement » (le code ou le numéro y est déjà, séparé)")
    if separes and "code_equipement" not in types_e:
        i = next(i for i, s in enumerate(equipement) if s.get("type") == "numero_equipement")
        equipement.insert(i, segment_neuf("code_equipement"))
        actions.append("ajouter le code du type d'équipement (ex. PM)")
    elif separes and "numero_equipement" not in types_e:
        i = next(i for i, s in enumerate(equipement) if s.get("type") == "code_equipement")
        equipement.insert(i + 1, segment_neuf("numero_equipement"))
        actions.append("ajouter le numéro d'équipement (ex. 01)")
    elif not separes and "equipement" not in types_e:
        equipement.append(segment_neuf("equipement"))
        actions.append("ajouter le code et le numéro d'équipement (ex. PM01)")
    c["ouvrage"], c["equipement"] = ouvrage, equipement
    return c, actions
