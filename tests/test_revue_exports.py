"""Revue des exports et imports (06/12/2026) : défauts relevés par les scripts de preuve, gardés en régression.

Injection de formules (Excel, CSV), retours à la ligne, nom de feuille invalide, noms non conformes, tables de
correspondance vides, encodage, guillemets partiels, perte silencieuse d'une E/S, unité de télémesure, marque
d'export (R6), décodage des imports. Données FICTIVES.
"""
import base64
import io
import os
import random
import re
import tempfile
import unittest
import zipfile

from openpyxl import Workbook, load_workbook

from genvar import adressage
from genvar import formats_appris as fa
from genvar import formats_control_expert as ce
from genvar import formats_topkapi as ft
from genvar import import_sources as isrc
from genvar.export_xlsx import ecrire_xlsx
from genvar.modele import SignalPropre
from sorep_web.serveur import Application, RegleMetier

FORMULE = '=HYPERLINK("http://exemple.invalid","x")'


def b64(octets):
    return base64.b64encode(octets).decode()


class Base(unittest.TestCase):
    def setUp(self):
        self.ancien = os.environ.get("SOREP_DATA_DIR")
        self.donnees = tempfile.TemporaryDirectory(prefix="ogias-revue-exports-")
        os.environ["SOREP_DATA_DIR"] = self.donnees.name

    def tearDown(self):
        self.donnees.cleanup()
        if self.ancien is None:
            os.environ.pop("SOREP_DATA_DIR", None)
        else:
            os.environ["SOREP_DATA_DIR"] = self.ancien

    def ouvrage(self, libelle_eq="Pompe 1", numero="33"):
        """Ouvrage neuf : pompe + niveau, échelles analogiques, matériel appliqué et E/S implantées."""
        app = Application()
        app.nouveau({"mode": "Neuf"})
        try:
            app.listes_ouvrage_action({"action": "ajouter", "groupe": "lieux", "code": "XTST", "libelle": "Lieu fictif"})
        except RegleMetier:
            pass                                    # lieu déjà déclaré par un ouvrage précédent du même test
        app.fiche_ouvrage({"action": "creer", "identification": {
            "lieu": "XTST", "code_ouvrage": "RV", "numero_ouvrage": numero, "libelle": "Essai revue",
            "automate": "Sch - M580", "communication": "Modbus TCP/IP", "revision": "A"}})
        ids = []
        for t, n, lib in (("PM", "01", libelle_eq), ("LT", "02", "Niveau")):
            i = app.ajouter_equipement({"type": t, "numero": n, "se": "00", "libelle": lib})["ident"]
            for pt in app.equipement({"ident": i}).get("signaux_es", []):
                if pt["point"] in ("EA", "SA") and pt["retenu"]:
                    app.configurer_equipement({"action": "analogique", "ident_eq": i, "cle": pt["cle"], "params": {
                        "signal_min": 4, "signal_max": 20, "phys_min": 0, "phys_max": 6, "unite": "m3"}})
            app.decider_proposition({"ident_eq": i, "decision": "retenir"})
            ids.append(i)
        app.valider_equipements({"idents": ids, "valide": True})
        s = app.s
        s.valider_contenu_es([(p.ident_eq, p.cle) for p in s.points()])
        app.materiel_action({"action": "config", "alimentation": "BMX CPS 3500", "processeur": "BME P58 2020"})
        app.materiel_action({"action": "appliquer"})
        app.modules_action({"action": "implanter"})
        return app, ids

    def apprendre(self, app, octets, nom, nature="es_physiques", fichier="ex.csv", reglages=None):
        r = app.formats_appris_action({"action": "enregistrer", "fichier": fichier, "contenu": b64(octets),
                                       "nature": nature, "logiciel": "Outil X", "nom": nom,
                                       "reglages": reglages or {}})
        return fa.trouver(r["ident"])

    @staticmethod
    def ajouter_es_brute(app, ident, code, designation):
        """E/S propre écrite comme dans un ouvrage d'une version antérieure (sans les contrôles de saisie)."""
        eq = app.s.ouvrage.equipement(ident)
        eq.ajouts.append(SignalPropre(designation, "ES", code, "EBOOL", "", "ET"))
        s = app.s
        p = next(p for p in s.points() if p.nom.endswith("_" + code))
        s.valider_contenu_es([(p.ident_eq, p.cle)])
        app.modules_action({"action": "implanter"})
        return next(p for p in s.points() if p.nom.endswith("_" + code))


