"""Packages d'échange entre postes (lot 4 du référentiel par client, décision § 8.6 de
docs/NOTE_CONCEPTION_REFERENTIEL_CLIENT.md ; format et règles : docs/ARCHITECTURE_REFERENTIELS.md § 14).

Architecture LOCALE : aucun client-serveur, aucune base partagée. Un poste EXPORTE un package (archive .zip) ; un autre
l'IMPORTE en deux temps : analyse sans rien écrire, puis application élément par élément après confirmation.

Un package contient un manifeste JSON (format, version du format, identifiant, date, auteur, version d'OGIAS, contenu
typé, empreinte SHA-256 de chaque entrée, empreinte globale) et des entrées typées :
- « referentiel » : TOUTES les révisions publiées d'un référentiel (octets d'origine, empreintes conservées), sa
  provenance et son journal de traçabilité ;
- « bibliotheque » : un élément d'une bibliothèque du périmètre (format appris, modèle de livrable, profil d'import,
  gamme déclarée, attribut) et ses fichiers ;
- « brique » : une brique de standard (charte, plan d'adressage, chaîne d'outils) ;
- « standard » : un standard d'ingénierie ;
- « ouvrage » : le fichier d'un ouvrage, avec sa référence de référentiel et ses copies figées.

Règles
- Lecture : contrôle d'intégrité COMPLET (taille, nombre d'entrées, noms, taux de compression, manifeste, empreintes,
  cohérence du contenu, compatibilité) AVANT toute écriture dans les données. Un package altéré est refusé entier.
- Confidentialité : un package ne contient qu'UN référentiel (celui sélectionné) ; un ouvrage n'embarque que son
  référentiel et sa copie figée ; les bibliothèques seulement sur demande explicite.
- Conflits : même identifiant et autre contenu, révision publiée de même numéro et autre empreinte (bloquant),
  référentiel archivé localement, élément plus récent localement. Jamais d'écrasement : on importe COMME COPIE (nouvel
  identifiant local, provenance) ou on ignore. Un élément identique (même empreinte) n'est jamais dupliqué.
- Application tout ou rien PAR ÉLÉMENT (retour arrière des écritures de l'élément en cas d'échec), origine « package »
  et provenance enregistrées, journal du référentiel et journal des imports tenus.
- Toutes les écritures passent par le stockage abstrait (genvar/stockage.py), sauf le fichier historique des standards
  (genvar/standards.py), protégé par la même sauvegarde avant écriture.
"""
from __future__ import annotations

import copy
import hashlib
import io
import json
import os
import re
import uuid
import zipfile
import zlib
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any

from . import VERSION, chemins, fiche_client, perimetres
from .referentiel_depot import Depot, DepotRefuse, auteur_par_defaut, empreinte
from .stockage import StockageLocal

FORMAT = "ogias-package"
VERSION_FORMAT = 1
FORMATS_LUS = (1,)
VERSION_OGIAS_MIN = "0.32"              # version d'OGIAS qui lit ce format
MANIFESTE = "manifeste.json"
EXTENSION = ".zip"

# Limites (sécurité) : refus AVANT toute décompression complète.
TAILLE_MAX_PACKAGE = 30 * 1024 * 1024          # archive ; le serveur accepte 50 Mo de requête en base64
TAILLE_MAX_DECOMPRESSEE = 100 * 1024 * 1024    # somme des tailles déclarées
TAILLE_MAX_ENTREE = 30 * 1024 * 1024
TAILLE_MAX_MANIFESTE = 5 * 1024 * 1024
MAX_ENTREES = 5000
RATIO_MAX = 100                                # décompressé / compressé, au-delà de SEUIL_RATIO
SEUIL_RATIO = 1024 * 1024

TYPES = ("referentiel", "bibliotheque", "brique", "standard", "ouvrage")
CATEGORIES = ("formats_appris", "modeles_livrables", "profils_import", "gammes_materiel", "attributs")
# Éléments qu'une copie peut recevoir sous un nouvel identifiant (identifiant technique tiré au sort). Une gamme (code,
# textes de reconnaissance) et un attribut (code cité par les ouvrages et les modèles) ne se dupliquent pas.
COPIABLES = ("formats_appris", "modeles_livrables", "profils_import")
ETATS = ("nouveau", "identique", "mise_a_jour", "plus_recent_local", "conflit", "bloque")
ACTIONS = ("importer", "copie", "ignorer")
FAMILLES_BRIQUES = ("charte", "adressage", "outils", "nommage")      # = standards.CHOISISSABLES (lot O2)
JOURNAL_IMPORTS = "Packages/journal_imports.json"
FICHIER_STANDARDS = "standards_ingenierie.json"
DOSSIER_PROJETS = "Projets"

RE_ENTREE = re.compile(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}(?:/[A-Za-z0-9_][A-Za-z0-9_.-]{0,99}){0,7}")
RE_IDENT_PACKAGE = re.compile(r"[0-9a-f]{32}")
RE_IDENT_PROJET = re.compile(r"[A-Za-z0-9_-]{1,64}")
RE_IDENT_BRIQUE = re.compile(r"[a-z0-9-]{1,60}")
RE_SHA = re.compile(r"[0-9a-f]{64}")

ATELIER = chemins.REFERENTIEL_DEFAUT
NOM_ATELIER = "Atelier (par défaut)"


class PackageRefuse(ValueError):
    """Package ou opération refusé ; rien n'a été écrit dans les données. Le message s'affiche tel quel."""


# ============================================================================================== outils
def _canonique(v: Any) -> bytes:
    return json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _sha(octets: bytes) -> str:
    return hashlib.sha256(octets).hexdigest()


def _maintenant() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _version(texte: Any) -> tuple[int, ...]:
    morceaux = re.findall(r"\d+", str(texte or ""))
    if not morceaux or len(str(texte)) > 20:
        raise PackageRefuse(f"Version d'OGIAS illisible dans le manifeste : « {str(texte)[:20]} ».")
    return tuple(int(m) for m in morceaux)


def _texte(v: Any, longueur: int = 200) -> str:
    return " ".join(str(v or "").split())[:longueur]


def empreinte_manifeste(manifeste: dict) -> str:
    """Empreinte globale : SHA-256 du manifeste canonique sans le champ `empreinte_globale` (couvre le contenu et
    l'empreinte de chaque entrée)."""
    return _sha(_canonique({k: v for k, v in manifeste.items() if k != "empreinte_globale"}))


def empreinte_brique(brique: dict) -> str:
    """Empreinte du contenu d'une brique de standard (sans identifiant, date, périmètre ni provenance)."""
    return perimetres.empreinte_element({k: v for k, v in brique.items()
                                         if k not in ("ident", "cree_le", "perimetre", "provenance")})


def empreinte_standard(standard: dict) -> str:
    """Empreinte d'un standard (sans date de création ni provenance)."""
    return _sha(_canonique({k: v for k, v in standard.items() if k not in ("cree_le", "provenance")}))


def empreinte_ouvrage(ouvrage: dict) -> str:
    """Empreinte du contenu d'un ouvrage (sans la date de dernière modification ni la provenance)."""
    return _sha(_canonique({k: v for k, v in ouvrage.items() if k not in ("modifie_le", "provenance")}))


# ============================================================================================== données locales
def _registre_local(base: str) -> tuple[dict[str, dict], set[str]]:
    """({identifiant: entrée}, identifiants attribués) lus sans migration ni écriture (l'Atelier toujours présent)."""
    f = os.path.join(base, "referentiels.json")
    entrees: dict[str, dict] = {}
    attribues: set[str] = set()
    if os.path.isfile(f):
        try:
            with open(f, encoding="utf-8") as h:
                d = json.load(h)
        except (OSError, ValueError) as exc:
            raise PackageRefuse("Registre des référentiels illisible : import et export impossibles.") from exc
        if not isinstance(d, dict) or not isinstance(d.get("referentiels"), list):
            raise PackageRefuse("Registre des référentiels mal formé : import et export impossibles.")
        entrees = {str(r.get("ident")): r for r in d["referentiels"] if isinstance(r, dict)}
        attribues = {str(x) for x in d.get("identifiants_attribues", [])}
    entrees.setdefault(ATELIER, {"ident": ATELIER, "nom": NOM_ATELIER, "client": "", "statut": "actif"})
    return entrees, attribues | set(entrees)


def _donnees_standards(base: str) -> dict:
    """Standards et bibliothèque de briques, lus SANS créer le fichier (il est créé au premier accès par
    genvar/standards.py : l'analyse d'un package ne doit rien écrire)."""
    from . import standards
    if os.path.isfile(os.path.join(base, FICHIER_STANDARDS)):
        try:
            return standards._charger()
        except (OSError, ValueError) as exc:
            raise PackageRefuse("Fichier des standards d'ingénierie illisible : import et export impossibles.") from exc
    return {"standards": [standards.standard_initial()],
            "bibliotheque": {k: [copy.deepcopy(v)] for k, v in standards._briques_initiales().items()}}


def ouvrages_locaux(base: str | None = None) -> dict[str, dict]:
    """{ident_projet: {chemin, empreinte, modifie_le, libelle}} des ouvrages de « Mes ouvrages » (lecture seule ; un
    fichier illisible est ignoré)."""
    dossier = os.path.join(base or chemins.dossier_donnees(), DOSSIER_PROJETS)
    sortie: dict[str, dict] = {}
    try:
        noms = sorted(os.listdir(dossier))
    except OSError:
        return sortie
    for nom in noms:
        f = os.path.join(dossier, nom)
        if not nom.endswith(".ouvrage.json") or not os.path.isfile(f):
            continue
        try:
            with open(f, encoding="utf-8") as h:
                o = json.load(h)["ouvrage"]
            sortie.setdefault(str(o["ident_projet"]), {
                "chemin": f, "empreinte": empreinte_ouvrage(o), "modifie_le": str(o.get("modifie_le") or
                                                                                  o.get("cree_le") or ""),
                "libelle": str(o.get("libelle") or "")})
        except (OSError, ValueError, KeyError, TypeError):
            continue
    return sortie


def _revisions_locales(depot: Depot) -> dict[int, str]:
    """{numéro: empreinte complète} des révisions publiées locales ; DepotRefuse si l'une est altérée."""
    return {n: str(depot.revision(n)["empreinte"]) for n in depot.numeros_revisions()}


