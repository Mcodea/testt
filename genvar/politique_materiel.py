"""Politique de sélection des matériels par référentiel client (lot 3b, décision de l'utilisateur du 06/12/2026).

Quatre statuts, configurables par référentiel client, pour une gamme (automate) et, facultativement, pour une
référence de son catalogue (carte d'E/S, processeur, alimentation, module de communication) :

- **Préférée** : proposée en priorité (classement des listes, carte retenue par défaut dans la proposition) ;
- **Autorisée** : disponible normalement. C'est le statut de TOUT ce qui n'a pas d'entrée : par défaut, toutes les
  gammes compatibles livrées avec OGIAS sont autorisées, aucune exclusion arbitraire ;
- **Déconseillée** : la sélection reste possible, avec un avertissement (rendu à l'API, visible dans la recette) ;
- **Interdite** : la sélection est refusée pour une NOUVELLE affectation (choix ou changement volontaire de la gamme
  d'un ouvrage, d'une carte, d'un processeur…). Jamais rétroactive : un ouvrage existant garde sa gamme et son
  matériel, se rouvre, se régénère et s'exporte à l'identique ; l'écart est seulement SIGNALÉ (règle R-MAT-01).

Principes
- Le catalogue universel OGIAS (gammes livrées, gammes déclarées du périmètre) reste en lecture seule : la politique
  ne supprime ni ne masque aucune gamme. La COMPATIBILITÉ TECHNIQUE (gamme décrite dans OGIAS pour ce référentiel,
  référence présente dans le catalogue de la gamme) est distincte de l'AUTORISATION par le client : une entrée
  « Préférée » sur une gamme non décrite n'est jamais proposée.
- La politique fait partie du CONTENU VERSIONNÉ du référentiel : clé facultative `politique_materiel` du référentiel
  des modèles (`referentiel_modeles.json`). Elle suit donc le cycle brouillon, validation, publication, révisions
  immuables, empreintes, copies et packages, sans aucun changement de format : un référentiel sans cette clé est
  « tout autorisé » et ses octets ne changent pas.
- Un ouvrage applique la politique de SA révision de référence (rattachement, lot 2), jamais celle d'un autre
  référentiel ni une révision plus récente qu'il n'a pas adoptée. Les moteurs de génération ne lisent jamais la
  politique : une génération ne dépend que du contenu figé de l'ouvrage (reproductibilité).
- Le masquage d'une gamme est une PRÉFÉRENCE D'AFFICHAGE locale au poste (`preferences_affichage.json`), indépendante
  du statut, hors du référentiel, sans effet sur les contrôles ni sur les générations.

Format (dans le référentiel des modèles) :
    "politique_materiel": {"version": 1, "regles": [
        {"gamme": "M580", "reference": "", "statut": "interdite", "motif": "Standard 2027 : M340 seulement"},
        {"gamme": "M340", "reference": "BMX DDI 1602", "statut": "preferee", "motif": ""}]}
"""
from __future__ import annotations

import copy
import re
import unicodedata
from typing import Any

CLE = "politique_materiel"
VERSION = 1
VERSIONS_LUES = (1,)
PREFEREE, AUTORISEE, DECONSEILLEE, INTERDITE = "preferee", "autorisee", "deconseillee", "interdite"
STATUTS = (PREFEREE, AUTORISEE, DECONSEILLEE, INTERDITE)            # ordre de classement des propositions
LIBELLES = {PREFEREE: "Préférée", AUTORISEE: "Autorisée", DECONSEILLEE: "Déconseillée", INTERDITE: "Interdite"}
RANG = {s: i for i, s in enumerate(STATUTS)}
MOTIF_MAX = 200
CHAMPS_REGLE = ("gamme", "reference", "statut", "motif")
# Gammes livrées décrites par le code des moteurs (catalogues materiel_*.json) ; les autres gammes livrées et les
# gammes déclarées viennent de genvar/gammes_materiel.py.
GAMMES_CODE = {"M340": ("Modicon M340", "Schneider Electric"), "M580": ("Modicon M580", "Schneider Electric"),
               "STB": ("Advantys STB", "Schneider Electric"), "S4W": ("SOFREL S4W", "LACROIX Sofrel")}
FICHIER_PREFERENCES = "preferences_affichage.json"
ETAPE = "Liste des E/S et matériel"


