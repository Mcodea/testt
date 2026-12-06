"""Décisions de l'utilisateur du 06/12/2026 sur le référentiel (validation/referentiel/decision_2026-12-06.json) :
unités au choix par équipement, renommages FREQ → FRQ et TEMP → TMP par l'adoption contrôlée, défauts capteur
optionnels (DG, VV, FV), libellé court sans troncature silencieuse."""
import json
import os
import tempfile
import unittest
from pathlib import Path

from genvar.catalogue import Catalogue
from genvar.modele import Equipement, libelle_propose
from genvar.referentiel_depot import DepotRefuse, editer
from genvar.session import RegleMetier, Session

RACINE = Path(__file__).resolve().parents[1]
LIVRE = RACINE / "genvar" / "data"
AVANT = RACINE / "validation" / "referentiel" / "avant_a1"
DECISION = RACINE / "validation" / "referentiel" / "decision_2026-12-06.json"


def _signaux():
    cat = json.loads((LIVRE / "catalogue_defaut.json").read_text(encoding="utf-8"))
    return cat, {(s["type"], f"{s['famille']}_{s['code']}"): s for s in cat["signaux"]}


class _Dossier(unittest.TestCase):
    def setUp(self):
        self.ancien = os.environ.get("SOREP_DATA_DIR")
        self.dossier = tempfile.mkdtemp()
        os.environ["SOREP_DATA_DIR"] = self.dossier

    def tearDown(self):
        if self.ancien is None:
            os.environ.pop("SOREP_DATA_DIR", None)
        else:
            os.environ["SOREP_DATA_DIR"] = self.ancien

    def session(self, catalogue=LIVRE / "catalogue_defaut.json"):
        s = Session(Catalogue.charger(catalogue))
        s.nouveau(False)
        s.definir("lieu", "XTST")
        s.definir("code_ouvrage", "RV")
        s.ouvrage.numero_ouvrage = "01"
        s.ajouter_sous_ensemble("00")
        return s


class TestReferentiel(unittest.TestCase):
    def test_decision_datee_et_decision_a1_inchangee(self):
        d = json.loads(DECISION.read_text(encoding="utf-8"))
        self.assertEqual(d["date"], "2026-12-06")
        a1 = json.loads((RACINE / "validation/referentiel/decision_a1.json").read_text(encoding="utf-8"))
        self.assertEqual(a1["date"], "2026-11-23")

    def test_unites_possibles_et_defauts(self):
        _, sig = _signaux()
        self.assertEqual((sig[("FI", "TM_PRE_DIF")]["unite"], sig[("FI", "TM_PRE_DIF")]["unites_possibles"]),
                         ("bar", ["bar", "mbar", "Pa", "kPa"]))
        self.assertEqual((sig[("UV", "TM_INT_UV")]["unite"], sig[("UV", "TM_INT_UV")]["unites_possibles"]),
                         ("W/m²", ["W/m²", "mW/cm²", "%"]))
        self.assertEqual((sig[("DG", "TM_VAL")]["unite"], sig[("DG", "TM_VAL")]["unites_possibles"]),
                         ("", ["ppm", "% LIE", "% vol"]))

    def test_plus_aucune_cle_freq_ni_temp_et_correspondances(self):
        cat, sig = _signaux()
        for s in cat["signaux"]:
            self.assertNotIn("FREQ", s["code"], s)
            self.assertNotIn("TEMP", s["code"], s)
        for r in cat["regles"]:
            for k in r["si"] + r["propose"]:
                self.assertFalse("FREQ" in k or "TEMP" in k, (r["id"], k))
        for cle in [("PM", "TM_FRQ"), ("PM", "TR_FRQ"), ("PM", "RTR_FRQ"), ("TT", "TM_TMP")]:
            self.assertIn(cle, sig)
        modeles = json.loads((LIVRE / "referentiel_modeles.json").read_text(encoding="utf-8"))
        corr = {(c["type"], c["ancienne"]): c["nouvelle"] for c in modeles["correspondances"]
                if c["motif"].startswith("Décision du 06/12/2026")}
        self.assertEqual(corr, {("PM", "TM_FREQ"): "TM_FRQ", ("PM", "TR_FREQ"): "TR_FRQ",
                                ("PM", "RTR_FREQ"): "RTR_FRQ", ("TT", "TM_TEMP"): "TM_TMP"})

    def test_defauts_capteur_optionnels_et_distincts(self):
        cat, sig = _signaux()
        for t, cle, entree in (("DG", "TS_DEF_CAPT", "ES_VAL"), ("VV", "TS_DEF_CAPT_FRQ", "ES_FRQ"),
                               ("VV", "TS_DEF_CAPT_INT", "ES_INT"), ("FV", "TS_DEF_CAPT", "ES_POS")):
            s = sig[(t, cle)]
            self.assertTrue(s["information"].startswith("Défaut capteur"), s)
            self.assertNotEqual(s["information"], sig[(t, "TS_DEF")]["information"])   # défaut équipement distinct
            self.assertEqual((s["presence"], s["alarme"]), ("Règle", True))
            regles = [r for r in cat["regles"] if r["type"] == t and cle in r["propose"]]
            self.assertEqual([(r["si"], r["mode"], r["gouvernance"]) for r in regles],
                             [([entree], "proposition", "suggestion optionnelle")])

    def test_libelles_complets_et_libelle_court(self):
        _, sig = _signaux()
        for k in ("ES_IMP", "ES_DEF", "ES_SENS"):           # rien n'est raccourci dans le référentiel central
            self.assertIn("(si sortie", sig[("FT", k)]["information"])
        mv = sig[("MV", "TS_DEFMNV")]
        self.assertEqual((mv["information"], mv["libelle_court"]), ("Défaut de manœuvre (commande sans effet)", "Défaut de manœuvre"))
        self.assertEqual(Catalogue.charger(LIVRE / "catalogue_defaut.json").anomalies(), [])