# ============================================================================================== package lu
@dataclass
class Package:
    """Package dont l'intégrité a été entièrement contrôlée (`lire`)."""
    manifeste: dict
    entrees: dict[str, bytes]

    @property
    def ident(self) -> str:
        return str(self.manifeste["ident"])

    @property
    def empreinte(self) -> str:
        return str(self.manifeste["empreinte_globale"])

    @property
    def elements(self) -> list[dict]:
        return list(self.manifeste["contenu"])

    def json(self, nom: str) -> Any:
        return json.loads(self.entrees[nom].decode("utf-8"))

    def resume(self) -> dict:
        m = self.manifeste
        return {"ident": m["ident"], "cree_le": m.get("cree_le", ""), "auteur": m.get("auteur", ""),
                "motif": m.get("motif", ""), "ogias_version": m.get("ogias_version", ""),
                "ogias_version_min": m.get("ogias_version_min", ""), "version_format": m["version_format"],
                "empreinte_globale": m["empreinte_globale"], "entrees": len(self.entrees),
                "selection": copy.deepcopy(m.get("selection") or {}),
                "elements": {t: sum(1 for e in m["contenu"] if e["type"] == t) for t in TYPES}}


# ============================================================================================== export
class _Contenu:
    """Entrées d'un package en construction : noms sûrs générés, tailles plafonnées."""

    def __init__(self) -> None:
        self.entrees: dict[str, bytes] = {}
        self.elements: list[dict] = []
        self._rang = 0

    def numero(self) -> str:
        self._rang += 1
        return f"{self._rang:04d}"

    def ajouter(self, nom: str, octets: bytes) -> str:
        if not RE_ENTREE.fullmatch(nom) or nom in self.entrees or nom == MANIFESTE:
            raise PackageRefuse(f"Nom d'entrée refusé : « {nom} ».")     # garde-fou : noms générés par ce module
        if len(octets) > TAILLE_MAX_ENTREE:
            raise PackageRefuse(f"Élément trop volumineux pour un package ({TAILLE_MAX_ENTREE // (1024 * 1024)} Mo "
                                "au plus par fichier).")
        self.entrees[nom] = octets
        if len(self.entrees) > MAX_ENTREES or sum(map(len, self.entrees.values())) > TAILLE_MAX_DECOMPRESSEE:
            raise PackageRefuse("Package trop volumineux : réduisez la sélection.")
        return nom

    def json(self, nom: str, donnees: Any) -> str:
        return self.ajouter(nom, json.dumps(donnees, ensure_ascii=False, indent=1).encode("utf-8"))


def _exporter_referentiel(c: _Contenu, ident: str, base: str, registre: dict[str, dict]) -> dict:
    r = registre.get(ident)
    if r is None:
        raise PackageRefuse(f"Référentiel « {ident} » inconnu de ce poste.")
    depot = Depot(base, ident)
    nom = str(r.get("nom") or ident)
    anomalies = depot.verifier_revisions()
    if anomalies:
        raise PackageRefuse(f"Référentiel « {nom} » altéré, export refusé : {anomalies[0]}")
    numeros, h = depot.numeros_revisions(), depot.head()
    if not numeros or h is None:
        raise PackageRefuse(f"Le référentiel « {nom} » n'a encore aucune révision publiée : publiez-en une (écran "
                            "Référentiel) avant de l'exporter.")
    if int(h["revision"]) != numeros[-1]:
        raise PackageRefuse(f"Référentiel « {nom} » : la tête n'est pas la dernière révision, export refusé.")
    k = c.numero()
    revisions = []
    for n in numeros:
        d = depot.revision(n)
        revisions.append({"numero": n, "empreinte": d["empreinte"], "date": str(d.get("date", "")),
                          "auteur": str(d.get("auteur", "")), "motif": str(d.get("motif", "")),
                          "entree": c.ajouter(f"referentiels/{k}/revisions/R{n:04d}.json", depot.octets_revision(n))})
    journal = ""
    if depot.stockage.existe(depot.cle_journal):
        journal = c.ajouter(f"referentiels/{k}/journal_tracabilite.json", depot.stockage.lire_octets(depot.cle_journal))
    derniere = depot.revision(numeros[-1])
    element = {"type": "referentiel", "cle": f"referentiel:{ident}", "ident": ident, "nom": nom,
               "client": str(r.get("client") or ""), "statut": str(r.get("statut") or "actif"),
               "provenance": copy.deepcopy(r.get("provenance") or {}), "tete": numeros[-1],
               "empreinte": revisions[-1]["empreinte"],
               "version": str(derniere["donnees"]["catalogue"].get("version", "")), "revisions": revisions,
               "journal": journal}
    fiche = None if chemins.est_defaut(ident) else fiche_client.pour_package(ident, base)
    if fiche is not None:                   # lot O10 : fiche du client (logo, couleur, pied), clé absente sinon
        octets_fiche, octets_logo = fiche
        element["fiche_client"] = {
            "entree": c.ajouter(f"referentiels/{k}/fiche_client.json", octets_fiche),
            "logo": c.ajouter(f"referentiels/{k}/logo_client.png", octets_logo) if octets_logo else "",
            "empreinte": fiche_client.contenu_empreinte(json.loads(octets_fiche.decode("utf-8")))}
    return element


def _exporter_bibliotheques(c: _Contenu, ident: str, base: str) -> list[dict]:
    sortie = []
    for nom_cat in CATEGORIES:
        cat = perimetres.categorie(nom_cat)
        for e in perimetres.lire(nom_cat, ident, base):
            if not isinstance(e, dict) or not isinstance(e.get(cat.ident), str):
                continue
            eid = e[cat.ident]
            annexes = []
            for rang in range(len(cat.annexes)):
                try:
                    annexes.append(perimetres.lire_annexe(nom_cat, ident, eid, rang, base))
                except (OSError, perimetres.PerimetreRefuse):
                    annexes.append(b"")
            k = c.numero()
            entree = c.json(f"bibliotheques/{k}/element.json", e)
            noms_annexes = [c.ajouter(f"bibliotheques/{k}/annexe-{rang}.bin", octets) if octets else ""
                            for rang, octets in enumerate(annexes)]
            sortie.append({"type": "bibliotheque", "cle": f"bibliotheque:{ident}:{nom_cat}:{eid}",
                           "categorie": nom_cat, "referentiel": ident, "ident": eid,
                           "nom": _texte(e.get("nom") or eid, 120),
                           "empreinte": perimetres.empreinte_element(e, annexes), "entree": entree,
                           "annexes": noms_annexes})
    return sortie


def _exporter_brique(c: _Contenu, famille: str, brique: dict, ident_ref: str) -> dict:
    entree = c.json(f"briques/{c.numero()}.json", brique)
    return {"type": "brique", "cle": f"brique:{famille}:{brique['ident']}", "famille": famille,
            "ident": str(brique["ident"]), "nom": _texte(brique.get("nom"), 120), "referentiel": ident_ref,
            "empreinte": empreinte_brique(brique), "entree": entree}


def _exporter_standards(c: _Contenu, standards_choisis: list[dict], ident_ref: str, donnees: dict,
                        toutes_briques: bool) -> list[dict]:
    """Standards choisis, leurs briques propres (dépendances nécessaires) et, sur demande, toutes les briques du
    périmètre. Les briques livrées (socle) ne voyagent pas : elles existent partout."""
    from . import standards
    sortie: list[dict] = []
    vues: set[tuple[str, str]] = set()

    def brique(famille: str, b: dict) -> None:
        cle = (famille, str(b.get("ident")))
        if cle in vues or b.get("ident") in standards.IDENTS_SOCLE:
            return
        vues.add(cle)
        sortie.append(_exporter_brique(c, famille, b, ident_ref))

    if toutes_briques:
        for famille in FAMILLES_BRIQUES:
            for b in donnees["bibliotheque"].get(famille, []):
                if standards.perimetre_brique(b) == ident_ref:
                    brique(famille, b)
    for s in standards_choisis:
        dependances = []
        for famille in FAMILLES_BRIQUES:
            emb = (s.get("briques") or {}).get(famille) or {}
            if not emb.get("ident") or emb["ident"] in standards.IDENTS_SOCLE:
                continue
            b = next((x for x in donnees["bibliotheque"].get(famille, []) if x.get("ident") == emb["ident"]), emb)
            brique(famille, b)
            dependances.append(f"{famille}:{emb['ident']}")
        entree = c.json(f"standards/{c.numero()}.json", s)
        sortie.append({"type": "standard", "cle": f"standard:{s['ident']}", "ident": str(s["ident"]),
                       "nom": _texte(s.get("nom"), 120), "version": s.get("version"), "referentiel": ident_ref,
                       "empreinte": empreinte_standard(s), "entree": entree, "briques": dependances})
    return sortie


def _ouvrage_fichier(chemin: str) -> tuple[bytes, dict]:
    try:
        with open(chemin, "rb") as f:
            octets = f.read()
        d = json.loads(octets.decode("utf-8"))
        o = d["ouvrage"]
        if d.get("format") != "ouvrage-genvar" or not isinstance(o, dict) or not o.get("ident_projet"):
            raise ValueError
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise PackageRefuse(f"Ouvrage illisible : {os.path.basename(chemin)}.") from exc
    return octets, o


def _ref_ouvrage(o: dict) -> dict:
    ref = o.get("referentiel") or {}
    return ref if isinstance(ref, dict) else {}


