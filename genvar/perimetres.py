"""Périmètres des bibliothèques (lot 3 du référentiel par client, décisions § 8.3 et § 8.4 de
docs/NOTE_CONCEPTION_REFERENTIEL_CLIENT.md).

Une BIBLIOTHÈQUE (formats appris, modèles de livrables, profils d'import, gammes de matériel déclarées, attributs
d'équipement, listes de la fiche ouvrage, briques des standards) existe à deux niveaux :

- le SOCLE : ce qui est livré avec le programme (gammes livrées, listes par défaut, briques initiales des standards).
  Il est visible partout, en LECTURE SEULE ;
- le PÉRIMÈTRE d'un référentiel du registre (genvar/referentiels.py) : ce que l'atelier a créé pour ce référentiel,
  donc pour ce client. Un élément d'un périmètre n'est visible que dans ce périmètre.

Règles
- Aucune propagation implicite : rien ne passe d'un périmètre à un autre sans l'action explicite `copier_depuis`,
  qui enregistre la provenance (source, date, empreinte) et refuse tout écrasement non confirmé.
- Migration sans perte : le périmètre « atelier » EST l'emplacement historique de chaque bibliothèque (mêmes fichiers,
  mêmes octets, aucun déplacement). Les autres périmètres vivent sous Referentiel/clients/<identifiant>/bibliotheques/,
  avec la même disposition relative.
- Lecture : référentiel inscrit (archivé compris) ; écriture : référentiel inscrit et actif. Le socle ne s'écrit
  jamais. L'Atelier se lit et s'écrit sans accès au registre (comportement d'avant les référentiels).
- Les écritures passent par le stockage abstrait du lot 1 (genvar/stockage.py) : écriture atomique sous verrou
  d'opération du périmètre. La sérialisation de chaque bibliothèque est celle d'avant le lot 3, octet pour octet.

Ce module ne contient aucune règle métier ni règle propre à un client : il dit seulement OÙ se lit et s'écrit un
élément, et COMMENT il passe explicitement d'un périmètre à un autre.
"""
from __future__ import annotations

import copy
import hashlib
import importlib
import json
import os
import re
import threading
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Callable, Iterator

from . import chemins
from .stockage import StockageLocal

SOCLE = "socle"
ATELIER = chemins.REFERENTIEL_DEFAUT
RACINE_CLIENT = chemins.DOSSIER_REFERENTIEL + "/clients/{ident}/bibliotheques"
VERROU = ".bibliotheques.lock"
ATTENTE_VERROU = 5.0                      # secondes : deux écritures simultanées du même serveur se succèdent
RE_ELEMENT = re.compile(r"[0-9a-f]{12}")


class PerimetreRefuse(ValueError):
    """Opération refusée sur un périmètre ; rien n'a été modifié. Le message s'affiche tel quel."""


class CopieRefusee(PerimetreRefuse):
    """Copie refusée ; `apercu` décrit l'élément de la source et celui, déjà présent, de la cible."""

    def __init__(self, message: str, apercu: dict | None = None):
        super().__init__(message)
        self.apercu = apercu or {}


@dataclass(frozen=True)
class Categorie:
    """Bibliothèque rangée en index : {"version": 1, <champ>: [éléments]} dans le fichier `index`."""
    nom: str
    libelle: str
    index: str                                    # clé relative à la racine du périmètre
    champ: str                                    # liste des éléments dans l'index
    ident: str = "ident"                          # champ identifiant d'un élément
    indent: int = 1                               # sérialisation d'avant le lot 3, à l'identique
    annexes: tuple[str, ...] = ()                 # fichiers d'un élément, relatifs à la racine ({ident})
    uniques: tuple[tuple[str, ...], ...] = ()     # champs qui ne doivent pas se répéter dans un périmètre
    illisible: str = ""                           # message d'index illisible (celui du module)
    socle: str = ""                               # « module:fonction » rendant les éléments livrés (lecture seule)
    controle: str = ""                            # « module:fonction(element, cible, ident_remplace) » avant copie
    nettoyer: tuple[str, ...] = field(default=())  # champs propres au périmètre d'origine, retirés à la copie


