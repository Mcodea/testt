"""Lot O4 (08/12/2026) : trois décisions de l'utilisateur sur le lot O3 (docs/AUDIT_OUVERTURE.md, § 9).

1. UNICITÉ : la clé d'unicité d'un ouvrage est formée de TOUS les segments d'ouvrage de sa charte (lieu, site, unité,
   zone, ligne, fonction, niveau, type, numéro, année, texte fixe) ; charte d'exemple : lieu + type + numéro, comme
   avant.
2. LIEU FACULTATIF quand la charte du standard n'a pas de segment lieu ; obligatoire sinon (comportement d'avant).
3. NOMS DE VARIABLES conformes aux règles d'un identifiant IEC 61131-3 / Control Expert (genvar/identifiants.py) :
   gabarit, préfixes et séparateur du standard, R-NOM-02 (et R-NOM-06 pour les mots réservés), saisies qui entrent
   dans un nom ; un standard dont la charte et le nommage produiraient un nom invalide est refusé, jamais transformé.
Compatibilité : charte d'exemple et ouvrages existants identiques à l'octet (empreintes des lots O1 et O2) ; un
ouvrage existant qui violerait une règle nouvelle est signalé par une anomalie, jamais modifié.
"""
import copy
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

RACINE = Path(__file__).resolve().parents[1]

# Charte composée sans lieu : unité (saisie, 2 chiffres) + type + numéro ; équipement : code et numéro ; « _ ».
SANS_LIEU = {
    "ouvrage": [{"type": "unite", "longueur": 2, "caracteres": "chiffres", "source": "saisie"},
                {"type": "type_ouvrage", "longueur": 2, "caracteres": "lettres"},
                {"type": "numero_ouvrage", "longueur": 2}],
    "equipement": [{"type": "equipement"}],
    "separateur": "_",
}
# Même format avec un lieu en tête.
AVEC_LIEU = {**SANS_LIEU, "ouvrage": [{"type": "lieu", "longueur": 4, "caracteres": "lettres_chiffres"},
                                      *SANS_LIEU["ouvrage"]]}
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

    def standard(self, app, charte, nom="Client O4", nommage="nommage-exemple"):
        r = app.standards_action({"action": "brique", "famille": "charte", "nom": f"Format {nom}", "contenu": charte})
        r = app.standards_action({"action": "creer", "nom": nom, "description": "",
                                  "choix": {"charte": r["brique"], "adressage": "adressage-defaut",
                                            "outils": "outils-topkapi", "nommage": nommage}})
        return r["ident"]

    def creer(self, app, ident, **champs):
        app.nouveau({"mode": "Neuf"})
        segments = champs.pop("segments", {})
        app.fiche_ouvrage({"action": "creer", "standard": ident,
                           "identification": {**IDENTIFICATION, **champs, "segments": segments}})
        return app.s.chemin


# --- 3. Règles d'un identifiant ------------------------------------------------------------------------------------

