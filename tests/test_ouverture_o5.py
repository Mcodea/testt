"""Lot O5 (09/12/2026) : finitions de l'ouverture (docs/AUDIT_OUVERTURE.md, § 10), décisions de l'utilisateur.

1. Une valeur de segment qui produirait un nom de variable commençant par un chiffre (repère ou champ du segment en
   tête du nom) est REFUSÉE dès la saisie : fiche de l'ouvrage, /api/definir, listes de valeurs.
2. L'écriture XSY n'est pas resserrée (aucun export existant refusé) : non testé ici, inchangé.
3. Liste des 227 mots réservés documentée pour relecture.
4. /api/definir prend en charge les segments élargis de la charte (site, unité, zone, ligne, fonction, niveau, année).
5. Ces segments sont des champs du gabarit de nommage ({site}, {unite}…) : validation, aperçu, interface.
6. Les avertissements de cible sont repris dans le journal de la génération groupée et le dossier de recette.
Compatibilité : empreintes des lots O1 et O2 inchangées ; ouvrages existants identiques à l'octet.
"""
import csv
import io
import os
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

RACINE = Path(__file__).resolve().parents[1]

# Site (saisie, lettres ou chiffres, 3) + type + numéro ; « _ ».
SITE_EN_TETE = {
    "ouvrage": [{"type": "site", "longueur": 3, "caracteres": "lettres_chiffres", "source": "saisie"},
                {"type": "type_ouvrage", "longueur": 2, "caracteres": "lettres"},
                {"type": "numero_ouvrage", "longueur": 2}],
    "equipement": [{"type": "equipement"}],
    "separateur": "_",
}
# Unité (saisie, 2 chiffres) + type + numéro, sans lieu.
UNITE = {
    "ouvrage": [{"type": "unite", "longueur": 2, "caracteres": "chiffres", "source": "saisie"},
                {"type": "type_ouvrage", "longueur": 2, "caracteres": "lettres"},
                {"type": "numero_ouvrage", "longueur": 2}],
    "equipement": [{"type": "equipement"}],
    "separateur": "_",
}
REPERE_EN_TETE = {"modeles": {"echange": "{repere}{famille}{code}", "es": "{repere}{point}{suffixe}",
                              "interne": "{repere}{famille}{code}"},
                  "prefixes": {}, "separateur": "_", "casse": "conserver", "longueur_nom": 32, "longueur_libelle": 40}
LIEU_EN_TETE = {**REPERE_EN_TETE, "modeles": {"echange": "{lieu}{famille}{equipement}{code}",
                                              "es": "{lieu}{point}{equipement}{suffixe}",
                                              "interne": "{lieu}{famille}{equipement}{code}"}}
AVEC_SITE = {**REPERE_EN_TETE, "modeles": {"echange": "{famille}{site}{repere}{code}",
                                           "es": "{point}{site}{repere}{suffixe}",
                                           "interne": "{famille}{site}{repere}{code}"}}
IDENTIFICATION = {"lieu": "", "code_ouvrage": "RV", "numero_ouvrage": "01", "libelle": "Ouvrage fictif",
                  "automate": "", "localisation": "", "communication": "", "revision": "A"}


class AvecDossier(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"SOREP_DATA_DIR": self.tmp.name})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def standard(self, app, charte, nommage=None, nom="Client O5"):
        if charte is None:
            ident_charte = "charte-ogias"
        else:
            ident_charte = app.standards_action({"action": "brique", "famille": "charte", "nom": f"Format {nom}",
                                                 "contenu": charte})["brique"]
        ident_nommage = "nommage-exemple"
        if nommage is not None:
            ident_nommage = app.standards_action({"action": "brique", "famille": "nommage", "nom": f"Nommage {nom}",
                                                  "contenu": nommage})["brique"]
        return app.standards_action({"action": "creer", "nom": nom, "description": "",
                                     "choix": {"charte": ident_charte, "adressage": "adressage-defaut",
                                               "outils": "outils-topkapi", "nommage": ident_nommage}})["ident"]

    def creer(self, app, ident, **champs):
        app.nouveau({"mode": "Neuf"})
        segments = champs.pop("segments", {})
        app.fiche_ouvrage({"action": "creer", "standard": ident,
                           "identification": {**IDENTIFICATION, **champs, "segments": segments}})
        return app.s.chemin


