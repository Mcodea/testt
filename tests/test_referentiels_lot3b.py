"""Lot 3b du référentiel par client : politique de sélection des matériels (décision de l'utilisateur du 06/12/2026).

Quatre statuts par référentiel client (Préférée, Autorisée, Déconseillée, Interdite) ; tout est autorisé par défaut ;
politique versionnée avec le référentiel (brouillon, publication, révisions immuables, empreintes, packages) ;
compatibilité technique distincte de l'autorisation ; refus des seules NOUVELLES affectations ; ouvrages existants
conservés, régénérés et exportés à l'identique, écart signalé par R-MAT-01 ; isolation entre clients ; masquage =
préférence d'affichage locale sans effet. Aucun lien symbolique ni droit POSIX : tout tourne aussi sous Windows."""
import copy
import datetime
import hashlib
import json
import os
import tempfile
import unittest
from unittest import mock

from genvar import chemins, gammes_materiel as gm, materiel, packages, politique_materiel as pm, standards
from genvar.modele import Equipement
from genvar.referentiel_depot import Depot, editer, empreinte
from genvar.referentiels import ATELIER, SOCLE, Registre
from genvar.session import RegleMetier, Session

GAMME_X = {"code": "XS-1000", "nom": "Gamme XS-1000 (fictive)", "constructeur": "Fictif", "motifs": ["XS-1000"],
           "emplacements_cpu": 1, "racks": [{"reference": "RACK 8 (fictif)", "positions": 8}],
           "cartes": [{"reference": "DI 32 (fictif)", "nature": "ET", "voies": 32},
                      {"reference": "DQ 32 (fictif)", "nature": "ST", "voies": 32},
                      {"reference": "AI 8 (fictif)", "nature": "EA", "voies": 8},
                      {"reference": "AQ 4 (fictif)", "nature": "SA", "voies": 4}],
           "processeurs": [], "alimentations": []}


def octets(chemin):
    with open(chemin, "rb") as f:
        return f.read()


def instantane(dossier):
    """{chemin relatif: sha256} de tous les fichiers du dossier."""
    sortie = {}
    for racine, _, fichiers in os.walk(dossier):
        for nom in fichiers:
            f = os.path.join(racine, nom)
            sortie[os.path.relpath(f, dossier).replace("\\", "/")] = hashlib.sha256(octets(f)).hexdigest()
    return sortie


def publier(depot, regles=(), signal=None, motif="Politique de sélection"):
    """Brouillon → règles [(gamme, statut, motif, référence)] (+ information de LT.TS_B) → validation → publication."""
    depot.creer_brouillon("essai")
    for gamme, statut, texte, reference in regles:
        pm.modifier_brouillon(depot, gamme, statut, texte, reference)
    if signal:
        donnees, _ = editer(depot.brouillon()["donnees"], "modifier_signal", "LT.TS_B", {"information": signal})
        depot.remplacer_donnees(donnees, "signal")
    v = depot.valider("essai")
    return depot.publier(motif, v["empreinte_validee"], "essai")["revision"]


