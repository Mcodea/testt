"""Brouillon du référentiel avec les SEULS renommages approuvés par l'utilisateur (décision A1 du 23/11/2026).

    py outils/brouillon_a1.py             # écrit validation/referentiel/brouillon_a1/ (candidat) et son rapport
    py outils/brouillon_a1.py --verifier  # échoue si le candidat ne correspond plus aux sources

Rien n'est publié : `genvar/data/` (référentiel livré) n'est jamais modifié, aucun ajout n'est appliqué, aucun ouvrage n'est
touché. Le candidat se relit, puis la publication attend l'accord explicite de l'utilisateur.
Les renommages sont ceux de l'aperçu (`outils/apercu_a1.py`) moins les refus de `validation/referentiel/decision_a1.json`.
"""
from __future__ import annotations

import copy
import json
import re
import sys
import tempfile
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE))
sys.path.insert(0, str(RACINE / "outils"))
import apercu_a1  # noqa: E402
from genvar.modele import suffixe_physique  # noqa: E402

DECISION = RACINE / "validation" / "referentiel" / "decision_a1.json"
DECISION_0612 = RACINE / "validation" / "referentiel" / "decision_2026-12-06.json"
SORTIE = RACINE / "validation" / "referentiel" / "brouillon_a1"
MOTIF = "A1 approuvé le 23/11/2026 : renommage pour harmoniser le code de l'E/S avec la bibliothèque V1."


def code_nouveau_de(cle):
    return cle.split("_", 1)[1]


# --- Revue de cohérence du référentiel publié (06/12/2026) -------------------------------------------------------------
# Corrections décidées sur rapport de revue : la source de vérité est ce générateur, jamais l'édition des JSON publiés.
LONGUEUR_MAX_INFORMATION = 40                     # libellé + précision d'une E/S ajoutée
LONGUEUR_MAX_SUPERVISION = 31                     # information de supervision : au-delà, libellé court s'il se déduit
INFORMATIONS_SUPERVISION = {                      # (type, clé) → information de supervision (≤ 31 caractères)
    ("AL", "TS_DEF_SEC"): "Défaut alimentation secours",
    ("AR", "TS_PORTE"): "Porte d'armoire ouverte",
    ("CE", "CP_ENER"): "Énergie active",
    ("CG", "TS_DEF"): "Défaut chloromètre", ("CG", "TS_FUITE"): "Fuite de chlore",
    ("CG", "TS_INV"): "Inversion sur réserve", ("CG", "TS_VIDE"): "Bouteille en service vide",
    ("DG", "TM_VAL"): "Concentration mesurée", ("DG", "TS_DEF"): "Défaut détecteur",
    ("FV", "TM_POS"): "Position mesurée", ("FV", "TS_DEF"): "Défaut actionneur", ("FV", "TS_FER"): "Fermée",
    ("FV", "TS_OUV"): "Ouverte", ("FV", "TR_POS"): "Consigne de position", ("FV", "RTR_POS"): "Retour de consigne de position",
    ("LT", "TS_NIV_TB"): "Niveau très bas (contact)", ("LT", "TS_NIV_TH"): "Niveau très haut (contact)",
    ("OU", "TS_PORTE"): "Porte d'accès ouverte",
    ("PD", "TS_NIV_B"): "Niveau bas bac de réactif", ("PD", "TS_NIV_TB"): "Niveau très bas bac de réactif",
    ("PM", "TS_DEF_HUM"): "Défaut humidité moteur", ("PM", "TS_DEF_PTC"): "Défaut sondes PTC moteur",
    ("PM", "TC_ACQ"): "Réarmement des défauts",
    ("UV", "TM_INT_UV"): "Intensité UV mesurée", ("UV", "TS_DEF"): "Défaut réacteur", ("UV", "TC_MA"): "Commande marche",
    ("VV", "TS_DEF"): "Défaut variateur", ("VV", "TS_DISPO"): "Variateur prêt", ("VV", "TR_FRQ"): "Consigne de fréquence",
    ("VV", "RTR_FRQ"): "Retour de consigne de fréquence", ("VV", "TC_ACQ"): "Réarmement défaut", ("VV", "TC_MA"): "Commande marche",
}
ALARMES_SECURITE = {                              # catégories sécurité / défaut : en alarme (TS_DEF* l'est d'office)
    ("CG", "TS_FUITE"), ("OU", "TS_INTRUS"), ("OU", "TS_PORTE"), ("LT", "TS_NIV_TB"), ("LT", "TS_NIV_TH"),
    ("PD", "TS_NIV_TB"), ("FI", "TS_COLMAT"), ("AR", "TS_DEF_PARAF"), ("AR", "TS_DEF_VENT"), ("FT", "TS_DEF_EXT"),
}
UNITES = {("AB", "TM_PRE"): "bar", ("FV", "TM_POS"): "%", ("FV", "TR_POS"): "%", ("FV", "RTR_POS"): "%",
          ("VV", "TM_FRQ"): "Hz", ("VV", "TR_FRQ"): "Hz", ("VV", "RTR_FRQ"): "Hz", ("VV", "TM_INT"): "A", ("CE", "CP_ENER"): "kWh"}