def exporter(selection: dict, *, auteur: str = "", motif: str = "", base: str | None = None) -> tuple[str, bytes]:
    """Construit un package ; rend (nom de fichier proposé, octets de l'archive). Rien n'est modifié, sauf une entrée
    « export de package » au journal du référentiel exporté (au mieux).

    `selection` :
    - {"contenu": "referentiel", "referentiel": id, "bibliotheques": bool} : toutes ses révisions publiées et, sur
      demande, ses bibliothèques (formats appris, modèles de livrables, profils d'import, gammes, attributs), ses
      standards et leurs briques ;
    - {"contenu": "standard", "standard": id, "bibliotheques": bool} : le standard, ses briques propres et son
      référentiel ; bibliothèques du périmètre sur demande ;
    - {"contenu": "ouvrages", "ouvrages": [chemins], "bibliotheques": bool} : un ou plusieurs ouvrages d'UN SEUL
      référentiel, ce référentiel (révisions publiées) ; bibliothèques (et standards du référentiel) sur demande
      seulement.
    Jamais de données d'un autre référentiel que celui sélectionné (confidentialité)."""
    from . import standards
    base = base or chemins.dossier_donnees()
    if not isinstance(selection, dict):
        raise PackageRefuse("Sélection du package invalide.")
    contenu = selection.get("contenu")
    avec_biblio = selection.get("bibliotheques") is True
    registre, _ = _registre_local(base)
    c = _Contenu()
    ouvrages: list[tuple[bytes, dict, str]] = []
    standards_choisis: list[dict] = []
    donnees_std = _donnees_standards(base)
    if contenu == "referentiel":
        ident = str(selection.get("referentiel") or "")
        try:
            chemins.valider_identifiant(ident)
        except ValueError as exc:
            raise PackageRefuse(str(exc)) from None
        if avec_biblio:
            standards_choisis = [s for s in donnees_std["standards"]
                                 if standards.referentiel_du_standard(s) == ident]
    elif contenu == "standard":
        s = next((x for x in donnees_std["standards"] if x.get("ident") == selection.get("standard")), None)
        if s is None:
            raise PackageRefuse("Standard introuvable.")
        standards_choisis = [s]
        ident = standards.referentiel_du_standard(s)
    elif contenu == "ouvrages":
        chemins_ouvrages = selection.get("ouvrages")
        if not isinstance(chemins_ouvrages, list) or not chemins_ouvrages or len(chemins_ouvrages) > 200:
            raise PackageRefuse("Choisissez de 1 à 200 ouvrages à exporter.")
        idents_ref = set()
        for ch in chemins_ouvrages:
            octets, o = _ouvrage_fichier(str(ch))
            ouvrages.append((octets, o, os.path.basename(str(ch))))
            idents_ref.add(str(_ref_ouvrage(o).get("ident") or ATELIER))
        if len(idents_ref) > 1:
            raise PackageRefuse("Les ouvrages choisis relèvent de référentiels différents : un package ne contient "
                                "les données que d'un seul référentiel (confidentialité). Faites un package par "
                                "référentiel.")
        if len({o["ident_projet"] for _, o, _ in ouvrages}) != len(ouvrages):
            raise PackageRefuse("Le même ouvrage est choisi deux fois.")
        ident = idents_ref.pop()
        if avec_biblio:
            standards_choisis = [s for s in donnees_std["standards"] if standards.referentiel_du_standard(s) == ident]
    else:
        raise PackageRefuse("Contenu du package inconnu : « referentiel », « standard » ou « ouvrages ».")
    element_ref = _exporter_referentiel(c, ident, base, registre)
    c.elements.append(element_ref)
    if avec_biblio:
        c.elements += _exporter_bibliotheques(c, ident, base)
    if standards_choisis or avec_biblio:
        c.elements += _exporter_standards(c, standards_choisis, ident, donnees_std, avec_biblio)
    publiees = {r["numero"]: r["empreinte"] for r in element_ref["revisions"]}
    for octets, o, fichier in ouvrages:
        ref = _ref_ouvrage(o)
        n = ref.get("revision")
        if n is not None and ref.get("empreinte") and publiees.get(int(n)) != ref["empreinte"]:
            raise PackageRefuse(f"Ouvrage « {o.get('libelle') or fichier} » : sa référence (R{int(n):04d}) ne "
                                "correspond à aucune révision publiée du référentiel ; export refusé.")
        entree = c.ajouter(f"ouvrages/{c.numero()}.ouvrage.json", octets)
        c.elements.append({"type": "ouvrage", "cle": f"ouvrage:{o['ident_projet']}",
                           "ident": str(o["ident_projet"]), "nom": _texte(o.get("libelle") or fichier, 120),
                           "repere": _texte(f"{o.get('lieu', '')}{o.get('code_ouvrage', '')}"
                                            f"{o.get('numero_ouvrage', '')}", 40),
                           "fichier": _texte(fichier, 120), "referentiel": ident,
                           "revision": int(n) if n is not None else None, "empreinte": empreinte_ouvrage(o),
                           "modifie_le": str(o.get("modifie_le") or o.get("cree_le") or ""), "entree": entree})
    qui = _texte(auteur or auteur_par_defaut(), 60)
    manifeste: dict[str, Any] = {
        "format": FORMAT, "version_format": VERSION_FORMAT, "ident": uuid.uuid4().hex, "cree_le": _maintenant(),
        "auteur": qui, "motif": _texte(motif, 300), "ogias_version": VERSION, "ogias_version_min": VERSION_OGIAS_MIN,
        "selection": {"contenu": contenu, "referentiel": ident, "referentiel_nom": element_ref["nom"],
                      "bibliotheques": avec_biblio},
        "contenu": c.elements,
        "entrees": {nom: {"sha256": _sha(o), "taille": len(o)} for nom, o in sorted(c.entrees.items())}}
    manifeste["empreinte_globale"] = empreinte_manifeste(manifeste)
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(MANIFESTE, json.dumps(manifeste, ensure_ascii=False, indent=1))
        for nom, octets in sorted(c.entrees.items()):
            z.writestr(nom, octets)
    archive = tampon.getvalue()
    if len(archive) > TAILLE_MAX_PACKAGE:
        raise PackageRefuse(f"Package trop volumineux ({TAILLE_MAX_PACKAGE // (1024 * 1024)} Mo au plus) : réduisez "
                            "la sélection.")
    Depot(base, ident).tracer("export de package", f"Package {manifeste['ident']} ({contenu}"
                              + (", avec bibliothèques" if avec_biblio else "") + ")"
                              + (f" — {manifeste['motif']}" if manifeste["motif"] else ""),
                              element_ref["empreinte"], element_ref["tete"], qui)
    nom = f"OGIAS_package_{_nom_sur(element_ref['nom'])}_{datetime.now():%Y%m%d_%H%M}{EXTENSION}"
    return nom, archive


def _nom_sur(nom: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "_", str(nom or ""))[:60] or "package"


# ============================================================================================== lecture et contrôles
def lire(octets: bytes) -> Package:
    """Lit un package et contrôle ENTIÈREMENT son intégrité et sa compatibilité ; rien n'est écrit. PackageRefuse
    avec un message clair au premier défaut : taille, archive, noms d'entrées, taux de compression, manifeste, version
    du format, version d'OGIAS, empreinte globale, entrée manquante, en trop ou altérée, contenu incohérent."""
    if not isinstance(octets, (bytes, bytearray)) or not octets:
        raise PackageRefuse("Package vide.")
    if len(octets) > TAILLE_MAX_PACKAGE:
        raise PackageRefuse(f"Package trop volumineux ({TAILLE_MAX_PACKAGE // (1024 * 1024)} Mo au plus) : refusé.")
    if bytes(octets[:2]) != b"PK":
        raise PackageRefuse("Ce fichier n'est pas un package OGIAS (archive .zip attendue).")
    try:
        with zipfile.ZipFile(io.BytesIO(bytes(octets))) as z:
            infos = z.infolist()
            if len(infos) > MAX_ENTREES + 1:
                raise PackageRefuse(f"Package refusé : plus de {MAX_ENTREES} entrées.")
            noms: dict[str, zipfile.ZipInfo] = {}
            total = 0
            for info in infos:
                _controler_entree(info)
                if info.filename in noms:
                    raise PackageRefuse(f"Package refusé : entrée en double « {info.filename} ».")
                noms[info.filename] = info
                total += info.file_size
            if total > TAILLE_MAX_DECOMPRESSEE:
                raise PackageRefuse(f"Package refusé : plus de {TAILLE_MAX_DECOMPRESSEE // (1024 * 1024)} Mo une fois "
                                    "décompressé.")
            if MANIFESTE not in noms:
                raise PackageRefuse("Package refusé : manifeste absent.")
            if noms[MANIFESTE].file_size > TAILLE_MAX_MANIFESTE:
                raise PackageRefuse("Package refusé : manifeste trop volumineux.")
            try:
                manifeste = json.loads(z.read(MANIFESTE).decode("utf-8"))
            except (UnicodeDecodeError, ValueError, RecursionError) as exc:
                raise PackageRefuse("Package refusé : manifeste illisible.") from exc
            _controler_manifeste(manifeste)
            declarees = manifeste["entrees"]
            presentes = set(noms) - {MANIFESTE}
            manquantes = sorted(set(declarees) - presentes)
            if manquantes:
                raise PackageRefuse(f"Package refusé : entrée déclarée mais absente « {manquantes[0]} ».")
            en_trop = sorted(presentes - set(declarees))
            if en_trop:
                raise PackageRefuse(f"Package refusé : entrée non déclarée dans le manifeste « {en_trop[0]} ».")
            entrees: dict[str, bytes] = {}
            for nom, attendu in declarees.items():
                contenu = z.read(noms[nom])
                if len(contenu) != attendu["taille"] or _sha(contenu) != attendu["sha256"]:
                    raise PackageRefuse(f"Package refusé : entrée altérée « {nom} » (empreinte différente du "
                                        "manifeste).")
                entrees[nom] = contenu
    except PackageRefuse:
        raise
    except (zipfile.BadZipFile, zipfile.LargeZipFile, zlib.error, EOFError, OSError, RuntimeError,
            NotImplementedError) as exc:
        raise PackageRefuse("Package illisible ou corrompu (archive endommagée).") from exc
    paquet = Package(manifeste, entrees)
    _controler_contenu(paquet)
    return paquet


def _controler_entree(info: zipfile.ZipInfo) -> None:
    nom = info.filename
    if nom.endswith("/") or info.is_dir():
        raise PackageRefuse(f"Package refusé : dossier inattendu « {nom[:80]} ».")
    if nom != MANIFESTE and (not RE_ENTREE.fullmatch(nom) or len(nom) > 255):
        raise PackageRefuse(f"Package refusé : nom d'entrée dangereux ou invalide « {nom[:80]} » (chemin absolu, "
                            "« .. », lecteur ou caractère interdit).")
    if info.flag_bits & 0x1:
        raise PackageRefuse("Package refusé : archive chiffrée.")
    if (info.external_attr >> 16) & 0o170000 == 0o120000:
        raise PackageRefuse(f"Package refusé : lien symbolique « {nom[:80]} ».")
    if info.file_size > TAILLE_MAX_ENTREE:
        raise PackageRefuse(f"Package refusé : entrée « {nom[:80]} » trop volumineuse.")
    if info.file_size > SEUIL_RATIO and info.file_size > RATIO_MAX * max(info.compress_size, 1):
        raise PackageRefuse(f"Package refusé : taux de compression anormal pour « {nom[:80]} » (archive piégée).")


