"""Lot O7 (09/12/2026) : composeur du format du repère sur un seul écran (docs/AUDIT_OUVERTURE.md § 12).

Le serveur reste la seule source de vérité : modèles prêts à l'emploi, segments neufs réglés par défaut, grand aperçu
segment par segment (même pour un format incomplet), complétion proposée en un clic, nom de variable obtenu. Rien ne
change dans la validation (`charte.controler`), les repères, les noms, les fichiers : empreintes O1/O2 inchangées.
"""
import copy
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

RACINE = Path(__file__).resolve().parents[1]


class AvecDossier(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"SOREP_DATA_DIR": self.tmp.name})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()


# --- Modèles prêts à l'emploi -----------------------------------------------------------------------------------------

class TestModeles(unittest.TestCase):
    def test_chaque_modele_est_valide_et_reconnu(self):
        from genvar import charte, nommage
        idents = [m["ident"] for m in charte.MODELES]
        self.assertEqual(len(idents), len(set(idents)))
        self.assertGreaterEqual(len(idents), 4)
        for m in charte.modeles():
            with self.subTest(m["ident"]):
                c = charte.controler(m["charte"])
                self.assertEqual(m["exemple"], charte.exemple(c))
                self.assertEqual(charte.modele_de(c), m["ident"])
                self.assertLessEqual(len(m["exemple"]["equipement"]), charte.LONGUEUR_MAX_REPERE)
                self.assertEqual(nommage.verifier_avec_charte(None, c), "")       # noms permis avec le nommage d'exemple
                self.assertTrue(m["nom"] and m["aide"])

    def test_modeles_attendus(self):
        from genvar import charte
        ex = {m["ident"]: m["exemple"]["equipement"] for m in charte.modeles()}
        self.assertEqual(ex, {"simple": "RV01PM01", "site": "USI_RV_01_PM01", "exemple": "XTSTRV01PM01",
                              "sous_ensemble": "XTSTRV0100PM01", "procede": "USI_12_POM_01_PM_001"})
        # Le modèle « Exemple OGIAS » est la charte d'exemple, à l'identique
        self.assertTrue(charte.est_ogias(charte.controler(next(m for m in charte.MODELES if m["ident"] == "exemple")["charte"])))

    def test_modeles_non_modifiables_par_l_interface(self):
        from genvar import charte
        avant = copy.deepcopy(charte.MODELES)
        charte.modeles()[0]["charte"]["ouvrage"].clear()
        self.assertEqual(charte.MODELES, avant)

    def test_format_ajuste_non_reconnu(self):
        from genvar import charte
        c = copy.deepcopy(charte.MODELES[1]["charte"])
        c["ouvrage"][0]["longueur"] = 4
        self.assertEqual(charte.modele_de(charte.controler(c)), "")


class TestSegmentsNeufs(unittest.TestCase):
    def test_chaque_segment_neuf_s_insere_dans_un_format_valide(self):
        from genvar import charte
        for t in charte.CATALOGUE:
            with self.subTest(t):
                s = charte.segment_neuf(t)
                self.assertEqual(s["type"], t)
                if t in ("equipement", "code_equipement", "numero_equipement", "famille_equipement", "sous_ensemble"):
                    c = {"ouvrage": [charte.segment_neuf("type_ouvrage"), charte.segment_neuf("numero_ouvrage")],
                         "equipement": ([] if t in ("equipement", "code_equipement", "numero_equipement") else
                                        [{"type": "equipement"}] if t == "sous_ensemble" else
                                        [{"type": "code_equipement"}, {"type": "numero_equipement", "longueur": 2}]),
                         "separateur": "_"}
                    if t == "code_equipement":
                        c["equipement"] = [s, charte.segment_neuf("numero_equipement")]
                    elif t == "numero_equipement":
                        c["equipement"] = [charte.segment_neuf("code_equipement"), s]
                    else:
                        c["equipement"].insert(0, {**s, "valeurs": [{"code": "P", "types": ["PM"]}]} if t == "famille_equipement" else s)
                else:
                    autres = [x for x in ("type_ouvrage", "numero_ouvrage") if x != t]
                    c = {"ouvrage": [s, *(charte.segment_neuf(x) for x in autres)], "equipement": [{"type": "equipement"}],
                         "separateur": "_"}
                charte.controler(c)                                            # aucun refus

    def test_libelles_courts(self):
        from genvar import charte
        self.assertEqual(set(charte.COURTS), set(charte.CATALOGUE))
        self.assertTrue(all(len(v) <= 14 for v in charte.COURTS.values()))


# --- Grand aperçu, complétion ---------------------------------------------------------------------------------------

