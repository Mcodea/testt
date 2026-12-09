"""Fiche client d'un référentiel : logo, couleur et pied de page du cahier de recette (lot O10, 09/12/2026).

Décision de l'utilisateur : le logo (et le nom du client, la couleur, le pied de page) appartient au CLIENT, pas au
poste. Dans l'architecture multiclient (docs/ARCHITECTURE_REFERENTIELS.md), le client EST son référentiel : la fiche
est donc rangée avec le référentiel du client, dans son dossier, et suit ses règles.

- Emplacement : `Referentiel/clients/<identifiant>/fiche_client/fiche.json` et `logo.png` (stockage abstrait du lot 1).
  Le NOM du client est le champ `client` du registre (écran « Gérer les référentiels »), déjà transporté par les
  packages : il n'est pas dupliqué ici.
- Versionnée AVEC le référentiel, mais HORS des révisions publiées : chaque modification incrémente la version de
  la fiche et s'inscrit au journal de traçabilité du référentiel (action « fiche client », empreinte SHA-256 du
  contenu). Mettre le logo dans une révision publiée imposerait un brouillon, un contrôle et une publication pour
  changer une image, et changerait l'empreinte des révisions, qui sont la référence contractuelle des ouvrages et
  des cahiers (lot 6) : une donnée de présentation ne doit pas faire bouger une référence d'ingénierie.
- L'Atelier (par défaut) n'a pas de fiche client : un ouvrage de l'Atelier est un ouvrage « sans client », il prend
  les réglages du poste (lot O9, genvar/personnalisation.py), qui restent le repli.
- Un référentiel archivé garde sa fiche (lecture) mais ne se modifie plus, comme son contenu.
- Logo : mêmes contrôles qu'au lot O9 (PNG ou JPEG, 1 Mo, 16 à 4000 px, RÉÉCRIT en PNG sans métadonnées, recontrôlé
  à chaque lecture et rattaché à la fiche par son empreinte). Rien n'est envoyé hors du poste ; la fiche ne voyage
  que dans un package d'échange (genvar/packages.py), contrôlée de la même façon à l'import.
- Un ouvrage existant n'est jamais réécrit : la fiche est lue au moment d'éditer le cahier.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from typing import Any

from . import chemins, personnalisation
from .personnalisation import PersonnalisationRefusee
from .stockage import StockageLocal

FORMAT = "ogias-fiche-client"
VERSION_FORMAT = 1
DOSSIER = "fiche_client"
LIMITES = {"pied": personnalisation.LIMITES["pied"]}


class FicheRefusee(ValueError):
    """Fiche client refusée : message affiché tel quel, rien n'est écrit."""


def _maintenant() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _sha(octets: bytes) -> str:
    return hashlib.sha256(octets).hexdigest()


def cles(ident: str) -> tuple[str, str]:
    """(clé de fiche.json, clé de logo.png) du référentiel ; jamais un chemin fourni par l'appelant."""
    if chemins.est_defaut(ident):
        raise FicheRefusee("L'Atelier (par défaut) n'a pas de fiche client : un ouvrage de l'Atelier prend les "
                           "réglages du poste (Recette et livrables › Personnaliser).")
    try:
        racine = f"{chemins.cle_referentiel(ident)}/{DOSSIER}"
    except ValueError as exc:
        raise FicheRefusee(str(exc)) from None
    return f"{racine}/fiche.json", f"{racine}/logo.png"


def _stockage(base: str | None, stockage=None):
    return stockage if stockage is not None else StockageLocal(base or chemins.dossier_donnees())