def _controler_manifeste(m: Any) -> None:
    if not isinstance(m, dict) or m.get("format") != FORMAT:
        raise PackageRefuse("Ce fichier n'est pas un package OGIAS (manifeste de format inconnu).")
    vf = m.get("version_format")
    if not isinstance(vf, int) or isinstance(vf, bool):
        raise PackageRefuse("Package refusé : version du format absente.")
    if vf not in FORMATS_LUS:
        raise PackageRefuse(f"Version du format de package inconnue ({vf}) : ce package vient d'une version plus "
                            f"récente d'OGIAS (formats lus : {', '.join(map(str, FORMATS_LUS))}). Mettez OGIAS à jour.")
    if _version(m.get("ogias_version_min")) > _version(VERSION):
        raise PackageRefuse(f"Ce package exige OGIAS {m.get('ogias_version_min')} ou plus récent (version installée : "
                            f"{VERSION}). Mettez OGIAS à jour.")
    if not isinstance(m.get("ident"), str) or not RE_IDENT_PACKAGE.fullmatch(m["ident"]):
        raise PackageRefuse("Package refusé : identifiant de package invalide.")
    if not isinstance(m.get("contenu"), list) or not isinstance(m.get("entrees"), dict):
        raise PackageRefuse("Package refusé : manifeste incomplet (contenu ou entrées).")
    for nom, e in m["entrees"].items():
        if (not isinstance(nom, str) or not RE_ENTREE.fullmatch(nom) or not isinstance(e, dict)
                or not isinstance(e.get("sha256"), str) or not RE_SHA.fullmatch(e["sha256"])
                or not isinstance(e.get("taille"), int) or e["taille"] < 0):
            raise PackageRefuse(f"Package refusé : entrée mal décrite dans le manifeste « {str(nom)[:80]} ».")
    if m.get("empreinte_globale") != empreinte_manifeste(m):
        raise PackageRefuse("Package refusé : empreinte globale incohérente (manifeste modifié).")


def _exiger(condition: Any, message: str) -> None:
    if not condition:
        raise PackageRefuse(f"Package refusé : {message}")


def _controler_contenu(p: Package) -> None:
    """Cohérence du contenu typé avec les entrées : chaque entrée appartient à un seul élément, chaque élément est
    complet et ses empreintes correspondent à ses octets."""
    from . import standards
    utilisees: list[str] = []
    cles: set[str] = set()
    refs: dict[str, dict] = {}
    briques: set[str] = set()
    elements = p.manifeste["contenu"]
    _exiger(elements, "package sans contenu.")

    def entree(nom: Any, quoi: str) -> str:
        _exiger(isinstance(nom, str) and nom in p.entrees, f"{quoi} : entrée absente du manifeste.")
        utilisees.append(nom)
        return str(nom)

    def objet(nom: str, quoi: str) -> Any:
        try:
            return p.json(nom)
        except (UnicodeDecodeError, ValueError, RecursionError):
            raise PackageRefuse(f"Package refusé : {quoi} illisible.") from None

    for el in elements:
        _exiger(isinstance(el, dict) and el.get("type") in TYPES,
                f"type de contenu inconnu « {str(el.get('type') if isinstance(el, dict) else el)[:40]} » (package "
                "d'une version plus récente d'OGIAS ?).")
        _exiger(isinstance(el.get("cle"), str) and el["cle"] not in cles, "élément en double ou sans clé.")
        cles.add(el["cle"])
        t = el["type"]
        if t == "referentiel":
            try:
                chemins.valider_identifiant(el.get("ident"))
            except ValueError:
                raise PackageRefuse("Package refusé : identifiant de référentiel invalide.") from None
            _exiger(el["cle"] == f"referentiel:{el['ident']}", "clé de référentiel incohérente.")
            revs = el.get("revisions")
            _exiger(isinstance(revs, list) and revs, f"référentiel « {el['ident']} » sans révision publiée.")
            precedent = 0
            for r in revs:
                _exiger(isinstance(r, dict) and isinstance(r.get("numero"), int) and r["numero"] == precedent + 1,
                        f"révisions du référentiel « {el['ident']} » non consécutives depuis R0001.")
                precedent = r["numero"]
                nom = entree(r.get("entree"), f"révision R{precedent:04d}")
                try:
                    d = Depot.lire_revision_octets(p.entrees[nom], precedent)
                except DepotRefuse as exc:
                    raise PackageRefuse(f"Package refusé : {exc}") from None
                _exiger(d["empreinte"] == r.get("empreinte"), f"révision R{precedent:04d} : empreinte incohérente.")
            _exiger(el.get("tete") == precedent and el.get("empreinte") == revs[-1]["empreinte"],
                    f"tête du référentiel « {el['ident']} » incohérente.")
            if el.get("journal"):
                entree(el["journal"], "journal du référentiel")
                _exiger(isinstance(objet(el["journal"], "journal du référentiel"), dict), "journal mal formé.")
            if "fiche_client" in el:          # lot O10 : fiche du client contrôlée comme à la saisie (logo compris)
                fc = el["fiche_client"]
                _exiger(isinstance(fc, dict) and not chemins.est_defaut(el["ident"]), "fiche client mal formée.")
                octets_fiche = p.entrees[entree(fc.get("entree"), "fiche client")]
                octets_logo = p.entrees[entree(fc["logo"], "logo du client")] if fc.get("logo") else b""
                try:
                    brute = fiche_client.controler(json.loads(octets_fiche.decode("utf-8")))
                    fiche_client.lire_package(octets_fiche, octets_logo)
                except (UnicodeDecodeError, ValueError, RecursionError) as exc:
                    raise PackageRefuse(f"Package refusé : {exc if isinstance(exc, fiche_client.FicheRefusee) else 'fiche client illisible.'}") from None
                _exiger(fiche_client.contenu_empreinte(brute) == fc.get("empreinte"),
                        "empreinte de la fiche client incohérente.")
            refs[el["ident"]] = el
        elif t == "bibliotheque":
            _exiger(el.get("categorie") in CATEGORIES, f"bibliothèque inconnue « {str(el.get('categorie'))[:40]} ».")
            cat = perimetres.categorie(el["categorie"])
            e = objet(entree(el.get("entree"), "élément de bibliothèque"), "élément de bibliothèque")
            _exiger(isinstance(e, dict) and isinstance(e.get(cat.ident), str) and e[cat.ident] == el.get("ident"),
                    "élément de bibliothèque mal formé.")
            if cat.annexes:
                _exiger(perimetres.RE_ELEMENT.fullmatch(e[cat.ident]), "identifiant d'élément invalide.")
            annexes = el.get("annexes")
            _exiger(isinstance(annexes, list) and len(annexes) == len(cat.annexes), "fichiers d'élément incohérents.")
            octets = [p.entrees[entree(a, "fichier d'élément")] if a else b"" for a in annexes]
            _exiger(perimetres.empreinte_element(e, octets) == el.get("empreinte"),
                    f"empreinte de l'élément « {el.get('nom')} » incohérente.")
        elif t == "brique":
            _exiger(el.get("famille") in FAMILLES_BRIQUES, "famille de brique inconnue.")
            b = objet(entree(el.get("entree"), "brique"), "brique")
            _exiger(isinstance(b, dict) and b.get("ident") == el.get("ident")
                    and isinstance(b.get("ident"), str) and RE_IDENT_BRIQUE.fullmatch(b["ident"])
                    and b["ident"] not in standards.IDENTS_SOCLE and isinstance(b.get("nom"), str),
                    "brique mal formée.")
            _exiger(empreinte_brique(b) == el.get("empreinte"), f"empreinte de la brique « {el.get('nom')} » "
                                                                "incohérente.")
            if el["famille"] == "nommage":              # lot O2 : un gabarit invalide ne s'importe jamais
                from . import nommage
                from .session import RegleMetier
                try:
                    nommage.controler(b)
                except RegleMetier as exc:
                    raise PackageRefuse(f"Brique de nommage « {b.get('nom')} » invalide : {exc}") from None
            briques.add(f"{el['famille']}:{el['ident']}")
        elif t == "standard":
            s = objet(entree(el.get("entree"), "standard"), "standard")
            _exiger(isinstance(s, dict) and s.get("ident") == el.get("ident") and isinstance(s.get("ident"), str)
                    and RE_IDENT_BRIQUE.fullmatch(s["ident"]) and isinstance(s.get("nom"), str)
                    and isinstance(s.get("briques"), dict) and isinstance(s.get("version"), int),
                    "standard mal formé.")
            _exiger(empreinte_standard(s) == el.get("empreinte"), f"empreinte du standard « {el.get('nom')} » "
                                                                  "incohérente.")
            _exiger(standards.referentiel_du_standard(s) == el.get("referentiel"), "référentiel du standard "
                                                                                   "incohérent.")
        elif t == "ouvrage":
            d = objet(entree(el.get("entree"), "ouvrage"), "ouvrage")
            o = d.get("ouvrage") if isinstance(d, dict) else None
            _exiger(isinstance(o, dict) and d.get("format") == "ouvrage-genvar", "ouvrage mal formé.")
            assert isinstance(o, dict)
            _exiger(isinstance(o.get("ident_projet"), str) and RE_IDENT_PROJET.fullmatch(o["ident_projet"])
                    and o["ident_projet"] == el.get("ident"), "identifiant d'ouvrage invalide.")
            _exiger(empreinte_ouvrage(o) == el.get("empreinte"), f"empreinte de l'ouvrage « {el.get('nom')} » "
                                                                 "incohérente.")
            _exiger(str(_ref_ouvrage(o).get("ident") or ATELIER) == el.get("referentiel"),
                    "référentiel de l'ouvrage incohérent.")
    for el in elements:                     # dépendances : tout élément relève d'un référentiel transporté
        if el["type"] != "referentiel":
            _exiger(el.get("referentiel") in refs, f"« {el.get('nom')} » : son référentiel n'est pas dans le package.")
        if el["type"] == "standard":
            for dep in el.get("briques") or []:
                _exiger(dep in briques, f"standard « {el.get('nom')} » : brique « {dep} » absente du package.")
        if el["type"] == "ouvrage" and el.get("revision") is not None:
            revs = {r["numero"]: r["empreinte"] for r in refs[el["referentiel"]]["revisions"]}
            _exiger(isinstance(el["revision"], int) and el["revision"] in revs,
                    f"ouvrage « {el.get('nom')} » : révision de référence absente du package.")
    _exiger(len(utilisees) == len(set(utilisees)), "une entrée est partagée par deux éléments.")
    _exiger(set(utilisees) == set(p.entrees), "entrée déclarée mais rattachée à aucun élément.")


