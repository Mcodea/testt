"""Lot O8 (09/12/2026) : référentiel et standards modifiables FACILEMENT — aller-retour Excel et édition dans OGIAS
(docs/AUDIT_OUVERTURE.md § 13).

Un standard s'exporte en un classeur (un onglet par brique), se modifie, puis se réimporte : contrôle complet (rien
n'est écrit en cas d'erreur, messages par onglet et ligne), aperçu des différences, application seulement confirmée ;
jamais d'écrasement silencieux ni de suppression implicite ; un standard publié et les ouvrages ne changent jamais
(nouvelle version ou nouveau standard, nouvelles briques). L'éditeur d'OGIAS passe par le même moteur.
"""
import base64
import hashlib
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import openpyxl

RACINE = Path(__file__).resolve().parents[1]


class AvecDossier(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"SOREP_DATA_DIR": self.tmp.name})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def app(self):
        from sorep_web.serveur import Application
        return Application()

    def exporter(self, app, ident="standard-initial"):
        nom, octets = app.exporter({"quoi": "standard", "ident": ident})
        chemin = os.path.join(self.tmp.name, nom)
        with open(chemin, "wb") as f:
            f.write(octets)
        return chemin

    @staticmethod
    def importer(app, chemin):
        with open(chemin, "rb") as f:
            contenu = base64.b64encode(f.read()).decode()
        return app.standards_action({"action": "importer_apercu", "nom": os.path.basename(chemin), "contenu": contenu})

    @staticmethod
    def modifier(chemin, onglet, cle, colonne, valeur):
        """Cellule `colonne` (1 = A) de la ligne dont la première cellule vaut `cle`, ou d'un numéro de ligne."""
        cl = openpyxl.load_workbook(chemin)
        ws = cl[onglet]
        rang = cle if isinstance(cle, int) else next(r for r in range(1, ws.max_row + 1) if ws.cell(r, 1).value == cle)
        ws.cell(rang, colonne).value = valeur
        cl.save(chemin)
        return rang

    def etat_disque(self):
        """Empreintes de tous les fichiers de données (rien ne doit changer sans application confirmée)."""
        sortie = {}
        for racine, _, fichiers in os.walk(self.tmp.name):
            for nom in fichiers:
                if nom.endswith(".xlsx") or nom.endswith(".log") or "journal" in nom:
                    continue
                with open(os.path.join(racine, nom), "rb") as f:
                    sortie[os.path.relpath(os.path.join(racine, nom), self.tmp.name)] = hashlib.sha256(f.read()).hexdigest()
        return sortie


# --- Aller-retour Excel --------------------------------------------------------------------------------------------

