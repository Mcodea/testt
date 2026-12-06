"""Lot 2 du référentiel par client (docs/NOTE_CONCEPTION_REFERENTIEL_CLIENT.md § 9, docs/ARCHITECTURE_REFERENTIELS.md).

Lien standard, référentiel et ouvrage : brique « référentiel » choisissable dans un standard, référence explicite
(identifiant, révision publiée, empreinte) dans l'ouvrage, session et serveur sur le référentiel DE L'OUVRAGE,
adoption par référentiel avec historique, migration contrôlée (analyse, blocages, aperçu, confirmation, sauvegarde,
retour arrière, duplication par défaut pour un ouvrage avec livrables ou essais), cas d'erreur.
Aucun lien symbolique ni droit POSIX : tout tourne aussi sous Windows."""
import copy
import json
import os
import tempfile
import unittest
from unittest import mock

from genvar import chemins, standards
from genvar.modele import Equipement, Ouvrage
from genvar.referentiel_depot import Depot, editer
from genvar.referentiels import ATELIER, SOCLE, Registre
from genvar.session import RegleMetier, Session


def publier(depot, modifications, motif="Essai lot 2"):
    """Brouillon → modifications [(action, cible, champs)] → validation → publication ; numéro de la révision."""
    b = depot.creer_brouillon("essai")
    donnees = b["donnees"]
    for action, cible, champs in modifications:
        donnees, _ = editer(donnees, action, cible, dict(champs))
    depot.remplacer_donnees(donnees, motif)
    v = depot.valider("essai")
    return depot.publier(motif, v["empreinte_validee"], "essai")["revision"]


def info(depot_ou_cat, code="B"):
    signaux = depot_ou_cat.signaux if hasattr(depot_ou_cat, "signaux") else depot_ou_cat
    return next(s for s in signaux if s["type"] == "LT" and s["famille"] == "TS" and s["code"] == code)["information"]


def octets(chemin):
    with open(chemin, "rb") as f:
        return f.read()


class Base(unittest.TestCase):
    def setUp(self):
        self.ancien = os.environ.get("SOREP_DATA_DIR")
        self._dossier = tempfile.TemporaryDirectory(prefix="ogias-lot2-")
        os.environ["SOREP_DATA_DIR"] = self._dossier.name
        self.projets = chemins.dossier_projets()

    def tearDown(self):
        self._dossier.cleanup()
        if self.ancien is None:
            os.environ.pop("SOREP_DATA_DIR", None)
        else:
            os.environ["SOREP_DATA_DIR"] = self.ancien

    def client(self, nom, information):
        """Référentiel copié du socle, avec une révision R0002 propre au client (information de LT.TS_B)."""
        reg = Registre()
        ident = reg.creer_par_copie(nom, SOCLE, client=nom)["ident"]
        publier(reg.depot_de(ident), [("modifier_signal", "LT.TS_B", {"information": information})])
        return ident

    def ouvrage(self, ident, numero="01", nom=None):
        """Ouvrage créé sur le référentiel `ident`, un équipement LT, enregistré dans « Mes ouvrages »."""
        s = Session()
        s.nouveau(False)
        s.definir("lieu", "XTST")
        s.definir("code_ouvrage", "RV")
        s.ouvrage.numero_ouvrage = numero
        s.lier_referentiel(ident)
        s.ajouter_sous_ensemble("00")
        s.eq = s.ajouter_equipement(Equipement("00", "LT", "01"))
        s.enregistrer(os.path.join(self.projets, f"{nom or 'XTSTRV' + numero}.ouvrage.json"))
        return s