class PolitiqueRefusee(ValueError):
    """Modification de la politique refusée ; rien n'a été modifié. Le message s'affiche tel quel."""


def _compact(texte: Any) -> str:
    return re.sub(r"\s+", "", str(texte or "")).upper()


def _sans_accents(texte: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texte) if unicodedata.category(c) != "Mn")


def normaliser_statut(valeur: Any) -> str:
    """Identifiant du statut (« preferee »…) depuis l'identifiant ou le libellé, casse et accents ignorés."""
    v = _sans_accents(str(valeur or "").strip().lower())
    for s in STATUTS:
        if v in (s, _sans_accents(LIBELLES[s].lower())):
            return s
    raise PolitiqueRefusee(f"Statut « {valeur} » inconnu : {', '.join(LIBELLES.values())}.")


def _motif(valeur: Any) -> str:
    texte = str(valeur if valeur is not None else "")
    if re.search(r"[\x00-\x1f\x7f]", texte):
        raise PolitiqueRefusee("Motif : une seule ligne, sans caractère de contrôle.")
    texte = " ".join(texte.split())
    if len(texte) > MOTIF_MAX:
        raise PolitiqueRefusee(f"Motif : {MOTIF_MAX} caractères au plus.")
    return texte


# =============================================================================================== compatibilité technique
def gammes_compatibles(referentiel: str | None = None) -> list[dict]:
    """Gammes TECHNIQUEMENT décrites dans OGIAS pour le référentiel `referentiel` (l'Atelier par défaut) : gammes
    livrées (socle, partout) puis gammes déclarées de son périmètre, jamais celles d'un autre. La politique de
    sélection ne retire rien de cette liste : elle classe, avertit ou refuse une nouvelle affectation."""
    from . import gammes_materiel as gm
    sortie = [{"code": code, "nom": nom, "constructeur": constructeur, "livree": True, "origine": "socle"}
              for code, (nom, constructeur) in GAMMES_CODE.items()]
    try:
        gammes = gm.toutes(referentiel)
    except ValueError:                                  # périmètre illisible ou inconnu : le socle seul
        gammes = gm.livrees()
    for g in gammes:
        sortie.append({"code": g["code"], "nom": g.get("nom", ""), "constructeur": g.get("constructeur", ""),
                       "livree": bool(g.get("livree")), "origine": "socle" if g.get("livree") else "référentiel"})
    return sortie


def _gamme_connue(code: Any, referentiel: str | None) -> dict | None:
    c = _compact(code)
    return next((g for g in gammes_compatibles(referentiel) if _compact(g["code"]) == c), None) if c else None


def references_gamme(code: str, referentiel: str | None = None) -> list[dict]:
    """Références du catalogue de la gamme `code` : [{reference, role, nature}] (cartes d'E/S, processeurs,
    alimentations, modules de communication). Liste vide si la gamme n'est pas décrite ou si son catalogue est
    illisible (rien n'est deviné)."""
    from . import gammes_materiel as gm, materiel
    sortie: list[dict] = []

    def ajouter(ref, role, nature=""):
        if ref and not any(_compact(x["reference"]) == _compact(ref) for x in sortie):
            sortie.append({"reference": ref, "role": role, "nature": nature})
    try:
        if code in ("M340", "M580"):
            cat = materiel.catalogue()
            for c in cat["cartes"]:
                ajouter(c["reference"], "carte", c["nature"])
            for p in cat.get("processeurs", {}).get(code, []):
                ajouter(p["reference"], "processeur")
            for a in cat.get("alimentations", []):
                ajouter(a["reference"], "alimentation")
            for m in cat.get("communication", {}).get(code, []):
                ajouter(m["reference"], "communication")
        elif code == "STB":
            for c in materiel.catalogue_stb()["cartes"]:
                ajouter(c["reference"], "carte", c["nature"])
        elif code == "S4W":
            nature = {"DI": "ET", "DO": "ST", "AI": "EA", "AO": "SA"}
            for m in materiel.catalogue_s4w()["modules_es"]:
                ajouter(m["designation"], "carte", next((n for k, n in nature.items() if m.get(k)), ""))
        else:
            g = gm.par_code(code, referentiel)
            if g is not None:
                for c in g.get("cartes", []):
                    ajouter(c["reference"], "carte", c["nature"])
                for p in g.get("processeurs", []):
                    ajouter(p["reference"], "processeur")
                for a in g.get("alimentations", []):
                    ajouter(a["reference"], "alimentation")
    except (materiel.CatalogueMaterielErreur, ValueError, KeyError, TypeError):
        return []
    return sortie


