"""Référentiels contrôlés pour la fiche ouvrage de l'interface web.

Le fichier utilisateur est distinct des ouvrages et des modèles de signaux.
La livraison ne contient aucun lieu ni ouvrage réel prérempli : une installation neuve ne propose qu'un lieu fictif
d'exemple (lot O1, docs/AUDIT_OUVERTURE.md) ; une installation existante garde exactement ses lieux.
Les valeurs existantes des anciens ouvrages ne sont jamais modifiées par la gestion des listes.

Lot 3 du référentiel par client (genvar/perimetres.py) : deux niveaux. Le SOCLE est la liste livrée (DEFAUT). Les
listes TECHNIQUES (types d'ouvrage, sources d'acquisition, protocoles, supervisions, IHM) se personnalisent par
référentiel : l'Atelier garde son fichier historique (referentiel_identification.json, inchangé) ; un autre
référentiel ne voit que ses propres listes, ou le socle tant qu'il n'en a pas personnalisé une. Les LIEUX physiques
restent COMMUNS à tous les référentiels (décision de l'utilisateur : rattachés à leur périmètre métier, pas au client) :
ils se lisent et s'écrivent toujours dans le fichier de l'Atelier. Rien ne passe d'un référentiel à un autre sans
copie explicite (`copier_depuis`), avec provenance.
"""
import json
import os
import sys
import tempfile
from copy import deepcopy
from typing import Any

from genvar import chemins, perimetres
from genvar.session import RegleMetier
from genvar import charte

# Lot O1 (07/12/2026) : OGIAS est un outil OUVERT. Une installation NEUVE ne contient aucun lieu d'un client : un seul
# lieu fictif, clairement présenté comme un exemple à remplacer. Chacun déclare ses propres lieux (Gérer les listes).
LIEU_EXEMPLE = {"code": "EXPL", "libelle": "Lieu d'exemple (à remplacer par vos lieux)", "regie": "AUTRE"}
LIEUX_DEFAUT = [LIEU_EXEMPLE]
# COMPATIBILITÉ SEULEMENT, jamais proposé à une installation neuve : liste de lieux que les versions antérieures au lot
# O1 présentaient d'office (15 communes de la première charte réelle appliquée, codes validés le 9 novembre 2026). Elle
# sert uniquement à (1) conserver à l'identique la liste d'une installation existante qui n'avait jamais enregistré
# ses listes mais dont des ouvrages emploient ces codes (`_installation_historique`), (2) les migrations des fichiers
# des versions 1 et 2 ci-dessous. Une installation existante ne perd ainsi aucun lieu.
COMMUNES_HISTORIQUES = [
    {"code": "ARCL", "libelle": "Arcueil", "regie": "ESB"},
    {"code": "ATMS", "libelle": "Athis-Mons", "regie": "ESB"},
    {"code": "CACH", "libelle": "Cachan", "regie": "ESB"},
    {"code": "CVLR", "libelle": "Chevilly-Larue", "regie": "ESB"},
    {"code": "FRSN", "libelle": "Fresnes", "regie": "ESB"},
    {"code": "GTLY", "libelle": "Gentilly", "regie": "ESB"},
    {"code": "IVSN", "libelle": "Ivry-sur-Seine", "regie": "ESB"},
    {"code": "KRBC", "libelle": "Le Kremlin-Bicêtre", "regie": "ESB"},
    {"code": "ORLY", "libelle": "Orly", "regie": "ESB"},
    {"code": "VLJF", "libelle": "Villejuif", "regie": "ESB"},
    {"code": "VTSN", "libelle": "Vitry-sur-Seine", "regie": "ESB"},
    {"code": "MRGS", "libelle": "Morangis", "regie": "RESO"},
    {"code": "PVPS", "libelle": "Paray-Vieille-Poste", "regie": "RESO"},
    {"code": "SVOR", "libelle": "Savigny-sur-Orge", "regie": "RESO"},
    {"code": "VSGR", "libelle": "Villeneuve-Saint-Georges", "regie": "RESO"},
]
# Codes proposés par la version du 6 novembre, remplacés lors de la migration de version 3 s'ils ne sont utilisés par
# aucun ouvrage enregistré (compatibilité seulement).
ANCIENS_CODES = {"ARCU": "ARCL", "ATHM": "ATMS", "CHEV": "CVLR", "FRES": "FRSN", "GENT": "GTLY",
                 "IVRY": "IVSN", "KREM": "KRBC", "VJUI": "VLJF", "VITR": "VTSN", "MORG": "MRGS",
                 "PARV": "PVPS", "SAVI": "SVOR", "VSGE": "VSGR"}
# Regroupement d'un lieu (ancien champ « régie ») : texte libre choisi par l'utilisateur (exploitant, secteur,
# périmètre...). « AUTRE » : aucun regroupement. Les valeurs déjà enregistrées sont conservées telles quelles.
REGROUPEMENT_AUCUN = "AUTRE"
VERSION = 3

