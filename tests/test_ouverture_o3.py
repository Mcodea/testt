"""Lot O3 (08/12/2026) : le client compose lui-même le format de son repère (docs/AUDIT_OUVERTURE.md, § 8).

Demande : dans « Nouveau standard », choisir les segments du repère dans une LISTE COMPLÈTE (lieu, site, unité, zone,
ligne, fonction, niveau, type et numéro d'ouvrage, année, sous-ensemble, famille, code et numéro d'équipement, texte
fixe), les ordonner, régler longueurs et séparateur, avec des listes de valeurs gérées par le client ; le format est
ensuite appliqué (repères, noms, exports). Exigences vérifiées ici :
- catalogue documenté, validation en français (doublons, unicité garantie, longueur, plafond commun de 32) ;
- compatibilité ABSOLUE : charte d'exemple, chartes déjà enregistrées, ouvrages existants et leurs sorties identiques
  à l'octet (empreintes des lots O1 et O2), fichiers relus sans écriture ;
- repères et noms produits à partir de la charte composée, contrôle R-OUV-07, aucun renommage silencieux ;
- exports : la limite de la cible est signalée (jamais de troncature) ;
- interface : parcours guidé présent dans app.js (essai navigateur : tests_web/test_format_repere.py).
"""
import copy
import csv
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

RACINE = Path(__file__).resolve().parents[1]

# Charte composée d'un client fictif : site (liste) + unité (saisie) + type + numéro, puis famille (table figée),
# code du type et numéro d'équipement sur 3 chiffres ; séparateur « _ ».
COMPOSEE = {
    "ouvrage": [{"type": "site", "longueur": 3, "source": "liste"},
                {"type": "unite", "longueur": 2, "caracteres": "chiffres", "source": "saisie"},
                {"type": "type_ouvrage", "longueur": 2, "caracteres": "lettres"},
                {"type": "numero_ouvrage", "longueur": 2}],
    "equipement": [{"type": "famille_equipement", "longueur": 1,
                    "valeurs": [{"code": "P", "libelle": "Pompes", "types": "PM"},
                                {"code": "V", "libelle": "Vannes", "types": ["HV", "MV"]}]},
                   {"type": "code_equipement"}, {"type": "numero_equipement", "longueur": 3}],
    "separateur": "_",
}
IDENTIFICATION = {"lieu": "EXPL", "code_ouvrage": "RV", "numero_ouvrage": "01", "libelle": "Ouvrage fictif",
                  "automate": "", "localisation": "", "communication": "", "revision": "A"}


class AvecDossier(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"SOREP_DATA_DIR": self.tmp.name})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()


class TestCatalogue(unittest.TestCase):
    def test_liste_complete_et_documentee(self):
        from genvar import charte
        types = [s["type"] for s in charte.catalogue()]
        for attendu in ("lieu", "site", "unite", "zone", "ligne", "fonction", "niveau", "type_ouvrage",
                        "numero_ouvrage", "annee", "texte", "sous_ensemble", "famille_equipement", "code_equipement",
                        "numero_equipement", "equipement"):
            self.assertIn(attendu, types)
        self.assertNotIn("revision", types)          # une révision change : un repère doit rester stable
        for s in charte.catalogue():
            with self.subTest(s["type"]):
                self.assertTrue(s["libelle"] and s["aide"])
                mini, maxi = s["longueur"]
                self.assertTrue(1 <= mini <= maxi <= 8)
                self.assertTrue(set(s["caracteres"]) <= set(charte.CARACTERES))
                self.assertTrue(set(s["sources"]) <= set(charte.SOURCES))
                self.assertIn(s["partie"], ("ouvrage", "equipement", "les deux"))
        # Anciennes tables conservées (interface et documents), élargies sans rien retirer
        self.assertTrue({"lieu", "type_ouvrage", "numero_ouvrage", "texte"} <= set(charte.SEGMENTS_OUVRAGE))
        self.assertTrue({"sous_ensemble", "equipement", "texte"} <= set(charte.SEGMENTS_EQUIPEMENT))

    def test_aucune_valeur_client_dans_le_catalogue(self):
        texte = (RACINE / "genvar" / "charte.py").read_text(encoding="utf-8")
        for motif in ("ESB", "RESO", "SOREP", "Athis", "Morangis", "Cachan"):
            self.assertNotIn(motif, texte)


