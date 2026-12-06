"""Sécurité et robustesse du serveur local (revue du 06/12) : ouverture limitée à « Mes ouvrages », noms de
fichiers assainis, en-tête de téléchargement sans injection, jeton de lancement exigé sur /api/*, classeurs piégés,
dossiers temporaires effacés, historique d'annulation, requêtes tronquées ou mal formées, en-têtes de sécurité,
journal sans chemin de l'utilisateur, écritures atomiques synchronisées. Données fictives (lieu XTST)."""
import base64
import http.client
import io
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
import zipfile
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from genvar import projets, tableur  # noqa: E402
from genvar.session import RegleMetier  # noqa: E402
from sorep_web import serveur  # noqa: E402
from sorep_web.serveur import Application, demarrer  # noqa: E402


def _bombe(taille=21 * 1024 * 1024):
    """Classeur piégé : quelques dizaines de Ko qui gonflent au-delà du plafond une fois décompressés."""
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", "<Types/>")
        z.writestr("xl/worksheets/sheet1.xml", b"\0" * taille)
    return tampon.getvalue()


class _Base(unittest.TestCase):
    def setUp(self):
        self.ancien = os.environ.get("SOREP_DATA_DIR")
        self.donnees = tempfile.TemporaryDirectory(prefix="ogias-secu-")
        os.environ["SOREP_DATA_DIR"] = self.donnees.name

    def tearDown(self):
        self.donnees.cleanup()
        if self.ancien is None:
            os.environ.pop("SOREP_DATA_DIR", None)
        else:
            os.environ["SOREP_DATA_DIR"] = self.ancien

    @staticmethod
    def ouvrage(app, numero="01"):
        app.nouveau({"mode": "Neuf"})
        app.listes_ouvrage_action({"action": "ajouter", "groupe": "lieux", "code": "XTST", "libelle": "Lieu fictif"})
        app.fiche_ouvrage({"action": "creer", "identification": {
            "lieu": "XTST", "code_ouvrage": "RV", "numero_ouvrage": numero, "libelle": "Sécurité",
            "automate": "Sch - M340", "revision": "A"}})
        return app.s.chemin