# Abréviations génériques d'ouvrages d'eau potable (modifiables par l'utilisateur).
TYPES_DEFAUT = [
    {"code": "RV", "libelle": "Réservoir"},
    {"code": "SP", "libelle": "Station de pompage"},
    {"code": "SR", "libelle": "Station de relevage"},
    {"code": "SS", "libelle": "Station de surpression"},
    {"code": "CV", "libelle": "Chambre de vannes"},
    {"code": "RP", "libelle": "Régulation de pression"},
    {"code": "PC", "libelle": "Poste de comptage"},
    {"code": "ST", "libelle": "Station de traitement"},
    {"code": "CL", "libelle": "Poste de chloration"},
    {"code": "QT", "libelle": "Poste de contrôle qualité"},
]
# Sources d'acquisition (champ « automate » de l'ouvrage) et protocoles : liste fournie par l'utilisateur le
# 16/11/2026 (tableau « SOURCE / PROTOCOLE »). « Sch » = Schneider Electric, « Sof » = SOFREL (Lacroix). Les
# virgules étant interdites dans une valeur, « DL4W (LS,LT,OS) » s'écrit « DL4W (LS / LT / OS) ».
CATEGORIES_SOURCES = ("Automate", "Télégestion", "E/S déportées", "Autres")
SOURCES_DEFAUT = {
    "Automate": ["Sch - Micro TSX37", "Sch - Premium TSX57", "Sch - M580", "Sch - M340", "Sch - M221",
                 "Sch - M241", "Sch - M251", "Sie - S7-1500"],
    "Télégestion": ["Sof - S4W Dual", "Sof - S4W Small", "Sof - S4W Medium", "Sof - S4W Large", "Sof - S500",
                    "Sof - LogUp", "Sof - DL4W (LS / LT / OS)", "Sof - NEO", "Sof - Ydrix", "Sch - SCADAPack 474",
                    "Sch - SCADAPack 574", "Sch - SCADAPack 300E / 500E", "Sch - SCADAPack 570",
                    "Sch - SCADAPack 470"],
    "E/S déportées": ["Sch - STBNIP2212", "Sch - STBNIP2311", "Sch - Edge I/O NTS", "Sch - Modicon TM3"],
}
PROTOCOLES_DEFAUT = ["Modbus TCP/IP", "LACBUS IP", "EtherNet/IP", "LACBUS IP / LX Connect"]
# Outils d'ingénierie de l'ouvrage (18/11) : supervision et IHM. Seuls les outils déjà connus d'OGIAS sont proposés
# (TOPKAPI : format d'import relevé ; Vijeo Designer : cité dans la Recette, format non décrit). L'utilisateur
# ajoute les siens par « Gérer les listes » ; un outil ajouté n'entraîne aucune règle tant qu'OGIAS ne le décrit pas.
SUPERVISIONS_DEFAUT = ["TOPKAPI"]
IHM_DEFAUT = ["Vijeo Designer"]
# Valeurs des versions précédentes : conservées (projets existants) et classées sans deviner.
CATEGORIES_HISTORIQUES = {"M580": "Automate", "M340": "Automate", "TSX": "Automate", "SOFREL S4W": "Télégestion"}
VERSION_SOURCES = 2                  # 2 : Siemens S7-1500 (22/11/2026), ajout sans rien retirer

DEFAUT = {
    "version": VERSION,
    "lieux": LIEUX_DEFAUT,
    "types_ouvrage": TYPES_DEFAUT,
    "automates": [v for liste in SOURCES_DEFAUT.values() for v in liste],
    "protocoles": list(PROTOCOLES_DEFAUT),
    "supervisions": list(SUPERVISIONS_DEFAUT),
    "ihm": list(IHM_DEFAUT),
    "categories_sources": {v: c for c, liste in SOURCES_DEFAUT.items() for v in liste},
    "version_sources": VERSION_SOURCES,
}
GROUPES = ("lieux", "types_ouvrage", "automates", "protocoles", "supervisions", "ihm")
COMMUNS = ("lieux",)                                       # jamais cloisonnés par référentiel (lot 3)
PAR_REFERENTIEL = tuple(g for g in GROUPES if g not in COMMUNS)
FICHIER_PERIMETRE = "listes_ouvrage.json"                  # listes d'un référentiel autre que l'Atelier
# Lot O3 (08/12/2026) : listes de valeurs PAR SEGMENT de charte (site, unité, zone, ligne, fonction, niveau, famille
# d'équipement), généralisation des lieux. Codes + libellés gérés par le client, COMMUNS à tous les standards et à tous
# les référentiels (comme les lieux), rangés sous la clé `valeurs_segments` du fichier de l'Atelier. Clé absente d'un
# fichier existant : listes vides, RIEN n'est écrit à la lecture. Lieux et types d'ouvrage gardent leurs listes.
GROUPE_SEGMENT = {"lieu": "lieux", "type_ouvrage": "types_ouvrage"}
SEGMENTS_LISTES = tuple([*charte.SEGMENTS_LIBRES, "famille_equipement"])


def categorie_source(valeurs, source):
    """Catégorie d'une source : celle enregistrée, sinon « Autres » (aucune déduction)."""
    return (valeurs.get("categories_sources") or {}).get(source) or CATEGORIES_HISTORIQUES.get(source) or "Autres"


