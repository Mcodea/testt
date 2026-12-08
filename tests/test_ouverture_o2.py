"""Lot O2 (07/12/2026) : nommage des variables et codification des équipements réglables par le standard
(docs/AUDIT_OUVERTURE.md, § 4 et § 6). Décision de l'utilisateur : « le standard fixe sa longueur, l'export signale ».

- défaut : la brique « Nommage d'exemple OGIAS » reproduit EXACTEMENT le comportement d'avant ; ouvrages anciens et
  exports identiques à l'octet (empreintes relevées sur le commit d3e9692, avant le lot, avec la fonction ci-dessous) ;
- gabarits, préfixes par famille et par nature, séparateur, casse, longueurs du nom et du libellé fixées par le
  standard, contrôlés à la saisie (champs inconnus, doublons de noms produits, longueur) avec des messages en français ;
- codification des équipements : longueur du sous-ensemble et longueur maximale du repère fixées par la charte ;
- chaque format d'export signale le dépassement de la limite de SA cible (Control Expert : 32 caractères par nom ;
  TOPKAPI : libellé de 40 caractères) : avertissement explicite, jamais de troncature silencieuse.
"""
import copy
import unittest.mock
import dataclasses
import hashlib
import json
import os
import re
import tempfile
import unittest
import zipfile
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from tests.test_ouverture_o1 import EXEMPLE, _variantes

RACINE = Path(__file__).resolve().parents[1]


def _cellules(chemin):
    import openpyxl
    wb = openpyxl.load_workbook(chemin)
    return [[ws.title, [list(r) for r in ws.iter_rows(values_only=True)]] for ws in wb.worksheets]


def variantes_o2():
    """Les trois ouvrages anciens du lot O1, plus un libellé de
    supervision trop long (TOPKAPI, puis une supervision sans limite de libellé connue)."""
    v = _variantes()
    long = copy.deepcopy(v["exemple"])
    eq = long["ouvrage"]["equipements"][0]
    eq["ajouts"] = eq.get("ajouts", []) + [{"information": "Information d'essai au libellé volontairement beaucoup trop "
                                                           "long pour toute supervision", "famille": "TS",
                                            "code": "XLONG", "type_logique": "BOOL", "es": "Interne"}]
    eq["adresses"]["TS_XLONG"] = "%MW1999.15"
    autre = copy.deepcopy(long)
    autre["ouvrage"].update(supervision="PcVue")
    return {**v, "libelle_long": long, "autre_supervision": autre}


