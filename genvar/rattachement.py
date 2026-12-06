"""Rattachement d'un ouvrage à un référentiel (lot 2 du référentiel par client, docs/ARCHITECTURE_REFERENTIELS.md).

Un ouvrage est explicitement associé à UN référentiel du registre (genvar/referentiels.py) et à une révision publiée :
sa RÉFÉRENCE (`Ouvrage.referentiel`) note l'identifiant stable du référentiel, le numéro de la révision publiée et son
empreinte. Il garde, comme avant, sa copie figée (catalogue_snapshot, modeles_snapshot) : la référence dit d'où vient
cette copie, elle ne la remplace pas.

- Un ouvrage antérieur au lot 2 n'a pas de référence : il est lu comme rattaché à l'Atelier, révision inconnue. Son
  fichier n'est jamais réécrit par la seule ouverture.
- L'Atelier se lit exactement comme avant (Depot(), Catalogue.charger(), modeles.charger()), sans accès au registre.
  Un autre référentiel passe par le registre ; il n'emprunte jamais le socle ni un autre référentiel.
- Le changement de référentiel d'un ouvrage existant passe par la MIGRATION CONTRÔLÉE (`analyser`) : écarts,
  blocages, aperçu, confirmation, sauvegarde ; duplication par défaut quand l'ouvrage a des livrables ou des essais.

Ce module ne contient aucune règle de génération : il choisit seulement le référentiel lu par la session.
"""
from __future__ import annotations

import copy
from datetime import datetime, timezone

from . import chemins
from .catalogue import Catalogue
from .referentiel_depot import Depot, DepotRefuse, auteur_par_defaut, empreinte
from .session import RegleMetier

ATELIER = chemins.REFERENTIEL_DEFAUT
NOM_ATELIER = "Atelier (par défaut)"


# ---------------------------------------------------------------------------------------------- lecture du registre
def ident_de(ouvrage) -> str:
    """Identifiant du référentiel de l'ouvrage ; « atelier » pour un ouvrage sans référence (antérieur au lot 2)."""
    ref = getattr(ouvrage, "referentiel", None) or {}
    return str(ref.get("ident") or ATELIER)


def _registre():
    from .referentiels import Registre
    return Registre()


def entree(ident: str) -> dict:
    """Entrée du registre (copie). L'Atelier est décrit sans lire le registre (comportement d'avant)."""
    if ident == ATELIER:
        return {"ident": ATELIER, "nom": NOM_ATELIER, "statut": "actif", "client": ""}
    from .referentiels import RegistreRefuse
    try:
        return _registre().obtenir(ident)
    except RegistreRefuse as exc:
        raise RegleMetier(f"Référentiel « {ident} » inconnu de ce poste : l'ouvrage ne peut pas être rattaché à un "
                          "autre référentiel en silence (importez-le ou migrez l'ouvrage).") from exc


def exiger_choisissable(ident: str) -> dict:
    """Référentiel proposable pour un NOUVEL ouvrage (ou une migration) : inscrit et actif."""
    if ident == ATELIER:
        return entree(ident)
    from .referentiels import RegistreRefuse
    try:
        return _registre().exiger_choisissable(ident)
    except RegistreRefuse as exc:
        raise RegleMetier(str(exc)) from exc


def depot(ident: str) -> Depot:
    """Dépôt versionné du référentiel : Depot() pour l'Atelier (inchangé), celui du registre pour un autre."""
    if ident == ATELIER:
        return Depot()
    entree(ident)
    return _registre().depot_de(ident)


def charger(ident: str):
    """(catalogue, modèles) en service du référentiel `ident`, et rien d'autre (isolation)."""
    from . import modeles as _modeles
    if ident == ATELIER:
        return Catalogue.charger(), _modeles.charger()
    entree(ident)
    reg = _registre()
    try:
        return reg.catalogue_de(ident), reg.modeles_de(ident)
    except (OSError, ValueError) as exc:
        raise RegleMetier(f"Référentiel « {ident} » illisible : {exc}") from exc


def catalogue_dict(cat) -> dict:
    return {"version": cat.version, "types": cat.types, "signaux": cat.signaux, "regles": cat.regles}


def _meme_catalogue(a: dict, b: dict) -> bool:
    return all(a.get(k, [] if k != "version" else "") == b.get(k, [] if k != "version" else "")
               for k in ("version", "types", "signaux", "regles"))


def revision_publiee(dep: Depot) -> dict:
    """Dernière révision publiée : {"revision": n | None, "empreinte"}. Sans cycle de révisions (Atelier vierge),
    `revision` vaut None et l'empreinte est celle du référentiel en service (socle livré)."""
    h = dep.head()
    if h is not None:
        return {"revision": int(h["revision"]), "empreinte": h.get("empreinte", "")}
    return {"revision": None, "empreinte": empreinte(dep.publie())}