class TestOuvrageAncien(Base):
    def test_ouvrage_ancien_rouvert_identique_lu_comme_atelier_et_jamais_reecrit(self):
        s = self.ouvrage(ATELIER)
        with open(s.chemin, encoding="utf-8") as f:
            contenu = json.load(f)
        for cle in ("referentiel", "provenance"):                      # fichier d'avant le lot 2
            contenu["ouvrage"].pop(cle)
        ancien = os.path.join(self.projets, "ANCIEN.ouvrage.json")
        with open(ancien, "w", encoding="utf-8") as f:
            json.dump(contenu, f, ensure_ascii=False, indent=1)
        avant = octets(ancien)
        s2 = Session()
        s2.ouvrir(ancien)
        self.assertEqual(s2.ouvrage.referentiel, {})
        self.assertEqual(s2.referentiel_courant(), ATELIER)
        etat = s2.etat_rattachement()
        self.assertEqual((etat["ident"], etat["revision"], etat["implicite"]), (ATELIER, None, True))
        self.assertEqual(s2.avertissement_ouverture, "")
        self.assertFalse(s2.modifie)
        self.assertEqual(Ouvrage.depuis_dict(contenu["ouvrage"]).vers_dict(), s2.ouvrage.vers_dict())
        from sorep_web.serveur import Application
        app = Application()
        app.appeler("ouvrir", {"chemin": ancien})
        app.ouvrage({})
        app.appeler("fermer", {})
        self.assertEqual(octets(ancien), avant)                                    # octet pour octet


class TestStandards(Base):
    def test_standards_existants_inchanges_et_brique_referentiel_choisissable(self):
        initial = standards.lire()[0]
        avant = octets(standards.chemin())
        self.assertEqual(initial["briques"]["referentiel"], standards.BRIQUES_FIXES["referentiel"])
        self.assertEqual(standards.referentiel_du_standard(initial), ATELIER)
        standards.lire()
        self.assertEqual(octets(standards.chemin()), avant)                        # aucune réécriture silencieuse
        a = self.client("Client A", "Info A")
        choix = {"charte": "charte-ogias", "adressage": "adressage-defaut", "outils": "outils-topkapi"}
        st = standards.creer_standard("Standard client A", "", {**choix, "referentiel": a})
        self.assertEqual(standards.referentiel_du_standard(st), a)
        self.assertEqual(standards.trouver(standards.IDENT_INITIAL)["briques"], initial["briques"])
        # une nouvelle version sans choix de référentiel garde celui du standard
        st = standards.reviser_standard(st["ident"], {**choix, "adressage": "adressage-defaut"}, "Nouvelle description",
                                        "Description revue")
        self.assertEqual(standards.referentiel_du_standard(st), a)
        Registre().archiver(a, "Client parti")
        with self.assertRaises(RegleMetier):
            standards.creer_standard("Standard archivé", "", {**choix, "referentiel": a})
        with self.assertRaises(RegleMetier):
            standards.brique_referentiel("0" * 32)                                  # référentiel inconnu