def empreintes_exports(dossier, variantes=None):
    """SHA-256 de toutes les sorties d'un ouvrage : noms, libellés, contrôles, XSY et TXT (variables et E/S), classeurs
    Excel (contenu des cellules), archive TOPKAPI et table de télétransmission."""
    from genvar.export_tele_etudes import exporter as exporter_tele
    from genvar.export_xsy import contenu_xsy, exporter_txt
    from genvar.modele import controler
    from genvar.session import Session
    sortie = {}
    for nom, contenu in (variantes or variantes_o2()).items():
        chemin = os.path.join(dossier, f"{nom}.ouvrage.json")
        with open(chemin, "w", encoding="utf-8") as f:
            json.dump(contenu, f, ensure_ascii=False)
        s = Session()
        s.ouvrir(chemin)
        variables, points, internes = s.variables_export(), s.points(), s.variables_internes()
        xsy, _ = contenu_xsy(s.ouvrage, variables, points, internes=internes, maintenant=datetime(2026, 12, 7, 12, 0, 0))
        r = {"variables": [dataclasses.asdict(v) for v in variables], "points": [dataclasses.asdict(p) for p in points],
             "internes": [dataclasses.asdict(x) for x in internes],
             "controles": [dataclasses.asdict(a) for a in controler(s.ouvrage, s.catalogue)],
             "reperes": [s.ouvrage.repere(e) for e in s.ouvrage.equipements], "xsy": xsy}
        fichiers = {"txt": (lambda p: exporter_txt(p, s.ouvrage, variables, points), "txt"),
                    "xsy_es": (s.exporter_xsy_es, "xsy"), "txt_es": (s.exporter_txt_es, "txt"),
                    "excel": (s.exporter_excel, "xlsx"), "liste_es": (s.exporter_liste_es, "xlsx"),
                    "cartes": (s.exporter_cartes_es, "xlsx"), "topkapi": (s.exporter_topkapi, "zip"),
                    "tele": (lambda p: exporter_tele(p, s), "xlsx")}
        for quoi, (fonction, ext) in fichiers.items():
            p = os.path.join(dossier, f"{nom}_{quoi}.{ext}")
            fonction(p)
            if ext == "xlsx":
                r[quoi] = _cellules(p)
            elif ext == "zip":
                with zipfile.ZipFile(p) as z:
                    r[quoi] = {n: z.read(n).decode("cp1252") for n in sorted(z.namelist())}
            else:
                r[quoi] = Path(p).read_bytes().decode("utf-8")      # CRLF compris (json conserve \r)
        texte = json.dumps(r, ensure_ascii=False, sort_keys=True, default=str)
        texte = re.sub(r"OGIAS V[0-9.]+", "OGIAS V", texte)
        texte = re.sub(r"date_and_time#[0-9:-]+", "date_and_time#", texte)
        texte = re.sub(r"édité le [0-9]{2}/[0-9]{2}/[0-9]{4}", "édité le", texte)      # date du jour (télétransmission)
        sortie[nom] = hashlib.sha256(texte.encode("utf-8")).hexdigest()
    return sortie


# Relevées sur le commit d3e9692 (lot O1, avant le lot O2) avec la fonction ci-dessus.
EMPREINTES_AVANT_O2 = {
    "exemple": "eb412fea0f358efcc4a5216d473eecc2a3b6ca97d1fdfed26a253fd2329aa8b7",
    "historique": "fa05dc9726fb9449ccafba2216d2c23ab416867a063eb0557ebdcf78c6427bf6",
    "compact": "4c499e82b9a5f4f898f81ac2e41a62a7a6a7e3a9f5c5703c33ffb80ca48af3bd",
    "libelle_long": "4ef4e14d8a729612d65f4284a33c12b354be7bde8436a7f0bb039a73c5ae198f",
    "autre_supervision": "512e2964d87b95910366f31cccfa68e8fa99b56ffabc70392378fa3b7dea62c8"}


class AvecDossier(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"SOREP_DATA_DIR": self.tmp.name})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()


class TestOuvragesAnciensIdentiques(AvecDossier):
    def test_toutes_les_sorties_identiques_a_l_octet(self):
        self.assertEqual(empreintes_exports(self.tmp.name), EMPREINTES_AVANT_O2)

    def test_empreintes_du_lot_o1_inchangees(self):
        from tests.test_ouverture_o1 import EMPREINTES_AVANT_O1, empreintes
        self.assertEqual(empreintes(self.tmp.name), EMPREINTES_AVANT_O1)


    def test_ouvrage_au_nommage_d_exemple_copie_identique(self):
        """Un nouvel ouvrage copie la brique « Nommage d'exemple » de son standard : sorties identiques à l'octet."""
        from genvar import nommage
        v = variantes_o2()
        avec = {k: copy.deepcopy(v[k]) for k in ("exemple", "libelle_long")}
        for contenu in avec.values():
            contenu["ouvrage"]["standard"]["briques"]["nommage"] = nommage.brique_exemple()
        self.assertEqual(empreintes_exports(self.tmp.name, avec),
                         {k: EMPREINTES_AVANT_O2[k] for k in avec})


def _nommage(**modif):
    from genvar import nommage
    return {**copy.deepcopy(nommage.NOMMAGE_EXEMPLE), **modif}


