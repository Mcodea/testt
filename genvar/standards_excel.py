"""Échange d'un standard d'ingénierie avec Excel et édition dans OGIAS (lot O8, 09/12/2026 ; docs/AUDIT_OUVERTURE.md
§ 13, docs/ARCHITECTURE_REFERENTIELS.md § 26).

Le standard (genvar/standards.py) reste la SEULE source de vérité. Le classeur n'est qu'une interface d'édition :
- l'export écrit UN classeur par standard, lisible par un opérateur : un onglet par brique (format du repère, familles
  d'équipement, nommage des variables, plan d'adressage, chaîne d'outils, listes de valeurs), en-têtes en français,
  listes déroulantes, colonne « Aide », identifiants stables (colonnes grises) et empreinte ;
- l'import relit le classeur, le CONTRÔLE entièrement avec les contrôles d'OGIAS (charte.controler,
  nommage.controler, plan mémoire, règles des identifiants, plafonds 32 / 60), sans rien écrire en cas d'erreur ;
  chaque message cite l'onglet et la ligne ; l'aperçu liste les différences avec le standard en service ;
- l'application n'a lieu que sur CONFIRMATION explicite (même empreinte que l'aperçu) : elle crée de nouvelles briques
  (une brique ne se modifie jamais) puis une NOUVELLE VERSION du standard (motif tracé) ou un nouveau standard. Aucun
  ouvrage n'est touché : chacun garde la copie du standard prise à sa création.

Le même moteur (`analyser`, `appliquer`) sert à l'édition directe dans OGIAS (écran Standards, « Modifier ce
standard ») : l'interface envoie la même proposition, en JSON, au lieu d'un classeur.

Identifiants stables :
- segment du repère : « partie.type » (ouvrage.lieu, equipement.equipement) ; texte fixe : « partie.texte.n » ;
- famille d'équipement : son code ; préfixe : « Famille.TS », « E/S.ET » ; plage : la famille ;
- valeur de liste : « groupe:code » (lieux:EXPL, types_ouvrage:RV, segment:site:USI).
Une suppression est toujours EXPLICITE (« Supprimer » = Oui) ; une ligne de segment absente bloque l'import. Une
valeur de liste absente du classeur est conservée (les listes sont communes à tous les standards).
"""
from __future__ import annotations

import copy
import json
import os
import re
import zipfile
from datetime import datetime
from typing import Any, Callable

from . import charte, nommage
from .modele import ORDRE_ZONES
from .referentiel_excel import (Lecture, ReferentielInvalide, STYLES, _cellule, _col, _ecrire_paquet, empreinte)

FORMAT = "OGIAS-STANDARD-1"
OUI = "Oui"
LIGNES_SAISIE = 400

O_LISEZ, O_STANDARD, O_CHARTE, O_FAMILLES = "Lisez-moi", "Standard", "Format du repère", "Familles d'équipement"
O_NOMMAGE, O_ADRESSAGE, O_OUTILS, O_LISTES, O_VALEURS = ("Nommage des variables", "Plan d'adressage",
                                                         "Chaîne d'outils", "Listes de valeurs", "Valeurs")
ONGLET_BRIQUE = {"charte": O_CHARTE, "nommage": O_NOMMAGE, "adressage": O_ADRESSAGE, "outils": O_OUTILS}
NOM_BRIQUE = {"charte": "format du repère", "nommage": "nommage des variables", "adressage": "plan d'adressage",
              "outils": "chaîne d'outils"}
FAMILLES = ("charte", "nommage", "adressage", "outils")

PARTIES = {"ouvrage": "Ouvrage", "equipement": "Équipement"}
CARACTERES = {k: v[1] for k, v in charte.CARACTERES.items()}             # lettres_chiffres → « lettres ou chiffres »
ORIGINES = {"liste": "Liste de codes", "saisie": "Saisie libre"}
AUTOMATIQUE = "Automatique"
SEP_REPERE = {"": "aucun", "_": "_", "-": "-", ".": "."}
SEP_NOMMAGE = {"_": "_", "": "aucun"}
GROUPES_LISTES = ("lieux", "types_ouvrage", *(f"segment:{t}" for t in charte.SEGMENTS_LIBRES))


def libelle_groupe(g: str) -> str:
    if g == "lieux":
        return "Lieux"
    if g == "types_ouvrage":
        return "Types d'ouvrage"
    return charte.CATALOGUE[g[8:]]["libelle"]


LISTES_VALEURS: dict[str, list[str]] = {
    "Partie": list(PARTIES.values()), "Segment": [v["libelle"] for v in charte.CATALOGUE.values()],
    "Caractères": list(CARACTERES.values()), "Origine": [*ORIGINES.values(), AUTOMATIQUE],
    "Séparateur du repère": list(SEP_REPERE.values()), "Séparateur des noms": list(SEP_NOMMAGE.values()),
    "Casse": list(nommage.CASSES.values()), "Supprimer": [OUI], "Liste": [libelle_groupe(g) for g in GROUPES_LISTES],
}


class StandardInvalide(ValueError):
    """Classeur illisible ou étranger : rien n'est lu ni modifié."""


def _regle(message: str):
    from .session import RegleMetier
    return RegleMetier(message)


# ============================================================================ proposition (état comparable)
def _brique(standard: dict, fam: str) -> dict:
    b = (standard.get("briques") or {}).get(fam)
    if fam == "nommage" and not b:
        return nommage.brique_exemple()                  # standard d'avant le lot O2 : nommage d'exemple
    if fam == "charte" and (not b or "ouvrage" not in b):
        return {"nom": (b or {}).get("nom", ""), **copy.deepcopy(charte.CHARTE_OGIAS)}
    return b or {}


def cle_brique(fam: str, b: dict) -> dict:
    """Contenu comparable d'une brique (sans nom, identifiant ni dates)."""
    if fam == "charte":
        c = {k: copy.deepcopy(b.get(k)) for k in charte.STRUCTURE}
        c["longueur_max_repere"] = int(b.get("longueur_max_repere") or charte.LONGUEUR_MAX_REPERE)
        return c
    if fam == "nommage":
        return {k: copy.deepcopy(b.get(k)) for k in nommage.STRUCTURE}
    if fam == "adressage":
        return {"plages": {f: [int(x) for x in (b.get("plages") or {}).get(f, [0, 0])] for f in ORDRE_ZONES},
                "decalage_modbus": int(b.get("decalage_modbus") or 0)}
    return {"supervision": str(b.get("supervision") or ""), "ihm": str(b.get("ihm") or "")}


def lignes_listes(valeurs: dict | None) -> list[dict]:
    """Valeurs des listes communes utiles aux formats du repère : lieux, types d'ouvrage, segments élargis."""
    sortie: list[dict] = []
    if not valeurs:
        return sortie
    for g in GROUPES_LISTES:
        brut = valeurs.get(g) if not g.startswith("segment:") else (valeurs.get("valeurs_segments") or {}).get(g[8:])
        for x in brut or []:
            if not isinstance(x, dict):
                continue
            sortie.append({"id": f"{g}:{x.get('code', '')}", "groupe": g, "code": str(x.get("code", "")),
                           "libelle": str(x.get("libelle", "")),
                           "regroupement": str(x.get("regie", "")) if g == "lieux" else ""})
    return sortie