def revision_du_catalogue(dep: Depot, cat, tete_seulement: bool = True) -> dict:
    """Révision publiée dont le catalogue est exactement `cat` : la tête, puis (si `tete_seulement` est faux) les plus
    anciennes. {"revision": None, "empreinte": ""} si aucune ne correspond (adoption partielle, catalogue modifié)."""
    voulu = catalogue_dict(cat)
    tete = revision_publiee(dep)
    if tete["revision"] is None:
        return tete if _meme_catalogue(dep.publie()["catalogue"], voulu) else {"revision": None, "empreinte": ""}
    for r in dep.revisions()[:1 if tete_seulement else None]:
        try:
            d = dep.revision(r["numero"])
        except DepotRefuse:
            continue
        if _meme_catalogue(d["donnees"]["catalogue"], voulu):
            return {"revision": int(d["numero"]), "empreinte": d.get("empreinte", "")}
    return {"revision": None, "empreinte": ""}


def reference(ident: str, nom: str, rev: dict, **autres) -> dict:
    """Référence mémorisée dans l'ouvrage (champ `Ouvrage.referentiel`)."""
    return {"ident": ident, "nom": nom, "revision": rev.get("revision"), "empreinte": rev.get("empreinte", ""),
            "le": datetime.now(timezone.utc).isoformat(timespec="seconds"), **autres}


def reference_effective(ouvrage) -> dict:
    """Référence de l'ouvrage telle qu'elle est lue : la sienne, ou « Atelier, révision inconnue » (implicite)."""
    ref = getattr(ouvrage, "referentiel", None) or {}
    if not ref:
        return {"ident": ATELIER, "nom": NOM_ATELIER, "revision": None, "empreinte": "", "implicite": True}
    return {**copy.deepcopy(ref), "implicite": False}


def verifier(ouvrage, dep: Depot) -> list[str]:
    """Anomalies de la référence de l'ouvrage (lecture seule) : révision absente, révision altérée, empreinte qui ne
    correspond plus. Un ouvrage sans référence explicite n'a rien à vérifier."""
    ref = getattr(ouvrage, "referentiel", None) or {}
    if not ref or ref.get("revision") is None:
        return []
    n = int(ref["revision"])
    try:
        r = dep.revision(n)
    except DepotRefuse as exc:
        return [f"Révision R{n:04d} du référentiel « {ref.get('nom') or ref.get('ident')} » : {exc}"]
    if ref.get("empreinte") and r.get("empreinte") != ref["empreinte"]:
        return [f"Révision R{n:04d} du référentiel « {ref.get('nom') or ref.get('ident')} » : empreinte différente de "
                "celle notée dans l'ouvrage (révision modifiée ou référentiel d'un autre poste)."]
    return []


def entree_journal(action: str, detail: str, **autres) -> dict:
    """Entrée du journal de l'ouvrage (`journal_referentiel`) pour une association, une adoption ou une migration."""
    return {"le": datetime.now(timezone.utc).isoformat(timespec="seconds"), "par": auteur_par_defaut(),
            "action": action, "profil": "", "version": None, "equipement": "", "ident_eq": "", "detail": detail,
            "sauvegarde": "", **autres}


# ---------------------------------------------------------------------------------------------- migration contrôlée
def donnees_protegees(ouvrage) -> dict:
    """Ce qui rend la duplication préférable au changement en place : livrables exportés (ou historique d'export
    inconnu), indices livrés, essais reportés, affectations ou matériel validés."""
    essais = sum(1 for r in (ouvrage.essais or {}).values() if isinstance(r, dict)
                 for x in r.values() if isinstance(x, dict) and x.get("resultat"))
    affectations = sum(len(e.validees) for e in ouvrage.equipements)
    return {"livrables_exportes": ouvrage.deja_exporte is not False, "indices_livres": len(ouvrage.indices or []),
            "essais": essais, "affectations_validees": affectations, "materiel_valide": bool(ouvrage.materiel_valide)}


def _charte(briques) -> dict | None:
    from . import charte
    c = (briques or {}).get("charte")
    if c is None or "ouvrage" not in c or charte.est_ogias(c):
        return None                                   # charte OGIAS (ou structure d'avant les chartes réglables)
    return {k: v for k, v in c.items() if k not in ("ident", "nom", "cree_le")}