# =============================================================================================== forme et contrôles
def regles(politique: Any) -> list[dict]:
    """Règles d'une politique (liste vide si absente ou mal formée : tout est alors autorisé)."""
    if not isinstance(politique, dict) or not isinstance(politique.get("regles"), list):
        return []
    return [r for r in politique["regles"] if isinstance(r, dict)]


def de_modeles(modeles: Any) -> dict | None:
    """Politique portée par un référentiel des modèles (None si aucune : tout autorisé)."""
    return modeles.get(CLE) if isinstance(modeles, dict) else None


def controler_forme(politique: Any) -> list[str]:
    """Erreurs bloquantes (validation du brouillon) : structure, version, statuts, doublons."""
    if politique is None:
        return []
    if not isinstance(politique, dict) or not isinstance(politique.get("regles"), list):
        return ["Politique de sélection des matériels : objet {version, regles} attendu."]
    erreurs = []
    if politique.get("version") not in VERSIONS_LUES:
        erreurs.append(f"Politique de sélection des matériels : version {politique.get('version')!r} inconnue.")
    vues: set[tuple[str, str]] = set()
    for i, r in enumerate(politique["regles"], start=1):
        if not isinstance(r, dict) or not isinstance(r.get("gamme"), str) or not r.get("gamme", "").strip():
            erreurs.append(f"Politique de sélection, règle {i} : gamme obligatoire.")
            continue
        nom = r["gamme"] + (f" / {r['reference']}" if r.get("reference") else "")
        if not isinstance(r.get("reference", ""), str) or not isinstance(r.get("motif", ""), str):
            erreurs.append(f"Politique de sélection, {nom} : référence et motif sont des textes.")
            continue
        if r.get("statut") not in STATUTS:
            erreurs.append(f"Politique de sélection, {nom} : statut « {r.get('statut')} » inconnu "
                           f"({', '.join(STATUTS)}).")
        if len(r.get("motif", "")) > MOTIF_MAX:
            erreurs.append(f"Politique de sélection, {nom} : motif de plus de {MOTIF_MAX} caractères.")
        cle = (_compact(r["gamme"]), _compact(r.get("reference", "")))
        if cle in vues:
            erreurs.append(f"Politique de sélection, {nom} : déclarée deux fois (doublon).")
        vues.add(cle)
    return erreurs


def controler(politique: Any, referentiel: str | None = None) -> tuple[list[str], list[str]]:
    """(erreurs, alertes) de la politique d'un brouillon. Une gamme ou une référence inconnue du catalogue et du
    périmètre est une ALERTE : l'entrée reste sans effet (rien n'est proposé ni refusé sur une gamme non décrite)."""
    erreurs = controler_forme(politique)
    alertes = []
    if politique is not None and not erreurs:
        codes = {_compact(g["code"]): g["code"] for g in gammes_compatibles(referentiel)}
        for r in regles(politique):
            code = codes.get(_compact(r["gamme"]))
            if code is None:
                alertes.append(f"Politique de sélection : gamme {r['gamme']} non décrite pour ce référentiel "
                               "(gamme d'un autre périmètre ou supprimée) ; l'entrée reste sans effet.")
            elif r.get("reference") and not any(_compact(x["reference"]) == _compact(r["reference"])
                                                for x in references_gamme(code, referentiel)):
                alertes.append(f"Politique de sélection : référence {r['reference']} absente du catalogue de la "
                               f"gamme {code} ; l'entrée reste sans effet.")
    return erreurs, alertes


def differences(avant: Any, apres: Any) -> list[dict]:
    """Écarts de politique entre deux référentiels des modèles (aperçu du brouillon, au format du dépôt)."""
    def table(modeles):
        return {(_compact(r["gamme"]), _compact(r.get("reference", ""))): r for r in regles(de_modeles(modeles))}
    a, b = table(avant), table(apres)
    sortie = []
    for cle in sorted(set(a) | set(b)):
        x, y = a.get(cle), b.get(cle)
        r = y or x or {}
        ident = r.get("gamme", "") + (f" / {r['reference']}" if r.get("reference") else "")
        if x == y:
            continue
        action = "ajout" if x is None else "suppression" if y is None else "modification"
        champs = {c: [(x or {}).get(c), (y or {}).get(c)] for c in ("statut", "motif")
                  if (x or {}).get(c) != (y or {}).get(c)}
        sortie.append({"objet": "politique de sélection", "id": ident, "action": action, "champs": champs,
                       "consequence": "Nouvelles affectations seulement : les ouvrages existants conservent leur "
                                      "matériel ; un écart est signalé par la recette (R-MAT-01)."})
    return sortie