class TestValidationDesGabarits(unittest.TestCase):
    def refus(self, brique, *attendus):
        from genvar import nommage
        from genvar.session import RegleMetier
        with self.assertRaises(RegleMetier) as ctx:
            nommage.controler(brique)
        for x in attendus:
            self.assertIn(x, str(ctx.exception))
        return str(ctx.exception)

    def test_exemple_valide_et_reconnu(self):
        from genvar import nommage
        b = nommage.controler(nommage.NOMMAGE_EXEMPLE)
        self.assertEqual(b, nommage.NOMMAGE_EXEMPLE)
        self.assertTrue(nommage.est_exemple(nommage.brique_exemple()))
        self.assertEqual(nommage.apercu(b), {"echange": "TS_RV0111PM01_DEF", "es": "ET_RV0111PM01_FDC_FER",
                                             "interne": "BI_RV0111PM01_DEF"})

    def test_champ_inconnu(self):
        m = _nommage()
        m["modeles"]["echange"] = "{famile}{repere}{code}"
        self.refus(m, "champ inconnu « {famile} »", "Champs permis", "{famille}")

    def test_champ_d_une_autre_nature(self):
        m = _nommage()
        m["modeles"]["echange"] = "{point}{repere}{code}"
        self.refus(m, "« {point} »", "entrées / sorties physiques")

    def test_champ_en_double_et_accolade(self):
        m = _nommage()
        m["modeles"]["interne"] = "{famille}{repere}{code}{code}"
        self.refus(m, "figure deux fois")
        m["modeles"]["interne"] = "{famille}{repere}{code"
        self.refus(m, "accolade non fermée")

    def test_separateur_ecrit_dans_le_gabarit(self):
        m = _nommage()
        m["modeles"]["echange"] = "{famille}_{repere}_{code}"
        self.refus(m, "texte fixe « _ » refusé", "séparateur")

    def test_unicite_garantie_par_les_champs(self):
        m = _nommage()
        m["modeles"]["echange"] = "{famille}{code}"
        self.refus(m, "{repere}", "distinguer les équipements")
        m["modeles"]["echange"] = "{famille}{repere}"
        self.refus(m, "{code}", "distinguer les signaux")

    def test_doublons_de_noms_produits(self):
        self.refus(_nommage(prefixes={"familles": {"TS": "D", "TM": "D"}}), "noms en double", "D_RV0111PM01_DEF")
        m = _nommage()
        m["modeles"]["es"] = "{repere}{suffixe}"
        self.refus(m, "noms en double")

    def test_longueur_fixee_par_le_standard(self):
        self.refus(_nommage(longueur_nom=16), "17 caractères", "le standard en fixe 16 au plus")
        self.refus(_nommage(longueur_nom=200), "de 8 à 32")
        self.refus(_nommage(longueur_libelle="x"), "nombre entier")

    def test_prefixes_separateur_casse(self):
        self.refus(_nommage(prefixes={"familles": {"XX": "D"}}), "famille inconnue « XX »")
        self.refus(_nommage(prefixes={"points": {"ET": "1"}}), "commençant par une lettre")
        self.refus(_nommage(separateur="-"), "Séparateur")
        self.refus(_nommage(casse="titre"), "Casse")

    def test_nommage_client(self):
        from genvar import nommage
        m = _nommage(separateur="", casse="majuscules", prefixes={"familles": {"TS": "di"}, "points": {"ET": "I"}})
        m["modeles"] = {"echange": "{famille}{equipement}{code}", "es": "{point}{equipement}{suffixe}",
                        "interne": "V{famille}{equipement}{code}"}
        b = nommage.controler(m)
        self.assertEqual(b["prefixes"]["familles"], {"TS": "di"})
        self.assertEqual(nommage.apercu(b), {"echange": "DIPM01DEF", "es": "IPM01FDC_FER", "interne": "VBIPM01DEF"})