# FI.TM_PRE_DIF, UV.TM_INT_UV, DG.TM_VAL : unités au choix, décision du 06/12/2026 (decision_2026-12-06.json).
SUFFIXES_ES = {                                   # noms physiques alignés sur les refus ST → CMD_xx et sur MV
    ("UV", "ES_CMD_MA"): "MA", ("VV", "ES_CMD_MA"): "MA", ("PM", "ES_CMD_ACQ"): "ACQ", ("VV", "ES_CMD_ACQ"): "ACQ",
    ("FV", "ES_FDC_FER"): "FER", ("FV", "ES_FDC_OUV"): "OUV", ("FV", "ES_CONS_POS"): "POS",
}
OPTIONS_RENOMMEES = {"DG": {"Valeur de l'analyseur / détecteur": "Mesure de concentration"},
                     "AB": {"Niveau bas": "Contacts de niveau", "Niveau haut": "Contacts de niveau"},
                     "VV": {"Fréquence": "Retour de fréquence", "Intensité": "Mesure d'intensité"}}
TYPES_CORRIGES = {"CE": {"designation": "Compteur d’énergie électrique", "famille_biblio": "Électricité"}}
# Entrée analogique → défaut capteur en alarme (comme PT, LT, FT, AT) : (type, entrée, clé du défaut, information).
DEFAUTS_CAPTEUR = [("AB", "ES_PRE", "TS_DEF", "Défaut capteur"), ("FI", "ES_PRE_DIF", "TS_DEF", "Défaut capteur"),
                   ("UV", "ES_INT_UV", "TS_DEF_CAPT", "Défaut capteur UV")]     # UV.TS_DEF est déjà le défaut réacteur


def _information_es(a) -> str:
    """Libellé (précision) de la bibliothèque ; au-delà de 40 caractères, la précision seule (plus explicite)."""
    info = a["libelle"] + (f" ({a['precision']})" if a["precision"] else "")
    return info if len(info) <= LONGUEUR_MAX_INFORMATION or not a["precision"] else a["precision"]


def _minuscule(texte: str) -> str:
    return texte[:1].lower() + texte[1:] if texte[1:2].islower() else texte