def chemin():
    return os.path.join(chemins.dossier_donnees(), "referentiel_identification.json")


def lire(referentiel=None):
    """Listes visibles dans le périmètre `referentiel` (l'Atelier par défaut, comportement historique)."""
    if not perimetres.est_atelier(referentiel):
        return _lire_perimetre(referentiel)
    fichier = chemin()
    if not os.path.exists(fichier):
        return _sans_fichier()
    try:
        with open(fichier, encoding="utf-8") as f:
            valeurs = json.load(f)
        if not isinstance(valeurs, dict):
            raise ValueError("Le document doit contenir un objet JSON.")
        # Conserver les valeurs enregistrées, ne jamais les remplacer par des valeurs par défaut.
        resultat: dict[str, Any] = deepcopy(DEFAUT)
        # Un fichier enregistré est celui d'une installation existante : s'il ne porte pas (ou plus) de liste de lieux,
        # c'est la liste que ces versions présentaient qui s'applique, jamais l'exemple d'une installation neuve.
        resultat["lieux"] = deepcopy(COMMUNES_HISTORIQUES)
        for groupe in GROUPES:
            if groupe in valeurs:
                if not isinstance(valeurs[groupe], list):
                    raise ValueError(f"La liste {groupe} est invalide.")
                resultat[groupe] = valeurs[groupe]
        # Une seule migration additive des installations de l'ancienne V0.22 :
        # ne pas écraser les codes ou libellés déjà créés, ni recréer à chaque
        # démarrage une commune que l'utilisateur aura ensuite retirée.
        if valeurs.get("version", 1) < 2:
            codes = {str(x.get("code", "")).casefold() for x in resultat["lieux"] if isinstance(x, dict)}
            noms = {str(x.get("libelle", "")).casefold() for x in resultat["lieux"] if isinstance(x, dict)}
            for ville in COMMUNES_HISTORIQUES:
                if ville["code"].casefold() not in codes and ville["libelle"].casefold() not in noms:
                    resultat["lieux"].append(deepcopy(ville))
                    codes.add(ville["code"].casefold())
                    noms.add(ville["libelle"].casefold())
            resultat["version"] = 2
        resultat["categories_sources"] = dict(valeurs.get("categories_sources") or {})
        resultat["version_sources"] = valeurs.get("version_sources", 0)
        if isinstance(valeurs.get("provenance"), dict):        # lot 3 : listes copiées d'un autre périmètre
            resultat["provenance"] = valeurs["provenance"]
        if isinstance(valeurs.get("valeurs_segments"), dict):  # lot O3 : listes par segment (absentes : vides)
            resultat["valeurs_segments"] = valeurs["valeurs_segments"]
        a_ecrire = False
        if valeurs.get("version", 1) < VERSION:
            resultat["remplaces"] = _migrer_codes_charte(resultat["lieux"])
            resultat["version"] = VERSION
            a_ecrire = True
        if resultat["version_sources"] < VERSION_SOURCES:
            # Ajout des sources et protocoles du 16/11/2026, sans retirer ni renommer aucune valeur existante.
            for categorie, liste in SOURCES_DEFAUT.items():
                for v in liste:
                    if v not in resultat["automates"]:
                        resultat["automates"].append(v)
                    resultat["categories_sources"].setdefault(v, categorie)
            for v in resultat["automates"]:
                if v in CATEGORIES_HISTORIQUES:
                    resultat["categories_sources"].setdefault(v, CATEGORIES_HISTORIQUES[v])
            for v in PROTOCOLES_DEFAUT:
                if v not in resultat["protocoles"]:
                    resultat["protocoles"].append(v)
            resultat["version_sources"] = VERSION_SOURCES
            a_ecrire = True
        if a_ecrire:
            ecrire({k: v for k, v in resultat.items() if k != "remplaces"})
        return resultat
    except (OSError, ValueError, TypeError) as exc:
        raise RegleMetier(f"Référentiel d'identification illisible : {exc}. Aucun écrasement effectué.") from exc


def _sans_fichier():
    """Listes d'une installation qui n'a jamais enregistré son référentiel d'identification.

    Installation NEUVE (aucun ouvrage) : listes livrées, avec le seul lieu d'exemple ; rien n'est écrit.
    Installation EXISTANTE (des ouvrages sont enregistrés) : avant le lot O1, ces versions présentaient les 15 lieux
    historiques sans les écrire. Si un ouvrage, brouillons et corbeille compris, emploie un de leurs codes (ou un code
    du 6 novembre), cette liste est conservée telle quelle ; sinon les listes livrées s'appliquent. Dans les deux cas
    la liste est alors ENREGISTRÉE, pour qu'elle ne change plus jamais (aucune suppression, aucune bascule ultérieure).
    """
    resultat = deepcopy(DEFAUT)
    if not _ouvrages_presents():
        return resultat
    utilises = codes_utilises(avec_corbeille=True)
    if utilises is None:                     # utilisation illisible : prudence, la liste historique est conservée
        historique = True
    else:
        historique = bool(utilises & ({x["code"] for x in COMMUNES_HISTORIQUES} | set(ANCIENS_CODES)))
    if historique:
        resultat["lieux"] = deepcopy(COMMUNES_HISTORIQUES)
    try:
        ecrire(resultat)
    except OSError:                          # dossier en lecture seule : la liste reste calculée à chaque lecture
        pass
    return resultat