def proposition_de(standard: dict, valeurs_listes: dict | None = None) -> dict:
    """Proposition (même forme que celle lue d'un classeur ou envoyée par l'éditeur) d'un standard en service."""
    p: dict[str, Any] = {"ident": standard.get("ident", ""), "nom": standard.get("nom", ""),
                         "version": standard.get("version", 1), "description": standard.get("description", ""),
                         "motif": "", "noms": {}}
    for fam in FAMILLES:
        b = _brique(standard, fam)
        p["noms"][fam] = b.get("nom", "")
        p[fam] = cle_brique(fam, b)
    p["referentiel"] = ((standard.get("briques") or {}).get("referentiel") or {}).get("nom", "")
    p["listes"] = lignes_listes(valeurs_listes)
    return p


def empreinte_standard(standard: dict, valeurs_listes: dict | None) -> str:
    p = proposition_de(standard, valeurs_listes)
    return empreinte({k: v for k, v in p.items() if k != "motif"})


def ids_segments(segments: list[dict], partie: str) -> list[str]:
    """Identifiants stables des segments d'une partie, dans l'ordre (texte fixe numéroté)."""
    sortie, textes = [], 0
    for s in segments:
        t = str((s or {}).get("type") or "")
        if t == "texte":
            textes += 1
            sortie.append(f"{partie}.texte.{textes}")
        else:
            sortie.append(f"{partie}.{t}")
    return sortie


# ============================================================================ export
def _feuille(reglages: list[tuple], colonnes: list[tuple] | None, lignes: list[list], refs: dict,
             largeurs: tuple = (34, 34, 70)) -> str:
    """Onglet « réglages » (Réglage | Valeur | Aide) suivi, après une ligne vide, d'un tableau.
    reglages : (titre, valeur, aide, modifiable, liste ou None) ; colonnes : (titre, largeur, liste ou None, modifiable)."""
    x = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
         '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">']
    entete_table = len(reglages) + 3 if reglages else 1
    x.append(f'<sheetViews><sheetView workbookViewId="0"><pane ySplit="{entete_table}" topLeftCell="A{entete_table + 1}" '
             'activePane="bottomLeft" state="frozen"/></sheetView></sheetViews>' if colonnes else
             '<sheetViews><sheetView workbookViewId="0"/></sheetViews>')
    x.append('<sheetFormatPr defaultRowHeight="15"/><cols>')
    n = max(len(colonnes or []), 3)
    for i in range(1, n + 1):
        w = (colonnes[i - 1][1] if colonnes and i <= len(colonnes) else 12)
        if reglages and i <= 3:
            w = max(w, largeurs[i - 1])
        x.append(f'<col min="{i}" max="{i}" width="{w}" customWidth="1" style="2"/>')
    x.append("</cols><sheetData>")
    validations: list[tuple[str, str]] = []
    r = 1
    if reglages:
        x.append(f'<row r="1" ht="22" customHeight="1">{_cellule("A1", "Réglage", 1)}{_cellule("B1", "Valeur", 1)}'
                 f'{_cellule("C1", "Aide", 4)}</row>')
        for titre, valeur, aide, modifiable, liste in reglages:
            r += 1
            x.append(f'<row r="{r}">{_cellule(f"A{r}", titre, 3)}{_cellule(f"B{r}", valeur, 2 if modifiable else 3)}'
                     f'{_cellule(f"C{r}", aide, 6)}</row>')
            if liste:
                validations.append((f"B{r}", refs[liste]))
        r += 1                                              # ligne vide
    if colonnes:
        r += 1 if reglages else 0
        x.append(f'<row r="{r}" ht="30" customHeight="1">' + "".join(
            _cellule(f"{_col(i)}{r}", c[0], 1 if c[3] else 4) for i, c in enumerate(colonnes, 1)) + "</row>")
        for ligne in lignes:
            r += 1
            x.append(f'<row r="{r}">' + "".join(_cellule(f"{_col(i)}{r}", v, 2 if colonnes[i - 1][3] else 3)
                                                for i, v in enumerate(ligne, 1)) + "</row>")
        for i, c in enumerate(colonnes, 1):
            if c[2]:
                validations.append((f"{_col(i)}{entete_table + 1}:{_col(i)}{entete_table + LIGNES_SAISIE}", refs[c[2]]))
    x.append("</sheetData>")
    if validations:
        x.append(f'<dataValidations count="{len(validations)}">')
        for sqref, formule in validations:
            x.append('<dataValidation type="list" allowBlank="1" showErrorMessage="1" errorStyle="stop" '
                     'errorTitle="Valeur non autorisée" error="Choisissez une valeur de la liste." '
                     f'sqref="{sqref}"><formula1>{formule}</formula1></dataValidation>')
        x.append("</dataValidations>")
    x.append('<pageMargins left="0.4" right="0.4" top="0.5" bottom="0.5" header="0.3" footer="0.3"/>'
             '<pageSetup orientation="landscape" fitToHeight="0"/></worksheet>')
    return "".join(x)


def _feuille_valeurs(listes: dict[str, list[str]]) -> tuple[str, dict[str, str]]:
    noms = list(listes)
    x = ['<?xml version="1.0" encoding="UTF-8" standalone="yes"?>',
         '<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><cols>']
    x += [f'<col min="{i}" max="{i}" width="24" customWidth="1"/>' for i in range(1, len(noms) + 1)]
    x.append("</cols><sheetData>")
    hauteur = max([len(v) for v in listes.values()] + [1])
    x.append('<row r="1">' + "".join(_cellule(f"{_col(i)}1", n, 1) for i, n in enumerate(noms, 1)) + "</row>")
    for r in range(hauteur):
        x.append(f'<row r="{r + 2}">' + "".join(
            _cellule(f"{_col(i)}{r + 2}", listes[n][r] if r < len(listes[n]) else "", 2) for i, n in enumerate(noms, 1))
            + "</row>")
    x.append("</sheetData></worksheet>")
    refs = {n: f"Valeurs!${_col(i)}$2:${_col(i)}${max(len(listes[n]), 1) + 1}" for i, n in enumerate(noms, 1)}
    return "".join(x), refs


C_SEGMENTS = [("ID segment", 16, None, False), ("Ordre", 7, None, True), ("Partie", 13, "Partie", True),
              ("Segment", 30, "Segment", True), ("Longueur", 10, None, True), ("Caractères", 18, "Caractères", True),
              ("Origine de la valeur", 18, "Origine", True), ("Texte fixe", 12, None, True),
              ("Supprimer", 10, "Supprimer", True)]
C_FAMILLES = [("Code famille", 14, None, True), ("Libellé", 30, None, True),
              ("Types d'équipement (séparés par ;)", 34, None, True), ("Supprimer", 10, "Supprimer", True)]
C_PREFIXES = [("Nature", 16, None, False), ("Code", 10, None, False), ("Préfixe (vide = le code)", 26, None, True)]
C_PLAGES = [("Famille", 12, None, False), ("Premier mot (%MW)", 18, None, True), ("Dernier mot (%MW)", 18, None, True)]
C_LISTES = [("ID valeur", 26, None, False), ("Liste", 24, "Liste", True), ("Code", 12, None, True),
            ("Libellé", 40, None, True), ("Regroupement (lieux)", 20, None, True), ("Supprimer", 10, "Supprimer", True)]
NATURE_PREFIXE = {"familles": "Famille", "points": "E/S"}

R_NOM, R_DESCRIPTION, R_MOTIF = "Nom du standard", "Description", "Motif de la nouvelle version"
R_NOMS = {"charte": "Nom du format du repère", "nommage": "Nom du nommage des variables",
          "adressage": "Nom du plan d'adressage", "outils": "Nom de la chaîne d'outils"}
