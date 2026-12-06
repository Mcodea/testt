"""Non-régression des défauts du moteur métier relevés par la revue (scénarios t3 à t18)."""
import copy

import pytest

from genvar import chemins
from genvar.adoption import _renommer, controler_correspondances, noms
from genvar.catalogue import Catalogue
from genvar.modele import (Equipement, VariableExistante, _mot, catalogue_pour_equipement, controler,
                           libelle_propose, signaux_retenus)
from genvar.session import RegleMetier, Session

MODELE_PM = "Groupe de pompage de station"


@pytest.fixture
def s(tmp_path, monkeypatch):
    monkeypatch.setenv("SOREP_DATA_DIR", str(tmp_path))
    s = Session(Catalogue.charger(chemins.fichier_catalogue_origine()))
    s.nouveau(False)
    s.definir("lieu", "XTST"); s.definir("code_ouvrage", "RV"); s.ouvrage.numero_ouvrage = "01"
    s.ajouter_sous_ensemble("00")
    return s


def _eq(s, type_, numero="01", **kw):
    eq = s.ajouter_equipement(Equipement("00", type_, numero, **kw))
    s.decider_propositions(eq.ident, "retenir")
    return eq


# ---------------------------------------------------------------- 1. adoption et modèle figé (t3)
def test_adoption_referentiel_ne_renomme_pas_un_equipement_a_modele_fige(s):
    eq = _eq(s, "PM", modele=MODELE_PM)
    snap = s.ouvrage.modeles_snapshot[MODELE_PM]
    s.catalogue = copy.deepcopy(s._catalogue_commun)
    for lst in (s.catalogue.signaux, snap["signaux"]):          # état ancien : ES_DEF_TH s'appelait ES_DEFTH
        for x in lst:
            if x.get("type", "PM") == "PM" and x["famille"] == "ES" and x["code"] == "DEF_TH":
                x["code"] = "DEFTH"
            if x.get("source") == "ES_DEF_TH":
                x["source"] = "ES_DEFTH"
    eq.adresses_es["ES_DEFTH"] = "%IW0.3.0"
    s.adopter_referentiel(["PM"], renommages_confirmes=True)
    assert eq.adresses_es == {"ES_DEFTH": "%IW0.3.0"}             # la copie figée garde ses clés
    assert [(p.cle, p.adresse) for p in s.points() if p.cle == "ES_DEFTH"] == [("ES_DEFTH", "%IW0.3.0")]


# ---------------------------------------------------------------- 2. orphelines d'un modèle figé (t16)
def test_plan_reserve_les_orphelines_du_catalogue_propre_a_l_equipement(s):
    eq = _eq(s, "PM", modele=MODELE_PM)
    glob = {f"{x['famille']}_{x['code']}" for x, _ in signaux_retenus(s.catalogue, eq)}
    props, _ = s.plan(); s.appliquer(props)
    v = next(v for v in s.variables() if v.famille == "TS" and v.cle in glob)
    snap = s.ouvrage.modeles_snapshot[MODELE_PM]
    snap["signaux"] = [x for x in snap["signaux"] if f"{x['famille']}_{x['code']}" != v.cle]
    assert s.adresses_orphelines(eq) == {v.cle: v.adresse}
    _eq(s, "GA")
    props, _ = s.plan()
    assert not [p for p in props if p.adresse == v.adresse]


# ---------------------------------------------------------------- 3. projet existant (t6)
def test_projet_existant_memoire_historique_occupee_avant_le_calcul(s):
    _eq(s, "GA")
    s.ouvrage.mode = "Existant"
    s.ouvrage.existantes.append(VariableExistante("HIST1", "INT", "%MW1000"))
    s.ouvrage.existantes.append(VariableExistante("HIST2", "DINT", "%MW1002"))   # occupe 1002-1003
    s.ouvrage.existantes.append(VariableExistante("HIST3", "BOOL", "%MW1004.3"))
    s.ouvrage.disponibilite_verifiee = True
    plan = s.plan_adressage()
    assert not plan.conflits
    auto = [a for a in plan.affectations if a.niveau == "automate"]
    assert auto and all(a.etat == "proposée" for a in auto)
    mots = {_mot(a.proposee)[0] for a in auto}
    assert not mots & {1000, 1002, 1003, 1004}                  # 2e mot du DINT, mot d'un bit historique