# Noms de 33 à 48 caractères : préfixe long, repère complet et texte fixe.
LONGS = {"prefixes": {"familles": {"TS": "TELESIGN"}},
         "modeles": {"echange": "{famille}{repere_complet}SUPERVISION{code}"}}


def _ouvrage_client(dossier, nom="client", **modif):
    """Ouvrage d'exemple dont le standard copie un nommage client (gabarits, préfixes, longueurs)."""
    from genvar import nommage
    from genvar.session import Session
    contenu = copy.deepcopy(variantes_o2()["libelle_long"])
    # Depuis le 08/12 le standard plafonne le nom à 32 : une valeur plus grande (fichier antérieur au plafond) ne passe
    # plus par le contrôle ; on la pose ensuite à la main pour vérifier que le moteur la traite encore correctement.
    forcee = modif.pop("longueur_nom", None) if (modif.get("longueur_nom") or 0) > 32 else None
    forcee_libelle = modif.get("longueur_libelle") if (modif.get("longueur_libelle") or 0) > 60 else None
    if forcee_libelle:
        modif["longueur_libelle"] = 60
    m = _nommage(**{k: v for k, v in modif.items() if k != "modeles"})
    m["modeles"] = {**m["modeles"], **modif.get("modeles", {})}
    with unittest.mock.patch.object(nommage, "LONGUEUR_NOM", (8, 128) if forcee else nommage.LONGUEUR_NOM):
        if forcee:
            m["longueur_nom"] = forcee
        brique = nommage.controler(m)
    if forcee_libelle:                                  # plafond du libellé : 60 depuis le 08/12 (idem ci-dessus)
        brique["longueur_libelle"] = forcee_libelle
    contenu["ouvrage"]["standard"]["briques"]["nommage"] = {"ident": "nommage-client", "nom": "Nommage client",
                                                            **brique}
    if forcee:
        contenu["ouvrage"]["standard"]["briques"]["nommage"]["longueur_nom"] = forcee
    chemin = os.path.join(dossier, f"{nom}.ouvrage.json")
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(contenu, f, ensure_ascii=False)
    s = Session()
    s.ouvrir(chemin)
    return s