# ============================================================================================== analyse (aperçu)
class _Local:
    """État local lu une seule fois pour une analyse (aucune écriture)."""

    def __init__(self, base: str):
        self.base = base
        self.registre, self.attribues = _registre_local(base)
        self.standards = _donnees_standards(base)
        self.ouvrages = ouvrages_locaux(base)


def _element_apercu(el: dict, etat: str, actions: list[str], motifs: list[str] | None = None, **autres: Any) -> dict:
    proposee = "importer" if etat in ("nouveau", "mise_a_jour") and "importer" in actions else "ignorer"
    return {"cle": el["cle"], "type": el["type"], "ident": el.get("ident"), "nom": el.get("nom"),
            "referentiel": el.get("referentiel", el.get("ident") if el["type"] == "referentiel" else None),
            "etat": etat, "motifs": motifs or [], "actions": actions, "action_proposee": proposee, **autres}


def _etat_referentiel(el: dict, local: _Local) -> dict:
    ident = el["ident"]
    package = [r["numero"] for r in el["revisions"]]
    entree = local.registre.get(ident)
    if entree is None:
        if ident in local.attribues:
            return _element_apercu(el, "conflit", ["copie", "ignorer"],
                                   ["Identifiant déjà attribué sur ce poste à un référentiel disparu."],
                                   revisions={"package": package, "locales": []})
        nom = _nom_libre_referentiel(el["nom"], local)
        return _element_apercu(el, "nouveau", ["importer", "ignorer"],
                               [f"Le nom « {el['nom']} » est déjà pris : il sera importé sous « {nom} »."]
                               if nom != el["nom"] else [], revisions={"package": package, "locales": []},
                               nom_local=nom)
    depot = Depot(local.base, ident)
    try:
        locales = _revisions_locales(depot)
    except DepotRefuse as exc:
        return _element_apercu(el, "conflit", ["copie", "ignorer"], [f"Référentiel local altéré : {exc}"],
                               revisions={"package": package, "locales": []}, local={"nom": entree.get("nom")})
    infos: dict[str, Any] = {"revisions": {"package": package, "locales": sorted(locales)},
                             "local": {"nom": entree.get("nom"), "statut": entree.get("statut"),
                                       "tete": max(locales) if locales else None}}
    divergentes = [r["numero"] for r in el["revisions"] if r["numero"] in locales
                   and locales[r["numero"]] != r["empreinte"]]
    if divergentes:
        return _element_apercu(el, "conflit", ["copie", "ignorer"],
                               [f"Révision R{n:04d} publiée des deux côtés avec un contenu différent (empreintes "
                                "différentes) : conflit bloquant, aucune fusion." for n in divergentes[:3]], **infos)
    tete_locale = max(locales) if locales else 0
    if el["tete"] == tete_locale:
        motifs = ["Référentiel archivé sur ce poste."] if entree.get("statut") == "archivé" else []
        return _element_apercu(el, "identique", ["ignorer"], motifs, **infos)
    if el["tete"] < tete_locale:
        return _element_apercu(el, "plus_recent_local", ["ignorer", "copie"],
                               [f"Ce poste a déjà R{tete_locale:04d}, plus récente que R{el['tete']:04d} du "
                                "package."], **infos)
    bloquants = []
    if not locales:
        bloquants.append("Référentiel local sans historique de révisions : impossible de savoir s'il s'agit du même.")
    if entree.get("statut") == "archivé":
        bloquants.append("Référentiel archivé sur ce poste : désarchivez-le pour recevoir de nouvelles révisions.")
    try:
        if depot.brouillon() is not None:
            bloquants.append("Un brouillon est en cours sur ce poste : publiez-le ou supprimez-le d'abord.")
    except DepotRefuse:
        bloquants.append("Brouillon local illisible.")
    if bloquants:
        return _element_apercu(el, "conflit", ["copie", "ignorer"], bloquants, **infos)
    return _element_apercu(el, "mise_a_jour", ["importer", "copie", "ignorer"],
                           [f"Nouvelles révisions R{tete_locale + 1:04d} à R{el['tete']:04d} ajoutées à l'historique "
                            "local (les révisions existantes ne changent pas)."], **infos)


def _avec_fiche_client(el: dict, a: dict, local: _Local) -> dict:
    """Lot O10 : état de la fiche client transportée face à celle du poste. Jamais d'écrasement : une fiche locale
    différente est CONSERVÉE (motif affiché). Un référentiel identique dont seule la fiche manque sur ce poste passe
    en « mise à jour » (ajout de la fiche, rien d'autre ne change)."""
    fc = el.get("fiche_client")
    if not fc:
        return a
    locale = fiche_client.lire(el["ident"], local.base) if el["ident"] in local.registre else None
    etat = "nouvelle" if locale is None else "identique" if locale["empreinte"] == fc["empreinte"] else "différente"
    a["fiche_client"] = {"etat": etat, "logo": bool(fc.get("logo")), "empreinte": fc["empreinte"]}
    if etat == "différente" and a["etat"] in ("identique", "mise_a_jour", "plus_recent_local"):
        a["motifs"] = [*a["motifs"], "Fiche client (logo, couleur, pied de page) différente sur ce poste : la fiche "
                                     "locale est conservée (aucun écrasement). Retirez-la puis réimportez pour "
                                     "prendre celle du package."]
    elif etat == "nouvelle" and a["etat"] == "identique":
        statut = (local.registre.get(el["ident"]) or {}).get("statut")
        if statut == "archivé":
            a["motifs"] = [*a["motifs"], "Fiche client du package non ajoutée : référentiel archivé sur ce poste."]
        else:
            a.update(etat="mise_a_jour", actions=["importer", "ignorer"], action_proposee="importer",
                     motifs=[*a["motifs"], "Fiche client (logo, couleur, pied de page) ajoutée au référentiel de ce "
                                           "poste ; ses révisions sont déjà identiques."])
    elif etat == "nouvelle" and a["etat"] == "mise_a_jour":
        a["motifs"] = [*a["motifs"], "Fiche client (logo, couleur, pied de page) ajoutée."]
    return a


def _nom_libre_referentiel(nom: str, local: _Local, suffixe: str = "import") -> str:
    pris = {str(r.get("nom", "")).casefold() for r in local.registre.values()}
    nom = _texte(nom, 80) or "Référentiel importé"
    candidat, n = nom, 1
    while candidat.casefold() in pris:
        fin = f" ({suffixe})" if n == 1 else f" ({suffixe} {n})"
        candidat, n = nom[:80 - len(fin)] + fin, n + 1
    return candidat


def _contenu_bibliotheque(p: Package, el: dict) -> tuple[dict, list[bytes]]:
    return p.json(el["entree"]), [p.entrees[a] if a else b"" for a in el["annexes"]]


def _valeur_unique(element: dict, champs: tuple[str, ...]) -> tuple:
    return tuple(" ".join(str(element.get(c) or "").split()).casefold() for c in champs)


def _etat_bibliotheque(p: Package, el: dict, cible: str | None, base: str) -> dict:
    """État d'un élément de bibliothèque face au périmètre `cible` (None : périmètre encore inexistant)."""
    nom_cat = el["categorie"]
    cat = perimetres.categorie(nom_cat)
    e, annexes = _contenu_bibliotheque(p, el)
    copiable = nom_cat in COPIABLES
    socle = [x for x in perimetres.elements_socle(nom_cat)
             if any(_valeur_unique(x, u) == _valeur_unique(e, u) and any(_valeur_unique(e, u)) for u in cat.uniques)]
    if socle:
        return _element_apercu(el, "conflit", ["ignorer"], ["Un élément livré (socle) porte déjà ce nom ou ce code : "
                                                            "il est visible partout."], categorie=nom_cat,
                               conflit_socle=True)
    if cible is None:
        return _element_apercu(el, "nouveau", ["importer", "ignorer"], categorie=nom_cat)
    try:
        perimetres.exiger_inscriptible(cible, base)
        presents = perimetres.lire(nom_cat, cible, base)
    except perimetres.PerimetreRefuse as exc:
        return _element_apercu(el, "bloque", ["ignorer"], [str(exc)], categorie=nom_cat)
    conflits = [x for x in presents if str(x.get(cat.ident)) == el["ident"]
                or any(_valeur_unique(x, u) == _valeur_unique(e, u) and any(_valeur_unique(e, u))
                       for u in cat.uniques)]
    if not conflits:
        return _element_apercu(el, "nouveau", ["importer", "ignorer"], categorie=nom_cat)
    for x in conflits:
        locales = []
        for rang in range(len(cat.annexes)):
            try:
                locales.append(perimetres.lire_annexe(nom_cat, cible, str(x.get(cat.ident)), rang, base))
            except (OSError, perimetres.PerimetreRefuse):
                locales.append(b"")
        if len(conflits) == 1 and perimetres.empreinte_element(x, locales) == el["empreinte"]:
            return _element_apercu(el, "identique", ["ignorer"], categorie=nom_cat,
                                   local={"ident": x.get(cat.ident), "nom": x.get("nom")})
    return _element_apercu(el, "conflit", ["copie", "ignorer"] if copiable else ["ignorer"],
                           ["Un élément de même identifiant ou de même nom existe avec un contenu différent : il "
                            "n'est jamais remplacé." + ("" if copiable else " Ce type d'élément ne s'importe pas "
                                                                            "comme copie (code partagé).")],
                           categorie=nom_cat, local={"ident": conflits[0].get(cat.ident),
                                                     "nom": conflits[0].get("nom")})


def _etat_brique(p: Package, el: dict, cible: str | None, donnees: dict) -> dict:
    from . import standards
    b = p.json(el["entree"])
    liste = donnees["bibliotheque"].get(el["famille"], [])
    meme_ident = next((x for x in liste if x.get("ident") == el["ident"]), None)
    visibles = [x for x in liste if cible is not None and standards.perimetre_brique(x) in ("socle", cible)]
    meme_nom = [x for x in visibles if str(x.get("nom", "")).casefold() == str(b.get("nom", "")).casefold()]
    if cible is not None:
        for x in ([meme_ident] if meme_ident is not None else []) + meme_nom:
            if standards.perimetre_brique(x) in ("socle", cible) and empreinte_brique(x) == el["empreinte"]:
                return _element_apercu(el, "identique", ["ignorer"], famille=el["famille"],
                                       local={"ident": x["ident"], "nom": x.get("nom")})
    if meme_ident is None and not meme_nom:
        return _element_apercu(el, "nouveau", ["importer", "ignorer"], famille=el["famille"])
    motif = ("Une brique de même identifiant existe déjà (autre contenu ou autre référentiel)" if meme_ident is not None
             else "Une brique de même nom existe déjà avec un autre contenu")
    return _element_apercu(el, "conflit", ["copie", "ignorer"], [motif + " : une brique ne se remplace jamais."],
                           famille=el["famille"])