class TestCreationEtIsolation(Base):
    def test_creation_par_le_serveur_liee_au_referentiel_du_standard(self):
        from sorep_web.serveur import Application
        a = self.client("Client A", "Info A")
        choix = {"charte": "charte-ogias", "adressage": "adressage-defaut", "outils": "outils-topkapi"}
        st = standards.creer_standard("Standard client A", "", {**choix, "referentiel": a})
        app = Application()
        app.appeler("nouveau", {"mode": "Neuf"})
        app.listes_ouvrage_action({"action": "ajouter", "groupe": "lieux", "code": "XTST", "libelle": "Lieu fictif"})
        app.appeler("fiche_ouvrage", {"action": "creer", "standard": st["ident"], "identification": {
            "lieu": "XTST", "code_ouvrage": "RV", "numero_ouvrage": "21", "libelle": "Ouvrage client A",
            "automate": "Sch - M580", "revision": "A"}})
        o = Ouvrage.ouvrir(app.s.chemin)
        tete = Registre().depot_de(a).head()
        self.assertEqual((o.referentiel["ident"], o.referentiel["revision"], o.referentiel["empreinte"]),
                         (a, 2, tete["empreinte"]))
        self.assertEqual(info(o.catalogue_snapshot["signaux"]), "Info A")
        self.assertEqual(app.s.referentiel_courant(), a)
        self.assertEqual(app._depot().referentiel, a)
        self.assertEqual(o.journal_referentiel[-1]["action"], "association")
        etat = app.ouvrage({})["referentiel"]["rattachement"]
        self.assertEqual((etat["ident"], etat["revision_publiee"], etat["plus_recente"]), (a, 2, False))
        app.appeler("fermer", {})
        self.assertEqual(app.s.referentiel_courant(), ATELIER)                    # sans ouvrage : par défaut
        self.assertEqual(app._depot().referentiel, ATELIER)
        # standard initial : Atelier, révision publiée courante
        app.appeler("nouveau", {"mode": "Neuf"})
        app.appeler("fiche_ouvrage", {"action": "creer", "identification": {
            "lieu": "XTST", "code_ouvrage": "RV", "numero_ouvrage": "22", "libelle": "Ouvrage atelier",
            "automate": "Sch - M580", "revision": "A"}})
        o = Ouvrage.ouvrir(app.s.chemin)
        self.assertEqual((o.referentiel["ident"], o.referentiel["revision"]), (ATELIER, Depot().head()["revision"]))

    def test_referentiel_archive_refuse_pour_un_nouvel_ouvrage_mais_utilisable_pour_l_existant(self):
        from sorep_web.serveur import Application
        a = self.client("Client A", "Info A")
        choix = {"charte": "charte-ogias", "adressage": "adressage-defaut", "outils": "outils-topkapi"}
        st = standards.creer_standard("Standard client A", "", {**choix, "referentiel": a})
        existant = self.ouvrage(a)
        Registre().archiver(a, "Fin de contrat")
        s = Session()
        s.nouveau(False)
        with self.assertRaises(RegleMetier):
            s.lier_referentiel(a)
        self.assertEqual((s.referentiel_courant(), s.ouvrage.referentiel), (ATELIER, {}))
        app = Application()
        app.appeler("nouveau", {"mode": "Neuf"})
        app.listes_ouvrage_action({"action": "ajouter", "groupe": "lieux", "code": "XTST", "libelle": "Lieu fictif"})
        with self.assertRaises(RegleMetier):
            app.appeler("fiche_ouvrage", {"action": "creer", "standard": st["ident"], "identification": {
                "lieu": "XTST", "code_ouvrage": "RV", "numero_ouvrage": "23", "libelle": "Refusé",
                "automate": "Sch - M580", "revision": "A"}})
        self.assertEqual(app.s.referentiel_courant(), ATELIER)
        s.ouvrir(existant.chemin)                                              # l'existant reste utilisable
        self.assertEqual(s.referentiel_courant(), a)
        self.assertTrue(s.variables())
        self.assertEqual(s.avertissement_ouverture, "")

    def test_deux_referentiels_isoles(self):
        a = self.client("Client A", "Info A")
        b = self.client("Client B", "Info B")
        sa, sb = self.ouvrage(a, "01"), self.ouvrage(b, "02")
        self.assertEqual(info(sa.catalogue), "Info A")
        self.assertEqual(info(sb.catalogue), "Info B")
        lus = []
        init = Depot.__init__

        def espion(depot, base=None, referentiel=None, stockage=None):
            lus.append(referentiel or ATELIER)
            init(depot, base, referentiel, stockage)
        s = Session()
        with mock.patch.object(Depot, "__init__", espion):
            s.ouvrir(sa.chemin)
            s.apercu_adoption()
            s.synchronisation()
            s.etat_rattachement()
            s.revisions_referentiel()
        self.assertIn(a, lus)
        self.assertNotIn(b, lus)                                       # l'ouvrage du client A ne lit jamais B
        self.assertEqual(info(s._catalogue_commun), "Info A")
        # une révision de B ne concerne pas l'ouvrage de A
        publier(Registre().depot_de(b), [("modifier_signal", "LT.TS_B", {"information": "Info B2"})])
        s.ouvrir(sa.chemin)
        self.assertFalse(s.etat_rattachement()["plus_recente"])
        self.assertEqual(s.ecarts_referentiel(), [])
        # rapport d'impact : seulement les ouvrages du référentiel concerné
        depot_a = Registre().depot_de(a)
        bro = depot_a.creer_brouillon("essai")
        donnees, _ = editer(bro["donnees"], "modifier_signal", "LT.TS_B", {"information": "Info A3"})
        depot_a.remplacer_donnees(donnees, "essai")
        fichiers = {o["fichier"] for p in s.rapport_impact()["profils"] for o in p["ouvrages"]}
        self.assertEqual(fichiers, {os.path.basename(sa.chemin)})
        s.ouvrir(sb.chemin)
        self.assertEqual(info(s._catalogue_commun), "Info B2")
        with self.assertRaises(RegleMetier):
            s.rapport_impact()                                         # aucun brouillon dans B