def analyser(session, cible: str, standard: str = "") -> dict:
    """Analyse préalable du passage de l'ouvrage de la session vers le référentiel `cible` (rien n'est modifié).

    Réutilise l'aperçu d'adoption (genvar/adoption.py) : types absents, clés retirées porteuses de données, renommages
    par les correspondances déclarées dans le référentiel cible, écrasements. Ajoute la charte et le plan d'adressage
    du standard cible, les modèles figés, et la voie par défaut (duplication si l'ouvrage a des livrables ou des
    essais)."""
    from . import adoption, standards
    from .modele import modele_fige
    o = session.ouvrage
    source = ident_de(o)
    if not cible or not isinstance(cible, str):
        raise RegleMetier("Choisissez le référentiel cible.")
    if cible == source:
        raise RegleMetier("L'ouvrage est déjà rattaché à ce référentiel : rien à migrer (utilisez l'adoption).")
    e_cible = exiger_choisissable(cible)
    cat_b, mod_b = charger(cible)
    dep_b = depot(cible)
    rev_b = revision_publiee(dep_b)
    apercu = adoption.apercu(o, session.catalogue, cat_b, mod_b.get("correspondances", []))
    blocages: list[str] = []
    avertissements: list[str] = []
    for x in apercu:
        blocages += [f"{b}" for b in x["bloquants"]]
    renommages = [{"type": x["type"], **r} for x in apercu for r in x["renommages"]]
    figes = sorted({e.modele for e in o.equipements if modele_fige(o, e)})
    for nom in figes:
        types_renommes = {r["type"] for r in renommages if r["ancienne"] != r["nouvelle"]}
        eqs = [e for e in o.equipements if e.modele == nom]
        if any(e.type in types_renommes for e in eqs):
            blocages.append(f"Modèle figé « {nom} » : ses clés ne suivent pas le catalogue, une migration de clé dédiée "
                            "est nécessaire.")
        if nom not in mod_b.get("modeles", {}):
            avertissements.append(f"Modèle figé « {nom} » absent du référentiel cible : la copie figée de l'ouvrage est "
                                  "conservée telle quelle.")
    st_cible = None
    if standard:
        st_cible = standards.trouver(standard)
        if st_cible is None or st_cible.get("statut") != "actif":
            raise RegleMetier("Standard cible introuvable ou archivé : choisissez-en un autre.")
        if standards.referentiel_du_standard(st_cible) != cible:
            blocages.append(f"Le standard « {st_cible['nom']} » désigne un autre référentiel que la cible.")
        if _charte(st_cible["briques"]) != _charte((o.standard or {}).get("briques")):
            blocages.append(f"Charte de nommage du standard « {st_cible['nom']} » différente de celle de l'ouvrage : les "
                            "repères changeraient. Aucun repère n'est modifié par une migration.")
        for ecart in standards.ecarts(o, st_cible["briques"]):
            if not ecart.startswith("Référentiel"):
                avertissements.append(f"{ecart} : réglage de l'ouvrage conservé (adresses validées inchangées).")
    elif o.standard and standards.referentiel_du_standard(o.standard) != cible:
        avertissements.append(f"Le standard de l'ouvrage (« {o.standard.get('nom', '')} ») désigne un autre "
                              "référentiel : choisissez un standard du référentiel cible pour garder la cohérence.")
    proteges = donnees_protegees(o)
    protege = bool(proteges["livrables_exportes"] or proteges["indices_livres"] or proteges["essais"]
                   or proteges["affectations_validees"] or proteges["materiel_valide"])
    if protege:
        avertissements.append("L'ouvrage a des livrables exportés (ou un historique d'export inconnu), des essais ou "
                              "des affectations validées : la duplication vers le nouveau référentiel est la voie par "
                              "défaut ; le changement en place exige une confirmation renforcée.")
    ref_a = reference_effective(o)
    resultat = {
        "source": {"ident": source, "nom": ref_a.get("nom") or entree(source)["nom"], "revision": ref_a.get("revision")},
        "cible": {"ident": cible, "nom": e_cible["nom"], **rev_b},
        "standard_cible": ({"ident": st_cible["ident"], "nom": st_cible["nom"], "version": st_cible["version"]}
                           if st_cible else None),
        "types": apercu, "renommages": renommages, "blocages": sorted(set(blocages)),
        "avertissements": avertissements, "donnees_protegees": proteges, "protege": protege,
        "voie_par_defaut": "duplication" if protege else "en_place",
        "equipements_a_revalider": sorted(o.repere(e) for e in o.equipements
                                          if e.type in {x["type"] for x in apercu}),
    }
    resultat["migrable"] = not resultat["blocages"]
    resultat["empreinte"] = empreinte({"analyse": {k: v for k, v in resultat.items()},
                                       "ouvrage": o.vers_dict(), "catalogue": catalogue_dict(session.catalogue),
                                       "cible": catalogue_dict(cat_b)})
    return resultat