CATEGORIES: dict[str, Categorie] = {
    "formats_appris": Categorie(
        "formats_appris", "Formats d'import et d'export appris", "formats_appris/index.json", "formats",
        annexes=("formats_appris/{ident}.xlsx",), uniques=(("nom",),),
        illisible="Index des formats appris illisible : aucun écrasement effectué."),
    "modeles_livrables": Categorie(
        "modeles_livrables", "Modèles de livrables", "modeles_livrables/index.json", "modeles", indent=2,
        annexes=("modeles_livrables/{ident}.modele",), uniques=(("nom",),),
        illisible="Index des modèles de livrables illisible : aucun écrasement effectué."),
    "profils_import": Categorie(
        "profils_import", "Profils d'import", "profils_import/index.json", "profils", uniques=(("nature", "nom"),),
        illisible="Index des profils d'import illisible : aucun écrasement effectué."),
    "gammes_materiel": Categorie(
        "gammes_materiel", "Gammes de matériel déclarées", "gammes_materiel/index.json", "gammes",
        uniques=(("code",), ("nom",)), socle="genvar.gammes_materiel:livrees",
        controle="genvar.gammes_materiel:controler_copie",
        illisible="Index des gammes de matériel illisible : aucun écrasement effectué."),
    "attributs": Categorie(
        "attributs", "Attributs d'équipement", "attributs_equipements.json", "attributs", ident="code", indent=2,
        uniques=(("code",),),
        illisible="Fichier des attributs d'équipement illisible : aucun écrasement effectué."),
}

# Bibliothèques qui ne sont pas rangées en index (listes de la fiche ouvrage, briques des standards) : leur module
# fournit l'aperçu et la copie ; ce module garde l'API unique, la résolution des périmètres et la provenance.
SPECIALES: dict[str, str] = {"briques_standards": "genvar.standards"}
_SPECIALES_INSCRITES: dict[str, Any] = {}


def inscrire_speciale(nom: str, module: Any) -> None:
    """Inscrit une bibliothèque non indexée (module exposant `apercu_copie` et `copier_depuis`)."""
    _SPECIALES_INSCRITES[nom] = module


def categories() -> list[str]:
    return [*CATEGORIES, *SPECIALES, *[n for n in _SPECIALES_INSCRITES if n not in SPECIALES]]


def _fonction(chemin_fonction: str) -> Callable:
    module, nom = chemin_fonction.split(":")
    return getattr(importlib.import_module(module), nom)


def categorie(nom: str) -> Categorie:
    try:
        return CATEGORIES[nom]
    except KeyError:
        raise PerimetreRefuse(f"Bibliothèque inconnue : « {nom} ».") from None


# ---------------------------------------------------------------------------------------------- résolution
def normaliser(referentiel: str | None) -> str:
    """Identifiant du périmètre : « atelier » par défaut, « socle », ou l'identifiant d'un référentiel (jamais un
    chemin). Lève PerimetreRefuse pour un identifiant invalide."""
    if referentiel in (None, ""):
        return ATELIER
    if referentiel == SOCLE:
        return SOCLE
    try:
        return chemins.valider_identifiant(referentiel)
    except ValueError as exc:
        raise PerimetreRefuse(str(exc)) from None


def est_atelier(referentiel: str | None) -> bool:
    """Vrai pour l'Atelier (identifiant absent ou « atelier ») : emplacements historiques, sans registre."""
    return normaliser(referentiel) == ATELIER


def de_ouvrage(ouvrage: Any) -> str:
    """Périmètre d'un ouvrage : celui de son référentiel (« atelier » pour un ouvrage sans référence)."""
    ref = getattr(ouvrage, "referentiel", None) or {}
    return str(ref.get("ident") or ATELIER) if isinstance(ref, dict) else ATELIER