def appliquer_ajouts(candidat, apercu, bibliotheque, refuses=frozenset()) -> tuple[list, list]:
    """Ajoute au candidat les E/S physiques de la bibliothèque V1 absentes du catalogue (approuvées le 23/11/2026).
    Chaque E/S devient un signal physique (famille ES) et son information de télétransmission (signal interne alimenté par
    elle, `source` = l'E/S) avec la règle documentaire qui les relie. Tout est au statut « À valider » : seules les valeurs
    de la bibliothèque et celles de la revue de cohérence (informations, unités, alarmes, suffixes) sont reprises."""
    cat = candidat["catalogue"]
    signaux, regles, types = cat["signaux"], cat["regles"], cat["types"]
    existants = {(s["type"], s["famille"], s["code"]) for s in signaux}
    codes_types = {x["code"] for x in types}
    ajoutes, ignores = [], []
    for a in apercu["ajouts"]:
        x = bibliotheque[a["id"]]
        if a["type"] not in codes_types:
            types.append({"code": a["type"], "designation": x["Équipement"], "categorie": "Équipement", "famille_biblio": "",
                          "options": [],
                          "remarque": "Type ajouté par la décision A1 du 23/11/2026 (bibliothèque V1) : à valider.", "domaine": x["Domaine"]})
            codes_types.add(a["type"])
        cle = (a["type"], "ES", a["code"])
        if a["id"] in refuses:
            continue
        if cle in existants:
            ignores.append(f"{a['id']} : la clé {a['type']}.ES_{a['code']} existe déjà (variante « {a['variante']} » de la même E/S) : "
                           "non ajoutée, à examiner.")
            continue
        option = ((a["variante"] if a["variante"] != "Base" else a["libelle"]) if a["presence"] == "Option" else "")
        option = OPTIONS_RENOMMEES.get(a["type"], {}).get(option, option)
        if option:                                              # « Option » sans variante : l'option porte le libellé de l'E/S
            type_ = next(y for y in types if y["code"] == a["type"])
            if option not in type_["options"]:
                type_["options"] = [*type_["options"], option]
        info = _information_es(a)
        physique = {"type": a["type"], "information": info, "famille": "ES", "code": a["code"],
                    "type_logique": "EBOOL" if a["nature"] in ("ET", "ST") else "INT", "unite": "",
                    "es": a["nature"], "alarme": False, "presence": a["presence"], "option": option, "statut": "À valider",
                    "remarque": "Ajouté par la décision A1 du 23/11/2026 (bibliothèque V1).", "organe": "", "source": "", "logique": ""}
        if (a["type"], f"ES_{a['code']}") in SUFFIXES_ES:
            physique["suffixe_es"] = SUFFIXES_ES[(a["type"], f"ES_{a['code']}")]
        signaux.append(physique)
        existants.add(cle)
        produites = []
        for tele in [k.strip() for k in a["tele"].split("/") if "_" in k]:
            famille, code = tele.split("_", 1)
            if (a["type"], famille, code) in existants:
                continue
            signaux.append({"type": a["type"], "information": INFORMATIONS_SUPERVISION.get((a["type"], tele), info),
                            "famille": famille, "code": code,
                            "type_logique": "REAL" if famille in ("TM", "TR", "RTR") else "DINT" if famille == "CP" else "BOOL",
                            "unite": UNITES.get((a["type"], tele), ""), "es": "Interne",
                            "alarme": famille == "TS" and (code.startswith("DEF") or (a["type"], tele) in ALARMES_SECURITE),
                            "presence": "Règle", "option": "", "statut": "À valider",
                            "remarque": "Ajouté par la décision A1 du 23/11/2026 (bibliothèque V1).",
                            "organe": "", "source": "" if famille == "RTR" else f"ES_{a['code']}", "logique": ""})
            existants.add((a["type"], famille, code))
            if famille != "RTR":
                produites.append(tele)
        if produites:
            cibles = ", ".join(f"{k.split('_', 1)[0]} {_minuscule(INFORMATIONS_SUPERVISION.get((a['type'], k), info))}" for k in produites)
            regles.append({"id": _id_regle(regles, a["type"]), "type": a["type"], "libelle": f"{a['libelle']} → {cibles}",
                           "si": [f"ES_{a['code']}"], "propose": produites, "mode": "auto", "logique": "", "gouvernance": "relation documentaire"})
        ajoutes.append(a["id"])
    return ajoutes, ignores


def _id_regle(regles, type_):
    numero = 1 + max([int(r["id"].split("-")[1]) for r in regles if r["type"] == type_ and r["id"].split("-")[1].isdigit()] or [0])
    return f"{type_}-{numero:02d}"