class _BaseHTTP(_Base):
    def setUp(self):
        super().setUp()
        self.serveur, self.url, self.app = demarrer(ouvrir_navigateur=False, port=0)
        self.port = self.serveur.server_address[1]
        self.thread = threading.Thread(target=self.serveur.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.serveur.shutdown()
        self.thread.join(timeout=5)
        self.serveur.server_close()
        super().tearDown()

    def requete(self, methode, chemin, corps=None, entetes=None, jeton=True):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        tetes = ({"X-OGIAS-Jeton": self.app.jeton_acces} if jeton else {}) | (entetes or {})
        c.request(methode, chemin, body=corps, headers=tetes)
        r = c.getresponse()
        return r.status, dict(r.getheaders()), r.read()


# ====================================================================== 1. ouverture limitée à « Mes ouvrages »
class TestOuvertureLimiteeAMesOuvrages(_Base):
    def test_fichier_hors_de_mes_ouvrages_refuse(self):
        app = Application()
        chemin = self.ouvrage(app)
        app.fermer({})
        dehors = tempfile.mkdtemp(prefix="ogias-dehors-")
        self.addCleanup(shutil.rmtree, dehors, True)
        copie = os.path.join(dehors, "copie.ouvrage.json")
        shutil.copy2(chemin, copie)
        for cible in (copie, os.path.join(os.path.dirname(chemin), "..", "Projets", "..", "copie.ouvrage.json"),
                      "/etc/passwd", ""):
            with self.assertRaisesRegex(RegleMetier, "Mes ouvrages"):
                app.ouvrir({"chemin": cible})
        self.assertFalse(app.ouvert)
        self.assertFalse(os.path.exists(copie + ".verrou"))          # aucun verrou posé hors de « Mes ouvrages »
        app.ouvrir({"chemin": chemin})                               # un ouvrage de la liste s'ouvre
        self.assertTrue(app.ouvert)
        app.fermer({})

    def test_lien_symbolique_vers_l_exterieur_refuse(self):
        app = Application()
        chemin = self.ouvrage(app)
        app.fermer({})
        dehors = tempfile.mkdtemp(prefix="ogias-dehors-")
        self.addCleanup(shutil.rmtree, dehors, True)
        cible = os.path.join(dehors, "vrai.ouvrage.json")
        shutil.copy2(chemin, cible)
        lien = os.path.join(os.path.dirname(chemin), "lien.ouvrage.json")
        try:
            os.symlink(cible, lien)
        except OSError:                      # Windows sans droit de créer des liens : chemin sortant par « .. »
            lien = os.path.join(os.path.dirname(chemin), "..", os.path.basename(dehors), "vrai.ouvrage.json")
        self.assertFalse(projets.est_ouvrage_de_mes_ouvrages(lien))
        with self.assertRaisesRegex(RegleMetier, "Mes ouvrages"):
            app.ouvrir({"chemin": lien})


# ====================================================================== 2-3. noms de fichiers et téléchargement
class TestNomsDeFichiers(unittest.TestCase):
    def test_nom_sur(self):
        self.assertEqual(projets.nom_sur("../../X:T\\S/T"), "______X_T_S_T")
        self.assertEqual(projets.nom_sur(""), "ouvrage")
        self.assertEqual(projets.nom_sur("XTSTRV01"), "XTSTRV01")
        self.assertEqual(projets.nom_fichier_sur("../a b.xlsx"), "a_b.xlsx")
        self.assertEqual(projets.nom_fichier_sur("..\\..\\x.zip"), "x.zip")

    def test_entrees_zip_sans_traversee(self):
        for dangereux, attendu in (("../../etc/x.txt", "_/_/etc/x.txt"), ("/abs/x", "abs/x"),
                                   ("C:\\Windows\\x", "C__Windows_x"), ("01_Automate/", "01_Automate/"),
                                   ("04_Documents/A.$$t", "04_Documents/A.$$t")):
            self.assertEqual(serveur._entree_zip_sure(dangereux), attendu)
        dossier = tempfile.mkdtemp(prefix="ogias-zip-")
        self.addCleanup(shutil.rmtree, dossier, True)
        chemin = os.path.join(dossier, "a.zip")
        with zipfile.ZipFile(chemin, "w") as z:
            z.writestr("00_journal.html", "j")
            z.writestr("01_Automate/../../evade.txt", "x")
        with zipfile.ZipFile(io.BytesIO(serveur._zip_assaini(chemin))) as z:
            self.assertEqual(z.namelist(), ["00_journal.html", "01_Automate/_/_/evade.txt"])
        with zipfile.ZipFile(chemin, "w") as z:
            z.writestr("sain.txt", "x")
        self.assertEqual(serveur._zip_assaini(chemin), open(chemin, "rb").read())   # archive saine : intacte

    def test_content_disposition_sans_injection(self):
        valeur = serveur._content_disposition('../XTST "é"\r\nSet-Cookie: x=1.xlsx')
        self.assertNotIn("\r", valeur)
        self.assertNotIn("\n", valeur)
        nom_ascii = valeur.split('filename="')[1].split('"')[0]
        self.assertRegex(nom_ascii, r"^[A-Za-z0-9_.\-$]+$")
        self.assertIn("filename*=UTF-8''", valeur)
        self.assertIn("%C3%A9", valeur)                              # « é » pourcent-encodé
        self.assertNotIn("/", valeur.split("filename*=UTF-8''")[1])


class TestExportAssaini(_Base):
    def test_repere_dangereux_ne_sort_pas_du_dossier_temporaire(self):
        app = Application()
        self.ouvrage(app)
        app.s.ouvrage.lieu = "../../.."                              # repère forcé, sans passer par la saisie
        app.s.ouvrage.code_ouvrage = "x/y"
        avant = set(os.listdir(tempfile.gettempdir()))
        nom, octets = app.exporter({"quoi": "variables"})
        self.assertNotIn("/", nom)
        self.assertNotIn("..", nom)
        self.assertTrue(octets.startswith(b"PK"))
        apres = {n for n in os.listdir(tempfile.gettempdir()) if n.startswith("sorep_export_")}
        self.assertEqual(apres - avant, set())                       # dossier de travail effacé
        app.fermer({})

    def test_dossier_temporaire_efface_meme_sur_refus(self):
        app = Application()
        self.ouvrage(app)
        avant = set(os.listdir(tempfile.gettempdir()))
        with self.assertRaises(RegleMetier):
            app.exporter({"quoi": "inconnu"})
        apres = {n for n in os.listdir(tempfile.gettempdir()) if n.startswith("sorep_")}
        self.assertEqual(apres - avant, set())
        app.fermer({})


# ====================================================================== 4. jeton de lancement
class TestJetonDeLancement(_BaseHTTP):
    def test_url_du_lanceur_porte_le_jeton(self):
        self.assertIn("?jeton=" + self.app.jeton_acces, self.url)
        self.assertGreaterEqual(len(self.app.jeton_acces), 32)
        self.assertNotEqual(Application().jeton_acces, self.app.jeton_acces)

    def test_api_refusee_sans_jeton_ou_avec_un_faux(self):
        self.assertEqual(self.requete("GET", "/api/accueil", jeton=False)[0], 403)
        self.assertEqual(self.requete("GET", "/api/accueil", entetes={"X-OGIAS-Jeton": "faux"})[0], 403)
        self.assertEqual(self.requete("GET", "/api/export?quoi=referentiel", jeton=False)[0], 403)
        corps = json.dumps({"mode": "Neuf"})
        self.assertEqual(self.requete("POST", "/api/nouveau", corps, {"Content-Type": "application/json"},
                                      jeton=False)[0], 403)
        self.assertFalse(self.app.ouvert)
        self.assertEqual(self.requete("GET", "/api/accueil")[0], 200)
        self.assertEqual(self.requete("GET", "/", jeton=False)[0], 200)   # la page elle-même reste servie

    def test_cookie_depose_par_l_adresse_du_lanceur(self):
        statut, entetes, _ = self.requete("GET", "/?jeton=" + self.app.jeton_acces, jeton=False)
        self.assertEqual(statut, 303)
        self.assertEqual(entetes["Location"], "/")
        cookie = entetes["Set-Cookie"]
        for attendu in ("HttpOnly", "SameSite=Strict", "Path=/", f"ogias_jeton_{self.port}="):
            self.assertIn(attendu, cookie)
        valeur = cookie.split(";")[0]
        self.assertEqual(self.requete("GET", "/api/accueil", entetes={"Cookie": valeur}, jeton=False)[0], 200)
        self.assertEqual(self.requete("GET", "/api/accueil", entetes={"Cookie": f"ogias_jeton_{self.port}=x"},
                                      jeton=False)[0], 403)
        statut, entetes, _ = self.requete("GET", "/?jeton=faux", jeton=False)
        self.assertEqual(statut, 200)
        self.assertNotIn("Set-Cookie", entetes)

    def test_comparaison_en_temps_constant(self):
        with mock.patch.object(serveur.hmac, "compare_digest", wraps=serveur.hmac.compare_digest) as cmp:
            self.requete("GET", "/api/accueil")
        self.assertTrue(cmp.called)


# ====================================================================== 5. classeurs piégés
class TestClasseursPieges(_Base):
    def test_controle_des_octets(self):
        with self.assertRaisesRegex(ValueError, "décompressé"):
            tableur.controler_octets(_bombe())
        with self.assertRaisesRegex(ValueError, "corrompu"):
            tableur.controler_octets(b"PK pas une archive")
        tableur.controler_octets(_bombe(1024))                     # petit classeur : accepté

    def test_lecteur_interne_refuse_la_bombe(self):
        dossier = tempfile.mkdtemp(prefix="ogias-bombe-")
        self.addCleanup(shutil.rmtree, dossier, True)
        chemin = os.path.join(dossier, "piege.xlsx")
        with open(chemin, "wb") as f:
            f.write(_bombe())
        with self.assertRaisesRegex(ValueError, "décompressé"):
            tableur.lire_classeur(chemin)

    def test_plafond_de_lignes(self):
        dossier = tempfile.mkdtemp(prefix="ogias-lignes-")
        self.addCleanup(shutil.rmtree, dossier, True)
        chemin = os.path.join(dossier, "long.csv")
        with open(chemin, "w", encoding="utf-8") as f:
            f.write("a;b\n" * 30)
        with mock.patch.object(tableur, "MAX_LIGNES", 20), self.assertRaisesRegex(ValueError, "lignes"):
            tableur.lire_classeur(chemin)
        self.assertEqual(len(tableur.lire_classeur(chemin)["long"]), 30)

    def test_formats_appris_controle_avant_openpyxl(self):
        app = Application()
        contenu = base64.b64encode(_bombe()).decode()
        with mock.patch("genvar.formats_appris.analyser") as analyser:
            with self.assertRaisesRegex(RegleMetier, "décompressé"):
                app.formats_appris_action({"action": "analyser", "contenu": contenu, "fichier": "piege.xlsx"})
        analyser.assert_not_called()

    def test_import_inbound_refuse_la_bombe(self):
        app = Application()
        self.ouvrage(app)
        with self.assertRaisesRegex(RegleMetier, "décompressé"):
            app.inbound_preview({"nom": "piege.xlsx", "contenu": base64.b64encode(_bombe()).decode(),
                                 "nature": "inventaire"})
        app.fermer({})


# ====================================================================== 6. fichiers temporaires
class TestFichiersTemporaires(_Base):
    def test_base64_strict_et_copie_effacee(self):
        app = Application()
        with self.assertRaisesRegex(RegleMetier, "invalide"):
            with app._fichier_temporaire({"nom": "a.csv", "contenu": "pas du base64 !"}):
                pass
        with app._fichier_temporaire({"nom": "a.csv", "contenu": base64.b64encode(b"x;y\n").decode()}) as chemin:
            self.assertTrue(os.path.isfile(chemin))
        self.assertFalse(os.path.exists(os.path.dirname(chemin)))
        with self.assertRaises(RuntimeError):
            with app._fichier_temporaire({"nom": "a.csv", "contenu": base64.b64encode(b"x").decode()}) as chemin:
                raise RuntimeError("échec de lecture")
        self.assertFalse(os.path.exists(os.path.dirname(chemin)))


# ====================================================================== 7. historique d'annulation
class TestHistoriqueGardeSurEchec(_Base):
    def test_ouverture_refusee_garde_l_historique(self):
        app = Application()
        self.ouvrage(app)
        app.appeler("ajouter_equipement", {"type": "PM", "numero": "01", "se": "00"})
        self.assertEqual(len(app.historique), 1)
        with self.assertRaises(RegleMetier):
            app.appeler("ouvrir", {"chemin": "/etc/passwd"})
        self.assertEqual(len(app.historique), 1)
        self.assertTrue(app.ouvert)
        app.appeler("fermer", {})
        self.assertEqual(app.historique, [])


# ====================================================================== 8. requêtes mal formées
class TestRequetesMalFormees(_BaseHTTP):
    JSON = {"Content-Type": "application/json"}

    def test_corps_tronque(self):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.putrequest("POST", "/api/definir")
        for k, v in (("Content-Type", "application/json"), ("Content-Length", "100"),
                     ("X-OGIAS-Jeton", self.app.jeton_acces)):
            c.putheader(k, v)
        c.endheaders()
        c.send(b'{"champ": "libelle"}')
        c.sock.shutdown(1)                                          # le client n'enverra plus rien
        r = c.getresponse()
        self.assertEqual(r.status, 400)
        self.assertIn("tronqué", json.loads(r.read())["erreur"])

    def test_json_trop_imbrique(self):
        statut, _, corps = self.requete("POST", "/api/definir", b"[" * 100000 + b"]" * 100000, self.JSON)
        self.assertEqual(statut, 400)

    def test_deplacer_types_controles(self):
        for d in ({"idents": "abc", "uf": "UF01"}, {"idents": [1, 2], "uf": "UF01"}, {"idents": [], "uf": ["x"]}):
            statut, _, corps = self.requete("POST", "/api/equipement/deplacer", json.dumps(d), self.JSON)
            self.assertEqual(statut, 400, corps)

    def test_fichier_introuvable_message_clair_sans_chemin(self):
        with mock.patch.object(Application, "accueil", side_effect=FileNotFoundError(2, "absent", "/home/x/y.json")):
            statut, _, corps = self.requete("GET", "/api/accueil")
        self.assertEqual(statut, 400)
        erreur = json.loads(corps)["erreur"]
        self.assertIn("introuvable", erreur)
        self.assertNotIn("/home/x", erreur)

    def test_client_parti_n_est_pas_une_erreur(self):
        with mock.patch.object(serveur, "journal") as journal:
            c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
            c.request("GET", "/api/referentiel", headers={"X-OGIAS-Jeton": self.app.jeton_acces})
            c.sock.close()
            self.assertEqual(self.requete("GET", "/api/accueil")[0], 200)
        self.assertFalse(any("BrokenPipe" in str(a) or "ConnectionReset" in str(a) for a in journal.call_args_list))

    def test_delai_de_connexion(self):
        Gestionnaire = serveur.fabriquer_gestionnaire(self.app)
        self.assertEqual(Gestionnaire.timeout, 30)


# ====================================================================== 9. en-têtes et origines
class TestEntetesEtOrigines(_BaseHTTP):
    def test_entetes_de_securite(self):
        for chemin in ("/", "/api/accueil", "/introuvable.js"):
            _, entetes, _ = self.requete("GET", chemin)
            self.assertEqual(entetes["X-Content-Type-Options"], "nosniff", chemin)
            self.assertEqual(entetes["X-Frame-Options"], "DENY", chemin)
            self.assertEqual(entetes["Referrer-Policy"], "no-referrer", chemin)
            csp = entetes["Content-Security-Policy"]
            self.assertIn("frame-ancestors 'none'", csp)
            self.assertIn("object-src 'none'", csp)

    def test_get_a_effet_refuse_depuis_un_autre_site_du_poste(self):
        for quoi in ("dossier_recette", "generation_groupee"):
            for site in ("same-site", "cross-site"):
                statut, _, _ = self.requete("GET", "/api/export?quoi=" + quoi, entetes={"Sec-Fetch-Site": site})
                self.assertEqual(statut, 403, (quoi, site))
        self.assertEqual(self.requete("GET", "/api/accueil", entetes={"Sec-Fetch-Site": "same-origin"})[0], 200)
        self.assertEqual(self.requete("GET", "/api/accueil", entetes={"Sec-Fetch-Site": "same-site"})[0], 403)

    def test_telechargement_nom_assaini(self):
        statut, entetes, corps = self.requete("GET", "/api/export?quoi=referentiel&source=../../x")
        self.assertEqual(statut, 200, corps[:200])
        valeur = entetes["Content-Disposition"]
        self.assertIn("filename*=UTF-8''", valeur)
        self.assertNotIn("..", valeur)
        self.assertNotIn("/", valeur.split("filename*=")[0])

    def test_port_exclusif_sous_windows(self):
        self.assertEqual(serveur.ServeurLocal.allow_reuse_address, os.name != "nt")


class TestJournalSansChemin(_Base):
    def test_chemins_utilisateur_masques(self):
        perso = os.path.join(os.path.expanduser("~"), "Documents", "XTSTRV01.ouvrage.json")
        serveur.journal(f"Traceback\n  File \"{serveur._RACINE_PROGRAMME}/sorep_web/serveur.py\", line 1\n"
                        f"FileNotFoundError: [Errno 2] No such file: '{perso}'\nautre : \"C:\\Users\\dupont\\x.json\"")
        texte = "\n".join(serveur.lire_journal())
        self.assertNotIn(perso, texte)
        self.assertNotIn("dupont", texte)
        self.assertIn("<chemin>", texte)
        self.assertIn('File "<OGIAS>/sorep_web/serveur.py"', texte)


# ====================================================================== 10. écritures atomiques synchronisées
class TestEcrituresSynchronisees(_Base):
    def _avec_fsync(self, ecrire):
        ordre = []
        vrai_fsync, vrai_replace = os.fsync, os.replace
        with mock.patch("os.fsync", side_effect=lambda fd: (ordre.append("fsync"), vrai_fsync(fd))[1]), \
                mock.patch("os.replace", side_effect=lambda a, b: (ordre.append("replace"), vrai_replace(a, b))[1]):
            ecrire()
        self.assertIn("fsync", ordre)
        self.assertLess(ordre.index("fsync"), len(ordre) - 1 - ordre[::-1].index("replace"))

    def test_fsync_avant_remplacement(self):
        from genvar import attributs, catalogue, chemins, modeles, modeles_livrables
        from sorep_web import referentiel_ouvrage
        cat = catalogue.Catalogue.charger(chemins.fichier_catalogue_origine())
        self._avec_fsync(lambda: cat.enregistrer(os.path.join(self.donnees.name, "catalogue.json")))
        self._avec_fsync(lambda: modeles.enregistrer(modeles.vide()))
        self._avec_fsync(lambda: modeles.enregistrer(modeles.vide()))           # deuxième fois : .bak atomique
        self.assertTrue(os.path.isfile(modeles.fichier_utilisateur() + ".bak"))
        self.assertFalse(os.path.exists(modeles.fichier_utilisateur() + ".bak.tmp"))
        self._avec_fsync(lambda: modeles_livrables._ecrire_atomique(
            os.path.join(self.donnees.name, "ml", "x.bin"), b"octets"))
        self._avec_fsync(lambda: referentiel_ouvrage.ecrire(referentiel_ouvrage.lire()))
        self._avec_fsync(lambda: attributs._ecrire(attributs.lister(actifs_seulement=False)))


if __name__ == "__main__":
    unittest.main()