def de_session(session: Any) -> str:
    """Périmètre de l'ouvrage ouvert dans une session (Atelier sans ouvrage)."""
    return de_ouvrage(getattr(session, "ouvrage", None))


_statuts_cache: dict[str, tuple[Any, dict[str, str]]] = {}


def _statuts(base: str) -> dict[str, str]:
    """{identifiant: statut} lus dans le registre, sans migration ni écriture (relu quand le fichier change)."""
    f = os.path.join(base, "referentiels.json")
    try:
        st = os.stat(f)
    except OSError:
        return {ATELIER: "actif"}
    cle = (st.st_mtime_ns, st.st_size)
    memo = _statuts_cache.get(f)
    if memo is None or memo[0] != cle:
        try:
            with open(f, encoding="utf-8") as fh:
                d = json.load(fh)
        except (OSError, ValueError) as exc:
            raise PerimetreRefuse("Registre des référentiels illisible : périmètre non résolu.") from exc
        entrees = d.get("referentiels", []) if isinstance(d, dict) else []
        statuts = {str(r.get("ident")): str(r.get("statut") or "actif") for r in entrees if isinstance(r, dict)}
        statuts.setdefault(ATELIER, "actif")
        memo = (cle, statuts)
        _statuts_cache[f] = memo
    return memo[1]


def exiger_lisible(referentiel: str | None, base: str | None = None) -> str:
    """Périmètre lisible : socle, Atelier ou référentiel inscrit (un référentiel archivé reste lisible)."""
    ident = normaliser(referentiel)
    if ident in (SOCLE, ATELIER):
        return ident
    if ident not in _statuts(base or chemins.dossier_donnees()):
        raise PerimetreRefuse(f"Référentiel « {ident} » inconnu de ce poste : ses bibliothèques ne sont pas lisibles.")
    return ident


def exiger_inscriptible(referentiel: str | None, base: str | None = None) -> str:
    """Périmètre où l'on peut écrire : Atelier ou référentiel inscrit et actif. Le socle est en lecture seule."""
    ident = normaliser(referentiel)
    if ident == SOCLE:
        raise PerimetreRefuse("Le socle livré est en lecture seule : copiez l'élément dans un référentiel.")
    if ident == ATELIER:
        return ident
    statut = _statuts(base or chemins.dossier_donnees()).get(ident)
    if statut is None:
        raise PerimetreRefuse(f"Référentiel « {ident} » inconnu de ce poste : rien n'est enregistré.")
    if statut == "archivé":
        raise PerimetreRefuse("Référentiel archivé : ses bibliothèques restent lisibles mais ne se modifient plus "
                              "(désarchivez-le d'abord).")
    return ident


def racine(referentiel: str | None) -> str:
    """Préfixe des clés du périmètre : « » pour l'Atelier (emplacements historiques), sinon le dossier du
    référentiel. Le socle n'a pas de stockage."""
    ident = normaliser(referentiel)
    if ident == SOCLE:
        raise PerimetreRefuse("Le socle livré n'a pas de stockage : il est en lecture seule.")
    return "" if ident == ATELIER else RACINE_CLIENT.format(ident=ident)


def cle(referentiel: str | None, relatif: str) -> str:
    r = racine(referentiel)
    return f"{r}/{relatif}" if r else relatif


def stockage(base: str | None = None) -> StockageLocal:
    return StockageLocal(base or chemins.dossier_donnees())


def chemin(nom_categorie: str, referentiel: str | None = None, base: str | None = None) -> str:
    """Chemin du fichier d'index de la bibliothèque dans le périmètre (Atelier : emplacement historique)."""
    return stockage(base).chemin(cle(referentiel, categorie(nom_categorie).index))


def dossier(relatif: str, referentiel: str | None = None, base: str | None = None) -> str:
    """Chemin d'un dossier ou fichier relatif à la racine du périmètre (Atelier : dossier de données)."""
    return stockage(base).chemin(cle(referentiel, relatif))