class TestControleDuCatalogue(unittest.TestCase):
    def setUp(self):
        self.cat = Catalogue.charger(LIVRE / "catalogue_defaut.json")
        self.sig = next(s for s in self.cat.signaux if (s["type"], s["famille"], s["code"]) == ("FI", "TM", "PRE_DIF"))

    def test_unites_possibles_controlees(self):
        for valeur, motif in ((["bar", "bar"], "deux fois"), ("bar", "liste"), ([""], "liste"), (["mbar", "Pa"], "absente")):
            self.sig["unites_possibles"] = valeur
            self.assertTrue(any(motif in m for m in self.cat.anomalies()), valeur)
        ts = next(s for s in self.cat.signaux if s["type"] == "FI" and s["famille"] == "TS")
        self.sig["unites_possibles"] = ["bar"]
        ts["unites_possibles"] = ["bar"]
        self.assertTrue(any("valeur numérique" in m for m in self.cat.anomalies()))

    def test_libelle_court_controle(self):
        self.sig["libelle_court"] = self.sig["information"] + " plus long"
        self.assertTrue(any("libellé court" in m for m in self.cat.anomalies()))

    def test_edition_dans_le_brouillon(self):
        donnees = {"catalogue": json.loads((LIVRE / "catalogue_defaut.json").read_text(encoding="utf-8")), "modeles": {}}
        d, _ = editer(donnees, "modifier_signal", "DG.TM_VAL", {"unites_possibles": "ppm ; % LIE", "libelle_court": "Gaz"})
        s = next(x for x in d["catalogue"]["signaux"] if (x["type"], x["famille"], x["code"]) == ("DG", "TM", "VAL"))
        self.assertEqual((s["unites_possibles"], s["libelle_court"]), (["ppm", "% LIE"], "Gaz"))
        d, _ = editer(d, "modifier_signal", "DG.TM_VAL", {"libelle_court": ""})
        s = next(x for x in d["catalogue"]["signaux"] if (x["type"], x["famille"], x["code"]) == ("DG", "TM", "VAL"))
        self.assertNotIn("libelle_court", s)
        with self.assertRaises(DepotRefuse):
            editer(d, "modifier_signal", "DG.TM_VAL", {"inconnu": 1})