class TestReglesIdentifiant(unittest.TestCase):
    def test_chaque_regle(self):
        from genvar import identifiants as ident
        self.assertEqual(ident.problemes("TS_RV01PM01_DEF"), [])
        self.assertEqual(ident.problemes("ts_rv01_def"), [])
        cas = {
            "TS-RV01": "tiret « - »",               # l'exemple de l'utilisateur : refusé par Control Expert
            "TS.RV01": "point « . »",
            "TS RV01": "espace",
            "TS_RVé1": "« é »",                      # accent : jeu de caractères étendu non supposé
            "TS_RV01$": "« $ »",
            "1TS_RV01": "commencer par une lettre",
            "_TS_RV01": "commencer par une lettre",
            "TS__RV01": "« __ »",
            "TS_RV01_": "« _ » final",
            "TON": "mot réservé",
            "end_if": "mot réservé",                 # sans tenir compte de la casse
            "Bool": "mot réservé",
            "A" * 33: "33 caractères, 32 au plus",
        }
        for nom, attendu in cas.items():
            with self.subTest(nom):
                self.assertIn(attendu, " ".join(ident.problemes(nom)))
        self.assertEqual(ident.cle("Ts_Rv01"), ident.cle("TS_RV01"))
        self.assertTrue(ident.fragment_permis("RV01"))
        for fragment in ("RV-01", "R.V", "RÉ", "", "R V"):
            self.assertFalse(ident.fragment_permis(fragment), fragment)

    def test_liste_des_mots_reserves_documentee(self):
        from genvar import identifiants as ident
        texte = (RACINE / "genvar" / "identifiants.py").read_text(encoding="utf-8")
        self.assertIn("IEC 61131-3", texte)
        self.assertIn("Control Expert", texte)
        for mot in ("IF", "END_VAR", "VAR_GLOBAL", "BOOL", "EBOOL", "INT", "REAL", "TRUE", "AND", "MOD", "JMPC",
                    "R_TRIG", "TON", "ANY_NUM"):
            self.assertIn(mot, ident.MOTS_RESERVES)
        self.assertTrue(all(m == m.upper() and ident.RE_CARACTERES.fullmatch(m) for m in ident.MOTS_RESERVES))
        # Un nom fabriqué ordinaire n'est jamais un mot réservé (famille + repère + code)
        for nom in ("TS_RV01PM01_DEF", "ET_RV0100PM01_FDC_FER", "BI_RV01PM01_DEF"):
            self.assertFalse(ident.mot_reserve(nom))


class TestNommageDuStandard(unittest.TestCase):
    def refus(self, brique, *attendus):
        from genvar import nommage
        from genvar.session import RegleMetier
        with self.assertRaises(RegleMetier) as ctx:
            nommage.controler(brique)
        for x in attendus:
            self.assertIn(x, str(ctx.exception))

    def brique(self, **modif):
        from genvar import nommage
        return {**copy.deepcopy(nommage.NOMMAGE_EXEMPLE), **modif}

    def test_separateurs_refuses_avec_message_clair(self):
        self.refus(self.brique(separateur="-"), "Séparateur refusé", "tiret « - »", "Control Expert")
        self.refus(self.brique(separateur="."), "Séparateur refusé", "point « . »")
        self.refus(self.brique(separateur=" "), "Séparateur refusé", "espace")
        for sep in ("_", ""):
            from genvar import nommage
            self.assertEqual(nommage.controler(self.brique(separateur=sep))["separateur"], sep)

    def test_prefixes_et_texte_fixe(self):
        self.refus(self.brique(prefixes={"familles": {"TS": "D-I"}}), "Préfixe de TS", "tiret")
        self.refus(self.brique(prefixes={"familles": {"TS": "DÉ"}}), "Préfixe de TS")
        self.refus(self.brique(prefixes={"points": {"ET": "1I"}}), "commençant par une lettre")
        self.refus(self.brique(modeles={"echange": "{famille}{repere}A-B{code}", "es": "{point}{repere}{suffixe}",
                                        "interne": "{famille}{repere}{code}"}), "texte fixe « A-B » refusé")

    def test_gabarit_produisant_un_nom_invalide(self):
        # {code} en tête : « DEF_… » permis ; un texte fixe chiffré en tête : refusé (une lettre en tête)
        self.refus(self.brique(modeles={"echange": "1{famille}{repere}{code}", "es": "{point}{repere}{suffixe}",
                                        "interne": "{famille}{repere}{code}"}), "commencer par une lettre")

    def test_mot_reserve_et_casse_dans_les_exemples(self):
        from genvar import nommage
        b = nommage.controler(self.brique())
        b2 = {**b, "modeles": {**b["modeles"], "interne": "{famille}{equipement}{code}"}}
        self.assertEqual(nommage.verifier_exemples(b2), "")
        # Noms en double sans tenir compte de la casse : préfixes « di » et « DI » pour deux familles
        doublon = {**b, "prefixes": {"familles": {"TS": "di", "TM": "DI"}, "points": {}}}
        self.assertIn("en double", nommage.verifier_exemples(doublon))


