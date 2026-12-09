"""Lot O9 (09/12/2026) : cahier de recette entrées-sorties et matériel automatismes, FAT et SAT, en Word et en PDF
(docs/AUDIT_OUVERTURE.md § 14).

Nom exact, périmètre affiché (vérification des E/S et du matériel déclarés, PAS un test fonctionnel), structure
synthétique (page de garde, sommaire, objet et périmètre, matériel, E/S par équipement, réserves, signatures),
en-tête et pied de page, identifiants d'essai stables, rattachement à la référence INITIALE (reprise d'un cahier
réimporté inchangée), personnalisation du poste (logo contrôlé, entreprise, client, couleur, pied de page).
Ouvrage fictif (XTST).
"""
import base64
import io
import json
import os
import re
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from genvar import cahier_recette, essais, essais_reference as er, personnalisation, tableur

RACINE = Path(__file__).resolve().parents[1]
TITRE = "Cahier de recette entrées-sorties et matériel automatismes"


def png(largeur=300, hauteur=100, couleur="#C0392B", mode="RGB", fmt="PNG") -> bytes:
    from PIL import Image
    b = io.BytesIO()
    Image.new(mode, (largeur, hauteur), couleur).save(b, fmt)
    return b.getvalue()


def texte_docx(chemin) -> str:
    """Texte visible du document (corps, en-tête, pied), paragraphes séparés par des retours à la ligne."""
    with zipfile.ZipFile(chemin) as z:
        morceaux = []
        for nom in ("word/document.xml", "word/header1.xml", "word/footer1.xml"):
            xml = z.read(nom).decode("utf-8")
            xml = re.sub(r"</w:p>", "\n", xml)
            xml = re.sub(r"<w:br/>|<w:tab/>", " ", xml)
            morceaux.append(re.sub(r"<[^>]+>", "", xml))
    import html
    return html.unescape("\n".join(morceaux))


def texte_pdf(chemin) -> list[str]:
    from pdfminer.high_level import extract_text
    from pdfminer.pdfpage import PDFPage
    with open(chemin, "rb") as f:
        n = len(list(PDFPage.get_pages(f)))
    return [extract_text(chemin, page_numbers=[i]) for i in range(n)]


def plat(texte: str) -> str:
    return " ".join(texte.split())