R_SEP, R_LMAX = "Séparateur", "Longueur maximale du repère"
R_GABARITS = {"echange": "Gabarit des variables d'échange", "es": "Gabarit des entrées / sorties",
              "interne": "Gabarit des variables internes"}
R_CASSE, R_LNOM, R_LLIB = "Casse", "Longueur maximale d'un nom", "Longueur maximale d'un libellé"
R_DECALAGE, R_SUPERVISION, R_IHM = "Décalage Modbus", "Supervision", "IHM"


def _valeur_entier(v) -> str:
    return str(v) if v not in (None, "") else ""


def exporter(standard: dict, chemin: str, valeurs_listes: dict | None = None, supervisions: list | None = None,
             ihms: list | None = None) -> str:
    """Écrit le classeur d'un standard (sans bibliothèque externe). Renvoie l'empreinte du standard exporté."""
    p = proposition_de(standard, valeurs_listes)
    emp = empreinte_standard(standard, valeurs_listes)
    listes = {**LISTES_VALEURS, "Supervision": ["", *(supervisions or [])], "IHM": ["", *(ihms or [])]}
    xml_valeurs, refs = _feuille_valeurs(listes)
    jetons = ", ".join("{" + j + "}" for j in nommage.JETONS)
    lisez = [("Standard d'ingénierie OGIAS", "", 5), ("", "", 0),
             ("Format", FORMAT, 0), ("Identifiant du standard", p["ident"], 0), ("Standard", p["nom"], 0),
             ("Version exportée", str(p["version"]), 0), ("Empreinte", emp, 0),
             ("Date d'export", datetime.now().strftime("%d/%m/%Y %H:%M"), 0), ("", "", 0),
             ("Rôle de ce classeur", "Interface d'édition du standard. La référence reste le standard enregistré dans "
              "OGIAS : à l'import, tout est contrôlé, les différences sont montrées, et rien n'est appliqué sans votre "
              "confirmation.", 0),
             ("Ce qui est créé", "Une NOUVELLE VERSION du standard (ou un nouveau standard) avec de nouvelles briques. "
              "Une brique ne se modifie jamais ; les ouvrages déjà créés gardent leur copie et ne changent pas.", 0),
             ("Un onglet par brique", "Standard (nom, description, motif) · Format du repère · Familles d'équipement · "
              "Nommage des variables · Plan d'adressage · Chaîne d'outils · Listes de valeurs.", 0),
             ("Cellules grises", "Identifiants calculés par OGIAS : ne pas les modifier. Une ligne nouvelle laisse "
              "l'identifiant vide.", 0),
             ("Supprimer", "Pour retirer une ligne, écrivez « Oui » dans la colonne Supprimer. Ne supprimez pas la "
              "ligne : une ligne de segment absente bloque l'import.", 0),
             ("Listes déroulantes", "Partie, Segment, Caractères, Origine, Séparateur, Casse, Supervision, IHM, Liste : "
              "choisissez une valeur proposée.", 0),
             ("Format du repère", "Segments du repère de l'ouvrage puis de la suite d'un équipement, dans l'ordre de la "
              "colonne Ordre. Longueur exacte de chaque segment ; repère de 32 caractères au plus.", 0),
             ("Nommage des variables", f"Champs permis dans un gabarit : {jetons}. Le séparateur s'ajoute de lui-même "
              "entre deux éléments. Nom de 8 à 32 caractères ; libellé de 10 à 60.", 0),
             ("Listes de valeurs", "Communes à tous les standards (lieux, types d'ouvrage, sites…). Une valeur absente "
              "du classeur est conservée ; un code ne se renomme pas (supprimez puis ajoutez).", 0)]
    c = p["charte"]
    segments: list[list] = []
    for partie in ("ouvrage", "equipement"):
        for i, (s, ident) in enumerate(zip(c[partie], ids_segments(c[partie], partie)), 1):
            t = s["type"]
            origine = ORIGINES.get(s.get("source", "")) if s.get("source") else (
                "" if t in ("texte",) else AUTOMATIQUE if t in ("equipement", "code_equipement", "numero_equipement",
                                                                "famille_equipement") else
                ORIGINES["liste"] if t in ("lieu", "type_ouvrage") else ORIGINES["saisie"])
            segments.append([ident, str(i if partie == "ouvrage" else 100 + i), PARTIES[partie],
                             charte.CATALOGUE[t]["libelle"], _valeur_entier(s.get("longueur")),
                             CARACTERES.get(s.get("caracteres", ""), ""), origine, s.get("valeur", ""), ""])
    fam = next((s for s in c["equipement"] if s["type"] == "famille_equipement"), None)
    familles = [[v["code"], v.get("libelle", ""), " ; ".join(v.get("types", [])), ""] for v in (fam or {}).get("valeurs", [])]
    nm = p["nommage"]
    prefixes = [[NATURE_PREFIXE[k], code, (nm.get("prefixes", {}).get(k) or {}).get(code, "")]
                for k, codes in (("familles", nommage.FAMILLES_PREFIXABLES), ("points", nommage.POINTS)) for code in codes]
    ad = p["adressage"]
    o = p["outils"]
    feuilles = [
        (O_LISEZ, _feuille_texte(lisez)),
        (O_STANDARD, _feuille([
            (R_NOM, p["nom"], "3 à 60 caractères. Un autre nom crée un NOUVEAU standard (l'actuel ne change pas).", True, None),
            (R_DESCRIPTION, p["description"], "400 caractères au plus.", True, None),
            (R_MOTIF, "", "Obligatoire pour une nouvelle version (5 caractères au moins), ex. « Plages TS élargies ».",
             True, None),
            ("Référentiel métier", p["referentiel"], "Lecture seule : il se gère dans l'écran Référentiel.", False, None),
            *((R_NOMS[f], p["noms"][f], "Nom de la brique. Si son contenu change, une nouvelle brique est créée sous "
               "ce nom (ou, nom inchangé, sous « <standard> v<version> »).", True, None) for f in FAMILLES)],
            None, [], refs)),
        (O_CHARTE, _feuille([
            (R_SEP, SEP_REPERE.get(c.get("separateur", ""), ""), "aucun, « _ », « - » ou « . » (les deux derniers sont "
             "interdits dans les noms de variables).", True, "Séparateur du repère"),
            (R_LMAX, str(c.get("longueur_max_repere", 32)), "8 à 32 caractères.", True, None)],
            C_SEGMENTS, segments, refs)),
        (O_FAMILLES, _feuille([], C_FAMILLES, familles, refs)),
        (O_NOMMAGE, _feuille([
            *((R_GABARITS[k], nm["modeles"][k], "Jetons entre accolades et texte fixe (lettres, chiffres).", True, None)
              for k in ("echange", "es", "interne")),
            (R_SEP, SEP_NOMMAGE.get(nm.get("separateur", "_"), "_"), "« _ » ou aucun.", True, "Séparateur des noms"),
            (R_CASSE, nommage.CASSES.get(nm.get("casse", "conserver"), ""), "conservée, majuscules ou minuscules.",
             True, "Casse"),
            (R_LNOM, str(nm.get("longueur_nom", 32)), "8 à 32 caractères (plafond commun).", True, None),
            (R_LLIB, str(nm.get("longueur_libelle", 40)), "10 à 60 caractères (plafond commun).", True, None)],
            C_PREFIXES, prefixes, refs)),
        (O_ADRESSAGE, _feuille([(R_DECALAGE, str(ad["decalage_modbus"]), "Nombre entier (0 par défaut).", True, None)],
                               C_PLAGES, [[f, str(ad["plages"][f][0]), str(ad["plages"][f][1])] for f in ORDRE_ZONES],
                               refs)),
        (O_OUTILS, _feuille([(R_SUPERVISION, o["supervision"], "Liste des supervisions (Gérer les listes).", True,
                              "Supervision"),
                             (R_IHM, o["ihm"], "Liste des IHM (Gérer les listes).", True, "IHM"),
                             ("Automate", "choisi pour chaque ouvrage", "Il dépend du site.", False, None)],
                            None, [], refs)),
        (O_LISTES, _feuille([], C_LISTES, [[x["id"], libelle_groupe(x["groupe"]), x["code"], x["libelle"],
                                            x["regroupement"], ""] for x in p["listes"]], refs)),
        (O_VALEURS, xml_valeurs)]
    _ecrire_paquet(chemin, feuilles)
    return emp


