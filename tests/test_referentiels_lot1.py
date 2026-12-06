"""Lot 1 du référentiel par client (docs/NOTE_CONCEPTION_REFERENTIEL_CLIENT.md § 9, docs/ARCHITECTURE_REFERENTIELS.md).

Registre des référentiels, migration de l'existant en « Atelier (par défaut) » sans changer un octet, socle livré en
lecture seule, création par copie avec provenance, isolation, identifiants stables jamais réutilisés, archivage,
immutabilité des révisions publiées, journal de traçabilité, dossier en lecture seule, abstraction de stockage.
Tous les cas tournent sous Windows comme sous Linux : aucun lien symbolique, aucun droit de fichier POSIX."""
import hashlib
import json
import os
import tempfile
import unittest
import uuid
from contextlib import contextmanager
from unittest import mock

from genvar import chemins, modeles
from genvar.catalogue import Catalogue
from genvar.referentiel_depot import Depot, DepotRefuse, editer, empreinte
from genvar.referentiels import ATELIER, NOM_ATELIER, SOCLE, Registre, RegistreRefuse, donnees_socle
from genvar.stockage import StockageLocal


def empreintes_fichiers(racine):
    """{chemin relatif: sha256} de tous les fichiers sous `racine`."""
    sortie = {}
    for dossier, _, fichiers in os.walk(racine):
        for f in fichiers:
            chemin = os.path.join(dossier, f)
            with open(chemin, "rb") as h:
                sortie[os.path.relpath(chemin, racine).replace("\\", "/")] = hashlib.sha256(h.read()).hexdigest()
    return sortie


def publier_modification(depot, information, auteur="essai"):
    """Brouillon → modification d'un signal → validation → publication ; renvoie le numéro de révision."""
    b = depot.creer_brouillon(auteur)
    donnees, libelle = editer(b["donnees"], "modifier_signal", "LT.TS_B", {"information": information})
    depot.remplacer_donnees(donnees, libelle)
    v = depot.valider(auteur)
    return depot.publier(f"Essai : {information}", v["empreinte_validee"], auteur)["revision"]


def information_lt_b(donnees):
    return next(s for s in donnees["catalogue"]["signaux"] if s["type"] == "LT" and s["code"] == "B")["information"]


class StockageMemoire:
    """Stockage en mémoire : prouve que dépôt et registre ne dépendent que de l'interface `Stockage`."""

    def __init__(self):
        self.fichiers = {}
        self.verrous = set()

    def chemin(self, cle):
        return "memoire://" + cle

    def existe(self, cle):
        return cle in self.fichiers or any(k.startswith(cle + "/") for k in self.fichiers)

    def lire_json(self, cle):
        if cle not in self.fichiers:
            raise FileNotFoundError(cle)
        return json.loads(self.fichiers[cle])

    def ecrire_json(self, cle, donnees, *, remplacer=True, indent=1):
        if not remplacer and cle in self.fichiers:
            raise FileExistsError(cle)
        self.fichiers[cle] = json.dumps(donnees, ensure_ascii=False, indent=indent).encode("utf-8")

    def lire_octets(self, cle):
        return self.fichiers[cle]

    def ecrire_octets(self, cle, octets):
        self.fichiers[cle] = octets

    def lister(self, cle):
        return sorted({k[len(cle) + 1:].split("/")[0] for k in self.fichiers if k.startswith(cle + "/")})

    def deplacer(self, source, cible):
        self.fichiers[cible] = self.fichiers.pop(source)

    def supprimer(self, cle):
        self.fichiers.pop(cle, None)

    @contextmanager
    def verrou(self, cle):
        if cle in self.verrous:
            raise FileExistsError(cle)
        self.verrous.add(cle)
        try:
            yield
        finally:
            self.verrous.discard(cle)