class Base(unittest.TestCase):
    """Ouvrage fictif avec matériel retenu (rack, alimentation, processeur, communication, carte) et E/S implantées."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="ogias-o9-")
        self.env = patch.dict(os.environ, {"SOREP_DATA_DIR": self.tmp.name})
        self.env.start()
        from sorep_web.serveur import Application
        app = self.app = Application()
        app.listes_ouvrage_action({"action": "ajouter", "groupe": "lieux", "code": "XTST", "libelle": "Lieu fictif"})
        app.nouveau({"mode": "Neuf"})
        app.fiche_ouvrage({"action": "creer", "identification": {
            "lieu": "XTST", "code_ouvrage": "RV", "numero_ouvrage": "09", "revision": "B",
            "libelle": "Réservoir fictif O9", "automate": "Sch - M340"}})
        idents = []
        for t, n in (("HV", "01"), ("PM", "01")):
            i = app.ajouter_equipement({"type": t, "numero": n, "se": "00"})["ident"]
            app.decider_proposition({"ident_eq": i, "decision": "retenir"})
            idents.append(i)
        app.valider_equipements({"idents": idents, "valide": True})
        app.es_valider({"niveau": "contenu", "paires": [{"ident_eq": p["ident_eq"], "cle": p["cle"]}
                                                       for p in app.es({})["points"]]})
        app.materiel_action({"action": "config", "alimentation": "BMX CPS 3500", "processeur": "BMX P34 2020",
                             "communication": ["BMX NOE 0100"]})
        app.materiel_action({"action": "appliquer"})
        app.modules_action({"action": "implanter"})
        self.s = app.s

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def chemin(self, nom):
        return os.path.join(self.tmp.name, nom)

    def generer(self, nature="FAT", fmt="docx", nom=None):
        c = self.chemin(nom or f"cahier_{nature}.{fmt}")
        ref = cahier_recette.generer(c, self.s, nature, fmt)
        return c, ref


class TestNomEtPerimetre(Base):
    def test_titre_exact_partout(self):
        self.assertEqual(essais.TITRE, TITRE)
        c, _ = self.generer("FAT", "docx")
        t = texte_docx(c)
        self.assertIn(TITRE, t)
        self.assertIn("FAT · recette en usine", t)
        p, _ = self.generer("SAT", "pdf")
        pages = texte_pdf(p)
        self.assertIn(TITRE, plat(pages[0]))
        self.assertIn("SAT · recette sur site", plat(pages[0]))
        with zipfile.ZipFile(c) as z:
            self.assertIn(TITRE, z.read("docProps/core.xml").decode("utf-8"))
        # le classeur de report porte le même nom (sommaire) ; l'ancien nom a disparu des textes livrés
        x = self.chemin("cahier.xlsx")
        essais.exporter(x, self.s, "FAT")
        self.assertEqual(tableur.lire_classeur(x)["Sommaire"][0][0], f"{TITRE} (FAT)")
        for f in (RACINE / "sorep_web/static/app.js", RACINE / "genvar/generation_groupee.py"):
            self.assertNotIn("Cahier d'essais", f.read_text(encoding="utf-8"), f.name)

    def test_perimetre_affiche_pas_un_test_fonctionnel(self):
        for fmt in ("docx", "pdf"):
            c, _ = self.generer("FAT", fmt)
            t = plat(texte_docx(c) if fmt == "docx" else " ".join(texte_pdf(c)))
            with self.subTest(fmt=fmt):
                self.assertIn("Ce n'est pas un test fonctionnel", t)
                self.assertIn("analyse fonctionnelle, hors périmètre", t)
                self.assertIn("non qualifiés", t)                                  # règle des exports conservée
                self.assertIn("Conformité documentaire seulement", t)

    def test_aucun_texte_fonctionnel_hors_mention_du_perimetre(self):
        """Le cahier ne décrit aucun essai fonctionnel : le mot n'apparaît que dans les mentions du périmètre."""
        c, _ = self.generer("FAT", "docx")
        t = plat(texte_docx(c))
        for phrase in (essais.PERIMETRE, cahier_recette.perimetre("FAT")[3][1], er.AVERTISSEMENT):
            self.assertIn(plat(phrase), t)
            t = t.replace(plat(phrase), "")
        self.assertNotIn("fonctionnel", t.lower())
        for mot in ("séquence", "régulation", "mode de marche", "analyse fonctionnelle"):
            self.assertNotIn(mot, t.lower())


class TestStructureWord(Base):
    def test_structure_synthetique(self):
        c, ref = self.generer("FAT", "docx")
        with zipfile.ZipFile(c) as z:
            noms = set(z.namelist())
            doc = z.read("word/document.xml").decode("utf-8")
            entete = z.read("word/header1.xml").decode("utf-8")
            pied = z.read("word/footer1.xml").decode("utf-8")
            for xml in (doc, entete, pied):
                import xml.dom.minidom as minidom
                minidom.parseString(xml.encode("utf-8"))                      # XML bien formé
        self.assertTrue({"[Content_Types].xml", "word/document.xml", "word/styles.xml", "word/header1.xml",
                         "word/footer1.xml", "word/header2.xml", "word/footer2.xml"} <= noms)
        self.assertIn("<w:titlePg/>", doc)                                    # page de garde sans en-tête
        self.assertIn('TOC \\o "1-1"', doc)                                   # sommaire (champ Word)
        titres = re.findall(r'<w:pStyle w:val="Titre1"/>.*?<w:t xml:space="preserve">([^<]+)</w:t>', doc)
        self.assertEqual(titres, ["1. Objet et périmètre", "2. Matériel automatismes déclaré", "3. Entrées-sorties",
                                  "4. Réserves", "5. Synthèse et signatures"])
        self.assertIn(" PAGE ", pied)
        self.assertIn(" NUMPAGES ", pied)
        self.assertIn(cahier_recette.SOUS_TITRES["FAT"].split(" ")[0], entete)
        reference_doc = f"CR-ES-{self.s.ouvrage.prefixe()}-FAT-B"
        self.assertIn(reference_doc, entete)
        self.assertIn(ref["ident"], doc)                                      # identifiant de génération
        self.assertIn("<w:tblHeader/>", doc)                                  # en-tête de tableau répété
        t = texte_docx(c)
        for attendu in ("Visa du document", "Rédigé par", "Vérifié par", "Accepté par", "Recette prononcée",
                        "BMX P34 2020", "BMX CPS 3500", "Carte"):
            self.assertIn(attendu, t)
        # tableaux compacts : largeur fixe, jamais plus large que la zone utile (186 mm)
        for largeur in re.findall(r'<w:tblW w:w="(\d+)"', doc):
            self.assertLessEqual(int(largeur), round(186 * 56.6929) + 1)
        for cols in (cahier_recette.colonnes_es("FAT"), cahier_recette.colonnes_es("SAT"),
                     cahier_recette.COLONNES_MATERIEL, cahier_recette.COLONNES_RESERVES,
                     cahier_recette.COLONNES_SIGNATURES):
            self.assertAlmostEqual(sum(w for _, w in cols), 186)

    def test_meme_contenu_memes_octets(self):
        from genvar import cahier_recette_docx, cahier_recette_pdf
        ref = er.generer(self.chemin("x.xlsx"), self.s, "FAT")
        doc = cahier_recette.contenu(self.s, "FAT", ref, personnalisation.lire())
        for module, ext in ((cahier_recette_docx, "docx"), (cahier_recette_pdf, "pdf")):
            a, b = self.chemin(f"a.{ext}"), self.chemin(f"b.{ext}")
            module.ecrire(a, doc)
            module.ecrire(b, doc)
            with open(a, "rb") as fa, open(b, "rb") as fb:
                self.assertEqual(fa.read(), fb.read(), ext)