class Base(unittest.TestCase):
    def setUp(self):
        self.ancien = os.environ.get("SOREP_DATA_DIR")
        self._dossier = tempfile.TemporaryDirectory(prefix="ogias-lot3b-")
        self.dossier = self._dossier.name
        os.environ["SOREP_DATA_DIR"] = self.dossier
        materiel._CACHE.clear()

    def tearDown(self):
        materiel._CACHE.clear()
        self._dossier.cleanup()
        if self.ancien is None:
            os.environ.pop("SOREP_DATA_DIR", None)
        else:
            os.environ["SOREP_DATA_DIR"] = self.ancien

    def client(self, nom):
        reg = Registre()
        ident = reg.creer_par_copie(nom, SOCLE, client=nom)["ident"]
        return ident, reg.depot_de(ident)

    def session(self, ident, automate="Sch - M340", numero="01", equipements=True):
        """Ouvrage créé sur le référentiel `ident` (automate choisi avant le rattachement), enregistré."""
        s = Session()
        s.nouveau(False)
        s.definir("lieu", "XTST")
        s.definir("code_ouvrage", "RV")
        s.ouvrage.numero_ouvrage = numero
        s.ouvrage.automate = automate
        s.lier_referentiel(ident)
        s.ajouter_sous_ensemble("00")
        if equipements:
            s.ajouter_equipement(Equipement("00", "LT", "01"))
        s.enregistrer(os.path.join(chemins.dossier_projets(), f"XTSTRV{numero}.ouvrage.json"))
        return s

    def application(self, ident, automate):
        """Ouvrage complet créé par l'interface (standard du référentiel `ident`), matériel appliqué, E/S implantées."""
        from sorep_web.serveur import Application
        st = standards.creer_standard(f"Standard {ident[:6]}", "", {"charte": "charte-ogias",
                                      "adressage": "adressage-defaut", "outils": "outils-topkapi", "referentiel": ident})
        app = Application()
        app.nouveau({"mode": "Neuf"})
        app.listes_ouvrage_action({"action": "ajouter", "groupe": "lieux", "code": "XTST", "libelle": "Lieu fictif"})
        app.fiche_ouvrage({"action": "creer", "standard": st["ident"], "identification": {
            "lieu": "XTST", "code_ouvrage": "RV", "numero_ouvrage": "36", "libelle": "Essai lot 3b",
            "automate": automate, "revision": "A"}})
        for t, n in (("PM", "01"), ("LT", "03")):
            i = app.ajouter_equipement({"type": t, "numero": n, "se": "00"})["ident"]
            app.decider_proposition({"ident_eq": i, "decision": "retenir"})
        app.s.valider_contenu_es([(p.ident_eq, p.cle) for p in app.s.points()])
        app.s.appliquer_materiel()
        app.s.implanter_es()
        app.s.enregistrer()
        return app, st


# ====================================================================== 1. défaut : tout autorisé, octets inchangés
class TestDefaut(Base):
    def test_sans_politique_tout_est_autorise_et_rien_n_est_ecrit(self):
        a, dep = self.client("Client A")
        avant = instantane(self.dossier)
        s = self.session(a, equipements=False)
        avant_ouvrage = instantane(self.dossier)
        sel = s.selection_gammes(["Sch - M340", "Sch - Premium TSX57"])
        codes = [g["code"] for g in pm.gammes_compatibles(a)]
        self.assertEqual(sorted(sel["propositions"]), sorted(codes))
        self.assertTrue(all(g["statut"] == pm.AUTORISEE and g["compatible"] for g in sel["gammes"]))
        for code in codes:
            self.assertEqual(s.politique_gamme(code)["statut"], pm.AUTORISEE)
        self.assertEqual(s.politique_gamme("M340", "BMX DDI 1602")["statut"], pm.AUTORISEE)
        self.assertEqual(s.anomalies_politique(), [])
        self.assertEqual(s.prendre_avertissements_selection(), [])
        self.assertNotIn(pm.CLE, dep.publie()["modeles"])
        self.assertEqual(instantane(self.dossier), avant_ouvrage)          # lecture seule
        self.assertEqual({k: v for k, v in avant.items()}, {k: v for k, v in avant_ouvrage.items() if k in avant})

    def test_revision_existante_et_empreintes_inchangees(self):
        a, dep = self.client("Client A")
        r1 = octets(os.path.join(dep.dossier_revisions, "R0001.json"))
        tete = dep.head()["empreinte"]
        self.assertEqual(empreinte(dep.revision(1)["donnees"]), tete)
        dep.creer_brouillon("essai")
        pm.modifier_brouillon(dep, "M580", "interdite", "essai")
        self.assertNotEqual(empreinte(dep.brouillon()["donnees"]), tete)
        pm.modifier_brouillon(dep, "M580", "Autorisée")                      # retour au défaut : entrée retirée
        self.assertNotIn(pm.CLE, dep.brouillon()["donnees"]["modeles"])
        self.assertEqual(empreinte(dep.brouillon()["donnees"]), tete)       # contenu identique à l'octet près
        with self.assertRaisesRegex(ValueError, "identique"):
            dep.valider("essai")
        self.assertEqual(octets(os.path.join(dep.dossier_revisions, "R0001.json")), r1)

    def test_atelier_et_ouvrage_ancien_inchanges(self):
        atelier = Depot()
        s = self.session(ATELIER, equipements=False)
        f = s.chemin
        avant = octets(f)
        s2 = Session()
        s2.ouvrir(f)
        s2.selection_gammes()
        s2.anomalies_politique()
        self.assertFalse(s2.modifie)
        self.assertEqual(octets(f), avant)
        self.assertIsNone(pm.du_depot(atelier, "publie"))