class TestDecomposer(unittest.TestCase):
    def test_format_valide_meme_repere_que_l_exemple(self):
        from genvar import charte
        for m in charte.MODELES:
            c = charte.controler(m["charte"])
            p = charte.decomposer(c)
            with self.subTest(m["ident"]):
                self.assertEqual({"ouvrage": p["ouvrage"], "equipement": p["equipement"]}, charte.exemple(c))
                self.assertTrue(all(not s["erreur"] and s["court"] for s in p["segments"]))

    def test_format_incomplet_ou_errone(self):
        from genvar import charte
        p = charte.decomposer({"ouvrage": [{"type": "site", "longueur": 3, "caracteres": "lettres", "source": "saisie"},
                                           {"type": "texte", "valeur": "é!"}, {"type": "inconnu"}],
                               "equipement": [{"type": "famille_equipement", "longueur": 1, "caracteres": "lettres"}],
                               "separateur": "_"})
        self.assertEqual([s["valeur"] for s in p["segments"]], ["USI", "??", "?"])
        self.assertIn("Texte fixe", p["segments"][1]["erreur"])
        self.assertIn("au moins une famille", p["segments"][2]["erreur"])
        self.assertEqual(p["equipement"], "USI_??_?")
        self.assertEqual(charte.decomposer(None)["segments"], [])
        self.assertEqual(charte.decomposer({"ouvrage": [], "equipement": [{"type": "equipement"}], "separateur": "/"})["equipement"], "PM01")


class TestCompleter(unittest.TestCase):
    def verifier(self, brut, actions_attendues, equipement):
        from genvar import charte
        avant = copy.deepcopy(brut)
        c, actions = charte.completer(brut)
        self.assertEqual(brut, avant)                                           # jamais modifié en place
        self.assertEqual(len(actions), actions_attendues)
        self.assertEqual(charte.exemple(charte.controler(c))["equipement"], equipement)

    def test_equipement_manquant(self):
        self.verifier({"ouvrage": [{"type": "type_ouvrage", "longueur": 2, "caracteres": "lettres"},
                                   {"type": "numero_ouvrage", "longueur": 2}], "equipement": [], "separateur": ""},
                      1, "RV01PM01")

    def test_code_ou_numero_seul(self):
        base = {"ouvrage": [{"type": "numero_ouvrage", "longueur": 2}], "separateur": "_"}
        self.verifier({**base, "equipement": [{"type": "code_equipement"}]}, 1, "01_PM_01")
        self.verifier({**base, "equipement": [{"type": "numero_equipement", "longueur": 3}]}, 1, "01_PM_001")
        self.verifier({**base, "equipement": [{"type": "equipement"}, {"type": "code_equipement"}]}, 2, "01_PM_01")

    def test_ouvrage_sans_type_ni_numero(self):
        self.verifier({"ouvrage": [{"type": "site", "longueur": 3, "caracteres": "lettres", "source": "saisie"}],
                       "equipement": [], "separateur": "_"}, 2, "USI_RV_01_PM01")

    def test_rien_a_completer(self):
        from genvar import charte
        c, actions = charte.completer(charte.CHARTE_OGIAS)
        self.assertEqual(actions, [])
        self.assertEqual(c, charte.CHARTE_OGIAS)
        _, actions = charte.completer({"ouvrage": [{"type": "numero_ouvrage", "longueur": 2}],
                                       "equipement": [{"type": "famille_equipement", "longueur": 1}, {"type": "equipement"}]})
        self.assertEqual(actions, [])                        # une table de familles vide ne se devine pas
        self.assertEqual(charte.completer("n'importe quoi")[1], ["ajouter le type et le numéro d'ouvrage",
                                                                  "ajouter le code et le numéro d'équipement (ex. PM01)"])