class TestStructurePDF(Base):
    def test_pages_entete_pied_et_sommaire(self):
        c, ref = self.generer("FAT", "pdf")
        with open(c, "rb") as f:
            self.assertTrue(f.read(5) == b"%PDF-")
        pages = [plat(p) for p in texte_pdf(c)]
        n = len(pages)
        self.assertGreaterEqual(n, 3)
        self.assertNotIn("Page 1 /", pages[0])                               # page de garde sans pied numéroté
        for i, p in enumerate(pages[1:], 2):
            self.assertIn(f"Page {i} / {n}", p)
            self.assertIn("Cahier de recette E/S et matériel automatismes · FAT", p)
            self.assertIn(f"CR-ES-{self.s.ouvrage.prefixe()}-FAT-B", p)
        self.assertIn("Sommaire", pages[1])
        for titre in cahier_recette.SECTIONS:
            self.assertTrue(re.search(rf"\d\. {re.escape(titre)} \.", pages[1]), titre)   # entrée de sommaire + page
        tout = " ".join(pages)
        self.assertIn(ref["ident"], tout)
        for attendu in ("Visa du document", "Recette prononcée", "Réserves", "BMX P34 2020"):
            self.assertIn(attendu, tout)

    def test_caracteres_hors_police_remplaces_lisiblement(self):
        from genvar.cahier_recette_pdf import texte_pdf as t
        self.assertEqual(t("a < b & c → d ≤ 3"), "a &lt; b &amp; c -&gt; d &lt;= 3")
        self.assertEqual(t("Œuvre « é » ™"), "Œuvre « é » ™")
        self.assertEqual(t("𝛼"), "?")