# ====================================================================== 2. chaque statut
class TestStatuts(Base):
    def test_preferee_classee_en_premier_interdite_jamais_proposee(self):
        a, dep = self.client("Client A")
        publier(dep, [("S7-1500", "preferee", "", ""), ("M340", "deconseillee", "Fin de vie", ""),
                      ("M580", "interdite", "Standard 2027", "")])
        s = self.session(a)
        sel = s.selection_gammes(["Sch - M580", "Sch - M340", "Sie - S7-1500", "Sch - Premium TSX57"])
        self.assertEqual(sel["propositions"][0], "S7-1500")
        self.assertEqual(sel["propositions"][-1], "M340")                  # déconseillée : en fin de liste
        self.assertNotIn("M580", sel["propositions"])
        m580 = next(g for g in sel["gammes"] if g["code"] == "M580")
        self.assertEqual((m580["statut"], m580["selectionnable"], m580["motif"]), (pm.INTERDITE, False, "Standard 2027"))
        self.assertEqual(sel["gammes"][-1]["code"], "M580")
        self.assertEqual(sel["propositions_automates"], ["Sie - S7-1500", "Sch - M340"])
        premium = next(x for x in sel["automates"] if x["automate"] == "Sch - Premium TSX57")
        self.assertFalse(premium["compatible"])                            # autorisé mais non décrit : pas proposé
        self.assertEqual(sel["revision"], 2)

    def test_carte_preferee_retenue_par_defaut_dans_la_proposition(self):
        a, dep = self.client("Client A")
        publier(dep, [("M340", "preferee", "Stock client", "BMX DDI 3202K")])
        s = self.session(a)
        refs = s.selection_references()
        self.assertEqual(refs["gamme"], "M340")
        cartes = [r for r in refs["references"] if r["role"] == "carte"]
        self.assertEqual((cartes[0]["reference"], cartes[0]["statut"]), ("BMX DDI 3202K", pm.PREFEREE))
        config, ajout = s._config_avec_preferees()
        self.assertEqual(ajout, {"ET": "BMX DDI 3202K"})
        self.assertEqual(config["cartes"]["ET"], "BMX DDI 3202K")
        s.definir_config_materiel(cartes={"ET": "BMX DDI 1602"})          # choix explicite : il prime
        self.assertEqual(s._config_avec_preferees()[1], {})

    def test_deconseillee_selection_possible_avec_avertissement(self):
        a, dep = self.client("Client A")
        publier(dep, [("M580", "deconseillee", "Coût", ""), ("M340", "deconseillee", "", "BMX DDI 1602")])
        s = self.session(a)
        s.prendre_avertissements_selection()
        s.definir("automate", "Sch - M580")
        self.assertEqual(s.ouvrage.automate, "Sch - M580")
        avert = s.prendre_avertissements_selection()
        self.assertEqual(len(avert), 1)
        self.assertIn("déconseillée", avert[0])
        self.assertIn("Coût", avert[0])
        s.definir("automate", "Sch - M580 BMEP582040")                     # même gamme : pas une nouvelle affectation
        self.assertEqual(s.prendre_avertissements_selection(), [])
        s.definir("automate", "Sch - M340")
        s.ajouter_module(0, 2, "ET", 16, "BMX DDI 1602")
        self.assertIn("BMX DDI 1602", s.prendre_avertissements_selection()[0])
        anomalies = s.anomalies_politique()
        self.assertEqual([x.code for x in anomalies], ["R-MAT-01"])
        self.assertEqual(anomalies[0].niveau, "Alerte")

    def test_interdite_refusee_pour_une_nouvelle_affectation(self):
        a, dep = self.client("Client A")
        publier(dep, [("M580", "interdite", "Standard 2027", ""), ("M340", "interdite", "", "BMX DDI 1602"),
                      ("M340", "interdite", "", "BMX CPS 2000")])
        s = self.session(a)
        with self.assertRaisesRegex(RegleMetier, "interdite.*Standard 2027"):
            s.definir("automate", "Sch - M580")
        self.assertEqual(s.ouvrage.automate, "Sch - M340")                 # rien n'a changé
        with self.assertRaisesRegex(RegleMetier, "BMX DDI 1602.*interdite"):
            s.ajouter_module(0, 2, "ET", 16, "BMX DDI 1602")
        self.assertEqual(s.ouvrage.modules, [])
        with self.assertRaisesRegex(RegleMetier, "interdite"):
            s.definir_config_materiel(cartes={"ET": "BMX DDI 1602"})
        with self.assertRaisesRegex(RegleMetier, "BMX CPS 2000"):
            s.definir_config_materiel(alimentation="BMX CPS 2000")
        self.assertEqual(s.ouvrage.materiel_config, {})
        s.ajouter_module(0, 2, "ET", 32, "BMX DDI 3202K")                  # autorisée : possible
        cle = s.ouvrage.modules[0].cle
        with self.assertRaisesRegex(RegleMetier, "interdite"):
            s.modifier_module(cle, 0, 2, "ET", 16, "BMX DDI 1602")
        # création d'un ouvrage sur une gamme interdite : refusée au rattachement, rien n'est rattaché
        s2 = Session()
        s2.nouveau(False)
        s2.ouvrage.automate = "Sch - M580"
        with self.assertRaisesRegex(RegleMetier, "interdite"):
            s2.lier_referentiel(a)
        self.assertEqual(s2.ouvrage.referentiel, {})
        self.assertEqual(s2.referentiel_courant(), ATELIER)

    def test_interdite_refusee_par_l_interface_a_la_creation_et_avertissement_rendu(self):
        from sorep_web.serveur import Application
        a, dep = self.client("Client A")
        publier(dep, [("M580", "interdite", "", ""), ("M340", "deconseillee", "", "")])
        st = standards.creer_standard("Standard A", "", {"charte": "charte-ogias", "adressage": "adressage-defaut",
                                                         "outils": "outils-topkapi", "referentiel": a})
        app = Application()
        app.nouveau({"mode": "Neuf"})
        app.listes_ouvrage_action({"action": "ajouter", "groupe": "lieux", "code": "XTST", "libelle": "Lieu"})
        ident = {"lieu": "XTST", "code_ouvrage": "RV", "numero_ouvrage": "36", "libelle": "Essai", "revision": "A"}
        with self.assertRaisesRegex(RegleMetier, "interdite"):
            app.fiche_ouvrage({"action": "creer", "standard": st["ident"],
                               "identification": {**ident, "automate": "Sch - M580"}})
        self.assertEqual(os.listdir(chemins.dossier_projets()) if os.path.isdir(chemins.dossier_projets()) else [], [])
        r = app.fiche_ouvrage({"action": "creer", "standard": st["ident"],
                               "identification": {**ident, "automate": "Sch - M340"}})
        self.assertTrue(r["creation_confirmee"])
        self.assertIn("déconseillée", r["avertissements_politique"][0])
        with self.assertRaisesRegex(RegleMetier, "interdite"):
            app.identifier_selection({"champ": "automate", "valeur": "Sch - M580"})
        self.assertEqual(app.definir({"champ": "libelle", "valeur": "Autre"}), {})   # réponse d'avant inchangée