class TestServeur(AvecDossier):
    def test_apercu_complet(self):
        from genvar import charte
        from sorep_web.serveur import Application
        app = Application()
        r = app.apercu_charte({"charte": charte.MODELES[4]["charte"]})
        # Clés d'avant le lot O7 conservées
        for cle in ("exemple", "description", "ogias", "avis", "longueur_max", "bilan", "charte"):
            self.assertIn(cle, r)
        self.assertEqual(r["modele"], "procede")
        self.assertEqual([s["court"] for s in r["partiel"]["segments"]],
                         ["Site", "Unité", "Fonction", "N° ouvrage", "Code équip.", "N° équip."])
        self.assertEqual(r["noms"]["echange"], "TS_USI_12_POM_01_PM_001_DEF")
        self.assertEqual(r["avis_noms"], "")
        self.assertTrue(r["exemple_libelle"])
        r = app.apercu_charte({"charte": {**charte.MODELES[0]["charte"], "separateur": "-"}})
        self.assertIn("Standard refusé", r["avis_noms"])                      # dit d'avance, sans bloquer le format

    def test_apercu_incomplet_propose_la_completion(self):
        from sorep_web.serveur import Application
        app = Application()
        brut = {"ouvrage": [{"type": "type_ouvrage", "longueur": 2, "caracteres": "lettres"},
                            {"type": "numero_ouvrage", "longueur": 2}], "equipement": [], "separateur": ""}
        r = app.apercu_charte({"charte": brut})
        self.assertIn("code et le numéro d'équipement", r["erreur"])          # même message de validation qu'avant
        self.assertEqual(r["partiel"]["equipement"], "RV01")
        self.assertEqual(r["completer"]["actions"], ["ajouter le code et le numéro d'équipement (ex. PM01)"])
        self.assertNotIn("erreur", app.apercu_charte({"charte": r["completer"]["charte"]}))
        r = app.apercu_charte({"charte": {**brut, "equipement": [{"type": "famille_equipement", "longueur": 1},
                                                                  {"type": "equipement"}]}})
        self.assertIsNone(r["completer"])

    def test_meta_du_composeur(self):
        from genvar import charte
        from sorep_web.serveur import Application
        meta = Application().standards_web({})["charte_meta"]
        self.assertEqual([m["ident"] for m in meta["modeles"]], [m["ident"] for m in charte.MODELES])
        self.assertEqual(set(meta["neufs"]), set(charte.CATALOGUE))
        self.assertEqual(meta["courts"], charte.COURTS)

    def test_enregistrement_inchange(self):
        """Un format composé depuis un modèle s'enregistre comme avant (même brique que par l'ancien parcours)."""
        from genvar import charte
        from sorep_web.serveur import Application
        app = Application()
        r = app.standards_action({"action": "brique", "famille": "charte", "nom": "Format procédé fictif",
                                  "contenu": charte.MODELES[4]["charte"]})
        b = next(x for x in r["bibliotheque"]["charte"] if x["nom"] == "Format procédé fictif")
        self.assertEqual({k: b[k] for k in ("ouvrage", "equipement", "separateur")},
                         charte.controler(charte.MODELES[4]["charte"]))


class TestInterface(unittest.TestCase):
    def test_un_seul_ecran_sans_regle_recopiee(self):
        js = (RACINE / "sorep_web" / "static" / "app.js").read_text(encoding="utf-8")
        debut = js.index("function modaleFormatRepere")
        corps = js[debut:js.index("\nasync function choixStandard", debut)]
        for attendu in ("/api/standards/charte-apercu", "data-modele", "fr-pastille", "data-bouger", "data-long",
                        "ondrop", "fr-completer", "#fr-enregistrer", "fr-avance", "meta.neufs", "charte-longueur-max"):
            self.assertIn(attendu, corps)
        for retire in ("fr-etapes", "fr-suivant", "fr-precedent", "Étape ${"):
            self.assertNotIn(retire, corps)
        # Les règles de validation restent au serveur : aucun message de refus de la charte recopié dans l'interface
        for message in ("doit contenir le code et le numéro", "vont ensemble", "au moins une famille"):
            self.assertNotIn(message, corps)

    def test_jetons_de_couleur_seulement(self):
        css = (RACINE / "sorep_web" / "static" / "ogias.css").read_text(encoding="utf-8")
        bloc = css[css.index("/* Lot O7 :"):]
        bloc = bloc[:bloc.index("html[data-theme] .boite-pied .fr-espace")]
        self.assertNotRegex(bloc, r"#[0-9a-fA-F]{3,8}\b|rgba?\(")


class TestCompatibilite(AvecDossier):
    def test_empreintes_des_lots_o1_et_o2_inchangees(self):
        from tests.test_ouverture_o1 import EMPREINTES_AVANT_O1, empreintes
        from tests.test_ouverture_o2 import EMPREINTES_AVANT_O2, empreintes_exports
        self.assertEqual(empreintes(self.tmp.name), EMPREINTES_AVANT_O1)
        self.assertEqual(empreintes_exports(self.tmp.name), EMPREINTES_AVANT_O2)

    def test_charte_d_exemple_identique(self):
        from genvar import charte
        self.assertEqual(charte.controler(charte.CHARTE_OGIAS), charte.CHARTE_OGIAS)
        self.assertEqual(charte.exemple(charte.CHARTE_OGIAS)["equipement"], "XTSTRV01PM01")

    def test_audit_documente(self):
        texte = (RACINE / "docs" / "AUDIT_OUVERTURE.md").read_text(encoding="utf-8")
        self.assertIn("## 12. Lot O7", texte)
        for source in ("KKS", "ISA-5.1", "ISA-88", "81346"):
            self.assertIn(source, texte)


if __name__ == "__main__":
    unittest.main()