class TestIdentifiantsEtReference(Base):
    def ids(self, chemin, fmt):
        texte = texte_docx(chemin) if fmt == "docx" else " ".join(texte_pdf(chemin))
        return set(re.findall(r"(?:FAT|SAT)-[0-9a-f]{8}-[A-Z0-9_]+-[A-Z]{2,3}(?:~\d+)?", texte))

    def test_identifiants_stables_et_identiques_au_classeur(self):
        x = self.chemin("cahier.xlsx")
        ref_x = er.generer(x, self.s, "FAT")
        attendus = {e["id"] for e in ref_x["essais"]}
        self.assertTrue(attendus)
        for e in ref_x["essais"]:
            self.assertEqual(e["id"], er.identifiant_derive("FAT", e["eq"], e["cle"].split("|", 1)[1], e["nature"]))
        for fmt in ("docx", "pdf"):
            c, ref = self.generer("FAT", fmt)
            with self.subTest(fmt=fmt):
                self.assertEqual({e["id"] for e in ref["essais"]}, attendus)     # même registre, jamais réattribués
                self.assertEqual(self.ids(c, fmt), attendus)

    def test_reprise_d_un_cahier_reimporte_comparee_a_sa_reference_initiale(self):
        nom, octets = self.app.exporter({"quoi": "essais_fat"})
        self.assertTrue(nom.endswith("_cahier_recette_es_materiel_FAT.xlsx"))
        x = self.chemin(nom)
        with open(x, "wb") as f:
            f.write(octets)
        feuilles = tableur.lire_classeur(x)
        initiale = er.lire_generation(feuilles)
        self.generer("FAT", "docx")                                           # éditions Word et PDF postérieures
        self.generer("FAT", "pdf")
        rapport = er.analyser_retour(feuilles, self.s.ouvrage.ident_projet)
        self.assertEqual(rapport["generation"], initiale)                     # jamais la dernière édition
        self.assertTrue(rapport["documentaire"]["conforme"])
        lu = essais.lire(feuilles, self.s, "FAT")                             # report inchangé
        self.assertEqual(lu["erreurs"], [])

    def test_journal_et_resultats_deja_reportes(self):
        pts = essais.points(self.s, "FAT")
        self.s.ouvrage.essais = {"FAT": {
            pts[0]["cle"]: {"resultat": "Conforme", "remarque": "", "date": "08/12/2026", "visa": "JD", "adresse": pts[0]["adresse"]},
            pts[1]["cle"]: {"resultat": "Non conforme", "remarque": "Fil inversé fictif", "date": "08/12/2026",
                            "visa": "JD", "adresse": pts[1]["adresse"]},
            pts[2]["cle"]: {"resultat": "Conforme", "remarque": "", "date": "", "visa": "", "adresse": "%I9.9"}}}
        c, ref = self.generer("FAT", "pdf")
        with open(c, "rb") as f:
            octets = f.read()
        j = er.journal(self.s.ouvrage.ident_projet)
        self.assertEqual([e["action"] for e in j["entrees"]][-2:], ["génération", "édition PDF"])
        self.assertEqual(j["entrees"][-1]["generation"], ref["ident"])
        import hashlib
        self.assertEqual(j["entrees"][-1]["sha256"], hashlib.sha256(octets).hexdigest())
        self.assertTrue(j["chainage_intact"])
        doc = cahier_recette.contenu(self.s, "FAT", ref, personnalisation.lire())
        lignes = {x["id"]: x for g in doc["groupes"] for x in g["lignes"]}
        ids = {e["cle"]: e["id"] for e in ref["essais"]}
        self.assertEqual(cahier_recette.cases(lignes[ids[pts[0]["cle"]]]["resultat"]), ["X", "", ""])
        self.assertEqual(cahier_recette.cases(lignes[ids[pts[1]["cle"]]]["resultat"]), ["", "X", ""])
        self.assertEqual(cahier_recette.cases(lignes[ids[pts[2]["cle"]]]["resultat"]), ["", "", ""])   # à refaire
        reserves = {r["id"]: r for r in doc["reserves"]}
        self.assertIn("Fil inversé fictif", reserves[ids[pts[1]["cle"]]]["constat"])
        self.assertIn("à refaire", reserves[ids[pts[2]["cle"]]]["constat"])
        self.assertEqual(dict(doc["synthese"])["À refaire (adresse changée)"], "1")

    def test_refus(self):
        with self.assertRaises(essais.EssaiRefuse):
            cahier_recette.generer(self.chemin("x.odt"), self.s, "FAT", "odt")
        with self.assertRaises(essais.EssaiRefuse):
            cahier_recette.generer(self.chemin("x.pdf"), self.s, "XYZ", "pdf")