# ====================================================================== 3. ouvrage existant sur une gamme interdite
class TestOuvrageExistant(Base):
    def generer(self, s, dossier):
        """Toutes les générations comparables à l'octet (variables, E/S, XSY, TXT, nomenclature, liste HTML)."""
        sortie = {"variables": [v.__dict__ for v in s.variables()], "points": [p.__dict__ for p in s.points()],
                  "nomenclature": s.nomenclature_materiel(), "html": s.html_liste_es()}
        fige = mock.Mock(wraps=datetime)                  # horodatage de l'en-tête Control Expert figé
        fige.datetime.now.return_value = datetime.datetime(2026, 12, 6, 10, 0, 0)
        with mock.patch("genvar.formats_control_expert.datetime", fige):
            for nom, fonction in (("es.xsy", s.exporter_xsy_es), ("es.txt", s.exporter_txt_es)):
                f = os.path.join(dossier, nom)
                fonction(f)
                sortie[nom] = octets(f)
        return json.loads(json.dumps(sortie, default=lambda o: o.hex() if isinstance(o, bytes) else repr(o)))

    def test_rouverture_generation_export_identiques_alerte_seulement(self):
        a, dep = self.client("Client A")
        app, _ = self.application(a, "Sch - M580")
        s = app.s
        modules_avant = [m.__dict__ for m in s.ouvrage.modules]
        # le client interdit la gamme M580 et une carte en service (révision R0002), l'ouvrage adopte la révision
        publier(dep, [("M580", "interdite", "Standard 2027", ""), ("M580", "interdite", "", "BMX DDI 6402K")],
                signal="Niveau bas (client A)")
        s._recharger_referentiel()
        s.adopter_referentiel(["LT"])
        s.enregistrer()
        self.assertEqual(s.ouvrage.referentiel["revision"], 2)
        self.assertEqual(s.ouvrage.automate, "Sch - M580")                  # gamme et matériel conservés
        self.assertEqual([m.__dict__ for m in s.ouvrage.modules], modules_avant)
        f = s.chemin
        fichier = octets(f)
        with tempfile.TemporaryDirectory() as d1, tempfile.TemporaryDirectory() as d2:
            avec = self.generer(s, d1)
            with mock.patch.object(pm, "politique_de_session",
                                   lambda session: {"politique": None, "referentiel": a, "revision": 2, "source": ""}):
                sans = self.generer(s, d2)
            self.assertEqual(avec, sans)                                  # la politique n'entre dans aucune génération
        # rouverture : à l'identique, rien n'est réécrit, rien n'est refusé
        app.appeler("fermer", {})
        app.appeler("ouvrir", {"chemin": f})
        self.assertEqual(app.s.avertissement_ouverture, "")
        app.ouvrage({})
        app.materiel({})
        with tempfile.TemporaryDirectory() as d3:
            self.assertEqual(self.generer(app.s, d3), avec)
        self.assertEqual(octets(f), fichier)
        # contrôle qualité : alerte R-MAT-01 seulement, aucune erreur ajoutée, livrables inchangés
        r = app.recette_web({})
        mat = [c for c in r["controles"] if c["regle"] == "R-MAT-01"]
        self.assertEqual({c["niveau"] for c in mat}, {"Alerte"})
        self.assertEqual(len(mat), 2)
        self.assertIn("Standard 2027", mat[0]["message"])
        with mock.patch.object(pm, "politique_de_session",
                               lambda session: {"politique": None, "referentiel": a, "revision": 2, "source": ""}):
            r0 = app.recette_web({})
        self.assertEqual(r["erreurs"], r0["erreurs"])
        self.assertEqual(r["livrables"], r0["livrables"])
        self.assertEqual(octets(f), fichier)                                # la recette n'écrit rien
        # maintenance possible : une carte autorisée s'ajoute ; la gamme interdite ne se rechoisit pas
        libre = max(m.position for m in app.s.ouvrage.modules) + 1
        app.s.ajouter_module(0, libre, "ET", 32, "BMX DDI 3202K")
        app.s.definir("automate", "Sch - M580 BMEP582040")                  # même gamme : pas un changement
        app.s.definir("automate", "Sch - M340")
        with self.assertRaisesRegex(RegleMetier, "interdite"):
            app.s.definir("automate", "Sch - M580")

    def test_ouvrage_fige_sur_r1_non_affecte_par_r2(self):
        a, dep = self.client("Client A")
        s = self.session(a, automate="Sch - M340")
        self.assertEqual(s.ouvrage.referentiel["revision"], 1)
        publier(dep, [("M580", "interdite", "", "")])
        s2 = Session()
        s2.ouvrir(s.chemin)
        self.assertEqual(s2.politique_gamme("M580")["statut"], pm.AUTORISEE)
        self.assertEqual(s2.politique_gamme("M580")["source"], "révision R0001")
        s2.definir("automate", "Sch - M580")                                # permis : R0001 n'interdit rien
        self.assertEqual(s2.anomalies_politique(), [])
        # un nouvel ouvrage prend la révision publiée R0002 : interdit
        s3 = Session()
        s3.nouveau(False)
        s3.ouvrage.automate = "Sch - M580"
        with self.assertRaisesRegex(RegleMetier, "R0002"):
            s3.lier_referentiel(a)


