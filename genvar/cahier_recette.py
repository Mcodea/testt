"""Cahier de recette entrées-sorties et matériel automatismes, en Word (.docx) et en PDF (lot O9, 09/12/2026).

Demande de l'utilisateur : un cahier SYNTHÉTIQUE et bien structuré, exporté en Word et en PDF, personnalisable (logo,
entreprise, client, couleur, pied de page). Il vérifie les entrées-sorties et le matériel automatismes DÉCLARÉS ;
ce n'est pas un test fonctionnel (le cahier de test issu de l'analyse fonctionnelle est hors périmètre).

Principes
- Une seule source : `contenu()` construit le cahier (page de garde, sommaire, objet et périmètre, matériel déclaré,
  entrées-sorties par équipement, réserves, synthèse et signatures) ; `cahier_recette_docx` et `cahier_recette_pdf`
  ne font que le mettre en page. Word et PDF disent donc exactement la même chose.
- Chaque édition passe par `essais_reference.generer` : document de référence figé, identifiants d'essai stables
  (`FAT-<équipement>-<clé>-<point>`), classeur Excel de report conservé. Le Word et le PDF portent l'identifiant de
  génération : le cahier imprimé se rattache à sa référence initiale. Le report des résultats reste celui du classeur
  Excel (aucun changement de format, reprise d'un cahier réimporté inchangée).
- Résultats déjà reportés : pré-cochés (X) ; un point dont l'adresse a changé depuis l'essai repart à blanc et figure
  dans les réserves (« à refaire »), comme dans le classeur.
- Rien n'est déduit : OGIAS ne coche jamais un résultat qu'il n'a pas reçu.
"""
from __future__ import annotations

import os
import tempfile
import time

from . import VERSION, essais, essais_reference, personnalisation
from .essais import EssaiRefuse

FORMATS = {"docx": "Word", "pdf": "PDF"}
SOUS_TITRES = {"FAT": "FAT · recette en usine", "SAT": "SAT · recette sur site"}
NON_QUALIFIES = ("Exports automate et supervision produits par OGIAS non qualifiés : à importer et vérifier dans les "
                 "logiciels cibles avant toute mise en service.")
SECTIONS = ("Objet et périmètre", "Matériel automatismes déclaré", "Entrées-sorties", "Réserves",
            "Synthèse et signatures")
LIGNES_RESERVE_MIN = 6
ROLES = {"alimentation": "Alimentation", "processeur": "Processeur", "communication": "Communication"}
NATURES_CARTE = {"ET": "Carte entrées TOR", "ST": "Carte sorties TOR", "EA": "Carte entrées analogiques",
                 "SA": "Carte sorties analogiques"}


def perimetre(nature: str) -> list[tuple[str, str]]:
    """Objet et périmètre : lignes courtes (libellé, texte), jamais de pavé."""
    inclus = ("Matériel déclaré (racks, alimentation, processeur, communication, cartes) ; chaque entrée-sortie "
              "câblée : carte, voie, adresse, état ou valeur lu." if nature == "FAT" else
              "Matériel déclaré (contrôle de présence) ; chaque variable de télétransmission des entrées-sorties : "
              "adresse, registre Modbus, libellé, valeur vue en supervision.")
    return [
        ("Objet", "Vérifier les entrées-sorties et le matériel automatismes déclarés dans OGIAS pour cet ouvrage."),
        ("Lieu", "En usine (plateforme d'essais de l'intégrateur)." if nature == "FAT" else "Sur site, après mise en place."),
        ("Inclus", inclus),
        ("Exclu", "Tests fonctionnels (séquences, régulations, sécurités, modes de marche) : ils relèvent du cahier de "
                  "test FAT / SAT établi à partir de l'analyse fonctionnelle, hors périmètre de ce document."),
        ("Valeur", essais_reference.AVERTISSEMENT),
        ("Exports", NON_QUALIFIES),
        ("Mode", "Cocher C (conforme), NC (non conforme) ou SO (sans objet), viser. Toute non-conformité est notée en "
                 "réserve. Report dans OGIAS par le classeur Excel de la même édition."),
    ]


def legende(nature: str) -> list[tuple[str, str]]:
    if nature == "FAT":
        return [(k, essais.VERIFIER[k]) for k in ("ET", "EA", "ST", "SA")]
    return [("Toutes", "Valeur et état vus en supervision")]


