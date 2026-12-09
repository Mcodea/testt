"""Standards d'ingénierie (19/11/2026) : à la création d'un ouvrage, on choisit le standard du client.

Un standard est un ASSEMBLAGE NOMMÉ de briques indépendantes, une par famille :
- référentiel métier : types d'équipements, signaux, règles (bibliothèque existante, versionnée et publiée) ;
- charte de nommage : lieu, code d'ouvrage, repère (une seule pour l'instant : celle d'OGIAS, genvar/charte.py) ;
- plan d'adressage : plages %MW par famille, décalage Modbus ;
- chaîne d'outils : supervision, IHM (l'automate reste choisi par ouvrage : il dépend du site) ;
- nommage des variables (lot O2, genvar/nommage.py) : gabarits des noms, préfixes, séparateur, casse, longueurs du
  nom et du libellé. Un standard enregistré avant le lot O2 n'a pas cette brique : il suit le nommage d'exemple.
Plusieurs clients peuvent partager une brique ; un réglage vient toujours d'une brique identifiée.

À la création, l'ouvrage COPIE les réglages du standard et garde sa référence (nom, version) : un ouvrage déjà créé
n'est jamais modifié quand le standard évolue (décision du 19/11) ; OGIAS signale l'écart.

Étape 1 : le standard livré, qui reproduit exactement le comportement d'OGIAS d'avant les standards. Lot O1 (07/12) :
il s'appelle « Exemple OGIAS » (identifiant technique `standard-initial` inchangé, pour la compatibilité) et n'est
qu'un EXEMPLE à copier et adapter : OGIAS n'impose la charte, le plan mémoire ni les outils d'aucun client.
Étape 2 : bibliothèques de plans d'adressage et de chaînes d'outils ; création d'un standard en choisissant une brique
par famille ; nouvelle version d'un standard (motif tracé) ; archivage ; application d'un standard à un ouvrage
existant, après aperçu et confirmation. Une brique ne se modifie pas : on en crée une autre, pour que rien ne change
en silence. Les chartes viendront quand une charte réelle d'un autre maître d'ouvrage servira d'exemple.
"""
from __future__ import annotations

import copy
import re
import unicodedata
import json
import os
import tempfile
import time

from . import charte, chemins, nommage
from .modele import ORDRE_ZONES, PLAN_DEFAUT
from .session import RegleMetier, alertes_plages, controler_decalage, controler_plages

VERSION_FICHIER = 2
IDENT_INITIAL = "standard-initial"
STATUTS = ("actif", "archivé")

FAMILLES = {"referentiel": "Référentiel métier", "charte": "Charte de nommage", "adressage": "Plan d'adressage",
            "outils": "Chaîne d'outils", "nommage": "Nommage des variables"}
# Familles qui ont une bibliothèque de briques (étape 2 ; chartes de nommage le 19/11). Référentiel métier : sa
# « bibliothèque » est le registre des référentiels (lot 2, genvar/referentiels.py) ; brique fixe « atelier » par défaut.
CHOISISSABLES = ("charte", "adressage", "outils", "nommage")
DEFAUTS_CHOIX = {"charte": "charte-ogias", "nommage": nommage.IDENT_EXEMPLE}   # familles venues après l'étape 2
BRIQUES_FIXES = {
    "referentiel": {"ident": "referentiel-atelier", "nom": "Référentiel publié de l'atelier", "source": "atelier"},
}
ATELIER = BRIQUES_FIXES["referentiel"]["source"]
AVIS_CHARTE_CLIENT = ("Charte différente de la charte d'exemple OGIAS : les exports n'ont pas été qualifiés avec cette charte "
                      "(aucun fichier de référence du client).")
NOMS_BRIQUE = {"charte": "charte de nommage", "adressage": "plan d'adressage", "outils": "chaîne d'outils",
               "nommage": "nommage des variables"}