# ====================================================================== 4. versionnement
class TestVersionnement(Base):
    def test_publiee_immuable_et_historique(self):
        a, dep = self.client("Client A")
        self.assertEqual(publier(dep, [("M580", "interdite", "Motif R2", "")]), 2)
        r2 = octets(os.path.join(dep.dossier_revisions, "R0002.json"))
        self.assertEqual(pm.statut_de(pm.du_depot(dep, 2), "M580")["statut"], pm.INTERDITE)
        self.assertEqual(pm.du_depot(dep, "publie"), pm.du_depot(dep, "R2"))
        # un nouveau brouillon change la politique : la révision publiée ne bouge pas
        dep.creer_brouillon("essai")
        pm.modifier_brouillon(dep, "M580", "preferee")
        self.assertEqual(pm.statut_de(pm.du_depot(dep, "brouillon"), "M580")["statut"], pm.PREFEREE)
        self.assertEqual(pm.statut_de(pm.du_depot(dep, "publie"), "M580")["statut"], pm.INTERDITE)
        self.assertEqual(octets(os.path.join(dep.dossier_revisions, "R0002.json")), r2)
        diff = [d for d in dep.differences() if d["objet"] == "politique de sélection"]
        self.assertEqual(diff[0]["champs"]["statut"], [pm.INTERDITE, pm.PREFEREE])
        v = dep.valider("essai")
        dep.publier("R3", v["empreinte_validee"], "essai")
        self.assertEqual(octets(os.path.join(dep.dossier_revisions, "R0002.json")), r2)
        self.assertEqual(dep.verifier_revisions(), [])
        self.assertEqual(pm.statut_de(pm.du_depot(dep, 2), "M580")["statut"], pm.INTERDITE)
        self.assertEqual(pm.statut_de(pm.du_depot(dep, 3), "M580")["statut"], pm.PREFEREE)
        journal = [e["action"] for e in dep.journal()]
        self.assertEqual(journal.count("publication"), 2)

    def test_restauration_d_une_revision_reprend_sa_politique(self):
        a, dep = self.client("Client A")
        publier(dep, [("M580", "interdite", "", "")])
        publier(dep, [("M580", "autorisee", "", ""), ("M340", "preferee", "", "")])
        dep.restaurer_en_brouillon(2)
        pol = pm.du_depot(dep, "brouillon")
        self.assertEqual(pm.statut_de(pol, "M580")["statut"], pm.INTERDITE)
        self.assertEqual(pm.statut_de(pol, "M340")["statut"], pm.AUTORISEE)

    def test_excel_du_referentiel_conserve_la_politique(self):
        from genvar import referentiel_excel as rx
        a, dep = self.client("Client A")
        publier(dep, [("M580", "interdite", "", "")])
        dep.creer_brouillon("essai")
        cat, ref = Depot.objets(dep.brouillon()["donnees"])
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "ref.xlsx")
            rx.exporter(cat, ref, f, "Brouillon")
            nouveau, lect, _ = rx.lire(f)
            rx.controler(nouveau, rx.etat(cat, ref), lect)
            _, ref2 = rx.construire(nouveau, cat, ref)
        self.assertEqual(ref2[pm.CLE], ref[pm.CLE])