def _materiel(session) -> list[dict]:
    """Matériel automatismes déclaré : racks, alimentation, processeur, communication, cartes (une ligne chacun)."""
    o = session.ouvrage
    try:
        desig = {x["reference"]: x["designation"] for x in session.nomenclature_materiel()}
    except Exception:                                     # noqa: BLE001 — catalogue absent : désignation vide
        desig = {}
    cartes = session.bilan_modules()
    lignes: list[dict] = []
    vus: set[str] = set()

    def carte(m):
        vus.add(m["module"])
        return {"empl": m["module"], "role": NATURES_CARTE.get(m["nature"], m["nature"]), "reference": m["reference"],
                "designation": desig.get(m["reference"], ""), "voies": f"{m['occupees']} / {m['voies']}"}
    for r in sorted(o.racks, key=lambda r: int(r.get("numero", 0))):
        n = int(r.get("numero", 0))
        lignes.append({"empl": f"Rack {n}", "role": "Rack", "reference": str(r.get("reference", "")),
                       "designation": desig.get(r.get("reference", ""), "") or f"{r.get('positions', '')} emplacements",
                       "voies": ""})
        alim = str(r.get("alimentation") or "")
        if alim:
            lignes.append({"empl": f"{n}.PS", "role": "Alimentation", "reference": alim,
                           "designation": desig.get(alim, ""), "voies": ""})
        precedent = None
        for occ in sorted(r.get("occupation", []), key=lambda x: int(x.get("position", 0))):
            if occ.get("role") == "processeur" and precedent and precedent.get("role") == "processeur" \
                    and precedent.get("reference") == occ.get("reference"):
                lignes[-1]["empl"] = f"{n}.{precedent['position']}-{occ['position']}"   # processeur double largeur
                precedent = occ
                continue
            lignes.append({"empl": f"{n}.{occ.get('position')}", "role": ROLES.get(occ.get("role", ""), occ.get("role", "")),
                           "reference": str(occ.get("reference", "")), "designation": desig.get(occ.get("reference", ""), ""),
                           "voies": ""})
            precedent = occ
        lignes += [carte(m) for m in cartes if m["module"].split(".")[0] == str(n)]
    lignes += [carte(m) for m in cartes if m["module"] not in vus]   # cartes déclarées hors rack retenu
    return lignes


def contenu(session, nature: str, reference: dict, perso: dict | None = None, logo: bytes | None = None) -> dict:
    """Cahier complet, indépendant de sa mise en page. `reference` : document de référence de cette édition."""
    o = session.ouvrage
    perso = perso if perso is not None else personnalisation.lire()
    res = (o.essais or {}).get(nature, {})
    groupes: dict[str, dict] = {}
    for e in reference["essais"]:
        g = groupes.setdefault(e["repere"], {"repere": e["repere"], "libelle": e["libelle_eq"], "lignes": []})
        r = res.get(e["cle"]) or {}
        g["lignes"].append({"n": len(g["lignes"]) + 1, "id": e["id"], "nom": e["nom"], "designation": e["designation"],
                            "nature": e["nature"], "adresse": e["adresse"], "complement1": e["complement1"],
                            "complement2": e["complement2"], "resultat": e["prerempli"],
                            "visa": " ".join(x for x in (r.get("visa", ""), r.get("date", "")) if x) if e["prerempli"] else ""})
    et = essais.etat(session, nature)
    reserves = []
    for e in reference["essais"]:
        r = res.get(e["cle"]) or {}
        etat_point = essais._etat_point({"adresse": e["adresse"]}, r)
        if etat_point in ("Non conforme", "à refaire"):
            reserves.append({"id": e["id"], "point": f"{e['repere']} · {e['nom']}",
                             "constat": ("Adresse changée depuis l'essai : à refaire. " if etat_point == "à refaire" else "")
                             + str(r.get("remarque") or ""),
                             "visa": " ".join(x for x in (r.get("visa", ""), r.get("date", "")) if x)})
    std = o.standard or {}
    ref_r = reference["referentiel"]
    v = reference["ouvrage"]
    indice = v.get("indice") or o.revision or ""
    meta = {
        "titre": essais.TITRE, "titre_court": essais.TITRE_COURT, "nature": nature, "sous_titre": SOUS_TITRES[nature],
        "perimetre_court": essais.PERIMETRE,
        "reference_doc": f"CR-ES-{o.prefixe()}-{nature}-{indice}",
        "generation": reference["ident"], "date": time.strftime("%d/%m/%Y"), "redacteur": reference.get("auteur", ""),
        "entreprise": perso.get("entreprise", ""), "client": perso.get("client", ""),
        "couleur": perso.get("couleur") or personnalisation.COULEUR_DEFAUT, "pied": perso.get("pied", ""),
        "ogias": VERSION,
    }
    identification = [
        ("Ouvrage", f"{o.prefixe()} · {o.libelle}".strip(" ·")),
        ("Client", meta["client"] or "—"),
        ("Automate", o.automate or "—"),
        ("Standard", f"{std.get('nom', '')} v{std.get('version', '')}" if std else "—"),
        ("Référentiel", (f"{ref_r['nom'] or ref_r['ident']}, révision R{ref_r['revision']:04d}" if ref_r["identifiee"]
                         else f"{ref_r['nom'] or ref_r['ident']}, révision non identifiable")),
        ("Indice de l'ouvrage", f"{indice} (empreinte {v['empreinte_contenu'][:12]}"
                                + (")" if v.get("enregistree") else ", modifications non enregistrées)")),
        ("Référence du document", meta["reference_doc"]),
        (essais_reference.LIBELLE_GENERATION, reference["ident"]),
        ("Date d'édition", meta["date"]),
    ]
    c = et["compte"]
    synthese = [("Points à vérifier", str(et["total"])), ("Conformes (déjà reportés)", str(c["Conforme"])),
                ("Non conformes", str(c["Non conforme"])), ("Sans objet", str(c["Sans objet"])),
                ("À faire", str(c["à faire"])), ("À refaire (adresse changée)", str(c["à refaire"]))]
    return {"meta": meta, "identification": identification, "perimetre": perimetre(nature), "legende": legende(nature),
            "materiel": _materiel(session), "groupes": list(groupes.values()), "reserves": reserves,
            "synthese": synthese, "logo": logo}