class BaseDonnees(unittest.TestCase):
    def setUp(self):
        self.ancien = os.environ.get("SOREP_DATA_DIR")
        self._dossier = tempfile.TemporaryDirectory(prefix="ogias-referentiels-")
        self.base = self._dossier.name
        os.environ["SOREP_DATA_DIR"] = self.base

    def tearDown(self):
        self._dossier.cleanup()
        if self.ancien is None:
            os.environ.pop("SOREP_DATA_DIR", None)
        else:
            os.environ["SOREP_DATA_DIR"] = self.ancien

    def chemin(self, *parties):
        return os.path.join(self.base, *parties)


class TestMigration(BaseDonnees):
    def preparer_atelier_existant(self):
        """Atelier d'avant les référentiels : cycle démarré, une révision publiée, un brouillon en cours."""
        d = Depot()
        d.initialiser()
        publier_modification(d, "Seuil bas modifié à l'atelier")
        d.creer_brouillon("atelier")
        os.remove(os.path.join(d.racine, "journal_tracabilite.json"))     # dossier tel qu'avant le lot 1
        return d

    def test_migration_sans_changer_un_octet_et_idempotente(self):
        d = self.preparer_atelier_existant()
        avant = empreintes_fichiers(self.base)
        self.assertIn("catalogue.json", avant)
        self.assertIn("referentiel_modeles.json", avant)
        self.assertIn("Referentiel/revisions/R0002.json", avant)
        registre = Registre()
        liste = registre.lister()
        self.assertEqual([r["ident"] for r in liste], [ATELIER])
        atelier = liste[0]
        self.assertEqual(atelier["nom"], NOM_ATELIER)
        self.assertEqual(atelier["statut"], "actif")
        self.assertEqual(atelier["provenance"]["origine"], "existant")
        self.assertEqual(atelier["provenance"]["source_revision"], 2)
        self.assertEqual(atelier["provenance"]["source_empreinte"], empreinte(d.publie()))
        self.assertIsNone(atelier["provenance"]["derive_de"])
        apres = empreintes_fichiers(self.base)
        for f, e in avant.items():
            self.assertEqual(apres[f], e, f)                       # aucun fichier existant modifié ni déplacé
        nouveaux = set(apres) - set(avant)
        self.assertEqual(nouveaux, {"referentiels.json", "Referentiel/journal_tracabilite.json"})
        self.assertEqual(Depot().journal()[-1]["action"], "migration")
        # second accès, autre instance : rien ne change
        with open(self.chemin("referentiels.json"), "rb") as f:
            registre_octets = f.read()
        Registre().lister()
        Registre().obtenir(ATELIER)
        self.assertEqual(empreintes_fichiers(self.base), apres)
        with open(self.chemin("referentiels.json"), "rb") as f:
            self.assertEqual(f.read(), registre_octets)

    def test_atelier_charge_exactement_comme_avant(self):
        self.preparer_atelier_existant()
        registre = Registre()
        self.assertEqual(vars(registre.catalogue_de(ATELIER)), vars(Catalogue.charger()))
        self.assertEqual(registre.modeles_de(ATELIER), modeles.charger())
        self.assertEqual(Catalogue.charger(referentiel=ATELIER).signaux, Catalogue.charger().signaux)
        self.assertEqual(registre.depot_de(ATELIER).f_catalogue, Depot().f_catalogue)
        self.assertEqual(Depot().f_catalogue, chemins.fichier_catalogue_utilisateur())
        self.assertEqual(Depot().racine, self.chemin("Referentiel"))

    def test_installation_vierge(self):
        registre = Registre()
        self.assertEqual([r["ident"] for r in registre.lister()], [ATELIER])
        self.assertEqual(registre.par_defaut(), ATELIER)
        self.assertFalse(os.path.exists(self.chemin("catalogue.json")))           # l'Atelier lit toujours le socle
        self.assertIsNone(Depot().head())                                       # cycle non démarré, comme avant
        self.assertEqual(registre.catalogue_de(ATELIER).signaux,
                         Catalogue.charger(chemins.fichier_catalogue_origine()).signaux)
        self.assertEqual(registre.obtenir(ATELIER)["provenance"]["source_empreinte"], empreinte(donnees_socle()))

    def test_dossier_en_lecture_seule(self):
        avant = empreintes_fichiers(self.base)
        refus = PermissionError("lecture seule")
        with mock.patch.object(StockageLocal, "ecrire_json", side_effect=refus), \
                mock.patch.object(StockageLocal, "ecrire_octets", side_effect=refus), \
                mock.patch.object(StockageLocal, "verrou", side_effect=refus):
            registre = Registre()
            self.assertEqual([r["ident"] for r in registre.lister()], [ATELIER])  # registre en mémoire
            self.assertTrue(registre.lecture_seule)
            self.assertEqual(registre.catalogue_de(ATELIER).signaux, Catalogue.charger().signaux)
            self.assertFalse(Depot().initialiser())                             # comme avant : refus silencieux
            with self.assertRaises(RegistreRefuse):
                registre.creer_par_copie("Client lecture seule")
            with self.assertRaises(RegistreRefuse):
                registre.renommer(ATELIER, "Autre nom")
        self.assertEqual(empreintes_fichiers(self.base), avant)                 # rien n'a été écrit

    def test_registre_illisible_jamais_ecrase(self):
        with open(self.chemin("referentiels.json"), "w", encoding="utf-8") as f:
            f.write("{ pas du json")
        with self.assertRaises(RegistreRefuse):
            Registre().lister()
        with open(self.chemin("referentiels.json"), encoding="utf-8") as f:
            self.assertEqual(f.read(), "{ pas du json")