def _cellules(octets, predicat):
    wb = load_workbook(io.BytesIO(octets))
    return [(ws.title, c.coordinate, c.data_type, c.value) for ws in wb.worksheets for r in ws.iter_rows()
            for c in r if predicat(c.value)]


class TestInjectionFormules(Base):
    """Point 1 : une valeur des données qui commence par = + - @ est écrite en texte, jamais en formule."""

    def test_saisie_refusee(self):
        app, ids = self.ouvrage()
        v = app.s.variables()[0]
        for champ, valeur in (("commentaire", "=1+1"), ("libelle", "@SUM(A1)"), ("commentaire", "+cmd"),
                              ("libelle", "-2+3")):
            with self.subTest(valeur=valeur), self.assertRaises(RegleMetier):
                app.variables_action({"action": "textes", "ident_eq": v.ident_eq, "cle": v.cle, champ: valeur})
        with self.assertRaises(RegleMetier):
            app.configurer_equipement({"action": "ajouter_es", "ident_eq": ids[0], "point": "ET", "code": "INJ",
                                       "designation": FORMULE})
        app.variables_action({"action": "textes", "ident_eq": v.ident_eq, "cle": v.cle,
                              "commentaire": "Marche - arrêt"})   # un tiret ailleurs qu'en tête reste permis

    def test_tele_etudes_ecrit_du_texte(self):
        app, _ = self.ouvrage(libelle_eq=FORMULE)
        v = app.s.variables()[0]
        eq = app.s.ouvrage.equipement(v.ident_eq)
        eq.commentaires[v.cle], eq.libelles[v.cle] = "=1+1", "@SUM(A1)"          # ouvrage ancien
        _, octets = app.exporter({"quoi": "tele_etudes"})
        trouvees = _cellules(octets, lambda x: x in ("=1+1", "@SUM(A1)"))
        self.assertEqual(len(trouvees), 2)
        self.assertTrue(all(t == "s" for _f, _c, t, _v in trouvees), trouvees)
        z = zipfile.ZipFile(io.BytesIO(octets))
        xml = "".join(z.read(n).decode("utf-8") for n in z.namelist() if n.startswith("xl/worksheets"))
        self.assertNotIn("<f>1+1", xml)

    def test_es_par_carte_ecrit_du_texte(self):
        app, ids = self.ouvrage()
        p = self.ajouter_es_brute(app, ids[0], "INJ", FORMULE)
        self.assertTrue(p.adresse)
        _, octets = app.exporter({"quoi": "es_cartes"})
        trouvees = _cellules(octets, lambda x: isinstance(x, str) and "HYPERLINK(\"http://exemple" in x)
        self.assertTrue(trouvees)
        self.assertTrue(all(t == "s" for _f, _c, t, _v in trouvees), trouvees)
        # les formules propres au classeur (réserves) restent des formules
        self.assertTrue(_cellules(octets, lambda x: isinstance(x, str) and x.startswith("=COUNTIF")))

    def test_format_appris_xlsx_ecrit_du_texte(self):
        app, _ = self.ouvrage()
        s = app.s
        s.appliquer_adressage(adressage.calculer(s).empreinte, ("automate",))
        v = s.variables()[0]
        s.ouvrage.equipement(v.ident_eq).commentaires[v.cle] = "=cmd|' /C calc'!A0"
        wb = Workbook()
        ws = wb.active
        ws.title = "Tags"
        ws.append(["Name", "Address", "Comment"])
        ws.append(["A_1", "%MW100", "c1"])
        ws.append(["A_2", "%MW101", "c2"])
        bio = io.BytesIO()
        wb.save(bio)
        f = self.apprendre(app, bio.getvalue(), "Format xlsx", nature="teletransmission", fichier="x.xlsx")
        _, octets, _ = fa.exporter(f, s)
        trouvees = _cellules(octets, lambda x: isinstance(x, str) and x.startswith("=cmd"))
        self.assertEqual([t for *_x, t, _v in trouvees], ["s"])


