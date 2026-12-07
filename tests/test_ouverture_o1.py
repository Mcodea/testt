"""Lot O1 (07/12/2026) : OGIAS est un outil OUVERT, indépendant des clients (docs/AUDIT_OUVERTURE.md).

- installation neuve : aucun lieu d'un client, un seul lieu fictif d'exemple, rien d'écrit à la lecture ;
- installation existante : ses lieux ne changent jamais (fichier enregistré intact ; liste historique conservée si des
  ouvrages emploient ses codes alors que la liste n'avait jamais été enregistrée) ;
- standard livré nommé « Exemple OGIAS » (identifiant technique inchangé), renommage d'affichage seulement s'il porte
  encore les noms d'origine ;
- ouvrages anciens : sorties identiques à l'octet (empreintes relevées sur le commit 7b65850, avant le lot) ;
- non-régression : aucune donnée ni formulation propre à un client dans les fichiers statiques de l'interface et les
  données livrées, hors liste blanche justifiée.
"""
import copy
import dataclasses
import hashlib
import json
import os
import re
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

from genvar import codification, projets, standards
from genvar.modele import Ouvrage
from sorep_web import referentiel_ouvrage as ref
from sorep_web.serveur import Application

RACINE = Path(__file__).resolve().parents[1]
EXEMPLE = RACINE / "exemples" / "OGIAS_exemple_XTSTRV01.ouvrage.json"
CODES_CLIENT = {x["code"] for x in ref.COMMUNES_HISTORIQUES} | set(ref.ANCIENS_CODES)