# =============================================================================================== édition du brouillon
def appliquer(donnees: dict, gamme: str, statut: Any, motif: Any = "", reference: str = "",
              referentiel: str | None = None) -> tuple[dict, str]:
    """Copie des données d'un brouillon avec la règle (gamme, référence) au statut demandé, et le libellé du journal.
    « Autorisée » retire l'entrée (absence = autorisée) ; une politique vide disparaît du contenu, qui redevient
    identique à l'octet à un référentiel sans politique. Contrôles : statut valide, gamme décrite pour ce
    référentiel (catalogue livré ou périmètre), référence présente dans le catalogue de la gamme, motif."""
    statut = normaliser_statut(statut)
    g = _gamme_connue(gamme, referentiel)
    if g is None:
        raise PolitiqueRefusee(f"Gamme « {gamme} » inconnue : ni livrée avec OGIAS, ni déclarée pour ce référentiel.")
    code, ref = g["code"], ""
    if str(reference or "").strip():
        trouvee = next((x for x in references_gamme(code, referentiel)
                        if _compact(x["reference"]) == _compact(reference)), None)
        if trouvee is None:
            raise PolitiqueRefusee(f"Référence « {reference} » absente du catalogue de la gamme {code}.")
        ref = trouvee["reference"]
    texte = _motif(motif)
    d = copy.deepcopy(donnees)
    mod = d.setdefault("modeles", {})
    if controler_forme(mod.get(CLE)):
        raise PolitiqueRefusee("Politique de sélection du brouillon mal formée : corrigez-la d'abord (contrôles).")
    cle = (_compact(code), _compact(ref))
    garder = [r for r in regles(mod.get(CLE)) if (_compact(r["gamme"]), _compact(r.get("reference", ""))) != cle]
    if statut != AUTORISEE:
        garder.append({"gamme": code, "reference": ref, "statut": statut, "motif": texte})
    garder.sort(key=lambda r: (_compact(r["gamme"]), _compact(r.get("reference", ""))))
    if garder:
        mod[CLE] = {"version": VERSION, "regles": garder}
    else:
        mod.pop(CLE, None)
    return d, f"politique de sélection : {code}{' / ' + ref if ref else ''} → {LIBELLES[statut]}"


def modifier_brouillon(depot, gamme: str, statut: Any, motif: Any = "", reference: str = "") -> dict:
    """Range la règle dans le brouillon du référentiel (`Depot`) ; refus si le référentiel est archivé ou sans
    brouillon. Renvoie la règle effective. La révision publiée n'est jamais écrite ici."""
    from .referentiel_depot import DepotRefuse
    try:
        depot._exiger_actif()
    except DepotRefuse as exc:
        raise PolitiqueRefusee(f"Politique de sélection non modifiable : {exc}") from None
    b = depot.brouillon()
    if b is None:
        raise PolitiqueRefusee("Référentiel en lecture seule : créez d'abord un brouillon (la politique de sélection "
                               "est versionnée avec le référentiel).")
    donnees, libelle = appliquer(b["donnees"], gamme, statut, motif, reference, depot.referentiel)
    depot.remplacer_donnees(donnees, libelle)
    g = _gamme_connue(gamme, depot.referentiel) or {"code": str(gamme)}     # connue : `appliquer` l'a contrôlée
    code = g["code"]
    return {"gamme": code, "reference": str(reference or "").strip(),
            **statut_de(de_modeles(donnees["modeles"]), code, reference)}


