"""Brouillon A1 : renommages approuvés le 23/11/2026, ajouts non appliqués, rien de publié."""
import copy
import importlib.util
import json
import os
import tempfile
import unittest
from pathlib import Path

from genvar.catalogue import Catalogue
from genvar.modele import Equipement, suffixe_physique
from genvar.referentiel_depot import Depot
from genvar.session import Session

RACINE = Path(__file__).resolve().parents[1]
LIVRE = RACINE / "genvar" / "data"
AVANT = RACINE / "validation" / "referentiel" / "avant_a1"


def _outil():
    spec = importlib.util.spec_from_file_location("brouillon_a1", RACINE / "outils" / "brouillon_a1.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestBrouillonA1(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.outil = _outil()
        cls.candidat, cls.rapport = cls.outil.construire()
        cls.livre = json.loads((AVANT / "catalogue_defaut.json").read_text(encoding="utf-8"))

    def test_candidat_a_jour(self):
        self.assertEqual(self.outil.main(["--verifier"]), 0, "py outils/brouillon_a1.py")

    def test_referentiel_livre_est_le_candidat_publie(self):
        """Publication autorisée le 23/11/2026 : le référentiel livré est exactement le candidat (renommages approuvés, sans ajout)."""
        for nom, cle in (("catalogue_defaut.json", "catalogue"), ("referentiel_modeles.json", "modeles")):
            self.assertEqual(json.loads((LIVRE / nom).read_text(encoding="utf-8")), self.candidat[cle], nom)
        self.assertIn("A1 (", json.loads((LIVRE / "catalogue_defaut.json").read_text(encoding="utf-8"))["version"])
        self.assertNotIn("A1 (", self.livre["version"])
        self.assertNotEqual(self.candidat["catalogue"]["signaux"], self.livre["signaux"])

    def test_ajouts_approuves_appliques_sauf_la_pt100_refusee(self):
        """« Ajouts : tous approuvés » : 48 sur 49 ; TT.EA.TMP.2 (sonde PT100) refusé par l'utilisateur le 23/11/2026."""
        self.assertEqual(len(self.rapport["ajoutes"]), 48)
        self.assertEqual(self.rapport["ajouts_non_appliques"], 1)
        self.assertNotIn("TT.EA.TMP.2", self.rapport["ajoutes"])
        self.assertEqual(self.rapport["ecarts"], [])
        types = {t["code"] for t in self.candidat["catalogue"]["types"]}
        self.assertTrue({"AB", "CE", "CG", "DG", "FI", "UV"} <= types)
        cles = {(s["type"], s["es"], s["code"]) for s in self.candidat["catalogue"]["signaux"]}
        for ident in self.rapport["ajoutes"]:
            type_, nature, code = ident.split(".", 2)
            self.assertIn((type_, nature, code), cles, ident)

    def test_ajouts_a_valider_sans_valeur_inventee(self):
        ajoutes = [s for s in self.candidat["catalogue"]["signaux"] if "décision A1 du 23/11/2026" in s["remarque"]]
        self.assertGreaterEqual(len(ajoutes), 48)
        for s in ajoutes:
            self.assertEqual(s["statut"], "À valider", s)
            attendue = self.outil.UNITES.get((s["type"], f"{s['famille']}_{s['code']}"), "")
            self.assertEqual(s["unite"], s.get("unites_possibles", [attendue])[0] if s["unite"] else attendue, s)

    def test_les_refus_gardent_leur_code_et_les_approbations_changent(self):
        actuels = {(s["type"], s["es"], s["code"]) for s in self.candidat["catalogue"]["signaux"]}
        refuses = self.rapport["decision"]["renommages_refuses"]
        self.assertEqual(len(refuses), 19)
        for ident in refuses:
            type_, nature, code = ident.split(".")
            self.assertIn((type_, nature, code), actuels, ident)
        for a in self.rapport["appliques"]:
            self.assertNotIn(a["ident"], refuses)
            self.assertIn((a["type"], a["nature"], a["nouvelle"].split("_", 1)[1]), actuels, a)
            self.assertNotIn((a["type"], a["nature"], a["ancienne"].split("_", 1)[1]), actuels, a)

    def test_aucun_ecart_et_exceptions_d4_decidees(self):
        self.assertEqual(self.rapport["ecarts"], [])
        self.assertEqual({x["ident"]: x["suffixe_es"] for x in self.rapport["exceptions_d4"]},
                         {"PD.SA.TAUX": "CONS_TAU", "PM.SA.CONS_FREQ": "CONS_FRQ"})

    def test_controles_du_depot_sans_erreur_ni_doublon_et_regles_a_jour(self):
        c = self.outil.controler(self.candidat)
        self.assertEqual(c["erreurs"], [])
        self.assertEqual(c["doublons"], [])
        cles = {(s["type"], f"{s['famille']}_{s['code']}") for s in self.candidat["catalogue"]["signaux"]}
        for r in self.candidat["catalogue"]["regles"]:
            for k in r["propose"]:
                if "*" not in k:                                   # « RTR_* » : motif générique, pas une clé
                    self.assertIn((r["type"], k), cles, (r["id"], k))

    def test_noms_physiques_conformes_a_la_bibliotheque(self):
        self.assertEqual(self.rapport["physiques_divergents"], [])
        for a in self.rapport["appliques"]:
            if a["physique_propose"] == "—" or a["nouvelle"].split("_", 1)[0] == "RTR":
                continue
            signal = next(s for s in self.candidat["catalogue"]["signaux"] if s["type"] == a["type"] and s["es"] == a["nature"]
                          and f"{s['famille']}_{s['code']}" == a["nouvelle"])
            self.assertEqual(suffixe_physique(signal), a["physique_propose"].split("_", 2)[2], a)

    def test_correspondances_declarees_pour_chaque_cle_renommee(self):
        declarees = {(c["type"], c["ancienne"], c["nouvelle"]) for c in self.candidat["modeles"]["correspondances"] if c.get("motif", "").startswith("A1")}
        voulues = {(a["type"], a["ancienne"], a["nouvelle"]) for a in self.rapport["appliques"]}
        self.assertEqual(declarees, voulues)


class TestRevueDeCoherence(unittest.TestCase):
    """Revue de cohérence du référentiel publié (06/12/2026)."""

    @classmethod
    def setUpClass(cls):
        cls.outil = _outil()
        cls.candidat, cls.rapport = cls.outil.construire()
        cls.signaux = {(s["type"], f"{s['famille']}_{s['code']}"): s for s in cls.candidat["catalogue"]["signaux"]}
        cls.types = {t["code"]: t for t in cls.candidat["catalogue"]["types"]}

    def test_version(self):
        self.assertTrue(self.candidat["catalogue"]["version"].endswith(
            " + A1 (38 renommages approuvés, 39 clés renommées, 48 ajouts) + décisions du 06/12/2026"))

    def test_chaque_information_ajoutee_cite_son_entree(self):
        exemples = {("FV", "TS_FER"): "ES_FDC_FER", ("FV", "TS_OUV"): "ES_FDC_OUV", ("CE", "CP_ENER"): "ES_IMP",
                    ("LT", "TS_NIV_TB"): "ES_NIV_TB"}
        for cle, source in exemples.items():
            self.assertEqual(self.signaux[cle]["source"], source, cle)
        regles = [r for r in self.candidat["catalogue"]["regles"] if r.get("gouvernance") == "relation documentaire"
                  and r["si"][0].startswith("ES_") and len(r["si"]) == 1]
        cites = 0
        for r in regles:
            for k in r["propose"]:
                s = self.signaux[(r["type"], k)]
                if "décision A1" in s["remarque"] and s["famille"] in ("TS", "CP"):
                    self.assertEqual(s["source"], r["si"][0], (r["id"], k))
                    cites += 1
        self.assertEqual(cites, 35)
        for r in self.candidat["catalogue"]["regles"]:
            self.assertNotIn("information associée", r["libelle"], r["id"])

    def test_alarmes_securite_et_defaut(self):
        for cle in [("CG", "TS_FUITE"), ("OU", "TS_INTRUS"), ("OU", "TS_PORTE"), ("LT", "TS_NIV_TB"), ("LT", "TS_NIV_TH"),
                    ("PD", "TS_NIV_TB"), ("FI", "TS_COLMAT"), ("AR", "TS_DEF_PARAF"), ("AR", "TS_DEF_VENT"), ("FT", "TS_DEF_EXT"),
                    ("AB", "TS_DEF"), ("FI", "TS_DEF"), ("UV", "TS_DEF_CAPT")]:
            self.assertTrue(self.signaux[cle]["alarme"], cle)

    def test_informations_courtes_et_sans_doublon(self):
        for s in self.candidat["catalogue"]["signaux"]:
            if "A1" in s["remarque"]:
                self.assertLessEqual(len(s["information"]), 40, s)
                if s["famille"] != "ES":
                    self.assertLessEqual(len(s["information"]), 31, s)
        for (t, k), info in self.outil.INFORMATIONS_SUPERVISION.items():
            self.assertEqual(self.signaux[(t, k)]["information"], info)
        for a, b in [(("LT", "TS_TB"), ("LT", "TS_NIV_TB")), (("FV", "TR_POS"), ("FV", "RTR_POS")),
                     (("VV", "TR_FRQ"), ("VV", "RTR_FRQ"))]:
            self.assertNotEqual(self.signaux[a]["information"], self.signaux[b]["information"])

    def test_unites(self):
        for cle, unite in {("AB", "TM_PRE"): "bar", ("FV", "TM_POS"): "%", ("FV", "TR_POS"): "%", ("FV", "RTR_POS"): "%",
                           ("VV", "TM_FRQ"): "Hz", ("VV", "TR_FRQ"): "Hz", ("VV", "RTR_FRQ"): "Hz", ("VV", "TM_INT"): "A",
                           ("CE", "CP_ENER"): "kWh", ("FI", "TM_PRE_DIF"): "bar", ("UV", "TM_INT_UV"): "W/m²",
                           ("DG", "TM_VAL"): ""}.items():                 # décisions du 06/12/2026 pour les trois dernières
            self.assertEqual(self.signaux[cle]["unite"], unite, cle)

    def test_noms_physiques_et_options(self):
        for cle, suffixe in {("UV", "ES_CMD_MA"): "MA", ("VV", "ES_CMD_MA"): "MA", ("PM", "ES_CMD_ACQ"): "ACQ",
                             ("VV", "ES_CMD_ACQ"): "ACQ", ("FV", "ES_FDC_FER"): "FER", ("FV", "ES_FDC_OUV"): "OUV",
                             ("FV", "ES_CONS_POS"): "POS"}.items():
            self.assertEqual(suffixe_physique(self.signaux[cle]), suffixe, cle)
        self.assertEqual(self.types["DG"]["options"], ["Mesure de concentration"])
        self.assertEqual(self.types["AB"]["options"], ["Compresseur", "Contacts de niveau"])
        self.assertEqual(self.types["VV"]["options"], ["Retour de fréquence", "Mesure d'intensité", "Commandé en câblé"])
        self.assertEqual(self.types["CE"]["famille_biblio"], "Électricité")
        self.assertEqual(self.types["CE"]["designation"], "Compteur d’énergie électrique")
        options = {(s["type"], s["option"]) for s in self.candidat["catalogue"]["signaux"] if s["option"]}
        for t in ("AB", "DG", "VV"):
            self.assertEqual({o for ty, o in options if ty == t}, set(self.types[t]["options"]), t)

    def test_domaines_du_referentiel_connus(self):
        from genvar.catalogue import DOMAINES
        self.assertIn("Traitement", DOMAINES)
        for t in self.candidat["catalogue"]["types"]:
            self.assertIn(t.get("domaine") or "Structure", DOMAINES, t["code"])


class TestPointPorteSaVariable(unittest.TestCase):
    """Sur un ouvrage généré, l'E/S physique ajoutée par A1 porte la variable de télétransmission qu'elle alimente."""

    def setUp(self):
        self.ancien = os.environ.get("SOREP_DATA_DIR")
        self.dossier = tempfile.mkdtemp()
        os.environ["SOREP_DATA_DIR"] = self.dossier

    def tearDown(self):
        if self.ancien is None:
            os.environ.pop("SOREP_DATA_DIR", None)
        else:
            os.environ["SOREP_DATA_DIR"] = self.ancien

    def test_point_et_porte_sa_variable(self):
        s = Session(Catalogue.charger(LIVRE / "catalogue_defaut.json"))
        s.nouveau(False)
        s.definir("lieu", "XTST")
        s.definir("code_ouvrage", "RV")
        s.ouvrage.numero_ouvrage = "01"
        s.ajouter_sous_ensemble("00")
        fv = s.ajouter_equipement(Equipement("00", "FV", "01", options=["Télécommandée"]))
        ce = s.ajouter_equipement(Equipement("00", "CE", "01"))
        for eq in (fv, ce):
            s.decider_propositions(eq.ident, "retenir")
        props, _ = s.plan()
        s.appliquer(props)
        points = {(p.ident_eq, p.cle): p for p in s.points()}
        variables = {(v.ident_eq, f"{v.famille}_{v.code}"): v for v in s.variables()}
        for eq, cle_es, cle, point in ((fv, "ES_FDC_FER", "TS_FER", "ET"), (fv, "ES_FDC_OUV", "TS_OUV", "ET"),
                                       (ce, "ES_IMP", "CP_ENER", "ET"), (fv, "ES_CONS_POS", "TR_POS", "SA")):
            p = points[(eq.ident, cle_es)]
            v = variables[(eq.ident, cle)]
            self.assertEqual(p.point, point)
            self.assertEqual(p.variable, v.nom, (eq.ident, cle_es))
            self.assertEqual(v.nom_es, p.nom)
        self.assertTrue(points[(fv.ident, "ES_FDC_FER")].nom.endswith("_FER"))
        self.assertFalse(points[(fv.ident, "ES_FDC_FER")].nom.endswith("_FDC_FER"))


class TestAdoptionDuCandidat(unittest.TestCase):
    """Un ouvrage existant adopte le candidat sans perdre ni adresse %MW, ni voie, ni commentaire."""

    def setUp(self):
        self.ancien = os.environ.get("SOREP_DATA_DIR")
        self.dossier = tempfile.mkdtemp()
        os.environ["SOREP_DATA_DIR"] = self.dossier

    def tearDown(self):
        if self.ancien is None:
            os.environ.pop("SOREP_DATA_DIR", None)
        else:
            os.environ["SOREP_DATA_DIR"] = self.ancien

    def test_adresses_voies_et_commentaires_reportes(self):
        candidat, _ = _outil().construire()
        s = Session(Catalogue.charger(AVANT / "catalogue_defaut.json"))   # ouvrage créé avant la publication
        s.nouveau(False)
        s.definir("lieu", "XTST")
        s.definir("code_ouvrage", "RV")
        s.ouvrage.numero_ouvrage = "01"
        s.ajouter_sous_ensemble("00")
        ar = s.ajouter_equipement(Equipement("00", "AR", "01", options=["Ventilation"]))
        s.decider_propositions(ar.ident, "retenir")
        props, _ = s.plan()
        s.appliquer(props)
        s.catalogue = copy.deepcopy(s._catalogue_commun)
        ar.adresses_es["TS_ISOL"] = "%I0.1.3"
        ar.commentaires["TS_ISOL"] = "commentaire saisi"
        avant = {v.nom: v.adresse for v in s.variables()}
        nom = next(n for n in avant if n.endswith("_ISOL"))
        # Le candidat devient le référentiel courant.
        catalogue, modeles = Depot.objets(candidat)
        s._catalogue_commun = catalogue
        s.modeles["correspondances"] = modeles["correspondances"]
        s.adopter_referentiel(["AR"], renommages_confirmes=True)
        apres = {v.nom: v for v in s.variables()}
        nouveau = nom[:-len("ISOL")] + "DEF_ISOL"
        self.assertIn(nouveau, apres)
        self.assertEqual(apres[nouveau].adresse, avant[nom])                 # %MW conservé
        self.assertEqual(apres[nouveau].adresse_es, "%I0.1.3")               # voie conservée
        self.assertEqual(ar.commentaires.get("TS_DEF_ISOL"), "commentaire saisi")
        self.assertEqual(sorted(v.adresse for v in apres.values() if v.adresse), sorted(a for a in avant.values() if a))


if __name__ == "__main__":
    unittest.main()