class TestNommageDuStandard(AvecDossier):
    def test_noms_selon_le_gabarit(self):
        s = _ouvrage_client(self.tmp.name, separateur="", prefixes={"familles": {"TS": "DI", "TM": "AI"},
                                                                      "points": {"ET": "I"}})
        noms = {v.nom for v in s.variables()}
        self.assertTrue(noms and all(not n.startswith(("TS_", "TM_")) for n in noms))
        self.assertTrue(any(n.startswith("DI") for n in noms))
        self.assertTrue(all("_" not in p.nom or "_" in p.nom.split(p.nom[:1], 1)[1] for p in s.points()))
        self.assertTrue(any(p.nom.startswith("I") and not p.nom.startswith("I_") for p in s.points()))
        # la variable d'échange portée par une E/S garde le nom de l'E/S selon le même gabarit
        lies = [v for v in s.variables() if v.nom_es]
        self.assertTrue(lies and {v.nom_es for v in lies} <= {p.nom for p in s.points()})

    def test_longueur_du_standard_et_libelle(self):
        long = _ouvrage_client(self.tmp.name, "long", longueur_nom=48, longueur_libelle=100, **LONGS)
        a = [x for x in long.anomalies() if x.code in ("R-NOM-01", "R-VAR-10")]
        self.assertEqual(a, [])                    # noms de 33 à 48 et libellé de 94 : permis par le standard
        self.assertTrue(any(len(v.nom) > 32 for v in long.variables()))
        court = _ouvrage_client(self.tmp.name, "court", longueur_nom=48, longueur_libelle=30, **LONGS)
        court.ouvrage.standard["briques"]["nommage"]["longueur_nom"] = 32      # standard plus court que ces noms
        codes = {x.code for x in court.anomalies()}
        self.assertIn("R-NOM-01", codes)
        r = next(x for x in court.anomalies() if x.code == "R-VAR-10")
        self.assertIn("30 au plus, longueur fixée par le standard", r.message)

    def test_control_expert_refuse_avec_la_limite_de_la_cible(self):
        s = _ouvrage_client(self.tmp.name, longueur_nom=48, **LONGS)
        from genvar.session import RegleMetier
        with self.assertRaises(RegleMetier) as ctx:
            s.exporter_xsy(os.path.join(self.tmp.name, "x.xsy"))
        message = str(ctx.exception)
        for attendu in ("limite de la cible Control Expert", "32 caractères", "distincte de la longueur fixée par le "
                        "standard de l'ouvrage (48)", "Aucun nom n'est tronqué", "TELESIGN_XTSTRV01PM01_SUPERVISION_"):
            self.assertIn(attendu, message)
        self.assertFalse(os.path.exists(os.path.join(self.tmp.name, "x.xsy")))

    def test_saisie_d_un_libelle_et_d_une_es_selon_le_standard(self):
        from genvar.session import RegleMetier
        s = _ouvrage_client(self.tmp.name, longueur_libelle=20)
        v = s.variables()[0]
        with self.assertRaises(RegleMetier) as ctx:
            s.definir_textes(v.ident_eq, v.cle, libelle="L" * 21)
        self.assertIn("20 caractères au plus", str(ctx.exception))
        s = _ouvrage_client(self.tmp.name, "es", separateur="", casse="minuscules")
        eq = s.ouvrage.equipements[0]
        cle = s.ajouter_es(eq.ident, "ET", "ESSAI", "E/S d'essai")
        p = next(p for p in s.points() if p.cle == cle)
        self.assertEqual(p.nom, f"et{s.ouvrage.repere_nom(eq).lower()}essai")


class TestCiblesSignalees(AvecDossier):
    def test_topkapi_avertit_sans_changer_le_fichier(self):
        from genvar.session import Session
        chemin = os.path.join(self.tmp.name, "long.ouvrage.json")
        with open(chemin, "w", encoding="utf-8") as f:
            json.dump(variantes_o2()["libelle_long"], f, ensure_ascii=False)
        s = Session()
        s.ouvrir(chemin)
        s.exporter_topkapi(os.path.join(self.tmp.name, "t.zip"))
        texte = " ".join(s.avertissements_export)
        self.assertIn("limite de la cible TOPKAPI (40 caractères)", texte)
        self.assertIn("raccourcis à 60", texte)
        self.assertIn("TS_RV01PM01_XLONG (94)", texte)
        with zipfile.ZipFile(os.path.join(self.tmp.name, "t.zip")) as z:
            self.assertNotIn("avertissement", z.read("LISEZ-MOI_export_TOPKAPI.txt").decode("utf-8").lower())

    def test_export_sans_depassement_sans_avertissement(self):
        from genvar.session import Session
        chemin = os.path.join(self.tmp.name, "ex.ouvrage.json")
        with open(chemin, "w", encoding="utf-8") as f:
            json.dump(variantes_o2()["exemple"], f, ensure_ascii=False)
        s = Session()
        s.ouvrir(chemin)
        s.exporter_topkapi(os.path.join(self.tmp.name, "t.zip"))
        self.assertEqual(s.avertissements_export, [])

    def test_avertissements_transmis_a_l_interface(self):
        from genvar import projets
        from sorep_web.serveur import Application
        os.makedirs(projets.repertoire(), exist_ok=True)
        chemin = os.path.join(projets.repertoire(), "long.ouvrage.json")
        with open(chemin, "w", encoding="utf-8") as f:
            json.dump(variantes_o2()["libelle_long"], f, ensure_ascii=False)
        app = Application()
        app.ouvrir({"chemin": chemin})
        app.exporter({"quoi": "topkapi"})
        self.assertTrue(app.s.avertissements_export)
        app.exporter({"quoi": "variables"})
        self.assertEqual(app.s.avertissements_export, [])          # remis à zéro à chaque export
        serveur = (RACINE / "sorep_web" / "serveur.py").read_text(encoding="utf-8")
        js = (RACINE / "sorep_web" / "static" / "app.js").read_text(encoding="utf-8")
        self.assertIn('"X-OGIAS-Avertissements"', serveur)
        self.assertIn('r.headers.get("X-OGIAS-Avertissements")', js)

    def test_limites_des_cibles_distinctes_du_standard(self):
        from genvar import cibles, modele, nommage
        self.assertEqual((cibles.NOM_MAX_CONTROL_EXPERT, cibles.LIBELLE_MAX_TOPKAPI), (32, 40))
        self.assertEqual(cibles.refus_control_expert(["A" * 32], 48), "")
        self.assertIn("égale à celle du standard", cibles.refus_control_expert(["A" * 33], 32))
        self.assertEqual(modele.LONGUEUR_MAX_NOM, nommage.NOMMAGE_EXEMPLE["longueur_nom"])