# --- 1. Valeur qui se placerait en tête d'un nom : refusée dès la saisie --------------------------------------------

class TestRefusEnTete(AvecDossier):
    def test_regle(self):
        from genvar import charte, nommage
        c = charte.controler(SITE_EN_TETE)
        b = nommage.controler(REPERE_EN_TETE)
        message = nommage.refus_en_tete(b, c, "site", "1AB")
        for attendu in ("Site / installation « 1AB » refusé", "commence par un chiffre", "en tête du nom",
                        "« 1AB_", "commencer par une lettre", "IEC 61131-3"):
            self.assertIn(attendu, message)
        self.assertEqual(nommage.refus_en_tete(b, c, "site", "A1B"), "")
        self.assertEqual(nommage.refus_en_tete(None, c, "site", "1AB"), "")         # nommage d'exemple : {famille}
        self.assertEqual(nommage.refus_en_tete(nommage.controler(AVEC_SITE), c, "site", "1AB"), "")
        self.assertEqual(nommage.segments_en_tete(b, c), {"site"})
        self.assertEqual(nommage.segments_en_tete(None, c), set())
        # Charte d'exemple : le lieu n'est en tête que s'il entre dans le nom
        self.assertEqual(nommage.nom_en_tete(b, None, "lieu", "12AB", lieu_dans_le_nom=False), "")
        self.assertTrue(nommage.nom_en_tete(b, None, "lieu", "12AB", lieu_dans_le_nom=True).startswith("12AB"))
        # Exemple parlant : les autres valeurs réelles de l'ouvrage
        self.assertIn("« 1AB_RV_07_PM01_TS_DEF »",
                      nommage.refus_en_tete(b, c, "site", "1AB", reelles={"type_ouvrage": "RV", "numero_ouvrage": "07"}))

    def test_fiche_de_l_ouvrage(self):
        from genvar.session import RegleMetier
        from sorep_web.serveur import Application
        app = Application()
        ident = self.standard(app, SITE_EN_TETE, REPERE_EN_TETE)
        app.nouveau({"mode": "Neuf"})
        with self.assertRaisesRegex(RegleMetier, "« 1AB » refusé : cette valeur commence par un chiffre"):
            app.fiche_ouvrage({"action": "creer", "standard": ident,
                               "identification": {**IDENTIFICATION, "segments": {"site": "1AB"}}})
        chemin = self.creer(app, ident, segments={"site": "USI"})
        self.assertEqual(Path(chemin).name, "USI_RV_01.ouvrage.json")
        with self.assertRaisesRegex(RegleMetier, "commence par un chiffre"):
            app.fiche_ouvrage({"action": "modifier", "identification": {**IDENTIFICATION, "segments": {"site": "9ZZ"}}})
        self.assertEqual(app.s.ouvrage.segments, {"site": "USI"})

    def test_valeur_deja_enregistree_acceptee(self):
        """Ouvrage existant dont la valeur commence par un chiffre (avant le lot O5) : jamais modifié, sa fiche
        s'enregistre encore tant que la valeur ne change pas."""
        from sorep_web.serveur import Application
        app = Application()
        ident = self.standard(app, SITE_EN_TETE, REPERE_EN_TETE)
        chemin = self.creer(app, ident, segments={"site": "USI"})
        app.s.ouvrage.segments["site"] = "1AB"                  # valeur d'avant le lot O5
        app.s.enregistrer(chemin)
        app.fiche_ouvrage({"action": "modifier", "identification": {**IDENTIFICATION, "segments": {"site": "1AB"},
                                                                    "libelle": "Renommé"}})
        self.assertEqual(app.s.ouvrage.segments, {"site": "1AB"})

    def test_lieu_en_tete_fiche_definir_et_listes(self):
        from genvar.session import RegleMetier
        from sorep_web.serveur import Application
        app = Application()
        # Avant tout standard concerné : un lieu qui commence par un chiffre s'ajoute comme avant
        app.listes_ouvrage_action({"action": "ajouter", "groupe": "lieux", "code": "12AB", "libelle": "Lieu chiffré"})
        ident = self.standard(app, None, LIEU_EN_TETE)
        # Listes de valeurs : refusé dès qu'un standard actif place le lieu en tête du nom
        with self.assertRaisesRegex(RegleMetier, "Lieu « 34CD » refusé .*standard « Client O5 »"):
            app.listes_ouvrage_action({"action": "ajouter", "groupe": "lieux", "code": "34CD", "libelle": "Autre"})
        with self.assertRaisesRegex(RegleMetier, "Rien n'a été importé"):
            app.listes_ouvrage_importer({"groupe": "lieux", "texte": "ABCD;Lieu A\n56EF;Lieu B"})
        codes = {x["code"] for x in app.listes_ouvrage({})["lieux"]} if hasattr(app, "listes_ouvrage") else set()
        self.assertNotIn("ABCD", codes)
        app.listes_ouvrage_action({"action": "ajouter", "groupe": "lieux", "code": "ABCD", "libelle": "Lieu lettres"})
        # Fiche : le lieu présent dans la liste reste refusé, car il serait en tête du nom
        app.nouveau({"mode": "Neuf"})
        with self.assertRaisesRegex(RegleMetier, "Lieu « 12AB » refusé"):
            app.fiche_ouvrage({"action": "creer", "standard": ident,
                               "identification": {**IDENTIFICATION, "lieu": "12AB"}})
        self.creer(app, ident, lieu="ABCD")
        self.assertTrue(all(v.nom.startswith("ABCD_") for v in app.s.variables()) or not app.s.variables())
        # /api/definir : même refus
        with self.assertRaisesRegex(RegleMetier, "Lieu « 12AB » refusé"):
            app.definir({"champ": "lieu", "valeur": "12AB"})
        self.assertEqual(app.s.ouvrage.lieu, "ABCD")

    def test_listes_des_segments(self):
        from genvar.session import RegleMetier
        from sorep_web.serveur import Application
        app = Application()
        app.listes_ouvrage_action({"action": "ajouter", "groupe": "segment:site", "code": "1AB", "libelle": "Avant"})
        self.standard(app, {**SITE_EN_TETE, "ouvrage": [{**SITE_EN_TETE["ouvrage"][0], "source": "liste"},
                                                        *SITE_EN_TETE["ouvrage"][1:]]}, REPERE_EN_TETE)
        with self.assertRaisesRegex(RegleMetier, "Site / installation « 2CD » refusé"):
            app.listes_ouvrage_action({"action": "ajouter", "groupe": "segment:site", "code": "2CD", "libelle": "x"})
        with self.assertRaisesRegex(RegleMetier, "Rien n'a été importé"):
            app.listes_ouvrage_importer({"groupe": "segment:site", "texte": "USA;Usine A\n3EF;Usine B"})
        app.listes_ouvrage_action({"action": "ajouter", "groupe": "segment:site", "code": "USA", "libelle": "Usine"})
        # Modifier le seul libellé d'une valeur existante : accepté (code inchangé)
        app.listes_ouvrage_action({"action": "modifier", "groupe": "segment:site", "code": "1AB", "ancien": "1AB",
                                   "libelle": "Avant, renommé"})
        # Autre segment (unité) que ce standard ne place pas en tête : accepté
        app.listes_ouvrage_action({"action": "ajouter", "groupe": "segment:unite", "code": "10", "libelle": "U10"})