class TestValidation(unittest.TestCase):
    def refus(self, c, attendu):
        from genvar import charte
        from genvar.session import RegleMetier
        with self.assertRaises(RegleMetier) as ctx:
            charte.controler(c)
        self.assertIn(attendu, str(ctx.exception))

    def test_charte_composee_normalisee(self):
        from genvar import charte
        c = charte.controler(COMPOSEE)
        self.assertEqual(c["ouvrage"][0], {"type": "site", "longueur": 3, "caracteres": "lettres_chiffres", "source": "liste"})
        self.assertEqual(c["equipement"][0]["valeurs"][1], {"code": "V", "libelle": "Vannes", "types": ["HV", "MV"]})
        self.assertEqual(charte.exemple(c), {"ouvrage": "USI_12_RV_01", "equipement": "USI_12_RV_01_P_PM_001"})
        self.assertFalse(charte.est_ogias(c))
        bilan = " ".join(charte.bilan(c))
        self.assertIn("21 caractères pour 32 au plus", bilan)
        self.assertIn("code du type et le numéro", bilan)

    def test_refus_expliques_en_francais(self):
        eq = COMPOSEE["equipement"]
        cas = [
            ({**COMPOSEE, "ouvrage": [*COMPOSEE["ouvrage"], {"type": "site", "longueur": 2}]}, "un seul segment « Site / installation »"),
            ({**COMPOSEE, "equipement": [eq[0], eq[1]]}, "vont ensemble"),
            ({**COMPOSEE, "equipement": [eq[2], {"type": "equipement"}]}, "ne l'associez pas"),
            ({**COMPOSEE, "equipement": [{"type": "famille_equipement", "longueur": 1, "valeurs": eq[0]["valeurs"]}]},
             "code et le numéro d'équipement"),
            ({**COMPOSEE, "ouvrage": [{"type": "annee", "longueur": 3}, {"type": "numero_ouvrage", "longueur": 2}]}, "2 ou 4 chiffres"),
            ({**COMPOSEE, "ouvrage": [{"type": "unite", "longueur": 7}, {"type": "numero_ouvrage", "longueur": 2}]}, "longueur de 1 à 6"),
            ({**COMPOSEE, "ouvrage": [{"type": "fonction", "longueur": 3, "caracteres": "chiffres"},
                                      {"type": "numero_ouvrage", "longueur": 2}]}, "caractères permis"),
            ({**COMPOSEE, "ouvrage": [{"type": "niveau", "longueur": 2, "source": "autre"},
                                      {"type": "numero_ouvrage", "longueur": 2}]}, "saisie libre"),
            ({**COMPOSEE, "equipement": [{"type": "famille_equipement", "longueur": 1, "valeurs": []}, *eq[1:]]}, "au moins une famille"),
            ({**COMPOSEE, "equipement": [{"type": "famille_equipement", "longueur": 1, "valeurs": [
                {"code": "P", "types": "PM"}, {"code": "Q", "types": "PM"}]}, *eq[1:]]}, "rangé dans deux familles"),
            ({**COMPOSEE, "equipement": [{"type": "famille_equipement", "longueur": 1, "valeurs": [{"code": "PP", "types": "PM"}]},
                                         *eq[1:]]}, "1 lettres attendu"),
            ({**COMPOSEE, "ouvrage": [*({"type": "texte", "valeur": "ABCDEFGH"} for _ in range(2)), *COMPOSEE["ouvrage"]]},
             "32 caractères au plus"),
            ({**COMPOSEE, "longueur_max_repere": 33}, "de 8 à 32"),
        ]
        for c, attendu in cas:
            with self.subTest(attendu):
                self.refus(c, attendu)

    def test_avertissement_separateur_hors_noms(self):
        from genvar import charte
        c = charte.controler({**COMPOSEE, "separateur": "-"})
        self.assertIn("R-NOM-02", " ".join(charte.bilan(c)))
        self.assertNotIn("R-NOM-02", " ".join(charte.bilan(charte.controler(COMPOSEE))))


