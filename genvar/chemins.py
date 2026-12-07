"""Emplacements des données d'OGIAS.

Le dossier par défaut (« SOREP/GenerateurVariables_Atelier ») et la variable SOREP_DATA_DIR portent un nom historique :
ils sont CONSERVÉS tels quels pour que les installations existantes retrouvent leurs données (lot O1,
docs/AUDIT_OUVERTURE.md). Ce nom n'implique aucun client ni réglage particulier.

La distribution vierge démarre dans un espace de travail propre, séparé des
anciens essais : aucun ouvrage ni catalogue utilisateur n'est importé au
lancement. Les données historiques ne sont jamais supprimées.

SOREP_DATA_DIR permet de sélectionner explicitement un autre espace de travail.
"""
import os
import re
import sys

# Référentiels (lot 1 du référentiel par client) : « atelier » désigne les fichiers historiques, à leur place
# d'origine ; tout autre référentiel vit sous Referentiel/clients/<identifiant>/ (voir genvar/referentiels.py).
REFERENTIEL_DEFAUT = "atelier"
DOSSIER_REFERENTIEL = "Referentiel"
RE_IDENTIFIANT = re.compile(r"^[a-z0-9][a-z0-9-]{1,63}$")


def dossier_ressources():
    if getattr(sys, "frozen", False):
        return os.path.join(getattr(sys, "_MEIPASS"), "genvar", "data")
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")


def dossier_donnees():
    """Stockage pérenne de l'atelier, non pré-rempli.

    Contrairement aux éditions antérieures, aucun dossier adjacent « Donnees »
    n'est importé automatiquement. L'utilisateur peut choisir une autre racine
    par SOREP_DATA_DIR ou importer manuellement un dossier via « Mes ouvrages ».
    """
    surcharge = os.environ.get("SOREP_DATA_DIR", "").strip()
    if surcharge:
        chemin = os.path.abspath(os.path.expanduser(surcharge))
    elif sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), "AppData", "Local")
        chemin = os.path.join(base, "SOREP", "GenerateurVariables_Atelier")
    else:
        base = os.environ.get("XDG_DATA_HOME", os.path.expanduser("~/.local/share"))
        chemin = os.path.join(base, "SOREP", "GenerateurVariables_Atelier")
    os.makedirs(chemin, exist_ok=True)
    return chemin


def dossier_projets():
    chemin = os.path.join(dossier_donnees(), "Projets")
    os.makedirs(chemin, exist_ok=True)
    return chemin


def est_defaut(referentiel=None):
    return referentiel in (None, "", REFERENTIEL_DEFAUT)


def valider_identifiant(referentiel):
    """Identifiant technique d'un référentiel : minuscules, chiffres et tirets (jamais un chemin)."""
    if not isinstance(referentiel, str) or not RE_IDENTIFIANT.match(referentiel):
        raise ValueError(f"Identifiant de référentiel invalide : « {referentiel} ».")
    return referentiel


def cle_referentiel(referentiel=None):
    """Dossier du dépôt d'un référentiel, relatif au dossier de données (« / » comme séparateur)."""
    if est_defaut(referentiel):
        return DOSSIER_REFERENTIEL
    return f"{DOSSIER_REFERENTIEL}/clients/{valider_identifiant(referentiel)}"


def cle_catalogue(referentiel=None):
    """catalogue.json du référentiel (Atelier : à la racine du dossier de données, emplacement historique)."""
    return "catalogue.json" if est_defaut(referentiel) else f"{cle_referentiel(referentiel)}/catalogue.json"


def cle_modeles(referentiel=None):
    return ("referentiel_modeles.json" if est_defaut(referentiel)
            else f"{cle_referentiel(referentiel)}/referentiel_modeles.json")


def _chemin(cle, base=None):
    return os.path.join(base or dossier_donnees(), *cle.split("/"))


def fichier_catalogue_utilisateur(referentiel=None, base=None):
    return _chemin(cle_catalogue(referentiel), base)


def fichier_modeles_utilisateur(referentiel=None, base=None):
    return _chemin(cle_modeles(referentiel), base)


def fichier_catalogue_origine():
    return os.path.join(dossier_ressources(), "catalogue_defaut.json")