# ====================================================================== 5. isolation
class TestIsolation(Base):
    def test_deux_clients_independants(self):
        a, dep_a = self.client("Client A")
        b, dep_b = self.client("Client B")
        avant_b = instantane(os.path.dirname(dep_b.f_head))
        publier(dep_a, [("M580", "interdite", "", "")])
        self.assertEqual(instantane(os.path.dirname(dep_b.f_head)), avant_b)
        self.assertIsNone(pm.du_depot(dep_b, "publie"))
        self.assertIsNone(pm.du_depot(Depot(), "publie"))
        sb = self.session(b, automate="Sch - M580", numero="02")              # permis chez B
        self.assertEqual(sb.politique_gamme("M580")["statut"], pm.AUTORISEE)
        self.assertEqual(sb.anomalies_politique(), [])
        sa = self.session(a, automate="Sch - M340", numero="03")
        with self.assertRaises(RegleMetier):
            sa.definir("automate", "Sch - M580")
        # une gamme déclarée pour A n'existe pas pour B : B ne peut pas la citer
        gm.enregistrer(copy.deepcopy(GAMME_X), referentiel=a)
        dep_b.creer_brouillon("essai")
        with self.assertRaisesRegex(ValueError, "inconnue"):
            pm.modifier_brouillon(dep_b, "XS-1000", "preferee")
        dep_a.creer_brouillon("essai")
        pm.modifier_brouillon(dep_a, "XS-1000", "preferee")
        self.assertNotIn(pm.CLE, dep_b.brouillon()["donnees"]["modeles"])