class TestCompatibilite(AvecDossier):
    def test_charte_d_exemple_et_chartes_enregistrees_identiques(self):
        from genvar import charte
        self.assertEqual(charte.controler(charte.CHARTE_OGIAS), charte.CHARTE_OGIAS)
        # Charte client enregistrée avant le lot O3 (forme du 19/11) : relue et normalisée à l'identique.
        ancienne = {"ouvrage": [{"type": "texte", "valeur": "EAU"}, {"type": "lieu", "longueur": 4, "caracteres": "lettres"},
                                {"type": "type_ouvrage", "longueur": 3, "caracteres": "lettres"},
                                {"type": "numero_ouvrage", "longueur": 3}],
                    "equipement": [{"type": "sous_ensemble", "longueur": 2, "caracteres": "lettres_chiffres"},
                                   {"type": "equipement"}], "separateur": "_", "longueur_max_repere": 24}
        self.assertEqual(charte.controler(ancienne), ancienne)
        self.assertEqual(charte.exemple(ancienne)["equipement"], "EAU_XTST_RVR_001_00_PM01")
        self.assertEqual(charte.segments_saisis(ancienne), [])
        self.assertEqual(charte.segments_saisis(None), [])

    def test_empreintes_des_lots_o1_et_o2_inchangees(self):
        from tests.test_ouverture_o1 import EMPREINTES_AVANT_O1, empreintes
        from tests.test_ouverture_o2 import EMPREINTES_AVANT_O2, empreintes_exports
        self.assertEqual(empreintes(self.tmp.name), EMPREINTES_AVANT_O1)
        self.assertEqual(empreintes_exports(self.tmp.name), EMPREINTES_AVANT_O2)

    def test_fichier_d_ouvrage_sans_segment_ecrit_comme_avant(self):
        from genvar.modele import Ouvrage
        from tests.test_ouverture_o1 import EXEMPLE
        contenu = json.loads(Path(EXEMPLE).read_text(encoding="utf-8"))["ouvrage"]
        o = Ouvrage.depuis_dict(contenu)
        self.assertNotIn("segments", o.vers_dict())                   # aucune clé nouvelle pour un ouvrage existant
        o.segments = {"site": "USN"}
        self.assertEqual(Ouvrage.depuis_dict(o.vers_dict()).segments, {"site": "USN"})

    def test_fichiers_existants_relus_sans_ecriture(self):
        from genvar import standards
        from sorep_web import referentiel_ouvrage as ref
        standards.lire()                                              # crée le fichier des standards (exemple)
        avant = Path(standards.chemin()).read_bytes()
        ref.ecrire({k: v for k, v in ref.DEFAUT.items()})             # fichier des listes sans valeurs de segments
        listes = Path(ref.chemin()).read_bytes()
        for _ in range(2):
            standards.lire(), standards.bibliotheque(), ref.lire(), ref.valeurs_segment("site")
        self.assertEqual(Path(standards.chemin()).read_bytes(), avant)
        self.assertEqual(Path(ref.chemin()).read_bytes(), listes)
        self.assertEqual(ref.valeurs_segment("site"), [])
        self.assertEqual(ref.valeurs_segment("lieu"), ref.lire()["lieux"])


class TestListesDeValeurs(AvecDossier):
    def test_listes_par_segment_import_tout_ou_rien(self):
        from genvar.session import RegleMetier
        from sorep_web import referentiel_ouvrage as ref
        _, ajoutees, ignorees = ref.importer("segment:site", "USN;Usine nord\nUSS\tUsine sud\nusn;doublon")
        self.assertEqual((ajoutees, ignorees), (2, 1))
        self.assertEqual([x["code"] for x in ref.valeurs_segment("site")], ["USN", "USS"])
        avant = Path(ref.chemin()).read_bytes()
        with self.assertRaisesRegex(RegleMetier, "Ligne 2.*Rien n'a été importé"):
            ref.importer("segment:zone", "Z1;Zone 1\nZ 2;mauvais")
        self.assertEqual(Path(ref.chemin()).read_bytes(), avant)
        ref.modifier("ajouter", "segment:famille_equipement", "P", "Pompes", types="pm, su")
        self.assertEqual(ref.valeurs_segment("famille_equipement"), [{"code": "P", "libelle": "Pompes", "types": ["PM", "SU"]}])
        with self.assertRaises(RegleMetier):
            ref.modifier("ajouter", "segment:inconnu", "X", "X")
        with self.assertRaises(RegleMetier):
            ref.importer("protocoles", "X;Y")
        self.assertEqual(ref.lire()["lieux"], [ref.LIEU_EXEMPLE])      # lieux inchangés


