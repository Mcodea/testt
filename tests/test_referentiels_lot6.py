"""Lot 6 du référentiel par client : préparation FAT (décision du 06/12/2026, § 8.9) et solde de la revue du moteur.

Préparation FAT (genvar/essais_reference.py) : document de référence figé à chaque édition d'un cahier, identifiants
d'essai stables et jamais réattribués, comparaison d'un cahier rendu à SA référence initiale (jamais au projet
courant), rapport de conformité DOCUMENTAIRE (jamais présentée comme une preuve de conformité fonctionnelle), aucune
écriture dans les résultats de l'ouvrage. Solde de la revue : aucune troncature silencieuse côté exports (nom de
feuille Excel, réglages des formats appris), encodage choisi dans l'interface. Ouvrages fictifs (XTST)."""
import base64
import json
import os
import tempfile
import unittest
import zipfile

from genvar import essais, essais_reference as er, tableur
from genvar.export_xlsx import ecrire_xlsx
from genvar.modele import Equipement
from tests.test_coherence import nouvelle


def ouvrage():
    s = nouvelle()
    for t, n in (("HV", "01"), ("PM", "01")):
        e = s.ajouter_equipement(Equipement("00", t, n, "Fictif"))
        s.decider_propositions(e.ident, "retenir")
    return s


def lignes_cahier(chemin):
    return {nom: [list(map(str, x)) for x in lignes] for nom, lignes in tableur.lire_classeur(chemin).items()}


def reecrire(chemin, feuilles):
    ecrire_xlsx(chemin, [(nom, l[0], l[1:], [20] * len(l[0])) for nom, l in feuilles.items()])


class Base(unittest.TestCase):
    def setUp(self):
        self.ancien = os.environ.get("SOREP_DATA_DIR")
        self._d = tempfile.TemporaryDirectory(prefix="ogias-lot6-")
        self.base = self._d.name
        os.environ["SOREP_DATA_DIR"] = self.base
        self.f = os.path.join(self.base, "cahier_FAT.xlsx")

    def tearDown(self):
        self._d.cleanup()
        if self.ancien is None:
            os.environ.pop("SOREP_DATA_DIR", None)
        else:
            os.environ["SOREP_DATA_DIR"] = self.ancien

    def dossier_refs(self, s):
        return os.path.join(self.base, "Essais", s.ouvrage.ident_projet, "references")