class TestStandardChartePlusNommage(AvecDossier):
    """Repère avec un séparateur « - » ou « . » : la charte reste enregistrable (bilan clair) ; le standard est refusé
    dès que le nommage reprend le repère, jamais transformé en silence."""

    def test_separateur_de_repere_refuse_dans_le_standard(self):
        from genvar import charte
        from genvar.session import RegleMetier
        from sorep_web.serveur import Application
        app = Application()
        for sep, mot in (("-", "tiret « - »"), (".", "point « . »")):
            with self.subTest(sep):
                c = {**SANS_LIEU, "separateur": sep}
                bilan = " ".join(charte.bilan(charte.controler(c)))
                self.assertIn("R-NOM-02", bilan)
                self.assertIn("refusé", bilan)
                with self.assertRaises(RegleMetier) as ctx:
                    self.standard(app, c, nom=f"Client sep {'tiret' if sep == '-' else 'point'}")
                msg = str(ctx.exception)
                self.assertIn("Standard refusé", msg)
                self.assertIn(mot, msg)
                self.assertIn("jamais transformé", msg)
        # Nommage qui ne reprend pas le repère : le même format au tiret est accepté
        r = app.standards_action({"action": "brique", "famille": "nommage", "nom": "Sans repère", "contenu": {
            "modeles": {"echange": "{famille}{ouvrage}{equipement}{code}", "es": "{point}{ouvrage}{equipement}{suffixe}",
                        "interne": "{famille}{ouvrage}{equipement}{code}"},
            "prefixes": {}, "separateur": "_", "casse": "conserver", "longueur_nom": 32, "longueur_libelle": 40}})
        ident = self.standard(app, {**SANS_LIEU, "separateur": "-"}, nom="Client tiret accepté",
                              nommage=r["brique"])
        self.assertTrue(ident)

    def test_repere_commencant_par_un_chiffre_en_tete_du_nom(self):
        from genvar.session import RegleMetier
        from sorep_web.serveur import Application
        app = Application()
        r = app.standards_action({"action": "brique", "famille": "nommage", "nom": "Repère en tête", "contenu": {
            "modeles": {"echange": "{repere}{famille}{code}", "es": "{repere}{point}{suffixe}",
                        "interne": "{repere}{famille}{code}"},
            "prefixes": {}, "separateur": "_", "casse": "conserver", "longueur_nom": 32, "longueur_libelle": 40}})
        with self.assertRaisesRegex(RegleMetier, "commencer par une lettre"):
            self.standard(app, SANS_LIEU, nom="Unité en tête", nommage=r["brique"])
        # Charte d'exemple (lieu XTST en tête) : accepté comme avant
        app.standards_action({"action": "creer", "nom": "Exemple repère en tête", "description": "",
                              "choix": {"charte": "charte-ogias", "adressage": "adressage-defaut",
                                        "outils": "outils-topkapi", "nommage": r["brique"]}})