def _etat_standard(el: dict, s: dict, donnees: dict) -> dict:
    local = next((x for x in donnees["standards"] if x.get("ident") == el["ident"]), None)
    if local is None:
        if any(str(x.get("nom", "")).casefold() == str(s.get("nom", "")).casefold() for x in donnees["standards"]):
            return _element_apercu(el, "nouveau", ["importer", "ignorer"],
                                   [f"Le nom « {s['nom']} » est déjà pris : il sera importé sous un nom suffixé."])
        return _element_apercu(el, "nouveau", ["importer", "ignorer"])
    infos: dict[str, Any] = {"local": {"ident": local.get("ident"), "nom": local.get("nom"), "version": local.get("version")}}
    if empreinte_standard(local) == el["empreinte"]:
        return _element_apercu(el, "identique", ["ignorer"], **infos)
    if int(local.get("version") or 0) > int(s.get("version") or 0):
        return _element_apercu(el, "plus_recent_local", ["ignorer", "copie"],
                               [f"Ce poste a la version {local.get('version')}, plus récente que la version "
                                f"{s.get('version')} du package."], **infos)
    return _element_apercu(el, "conflit", ["copie", "ignorer"],
                           ["Un standard de même identifiant existe avec un contenu différent : il n'est jamais "
                            "remplacé."], **infos)


def _etat_ouvrage(el: dict, ouvrages: dict[str, dict]) -> dict:
    o = ouvrages.get(el["ident"])
    if o is None:
        return _element_apercu(el, "nouveau", ["importer", "ignorer"], repere=el.get("repere"))
    infos: dict[str, Any] = {"repere": el.get("repere"), "local": {"fichier": os.path.basename(o["chemin"]),
                                                   "libelle": o["libelle"], "modifie_le": o["modifie_le"]}}
    if o["empreinte"] == el["empreinte"]:
        return _element_apercu(el, "identique", ["ignorer"], **infos)
    if o["modifie_le"] and o["modifie_le"] > str(el.get("modifie_le") or ""):
        return _element_apercu(el, "plus_recent_local", ["ignorer", "copie"],
                               ["L'ouvrage de ce poste a été modifié après celui du package."], **infos)
    return _element_apercu(el, "conflit", ["copie", "ignorer"],
                           ["Un ouvrage de même identifiant existe avec un contenu différent : il n'est jamais "
                            "remplacé."], **infos)


def analyser(package: bytes | Package, base: str | None = None) -> dict:
    """APERÇU d'import : intégrité et compatibilité (package entier), puis, pour chaque élément, son état face aux
    données de ce poste (nouveau, identique, mise à jour, plus récent localement, conflit, bloqué), les actions
    possibles et l'action proposée. RIEN n'est écrit. `empreinte` sert de confirmation à `appliquer` : un aperçu
    périmé (données locales changées) est refusé."""
    p = package if isinstance(package, Package) else lire(package)
    base = base or chemins.dossier_donnees()
    local = _Local(base)
    sortie: list[dict] = []
    etats_ref: dict[str, dict] = {}
    for el in p.elements:
        if el["type"] == "referentiel":
            a = _avec_fiche_client(el, _etat_referentiel(el, local), local)
            etats_ref[el["ident"]] = a
            sortie.append(a)
    for el in p.elements:
        if el["type"] == "referentiel":
            continue
        ident_ref = el["referentiel"]
        cible = ident_ref if ident_ref in local.registre else None
        depend = [f"referentiel:{ident_ref}"]
        if el["type"] == "bibliotheque":
            a = _etat_bibliotheque(p, el, cible, base)
        elif el["type"] == "brique":
            a = _etat_brique(p, el, cible, local.standards)
        elif el["type"] == "standard":
            a = _etat_standard(el, p.json(el["entree"]), local.standards)
            depend += [f"brique:{b}" for b in el.get("briques") or []]
        else:
            a = _etat_ouvrage(el, local.ouvrages)
            a["revision"] = el.get("revision")
        a["depend_de"] = depend
        if "copie" in etats_ref[ident_ref]["actions"] and a["etat"] != "bloque" and not a.get("conflit_socle"):
            # Le référentiel peut être importé comme copie : ses éléments peuvent alors y être placés (périmètre
            # neuf). « importer » ne remplace toujours rien : réévalué à l'écriture face au périmètre réel.
            ajout = {"bibliotheque": "importer", "brique": "copie"}.get(el["type"])
            if el["type"] == "standard" and a["etat"] == "identique":
                ajout = "copie"
            if ajout and ajout not in a["actions"]:
                a["actions"] = [ajout, *a["actions"]] if ajout == "importer" else [*a["actions"], ajout]
        sortie.append(a)
    resume = {e: sum(1 for a in sortie if a["etat"] == e) for e in ETATS}
    signature = {"package": p.empreinte,
                 "etats": [[a["cle"], a["etat"], a["motifs"], a.get("local"), a["actions"]] for a in sortie]}
    return {"package": p.resume(), "compatibilite": {"version_format": p.manifeste["version_format"],
                                                     "formats_lus": list(FORMATS_LUS),
                                                     "ogias_version_min": p.manifeste["ogias_version_min"],
                                                     "ogias_version_installee": VERSION, "compatible": True},
            "integrite": {"controlee": True, "entrees": len(p.entrees), "empreinte_globale": p.empreinte},
            "elements": sortie, "resume": resume, "empreinte": _sha(_canonique(signature))}


# ============================================================================================== application
class _Transaction:
    """Stockage local qui note l'état d'avant de chaque clé écrite, pour défaire un élément entier en cas d'échec
    (tout ou rien par élément). Implémente l'interface `Stockage`."""

    def __init__(self, base: str):
        self.local = StockageLocal(base)
        self.avant: dict[str, bytes | None] = {}

    def proteger(self, cle: str) -> None:
        if cle not in self.avant:
            self.avant[cle] = self.local.lire_octets(cle) if self.local.existe(cle) else None

    def chemin(self, cle: str) -> str:
        return self.local.chemin(cle)

    def existe(self, cle: str) -> bool:
        return self.local.existe(cle)

    def lire_json(self, cle: str) -> Any:
        return self.local.lire_json(cle)

    def ecrire_json(self, cle: str, donnees: Any, *, remplacer: bool = True, indent: int | None = 1) -> None:
        self.proteger(cle)
        self.local.ecrire_json(cle, donnees, remplacer=remplacer, indent=indent)

    def lire_octets(self, cle: str) -> bytes:
        return self.local.lire_octets(cle)

    def ecrire_octets(self, cle: str, octets: bytes, *, remplacer: bool = True) -> None:
        self.proteger(cle)
        self.local.ecrire_octets(cle, octets, remplacer=remplacer)

    def lister(self, cle: str) -> list[str]:
        return self.local.lister(cle)

    def deplacer(self, source: str, cible: str) -> None:
        self.proteger(source)
        self.proteger(cible)
        self.local.deplacer(source, cible)

    def supprimer(self, cle: str) -> None:
        self.proteger(cle)
        self.local.supprimer(cle)

    def verrou(self, cle: str) -> Any:
        return self.local.verrou(cle)

    def annuler(self) -> None:
        """Remet chaque clé écrite dans son état d'avant (fichier supprimé s'il n'existait pas)."""
        for cle, octets in reversed(list(self.avant.items())):
            try:
                if octets is None:
                    self.local.supprimer(cle)
                else:
                    self.local.ecrire_octets(cle, octets)
            except OSError:
                continue
        self.avant.clear()