class TestInjectionCsv(Base):
    """Point 2 : un fichier texte livré ne contient aucune cellule qui commence par = + - @ tabulation ou CR."""

    def test_export_texte_refuse_avec_le_motif(self):
        app, _ = self.ouvrage()
        s = app.s
        s.appliquer_adressage(adressage.calculer(s).empreinte, ("automate",))
        v = s.variables()[0]
        s.ouvrage.equipement(v.ident_eq).commentaires[v.cle] = "=cmd|' /C calc'!A0"
        f = self.apprendre(app, b"Name;Address;Comment\r\nA_1;%MW100;c\xe9\r\nA_2;%MW101;c2\r\n", "Format csv",
                           nature="teletransmission")
        for appel in (lambda: fa.exporter(f, s), lambda: fa.produire_texte(f["definition"], s)):
            with self.assertRaises(fa.FormatRefuse) as ctx:
                appel()
            self.assertIn(v.nom, str(ctx.exception))
            self.assertIn("« = »", str(ctx.exception))
        self.assertTrue(any("formule" in r for r in fa.controler_ouvrage(f["definition"], s)))


class TestRetoursALaLigne(Base):
    """Point 3 : ni retour à la ligne à la saisie, ni ligne relue sur deux lignes physiques."""

    def test_saisie_refusee(self):
        app, _ = self.ouvrage()
        v = app.s.variables()[0]
        for valeur in ("ligne1\nligne2", "a\rb", "a\tb", "a\x01b"):
            with self.subTest(valeur=repr(valeur)), self.assertRaises(RegleMetier):
                app.variables_action({"action": "textes", "ident_eq": v.ident_eq, "cle": v.cle, "libelle": valeur})

    def test_relecture_une_ligne_physique_par_element(self):
        app, _ = self.ouvrage()
        s = app.s
        s.appliquer_adressage(adressage.calculer(s).empreinte, ("automate",))
        v = s.variables()[0]
        s.ouvrage.equipement(v.ident_eq).libelles[v.cle] = "ligne1\nligne2;x"            # ouvrage ancien
        f = self.apprendre(app, "Name;Address;Text\r\nA_é;%MW100;t1\r\nA_2;%MW101;t2\r\n".encode("utf-8"),
                           "Format crlf", nature="teletransmission")
        with self.assertRaises(fa.FormatRefuse) as ctx:
            fa.exporter(f, s)
        self.assertIn(v.nom, str(ctx.exception))
        texte = fa.produire_texte(f["definition"], s)
        self.assertTrue(any("retour à la ligne" in e for e in fa.relire(f["definition"], texte, s)))

    def test_champ_entre_guillemets_refuse_sans_guillemets_appris(self):
        app, _ = self.ouvrage()
        s = app.s
        s.appliquer_adressage(adressage.calculer(s).empreinte, ("automate",))
        v = s.variables()[0]
        s.ouvrage.equipement(v.ident_eq).libelles[v.cle] = 'Vanne "amont"'
        f = self.apprendre(app, "Name;Address;Text\r\nA_é;%MW100;t1\r\nA_2;%MW101;t2\r\n".encode("utf-8"),
                           "Format sans guillemets", nature="teletransmission")
        with self.assertRaises(fa.FormatRefuse) as ctx:
            fa.exporter(f, s)
        self.assertIn("entre guillemets", str(ctx.exception))