class TestDocumentReference(Base):
    def test_generation_fige_un_document_de_reference_complet(self):
        s = ouvrage()
        ref = er.generer(self.f, s, "FAT", auteur="Testeur")
        self.assertRegex(ref["ident"], r"^[0-9a-f]{32}$")
        self.assertEqual((ref["format"], ref["nature"], ref["auteur"]), (er.FORMAT, "FAT", "Testeur"))
        self.assertTrue(ref["cree_le"])
        self.assertEqual(ref["referentiel"]["ident"], "atelier")
        self.assertFalse(ref["referentiel"]["identifiee"])            # révision non identifiable : signalée, pas devinée
        self.assertEqual(ref["ouvrage"]["ident_projet"], s.ouvrage.ident_projet)
        self.assertRegex(ref["ouvrage"]["empreinte_contenu"], r"^[0-9a-f]{64}$")
        self.assertEqual(len(ref["essais"]), len(essais.points(s, "FAT")))
        self.assertEqual(ref["empreinte"], er.empreinte_reference(ref))
        dossier = os.path.join(self.dossier_refs(s), ref["ident"])
        with open(os.path.join(dossier, "cahier.xlsx"), "rb") as fc, open(self.f, "rb") as fe:
            self.assertEqual(fc.read(), fe.read())                    # classeur conservé à l'octet
        with open(os.path.join(dossier, "reference.json"), encoding="utf-8") as fr:
            self.assertEqual(json.load(fr), ref)
        # le classeur porte l'identifiant de génération et l'identifiant de chaque essai
        feuilles = lignes_cahier(self.f)
        self.assertEqual(er.lire_generation(feuilles), ref["ident"])
        ids = {ligne[-1] for nom, l in feuilles.items() if nom != "Sommaire" for ligne in l[1:]}
        self.assertEqual(ids, {e["id"] for e in ref["essais"]})
        self.assertTrue(any("ne prouve pas" in " ".join(x) for x in feuilles["Sommaire"]))

    def test_reference_identifie_la_revision_du_referentiel(self):
        s = ouvrage()
        s.ouvrage.referentiel = {"ident": "atelier", "nom": "Atelier (par défaut)", "revision": 3, "empreinte": "ab" * 32}
        ref = er.generer(self.f, s, "FAT")
        self.assertEqual((ref["referentiel"]["revision"], ref["referentiel"]["identifiee"]), (3, True))
        self.assertTrue(any("R0003" in " ".join(x) for x in lignes_cahier(self.f)["Sommaire"]))

    def test_version_enregistree_et_empreinte_du_fichier(self):
        s = ouvrage()
        chemin = os.path.join(self.base, "XTSTRV01.ouvrage.json")
        s.enregistrer(chemin)
        ref = er.generer(self.f, s, "FAT")
        from genvar.packages import empreinte_ouvrage
        with open(chemin, encoding="utf-8") as f:
            attendu = empreinte_ouvrage(json.load(f)["ouvrage"])
        self.assertTrue(ref["ouvrage"]["enregistree"])
        self.assertEqual(ref["ouvrage"]["empreinte_contenu"], attendu)     # même empreinte que les packages
        s.modifie = True
        self.assertFalse(er.generer(self.f, s, "FAT")["ouvrage"]["enregistree"])

    def test_une_reference_n_est_jamais_reecrite(self):
        s = ouvrage()
        r1 = er.generer(self.f, s, "FAT")
        fichier = os.path.join(self.dossier_refs(s), r1["ident"], "reference.json")
        with open(fichier, "rb") as f:
            avant = f.read()
        r2 = er.generer(self.f, s, "FAT")
        self.assertNotEqual(r1["ident"], r2["ident"])
        with open(fichier, "rb") as f:
            self.assertEqual(f.read(), avant)
        self.assertEqual({x["generation"] for x in er.lister_references(s.ouvrage.ident_projet)}, {r1["ident"], r2["ident"]})
        j = er.journal(s.ouvrage.ident_projet)
        self.assertEqual([e["action"] for e in j["entrees"]], ["génération", "génération"])
        self.assertTrue(j["chainage_intact"])

    def test_generation_sans_effet_sur_l_ouvrage(self):
        s = ouvrage()
        avant = json.dumps(s.ouvrage.vers_dict(), sort_keys=True)
        er.generer(self.f, s, "FAT")
        self.assertEqual(json.dumps(s.ouvrage.vers_dict(), sort_keys=True), avant)

    def test_cahier_sans_reference_inchange(self):
        """Rétro-compatibilité : sans document de référence, le classeur est celui d'avant le lot 6."""
        s = ouvrage()
        essais.exporter(self.f, s, "FAT")
        feuilles = lignes_cahier(self.f)
        self.assertEqual(er.lire_generation(feuilles), "")
        for nom, l in feuilles.items():
            if nom != "Sommaire":
                self.assertEqual(l[0][-1], essais.CLE_COLONNE)
        # Lot O9 (adapté, justification dans docs/AUDIT_OUVERTURE.md § 14) : le chemin d'écran cité suit le nouveau nom
        # « Cahier de recette entrées-sorties et matériel automatismes » ; les colonnes et la clé restent identiques.
        self.assertIn(["", "Ne pas modifier la colonne « Clé OGIAS ». Reporter ensuite le cahier : Recette et livrables > "
                           "Cahier de recette entrées-sorties et matériel automatismes."],
                      feuilles["Sommaire"])

    def test_refus(self):
        s = ouvrage()
        with self.assertRaises(essais.EssaiRefuse):
            er.generer(self.f, s, "XYZ")
        s.ouvrage.ident_projet = "../evasion"
        with self.assertRaises(essais.EssaiRefuse):
            er.generer(self.f, s, "FAT")