def appliquer_revue(candidat) -> list:
    """Corrections de la revue de cohérence sur l'ensemble du candidat (signaux existants compris) : alarmes des
    catégories sécurité/défaut, types (désignation, famille), défauts capteur des entrées analogiques. Renvoie le journal."""
    cat = candidat["catalogue"]
    signaux, regles = cat["signaux"], cat["regles"]
    journal = []
    for s in signaux:
        if (s["type"], f"{s['famille']}_{s['code']}") in ALARMES_SECURITE and not s.get("alarme"):
            s["alarme"] = True
            journal.append(f"{s['type']}.{s['famille']}_{s['code']} : en alarme (catégorie sécurité/défaut).")
    for t in cat["types"]:
        for champ, valeur in TYPES_CORRIGES.get(t["code"], {}).items():
            if t.get(champ) != valeur:
                t[champ] = valeur
                journal.append(f"Type {t['code']} : {champ} « {valeur} ».")
    modele = next((s for s in signaux if (s["type"], s["famille"], s["code"]) == ("PT", "TS", "DEF")), {})
    for type_, entree, defaut, information in DEFAUTS_CAPTEUR:
        cles = {f"{s['famille']}_{s['code']}" for s in signaux if s["type"] == type_}
        if entree not in cles or defaut in cles:
            continue
        famille, code = defaut.split("_", 1)
        rang = max(i for i, s in enumerate(signaux) if s["type"] == type_) + 1
        signaux.insert(rang, {"type": type_, "information": information, "famille": famille, "code": code, "type_logique": "BOOL",
                              "unite": "", "es": "Interne", "alarme": True, "presence": "Règle", "option": "", "statut": "À valider",
                              "remarque": "Ajouté par la revue de cohérence A1 (défaut capteur des entrées analogiques, comme PT, LT, FT, AT).",
                              "organe": "", "source": "", "logique": modele.get("logique", "")})
        regles.append({"id": _id_regle(regles, type_), "type": type_, "libelle": "Entrée analogique → défaut capteur",
                       "si": [entree], "propose": [defaut], "mode": "auto", "logique": "", "gouvernance": "suggestion optionnelle"})
        journal.append(f"{type_}.{defaut} : défaut capteur proposé par {entree} (alarme).")
    return journal


# --- Décisions de l'utilisateur du 06/12/2026 (validation/referentiel/decision_2026-12-06.json) -------------------------
MOTIF_0612 = "Décision du 06/12/2026 : FREQ → FRQ et TEMP → TMP (abréviations harmonisées)."
REMARQUE_0612 = "Ajouté par la décision du 06/12/2026 (défaut capteur optionnel de la mesure analogique)."


def _sans_precision(information: str) -> str:
    return re.sub(r"\s*\([^()]*\)\s*$", "", information).strip()