class TestNomsDeFeuille(Base):
    """Point 4 : « / » interdit dans un nom de feuille Excel."""

    def test_liste_es_et_ecrire_xlsx(self):
        app, _ = self.ouvrage()
        _, octets = app.exporter({"quoi": "liste_es"})
        z = zipfile.ZipFile(io.BytesIO(octets))
        feuilles = re.findall(r'<sheet name="([^"]*)"', z.read("xl/workbook.xml").decode("utf-8"))
        self.assertIn("Liste des ES", feuilles)
        self.assertFalse([n for n in feuilles if re.search(r"[\\/?*\[\]:]", n)])
        self.assertEqual(load_workbook(io.BytesIO(octets)).sheetnames[0], "Liste des ES")
        chemin = os.path.join(self.donnees.name, "x.xlsx")
        for nom in ("A/B", "A\\B", "A?", "A*", "[A]", "A:B", ""):
            with self.subTest(nom=nom), self.assertRaises(ValueError):
                ecrire_xlsx(chemin, [(nom, ["A"], [["x"]], [10])])


class TestNomsFormatAppris(Base):
    """Point 5 : mêmes refus de nom que la recette (R-NOM-01 à 03) ; la saisie contrôle la longueur."""

    def test_nom_trop_long(self):
        app, ids = self.ouvrage()
        with self.assertRaises(RegleMetier) as ctx:
            app.configurer_equipement({"action": "ajouter_es", "ident_eq": ids[0], "point": "ET",
                                       "code": "CODE_TRES_LONG_POUR_DEPASSER", "designation": "Essai longueur"})
        self.assertIn("32 au plus", str(ctx.exception))
        p = self.ajouter_es_brute(app, ids[0], "CODE_TRES_LONG_POUR_DEPASSER", "Essai longueur")
        self.assertGreater(len(p.nom), 32)
        f = self.apprendre(app, b"Nom;Adresse\r\nA;%I0.3.0\r\nB;%I0.3.1\r\n", "ES csv")
        with self.assertRaises(fa.FormatRefuse) as ctx:
            fa.exporter(f, app.s)
        self.assertIn("R-NOM-01", str(ctx.exception))

    def test_nom_mal_forme_et_double(self):
        items = [type("X", (), {"nom": n})() for n in ("A_B", "A__B", "A_B", "1A")]
        refus = fa._controler_noms(items)
        self.assertTrue(any(r.startswith("R-NOM-02 A__B") for r in refus))
        self.assertTrue(any(r.startswith("R-NOM-03 A_B") for r in refus))
        self.assertTrue(any(r.startswith("R-NOM-02 1A") for r in refus))


class TestTablesVides(Base):
    """Point 6 : table type / sens vide pour une nature présente : refus, jamais « INT » inventé."""

    def test_refus(self):
        app, _ = self.ouvrage()
        ex = b"Name;Address;Direction;Data type\r\nDI_1;%I0.3.0;Input;Bool\r\nDI_2;%I0.3.1;Input;Bool\r\n"
        f = self.apprendre(app, ex, "ES dir")
        with self.assertRaises(RegleMetier) as ctx:
            app.exporter({"quoi": "format_appris", "ident": f["ident"]})
        self.assertIn("sans valeur pour EA", str(ctx.exception))
        g = self.apprendre(app, ex, "ES dir complet", reglages={
            "types": {"ET": "Bool", "ST": "Bool", "EA": "Int", "SA": "Int"},
            "sens": {"ET": "Input", "EA": "Input", "ST": "Output", "SA": "Output"}})
        _, octets = app.exporter({"quoi": "format_appris", "ident": g["ident"]})
        self.assertIn(b";Input;Int\r\n", octets)
        self.assertNotIn(b"INT", octets)