class TestStandardsEtBibliotheque(AvecDossier):
    def test_standard_livre_et_brique_d_exemple(self):
        from genvar import nommage, standards
        s = standards.trouver(standards.IDENT_INITIAL)
        self.assertEqual(s["briques"]["nommage"]["ident"], nommage.IDENT_EXEMPLE)
        self.assertIn(nommage.IDENT_EXEMPLE, standards.IDENTS_SOCLE)
        self.assertIn("exemple", standards.NOMS_EXEMPLE["nommage"].lower())

    def test_fichier_d_avant_o2_lu_sans_ecriture(self):
        from genvar import nommage, standards
        initial = standards.standard_initial()
        del initial["briques"]["nommage"]
        biblio = {f: [copy.deepcopy(initial["briques"][f])] for f in ("charte", "adressage", "outils")}
        os.makedirs(os.path.dirname(standards.chemin()), exist_ok=True)
        with open(standards.chemin(), "w", encoding="utf-8") as f:
            json.dump({"version": 2, "standards": [initial], "bibliotheque": biblio}, f, ensure_ascii=False)
        avant = Path(standards.chemin()).read_bytes()
        self.assertEqual([b["ident"] for b in standards.bibliotheque()["nommage"]], [nommage.IDENT_EXEMPLE])
        self.assertNotIn("nommage", standards.trouver(standards.IDENT_INITIAL)["briques"])
        self.assertEqual(Path(standards.chemin()).read_bytes(), avant)
        # nouvelle version : le nommage d'exemple implicite ne compte pas comme un changement
        from genvar.session import RegleMetier
        with self.assertRaises(RegleMetier):
            standards.reviser_standard(standards.IDENT_INITIAL, {}, None, "Aucun changement réel")
        self.assertEqual(standards.emplois_briques()[f"nommage:{nommage.IDENT_EXEMPLE}"], 1)

    def test_brique_creee_choisie_et_copiee_dans_l_ouvrage(self):
        from genvar import nommage, standards
        from tests.test_coherence import nouvelle
        m = _nommage(separateur="", prefixes={"familles": {"TS": "DI"}})
        b, alertes = standards.creer_brique("nommage", "Nommage client B", m)
        self.assertEqual(alertes, [])
        s = standards.creer_standard("Client B", "", {"adressage": "adressage-defaut", "outils": "outils-topkapi",
                                                       "nommage": b["ident"]})
        session = nouvelle()
        standards.appliquer(session, s)
        self.assertEqual(nommage.de_ouvrage(session.ouvrage)["prefixes"]["familles"], {"TS": "DI"})
        self.assertIn("Nommage des variables", " ".join(
            standards.ecarts(session.ouvrage, standards.trouver(standards.IDENT_INITIAL)["briques"])))
        from genvar.session import RegleMetier
        with self.assertRaises(RegleMetier) as ctx:
            standards.creer_brique("nommage", "Nommage invalide", _nommage(casse="titre"))
        self.assertIn("Casse", str(ctx.exception))

    def test_appliquer_un_autre_nommage_a_un_ouvrage_equipe_refuse(self):
        from genvar import standards
        from sorep_web.serveur import Application
        b, _ = standards.creer_brique("nommage", "Nommage client C", _nommage(separateur=""))
        autre = standards.creer_standard("Client C", "", {"adressage": "adressage-defaut", "outils": "outils-topkapi",
                                                           "nommage": b["ident"]})
        from genvar import projets
        os.makedirs(projets.repertoire(), exist_ok=True)
        chemin = os.path.join(projets.repertoire(), "exemple.ouvrage.json")
        Path(chemin).write_bytes(EXEMPLE.read_bytes())
        app = Application()
        app.ouvrir({"chemin": chemin})
        from genvar.session import RegleMetier
        with self.assertRaises(RegleMetier) as ctx:
            app.appliquer_standard({"ident": autre["ident"]})
        self.assertIn("renommerait ses variables", str(ctx.exception))

    def test_interface_et_apercu(self):
        from sorep_web.serveur import Application
        app = Application()
        d = app.standards_web({})
        self.assertIn("nommage", d["familles"])
        self.assertIn("point", d["nommage_meta"]["jetons_permis"]["es"])
        self.assertEqual(d["bibliotheque"]["nommage"][0]["apercu"]["echange"], "TS_RV0111PM01_DEF")
        self.assertIn("champ inconnu", app.apercu_nommage({"nommage": {"modeles": {"echange": "{x}"}}})["erreur"])
        js = (RACINE / "sorep_web" / "static" / "app.js").read_text(encoding="utf-8")
        for attendu in ("function modaleNommage", "/api/standards/nommage-apercu", '"#std-nommage"', "charte-longueur-max"):
            self.assertIn(attendu, js)