def appliquer_decisions_0612(candidat, decision) -> tuple[list, list]:
    """Unités au choix, renommages FREQ/TEMP (avec correspondances pour l'adoption contrôlée), défauts capteur
    optionnels et libellés courts. Renvoie (journal, renommages appliqués)."""
    cat = candidat["catalogue"]
    signaux, regles = cat["signaux"], cat["regles"]
    journal, renommes = [], []
    for r in decision["renommages"]["cles"]:
        t, ancienne, nouvelle = r["type"], r["ancienne"], r["nouvelle"]
        s = next((x for x in signaux if x["type"] == t and f"{x['famille']}_{x['code']}" == ancienne), None)
        if s is None or any(x["type"] == t and f"{x['famille']}_{x['code']}" == nouvelle for x in signaux):
            journal.append(f"{t}.{ancienne} → {nouvelle} : non appliqué (clé absente ou nouvelle clé déjà prise).")
            continue
        s["code"] = nouvelle.split("_", 1)[1]
        for x in signaux:
            if x["type"] == t and x.get("source") == ancienne:
                x["source"] = nouvelle
        for g in regles:
            if g["type"] == t:
                for champ in ("si", "propose"):
                    g[champ] = [nouvelle if k == ancienne else k for k in g.get(champ, [])]
        candidat["modeles"].setdefault("correspondances", []).append(
            {"type": t, "ancienne": ancienne, "type_nouveau": t, "nouvelle": nouvelle, "motif": MOTIF_0612})
        renommes.append({"type": t, "ancienne": ancienne, "nouvelle": nouvelle})
        journal.append(f"{t}.{ancienne} → {t}.{nouvelle} (correspondance déclarée pour l'adoption contrôlée).")
    for ident, u in decision["unites"]["mesures"].items():
        t, cle = ident.split(".", 1)
        s = next(x for x in signaux if x["type"] == t and f"{x['famille']}_{x['code']}" == cle)
        s["unite"], s["unites_possibles"] = u["defaut"], list(u["possibles"])
        journal.append(f"{ident} : unité « {u['defaut'] or 'à choisir par équipement'} », possibles "
                       + ", ".join(u["possibles"]) + " (saisie libre acceptée, aucune conversion).")
    modele = next((s for s in signaux if (s["type"], s["famille"], s["code"]) == ("PT", "TS", "DEF")), {})
    for a in decision["defauts_capteur"]["ajouts"]:
        t, entree, defaut = a["type"], a["entree"], a["cle"]
        cles = {f"{s['famille']}_{s['code']}" for s in signaux if s["type"] == t}
        if entree not in cles or defaut in cles:
            journal.append(f"{t}.{defaut} : non ajouté ({entree} absente ou clé déjà prise).")
            continue
        famille, code = defaut.split("_", 1)
        rang = max(i for i, s in enumerate(signaux) if s["type"] == t) + 1
        signaux.insert(rang, {"type": t, "information": a["information"], "famille": famille, "code": code,
                              "type_logique": "BOOL", "unite": "", "es": "Interne", "alarme": True, "presence": "Règle",
                              "option": "", "statut": "À valider", "remarque": REMARQUE_0612, "organe": "", "source": "",
                              "logique": modele.get("logique", "")})
        regles.append({"id": _id_regle(regles, t), "type": t, "libelle": f"Entrée analogique {entree} → défaut capteur (optionnel)",
                       "si": [entree], "propose": [defaut], "mode": "proposition", "logique": "",
                       "gouvernance": "suggestion optionnelle"})
        journal.append(f"{t}.{defaut} « {a['information']} » : proposé (jamais retenu d'office) quand {entree} est retenue.")
    for s in signaux:                       # libellé court déduit, jamais de troncature : l'information reste complète
        if s["famille"] != "ES" and len(s["information"]) > LONGUEUR_MAX_SUPERVISION and not s.get("libelle_court"):
            court = _sans_precision(s["information"])
            if court and court != s["information"]:
                s["libelle_court"] = court
                journal.append(f"{s['type']}.{s['famille']}_{s['code']} : libellé court « {court} » (information complète conservée).")
    return journal, renommes