class TestEncodageEtStructure(Base):
    """Points 7 et 8 : BOM conservé, encodage d'un exemple ASCII signalé, guillemets partiels, préambule, nombres."""

    def test_bom_conserve(self):
        app, _ = self.ouvrage()
        f = self.apprendre(app, "﻿Nom;Adresse\r\nA_é;%I0.3.0\r\nB;%I0.3.1\r\n".encode("utf-8"), "Format bom")
        self.assertEqual(f["definition"]["encodage"], "utf-8-sig")
        _, octets, _ = fa.exporter(f, app.s)
        self.assertTrue(octets.startswith(b"\xef\xbb\xbfNom;Adresse"))

    def test_exemple_ascii_encodage_indetermine(self):
        app, _ = self.ouvrage()
        ex = b"Nom;Adresse\r\nA;%I0.3.0\r\nB;%I0.3.1\r\n"
        a = fa.analyser(ex, "e.csv")
        self.assertFalse(a["encodage_certain"])
        self.assertTrue(any("Encodage indéterminé" in x for x in a["alertes"]))
        f = self.apprendre(app, ex, "Format ascii")
        self.assertIn("Encodage supposé UTF-8", fa.exporter(f, app.s)[2])
        g = self.apprendre(app, ex, "Format ascii ansi", reglages={"encodage": "cp1252"})
        self.assertEqual(g["definition"]["encodage"], "cp1252")
        self.assertNotIn("Encodage supposé", fa.exporter(g, app.s)[2])
        with self.assertRaises(fa.FormatRefuse):
            fa.definir(a, {"encodage": "latin-9"})

    def test_guillemets_partiels_et_preambule_signales(self):
        a = fa.analyser(b'// Export du 01/01\nName,Address,Type,Comment\n"A_1",%I0.3.0,BOOL,"c1"\n'
                        b'"A_2",%I0.3.1,BOOL,"c2"\n', "e.csv")
        self.assertFalse(a["guillemets"])
        self.assertTrue(a["guillemets_partiels"])
        self.assertTrue(any("Guillemets sur une partie" in x for x in a["alertes"]))
        self.assertTrue(a["preambule_a_confirmer"])
        self.assertTrue(any("constantes à confirmer" in x for x in a["alertes"]))

    def test_colonne_numerique_ecrite_en_nombre(self):
        app, _ = self.ouvrage()
        wb = Workbook()
        ws = wb.active
        ws.title = "IO"
        ws.append(["Nom", "Adresse", "Voie", "Commentaire"])
        ws.append(["DI_1", "%I0.3.0", 0, "x"])
        ws.append(["DI_2", "%I0.3.1", 1, "y"])
        bio = io.BytesIO()
        wb.save(bio)
        f = self.apprendre(app, bio.getvalue(), "ES xlsx", fichier="io.xlsx")
        _, octets, _ = fa.exporter(f, app.s)
        ligne = load_workbook(io.BytesIO(octets))["IO"][2]
        self.assertEqual((ligne[2].data_type, type(ligne[2].value)), ("n", int))
        self.assertEqual(ligne[0].data_type, "s")
        self.assertEqual(fa._nombre("1000.10"), "1000.10")             # ne se relirait pas à l'identique
        self.assertEqual(fa._nombre("-3"), -3)