# ====================================================================== 6. packages
class TestPackages(Base):
    def test_aller_retour_par_package(self):
        a, dep = self.client("Client A")
        publier(dep, [("M580", "interdite", "Standard 2027", ""), ("S7-1500", "preferee", "", "")])
        s = self.session(a, automate="Sch - M340")
        nom, archive = packages.exporter({"contenu": "ouvrages", "ouvrages": [s.chemin]}, auteur="essai")
        empreinte_r2 = dep.head()["empreinte"]
        with tempfile.TemporaryDirectory() as cible:
            os.environ["SOREP_DATA_DIR"] = cible
            materiel._CACHE.clear()
            ap = packages.analyser(archive)
            decisions = {e["cle"]: e["action_proposee"] for e in ap["elements"]}
            packages.appliquer(archive, decisions, ap["empreinte"], confirmer=True, auteur="essai", motif="essai")
            recu = Registre().depot_de(a)
            self.assertEqual(recu.head()["empreinte"], empreinte_r2)
            self.assertEqual(pm.du_depot(recu, "publie"), pm.du_depot(dep, "publie"))
            s2 = Session()
            s2.ouvrir(os.path.join(chemins.dossier_projets(), os.path.basename(s.chemin)))
            self.assertEqual(s2.politique_gamme("M580")["statut"], pm.INTERDITE)
            self.assertEqual(s2.selection_gammes()["propositions"][0], "S7-1500")
            with self.assertRaisesRegex(RegleMetier, "Standard 2027"):
                s2.definir("automate", "Sch - M580")
            os.environ["SOREP_DATA_DIR"] = self.dossier


# ====================================================================== 7. compatibilité technique distincte
class TestCompatibilite(Base):
    def test_autorisee_ou_preferee_mais_incompatible_jamais_proposee(self):
        a, dep = self.client("Client A")
        gm.enregistrer(copy.deepcopy(GAMME_X), referentiel=a)
        publier(dep, [("XS-1000", "preferee", "", "")])
        s = self.session(a)
        self.assertEqual(s.selection_gammes()["propositions"][0], "XS-1000")
        gm.supprimer(gm.lister(a)[0]["ident"], a)                          # la gamme n'est plus décrite
        materiel._CACHE.clear()
        sel = s.selection_gammes(["Sch - Premium TSX57", "Sch - M340"])
        x = next(g for g in sel["gammes"] if g["code"] == "XS-1000")
        self.assertEqual((x["compatible"], x["statut"], x["selectionnable"]), (False, pm.PREFEREE, False))
        self.assertNotIn("XS-1000", sel["propositions"])
        self.assertEqual(sel["propositions_automates"], ["Sch - M340"])     # Premium : autorisé, non décrit
        self.assertFalse(s.politique_gamme("XS-1000")["compatible"])
        self.assertFalse(s.politique_gamme("M340", "CARTE INCONNUE")["compatible"])
        dep.creer_brouillon("essai")
        self.assertTrue(any("XS-1000" in x for x in dep.controler()["alertes"]))
        self.assertEqual(dep.controler()["erreurs"], [])
        # cartes : seules celles de la gamme de l'ouvrage sont listées
        refs = {r["reference"] for r in s.selection_references()["references"]}
        self.assertIn("BMX DDI 1602", refs)
        self.assertFalse(any("fictif" in r for r in refs))


# ====================================================================== 8. masquage
class TestMasquage(Base):
    def test_masquer_est_une_preference_locale_sans_effet(self):
        a, dep = self.client("Client A")
        publier(dep, [("M340", "preferee", "", "")])
        s = self.session(a)
        avant = instantane(os.path.dirname(dep.f_head))
        self.assertEqual(s.masquer_gamme("M340"), ["M340"])
        sel = s.selection_gammes()
        m340 = next(g for g in sel["gammes"] if g["code"] == "M340")
        self.assertEqual((m340["masquee"], m340["statut"]), (True, pm.PREFEREE))
        self.assertIn("M340", sel["propositions"])
        self.assertNotIn("M340", sel["affichees"])
        self.assertEqual(instantane(os.path.dirname(dep.f_head)), avant)    # référentiel intact
        self.assertTrue(os.path.isfile(os.path.join(self.dossier, pm.FICHIER_PREFERENCES)))
        s.definir("automate", "Sch - M340 BMXP342020")
        self.assertEqual(s.politique_gamme("M340")["statut"], pm.PREFEREE)
        self.assertEqual(s.masquer_gamme("M340", False), [])
        self.assertIn("M340", s.selection_gammes()["affichees"])
        sb = self.session(self.client("Client B")[0], numero="02")
        self.assertEqual(sb.selection_gammes()["masquees"], [])
        with self.assertRaises(RegleMetier):
            s.masquer_gamme("INCONNUE")