def _ouvrages_presents():
    """Vrai si un fichier d'ouvrage est enregistré (dossier des projets ou corbeille), sans l'ouvrir."""
    try:
        from genvar import projets
        for dossier in (projets.repertoire(), projets.corbeille()):
            if dossier.exists() and any(dossier.glob("*.ouvrage.json")):
                return True
    except Exception:                                          # noqa: BLE001 — sans certitude, on suppose des ouvrages
        return True
    return False


def codes_utilises(avec_corbeille=False):
    """Codes lieu portés par des ouvrages enregistrés (brouillons et archivés compris).
    None si le dossier des projets ne peut pas être lu : la migration ne remplace alors rien."""
    try:
        from genvar import projets
        fiches = projets.lister() + (projets.lister_corbeille() if avec_corbeille else [])
        return {str(p.repere)[:4].upper() for p in fiches if p.repere}
    except Exception:                                          # noqa: BLE001 — la migration reste prudente
        return None


def _migrer_codes_charte(lieux):
    """Remplace les codes proposés le 6 novembre par ceux de la charte, seulement pour une
    commune de la liste initiale, avec son libellé d'origine, et si aucun ouvrage n'utilise l'ancien
    code. Rien n'est remplacé si l'utilisation des codes ne peut pas être vérifiée."""
    utilises = codes_utilises()
    if utilises is None:
        return []
    libelles = {c["libelle"].casefold(): c for c in COMMUNES_HISTORIQUES}
    codes = {str(x.get("code", "")).upper() for x in lieux if isinstance(x, dict)}
    remplaces = []
    for x in lieux:
        if not isinstance(x, dict):
            continue
        ancien = str(x.get("code", "")).upper()
        cible = ANCIENS_CODES.get(ancien)
        ref = libelles.get(str(x.get("libelle", "")).casefold())
        if cible and ref and ref["code"] == cible and ancien not in utilises and cible not in codes:
            x["code"] = cible
            codes.discard(ancien)
            codes.add(cible)
            remplaces.append((ancien, cible))
    return remplaces


def ecrire(valeurs):
    dossier = os.path.dirname(chemin())
    os.makedirs(dossier, exist_ok=True)
    fd, provisoire = tempfile.mkstemp(prefix=".sorep_ident_", suffix=".json", dir=dossier)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(valeurs, f, ensure_ascii=False, indent=2)
            f.write("\n")
            f.flush()
            os.fsync(f.fileno())                # sur le disque avant le remplacement : rien de perdu sur coupure
        os.replace(provisoire, chemin())
    finally:
        if os.path.exists(provisoire):
            os.unlink(provisoire)


def _valider(groupe, code, libelle=""):
    code = str(code or "").strip().upper() if groupe in ("lieux", "types_ouvrage") else str(code or "").strip()
    libelle = str(libelle or "").strip()
    if groupe == "lieux":
        # 19/11 : les listes servent à toutes les chartes ; la longueur exacte est contrôlée par la charte de l'ouvrage.
        if not charte.conforme(charte.CODE_LISTE, code):
            raise RegleMetier("Un code de lieu contient 1 à 8 lettres majuscules ou chiffres.")
        if not libelle or len(libelle) > 100:
            raise RegleMetier("Le lieu doit avoir un libellé de 1 à 100 caractères.")
    elif groupe == "types_ouvrage":
        if not charte.conforme(charte.CODE_LISTE, code):
            raise RegleMetier("Un code d'ouvrage contient 1 à 8 lettres majuscules ou chiffres.")
        if not libelle or len(libelle) > 100:
            raise RegleMetier("Le type d'ouvrage doit avoir un libellé de 1 à 100 caractères.")
    else:
        if not code or len(code) > 100 or any(c in code for c in "\r\n\t,;"):
            raise RegleMetier("Valeur non valide (1 à 100 caractères, sans virgule ni séparateur).")
    return code, libelle


def _regroupement(valeur):
    """Regroupement d'un lieu (exploitant, secteur, périmètre... : choix de l'utilisateur, ancien champ « régie »).
    Texte libre de 1 à 40 caractères, rangé en majuscules ; vide : « AUTRE » (aucun regroupement). Lot O1 : OGIAS
    n'impose plus de liste de régies d'un client ; les valeurs déjà enregistrées (ex. ESB, RESO) restent valides."""
    v = " ".join(str(valeur or "").split()).upper() or REGROUPEMENT_AUCUN
    if len(v) > 40 or any(c in v for c in ",;\t\r\n"):
        raise RegleMetier("Regroupement du lieu : 1 à 40 caractères, sans virgule ni point-virgule.")
    return v


SEGMENT_DE_GROUPE = {"lieux": "lieu", "types_ouvrage": "type_ouvrage"}


