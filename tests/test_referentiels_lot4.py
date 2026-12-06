"""Lot 4 du référentiel par client (docs/NOTE_CONCEPTION_REFERENTIEL_CLIENT.md § 8.6 et § 9,
docs/ARCHITECTURE_REFERENTIELS.md § 14) : packages d'échange entre postes.

Deux dossiers de données jouent deux postes. Aller-retour à l'identique (empreintes, octets des révisions publiées et
des ouvrages), package altéré refusé AVANT toute écriture (aucun fichier créé), conflits de révisions, import comme
copie avec provenance, élément identique non dupliqué, confidentialité entre clients, version de format inconnue,
import interrompu sans trace, données existantes inchangées, cas d'erreur, actions du serveur sous jeton d'accès.
Données fictives (lieu XTST). Aucun lien symbolique ni droit POSIX : chemins portables (Windows et Linux)."""
import base64
import copy
import hashlib
import http.client
import io
import json
import os
import tempfile
import threading
import unittest
import zipfile
from unittest import mock

from genvar import (attributs, chemins, formats_appris as fa, gammes_materiel as gm, materiel,
                    modeles_livrables as ml, packages, perimetres, profils_import, standards)
from genvar.modele import Equipement, Ouvrage
from genvar.packages import PackageRefuse
from genvar.referentiel_depot import Depot, DepotRefuse, editer
from genvar.referentiels import SOCLE, Registre
from genvar.session import RegleMetier, Session
from genvar.stockage import StockageLocal

EXEMPLE_ES = ("Nom;Adresse;Type;Commentaire\r\n"
              "DI_POMPE_1;%I0.3.0;EBOOL;Marche pompe 1\r\n"
              "AI_NIVEAU;%IW0.4.0;INT;Niveau bâche\r\n").encode("cp1252")
GABARIT = b"PK\x03\x04 classeur fictif d'essai"
MODELE = "Rep;Nom\r\n<#DEBUT_VARIABLES#>\r\n<#REPERE#>;<#NOM#>\r\n<#FIN_VARIABLES#>\r\n".encode("utf-8")
GAMME = {"code": "XS-1000", "nom": "Gamme XS-1000 (fictive)", "constructeur": "Fictif", "motifs": ["XS-1000"],
         "emplacements_cpu": 1, "racks": [{"reference": "RACK-8 (fictif)", "positions": 8}],
         "cartes": [{"reference": "DI 16 (fictif)", "nature": "ET", "voies": 16},
                    {"reference": "DQ 16 (fictif)", "nature": "ST", "voies": 16},
                    {"reference": "AI 8 (fictif)", "nature": "EA", "voies": 8},
                    {"reference": "AQ 4 (fictif)", "nature": "SA", "voies": 4}],
         "processeurs": [], "alimentations": []}
ATTRIBUT = {"code": "PUISSANCE_KW", "nom": "Puissance", "type": "nombre", "unite": "kW", "types": ["PM"],
            "obligatoire": True}
SECRET_B = "Fichier confidentiel du client B"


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


def publier(depot, information, auteur="essai"):
    b = depot.creer_brouillon(auteur)
    donnees, libelle = editer(b["donnees"], "modifier_signal", "LT.TS_B", {"information": information})
    depot.remplacer_donnees(donnees, libelle)
    v = depot.valider(auteur)
    return depot.publier(f"Essai : {information}", v["empreinte_validee"], auteur)["revision"]