def _feuille_texte(lignes):
    from .referentiel_excel import _feuille_texte as f
    return f(lignes)


# ============================================================================ lecture
def _sections(lignes: list[list[str]], premier_titre: str | None) -> tuple[dict, int, list, list]:
    """(réglages {titre: (ligne, valeur)}, ligne d'en-tête du tableau, en-têtes, [(ligne, valeurs)])."""
    reglages: dict[str, tuple[int, str]] = {}
    i = 0
    if lignes and str((lignes[0] or [""])[0]).strip() == "Réglage":
        i = 1
        while i < len(lignes) and any(str(x).strip() for x in lignes[i]):
            ligne = lignes[i]
            titre = str(ligne[0]).strip() if ligne else ""
            if titre:
                reglages[titre] = (i + 1, str(ligne[1]).strip() if len(ligne) > 1 else "")
            i += 1
    if premier_titre is None:
        return reglages, 0, [], []
    while i < len(lignes) and str((lignes[i] or [""])[0]).strip() != premier_titre:
        i += 1
    if i >= len(lignes):
        return reglages, 0, [], []
    entetes = [str(x).strip() for x in lignes[i]]
    donnees = [(r + 1, lignes[r]) for r in range(i + 1, len(lignes)) if any(str(x).strip() for x in lignes[r])]
    return reglages, i + 1, entetes, donnees


def _tableau(lect: Lecture, onglets: dict, nom: str, colonnes: list[tuple], reglages_attendus=()):
    if nom not in onglets:
        lect.err(nom, 0, "onglet absent du classeur. Exportez de nouveau le standard depuis OGIAS.")
        return {}, None
    reglages, entete, titres, donnees = _sections(onglets[nom], colonnes[0][0] if colonnes else None)
    for t in reglages_attendus:
        if t not in reglages:
            lect.err(nom, 0, f"réglage « {t} » absent.")
    if not colonnes:
        return reglages, []
    if not entete:
        lect.err(nom, 0, f"tableau absent (en-tête « {colonnes[0][0]} » introuvable).")
        return reglages, None
    index = {}
    for c in colonnes:
        if c[0] not in titres:
            lect.err(nom, entete, f"colonne « {c[0]} » absente.")
        else:
            index[c[0]] = titres.index(c[0])
    sortie = [(r, {t: (str(ligne[j]).strip() if j < len(ligne) else "") for t, j in index.items()})
              for r, ligne in donnees]
    return reglages, sortie


def _oui(v: str) -> bool:
    return str(v or "").strip().lower() in ("oui", "o", "x", "1", "vrai", "true")


def _inverse(table: dict, valeur: str):
    v = str(valeur or "").strip()
    for k, lib in table.items():
        if v.casefold() == str(lib).casefold() or (v and v == k):
            return k
    return None


def _entier_lu(v: str):
    v = str(v or "").strip().replace(",", ".")
    try:
        f = float(v)
    except ValueError:
        return v
    return int(f) if f == int(f) else v