class TestCreationIsolation(BaseDonnees):
    def setUp(self):
        super().setUp()
        self.registre = Registre()
        socle = os.path.join(chemins.dossier_ressources())
        self.socle_avant = {f: e for f, e in empreintes_fichiers(socle).items() if f.endswith(".json")}

    def test_copie_du_socle_avec_provenance(self):
        r = self.registre.creer_par_copie("Client A", SOCLE, client="Client A SA", auteur="ingénieur",
                                          motif="Nouveau client")
        self.assertRegex(r["ident"], r"^[0-9a-f]{32}$")
        self.assertEqual(r["emplacement"], f"Referentiel/clients/{r['ident']}")
        self.assertEqual(r["client"], "Client A SA")
        p = r["provenance"]
        self.assertEqual((p["origine"], p["source"], p["source_revision"]), ("socle", SOCLE, None))
        self.assertEqual(p["source_empreinte"], empreinte(donnees_socle()))
        self.assertIsNone(p["derive_de"])
        depot = self.registre.depot_de(r["ident"])
        self.assertEqual(depot.racine, self.chemin("Referentiel", "clients", r["ident"]))
        self.assertTrue(os.path.isfile(self.chemin("Referentiel", "clients", r["ident"], "catalogue.json")))
        self.assertEqual(depot.head()["revision"], 1)
        self.assertEqual(depot.revision(1)["empreinte"], p["source_empreinte"])  # copie fidèle, vérifiable
        self.assertEqual(depot.revision(1)["auteur"], "ingénieur")
        self.assertIn("Nouveau client", depot.revision(1)["motif"])
        self.assertEqual(depot.etat()["incoherence"], "")
        self.assertFalse(os.path.exists(self.chemin("catalogue.json")))           # l'Atelier n'est pas touché
        self.assertEqual(self.registre.obtenir(r["ident"])["nom"], "Client A")

    def test_isolation_entre_referentiels_atelier_et_socle(self):
        a = self.registre.creer_par_copie("Client A")["ident"]
        b = self.registre.creer_par_copie("Client B", a)["ident"]
        Depot().initialiser()
        atelier_avant = empreintes_fichiers(self.chemin("Referentiel"))
        atelier_avant = {f: e for f, e in atelier_avant.items() if not f.startswith("clients/")}
        b_avant = empreintes_fichiers(self.chemin("Referentiel", "clients", b))
        depot_a = self.registre.depot_de(a)
        self.assertEqual(publier_modification(depot_a, "Seuil bas propre au client A"), 2)
        self.assertEqual(information_lt_b(depot_a.publie()), "Seuil bas propre au client A")
        self.assertEqual(self.registre.catalogue_de(a).version.split(" ")[0], "R0002")
        # B, l'Atelier et le socle sont inchangés
        self.assertEqual(empreintes_fichiers(self.chemin("Referentiel", "clients", b)), b_avant)
        self.assertNotEqual(information_lt_b(self.registre.depot_de(b).publie()), "Seuil bas propre au client A")
        atelier_apres = {f: e for f, e in empreintes_fichiers(self.chemin("Referentiel")).items()
                         if not f.startswith("clients/")}
        self.assertEqual(atelier_apres, atelier_avant)
        self.assertNotIn("client A", " ".join(s["information"] for s in Catalogue.charger().signaux))
        socle_apres = {f: e for f, e in empreintes_fichiers(chemins.dossier_ressources()).items() if f.endswith(".json")}
        self.assertEqual(socle_apres, self.socle_avant)
        # un brouillon dans A ne se voit pas dans B
        depot_a.creer_brouillon("a")
        self.assertIsNone(self.registre.depot_de(b).brouillon())
        self.assertIsNone(Depot().brouillon())

    def test_copie_d_une_revision_publiee_d_un_autre_referentiel(self):
        a = self.registre.creer_par_copie("Client A")["ident"]
        depot_a = self.registre.depot_de(a)
        publier_modification(depot_a, "Version 2 de A")
        publier_modification(depot_a, "Version 3 de A")
        r1 = self.registre.creer_par_copie("Depuis A R2", a, revision=2)
        self.assertEqual(r1["provenance"]["origine"], "copie")
        self.assertEqual((r1["provenance"]["source"], r1["provenance"]["source_revision"]), (a, 2))
        self.assertEqual(r1["provenance"]["source_empreinte"], depot_a.revision(2)["empreinte"])
        self.assertEqual(information_lt_b(self.registre.depot_de(r1["ident"]).publie()), "Version 2 de A")
        r2 = self.registre.creer_par_copie("Depuis A dernière", a)
        self.assertEqual(r2["provenance"]["source_revision"], 3)
        self.assertEqual(information_lt_b(self.registre.depot_de(r2["ident"]).publie()), "Version 3 de A")
        actions = [(e["action"], e["revision"]) for e in depot_a.journal()]
        self.assertIn(("copie", 2), actions)
        self.assertIn(("copie", 3), actions)
        with self.assertRaises(RegistreRefuse):
            self.registre.creer_par_copie("Révision absente", a, revision=9)
        with self.assertRaises(RegistreRefuse):
            self.registre.creer_par_copie("Source absente", "0" * 32)

    def test_copie_de_l_atelier(self):
        Depot().initialiser()
        publier_modification(Depot(), "Propre à l'atelier")
        r = self.registre.creer_par_copie("Copie atelier", ATELIER)
        self.assertEqual((r["provenance"]["source"], r["provenance"]["source_revision"]), (ATELIER, 2))
        self.assertEqual(information_lt_b(self.registre.depot_de(r["ident"]).publie()), "Propre à l'atelier")

    def test_identifiants_stables_et_jamais_reutilises(self):
        a = self.registre.creer_par_copie("Client A", client="X")
        renomme = self.registre.renommer(a["ident"], "Client A (eau potable)", client="Y")
        self.assertEqual(renomme["ident"], a["ident"])
        self.assertEqual(Registre().obtenir(a["ident"])["nom"], "Client A (eau potable)")
        self.assertEqual(Registre().obtenir(a["ident"])["client"], "Y")
        self.assertEqual(self.registre.depot_de(a["ident"]).journal()[-1]["action"], "renommage")
        with self.assertRaises(RegistreRefuse):
            self.registre.creer_par_copie("client a (EAU potable)")                 # nom déjà pris
        with self.assertRaises(RegistreRefuse):
            self.registre.creer_par_copie("   ")
        # un uuid déjà attribué n'est jamais repris
        deja = uuid.UUID(hex=a["ident"])
        neuf = uuid.uuid4()
        with mock.patch("genvar.referentiels.uuid.uuid4", side_effect=[deja, neuf]):
            b = self.registre.creer_par_copie("Client B")
        self.assertEqual(b["ident"], neuf.hex)
        with open(self.chemin("referentiels.json"), encoding="utf-8") as f:
            attribues = json.load(f)["identifiants_attribues"]
        self.assertEqual(attribues, [ATELIER, a["ident"], b["ident"]])
        # un identifiant n'est jamais un chemin
        for mauvais in ("../x", "..", "A/B", "C:\\x", ""):
            with self.assertRaises(ValueError):
                Depot(self.base, mauvais or "/")
            with self.assertRaises(RegistreRefuse):
                self.registre.depot_de(mauvais)