class TestUniteParEquipement(_Dossier):
    def test_choix_dans_la_liste_ou_libre_sans_conversion(self):
        s = self.session()
        dg = s.ajouter_equipement(Equipement("00", "DG", "01", options=["Mesure de concentration"]))
        fi = s.ajouter_equipement(Equipement("00", "FI", "01", options=["Pression différentielle"]))
        unites = {v.nom: v.unite for v in s.variables()}
        self.assertEqual(unites["TM_RV01DG01_VAL"], "")
        self.assertEqual(unites["TM_RV01FI01_PRE_DIF"], "bar")
        self.assertIn("R-VAR-12", {a.code for a in s.anomalies() if a.ident_eq == dg.ident})
        self.assertNotIn("R-VAR-12", {a.code for a in s.anomalies() if a.ident_eq == fi.ident})
        r = s.choisir_unite(dg.ident, "TM_VAL", "% LIE")
        self.assertEqual((r["unite"], r["hors_liste"]), ("% LIE", False))
        self.assertEqual({v.nom: v.unite for v in s.variables()}["TM_RV01DG01_VAL"], "% LIE")
        self.assertNotIn("R-VAR-12", {a.code for a in s.anomalies() if a.ident_eq == dg.ident})
        self.assertTrue(s.choisir_unite(fi.ident, "TM_PRE_DIF", "mmCE")["hors_liste"])   # saisie libre acceptée
        s.choisir_unite(fi.ident, "TM_PRE_DIF", "")                                     # retour à l'unité du référentiel
        self.assertEqual({v.nom: v.unite for v in s.variables()}["TM_RV01FI01_PRE_DIF"], "bar")
        with self.assertRaises(RegleMetier):
            s.choisir_unite(fi.ident, "TS_COLMAT", "bar")                               # pas d'unité au choix
        with self.assertRaises(RegleMetier):
            s.choisir_unite(fi.ident, "TM_PRE_DIF", "x" * 25)

    def test_echelle_et_unite_coherentes_aucune_valeur_convertie(self):
        s = self.session()
        fi = s.ajouter_equipement(Equipement("00", "FI", "01", options=["Pression différentielle"]))
        echelle = {"signal_min": 4, "signal_max": 20, "phys_min": 0, "phys_max": 500}
        with self.assertRaisesRegex(RegleMetier, "aucune valeur n'est convertie"):
            s.definir_analogique(fi.ident, "ES_PRE_DIF", dict(echelle, unite="mbar"))     # mesure en bar
        s.choisir_unite(fi.ident, "TM_PRE_DIF", "mbar")
        d = s.definir_analogique(fi.ident, "ES_PRE_DIF", dict(echelle, unite="mbar"))
        self.assertEqual((d["phys_max"], d["unite"]), (500.0, "mbar"))
        with self.assertRaisesRegex(RegleMetier, "modifiez d'abord l'échelle"):
            s.choisir_unite(fi.ident, "TM_PRE_DIF", "bar")
        self.assertEqual(fi.es_meta["ES_PRE_DIF"]["analogique"]["phys_max"], 500.0)
        # Détecteur de gaz sans unité : l'échelle saisie fixe l'unité de la mesure
        dg = s.ajouter_equipement(Equipement("00", "DG", "01", options=["Mesure de concentration"]))
        s.definir_analogique(dg.ident, "ES_VAL", dict(echelle, unite="ppm"))
        self.assertEqual(dg.unites_mesure, {"TM_VAL": "ppm"})


class TestDefautCapteurOptionnel(_Dossier):
    def test_propose_jamais_retenu_d_office(self):
        s = self.session()
        vv = s.ajouter_equipement(Equipement("00", "VV", "01", options=["Retour de fréquence"]))
        noms = {v.nom for v in s.variables()}
        self.assertIn("TM_RV01VV01_FRQ", noms)
        self.assertNotIn("TS_RV01VV01_DEF_CAPT_FRQ", noms)
        self.assertNotIn("TS_RV01VV01_DEF_CAPT_INT", noms)                 # ES_INT non retenue : rien proposé
        s.decider_propositions(vv.ident, "retenir")
        noms = {v.nom for v in s.variables()}
        self.assertIn("TS_RV01VV01_DEF_CAPT_FRQ", noms)
        self.assertNotIn("TS_RV01VV01_DEF_CAPT_INT", noms)