def lire(chemin: str) -> tuple[dict, Lecture, dict]:
    """Relit un classeur exporté puis modifié : (proposition, Lecture, méta). Rien n'est appliqué ni écrit."""
    from .catalogue_excel import lire_xlsx
    try:
        onglets = lire_xlsx(chemin)
    except (zipfile.BadZipFile, KeyError, OSError, ValueError) as exc:
        raise StandardInvalide(f"Classeur illisible : {exc}") from exc
    meta = {str(l[0]).strip(): str(l[1]).strip() for l in onglets.get(O_LISEZ, []) if len(l) >= 2 and l[0]}
    if meta.get("Format") != FORMAT:
        raise StandardInvalide("Ce classeur n'est pas l'export d'un standard d'ingénierie OGIAS (onglet Lisez-moi, "
                               f"Format « {FORMAT} » attendu). Exportez d'abord le standard depuis OGIAS.")
    lect = Lecture()
    p: dict[str, Any] = {"ident": meta.get("Identifiant du standard", ""), "noms": {}, "_lignes": {}}
    # --- Standard
    reg, _ = _tableau(lect, onglets, O_STANDARD, [], (R_NOM, R_DESCRIPTION, *R_NOMS.values()))
    p["nom"] = reg.get(R_NOM, (0, ""))[1]
    p["description"] = reg.get(R_DESCRIPTION, (0, ""))[1]
    p["motif"] = reg.get(R_MOTIF, (0, ""))[1]
    for f in FAMILLES:
        p["noms"][f] = reg.get(R_NOMS[f], (0, ""))[1]
    # --- Format du repère
    reg, lignes = _tableau(lect, onglets, O_CHARTE, C_SEGMENTS, (R_SEP, R_LMAX))
    sep = _inverse(SEP_REPERE, reg.get(R_SEP, (0, ""))[1])
    if sep is None:
        lect.err(O_CHARTE, reg.get(R_SEP, (0, ""))[0], "Séparateur : aucun, « _ », « - » ou « . ».")
        sep = ""
    segments: dict[str, list] = {"ouvrage": [], "equipement": []}
    par_libelle = {v["libelle"].casefold(): k for k, v in charte.CATALOGUE.items()}
    supprimes: list[str] = []
    for r, v in lignes or []:
        if _oui(v.get("Supprimer", "")):
            if v.get("ID segment"):
                supprimes.append(v["ID segment"])
            continue
        partie = _inverse(PARTIES, v.get("Partie", ""))
        t = par_libelle.get(v.get("Segment", "").casefold())
        if partie is None:
            lect.err(O_CHARTE, r, "Partie : Ouvrage ou Équipement.")
            continue
        if t is None:
            lect.err(O_CHARTE, r, f"Segment « {v.get('Segment', '')} » inconnu : choisissez-le dans la liste.")
            continue
        s: dict[str, Any] = {"type": t}
        if v.get("Longueur"):
            s["longueur"] = _entier_lu(v["Longueur"])
        if v.get("Caractères"):
            car = _inverse(CARACTERES, v["Caractères"])
            if car is None:
                lect.err(O_CHARTE, r, "Caractères : lettres, chiffres, ou lettres ou chiffres.")
            else:
                s["caracteres"] = car
        origine = v.get("Origine de la valeur", "")
        if origine and origine.casefold() != AUTOMATIQUE.casefold():
            src = _inverse(ORIGINES, origine)
            if src is None:
                lect.err(O_CHARTE, r, "Origine de la valeur : Liste de codes, Saisie libre ou Automatique.")
            elif t in charte.SEGMENTS_LIBRES:
                s["source"] = src
        if t == "texte":
            s["valeur"] = v.get("Texte fixe", "")
        try:
            o = float(str(v.get("Ordre") or r).replace(",", "."))
        except ValueError:
            lect.err(O_CHARTE, r, f"Ordre « {v.get('Ordre')} » : nombre attendu.")
            o = float(r)
        segments[partie].append((o, r, v.get("ID segment", ""), s))
    p["_lignes"]["segments"] = []
    for partie in ("ouvrage", "equipement"):
        ordonnes = sorted(segments[partie], key=lambda x: (x[0], x[1]))
        ids = ids_segments([x[3] for x in ordonnes], partie)
        for (_, r, lu, s), calcule in zip(ordonnes, ids):
            attendu = lu == f"{partie}.{s['type']}" or (s["type"] == "texte" and lu.startswith(f"{partie}.texte."))
            if lu and not attendu:
                lect.err(O_CHARTE, r, f"l'identifiant {lu} ne correspond plus à la partie ou au segment ({calcule}). "
                                      "Pour changer de segment : marquez l'ancienne ligne « Supprimer » et ajoutez une "
                                      "ligne sans identifiant.")
            p["_lignes"]["segments"].append((r, lu, calcule))
        segments[partie] = ordonnes
    p["charte"] = {"ouvrage": [x[3] for x in segments["ouvrage"]], "equipement": [x[3] for x in segments["equipement"]],
                   "separateur": sep, "longueur_max_repere": _entier_lu(reg.get(R_LMAX, (0, "32"))[1] or "32")}
    p["_supprimes_segments"] = supprimes
    # --- Familles d'équipement
    _, lignes = _tableau(lect, onglets, O_FAMILLES, C_FAMILLES)
    valeurs = []
    for r, v in lignes or []:
        if _oui(v.get("Supprimer", "")):
            continue
        if not v.get("Code famille"):
            lect.err(O_FAMILLES, r, "Code famille vide.")
            continue
        valeurs.append({"code": v["Code famille"].upper(), "libelle": v.get("Libellé", ""),
                        "types": [x.strip().upper() for x in re.split(r"[;, ]+", v.get(C_FAMILLES[2][0], "")) if x.strip()],
                        "_r": r})
    p["_familles"] = valeurs
    for s in p["charte"]["equipement"]:
        if s["type"] == "famille_equipement":
            s["valeurs"] = [{k: x[k] for k in ("code", "libelle", "types")} for x in valeurs]
    if valeurs and not any(s["type"] == "famille_equipement" for s in p["charte"]["equipement"]):
        lect.alerte(O_FAMILLES, 0, "le format du repère n'a pas de segment « Famille / fonction d'équipement » : "
                                   "la table des familles est ignorée.")
    # --- Nommage
    reg, lignes = _tableau(lect, onglets, O_NOMMAGE, C_PREFIXES, (*R_GABARITS.values(), R_SEP, R_CASSE, R_LNOM, R_LLIB))
    sep_n = _inverse(SEP_NOMMAGE, reg.get(R_SEP, (0, "_"))[1])
    casse = _inverse(nommage.CASSES, reg.get(R_CASSE, (0, ""))[1])
    if casse is None:
        lect.err(O_NOMMAGE, reg.get(R_CASSE, (0, ""))[0], "Casse : conservée, majuscules ou minuscules.")
    prefixes: dict[str, dict] = {"familles": {}, "points": {}}
    vus = set()
    nature_de = {v: k for k, v in NATURE_PREFIXE.items()}
    for r, v in lignes or []:
        k, code, val = nature_de.get(v.get("Nature", "")), v.get("Code", "").upper(), v.get(C_PREFIXES[2][0], "")
        permis = nommage.FAMILLES_PREFIXABLES if k == "familles" else nommage.POINTS
        if k is None or code not in permis:
            lect.err(O_NOMMAGE, r, f"préfixe « {v.get('Nature', '')} {code} » inconnu : ne modifiez pas les colonnes "
                                   "Nature et Code.")
            continue
        vus.add((k, code))
        if val and val != code:
            if not nommage.RE_PREFIXE.fullmatch(val):
                lect.err(O_NOMMAGE, r, f"préfixe de {code} « {val} » : 1 à 8 lettres ou chiffres, commençant par une "
                                       "lettre (ni tiret, ni point, ni espace, ni accent).")
            prefixes[k][code] = val
    if lignes is not None:
        manquants = [f"{NATURE_PREFIXE[k]} {c}" for k, codes in (("familles", nommage.FAMILLES_PREFIXABLES),
                                                                   ("points", nommage.POINTS))
                     for c in codes if (k, c) not in vus]
        if manquants:
            lect.err(O_NOMMAGE, 0, f"{len(manquants)} ligne(s) de préfixe absente(s) (ex. {', '.join(manquants[:4])}). "
                                   "Laissez le préfixe vide pour garder le code ; ne supprimez pas la ligne.")
    p["nommage"] = {"modeles": {k: reg.get(R_GABARITS[k], (0, ""))[1] for k in R_GABARITS}, "prefixes": prefixes,
                    "separateur": sep_n if sep_n is not None else reg.get(R_SEP, (0, "_"))[1],
                    "casse": casse or "conserver", "longueur_nom": _entier_lu(reg.get(R_LNOM, (0, ""))[1]),
                    "longueur_libelle": _entier_lu(reg.get(R_LLIB, (0, ""))[1])}
    # --- Plan d'adressage
    reg, lignes = _tableau(lect, onglets, O_ADRESSAGE, C_PLAGES, (R_DECALAGE,))
    plages = {}
    for r, v in lignes or []:
        f = v.get("Famille", "").upper()
        if f not in ORDRE_ZONES:
            lect.err(O_ADRESSAGE, r, f"famille « {f} » inconnue : ne modifiez pas la colonne Famille.")
            continue
        try:
            plages[f] = [int(_entier_lu(v.get(C_PLAGES[1][0], ""))), int(_entier_lu(v.get(C_PLAGES[2][0], "")))]
        except (TypeError, ValueError):
            lect.err(O_ADRESSAGE, r, f"plage {f} : premier et dernier mot en nombres entiers.")
            plages[f] = [0, 0]
    if lignes is not None:
        for f in ORDRE_ZONES:
            if f not in plages:
                lect.err(O_ADRESSAGE, 0, f"ligne de la famille {f} absente.")
    p["adressage"] = {"plages": plages, "decalage_modbus": _entier_lu(reg.get(R_DECALAGE, (0, "0"))[1] or "0")}
    # --- Chaîne d'outils
    reg, _ = _tableau(lect, onglets, O_OUTILS, [], (R_SUPERVISION, R_IHM))
    p["outils"] = {"supervision": reg.get(R_SUPERVISION, (0, ""))[1], "ihm": reg.get(R_IHM, (0, ""))[1]}
    # --- Listes
    _, lignes = _tableau(lect, onglets, O_LISTES, C_LISTES)
    groupe_de = {libelle_groupe(g).casefold(): g for g in GROUPES_LISTES}
    p["listes"] = []
    for r, v in lignes or []:
        g = groupe_de.get(v.get("Liste", "").casefold())
        if g is None:
            lect.err(O_LISTES, r, f"liste « {v.get('Liste', '')} » inconnue : choisissez-la dans la liste déroulante.")
            continue
        p["listes"].append({"id": v.get("ID valeur", ""), "groupe": g, "code": v.get("Code", ""),
                            "libelle": v.get("Libellé", ""), "regroupement": v.get(C_LISTES[4][0], ""),
                            "supprimer": _oui(v.get("Supprimer", "")), "_r": r})
    return p, lect, meta


