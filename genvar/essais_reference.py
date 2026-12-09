"""Préparation FAT (lot 6 du référentiel par client, décision de l'utilisateur du 06/12/2026, § 8.9).

Cycle de vie d'un cahier de recette entrées-sorties et matériel automatismes (FAT, et SAT par le même mécanisme ;
ancien nom « cahier d'essais », renommé au lot O9 sans changer les identifiants ni les formats) :

1. GÉNÉRATION depuis une version identifiée de l'ouvrage : chaque édition d'un cahier enregistre un DOCUMENT DE
   RÉFÉRENCE figé (identifiant de génération, date, auteur, référence du référentiel : identifiant, révision,
   empreinte ; version de l'ouvrage : indice, empreinte de son contenu ; liste des essais avec leur identifiant
   stable et ce que le cahier en montre), plus le classeur édité lui-même, à l'octet. Écriture exclusive : un document
   de référence n'est jamais réécrit.
2. IDENTIFIANTS STABLES : dérivés des identifiants techniques (nature du cahier, identifiant interne de l'équipement,
   clé du signal, nature du point), indépendants de l'ordre et des libellés (repère, nom, désignation). Le registre
   des identifiants de l'ouvrage garde chaque identifiant attribué avec sa définition : un identifiant n'est jamais
   réattribué à une autre définition (suffixe « ~2 », « ~3 »… si l'identifiant dérivé est déjà pris par une autre).
3. RÉIMPORT : un cahier rendu est comparé à SON document de référence initial (identifiant de génération lu dans le
   sommaire), jamais au projet courant ni à la dernière révision du référentiel : essais modifiés, supprimés,
   manquants, ajoutés, en double ; résultat renseigné ou non ; résultats et réserves. Le retour est archivé (fichier
   rendu à l'octet et rapport), sans toucher aux résultats de l'ouvrage.
4. RAPPORT de conformité DOCUMENTAIRE et de suivi des essais. La conformité documentaire dit seulement que le fichier
   rendu correspond au document de référence : ce n'est JAMAIS une preuve de conformité fonctionnelle.

Le report des résultats dans l'ouvrage reste celui des cahiers (genvar/essais.py : aperçu, confirmation, copie de
sécurité). Stockage : `<dossier de données>/Essais/<ident_projet>/`, par l'interface `Stockage` du lot 1.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import uuid
from datetime import datetime, timezone
from typing import Any

from . import VERSION, chemins, essais
from .essais import EssaiRefuse
from .stockage import StockageLocal

FORMAT = "ogias-reference-essais"
FORMAT_IDENTIFIANTS = "ogias-identifiants-essais"
FORMAT_RETOUR = "ogias-retour-essais"
VERSION_FORMAT = 1
DOSSIER = "Essais"
COLONNE_ID = "Identifiant d'essai (ne pas modifier)"
LIBELLE_GENERATION = "Identifiant de génération"
AVERTISSEMENT = ("Conformité documentaire seulement : le cahier rendu est comparé à son document de référence initial. "
                 "Ce n'est pas une preuve de conformité fonctionnelle de l'installation.")
ETATS_DOCUMENTAIRES = {
    "inchangé": "Ligne identique au document de référence",
    "modifié": "Ligne présente, contenu descriptif modifié dans le fichier",
    "supprimé": "Ligne retirée d'une feuille rendue",
    "manquant": "Feuille de l'équipement absente du fichier rendu",
}
RE_GENERATION = re.compile(r"^[0-9a-f]{32}$")
RE_PROJET = re.compile(r"^[0-9a-f]{8,64}$")


def _canonique(v: Any) -> bytes:
    return json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _sha(octets: bytes) -> str:
    return hashlib.sha256(octets).hexdigest()


def _maintenant() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def empreinte_reference(reference: dict) -> str:
    """SHA-256 du document de référence canonique, sans son champ `empreinte`."""
    return _sha(_canonique({k: v for k, v in reference.items() if k != "empreinte"}))


def _colonnes(nature: str) -> dict[str, str]:
    """Champ du document de référence → en-tête de colonne du cahier (contenu descriptif d'un essai)."""
    c1, c2 = ("Module", "Voie") if nature == "FAT" else ("Registre Modbus", "Libellé supervision")
    return {"nom": "Nom", "designation": "Désignation", "nature": "Nature", "adresse": "Adresse",
            "complement1": c1, "complement2": c2, "verifier": "À vérifier"}


def _cles(ident_projet: str, base: str | None) -> tuple[StockageLocal, str]:
    if not RE_PROJET.match(str(ident_projet or "")):
        raise EssaiRefuse("Identifiant d'ouvrage invalide : document de référence impossible.")
    return StockageLocal(base or chemins.dossier_donnees()), f"{DOSSIER}/{ident_projet}"


# --------------------------------------------------------------------------------- identifiants stables
def identifiant_derive(nature: str, eq: str, cle: str, point: str) -> str:
    """Identifiant d'essai dérivé des identifiants techniques : `<nature>-<équipement>-<clé du signal>-<point>`.
    Ni le repère, ni le nom, ni la désignation, ni l'ordre n'y entrent."""
    return f"{nature}-{eq}-{cle}-{point}"


def _definition(nature: str, p: dict, type_eq: str) -> list:
    return [nature, p["eq"], p["cle"].split("|", 1)[1], p["nature"], type_eq]


def attribuer(registre: dict, nature: str, points: list[dict], types_eq: dict[str, str], generation: str,
              date: str) -> dict[str, str]:
    """{clé du point: identifiant d'essai}. Réutilise l'identifiant déjà attribué à la même définition (nature,
    équipement, clé, point, type d'équipement) ; sinon dérive un identifiant neuf, suffixé s'il est déjà pris par une
    autre définition. `registre` (identifiant → définition) ne fait que grandir : rien n'est retiré ni réattribué."""
    par_definition = {tuple(v["definition"]): i for i, v in registre.items()}
    sortie = {}
    for p in points:
        d = _definition(nature, p, types_eq.get(p["eq"], ""))
        ident = par_definition.get(tuple(d))
        if ident is None:
            base = identifiant_derive(nature, d[1], d[2], d[3])
            ident, k = base, 2
            while ident in registre:
                ident, k = f"{base}~{k}", k + 1
            registre[ident] = {"definition": d, "attribue_le": date, "generation": generation,
                               "repere": p["repere"], "nom": p["nom"]}
            par_definition[tuple(d)] = ident
        sortie[p["cle"]] = ident
    return sortie


def registre_identifiants(ident_projet: str, base: str | None = None) -> dict:
    st, racine = _cles(ident_projet, base)
    cle = f"{racine}/identifiants.json"
    if not st.existe(cle):
        return {}
    d = st.lire_json(cle)
    if not isinstance(d, dict) or d.get("format") != FORMAT_IDENTIFIANTS or not isinstance(d.get("identifiants"), dict):
        raise EssaiRefuse("Registre des identifiants d'essai illisible : rien n'est écrit (il n'est jamais écrasé).")
    return d["identifiants"]


# --------------------------------------------------------------------------------- version identifiée
def version_ouvrage(session) -> dict:
    """Version de l'ouvrage utilisée : indice, statut, fichier, date d'enregistrement et empreinte du contenu (même
    calcul que les packages : contenu sans date de modification ni provenance). `enregistree` est faux quand des
    modifications ne sont pas encore enregistrées : l'empreinte est alors celle du contenu en mémoire."""
    from .packages import empreinte_ouvrage
    o = session.ouvrage
    chemin = str(getattr(session, "chemin", None) or "")
    enregistree = bool(chemin) and os.path.isfile(chemin) and not getattr(session, "modifie", False)
    contenu = None
    if enregistree:
        try:
            with open(chemin, encoding="utf-8") as f:
                contenu = json.load(f)["ouvrage"]
        except (OSError, ValueError, KeyError, TypeError):
            enregistree, contenu = False, None
    if contenu is None:
        contenu = o.vers_dict()
        contenu["catalogue_snapshot"] = session.catalogue_fige()
    return {"ident_projet": o.ident_projet, "repere": o.prefixe(), "libelle": o.libelle, "indice": o.revision,
            "statut": o.statut, "fichier": os.path.basename(chemin) if chemin else "",
            "modifie_le": str(contenu.get("modifie_le") or ""), "enregistree": enregistree,
            "empreinte_contenu": empreinte_ouvrage(contenu)}


def reference_referentiel(session) -> dict:
    """Référence du référentiel de l'ouvrage (lot 2) ; révision non identifiable signalée, jamais devinée."""
    r = dict(getattr(session.ouvrage, "referentiel", None) or {})
    revision, empreinte = r.get("revision"), str(r.get("empreinte") or "")
    return {"ident": str(r.get("ident") or "atelier"), "nom": str(r.get("nom") or ("Atelier (par défaut)" if not r else "")),
            "revision": revision if isinstance(revision, int) else None, "empreinte": empreinte,
            "partielle": bool(r.get("partielle")), "identifiee": isinstance(revision, int) and bool(empreinte),
            "version_catalogue": str(getattr(session.catalogue, "version", "") or "")}


def lignes_sommaire(reference: dict) -> list[list[str]]:
    """Lignes ajoutées au sommaire du cahier : de quoi retrouver le document de référence au réimport."""
    r, v = reference["referentiel"], reference["ouvrage"]
    ref = (f"{r['nom'] or r['ident']}, révision R{r['revision']:04d} (empreinte {r['empreinte'][:12]})" if r["identifiee"]
           else f"{r['nom'] or r['ident']}, révision non identifiable")
    return [[LIBELLE_GENERATION, reference["ident"]],
            ["Référentiel", ref],
            ["Version de l'ouvrage", f"indice {v['indice']}, empreinte {v['empreinte_contenu'][:12]}"
                                     + ("" if v["enregistree"] else " (modifications non enregistrées)")],
            ["Conformité", "Ce cahier sert au suivi documentaire des essais ; sa conformité documentaire ne prouve pas "
                           "la conformité fonctionnelle."]]


# --------------------------------------------------------------------------------- génération
def generer(chemin: str, session, nature: str, *, auteur: str = "", base: str | None = None) -> dict:
    """Édite le cahier `nature` dans `chemin` et enregistre son document de référence (rendu)."""
    from .referentiel_depot import auteur_par_defaut
    if nature not in essais.NATURES:
        raise EssaiRefuse("Nature d'essai inconnue (FAT ou SAT).")
    o = session.ouvrage
    points = essais.points(session, nature)
    if not points:
        raise EssaiRefuse("Aucun point à essayer : " + ("aucune E/S câblée." if nature == "FAT" else "aucune variable de télétransmission."))
    st, racine = _cles(o.ident_projet, base)
    generation, date = uuid.uuid4().hex, _maintenant()
    types_eq = {e.ident: e.type for e in o.equipements}
    res = (o.essais or {}).get(nature, {})
    from .recette_ouvrage import grouper, materiel_site, regroupement, titre_groupe
    mode = regroupement(o, nature)                       # lot O10 : feuille par équipement (défaut) ou par carte
    groupes = grouper(points, mode)
    groupe_de = {p["cle"]: titre_groupe(k, mode) for k, lst in groupes for p in lst}
    feuille_de = essais.noms_feuilles([titre_groupe(k, mode) for k, _ in groupes],
                                      (essais.FEUILLE_SITE,) if nature == "SAT" and materiel_site(o) else ())
    try:
        verrou = st.verrou(f"{racine}/.essais.lock")
        verrou.__enter__()
    except FileExistsError:
        raise EssaiRefuse("Une autre édition de cahier est en cours pour cet ouvrage : recommencez.") from None
    try:
        registre = registre_identifiants(o.ident_projet, base)
        ids = attribuer(registre, nature, points, types_eq, generation, date)
        champs = _colonnes(nature)
        liste = []
        for p in points:
            r = res.get(p["cle"]) or {}
            refaire = essais._etat_point(p, r) == "à refaire"
            liste.append({"id": ids[p["cle"]], "cle": p["cle"], "eq": p["eq"], "repere": p["repere"],
                          "libelle_eq": p["libelle_eq"], "feuille": feuille_de[groupe_de[p["cle"]]],
                          **{k: str(p[k] or "") for k in champs},
                          "prerempli": "" if refaire else str(r.get("resultat") or "")})
        reference = {"format": FORMAT, "version_format": VERSION_FORMAT, "ident": generation, "nature": nature,
                     "titre": essais.NATURES[nature], "cree_le": date,
                     "auteur": " ".join(str(auteur or auteur_par_defaut()).split())[:80], "ogias_version": VERSION,
                     "ouvrage": version_ouvrage(session), "referentiel": reference_referentiel(session),
                     "essais": liste, "colonnes": champs}
        if mode != "equipement":
            reference["regroupement"] = mode             # lot O10 : clé absente pour le regroupement d'avant
        essais.exporter(chemin, session, nature, reference=reference)
        with open(chemin, "rb") as f:
            octets = f.read()
        reference["cahier"] = {"fichier": os.path.basename(chemin), "sha256": _sha(octets), "taille": len(octets)}
        reference["empreinte"] = empreinte_reference(reference)
        dossier = f"{racine}/references/{generation}"
        st.ecrire_octets(f"{dossier}/cahier.xlsx", octets, remplacer=False)
        st.ecrire_json(f"{dossier}/reference.json", reference, remplacer=False)
        st.ecrire_json(f"{racine}/identifiants.json", {"format": FORMAT_IDENTIFIANTS, "version": VERSION_FORMAT,
                                                       "ident_projet": o.ident_projet, "identifiants": registre})
        _tracer(st, racine, {"action": "génération", "nature": nature, "generation": generation,
                             "auteur": reference["auteur"], "essais": len(liste), "empreinte": reference["empreinte"]})
    finally:
        verrou.__exit__(None, None, None)
    return reference


def _tracer(st: StockageLocal, racine: str, entree: dict) -> None:
    """Journal des cahiers de l'ouvrage, chaîné par empreinte (détecte une entrée modifiée, pas une falsification)."""
    cle = f"{racine}/journal.json"
    journal = st.lire_json(cle) if st.existe(cle) else []
    precedent = _sha(_canonique(journal[-1])) if journal else ""
    journal.append({"numero": len(journal) + 1, "le": _maintenant(), **entree, "precedent": precedent})
    st.ecrire_json(cle, journal)


def tracer_edition(ident_projet: str, generation: str, nature: str, fmt: str, octets: bytes,
                   base: str | None = None, personnalisation: str = "") -> None:
    """Lot O9 : édition Word ou PDF du cahier rattachée à son document de référence (empreinte du fichier remis).
    Lot O10 : `personnalisation` nomme la fiche client employée (version et empreinte) ; absent : réglages du poste."""
    st, racine = _cles(ident_projet, base)
    entree = {"action": "édition " + {"docx": "Word", "pdf": "PDF"}.get(fmt, fmt), "nature": nature,
              "generation": generation, "sha256": _sha(octets), "taille": len(octets)}
    if personnalisation:
        entree["personnalisation"] = personnalisation
    _tracer(st, racine, entree)


def journal(ident_projet: str, base: str | None = None) -> dict:
    """Entrées du journal des cahiers et contrôle du chaînage."""
    st, racine = _cles(ident_projet, base)
    cle = f"{racine}/journal.json"
    entrees = st.lire_json(cle) if st.existe(cle) else []
    rupture = next((e.get("numero") for i, e in enumerate(entrees) if i and
                    e.get("precedent") != _sha(_canonique(entrees[i - 1]))), None)
    return {"entrees": entrees, "chainage_intact": rupture is None, "rupture": rupture}


# --------------------------------------------------------------------------------- lecture des références
def charger_reference(ident_projet: str, generation: str, base: str | None = None) -> dict:
    """Document de référence d'une génération de CET ouvrage, contrôlé (empreinte, classeur conservé)."""
    if not RE_GENERATION.match(str(generation or "")):
        raise EssaiRefuse("Identifiant de génération invalide.")
    st, racine = _cles(ident_projet, base)
    dossier = f"{racine}/references/{generation}"
    if not st.existe(f"{dossier}/reference.json"):
        raise EssaiRefuse("Document de référence introuvable pour cet ouvrage : ce cahier a été édité pour un autre "
                          "ouvrage ou sur un autre poste. La comparaison documentaire est impossible.")
    ref = st.lire_json(f"{dossier}/reference.json")
    if not isinstance(ref, dict) or ref.get("format") != FORMAT or ref.get("version_format") != VERSION_FORMAT:
        raise EssaiRefuse("Document de référence illisible ou d'un format inconnu.")
    if ref.get("empreinte") != empreinte_reference(ref):
        raise EssaiRefuse("Document de référence altéré (empreinte différente) : la comparaison est refusée.")
    if ref.get("ouvrage", {}).get("ident_projet") != ident_projet or ref.get("ident") != generation:
        raise EssaiRefuse("Document de référence incohérent avec cet ouvrage.")
    try:
        octets = st.lire_octets(f"{dossier}/cahier.xlsx")
    except OSError:
        raise EssaiRefuse("Classeur de référence absent : document de référence incomplet.") from None
    if _sha(octets) != ref["cahier"]["sha256"]:
        raise EssaiRefuse("Classeur de référence altéré (empreinte différente) : la comparaison est refusée.")
    return ref


def lister_references(ident_projet: str, base: str | None = None, nature: str | None = None) -> list[dict]:
    """Résumé des documents de référence de l'ouvrage, le plus récent d'abord (lecture seule)."""
    st, racine = _cles(ident_projet, base)
    sortie = []
    for g in st.lister(f"{racine}/references"):
        if not RE_GENERATION.match(g) or not st.existe(f"{racine}/references/{g}/reference.json"):
            continue
        try:
            ref = st.lire_json(f"{racine}/references/{g}/reference.json")
        except (OSError, ValueError):
            continue
        if nature and ref.get("nature") != nature:
            continue
        retours = [r for r in st.lister(f"{racine}/references/{g}/retours") if r.isdigit()]
        sortie.append({"generation": g, "nature": ref.get("nature"), "cree_le": ref.get("cree_le"),
                       "auteur": ref.get("auteur"), "essais": len(ref.get("essais") or []),
                       "referentiel": ref.get("referentiel"), "ouvrage": ref.get("ouvrage"),
                       "intacte": ref.get("empreinte") == empreinte_reference(ref), "retours": len(retours),
                       "dernier_retour": int(max(retours)) if retours else None})
    return sorted(sortie, key=lambda x: str(x["cree_le"]), reverse=True)


# --------------------------------------------------------------------------------- réimport : comparaison
def lire_generation(feuilles: dict) -> str:
    """Identifiant de génération lu dans le sommaire d'un cahier ; vide pour un cahier antérieur au lot 6."""
    for lignes in feuilles.values():
        for ligne in lignes or []:
            if len(ligne) >= 2 and str(ligne[0]).strip() == LIBELLE_GENERATION:
                return str(ligne[1]).strip().lower()
    return ""


def _egal(a: str, b: str) -> bool:
    a, b = str(a).strip(), str(b).strip()
    if a == b:
        return True
    try:
        return float(a.replace(",", ".")) == float(b.replace(",", "."))   # « 3 » relu « 3.0 » par un tableur
    except ValueError:
        return False


def comparer(reference: dict, feuilles: dict) -> dict:
    """Compare un cahier rendu (feuilles lues par `tableur.lire_classeur`) à son document de référence, et à rien
    d'autre : ni l'ouvrage courant, ni le référentiel. Aucune écriture."""
    nature, champs = reference["nature"], reference["colonnes"]
    attendus = {e["id"]: e for e in reference["essais"]}
    generation_lue = lire_generation(feuilles)
    lus: dict[str, dict] = {}
    ajoutes, doublons, erreurs, feuilles_lues = [], [], [], set()
    for nom_feuille, lignes in feuilles.items():
        if not lignes:
            continue
        entete = [str(c).strip() for c in lignes[0]]
        if COLONNE_ID not in entete and essais.CLE_COLONNE not in entete:
            continue
        feuilles_lues.add(nom_feuille)
        col = {h: i for i, h in enumerate(entete)}
        if COLONNE_ID not in col:
            erreurs.append(f"Feuille « {nom_feuille} » : colonne « {COLONNE_ID} » absente ; ses lignes sont comptées "
                           "comme ajoutées.")

        def g(ligne, h, col=col):
            return str(ligne[col[h]]).strip() if h in col and col[h] < len(ligne) and ligne[col[h]] is not None else ""
        for n, ligne in enumerate(lignes[1:], 2):
            if not any(str(c).strip() for c in ligne if c is not None):
                continue
            ident = g(ligne, COLONNE_ID)
            if ident not in attendus:
                ajoutes.append({"feuille": nom_feuille, "ligne": n, "id": ident, "nom": g(ligne, "Nom"),
                                "motif": "identifiant d'essai absent" if not ident else "identifiant inconnu du document de référence"})
                continue
            if ident in lus:
                doublons.append({"feuille": nom_feuille, "ligne": n, "id": ident, "nom": g(ligne, "Nom"),
                                 "premiere": f"{lus[ident]['feuille']}, ligne {lus[ident]['ligne']}"})
                continue
            lus[ident] = {"feuille": nom_feuille, "ligne": n, **{k: g(ligne, h) for k, h in champs.items()},
                          "cle": g(ligne, essais.CLE_COLONNE), "resultat": g(ligne, "Résultat"),
                          "remarque": g(ligne, "Remarque"), "date": g(ligne, "Date"), "visa": g(ligne, "Visa")}
    lignes_rapport = []
    compte = {"inchangé": 0, "modifié": 0, "supprimé": 0, "manquant": 0}
    suivi = {"Conforme": 0, "Non conforme": 0, "Sans objet": 0, "non renseigné": 0, "illisible": 0}
    reserves = []
    for e in reference["essais"]:
        x = lus.get(e["id"])
        ligne = {"id": e["id"], "repere": e["repere"], "nom": e["nom"], "feuille": e["feuille"], "modifications": [],
                 "resultat": "", "remarque": "", "date": "", "visa": "", "suivi": "non renseigné", "prerempli": e["prerempli"]}
        if x is None:
            ligne["etat"] = "supprimé" if e["feuille"] in feuilles_lues else "manquant"
        else:
            mods = [{"champ": h, "reference": e[k], "fichier": x[k]} for k, h in champs.items() if not _egal(e[k], x[k])]
            if x["cle"] and x["cle"] != e["cle"]:
                mods.append({"champ": essais.CLE_COLONNE, "reference": e["cle"], "fichier": x["cle"]})
            ligne.update(etat="modifié" if mods else "inchangé", modifications=mods, ligne=x["ligne"],
                         remarque=x["remarque"], date=essais._date(x["date"]) if x["date"] else "", visa=x["visa"])
            if x["resultat"]:
                r = essais.SYNONYMES.get(x["resultat"].upper().replace("É", "E").replace("È", "E")) or \
                    essais.SYNONYMES.get(x["resultat"].upper())
                if r is None:
                    ligne["suivi"] = "illisible"
                    erreurs.append(f"Feuille « {x['feuille']} », ligne {x['ligne']} : résultat « {x['resultat']} » "
                                   "inconnu (Conforme, Non conforme, Sans objet).")
                else:
                    ligne["resultat"], ligne["suivi"] = r, r
                    if r == "Non conforme":
                        reserves.append({"id": e["id"], "repere": e["repere"], "nom": e["nom"],
                                         "remarque": x["remarque"], "date": ligne["date"], "visa": x["visa"]})
        compte[ligne["etat"]] += 1
        suivi[ligne["suivi"]] += 1
        lignes_rapport.append(ligne)
    ecarts = compte["modifié"] + compte["supprimé"] + compte["manquant"] + len(ajoutes) + len(doublons)
    if generation_lue and generation_lue != reference["ident"]:
        erreurs.insert(0, "Le fichier porte un autre identifiant de génération que le document de référence comparé.")
    renseignes = suivi["Conforme"] + suivi["Non conforme"] + suivi["Sans objet"]
    return {"format": FORMAT_RETOUR, "generation": reference["ident"], "nature": nature,
            "reference": {"ident": reference["ident"], "cree_le": reference["cree_le"], "auteur": reference["auteur"],
                          "empreinte": reference["empreinte"], "referentiel": reference["referentiel"],
                          "ouvrage": reference["ouvrage"], "essais": len(reference["essais"])},
            "compare_le": _maintenant(), "avertissement": AVERTISSEMENT,
            "documentaire": {"conforme": not ecarts and not erreurs, "ecarts": ecarts, **compte,
                             "ajoutés": len(ajoutes), "doublons": len(doublons)},
            "suivi": {**suivi, "renseignés": renseignes, "total": len(reference["essais"]),
                      "termine": renseignes == len(reference["essais"]) and not suivi["illisible"]},
            "reserves": reserves, "essais": lignes_rapport, "ajoutes": ajoutes, "doublons": doublons,
            "erreurs": erreurs}


def analyser_retour(feuilles: dict, ident_projet: str, base: str | None = None) -> dict:
    """Rapport d'un cahier rendu face au document de référence dont il porte l'identifiant (aucune écriture)."""
    generation = lire_generation(feuilles)
    if not generation:
        raise EssaiRefuse("Cahier sans identifiant de génération (édité avant la préparation FAT, ou sommaire "
                          "retiré) : la comparaison documentaire est impossible.")
    return comparer(charger_reference(ident_projet, generation, base), feuilles)


def enregistrer_retour(rapport: dict, octets: bytes, nom_fichier: str, ident_projet: str, *, auteur: str = "",
                       base: str | None = None) -> int:
    """Archive un cahier rendu (octets d'origine) et son rapport sous le document de référence ; numéro du retour.
    Création exclusive : un retour n'en remplace jamais un autre ; le document de référence n'est pas modifié."""
    from .referentiel_depot import auteur_par_defaut
    st, racine = _cles(ident_projet, base)
    generation = rapport["generation"]
    charger_reference(ident_projet, generation, base)
    dossier = f"{racine}/references/{generation}/retours"
    ext = os.path.splitext(str(nom_fichier or ""))[1].lower()
    ext = ext if ext in (".xlsx", ".xlsm", ".ods") else ".xlsx"
    numero = max([int(r) for r in st.lister(dossier) if r.isdigit()] or [0]) + 1
    while True:
        try:
            st.ecrire_octets(f"{dossier}/{numero:04d}/cahier_rendu{ext}", octets, remplacer=False)
            break
        except FileExistsError:
            numero += 1
    qui = " ".join(str(auteur or auteur_par_defaut()).split())[:80]
    st.ecrire_json(f"{dossier}/{numero:04d}/rapport.json",
                   {**rapport, "retour": numero, "fichier_rendu": os.path.basename(str(nom_fichier or ""))[:120],
                    "sha256_fichier_rendu": _sha(octets), "enregistre_par": qui}, remplacer=False)
    _tracer(st, racine, {"action": "réimport", "nature": rapport["nature"], "generation": generation,
                         "retour": numero, "auteur": qui, "sha256": _sha(octets),
                         "conforme_documentaire": rapport["documentaire"]["conforme"]})
    return numero


def charger_retour(ident_projet: str, generation: str, numero: int, base: str | None = None) -> dict:
    st, racine = _cles(ident_projet, base)
    if not RE_GENERATION.match(str(generation or "")) or not isinstance(numero, int) or not 0 < numero < 10000:
        raise EssaiRefuse("Retour de cahier introuvable.")
    cle = f"{racine}/references/{generation}/retours/{numero:04d}/rapport.json"
    if not st.existe(cle):
        raise EssaiRefuse("Retour de cahier introuvable.")
    return st.lire_json(cle)


# --------------------------------------------------------------------------------- rapport
def exporter_rapport(chemin: str, rapport: dict) -> None:
    """Classeur « Rapport de conformité documentaire et de suivi des essais » (avertissement en tête)."""
    from .export_xlsx import ecrire_xlsx
    ref, doc, sv = rapport["reference"], rapport["documentaire"], rapport["suivi"]
    r = ref["referentiel"]
    synthese = [
        ["Avertissement", AVERTISSEMENT],
        ["Cahier", f"{rapport['nature']} : {essais.NATURES.get(rapport['nature'], '')}"],
        ["Ouvrage", f"{ref['ouvrage']['repere']} - {ref['ouvrage']['libelle']} (indice {ref['ouvrage']['indice']}, "
                    f"empreinte {ref['ouvrage']['empreinte_contenu'][:12]})"],
        ["Référentiel", f"{r['nom'] or r['ident']}, " + (f"révision R{r['revision']:04d} (empreinte {r['empreinte'][:12]})"
                                                       if r["identifiee"] else "révision non identifiable")],
        [LIBELLE_GENERATION, ref["ident"]], ["Édité le", ref["cree_le"]], ["Édité par", ref["auteur"]],
        ["Empreinte du document de référence", ref["empreinte"]],
        ["Comparé le", rapport["compare_le"]],
        ["Retour n°", str(rapport.get("retour") or "non archivé")],
        ["", ""],
        ["Conformité documentaire", "Fichier conforme au document de référence" if doc["conforme"]
         else f"{doc['ecarts']} écart(s) documentaire(s)"],
        *[[f"Essais {k}s" if k != "inchangé" else "Essais inchangés", str(doc[k])]
          for k in ("inchangé", "modifié", "supprimé", "manquant")],
        ["Lignes ajoutées", str(doc["ajoutés"])], ["Lignes en double", str(doc["doublons"])],
        ["", ""],
        ["Suivi des essais", f"{sv['renseignés']} résultat(s) renseigné(s) sur {sv['total']}"],
        ["Conformes", str(sv["Conforme"])], ["Non conformes (réserves)", str(sv["Non conforme"])],
        ["Sans objet", str(sv["Sans objet"])], ["Non renseignés", str(sv["non renseigné"])],
        ["Résultats illisibles", str(sv["illisible"])],
    ]
    synthese += [["Erreur", x] for x in rapport["erreurs"]]
    feuilles = [("Synthèse", ["Rapport de conformité documentaire et de suivi des essais", ""], synthese, [34, 100]),
                ("Essais", ["Identifiant d'essai", "Repère", "Nom", "État documentaire", "Champs modifiés", "Résultat",
                            "Remarque", "Date", "Visa"],
                 [[x["id"], x["repere"], x["nom"], x["etat"],
                   " ; ".join(f"{m['champ']} : « {m['reference']} » → « {m['fichier']} »" for m in x["modifications"]),
                   x["resultat"] or ("résultat illisible" if x["suivi"] == "illisible" else "non renseigné"),
                   x["remarque"], x["date"], x["visa"]] for x in rapport["essais"]],
                 [34, 16, 30, 14, 50, 14, 40, 12, 10]),
                ("Réserves", ["Identifiant d'essai", "Repère", "Nom", "Remarque", "Date", "Visa"],
                 [[x["id"], x["repere"], x["nom"], x["remarque"], x["date"], x["visa"]] for x in rapport["reserves"]],
                 [34, 16, 30, 50, 12, 10]),
                ("Ajouts et doublons", ["Feuille", "Ligne", "Identifiant lu", "Nom", "Constat"],
                 [[x["feuille"], str(x["ligne"]), x["id"], x["nom"], "ajouté : " + x["motif"]] for x in rapport["ajoutes"]]
                 + [[x["feuille"], str(x["ligne"]), x["id"], x["nom"], "en double (première : " + x["premiere"] + ")"]
                    for x in rapport["doublons"]],
                 [24, 8, 34, 30, 50])]
    ecrire_xlsx(chemin, feuilles)