class TestIdentifiantsStables(Base):
    def test_independants_de_l_ordre_et_des_libelles(self):
        s = ouvrage()
        ids1 = {e["cle"]: e["id"] for e in er.generer(self.f, s, "FAT")["essais"]}
        for e in s.ouvrage.equipements:
            e.libelle = "Autre libellé"
            e.numero = "07"                                   # repère et noms changent
        s.ouvrage.equipements.reverse()                       # ordre changé
        ids2 = {e["cle"]: e["id"] for e in er.generer(self.f, s, "FAT")["essais"]}
        self.assertEqual(ids1, ids2)
        eq, cle = next(iter(ids1)).split("|")
        point = next(p for p in essais.points(s, "FAT") if p["cle"] == f"{eq}|{cle}")["nature"]
        self.assertEqual(ids1[f"{eq}|{cle}"], f"FAT-{eq}-{cle}-{point}")

    def test_jamais_reattribues(self):
        s = ouvrage()
        ref = er.generer(self.f, s, "FAT")
        hv = next(e for e in s.ouvrage.equipements if e.type == "HV")
        anciens = {e["id"] for e in ref["essais"] if e["eq"] == hv.ident}
        s.supprimer_equipement(hv.ident) if hasattr(s, "supprimer_equipement") else s.ouvrage.equipements.remove(hv)
        er.generer(self.f, s, "FAT")
        registre = er.registre_identifiants(s.ouvrage.ident_projet)
        self.assertTrue(anciens <= set(registre))             # retirés de l'ouvrage, gardés au registre
        # Un autre équipement qui reprendrait le même identifiant interne (autre type) n'hérite pas des identifiants
        nouveau = Equipement("00", "PM", "05", "Fictif")
        nouveau.ident = hv.ident
        s.ouvrage.equipements.append(nouveau)
        s.decider_propositions(nouveau.ident, "retenir")
        ref3 = er.generer(self.f, s, "FAT")
        ids3 = {e["id"] for e in ref3["essais"] if e["eq"] == hv.ident}
        self.assertTrue(ids3)
        self.assertFalse(ids3 & anciens)
        registre = er.registre_identifiants(s.ouvrage.ident_projet)
        for i in anciens:
            self.assertEqual(registre[i]["definition"][4], "HV")   # définition d'origine conservée

    def test_attribuer_suffixe_si_pris(self):
        registre = {"FAT-e1-TS_A-ET": {"definition": ["FAT", "e1", "TS_A", "ET", "HV"]}}
        p = {"cle": "e1|TS_A", "eq": "e1", "nature": "ET", "repere": "R", "nom": "N"}
        self.assertEqual(er.attribuer(registre, "FAT", [p], {"e1": "HV"}, "g", "d"), {"e1|TS_A": "FAT-e1-TS_A-ET"})
        self.assertEqual(er.attribuer(registre, "FAT", [p], {"e1": "PM"}, "g", "d"), {"e1|TS_A": "FAT-e1-TS_A-ET~2"})
        self.assertEqual(len(registre), 2)