# =============================================================================================== lecture
def statut_de(politique: Any, gamme: str, reference: str = "") -> dict:
    """Statut d'une gamme (reference vide) ou d'une référence de la gamme dans une politique ; absence = autorisée.
    Le statut d'une référence est le sien seul : une carte d'une gamme interdite reste autorisée pour la maintenance
    d'un ouvrage existant (c'est le choix de la GAMME qui est refusé)."""
    cle = (_compact(gamme), _compact(reference))
    r = next((x for x in regles(politique) if (_compact(x["gamme"]), _compact(x.get("reference", ""))) == cle), None)
    s = r["statut"] if r is not None and r.get("statut") in STATUTS else AUTORISEE
    return {"statut": s, "libelle": LIBELLES[s], "motif": str((r or {}).get("motif", "")), "explicite": r is not None}


def du_depot(depot, source: Any = "publie") -> dict | None:
    """Politique d'un référentiel : révision publiée en service (« publie »), brouillon (« brouillon ») ou révision
    numérotée (entier ou « R<n> »)."""
    if source == "brouillon":
        b = depot.brouillon()
        return de_modeles(b["donnees"]["modeles"]) if b is not None else None
    if isinstance(source, int) or str(source).upper().startswith("R"):
        n = source if isinstance(source, int) else int(str(source)[1:])
        return de_modeles(depot.revision(n)["donnees"]["modeles"])
    return de_modeles(depot.publie()["modeles"])


def politique_de_session(session) -> dict:
    """Politique applicable à l'ouvrage ouvert : celle de SA révision de référence (lot 2), jamais une autre. Si la
    révision de référence n'est pas identifiable (ouvrage antérieur au lot 2, adoption partielle, cycle non démarré),
    celle du référentiel de l'ouvrage en service. {politique, referentiel, revision, source}."""
    from . import rattachement as ra
    from .referentiel_depot import DepotRefuse
    from .session import RegleMetier
    ident = session._ident_ouvrage()
    ref = ra.reference_effective(session.ouvrage)
    revision = ref.get("revision")
    cle: tuple = (ident, revision, ref.get("empreinte", ""))
    cache = getattr(session, "_cache_politique", None)
    if revision is not None:
        if cache and cache[0] == cle:
            return cache[1]
        try:
            pol = de_modeles(ra.depot(ident).revision(int(revision))["donnees"]["modeles"])
            r = {"politique": pol, "referentiel": ident, "revision": int(revision),
                 "source": f"révision R{int(revision):04d}"}
            session._cache_politique = (cle, r)
            return r
        except (DepotRefuse, RegleMetier, ValueError, OSError, KeyError):
            pass                                        # révision absente ou altérée : signalée par le rattachement
    if session._referentiel == ident and not getattr(session, "_edition_brouillon", False):
        modeles = session.modeles
    else:
        modeles = ra.charger(ident)[1]
    return {"politique": de_modeles(modeles), "referentiel": ident, "revision": None,
            "source": "référentiel en service (révision de référence non identifiée)"}


def politique_gamme(session, gamme: str, reference: str = "") -> dict:
    """FONCTION UNIQUE de décision : statut, libellé et motif de la gamme (ou d'une référence de la gamme) pour
    l'ouvrage ouvert, selon la politique de sa révision de référence ; compatibilité technique à part."""
    p = politique_de_session(session)
    ident = p["referentiel"]
    g = _gamme_connue(gamme, ident)
    compatible = g is not None and (not str(reference or "").strip() or any(
        _compact(x["reference"]) == _compact(reference) for x in references_gamme(g["code"], ident)))
    return {"gamme": g["code"] if g else str(gamme or ""), "reference": str(reference or "").strip(),
            **statut_de(p["politique"], g["code"] if g else str(gamme or ""), reference),
            "compatible": compatible, "referentiel": ident, "revision": p["revision"], "source": p["source"]}


def _nom_referentiel(ident: str) -> str:
    from . import rattachement as ra
    try:
        return ra.entree(ident)["nom"]
    except Exception:                                   # noqa: BLE001 — message seulement
        return ident


def controler_affectation(session, gamme: str, reference: str = "", objet: str = "") -> str:
    """Contrôle d'une NOUVELLE affectation (choix ou changement volontaire) : RegleMetier si interdite, texte de
    l'avertissement si déconseillée, "" sinon. Jamais appelé pour rouvrir, régénérer ou exporter un ouvrage."""
    from .session import RegleMetier
    e = politique_gamme(session, gamme, reference)
    if e["statut"] not in (INTERDITE, DECONSEILLEE):
        return ""
    quoi = objet or (f"La référence {e['reference']} de la gamme {e['gamme']}" if e["reference"]
                     else f"La gamme {e['gamme']}")
    origine = f"par le standard du référentiel « {_nom_referentiel(e['referentiel'])} » ({e['source']})"
    motif = f" Motif : {e['motif'].rstrip('.')}." if e["motif"] else ""
    if e["statut"] == INTERDITE:
        raise RegleMetier(f"{quoi} est interdite {origine} pour une nouvelle affectation.{motif} Les ouvrages "
                          "existants qui l'emploient sont conservés ; choisissez une gamme ou une référence autorisée.")
    return f"{quoi} est déconseillée {origine}.{motif} Sélection conservée : vérifiez qu'elle est justifiée."