# ---------------------------------------------------------------- 4. contrôle après application filtré (t7)
def test_controle_apres_application_filtre_par_niveaux(s):
    for n in ("01", "02"):
        _eq(s, "GA", n)
    props, _ = s.plan(); s.appliquer(props)
    _eq(s, "GA", "03")
    s.declarer_protocole(True, -1500)
    plan = s.plan_adressage()
    assert any(n == "teletransmission" for n, _ in plan.conflits)
    compte = s.appliquer_adressage(plan.empreinte)
    assert compte["automate"] == 2


# ---------------------------------------------------------------- 5. saisie manuelle et occupation commune (t4, t5)
def test_saisie_manuelle_refusee_dans_une_plage_reservee(s):
    _eq(s, "GA")
    s.ajouter_reservation("memoire", "%MW1000-%MW1010", "réserve client")
    v = next(v for v in s.variables() if v.famille == "TS")
    with pytest.raises(RegleMetier, match="réserv"):
        s.definir_adresses(v.ident_eq, v.cle, adresse="%MW1005.0")
    props, _ = s.plan()
    assert all(_mot(p.adresse)[0] > 1010 for p in props if p.variable.famille == "TS")


def test_saisie_manuelle_ne_reprend_pas_une_adresse_conservee(s):
    eq = _eq(s, "GA")
    props, _ = s.plan(); s.appliquer(props)
    v = [v for v in s.variables() if v.famille == "TS"]
    eq.exclus.append(v[0].cle)
    with pytest.raises(RegleMetier, match="réservée pour"):
        s.definir_adresses(eq.ident, v[1].cle, adresse=v[0].adresse)


# ---------------------------------------------------------------- 6. E/S passée « via source » (t14)
def test_es_meta_et_noms_suivent_le_passage_a_une_es_source(s):
    s.catalogue = copy.deepcopy(s._catalogue_commun)
    s.catalogue.signaux = [x for x in s.catalogue.signaux
                           if not (x["type"] == "AB" and x["famille"] == "ES" and x["code"] == "PRE")]
    for x in s.catalogue.signaux:
        if x["type"] == "AB" and x["famille"] == "TM" and x["code"] == "PRE":
            x["es"] = "EA"; x.pop("source", None); x["presence"] = "Par défaut"
    s.catalogue.regles = [r for r in s.catalogue.regles
                          if not (r.get("type") == "AB" and "TM_PRE" in r.get("propose", []))]
    eq = _eq(s, "AB")
    s.definir_es(eq.ident, "TM_PRE", adresse="%IW0.3.0", designation="Pression ballon", validee=True)
    s.definir_analogique(eq.ident, "TM_PRE", {"signal_min": 0, "signal_max": 10, "signal_type": "tension",
                                              "phys_min": 0, "phys_max": 16, "unite": "bar"})
    ab = next(x for x in s.apercu_adoption() if x["type"] == "AB")
    assert not ab["renommages"]                                 # même nom physique EA_<repère>_PRE
    s.adopter_referentiel(["AB"])
    p = next(p for p in s.points() if p.cle == "ES_PRE")
    assert (p.adresse, p.designation, p.analogique.get("signal_type")) == ("%IW0.3.0", "Pression ballon", "tension")


def test_noms_physique_via_la_source():
    src = {"type": "AB", "famille": "ES", "code": "PRE", "es": "EA"}
    tm = {"type": "AB", "famille": "TM", "code": "PRE", "es": "Interne", "source": "ES_PRE"}
    assert noms(tm, {"ES_PRE": src}) == ("EA_<repère>_PRE", "TM_<repère>_PRE")
    assert noms(tm) == ("", "TM_<repère>_PRE")


# ---------------------------------------------------------------- 7. ajout d'E/S (t8, t18)
@pytest.mark.parametrize("cle, point", [("DEF_TH", "EA"), ("CMD_MA", "ST")])
def test_ajouter_es_refuse_une_cle_du_referentiel(s, cle, point):
    eq = _eq(s, "PM")
    if cle == "DEF_TH":
        s.retirer_es(eq.ident, "ES_DEF_TH")
    exclus = list(eq.exclus)
    with pytest.raises(RegleMetier, match="référentiel"):
        s.ajouter_es(eq.ident, point, cle, "Ajout")
    assert eq.exclus == exclus and not eq.ajouts


def test_ajouter_es_ne_touche_pas_aux_exclusions(s):
    eq = _eq(s, "PM")
    eq.exclus.append("ES_PROPRE")
    s.ajouter_es(eq.ident, "ET", "PROPRE", "E/S propre")
    assert "ES_PROPRE" in eq.exclus