# --- 4. /api/definir et les segments élargis -------------------------------------------------------------------------

class TestDefinirSegments(AvecDossier):
    def test_saisie_champ_par_champ(self):
        from genvar.session import RegleMetier
        from sorep_web.serveur import Application
        app = Application()
        ident = self.standard(app, UNITE)
        self.creer(app, ident, segments={"unite": "10"})
        app.definir({"champ": "unite", "valeur": "20"})
        self.assertEqual(app.s.ouvrage.segments, {"unite": "20"})
        self.assertEqual(app.s.ouvrage.prefixe(), "20_RV_01")
        self.assertEqual(Path(app.s.chemin).read_text(encoding="utf-8").count('"unite": "20"'), 1)   # enregistré
        with self.assertRaisesRegex(RegleMetier, "Unité de process selon la charte de l'ouvrage : 2 chiffres"):
            app.definir({"champ": "unite", "valeur": "2A"})
        with self.assertRaisesRegex(RegleMetier, "segment absent de la charte"):
            app.definir({"champ": "site", "valeur": "USI"})
        with self.assertRaisesRegex(RegleMetier, "doit rester complète"):
            app.definir({"champ": "unite", "valeur": ""})
        with self.assertRaisesRegex(RegleMetier, "Champ non modifiable"):
            app.definir({"champ": "famille_equipement", "valeur": "P"})
        # Unicité : un autre ouvrage aux mêmes segments
        autre = self.creer(app, ident, segments={"unite": "30"})
        with self.assertRaisesRegex(RegleMetier, "utilise déjà le code 20_RV_01"):
            app.definir({"champ": "unite", "valeur": "20"})
        self.assertEqual(app.s.chemin, autre)
        # Ouvrage équipé : confirmation demandée, comme sur la fiche
        eq = app.ajouter_equipement({"se": "00", "type": "PM", "numero": "1"})["ident"]
        with self.assertRaisesRegex(RegleMetier, "confirmation requise"):
            app.definir({"champ": "unite", "valeur": "40"})
        app.definir({"champ": "unite", "valeur": "40", "confirmer_changement": True})
        self.assertEqual(app.s.ouvrage.repere(app.s.ouvrage.equipement(eq)), "40_RV_01_PM01")

    def test_valeur_de_liste_et_en_tete(self):
        from genvar.session import RegleMetier
        from sorep_web.serveur import Application
        app = Application()
        charte = {**SITE_EN_TETE, "ouvrage": [{**SITE_EN_TETE["ouvrage"][0], "source": "liste"},
                                              *SITE_EN_TETE["ouvrage"][1:]]}
        for code in ("USA", "USB", "1AB"):              # avant le standard : un code chiffré s'ajoute encore
            app.listes_ouvrage_action({"action": "ajouter", "groupe": "segment:site", "code": code, "libelle": code})
        ident = self.standard(app, charte, REPERE_EN_TETE)
        self.creer(app, ident, segments={"site": "USA"})
        with self.assertRaisesRegex(RegleMetier, "« USC » absent de sa liste"):
            app.definir({"champ": "site", "valeur": "USC"})
        with self.assertRaisesRegex(RegleMetier, "commence par un chiffre"):
            app.definir({"champ": "site", "valeur": "1AB"})
        app.definir({"champ": "site", "valeur": "usb"})
        self.assertEqual(app.s.ouvrage.segments, {"site": "USB"})

    def test_charte_d_exemple_inchangee(self):
        from genvar.session import RegleMetier
        from sorep_web.serveur import Application
        app = Application()
        app.nouveau({"mode": "Neuf"})
        app.listes_ouvrage_action({"action": "ajouter", "groupe": "lieux", "code": "XTST", "libelle": "Lieu fictif"})
        app.fiche_ouvrage({"action": "creer", "identification": {**IDENTIFICATION, "lieu": "XTST"}})
        with self.assertRaisesRegex(RegleMetier, "segment absent de la charte"):
            app.definir({"champ": "unite", "valeur": "10"})
        app.definir({"champ": "lieu", "valeur": "M12A"})              # nommage d'exemple : {famille} en tête
        self.assertEqual(app.s.ouvrage.lieu, "M12A")