# =============================================================================================== classement
def _cle_classement(x: dict) -> tuple:
    return (not x["compatible"], RANG[x["statut"]], str(x["code"]))


def selection_gammes(session, automates: list[str] | None = None) -> dict:
    """Gammes avec compatibilité technique et statut, classées (compatibles d'abord, puis Préférée, Autorisée,
    Déconseillée, Interdite). `propositions` : gammes compatibles et non interdites, dans cet ordre (une gamme non
    décrite n'est jamais proposée, même préférée). `affichees` : propositions moins les gammes masquées par la
    préférence d'affichage du poste (filtre d'affichage seulement). `automates` (sources d'acquisition de la fiche)
    reçoit la même annotation."""
    from . import materiel
    p = politique_de_session(session)
    ident = p["referentiel"]
    masquees = set(gammes_masquees(ident))
    items = []
    for g in gammes_compatibles(ident):
        st = statut_de(p["politique"], g["code"])
        items.append({**g, "compatible": True, **st, "selectionnable": st["statut"] != INTERDITE,
                      "masquee": g["code"] in masquees})
    connus = {_compact(x["code"]) for x in items}
    for r in regles(p["politique"]):
        if not r.get("reference") and _compact(r["gamme"]) not in connus:
            items.append({"code": r["gamme"], "nom": "", "constructeur": "", "livree": False, "origine": "politique",
                          "compatible": False, **statut_de(p["politique"], r["gamme"]), "selectionnable": False,
                          "masquee": r["gamme"] in masquees,
                          "incompatibilite": "Gamme non décrite dans OGIAS pour ce référentiel : jamais proposée."})
            connus.add(_compact(r["gamme"]))
    items.sort(key=_cle_classement)
    propositions = [x["code"] for x in items if x["compatible"] and x["statut"] != INTERDITE]
    sortie = {"referentiel": ident, "revision": p["revision"], "source": p["source"], "gammes": items,
              "propositions": propositions,
              "affichees": [c for c in propositions if c not in masquees], "masquees": sorted(masquees)}
    if automates is not None:
        autos = []
        for a in automates:
            code = materiel.gamme(a, ident)
            st = statut_de(p["politique"], code) if code else statut_de(None, "")
            autos.append({"automate": a, "gamme": code or "", "compatible": bool(code), **st,
                          "selectionnable": bool(code) and st["statut"] != INTERDITE,
                          "masquee": bool(code) and code in masquees})
        autos.sort(key=lambda x: (not x["compatible"], RANG[x["statut"]]))
        sortie["automates"] = autos
        sortie["propositions_automates"] = [x["automate"] for x in autos if x["selectionnable"]]
    return sortie


def selection_references(session) -> dict:
    """Références du catalogue de la gamme de l'ouvrage, annotées de leur statut et classées (Préférée d'abord)."""
    from . import materiel
    p = politique_de_session(session)
    ident = p["referentiel"]
    code = materiel.gamme(session.ouvrage.automate, ident)
    refs = []
    for x in references_gamme(code, ident) if code else []:
        st = statut_de(p["politique"], code, x["reference"])
        refs.append({**x, **st, "compatible": True, "selectionnable": st["statut"] != INTERDITE})
    ordre_role = {"carte": 0, "processeur": 1, "alimentation": 2, "communication": 3}
    refs.sort(key=lambda x: (ordre_role.get(x["role"], 9), RANG[x["statut"]]))
    return {"gamme": code or "", "referentiel": ident, "revision": p["revision"], "source": p["source"],
            "references": refs}