class TestAllerRetour(AvecDossier):
    def test_export_puis_relecture_sans_difference(self):
        app = self.app()
        chemin = self.exporter(app)
        noms = openpyxl.load_workbook(chemin).sheetnames
        for onglet in ("Lisez-moi", "Standard", "Format du repère", "Familles d'équipement", "Nommage des variables",
                       "Plan d'adressage", "Chaîne d'outils", "Listes de valeurs"):
            self.assertIn(onglet, noms)
        a = self.importer(app, chemin)
        self.assertEqual(a["erreurs"], [])
        self.assertEqual(a["differences"], [])
        self.assertFalse(a["integrable"])

    def test_listes_deroulantes_et_identifiants(self):
        app = self.app()
        ws = openpyxl.load_workbook(self.exporter(app))["Format du repère"]
        self.assertTrue(ws.data_validations.dataValidation)                 # listes déroulantes
        ids = [ws.cell(r, 1).value for r in range(1, ws.max_row + 1)]
        self.assertIn("ouvrage.lieu", ids)
        self.assertIn("equipement.equipement", ids)

    def test_modification_puis_nouvelle_version(self):
        from genvar import standards
        app = self.app()
        chemin = self.exporter(app)
        self.modifier(chemin, "Plan d'adressage", "TS", 3, 1989)
        self.modifier(chemin, "Standard", "Motif de la nouvelle version", 2, "Plages TS réduites")
        avant = self.etat_disque()
        a = self.importer(app, chemin)
        self.assertEqual(a["erreurs"], [])
        self.assertEqual([(d["objet"], d["action"]) for d in a["differences"]], [("plan d'adressage", "modification")])
        self.assertEqual(self.etat_disque(), avant)                          # l'aperçu n'écrit rien
        initial = standards.trouver("standard-initial")
        r = app.standards_action({"action": "appliquer_modifications", "empreinte": a["empreinte"], "confirmer": True,
                                  "mode": "nouveau", "nom": "Client O8", "motif": ""})
        nouveau = standards.trouver(r["ident"])
        self.assertEqual(nouveau["nom"], "Client O8")
        self.assertEqual(standards.trouver("standard-initial"), initial)      # le standard livré ne change pas
        plan = nouveau["briques"]["adressage"]
        self.assertIn(plan["ident"], [b["ident"] for b in standards.bibliotheque(app._perimetre())["adressage"]])
        self.assertEqual(plan["plages"]["TS"], [1000, 1989])
        self.assertEqual(plan["nom"], "Client O8 v1")
        # Relu après application : plus aucune différence avec le nouveau standard
        self.assertEqual(self.importer(app, self.exporter(app, r["ident"]))["differences"], [])

    def test_nouvelle_version_d_un_standard_du_client(self):
        from genvar import standards
        app = self.app()
        chemin = self.exporter(app)
        self.modifier(chemin, "Plan d'adressage", "TS", 3, 1989)
        a = self.importer(app, chemin)
        ident = app.standards_action({"action": "appliquer_modifications", "empreinte": a["empreinte"], "confirmer": True,
                                      "mode": "nouveau", "nom": "Client O8"})["ident"]
        chemin = self.exporter(app, ident)
        self.modifier(chemin, "Plan d'adressage", "TS", 3, 1979)
        a = self.importer(app, chemin)
        with self.assertRaisesRegex(Exception, "motif"):
            app.standards_action({"action": "appliquer_modifications", "empreinte": a["empreinte"], "confirmer": True,
                                  "mode": "version", "motif": ""})
        a = self.importer(app, chemin)
        app.standards_action({"action": "appliquer_modifications", "empreinte": a["empreinte"], "confirmer": True,
                              "mode": "version", "motif": "Plages TS réduites encore"})
        s = standards.trouver(ident)
        self.assertEqual(s["version"], 2)
        self.assertEqual(s["historique"][-1]["motif"], "Plages TS réduites encore")


# --- Erreurs par onglet et ligne, aucune écriture -----------------------------------------------------------------

class TestErreurs(AvecDossier):
    def test_erreur_par_onglet_et_ligne_sans_ecriture(self):
        app = self.app()
        chemin = self.exporter(app)
        rang = self.modifier(chemin, "Format du repère", "ouvrage.type_ouvrage", 5, 9)       # longueur hors bornes
        avant = self.etat_disque()
        a = self.importer(app, chemin)
        self.assertTrue(a["erreurs"])
        self.assertTrue(any(e.startswith(f"Format du repère, ligne {rang}") for e in a["erreurs"]), a["erreurs"])
        self.assertFalse(a["integrable"])
        with self.assertRaises(Exception):
            app.standards_action({"action": "appliquer_modifications", "empreinte": a["empreinte"], "confirmer": True,
                                  "mode": "nouveau", "nom": "Refusé"})
        self.assertEqual(self.etat_disque(), avant)

    def test_plafonds_32_et_60(self):
        app = self.app()
        chemin = self.exporter(app)
        self.modifier(chemin, "Nommage des variables", "Longueur maximale d'un nom", 2, 33)
        erreurs = " ".join(self.importer(app, chemin)["erreurs"])
        self.assertIn("Nommage des variables", erreurs)
        self.assertIn("32", erreurs)
        chemin = self.exporter(app)
        self.modifier(chemin, "Nommage des variables", "Longueur maximale d'un libellé", 2, 61)
        erreurs = " ".join(self.importer(app, chemin)["erreurs"])
        self.assertIn("Nommage des variables", erreurs)
        self.assertIn("60", erreurs)

    def test_recouvrement_des_plages(self):
        app = self.app()
        chemin = self.exporter(app)
        self.modifier(chemin, "Plan d'adressage", "TS", 3, 2100)
        self.assertTrue(any("recouvrement" in e for e in self.importer(app, chemin)["erreurs"]))

    def test_classeur_etranger_ou_avec_formule_refuse(self):
        app = self.app()
        autre = os.path.join(self.tmp.name, "autre.xlsx")
        cl = openpyxl.Workbook()
        cl.active["A1"] = "rien"
        cl.save(autre)
        with self.assertRaises(Exception):
            self.importer(app, autre)
        chemin = self.exporter(app)
        self.modifier(chemin, "Plan d'adressage", "TS", 3, "=1000+989")
        with self.assertRaises(Exception):
            self.importer(app, chemin)