class TestCartesEtMarque(Base):
    """Points 9 et 10 : pas de perte silencieuse d'une E/S, unité de l'échelle, marque d'export R6."""

    def test_deux_es_sur_une_voie_refusees(self):
        app, _ = self.ouvrage()
        s = app.s
        a, b = [p for p in s.points() if p.point == "ET" and p.module][:2]
        eq = s.ouvrage.equipement(b.ident_eq)
        eq.es_meta[b.cle] = {**eq.es_meta.get(b.cle, {}), "module": a.module, "voie": str(a.voie)}
        eq.adresses_es[b.cle] = a.adresse
        self.assertTrue(s.erreurs_materiel())
        with self.assertRaises(RegleMetier) as ctx:
            app.exporter({"quoi": "cartes"})
        self.assertIn("Export refusé", str(ctx.exception))

    def test_unite_de_l_echelle_analogique(self):
        app, _ = self.ouvrage()
        s = app.s
        s.appliquer_adressage(adressage.calculer(s).empreinte, ("automate",))
        tm = next(v for v in s.variables() if v.famille == "TM" and v.nom_es)
        self.assertEqual(tm.unite, "m")                                 # unité du référentiel
        _, octets = app.exporter({"quoi": "tele_etudes"})
        ws = load_workbook(io.BytesIO(octets))["Télétransmission"]
        ligne = next(r for r in ws.iter_rows(values_only=True) if r[6] == tm.nom)
        self.assertEqual(ligne[11], "m3")                               # unité de l'échelle de l'E/S liée
        f = self.apprendre(app, "Name;Address;Unit\r\nA_é;%MW100;m\r\nA_2;%MW101;bar\r\n".encode("utf-8"),
                           "Format unite", nature="teletransmission", reglages={"colonnes": ["nom", "adresse", "unite"]})
        _, texte, _ = fa.exporter(f, s)
        self.assertIn(f"{tm.nom};{tm.adresse};m3\r\n".encode(), texte)

    def test_unite_inconnue_signalee(self):
        app, _ = self.ouvrage()
        s = app.s
        s.appliquer_adressage(adressage.calculer(s).empreinte, ("automate",))
        tm = next(v for v in s.variables() if v.famille == "TM" and v.nom_es)
        p = next(p for p in s.points() if p.nom == tm.nom_es)
        eq = s.ouvrage.equipement(p.ident_eq)
        eq.es_meta[p.cle]["analogique"]["unite"] = ""                   # échelle sans unité (ouvrage ancien)
        _, octets = app.exporter({"quoi": "tele_etudes"})
        ws = load_workbook(io.BytesIO(octets))["Télétransmission"]
        self.assertEqual(next(r for r in ws.iter_rows(values_only=True) if r[6] == tm.nom)[11], "à définir")
        f = self.apprendre(app, "Name;Address;Unit\r\nA_é;%MW100;m\r\nA_2;%MW101;bar\r\n".encode("utf-8"),
                           "Format unite", nature="teletransmission", reglages={"colonnes": ["nom", "adresse", "unite"]})
        with self.assertRaises(fa.FormatRefuse) as ctx:
            fa.exporter(f, s)
        self.assertIn("unité inconnue", str(ctx.exception))

    def test_marque_d_export_format_appris_et_tele_etudes(self):
        for numero, quoi in (("33", "format_appris"), ("34", "tele_etudes")):
            with self.subTest(quoi=quoi):
                app, _ = self.ouvrage(numero=numero)
                self.assertFalse(app.s.ouvrage.deja_exporte)
                if quoi == "format_appris":
                    f = self.apprendre(app, b"Nom;Adresse\r\nA;%I0.3.0\r\nB;%I0.3.1\r\n", "ES csv " + quoi)
                    app.exporter({"quoi": quoi, "ident": f["ident"]})
                else:
                    app.exporter({"quoi": quoi})
                self.assertIs(app.s.ouvrage.deja_exporte, True)


class TestImports(Base):
    """Point 11 : décodage des fichiers importés."""

    def test_csv_windows_1252_jamais_lu_en_utf16(self):
        random.seed(1)
        mots = ["Marche", "pompe", "bâche", "Défaut", "électrique", "débit", "niveau", "Arrêt", "sûreté", "énergie"]
        for _ in range(300):
            lignes = ["Nom;Adresse;Commentaire"] + [f"P_{k};%MW{100 + k};{' '.join(random.sample(mots, 3))}"
                                                     for k in range(random.randint(1, 6))]
            octets = ("\r\n".join(lignes) + "\r\n").encode("cp1252")
            if len(octets) % 2:
                octets += b" "
            self.assertTrue(isrc._decodage(octets).startswith("Nom;"), octets)
        for enc in ("utf-16", "utf-16-le", "utf-16-be"):
            with self.subTest(enc=enc):
                self.assertTrue(isrc._decodage("Nom;Adresse\r\nA;%MW1\r\n".encode(enc)).startswith("Nom;"))

    def test_xsy_iso_8859_1(self):
        chemin = os.path.join(self.donnees.name, "l1.xsy")
        with open(chemin, "wb") as fh:
            fh.write('<?xml version="1.0" encoding="ISO-8859-1"?><VariablesExchangeFile><dataBlock>'
                     '<variables name="A" typeName="EBOOL" topologicalAddress="%I0.1.0"><comment>Défaut bâche'
                     '</comment></variables></dataBlock></VariablesExchangeFile>'.encode("latin-1"))
        self.assertEqual(ce.lire_xsy(chemin)[0].commentaire, "Défaut bâche")

    def test_topkapi_octet_illisible(self):
        with self.assertRaises(ft.FormatTopkapiInvalide) as ctx:
            ft.lire_octets(b"Version\t1\r\n\x81\r\n", "t.txt")
        self.assertIn("81", str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