class TestAdoption(Base):
    def test_adoption_par_referentiel_avec_historique_et_reference_mise_a_jour(self):
        a = self.client("Client A", "Info A")
        s = self.ouvrage(a)
        self.assertEqual(s.ouvrage.referentiel["revision"], 2)
        depot_a = Registre().depot_de(a)
        journal_a = depot_a.journal()
        n = publier(depot_a, [("modifier_signal", "LT.TS_B", {"information": "Info A révisée"})])
        chemin = s.chemin
        s = Session()                                                  # nouveau lancement après la publication
        s.ouvrir(chemin)
        etat = s.etat_rattachement()
        self.assertEqual((etat["revision"], etat["revision_publiee"], etat["plus_recente"]), (2, n, True))
        self.assertEqual([x["type"] for x in s.apercu_adoption()], ["LT"])
        s.adopter_referentiel(["LT"], renommages_confirmes=True)
        self.assertEqual((s.ouvrage.referentiel["ident"], s.ouvrage.referentiel["revision"]), (a, n))
        self.assertEqual(s.ouvrage.referentiel["empreinte"], depot_a.head()["empreinte"])
        e = s.ouvrage.journal_referentiel[-1]
        self.assertEqual((e["action"], e["referentiel"], e["revision_avant"], e["revision_apres"]), ("adoption", a, 2, n))
        self.assertEqual(info(s.catalogue), "Info A révisée")
        s.enregistrer()
        self.assertEqual(Ouvrage.ouvrir(s.chemin).referentiel["revision"], n)
        relu = Session()
        relu.ouvrir(s.chemin)
        self.assertFalse(relu.etat_rattachement()["plus_recente"])
        self.assertEqual(relu.apercu_adoption(), [])
        # journal du référentiel : seule la publication s'y ajoute, l'adoption reste dans l'ouvrage
        self.assertEqual([x["action"] for x in depot_a.journal()[len(journal_a):]],
                         ["brouillon", "validation", "publication"])
        s.annuler_adoption()
        self.assertEqual(s.ouvrage.referentiel["revision"], 2)