# ---------------------------------------------------------------- 8. collision de nom physique d'un modèle (t10)
def test_modele_refuse_une_collision_de_nom_physique(s):
    champs = {"famille": "CP", "code": "MA", "information": "Comptage marche", "es": "ET",
              "presence": "Par défaut", "type_logique": "DINT"}
    with pytest.raises(RegleMetier, match="nom physique"):
        s.ajouter_signal_modele(MODELE_PM, champs)
    s.ajouter_signal_modele(MODELE_PM, dict(champs, suffixe_es="CPT_MA"))
    m = s.modeles["modeles"][MODELE_PM]
    assert next(x for x in m["signaux"] if x["code"] == "MA" and x["famille"] == "CP")["suffixe_es"] == "CPT_MA"
    s.valider_modele(MODELE_PM)


def test_verifier_signaux_modele_signale_la_collision():
    from genvar.modeles import verifier_signaux_modele
    signaux = [{"type": "PM", "famille": "ES", "code": "MA", "information": "Marche", "es": "ET",
                "presence": "Par défaut", "type_logique": "EBOOL"},
               {"type": "PM", "famille": "CP", "code": "MA", "information": "Comptage", "es": "ET",
                "presence": "Par défaut", "type_logique": "DINT"}]
    assert any("nom physique" in e for e in verifier_signaux_modele(signaux, "PM"))


# ---------------------------------------------------------------- 9. correspondances et statut écarté (t17)
def test_correspondances_ignorent_les_signaux_ecartes(s):
    cat = copy.deepcopy(s._catalogue_commun)
    x = next(x for x in cat.signaux if x["type"] == "GA" and x["code"] == "INTR")
    y = dict(x, code="INTRUS"); cat.signaux.append(y); x["statut"] = "Écarté"
    corr = [{"type": "GA", "ancienne": "TS_INTR", "nouvelle": "TS_INTRUS"}]
    assert controler_correspondances(corr, cat) == []
    y["statut"] = "Écarté"; x["statut"] = "Validé"; x["code"] = "INTR2"
    assert any("absente" in e for e in controler_correspondances(corr, cat))


# ---------------------------------------------------------------- 10. renommage : ordre d'export et essais
def test_renommer_suit_ordre_export_et_essais(s):
    eq = _eq(s, "GA")
    eq.ordre_export = ["TS_PORTE", "TS_INTR"]
    s.ouvrage.essais = {"SAT": {f"{eq.ident}|TS_INTR": {"resultat": "Conforme"}}}
    _renommer(s.ouvrage, eq, "TS_INTR", "TS_INTRUS")
    assert eq.ordre_export == ["TS_PORTE", "TS_INTRUS"]
    assert list(s.ouvrage.essais["SAT"]) == [f"{eq.ident}|TS_INTRUS"]


# ---------------------------------------------------------------- 11. libellé TOPKAPI
def test_libelle_propose_tient_dans_la_limite():
    assert libelle_propose("GA01", "Intrusion", 40) == "GA01 — Intrusion"
    long = "Défaut thermique du moteur principal (relais de protection)"
    # Décision du 06/12/2026 : jamais de troncature silencieuse ; libellé court du référentiel, sinon texte complet (R-VAR-10)
    assert libelle_propose("PM01", long, 40) == f"PM01 — {long}"
    assert libelle_propose("PM01", long, 40, "Défaut thermique") == "PM01 — Défaut thermique"
    assert libelle_propose("PM01", "X" * 80, 40) == "PM01 — " + "X" * 80
    assert libelle_propose("PM01", long, None) == f"PM01 — {long}"


def test_libelles_generes_respectent_la_limite_topkapi(s):
    from genvar.outils import libelle_max
    _eq(s, "PM", modele=MODELE_PM)
    limite = libelle_max(s.ouvrage)
    assert limite
    assert all(len(v.libelle_topkapi) <= limite for v in s.variables())
    assert not [a for a in s.anomalies() if a.code == "R-VAR-10"]


# ---------------------------------------------------------------- 12. contrôles
def test_numero_00_refuse(s):
    eq = s.ajouter_equipement(Equipement("00", "GA", "01"))
    eq.numero = "00"
    assert any(a.code == "R-EQ-06" for a in controler(s.ouvrage, s.catalogue))


def test_decalage_negatif_signale_en_projet_existant(s):
    _eq(s, "GA")
    props, _ = s.plan(); s.appliquer(props)
    s.declarer_protocole(True, -1500)
    s.ouvrage.mode = "Existant"
    assert any(a.code == "R-TEL-02" for a in s.anomalies())


def test_catalogue_pour_equipement_inchange_sans_modele(s):
    eq = _eq(s, "GA")
    assert catalogue_pour_equipement(s.ouvrage, s.catalogue, eq) is s.catalogue