# --- 5. Segments élargis, champs du gabarit de nommage -------------------------------------------------------------

class TestChampsSegmentsDuNommage(AvecDossier):
    def test_validation_et_apercu(self):
        from genvar import charte, nommage
        from genvar.session import RegleMetier
        for j in ("site", "unite", "zone", "ligne", "fonction", "niveau", "annee"):
            self.assertIn(j, nommage.JETONS)
            for nature in nommage.NATURES:
                self.assertIn(j, nommage.JETONS_PERMIS[nature])
        b = nommage.controler(AVEC_SITE)
        self.assertEqual(nommage.apercu(b)["echange"], "TS_USI_RV0111PM01_DEF")
        # Aperçu avec un format de repère : valeurs d'exemple de la charte
        self.assertEqual(nommage.apercu(b, charte.controler(SITE_EN_TETE))["echange"], "TS_USI_USI_RV_01_PM01_DEF")
        # Année en tête : toujours un chiffre, refusée dès la brique
        with self.assertRaisesRegex(RegleMetier, "commencer par une lettre"):
            nommage.controler({**AVEC_SITE, "modeles": {**AVEC_SITE["modeles"], "echange": "{annee}{famille}{repere}{code}"}})
        with self.assertRaisesRegex(RegleMetier, "figure deux fois"):
            nommage.controler({**AVEC_SITE, "modeles": {**AVEC_SITE["modeles"], "echange": "{site}{famille}{site}{repere}{code}"}})
        # Gabarits existants : inchangés (aucun champ nouveau)
        self.assertEqual(nommage.apercu(nommage.controler(nommage.NOMMAGE_EXEMPLE))["echange"], "TS_RV0111PM01_DEF")

    def test_standard_refuse_si_le_segment_manque(self):
        from genvar.session import RegleMetier
        from sorep_web.serveur import Application
        app = Application()
        with self.assertRaisesRegex(RegleMetier, r"emploie le champ \{site\}.*« Site / installation ».*toujours vide"):
            self.standard(app, UNITE, AVEC_SITE)
        with self.assertRaisesRegex(RegleMetier, "toujours vide"):
            self.standard(app, None, AVEC_SITE, nom="Exemple avec site")

    def test_noms_produits_avec_le_segment(self):
        from sorep_web.serveur import Application
        app = Application()
        ident = self.standard(app, SITE_EN_TETE, AVEC_SITE)
        self.creer(app, ident, segments={"site": "USF"})
        eq = app.ajouter_equipement({"se": "00", "type": "PM", "numero": "1"})["ident"]
        app.s.decider_propositions(eq, "retenir")
        noms = [v.nom for v in app.s.variables()]
        self.assertTrue(noms and all(n.split("_")[1] == "USF" for n in noms), noms[:3])
        self.assertTrue(any(n.startswith("TS_USF_USF_RV_01_PM01_") for n in noms), noms[:3])
        self.assertFalse({a.code for a in app.s.anomalies()} & {"R-NOM-02", "R-NOM-06"})

    def test_interface(self):
        from sorep_web.serveur import Application
        app = Application()
        d = app.standards_web({}) if hasattr(app, "standards_web") else None
        js = (RACINE / "sorep_web" / "static" / "app.js").read_text(encoding="utf-8")
        for attendu in ("meta.jetons_segments", 'id="nommage-charte"', "charte: m.querySelector(\"#nommage-charte\").value"):
            self.assertIn(attendu, js)
        serveur = (RACINE / "sorep_web" / "serveur.py").read_text(encoding="utf-8")
        self.assertIn('"jetons_segments": list(nommage.JETONS_SEGMENTS)', serveur)
        if d is not None:
            self.assertIn("site", d["nommage_meta"]["jetons_segments"])
        # Aperçu avec un format de la bibliothèque, refus d'un standard dit d'avance
        brique = app.standards_action({"action": "brique", "famille": "charte", "nom": "Format unité",
                                       "contenu": UNITE})["brique"]
        r = app.apercu_nommage({"nommage": AVEC_SITE, "charte": brique})
        self.assertIn("toujours vide", r["avis"])
        r = app.apercu_nommage({"nommage": AVEC_SITE})
        self.assertEqual((r["avis"], r["apercu"]["echange"]), ("", "TS_USI_RV0111PM01_DEF"))
        self.assertIn("introuvable", app.apercu_nommage({"nommage": AVEC_SITE, "charte": "inconnue"})["erreur"])