# --- Jamais d'écrasement silencieux ------------------------------------------------------------------------------

class TestPasDEcrasement(AvecDossier):
    def test_segment_absent_bloque_suppression_explicite_acceptee(self):
        app = self.app()
        chemin = self.exporter(app)
        cl = openpyxl.load_workbook(chemin)
        ws = cl["Format du repère"]
        rang = next(r for r in range(1, ws.max_row + 1) if ws.cell(r, 1).value == "ouvrage.lieu")
        ws.delete_rows(rang)
        cl.save(chemin)
        self.assertTrue(any("absent" in e for e in self.importer(app, chemin)["erreurs"]))
        chemin = self.exporter(app)
        self.modifier(chemin, "Format du repère", "ouvrage.lieu", 9, "Oui")
        a = self.importer(app, chemin)
        self.assertEqual(a["erreurs"], [])
        self.assertTrue(any(d["action"] in ("modification", "suppression") for d in a["differences"]))

    def test_valeur_de_liste_absente_n_est_pas_supprimee(self):
        from sorep_web import referentiel_ouvrage as ref_ident
        app = self.app()
        ref_ident.modifier("ajouter", "lieux", "ZQ01", "Zone essai")
        chemin = self.exporter(app)
        cl = openpyxl.load_workbook(chemin)
        ws = cl["Listes de valeurs"]
        rang = next(r for r in range(1, ws.max_row + 1) if ws.cell(r, 1).value == "lieux:ZQ01")
        ws.delete_rows(rang)
        cl.save(chemin)
        a = self.importer(app, chemin)
        self.assertEqual(a["differences"], [])                               # simple alerte, aucune suppression
        self.assertTrue(any("ZQ01" in x for x in a["alertes"]))
        # Suppression explicite (« Oui ») : proposée dans l'aperçu, appliquée seulement sur confirmation
        chemin = self.exporter(app)
        self.modifier(chemin, "Listes de valeurs", "lieux:ZQ01", 6, "Oui")
        a = self.importer(app, chemin)
        self.assertEqual([d["action"] for d in a["differences"]], ["suppression"])
        self.assertIn("ZQ01", [v["code"] for v in ref_ident.lire()["lieux"]])
        app.standards_action({"action": "appliquer_modifications", "empreinte": a["empreinte"], "confirmer": True,
                              "mode": "nouveau", "nom": "Listes"})
        self.assertNotIn("ZQ01", [v["code"] for v in ref_ident.lire()["lieux"]])

    def test_confirmation_et_empreinte_exigees(self):
        app = self.app()
        chemin = self.exporter(app)
        self.modifier(chemin, "Plan d'adressage", "TS", 3, 1989)
        a = self.importer(app, chemin)
        avant = self.etat_disque()
        with self.assertRaisesRegex(Exception, "Confirmez"):
            app.standards_action({"action": "appliquer_modifications", "empreinte": a["empreinte"], "mode": "nouveau", "nom": "X1"})
        with self.assertRaisesRegex(Exception, "aperçu"):
            app.standards_action({"action": "appliquer_modifications", "empreinte": "autre", "confirmer": True,
                                  "mode": "nouveau", "nom": "X2"})
        self.assertEqual(self.etat_disque(), avant)

    def test_nom_de_brique_deja_pris_refuse(self):
        app = self.app()
        chemin = self.exporter(app)
        self.modifier(chemin, "Plan d'adressage", "TS", 3, 1989)
        self.modifier(chemin, "Standard", "Nom du plan d'adressage", 2, "Plan mémoire d'exemple (autre)")
        a = self.importer(app, chemin)
        app.standards_action({"action": "appliquer_modifications", "empreinte": a["empreinte"], "confirmer": True,
                              "mode": "nouveau", "nom": "Premier"})
        chemin = self.exporter(app)
        self.modifier(chemin, "Plan d'adressage", "TS", 3, 1979)
        self.modifier(chemin, "Standard", "Nom du plan d'adressage", 2, "Plan mémoire d'exemple (autre)")
        self.assertTrue(any("déjà pris" in e for e in self.importer(app, chemin)["erreurs"]))


# --- Éditeur d'OGIAS (même moteur) --------------------------------------------------------------------------------

