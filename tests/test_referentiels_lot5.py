"""Lot 5 du référentiel par client : interface (serveur et session).

Gestion des référentiels (liste, création par copie, renommage, archivage avec motif et confirmation, journal),
référentiel affiché sans ouvrage ouvert seulement, standard créé dans le référentiel affiché, adoption d'une révision
qui ne change aucun type utilisé (politique de sélection, modèles) avec aperçu, confirmation, sauvegarde et retour
arrière. Le parcours graphique est couvert par tests_web/test_referentiels_interface.py."""
import os
import tempfile
import unittest

from genvar import chemins, materiel, politique_materiel as pm
from genvar.modele import Equipement
from genvar.referentiel_depot import editer
from genvar.referentiels import ATELIER, SOCLE, Registre
from genvar.session import RegleMetier, Session


def publier(depot, regles=(), signal=None, motif="Révision d'essai"):
    """Brouillon → règles de politique [(gamme, statut, motif)] (+ information de LT.TS_B) → validation → publication."""
    depot.creer_brouillon("essai")
    for gamme, statut, texte in regles:
        pm.modifier_brouillon(depot, gamme, statut, texte, "")
    if signal:
        donnees, _ = editer(depot.brouillon()["donnees"], "modifier_signal", "LT.TS_B", {"information": signal})
        depot.remplacer_donnees(donnees, "signal")
    v = depot.valider("essai")
    return depot.publier(motif, v["empreinte_validee"], "essai")["revision"]


class Base(unittest.TestCase):
    def setUp(self):
        self.ancien = os.environ.get("SOREP_DATA_DIR")
        self._dossier = tempfile.TemporaryDirectory(prefix="ogias-lot5-")
        os.environ["SOREP_DATA_DIR"] = self._dossier.name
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

    def ouvrage(self, ident, automate="Sch - M340", numero="01"):
        """Ouvrage enregistré dans « Mes ouvrages », rattaché à `ident`, un équipement LT."""
        s = Session()
        s.nouveau(False)
        s.definir("lieu", "XTST")
        s.definir("code_ouvrage", "RV")
        s.ouvrage.numero_ouvrage = numero
        s.ouvrage.automate = automate
        s.lier_referentiel(ident)
        s.ajouter_sous_ensemble("00")
        s.ajouter_equipement(Equipement("00", "LT", "01"))
        s.enregistrer(os.path.join(chemins.dossier_projets(), f"XTSTRV{numero}.ouvrage.json"))
        return s

    @staticmethod
    def application():
        from sorep_web.serveur import Application
        return Application()


# ====================================================================== routes
class TestRoutes(Base):
    def test_routes_du_lot5(self):
        from sorep_web.serveur import ROUTES_GET, ROUTES_POST
        self.assertEqual(ROUTES_GET["/api/referentiels"], "referentiels_web")
        self.assertEqual(ROUTES_GET["/api/referentiels/journal"], "journal_referentiel_web")
        self.assertEqual(ROUTES_GET["/api/referentiel/adoption-revision"], "apercu_adoption_revision")
        self.assertEqual(ROUTES_POST["/api/referentiels/action"], "referentiels_action")
        self.assertEqual(ROUTES_POST["/api/referentiel/adopter-revision"], "adopter_revision")