def _refuser_en_tete(segment, code):
    """Lot O5 (décision du 09/12) : un code qui commence par un chiffre est refusé dès la saisie dans la liste quand
    un standard actif place ce segment en tête du nom des variables (genvar/standards.refus_valeur_liste)."""
    from genvar import standards
    message = standards.refus_valeur_liste(segment, code)
    if message:
        raise RegleMetier(message)


def groupe_de_segment(segment):
    """Groupe de listes d'un segment de charte : « lieux », « types_ouvrage » ou « segment:<type> »."""
    if segment in GROUPE_SEGMENT:
        return GROUPE_SEGMENT[segment]
    if segment in SEGMENTS_LISTES:
        return f"segment:{segment}"
    raise RegleMetier("Ce segment n'a pas de liste de valeurs.")


def valeurs_segment(segment, referentiel=None):
    """Codes et libellés proposés pour un segment de charte (liste commune ; lieux et types : leurs listes)."""
    valeurs = lire(referentiel)
    if segment in GROUPE_SEGMENT:
        return deepcopy(valeurs[GROUPE_SEGMENT[segment]])
    return deepcopy((valeurs.get("valeurs_segments") or {}).get(segment, []))


def _types_famille(types):
    brut = types if isinstance(types, str) else " ".join(map(str, types or []))
    sortie = [x for x in brut.replace(",", " ").replace(";", " ").upper().split() if x]
    if any(not charte.conforme(r"[A-Z0-9]{1,4}", x) for x in sortie):
        raise RegleMetier("Types d'équipement de la famille : codes de 1 à 4 lettres ou chiffres, séparés par des espaces.")
    return sorted(dict.fromkeys(sortie))


def _modifier_segment(action, segment, code, libelle, ancien, types):
    """Liste de valeurs d'un segment du catalogue élargi (commune, fichier de l'Atelier). Une valeur déjà copiée dans
    un ouvrage n'y change jamais : retirer ou renommer une valeur ne touche aucun ouvrage."""
    valeurs = lire()
    tout = dict(valeurs.get("valeurs_segments") or {})
    liste = list(tout.get(segment, []))
    codes = [str(x.get("code", "")) for x in liste]
    if action in ("modifier", "supprimer"):
        if ancien not in codes:
            raise RegleMetier("Entrée introuvable dans la liste.")
        index = codes.index(ancien)
        if action == "supprimer":
            del liste[index]
    if action in ("ajouter", "modifier"):
        code, libelle = str(code or "").strip().upper(), " ".join(str(libelle or "").split())
        if not charte.conforme(charte.CODE_LISTE, code):
            raise RegleMetier("Un code contient 1 à 8 lettres majuscules ou chiffres.")
        if not libelle or len(libelle) > 100:
            raise RegleMetier("Le libellé contient 1 à 100 caractères.")
        autres = [c for j, c in enumerate(codes) if action == "ajouter" or j != index]
        if code.casefold() in (c.casefold() for c in autres):
            raise RegleMetier(f"Le code « {code} » existe déjà dans la liste.")
        if action == "ajouter" or code != ancien:
            _refuser_en_tete(segment, code)                      # lot O5
        entree = {"code": code, "libelle": libelle}
        if segment == "famille_equipement":
            entree["types"] = _types_famille(types)
        if action == "ajouter":
            liste.append(entree)
        else:
            liste[index] = entree
    tout[segment] = liste
    valeurs["valeurs_segments"] = tout
    ecrire({k: v for k, v in valeurs.items() if k != "remplaces"})
    return valeurs


def importer(groupe, texte, referentiel=None):
    """Import d'une liste de valeurs collée (une ligne par valeur : « CODE;Libellé », et pour une famille
    d'équipement « CODE;Libellé;TYPES »). Tout ou rien : la première ligne refusée est citée, rien n'est écrit.
    Une valeur déjà présente avec le même code est ignorée (jamais remplacée). Renvoie (valeurs, ajoutées, ignorées)."""
    if groupe != "lieux" and not (str(groupe).startswith("segment:") and str(groupe)[8:] in SEGMENTS_LISTES):
        raise RegleMetier("Import réservé aux lieux et aux listes des segments de charte (les autres listes : "
                          "« Gérer les listes »).")
    lignes = [x for x in str(texte or "").splitlines() if x.strip()]
    if not lignes:
        raise RegleMetier("Collez au moins une ligne « CODE;Libellé ».")
    if len(lignes) > 500:
        raise RegleMetier("500 lignes au plus par import.")
    presents = {str(x.get("code", x) if isinstance(x, dict) else x).casefold()
                for x in (lire(referentiel).get(groupe) if not str(groupe).startswith("segment:")
                          else valeurs_segment(str(groupe)[8:]))}
    a_ajouter, ignorees = [], 0
    for n, ligne in enumerate(lignes, 1):
        morceaux = [x.strip() for x in ligne.replace("\t", ";").split(";")]
        code = morceaux[0].upper()
        libelle = morceaux[1] if len(morceaux) > 1 and morceaux[1] else code
        if code.casefold() in presents:
            ignorees += 1
            continue
        if not charte.conforme(charte.CODE_LISTE, code):
            raise RegleMetier(f"Ligne {n} « {ligne.strip()} » : code de 1 à 8 lettres majuscules ou chiffres attendu. "
                              "Rien n'a été importé.")
        presents.add(code.casefold())
        a_ajouter.append((code, libelle, morceaux[2] if len(morceaux) > 2 else ""))
    sauvegarde = None
    if os.path.exists(chemin()):
        with open(chemin(), "rb") as f:
            sauvegarde = f.read()
    try:
        for code, libelle, types in a_ajouter:
            modifier("ajouter", groupe, code, libelle, types=types, referentiel=referentiel)
    except RegleMetier as exc:
        if sauvegarde is None:                           # tout ou rien : aucun fichier avant l'import
            if os.path.exists(chemin()):
                os.unlink(chemin())
        else:                                            # tout ou rien : le fichier d'avant est remis
            fd, provisoire = tempfile.mkstemp(prefix=".sorep_ident_", suffix=".json", dir=os.path.dirname(chemin()))
            with os.fdopen(fd, "wb") as f:
                f.write(sauvegarde)
            os.replace(provisoire, chemin())
        raise RegleMetier(f"{exc} Rien n'a été importé.") from None
    return lire(referentiel), len(a_ajouter), ignorees


