"""Lot O6 (09/12/2026) : le lieu saisi par /api/definir est contrôlé en unicité comme un segment de charte."""
import os
import tempfile
import unittest
from unittest.mock import patch

IDENTIFICATION = {"lieu": "EXPL", "code_ouvrage": "RV", "numero_ouvrage": "01", "libelle": "Ouvrage fictif",
                  "automate": "", "localisation": "", "communication": "", "revision": "A"}


class TestLieuUnicite(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"SOREP_DATA_DIR": self.tmp.name})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def test_un_lieu_deja_employe_par_un_autre_ouvrage_est_refuse(self):
        from genvar.session import RegleMetier
        from sorep_web.serveur import Application
        app = Application()
        app.listes_ouvrage_action({"action": "ajouter", "groupe": "lieux", "code": "XTST", "libelle": "Lieu fictif"})
        app.nouveau({"mode": "Neuf"})
        app.fiche_ouvrage({"action": "creer", "identification": {**IDENTIFICATION, "lieu": "XTST"}})
        app.nouveau({"mode": "Neuf"})
        app.fiche_ouvrage({"action": "creer", "identification": IDENTIFICATION})
        with self.assertRaisesRegex(RegleMetier, "utilise déjà le code XTSTRV01"):
            app.definir({"champ": "lieu", "valeur": "XTST"})
        self.assertEqual(app.s.ouvrage.lieu, "EXPL")                       # rien n'a été modifié
        app.listes_ouvrage_action({"action": "ajouter", "groupe": "lieux", "code": "ABCD", "libelle": "Autre lieu"})
        app.definir({"champ": "lieu", "valeur": "ABCD"})                   # un lieu libre reste accepté
        self.assertEqual(app.s.ouvrage.lieu, "ABCD")

    def test_confirmation_quand_l_ouvrage_a_des_equipements(self):
        from genvar.session import RegleMetier
        from sorep_web.serveur import Application
        app = Application()
        app.listes_ouvrage_action({"action": "ajouter", "groupe": "lieux", "code": "ABCD", "libelle": "Autre lieu"})
        app.nouveau({"mode": "Neuf"})
        app.fiche_ouvrage({"action": "creer", "identification": IDENTIFICATION})
        app.ajouter_equipement({"se": "00", "type": "PM", "numero": "1"})
        with self.assertRaisesRegex(RegleMetier, "confirmation requise"):
            app.definir({"champ": "lieu", "valeur": "ABCD"})
        self.assertEqual(app.s.ouvrage.lieu, "EXPL")
        app.definir({"champ": "lieu", "valeur": "ABCD", "confirmer_changement": True})
        self.assertEqual(app.s.ouvrage.lieu, "ABCD")


if __name__ == "__main__":
    unittest.main()