class TestCycleDeVie(BaseDonnees):
    def setUp(self):
        super().setUp()
        self.registre = Registre()
        self.a = self.registre.creer_par_copie("Client A", auteur="ingénieur")["ident"]
        self.depot = self.registre.depot_de(self.a)

    def test_archivage_et_desarchivage(self):
        with self.assertRaises(RegistreRefuse):
            self.registre.archiver(self.a, "")                                      # motif obligatoire
        self.depot.creer_brouillon("x")
        with self.assertRaises(RegistreRefuse):
            self.registre.archiver(self.a, "Fin de contrat")                        # brouillon en cours
        self.depot.abandonner()
        r = self.registre.archiver(self.a, "Fin de contrat", auteur="chef")
        self.assertEqual((r["statut"], r["archive_par"], r["motif_archivage"]), ("archivé", "chef", "Fin de contrat"))
        with self.assertRaises(RegistreRefuse):
            self.registre.archiver(self.a, "encore")
        # lisible et copiable, mais plus de brouillon ni de nouvel ouvrage
        self.assertEqual(self.depot.head()["revision"], 1)
        self.assertTrue(self.registre.catalogue_de(self.a).signaux)
        self.assertEqual(self.depot.revision(1)["numero"], 1)
        for operation in (lambda: self.depot.creer_brouillon("x"), lambda: self.depot.restaurer_en_brouillon(1, "x"),
                          lambda: self.depot.recuperer_brouillon(self.depot.brouillons_supprimes()[0])):
            with self.assertRaises(DepotRefuse):
                operation()
        with self.assertRaises(RegistreRefuse):
            self.registre.exiger_choisissable(self.a)
        self.assertNotIn(self.a, [x["ident"] for x in self.registre.lister(inclure_archives=False)])
        self.assertIn(self.a, [x["ident"] for x in self.registre.lister()])
        copie = self.registre.creer_par_copie("Reprise de A", self.a)
        self.assertEqual(copie["provenance"]["source"], self.a)
        # désarchivage explicite
        self.registre.desarchiver(self.a, "Contrat renouvelé")
        self.assertEqual(self.registre.exiger_choisissable(self.a)["statut"], "actif")
        self.assertEqual(self.depot.creer_brouillon("x")["base_revision"], 1)
        actions = [e["action"] for e in self.depot.journal()]
        self.assertLess(actions.index("archivage"), actions.index("désarchivage"))

    def test_le_referentiel_par_defaut_ne_s_archive_pas(self):
        with self.assertRaises(RegistreRefuse):
            self.registre.archiver(ATELIER, "essai")
        self.assertEqual(self.registre.obtenir(ATELIER)["statut"], "actif")

    def test_revision_publiee_immuable(self):
        publier_modification(self.depot, "Révision 2")
        self.assertEqual(self.depot.verifier_revisions(), [])
        f = os.path.join(self.depot.dossier_revisions, "R0001.json")
        # écriture refusée sur une révision publiée
        with self.assertRaises(FileExistsError):
            self.depot.stockage.ecrire_json(f"{self.depot.cle_racine}/revisions/R0001.json", {}, remplacer=False)
        with self.assertRaises(DepotRefuse):
            self.depot._ecrire(f"{self.depot.cle_racine}/revisions/R0001.json", {}, remplacer=False)
        # altération détectée par empreinte
        with open(f, encoding="utf-8") as h:
            r1 = json.load(h)
        r1["donnees"]["catalogue"]["signaux"][0]["information"] = "altéré hors cycle"
        with open(f, "w", encoding="utf-8") as h:
            json.dump(r1, h)
        with self.assertRaises(DepotRefuse):
            self.depot.revision(1)
        self.assertTrue(any("R0001" in m and "altérée" in m for m in self.depot.verifier_revisions()))
        with self.assertRaises(RegistreRefuse):
            self.registre.creer_par_copie("Copie de R1 altérée", self.a, revision=1)
        # altération de la révision en tête : tout nouveau brouillon est refusé
        f2 = os.path.join(self.depot.dossier_revisions, "R0002.json")
        with open(f2, encoding="utf-8") as h:
            r2 = json.load(h)
        r2["donnees"]["catalogue"]["signaux"][0]["information"] = "altéré"
        with open(f2, "w", encoding="utf-8") as h:
            json.dump(r2, h)
        with self.assertRaises(DepotRefuse):
            self.depot.creer_brouillon("x")

    def test_publication_refusee_si_le_numero_suivant_existe_deja(self):
        b = self.depot.creer_brouillon("x")
        donnees, lib = editer(b["donnees"], "modifier_signal", "LT.TS_B", {"information": "Nouveau"})
        self.depot.remplacer_donnees(donnees, lib)
        v = self.depot.valider("x")
        intrus = os.path.join(self.depot.dossier_revisions, "R0002.json")
        with open(intrus, "w", encoding="utf-8") as h:
            json.dump({"numero": 2}, h)
        avant = empreintes_fichiers(self.depot.racine)
        with self.assertRaises(DepotRefuse):
            self.depot.publier("Essai", v["empreinte_validee"], "x")
        self.assertEqual(empreintes_fichiers(self.depot.racine), avant)
        self.assertEqual(self.depot.head()["revision"], 1)

    def test_journal_de_tracabilite(self):
        publier_modification(self.depot, "Révision 2", auteur="redacteur")
        self.depot.restaurer_en_brouillon(1, "redacteur")
        self.depot.abandonner()
        self.registre.archiver(self.a, "Clôture", auteur="chef")
        j = self.depot.journal()
        self.assertEqual([e["action"] for e in j],
                         ["création", "brouillon", "validation", "publication", "restauration", "abandon", "archivage"])
        self.assertEqual([e["numero"] for e in j], list(range(1, len(j) + 1)))
        creation, publication = j[0], j[3]
        self.assertEqual((creation["auteur"], creation["revision"]), ("ingénieur", 1))
        self.assertEqual(creation["empreinte"], self.depot.revision(1)["empreinte"])
        self.assertEqual((publication["auteur"], publication["revision"], publication["motif"]),
                         ("redacteur", 2, "Essai : Révision 2"))
        self.assertEqual(publication["empreinte"], self.depot.revision(2)["empreinte"])
        self.assertTrue(all(e["date"] for e in j))
        self.assertEqual(j[-1]["auteur"], "chef")
        self.assertEqual(self.depot.verifier_journal(), [])
        # une entrée modifiée à la main est détectée (traçabilité, pas preuve infalsifiable)
        f = os.path.join(self.depot.racine, "journal_tracabilite.json")
        with open(f, encoding="utf-8") as h:
            contenu = json.load(h)
        contenu["entrees"][2]["auteur"] = "quelqu'un d'autre"
        with open(f, "w", encoding="utf-8") as h:
            json.dump(contenu, h)
        self.assertTrue(self.depot.verifier_journal())

    def test_journal_impossible_n_annule_pas_l_operation(self):
        with mock.patch.object(Depot, "journal", side_effect=OSError("disque plein")):
            b = self.depot.creer_brouillon("x")
        self.assertEqual(self.depot.brouillon()["base_revision"], b["base_revision"])