class TestComparaison(Base):
    def setUp(self):
        super().setUp()
        self.s = ouvrage()
        e = self.s.ajouter_equipement(Equipement("00", "PM", "02", "Fictif"))
        self.s.decider_propositions(e.ident, "retenir")
        self.ref = er.generer(self.f, self.s, "FAT")
        self.ip = self.s.ouvrage.ident_projet

    def test_cahier_rendu_identique_conforme_documentaire_seulement(self):
        rap = er.analyser_retour(tableur.lire_classeur(self.f), self.ip)
        self.assertTrue(rap["documentaire"]["conforme"])
        self.assertEqual(rap["suivi"]["non renseigné"], len(self.ref["essais"]))
        self.assertFalse(rap["suivi"]["termine"])
        self.assertIn("pas une preuve de conformité fonctionnelle", rap["avertissement"])

    def test_compare_a_la_reference_initiale_jamais_au_projet_courant(self):
        feuilles = tableur.lire_classeur(self.f)
        # le projet évolue après l'édition : équipement ajouté, désignation saisie, nouvelle édition
        e = self.s.ajouter_equipement(Equipement("00", "HV", "02", "Fictif"))
        self.s.decider_propositions(e.ident, "retenir")
        er.generer(os.path.join(self.base, "autre.xlsx"), self.s, "FAT")
        rap = er.analyser_retour(feuilles, self.ip)
        self.assertEqual(rap["generation"], self.ref["ident"])
        self.assertTrue(rap["documentaire"]["conforme"])
        self.assertEqual(rap["suivi"]["total"], len(self.ref["essais"]))

    def test_modifie_supprime_manquant_ajoute_doublon_resultats_reserves(self):
        f = lignes_cahier(self.f)
        noms = [n for n in f if n != "Sommaire"]
        self.assertEqual(len(noms), 3)
        a, b, c = sorted(noms, key=lambda n: -len(f[n]))[0], noms[0], sorted(noms, key=lambda n: -len(f[n]))[1]
        if b in (a, c):
            b = next(n for n in noms if n not in (a, c))
        lignes = f[a]
        self.assertGreaterEqual(len(lignes), 4)
        lignes[1][2] = "Désignation retouchée"; lignes[1][8] = "OK"
        lignes[2][8], lignes[2][9], lignes[2][11] = "NOK", "Inversion", "JD"
        lignes[3][8] = "peut-être"
        supprime = f[c].pop(1)
        lignes.append(list(lignes[1]))                                # doublon
        lignes.append(["99", "ET_AJOUT", "Ajout", "ET", "", "", "", "", "Conforme", "", "", "", "", ""])
        manquants = len(f.pop(b)) - 1
        reecrire(self.f, f)
        rap = er.analyser_retour(tableur.lire_classeur(self.f), self.ip)
        d, sv = rap["documentaire"], rap["suivi"]
        self.assertFalse(d["conforme"])
        self.assertEqual((d["modifié"], d["manquant"], d["ajoutés"], d["doublons"]),
                         (1, manquants, 1, 1))
        self.assertEqual(d["supprimé"], 1 if supprime else 0)
        self.assertEqual((sv["Conforme"], sv["Non conforme"], sv["illisible"]), (1, 1, 1))
        self.assertEqual([(r["remarque"], r["visa"]) for r in rap["reserves"]], [("Inversion", "JD")])
        mod = next(x for x in rap["essais"] if x["etat"] == "modifié")
        self.assertEqual(mod["modifications"][0]["champ"], "Désignation")
        self.assertTrue(any("peut-être" in x for x in rap["erreurs"]))

    def test_retour_archive_sans_ecraser_ni_toucher_l_ouvrage(self):
        avant = json.dumps(self.s.ouvrage.essais, sort_keys=True)
        with open(self.f, "rb") as fh:
            octets = fh.read()
        rap = er.analyser_retour(tableur.lire_classeur(self.f), self.ip)
        n1 = er.enregistrer_retour(rap, octets, "rendu.xlsx", self.ip)
        n2 = er.enregistrer_retour(rap, octets, "rendu.xlsx", self.ip)
        self.assertEqual((n1, n2), (1, 2))
        self.assertEqual(json.dumps(self.s.ouvrage.essais, sort_keys=True), avant)   # aucun résultat écrit
        self.assertEqual(er.charger_retour(self.ip, self.ref["ident"], 1)["sha256_fichier_rendu"], er._sha(octets))
        self.assertEqual(er.lister_references(self.ip)[0]["retours"], 2)
        sortie = os.path.join(self.base, "rapport.xlsx")
        er.exporter_rapport(sortie, er.charger_retour(self.ip, self.ref["ident"], 2))
        synthese = tableur.lire_classeur(sortie)["Synthèse"]
        self.assertIn("pas une preuve de conformité fonctionnelle", " ".join(map(str, synthese[1])))

    def test_refus_reference_absente_alteree_ou_cahier_ancien(self):
        essais.exporter(self.f, self.s, "FAT")                         # cahier sans identifiant (avant le lot 6)
        with self.assertRaises(essais.EssaiRefuse):
            er.analyser_retour(tableur.lire_classeur(self.f), self.ip)
        self.assertEqual(essais.lire(tableur.lire_classeur(self.f), self.s, "FAT")["erreurs"], [])   # report intact
        with self.assertRaises(essais.EssaiRefuse):
            er.charger_reference(self.ip, "0" * 32)
        with self.assertRaises(essais.EssaiRefuse):
            er.charger_reference("ffffffff", self.ref["ident"])        # autre ouvrage
        fichier = os.path.join(self.dossier_refs(self.s), self.ref["ident"], "reference.json")
        with open(fichier, encoding="utf-8") as fh:
            d = json.load(fh)
        d["essais"][0]["adresse"] = "%I9.9.9"
        with open(fichier, "w", encoding="utf-8") as fh:
            json.dump(d, fh)
        with self.assertRaises(essais.EssaiRefuse) as ctx:
            er.charger_reference(self.ip, self.ref["ident"])
        self.assertIn("altéré", str(ctx.exception))