# ---------------------------------------------------------------------------------------------- verrou
_local = threading.local()


@contextmanager
def operation(referentiel: str | None = None, base: str | None = None) -> Iterator[str]:
    """Verrou d'opération du périmètre (un seul écrivain), réentrant dans un même fil d'exécution. Contrôle que le
    périmètre est inscriptible. Un verrou laissé par un processus disparu de ce poste est repris."""
    ident = exiger_inscriptible(referentiel, base)
    st = stockage(base)
    cle_verrou = cle(ident, VERROU)
    tenus = getattr(_local, "tenus", None)
    if tenus is None:
        tenus = _local.tenus = set()
    jeton = (st.racine, cle_verrou)
    if jeton in tenus:
        yield ident
        return
    limite = time.monotonic() + ATTENTE_VERROU
    while True:
        try:
            gestionnaire = st.verrou(cle_verrou)
            gestionnaire.__enter__()
            break
        except FileExistsError:
            if _verrou_abandonne(st.chemin(cle_verrou)):
                continue
            if time.monotonic() >= limite:
                raise PerimetreRefuse("Bibliothèque occupée : une autre opération est en cours (verrou local). "
                                      "Réessayez.") from None
            time.sleep(0.02)
    tenus.add(jeton)
    try:
        yield ident
    finally:
        tenus.discard(jeton)
        gestionnaire.__exit__(None, None, None)


def _verrou_abandonne(f: str) -> bool:
    """Supprime un verrou dont le processus a disparu de ce poste ; vrai si c'est le cas."""
    from .verrou import processus_actif
    try:
        with open(f, encoding="utf-8") as fh:
            pid = int(fh.read().strip() or "0")
    except (OSError, ValueError):
        return False
    if pid and pid != os.getpid() and not processus_actif(pid):
        try:
            os.unlink(f)
            return True
        except OSError:
            return False
    return False


# ---------------------------------------------------------------------------------------------- éléments
def lire(nom_categorie: str, referentiel: str | None = None, base: str | None = None) -> list[dict]:
    """Éléments PROPRES au périmètre (sans le socle), liste vide s'il n'y en a aucun. Socle : ses éléments livrés."""
    cat = categorie(nom_categorie)
    ident = exiger_lisible(referentiel, base)
    if ident == SOCLE:
        return elements_socle(nom_categorie)
    st = stockage(base)
    k = cle(ident, cat.index)
    if not st.existe(k):
        return []
    try:
        donnees = st.lire_json(k)
    except ValueError:
        raise PerimetreRefuse(cat.illisible) from None
    elements = donnees.get(cat.champ) if isinstance(donnees, dict) else None
    if not isinstance(elements, list):
        raise PerimetreRefuse(cat.illisible)
    return elements


def serialiser(nom_categorie: str, elements: list[dict]) -> bytes:
    """Octets de l'index, exactement comme avant le lot 3."""
    cat = categorie(nom_categorie)
    return (json.dumps({"version": 1, cat.champ: elements}, ensure_ascii=False, indent=cat.indent)
            + "\n").encode("utf-8")


def ecrire(nom_categorie: str, referentiel: str | None, elements: list[dict], base: str | None = None) -> None:
    """Remplace les éléments du périmètre (écriture atomique sous verrou). Socle, référentiel inconnu ou archivé :
    refusé, rien n'est écrit."""
    cat = categorie(nom_categorie)
    with operation(referentiel, base) as ident:
        stockage(base).ecrire_octets(cle(ident, cat.index), serialiser(nom_categorie, elements))


def _cle_annexe(cat: Categorie, modele: str, ident_element: str) -> str:
    if not isinstance(ident_element, str) or not RE_ELEMENT.fullmatch(ident_element):
        raise PerimetreRefuse("Élément introuvable.")
    return modele.format(ident=ident_element)