# Lot O1 (07/12/2026) : le standard et les briques livrés sont présentés comme un EXEMPLE. Les identifiants techniques
# ne changent pas (compatibilité des fichiers et des ouvrages) ; seuls les noms affichés et la description changent.
NOM_EXEMPLE = "Exemple OGIAS"
DESCRIPTION_EXEMPLE = ("Exemple livré avec OGIAS, à copier et adapter : ce n'est pas une norme. Il reprend les réglages "
                       "d'OGIAS d'avant les standards (référentiel métier publié de l'atelier, charte d'exemple lieu 4 + "
                       "type 2 + numéro 2, plan mémoire d'exemple, supervision TOPKAPI). Définissez votre propre "
                       "standard en créant vos briques puis « Nouveau standard… ».")
NOMS_EXEMPLE = {"charte": "Charte d'exemple OGIAS (lieu 4, type 2, numéro 2)", "adressage": "Plan mémoire d'exemple",
                "outils": "Supervision TOPKAPI (exemple)", "nommage": nommage.NOM_EXEMPLE}
# Noms et description livrés avant le lot O1 : un fichier existant qui les porte encore (jamais modifiés par
# l'utilisateur, les briques du socle étant figées) est présenté sous les nouveaux noms, sans autre changement.
ANCIEN_NOM_EXEMPLE = "Standard initial"
ANCIENNE_DESCRIPTION_EXEMPLE = ("Réglages d'OGIAS avant l'introduction des standards : référentiel métier publié de "
                                "l'atelier, charte OGIAS, plan mémoire par défaut, supervision TOPKAPI.")
ANCIENS_NOMS_EXEMPLE = {"charte": "Charte OGIAS (lieu 4, type 2, numéro 2)", "adressage": "Plan mémoire par défaut",
                        "outils": "Supervision TOPKAPI"}


def _presenter_exemple(donnees: dict) -> None:
    """Renomme à l'affichage le standard et les briques livrés d'une installation existante (lot O1), seulement s'ils
    portent encore exactement les noms d'origine : un nom ou une description choisis par l'utilisateur ne changent
    jamais, les identifiants non plus. Rien n'est écrit ici : le fichier prend ces noms à sa prochaine écriture."""
    noms = {str(s.get("nom", "")).casefold() for s in donnees["standards"]}
    for s in donnees["standards"]:
        if s.get("ident") == IDENT_INITIAL and s.get("nom") == ANCIEN_NOM_EXEMPLE and NOM_EXEMPLE.casefold() not in noms:
            s["nom"] = NOM_EXEMPLE
            if s.get("description") == ANCIENNE_DESCRIPTION_EXEMPLE:
                s["description"] = DESCRIPTION_EXEMPLE
    socle = {b["ident"]: fam for fam, b in _briques_initiales().items()}
    briques = [b for s in donnees["standards"] for b in (s.get("briques") or {}).values()]
    briques += [b for liste in (donnees.get("bibliotheque") or {}).values() for b in liste]
    for b in briques:
        fam = socle.get(b.get("ident")) if isinstance(b, dict) else None
        if fam and b.get("nom") == ANCIENS_NOMS_EXEMPLE.get(fam):
            b["nom"] = NOMS_EXEMPLE[fam]


def _briques_initiales() -> dict:
    return {
        "charte": {"ident": "charte-ogias", "nom": NOMS_EXEMPLE["charte"], **copy.deepcopy(charte.CHARTE_OGIAS)},
        "adressage": {"ident": "adressage-defaut", "nom": NOMS_EXEMPLE["adressage"],
                      "plages": {f: list(PLAN_DEFAUT[f]) for f in ORDRE_ZONES}, "decalage_modbus": 0},
        "outils": {"ident": "outils-topkapi", "nom": NOMS_EXEMPLE["outils"], "supervision": "TOPKAPI", "ihm": ""},
        "nommage": nommage.brique_exemple(),
    }


def standard_initial() -> dict:
    """Le standard livré (« Exemple OGIAS ») : le comportement d'OGIAS avant les standards, en assemblage de briques."""
    return {
        "ident": IDENT_INITIAL, "nom": NOM_EXEMPLE, "version": 1, "statut": "actif",
        "description": DESCRIPTION_EXEMPLE,
        "briques": {**copy.deepcopy(BRIQUES_FIXES), **_briques_initiales()},
        "cree_le": "", "historique": [],
    }