class TestServeur(Base):
    def setUp(self):
        super().setUp()
        from sorep_web.serveur import Application
        app = self.app = Application()
        app.nouveau({"mode": "Neuf"})
        app.listes_ouvrage_action({"action": "ajouter", "groupe": "lieux", "code": "XTST", "libelle": "Lieu fictif"})
        app.fiche_ouvrage({"action": "creer", "identification": {
            "lieu": "XTST", "code_ouvrage": "RV", "numero_ouvrage": "34", "libelle": "Essai FAT",
            "automate": "Sch - M580", "revision": "A"}})
        for t, n in (("HV", "01"), ("PM", "01")):
            i = app.ajouter_equipement({"type": t, "numero": n, "se": "00"})["ident"]
            app.decider_proposition({"ident_eq": i, "decision": "retenir"})

    def test_edition_reimport_et_rapport(self):
        from genvar.essais_reference import lire_generation
        nom, octets = self.app.exporter({"quoi": "essais_fat"})
        self.assertFalse(self.app.s.modifie)                           # édité depuis une version enregistrée
        chemin = os.path.join(self.base, nom)
        with open(chemin, "wb") as fh:
            fh.write(octets)
        f = lignes_cahier(chemin)
        generation = lire_generation(f)
        refs = self.app.essais_web({})["FAT"]["references"]
        self.assertEqual(refs[0]["generation"], generation)
        self.assertTrue(refs[0]["ouvrage"]["enregistree"])
        feuille = next(n for n in f if n != "Sommaire")
        f[feuille][1][8] = "Conforme"
        reecrire(chemin, f)
        with open(chemin, "rb") as fh:
            contenu = base64.b64encode(fh.read()).decode()
        ap = self.app.essais_reporter({"nature": "FAT", "nom": "rendu.xlsx", "contenu": contenu})
        self.assertTrue(ap["reference"]["disponible"])
        self.assertTrue(ap["reference"]["documentaire"]["conforme"])
        self.assertIn("preuve", ap["reference"]["avertissement"])
        r = self.app.essais_reporter({"nature": "FAT", "nom": "rendu.xlsx", "contenu": contenu, "confirme": True})
        self.assertEqual((r["reportes"], r["reference"]["retour"]), (1, 1))
        nom_r, corps = self.app.exporter({"quoi": "rapport_essais", "generation": generation, "retour": "1"})
        self.assertTrue(nom_r.endswith(".xlsx"))
        self.assertTrue(zipfile.is_zipfile(__import__("io").BytesIO(corps)))
        from sorep_web.serveur import RegleMetier
        for q in ({"generation": "../x", "retour": "1"}, {"generation": generation, "retour": "abc"},
                  {"generation": generation, "retour": "9"}):
            with self.assertRaises(RegleMetier):
                self.app.exporter({"quoi": "rapport_essais", **q})

    def test_cahier_ancien_reporte_avec_motif(self):
        essais.exporter(self.f, self.app.s, "FAT")
        with open(self.f, "rb") as fh:
            contenu = base64.b64encode(fh.read()).decode()
        ap = self.app.essais_reporter({"nature": "FAT", "nom": "ancien.xlsx", "contenu": contenu})
        self.assertFalse(ap["reference"]["disponible"])
        self.assertIn("identifiant de génération", ap["reference"]["motif"])