def chemin_annexe(nom_categorie: str, referentiel: str | None, ident_element: str, rang: int = 0,
                  base: str | None = None) -> str:
    cat = categorie(nom_categorie)
    return stockage(base).chemin(cle(referentiel, _cle_annexe(cat, cat.annexes[rang], ident_element)))


def lire_annexe(nom_categorie: str, referentiel: str | None, ident_element: str, rang: int = 0,
                base: str | None = None) -> bytes:
    cat = categorie(nom_categorie)
    ident = exiger_lisible(referentiel, base)
    return stockage(base).lire_octets(cle(ident, _cle_annexe(cat, cat.annexes[rang], ident_element)))


def ecrire_annexe(nom_categorie: str, referentiel: str | None, ident_element: str, octets: bytes, rang: int = 0,
                  base: str | None = None) -> None:
    cat = categorie(nom_categorie)
    with operation(referentiel, base) as ident:
        stockage(base).ecrire_octets(cle(ident, _cle_annexe(cat, cat.annexes[rang], ident_element)), octets)


def supprimer_annexe(nom_categorie: str, referentiel: str | None, ident_element: str, rang: int = 0,
                     base: str | None = None) -> None:
    cat = categorie(nom_categorie)
    with operation(referentiel, base) as ident:
        stockage(base).supprimer(cle(ident, _cle_annexe(cat, cat.annexes[rang], ident_element)))


def elements_socle(nom_categorie: str) -> list[dict]:
    cat = categorie(nom_categorie)
    return copy.deepcopy(_fonction(cat.socle)()) if cat.socle else []


def lister(nom_categorie: str, referentiel: str | None = None, avec_socle: bool = True,
           base: str | None = None) -> list[dict]:
    """Éléments VISIBLES dans le périmètre : ceux du socle (lecture seule) puis les siens, chacun marqué
    `perimetre` (« socle » ou l'identifiant) et `lecture_seule`. Jamais ceux d'un autre référentiel."""
    ident = exiger_lisible(referentiel, base)
    sortie = []
    if avec_socle and ident != SOCLE:
        sortie += [{**e, "perimetre": SOCLE, "lecture_seule": True} for e in elements_socle(nom_categorie)]
    sortie += [{**e, "perimetre": ident, "lecture_seule": ident == SOCLE}
               for e in lire(nom_categorie, ident, base)]
    return sortie