# ====================================================================== gestion des référentiels
class TestGestion(Base):
    def test_defaut_un_seul_referentiel_atelier(self):
        d = self.application().referentiels_web({})
        self.assertEqual([r["ident"] for r in d["referentiels"]], [ATELIER])
        self.assertTrue(d["referentiels"][0]["defaut"])
        self.assertEqual(d["courant"], ATELIER)
        self.assertTrue(d["consultation_possible"])
        self.assertFalse(d["ouvrage_ouvert"])

    def test_creer_renommer_archiver_desarchiver(self):
        app = self.application()
        r = app.appeler("referentiels_action", {"action": "creer", "nom": "Client Alpha", "client": "Alpha",
                                                "source": "socle", "motif": "Nouveau contrat"})
        ident = r["referentiel"]["ident"]
        ligne = next(x for x in r["referentiels"] if x["ident"] == ident)
        self.assertEqual((ligne["nom"], ligne["client"], ligne["statut"], ligne["revision"]),
                         ("Client Alpha", "Alpha", "actif", 1))
        self.assertEqual(ligne["origine"], "socle")
        self.assertFalse(ligne["defaut"])
        self.assertEqual(len(ligne["empreinte"]), 12)
        # copie d'un référentiel : provenance nommée avec sa révision
        r2 = app.appeler("referentiels_action", {"action": "creer", "nom": "Client Bêta", "source": ident})
        ligne2 = next(x for x in r2["referentiels"] if x["ident"] == r2["referentiel"]["ident"])
        self.assertIn("« Client Alpha » R0001", ligne2["provenance"])
        # renommer
        r = app.appeler("referentiels_action", {"action": "renommer", "ident": ident, "nom": "Client Alpha (eau)"})
        self.assertEqual(r["referentiel"]["nom"], "Client Alpha (eau)")
        # archiver : confirmation et motif obligatoires, rien n'est modifié sans eux
        with self.assertRaisesRegex(RegleMetier, "Confirmation explicite"):
            app.appeler("referentiels_action", {"action": "archiver", "ident": ident, "motif": "Fin du contrat"})
        with self.assertRaisesRegex(RegleMetier, "motif"):
            app.appeler("referentiels_action", {"action": "archiver", "ident": ident, "motif": "fin", "confirmer": True})
        self.assertEqual(Registre().obtenir(ident)["statut"], "actif")
        r = app.appeler("referentiels_action", {"action": "archiver", "ident": ident, "motif": "Fin du contrat",
                                                "confirmer": True})
        ligne = next(x for x in r["referentiels"] if x["ident"] == ident)
        self.assertEqual((ligne["statut"], ligne["motif_archivage"]), ("archivé", "Fin du contrat"))
        r = app.appeler("referentiels_action", {"action": "desarchiver", "ident": ident, "motif": "Contrat renouvelé",
                                                "confirmer": True})
        self.assertEqual(next(x for x in r["referentiels"] if x["ident"] == ident)["statut"], "actif")
        # journal : entrées les plus récentes d'abord, chaînage intact
        j = app.journal_referentiel_web({"ident": ident})
        self.assertEqual(j["nom"], "Client Alpha (eau)")
        self.assertEqual(j["controle"], [])
        self.assertGreaterEqual(len(j["entrees"]), 1)
        numeros = [e["numero"] for e in j["entrees"]]
        self.assertEqual(numeros, sorted(numeros, reverse=True))

    def test_refus_lisibles(self):
        app = self.application()
        with self.assertRaisesRegex(RegleMetier, "Action inconnue"):
            app.appeler("referentiels_action", {"action": "supprimer", "ident": ATELIER})
        with self.assertRaises(RegleMetier):
            app.appeler("referentiels_action", {"action": "creer", "nom": "", "source": "socle"})
        with self.assertRaises(RegleMetier):
            app.appeler("referentiels_action", {"action": "archiver", "ident": "inconnu", "motif": "Essai d'archivage",
                                                "confirmer": True})


# ====================================================================== référentiel affiché
class TestReferentielAffiche(Base):
    def test_choisir_sans_ouvrage_puis_standard_cree_dans_ce_referentiel(self):
        a, _ = self.client("Client A")
        app = self.application()
        d = app.appeler("referentiels_action", {"action": "choisir", "ident": a})
        self.assertEqual(d["courant"], a)
        self.assertEqual(app.s.referentiel_courant(), a)
        self.assertEqual(app._perimetre(), a)
        r = app.appeler("standards_action", {"action": "creer", "nom": "Standard A", "choix": {
            "charte": "charte-ogias", "adressage": "adressage-defaut", "outils": "outils-topkapi"}})
        from genvar import standards
        self.assertEqual(standards.referentiel_du_standard(standards.trouver(r["ident"])), a)
        # masquer une gamme : préférence du référentiel affiché seulement
        app.appeler("masquer_gamme_web", {"gamme": "STB", "masquer": True})
        self.assertEqual(pm.gammes_masquees(a), ["STB"])
        self.assertEqual(pm.gammes_masquees(ATELIER), [])
        self.assertEqual(app.s.politique_referentiel()["masquees"], ["STB"])
        # fermer revient à l'Atelier
        app.fermer({})
        self.assertEqual(app.s.referentiel_courant(), ATELIER)

    def test_choisir_refuse_avec_un_ouvrage_ouvert(self):
        a, _ = self.client("Client A")
        s = self.ouvrage(ATELIER)
        app = self.application()
        app.ouvrir({"chemin": s.chemin})
        self.assertFalse(app.referentiels_web({})["consultation_possible"])
        with self.assertRaisesRegex(RegleMetier, "Fermez l'ouvrage"):
            app.appeler("referentiels_action", {"action": "choisir", "ident": a})
        with self.assertRaisesRegex(RegleMetier, "fermez l'ouvrage avant de l'archiver"):
            app.appeler("referentiels_action", {"action": "archiver", "ident": ATELIER, "motif": "Essai refusé",
                                                "confirmer": True})
        self.assertEqual(app.s.referentiel_courant(), ATELIER)
        with self.assertRaisesRegex(RegleMetier, "Fermez l'ouvrage"):
            s.consulter_referentiel(a)                       # même règle au niveau de la session

    def test_consulter_un_referentiel_archive_et_inconnu(self):
        a, _ = self.client("Client A")
        Registre().archiver(a, "Fin du contrat")
        s = Session()
        self.assertEqual(s.consulter_referentiel(a)["statut"], "archivé")    # consultation d'un archivé
        self.assertEqual(s.referentiel_courant(), a)
        with self.assertRaises(Exception):
            s.consulter_referentiel("inconnu")
        s.nouveau()
        self.assertEqual(s.referentiel_courant(), ATELIER)