class TestCodificationDesEquipements(AvecDossier):
    def test_sous_ensemble_et_longueur_du_repere_par_la_charte(self):
        from genvar import charte
        from genvar.session import RegleMetier
        c = copy.deepcopy(charte.CHARTE_OGIAS)
        c["equipement"] = [{"type": "sous_ensemble", "longueur": 3}, {"type": "equipement"}]
        n = charte.controler(c)
        self.assertEqual(n["equipement"][0]["longueur"], 3)
        self.assertNotIn("longueur_max_repere", n)                   # défaut : clé absente, comme avant
        self.assertEqual(charte.exemple(n)["equipement"], "XTSTRV01000PM01")
        self.assertEqual(charte.motif_sous_ensemble(n), "[A-Z0-9]{3}")
        self.assertEqual(charte.motif_sous_ensemble(None), charte.SOUS_ENSEMBLE)
        with self.assertRaises(RegleMetier) as ctx:
            charte.controler({**c, "longueur_max_repere": 12})
        self.assertIn("12 caractères au plus", str(ctx.exception))
        self.assertEqual(charte.controler({**c, "longueur_max_repere": 20})["longueur_max_repere"], 20)
        for mauvais, attendu in (({"type": "sous_ensemble", "longueur": 5}, "de 1 à 4"),):
            with self.assertRaises(RegleMetier) as ctx:
                charte.controler({**c, "equipement": [mauvais, {"type": "equipement"}]})
            self.assertIn(attendu, str(ctx.exception))
        with self.assertRaises(RegleMetier):
            charte.controler({**c, "longueur_max_repere": 100})

    def test_charte_d_exemple_inchangee(self):
        from genvar import charte
        self.assertEqual(charte.controler(charte.CHARTE_OGIAS), charte.CHARTE_OGIAS)
        self.assertEqual(charte.longueur_max_repere(charte.CHARTE_OGIAS), 32)


if __name__ == "__main__":
    unittest.main()