class _Application:
    def __init__(self, p: Package, base: str, auteur: str, motif: str):
        self.p, self.base, self.qui, self.motif = p, base, auteur, motif
        self.refs: dict[str, str | None] = {}          # référentiel du package → référentiel local
        self.briques: dict[str, str | None] = {}       # « famille:ident » du package → identifiant local
        self.refs_mis_a_jour: list[str] = []

    def provenance(self, el: dict, **autres: Any) -> dict:
        m = self.p.manifeste
        return {"origine": "package", "package": m["ident"], "package_auteur": m.get("auteur", ""),
                "package_cree_le": m.get("cree_le", ""), "empreinte_package": m["empreinte_globale"],
                "ogias_version": m.get("ogias_version", ""), "element_source": el.get("ident"),
                "empreinte_source": el.get("empreinte", ""), "importe_le": _maintenant(), "auteur": self.qui,
                "motif": self.motif, **autres}

    def libelle(self) -> str:
        return f"package {self.p.ident[:12]} de {self.p.manifeste.get('auteur') or 'auteur inconnu'}" + (
            f" — {self.motif}" if self.motif else "")

    def tracer(self, ref: str, action: str, detail: str, empreinte_: str = "") -> None:
        try:
            Depot(self.base, ref).tracer(action, detail, empreinte_, None, self.qui)
        except Exception:                                # noqa: BLE001 — journal au mieux
            pass

    # ------------------------------------------------------------------ référentiel
    def referentiel(self, el: dict, a: dict, action: str, tx: _Transaction) -> tuple[str, str]:
        from .referentiels import Registre, RegistreRefuse, provenance_package
        revisions = [(r["numero"], self.p.entrees[r["entree"]]) for r in el["revisions"]]
        reg = Registre(self.base, stockage=tx)
        try:
            if action == "importer" and a["etat"] == "mise_a_jour":
                depot = Depot(self.base, el["ident"], stockage=tx)
                locales = depot.numeros_revisions()
                nouvelles = [x for x in revisions if x[0] > (locales[-1] if locales else 0)]
                if nouvelles:                    # lot O10 : une mise à jour peut n'apporter que la fiche client
                    depot.importer_revisions(nouvelles, self.qui, f"Mise à jour depuis le {self.libelle()}")
                    self.journal_source(tx, el, el["ident"])
                    self.refs_mis_a_jour.append(el["ident"])
                self.fiche_client(el, el["ident"], tx)
                return el["ident"], "mis à jour"
            copie = action == "copie"
            derniere = Depot.lire_revision_octets(revisions[-1][1], revisions[-1][0])
            prov = provenance_package(el["ident"], el["nom"], el["tete"],
                                      str(derniere["donnees"]["catalogue"].get("version", "")), el["empreinte"],
                                      {"ident": self.p.ident, "auteur": self.p.manifeste.get("auteur", ""),
                                       "cree_le": self.p.manifeste.get("cree_le", ""),
                                       "empreinte": self.p.empreinte,
                                       "ogias_version": self.p.manifeste.get("ogias_version", ""),
                                       "importe_le": _maintenant(), "importe_par": self.qui,
                                       "mode": "copie" if copie else "identifiant conservé",
                                       "provenance_origine": copy.deepcopy(el.get("provenance") or {})})
            nom = reg.nom_disponible(el["nom"], "copie importée" if copie else "import")
            entree = reg.inscrire_import(nom, el.get("client", ""), revisions, prov,
                                         ident=None if copie else el["ident"], auteur=self.qui,
                                         motif=("Import comme copie" if copie else "Import")
                                         + f" de « {el['nom']} » ({el['ident']}) R{el['tete']:04d} depuis le "
                                         + self.libelle())
        except (RegistreRefuse, DepotRefuse) as exc:
            raise PackageRefuse(str(exc)) from None
        self.journal_source(tx, el, entree["ident"])
        self.fiche_client(el, entree["ident"], tx)
        return entree["ident"], "copie" if copie else "importé"

    def fiche_client(self, el: dict, ident: str, tx: _Transaction) -> None:
        """Lot O10 : fiche du client transportée, recontrôlée (logo réécrit en PNG) et ajoutée seulement si le
        référentiel local n'en a pas (jamais d'écrasement). Tracée au journal du référentiel."""
        fc = el.get("fiche_client")
        if not fc or fiche_client.lire(ident, self.base, tx) is not None:
            return
        try:
            fiche, propre = fiche_client.lire_package(self.p.entrees[fc["entree"]],
                                                      self.p.entrees[fc["logo"]] if fc.get("logo") else b"")
        except fiche_client.FicheRefusee as exc:
            raise PackageRefuse(str(exc)) from None
        fiche_client.ecrire_import(tx, ident, fiche, propre)
        Depot(self.base, ident, stockage=tx).tracer(
            "fiche client", f"Fiche client v{fiche['version']} reçue du {self.libelle()}",
            fiche_client.contenu_empreinte(fiche), None, self.qui)

    def journal_source(self, tx: _Transaction, el: dict, ident: str) -> None:
        """Le journal de traçabilité du poste d'origine est gardé tel quel à côté du référentiel (traçabilité)."""
        if el.get("journal"):
            tx.ecrire_octets(f"{chemins.cle_referentiel(ident)}/imports/{self.p.ident}/journal_tracabilite.json",
                             self.p.entrees[el["journal"]], remplacer=False)

    def cible(self, el: dict) -> str:
        cible = self.refs.get(el["referentiel"])
        if cible is None:
            raise PackageRefuse("Son référentiel n'a pas été importé sur ce poste : élément non importé.")
        return cible

    # ------------------------------------------------------------------ bibliothèque
    def bibliotheque(self, el: dict, action: str, tx: _Transaction) -> tuple[str, str]:
        nom_cat = el["categorie"]
        cat = perimetres.categorie(nom_cat)
        cible = self.cible(el)
        e, annexes = _contenu_bibliotheque(self.p, el)
        with perimetres.operation(cible, self.base):
            a = _etat_bibliotheque(self.p, el, cible, self.base)
            if a["etat"] == "identique":
                return str(a["local"]["ident"]), "identique"
            if action == "importer" and a["etat"] != "nouveau":
                raise PackageRefuse("Un élément de même identifiant ou de même nom existe désormais dans ce "
                                    "référentiel : rien n'est remplacé (importez-le comme copie ou ignorez-le).")
            if action == "copie" and nom_cat not in COPIABLES:
                raise PackageRefuse("Ce type d'élément ne s'importe pas comme copie.")
            presents = perimetres.lire(nom_cat, cible, self.base)
            nouveau = {k: copy.deepcopy(v) for k, v in e.items() if k not in ("perimetre", "lecture_seule", "livree")}
            prov = self.provenance(el, source=el["referentiel"], mode=action)
            if isinstance(e.get("provenance"), dict):
                prov["provenance_anterieure"] = copy.deepcopy(e["provenance"])
            if action == "copie":
                pris = {str(x.get(cat.ident)) for x in presents}
                ident = uuid.uuid4().hex[:12]
                while ident in pris:
                    ident = uuid.uuid4().hex[:12]
                nouveau[cat.ident] = ident
                noms = {_valeur_unique(x, u) for x in presents for u in cat.uniques}
                base_nom = _texte(e.get("nom") or ident, 50)
                n = 1
                while any(_valeur_unique(nouveau, u) in noms for u in cat.uniques):
                    nouveau["nom"] = f"{base_nom} (import)" if n == 1 else f"{base_nom} (import {n})"
                    n += 1
            nouveau["provenance"] = prov
            ident = str(nouveau[cat.ident])
            if cat.controle:
                perimetres._fonction(cat.controle)(nouveau, cible, "")
            for rang, octets in enumerate(annexes):
                if octets:
                    tx.ecrire_octets(perimetres.cle(cible, perimetres._cle_annexe(cat, cat.annexes[rang], ident)),
                                     octets, remplacer=False)
            tx.ecrire_octets(perimetres.cle(cible, cat.index), perimetres.serialiser(nom_cat, [*presents, nouveau]))
        self.tracer(cible, "import de package", f"{nom_cat} : « {nouveau.get('nom') or ident} » "
                    + ("importé comme copie" if action == "copie" else "importé") + f" depuis le {self.libelle()}",
                    el["empreinte"])
        return ident, "copie" if action == "copie" else "importé"

    # ------------------------------------------------------------------ briques et standards
    def brique(self, el: dict, action: str, tx: _Transaction) -> tuple[str, str]:
        from . import standards
        cible = self.cible(el)
        b = self.p.json(el["entree"])
        with perimetres.operation(cible, self.base):
            tx.proteger(FICHIER_STANDARDS)
            donnees = standards._charger()
            a = _etat_brique(self.p, el, cible, donnees)
            if a["etat"] == "identique":
                return str(a["local"]["ident"]), "identique"
            if action == "importer" and a["etat"] != "nouveau":
                raise PackageRefuse("Une brique de même identifiant ou de même nom existe désormais : rien n'est "
                                    "remplacé (importez-la comme copie ou ignorez-la).")
            liste = donnees["bibliotheque"].setdefault(el["famille"], [])
            nouvelle = {k: copy.deepcopy(v) for k, v in b.items() if k not in ("perimetre", "provenance")}
            prov = self.provenance(el, source=el["referentiel"], mode=action)
            if isinstance(b.get("provenance"), dict):
                prov["provenance_anterieure"] = copy.deepcopy(b["provenance"])
            if action == "copie":
                visibles = [x for x in liste if standards.perimetre_brique(x) in ("socle", cible)]
                nom = _texte(b.get("nom"), 60)
                candidat, n = nom, 1
                while any(str(x.get("nom", "")).casefold() == candidat.casefold() for x in visibles):
                    candidat = f"{nom[:46]} (import)" if n == 1 else f"{nom[:46]} (import {n})"
                    n += 1
                nouvelle["nom"] = candidat
                nouvelle["ident"] = standards._ident(candidat, liste)
            if cible != ATELIER:
                nouvelle["perimetre"] = cible
            nouvelle["provenance"] = prov
            liste.append(nouvelle)
            standards._ecrire(donnees)
        self.tracer(cible, "import de package", f"brique « {nouvelle['nom']} » "
                    + ("importée comme copie" if action == "copie" else "importée") + f" depuis le {self.libelle()}",
                    el["empreinte"])
        return str(nouvelle["ident"]), "copie" if action == "copie" else "importé"

    def brique_existante(self, el: dict) -> str | None:
        """Brique ignorée : identifiant de la brique locale identique quand elle existe (les standards qui l'emploient
        restent importables), sinon None."""
        cible = self.refs.get(el["referentiel"])
        if cible is None:
            return None
        a = _etat_brique(self.p, el, cible, _donnees_standards(self.base))
        return str(a["local"]["ident"]) if a["etat"] == "identique" else None

    def standard(self, el: dict, action: str, tx: _Transaction) -> tuple[str, str]:
        from . import standards
        cible = self.cible(el)
        s = self.p.json(el["entree"])
        briques = copy.deepcopy(s["briques"])
        if cible != el["referentiel"]:
            briques["referentiel"] = (copy.deepcopy(standards.BRIQUES_FIXES["referentiel"]) if cible == ATELIER else
                                      {"ident": f"referentiel-{cible}", "nom": f"Référentiel « "
                                       f"{_registre_local(self.base)[0].get(cible, {}).get('nom', cible)} »",
                                       "source": cible})
        for dep in el.get("briques") or []:
            famille = dep.split(":", 1)[0]
            local = self.briques.get(dep)
            if local is None:
                raise PackageRefuse(f"La brique « {dep} » du standard n'a pas été importée : standard non importé.")
            if briques.get(famille, {}).get("ident") != local:
                briques[famille] = {**briques[famille], "ident": local}
        with perimetres.operation(cible, self.base):
            tx.proteger(FICHIER_STANDARDS)
            donnees = standards._charger()
            a = _etat_standard(el, s, donnees)
            if a["etat"] == "identique" and briques == s["briques"]:
                return str(el["ident"]), "identique"
            if action == "importer" and a["etat"] != "nouveau":
                raise PackageRefuse("Un standard de même identifiant existe désormais : rien n'est remplacé "
                                    "(importez-le comme copie ou ignorez-le).")
            existants = donnees["standards"]
            nouveau = {**copy.deepcopy(s), "briques": briques}
            nom = _texte(s.get("nom"), 60)
            candidat, n = nom, 1
            while any(str(x.get("nom", "")).casefold() == candidat.casefold() for x in existants):
                candidat = f"{nom[:46]} (import)" if n == 1 else f"{nom[:46]} (import {n})"
                n += 1
            nouveau["nom"] = candidat
            if action == "copie" or any(x.get("ident") == s["ident"] for x in existants):
                nouveau["ident"] = standards._ident(candidat, existants)
            nouveau["provenance"] = self.provenance(el, source=el["referentiel"], mode=action)
            existants.append(nouveau)
            standards._ecrire(donnees)
        self.tracer(cible, "import de package", f"standard « {nouveau['nom']} » v{nouveau.get('version')} "
                    + ("importé comme copie" if action == "copie" else "importé") + f" depuis le {self.libelle()}",
                    el["empreinte"])
        return str(nouveau["ident"]), "copie" if action == "copie" else "importé"

    # ------------------------------------------------------------------ ouvrage
    def ouvrage(self, el: dict, action: str, tx: _Transaction) -> tuple[str, str]:
        from .modele import Ouvrage
        from .rattachement import entree_journal
        cible = self.cible(el)
        octets = self.p.entrees[el["entree"]]
        d = json.loads(octets.decode("utf-8"))
        o = d["ouvrage"]
        ref = _ref_ouvrage(o)
        n = ref.get("revision")
        if n is not None and ref.get("empreinte"):
            try:
                locale = Depot(self.base, cible).revision(int(n))["empreinte"]
            except DepotRefuse:
                locale = ""
            if locale != ref["empreinte"]:
                raise PackageRefuse(f"La révision R{int(n):04d} de référence de l'ouvrage diffère sur ce poste (ou y "
                                    "manque) : importez son référentiel comme copie, puis l'ouvrage.")
        a = _etat_ouvrage(el, ouvrages_locaux(self.base))
        if a["etat"] == "identique":
            return el["ident"], "identique"
        if action == "importer" and a["etat"] != "nouveau":
            raise PackageRefuse("Un ouvrage de même identifiant existe désormais : rien n'est remplacé (importez-le "
                                "comme copie ou ignorez-le).")
        modifie = action == "copie" or cible != el["referentiel"]
        if modifie:
            if cible != el["referentiel"]:
                nom_cible = _registre_local(self.base)[0].get(cible, {}).get("nom", cible)
                o["referentiel"] = {**ref, "ident": cible, "nom": nom_cible} if ref else {
                    "ident": cible, "nom": nom_cible, "revision": None, "empreinte": "", "le": _maintenant()}
            if action == "copie":
                o["ident_projet"] = uuid.uuid4().hex
            o["provenance"] = self.provenance(el, ident_projet=el["ident"], fichier=el.get("fichier", ""),
                                              referentiel=el["referentiel"], revision=n, mode=action)
            o.setdefault("journal_referentiel", []).append(entree_journal(
                "import de package", ("Importé comme copie" if action == "copie" else "Importé")
                + f" depuis le {self.libelle()}" + (f" ; référentiel « {el['referentiel']} » → « {cible} »"
                                                     if cible != el["referentiel"] else ""),
                referentiel=cible, revision_avant=n, revision_apres=n))
            octets = json.dumps(d, ensure_ascii=False, indent=1).encode("utf-8")
        base_nom = re.sub(r"[^A-Za-z0-9_-]+", "_", str(el.get("fichier") or "ouvrage").removesuffix(".ouvrage.json")
                          )[:60].strip("_-") or "ouvrage"
        if action == "copie":
            base_nom += "_import"
        nom, k = f"{base_nom}.ouvrage.json", 2
        while tx.existe(f"{DOSSIER_PROJETS}/{nom}"):
            nom, k = f"{base_nom}_{k}.ouvrage.json", k + 1
        cle = f"{DOSSIER_PROJETS}/{nom}"
        tx.ecrire_octets(cle, octets, remplacer=False)
        try:
            Ouvrage.ouvrir(tx.chemin(cle))
        except Exception as exc:                         # noqa: BLE001 — l'ouvrage écrit doit s'ouvrir
            raise PackageRefuse(f"L'ouvrage importé ne s'ouvre pas ({type(exc).__name__}) : import annulé.") from None
        self.tracer(cible, "import de package", f"ouvrage « {el.get('nom')} » ({nom}) "
                    + ("importé comme copie" if action == "copie" else "importé") + f" depuis le {self.libelle()}",
                    el["empreinte"])
        return str(o["ident_projet"]), "copie" if action == "copie" else "importé"