def contenu_empreinte(fiche: dict) -> str:
    """Empreinte du CONTENU de la fiche (couleur, pied, logo), sans version, date ni auteur : deux fiches de même
    empreinte disent la même chose (comparaison des packages)."""
    c = {k: fiche.get(k, "") for k in ("couleur", "pied", "logo_sha256")}
    return _sha(json.dumps(c, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8"))


def controler(d: Any) -> dict:
    """Fiche bien formée (lecture d'un fichier ou d'un package) ; FicheRefusee sinon."""
    if not isinstance(d, dict) or d.get("format") != FORMAT or d.get("version_format") != VERSION_FORMAT:
        raise FicheRefusee("Fiche client illisible ou d'un format inconnu.")
    if not isinstance(d.get("version"), int) or d["version"] < 1:
        raise FicheRefusee("Fiche client : version invalide.")
    couleur = str(d.get("couleur") or "")
    if couleur and not personnalisation.RE_COULEUR.match(couleur):
        raise FicheRefusee("Fiche client : couleur invalide.")
    try:
        pied = personnalisation._texte(d.get("pied"), "pied")
    except PersonnalisationRefusee as exc:
        raise FicheRefusee(f"Fiche client : {exc}") from None
    sha = str(d.get("logo_sha256") or "")
    if sha and (len(sha) != 64 or any(c not in "0123456789abcdef" for c in sha)):
        raise FicheRefusee("Fiche client : empreinte du logo invalide.")
    return {"format": FORMAT, "version_format": VERSION_FORMAT, "version": d["version"], "couleur": couleur.upper(),
            "pied": pied, "logo_sha256": sha, "modifie_le": str(d.get("modifie_le") or "")[:40],
            "modifie_par": " ".join(str(d.get("modifie_par") or "").split())[:80]}


def lire(ident: str, base: str | None = None, stockage=None) -> dict | None:
    """Fiche du référentiel (None si elle n'existe pas ou si elle est illisible : le cahier prend alors les réglages
    du poste, jamais une fiche à moitié lue). Lecture seule."""
    try:
        cle_fiche, _ = cles(ident)
    except FicheRefusee:
        return None
    st = _stockage(base, stockage)
    if not st.existe(cle_fiche):
        return None
    try:
        fiche = controler(st.lire_json(cle_fiche))
    except (OSError, ValueError):
        return None
    fiche["logo"] = bool(fiche["logo_sha256"]) and logo(ident, base, st, fiche) is not None
    fiche["empreinte"] = contenu_empreinte(fiche)
    return fiche


def logo(ident: str, base: str | None = None, stockage=None, fiche: dict | None = None) -> bytes | None:
    """Octets PNG du logo du client, recontrôlés (empreinte de la fiche et contrôle d'image) ; None sinon."""
    try:
        cle_fiche, cle_logo = cles(ident)
    except FicheRefusee:
        return None
    st = _stockage(base, stockage)
    try:
        if fiche is None:
            fiche = controler(st.lire_json(cle_fiche)) if st.existe(cle_fiche) else None
        if not fiche or not fiche.get("logo_sha256") or not st.existe(cle_logo):
            return None
        octets = st.lire_octets(cle_logo)
        if _sha(octets) != fiche["logo_sha256"]:
            return None                                  # logo remplacé à la main : ignoré
        personnalisation.normaliser_logo(octets)
    except (OSError, ValueError):
        return None
    return octets


# ---------------------------------------------------------------------------------------------- écriture
def _exiger_modifiable(ident: str, base: str | None) -> dict:
    """Entrée du registre d'un référentiel client inscrit et actif."""
    from .referentiels import Registre, RegistreRefuse
    cles(ident)
    try:
        r = Registre(base).obtenir(ident)
    except RegistreRefuse as exc:
        raise FicheRefusee(str(exc)) from None
    if r.get("statut") == "archivé":
        raise FicheRefusee(f"Le référentiel « {r.get('nom')} » est archivé : sa fiche client se consulte mais ne se "
                           "modifie plus (désarchivez-le d'abord).")
    return r


def _ecrire(ident: str, fiche: dict, base: str | None, auteur: str, action: str, logo_octets: bytes | None = None,
            retirer_logo: bool = False) -> dict:
    from .referentiel_depot import Depot, auteur_par_defaut
    _exiger_modifiable(ident, base)
    st = _stockage(base)
    cle_fiche, cle_logo = cles(ident)
    precedente = lire(ident, base)
    qui = " ".join(str(auteur or auteur_par_defaut()).split())[:80]
    nouvelle = {"format": FORMAT, "version_format": VERSION_FORMAT,
                "version": (precedente["version"] + 1) if precedente else 1,
                "couleur": fiche.get("couleur", ""), "pied": fiche.get("pied", ""),
                "logo_sha256": fiche.get("logo_sha256", ""), "modifie_le": _maintenant(), "modifie_par": qui}
    if precedente and contenu_empreinte(precedente) == contenu_empreinte(nouvelle) and not retirer_logo:
        return precedente                                # rien ne change : pas de nouvelle version
    if logo_octets is not None:
        st.ecrire_octets(cle_logo, logo_octets)          # logo d'abord : la fiche ne cite jamais un logo absent
    st.ecrire_json(cle_fiche, nouvelle)
    if retirer_logo and st.existe(cle_logo):
        st.supprimer(cle_logo)
    Depot(base or chemins.dossier_donnees(), ident).tracer(
        "fiche client", f"Fiche client v{nouvelle['version']} : {action}", contenu_empreinte(nouvelle), None, qui)
    return lire(ident, base) or nouvelle


def enregistrer(ident: str, champs: dict, base: str | None = None, auteur: str = "") -> dict:
    """Couleur (#RRGGBB, vide : couleur par défaut) et pied de page ; crée la fiche si elle n'existe pas."""
    if not isinstance(champs, dict):
        raise FicheRefusee("Fiche client invalide.")
    actuelle = lire(ident, base) or {"couleur": "", "pied": "", "logo_sha256": ""}
    fiche = {k: actuelle.get(k, "") for k in ("couleur", "pied", "logo_sha256")}
    if "couleur" in champs:
        couleur = str(champs.get("couleur") or "").strip()
        if couleur and not personnalisation.RE_COULEUR.match(couleur):
            raise FicheRefusee("Couleur attendue au format #RRGGBB (ex. #1F3A5F).")
        fiche["couleur"] = couleur.upper()
    if "pied" in champs:
        try:
            fiche["pied"] = personnalisation._texte(champs.get("pied"), "pied")
        except PersonnalisationRefusee as exc:
            raise FicheRefusee(str(exc)) from None
    return _ecrire(ident, fiche, base, auteur, "couleur et pied de page")


def definir_logo(ident: str, octets: bytes, base: str | None = None, auteur: str = "") -> dict:
    """Contrôle, réécrit en PNG et enregistre le logo du client (remplace le précédent)."""
    try:
        propre = personnalisation.normaliser_logo(octets)
    except PersonnalisationRefusee as exc:
        raise FicheRefusee(str(exc)) from None
    actuelle = lire(ident, base) or {"couleur": "", "pied": ""}
    return _ecrire(ident, {"couleur": actuelle.get("couleur", ""), "pied": actuelle.get("pied", ""),
                           "logo_sha256": _sha(propre)}, base, auteur, "logo chargé", logo_octets=propre)


def retirer_logo(ident: str, base: str | None = None, auteur: str = "") -> dict | None:
    actuelle = lire(ident, base)
    if actuelle is None or not actuelle.get("logo_sha256"):
        return actuelle
    return _ecrire(ident, {"couleur": actuelle["couleur"], "pied": actuelle["pied"], "logo_sha256": ""}, base, auteur,
                   "logo retiré", retirer_logo=True)


def supprimer(ident: str, base: str | None = None, auteur: str = "") -> None:
    """Retire la fiche (et son logo) : les ouvrages du client reprennent les réglages du poste. Tracé au journal."""
    from .referentiel_depot import Depot, auteur_par_defaut
    _exiger_modifiable(ident, base)
    st = _stockage(base)
    cle_fiche, cle_logo = cles(ident)
    if not st.existe(cle_fiche) and not st.existe(cle_logo):
        return
    st.supprimer(cle_fiche)
    st.supprimer(cle_logo)
    Depot(base or chemins.dossier_donnees(), ident).tracer(
        "fiche client", "Fiche client retirée : réglages du poste en repli", "", None,
        " ".join(str(auteur or auteur_par_defaut()).split())[:80])


# ---------------------------------------------------------------------------------------------- packages
def pour_package(ident: str, base: str | None = None) -> tuple[bytes, bytes] | None:
    """(octets de fiche.json, octets du logo ou b"") à transporter ; None sans fiche lisible."""
    fiche = lire(ident, base)
    if fiche is None:
        return None
    propre = {k: fiche[k] for k in ("format", "version_format", "version", "couleur", "pied", "logo_sha256",
                                    "modifie_le", "modifie_par")}
    octets_logo = logo(ident, base, fiche=fiche) or b""
    if not octets_logo:
        propre["logo_sha256"] = ""
    return json.dumps(propre, ensure_ascii=False, indent=1).encode("utf-8"), octets_logo


def lire_package(octets_fiche: bytes, octets_logo: bytes) -> tuple[dict, bytes]:
    """Fiche et logo lus dans un package, CONTRÔLÉS comme à la saisie : fiche bien formée, logo PNG ou JPEG de taille
    et de dimensions admises, réécrit en PNG (métadonnées retirées) ; l'empreinte citée par la fiche doit être celle
    du logo transporté. FicheRefusee sinon."""
    try:
        fiche = controler(json.loads(octets_fiche.decode("utf-8")))
    except (UnicodeDecodeError, ValueError, RecursionError) as exc:
        raise FicheRefusee(str(exc) if isinstance(exc, FicheRefusee) else "Fiche client illisible.") from None
    propre = b""
    if octets_logo or fiche["logo_sha256"]:
        if _sha(octets_logo) != fiche["logo_sha256"]:
            raise FicheRefusee("Fiche client : le logo transporté ne correspond pas à son empreinte.")
        try:
            propre = personnalisation.normaliser_logo(octets_logo)
        except PersonnalisationRefusee as exc:
            raise FicheRefusee(f"Fiche client : {exc}") from None
        fiche["logo_sha256"] = _sha(propre)
    return fiche, propre


def ecrire_import(stockage, ident: str, fiche: dict, logo_propre: bytes) -> None:
    """Écrit une fiche reçue d'un package (déjà contrôlée par `lire_package`) dans le référentiel `ident`, par le
    stockage transactionnel de l'import. N'écrase jamais une fiche existante (l'appelant le vérifie avant)."""
    cle_fiche, cle_logo = cles(ident)
    if logo_propre:
        stockage.ecrire_octets(cle_logo, logo_propre)
    stockage.ecrire_json(cle_fiche, {k: fiche[k] for k in ("format", "version_format", "version", "couleur", "pied",
                                                           "logo_sha256", "modifie_le", "modifie_par")})


# ---------------------------------------------------------------------------------------------- cahier
def pour_ouvrage(ouvrage, base: str | None = None) -> dict:
    """Personnalisation du cahier d'un ouvrage : fiche du client de SON référentiel si elle existe, sinon réglages du
    poste (lot O9). L'entreprise (qui édite le cahier) reste toujours celle du poste.
    Rend {source: "client" | "poste", perso: {entreprise, client, couleur, pied, logo}, logo: octets | None,
    referentiel, referentiel_nom, version, empreinte}. Lecture seule : rien n'est écrit, aucun ouvrage n'est modifié."""
    poste = personnalisation.lire(base)
    ref = getattr(ouvrage, "referentiel", None) or {}
    ident = str(ref.get("ident") or chemins.REFERENTIEL_DEFAUT)
    fiche = None if chemins.est_defaut(ident) else lire(ident, base)
    if fiche is None:
        return {"source": "poste", "perso": poste, "logo": personnalisation.logo(base) if poste.get("logo") else None,
                "referentiel": ident, "referentiel_nom": str(ref.get("nom") or ""), "version": None, "empreinte": ""}
    client, nom = "", str(ref.get("nom") or "")
    try:
        from .referentiels import Registre
        st = StockageLocal(base or chemins.dossier_donnees())
        if st.existe("referentiels.json"):               # jamais de migration du registre à la seule lecture
            entree = Registre(base).obtenir(ident)
            client, nom = str(entree.get("client") or ""), str(entree.get("nom") or nom)
    except Exception:                                    # noqa: BLE001 — nom du client inconnu : laissé vide
        pass
    octets = logo(ident, base, fiche=fiche) if fiche["logo"] else None
    perso = {"entreprise": poste.get("entreprise", ""), "client": client,
             "couleur": fiche["couleur"] or personnalisation.COULEUR_DEFAUT, "pied": fiche["pied"],
             "logo": octets is not None}
    return {"source": "client", "perso": perso, "logo": octets, "referentiel": ident, "referentiel_nom": nom,
            "version": fiche["version"], "empreinte": fiche["empreinte"]}