# ============================================================================ contrôle, différences
def _normaliser_brique(fam: str, brute: dict, actuelle: dict, outils_listes: dict) -> dict:
    """Contenu contrôlé d'une brique (RegleMetier avec un message en français si refus)."""
    from .session import controler_decalage, controler_plages
    if fam == "charte":
        return cle_brique(fam, charte.controler(brute))
    if fam == "nommage":
        return cle_brique(fam, nommage.controler(brute))
    if fam == "adressage":
        lues = controler_plages(brute.get("plages"))
        return {"plages": {f: list(lues[f]) for f in ORDRE_ZONES},
                "decalage_modbus": controler_decalage(brute.get("decalage_modbus", 0) or 0)}
    sortie = {}
    for champ, nom, liste in (("supervision", "Supervision", "supervisions"), ("ihm", "IHM", "ihms")):
        v = " ".join(str(brute.get(champ) or "").split())[:60]
        if v and v != actuelle.get(champ) and outils_listes.get(liste) is not None and v not in outils_listes[liste]:
            raise _regle(f"{nom} « {v} » absente des listes : ajoutez-la d'abord par « Gérer les listes ».")
        sortie[champ] = v
    return sortie


def _comparer(sortie: list, objet: str, avant: dict, apres: dict, consequence: str = "") -> None:
    for k in sorted(set(avant) | set(apres)):
        a, b = avant.get(k), apres.get(k)
        if a != b:
            sortie.append({"objet": objet, "id": k, "action": "ajout" if a is None else "suppression" if b is None
                           else "modification", "champs": {} if a is None or b is None else {"valeur": [a, b]},
                           "consequence": consequence})


def _aplatir_charte(c: dict) -> tuple[dict, dict]:
    reglages = {"séparateur": SEP_REPERE.get(c.get("separateur", ""), c.get("separateur", "")),
                "longueur maximale": c.get("longueur_max_repere", 32)}
    segments = {}
    for partie in ("ouvrage", "equipement"):
        for i, (s, ident) in enumerate(zip(c[partie], ids_segments(c[partie], partie)), 1):
            d = {k: v for k, v in s.items() if k not in ("type", "valeurs")}
            d["rang"] = i
            if s.get("valeurs") is not None:
                d["familles"] = " · ".join(f"{v['code']}={','.join(v.get('types', []))}" for v in s["valeurs"])
            segments[ident] = d
    return reglages, segments


def _differences(actuel: dict, propose: dict, normalises: dict, listes_ch: dict, n_ouvrages: int) -> list[dict]:
    d: list[dict] = []
    csq = (f"{n_ouvrages} ouvrage(s) créé(s) selon ce standard : ils gardent leur copie, rien ne change pour eux."
           if n_ouvrages else "")
    _comparer(d, "standard", {"description": actuel["description"]}, {"description": propose["description"]})
    if "charte" in normalises:
        ra, sa = _aplatir_charte(actuel["charte"])
        rb, sb = _aplatir_charte(normalises["charte"])
        _comparer(d, "format du repère", ra, rb, csq)
        for k in sorted(set(sa) | set(sb), key=lambda x: (x not in sa, x)):
            a, b = sa.get(k), sb.get(k)
            if a is None:
                d.append({"objet": "segment du repère", "id": k, "action": "ajout", "champs": {}, "consequence": csq})
            elif b is None:
                d.append({"objet": "segment du repère", "id": k, "action": "suppression", "champs": {},
                          "consequence": csq})
            else:
                ch = {c: [a.get(c), b.get(c)] for c in sorted(set(a) | set(b)) if a.get(c) != b.get(c)}
                if ch:
                    d.append({"objet": "segment du repère", "id": k,
                              "action": "ordre" if set(ch) == {"rang"} else "modification", "champs": ch,
                              "consequence": csq})
    if "nommage" in normalises:
        a, b = actuel["nommage"], normalises["nommage"]
        plat = lambda x: {**{f"gabarit {k}": v for k, v in x["modeles"].items()},
                          "séparateur": SEP_NOMMAGE.get(x["separateur"], x["separateur"]),
                          "casse": nommage.CASSES.get(x["casse"], x["casse"]),
                          "longueur d'un nom": x["longueur_nom"], "longueur d'un libellé": x["longueur_libelle"]}
        _comparer(d, "nommage des variables", plat(a), plat(b), csq)
        pref = lambda x: {f"{NATURE_PREFIXE[k]} {c}": v for k in ("familles", "points")
                          for c, v in (x["prefixes"].get(k) or {}).items()}
        _comparer(d, "préfixe", pref(a), pref(b), csq)
    if "adressage" in normalises:
        a, b = actuel["adressage"], normalises["adressage"]
        _comparer(d, "plan d'adressage", {f"plage {f}": f"%MW{x[0]} à %MW{x[1]}" for f, x in a["plages"].items()}
                  | {"décalage Modbus": a["decalage_modbus"]},
                  {f"plage {f}": f"%MW{x[0]} à %MW{x[1]}" for f, x in b["plages"].items()}
                  | {"décalage Modbus": b["decalage_modbus"]}, csq)
    if "outils" in normalises:
        _comparer(d, "chaîne d'outils", actuel["outils"], normalises["outils"], csq)
    for x in listes_ch.get("ajouts", []):
        d.append({"objet": "valeur de liste", "id": f"{libelle_groupe(x['groupe'])} {x['code']}", "action": "ajout",
                  "champs": {"libellé": [None, x["libelle"]]},
                  "consequence": "Liste commune à tous les standards."})
    for x in listes_ch.get("modifications", []):
        d.append({"objet": "valeur de liste", "id": f"{libelle_groupe(x['groupe'])} {x['code']}",
                  "action": "modification", "champs": x["champs"],
                  "consequence": "Les ouvrages qui l'emploient gardent leur valeur."})
    for x in listes_ch.get("suppressions", []):
        d.append({"objet": "valeur de liste", "id": f"{libelle_groupe(x['groupe'])} {x['code']}",
                  "action": "suppression", "champs": {},
                  "consequence": "Plus proposée ; les ouvrages qui l'emploient la gardent."})
    return d


