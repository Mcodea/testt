"""Lot O10 (09/12/2026) : cahier de recette, décisions de l'utilisateur (docs/AUDIT_OUVERTURE.md § 15).

1. FAT : E/S regroupées par carte puis par voie (ordre de câblage) au choix, en Word, PDF et classeur, sans changer
   les identifiants d'essai stables ni la comparaison à la référence initiale.
2. Logo PAR CLIENT, chargé une seule fois : fiche client rangée avec le référentiel du client (versionnée, tracée au
   journal, transportée par les packages après contrôle) ; réglages du poste en repli pour un ouvrage sans client.
3. SAT : tableau du matériel propre au site, saisi par l'opérateur, enregistré avec l'ouvrage, repris dans le cahier.
Plus : la génération groupée contient le Word et le PDF, d'une seule édition par nature (un document de référence).
Ouvrage fictif (XTST), client fictif.
"""
import base64
import hashlib
import io
import json
import os
import re
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from genvar import (cahier_recette, essais, essais_reference as er, fiche_client, packages, personnalisation,
                    recette_ouvrage, tableur)
from genvar.session import RegleMetier

RACINE = Path(__file__).resolve().parents[1]


def png(largeur=300, hauteur=100, couleur="#C0392B", mode="RGB", fmt="PNG") -> bytes:
    from PIL import Image
    b = io.BytesIO()
    Image.new(mode, (largeur, hauteur), couleur).save(b, fmt)
    return b.getvalue()


def texte_docx(chemin) -> str:
    import html
    with zipfile.ZipFile(chemin) as z:
        xml = z.read("word/document.xml").decode("utf-8")
    xml = re.sub(r"</w:p>", "\n", xml)
    return html.unescape(re.sub(r"<[^>]+>", "", re.sub(r"<w:br/>|<w:tab/>", " ", xml)))


def texte_pdf(chemin) -> str:
    from pdfminer.high_level import extract_text
    return " ".join(extract_text(chemin).split())


def b64(octets: bytes) -> str:
    return base64.b64encode(octets).decode("ascii")


SITE = [{"designation": "Armoire de commande", "repere": "AR01", "reference": "Fabricant fictif / AF-100",
         "quantite": "1", "observation": "IP55"},
        {"designation": "Poste de télégestion fictif", "repere": "TG01", "reference": "Fictif / TG-2", "quantite": 2,
         "observation": ""}]


