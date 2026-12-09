"""Personnalisation du cahier de recette entrées-sorties et matériel automatismes (lot O9, 09/12/2026).

Réglages DU POSTE (pas de l'ouvrage, pas du référentiel) : nom de l'entreprise, nom du client, couleur d'accent, texte
du pied de page et logo. Ils sont rangés dans le dossier de données du poste (`<dossier de données>/Personnalisation/`)
et ne quittent jamais le poste : OGIAS n'envoie rien ailleurs, le logo n'est lu que pour être placé dans le cahier
Word et PDF.

Logo : PNG ou JPEG seulement, 1 Mo au plus, 16 à 4000 pixels de côté. Le fichier reçu n'est jamais gardé tel quel :
il est décodé, contrôlé, puis RÉÉCRIT en PNG (métadonnées retirées, 1200 pixels de côté au plus). Un fichier qui
n'est pas une image valide est refusé avec son motif, rien n'est écrit.
"""
from __future__ import annotations

import io
import re

from . import chemins
from .stockage import StockageLocal

DOSSIER = "Personnalisation"
FICHIER = f"{DOSSIER}/cahier_recette.json"
FICHIER_LOGO = f"{DOSSIER}/logo.png"
FORMAT = "ogias-personnalisation-cahier"
TAILLE_MAX_LOGO = 1024 * 1024                 # octets du fichier reçu
COTE_MIN, COTE_MAX, COTE_STOCKE = 16, 4000, 1200
COULEUR_DEFAUT = "#1F3A5F"
LIMITES = {"entreprise": 80, "client": 80, "pied": 120}
RE_COULEUR = re.compile(r"^#[0-9A-Fa-f]{6}$")
DEFAUT = {"entreprise": "", "client": "", "couleur": COULEUR_DEFAUT, "pied": ""}


class PersonnalisationRefusee(ValueError):
    """Réglage ou logo refusé : message affiché tel quel."""


def _stockage(base: str | None) -> StockageLocal:
    return StockageLocal(base or chemins.dossier_donnees())


def _texte(valeur, champ: str) -> str:
    texte = " ".join(str(valeur or "").split())
    if len(texte) > LIMITES[champ]:
        raise PersonnalisationRefusee(f"« {champ} » : {LIMITES[champ]} caractères au plus ({len(texte)} saisis).")
    if any(ord(c) < 32 for c in texte):
        raise PersonnalisationRefusee(f"« {champ} » : caractère de contrôle refusé.")
    return texte


def lire(base: str | None = None) -> dict:
    """Réglages du poste (valeurs par défaut si rien n'est enregistré) ; `logo` dit si un logo est enregistré."""
    st = _stockage(base)
    reglages: dict = dict(DEFAUT)
    if st.existe(FICHIER):
        try:
            d = st.lire_json(FICHIER)
        except (OSError, ValueError):
            d = {}
        if isinstance(d, dict) and d.get("format") == FORMAT:
            for k in LIMITES:
                try:
                    reglages[k] = _texte(d.get(k), k)
                except PersonnalisationRefusee:
                    pass                               # fichier modifié à la main : valeur ignorée, jamais tronquée
            if RE_COULEUR.match(str(d.get("couleur") or "")):
                reglages["couleur"] = str(d["couleur"]).upper()
    reglages["logo"] = st.existe(FICHIER_LOGO)
    return reglages


def enregistrer(champs: dict, base: str | None = None) -> dict:
    """Enregistre entreprise, client, couleur (#RRGGBB) et pied de page ; tout est contrôlé avant écriture."""
    if not isinstance(champs, dict):
        raise PersonnalisationRefusee("Réglages invalides.")
    actuel = lire(base)
    nouveau = {k: actuel[k] for k in DEFAUT}
    for k in LIMITES:
        if k in champs:
            nouveau[k] = _texte(champs[k], k)
    if "couleur" in champs:
        couleur = str(champs.get("couleur") or "").strip() or COULEUR_DEFAUT
        if not RE_COULEUR.match(couleur):
            raise PersonnalisationRefusee("Couleur attendue au format #RRGGBB (ex. #1F3A5F).")
        nouveau["couleur"] = couleur.upper()
    _stockage(base).ecrire_json(FICHIER, {"format": FORMAT, "version": 1, **nouveau})
    return lire(base)