class TestLibelleSansTroncature(unittest.TestCase):
    def test_libelle_court_puis_texte_complet(self):
        long = "Défaut thermique du moteur principal (relais de protection)"
        self.assertEqual(libelle_propose("PM01", long, 40), f"PM01 — {long}")            # jamais tronqué
        self.assertEqual(libelle_propose("PM01", long, 40, "Défaut thermique"), "PM01 — Défaut thermique")
        self.assertEqual(libelle_propose("PM01", long, 40, "x" * 40), f"PM01 — {long}")  # libellé court trop long
        self.assertEqual(libelle_propose("PM01", long, None, "Défaut thermique"), f"PM01 — {long}")


class TestAdoptionDesRenommages(_Dossier):
    """Un ouvrage enregistré avec les anciennes clés s'ouvre inchangé ; l'adoption contrôlée liste les renommages et
    reporte adresses, voies et commentaires."""

    def test_ouvrage_ancien_inchange_puis_adoption(self):
        s = self.session(AVANT / "catalogue_defaut.json")                 # référentiel figé d'avant (clés FREQ, TEMP)
        pm = s.ajouter_equipement(Equipement("00", "PM", "01", options=["Variateur"]))
        tt = s.ajouter_equipement(Equipement("00", "TT", "01"))
        for eq in (pm, tt):
            s.decider_propositions(eq.ident, "retenir")
        props, _ = s.plan()
        s.appliquer(props)
        pm.commentaires["TM_FREQ"] = "fréquence saisie"
        pm.adresses_es["TM_FREQ"] = "%IW0.2.1"
        tt.commentaires["TM_TEMP"] = "température saisie"
        avant = {v.nom: (v.adresse, v.commentaire, v.adresse_es) for v in s.variables()}
        self.assertIn("TR_RV01PM01_FREQ", avant)
        chemin = os.path.join(self.dossier, "ancien.ouvrage.json")
        s.enregistrer(chemin)
        octets = Path(chemin).read_bytes()

        s2 = Session(Catalogue.charger(LIVRE / "catalogue_defaut.json"))        # référentiel publié (FRQ, TMP)
        s2.ouvrir(chemin)
        self.assertEqual({v.nom: (v.adresse, v.commentaire, v.adresse_es) for v in s2.variables()}, avant)
        self.assertEqual(Path(chemin).read_bytes(), octets)                        # aucun renommage silencieux

        apercu = {x["type"]: x for x in s2.apercu_adoption()}
        renommes = {(t, r["ancienne"], r["nouvelle"]) for t in ("PM", "TT") for r in apercu[t]["renommages"]}
        for cle in [("PM", "TM_FREQ", "TM_FRQ"), ("PM", "TR_FREQ", "TR_FRQ"), ("PM", "RTR_FREQ", "RTR_FRQ"),
                    ("TT", "TM_TEMP", "TM_TMP")]:
            self.assertIn(cle, renommes)
        with self.assertRaises(RegleMetier):
            s2.adopter_referentiel(["PM", "TT"])                                  # confirmation exigée
        s2.adopter_referentiel(["PM", "TT"], renommages_confirmes=True)
        self.assertTrue(s2.sauvegarde_adoption and os.path.isfile(s2.sauvegarde_adoption))
        apres = {v.nom: (v.adresse, v.commentaire, v.adresse_es) for v in s2.variables()}
        for ancien, nouveau in (("TM_RV01PM01_FREQ", "TM_RV01PM01_FRQ"), ("TR_RV01PM01_FREQ", "TR_RV01PM01_FRQ"),
                                ("RTR_RV01PM01_FREQ", "RTR_RV01PM01_FRQ"), ("TM_RV01TT01_TEMP", "TM_RV01TT01_TMP")):
            self.assertNotIn(ancien, apres)
            self.assertEqual(apres[nouveau][0], avant[ancien][0])                   # adresse %MW conservée
            self.assertEqual(apres[nouveau][1], avant[ancien][1])                   # commentaire conservé
        self.assertEqual(apres["TM_RV01PM01_FRQ"][2], "%IW0.2.1")              # voie conservée
        self.assertEqual(sorted(a for a, _, _ in apres.values() if a), sorted(a for a, _, _ in avant.values() if a))
        s2.annuler_adoption()                                                       # retour arrière
        self.assertEqual({v.nom: (v.adresse, v.commentaire, v.adresse_es) for v in s2.variables()}, avant)


if __name__ == "__main__":
    unittest.main()