def modifier(action, groupe, code="", libelle="", ancien="", regie="", referentiel=None, types=""):
    """Ajoute, modifie ou supprime une valeur. Les lieux sont communs (fichier de l'Atelier) ; les autres listes
    sont celles du périmètre `referentiel` (l'Atelier par défaut). Lot O3 : groupe « segment:<type> » = liste de
    valeurs d'un segment de charte (commune)."""
    if str(groupe).startswith("segment:"):
        segment = str(groupe)[8:]
        if segment not in SEGMENTS_LISTES:
            raise RegleMetier("Liste inconnue.")
        if action not in ("ajouter", "modifier", "supprimer"):
            raise RegleMetier("Action inconnue.")
        _modifier_segment(action, segment, code, libelle, ancien, types)
        return lire(referentiel)
    if groupe not in GROUPES:
        raise RegleMetier("Liste inconnue.")
    if action not in ("ajouter", "modifier", "supprimer"):
        raise RegleMetier("Action inconnue.")
    if groupe not in COMMUNS and not perimetres.est_atelier(referentiel):
        valeurs = _lire_perimetre(referentiel, pour_ecrire=True)
    else:
        referentiel = None
        valeurs = lire()
    liste = valeurs[groupe]
    if groupe == "lieux":
        regie = _regroupement(regie)
    if groupe == "automates":
        categorie = str(regie or "Autres").strip()
        if categorie not in CATEGORIES_SOURCES:
            raise RegleMetier("Catégorie de source : " + ", ".join(CATEGORIES_SOURCES) + ".")
    anciens_codes = [(x["code"] if isinstance(x, dict) else x) for x in liste]
    if action == "ajouter":
        code, libelle = _valider(groupe, code, libelle)
        if groupe in SEGMENT_DE_GROUPE:
            _refuser_en_tete(SEGMENT_DE_GROUPE[groupe], code)    # lot O5
        if groupe == "types_ouvrage" and any(x["libelle"].casefold() == libelle.casefold() for x in liste):
            raise RegleMetier("Ce type d'ouvrage existe déjà sous un autre code.")
        if groupe == "lieux" and any(x["libelle"].casefold() == libelle.casefold() for x in liste):
            raise RegleMetier("Ce lieu existe déjà sous un autre code.")
        if code.casefold() in [x.casefold() for x in anciens_codes]:
            raise RegleMetier("Cette valeur existe déjà dans le référentiel.")
        liste.append({"code": code, "libelle": libelle, "regie": regie} if groupe == "lieux"
                     else {"code": code, "libelle": libelle} if groupe == "types_ouvrage" else code)
    else:
        if not ancien:
            raise RegleMetier("Valeur d'origine manquante.")
        try:
            index = anciens_codes.index(ancien)
        except ValueError as exc:
            raise RegleMetier("Entrée introuvable dans le référentiel.") from exc
        if action == "supprimer":
            del liste[index]
        else:
            code, libelle = _valider(groupe, code, libelle)
            if groupe in SEGMENT_DE_GROUPE and code != ancien:
                _refuser_en_tete(SEGMENT_DE_GROUPE[groupe], code)    # lot O5
            if groupe == "types_ouvrage" and any(x["libelle"].casefold() == libelle.casefold() for j, x in enumerate(liste) if j != index):
                raise RegleMetier("Ce type d'ouvrage existe déjà sous un autre code.")
            if groupe == "lieux" and any(x["libelle"].casefold() == libelle.casefold() for j, x in enumerate(liste) if j != index):
                raise RegleMetier("Ce lieu existe déjà sous un autre code.")
            if code != ancien and code.casefold() in [v.casefold() for j, v in enumerate(anciens_codes) if j != index]:
                raise RegleMetier("Cette valeur existe déjà dans le référentiel.")
            liste[index] = ({"code": code, "libelle": libelle, "regie": regie} if groupe == "lieux"
                            else {"code": code, "libelle": libelle} if groupe == "types_ouvrage" else code)
    if groupe == "automates":
        cats = valeurs.setdefault("categories_sources", {})
        if action == "supprimer" or (action == "modifier" and code != ancien):
            cats.pop(ancien, None)
        if action != "supprimer":
            cats[code] = categorie
    if referentiel is not None:
        _ecrire_perimetre(referentiel, valeurs, {groupe, "categories_sources"} if groupe == "automates" else {groupe})
        return _lire_perimetre(referentiel)
    ecrire(valeurs)
    return valeurs