def normaliser_logo(octets: bytes) -> bytes:
    """PNG propre (réécrit) à partir d'un PNG ou d'un JPEG contrôlé ; PersonnalisationRefusee sinon."""
    if not isinstance(octets, (bytes, bytearray)) or not octets:
        raise PersonnalisationRefusee("Logo vide.")
    if len(octets) > TAILLE_MAX_LOGO:
        raise PersonnalisationRefusee(f"Logo trop volumineux : {TAILLE_MAX_LOGO // 1024} Ko au plus "
                                      f"({len(octets) // 1024} Ko reçus).")
    if not (octets.startswith(b"\x89PNG\r\n\x1a\n") or octets.startswith(b"\xff\xd8\xff")):
        raise PersonnalisationRefusee("Logo refusé : seuls les fichiers PNG et JPEG sont acceptés.")
    from PIL import Image, UnidentifiedImageError
    try:
        with Image.open(io.BytesIO(octets), formats=("PNG", "JPEG")) as im:
            largeur, hauteur = im.size              # lu dans l'en-tête, avant tout décodage des pixels
            if not (COTE_MIN <= largeur <= COTE_MAX and COTE_MIN <= hauteur <= COTE_MAX):
                raise PersonnalisationRefusee(f"Logo refusé : {largeur} × {hauteur} pixels ; chaque côté doit faire "
                                              f"entre {COTE_MIN} et {COTE_MAX} pixels.")
            im.load()
            transparent = im.mode in ("RGBA", "LA", "PA") or (im.mode == "P" and "transparency" in im.info)
            image = im.convert("RGBA" if transparent else "RGB")
    except PersonnalisationRefusee:
        raise
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        raise PersonnalisationRefusee("Logo refusé : image PNG ou JPEG illisible ou endommagée.") from None
    image.thumbnail((COTE_STOCKE, COTE_STOCKE))
    sortie = io.BytesIO()
    image.save(sortie, format="PNG", optimize=True)
    return sortie.getvalue()


def definir_logo(octets: bytes, base: str | None = None) -> dict:
    """Contrôle puis enregistre le logo (remplace le précédent) ; renvoie les réglages."""
    propre = normaliser_logo(octets)
    _stockage(base).ecrire_octets(FICHIER_LOGO, propre)
    return lire(base)


def retirer_logo(base: str | None = None) -> dict:
    st = _stockage(base)
    if st.existe(FICHIER_LOGO):
        st.supprimer(FICHIER_LOGO)
    return lire(base)


def logo(base: str | None = None) -> bytes | None:
    """Octets PNG du logo enregistré, recontrôlés à chaque lecture (fichier remplacé à la main : ignoré)."""
    st = _stockage(base)
    if not st.existe(FICHIER_LOGO):
        return None
    try:
        octets = st.lire_octets(FICHIER_LOGO)
        normaliser_logo(octets)
    except (OSError, PersonnalisationRefusee):
        return None
    return octets


def dimensions(octets: bytes) -> tuple[int, int]:
    """Largeur et hauteur (pixels) d'un PNG déjà normalisé."""
    return int.from_bytes(octets[16:20], "big"), int.from_bytes(octets[20:24], "big")


def texte_sur(couleur: str) -> str:
    """Couleur de texte lisible sur le fond `couleur` (#RRGGBB) : blanc sur fond sombre, encre sur fond clair."""
    r, g, b = (int(couleur[i:i + 2], 16) / 255 for i in (1, 3, 5))
    lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in (r, g, b)]
    luminance = 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]
    return "#FFFFFF" if luminance < 0.2 else "#14243B"