class TestMigration(Base):
    def preparer(self):
        self.a = self.client("Client A", "Info A")
        self.b = self.client("Client B", "Info B")
        s = self.ouvrage(self.a)
        s.eq.libelles["TS_H"] = "Libellé local"
        s.eq.adresses["TS_H"] = "%MW120"
        s.eq.validees.append("TS_H")
        s.ouvrage.essais = {}
        s.enregistrer()
        return s

    def test_analyse_sans_effet_puis_confirmation_requise(self):
        s = self.preparer()
        avant = octets(s.chemin)
        etat = copy.deepcopy(s.ouvrage.vers_dict())
        a = s.analyser_migration(self.b)
        self.assertEqual(s.ouvrage.vers_dict(), etat)
        self.assertEqual(octets(s.chemin), avant)
        self.assertEqual((a["source"]["ident"], a["cible"]["ident"], a["cible"]["revision"]), (self.a, self.b, 2))
        self.assertTrue(a["migrable"])
        self.assertTrue(a["protege"])                                  # une affectation validée
        self.assertEqual(a["voie_par_defaut"], "duplication")
        self.assertEqual([x["type"] for x in a["types"]], ["LT"])
        for kw in ({"confirmer": False, "motif": "Changement de client"},
                   {"confirmer": True, "motif": ""},
                   {"confirmer": True, "motif": "Changement de client", "mode": "en_place"}):
            with self.assertRaises(RegleMetier):
                s.migrer_referentiel(self.b, a["empreinte"], **kw)
        with self.assertRaises(RegleMetier):
            s.migrer_referentiel(self.b, "0" * 64, confirmer=True, motif="Changement de client")
        self.assertEqual(octets(s.chemin), avant)
        with self.assertRaises(RegleMetier):
            s.analyser_migration(self.a)                               # déjà rattaché
        with self.assertRaises(RegleMetier):
            s.analyser_migration("f" * 32)                             # référentiel inconnu
        Registre().archiver(self.b, "Client parti")
        with self.assertRaises(RegleMetier):
            s.analyser_migration(self.b)                               # archivé : pas choisissable

    def test_blocage_cle_retiree_porteuse_de_donnees(self):
        s = self.preparer()
        publier(Registre().depot_de(self.b), [("supprimer_signal", "LT.TS_H", {})])
        a = s.analyser_migration(self.b)
        self.assertFalse(a["migrable"])
        self.assertTrue(any("TS_H" in x and "porte des données" in x for x in a["blocages"]))
        avant = octets(s.chemin)
        with self.assertRaises(RegleMetier):
            s.migrer_referentiel(self.b, a["empreinte"], confirmer=True, motif="Changement de client",
                                 mode="en_place", confirmation_renforcee=True)
        self.assertEqual(octets(s.chemin), avant)

    def test_migration_en_place_renommage_sauvegarde_et_retour_arriere(self):
        s = self.preparer()
        publier(Registre().depot_de(self.b), [
            ("supprimer_signal", "LT.TS_H", {}),
            ("ajouter_signal", "", {"type": "LT", "famille": "TS", "code": "HAUT", "information": "Niveau haut",
                                    "es": "Interne", "presence": "Par défaut"}),
            ("ajouter_correspondance", "", {"type": "LT", "ancienne": "TS_H", "nouvelle": "TS_HAUT",
                                            "motif": "Code du client B"})])
        avant = octets(s.chemin)
        ident_projet, idents = s.ouvrage.ident_projet, [e.ident for e in s.ouvrage.equipements]
        a = s.analyser_migration(self.b)
        self.assertTrue(a["migrable"], a["blocages"])
        self.assertEqual([(r["ancienne"], r["nouvelle"]) for r in a["renommages"]], [("TS_H", "TS_HAUT")])
        with self.assertRaises(RegleMetier):                           # renommage non confirmé
            s.migrer_referentiel(self.b, a["empreinte"], confirmer=True, motif="Changement de client",
                                 mode="en_place", confirmation_renforcee=True)
        r = s.migrer_referentiel(self.b, a["empreinte"], confirmer=True, motif="Changement de client",
                                 mode="en_place", confirmation_renforcee=True, renommages_confirmes=True)
        self.assertEqual(octets(r["sauvegarde"]), avant)                # sauvegarde horodatée d'avant
        o = Ouvrage.ouvrir(s.chemin)
        self.assertEqual((o.referentiel["ident"], o.referentiel["revision"]), (self.b, 3))
        self.assertEqual((o.ident_projet, [e.ident for e in o.equipements]), (ident_projet, idents))   # stables
        eq = o.equipements[0]
        self.assertEqual((eq.libelles.get("TS_HAUT"), eq.adresses.get("TS_HAUT")), ("Libellé local", "%MW120"))
        self.assertIn("TS_HAUT", eq.validees)
        self.assertNotIn("TS_H", eq.adresses)                           # suivie, pas perdue
        self.assertFalse(eq.valide)
        e = o.journal_referentiel[-1]
        self.assertEqual((e["action"], e["referentiel_avant"], e["revision_avant"], e["referentiel"],
                          e["revision_apres"], e["sauvegarde"]),
                         ("migration", self.a, 2, self.b, 3, os.path.basename(r["sauvegarde"])))
        self.assertEqual(s.referentiel_courant(), self.b)
        self.assertEqual(info(s._catalogue_commun), "Info B")
        s.annuler_migration()
        self.assertEqual(octets(s.chemin), avant)                       # retour arrière à l'octet
        self.assertEqual(s.referentiel_courant(), self.a)
        with self.assertRaises(RegleMetier):
            s.annuler_migration()

    def test_duplication_par_defaut_ancien_intact_et_provenance(self):
        s = self.preparer()
        s.ouvrage.essais = {"FAT": {f"{s.eq.ident}|TS_B": {"resultat": "Conforme", "remarque": "", "date": "",
                                                            "visa": "", "adresse": ""}}}
        s.ouvrage.deja_exporte = True
        s.enregistrer()
        avant = octets(s.chemin)
        a = s.analyser_migration(self.b)
        self.assertEqual(a["donnees_protegees"]["essais"], 1)
        self.assertTrue(a["donnees_protegees"]["livrables_exportes"])
        r = s.migrer_referentiel(self.b, a["empreinte"], confirmer=True, motif="Nouveau marché client B")
        self.assertEqual(r["mode"], "duplication")
        self.assertEqual(octets(s.chemin), avant)                       # ancien intact
        self.assertEqual(s.referentiel_courant(), self.a)
        d = Ouvrage.ouvrir(r["chemin"])
        self.assertNotEqual(d.ident_projet, s.ouvrage.ident_projet)
        self.assertEqual(d.provenance["ident_projet"], s.ouvrage.ident_projet)
        self.assertEqual(d.provenance["referentiel"], self.a)
        self.assertEqual(d.referentiel["ident"], self.b)
        self.assertEqual(d.essais, s.ouvrage.essais)                    # résultats d'essais conservés
        self.assertEqual([e.ident for e in d.equipements], [e.ident for e in s.ouvrage.equipements])
        self.assertEqual(d.equipements[0].adresses, s.eq.adresses)
        self.assertEqual(d.journal_referentiel[-1]["action"], "migration (duplication)")
        self.assertEqual(d.statut, "Brouillon")                         # nouvel ouvrage : identification à reprendre
        self.assertEqual(info(d.catalogue_snapshot["signaux"]), "Info B")
        s2 = Session()
        s2.ouvrir(r["chemin"])
        self.assertEqual(s2.referentiel_courant(), self.b)

    def test_standard_cible_charte_et_plan_d_adressage(self):
        from genvar.modele import ORDRE_ZONES, PLAN_DEFAUT
        s = self.preparer()
        choix = {"charte": "charte-ogias", "outils": "outils-topkapi"}
        # lot 3 : une brique appartient au périmètre du référentiel pour lequel elle est créée (ici le client B) ;
        # une brique de l'Atelier ne s'emploie plus dans un standard d'un autre référentiel sans copie explicite.
        plan, _ = standards.creer_brique("adressage", "Plan du client B", {
            "plages": {f: [PLAN_DEFAUT[f][0] + 20000, PLAN_DEFAUT[f][1] + 20000] for f in ORDRE_ZONES}},
            referentiel=self.b)
        st_b = standards.creer_standard("Standard client B", "", {**choix, "adressage": plan["ident"],
                                                                  "referentiel": self.b})
        st_a = standards.creer_standard("Standard client A", "", {**choix, "adressage": "adressage-defaut",
                                                                  "referentiel": self.a})
        a = s.analyser_migration(self.b, st_a["ident"])
        self.assertTrue(any("autre référentiel" in x for x in a["blocages"]))
        a = s.analyser_migration(self.b, st_b["ident"])
        self.assertTrue(a["migrable"], a["blocages"])
        self.assertTrue(any(x.startswith("Plage TS") and "conservé" in x for x in a["avertissements"]))
        zones = (dict(s.ouvrage.zones), dict(s.ouvrage.zones_fin))
        s.migrer_referentiel(self.b, a["empreinte"], confirmer=True, motif="Changement de client", mode="en_place",
                             confirmation_renforcee=True, standard=st_b["ident"])
        o = Ouvrage.ouvrir(s.chemin)
        self.assertEqual((o.zones, o.zones_fin), zones)                 # plan mémoire de l'ouvrage conservé
        self.assertEqual((o.standard["ident"], standards.referentiel_du_standard(o.standard)), (st_b["ident"], self.b))

    def test_actions_serveur(self):
        from sorep_web.serveur import ROUTES_GET, ROUTES_POST, Application
        self.assertEqual(ROUTES_POST["/api/referentiel/migration/analyse"], "analyser_migration")
        self.assertEqual(ROUTES_POST["/api/referentiel/migration/appliquer"], "migrer_referentiel")
        self.assertEqual(ROUTES_POST["/api/referentiel/migration/annuler"], "annuler_migration")
        self.assertEqual(ROUTES_GET["/api/referentiel/rattachement"], "rattachement_web")
        s = self.preparer()
        s.eq.validees.clear()
        s.enregistrer()
        avant = octets(s.chemin)
        app = Application()
        app.appeler("ouvrir", {"chemin": s.chemin})
        r = app.rattachement_web({})
        self.assertEqual(r["rattachement"]["ident"], self.a)
        self.assertEqual({x["ident"] for x in r["referentiels"]}, {ATELIER, self.a, self.b})
        a = app.appeler("analyser_migration", {"referentiel": self.b})
        self.assertEqual(a["voie_par_defaut"], "en_place")
        with self.assertRaises(RegleMetier):
            app.appeler("migrer_referentiel", {"referentiel": self.b, "empreinte": a["empreinte"],
                                               "motif": "Changement de client"})
        r = app.appeler("migrer_referentiel", {"referentiel": self.b, "empreinte": a["empreinte"], "confirmer": True,
                                               "motif": "Changement de client"})
        self.assertEqual((r["mode"], r["rattachement"]["ident"]), ("en_place", self.b))
        self.assertEqual(app._depot().referentiel, self.b)
        app.appeler("annuler_migration", {})
        self.assertEqual(octets(s.chemin), avant)
        self.assertEqual(app._depot().referentiel, self.a)
        app.appeler("fermer", {})