def appliquer_changements(changements, referentiel=None):
    """Lot O8 : changements de listes venus d'un standard (classeur Excel ou éditeur d'OGIAS), déjà contrôlés et
    confirmés : {ajouts, modifications, suppressions}. Tout ou rien : les fichiers des listes sont remis tels quels si
    un changement est refusé. Une valeur copiée dans un ouvrage n'y change jamais."""
    fichiers = [chemin()]
    st, cle_p = None, None
    if not perimetres.est_atelier(referentiel):
        st, cle_p = perimetres.stockage(), perimetres.cle(referentiel, FICHIER_PERIMETRE)
    sauvegarde: dict = {}
    for f in fichiers:
        sauvegarde[f] = None
        if os.path.exists(f):
            with open(f, "rb") as h:
                sauvegarde[f] = h.read()
    sauvegarde_p = st.lire_octets(cle_p) if st is not None and cle_p is not None and st.existe(cle_p) else None
    try:
        for x in changements.get("suppressions", []):
            modifier("supprimer", x["groupe"], ancien=x["ancien"], referentiel=referentiel)
        for x in changements.get("modifications", []):
            modifier("modifier", x["groupe"], x["code"], x["libelle"], ancien=x["ancien"],
                     regie=x.get("regroupement", ""), referentiel=referentiel)
        for x in changements.get("ajouts", []):
            modifier("ajouter", x["groupe"], x["code"], x["libelle"], regie=x.get("regroupement", ""),
                     referentiel=referentiel)
    except Exception:
        for f, octets in sauvegarde.items():
            if octets is None:
                if os.path.exists(f):
                    os.unlink(f)
            else:
                fd, provisoire = tempfile.mkstemp(prefix=".sorep_ident_", suffix=".json", dir=os.path.dirname(f))
                with os.fdopen(fd, "wb") as h:
                    h.write(octets)
                os.replace(provisoire, f)
        if st is not None and cle_p is not None:
            if sauvegarde_p is None:
                if st.existe(cle_p):
                    st.supprimer(cle_p)
            else:
                st.ecrire_octets(cle_p, sauvegarde_p)
        raise


def type_par_code(code, referentiel=None):
    return next((x for x in lire(referentiel)["types_ouvrage"] if x["code"] == code), None)


# ---------------------------------------------------------------------------------------------- périmètres (lot 3)
def socle():
    """Listes livrées (lecture seule), sans les lieux : point de départ de tout référentiel."""
    return {g: deepcopy(DEFAUT[g]) for g in PAR_REFERENTIEL} | {"categories_sources": deepcopy(DEFAUT["categories_sources"])}


def _document(referentiel):
    """Contenu propre du périmètre (listes personnalisées et provenance), {} s'il n'en a aucune."""
    st = perimetres.stockage()
    k = perimetres.cle(referentiel, FICHIER_PERIMETRE)
    if not st.existe(k):
        return {}
    try:
        d = st.lire_json(k)
    except ValueError as exc:
        raise RegleMetier(f"Listes du référentiel illisibles : {exc}. Aucun écrasement effectué.") from exc
    if not isinstance(d, dict) or not isinstance(d.get("listes", {}), dict):
        raise RegleMetier("Listes du référentiel illisibles. Aucun écrasement effectué.")
    return d


def _lire_perimetre(referentiel, pour_ecrire=False):
    """Listes d'un référentiel autre que l'Atelier : les siennes, sinon le socle ; lieux communs (Atelier)."""
    try:
        ident = (perimetres.exiger_inscriptible if pour_ecrire else perimetres.exiger_lisible)(referentiel)
    except perimetres.PerimetreRefuse as exc:
        raise RegleMetier(str(exc)) from None
    propres = _document(ident).get("listes", {})
    atelier = lire()
    resultat = {"version": VERSION, "lieux": atelier["lieux"], **socle()}
    if "valeurs_segments" in atelier:                          # lot O3 : communes, comme les lieux
        resultat["valeurs_segments"] = atelier["valeurs_segments"]
    for groupe in PAR_REFERENTIEL:
        if isinstance(propres.get(groupe), list):
            resultat[groupe] = deepcopy(propres[groupe])
    if isinstance(propres.get("categories_sources"), dict):
        resultat["categories_sources"] = dict(propres["categories_sources"])
    resultat["version_sources"] = VERSION_SOURCES
    resultat["perimetre"] = ident
    resultat["personnalisees"] = sorted(g for g in PAR_REFERENTIEL if g in propres)
    prov = _document(ident).get("provenance")
    if isinstance(prov, dict):
        resultat["provenance"] = prov
    return resultat