class TestRecetteEtExports(AvecDossier):
    def test_r_nom_02_03_06_sur_les_noms_produits(self):
        from genvar.modele import Variable, controler
        from genvar.session import Session
        s = Session()
        s.nouveau()
        s.ouvrage.lieu, s.ouvrage.code_ouvrage, s.ouvrage.numero_ouvrage = "XTST", "RV", "01"

        def var(nom):
            return Variable("x", "R", "", "", "TS", "A", nom, "BOOL", "", "", False, "", "", "%MW1000.0")
        noms = ["TS_RV01_A", "ts_rv01_a", "TS-RV01", "TS.RV01", "TS_RVé", "TON", "TS__A", "TS_A_"]
        anomalies = controler(s.ouvrage, s.catalogue, [var(n) for n in noms])
        par_code = {}
        for a in anomalies:
            par_code.setdefault(a.code, []).append(a.message)
        self.assertEqual(len(par_code["R-NOM-03"]), 1)
        self.assertIn("sans tenir compte de la casse", par_code["R-NOM-03"][0])
        r02 = " ".join(par_code["R-NOM-02"])
        for attendu in ("tiret « - »", "point « . »", "« é »", "« __ »", "« _ » final"):
            self.assertIn(attendu, r02)
        self.assertEqual(len(par_code["R-NOM-02"]), 5)
        self.assertEqual(par_code["R-NOM-06"], ["TON : mot réservé du langage (IEC 61131-3, Control Expert)."])

    def test_formats_appris_memes_refus(self):
        from genvar import formats_appris as fa
        items = [type("X", (), {"nom": n})() for n in ("A_B", "a_b", "A-B", "TON")]
        refus = fa._controler_noms(items)
        self.assertTrue(any(r.startswith("R-NOM-03 a_b") for r in refus))
        self.assertTrue(any(r.startswith("R-NOM-02 A-B") and "tiret" in r for r in refus))
        self.assertTrue(any(r.startswith("R-NOM-06 TON") for r in refus))

    def test_regles_documentees(self):
        from genvar.coherence import REGLES
        self.assertEqual(REGLES["R-NOM-06"].gravite, "Erreur")
        self.assertIn("tiret", REGLES["R-NOM-02"].pourquoi)
        self.assertIn("casse", REGLES["R-NOM-03"].pourquoi)
        doc = (RACINE / "REGLES_DE_NOMMAGE.md").read_text(encoding="utf-8")
        for attendu in ("R-NOM-06", "IEC 61131-3", "Control Expert", "END_IF"):
            self.assertIn(attendu, doc)


# --- 1. Unicité étendue --------------------------------------------------------------------------------------------

class TestUniciteEtendue(AvecDossier):
    def test_cle_de_la_charte_d_exemple_inchangee(self):
        from types import SimpleNamespace
        from genvar import charte
        o = SimpleNamespace(lieu="EXPL", code_ouvrage="RV", numero_ouvrage="01", segments={})
        self.assertEqual(charte.cle_unicite(None, o),
                         (("lieu", "EXPL"), ("numero_ouvrage", "01"), ("type_ouvrage", "RV")))
        self.assertEqual(charte.cle_unicite(charte.CHARTE_OGIAS, o), charte.cle_unicite(None, o))

    def test_exemple_meme_lieu_type_numero_refuse_comme_avant(self):
        from genvar.session import RegleMetier
        from sorep_web.serveur import Application
        app = Application()
        app.nouveau({"mode": "Neuf"})
        app.fiche_ouvrage({"action": "creer", "identification": {**IDENTIFICATION, "lieu": "EXPL"}})
        app.nouveau({"mode": "Neuf"})
        with self.assertRaisesRegex(RegleMetier, "utilise déjà le code EXPLRV01"):
            app.fiche_ouvrage({"action": "creer", "identification": {**IDENTIFICATION, "lieu": "EXPL"}})
        self.assertEqual(app.numero_ouvrage_suggere({"lieu": "EXPL", "type": "RV"})["numero"], "02")

    def test_tous_les_segments_entrent_dans_la_cle(self):
        from genvar.session import RegleMetier
        from sorep_web.serveur import Application
        app = Application()
        ident = self.standard(app, AVEC_LIEU)
        self.creer(app, ident, lieu="EXPL", segments={"unite": "10"})
        # Même lieu + type + numéro, autre unité : deux ouvrages distincts (refusé avant le lot O4)
        self.creer(app, ident, lieu="EXPL", segments={"unite": "20"})
        self.assertEqual(Path(app.s.chemin).name, "EXPL_20_RV_01.ouvrage.json")
        # Tous les segments identiques : refusé
        app.nouveau({"mode": "Neuf"})
        with self.assertRaisesRegex(RegleMetier, "utilise déjà le code EXPL_10_RV_01"):
            app.fiche_ouvrage({"action": "creer", "standard": ident,
                               "identification": {**IDENTIFICATION, "lieu": "EXPL", "segments": {"unite": "10"}}})
        # Numéro proposé selon la clé complète
        q = {"lieu": "EXPL", "type": "RV", "standard": ident}
        self.assertEqual(app.numero_ouvrage_suggere({**q, "seg_unite": "10"})["numero"], "02")
        self.assertEqual(app.numero_ouvrage_suggere({**q, "seg_unite": "30"})["numero"], "01")
        # Un ouvrage de la charte d'exemple au même lieu + type + numéro n'est pas le même ouvrage (autre clé)
        app.nouveau({"mode": "Neuf"})
        app.fiche_ouvrage({"action": "creer", "identification": {**IDENTIFICATION, "lieu": "EXPL"}})
        self.assertEqual(Path(app.s.chemin).name, "EXPLRV01.ouvrage.json")