# ---------------------------------------------------------------------------------------------- copie explicite
def empreinte_element(element: dict, annexes: list[bytes] | None = None) -> str:
    """SHA-256 du contenu de l'élément (sans sa provenance) et de ses fichiers."""
    contenu = {k: v for k, v in element.items() if k not in ("provenance", "perimetre", "lecture_seule")}
    h = hashlib.sha256(json.dumps(contenu, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
                       .encode("utf-8"))
    for octets in annexes or []:
        h.update(hashlib.sha256(octets).digest())
    return h.hexdigest()


def nom_perimetre(ident: str, base: str | None = None) -> str:
    if ident == SOCLE:
        return "Socle livré"
    if ident == ATELIER:
        return "Atelier (par défaut)"
    try:
        with open(os.path.join(base or chemins.dossier_donnees(), "referentiels.json"), encoding="utf-8") as fh:
            d = json.load(fh)
        return next((str(r.get("nom")) for r in d.get("referentiels", []) if r.get("ident") == ident), ident)
    except (OSError, ValueError, AttributeError):
        return ident


def provenance(source: str, element_source: str, empreinte: str, auteur: str = "", motif: str = "",
               base: str | None = None) -> dict:
    """Provenance enregistrée sur une copie : d'où, quel élément, quand, quelle empreinte, qui, pourquoi."""
    from .referentiel_depot import auteur_par_defaut
    return {"origine": "copie", "source": source, "source_nom": nom_perimetre(source, base),
            "element_source": element_source, "empreinte_source": empreinte,
            "copie_le": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "auteur": " ".join(str(auteur or auteur_par_defaut()).split())[:60],
            "motif": " ".join(str(motif or "").split())[:300]}


def _annexes(cat: Categorie, referentiel: str, element: dict, base: str | None) -> list[bytes]:
    sortie = []
    for rang in range(len(cat.annexes)):
        try:
            sortie.append(lire_annexe(cat.nom, referentiel, str(element.get(cat.ident)), rang, base))
        except (OSError, PerimetreRefuse):
            sortie.append(b"")
    return sortie


def _valeur_unique(element: dict, champs: tuple[str, ...]) -> tuple:
    return tuple(" ".join(str(element.get(c) or "").split()).casefold() for c in champs)


def _source_et_cible(source: str, cible: str, base: str | None) -> tuple[str, str]:
    src = exiger_lisible(source, base)
    dst = exiger_inscriptible(cible, base)
    if src == dst:
        raise PerimetreRefuse("La source et la cible de la copie sont le même périmètre.")
    return src, dst


def apercu_copie(nom_categorie: str, source: str, element: str, cible: str, base: str | None = None) -> dict:
    """Ce que ferait la copie, sans rien modifier : élément de la source, élément de la cible qu'il remplacerait
    (même identifiant ou même nom), empreintes. `existe` vrai : la copie exige `remplacer=True` et l'empreinte de
    l'élément de la cible (confirmation de l'aperçu)."""
    if nom_categorie not in CATEGORIES:
        return _speciale(nom_categorie).apercu_copie(source, element, cible, base=base)
    cat = categorie(nom_categorie)
    src, dst = _source_et_cible(source, cible, base)
    elements = lire(nom_categorie, src, base)
    trouve = next((e for e in elements if str(e.get(cat.ident)) == str(element)), None)
    if trouve is None:
        raise PerimetreRefuse(f"Élément « {element} » absent de « {nom_perimetre(src, base)} ».")
    annexes = _annexes(cat, src, trouve, base) if src != SOCLE else []
    e_src = empreinte_element(trouve, annexes)
    presents = lire(nom_categorie, dst, base)
    conflits = [e for e in presents if str(e.get(cat.ident)) == str(trouve.get(cat.ident))
                or any(_valeur_unique(e, u) == _valeur_unique(trouve, u) and any(_valeur_unique(trouve, u))
                       for u in cat.uniques)]
    socle = [e for e in elements_socle(nom_categorie)
             if any(_valeur_unique(e, u) == _valeur_unique(trouve, u) for u in cat.uniques)] if dst != SOCLE else []
    return {"categorie": nom_categorie, "source": src, "source_nom": nom_perimetre(src, base), "cible": dst,
            "cible_nom": nom_perimetre(dst, base), "element": copy.deepcopy(trouve), "empreinte_source": e_src,
            "existe": bool(conflits), "conflit_socle": bool(socle),
            "elements_cible": [{"ident": e.get(cat.ident), "nom": e.get("nom", e.get(cat.ident)),
                                "empreinte": empreinte_element(e, _annexes(cat, dst, e, base)),
                                "identique": empreinte_element(e, _annexes(cat, dst, e, base)) == e_src}
                               for e in conflits]}


def copier_depuis(nom_categorie: str, source: str, element: str, cible: str, *, remplacer: bool = False,
                  empreinte_cible: str = "", auteur: str = "", motif: str = "", base: str | None = None) -> dict:
    """Copie EXPLICITE d'un élément d'un périmètre (socle, Atelier ou référentiel) vers un autre, avec provenance.

    - Jamais déclenchée par le programme : seule une action de l'utilisateur l'appelle.
    - Un élément de la cible de même identifiant ou de même nom n'est jamais écrasé en silence : la copie est
      refusée (CopieRefusee, avec l'aperçu) sauf `remplacer=True` ET `empreinte_cible` égale à l'empreinte de
      l'élément remplacé lue dans l'aperçu (rien n'a changé depuis). L'élément copié garde alors l'identifiant de
      l'élément remplacé (les ouvrages qui le citent le retrouvent).
    - La source n'est jamais modifiée. Les fichiers de l'élément (gabarit, modèle) sont copiés à l'octet.
    Rend l'élément copié (avec sa provenance)."""
    if nom_categorie not in CATEGORIES:
        return _speciale(nom_categorie).copier_depuis(source, element, cible, remplacer=remplacer,
                                                      empreinte_cible=empreinte_cible, auteur=auteur, motif=motif,
                                                      base=base)
    cat = categorie(nom_categorie)
    with operation(cible, base) as dst:
        apercu = apercu_copie(nom_categorie, source, element, dst, base)
        src = apercu["source"]
        if apercu["conflit_socle"]:
            raise CopieRefusee("Un élément livré (socle) porte déjà ce nom ou ce code : il est visible partout, la "
                               "copie est inutile.", apercu)
        conflits = apercu["elements_cible"]
        if conflits and not remplacer:
            raise CopieRefusee(f"« {apercu['cible_nom']} » contient déjà un élément de même identifiant ou de même "
                               "nom : rien n'est remplacé sans confirmation (voir l'aperçu).", apercu)
        if len(conflits) > 1:
            raise CopieRefusee("Plusieurs éléments de la cible seraient remplacés : supprimez ou renommez d'abord "
                               "ceux qui ne doivent pas l'être.", apercu)
        if conflits and empreinte_cible != conflits[0]["empreinte"]:
            raise CopieRefusee("Confirmation périmée : l'élément de la cible a changé depuis l'aperçu, ou "
                               "l'empreinte confirmée ne correspond pas.", apercu)
        trouve = apercu["element"]
        annexes = _annexes(cat, src, trouve, base) if src != SOCLE else []
        nouvel_ident = str(conflits[0]["ident"]) if conflits else str(trouve.get(cat.ident))
        copie = {k: copy.deepcopy(v) for k, v in trouve.items()
                 if k not in ("provenance", "perimetre", "lecture_seule", "livree", *cat.nettoyer)}
        copie[cat.ident] = nouvel_ident
        copie["provenance"] = provenance(src, str(trouve.get(cat.ident)), apercu["empreinte_source"], auteur, motif,
                                         base)
        if cat.controle:
            _fonction(cat.controle)(copie, dst, nouvel_ident if conflits else "")
        presents = [e for e in lire(nom_categorie, dst, base) if str(e.get(cat.ident)) != nouvel_ident]
        for rang, octets in enumerate(annexes):
            if octets:
                ecrire_annexe(nom_categorie, dst, nouvel_ident, octets, rang, base)
            else:
                supprimer_annexe(nom_categorie, dst, nouvel_ident, rang, base)
        ecrire(nom_categorie, dst, [*presents, copie], base)
    tracer_copie(dst, nom_categorie, copie["provenance"], copie.get("nom") or nouvel_ident, base)
    return copie


def tracer_copie(cible: str, nom_categorie: str, prov: dict, nom_element: str, base: str | None = None) -> None:
    """Note la copie dans le journal de traçabilité du référentiel cible (au mieux, jamais bloquant)."""
    try:
        from .referentiel_depot import Depot
        Depot(base, cible).tracer("copie de bibliothèque",
                                  f"{nom_categorie} : « {nom_element} » copié depuis « {prov['source_nom']} »"
                                  + (f" — {prov['motif']}" if prov.get("motif") else ""),
                                  prov.get("empreinte_source", ""), None, prov.get("auteur", ""))
    except Exception:                                    # noqa: BLE001 — journal au mieux, la copie est faite
        pass


def _speciale(nom: str) -> Any:
    if nom in _SPECIALES_INSCRITES:
        return _SPECIALES_INSCRITES[nom]
    if nom in SPECIALES:
        return importlib.import_module(SPECIALES[nom])
    raise PerimetreRefuse(f"Bibliothèque inconnue : « {nom} ».")