class TestEditeur(AvecDossier):
    def test_proposition_sans_changement_puis_modification(self):
        import copy
        app = self.app()
        r = app.standards_action({"action": "proposition", "ident": "standard-initial"})
        self.assertTrue(r["exemple"])
        a = app.standards_action({"action": "edition_apercu", "proposition": r["proposition"]})
        self.assertEqual((a["erreurs"], a["differences"]), ([], []))
        p = copy.deepcopy(r["proposition"])
        p["nommage"]["longueur_nom"] = 33
        self.assertTrue(app.standards_action({"action": "edition_apercu", "proposition": p})["erreurs"])
        p = copy.deepcopy(r["proposition"])
        p["listes"].append({"id": "", "groupe": "lieux", "code": "ZQ02", "libelle": "Zone", "regroupement": "", "supprimer": False})
        a = app.standards_action({"action": "edition_apercu", "proposition": p})
        self.assertEqual([(d["objet"], d["action"]) for d in a["differences"]], [("valeur de liste", "ajout")])

    def test_charte_invalide_refusee_par_le_meme_controle(self):
        import copy
        app = self.app()
        p = copy.deepcopy(app.standards_action({"action": "proposition", "ident": "standard-initial"})["proposition"])
        p["charte"]["equipement"] = []
        self.assertTrue(app.standards_action({"action": "edition_apercu", "proposition": p})["erreurs"])


# --- Référentiel : import depuis la révision publiée ---------------------------------------------------------------

class TestReferentiel(AvecDossier):
    def test_import_depuis_la_revision_publiee_cree_le_brouillon_a_l_integration(self):
        from genvar.referentiel_depot import empreinte
        app = self.app()
        depot = app._depot()
        nom, octets = app.exporter({"quoi": "referentiel", "source": "publie"})
        publie = empreinte(depot.publie())
        r = app.referentiel_cycle_action({"action": "importer_apercu", "nom": nom,
                                          "contenu": base64.b64encode(octets).decode()})
        self.assertEqual(r["erreurs"], [])
        self.assertTrue(r["brouillon_cree"])
        self.assertIsNone(depot.brouillon())                               # l'aperçu ne crée rien
        self.assertEqual(empreinte(depot.publie()), publie)
        app.referentiel_cycle_action({"action": "importer_appliquer", "empreinte": r["empreinte"]})
        self.assertIsNotNone(depot.brouillon())                            # créé à l'intégration confirmée
        self.assertEqual(empreinte(depot.publie()), publie)   # la révision publiée ne change pas


# --- Compatibilité ------------------------------------------------------------------------------------------------

class TestCompatibilite(AvecDossier):
    def test_empreintes_des_lots_o1_et_o2_inchangees(self):
        from tests.test_ouverture_o1 import EMPREINTES_AVANT_O1, empreintes
        from tests.test_ouverture_o2 import EMPREINTES_AVANT_O2, empreintes_exports
        self.assertEqual(empreintes(self.tmp.name), EMPREINTES_AVANT_O1)
        self.assertEqual(empreintes_exports(self.tmp.name), EMPREINTES_AVANT_O2)

    def test_export_et_apercu_n_ecrivent_rien(self):
        app = self.app()
        app.standards_web({})                                     # premier accès : fichier des standards créé
        avant = self.etat_disque()
        chemin = self.exporter(app)
        self.importer(app, chemin)
        app.standards_action({"action": "proposition", "ident": "standard-initial"})
        self.assertEqual(self.etat_disque(), avant)

    def test_composeur_o7_garde_sa_signature(self):
        js = (RACINE / "sorep_web" / "static" / "app.js").read_text(encoding="utf-8")
        self.assertIn("function modaleFormatRepere(d, apres, annuler, chartePartie)", js)
        self.assertIn('modaleFormatRepere(d, () => { fermerModale(); vueStandards(); })', js)

    def test_boutons_visibles_sur_les_deux_ecrans(self):
        js = (RACINE / "sorep_web" / "static" / "app.js").read_text(encoding="utf-8")
        for ident in ("std-exporter", "std-importer", "se-exporter", "se-importer", "rf-exp", "rf-exp-b", "rf-imp"):
            self.assertIn(f'id="{ident}"', js)
        self.assertGreaterEqual(js.count("Exporter pour modifier (Excel)"), 4)
        self.assertGreaterEqual(js.count("Importer le fichier modifié"), 4)

    def test_jetons_de_couleur_seulement(self):
        css = (RACINE / "sorep_web" / "static" / "ogias.css").read_text(encoding="utf-8")
        bloc = css[css.index("/* Lot O8 :"):]
        self.assertNotRegex(bloc, r"#[0-9a-fA-F]{3,8}\b|rgba?\(")


if __name__ == "__main__":
    unittest.main()