class TestOuvrageExistant(BaseDonnees):
    def test_ouvrage_existant_inchange_apres_migration_et_publication_ailleurs(self):
        from genvar.modele import Ouvrage
        from sorep_web.serveur import Application
        app = Application()
        app.appeler("nouveau", {"mode": "Neuf"})
        app.listes_ouvrage_action({"action": "ajouter", "groupe": "lieux", "code": "XTST", "libelle": "Lieu fictif"})
        app.appeler("fiche_ouvrage", {"action": "creer", "identification": {
            "lieu": "XTST", "code_ouvrage": "RV", "numero_ouvrage": "47", "libelle": "Essai référentiels",
            "automate": "Sch - M580", "revision": "A"}})
        i = app.appeler("ajouter_equipement", {"type": "LT", "numero": "01", "se": "00"})["ident"]
        app.appeler("decider_proposition", {"ident_eq": i, "decision": "retenir"})
        app._sauver()
        chemin = app.s.chemin
        noms = sorted(v.nom for v in app.s.variables())
        app.appeler("fermer", {})
        with open(chemin, "rb") as f:
            octets = f.read()
        registre = Registre()
        a = registre.creer_par_copie("Client A")["ident"]
        publier_modification(registre.depot_de(a), "Seuil bas du client A")
        o = Ouvrage.ouvrir(chemin)
        self.assertNotIn("client A", json.dumps(o.catalogue_snapshot, ensure_ascii=False))
        app = Application()
        app.appeler("ouvrir", {"chemin": chemin})
        self.assertEqual(sorted(v.nom for v in app.s.variables()), noms)
        self.assertNotIn("Seuil bas du client A", [s["information"] for s in app.s.catalogue.signaux])
        app.appeler("fermer", {})
        with open(chemin, "rb") as f:
            self.assertEqual(f.read(), octets)                                    # jamais réécrit par l'ouverture