def chemin() -> str:
    return os.path.join(chemins.dossier_donnees(), "standards_ingenierie.json")


def _maintenant() -> str:
    return time.strftime("%d/%m/%Y %H:%M")


def _charger() -> dict:
    """Contenu complet du fichier ; créé au premier accès avec le seul Standard initial (rien d'autre n'est supposé)."""
    f = chemin()
    if not os.path.exists(f):
        initial = standard_initial()
        initial["cree_le"] = _maintenant()
        donnees = {"standards": [initial], "bibliotheque": {k: [copy.deepcopy(v)] for k, v in _briques_initiales().items()}}
        _ecrire(donnees)
        return donnees
    with open(f, encoding="utf-8") as fh:
        donnees = json.load(fh)
    standards = donnees.get("standards") if isinstance(donnees, dict) else None
    if not isinstance(standards, list) or not standards:
        raise ValueError("Fichier des standards d'ingénierie illisible : aucun écrasement effectué.")
    # Fichier de l'étape 1 (sans bibliothèque) : les briques des standards forment la bibliothèque, sans rien perdre.
    # Charte OGIAS décrite par son seul nom avant les chartes réglables : sa structure est complétée.
    biblio = donnees.get("bibliotheque") if isinstance(donnees.get("bibliotheque"), dict) else {}
    for s in standards:
        b = s.setdefault("briques", {}).setdefault("charte", {"nom": _briques_initiales()["charte"]["nom"]})
        if "ouvrage" not in b and b.get("ident", "charte-ogias") == "charte-ogias":
            b.pop("source", None)
            b.update(ident="charte-ogias", **copy.deepcopy(charte.CHARTE_OGIAS))
    for fam in CHOISISSABLES:
        liste = biblio.setdefault(fam, [])
        if fam == "nommage" and not any(x.get("ident") == nommage.IDENT_EXEMPLE for x in liste):
            liste.insert(0, nommage.brique_exemple())     # fichier d'avant le lot O2 : brique livrée (socle) ajoutée
        for s in standards:
            b = s.get("briques", {}).get(fam)
            if not b:
                continue
            if not b.get("ident"):
                b["ident"] = _briques_initiales()[fam]["ident"] if s.get("ident") == IDENT_INITIAL else _ident(b["nom"], liste)
            if not any(x.get("ident") == b["ident"] for x in liste):
                liste.append({k: copy.deepcopy(v) for k, v in b.items()})
    for s in standards:
        for fam, b in BRIQUES_FIXES.items():
            s.setdefault("briques", {}).setdefault(fam, copy.deepcopy(b)).setdefault("ident", b["ident"])
    donnees["bibliotheque"] = biblio
    _presenter_exemple(donnees)
    return donnees


def _ecrire(donnees: dict) -> None:
    dossier = os.path.dirname(chemin())
    os.makedirs(dossier, exist_ok=True)
    fd, provisoire = tempfile.mkstemp(prefix=".ogias_standards_", suffix=".json", dir=dossier)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump({"version": VERSION_FICHIER, "standards": donnees["standards"],
                       "bibliotheque": donnees["bibliotheque"]}, fh, ensure_ascii=False, indent=2)
            fh.write("\n")
        os.replace(provisoire, chemin())
    finally:
        if os.path.exists(provisoire):
            os.unlink(provisoire)


def lire() -> list[dict]:
    return _charger()["standards"]


def bibliotheque(referentiel: str | None = None) -> dict[str, list[dict]]:
    """Briques VISIBLES dans le périmètre du référentiel (lot 3, genvar/perimetres.py) : briques initiales (socle,
    partout, jamais modifiées) et briques créées pour ce référentiel ; l'Atelier par défaut, qui voit toutes les
    briques d'avant le lot 3. Une brique créée pour un client n'est jamais visible d'un autre."""
    from . import perimetres
    ref = perimetres.exiger_lisible(referentiel)
    return {f: [b for b in liste if perimetre_brique(b) in (perimetres.SOCLE, ref)]
            for f, liste in _charger()["bibliotheque"].items()}