class TestErreurs(Base):
    def ecrire(self, s, **reference):
        with open(s.chemin, encoding="utf-8") as f:
            contenu = json.load(f)
        contenu["ouvrage"]["referentiel"].update(reference)
        with open(s.chemin, "w", encoding="utf-8") as f:
            json.dump(contenu, f, ensure_ascii=False)
        return octets(s.chemin)

    def test_referentiel_inconnu_refuse_session_inchangee(self):
        a = self.client("Client A", "Info A")
        s = self.ouvrage(a)
        avant = self.ecrire(s, ident="f" * 32)
        s2 = Session()
        s2.nouveau(False)
        with self.assertRaises(RegleMetier):
            s2.ouvrir(s.chemin)
        self.assertEqual((s2.chemin, s2.referentiel_courant()), (None, ATELIER))
        self.assertEqual(octets(s.chemin), avant)

    def test_revision_absente_ou_empreinte_alteree_signalees_sans_modifier(self):
        a = self.client("Client A", "Info A")
        s = self.ouvrage(a)
        avant = self.ecrire(s, revision=99)
        s2 = Session()
        s2.ouvrir(s.chemin)
        self.assertIn("R0099", s2.avertissement_ouverture)
        self.assertTrue(s2.etat_rattachement()["anomalies"])
        self.assertFalse(s2.modifie)
        self.assertEqual(octets(s.chemin), avant)
        self.ecrire(s, revision=2, empreinte="0" * 64)
        s2.ouvrir(s.chemin)
        self.assertIn("empreinte", s2.avertissement_ouverture)
        self.ecrire(s, empreinte=Registre().depot_de(a).head()["empreinte"])
        s2.ouvrir(s.chemin)
        self.assertEqual(s2.avertissement_ouverture, "")
        # révision publiée altérée sur disque : détectée par son empreinte
        f = os.path.join(Registre().depot_de(a).dossier_revisions, "R0002.json")
        with open(f, encoding="utf-8") as h:
            r = json.load(h)
        r["donnees"]["catalogue"]["version"] = "falsifiée"
        with open(f, "w", encoding="utf-8") as h:
            json.dump(r, h)
        s2.ouvrir(s.chemin)
        self.assertIn("altérée", s2.avertissement_ouverture)

    def test_appliquer_un_standard_d_un_autre_referentiel_refuse(self):
        from sorep_web.serveur import Application
        a = self.client("Client A", "Info A")
        choix = {"charte": "charte-ogias", "adressage": "adressage-defaut", "outils": "outils-topkapi"}
        st = standards.creer_standard("Standard client A", "", {**choix, "referentiel": a})
        s = self.ouvrage(ATELIER)
        app = Application()
        app.appeler("ouvrir", {"chemin": s.chemin})
        with self.assertRaises(RegleMetier):
            app.appeler("appliquer_standard", {"ident": st["ident"], "confirme": True})
        self.assertEqual(Ouvrage.ouvrir(s.chemin).referentiel["ident"], ATELIER)
        with self.assertRaises(RegleMetier):
            s.lier_referentiel(a)                                       # équipé et déjà rattaché : migration
        app.appeler("fermer", {})


if __name__ == "__main__":
    unittest.main()