class TestStockage(unittest.TestCase):
    def test_cles_hors_racine_refusees(self):
        with tempfile.TemporaryDirectory() as d:
            s = StockageLocal(d)
            for cle in ("../x.json", "a/../../x.json", "", "/", "C:/x.json"):
                with self.assertRaises(ValueError):
                    s.chemin(cle)
            self.assertEqual(s.chemin("Referentiel/head.json"), os.path.join(d, "Referentiel", "head.json"))
            s.ecrire_json("a/b.json", {"x": 1})
            self.assertEqual(s.lire_json("a/b.json"), {"x": 1})
            self.assertEqual(s.lister("a"), ["b.json"])
            self.assertEqual(s.lister("absent"), [])
            with s.verrou("a/.lock"):
                with self.assertRaises(FileExistsError):
                    with s.verrou("a/.lock"):
                        pass
            self.assertFalse(s.existe("a/.lock"))
            self.assertEqual([f for f in os.listdir(os.path.join(d, "a")) if f.endswith(".tmp")], [])

    def test_registre_et_depot_sur_un_autre_stockage(self):
        """Le cycle complet tourne sur un stockage en mémoire : rien n'est écrit sur le disque."""
        with tempfile.TemporaryDirectory() as d:
            memoire = StockageMemoire()
            registre = Registre(d, stockage=memoire)
            a = registre.creer_par_copie("Client mémoire")["ident"]
            depot = registre.depot_de(a)
            self.assertEqual(publier_modification(depot, "En mémoire"), 2)
            self.assertEqual(information_lt_b(depot.publie()), "En mémoire")
            self.assertEqual(registre.catalogue_de(a).version.split(" ")[0], "R0002")
            self.assertIn("Referentiel/clients/" + a + "/revisions/R0002.json", memoire.fichiers)
            self.assertIn("referentiels.json", memoire.fichiers)
            self.assertEqual(os.listdir(d), [])


if __name__ == "__main__":
    unittest.main()