class AvecDossier(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.env = patch.dict(os.environ, {"SOREP_DATA_DIR": self.tmp.name})
        self.env.start()

    def tearDown(self):
        self.env.stop()
        self.tmp.cleanup()

    def ouvrage(self, lieu, dossier=None):
        o = Ouvrage(lieu=lieu, code_ouvrage="RV")
        o.numero_ouvrage = "01"
        chemin = projets.nom_libre(f"{lieu}RV01", dossier or projets.repertoire())
        Path(chemin).parent.mkdir(parents=True, exist_ok=True)
        o.enregistrer(str(chemin))
        return chemin


class TestInstallationNeuve(AvecDossier):
    def test_aucun_lieu_client_un_seul_lieu_d_exemple_rien_d_ecrit(self):
        lieux = ref.lire()["lieux"]
        self.assertEqual(lieux, [ref.LIEU_EXEMPLE])
        self.assertEqual(lieux[0]["code"], "EXPL")
        self.assertIn("exemple", lieux[0]["libelle"].lower())
        self.assertFalse({x["code"] for x in lieux} & CODES_CLIENT)
        self.assertFalse({x["regie"] for x in lieux} & {"ESB", "RESO"})
        self.assertFalse(os.path.exists(ref.chemin()))           # la lecture n'écrit rien
        self.assertEqual(Application().listes_ouvrage({})["lieux"], [ref.LIEU_EXEMPLE])

    def test_lieu_d_exemple_utilisable_sans_etape_supplementaire(self):
        app = Application()
        app.nouveau({"mode": "Neuf"})
        app.fiche_ouvrage({"action": "creer", "identification": {
            "lieu": "EXPL", "code_ouvrage": "RV", "numero_ouvrage": "01", "libelle": "Ouvrage fictif",
            "automate": "", "localisation": "", "communication": "", "revision": "A"}})
        self.assertEqual(app.ouvrage({})["prefixe"], "EXPLRV01")
        self.assertEqual(app.s.ouvrage.standard["nom"], "Exemple OGIAS")
        # l'ouvrage enregistré fige la liste livrée : elle ne bascule jamais ensuite
        self.assertEqual(ref.lire()["lieux"], [ref.LIEU_EXEMPLE])
        self.assertTrue(os.path.exists(ref.chemin()))

    def test_aucune_exception_de_codification_d_un_client(self):
        self.assertEqual(codification.EXCEPTIONS, {})
        self.assertEqual(Application().lieu_proposition({"nom": "Cachan"})["origine"], "")

    def test_regroupement_libre_et_valeurs_historiques_acceptees(self):
        for regie, attendu in (("Exploitant A", "EXPLOITANT A"), ("", "AUTRE"), ("esb", "ESB")):
            with self.subTest(regie=regie):
                code = "Q" + str(len(ref.lire()["lieux"])).zfill(3)
                r = ref.modifier("ajouter", "lieux", code, "Lieu " + code, regie=regie)
                self.assertEqual(next(x for x in r["lieux"] if x["code"] == code)["regie"], attendu)


class TestInstallationExistante(AvecDossier):
    def ecrire(self, contenu):
        os.makedirs(os.path.dirname(ref.chemin()), exist_ok=True)
        with open(ref.chemin(), "w", encoding="utf-8") as f:
            json.dump(contenu, f, ensure_ascii=False, indent=2)
            f.write("\n")
        return Path(ref.chemin()).read_bytes()

    def test_fichier_enregistre_jamais_modifie(self):
        lieux = copy.deepcopy(ref.COMMUNES_HISTORIQUES) + [{"code": "PRIV", "libelle": "Lieu propre", "regie": "AUTRE"}]
        avant = self.ecrire({**copy.deepcopy(ref.DEFAUT), "lieux": lieux})
        for _ in range(2):
            self.assertEqual(ref.lire()["lieux"], lieux)
        self.assertEqual(Path(ref.chemin()).read_bytes(), avant)  # octet pour octet
        self.assertNotIn("EXPL", {x["code"] for x in ref.lire()["lieux"]})

    def test_fichier_sans_liste_de_lieux_garde_la_liste_historique(self):
        contenu = copy.deepcopy(ref.DEFAUT)
        del contenu["lieux"]
        self.ecrire(contenu)
        self.assertEqual(ref.lire()["lieux"], ref.COMMUNES_HISTORIQUES)

    def test_liste_jamais_enregistree_mais_codes_historiques_employes(self):
        chemin = self.ouvrage("ATMS")
        self.assertFalse(os.path.exists(ref.chemin()))
        self.assertEqual(ref.lire()["lieux"], ref.COMMUNES_HISTORIQUES)
        self.assertTrue(os.path.exists(ref.chemin()))            # figée : ne bascule plus jamais
        projets.supprimer(str(chemin))
        os.remove(projets.lister_corbeille()[0].chemin)
        self.assertEqual(ref.lire()["lieux"], ref.COMMUNES_HISTORIQUES)

    def test_ouvrage_historique_en_corbeille_compte_aussi(self):
        chemin = self.ouvrage("MORG")                            # ancien code du 6 novembre
        projets.supprimer(str(chemin))
        self.assertEqual(projets.lister(), [])
        self.assertEqual(ref.lire()["lieux"], ref.COMMUNES_HISTORIQUES)

    def test_ouvrages_sans_code_historique_prennent_l_exemple(self):
        self.ouvrage("XTST")
        self.assertEqual(ref.lire()["lieux"], [ref.LIEU_EXEMPLE])
        self.assertTrue(os.path.exists(ref.chemin()))

    def test_ancien_ouvrage_relisible_et_lieu_conserve(self):
        chemin = self.ouvrage("ATMS")
        app = Application()
        app.ouvrir({"chemin": str(chemin)})
        self.assertEqual(app.ouvrage({})["identification"]["lieu"], "ATMS")


class TestStandardExemple(AvecDossier):
    def test_standard_livre_nomme_exemple(self):
        s = standards.trouver(standards.IDENT_INITIAL)
        self.assertEqual((s["ident"], s["nom"]), ("standard-initial", "Exemple OGIAS"))
        self.assertIn("exemple", s["description"].lower())
        self.assertIn("copier et adapter", s["description"])
        self.assertEqual({b["nom"] for b in s["briques"].values()} & set(standards.ANCIENS_NOMS_EXEMPLE.values()), set())
        self.assertTrue(all("exemple" in standards.NOMS_EXEMPLE[f].lower() for f in standards.CHOISISSABLES))

    def fichier_ancien(self, **modif):
        initial = standards.standard_initial()
        initial.update({"nom": standards.ANCIEN_NOM_EXEMPLE, "description": standards.ANCIENNE_DESCRIPTION_EXEMPLE, **modif})
        for fam, nom in standards.ANCIENS_NOMS_EXEMPLE.items():
            initial["briques"][fam]["nom"] = nom
        biblio = {fam: [copy.deepcopy(initial["briques"][fam])] for fam in standards.CHOISISSABLES}
        os.makedirs(os.path.dirname(standards.chemin()), exist_ok=True)
        with open(standards.chemin(), "w", encoding="utf-8") as f:
            json.dump({"version": 2, "standards": [initial], "bibliotheque": biblio}, f, ensure_ascii=False)
        return Path(standards.chemin()).read_bytes()

    def test_installation_existante_renommee_a_l_affichage_sans_ecriture(self):
        avant = self.fichier_ancien()
        s = standards.trouver(standards.IDENT_INITIAL)
        self.assertEqual((s["nom"], s["description"]), (standards.NOM_EXEMPLE, standards.DESCRIPTION_EXEMPLE))
        self.assertEqual(s["briques"]["charte"]["nom"], standards.NOMS_EXEMPLE["charte"])
        self.assertEqual(standards.bibliotheque()["adressage"][0]["nom"], standards.NOMS_EXEMPLE["adressage"])
        self.assertEqual(s["briques"]["charte"]["ident"], "charte-ogias")         # identifiants inchangés
        self.assertEqual(Path(standards.chemin()).read_bytes(), avant)           # lecture : rien d'écrit

    def test_description_choisie_par_l_utilisateur_conservee(self):
        self.fichier_ancien(description="Notre standard maison")
        s = standards.trouver(standards.IDENT_INITIAL)
        self.assertEqual((s["nom"], s["description"]), (standards.NOM_EXEMPLE, "Notre standard maison"))

    def test_ouvrage_cree_avant_garde_sa_reference(self):
        o = Ouvrage.ouvrir(str(EXEMPLE))
        ref_avant = copy.deepcopy(o.standard)
        self.fichier_ancien()
        self.assertEqual(Ouvrage.ouvrir(str(EXEMPLE)).standard, ref_avant)


# --- Ouvrages anciens : sorties identiques à l'octet ------------------------------------------------------------
def _variantes():
    """Trois ouvrages anciens : l'exemple livré, un ouvrage historique (sous-ensemble dans le repère, lieu dans le nom,
    lieu d'une installation existante) et un ouvrage au format compact « 12 »."""
    base = json.loads(EXEMPLE.read_text(encoding="utf-8"))
    historique = copy.deepcopy(base)
    historique["ouvrage"].update(lieu="ATMS", numero_ouvrage="", format_repere="", lieu_dans_le_nom=True, standard={})
    compact = copy.deepcopy(base)
    compact["ouvrage"].update(lieu="MRGS", format_repere="12", lieu_dans_le_nom=False)
    return {"exemple": base, "historique": historique, "compact": compact}


def empreintes(dossier):
    """SHA-256 des sorties du moteur pour chaque variante : variables, E/S, variables internes, contrôles, XSY, TXT."""
    from genvar.export_xsy import contenu_xsy, exporter_txt
    from genvar.modele import controler
    from genvar.session import Session
    sortie = {}
    for nom, contenu in _variantes().items():
        chemin = os.path.join(dossier, f"{nom}.ouvrage.json")
        with open(chemin, "w", encoding="utf-8") as f:
            json.dump(contenu, f, ensure_ascii=False)
        s = Session()
        s.ouvrir(chemin)
        variables, points, internes = s.variables_export(), s.points(), s.variables_internes()
        xsy, _ = contenu_xsy(s.ouvrage, variables, points, internes=internes, maintenant=datetime(2026, 12, 7, 12, 0, 0))
        txt = os.path.join(dossier, f"{nom}.txt")
        exporter_txt(txt, s.ouvrage, variables, points)
        assert variables and points, nom                       # l'empreinte porte bien sur des sorties
        donnees = {"nombre": [len(variables), len(points), len(internes)], "variables": [dataclasses.asdict(v) for v in variables],
                   "points": [dataclasses.asdict(p) for p in points],
                   "internes": [dataclasses.asdict(x) for x in internes],
                   "controles": [dataclasses.asdict(a) for a in controler(s.ouvrage, s.catalogue)],
                   "reperes": [s.ouvrage.repere(e) for e in s.ouvrage.equipements],
                   "xsy": re.sub(r"OGIAS V[0-9.]+", "OGIAS V", xsy),
                   "txt": Path(txt).read_text(encoding="utf-8")}
        sortie[nom] = hashlib.sha256(json.dumps(donnees, ensure_ascii=False, sort_keys=True,
                                                default=str).encode("utf-8")).hexdigest()
    return sortie


# Relevées sur le commit 7b65850 (avant le lot O1) avec la fonction ci-dessus.
EMPREINTES_AVANT_O1 = {"exemple": "f287c2f8b715e99eb4769b53600e24f8ff00cd74da7bc61dbb1fb41ede28139b",
                       "historique": "5afac03224bbeb7cb8b9732932f391e6642a1e0c4f4557969c5fa64423be46d6",
                       "compact": "fa614e0cc98fb49da05eb754c4c9672381aa621b11922cfd3a685be88e3f14c3"}


class TestOuvragesAnciensIdentiques(AvecDossier):
    def test_sorties_identiques_a_l_octet(self):
        self.assertEqual(empreintes(self.tmp.name), EMPREINTES_AVANT_O1)


# --- Non-régression : aucun défaut client dans l'interface et les données livrées ------------------------------
MOTIFS_CLIENT = re.compile(r"\bESB\b|\bRESO\b|SOREP|Athis|Morangis|Cachan|Arcueil|Ivry|Orly|Villejuif|Vitry|Gentilly|"
                           r"Fresnes|Kremlin|Chevilly|Savigny|Paray|Villeneuve|[Rr]égie|Seine|Bièvre|\bATMS\b|\bMRGS\b")
FICHIERS_CONTROLES = sorted([*(RACINE / "sorep_web" / "static").glob("*.js"), *(RACINE / "sorep_web" / "static").glob("*.html"),
                             *(RACINE / "sorep_web" / "static").glob("*.css"), *(RACINE / "genvar" / "data").glob("*.json"),
                             RACINE / "genvar" / "__init__.py", RACINE / "genvar" / "charte.py",
                             RACINE / "genvar" / "codification.py", RACINE / "genvar" / "standards.py",
                             RACINE / "sorep_web" / "serveur.py", RACINE / "REGLES_DE_NOMMAGE.md"])
# Liste blanche justifiée : (fichier relatif, motif exact) toléré.
LISTE_BLANCHE = {
    # Remarques du référentiel d'exemple livré : « SOREP » y désigne le système de supervision qui élabore l'information
    # (paragraphe de la source d'origine). Modifier le catalogue changerait les données livrées et leur empreinte ;
    # à reformuler lors de la refonte du référentiel d'exemple (docs/AUDIT_OUVERTURE.md, élément R-6).
    ("genvar/data/catalogue_defaut.json", "SOREP"),
}


class TestAucunDefautClient(unittest.TestCase):
    def test_fichiers_statiques_et_donnees_livrees(self):
        trouves = []
        for f in FICHIERS_CONTROLES:
            rel = f.relative_to(RACINE).as_posix()
            for n, ligne in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
                for m in MOTIFS_CLIENT.finditer(ligne):
                    if (rel, m.group(0)) not in LISTE_BLANCHE:
                        trouves.append(f"{rel}:{n} {m.group(0)}")
        self.assertEqual(trouves, [])

    def test_liste_historique_isolee_dans_le_module_de_compatibilite(self):
        texte = (RACINE / "sorep_web" / "referentiel_ouvrage.py").read_text(encoding="utf-8")
        self.assertIn("COMPATIBILITÉ SEULEMENT", texte)
        self.assertNotIn("COMMUNES_HISTORIQUES", texte.split("DEFAUT = {", 1)[1].split("}", 1)[0])

    def test_dossier_de_donnees_historique_conserve(self):
        from genvar import chemins
        with patch.dict(os.environ, {"SOREP_DATA_DIR": ""}), tempfile.TemporaryDirectory() as base, \
                patch.dict(os.environ, {"XDG_DATA_HOME": base, "LOCALAPPDATA": base}):
            self.assertTrue(chemins.dossier_donnees().replace("\\", "/").endswith("SOREP/GenerateurVariables_Atelier"))


if __name__ == "__main__":
    unittest.main()