# --- 2. Lieu facultatif --------------------------------------------------------------------------------------------

class TestLieuFacultatif(AvecDossier):
    def test_lieu_requis_selon_la_charte(self):
        from genvar import charte
        self.assertTrue(charte.lieu_requis(None))
        self.assertTrue(charte.lieu_requis(charte.CHARTE_OGIAS))
        self.assertTrue(charte.lieu_requis(charte.controler(AVEC_LIEU)))
        self.assertFalse(charte.lieu_requis(charte.controler(SANS_LIEU)))
        from sorep_web.serveur import _motifs_identification
        self.assertTrue(_motifs_identification(None)["lieu_requis"])
        self.assertFalse(_motifs_identification(charte.controler(SANS_LIEU))["lieu_requis"])

    def test_lieu_toujours_obligatoire_avec_un_segment_lieu_ou_l_exemple(self):
        from genvar.session import RegleMetier
        from sorep_web.serveur import Application
        app = Application()
        app.nouveau({"mode": "Neuf"})
        with self.assertRaisesRegex(RegleMetier, "renseignez le lieu"):
            app.fiche_ouvrage({"action": "creer", "identification": IDENTIFICATION})
        ident = self.standard(app, AVEC_LIEU)
        app.nouveau({"mode": "Neuf"})
        with self.assertRaisesRegex(RegleMetier, "renseignez le lieu"):
            app.fiche_ouvrage({"action": "creer", "standard": ident,
                               "identification": {**IDENTIFICATION, "segments": {"unite": "10"}}})

    def test_ouvrage_sans_lieu_de_bout_en_bout(self):
        from genvar.session import RegleMetier
        from sorep_web.serveur import Application
        app = Application()
        ident = self.standard(app, SANS_LIEU)
        chemin = self.creer(app, ident, segments={"unite": "10"})
        self.assertEqual(Path(chemin).name, "10_RV_01.ouvrage.json")
        etat = app.ouvrage({})
        self.assertEqual((etat["prefixe"], etat["identification"]["lieu"]), ("10_RV_01", ""))
        self.assertFalse(etat["charte_motifs"]["lieu_requis"])
        eq = app.ajouter_equipement({"se": "00", "type": "PM", "numero": "1", "libelle": "Pompe"})["ident"]
        app.s.decider_propositions(eq, "retenir")
        self.assertEqual(app.s.ouvrage.repere(app.s.ouvrage.equipement(eq)), "10_RV_01_PM01")
        codes = {a.code for a in app.s.anomalies()}
        self.assertFalse(codes & {"R-OUV-01", "R-OUV-02", "R-NOM-02"}, codes)
        recette = app.recette_web({})
        self.assertNotIn("R-OUV-01", {c["regle"] for c in recette["controles"]})
        noms = [v.nom for v in app.s.variables()]
        self.assertTrue(noms and all("_10_RV_01_PM01_" in n for n in noms), noms[:3])
        # Fiche modifiée sans lieu : acceptée ; exports produits
        app.fiche_ouvrage({"action": "modifier", "identification": {**IDENTIFICATION, "segments": {"unite": "10"},
                                                                    "libelle": "Renommé"}})
        sortie = os.path.join(self.tmp.name, "variables.xlsx")
        app.s.exporter_excel(sortie)
        self.assertGreater(os.path.getsize(sortie), 0)
        # Le même ouvrage sans lieu ne peut pas être créé deux fois
        app.nouveau({"mode": "Neuf"})
        with self.assertRaisesRegex(RegleMetier, "utilise déjà le code 10_RV_01"):
            app.fiche_ouvrage({"action": "creer", "standard": ident,
                               "identification": {**IDENTIFICATION, "segments": {"unite": "10"}}})
        # Un lieu saisi quand même est contrôlé (liste du client) mais n'entre pas dans le repère
        app.nouveau({"mode": "Neuf"})
        with self.assertRaisesRegex(RegleMetier, "Lieu absent du référentiel"):
            app.fiche_ouvrage({"action": "creer", "standard": ident,
                               "identification": {**IDENTIFICATION, "lieu": "ZZZZ", "segments": {"unite": "20"}}})

    def test_interface_lieu_facultatif(self):
        js = (RACINE / "sorep_web" / "static" / "app.js").read_text(encoding="utf-8")
        for attendu in ("const lieuRequis", "lieuAccepte(cc.motifs", "ouvrageIdentifie(o)", "(facultatif)",
                        "&seg_"):
            self.assertIn(attendu, js)