def construire():
    """(donnees du candidat, rapport) : renommages approuvés appliqués à une COPIE du référentiel livré."""
    decision = json.loads(DECISION.read_text(encoding="utf-8"))
    refuses = set(decision["renommages_refuses"])
    catalogue = json.loads((RACINE / "validation/referentiel/avant_a1/catalogue_defaut.json").read_text(encoding="utf-8"))
    modeles = json.loads((RACINE / "validation/referentiel/avant_a1/referentiel_modeles.json").read_text(encoding="utf-8"))
    cat, sig, _, bibliotheque, _ = apercu_a1._donnees()
    apercu = apercu_a1.calculer()
    candidat = {"catalogue": copy.deepcopy(catalogue), "modeles": copy.deepcopy(modeles)}
    signaux = candidat["catalogue"]["signaux"]
    appliques, ecarts, exceptions_d4 = [], [], []
    for r in apercu["renommages"]:
        ident = f"{r['type']}.{r['nature']}.{r['code_actuel']}"
        if ident in refuses:
            continue
        s = next(x for x in signaux if (x["type"], x["es"], x["code"]) == (r["type"], r["nature"], r["code_actuel"]))
        lib = next((b for b in bibliotheque.values() if (b["Type"], b["Nature"], b["Code"]) == (r["type"], r["nature"], r["code_propose"])), None)
        tele = (lib or {}).get("Télétransmission") or ""
        cles = [k.strip() for k in tele.split("/") if "_" in k] or [f"{s['famille']}_{r['code_propose']}"]
        ok = True
        for nouvelle in cles:                                   # ex. « TR_TAU / RTR_TAU » : la sortie et son retour suivent
            famille_nouvelle, code_nouveau = nouvelle.split("_", 1)
            cible = next((x for x in signaux if (x["type"], x["famille"], x["code"]) == (r["type"], famille_nouvelle, r["code_actuel"])
                          and (x["es"] == r["nature"] or x["es"] == "Interne")), None)
            if cible is None:
                ecarts.append(f"{ident} : aucun signal du catalogue pour la clé {nouvelle} (non appliqué, à examiner).")
                ok = False
                break
        if not ok:
            continue
        for nouvelle in cles:
            famille_nouvelle = nouvelle.split("_", 1)[0]
            cible = next(x for x in signaux if (x["type"], x["famille"], x["code"]) == (r["type"], famille_nouvelle, r["code_actuel"])
                         and (x["es"] == r["nature"] or x["es"] == "Interne"))
            ancienne = f"{cible['famille']}_{cible['code']}"
            cible["code"] = code_nouveau_de(nouvelle)
            if cible["es"] == r["nature"]:                       # E/S physique : le nom physique suit la bibliothèque V1
                attendu = r["physique_propose"].split("_", 2)[2]
                if suffixe_physique(cible) != attendu:
                    cible["suffixe_es"] = attendu                # exception D4 décidée le 23/11/2026 (CONS_TAU, CONS_FRQ)
                    exceptions_d4.append({"ident": ident, "cle": nouvelle, "suffixe_es": attendu})
            appliques.append({"ident": ident, "type": r["type"], "nature": cible["es"], "ancienne": ancienne, "nouvelle": nouvelle,
                              "physique_propose": r["physique_propose"] if cible["es"] == r["nature"] else "—"})
    ajoutes, ignores = appliquer_ajouts(candidat, apercu, bibliotheque, set(decision.get("ajouts_refuses", {}))) if decision.get("ajouts_approuves") == "tous" else ([], [])
    ecarts += ignores
    revue = appliquer_revue(candidat)
    renommes = {(a["type"], a["ancienne"]): a["nouvelle"] for a in appliques}
    for s2 in signaux:                                          # un signal peut citer sa source physique par sa clé
        if s2.get("source"):
            s2["source"] = renommes.get((s2["type"], s2["source"]), s2["source"])
    for regle in candidat["catalogue"]["regles"]:           # les règles citent les signaux par leur clé FAMILLE_CODE
        for champ in ("si", "propose"):
            regle[champ] = [renommes.get((regle["type"], k), k) for k in regle.get(champ, [])]
    for a in appliques:
        candidat["modeles"].setdefault("correspondances", []).append(
            {"type": a["type"], "ancienne": a["ancienne"], "type_nouveau": a["type"], "nouvelle": a["nouvelle"], "motif": MOTIF})
    decision_0612 = json.loads(DECISION_0612.read_text(encoding="utf-8"))
    journal_0612, renommes_0612 = appliquer_decisions_0612(candidat, decision_0612)
    approuves = len({a["ident"] for a in appliques})
    candidat["catalogue"]["version"] = (f"{catalogue['version']} + A1 ({approuves} renommages approuvés, {len(appliques)} clés renommées"
                                        + (f", {len(ajoutes)} ajouts)" if ajoutes else ")") + " + décisions du 06/12/2026")
    physiques_divergents = []
    for a in appliques:
        if a["physique_propose"] == "—" or a["nouvelle"].split("_", 1)[0] == "RTR":
            continue
        signal = next(x for x in signaux if x["type"] == a["type"] and x["es"] == a["nature"] and f"{x['famille']}_{x['code']}" == a["nouvelle"])
        attendu = a["physique_propose"].split("_", 2)[2]
        if suffixe_physique(signal) != attendu:
            physiques_divergents.append({"ident": a["ident"], "candidat": suffixe_physique(signal), "bibliotheque": attendu,
                                         "cause": "suffixe_es explicite (décision D4)" if signal.get("suffixe_es") else "autre"})
    return candidat, {"appliques": appliques, "ecarts": ecarts, "exceptions_d4": exceptions_d4, "physiques_divergents": physiques_divergents, "refuses": sorted(refuses), "decision": decision,
                      "ajoutes": ajoutes, "ajouts_non_appliques": len(apercu["ajouts"]) - len(ajoutes), "revue": revue,
                      "decision_0612": decision_0612, "journal_0612": journal_0612, "renommes_0612": renommes_0612}