IDENTS_SOCLE = frozenset(b["ident"] for b in _briques_initiales().values())


def perimetre_brique(brique: dict) -> str:
    """« socle » pour une brique initiale, sinon le référentiel pour lequel elle a été créée (« atelier » avant le
    lot 3 : champ `perimetre` absent)."""
    if brique.get("ident") in IDENTS_SOCLE:
        return "socle"
    return str(brique.get("perimetre") or ATELIER)


def du_referentiel(ident: str) -> list[dict]:
    """Standards (conventions de nommage et règles d'ingénierie) d'un référentiel : ceux dont la brique « référentiel »
    le désigne. Un standard appartient à un seul référentiel (lot 2)."""
    return [s for s in lire() if referentiel_du_standard(s) == (ident or ATELIER)]


def ecrire(standards: list[dict]) -> None:
    """Remplace la liste des standards en gardant la bibliothèque (essais, reprise)."""
    donnees = _charger()
    donnees["standards"] = standards
    _ecrire(donnees)


def trouver(ident: str) -> dict | None:
    return next((s for s in lire() if s.get("ident") == ident), None)


# --- Bibliothèque de briques et standards (étape 2) -------------------------------------------------------------

def _ident(nom: str, existants) -> str:
    base = unicodedata.normalize("NFKD", nom).encode("ascii", "ignore").decode().lower()
    base = re.sub(r"[^a-z0-9]+", "-", base).strip("-")[:40] or "element"
    pris = {x.get("ident") for x in existants}
    ident, n = base, 2
    while ident in pris:
        ident, n = f"{base}-{n}", n + 1
    return ident


def _nom(nom, existants, quoi: str) -> str:
    nom = " ".join(str(nom or "").split())
    if not 3 <= len(nom) <= 60:
        raise RegleMetier(f"Nom {quoi} : 3 à 60 caractères.")
    if any(str(x.get("nom", "")).casefold() == nom.casefold() for x in existants):
        raise RegleMetier(f"Un {quoi} porte déjà le nom « {nom} ».")
    return nom


def creer_brique(famille: str, nom: str, contenu: dict, referentiel: str | None = None) -> tuple[dict, list[str]]:
    """Ajoute une brique à la bibliothèque, contrôlée comme une saisie sur un ouvrage. Renvoie (brique, alertes).
    Lot 3 : la brique appartient au périmètre `referentiel` (l'Atelier par défaut) ; le nom est unique parmi les
    briques visibles de ce périmètre, l'identifiant dans toute la bibliothèque."""
    from . import perimetres
    if famille not in CHOISISSABLES:
        raise RegleMetier("Famille de brique inconnue.")
    try:
        ref = perimetres.exiger_inscriptible(referentiel)
    except perimetres.PerimetreRefuse as exc:
        raise RegleMetier(str(exc)) from None
    donnees = _charger()
    liste = donnees["bibliotheque"].setdefault(famille, [])
    quoi = NOMS_BRIQUE[famille]
    nom = _nom(nom, [b for b in liste if perimetre_brique(b) in ("socle", ref)], quoi)
    alertes: list[str] = []
    if famille == "charte":
        brique = {"nom": nom, **charte.controler(contenu)}
        if not charte.est_ogias(brique):
            alertes = [AVIS_CHARTE_CLIENT]
    elif famille == "nommage":
        brique = {"nom": nom, **nommage.controler(contenu)}
    elif famille == "adressage":
        lues = controler_plages(contenu.get("plages"))
        alertes = alertes_plages(lues)
        brique = {"nom": nom, "plages": {f: list(lues[f]) for f in ORDRE_ZONES},
                  "decalage_modbus": controler_decalage(contenu.get("decalage_modbus", 0) or 0)}
    else:
        brique = {"nom": nom, "supervision": " ".join(str(contenu.get("supervision") or "").split())[:60],
                  "ihm": " ".join(str(contenu.get("ihm") or "").split())[:60]}
    brique = {"ident": _ident(nom, liste), **brique, "cree_le": _maintenant()}
    if ref != ATELIER:
        brique["perimetre"] = ref                  # Atelier : champ absent, comme avant le lot 3
    liste.append(brique)
    _ecrire(donnees)
    return brique, alertes