def reecrire(archive, manifeste=None, entrees=None, retirer=(), ajouter=None, signer=True):
    """Package modifié : `manifeste(m)` modifie le manifeste, `entrees` remplace des octets, `retirer` enlève des
    entrées, `ajouter` ajoute des entrées brutes ; `signer` recalcule l'empreinte globale."""
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        m = json.loads(z.read(packages.MANIFESTE))
        contenus = {n: z.read(n) for n in z.namelist() if n != packages.MANIFESTE}
    if manifeste:
        manifeste(m)
    if signer:
        m["empreinte_globale"] = packages.empreinte_manifeste(m)
    contenus.update(entrees or {})
    sortie = io.BytesIO()
    with zipfile.ZipFile(sortie, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(packages.MANIFESTE, json.dumps(m))
        for n, o in contenus.items():
            if n not in retirer:
                z.writestr(n, o)
        for n, o in (ajouter or {}).items():
            z.writestr(n, o)
    return sortie.getvalue()


def decisions(apercu, **forcees):
    """Action proposée pour chaque élément, sauf celles forcées par type d'élément (`referentiel="copie"`…)."""
    return {a["cle"]: forcees.get(a["type"], a["action_proposee"]) for a in apercu["elements"]}


class Base(unittest.TestCase):
    """Deux postes : `self.source` et `self.cible`, deux dossiers de données distincts."""

    def setUp(self):
        self.ancien = os.environ.get("SOREP_DATA_DIR")
        self._a = tempfile.TemporaryDirectory(prefix="ogias-lot4-a-")
        self._b = tempfile.TemporaryDirectory(prefix="ogias-lot4-b-")
        self.source, self.cible = self._a.name, self._b.name
        self.poste(self.source)

    def tearDown(self):
        materiel._CACHE.clear()
        self._a.cleanup()
        self._b.cleanup()
        if self.ancien is None:
            os.environ.pop("SOREP_DATA_DIR", None)
        else:
            os.environ["SOREP_DATA_DIR"] = self.ancien

    def poste(self, dossier):
        os.environ["SOREP_DATA_DIR"] = dossier
        materiel._CACHE.clear()

    def ouvrage(self, ident, nom, lieu="XTST"):
        s = Session()
        s.nouveau(False)
        s.definir("lieu", lieu)
        s.definir("code_ouvrage", "RV")
        s.ouvrage.numero_ouvrage = "01"
        s.lier_referentiel(ident)
        s.ajouter_sous_ensemble("00")
        s.ajouter_equipement(Equipement("00", "PM", "01"))
        chemin = os.path.join(chemins.dossier_projets(), f"{nom}.ouvrage.json")
        s.enregistrer(chemin)
        return chemin

    def preparer_source(self):
        """Poste source : client A (R0001 à R0003, bibliothèques complètes, standard, ouvrage) et client B."""
        self.poste(self.source)
        reg = Registre()
        self.a = reg.creer_par_copie("Client A", SOCLE, client="A")["ident"]
        self.b = reg.creer_par_copie("Client B", SOCLE, client="B")["ident"]
        publier(reg.depot_de(self.a), "Défaut A1")
        publier(reg.depot_de(self.a), "Défaut A2")
        d = fa.definir(fa.analyser(EXEMPLE_ES, "es.csv"), {})
        self.format_a = fa.enregistrer("Format du client A", "es_physiques", "Outil A", {**d, "type_fichier": "xlsx"},
                                       "PLCTags.xlsx", GABARIT, referentiel=self.a)
        self.modele_a = ml.importer("Modèle A", "liste.csv", MODELE, referentiel=self.a)
        self.profil_a = profils_import.enregistrer("Profil A", "inventaire", {"repere": "Code"}, self.a)
        gm.enregistrer(copy.deepcopy(GAMME), referentiel=self.a)
        attributs.creer(ATTRIBUT, self.a)
        plages = standards._briques_initiales()["adressage"]["plages"]
        self.brique_a, _ = standards.creer_brique("adressage", "Plan du client A", {"plages": plages,
                                                                                    "decalage_modbus": 0}, self.a)
        self.standard_a = standards.creer_standard("Standard du client A", "", {
            "charte": "charte-ogias", "adressage": self.brique_a["ident"], "outils": "outils-topkapi",
            "referentiel": self.a})
        self.ouvrage_a = self.ouvrage(self.a, "XTSTRV01")
        profils_import.enregistrer(SECRET_B, "inventaire", {"repere": "Code"}, self.b)
        publier(reg.depot_de(self.b), "Défaut B1")
        self.ouvrage_b = self.ouvrage(self.b, "XTSTRV02")

    def exporter(self, **selection):
        self.poste(self.source)
        return packages.exporter(selection, auteur="Auteur source", motif="Essai")[1]

    def importer(self, archive, **forcees):
        """Aperçu puis application (actions proposées sauf celles forcées) sur le poste cible."""
        self.poste(self.cible)
        ap = packages.analyser(archive)
        return ap, packages.appliquer(archive, decisions(ap, **forcees), ap["empreinte"], confirmer=True,
                                      auteur="Auteur cible", motif="Réception")


# ====================================================================== format, intégrité, aller-retour
class TestFormat(Base):
    def test_manifeste_complet_et_noms_d_entrees_surs(self):
        self.preparer_source()
        archive = self.exporter(contenu="referentiel", referentiel=self.a, bibliotheques=True)
        with zipfile.ZipFile(io.BytesIO(archive)) as z:
            m = json.loads(z.read(packages.MANIFESTE))
            noms = [n for n in z.namelist() if n != packages.MANIFESTE]
        for champ in ("format", "version_format", "ident", "cree_le", "auteur", "ogias_version", "ogias_version_min",
                      "contenu", "entrees", "empreinte_globale"):
            self.assertIn(champ, m)
        self.assertEqual((m["format"], m["version_format"], m["auteur"]), ("ogias-package", 1, "Auteur source"))
        self.assertEqual(m["empreinte_globale"], packages.empreinte_manifeste(m))
        self.assertEqual(sorted(noms), sorted(m["entrees"]))
        for n in noms:
            self.assertRegex(n, packages.RE_ENTREE)
            self.assertNotIn("..", n.split("/"))
        types = {e["type"] for e in m["contenu"]}
        self.assertEqual(types, {"referentiel", "bibliotheque", "brique", "standard"})
        ref = next(e for e in m["contenu"] if e["type"] == "referentiel")
        self.assertEqual([r["numero"] for r in ref["revisions"]], [1, 2, 3])
        self.assertEqual({e["categorie"] for e in m["contenu"] if e["type"] == "bibliotheque"},
                         set(packages.CATEGORIES))
        paquet = packages.lire(archive)
        self.assertEqual(paquet.resume()["elements"]["referentiel"], 1)
        # l'export est tracé dans le journal du référentiel exporté
        self.assertEqual(Registre().depot_de(self.a).journal()[-1]["action"], "export de package")


class TestAllerRetour(Base):
    def test_referentiel_avec_revisions_et_bibliotheques_a_l_identique(self):
        self.preparer_source()
        depot_a = Registre().depot_de(self.a)
        revisions_source = {n: depot_a.octets_revision(n) for n in (1, 2, 3)}
        tete_source = depot_a.head()["empreinte"]
        biblio_source = {c: [(e, perimetres.empreinte_element(e, [perimetres.lire_annexe(c, self.a, e[
            perimetres.categorie(c).ident], r) for r in range(len(perimetres.categorie(c).annexes))]))
            for e in perimetres.lire(c, self.a)] for c in packages.CATEGORIES}
        archive = self.exporter(contenu="referentiel", referentiel=self.a, bibliotheques=True)
        ap, r = self.importer(archive)
        self.assertTrue(all(a["etat"] == "nouveau" for a in ap["elements"]), ap["elements"])
        self.assertEqual(r["resume"]["échec"], 0, r["resultats"])
        reg = Registre()
        entree = reg.obtenir(self.a)                              # identifiant stable conservé
        self.assertEqual(entree["provenance"]["origine"], "package")
        self.assertEqual(entree["provenance"]["source_empreinte"], tete_source)
        self.assertEqual(entree["provenance"]["package"]["auteur"], "Auteur source")
        self.assertEqual(entree["provenance"]["package"]["empreinte"], ap["package"]["empreinte_globale"])
        depot = reg.depot_de(self.a)
        for n, o in revisions_source.items():                    # octets des révisions publiées conservés
            self.assertEqual(depot.octets_revision(n), o)
        self.assertEqual(depot.head()["empreinte"], tete_source)
        self.assertEqual(depot.verifier_revisions(), [])
        self.assertEqual(depot.journal()[-1]["action"], "import de package")
        self.assertEqual(depot.verifier_journal(), [])
        self.assertTrue(os.path.isfile(os.path.join(depot.racine, "imports", ap["package"]["ident"],
                                                    "journal_tracabilite.json")))
        for c, liste in biblio_source.items():                   # bibliothèques : mêmes empreintes, provenance
            cat = perimetres.categorie(c)
            locaux = {e[cat.ident]: e for e in perimetres.lire(c, self.a)}
            for e, emp in liste:
                local = locaux[e[cat.ident]]
                annexes = [perimetres.lire_annexe(c, self.a, local[cat.ident], k) for k in range(len(cat.annexes))]
                self.assertEqual(perimetres.empreinte_element(local, annexes), emp, c)
                self.assertEqual(local["provenance"]["origine"], "package")
        self.assertEqual(fa.gabarit(fa.trouver(self.format_a["ident"], self.a), self.a), GABARIT)
        self.assertEqual(materiel.gamme("XS-1000 CPU", self.a), "XS-1000")
        st = standards.trouver(self.standard_a["ident"])
        self.assertEqual(packages.empreinte_standard(st), packages.empreinte_standard(self.standard_a))
        self.assertEqual(standards.referentiel_du_standard(st), self.a)
        self.assertIn(self.brique_a["ident"], [b["ident"] for b in standards.bibliotheque(self.a)["adressage"]])
        # second import : tout est identique, rien n'est dupliqué
        avant = instantane(self.cible)
        ap2, r2 = self.importer(archive)
        self.assertEqual({a["etat"] for a in ap2["elements"]}, {"identique"})
        self.assertEqual(r2["resume"]["identique"], len(ap2["elements"]))
        apres = instantane(self.cible)
        self.assertEqual({k: v for k, v in apres.items() if k != packages.JOURNAL_IMPORTS},
                         {k: v for k, v in avant.items() if k != packages.JOURNAL_IMPORTS})
        self.assertEqual(len(packages.journal_imports()), 2)

    def test_standard_a_l_identique(self):
        self.preparer_source()
        archive = self.exporter(contenu="standard", standard=self.standard_a["ident"])
        types = [e["type"] for e in packages.lire(archive).elements]
        self.assertEqual(sorted(types), ["brique", "referentiel", "standard"])     # dépendances, pas de bibliothèque
        _, r = self.importer(archive)
        self.assertEqual(r["resume"]["échec"], 0, r["resultats"])
        st = standards.trouver(self.standard_a["ident"])
        self.assertEqual(packages.empreinte_standard(st), packages.empreinte_standard(self.standard_a))
        self.assertEqual(st["provenance"]["origine"], "package")
        b = next(x for x in standards._charger()["bibliotheque"]["adressage"] if x["ident"] == self.brique_a["ident"])
        self.assertEqual(packages.empreinte_brique(b), packages.empreinte_brique(self.brique_a))
        self.assertEqual(standards.perimetre_brique(b), self.a)

    def test_ouvrage_a_l_identique_avec_sa_reference_et_sa_copie_figee(self):
        self.preparer_source()
        source = octets(self.ouvrage_a)
        archive = self.exporter(contenu="ouvrages", ouvrages=[self.ouvrage_a])
        _, r = self.importer(archive)
        self.assertEqual(r["resume"]["échec"], 0, r["resultats"])
        recu = os.path.join(self.cible, "Projets", "XTSTRV01.ouvrage.json")
        self.assertEqual(octets(recu), source)                     # fichier transporté à l'octet
        s = Session()
        s.ouvrir(recu)
        self.assertEqual(s.avertissement_ouverture, "")
        self.assertEqual(s.referentiel_courant(), self.a)
        self.assertEqual(s.etat_rattachement()["anomalies"], [])
        self.assertEqual(s.ouvrage.catalogue_snapshot, Ouvrage.ouvrir(recu).catalogue_snapshot)
        self.assertEqual([(x["cle"], x["resultat"]) for x in packages.journal_imports()[-1]["elements"]],
                         [(f"referentiel:{self.a}", "importé"), (f"ouvrage:{s.ouvrage.ident_projet}", "importé")])

    def test_session_export_de_l_ouvrage_ouvert(self):
        self.preparer_source()
        s = Session()
        s.ouvrir(self.ouvrage_a)
        nom, archive = s.exporter_package({"contenu": "ouvrage_ouvert"})
        self.assertTrue(nom.startswith("OGIAS_package_Client_A_") and nom.endswith(".zip"))
        self.assertEqual([e["type"] for e in packages.lire(archive).elements], ["referentiel", "ouvrage"])
        s.modifie = True
        with self.assertRaises(RegleMetier):
            s.exporter_package({"contenu": "ouvrage_ouvert"})
        with self.assertRaises(RegleMetier):
            Session().exporter_package({"contenu": "ouvrage_ouvert"})


# ====================================================================== confidentialité
class TestConfidentialite(Base):
    def test_export_d_un_ouvrage_de_a_ne_contient_rien_de_b(self):
        self.preparer_source()
        for biblio in (False, True):
            with self.subTest(bibliotheques=biblio):
                archive = self.exporter(contenu="ouvrages", ouvrages=[self.ouvrage_a], bibliotheques=biblio)
                p = packages.lire(archive)
                self.assertEqual({e.get("referentiel", e.get("ident")) for e in p.elements}, {self.a})
                if not biblio:                     # sans demande explicite : son référentiel et sa copie figée
                    self.assertEqual(sorted(e["type"] for e in p.elements), ["ouvrage", "referentiel"])
                tout = archive + b"".join(p.entrees.values())
                for interdit in (self.b, "Client B", SECRET_B, "XTSTRV02"):
                    self.assertNotIn(interdit.encode("utf-8"), tout)
                    self.assertNotIn(json.dumps(interdit).encode("utf-8"), tout)

    def test_ouvrages_de_deux_clients_refuses_dans_un_meme_package(self):
        self.preparer_source()
        with self.assertRaisesRegex(PackageRefuse, "confidentialité"):
            self.exporter(contenu="ouvrages", ouvrages=[self.ouvrage_a, self.ouvrage_b])

    def test_export_du_referentiel_a_avec_bibliotheques_sans_rien_de_b(self):
        self.preparer_source()
        archive = self.exporter(contenu="referentiel", referentiel=self.a, bibliotheques=True)
        self.assertNotIn(SECRET_B.encode("utf-8"), b"".join(packages.lire(archive).entrees.values()))
        self.assertNotIn(self.b.encode("utf-8"), archive)


# ====================================================================== intégrité : refus avant toute écriture
class TestPackageAltere(Base):
    def setUp(self):
        super().setUp()
        self.preparer_source()
        self.archive = self.exporter(contenu="ouvrages", ouvrages=[self.ouvrage_a], bibliotheques=True)
        with zipfile.ZipFile(io.BytesIO(self.archive)) as z:
            self.noms = [n for n in z.namelist() if n != packages.MANIFESTE]
        self.revision = next(n for n in self.noms if "/revisions/" in n)

    def refuse(self, archive, motif):
        self.poste(self.cible)
        avant = instantane(self.cible)
        with self.assertRaisesRegex(PackageRefuse, motif):
            packages.lire(archive)
        with self.assertRaisesRegex(PackageRefuse, motif):
            packages.analyser(archive)
        with self.assertRaisesRegex(PackageRefuse, motif):
            packages.appliquer(archive, {}, "0" * 64, confirmer=True)
        self.assertEqual(instantane(self.cible), avant)
        self.assertEqual(avant, {})                               # poste vierge : aucun fichier créé

    def test_entree_modifiee(self):
        self.refuse(reecrire(self.archive, entrees={self.revision: b'{"numero": 1}'}, signer=False), "altérée")

    def test_manifeste_incoherent(self):
        def auteur(m):
            m["auteur"] = "Autre"
        self.refuse(reecrire(self.archive, manifeste=auteur, signer=False), "empreinte globale")

    def test_contenu_incoherent_meme_resigne(self):
        def empreinte_fausse(m):
            m["contenu"][0]["empreinte"] = "0" * 64
        self.refuse(reecrire(self.archive, manifeste=empreinte_fausse), "incohérent")

    def test_entree_manquante_et_entree_en_trop(self):
        self.refuse(reecrire(self.archive, retirer=(self.revision,)), "absente")
        self.refuse(reecrire(self.archive, ajouter={"bibliotheques/9999/element.json": b"{}"}), "non déclarée")

    def test_entree_declaree_mais_rattachee_a_aucun_element(self):
        donnee = b"{}"

        def declarer(m):
            m["entrees"]["divers/0001.json"] = {"sha256": hashlib.sha256(donnee).hexdigest(), "taille": len(donnee)}
        self.refuse(reecrire(self.archive, manifeste=declarer, ajouter={"divers/0001.json": donnee}),
                    "rattachée à aucun élément")

    def test_chemins_dangereux(self):
        for nom in ("../evasion.json", "/absolu.json", "C:/lecteur.json", "a\\b.json", "dossier/../x.json",
                    ".cache/x.json", "a//b.json"):
            with self.subTest(nom=nom):
                # Sous Windows, zipfile range « a\\b.json » sous « a/b.json » : le refus vient alors de l'entrée non déclarée.
                self.refuse(reecrire(self.archive, ajouter={nom: b"x"}), "dangereux|invalide|non déclarée")

    def test_dossier_et_lien_symbolique_refuses(self):
        tampon = io.BytesIO()
        with zipfile.ZipFile(tampon, "w") as z:
            z.writestr(packages.MANIFESTE, "{}")
            info = zipfile.ZipInfo("lien.json")
            info.external_attr = (0o120777 << 16)
            z.writestr(info, "/etc/passwd")
        self.refuse(tampon.getvalue(), "lien symbolique")
        tampon = io.BytesIO()
        with zipfile.ZipFile(tampon, "w") as z:
            z.writestr("dossier/", "")
        self.refuse(tampon.getvalue(), "dossier inattendu")

    def test_archive_trop_grosse_et_bombe_de_decompression(self):
        self.refuse(b"PK" + b"\0" * (packages.TAILLE_MAX_PACKAGE + 1), "trop volumineux")
        bombe = reecrire(self.archive, ajouter={"bombe.bin": b"\0" * (packages.SEUIL_RATIO * 4)})
        self.refuse(bombe, "taux de compression")
        with mock.patch.object(packages, "TAILLE_MAX_DECOMPRESSEE", 1000):
            self.refuse(self.archive, "décompressé")
        with mock.patch.object(packages, "MAX_ENTREES", 2):
            self.refuse(self.archive, "entrées")

    def test_pas_un_package(self):
        self.refuse(b"", "vide")
        self.refuse(b"Bonjour", "pas un package")
        self.refuse(b"PK\x03\x04 archive tronquee", "corrompu")
        tampon = io.BytesIO()
        with zipfile.ZipFile(tampon, "w") as z:
            z.writestr("autre.json", "{}")
        self.refuse(tampon.getvalue(), "manifeste absent")
        self.refuse(reecrire(self.archive, manifeste=lambda m: m.update(format="autre")), "format inconnu")

    def test_version_de_format_inconnue_et_version_ogias_trop_recente(self):
        self.refuse(reecrire(self.archive, manifeste=lambda m: m.update(version_format=2)),
                    "Version du format de package inconnue")
        self.refuse(reecrire(self.archive, manifeste=lambda m: m.update(ogias_version_min="99.0")),
                    "exige OGIAS 99.0")

    def test_type_de_contenu_inconnu(self):
        def type_inconnu(m):
            m["contenu"][0]["type"] = "macro"
        self.refuse(reecrire(self.archive, manifeste=type_inconnu), "type de contenu inconnu")

    def test_crc_corrompu(self):
        brut = bytearray(reecrire(self.archive))
        with zipfile.ZipFile(io.BytesIO(bytes(brut))) as z:
            info = z.getinfo(self.revision)
        debut = info.header_offset + 30 + len(info.filename.encode()) + len(info.extra)
        brut[debut + 5] ^= 0xFF
        self.refuse(bytes(brut), "corrompu|altérée")


# ====================================================================== conflits
class TestConflits(Base):
    def recevoir_a(self):
        """Poste cible : reçoit le référentiel A (R0001 à R0003)."""
        self.preparer_source()
        self.importer(self.exporter(contenu="referentiel", referentiel=self.a))

    def test_mise_a_jour_ajoute_seulement_les_nouvelles_revisions(self):
        self.recevoir_a()
        avant = {n: Registre().depot_de(self.a).octets_revision(n) for n in (1, 2, 3)}
        self.poste(self.source)
        publier(Registre().depot_de(self.a), "Défaut A3")
        r4 = Registre().depot_de(self.a).octets_revision(4)
        ap, r = self.importer(self.exporter(contenu="referentiel", referentiel=self.a))
        self.assertEqual(ap["elements"][0]["etat"], "mise_a_jour")
        self.assertEqual(r["resultats"][0]["resultat"], "mis à jour")
        depot = Registre().depot_de(self.a)
        self.assertEqual([depot.octets_revision(n) for n in (1, 2, 3, 4)], [*avant.values(), r4])
        self.assertEqual(depot.head()["revision"], 4)
        self.assertEqual(depot.journal()[-1]["action"], "import de package")
        self.assertEqual(r["referentiels_mis_a_jour"], [self.a])

    def test_revision_de_meme_numero_et_autre_empreinte_conflit_bloquant(self):
        self.recevoir_a()
        publier(Registre().depot_de(self.a), "Modification locale")         # R0004 locale
        self.poste(self.source)
        publier(Registre().depot_de(self.a), "Modification source")         # R0004 différente
        archive = self.exporter(contenu="referentiel", referentiel=self.a)
        self.poste(self.cible)
        ap = packages.analyser(archive)
        el = ap["elements"][0]
        self.assertEqual((el["etat"], el["actions"]), ("conflit", ["copie", "ignorer"]))
        self.assertIn("R0004", el["motifs"][0])
        avant = instantane(self.cible)
        with self.assertRaisesRegex(PackageRefuse, "impossible"):
            packages.appliquer(archive, {el["cle"]: "importer"}, ap["empreinte"], confirmer=True)
        self.assertEqual(instantane(self.cible), avant)
        r = packages.appliquer(archive, {el["cle"]: "ignorer"}, ap["empreinte"], confirmer=True)
        self.assertEqual(r["resultats"][0]["resultat"], "ignoré")
        self.assertEqual({k: v for k, v in instantane(self.cible).items() if k != packages.JOURNAL_IMPORTS},
                         {k: v for k, v in avant.items() if k != packages.JOURNAL_IMPORTS})

    def test_import_comme_copie_avec_provenance(self):
        self.recevoir_a()
        depot_local = Registre().depot_de(self.a)
        publier(depot_local, "Modification locale")
        local_avant = instantane(depot_local.racine)
        self.poste(self.source)
        publier(Registre().depot_de(self.a), "Modification source")
        r4_source = Registre().depot_de(self.a).octets_revision(4)
        ap, r = self.importer(self.exporter(contenu="referentiel", referentiel=self.a), referentiel="copie")
        ligne = r["resultats"][0]
        self.assertEqual(ligne["resultat"], "copie")
        copie = ligne["ident_local"]
        self.assertNotEqual(copie, self.a)
        e = Registre().obtenir(copie)
        self.assertEqual(e["nom"], "Client A (copie importée)")
        self.assertEqual((e["provenance"]["origine"], e["provenance"]["source"]), ("package", self.a))
        self.assertEqual(e["provenance"]["package"]["mode"], "copie")
        self.assertEqual(e["provenance"]["package"]["ident"], ap["package"]["ident"])
        self.assertEqual(Registre().depot_de(copie).octets_revision(4), r4_source)
        self.assertEqual(instantane(depot_local.racine), local_avant)            # l'original n'a pas bougé

    def test_plus_recent_localement(self):
        self.recevoir_a()
        archive_r3 = self.exporter(contenu="referentiel", referentiel=self.a)
        self.poste(self.cible)
        publier(Registre().depot_de(self.a), "Plus récent ici")
        ap = packages.analyser(archive_r3)
        self.assertEqual((ap["elements"][0]["etat"], ap["elements"][0]["action_proposee"]),
                         ("plus_recent_local", "ignorer"))

    def test_archive_localement(self):
        self.recevoir_a()
        Registre().archiver(self.a, "Fin de contrat")
        self.poste(self.source)
        publier(Registre().depot_de(self.a), "S4")
        archive = self.exporter(contenu="referentiel", referentiel=self.a)
        self.poste(self.cible)
        ap = packages.analyser(archive)
        self.assertEqual(ap["elements"][0]["etat"], "conflit")
        self.assertTrue(any("archivé" in m for m in ap["elements"][0]["motifs"]))

    def test_brouillon_local_en_cours_bloque_la_mise_a_jour(self):
        self.recevoir_a()
        Registre().depot_de(self.a).creer_brouillon("local")
        self.poste(self.source)
        publier(Registre().depot_de(self.a), "S4")
        archive = self.exporter(contenu="referentiel", referentiel=self.a)
        self.poste(self.cible)
        ap = packages.analyser(archive)
        self.assertEqual(ap["elements"][0]["etat"], "conflit")
        self.assertTrue(any("brouillon" in m for m in ap["elements"][0]["motifs"]))

    def test_element_de_bibliotheque_modifie_localement_importe_comme_copie(self):
        self.preparer_source()
        archive = self.exporter(contenu="referentiel", referentiel=self.a, bibliotheques=True)
        self.importer(archive)
        profils = perimetres.lire("profils_import", self.a)
        modifie = [{**p, "correspondances": {"repere": "Repère local"}} if p["ident"] == self.profil_a["ident"] else p
                   for p in profils]
        perimetres.ecrire("profils_import", self.a, modifie)
        ap = packages.analyser(archive)
        cle = f"bibliotheque:{self.a}:profils_import:{self.profil_a['ident']}"
        el = next(a for a in ap["elements"] if a["cle"] == cle)
        self.assertEqual((el["etat"], el["actions"]), ("conflit", ["copie", "ignorer"]))
        gamme = next(a for a in ap["elements"] if a["cle"].startswith(f"bibliotheque:{self.a}:gammes_materiel"))
        self.assertEqual(gamme["etat"], "identique")
        r = packages.appliquer(archive, {cle: "copie"}, ap["empreinte"], confirmer=True, motif="Les deux versions")
        ligne = next(x for x in r["resultats"] if x["cle"] == cle)
        self.assertEqual(ligne["resultat"], "copie")
        profils = {p["ident"]: p for p in perimetres.lire("profils_import", self.a)}
        self.assertEqual(profils[self.profil_a["ident"]]["correspondances"], {"repere": "Repère local"})   # intact
        copie = profils[ligne["ident_local"]]
        self.assertEqual(copie["nom"], "Profil A (import)")
        self.assertEqual(copie["provenance"]["origine"], "package")
        self.assertEqual(copie["provenance"]["motif"], "Les deux versions")
        self.assertEqual(copie["provenance"]["mode"], "copie")
        # attribut (code partagé) en conflit : pas de copie possible
        attr = perimetres.lire("attributs", self.a)
        perimetres.ecrire("attributs", self.a, [{**x, "unite": "W"} for x in attr])
        ap = packages.analyser(archive)
        el = next(a for a in ap["elements"] if a["cle"].startswith(f"bibliotheque:{self.a}:attributs"))
        self.assertEqual((el["etat"], el["actions"]), ("conflit", ["ignorer"]))

    def test_atelier_sans_historique_importe_comme_copie(self):
        Depot().initialiser()
        publier(Depot(), "Atelier source")
        archive = self.exporter(contenu="referentiel", referentiel="atelier")
        self.poste(self.cible)
        ap = packages.analyser(archive)
        self.assertEqual((ap["elements"][0]["etat"], ap["elements"][0]["actions"]), ("conflit", ["copie", "ignorer"]))
        r = packages.appliquer(archive, {"referentiel:atelier": "copie"}, ap["empreinte"], confirmer=True)
        ident = r["resultats"][0]["ident_local"]
        self.assertNotEqual(ident, "atelier")
        self.assertEqual(Registre().obtenir(ident)["nom"], "Atelier (par défaut) (copie importée)")
        self.assertIsNone(Depot().head())                          # l'Atelier du poste cible n'a pas bougé

    def test_ouvrage_et_referentiel_diverge(self):
        self.recevoir_a()
        publier(Registre().depot_de(self.a), "Divergence locale")
        self.poste(self.source)
        publier(Registre().depot_de(self.a), "Divergence source")
        nouvel = self.ouvrage(self.a, "XTSTRV05")                         # rattaché à R0004 de la source
        self.assertEqual(Ouvrage.ouvrir(nouvel).referentiel["revision"], 4)
        archive = self.exporter(contenu="ouvrages", ouvrages=[nouvel])
        self.poste(self.cible)
        ap = packages.analyser(archive)
        self.assertEqual([a["etat"] for a in ap["elements"]], ["conflit", "nouveau"])
        r = packages.appliquer(archive, decisions(ap), ap["empreinte"], confirmer=True)   # référentiel ignoré
        self.assertEqual(r["resultats"][1]["resultat"], "échec")
        self.assertIn("R0004", r["resultats"][1]["message"])
        self.assertFalse(os.path.exists(os.path.join(self.cible, "Projets", "XTSTRV05.ouvrage.json")))
        ap = packages.analyser(archive)
        r = packages.appliquer(archive, decisions(ap, referentiel="copie"), ap["empreinte"], confirmer=True)
        copie = r["resultats"][0]["ident_local"]
        self.assertEqual(r["resultats"][1]["resultat"], "importé", r["resultats"])
        recu = Session()
        recu.ouvrir(os.path.join(self.cible, "Projets", "XTSTRV05.ouvrage.json"))
        self.assertEqual(recu.referentiel_courant(), copie)          # rattaché à la copie, jamais à l'autre
        self.assertEqual(recu.avertissement_ouverture, "")
        self.assertEqual(recu.ouvrage.provenance["origine"], "package")
        self.assertEqual(recu.ouvrage.journal_referentiel[-1]["action"], "import de package")

    def test_ouvrage_modifie_localement_importe_comme_copie(self):
        self.preparer_source()
        archive = self.exporter(contenu="ouvrages", ouvrages=[self.ouvrage_a])
        self.importer(archive)
        recu = os.path.join(self.cible, "Projets", "XTSTRV01.ouvrage.json")
        s = Session()
        s.ouvrir(recu)
        s.ouvrage.libelle = "Modifié sur le poste cible"
        s.enregistrer()
        local = octets(recu)
        ap = packages.analyser(archive)
        self.assertEqual(ap["elements"][1]["etat"], "plus_recent_local")
        r = packages.appliquer(archive, decisions(ap, ouvrage="copie"), ap["empreinte"], confirmer=True)
        self.assertEqual(r["resultats"][1]["resultat"], "copie")
        self.assertEqual(octets(recu), local)                                # jamais écrasé
        copie = Ouvrage.ouvrir(os.path.join(self.cible, "Projets", "XTSTRV01_import.ouvrage.json"))
        self.assertNotEqual(copie.ident_projet, s.ouvrage.ident_projet)
        self.assertEqual(copie.provenance["ident_projet"], s.ouvrage.ident_projet)

    def test_standard_en_conflit_importe_comme_copie(self):
        self.preparer_source()
        archive = self.exporter(contenu="standard", standard=self.standard_a["ident"])
        self.importer(archive)
        st = standards.trouver(self.standard_a["ident"])
        st["description"] = "Changé ici"
        standards.ecrire([x if x["ident"] != st["ident"] else st for x in standards.lire()])
        ap = packages.analyser(archive)
        el = next(a for a in ap["elements"] if a["type"] == "standard")
        self.assertEqual(el["etat"], "conflit")
        r = packages.appliquer(archive, {el["cle"]: "copie"}, ap["empreinte"], confirmer=True)
        ligne = next(x for x in r["resultats"] if x["type"] == "standard")
        self.assertEqual(ligne["resultat"], "copie", r["resultats"])
        copie = standards.trouver(ligne["ident_local"])
        self.assertEqual(copie["nom"], "Standard du client A (import)")
        self.assertEqual(copie["briques"]["adressage"]["ident"], self.brique_a["ident"])   # brique identique reprise
        self.assertEqual(standards.trouver(self.standard_a["ident"])["description"], "Changé ici")


# ====================================================================== import interrompu, données existantes
class TestRobustesse(Base):
    def test_import_interrompu_rien_d_ecrit(self):
        self.preparer_source()
        archive = self.exporter(contenu="ouvrages", ouvrages=[self.ouvrage_a], bibliotheques=True)
        self.poste(self.cible)
        ap = packages.analyser(archive)
        ecrire = StockageLocal.ecrire_json

        def panne(st, cle, *a, **k):
            if cle.endswith("head.json"):
                raise OSError("disque plein (simulé)")
            return ecrire(st, cle, *a, **k)
        with mock.patch.object(StockageLocal, "ecrire_json", panne):
            r = packages.appliquer(archive, decisions(ap), ap["empreinte"], confirmer=True)
        self.assertEqual({x["resultat"] for x in r["resultats"]}, {"échec"})
        self.assertIn("Rien n'a été écrit", r["resultats"][0]["message"])
        self.assertEqual(set(instantane(self.cible)), {packages.JOURNAL_IMPORTS})   # seule la trace de l'échec
        self.assertEqual(packages.journal_imports()[-1]["elements"][0]["resultat"], "échec")

    def test_echec_d_un_element_defait_seulement_cet_element(self):
        self.preparer_source()
        archive = self.exporter(contenu="ouvrages", ouvrages=[self.ouvrage_a], bibliotheques=True)
        self.poste(self.cible)
        ap = packages.analyser(archive)
        serialiser = perimetres.serialiser

        def panne(nom, elements):
            if nom == "formats_appris":
                raise OSError("panne (simulée)")
            return serialiser(nom, elements)
        with mock.patch.object(perimetres, "serialiser", panne), \
                mock.patch.object(standards, "_ecrire", side_effect=OSError("panne (simulée)")), \
                mock.patch.object(Ouvrage, "ouvrir", side_effect=ValueError("illisible (simulé)")):
            r = packages.appliquer(archive, decisions(ap), ap["empreinte"], confirmer=True)
        par_type = {}
        for x in r["resultats"]:
            par_type.setdefault((x["type"], x["cle"].split(":")[2] if x["type"] == "bibliotheque" else ""),
                                set()).add(x["resultat"])
        self.assertEqual(par_type[("referentiel", "")], {"importé"})
        self.assertEqual(par_type[("bibliotheque", "formats_appris")], {"échec"})
        self.assertEqual(par_type[("bibliotheque", "profils_import")], {"importé"})
        self.assertEqual(par_type[("brique", "")], {"échec"})
        self.assertEqual(par_type[("standard", "")], {"échec"})                   # dépend de la brique
        self.assertEqual(par_type[("ouvrage", "")], {"échec"})
        # l'élément en échec n'a laissé aucun fichier (gabarit compris), les autres sont là
        self.assertEqual(fa.lister(self.a), [])
        self.assertFalse(os.path.exists(fa._gabarit_chemin(self.format_a["ident"], self.a)))
        self.assertFalse(os.path.exists(os.path.join(self.cible, packages.FICHIER_STANDARDS)))
        self.assertFalse(os.path.exists(os.path.join(self.cible, "Projets", "XTSTRV01.ouvrage.json")))
        self.assertEqual([p["nom"] for p in profils_import.lister(referentiel=self.a)], ["Profil A"])

    def test_donnees_et_ouvrages_existants_inchanges(self):
        self.preparer_source()
        archive = self.exporter(contenu="ouvrages", ouvrages=[self.ouvrage_a], bibliotheques=True)
        self.poste(self.cible)
        reg = Registre()
        local = reg.creer_par_copie("Client local", SOCLE, client="L")["ident"]
        publier(reg.depot_de(local), "Local")
        profils_import.enregistrer("Profil local", "inventaire", {"repere": "Code"})
        mien = self.ouvrage(local, "XTSTRV09")
        atelier = self.ouvrage("atelier", "XTSTRV08")
        avant = instantane(self.cible)
        _, r = self.importer(archive)
        self.assertEqual(r["resume"]["échec"], 0, r["resultats"])
        apres = instantane(self.cible)
        modifies = {k for k in avant if apres.get(k) != avant[k]}
        self.assertLessEqual(modifies, {"referentiels.json", "referentiels.json.bak"})   # registre (et son .bak)
        for f in (mien, atelier):
            cle = os.path.relpath(f, self.cible).replace("\\", "/")
            self.assertEqual(apres[cle], avant[cle])


# ====================================================================== cas d'erreur
class TestErreurs(Base):
    def test_confirmation_apercu_perime_et_decisions_invalides(self):
        self.preparer_source()
        archive = self.exporter(contenu="referentiel", referentiel=self.a)
        self.poste(self.cible)
        ap = packages.analyser(archive)
        cle = ap["elements"][0]["cle"]
        for appel, motif in (
                (lambda: packages.appliquer(archive, {cle: "importer"}, ap["empreinte"]), "Confirmation"),
                (lambda: packages.appliquer(archive, {cle: "importer"}, "0" * 64, confirmer=True), "périmé"),
                (lambda: packages.appliquer(archive, {"referentiel:inconnu": "importer"}, ap["empreinte"],
                                            confirmer=True), "inconnu"),
                (lambda: packages.appliquer(archive, {cle: "remplacer"}, ap["empreinte"], confirmer=True),
                 "impossible"),
                (lambda: packages.appliquer(archive, [cle], ap["empreinte"], confirmer=True), "invalides")):
            with self.subTest(motif=motif):
                with self.assertRaisesRegex(PackageRefuse, motif):
                    appel()
        self.assertEqual(instantane(self.cible), {})
        r = packages.appliquer(archive, {}, ap["empreinte"], confirmer=True)        # rien de choisi : rien d'importé
        self.assertEqual(r["resume"]["ignoré"], 1)
        self.assertEqual(set(instantane(self.cible)), {packages.JOURNAL_IMPORTS})
        # aperçu périmé : un autre import est passé entre-temps
        ap = packages.analyser(archive)
        packages.appliquer(archive, decisions(ap), ap["empreinte"], confirmer=True)
        with self.assertRaisesRegex(PackageRefuse, "périmé"):
            packages.appliquer(archive, decisions(ap), ap["empreinte"], confirmer=True)

    def test_exports_refuses(self):
        self.preparer_source()
        for selection, motif in (({"contenu": "tout"}, "inconnu"), ({"contenu": "referentiel", "referentiel": "../x"},
                                                                    "invalide"),
                                 ({"contenu": "referentiel", "referentiel": "0" * 32}, "inconnu"),
                                 ({"contenu": "referentiel", "referentiel": "atelier"}, "aucune révision"),
                                 ({"contenu": "standard", "standard": "absent"}, "introuvable"),
                                 ({"contenu": "ouvrages", "ouvrages": []}, "Choisissez"),
                                 ({"contenu": "ouvrages", "ouvrages": [self.ouvrage_a, self.ouvrage_a]}, "deux fois"),
                                 ({"contenu": "ouvrages", "ouvrages": [os.path.join(self.source, "absent.json")]},
                                  "illisible"), ("tout", "invalide")):
            with self.subTest(selection=selection):
                with self.assertRaisesRegex(PackageRefuse, motif):
                    packages.exporter(selection)

    def test_referentiel_altere_non_exporte(self):
        self.preparer_source()
        depot = Registre().depot_de(self.a)
        f = os.path.join(depot.dossier_revisions, "R0002.json")
        d = json.loads(octets(f))
        d["motif"] = "réécrit"
        d["donnees"]["catalogue"]["version"] = "falsifiée"
        with open(f, "w", encoding="utf-8") as h:
            json.dump(d, h)
        with self.assertRaisesRegex(PackageRefuse, "altéré"):
            packages.exporter({"contenu": "referentiel", "referentiel": self.a})

    def test_importer_revisions_refuse_trou_et_reecriture(self):
        self.preparer_source()
        depot = Registre().depot_de(self.a)
        r2 = depot.octets_revision(2)
        with self.assertRaisesRegex(DepotRefuse, "prolonger"):
            depot.importer_revisions([(2, r2)])
        with self.assertRaisesRegex(DepotRefuse, "prolonger"):
            depot.importer_revisions([(5, r2)])
        with self.assertRaisesRegex(DepotRefuse, "Aucune"):
            depot.importer_revisions([])
        with self.assertRaisesRegex(DepotRefuse, "altérée"):
            Depot.lire_revision_octets(r2, 3)
        with self.assertRaises(FileExistsError):
            StockageLocal(self.source).ecrire_octets(f"Referentiel/clients/{self.a}/revisions/R0002.json", b"x",
                                                     remplacer=False)
        self.assertEqual(depot.octets_revision(2), r2)


# ====================================================================== cas complémentaires
def remplacer_element(archive, cle, transformer):
    """Package re-signé dont l'élément `cle` (bibliothèque) a été transformé : simule un autre poste cohérent."""
    def modifier(m):
        el = next(e for e in m["contenu"] if e["cle"] == cle)
        e = json.loads(contenus[el["entree"]])
        transformer(e)
        brut = json.dumps(e).encode("utf-8")
        contenus[el["entree"]] = brut
        m["entrees"][el["entree"]] = {"sha256": hashlib.sha256(brut).hexdigest(), "taille": len(brut)}
        el["empreinte"] = perimetres.empreinte_element(e, [contenus[x] if x else b"" for x in el["annexes"]])
    with zipfile.ZipFile(io.BytesIO(archive)) as z:
        contenus = {n: z.read(n) for n in z.namelist() if n != packages.MANIFESTE}
    resultat = reecrire(archive, manifeste=modifier)
    return reecrire(resultat, entrees=contenus, manifeste=lambda m: None)


class TestCasComplementaires(Base):
    def test_copie_complete_du_referentiel_avec_bibliotheques_standard_et_briques(self):
        self.preparer_source()
        archive = self.exporter(contenu="referentiel", referentiel=self.a, bibliotheques=True)
        self.importer(archive)
        publier(Registre().depot_de(self.a), "Divergence locale")
        self.poste(self.source)
        publier(Registre().depot_de(self.a), "Divergence source")
        archive = self.exporter(contenu="referentiel", referentiel=self.a, bibliotheques=True)
        self.poste(self.cible)
        ap = packages.analyser(archive)
        etats = {a["type"]: a for a in ap["elements"]}
        self.assertEqual(etats["referentiel"]["etat"], "conflit")
        self.assertIn("importer", etats["bibliotheque"]["actions"])        # possible dans la copie
        self.assertIn("copie", etats["brique"]["actions"])
        self.assertIn("copie", etats["standard"]["actions"])
        r = packages.appliquer(archive, decisions(ap, referentiel="copie", bibliotheque="importer", brique="copie",
                                                  standard="copie"), ap["empreinte"], confirmer=True)
        self.assertEqual(r["resume"]["échec"], 0, r["resultats"])
        copie = r["resultats"][0]["ident_local"]
        for c in packages.CATEGORIES:
            self.assertEqual(len(perimetres.lire(c, copie)), 1, c)
        st = standards.trouver(next(x["ident_local"] for x in r["resultats"] if x["type"] == "standard"))
        self.assertEqual(st["nom"], "Standard du client A (import)")
        self.assertEqual(standards.referentiel_du_standard(st), copie)
        brique = next(x["ident_local"] for x in r["resultats"] if x["type"] == "brique")
        self.assertNotEqual(brique, self.brique_a["ident"])
        self.assertEqual(st["briques"]["adressage"]["ident"], brique)
        self.assertIn(brique, [b["ident"] for b in standards.bibliotheque(copie)["adressage"]])
        self.assertNotIn(brique, [b["ident"] for b in standards.bibliotheque(self.a)["adressage"]])
        # « importer » dans le référentiel d'origine, en conflit : échec sans écrasement
        ap = packages.analyser(archive)
        profil = f"bibliotheque:{self.a}:profils_import:{self.profil_a['ident']}"
        perimetres.ecrire("profils_import", self.a, [{**p, "nom": "Renommé ici"}
                                                     for p in perimetres.lire("profils_import", self.a)])
        ap = packages.analyser(archive)
        r = packages.appliquer(archive, {profil: "importer"}, ap["empreinte"], confirmer=True)
        ligne = next(x for x in r["resultats"] if x["cle"] == profil)
        self.assertEqual(ligne["resultat"], "échec")
        self.assertEqual([p["nom"] for p in perimetres.lire("profils_import", self.a)], ["Renommé ici"])

    def test_noms_deja_pris_et_versions_locales(self):
        self.preparer_source()
        archive = self.exporter(contenu="standard", standard=self.standard_a["ident"])
        self.poste(self.cible)
        reg = Registre()
        reg.creer_par_copie("Client A", SOCLE)                                  # même nom, autre identifiant
        standards.creer_standard("Standard du client A", "", {"charte": "charte-ogias",
                                                              "adressage": "adressage-defaut",
                                                              "outils": "outils-topkapi"})
        ap = packages.analyser(archive)
        ref = next(a for a in ap["elements"] if a["type"] == "referentiel")
        self.assertEqual(ref["nom_local"], "Client A (import)")
        std = next(a for a in ap["elements"] if a["type"] == "standard")
        self.assertEqual(std["etat"], "conflit")                       # même identifiant, autre contenu
        r = packages.appliquer(archive, decisions(ap, standard="copie"), ap["empreinte"], confirmer=True)
        self.assertEqual(r["resume"]["échec"], 0, r["resultats"])
        self.assertEqual(Registre().obtenir(self.a)["nom"], "Client A (import)")
        st = standards.trouver(next(x["ident_local"] for x in r["resultats"] if x["type"] == "standard"))
        self.assertEqual(st["nom"], "Standard du client A (import)")
        self.assertEqual(standards.referentiel_du_standard(st), self.a)
        # version locale plus récente du standard de même identifiant
        standards.reviser_standard(self.standard_a["ident"], {"charte": "charte-ogias", "adressage": "adressage-defaut",
                                                             "outils": "outils-topkapi"}, "Autre description",
                                   "Essai local")
        ap = packages.analyser(archive)
        self.assertEqual(next(a for a in ap["elements"] if a["type"] == "standard")["etat"], "plus_recent_local")

    def test_bibliotheque_bloquee_par_un_referentiel_archive_et_gamme_du_socle(self):
        self.preparer_source()
        archive = self.exporter(contenu="referentiel", referentiel=self.a, bibliotheques=True)
        self.importer(archive)
        self.poste(self.source)
        profils_import.enregistrer("Profil A2", "inventaire", {"repere": "Code"}, self.a)
        archive = self.exporter(contenu="referentiel", referentiel=self.a, bibliotheques=True)
        self.poste(self.cible)
        Registre().archiver(self.a, "Fin de contrat")
        ap = packages.analyser(archive)
        bloques = [a for a in ap["elements"] if a["etat"] == "bloque"]
        self.assertTrue(bloques)
        self.assertIn("archivé", bloques[0]["motifs"][0])
        cle = next(a["cle"] for a in ap["elements"] if a["cle"].startswith(f"bibliotheque:{self.a}:gammes_materiel"))
        socle = remplacer_element(archive, cle, lambda e: e.update(code="S7-1500"))
        ap = packages.analyser(socle)
        gamme = next(a for a in ap["elements"] if a["cle"] == cle)
        self.assertEqual((gamme["etat"], gamme["actions"]), ("conflit", ["ignorer"]))
        self.assertIn("socle", gamme["motifs"][0])

    def test_ouvrage_en_conflit_et_registre_illisible(self):
        self.preparer_source()
        archive = self.exporter(contenu="ouvrages", ouvrages=[self.ouvrage_a])
        self.importer(archive)
        recu = os.path.join(self.cible, "Projets", "XTSTRV01.ouvrage.json")
        d = json.loads(octets(recu))
        d["ouvrage"]["libelle"] = "Autre contenu"
        d["ouvrage"]["modifie_le"] = "2000-01-01T00:00:00+00:00"            # plus ancien que celui du package
        with open(recu, "w", encoding="utf-8") as f:
            json.dump(d, f)
        ap = packages.analyser(archive)
        self.assertEqual(ap["elements"][1]["etat"], "conflit")
        r = packages.appliquer(archive, decisions(ap, ouvrage="copie"), ap["empreinte"], confirmer=True)
        self.assertEqual(r["resultats"][1]["resultat"], "copie")
        r = packages.appliquer(archive, decisions(packages.analyser(archive), ouvrage="copie"),
                               packages.analyser(archive)["empreinte"], confirmer=True)
        self.assertTrue(os.path.isfile(os.path.join(self.cible, "Projets", "XTSTRV01_import_2.ouvrage.json")))
        with open(os.path.join(self.cible, "referentiels.json"), "w", encoding="utf-8") as f:
            f.write("{illisible")
        with self.assertRaisesRegex(PackageRefuse, "Registre des référentiels illisible"):
            packages.analyser(archive)

# ====================================================================== serveur : actions sous jeton
class TestServeur(Base):
    def test_actions_export_apercu_application(self):
        from sorep_web.serveur import ROUTES_GET, ROUTES_POST, Application
        self.assertEqual(ROUTES_POST["/api/packages/export"], "export_package")
        self.assertEqual(ROUTES_POST["/api/packages/import/apercu"], "apercu_import_package")
        self.assertEqual(ROUTES_POST["/api/packages/import/appliquer"], "appliquer_import_package")
        self.assertEqual(ROUTES_GET["/api/packages"], "packages_web")
        self.preparer_source()
        app = Application()
        liste = app.packages_web({})
        ident_ouvrage = next(o["ident"] for o in liste["ouvrages"] if o["fichier"] == "XTSTRV01.ouvrage.json")
        with self.assertRaisesRegex(RegleMetier, "Mes ouvrages"):
            app.export_package({"contenu": "ouvrages", "ouvrages": ["inconnu"]})
        with self.assertRaisesRegex(RegleMetier, "inconnu"):
            app.export_package({"contenu": "autre"})
        prep = app.export_package({"contenu": "ouvrages", "ouvrages": [ident_ouvrage]})
        with self.assertRaisesRegex(RegleMetier, "Aucun package"):
            app.exporter({"quoi": "package", "jeton": "faux"})
        nom, archive = app.exporter({"quoi": "package", "jeton": prep["jeton"]})
        self.assertEqual(nom, prep["nom"])
        self.poste(self.cible)
        app = Application()
        with self.assertRaisesRegex(RegleMetier, "Aucun aperçu"):
            app.appliquer_import_package({"jeton": "x", "confirmer": True})
        with self.assertRaisesRegex(RegleMetier, "invalide"):
            app.apercu_import_package({"contenu": "pas du base64 !"})
        ap = app.apercu_import_package({"contenu": base64.b64encode(archive).decode()})
        with self.assertRaisesRegex(RegleMetier, "Confirmation"):
            app.appliquer_import_package({"jeton": ap["jeton"], "decisions": decisions(ap),
                                          "empreinte": ap["empreinte"]})
        ap = app.apercu_import_package({"contenu": base64.b64encode(archive).decode()})
        r = app.appliquer_import_package({"jeton": ap["jeton"], "decisions": decisions(ap),
                                          "empreinte": ap["empreinte"], "confirmer": True})
        self.assertEqual(r["resume"]["importé"], 2)
        with self.assertRaisesRegex(RegleMetier, "Aucun aperçu"):              # aperçu non réutilisable
            app.appliquer_import_package({"jeton": ap["jeton"], "decisions": {}, "empreinte": ap["empreinte"],
                                          "confirmer": True})
        self.assertEqual(len(app.packages_web({})["imports"]), 1)

    def test_jeton_d_acces_exige_et_telechargement_par_l_export(self):
        from sorep_web.serveur import demarrer
        self.preparer_source()
        serveur, _, app = demarrer(ouvrir_navigateur=False, port=0)
        port = serveur.server_address[1]
        fil = threading.Thread(target=serveur.serve_forever, daemon=True)
        fil.start()
        try:
            def requete(methode, chemin, corps=None, jeton=True):
                c = http.client.HTTPConnection("127.0.0.1", port, timeout=20)
                tetes = {"Content-Type": "application/json"}
                if jeton:
                    tetes["X-OGIAS-Jeton"] = app.jeton_acces
                c.request(methode, chemin, body=corps, headers=tetes)
                r = c.getresponse()
                return r.status, dict(r.getheaders()), r.read()
            corps = json.dumps({"contenu": "referentiel", "referentiel": self.a}).encode()
            self.assertEqual(requete("POST", "/api/packages/export", corps, jeton=False)[0], 403)
            code, _, brut = requete("POST", "/api/packages/export", corps)
            self.assertEqual(code, 200, brut)
            prep = json.loads(brut)
            self.assertEqual(requete("GET", prep["telechargement"], jeton=False)[0], 403)
            code, tetes, archive = requete("GET", prep["telechargement"])
            self.assertEqual(code, 200)
            self.assertEqual(tetes["Content-Type"], "application/zip")
            self.assertIn("attachment;", tetes["Content-Disposition"])
            self.assertIn("Content-Security-Policy", tetes)
            self.assertEqual(packages.lire(archive).elements[0]["ident"], self.a)
            code, _, brut = requete("POST", "/api/packages/import/apercu",
                                    json.dumps({"contenu": base64.b64encode(b"Bonjour").decode()}).encode())
            self.assertEqual(code, 400)
            self.assertIn("pas un package", json.loads(brut)["erreur"])
        finally:
            serveur.shutdown()
            fil.join(timeout=5)
            serveur.server_close()


if __name__ == "__main__":
    unittest.main()