class TestLogoEtPersonnalisation(Base):
    def test_logo_present_en_garde_et_en_entete_word_et_pdf(self):
        personnalisation.definir_logo(png())
        personnalisation.enregistrer({"entreprise": "Intégrateur fictif", "client": "Client fictif",
                                      "couleur": "#0f5c4d", "pied": "Pied fictif"})
        c, _ = self.generer("FAT", "docx")
        with zipfile.ZipFile(c) as z:
            self.assertEqual(z.read("word/media/logo.png")[:8], b"\x89PNG\r\n\x1a\n")
            doc, entete = z.read("word/document.xml").decode(), z.read("word/header1.xml").decode()
            self.assertIn('r:embed="rIdLogo"', doc)                            # page de garde
            self.assertIn('r:embed="rIdLogo"', entete)                         # en-tête
            self.assertIn("media/logo.png", z.read("word/_rels/header1.xml.rels").decode())
            self.assertIn('w:fill="0F5C4D"', doc)                              # couleur d'accent
            self.assertIn("Pied fictif", z.read("word/footer1.xml").decode())
        t = texte_docx(c)
        self.assertIn("Intégrateur fictif", t)
        self.assertIn("Client fictif", t)
        p, _ = self.generer("FAT", "pdf")
        import pymupdf
        with pymupdf.open(p) as d:
            self.assertGreaterEqual(len(d[0].get_images()), 1)                 # page de garde
            self.assertGreaterEqual(len(d[1].get_images()), 1)                 # en-tête
            self.assertIn("Pied fictif", d[1].get_text())

    def test_sans_logo(self):
        c, _ = self.generer("FAT", "docx")
        with zipfile.ZipFile(c) as z:
            self.assertNotIn("word/media/logo.png", z.namelist())
            self.assertNotIn("rIdLogo", z.read("word/document.xml").decode())
        p, _ = self.generer("FAT", "pdf")
        import pymupdf
        with pymupdf.open(p) as d:
            self.assertEqual(sum(len(page.get_images()) for page in d), 0)

    def test_logo_invalide_refuse_rien_n_est_ecrit(self):
        from PIL import Image
        gif = io.BytesIO()
        Image.new("RGB", (40, 40)).save(gif, "GIF")
        cas = {"vide": b"", "texte": b"Ceci n'est pas une image", "gif": gif.getvalue(),
               "png tronqué": png()[:60], "trop petit": png(8, 8), "trop grand": png(4100, 20),
               "trop lourd": b"\x89PNG\r\n\x1a\n" + b"0" * (personnalisation.TAILLE_MAX_LOGO + 1),
               "svg": b"<svg xmlns='http://www.w3.org/2000/svg'/>"}
        for nom, octets in cas.items():
            with self.subTest(cas=nom), self.assertRaises(personnalisation.PersonnalisationRefusee):
                personnalisation.definir_logo(octets)
        self.assertFalse(personnalisation.lire()["logo"])
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "Personnalisation", "logo.png")))

    def test_logo_jpeg_et_transparence_reecrits_en_png_sans_metadonnees(self):
        from PIL import Image
        jpeg = png(5000 // 2, 400, fmt="JPEG")
        r = personnalisation.definir_logo(jpeg)
        self.assertTrue(r["logo"])
        stocke = personnalisation.logo()
        self.assertEqual(stocke[:8], b"\x89PNG\r\n\x1a\n")
        self.assertLessEqual(max(personnalisation.dimensions(stocke)), personnalisation.COTE_STOCKE)
        personnalisation.definir_logo(png(200, 80, (10, 20, 30, 0), mode="RGBA"))
        with Image.open(io.BytesIO(personnalisation.logo())) as im:
            self.assertEqual(im.mode, "RGBA")
        personnalisation.retirer_logo()
        self.assertFalse(personnalisation.lire()["logo"])
        self.assertIsNone(personnalisation.logo())

    def test_reglages_controles(self):
        with self.assertRaises(personnalisation.PersonnalisationRefusee):
            personnalisation.enregistrer({"couleur": "rouge"})
        with self.assertRaises(personnalisation.PersonnalisationRefusee):
            personnalisation.enregistrer({"entreprise": "x" * 81})
        with self.assertRaises(personnalisation.PersonnalisationRefusee):
            personnalisation.enregistrer({"pied": "a\x07b"})
        r = personnalisation.enregistrer({"entreprise": "  Société   fictive ", "couleur": "#abcdef"})
        self.assertEqual((r["entreprise"], r["couleur"]), ("Société fictive", "#ABCDEF"))
        with open(os.path.join(self.tmp.name, "Personnalisation", "cahier_recette.json"), encoding="utf-8") as f:
            self.assertEqual(json.load(f)["format"], personnalisation.FORMAT)
        self.assertEqual(personnalisation.texte_sur("#1F3A5F"), "#FFFFFF")       # lisible sur fond sombre
        self.assertEqual(personnalisation.texte_sur("#F5D76E"), "#14243B")       # et sur fond clair

    def test_serveur_routes_et_exports(self):
        app = self.app
        r = app.personnalisation_web()
        self.assertEqual((r["logo"], r["logo_apercu"]), (False, ""))
        r = app.personnalisation_action({"action": "logo", "nom": "logo.png",
                                         "contenu": base64.b64encode(png()).decode()})
        self.assertTrue(r["logo_apercu"].startswith("data:image/png;base64,"))
        from genvar.session import RegleMetier
        for d in ({"action": "logo", "nom": "logo.gif", "contenu": base64.b64encode(png()).decode()},
                  {"action": "logo", "nom": "logo.png", "contenu": "%%%"},
                  {"action": "logo", "nom": "logo.png", "contenu": base64.b64encode(b"pas une image").decode()},
                  {"action": "enregistrer", "couleur": "bleu"}, {"action": "inconnue"}):
            with self.subTest(d=d.get("nom") or d["action"]), self.assertRaises(RegleMetier):
                app.personnalisation_action(d)
        app.personnalisation_action({"action": "enregistrer", "entreprise": "Fictive SA"})
        from sorep_web.serveur import EXPORTS_A_EFFET, ROUTES_GET, ROUTES_POST
        self.assertEqual(ROUTES_GET["/api/personnalisation"], "personnalisation_web")
        self.assertEqual(ROUTES_POST["/api/personnalisation/action"], "personnalisation_action")
        for nature in ("fat", "sat"):
            for fmt, signature in (("docx", b"PK"), ("pdf", b"%PDF")):
                quoi = f"cahier_recette_{nature}_{fmt}"
                self.assertIn(quoi, EXPORTS_A_EFFET)                           # jamais déclenché par un simple lien
                nom, octets = app.exporter({"quoi": quoi})
                with self.subTest(quoi=quoi):
                    self.assertTrue(nom.endswith(f"_cahier_recette_es_materiel_{nature.upper()}.{fmt}"))
                    self.assertTrue(octets.startswith(signature))
        self.assertTrue(app.personnalisation_action({"action": "retirer_logo"})["logo"] is False)


class TestCompatibilite(unittest.TestCase):
    def test_formats_du_classeur_de_report_inchanges(self):
        self.assertEqual(essais.CLE_COLONNE, "Clé OGIAS (ne pas modifier)")
        self.assertEqual(er.COLONNE_ID, "Identifiant d'essai (ne pas modifier)")
        self.assertEqual(er.LIBELLE_GENERATION, "Identifiant de génération")
        self.assertEqual(set(essais.NATURES), {"FAT", "SAT"})
        self.assertEqual(er.identifiant_derive("FAT", "a1b2c3d4", "TS_MA", "ET"), "FAT-a1b2c3d4-TS_MA-ET")

    def test_dependances_epinglees_et_embarquees(self):
        runtime = (RACINE / "requirements-runtime.lock").read_text(encoding="utf-8")
        ci = (RACINE / "requirements-ci.lock").read_text(encoding="utf-8")
        for dep in ("reportlab==", "pillow==", "charset-normalizer=="):
            self.assertIn(dep, runtime)
            self.assertIn(dep, ci)
        self.assertEqual(re.search(r"reportlab==(\S+)", runtime).group(1), re.search(r"reportlab==(\S+)", ci).group(1))
        self.assertEqual(re.search(r"pillow==(\S+)", runtime).group(1), re.search(r"pillow==(\S+)", ci).group(1))
        portable = (RACINE / "outils/construire_portable.py").read_text(encoding="utf-8")
        self.assertIn("PIL, reportlab", portable)                             # contrôlé dans le runtime portable

    def test_interface(self):
        js = (RACINE / "sorep_web/static/app.js").read_text(encoding="utf-8")
        for attendu in ("Cahier de recette (Word)", "Cahier de recette (PDF)", "Personnaliser (logo, nom)",
                        TITRE, "/api/personnalisation/action"):
            self.assertIn(attendu, js)


if __name__ == "__main__":
    unittest.main()