def referentiel_du_standard(standard: dict | None) -> str:
    """Identifiant (registre) du référentiel désigné par un standard, ou par la copie gardée dans un ouvrage ;
    « atelier » pour les standards antérieurs au lot 2 (brique fixe)."""
    b = ((standard or {}).get("briques") or {}).get("referentiel") or {}
    return str(b.get("source") or ATELIER)


def brique_referentiel(ident: str) -> dict:
    """Brique « référentiel » qui désigne le référentiel `ident` du registre. Atelier : la brique fixe d'avant le lot 2,
    à l'identique. Un autre référentiel doit être inscrit et actif (un référentiel archivé ne se choisit plus)."""
    if not ident or ident == ATELIER:
        return copy.deepcopy(BRIQUES_FIXES["referentiel"])
    from . import rattachement
    r = rattachement.exiger_choisissable(ident)
    return {"ident": f"referentiel-{ident}", "nom": f"Référentiel « {r['nom']} »", "source": ident}


def _assembler(donnees: dict, choix: dict, actuel: dict | None = None) -> dict:
    """Briques d'un standard. Référentiel : celui choisi (`choix["referentiel"]`, identifiant du registre) ; à défaut,
    celui du standard révisé (`actuel`, brique gardée telle quelle), sinon l'Atelier."""
    briques = copy.deepcopy(BRIQUES_FIXES)
    voulu = str((choix or {}).get("referentiel") or "")
    if actuel is not None and voulu in ("", referentiel_du_standard(actuel)):
        briques["referentiel"] = copy.deepcopy(actuel["briques"].get("referentiel") or BRIQUES_FIXES["referentiel"])
    else:
        briques["referentiel"] = brique_referentiel(voulu)
    for fam in CHOISISSABLES:
        voulu = (choix or {}).get(fam) or DEFAUTS_CHOIX.get(fam, "")   # charte : fixe avant le 19/11 ; nommage : O2
        b = next((x for x in donnees["bibliotheque"].get(fam, []) if x.get("ident") == voulu), None)
        if b is None:
            raise RegleMetier(f"{FAMILLES[fam]} : choisissez une brique de la bibliothèque.")
        garde = actuel is not None and (actuel.get("briques", {}).get(fam) or {}).get("ident") == voulu
        if not garde and perimetre_brique(b) not in ("socle", referentiel_du_standard({"briques": briques})):
            raise RegleMetier(f"{FAMILLES[fam]} « {b.get('nom', voulu)} » : brique d'un autre référentiel. "
                              "Copiez-la d'abord dans ce référentiel (« copier depuis… »).")
        briques[fam] = {k: copy.deepcopy(v) for k, v in b.items() if k not in ("cree_le", "perimetre", "provenance")}
    # Lot O4 : la charte et le nommage choisis doivent produire ensemble des noms de variables permis (IEC 61131-3,
    # Control Expert) ; sinon le standard est refusé (jamais de transformation silencieuse du repère).
    probleme = nommage.verifier_avec_charte(briques.get("nommage"), briques.get("charte"))
    if probleme:
        raise RegleMetier(probleme)
    return briques


