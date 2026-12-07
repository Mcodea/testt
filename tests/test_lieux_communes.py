"""Régression de la liste des lieux, codification 4 caractères, migration sans perte.

Lot O1 (07/12/2026, outil ouvert) : une installation neuve ne propose plus les 15 communes d'un client mais un seul
lieu fictif d'exemple ; ces communes ne servent plus qu'à la compatibilité des installations existantes
(`COMMUNES_HISTORIQUES`). Les tests ci-dessous vérifient le même comportement (liste, repère, ajout, suppression,
migration, ancienne valeur) sur l'exemple ou sur un lieu ajouté explicitement ; le regroupement d'un lieu (ancienne
« régie » limitée à ESB / RESO / Autre) est désormais un texte libre.
"""
import json
import os
import tempfile
import unittest
from unittest.mock import patch
from sorep_web import referentiel_ouvrage as ref
from sorep_web.serveur import Application
from genvar.session import RegleMetier


class TestCommunes(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.p = patch.dict(os.environ, {"SOREP_DATA_DIR": self.tmp.name})
        self.p.start()

    def tearDown(self):
        self.p.stop()
        self.tmp.cleanup()

    def test_installation_neuve_lieu_exemple_et_liste_historique_intacte(self):
        lieux = ref.lire()["lieux"]
        self.assertEqual(lieux, [ref.LIEU_EXEMPLE])
        self.assertIn("exemple", lieux[0]["libelle"].lower())
        historiques = ref.COMMUNES_HISTORIQUES                 # compatibilité : 15 codes uniques de 4 lettres
        self.assertEqual(len(historiques), 15)
        self.assertEqual(len({x["code"] for x in historiques}), 15)
        self.assertTrue(all(len(x["code"]) == 4 and x["code"].isalpha() for x in historiques))
        self.assertEqual(next(x for x in historiques if x["libelle"] == "Morangis")["code"], "MRGS")

    def test_lieu_exemple_repere(self):
        app = Application()
        app.nouveau({"mode": "Neuf"})
        app.identifier_selection({"champ": "lieu", "valeur": "EXPL"})
        app.identifier_type({"code": "RV"})
        self.assertEqual(app.ouvrage({})["prefixe"], "EXPLRV")
        self.assertEqual(app.ouvrage({})["equipements"], [])

    def test_lieu_personnalise_rattache_a_un_regroupement_libre(self):
        result = ref.modifier("ajouter", "lieux", "ZZZZ", "Lieu complémentaire", regie="Secteur nord")
        self.assertIn({"code": "ZZZZ", "libelle": "Lieu complémentaire", "regie": "SECTEUR NORD"}, result["lieux"])
        result = ref.modifier("ajouter", "lieux", "ZZZY", "Lieu sans regroupement")
        self.assertIn({"code": "ZZZY", "libelle": "Lieu sans regroupement", "regie": "AUTRE"}, result["lieux"])
        with self.assertRaises(RegleMetier):
            ref.modifier("ajouter", "lieux", "TROP-LONG", "Lieu invalide")
        with self.assertRaises(RegleMetier):
            ref.modifier("ajouter", "lieux", "ABCD", "Lieu 2", regie="A;B")
        with self.assertRaises(RegleMetier):
            ref.modifier("ajouter", "lieux", "ABCD", "Lieu 2", regie="X" * 41)
        with self.assertRaises(RegleMetier):
            ref.modifier("ajouter", "lieux", "ABCD", "Lieu complémentaire")

    def test_migration_v1_ajoute_sans_remplacer(self):
        os.makedirs(os.path.dirname(ref.chemin()), exist_ok=True)
        with open(ref.chemin(), "w", encoding="utf8") as f:
            json.dump({"version":1, "lieux":[{"code":"MRGS", "libelle":"Morangis personnalisé"},
                                              {"code":"PRIV", "libelle":"Lieu propre"}]}, f)
        result=ref.lire()
        self.assertEqual(result["version"], ref.VERSION)
        self.assertEqual(len(result["lieux"]), 16)  # 14 lieux ajoutés et 2 conservés
        self.assertEqual(next(x for x in result["lieux"] if x["code"] == "MRGS")["libelle"], "Morangis personnalisé")
        self.assertIn("PRIV", {x["code"] for x in result["lieux"]})
        self.assertEqual(len(ref.lire()["lieux"]), 16)

    def test_une_suppression_ne_reapparait_pas(self):
        ref.modifier("supprimer", "lieux", ancien="EXPL")
        self.assertNotIn("EXPL", {x["code"] for x in ref.lire()["lieux"]})
        self.assertEqual(ref.lire()["lieux"], [])               # ni l'exemple, ni aucun lieu d'un client
        self.assertEqual(ref.lire()["version"], ref.VERSION)

    def test_ancienne_valeur_lieu_reste_dans_projet(self):
        ref.modifier("ajouter", "lieux", "ORLY", "Orly", regie="ESB")   # lieu déclaré par l'utilisateur
        app=Application()
        app.nouveau({"mode":"Neuf"})
        app.identifier_selection({"champ":"lieu", "valeur":"ORLY"})
        app.identifier_type({"code":"RV"})
        ref.modifier("modifier", "lieux", "ORLI", "Orly", ancien="ORLY", regie="ESB")
        self.assertEqual(app.ouvrage({})["identification"]["lieu"], "ORLY")
        self.assertEqual(app.ouvrage({})["prefixe"], "ORLYRV")
        with self.assertRaises(RegleMetier):
            app.identifier_selection({"champ":"lieu", "valeur":"ORLY"})

if __name__ == "__main__":
    unittest.main()