ORDRE = ("referentiel", "bibliotheque", "brique", "standard", "ouvrage")


def appliquer(package: bytes | Package, decisions: dict, empreinte_apercu: str, *, confirmer: bool = False,
              auteur: str = "", motif: str = "", base: str | None = None) -> dict:
    """Applique un package après CONFIRMATION explicite, élément par élément.

    - Le package est relu et entièrement contrôlé, l'aperçu recalculé : `empreinte_apercu` doit être celle de
      l'aperçu affiché (sinon : aperçu périmé, rien n'est écrit).
    - `decisions` : {clé d'élément: "importer" | "copie" | "ignorer"} parmi les actions proposées par l'aperçu ; un
      élément absent est IGNORÉ (rien n'est importé implicitement).
    - Jamais d'écrasement : « importer » ne crée que du nouveau (ou ajoute des révisions qui prolongent l'historique) ;
      « copie » crée sous un nouvel identifiant local, avec provenance ; un élément identique n'est pas dupliqué.
    - Tout ou rien par élément : en cas d'échec, les écritures de l'élément sont défaites et les éléments qui en
      dépendent ne sont pas importés.
    Rend {"package", "resultats": [{cle, type, nom, action, resultat, ident_local, message}], "resume"}."""
    if confirmer is not True:
        raise PackageRefuse("Confirmation explicite requise : rien n'a été importé.")
    p = package if isinstance(package, Package) else lire(package)
    base = base or chemins.dossier_donnees()
    apercu = analyser(p, base)
    if not isinstance(empreinte_apercu, str) or empreinte_apercu != apercu["empreinte"]:
        raise PackageRefuse("Aperçu périmé : les données de ce poste ou le package ont changé depuis l'aperçu. "
                            "Relancez l'aperçu ; rien n'a été importé.")
    if not isinstance(decisions, dict):
        raise PackageRefuse("Décisions d'import invalides.")
    par_cle = {a["cle"]: a for a in apercu["elements"]}
    for cle, action in decisions.items():
        if cle not in par_cle:
            raise PackageRefuse(f"Élément inconnu du package : « {str(cle)[:80]} ».")
        if action not in par_cle[cle]["actions"]:
            a = par_cle[cle]
            raise PackageRefuse(f"Action « {str(action)[:20]} » impossible pour « {a['nom']} » ({a['etat']}) : "
                                f"choisissez {' ou '.join('« ' + x + ' »' for x in a['actions'])}. Rien n'a été "
                                "importé.")
    qui = _texte(auteur or auteur_par_defaut(), 60)
    app = _Application(p, base, qui, _texte(motif, 300))
    registre, _ = _registre_local(base)
    resultats = []
    elements = sorted(p.elements, key=lambda e: ORDRE.index(e["type"]))
    for el in elements:
        a = par_cle[el["cle"]]
        action = decisions.get(el["cle"], "ignorer")
        ligne = {"cle": el["cle"], "type": el["type"], "nom": el.get("nom"), "etat": a["etat"], "action": action,
                 "resultat": "", "ident_local": None, "message": ""}
        resultats.append(ligne)
        if el["type"] == "referentiel" and action == "ignorer":
            app.refs[el["ident"]] = el["ident"] if el["ident"] in registre else None
            ligne.update(resultat="identique" if a["etat"] == "identique" else "ignoré",
                         ident_local=app.refs[el["ident"]])
            continue
        if el["type"] == "brique" and action == "ignorer":
            ident_local = app.brique_existante(el)
            app.briques[f"{el['famille']}:{el['ident']}"] = ident_local
            ligne.update(resultat="identique" if ident_local else "ignoré", ident_local=ident_local)
            continue
        if action == "ignorer":
            ligne["resultat"] = "identique" if a["etat"] == "identique" else "ignoré"
            continue
        tx = _Transaction(base)
        try:
            if el["type"] == "referentiel":
                ident, resultat = app.referentiel(el, a, action, tx)
                app.refs[el["ident"]] = ident
            elif el["type"] == "bibliotheque":
                ident, resultat = app.bibliotheque(el, action, tx)
            elif el["type"] == "brique":
                ident, resultat = app.brique(el, action, tx)
                app.briques[f"{el['famille']}:{el['ident']}"] = ident
            elif el["type"] == "standard":
                ident, resultat = app.standard(el, action, tx)
            else:
                ident, resultat = app.ouvrage(el, action, tx)
            ligne.update(resultat=resultat, ident_local=ident)
        except Exception as exc:                         # noqa: BLE001 — tout ou rien : l'élément est défait
            tx.annuler()
            if el["type"] == "referentiel":
                app.refs[el["ident"]] = el["ident"] if el["ident"] in registre else None
            if el["type"] == "brique":
                app.briques[f"{el['famille']}:{el['ident']}"] = None
            message = str(exc) if isinstance(exc, (ValueError, OSError)) else \
                f"Erreur inattendue ({type(exc).__name__}) : élément non importé."
            ligne.update(resultat="échec", message=message + " Rien n'a été écrit pour cet élément.")
    resume = {r: sum(1 for x in resultats if x["resultat"] == r)
              for r in ("importé", "mis à jour", "copie", "identique", "ignoré", "échec")}
    _journal_imports(base, p, qui, app.motif, resultats)
    return {"package": p.resume(), "resultats": resultats, "resume": resume,
            "referentiels_mis_a_jour": app.refs_mis_a_jour}


def _journal_imports(base: str, p: Package, qui: str, motif: str, resultats: list[dict]) -> None:
    """Journal des imports de packages du poste (Packages/journal_imports.json), entrées chaînées par empreinte.
    Au mieux : un journal impossible à écrire n'annule pas l'import déjà fait."""
    st = StockageLocal(base)
    try:
        entrees = st.lire_json(JOURNAL_IMPORTS).get("entrees", []) if st.existe(JOURNAL_IMPORTS) else []
        entree = {"numero": len(entrees) + 1, "date": _maintenant(), "auteur": qui, "motif": motif,
                  "package": p.ident, "empreinte_package": p.empreinte,
                  "package_auteur": p.manifeste.get("auteur", ""), "package_cree_le": p.manifeste.get("cree_le", ""),
                  "ogias_version": p.manifeste.get("ogias_version", ""),
                  "elements": [{k: r[k] for k in ("cle", "action", "resultat", "ident_local")} for r in resultats],
                  "precedent": empreinte(entrees[-1]) if entrees else ""}
        st.ecrire_json(JOURNAL_IMPORTS, {"entrees": entrees + [entree]})
    except (OSError, ValueError, AttributeError):
        pass


def journal_imports(base: str | None = None) -> list[dict]:
    """Entrées du journal des imports de packages (liste vide s'il n'existe pas)."""
    st = StockageLocal(base or chemins.dossier_donnees())
    try:
        return list(st.lire_json(JOURNAL_IMPORTS).get("entrees", [])) if st.existe(JOURNAL_IMPORTS) else []
    except (OSError, ValueError, AttributeError):
        return []