def controler(candidat) -> dict:
    """Contrôles du dépôt de référentiel, unicité des clés par type et nom physique attendu après renommage."""
    from genvar.modele import suffixe_physique
    from genvar.referentiel_depot import Depot
    with tempfile.TemporaryDirectory(prefix="ogias-a1-") as tmp:
        controles = Depot(tmp).controler(candidat)
    doublons = []
    vues = set()
    for s in candidat["catalogue"]["signaux"]:
        cle = (s["type"], s["famille"], s["code"])
        if cle in vues:
            doublons.append(f"{s['type']}.{s['famille']}_{s['code']}")
        vues.add(cle)
    physiques = {(s["type"], s["es"], s["code"]): suffixe_physique(s) for s in candidat["catalogue"]["signaux"]}
    return {"erreurs": controles["erreurs"], "alertes": controles["alertes"], "doublons": doublons, "physiques": physiques}


def _rapport(candidat, rapport, c) -> str:
    l = ["# Brouillon A1 : renommages approuvés", "",
         "Généré par `outils/brouillon_a1.py` : ne pas modifier à la main. **Publié le 23/11/2026** (autorisation de l'utilisateur) : "
         "`genvar/data/` reprend ce candidat ; l'état d'avant est conservé dans `validation/referentiel/avant_a1/`. Aucun ouvrage n'est touché.", "",
         f"- Clés de signaux renommées dans le candidat : **{len(rapport['appliques'])}** (pour les 38 renommages approuvés sur 57 ; refusés : {len(rapport['refuses'])}).",
         f"- Ajouts : **{len(rapport['ajoutes'])} appliqués** (« Ajouts : tous approuvés »), {rapport['ajouts_non_appliques']} refusé(s) (`TT.EA.TMP.2`, sonde PT100 : la température se mesure en 4-20 mA ou 0-10 V).",
         f"- Contrôles du dépôt de référentiel : {len(c['erreurs'])} erreur(s), {len(c['alertes'])} alerte(s) ; "
         f"{len(c['doublons'])} clé(s) en double.", "",
         "## Renommages appliqués", "", "| Type | Nature | Clé actuelle → nouvelle | Nom physique après renommage (exemple) |", "| --- | --- | --- | --- |"]
    for a in rapport["appliques"]:
        l.append(f"| {a['type']} | {a['nature']} | `{a['ancienne']}` → `{a['nouvelle']}` | `{a['physique_propose']}` |")
    if rapport["ajoutes"]:
        l += ["", "## Ajouts appliqués", "",
              "Chaque E/S est un signal physique (`ES_…`) avec son information de télétransmission et une règle documentaire ; tout est au "
              "statut « À valider » (unités, échelles et logiques à renseigner). Une présence « Option » sans variante crée une option "
              "portant le libellé de l'E/S. Les types AB, CE, CG, DG, FI et UV sont créés.", "", ", ".join(f"`{x}`" for x in rapport["ajoutes"])]
    l += ["", "## Revue de cohérence (06/12/2026)", "",
          f"Version publiée : « {candidat['catalogue']['version']} ».", "",
          "- Chaque information de télétransmission ajoutée cite son E/S (`source`) : le point physique porte sa variable.",
          f"- Informations de supervision reformulées ({len(INFORMATIONS_SUPERVISION)}) ; une E/S dont « libellé (précision) » dépasse "
          f"{LONGUEUR_MAX_INFORMATION} caractères prend la précision seule (plus explicite ; aucun texte tronqué).",
          "- Unités : " + ", ".join(f"{t}.{k} {u}" for (t, k), u in UNITES.items()) + " ; FI.TM_PRE_DIF, UV.TM_INT_UV et DG.TM_VAL : "
          "voir les décisions du 06/12/2026.",
          "- Suffixes d'E/S : " + ", ".join(f"{t}.{k} `{v}`" for (t, k), v in SUFFIXES_ES.items()) + ".",
          "- Options : " + " ; ".join(f"{t} " + ", ".join(f"« {a} » → « {b} »" for a, b in m.items()) for t, m in OPTIONS_RENOMMEES.items()) + "."]
    l += [f"- {x}" for x in rapport.get("revue", [])]
    d = rapport["decision_0612"]
    l += ["", "## Décisions du 06/12/2026", "", "Source : `validation/referentiel/decision_2026-12-06.json` "
          "(`decision_a1.json` n'est pas modifiée).", "",
          f"- Unités : {d['unites']['principe']}", f"- Renommages : {d['renommages']['principe']}",
          f"- Défauts capteur : {d['defauts_capteur']['principe']}", f"- Libellés : {d['libelles']['principe']}", "",
          "Vocabulaire des défauts et alarmes :", ""]
    l += [f"- **{k}** : {v}." for k, v in d["defauts_capteur"]["vocabulaire"].items()]
    l += ["", "Appliqué :", ""] + [f"- {x}" for x in rapport["journal_0612"]]
    l += ["", "## Renommages refusés (conservés tels quels)", "", ", ".join(f"`{x}`" for x in rapport["refuses"]), ""]
    if rapport["exceptions_d4"]:
        l += ["## Exceptions D4 décidées le 23/11/2026", "",
              "Le nom physique de la bibliothèque V1 diffère du code fonctionnel : il est porté par `suffixe_es`.", "",
              "| Renommage | Clé fonctionnelle | Suffixe d'E/S |", "| --- | --- | --- |"]
        l += [f"| `{x['ident']}` | `{x['cle']}` | `{x['suffixe_es']}` |" for x in rapport["exceptions_d4"]] + [""]
    if rapport["physiques_divergents"]:
        l += ["## Noms physiques qui restent différents de la bibliothèque", "",
              "Le renommage change la clé fonctionnelle ; le nom de l'E/S physique garde son suffixe explicite (`suffixe_es`, décision D4). "
              "La bibliothèque V1 proposait un autre suffixe : à confirmer.", "", "| Renommage | Suffixe physique du candidat | Suffixe de la bibliothèque |", "| --- | --- | --- |"]
        l += [f"| `{x['ident']}` | `{x['candidat']}` | `{x['bibliotheque']}` |" for x in rapport["physiques_divergents"]] + [""]
    if rapport["ecarts"]:
        l += ["## À examiner", ""] + [f"- {x}" for x in rapport["ecarts"]] + [""]
    if c["erreurs"]:
        l += ["## Erreurs de contrôle", ""] + [f"- {x}" for x in c["erreurs"][:30]] + [""]
    l += ["## Effet sur les ouvrages", "",
          "Chaque renommage est déclaré dans les **correspondances** du référentiel : à l'adoption d'une révision par un ouvrage "
          "existant (action volontaire, ligne à ligne, avec sauvegarde), adresses %MW, voies et commentaires sont reportés de "
          "l'ancienne clé vers la nouvelle (tests/test_brouillon_a1.py). Les nouveaux ouvrages utilisent directement les nouveaux codes.", ""]
    return "\n".join(l)


def main(argv) -> int:
    candidat, rapport = construire()
    c = controler(candidat)
    textes = {"catalogue_defaut.json": json.dumps(candidat["catalogue"], ensure_ascii=False, indent=1) + "\n",
              "referentiel_modeles.json": json.dumps(candidat["modeles"], ensure_ascii=False, indent=1) + "\n",
              "RAPPORT.md": _rapport(candidat, rapport, c)}
    if "--verifier" in argv:
        for nom, texte in textes.items():
            f = SORTIE / nom
            if not f.is_file() or f.read_text(encoding="utf-8") != texte:
                print(f"{nom} n'est plus à jour : py outils/brouillon_a1.py")
                return 1
        return 0
    SORTIE.mkdir(parents=True, exist_ok=True)
    for nom, texte in textes.items():
        (SORTIE / nom).write_text(texte, encoding="utf-8", newline="\n")
    print(f"Écrit : {SORTIE} ({len(rapport['appliques'])} renommages, {len(c['erreurs'])} erreur(s), {len(c['alertes'])} alerte(s))")
    return 1 if c["erreurs"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