def _controler_listes(lect: Lecture, lignes: list[dict] | None, actuelles: list[dict]) -> dict:
    """Changements des listes (ajouts, modifications, suppressions explicites), contrôlés avec les règles des listes."""
    from . import standards
    sortie: dict[str, list] = {"ajouts": [], "modifications": [], "suppressions": []}
    if lignes is None:
        return sortie
    par_id = {x["id"]: x for x in actuelles}
    vus: dict[str, int] = {}
    libelles: dict[tuple, int] = {}
    for x in lignes:
        r = x.get("_r", 0)
        g = x["groupe"]
        code = str(x.get("code") or "").strip()
        code = code.upper()
        ident = f"{g}:{code}"
        lu = str(x.get("id") or "")
        if lu and lu not in par_id:
            lect.err(O_LISTES, r, f"identifiant {lu} inconnu : laissez l'identifiant vide pour une valeur nouvelle.")
            continue
        if lu and lu != ident:
            lect.err(O_LISTES, r, f"le code de {lu} a changé ({code}) : un code ne se renomme pas. Marquez l'ancienne "
                                  "ligne « Supprimer » et ajoutez une ligne sans identifiant.")
            continue
        if ident in vus:
            lect.err(O_LISTES, r, f"{libelle_groupe(g)} {code} déjà présent ligne {vus[ident]}.")
            continue
        vus[ident] = r
        actuel = par_id.get(ident)
        if x.get("supprimer"):
            if actuel:
                sortie["suppressions"].append({"groupe": g, "code": code, "ancien": actuel["code"]})
            continue
        if not charte.conforme(charte.CODE_LISTE, code):
            lect.err(O_LISTES, r, f"code « {code} » : 1 à 8 lettres majuscules ou chiffres.")
            continue
        libelle = " ".join(str(x.get("libelle") or "").split())
        if not 1 <= len(libelle) <= 100:
            lect.err(O_LISTES, r, "libellé de 1 à 100 caractères.")
            continue
        regroupement = " ".join(str(x.get("regroupement") or "").split()).upper() if g == "lieux" else ""
        if len(regroupement) > 40 or any(c in regroupement for c in ",;"):
            lect.err(O_LISTES, r, "regroupement : 40 caractères au plus, sans virgule ni point-virgule.")
            continue
        if g in ("lieux", "types_ouvrage"):
            cle = (g, libelle.casefold())
            if cle in libelles:
                lect.err(O_LISTES, r, f"libellé « {libelle} » déjà employé ligne {libelles[cle]} dans cette liste.")
            libelles[cle] = r
        if actuel is None:
            segment = {"lieux": "lieu", "types_ouvrage": "type_ouvrage"}.get(g, g[8:])
            refus = standards.refus_valeur_liste(segment, code)
            if refus:
                lect.err(O_LISTES, r, refus)
                continue
            sortie["ajouts"].append({"groupe": g, "code": code, "libelle": libelle, "regroupement": regroupement})
            continue
        champs = {}
        if libelle != actuel["libelle"]:
            champs["libellé"] = [actuel["libelle"], libelle]
        if g == "lieux" and (regroupement or "AUTRE") != (actuel["regroupement"] or "AUTRE"):
            champs["regroupement"] = [actuel["regroupement"], regroupement]
        if champs:
            sortie["modifications"].append({"groupe": g, "code": code, "ancien": actuel["code"], "libelle": libelle,
                                             "regroupement": regroupement, "champs": champs})
    absents = [x["id"] for x in actuelles if x["id"] not in vus]
    if absents:
        lect.alerte(O_LISTES, 0, f"{len(absents)} valeur(s) absente(s) du classeur, conservée(s) telles quelles "
                                 f"(ex. {', '.join(absents[:3])}) : une suppression se demande avec « Supprimer » = Oui.")
    return sortie


def _controler_segments(lect: Lecture, p: dict, actuel: dict) -> None:
    """Lignes de segments : identifiants, segments retirés sans « Supprimer », chaque segment avec son numéro de ligne."""
    from .session import RegleMetier
    lignes = (p.get("_lignes") or {}).get("segments")
    if lignes is None:
        return
    ids_actuels = [*ids_segments(actuel["charte"]["ouvrage"], "ouvrage"),
                   *ids_segments(actuel["charte"]["equipement"], "equipement")]
    lus = {lu for _, lu, _ in lignes if lu} | set(p.get("_supprimes_segments") or [])
    for _r, lu, _calcule in lignes:
        if lu and lu not in ids_actuels:
            lect.err(O_CHARTE, _r, f"identifiant {lu} inconnu : laissez l'identifiant vide pour un segment nouveau.")
    manquants = [i for i in ids_actuels if i not in lus]
    if manquants:
        lect.err(O_CHARTE, 0, f"{len(manquants)} segment(s) absent(s) du classeur (ex. {', '.join(manquants[:4])}). "
                              "Pour retirer un segment, gardez la ligne et écrivez « Oui » dans la colonne Supprimer.")
    rangs = {calcule: r for r, _, calcule in lignes}
    permis = {"ouvrage": charte.SEGMENTS_OUVRAGE, "equipement": charte.SEGMENTS_EQUIPEMENT}
    for partie in ("ouvrage", "equipement"):
        for s, ident in zip(p["charte"][partie], ids_segments(p["charte"][partie], partie)):
            try:
                charte._segment(s, permis[partie], partie)
            except RegleMetier as exc:
                lect.err(O_FAMILLES if s.get("type") == "famille_equipement" and "amille" in str(exc) else O_CHARTE,
                         rangs.get(ident, 0), str(exc))


def analyser(p: dict, standard: dict | None, valeurs_listes: dict | None, bibliotheque: dict, *,
             outils_listes: dict | None = None, lect: Lecture | None = None, n_ouvrages: int = 0,
             meta: dict | None = None) -> dict:
    """Contrôle complet d'une proposition (classeur relu ou éditeur d'OGIAS) et différences avec le standard en
    service. Rien n'est écrit. `standard` None : standard inconnu de ce poste, proposé comme nouveau standard."""
    from . import standards
    from .session import RegleMetier
    lect = lect or Lecture()
    base = standard or standards.standard_initial()
    actuel = proposition_de(base, valeurs_listes)
    nouveau = standard is None
    outils_listes = outils_listes or {}
    for cle in ("charte", "nommage", "adressage", "outils"):
        if not isinstance(p.get(cle), dict):
            raise _regle(f"Proposition incomplète : brique « {NOM_BRIQUE[cle]} » absente.")
    if lect is not None and p.get("_lignes") is not None:
        _controler_segments(lect, p, actuel)
    normalises: dict[str, dict] = {}
    for fam in FAMILLES:
        try:
            normalises[fam] = _normaliser_brique(fam, p[fam], actuel[fam], outils_listes)
        except RegleMetier as exc:
            msg = str(exc)
            if not any(m.endswith(msg) for m in lect.erreurs):
                lect.err(ONGLET_BRIQUE[fam], 0, msg)
    erreurs_avant = len(lect.erreurs)
    nom = " ".join(str(p.get("nom") or "").split())
    if not 3 <= len(nom) <= 60:
        lect.err(O_STANDARD, 0, "Nom du standard : 3 à 60 caractères.")
    description = " ".join(str(p.get("description") or "").split())
    if len(description) > 400:
        lect.err(O_STANDARD, 0, "Description : 400 caractères au plus.")
    p = {**p, "nom": nom, "description": description}
    # Briques à créer (contenu changé) ou à reprendre (contenu identique à une brique de la bibliothèque)
    briques: dict[str, dict] = {}
    noms_pris = {f: {str(b.get("nom", "")).casefold(): b for b in bibliotheque.get(f, [])} for f in FAMILLES}
    for fam in FAMILLES:
        if fam not in normalises:
            continue
        change = normalises[fam] != actuel[fam]
        b_actuelle = _brique(base, fam)
        nom_b = " ".join(str((p.get("noms") or {}).get(fam) or "").split())
        if not change:
            if nom_b and nom_b != b_actuelle.get("nom", ""):
                lect.alerte(ONGLET_BRIQUE[fam], 0, f"nom changé (« {nom_b} ») sans changement de contenu : ignoré, une "
                                                   "brique ne se renomme pas.")
            briques[fam] = {"change": False, "ident": b_actuelle.get("ident", "")}
            continue
        reprise = next((b for b in bibliotheque.get(fam, []) if cle_brique(fam, b) == normalises[fam]), None)
        if reprise is not None:
            briques[fam] = {"change": True, "ident": reprise["ident"], "nom": reprise.get("nom", ""), "creer": False}
            continue
        if not nom_b or nom_b == b_actuelle.get("nom", ""):
            racine = f"{nom} v{int(base.get('version', 1)) + (0 if nouveau else 1)}"[:60]
            nom_b, n = racine, 2
            while nom_b.casefold() in noms_pris[fam]:
                nom_b, n = f"{racine[:55]} ({n})", n + 1
        elif not 3 <= len(nom_b) <= 60:
            lect.err(ONGLET_BRIQUE[fam] if fam != "charte" else O_STANDARD, 0,
                     f"Nom du {NOM_BRIQUE[fam]} : 3 à 60 caractères.")
        elif nom_b.casefold() in noms_pris[fam]:
            lect.err(O_STANDARD, 0, f"Nom du {NOM_BRIQUE[fam]} « {nom_b} » déjà pris dans la bibliothèque par une brique "
                                    "au contenu différent : choisissez un autre nom.")
        briques[fam] = {"change": True, "nom": nom_b, "creer": True, "contenu": normalises[fam],
                        "auto": not " ".join(str((p.get("noms") or {}).get(fam) or "").split())
                        or " ".join(str((p.get("noms") or {}).get(fam) or "").split()) == b_actuelle.get("nom", "")}
    if len(lect.erreurs) == erreurs_avant and len(normalises) == len(FAMILLES):
        probleme = nommage.verifier_avec_charte(normalises["nommage"], normalises["charte"])
        if probleme:
            lect.err(O_NOMMAGE, 0, probleme)
    listes_ch = _controler_listes(lect, p.get("listes"), lignes_listes(valeurs_listes))
    if meta and meta.get("Empreinte") and standard is not None and \
            meta["Empreinte"] != empreinte_standard(standard, valeurs_listes):
        version = meta.get("Version exportée", "")
        lect.alertes.insert(0, f"Le standard ou les listes ont changé depuis cet export (version exportée v{version}, "
                               f"version en service v{standard.get('version')}) : vérifiez que vous n'annulez pas une "
                               "modification faite entre-temps.")
    if not nouveau and nom and nom != base.get("nom"):
        lect.alerte(O_STANDARD, 0, f"Nom changé (« {nom} ») : un standard ne se renomme pas. Choisissez « Créer un "
                                   "nouveau standard » pour l'enregistrer sous ce nom.")
    differences = [] if lect.erreurs else _differences(actuel, p, {f: normalises[f] for f in normalises
                                                                    if briques.get(f, {}).get("change")}, listes_ch,
                                                       n_ouvrages)
    change_standard = any(b.get("change") for b in briques.values()) or description != actuel["description"]
    change_listes = any(listes_ch.values())
    resultat = {
        "erreurs": lect.erreurs, "alertes": lect.alertes, "differences": differences,
        "integrable": not lect.erreurs and (change_standard or change_listes or nouveau),
        "nouveau": nouveau, "standard": None if nouveau else {k: base.get(k) for k in ("ident", "nom", "version")},
        "nom": nom, "description": description, "motif": " ".join(str(p.get("motif") or "").split()),
        "change_standard": change_standard, "change_listes": change_listes,
        "briques": {f: {k: v for k, v in b.items() if k != "contenu"} for f, b in briques.items()},
        "exemple": not nouveau and base.get("ident") == standards.IDENT_INITIAL,
    }
    resultat["empreinte"] = empreinte({"p": {k: v for k, v in p.items() if not k.startswith("_") and k != "motif"},
                                       "actuel": empreinte_standard(base, valeurs_listes), "nouveau": nouveau})
    resultat["_interne"] = {"briques": briques, "listes": listes_ch}
    return resultat


