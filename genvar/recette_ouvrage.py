"""Réglages du cahier de recette propres à l'OUVRAGE (lot O10, 09/12/2026, docs/AUDIT_OUVERTURE.md § 15).

Deux réglages, rangés dans le fichier de l'ouvrage sous la clé facultative `recette` (absente tant que rien n'est
réglé : le fichier d'un ouvrage existant reste identique à l'octet, et un ouvrage n'est jamais réécrit par la seule
lecture) :

- `regroupement_fat` : présentation des entrées-sorties du cahier FAT, « equipement » (par défaut, comme avant) ou
  « carte » (par carte puis par voie, ordre de câblage). Même choix pour le Word, le PDF et le classeur de report ;
  il ne change NI les identifiants d'essai stables, NI la comparaison d'un cahier rendu à sa référence initiale (les
  essais sont retrouvés par leur identifiant, quelle que soit la feuille).
- `materiel_site` : tableau du matériel PROPRE AU SITE (armoire, télégestion, alimentation secourue, équipements
  absents du catalogue OGIAS), saisi par l'opérateur et repris dans le cahier SAT. Lignes : désignation, repère,
  fabricant / référence, quantité, observation. Contrôlé à l'écriture ; relu avec tolérance (une ligne illisible
  d'un fichier modifié à la main est ignorée, jamais « réparée » dans le fichier).

Aucune règle de génération ici : OGIAS ne déduit rien de ce tableau.
"""
from __future__ import annotations

REGROUPEMENTS = {"equipement": "par équipement", "carte": "par carte puis par voie (ordre de câblage)"}
REGROUPEMENT_DEFAUT = "equipement"
CHAMPS_SITE = ("designation", "repere", "reference", "quantite", "observation")
LIBELLES_SITE = {"designation": "Désignation", "repere": "Repère", "reference": "Fabricant / référence",
                 "quantite": "Quantité", "observation": "Observation"}
LIMITES_SITE = {"designation": 120, "repere": 40, "reference": 80, "observation": 200}
LIGNES_SITE_MAX = 200
QUANTITE_MAX = 9999


class RecetteRefusee(ValueError):
    """Réglage refusé : message affiché tel quel, rien n'est modifié."""


def _reglages(ouvrage) -> dict:
    r = getattr(ouvrage, "recette", None)
    return r if isinstance(r, dict) else {}


def regroupement_fat(ouvrage) -> str:
    """Regroupement des E/S du cahier FAT (« equipement » si rien n'est réglé ou valeur inconnue)."""
    v = _reglages(ouvrage).get("regroupement_fat")
    return v if v in REGROUPEMENTS else REGROUPEMENT_DEFAUT


def regroupement(ouvrage, nature: str) -> str:
    """Regroupement appliqué au cahier `nature` : le choix « carte » ne vaut que pour la FAT (le cahier SAT porte sur
    les variables de télétransmission, sans carte ni voie)."""
    return regroupement_fat(ouvrage) if nature == "FAT" else REGROUPEMENT_DEFAUT


def _texte(valeur, champ: str, n: int) -> str:
    texte = " ".join(str(valeur if valeur is not None else "").split())
    if any(ord(c) < 32 or ord(c) == 127 for c in texte):
        raise RecetteRefusee(f"Ligne {n}, « {LIBELLES_SITE[champ]} » : caractère de contrôle refusé.")
    if len(texte) > LIMITES_SITE[champ]:
        raise RecetteRefusee(f"Ligne {n}, « {LIBELLES_SITE[champ]} » : {LIMITES_SITE[champ]} caractères au plus "
                             f"({len(texte)} saisis).")
    return texte


def _quantite(valeur, n: int) -> int:
    brut = str(valeur if valeur is not None else "").strip()
    if not brut:
        return 1
    try:
        q = int(brut)
    except ValueError:
        raise RecetteRefusee(f"Ligne {n}, « Quantité » : nombre entier attendu (« {brut[:20]} » saisi).") from None
    if not 1 <= q <= QUANTITE_MAX:
        raise RecetteRefusee(f"Ligne {n}, « Quantité » : entre 1 et {QUANTITE_MAX}.")
    return q