class Base(unittest.TestCase):
    """Ouvrage fictif rattaché au référentiel d'un client fictif (standard du client), matériel et E/S implantés."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="ogias-o10-")
        self.env = patch.dict(os.environ, {"SOREP_DATA_DIR": self.tmp.name})
        self.env.start()
        from genvar import standards
        from genvar.referentiels import SOCLE, Registre
        from sorep_web.serveur import Application
        self.ident = Registre().creer_par_copie("Client fictif O10", SOCLE, client="Syndicat fictif")["ident"]
        std = standards.creer_standard("Standard fictif O10", "", {"charte": "charte-ogias",
                                                                   "adressage": "adressage-defaut",
                                                                   "outils": "outils-topkapi",
                                                                   "referentiel": self.ident})
        app = self.app = Application()
        app.listes_ouvrage_action({"action": "ajouter", "groupe": "lieux", "code": "XTST", "libelle": "Lieu fictif"})
        app.nouveau({"mode": "Neuf"})
        app.fiche_ouvrage({"action": "creer", "standard": std["ident"], "identification": {
            "lieu": "XTST", "code_ouvrage": "RV", "numero_ouvrage": "10", "revision": "A",
            "libelle": "Réservoir fictif O10", "automate": "Sch - M340"}})
        idents = []
        for t, n in (("HV", "01"), ("PM", "01"), ("HV", "02")):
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

    def ecrire(self, nom, octets):
        c = self.chemin(nom)
        with open(c, "wb") as f:
            f.write(octets)
        return c

    def fichier_ouvrage(self) -> dict:
        with open(self.s.chemin, encoding="utf-8") as f:
            return json.load(f)["ouvrage"]


# ====================================================================== 1. regroupement par carte puis voie
class TestRegroupement(Base):
    def test_defaut_inchange_cle_absente_du_fichier(self):
        self.assertEqual(recette_ouvrage.regroupement_fat(self.s.ouvrage), "equipement")
        self.assertNotIn("recette", self.fichier_ouvrage())
        self.assertNotIn("recette", self.s.ouvrage.vers_dict())
        ref = er.generer(self.chemin("x.xlsx"), self.s, "FAT")
        self.assertNotIn("regroupement", ref)                                # référence au format d'avant
        feuilles = tableur.lire_classeur(self.chemin("x.xlsx"))
        self.assertEqual(sorted(feuilles)[0:1], ["Sommaire"])
        self.assertTrue(all(n == "Sommaire" or n.startswith("XTSTRV10") for n in feuilles))

    def test_par_carte_word_pdf_classeur_memes_identifiants(self):
        ref_eq = er.generer(self.chemin("eq.xlsx"), self.s, "FAT")
        r = self.app.recette_action({"action": "regroupement", "valeur": "carte"})
        self.assertEqual(r["regroupement_fat"], "carte")
        self.assertEqual(self.fichier_ouvrage()["recette"], {"regroupement_fat": "carte"})   # enregistré
        ref = er.generer(self.chemin("carte.xlsx"), self.s, "FAT")
        self.assertEqual(ref["regroupement"], "carte")
        self.assertEqual({e["cle"]: e["id"] for e in ref["essais"]}, {e["cle"]: e["id"] for e in ref_eq["essais"]})
        feuilles = tableur.lire_classeur(self.chemin("carte.xlsx"))
        cartes = [n for n in feuilles if n != "Sommaire"]
        self.assertTrue(cartes and all(n.startswith("Carte ") for n in cartes))
        entete = feuilles[cartes[0]][0]
        self.assertEqual(entete[:3], ["N°", "Équipement", "Nom"])
        voies = [int(x[entete.index("Voie")]) for x in feuilles[cartes[0]][1:]]
        self.assertEqual(voies, sorted(voies))                              # ordre de câblage
        self.assertIn("Regroupement", [x[0] for x in feuilles["Sommaire"]])
        # reprise : comparé à SA référence, aucun écart ; lecture des résultats inchangée
        rapport = er.analyser_retour(feuilles, self.s.ouvrage.ident_projet)
        self.assertEqual(rapport["generation"], ref["ident"])
        self.assertTrue(rapport["documentaire"]["conforme"])
        self.assertEqual(essais.lire(feuilles, self.s, "FAT")["erreurs"], [])
        # un classeur par équipement édité AVANT le changement reste comparé à sa propre référence
        rapport = er.analyser_retour(tableur.lire_classeur(self.chemin("eq.xlsx")), self.s.ouvrage.ident_projet)
        self.assertEqual(rapport["generation"], ref_eq["ident"])
        self.assertTrue(rapport["documentaire"]["conforme"])
        ids = {e["id"] for e in ref["essais"]}
        for fmt in ("docx", "pdf"):
            c = self.chemin(f"c.{fmt}")
            r2 = cahier_recette.generer(c, self.s, "FAT", fmt)
            t = texte_docx(c) if fmt == "docx" else texte_pdf(c)
            with self.subTest(fmt=fmt):
                self.assertEqual({e["id"] for e in r2["essais"]}, ids)
                self.assertIn("Carte 0.2", t)
                self.assertIn("par carte puis par voie", t)
                self.assertEqual(set(re.findall(r"FAT-[0-9a-f]{8}-[A-Z0-9_]+-[A-Z]{2}", t)), ids)
        doc = cahier_recette.contenu(self.s, "FAT", ref, personnalisation.lire())
        self.assertEqual(doc["meta"]["regroupement"], "carte")
        lignes = [x for g in doc["groupes"] for x in g["lignes"]]
        self.assertEqual([int(x["complement2"]) for x in lignes], sorted(int(x["complement2"]) for x in lignes))
        self.assertAlmostEqual(sum(w for _, w in cahier_recette.colonnes_es("FAT", "carte")), 186)

    def test_sat_toujours_par_equipement_et_retour_au_defaut(self):
        self.app.recette_action({"action": "regroupement", "valeur": "carte"})
        self.assertEqual(recette_ouvrage.regroupement(self.s.ouvrage, "SAT"), "equipement")
        ref = er.generer(self.chemin("sat.xlsx"), self.s, "SAT")
        self.assertNotIn("regroupement", ref)
        self.app.recette_action({"action": "regroupement", "valeur": "equipement"})
        self.assertNotIn("recette", self.fichier_ouvrage())                  # clé retirée : fichier comme avant
        with self.assertRaises(RegleMetier):
            self.app.recette_action({"action": "regroupement", "valeur": "voie"})

    def test_tri_naturel(self):
        pts = [{"complement1": c, "complement2": v, "repere": "R", "nom": f"{c}-{v}"}
               for c, v in (("0.10", "1"), ("0.2", "10"), ("0.2", "2"), ("", "1"))]
        groupes = recette_ouvrage.grouper(pts, "carte")
        self.assertEqual([k for k, _ in groupes], ["0.2", "0.10", recette_ouvrage.SANS_CARTE])
        self.assertEqual([p["complement2"] for p in groupes[0][1]], ["2", "10"])


# ====================================================================== 2. fiche client (logo par client)
class TestFicheClient(Base):
    def test_sans_fiche_reglages_du_poste(self):
        personnalisation.definir_logo(png(couleur="#00AA00"))
        personnalisation.enregistrer({"entreprise": "Intégrateur fictif", "client": "Client du poste"})
        c = fiche_client.pour_ouvrage(self.s.ouvrage)
        self.assertEqual(c["source"], "poste")
        self.assertEqual(c["logo"], personnalisation.logo())
        self.assertEqual(c["perso"]["client"], "Client du poste")

    def test_logo_du_client_repris_par_le_cahier(self):
        personnalisation.definir_logo(png(couleur="#00AA00"))                  # logo du poste : repli seulement
        personnalisation.enregistrer({"entreprise": "Intégrateur fictif"})
        r = self.app.fiche_client_action({"ident": self.ident, "action": "logo", "nom": "logo.png",
                                          "contenu": b64(png(couleur="#0000AA"))})
        self.assertEqual((r["version"], r["logo"]), (1, True))
        r = self.app.fiche_client_action({"ident": self.ident, "action": "enregistrer", "couleur": "#0e6e8c",
                                          "pied": "Pied du client fictif", "client": "Syndicat fictif des eaux"})
        self.assertEqual((r["version"], r["couleur"], r["client"]), (2, "#0E6E8C", "Syndicat fictif des eaux"))
        logo_client = fiche_client.logo(self.ident)
        self.assertNotEqual(logo_client, personnalisation.logo())
        c = fiche_client.pour_ouvrage(self.s.ouvrage)
        self.assertEqual((c["source"], c["version"], c["perso"]["entreprise"]), ("client", 2, "Intégrateur fictif"))
        d = self.chemin("c.docx")
        cahier_recette.generer(d, self.s, "FAT", "docx")
        with zipfile.ZipFile(d) as z:
            self.assertEqual(z.read("word/media/logo.png"), logo_client)       # le logo du client, pas du poste
            self.assertIn('w:fill="0E6E8C"', z.read("word/document.xml").decode())
            self.assertIn("Pied du client fictif", z.read("word/footer1.xml").decode())
        self.assertIn("Syndicat fictif des eaux", texte_docx(d))
        p = self.chemin("c.pdf")
        cahier_recette.generer(p, self.s, "SAT", "pdf")
        import pymupdf
        with pymupdf.open(p) as doc:
            self.assertGreaterEqual(len(doc[0].get_images()), 1)
        j = er.journal(self.s.ouvrage.ident_projet)["entrees"][-1]
        self.assertIn("fiche client v2", j["personnalisation"])                # traçabilité de l'édition
        web = self.app.personnalisation_web()["ouvrage"]
        self.assertEqual((web["source"], web["client"]), ("client", "Syndicat fictif des eaux"))
        self.assertTrue(web["logo_apercu"].startswith("data:image/png;base64,"))
        ligne = next(x for x in self.app.referentiels_web({})["referentiels"] if x["ident"] == self.ident)
        self.assertEqual(ligne["fiche_client"], {"version": 2, "logo": True})

    def test_charge_une_fois_remplace_retire_versionne_journal(self):
        fiche_client.definir_logo(self.ident, png())
        fiche_client.definir_logo(self.ident, png(couleur="#112233"))            # remplacement
        self.assertEqual(fiche_client.lire(self.ident)["version"], 2)
        avant = fiche_client.lire(self.ident)
        self.assertEqual(fiche_client.enregistrer(self.ident, {})["version"], 2)  # rien ne change : pas de version
        r = fiche_client.retirer_logo(self.ident)
        self.assertEqual((r["version"], r["logo"]), (3, False))
        self.assertNotEqual(r["empreinte"], avant["empreinte"])
        from genvar.referentiel_depot import Depot
        dep = Depot(None, self.ident)
        actions = [e for e in dep.journal() if e["action"] == "fiche client"]
        self.assertEqual(len(actions), 3)
        self.assertEqual(dep.verifier_journal(), [])
        fiche_client.supprimer(self.ident)
        self.assertIsNone(fiche_client.lire(self.ident))
        self.assertEqual(fiche_client.pour_ouvrage(self.s.ouvrage)["source"], "poste")   # repli
        self.assertEqual(Depot(None, self.ident).journal()[-1]["action"], "fiche client")

    def test_refus_atelier_archive_logo_invalide_et_fichier_altere(self):
        with self.assertRaises(fiche_client.FicheRefusee):
            fiche_client.definir_logo("atelier", png())
        with self.assertRaises(RegleMetier):
            self.app.fiche_client_web({"ident": "atelier"})
        for octets in (b"", b"texte", png(8, 8), png()[:50], b"<svg/>"):
            with self.subTest(n=len(octets)), self.assertRaises(fiche_client.FicheRefusee):
                fiche_client.definir_logo(self.ident, octets)
        self.assertIsNone(fiche_client.lire(self.ident))                       # rien n'est écrit
        with self.assertRaises(RegleMetier):
            self.app.fiche_client_action({"ident": self.ident, "action": "logo", "nom": "logo.gif",
                                          "contenu": b64(png())})
        with self.assertRaises(RegleMetier):
            self.app.fiche_client_action({"ident": self.ident, "action": "supprimer"})   # confirmation exigée
        fiche_client.definir_logo(self.ident, png())
        _, cle_logo = fiche_client.cles(self.ident)
        with open(os.path.join(self.tmp.name, *cle_logo.split("/")), "wb") as f:
            f.write(png(couleur="#FF00FF"))                                   # remplacé à la main
        self.assertIsNone(fiche_client.logo(self.ident))
        self.assertFalse(fiche_client.lire(self.ident)["logo"])
        from genvar.referentiels import Registre
        Registre().archiver(self.ident, "Contrat terminé (fictif)")
        with self.assertRaises(fiche_client.FicheRefusee):
            fiche_client.enregistrer(self.ident, {"pied": "x"})
        self.assertIsNotNone(fiche_client.lire(self.ident))                    # consultable

    def test_lecture_sans_ecriture(self):
        fiche_client.definir_logo(self.ident, png())
        avant = {str(p): p.stat().st_mtime_ns for p in Path(self.tmp.name).rglob("*") if p.is_file()}
        fiche_client.pour_ouvrage(self.s.ouvrage)
        self.app.personnalisation_web()
        self.app.fiche_client_web({"ident": self.ident})
        apres = {str(p): p.stat().st_mtime_ns for p in Path(self.tmp.name).rglob("*") if p.is_file()}
        self.assertEqual(avant, apres)


class TestFicheClientPackages(Base):
    def autre_poste(self):
        d = tempfile.TemporaryDirectory(prefix="ogias-o10-b-")
        self.addCleanup(d.cleanup)
        return d.name

    def test_voyage_controle_dans_le_package(self):
        fiche_client.definir_logo(self.ident, png(400, 120, "#0000AA"))
        fiche_client.enregistrer(self.ident, {"couleur": "#123456", "pied": "Pied fictif"})
        nom, octets = packages.exporter({"contenu": "referentiel", "referentiel": self.ident})
        p = packages.lire(octets)
        el = next(e for e in p.elements if e["type"] == "referentiel")
        self.assertEqual(el["fiche_client"]["empreinte"], fiche_client.lire(self.ident)["empreinte"])
        self.assertIn(el["fiche_client"]["logo"], p.entrees)
        b = self.autre_poste()
        with patch.dict(os.environ, {"SOREP_DATA_DIR": b}):
            ap = packages.analyser(octets, base=b)
            a = next(x for x in ap["elements"] if x["type"] == "referentiel")
            self.assertEqual(a["fiche_client"]["etat"], "nouvelle")
            r = packages.appliquer(octets, {a["cle"]: "importer"}, ap["empreinte"], confirmer=True, base=b)
            self.assertEqual(r["resume"]["importé"], 1)
            recue = fiche_client.lire(self.ident, b)
            self.assertEqual((recue["couleur"], recue["pied"], recue["logo"]), ("#123456", "Pied fictif", True))
            self.assertEqual(fiche_client.logo(self.ident, b), fiche_client.logo(self.ident, self.tmp.name))
            self.assertEqual(recue["empreinte"], el["fiche_client"]["empreinte"])
            # réimport : identique ; une fiche locale différente est CONSERVÉE (aucun écrasement)
            ap = packages.analyser(octets, base=b)
            a = next(x for x in ap["elements"] if x["type"] == "referentiel")
            self.assertEqual((a["etat"], a["fiche_client"]["etat"]), ("identique", "identique"))
            fiche_client.enregistrer(self.ident, {"pied": "Pied local"}, base=b)
            ap = packages.analyser(octets, base=b)
            a = next(x for x in ap["elements"] if x["type"] == "referentiel")
            self.assertEqual(a["fiche_client"]["etat"], "différente")
            self.assertTrue(any("conservée" in m for m in a["motifs"]))
            # fiche retirée localement : le référentiel identique passe en « mise à jour » (fiche seule)
            fiche_client.supprimer(self.ident, base=b)
            ap = packages.analyser(octets, base=b)
            a = next(x for x in ap["elements"] if x["type"] == "referentiel")
            self.assertEqual(a["etat"], "mise_a_jour")
            r = packages.appliquer(octets, {a["cle"]: "importer"}, ap["empreinte"], confirmer=True, base=b)
            self.assertEqual(r["resume"]["mis à jour"], 1)
            self.assertEqual(fiche_client.lire(self.ident, b)["pied"], "Pied fictif")

    def test_package_sans_fiche_et_logo_piege_refuse(self):
        nom, octets = packages.exporter({"contenu": "referentiel", "referentiel": self.ident})
        el = next(e for e in packages.lire(octets).elements if e["type"] == "referentiel")
        self.assertNotIn("fiche_client", el)                                    # rien n'est ajouté sans fiche
        fiche_client.definir_logo(self.ident, png())
        nom, octets = packages.exporter({"contenu": "referentiel", "referentiel": self.ident})
        # logo remplacé par un fichier qui n'est pas une image, manifeste recalculé : refusé avant toute écriture
        with zipfile.ZipFile(io.BytesIO(octets)) as z:
            entrees = {n: z.read(n) for n in z.namelist()}
        m = json.loads(entrees[packages.MANIFESTE])
        el = next(e for e in m["contenu"] if e["type"] == "referentiel")
        faux = b"<svg xmlns='http://www.w3.org/2000/svg'/>"
        entrees[el["fiche_client"]["logo"]] = faux
        m["entrees"][el["fiche_client"]["logo"]] = {"sha256": hashlib.sha256(faux).hexdigest(), "taille": len(faux)}
        fiche = json.loads(entrees[el["fiche_client"]["entree"]])
        fiche["logo_sha256"] = hashlib.sha256(faux).hexdigest()
        entrees[el["fiche_client"]["entree"]] = json.dumps(fiche).encode()
        m["entrees"][el["fiche_client"]["entree"]] = {"sha256": hashlib.sha256(entrees[el["fiche_client"]["entree"]]).hexdigest(),
                                                       "taille": len(entrees[el["fiche_client"]["entree"]])}
        el["fiche_client"]["empreinte"] = fiche_client.contenu_empreinte(fiche)
        m.pop("empreinte_globale")
        m["empreinte_globale"] = packages.empreinte_manifeste(m)
        entrees[packages.MANIFESTE] = json.dumps(m).encode()
        tampon = io.BytesIO()
        with zipfile.ZipFile(tampon, "w") as z:
            for n, o in entrees.items():
                z.writestr(n, o)
        with self.assertRaisesRegex(packages.PackageRefuse, "PNG et JPEG"):
            packages.lire(tampon.getvalue())


# ====================================================================== 3. matériel propre au site (SAT)
class TestMaterielSite(Base):
    def test_saisie_controlee_enregistree_videe(self):
        r = self.app.appeler("recette_action", {"action": "materiel_site", "lignes": SITE + [{}]})
        self.assertEqual([x["quantite"] for x in r["materiel_site"]], [1, 2])      # ligne vide ignorée
        self.assertEqual(len(self.fichier_ouvrage()["recette"]["materiel_site"]), 2)
        for lignes, motif in (([{"repere": "X"}], "désignation est obligatoire"),
                              ([{"designation": "A", "quantite": "deux"}], "entier"),
                              ([{"designation": "A", "quantite": 0}], "entre 1"),
                              ([{"designation": "x" * 121}], "120 caractères"),
                              ([{"designation": "a\x07"}], "contrôle"), ("pas une liste", "invalide")):
            with self.subTest(motif=motif), self.assertRaisesRegex(RegleMetier, motif):
                self.app.recette_action({"action": "materiel_site", "lignes": lignes})
        self.assertEqual(len(recette_ouvrage.materiel_site(self.s.ouvrage)), 2)   # rien n'a changé
        # édition en place : une ligne modifiée
        modif = [dict(SITE[0], observation="IP65"), SITE[1]]
        self.assertEqual(self.app.appeler("recette_action", {"action": "materiel_site", "lignes": modif})["materiel_site"][0]
                         ["observation"], "IP65")
        self.app.appeler("annuler", {})                                         # Ctrl+Z
        self.assertEqual(recette_ouvrage.materiel_site(self.s.ouvrage)[0]["observation"], "IP55")
        with self.assertRaises(RegleMetier):
            self.app.recette_action({"action": "vider_materiel_site"})            # confirmation exigée
        self.assertEqual(self.app.recette_action({"action": "vider_materiel_site", "confirmer": True})
                         ["materiel_site"], [])
        self.assertNotIn("recette", self.fichier_ouvrage())

    def test_repris_dans_le_cahier_sat_word_pdf_excel(self):
        self.app.recette_action({"action": "materiel_site", "lignes": SITE})
        d, p = self.chemin("s.docx"), self.chemin("s.pdf")
        cahier_recette.generer(d, self.s, "SAT", "docx")
        cahier_recette.generer(p, self.s, "SAT", "pdf")
        for t in (texte_docx(d), texte_pdf(p)):
            for attendu in (cahier_recette.TITRE_SITE, "Armoire de commande", "TG01", "Fictif / TG-2",
                            "matériel propre au site saisi par l'opérateur"):
                self.assertIn(attendu, t)
        x = self.chemin("s.xlsx")
        ref = er.generer(x, self.s, "SAT")
        feuilles = tableur.lire_classeur(x)
        self.assertEqual(feuilles[essais.FEUILLE_SITE][0], essais.ENTETES_SITE)
        self.assertEqual(feuilles[essais.FEUILLE_SITE][2][1:5], ["Poste de télégestion fictif", "TG01", "Fictif / TG-2", "2"])
        self.assertTrue(er.analyser_retour(feuilles, self.s.ouvrage.ident_projet)["documentaire"]["conforme"])
        self.assertEqual(essais.lire(feuilles, self.s, "SAT")["erreurs"], [])   # feuille jamais lue au report
        self.assertEqual(len(ref["essais"]), len(essais.points(self.s, "SAT")))
        # FAT : pas de matériel du site
        f = self.chemin("f.docx")
        cahier_recette.generer(f, self.s, "FAT", "docx")
        self.assertNotIn("Armoire de commande", texte_docx(f))

    def test_lecture_tolerante_d_un_fichier_modifie_a_la_main(self):
        self.s.ouvrage.recette = {"materiel_site": [{"designation": "Bon"}, {"designation": ""}, "texte",
                                                    {"designation": "Q", "quantite": -3}],
                                  "regroupement_fat": "inconnu"}
        self.assertEqual([x["designation"] for x in recette_ouvrage.materiel_site(self.s.ouvrage)], ["Bon"])
        self.assertEqual(recette_ouvrage.regroupement_fat(self.s.ouvrage), "equipement")


# ====================================================================== génération groupée
class TestGenerationGroupee(Base):
    def test_word_et_pdf_d_une_seule_edition_par_nature(self):
        avant = len(er.lister_references(self.s.ouvrage.ident_projet))
        nom, octets = self.app.exporter({"quoi": "generation_groupee", "familles": "essais"})
        refs = er.lister_references(self.s.ouvrage.ident_projet)
        self.assertEqual(len(refs) - avant, 2)                                  # une référence par nature
        with zipfile.ZipFile(io.BytesIO(octets)) as z:
            noms = [n for n in z.namelist() if n.startswith("05_Essais/")]
            journal = z.read("00_journal.csv").decode("utf-8-sig")
            pieces = {n.rsplit(".", 1)[1] + n.split("_")[-1][:3]: z.read(n) for n in noms}
        self.assertEqual(len(noms), 6)
        for nature in ("FAT", "SAT"):
            for ext in ("xlsx", "docx", "pdf"):
                self.assertIn(f"05_Essais/XTSTRV10_cahier_recette_es_materiel_{nature}.{ext}", noms)
            g = next(r["generation"] for r in refs if r["nature"] == nature)
            self.assertEqual(journal.count(f"Identifiant de génération {g}"), 3)    # les trois pièces au journal
            self.assertIn(g, texte_docx(io.BytesIO(pieces["docx" + nature])))
        for ligne in ("FAT (Word)", "FAT (PDF)", "SAT (Word)", "SAT (PDF)"):
            self.assertIn(ligne, journal)
        j = er.journal(self.s.ouvrage.ident_projet)["entrees"]
        self.assertEqual([e["action"] for e in j[-6:]], ["génération", "édition Word", "édition PDF"] * 2)
        self.assertTrue(er.journal(self.s.ouvrage.ident_projet)["chainage_intact"])

    def test_refus_motive_pour_les_trois_pieces(self):
        with patch("genvar.cahier_recette.editer_jeu", side_effect=essais.EssaiRefuse("Refus fictif.")) as edition:
            nom, octets = self.app.exporter({"quoi": "generation_groupee", "familles": "essais"})
        self.assertEqual(edition.call_count, 2)                                 # une tentative par nature
        with zipfile.ZipFile(io.BytesIO(octets)) as z:
            journal = z.read("00_journal.csv").decode("utf-8-sig")
        self.assertEqual(journal.count("non produit;;;;Refus fictif."), 6)


# ====================================================================== interface et compatibilité
class TestServeurEtInterface(unittest.TestCase):
    def test_routes(self):
        from sorep_web.serveur import ROUTES_GET, ROUTES_POST, Application
        self.assertEqual(ROUTES_GET["/api/fiche-client"], "fiche_client_web")
        self.assertEqual(ROUTES_POST["/api/fiche-client/action"], "fiche_client_action")
        self.assertEqual(ROUTES_POST["/api/recette/action"], "recette_action")
        self.assertIn("recette_action", Application.LIBELLES_ANNULATION)

    def test_interface(self):
        js = (RACINE / "sorep_web/static/app.js").read_text(encoding="utf-8")
        rc = (RACINE / "sorep_web/static/referentiels-client.js").read_text(encoding="utf-8")
        for attendu in ("Regrouper par", "carte et voie", "Matériel propre au site", "Vider le tableau",
                        "/api/recette/action", "Modifier la fiche du client"):
            self.assertIn(attendu, js)
        for attendu in ("Fiche client…", "/api/fiche-client/action", "Retirer le logo", "chargés une seule fois".capitalize()):
            self.assertIn(attendu, rc)

    def test_ouvrage_sans_reglage_identique(self):
        from genvar.modele import Ouvrage
        o = Ouvrage()
        self.assertNotIn("recette", o.vers_dict())
        o2 = Ouvrage.depuis_dict({**o.vers_dict(), "recette": {"regroupement_fat": "carte"}})
        self.assertEqual(recette_ouvrage.regroupement_fat(o2), "carte")


if __name__ == "__main__":
    unittest.main()