def _ecrire_perimetre(referentiel, valeurs, groupes, provenance=None):
    """Enregistre les listes `groupes` du périmètre (écriture atomique sous verrou) ; les autres restent telles."""
    try:
        with perimetres.operation(referentiel) as ident:
            d = _document(ident)
            listes = dict(d.get("listes") or {})
            for g in groupes:
                listes[g] = deepcopy(valeurs[g])
            d = {"version": 1, "listes": listes, "provenance": dict(d.get("provenance") or {})}
            if provenance:
                d["provenance"].update(provenance)
            perimetres.stockage().ecrire_octets(perimetres.cle(ident, FICHIER_PERIMETRE),
                                                (json.dumps(d, ensure_ascii=False, indent=2) + "\n").encode("utf-8"))
    except perimetres.PerimetreRefuse as exc:
        raise RegleMetier(str(exc)) from None


def apercu_copie(source, element, cible, base=None):
    """Aperçu de la copie explicite d'une liste (groupe) d'un périmètre vers un autre, sans rien modifier."""
    groupe = str(element)
    if groupe not in PAR_REFERENTIEL:
        raise perimetres.PerimetreRefuse("Seules les listes techniques se copient ; les lieux sont communs à tous "
                                         "les référentiels." if groupe in COMMUNS else "Liste inconnue.")
    src = perimetres.exiger_lisible(source, base)
    dst = perimetres.exiger_inscriptible(cible, base)
    if src == dst:
        raise perimetres.PerimetreRefuse("La source et la cible de la copie sont le même périmètre.")
    valeurs_src = socle()[groupe] if src == perimetres.SOCLE else lire(None if src == perimetres.ATELIER else src)[groupe]
    actuel = lire(None if dst == perimetres.ATELIER else dst)
    personnalisee = (dst == perimetres.ATELIER and os.path.exists(chemin())) or \
        (dst != perimetres.ATELIER and groupe in actuel.get("personnalisees", []))
    e_src = perimetres.empreinte_element({"groupe": groupe, "valeurs": valeurs_src})
    e_dst = perimetres.empreinte_element({"groupe": groupe, "valeurs": actuel[groupe]})
    return {"categorie": "listes_ouvrage", "source": src, "source_nom": perimetres.nom_perimetre(src, base),
            "cible": dst, "cible_nom": perimetres.nom_perimetre(dst, base), "element": {"groupe": groupe,
                                                                                         "valeurs": valeurs_src},
            "empreinte_source": e_src, "existe": bool(personnalisee), "conflit_socle": False,
            "elements_cible": ([{"ident": groupe, "nom": groupe, "empreinte": e_dst, "identique": e_dst == e_src,
                                 "valeurs": actuel[groupe]}] if personnalisee else [])}


def copier_depuis(source, element, cible, *, remplacer=False, empreinte_cible="", auteur="", motif="", base=None):
    """Copie EXPLICITE d'une liste technique (types d'ouvrage, sources, protocoles, supervisions, IHM) d'un périmètre
    vers un autre. Une liste déjà personnalisée dans la cible n'est remplacée que sur confirmation (`remplacer` et
    empreinte de l'aperçu). Les lieux, communs, ne se copient pas."""
    with perimetres.operation(cible, base) as dst:
        ap = apercu_copie(source, element, dst, base)
        if ap["existe"] and not remplacer:
            raise perimetres.CopieRefusee(f"« {ap['cible_nom']} » a déjà sa propre liste « {element} » : rien n'est "
                                          "remplacé sans confirmation (voir l'aperçu).", ap)
        if ap["existe"] and empreinte_cible != ap["elements_cible"][0]["empreinte"]:
            raise perimetres.CopieRefusee("Confirmation périmée : la liste de la cible a changé depuis l'aperçu, ou "
                                          "l'empreinte confirmée ne correspond pas.", ap)
        groupe = str(element)
        prov = perimetres.provenance(ap["source"], groupe, ap["empreinte_source"], auteur, motif, base)
        valeurs = {groupe: deepcopy(ap["element"]["valeurs"])}
        groupes = {groupe}
        if groupe == "automates":
            src = ap["source"]
            cats: dict[str, Any] = dict(socle()["categories_sources"] if src == perimetres.SOCLE else
                                        lire(None if src == perimetres.ATELIER else src).get("categories_sources", {}))
            actuelles = lire(None if dst == perimetres.ATELIER else dst).get("categories_sources", {})
            valeurs["categories_sources"] = {**actuelles, **{v: cats[v] for v in valeurs[groupe] if v in cats}}
            groupes.add("categories_sources")
        if dst == perimetres.ATELIER:
            tout = lire()
            tout.update(valeurs)
            tout.pop("remplaces", None)
            tout["provenance"] = {**(tout.get("provenance") or {}), groupe: prov}
            ecrire(tout)
        else:
            _ecrire_perimetre(dst, valeurs, groupes, {groupe: prov})
    perimetres.tracer_copie(dst, "listes_ouvrage", prov, groupe, base)
    return {"groupe": groupe, "valeurs": valeurs[groupe], "provenance": prov}


perimetres.inscrire_speciale("listes_ouvrage", sys.modules[__name__])