def controler_lignes(lignes) -> list[dict]:
    """Lignes du matériel propre au site, contrôlées et normalisées (espaces resserrés, quantité entière, 1 par
    défaut). Une ligne entièrement vide est ignorée ; une ligne sans désignation est refusée."""
    if not isinstance(lignes, list):
        raise RecetteRefusee("Tableau du matériel propre au site invalide.")
    sortie = []
    for n, x in enumerate(lignes, 1):
        if not isinstance(x, dict):
            raise RecetteRefusee(f"Ligne {n} invalide.")
        textes = {k: _texte(x.get(k), k, n) for k in LIMITES_SITE}
        if not any(textes.values()) and not str(x.get("quantite") or "").strip():
            continue                                         # ligne laissée vide : ignorée
        if not textes["designation"]:
            raise RecetteRefusee(f"Ligne {n} : la désignation est obligatoire.")
        sortie.append({"designation": textes["designation"], "repere": textes["repere"],
                       "reference": textes["reference"], "quantite": _quantite(x.get("quantite"), n),
                       "observation": textes["observation"]})
    if len(sortie) > LIGNES_SITE_MAX:
        raise RecetteRefusee(f"{LIGNES_SITE_MAX} lignes au plus ({len(sortie)} saisies).")
    return sortie


def materiel_site(ouvrage) -> list[dict]:
    """Matériel propre au site enregistré (lecture tolérante, sans écriture)."""
    sortie = []
    for x in _reglages(ouvrage).get("materiel_site") or []:
        try:
            sortie += controler_lignes([x])
        except RecetteRefusee:
            continue                                         # ligne modifiée à la main : ignorée
    return sortie[:LIGNES_SITE_MAX]


def _ecrire(ouvrage, cle: str, valeur) -> bool:
    """Range `valeur` sous `cle` (retire la clé pour la valeur par défaut) ; vrai si quelque chose a changé. La clé
    `recette` disparaît quand plus rien n'est réglé : le fichier redevient celui d'avant le lot O10."""
    r = dict(_reglages(ouvrage))
    avant = dict(r)
    if valeur in (None, [], REGROUPEMENT_DEFAUT):
        r.pop(cle, None)
    else:
        r[cle] = valeur
    if r == avant:
        return False
    ouvrage.recette = r
    return True


def definir_regroupement(ouvrage, valeur: str) -> bool:
    if valeur not in REGROUPEMENTS:
        raise RecetteRefusee("Regroupement inconnu : « equipement » ou « carte ».")
    return _ecrire(ouvrage, "regroupement_fat", valeur)


def definir_materiel_site(ouvrage, lignes) -> bool:
    return _ecrire(ouvrage, "materiel_site", controler_lignes(lignes) or None)


# ---------------------------------------------------------------------------------------------- regroupement
def _rang(texte: str) -> tuple:
    """Clé de tri naturelle : « 0.10 » après « 0.2 », « 12 » après « 3 »."""
    morceaux = []
    for m in str(texte or "").replace(".", " ").replace("/", " ").split():
        morceaux.append((0, int(m), "") if m.isdigit() else (1, 0, m))
    return tuple(morceaux)


SANS_CARTE = "Sans carte"


def grouper(points: list[dict], regroupement_: str) -> list[tuple[str, list[dict]]]:
    """[(clé de groupe, points)] dans l'ordre du cahier. Par équipement : l'ordre de `essais.points` (repère, nom),
    inchangé. Par carte : cartes dans l'ordre rack / emplacement, puis voies dans l'ordre numérique (ordre de
    câblage) ; les points sans carte en dernier."""
    groupes: dict[str, list[dict]] = {}
    if regroupement_ != "carte":
        for p in points:
            groupes.setdefault(p["repere"], []).append(p)
        return list(groupes.items())
    for p in sorted(points, key=lambda p: (not p["complement1"], _rang(p["complement1"]), _rang(p["complement2"]),
                                           p["repere"], p["nom"])):
        groupes.setdefault(p["complement1"] or SANS_CARTE, []).append(p)
    return list(groupes.items())


def titre_groupe(cle: str, regroupement_: str) -> str:
    """Titre d'un groupe (et nom de feuille avant raccourcissement)."""
    if regroupement_ != "carte" or cle == SANS_CARTE:
        return cle
    return f"Carte {cle}"