def colonnes_es(nature: str) -> list[tuple[str, float]]:
    """(en-tête, largeur en mm) des tableaux d'entrées-sorties ; 186 mm au total (A4 portrait, marges 12 mm)."""
    if nature == "FAT":
        return [("N°", 7), ("Nom · identifiant d'essai", 46), ("Désignation", 54), ("Nat.", 9), ("Adresse", 17),
                ("Carte", 10), ("Voie", 9), ("C", 7), ("NC", 7), ("SO", 7), ("Visa", 13)]
    return [("N°", 6), ("Nom · identifiant d'essai", 40), ("Information", 36), ("Fam.", 9), ("Adresse", 17),
            ("Registre", 13), ("Libellé supervision", 30), ("C", 7), ("NC", 7), ("SO", 7), ("Visa", 14)]


COLONNES_MATERIEL = [("Empl.", 14), ("Rôle", 30), ("Référence", 30), ("Désignation", 62), ("Voies", 13),
                     ("C", 7), ("NC", 7), ("Remarque", 23)]
COLONNES_RESERVES = [("N°", 8), ("Identifiant d'essai · point", 62), ("Constat", 66), ("Levée le", 20), ("Visa", 30)]
COLONNES_SIGNATURES = [("Rôle", 46), ("Nom", 44), ("Société", 36), ("Date", 24), ("Visa", 36)]
ROLES_SIGNATURE = ("Rédigé par (intégrateur)", "Vérifié par", "Accepté par (client / maître d'œuvre)")


def cases(resultat: str) -> list[str]:
    """Colonnes C / NC / SO : « X » sous le résultat déjà reporté, sinon vides (à cocher à la main)."""
    return ["X" if resultat == r else "" for r in essais.RESULTATS]


def nom_fichier(base: str, nature: str, fmt: str) -> str:
    return f"{base}_cahier_recette_es_materiel_{nature}.{fmt}"


def generer(chemin: str, session, nature: str, fmt: str, *, base: str | None = None) -> dict:
    """Édite le cahier `nature` au format `fmt` (docx ou pdf) dans `chemin` ; renvoie le document de référence figé
    pour cette édition (même mécanisme que le classeur Excel)."""
    if fmt not in FORMATS:
        raise EssaiRefuse("Format du cahier inconnu (Word ou PDF).")
    if nature not in essais.NATURES:
        raise EssaiRefuse("Nature d'essai inconnue (FAT ou SAT).")
    with tempfile.TemporaryDirectory(prefix="ogias_cahier_") as d:
        reference = essais_reference.generer(os.path.join(d, f"cahier_{nature}.xlsx"), session, nature, base=base)
    perso = personnalisation.lire(base)
    doc = contenu(session, nature, reference, perso, personnalisation.logo(base) if perso.get("logo") else None)
    if fmt == "docx":
        from .cahier_recette_docx import ecrire
    else:
        from .cahier_recette_pdf import ecrire
    ecrire(chemin, doc)
    with open(chemin, "rb") as f:
        octets = f.read()
    essais_reference.tracer_edition(session.ouvrage.ident_projet, reference["ident"], nature, fmt, octets, base=base)
    return reference