# --- Compatibilité à l'octet ---------------------------------------------------------------------------------------

class TestCompatibilite(AvecDossier):
    def test_empreintes_des_lots_o1_et_o2_inchangees(self):
        from tests.test_ouverture_o1 import EMPREINTES_AVANT_O1, empreintes
        from tests.test_ouverture_o2 import EMPREINTES_AVANT_O2, empreintes_exports
        self.assertEqual(empreintes(self.tmp.name), EMPREINTES_AVANT_O1)
        self.assertEqual(empreintes_exports(self.tmp.name), EMPREINTES_AVANT_O2)

    def test_charte_d_exemple_identique(self):
        from genvar import charte, nommage
        self.assertEqual(charte.controler(charte.CHARTE_OGIAS), charte.CHARTE_OGIAS)
        self.assertEqual(nommage.controler(nommage.NOMMAGE_EXEMPLE), nommage.NOMMAGE_EXEMPLE)
        self.assertEqual(nommage.verifier_avec_charte(None, charte.CHARTE_OGIAS), "")
        self.assertEqual(charte.exemple(charte.CHARTE_OGIAS), {"ouvrage": "XTSTRV01", "equipement": "XTSTRV01PM01"})

    def test_ouvrage_existant_hors_regle_signale_sans_modification(self):
        """Ouvrage créé avant le lot O4 avec une charte au séparateur « - » (standard qui serait refusé aujourd'hui) :
        ouvert, contrôlé, ses noms invalides signalés (R-NOM-02) ; fichier et repères inchangés."""
        from genvar.session import Session
        from sorep_web.serveur import Application
        app = Application()
        ident = self.standard(app, SANS_LIEU)
        chemin = self.creer(app, ident, segments={"unite": "10"})
        eq = app.ajouter_equipement({"se": "00", "type": "PM", "numero": "1"})["ident"]
        app.s.decider_propositions(eq, "retenir")
        app.s.ouvrage.standard["briques"]["charte"]["separateur"] = "-"      # copie figée d'avant le lot O4
        app.s.enregistrer(chemin)
        app.fermer({})
        avant = Path(chemin).read_bytes()
        s = Session()
        s.ouvrir(chemin)
        self.assertEqual(s.ouvrage.repere(s.ouvrage.equipements[0]), "10-RV-01-PM01")
        r02 = [a.message for a in s.anomalies() if a.code == "R-NOM-02"]
        self.assertTrue(r02 and all("tiret « - »" in m for m in r02), r02[:2])
        self.assertEqual(Path(chemin).read_bytes(), avant)
        self.assertEqual(s.ouvrage.repere(s.ouvrage.equipements[0]), "10-RV-01-PM01")


if __name__ == "__main__":
    unittest.main()
