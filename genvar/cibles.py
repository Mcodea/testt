"""Limites des logiciels cibles des exports (lot O2, 07/12/2026 ; docs/AUDIT_OUVERTURE.md § 6).

Décision de l'utilisateur : « le standard fixe sa longueur, l'export signale ». Deux notions distinctes :
- la longueur fixée par le STANDARD (genvar/nommage.py) : contrôlée par la recette (R-NOM-01, R-VAR-10) ;
- la limite propre au LOGICIEL CIBLE d'un export, décrite ici. Chaque export la vérifie et signale son dépassement
  par un message explicite ; aucun export ne tronque en silence.

Seules des limites déjà établies dans OGIAS sont décrites (aucune capacité de produit inventée) :
- Control Expert : 32 caractères pour le nom d'une variable élémentaire. Un nom plus long rend le fichier
  inimportable : l'export est REFUSÉ, avec la liste des noms en cause (limite non contournable de l'outil) ;
- TOPKAPI : libellé de 40 caractères (format relevé sur un projet réel). Au-delà, l'export est produit et
  AVERTIT ; le fichier .$$t garde son écriture d'avant (texte écrit sur 60 caractères au plus, comportement relevé
  avant le lot O2 et conservé à l'octet près) : chaque libellé raccourci dans le fichier est nommé dans
  l'avertissement.
Les classeurs Excel, les modèles de livrables et les formats appris n'ont aucune limite de longueur connue de leur
cible : rien à signaler au-delà de la recette.
"""
from __future__ import annotations

NOM_MAX_CONTROL_EXPERT = 32
LIBELLE_MAX_TOPKAPI = 40
TEXTE_ECRIT_TOPKAPI = 60        # écriture du fichier .$$t d'avant le lot O2, conservée (signalée, jamais tue)

CIBLES = {
    "control_expert": {"nom": "Control Expert", "nom_max": NOM_MAX_CONTROL_EXPERT, "bloquant": True},
    "topkapi": {"nom": "TOPKAPI", "libelle_max": LIBELLE_MAX_TOPKAPI, "bloquant": False},
}
# Export (paramètre « quoi » de l'interface) → cible dont la limite s'applique ; None : aucune limite connue.
EXPORTS = {"xsy": "control_expert", "es_xsy": "control_expert", "es_txt": "control_expert", "topkapi": "topkapi"}
MAXI_CITES = 5

# Supervisions connues (OGIAS ne dépend d'aucun constructeur : la supervision se choisit par ouvrage, TOPKAPI n'est
# qu'une possibilité). Seules les limites publiées sont renseignées ; None = aucune limite connue, rien n'est supposé.
# - PcVue : nom de variable, branche comprise, 1 à 255 caractères (aide en ligne PcVue, « Rules for naming ») ;
# - InTouch (AVEVA) : nom de 128 caractères et commentaire de 160 dans les versions récentes (aide AVEVA 2023/2026) ;
#   les anciennes versions (≤ 9.x) sont plus courtes (32 / 50, sources non officielles) : non retenues ici.
# - TOPKAPI : libellé de 40 caractères relevé sur un projet réel ; la limite du nom n'est pas publiée.
SUPERVISIONS: dict[str, dict] = {
    "TOPKAPI": {"nom": "TOPKAPI", "nom_max": None, "libelle_max": LIBELLE_MAX_TOPKAPI},
    "PCVUE": {"nom": "PcVue", "nom_max": 255, "libelle_max": None},
    "INTOUCH": {"nom": "InTouch", "nom_max": 128, "libelle_max": 160},
}


def supervision_connue(valeur) -> dict | None:
    """Limites de la supervision nommée (casse, espaces et tirets ignorés) ; None si elle n'est pas décrite."""
    cle = "".join(c for c in str(valeur or "").upper() if c.isalnum())
    cle = "INTOUCH" if cle.startswith(("INTOUCH", "WONDERWAREINTOUCH", "AVEVAINTOUCH")) else cle
    cle = "PCVUE" if cle.startswith("PCVUE") else cle
    return SUPERVISIONS.get(cle)


def _liste(elements: list[str]) -> str:
    reste = len(elements) - MAXI_CITES
    return ", ".join(elements[:MAXI_CITES]) + (f" et {reste} autre(s)" if reste > 0 else "")


def refus_control_expert(noms, longueur_standard: int, quoi: str = "XSY") -> str:
    """Message de refus si des noms dépassent la limite de Control Expert ; chaîne vide sinon."""
    longs = [f"{n} ({len(n)})" for n in dict.fromkeys(noms) if n and len(n) > NOM_MAX_CONTROL_EXPERT]
    if not longs:
        return ""
    standard = (f"distincte de la longueur fixée par le standard de l'ouvrage ({longueur_standard})"
                if longueur_standard != NOM_MAX_CONTROL_EXPERT else "égale à celle du standard de l'ouvrage")
    return (f"Export {quoi} refusé : {len(longs)} nom(s) dépassent la limite de la cible Control Expert "
            f"({NOM_MAX_CONTROL_EXPERT} caractères au plus pour une variable), {standard} : {_liste(longs)}. "
            "Aucun nom n'est tronqué : raccourcissez le gabarit de nommage ou le code du signal, ou exportez vers "
            "une autre cible.")


def avertissements_topkapi(libelles) -> list[str]:
    """Avertissements de l'export TOPKAPI : [(nom, libellé)] dont le libellé dépasse la limite de la cible."""
    longs = [(n, l) for n, l in libelles if len(l) > LIBELLE_MAX_TOPKAPI]
    if not longs:
        return []
    sortie = [f"{len(longs)} libellé(s) dépassent la limite de la cible TOPKAPI ({LIBELLE_MAX_TOPKAPI} caractères) : "
              + _liste([f"{n} ({len(l)})" for n, l in longs]) + ". Vérifiez-les dans une copie d'application."]
    coupes = [f"{n} ({len(l)})" for n, l in longs if len(l) > TEXTE_ECRIT_TOPKAPI]
    if coupes:
        sortie.append(f"{len(coupes)} libellé(s) de plus de {TEXTE_ECRIT_TOPKAPI} caractères sont écrits raccourcis à "
                      f"{TEXTE_ECRIT_TOPKAPI} dans le fichier .$$t (écriture d'avant, conservée) : {_liste(coupes)}. "
                      "Saisissez un libellé plus court pour les garder entiers.")
    return sortie


# --- Lot O5 (09/12/2026) : avertissements de cible repris dans les dossiers ------------------------------------------
# Les avertissements d'un export (TOPKAPI : libellés trop longs ou raccourcis) et les refus dus à la limite d'une cible
# (Control Expert : noms de plus de 32 caractères) sont repris dans le journal de la génération groupée et dans le
# sommaire du dossier de recette, pièce par pièce, en plus de l'en-tête X-OGIAS-Avertissements de l'export unitaire.

def refus_de_cible(message) -> bool:
    """Vrai pour un refus d'export dû à la limite d'un logiciel cible (message de `refus_control_expert`)."""
    return "limite de la cible" in str(message or "")


def prendre(session) -> list[str]:
    """Avertissements de cible laissés par le dernier export de la session, puis remis à zéro."""
    sortie = list(getattr(session, "avertissements_export", None) or [])
    session.avertissements_export = []
    return sortie