# ====================================================================== 9. cas d'erreur, API et serveur
class TestErreurs(Base):
    def test_cas_d_erreur(self):
        a, dep = self.client("Client A")
        s = self.session(a, equipements=False)
        with self.assertRaisesRegex(RegleMetier, "brouillon"):
            s.definir_politique_materiel("M580", "interdite")
        dep.creer_brouillon("essai")
        cas = {"statut invalide": ("M580", "bannie", "", ""), "gamme inconnue": ("Z80", "interdite", "", ""),
               "référence inconnue": ("M340", "interdite", "", "BMX INCONNUE"),
               "motif trop long": ("M340", "interdite", "x" * 201, ""),
               "motif sur deux lignes": ("M340", "interdite", "a\nb", "")}
        donnees = copy.deepcopy(dep.brouillon()["donnees"])
        for nom, (gamme, statut, motif, ref) in cas.items():
            with self.subTest(nom), self.assertRaises(RegleMetier):
                s.definir_politique_materiel(gamme, statut, motif, ref)
        self.assertEqual(dep.brouillon()["donnees"], donnees)                # rien n'a été écrit
        r = s.definir_politique_materiel("m 580", "INTERDITE", "ok")          # casse et espaces normalisés
        self.assertEqual((r["gamme"], r["statut"]), ("M580", pm.INTERDITE))
        # politique mal formée (fichier édité à la main, package) : bloquante à la validation
        d = copy.deepcopy(dep.brouillon()["donnees"])
        d["modeles"][pm.CLE]["regles"] += [{"gamme": "M580", "reference": "", "statut": "interdite", "motif": ""},
                                           {"gamme": "M340", "reference": "", "statut": "bannie", "motif": ""}]
        dep.remplacer_donnees(d, "à la main")
        erreurs = dep.controler()["erreurs"]
        self.assertTrue(any("doublon" in e for e in erreurs))
        self.assertTrue(any("bannie" in e for e in erreurs))
        with self.assertRaisesRegex(ValueError, "Validation refusée"):
            dep.valider("essai")
        with self.assertRaisesRegex(RegleMetier, "mal formée"):
            s.definir_politique_materiel("STB", "preferee")
        dep.abandonner()
        Registre().archiver(a, "Client parti")
        with self.assertRaisesRegex(RegleMetier, "archivé"):
            s.definir_politique_materiel("M580", "interdite")

    def test_routes_et_actions_du_serveur(self):
        from sorep_web.serveur import ROUTES_GET, ROUTES_POST, Application
        self.assertEqual(ROUTES_GET["/api/materiel/gammes"], "selection_gammes_web")
        self.assertEqual(ROUTES_GET["/api/materiel/gamme"], "etat_gamme_web")
        self.assertEqual(ROUTES_GET["/api/referentiel/politique-materiel"], "politique_materiel_web")
        self.assertEqual(ROUTES_POST["/api/referentiel/politique-materiel/action"], "politique_materiel_action")
        self.assertEqual(ROUTES_POST["/api/materiel/masquage"], "masquer_gamme_web")
        app = Application()
        with self.assertRaisesRegex(RegleMetier, "brouillon"):
            app.appeler("politique_materiel_action", {"gamme": "M580", "statut": "interdite"})
        Depot().creer_brouillon("essai")
        r = app.appeler("politique_materiel_action", {"gamme": "M580", "statut": "Déconseillée", "motif": "Coût"})
        self.assertEqual(r["regle"]["statut"], pm.DECONSEILLEE)
        self.assertEqual(app.politique_materiel_web({"source": "brouillon"})["regles"][0]["gamme"], "M580")
        self.assertEqual(app.politique_materiel_web({})["regles"], [])
        with self.assertRaises(RegleMetier):
            app.politique_materiel_web({"source": "../x"})
        self.assertEqual(app.etat_gamme_web({"gamme": "M580"})["statut"], pm.AUTORISEE)   # publiée : rien
        sel = app.selection_gammes_web({})
        self.assertIn("Sch - M340", sel["propositions_automates"])
        self.assertIsNone(sel["references"])
        self.assertEqual(app.appeler("masquer_gamme_web", {"gamme": "STB", "masquer": True})["masquees"], ["STB"])


if __name__ == "__main__":
    unittest.main()