class TestSoldeRevue(Base):
    def test_nom_de_feuille_trop_long_refuse_jamais_coupe(self):
        with self.assertRaises(ValueError):
            ecrire_xlsx(self.f, [("X" * 32, ["A"], [["1"]], [10])])
        ecrire_xlsx(self.f, [("X" * 31, ["A"], [["1"]], [10])])
        self.assertEqual(list(tableur.lire_classeur(self.f)), ["X" * 31])

    def test_feuilles_du_cahier_raccourcies_annoncees(self):
        noms = essais.noms_feuilles(["A" * 40, "A" * 35, "COURT"])
        self.assertEqual(noms["COURT"], "COURT")
        self.assertEqual(noms["A" * 40], "A" * 31)
        self.assertEqual(noms["A" * 35], "A" * 28 + "~2")
        self.assertTrue(all(len(n) <= 31 for n in noms.values()))

    def test_reglages_de_format_appris_trop_longs_refuses(self):
        from genvar import formats_appris as fa
        from tests.test_formats_appris import EXEMPLE_RACK
        a = fa.analyser(EXEMPLE_RACK)
        for reglages in ({"adresse": {"gabarits": {**a["adresse"]["gabarits"], "ET": "%I{RACK}." + "x" * 60}}},
                         {"types": {**a["types"], "ET": "T" * 41}}, {"sens": {**a["sens"], "ST": "S" * 41}}):
            with self.subTest(reglages=list(reglages)), self.assertRaises(fa.FormatRefuse) as ctx:
                fa.definir(a, reglages)
            self.assertIn("au plus", str(ctx.exception))
        self.assertEqual(fa.definir(a, {})["nature"], "es_physiques")   # réglages proposés : acceptés

    def test_encodage_choisi_dans_l_interface(self):
        from genvar import formats_appris as fa
        from tests.test_formats_appris import EXEMPLE_RACK
        d = fa.definir(fa.analyser(EXEMPLE_RACK), {"encodage": "utf-8-sig"})
        self.assertEqual((d["encodage"], d["encodage_suppose"]), ("utf-8-sig", False))
        with open(os.path.join(os.path.dirname(__file__), "..", "sorep_web", "static", "app.js"), encoding="utf-8") as fh:
            js = fh.read()
        self.assertIn('id="fa-encodage"', js)
        self.assertIn("encodage: zone.querySelector(\"#fa-encodage\")", js)

    def test_libelle_trop_long_alerte_avec_la_limite_reelle(self):
        from genvar.outils import libelle_max
        s = ouvrage()
        limite = libelle_max(s.ouvrage)
        eq = s.ouvrage.equipements[0]
        v = next(v for v in s.variables() if v.ident_eq == eq.ident)
        eq.libelles[v.cle] = "L" * (limite + 5)
        a = [x for x in s.anomalies() if x.code == "R-VAR-10"]
        self.assertTrue(a)
        self.assertIn(f"({limite} au plus)", a[0].message)
        self.assertIn("non tronqué", a[0].message)
        self.assertEqual(next(x for x in s.variables() if x.cle == v.cle and x.ident_eq == eq.ident).libelle_topkapi,
                         "L" * (limite + 5))

    def test_decalage_negatif_signale_en_projet_neuf(self):
        s = ouvrage()
        props, _ = s.plan()
        s.appliquer(props)
        s.declarer_protocole(True, -65535)
        self.assertEqual(s.ouvrage.mode, "Neuf")
        self.assertTrue(any(a.code == "R-TEL-02" for a in s.anomalies()))


if __name__ == "__main__":
    unittest.main()