def refus_valeur_liste(segment: str, code) -> str:
    """Lot O5 (décision du 09/12) : refus, en français, d'un code de liste (lieux, types d'ouvrage, listes des
    segments élargis) qui commence par un chiffre alors qu'un standard actif place ce segment en tête du nom des
    variables (repère ou champ du segment en tête du gabarit) ; chaîne vide sinon. Les listes sont communes à tous les
    standards : il suffit d'un standard concerné. Un code déjà présent dans la liste n'est jamais retiré."""
    code = str(code or "").strip()
    if not code or not code[0].isdigit():
        return ""
    for s in lire():
        if s.get("statut") != "actif":
            continue
        b = (s.get("briques") or {}).get("nommage")
        c = (s.get("briques") or {}).get("charte")
        c = None if not c or "ouvrage" not in c or charte.est_ogias(c) else c
        if segment in nommage.segments_en_tete(b, c):
            return (f"{charte.CATALOGUE[segment]['libelle']} « {code} » refusé : ce code commence par un chiffre et, "
                    f"avec le standard « {s.get('nom', s.get('ident'))} », il se placerait en tête du nom des "
                    "variables. Un nom de variable doit commencer par une lettre (IEC 61131-3, Control Expert) ; "
                    "OGIAS ne transforme jamais un repère. Choisissez un code qui commence par une lettre.")
    return ""


def creer_standard(nom: str, description: str, choix: dict) -> dict:
    donnees = _charger()
    nom = _nom(nom, donnees["standards"], "standard")
    standard = {"ident": _ident(nom, donnees["standards"]), "nom": nom, "version": 1, "statut": "actif",
                "description": " ".join(str(description or "").split())[:400],
                "briques": _assembler(donnees, choix), "cree_le": _maintenant(), "historique": []}
    donnees["standards"].append(standard)
    _ecrire(donnees)
    return standard


def reviser_standard(ident: str, choix: dict, description: str, motif: str) -> dict:
    """Nouvelle version d'un standard. Les ouvrages déjà créés gardent leur copie ; OGIAS leur signale l'évolution."""
    donnees = _charger()
    s = next((x for x in donnees["standards"] if x.get("ident") == ident), None)
    if s is None:
        raise RegleMetier("Standard introuvable.")
    motif = " ".join(str(motif or "").split())
    if len(motif) < 5:
        raise RegleMetier("Indiquez le motif de la nouvelle version (5 caractères au moins).")
    briques = _assembler(donnees, choix, s)
    anciennes = {**s["briques"]}
    anciennes.setdefault("nommage", nommage.brique_exemple())     # standard d'avant le lot O2 : nommage d'exemple
    description = " ".join(str(description if description is not None else s.get("description", "")).split())[:400]
    if briques == anciennes and description == s.get("description", ""):
        raise RegleMetier("Aucun changement : la version actuelle est conservée.")
    noms = {f: anciennes[f]["nom"] for f in CHOISISSABLES}
    if briques["referentiel"] != s["briques"].get("referentiel"):
        noms["referentiel"] = s["briques"].get("referentiel", {}).get("nom", "")
    s.setdefault("historique", []).append({"version": s["version"], "jusqu_au": _maintenant(), "motif": motif,
                                           "briques": noms})
    s.update(version=int(s["version"]) + 1, briques=briques, description=description)
    _ecrire(donnees)
    return s


def changer_statut(ident: str, statut: str) -> dict:
    if statut not in STATUTS:
        raise RegleMetier("État inconnu.")
    donnees = _charger()
    s = next((x for x in donnees["standards"] if x.get("ident") == ident), None)
    if s is None:
        raise RegleMetier("Standard introuvable.")
    if statut == "archivé" and not any(x["statut"] == "actif" for x in donnees["standards"] if x is not s):
        raise RegleMetier("Il faut garder au moins un standard actif pour créer des ouvrages.")
    s["statut"] = statut
    _ecrire(donnees)
    return s


def emplois_briques() -> dict[str, int]:
    """Nombre de standards (version actuelle) qui emploient chaque brique, par identifiant « famille:ident »."""
    compte: dict[str, int] = {}
    for s in lire():
        for fam in CHOISISSABLES:
            cle = f"{fam}:{s['briques'].get(fam, {}).get('ident', DEFAUTS_CHOIX.get(fam, ''))}"
            compte[cle] = compte.get(cle, 0) + 1
    return compte


# --- Ouvrage -----------------------------------------------------------------------------------------------------