# ============================================================================ application
def appliquer(analyse: dict, *, mode: str = "version", nom: str = "", motif: str = "", referentiel: str | None = None,
              appliquer_listes: Callable[[dict], None] | None = None) -> dict:
    """Applique une analyse SANS erreur, confirmée : nouvelles briques, puis nouvelle version du standard (motif) ou
    nouveau standard (`mode` « nouveau », `nom`). Tout ou rien : le fichier des standards est remis tel quel si une
    étape échoue. Renvoie {standard, version, briques_creees}."""
    from . import standards
    if analyse["erreurs"] or not analyse["integrable"]:
        raise _regle("Rien à appliquer : corrigez d'abord les erreurs (ou aucune différence).")
    interne = analyse["_interne"]
    if analyse["nouveau"]:
        mode = "nouveau"
    if mode not in ("version", "nouveau"):
        raise _regle("Choisissez une nouvelle version du standard ou un nouveau standard.")
    motif = " ".join(str(motif or analyse.get("motif") or "").split())
    if mode == "version" and analyse["change_standard"] and len(motif) < 5:
        raise _regle("Indiquez le motif de la nouvelle version (5 caractères au moins).")
    nom = " ".join(str(nom or analyse["nom"]).split())
    fichier = standards.chemin()
    sauvegarde = None
    if os.path.exists(fichier):
        with open(fichier, "rb") as f:
            sauvegarde = f.read()
    creees: list[str] = []
    try:
        choix: dict[str, str] = {}
        for fam in FAMILLES:
            b = interne["briques"][fam]
            if b.get("creer"):
                nom_b = b["nom"]
                if mode == "nouveau" and b.get("auto"):          # brique nommée d'après le NOUVEAU standard
                    pris = {x.get("nom", "").casefold() for x in standards.bibliotheque(referentiel).get(fam, [])}
                    racine, n = f"{nom} v1"[:60], 2
                    nom_b = racine
                    while nom_b.casefold() in pris:
                        nom_b, n = f"{racine[:55]} ({n})", n + 1
                brique, _ = standards.creer_brique(fam, nom_b, b["contenu"], referentiel)
                choix[fam] = brique["ident"]
                creees.append(f"{NOM_BRIQUE[fam]} « {brique['nom']} »")
            else:
                choix[fam] = b["ident"]
        s = None
        if mode == "nouveau":
            base = standards.trouver(analyse["standard"]["ident"]) if analyse.get("standard") else None
            choix["referentiel"] = standards.referentiel_du_standard(base) if base else (referentiel or "")
            s = standards.creer_standard(nom, analyse["description"], choix)
        elif analyse["change_standard"]:
            s = standards.reviser_standard(analyse["standard"]["ident"], choix, analyse["description"], motif)
        if analyse["change_listes"]:
            if appliquer_listes is None:
                raise _regle("Listes de valeurs : application impossible ici.")
            appliquer_listes(interne["listes"])
    except Exception:
        if sauvegarde is None:
            if os.path.exists(fichier):
                os.unlink(fichier)
        else:
            with open(fichier + ".restauration", "wb") as f:
                f.write(sauvegarde)
            os.replace(fichier + ".restauration", fichier)
        raise
    s = s or standards.trouver(analyse["standard"]["ident"])
    if s is None:
        raise _regle("Standard introuvable après l'enregistrement.")
    return {"standard": s["ident"], "nom": s["nom"], "version": s["version"], "briques_creees": creees}


def resume(analyse: dict) -> dict:
    """Résultat d'analyse transmissible à l'interface (sans la partie interne)."""
    return {k: v for k, v in analyse.items() if not k.startswith("_")}


def proposition_json(d: Any) -> dict:
    """Proposition envoyée par l'éditeur d'OGIAS : mêmes clés que celle d'un classeur, contrôlées ensuite."""
    if not isinstance(d, dict):
        raise _regle("Proposition de standard attendue.")
    p = json.loads(json.dumps(d))                     # copie indépendante, types JSON seulement
    p.setdefault("noms", {})
    if p.get("listes") is not None and not isinstance(p["listes"], list):
        raise _regle("Listes de valeurs : tableau attendu.")
    for x in p.get("listes") or []:
        if not isinstance(x, dict) or x.get("groupe") not in GROUPES_LISTES:
            raise _regle("Listes de valeurs : liste inconnue.")
    return p


__all__ = ["FORMAT", "StandardInvalide", "ReferentielInvalide", "analyser", "appliquer", "exporter", "lire",
           "proposition_de", "proposition_json", "resume", "STYLES"]