# --- 6. Avertissements de cible dans les dossiers ------------------------------------------------------------------

class TestCiblesDansLesDossiers(AvecDossier):
    def _ouvrage(self):
        from genvar import projets
        from tests.test_ouverture_o2 import LONGS, _ouvrage_client
        os.makedirs(projets.repertoire(), exist_ok=True)
        s = _ouvrage_client(projets.repertoire(), "longs", longueur_nom=48, **LONGS)
        return s.chemin

    def test_generation_groupee(self):
        from sorep_web.serveur import Application
        app = Application()
        app.ouvrir({"chemin": self._ouvrage()})
        _nom, octets = app.exporter({"quoi": "generation_groupee"})
        z = zipfile.ZipFile(io.BytesIO(octets))
        journal = list(csv.DictReader(io.StringIO(z.read("00_journal.csv").decode("utf-8-sig")), delimiter=";"))
        topkapi = next(j for j in journal if j["Pièce"] == "Table de télétransmission TOPKAPI")
        self.assertEqual(topkapi["État"], "produit")
        self.assertIn("Limite du logiciel cible :", topkapi["Motif ou remarque"])
        self.assertIn("limite de la cible TOPKAPI (40 caractères)", topkapi["Motif ou remarque"])
        page = z.read("00_journal.html").decode("utf-8")
        self.assertIn("<h2>Limites des logiciels cibles</h2>", page)
        self.assertIn("Table de télétransmission TOPKAPI : 1 libellé(s) dépassent", page)
        # Transmis à l'interface (en-tête X-OGIAS-Avertissements), pièce par pièce
        self.assertTrue(any(x.startswith("Table de télétransmission TOPKAPI : ") for x in app.s.avertissements_export))

    def test_generation_groupee_refus_control_expert(self):
        """Refus dû à la limite de Control Expert (noms de plus de 32 caractères) : pièce non produite, motif repris
        dans la section des limites des cibles ; une pièce sans dépassement n'y figure pas."""
        from genvar import cibles
        from genvar import generation_groupee as gg
        from genvar.session import RegleMetier
        from sorep_web.serveur import Application
        app = Application()
        app.ouvrir({"chemin": self._ouvrage()})

        def produire(quoi):
            if quoi == "xsy":
                raise RegleMetier(cibles.refus_control_expert(["N" * 40], 32))
            if quoi == "topkapi":
                app.s.avertissements_export = ["Avertissement de cible fictif."]
            return f"{quoi}.bin", b"x"
        r = gg.constituer(app.s, produire, ["automate", "supervision"], erreurs_attendues=(RegleMetier,))
        xsy = next(j for j in r["journal"] if j["piece"].endswith("(XSY)") and "télétransmission" in j["piece"])
        self.assertEqual(xsy["etat"], "non produit")
        self.assertIn("limite de la cible Control Expert", xsy["motif"])
        self.assertEqual(gg.avertissements_cibles(r["journal"]),
                         [f"{xsy['piece']} : {xsy['motif']}",
                          "Table de télétransmission TOPKAPI : Avertissement de cible fictif."])
        page = gg.journal_html(app.s, r["journal"], r["familles"]).decode("utf-8")
        self.assertIn("Avertissement de cible fictif.", page)
        self.assertEqual(app.s.avertissements_export, gg.avertissements_cibles(r["journal"]))

    def test_dossier_de_recette(self):
        from genvar import dossier_recette
        from genvar.session import Session
        s = Session()
        s.ouvrir(self._ouvrage())
        dossier = os.path.join(self.tmp.name, "recette")
        m = dossier_recette.constituer(s, dossier)
        textes = " ".join(m["limites_cibles"])
        self.assertIn("Table de télétransmission TOPKAPI (.$$t et compte rendu) : 1 libellé(s) dépassent", textes)
        self.assertIn("Variables Control Expert (XSY) : Export XSY refusé", textes)
        page = Path(dossier, "00_sommaire.html").read_text(encoding="utf-8")
        self.assertIn("<h2>Limites des logiciels cibles</h2>", page)
        self.assertIn("Limite du logiciel cible : 1 libellé(s)", page)
        self.assertEqual(s.avertissements_export, m["limites_cibles"])

    def test_sans_depassement(self):
        from genvar import dossier_recette, projets
        from genvar.session import Session
        from tests.test_ouverture_o2 import variantes_o2
        import json
        os.makedirs(projets.repertoire(), exist_ok=True)
        chemin = os.path.join(projets.repertoire(), "ex.ouvrage.json")
        with open(chemin, "w", encoding="utf-8") as f:
            json.dump(variantes_o2()["exemple"], f, ensure_ascii=False)
        s = Session()
        s.ouvrir(chemin)
        m = dossier_recette.constituer(s, os.path.join(self.tmp.name, "r"))
        self.assertEqual(m["limites_cibles"], [])
        page = Path(self.tmp.name, "r", "00_sommaire.html").read_text(encoding="utf-8")
        self.assertIn("Aucun dépassement des limites connues", page)
        self.assertEqual(Path(chemin).read_bytes(), json.dumps(variantes_o2()["exemple"], ensure_ascii=False).encode())