def reference(standard: dict) -> dict:
    """Ce que l'ouvrage garde de son standard : qui, quelle version, quand, et les réglages copiés."""
    return {"ident": standard["ident"], "nom": standard["nom"], "version": standard["version"],
            "applique_le": _maintenant(), "briques": copy.deepcopy(standard["briques"])}


def appliquer(session, standard: dict) -> list[str]:
    """Copie les réglages du standard dans l'ouvrage de la session : à la création, ou plus tard à la demande (après
    aperçu). Tout ou rien. Les adresses déjà validées ne bougent jamais (règle du plan mémoire). Le référentiel métier
    et la charte n'ont qu'une brique : rien à copier. Renvoie les alertes non bloquantes."""
    b = standard["briques"]
    avant = copy.deepcopy(session.ouvrage)
    try:
        alertes = session.definir_plages({f: tuple(v) for f, v in b["adressage"]["plages"].items()})
        session.declarer_protocole(True, int(b["adressage"].get("decalage_modbus", 0) or 0))
        session.ouvrage.supervision = b["outils"].get("supervision", "")
        session.ouvrage.ihm = b["outils"].get("ihm", "")
        session.ouvrage.standard = reference(standard)
    except Exception:
        session.ouvrage = avant
        raise
    return alertes


def ecarts(ouvrage, briques: dict | None = None) -> list[str]:
    """Différences entre les réglages actuels de l'ouvrage et des briques : par défaut celles copiées de son standard
    (modifications locales) ; sinon celles d'un standard à appliquer (aperçu de ce qui changerait)."""
    if briques is None:
        briques = (getattr(ouvrage, "standard", None) or {}).get("briques")
    if not briques:
        return []
    from .modele import zone
    b = briques
    sortie = []
    for f in ORDRE_ZONES:
        attendu = tuple(b["adressage"]["plages"].get(f, ()))
        if attendu and zone(ouvrage, f) != attendu:
            sortie.append(f"Plage {f} : %MW{zone(ouvrage, f)[0]} à %MW{zone(ouvrage, f)[1]} "
                          f"(standard : %MW{attendu[0]} à %MW{attendu[1]})")
    if int(ouvrage.decalage_modbus or 0) != int(b["adressage"].get("decalage_modbus", 0) or 0):
        sortie.append(f"Décalage Modbus : {ouvrage.decalage_modbus} (standard : {b['adressage'].get('decalage_modbus', 0)})")
    nm = nommage.brique_exemple()                  # lot O2 : standard ou ouvrage sans brique = nommage d'exemple
    a_nm = (getattr(ouvrage, "standard", None) or {}).get("briques", {}).get("nommage") or nm
    b_nm = b.get("nommage") or nm
    if {k: a_nm.get(k) for k in nommage.STRUCTURE} != {k: b_nm.get(k) for k in nommage.STRUCTURE}:
        sortie.append(f"Nommage des variables : {a_nm.get('nom', '')} (standard : {b_nm.get('nom', '')})")
    for champ, nom in (("supervision", "Supervision"), ("ihm", "IHM")):
        if (getattr(ouvrage, champ, "") or "") != (b["outils"].get(champ, "") or ""):
            sortie.append(f"{nom} : {getattr(ouvrage, champ, '') or 'aucune'} (standard : {b['outils'].get(champ, '') or 'aucune'})")
    from .rattachement import ident_de, reference_effective
    if ident_de(ouvrage) != referentiel_du_standard({"briques": b}):   # lot 2 : jamais aligné en silence (migration)
        sortie.append(f"Référentiel : {reference_effective(ouvrage).get('nom') or ident_de(ouvrage)} "
                      f"(standard : {(b.get('referentiel') or {}).get('nom', '')})")
    return sortie


def utilisation() -> dict[str, int]:
    """Nombre d'ouvrages enregistrés par standard (identifiant ; « » pour les ouvrages créés avant les standards)."""
    from . import projets
    from .modele import Ouvrage
    compte: dict[str, int] = {}
    for f in projets.lister():
        if f.erreur:
            continue
        try:
            ident = (Ouvrage.ouvrir(f.chemin).standard or {}).get("ident", "")
        except Exception:                                     # noqa: BLE001 — fichier illisible : non compté
            continue
        compte[ident] = compte.get(ident, 0) + 1
    return compte