class TestReperesEtNomsProduits(AvecDossier):
    def creer(self):
        from sorep_web.serveur import Application
        app = Application()
        r = app.standards_action({"action": "brique", "famille": "charte", "nom": "Format usine", "contenu": COMPOSEE})
        self.assertIn("exports", " ".join(r["alertes"]))
        r = app.standards_action({"action": "creer", "nom": "Client usine", "description": "",
                                  "choix": {"charte": r["brique"], "adressage": "adressage-defaut",
                                            "outils": "outils-topkapi", "nommage": "nommage-exemple"}})
        self.ident = r["ident"]
        motifs = next(s["motifs"] for s in r["standards"] if s["ident"] == self.ident)
        self.assertEqual([x["type"] for x in motifs["segments"]], ["site", "unite"])
        app.listes_ouvrage_importer({"groupe": "segment:site", "texte": "USN;Usine nord"})
        app.nouveau({"mode": "Neuf"})
        return app

    def test_fiche_controlee_puis_reperes_et_noms(self):
        self.ouvrage_equipe()

    def ouvrage_equipe(self):
        from genvar.session import RegleMetier
        app = self.creer()
        for segments, attendu in (({}, "renseignez aussi"), ({"site": "ZZZ", "unite": "10"}, "absent de sa liste"),
                                  ({"site": "USN", "unite": "1"}, "2 chiffres")):
            with self.subTest(attendu), self.assertRaisesRegex(RegleMetier, attendu):
                app.fiche_ouvrage({"action": "creer", "standard": self.ident,
                                   "identification": {**IDENTIFICATION, "segments": segments}})
        app.fiche_ouvrage({"action": "creer", "standard": self.ident,
                           "identification": {**IDENTIFICATION, "segments": {"site": "USN", "unite": "10"}}})
        etat = app.ouvrage({})
        self.assertEqual((etat["prefixe"], etat["identification"]["segments"]), ("USN_10_RV_01", {"site": "USN", "unite": "10"}))
        self.assertEqual(Path(app.s.chemin).name, "USN_10_RV_01.ouvrage.json")
        for t in ("PM", "HV", "PT"):
            app.ajouter_equipement({"se": "00", "type": t, "numero": "1", "libelle": t})
        o = app.s.ouvrage
        self.assertEqual([o.repere(e) for e in o.equipements], ["USN_10_RV_01_P_PM_001", "USN_10_RV_01_V_HV_001",
                                                                "USN_10_RV_01_PT_001"])
        r07 = [a.message for a in app.s.anomalies() if a.code == "R-OUV-07"]
        self.assertEqual(len(r07), 1)
        self.assertIn("Type PT absent de la table des familles", r07[0])
        app.s.decider_propositions(o.equipements[0].ident, "retenir")
        noms = [v.nom for v in app.s.variables() if v.ident_eq == o.equipements[0].ident]
        self.assertTrue(noms and all("_USN_10_RV_01_P_PM_001_" in n for n in noms), noms[:3])
        self.assertEqual(json.loads(Path(app.s.chemin).read_text(encoding="utf-8"))["ouvrage"]["segments"],
                         {"site": "USN", "unite": "10"})
        return app

    def test_aucun_renommage_silencieux(self):
        from genvar.session import RegleMetier
        from sorep_web import referentiel_ouvrage as ref
        app = self.ouvrage_equipe()
        chemin, avant = app.s.chemin, [app.s.ouvrage.repere(e) for e in app.s.ouvrage.equipements]
        # La valeur retirée de la liste reste dans l'ouvrage : repères inchangés à la réouverture
        ref.modifier("supprimer", "segment:site", ancien="USN")
        app.fermer({})
        app.ouvrir({"chemin": chemin})
        self.assertEqual([app.s.ouvrage.repere(e) for e in app.s.ouvrage.equipements], avant)
        # Changer un segment d'un ouvrage équipé demande une confirmation (comme le lieu)
        with self.assertRaisesRegex(RegleMetier, "confirmation requise"):
            app.fiche_ouvrage({"action": "modifier", "identification": {**IDENTIFICATION, "segments": {"site": "USN", "unite": "20"}}})
        # Un ouvrage équipé ne change jamais de charte : le standard d'exemple est refusé
        with self.assertRaisesRegex(RegleMetier, "autre charte"):
            app.appliquer_standard({"ident": "standard-initial", "confirme": True})
        self.assertEqual([app.s.ouvrage.repere(e) for e in app.s.ouvrage.equipements], avant)

    def test_import_d_inventaire_relu_selon_la_charte_composee(self):
        from genvar.inbound import InputKind, RowAction, preview_import
        app = self.ouvrage_equipe()
        fichier = os.path.join(self.tmp.name, "inventaire.csv")
        with open(fichier, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, delimiter=";")
            w.writerow(["Repère", "Désignation", "Type", "Modèle"])
            w.writerows([["USN_10_RV_01_V_MV_002", "Vanne fictive", "MV", ""],
                         ["USN_10_RV_01_P_MV_003", "Mauvaise famille", "MV", ""],
                         ["USN_20_RV_01_P_PM_002", "Autre ouvrage", "PM", ""]])
        apercu = preview_import(fichier, InputKind.INVENTORY, app.s)
        self.assertEqual([r.action for r in apercu.rows], [RowAction.CREATE, RowAction.REJECT, RowAction.REJECT])

    def test_export_signale_la_limite_de_la_cible(self):
        """Repère long (28 caractères) : les noms dépassent les 32 caractères de Control Expert ; l'export XSY est
        refusé avec la liste des noms, jamais tronqué."""
        from genvar.session import RegleMetier
        from sorep_web.serveur import Application
        app = Application()
        c = copy.deepcopy(COMPOSEE)
        c["ouvrage"][0] = {"type": "site", "longueur": 6, "source": "saisie"}
        r = app.standards_action({"action": "brique", "famille": "charte", "nom": "Format long", "contenu": c})
        r = app.standards_action({"action": "creer", "nom": "Client long", "choix": {
            "charte": r["brique"], "adressage": "adressage-defaut", "outils": "outils-topkapi"}})
        app.nouveau({"mode": "Neuf"})
        app.fiche_ouvrage({"action": "creer", "standard": r["ident"],
                           "identification": {**IDENTIFICATION, "segments": {"site": "USINE1", "unite": "10"}}})
        ident = app.ajouter_equipement({"se": "00", "type": "PM", "numero": "1"})["ident"]
        app.s.decider_propositions(ident, "retenir")
        self.assertEqual(app.s.ouvrage.repere(app.s.ouvrage.equipements[0]), "USINE1_10_RV_01_P_PM_001")
        with self.assertRaisesRegex(RegleMetier, "Control Expert") as ctx:
            app.s.exporter_xsy(os.path.join(self.tmp.name, "essai.xsy"))
        self.assertIn("Aucun nom n'est tronqué", str(ctx.exception))


class TestInterface(AvecDossier):
    def test_parcours_guide_present(self):
        js = (RACINE / "sorep_web" / "static" / "app.js").read_text(encoding="utf-8")
        for attendu in ("function modaleFormatRepere", '"#std-composer"', "/api/listes-ouvrage/importer",
                        "/api/standards/charte-apercu", "charte-longueur-max", "Composer le format du repère"):
            self.assertIn(attendu, js)

    def test_meta_et_apercu_du_serveur(self):
        from sorep_web.serveur import Application
        app = Application()
        meta = app.standards_web({})["charte_meta"]
        self.assertEqual({s["type"] for s in meta["catalogue"]}, set(__import__("genvar.charte").charte.CATALOGUE))
        r = app.apercu_charte({"charte": COMPOSEE})
        self.assertEqual(r["exemple"]["equipement"], "USI_12_RV_01_P_PM_001")
        self.assertTrue(r["bilan"])
        self.assertIn("vont ensemble", app.apercu_charte({"charte": {**COMPOSEE, "equipement": COMPOSEE["equipement"][:2]}})["erreur"])
        self.assertIn("site", app.listes_ouvrage({})["segments_listes"])


if __name__ == "__main__":
    unittest.main()