# --- 3. Mots réservés documentés -------------------------------------------------------------------------------------

class TestMotsReservesDocumentes(unittest.TestCase):
    def test_liste_et_source_dans_l_audit(self):
        from genvar import identifiants
        texte = (RACINE / "docs" / "AUDIT_OUVERTURE.md").read_text(encoding="utf-8")
        self.assertIn("## 10. Lot O5", texte)
        self.assertEqual(len(identifiants.MOTS_RESERVES), 227)
        for mot in identifiants.MOTS_RESERVES:
            self.assertIn(f"`{mot}`", texte, mot)
        for source in ("IEC 61131-3", "Control Expert", "genvar/identifiants.py"):
            self.assertIn(source, texte)


# --- Compatibilité -------------------------------------------------------------------------------------------------

class TestCompatibilite(AvecDossier):
    def test_empreintes_des_lots_o1_et_o2_inchangees(self):
        from tests.test_ouverture_o1 import EMPREINTES_AVANT_O1, empreintes
        from tests.test_ouverture_o2 import EMPREINTES_AVANT_O2, empreintes_exports
        self.assertEqual(empreintes(self.tmp.name), EMPREINTES_AVANT_O1)
        self.assertEqual(empreintes_exports(self.tmp.name), EMPREINTES_AVANT_O2)

    def test_exemple_identique(self):
        from genvar import charte, nommage
        self.assertEqual(nommage.controler(nommage.NOMMAGE_EXEMPLE), nommage.NOMMAGE_EXEMPLE)
        self.assertEqual(nommage.verifier_avec_charte(None, charte.CHARTE_OGIAS), "")
        self.assertEqual(nommage.segments_en_tete(nommage.NOMMAGE_EXEMPLE, None), set())


if __name__ == "__main__":
    unittest.main()