# --- Copie explicite d'une brique entre périmètres (lot 3) ------------------------------------------------------

def _brique_source(element: str, source: str) -> tuple[str, dict]:
    famille, _, ident = str(element).partition(":")
    if famille not in CHOISISSABLES or not ident:
        raise RegleMetier("Brique à copier : « famille:identifiant » (charte, adressage, outils ou nommage).")
    b = next((x for x in bibliotheque(source).get(famille, []) if x.get("ident") == ident), None)
    if b is None:
        raise RegleMetier(f"Brique « {ident} » absente du périmètre source.")
    return famille, b


def apercu_copie(source: str, element: str, cible: str, base: str | None = None) -> dict:
    """Aperçu de la copie d'une brique d'un périmètre vers un autre (rien n'est modifié). Une brique ne se modifie
    jamais : une brique de même nom dans la cible bloque la copie (pas de remplacement)."""
    from . import perimetres
    src = perimetres.exiger_lisible(source, base)
    dst = perimetres.exiger_inscriptible(cible, base)
    if src == dst:
        raise perimetres.PerimetreRefuse("La source et la cible de la copie sont le même périmètre.")
    famille, b = _brique_source(element, src)
    contenu = {k: v for k, v in b.items() if k not in ("ident", "cree_le", "perimetre", "provenance")}
    e_src = perimetres.empreinte_element(contenu)
    presentes = [x for x in bibliotheque(dst).get(famille, [])
                 if str(x.get("nom", "")).casefold() == str(b.get("nom", "")).casefold()]
    return {"categorie": "briques_standards", "source": src, "source_nom": perimetres.nom_perimetre(src, base),
            "cible": dst, "cible_nom": perimetres.nom_perimetre(dst, base), "element": copy.deepcopy(b),
            "empreinte_source": e_src, "existe": bool(presentes),
            "conflit_socle": perimetre_brique(b) == "socle",
            "elements_cible": [{"ident": x["ident"], "nom": x.get("nom", ""),
                                "empreinte": perimetres.empreinte_element(
                                    {k: v for k, v in x.items() if k not in ("ident", "cree_le", "perimetre",
                                                                              "provenance")}),
                                "identique": False} for x in presentes]}


def copier_depuis(source: str, element: str, cible: str, *, remplacer: bool = False, empreinte_cible: str = "",
                  auteur: str = "", motif: str = "", base: str | None = None) -> dict:
    """Copie EXPLICITE d'une brique (charte, plan d'adressage, chaîne d'outils) vers un autre périmètre : nouvelle
    brique, nouvel identifiant, même contenu, provenance enregistrée. Aucun standard n'est modifié."""
    from . import perimetres
    with perimetres.operation(cible, base) as dst:
        ap = apercu_copie(source, element, dst, base)
        if ap["conflit_socle"]:
            raise perimetres.CopieRefusee("Brique livrée (socle) : elle est visible partout, la copie est inutile.", ap)
        if ap["existe"]:
            raise perimetres.CopieRefusee(f"« {ap['cible_nom']} » a déjà une brique de ce nom ; une brique ne se "
                                          "remplace jamais (créez-en une autre).", ap)
        famille = str(element).split(":", 1)[0]
        donnees = _charger()
        liste = donnees["bibliotheque"].setdefault(famille, [])
        b = ap["element"]
        prov = perimetres.provenance(ap["source"], b["ident"], ap["empreinte_source"], auteur, motif, base)
        copie = {"ident": _ident(b["nom"], liste),
                 **{k: copy.deepcopy(v) for k, v in b.items() if k not in ("ident", "cree_le", "perimetre",
                                                                           "provenance")},
                 "cree_le": _maintenant(), "provenance": prov}
        if dst != ATELIER:
            copie["perimetre"] = dst
        liste.append(copie)
        _ecrire(donnees)
    perimetres.tracer_copie(dst, "briques_standards", prov, copie["nom"], base)
    return copie