def cartes_preferees(session, plateforme: str, cartes: dict) -> dict:
    """{nature: référence} des cartes PRÉFÉRÉES de la gamme (présentes dans son catalogue `cartes`), pour les
    natures sans choix explicite ; la première dans l'ordre du catalogue si plusieurs. {} sans politique."""
    pol = politique_de_session(session)["politique"]
    if not regles(pol):
        return {}
    sortie: dict[str, str] = {}
    for ref, c in cartes.items():
        if c.get("nature") and c["nature"] not in sortie and statut_de(pol, plateforme, ref)["statut"] == PREFEREE:
            sortie[c["nature"]] = ref
    return sortie


# =============================================================================================== contrôle qualité
def ecarts(session) -> list:
    """Anomalies R-MAT-01 (ALERTES, jamais bloquantes) : gamme ou références de l'ouvrage déconseillées ou interdites
    par la politique de SA révision de référence. N'empêche ni la consultation, ni la maintenance, ni un export."""
    from . import materiel
    from .modele import Anomalie
    p = politique_de_session(session)
    if not regles(p["politique"]):
        return []
    o, ident = session.ouvrage, p["referentiel"]
    code = materiel.gamme(o.automate, ident)
    if not code:
        return []
    nom = _nom_referentiel(ident)
    sortie = []

    def signaler(st, quoi, detail=""):
        if st["statut"] in (INTERDITE, DECONSEILLEE):
            motif = f" Motif : {st['motif'].rstrip('.')}." if st["motif"] else ""
            sortie.append(Anomalie(
                "Alerte", "Matériel", f"{quoi} {st['libelle'].lower()} par le standard du référentiel « {nom} » "
                f"({p['source']}){detail}.{motif} Ouvrage conservé tel quel ; nouvelle affectation "
                f"{'refusée' if st['statut'] == INTERDITE else 'avec avertissement'}.", "", ETAPE, "R-MAT-01"))
    signaler(statut_de(p["politique"], code), f"Gamme {code} ({o.automate})")
    cfg = o.materiel_config or {}
    vues: dict[str, list] = {}
    for m in o.modules:
        if m.reference:
            vues.setdefault(_compact(m.reference), [m.reference, 0])[1] += 1
    for ref in [cfg.get("processeur"), cfg.get("alimentation"), *(cfg.get("communication") or [])]:
        if ref:
            vues.setdefault(_compact(ref), [ref, 0])[1] += 1
    for _c, (ref, n) in sorted(vues.items()):
        signaler(statut_de(p["politique"], code, ref), f"Référence {ref}", f", employée {n} fois")
    return sortie


# =============================================================================================== préférence d'affichage
def _stockage():
    from . import chemins
    from .stockage import StockageLocal
    return StockageLocal(chemins.dossier_donnees())


def _preferences() -> dict:
    st = _stockage()
    try:
        d = st.lire_json(FICHIER_PREFERENCES) if st.existe(FICHIER_PREFERENCES) else {}
    except (OSError, ValueError):
        d = {}
    return d if isinstance(d, dict) else {}


def gammes_masquees(referentiel: str | None = None) -> list[str]:
    """Gammes masquées à l'affichage sur ce poste pour le référentiel (préférence locale, hors référentiel)."""
    from .perimetres import normaliser
    valeur = _preferences().get("gammes_masquees", {})
    liste = valeur.get(normaliser(referentiel), []) if isinstance(valeur, dict) else []
    return [str(x) for x in liste if isinstance(x, str)]


def masquer(gamme: str, masquee: bool = True, referentiel: str | None = None) -> list[str]:
    """Masque (ou réaffiche) une gamme dans les listes de ce poste. Préférence d'affichage seulement : le statut,
    la politique du référentiel, les contrôles et les générations ne changent pas."""
    from .perimetres import normaliser
    ident = normaliser(referentiel)
    g = _gamme_connue(gamme, ident)
    if g is None:
        raise PolitiqueRefusee(f"Gamme « {gamme} » inconnue : ni livrée avec OGIAS, ni déclarée pour ce référentiel.")
    d = _preferences()
    brut = d.get("gammes_masquees")
    tout: dict[str, list] = dict(brut) if isinstance(brut, dict) else {}
    liste = [x for x in tout.get(ident, []) if isinstance(x, str) and x != g["code"]]
    if masquee:
        liste.append(g["code"])
    tout[ident] = sorted(liste)
    if not tout[ident]:
        tout.pop(ident)
    _stockage().ecrire_json(FICHIER_PREFERENCES, {"version": 1, "gammes_masquees": tout})
    return sorted(liste)