# ====================================================================== adoption d'une révision sans écart de type
class TestAdoptionRevision(Base):
    def test_politique_seule_adoptee_avec_apercu_confirmation_et_retour_arriere(self):
        a, dep = self.client("Client A")
        s = self.ouvrage(a, automate="Sch - M580")
        self.assertEqual(s.ouvrage.referentiel["revision"], 1)
        publier(dep, [("M580", "interdite", "Standard 2027"), ("M340", "preferee", "")])
        s2 = Session()
        s2.ouvrir(s.chemin)
        ap = s2.apercu_adoption_revision()
        self.assertTrue(ap["adoptable"], ap["raisons"])
        self.assertEqual((ap["revision_avant"], ap["revision_apres"]), (1, 2))
        self.assertEqual(sorted(x["id"] for x in ap["politique"]), ["M340", "M580"])
        self.assertEqual(ap["alertes_avant"], [])
        self.assertTrue(any("R-MAT-01" in m or "M580" in m for m in ap["alertes_apres"]), ap["alertes_apres"])
        self.assertEqual(s2.ouvrage.referentiel["revision"], 1)                 # l'aperçu ne modifie rien
        with self.assertRaisesRegex(RegleMetier, "a changé depuis l'aperçu"):
            s2.adopter_revision("faux", confirmer=True)
        with self.assertRaisesRegex(RegleMetier, "Confirmation explicite"):
            s2.adopter_revision(ap["empreinte"], confirmer=False)
        r = s2.adopter_revision(ap["empreinte"], confirmer=True, motif="Politique 2027")
        self.assertTrue(os.path.isfile(r["sauvegarde"]))
        self.assertEqual(s2.ouvrage.referentiel["revision"], 2)
        self.assertEqual(s2.ouvrage.referentiel["empreinte"], ap["empreinte_apres"])
        self.assertEqual(s2.ouvrage.automate, "Sch - M580")                    # matériel existant conservé
        e = s2.ouvrage.journal_referentiel[-1]
        self.assertEqual((e["action"], e["revision_avant"], e["revision_apres"]), ("adoption de révision", 1, 2))
        self.assertIn("Politique 2027", e["detail"])
        self.assertTrue(s2.anomalies_politique())                              # écart signalé par la recette
        # déjà sur la dernière révision : plus rien à adopter
        self.assertFalse(s2.apercu_adoption_revision()["adoptable"])
        # retour arrière
        s2.annuler_adoption()
        self.assertEqual(s2.ouvrage.referentiel["revision"], 1)

    def test_type_utilise_modifie_renvoie_a_l_adoption_type_par_type(self):
        a, dep = self.client("Client A")
        s = self.ouvrage(a)
        publier(dep, [("M580", "interdite", "")], signal="Défaut capteur (modifié)")
        s2 = Session()
        s2.ouvrir(s.chemin)
        ap = s2.apercu_adoption_revision()
        self.assertFalse(ap["adoptable"])
        self.assertIn("LT", ap["raisons"][0])
        self.assertIn("type par type", ap["raisons"][0])
        with self.assertRaisesRegex(RegleMetier, "type par type"):
            s2.adopter_revision(ap["empreinte"], confirmer=True)
        self.assertEqual(s2.ouvrage.referentiel["revision"], 1)

    def test_ouvrage_a_jour_rien_a_adopter(self):
        a, _ = self.client("Client A")
        s = self.ouvrage(a)
        ap = s.apercu_adoption_revision()
        self.assertFalse(ap["adoptable"])
        self.assertIn("dernière révision", ap["raisons"][0])

    def test_par_le_serveur_fichier_enregistre(self):
        a, dep = self.client("Client A")
        s = self.ouvrage(a)
        publier(dep, [("S7-1500", "deconseillee", "Hors standard")])
        app = self.application()
        with self.assertRaisesRegex(RegleMetier, "Ouvrez d'abord"):
            app.apercu_adoption_revision({})
        with self.assertRaisesRegex(RegleMetier, "Ouvrez d'abord"):
            app.adopter_revision({})
        app.ouvrir({"chemin": s.chemin})
        ap = app.apercu_adoption_revision({})
        self.assertTrue(ap["adoptable"], ap["raisons"])
        with self.assertRaisesRegex(RegleMetier, "Confirmation explicite"):
            app.adopter_revision({"empreinte": ap["empreinte"]})
        r = app.adopter_revision({"empreinte": ap["empreinte"], "confirmer": True, "motif": "Essai"})
        self.assertEqual((r["revision_avant"], r["revision_apres"]), (1, 2))
        self.assertNotIn(os.sep, r["sauvegarde"])                               # nom seul, pas de chemin
        relu = Session()
        relu.ouvrir(s.chemin)
        self.assertEqual(relu.ouvrage.referentiel["revision"], 2)
        self.assertEqual(relu.ouvrage.journal_referentiel[-1]["action"], "adoption de révision")
        app.fermer({})


if __name__ == "__main__":
    unittest.main()
