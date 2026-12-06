"""Lot 3 du référentiel par client (docs/NOTE_CONCEPTION_REFERENTIEL_CLIENT.md § 8.3, § 8.4 et § 9,
docs/ARCHITECTURE_REFERENTIELS.md § 13).

Bibliothèques à deux niveaux : SOCLE livré (visible partout, lecture seule) et PÉRIMÈTRE de chaque référentiel (formats
appris, modèles de livrables, profils d'import, gammes déclarées, attributs, listes techniques de la fiche ouvrage,
briques des standards). Isolation entre référentiels, copie explicite avec provenance et refus d'écrasement, migration
de l'existant sans changement d'octet, lieux communs, cas d'erreur. Aucun lien symbolique ni droit POSIX."""
import base64
import copy
import hashlib
import json
import os
import tempfile
import unittest

from genvar import (attributs, chemins, formats_appris as fa, gammes_materiel as gm, materiel,
                    modeles_livrables as ml, perimetres, profils_import, standards)
from genvar.modele import Equipement, Ouvrage
from genvar.perimetres import ATELIER, SOCLE, CopieRefusee, PerimetreRefuse
from genvar.referentiels import Registre
from genvar.session import RegleMetier, Session
from sorep_web import referentiel_ouvrage as listes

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


def definition_format(xlsx=False):
    d = fa.definir(fa.analyser(EXEMPLE_ES, "es.csv"), {})
    return {**d, "type_fichier": "xlsx"} if xlsx else d


def octets(chemin):
    with open(chemin, "rb") as f:
        return f.read()


def instantane(dossier):
    """{chemin relatif: sha256} de tous les fichiers du dossier."""
    sortie = {}
    for racine, _, fichiers in os.walk(dossier):
        for nom in fichiers:
            f = os.path.join(racine, nom)
            sortie[os.path.relpath(f, dossier)] = hashlib.sha256(octets(f)).hexdigest()
    return sortie


class Base(unittest.TestCase):
    def setUp(self):
        self.ancien = os.environ.get("SOREP_DATA_DIR")
        self._dossier = tempfile.TemporaryDirectory(prefix="ogias-lot3-")
        os.environ["SOREP_DATA_DIR"] = self.base = self._dossier.name
        materiel._CACHE.clear()

    def tearDown(self):
        materiel._CACHE.clear()
        self._dossier.cleanup()
        if self.ancien is None:
            os.environ.pop("SOREP_DATA_DIR", None)
        else:
            os.environ["SOREP_DATA_DIR"] = self.ancien

    def clients(self):
        reg = Registre()
        self.a = reg.creer_par_copie("Client A", SOCLE, client="A")["ident"]
        self.b = reg.creer_par_copie("Client B", SOCLE, client="B")["ident"]
        return reg

    def ouvrage(self, ident, nom):
        s = Session()
        s.nouveau(False)
        s.definir("lieu", "XTST")
        s.definir("code_ouvrage", "RV")
        s.ouvrage.numero_ouvrage = "01"
        s.lier_referentiel(ident)
        s.ajouter_sous_ensemble("00")
        s.eq = s.ajouter_equipement(Equipement("00", "PM", "01"))
        s.enregistrer(os.path.join(chemins.dossier_projets(), f"{nom}.ouvrage.json"))
        return s


class TestResolution(Base):
    def test_atelier_emplacements_historiques_et_client_sous_son_dossier(self):
        self.clients()
        self.assertEqual(perimetres.chemin("formats_appris"), os.path.join(self.base, "formats_appris", "index.json"))
        self.assertEqual(perimetres.chemin("attributs", ATELIER), os.path.join(self.base, "attributs_equipements.json"))
        self.assertEqual(perimetres.chemin("gammes_materiel", self.a),
                         os.path.join(self.base, "Referentiel", "clients", self.a, "bibliotheques", "gammes_materiel",
                                      "index.json"))
        self.assertEqual(fa.dossier(self.a), os.path.join(self.base, "Referentiel", "clients", self.a,
                                                          "bibliotheques", "formats_appris"))
        self.assertEqual(set(perimetres.categories()) >= {"formats_appris", "modeles_livrables", "profils_import",
                                                          "gammes_materiel", "attributs", "briques_standards",
                                                          "listes_ouvrage"}, True)

    def test_identifiants_invalides_et_inconnus(self):
        self.clients()
        for mauvais in ("../x", "A", "a/b", "C:\\x", "x"):
            with self.subTest(ident=mauvais):
                with self.assertRaises(PerimetreRefuse):
                    perimetres.lire("formats_appris", mauvais)
                with self.assertRaises(PerimetreRefuse):
                    fa.enregistrer("Format X", "es_physiques", "Outil", definition_format(), referentiel=mauvais)
        inconnu = "0" * 32
        with self.assertRaises(PerimetreRefuse):
            fa.lister(inconnu)
        with self.assertRaises(PerimetreRefuse):
            attributs.creer(ATTRIBUT, inconnu)
        with self.assertRaises(PerimetreRefuse):
            perimetres.categorie("inconnue")
        self.assertFalse(os.path.exists(os.path.join(self.base, "Referentiel", "clients", inconnu)))

    def test_socle_en_lecture_seule(self):
        self.clients()
        for ident in (ATELIER, self.a, self.b):
            visibles = perimetres.lister("gammes_materiel", ident)
            self.assertIn("livree-s7-1500", {g["ident"] for g in visibles if g["perimetre"] == SOCLE})
            self.assertTrue(all(g["lecture_seule"] for g in visibles if g["perimetre"] == SOCLE))
            self.assertEqual(materiel.gamme("Sie - S7-1500", ident), "S7-1500")      # gamme livrée : partout
        self.assertEqual([g["ident"] for g in perimetres.lire("gammes_materiel", SOCLE)], ["livree-s7-1500"])
        for appel in (lambda: perimetres.ecrire("gammes_materiel", SOCLE, []),
                      lambda: fa.enregistrer("Format X", "es_physiques", "Outil", definition_format(),
                                             referentiel=SOCLE),
                      lambda: perimetres.copier_depuis("formats_appris", ATELIER, "0" * 12, SOCLE),
                      lambda: perimetres.racine(SOCLE)):
            with self.assertRaises(PerimetreRefuse):
                appel()
        self.assertFalse(os.path.exists(os.path.join(self.base, "socle")))
        b = standards.bibliotheque(self.a)
        self.assertEqual({x["ident"] for x in b["charte"]}, {"charte-ogias"})          # briques initiales = socle


class TestVerrou(Base):
    def test_verrou_abandonne_repris_verrou_occupe_refuse(self):
        from unittest import mock
        self.clients()
        cle = perimetres.dossier(perimetres.VERROU, self.a)
        os.makedirs(os.path.dirname(cle), exist_ok=True)
        with open(cle, "w", encoding="utf-8") as f:
            f.write("999999999")                                   # processus disparu de ce poste
        attributs.creer(ATTRIBUT, self.a)
        self.assertFalse(os.path.exists(cle))
        with open(cle, "w", encoding="utf-8") as f:
            f.write(str(os.getpid()))                              # opération en cours
        with mock.patch.object(perimetres, "ATTENTE_VERROU", 0.05):
            with self.assertRaises(PerimetreRefuse):
                attributs.creer({**ATTRIBUT, "code": "AUTRE"}, self.a)
        os.unlink(cle)
        self.assertEqual(len(attributs.lister(referentiel=self.a)), 1)

    def test_registre_illisible_et_index_mal_forme(self):
        self.clients()
        f = perimetres.chemin("formats_appris", self.a)
        os.makedirs(os.path.dirname(f), exist_ok=True)
        with open(f, "w", encoding="utf-8") as h:
            h.write('{"version": 1, "formats": {}}')
        with self.assertRaises(PerimetreRefuse) as e:
            fa.lister(self.a)
        self.assertIn("aucun écrasement", str(e.exception))
        with open(f, "w", encoding="utf-8") as h:
            h.write("{")
        with self.assertRaises(PerimetreRefuse):
            fa.lister(self.a)
        with open(os.path.join(self.base, "referentiels.json"), "w", encoding="utf-8") as h:
            h.write("{")
        with self.assertRaises(PerimetreRefuse):
            perimetres.lire("attributs", self.b)
        self.assertEqual(perimetres.lire("attributs"), [])         # l'Atelier se lit sans le registre


class TestIsolation(Base):
    def test_format_appris_du_client_a_absent_chez_b_et_a_l_atelier(self):
        self.clients()
        f = fa.enregistrer("Format du client A", "es_physiques", "Outil A", definition_format(xlsx=True),
                           "PLCTags.xlsx", GABARIT, referentiel=self.a)
        self.assertEqual([x["ident"] for x in fa.lister(self.a)], [f["ident"]])
        self.assertEqual(fa.lister(self.b), [])
        self.assertEqual(fa.lister(), [])
        self.assertIsNone(fa.trouver(f["ident"]))
        self.assertIsNone(fa.trouver(f["ident"], self.b))
        self.assertEqual(fa.gabarit(f, self.a), GABARIT)
        with self.assertRaises(fa.FormatRefuse):
            fa.gabarit(f, self.b)                                   # le gabarit ne se lit pas depuis un autre client
        self.assertFalse(os.path.exists(os.path.join(self.base, "formats_appris")))
        # même nom permis dans un autre périmètre (rien n'est partagé)
        fa.enregistrer("Format du client A", "es_physiques", "Outil B", definition_format(), referentiel=self.b)
        with self.assertRaises(fa.FormatRefuse):
            fa.enregistrer("Format du client A", "es_physiques", "Outil A", definition_format(), referentiel=self.a)
        fa.qualifier(f["ident"], "V1", "Import réel dans l'outil du client A réussi", referentiel=self.a)
        self.assertTrue(fa.qualifie(fa.trouver(f["ident"], self.a)))
        with self.assertRaises(fa.FormatRefuse):
            fa.qualifier(f["ident"], "V1", "Import réel dans l'outil du client A réussi", referentiel=self.b)
        fa.retirer_qualification(f["ident"], self.a)
        fa.supprimer(f["ident"], self.a)
        self.assertEqual(fa.lister(self.a), [])
        self.assertFalse(os.path.exists(fa._gabarit_chemin(f["ident"], self.a)))

    def test_modeles_et_profils_isoles(self):
        self.clients()
        m = ml.importer("Modèle A", "liste.csv", MODELE, referentiel=self.a)
        self.assertEqual([x["ident"] for x in ml.lister(self.a)], [m["ident"]])
        self.assertEqual((ml.lister(), ml.lister(self.b)), ([], []))
        self.assertIn("<#NOM#>", ml.texte(m["ident"], self.a))
        with self.assertRaises(ml.ModeleRefuse):
            ml.texte(m["ident"], self.b)
        self.assertEqual(ml.definir_cible(m["ident"], "supervision", "PcVue", self.a)["logiciel"], "PcVue")
        self.assertEqual(ml.resume(ml.trouver(m["ident"], self.a), self.a)["erreurs"], [])
        self.assertEqual(ml.couverture(referentiel=self.a)[0]["logiciel"], "PcVue")
        ml.ajouter_exemple(self.b)
        self.assertEqual([x["nom"] for x in ml.lister(self.b)], [ml.EXEMPLE_NOM])
        ml.supprimer(m["ident"], self.a)
        self.assertEqual(ml.lister(self.a), [])
        p = profils_import.enregistrer("Fichier du client A", "inventaire", {"repere": "Code"}, self.a)
        self.assertEqual(profils_import.trouver(p["ident"], self.a)["nom"], "Fichier du client A")
        self.assertIsNone(profils_import.trouver(p["ident"], self.b))
        self.assertEqual(profils_import.lister(), [])
        with self.assertRaises(profils_import.ProfilRefuse):
            profils_import.supprimer(p["ident"], self.b)
        with self.assertRaises(profils_import.ProfilRefuse):
            profils_import.lister(referentiel="../x")
        profils_import.supprimer(p["ident"], self.a)
        self.assertEqual(profils_import.lister(referentiel=self.a), [])

    def test_gamme_declaree_reconnue_seulement_dans_son_referentiel(self):
        self.clients()
        gm.enregistrer(copy.deepcopy(GAMME), referentiel=self.a)
        self.assertEqual(materiel.gamme("XS-1000 CPU", self.a), "XS-1000")
        self.assertIsNone(materiel.gamme("XS-1000 CPU", self.b))
        self.assertIsNone(materiel.gamme("XS-1000 CPU"))
        self.assertTrue(materiel.catalogue_pour("XS-1000", referentiel=self.a)["_atelier"])
        with self.assertRaises(materiel.CatalogueMaterielErreur):
            materiel.plateforme_materiel("XS-1000", self.b)
        self.assertEqual(materiel.plateforme_materiel("XS-1000", self.a)[0], "XS-1000")
        # le même code peut être déclaré par B, indépendamment
        gm.enregistrer({**copy.deepcopy(GAMME), "nom": "Gamme XS-1000 de B"}, referentiel=self.b)
        self.assertEqual(gm.par_code("XS-1000", self.b)["nom"], "Gamme XS-1000 de B")
        self.assertEqual(gm.par_code("XS-1000", self.a)["nom"], GAMME["nom"])
        gm.supprimer(gm.lister(self.b)[0]["ident"], self.b)
        self.assertEqual(gm.lister(self.b), [])

    def test_attributs_isoles_et_controles_de_l_ouvrage_de_son_referentiel(self):
        self.clients()
        attributs.creer(ATTRIBUT, self.a)
        self.assertEqual([a["code"] for a in attributs.applicables("PM", referentiel=self.a)], ["PUISSANCE_KW"])
        self.assertEqual(attributs.applicables("PM"), [])
        self.assertEqual(attributs.applicables("PM", referentiel=self.b), [])
        sa, sb = self.ouvrage(self.a, "XTSTRV01"), self.ouvrage(self.b, "XTSTRV02")
        self.assertTrue(any(x.code == "R-ATT-01" for x in sa.anomalies()))
        self.assertFalse(any(x.code == "R-ATT-01" for x in sb.anomalies()))
        sa.definir_attribut(sa.eq.ident, "PUISSANCE_KW", "7,5")
        with self.assertRaises(RegleMetier):
            sb.definir_attribut(sb.eq.ident, "PUISSANCE_KW", "7,5")
        attributs.modifier("PUISSANCE_KW", {**ATTRIBUT, "nom": "Puissance moteur"}, self.a)
        attributs.archiver("PUISSANCE_KW", True, self.a)
        self.assertEqual(attributs.lister(actifs_seulement=True, referentiel=self.a), [])

    def test_listes_techniques_par_referentiel_et_lieux_communs(self):
        self.clients()
        avant_atelier = listes.lire()
        listes.modifier("ajouter", "types_ouvrage", "BX", "Bâche du client A", referentiel=self.a)
        self.assertIn("BX", {t["code"] for t in listes.lire(self.a)["types_ouvrage"]})
        self.assertNotIn("BX", {t["code"] for t in listes.lire(self.b)["types_ouvrage"]})
        self.assertNotIn("BX", {t["code"] for t in listes.lire()["types_ouvrage"]})
        self.assertIsNotNone(listes.type_par_code("BX", self.a))
        self.assertIsNone(listes.type_par_code("BX", self.b))
        self.assertEqual(listes.lire(self.b)["types_ouvrage"], listes.DEFAUT["types_ouvrage"])    # socle
        listes.modifier("ajouter", "automates", "Fictif - XS-1000", regie="Automate", referentiel=self.a)
        self.assertEqual(listes.lire(self.a)["categories_sources"]["Fictif - XS-1000"], "Automate")
        self.assertNotIn("Fictif - XS-1000", listes.lire()["automates"])
        # lieux : COMMUNS, quel que soit le périmètre demandé
        listes.modifier("ajouter", "lieux", "XTST", "Lieu fictif", regie="Autre", referentiel=self.a)
        for ident in (None, self.a, self.b):
            self.assertIn("XTST", {x["code"] for x in listes.lire(ident)["lieux"]})
        self.assertEqual(listes.lire(self.a)["lieux"], listes.lire()["lieux"])
        self.assertFalse(os.path.exists(os.path.join(self.base, "Referentiel", "clients", self.b, "bibliotheques")))
        self.assertEqual(listes.lire()["types_ouvrage"], avant_atelier["types_ouvrage"])

    def test_briques_de_standard_par_referentiel(self):
        self.clients()
        from genvar.modele import ORDRE_ZONES, PLAN_DEFAUT
        plages = {f: [PLAN_DEFAUT[f][0] + 20000, PLAN_DEFAUT[f][1] + 20000] for f in ORDRE_ZONES}
        plan, _ = standards.creer_brique("adressage", "Plan du client A", {"plages": plages}, self.a)
        self.assertEqual(plan["perimetre"], self.a)
        self.assertIn(plan["ident"], {b["ident"] for b in standards.bibliotheque(self.a)["adressage"]})
        self.assertNotIn(plan["ident"], {b["ident"] for b in standards.bibliotheque(self.b)["adressage"]})
        self.assertNotIn(plan["ident"], {b["ident"] for b in standards.bibliotheque()["adressage"]})
        choix = {"charte": "charte-ogias", "outils": "outils-topkapi", "adressage": plan["ident"]}
        st = standards.creer_standard("Standard A", "", {**choix, "referentiel": self.a})
        self.assertNotIn("perimetre", st["briques"]["adressage"])
        with self.assertRaises(RegleMetier):                                   # brique d'un autre référentiel
            standards.creer_standard("Standard B", "", {**choix, "referentiel": self.b})
        self.assertEqual([s["ident"] for s in standards.du_referentiel(self.a)], [st["ident"]])
        self.assertEqual([s["ident"] for s in standards.du_referentiel(ATELIER)], [standards.IDENT_INITIAL])
        # même nom permis dans un autre référentiel, identifiant distinct
        autre, _ = standards.creer_brique("adressage", "Plan du client A", {"plages": plages}, self.b)
        self.assertNotEqual(autre["ident"], plan["ident"])


class TestCopieExplicite(Base):
    def test_copie_d_un_format_avec_provenance_refus_d_ecrasement_et_remplacement_confirme(self):
        self.clients()
        f = fa.enregistrer("Format du client A", "es_physiques", "Outil A", definition_format(xlsx=True),
                           "PLCTags.xlsx", GABARIT, referentiel=self.a)
        source_avant = instantane(os.path.join(self.base, "Referentiel", "clients", self.a))
        ap = perimetres.apercu_copie("formats_appris", self.a, f["ident"], self.b)
        self.assertFalse(ap["existe"])
        self.assertEqual(fa.lister(self.b), [])                                   # l'aperçu ne copie rien
        c = perimetres.copier_depuis("formats_appris", self.a, f["ident"], self.b, auteur="essai", motif="Reprise")
        prov = c["provenance"]
        self.assertEqual((prov["origine"], prov["source"], prov["source_nom"], prov["element_source"]),
                         ("copie", self.a, "Client A", f["ident"]))
        self.assertEqual(prov["empreinte_source"], ap["empreinte_source"])
        self.assertTrue(prov["copie_le"] and prov["auteur"] == "essai" and prov["motif"] == "Reprise")
        self.assertEqual(fa.gabarit(fa.trouver(f["ident"], self.b), self.b), GABARIT)    # gabarit copié à l'octet
        self.assertEqual(fa.lister(), [])                                          # l'Atelier n'a rien reçu
        journal = Registre().depot_de(self.b).journal()
        self.assertEqual(journal[-1]["action"], "copie de bibliothèque")
        # la source n'a pas changé (le journal de A n'est pas touché par une copie de bibliothèque)
        self.assertEqual(instantane(os.path.join(self.base, "Referentiel", "clients", self.a)), source_avant)
        # deuxième copie : refus sans confirmation, aperçu fourni
        with self.assertRaises(CopieRefusee) as e:
            perimetres.copier_depuis("formats_appris", self.a, f["ident"], self.b)
        self.assertTrue(e.exception.apercu["existe"])
        self.assertTrue(e.exception.apercu["elements_cible"][0]["identique"])
        with self.assertRaises(CopieRefusee):                                     # confirmation sans empreinte
            perimetres.copier_depuis("formats_appris", self.a, f["ident"], self.b, remplacer=True)
        empreinte = e.exception.apercu["elements_cible"][0]["empreinte"]
        r = perimetres.copier_depuis("formats_appris", self.a, f["ident"], self.b, remplacer=True,
                                     empreinte_cible=empreinte, motif="Mise à jour")
        self.assertEqual((r["ident"], len(fa.lister(self.b))), (f["ident"], 1))

    def test_remplacement_d_un_element_de_meme_nom_garde_l_identifiant_de_la_cible(self):
        self.clients()
        ma = ml.importer("Liste des variables", "a.csv", MODELE, referentiel=self.a)
        mb = ml.importer("Liste des variables", "b.csv", MODELE + b"fin B\r\n", referentiel=self.b)
        ap = perimetres.apercu_copie("modeles_livrables", self.a, ma["ident"], self.b)
        self.assertEqual((ap["existe"], ap["elements_cible"][0]["ident"]), (True, mb["ident"]))
        self.assertFalse(ap["elements_cible"][0]["identique"])
        c = perimetres.copier_depuis("modeles_livrables", self.a, ma["ident"], self.b, remplacer=True,
                                     empreinte_cible=ap["elements_cible"][0]["empreinte"])
        self.assertEqual(c["ident"], mb["ident"])
        self.assertEqual(ml.texte(mb["ident"], self.b), ml.texte(ma["ident"], self.a))
        self.assertEqual(ml.trouver(mb["ident"], self.b)["provenance"]["element_source"], ma["ident"])

    def test_copies_des_autres_categories(self):
        self.clients()
        attributs.creer(ATTRIBUT)                                                  # Atelier
        c = perimetres.copier_depuis("attributs", ATELIER, "PUISSANCE_KW", self.a)
        self.assertEqual(attributs.trouver("PUISSANCE_KW", self.a)["provenance"]["source"], ATELIER)
        attributs.modifier("PUISSANCE_KW", {**ATTRIBUT, "nom": "Puissance moteur"}, self.a)
        self.assertEqual(attributs.trouver("PUISSANCE_KW", self.a)["provenance"], c["provenance"])
        self.assertIsNone(attributs.trouver("PUISSANCE_KW", self.b))
        p = profils_import.enregistrer("Fichier A", "inventaire", {"repere": "Code"}, self.a)
        perimetres.copier_depuis("profils_import", self.a, p["ident"], ATELIER)
        self.assertEqual(profils_import.lister()[0]["provenance"]["source"], self.a)
        gm.enregistrer(copy.deepcopy(GAMME), referentiel=self.a)
        g = gm.lister(self.a)[0]
        perimetres.copier_depuis("gammes_materiel", self.a, g["ident"], self.b)
        self.assertEqual(materiel.gamme("XS-1000", self.b), "XS-1000")
        with self.assertRaises(CopieRefusee):                                      # socle : visible partout
            perimetres.copier_depuis("gammes_materiel", SOCLE, "livree-s7-1500", self.b)
        # gamme dont un texte de reconnaissance entrerait en conflit dans la cible : refusée
        gm.enregistrer({**copy.deepcopy(GAMME), "code": "XS-2000", "nom": "Autre gamme", "motifs": ["XS-2000"]},
                       referentiel=ATELIER)
        gm.enregistrer({**copy.deepcopy(GAMME), "code": "YS-1", "nom": "Gamme Y", "motifs": ["XS-2000"]},
                       referentiel=self.b)
        with self.assertRaises(CopieRefusee):
            perimetres.copier_depuis("gammes_materiel", ATELIER, gm.lister()[0]["ident"], self.b)
        # listes techniques : copie explicite d'une liste de types d'ouvrage
        listes.modifier("ajouter", "types_ouvrage", "BX", "Bâche de l'atelier")
        r = perimetres.copier_depuis("listes_ouvrage", ATELIER, "types_ouvrage", self.a, motif="Reprise")
        self.assertIn("BX", {t["code"] for t in listes.lire(self.a)["types_ouvrage"]})
        self.assertEqual(listes.lire(self.a)["provenance"]["types_ouvrage"], r["provenance"])
        with self.assertRaises(CopieRefusee) as e:
            perimetres.copier_depuis("listes_ouvrage", ATELIER, "types_ouvrage", self.a)
        perimetres.copier_depuis("listes_ouvrage", SOCLE, "types_ouvrage", self.a, remplacer=True,
                                 empreinte_cible=e.exception.apercu["elements_cible"][0]["empreinte"])
        self.assertEqual(listes.lire(self.a)["types_ouvrage"], listes.DEFAUT["types_ouvrage"])
        with self.assertRaises(PerimetreRefuse):                                   # lieux : communs, pas de copie
            perimetres.copier_depuis("listes_ouvrage", ATELIER, "lieux", self.a)
        perimetres.copier_depuis("listes_ouvrage", self.a, "automates", ATELIER, remplacer=True,
                                 empreinte_cible=perimetres.apercu_copie("listes_ouvrage", self.a, "automates",
                                                                         ATELIER)["elements_cible"][0]["empreinte"])
        self.assertIn("automates", listes.lire()["provenance"])
        listes.modifier("ajouter", "protocoles", "Protocole fictif")                # la provenance survit
        self.assertIn("automates", listes.lire()["provenance"])

    def test_copie_d_une_brique_de_standard(self):
        self.clients()
        from genvar.modele import ORDRE_ZONES, PLAN_DEFAUT
        plages = {f: [PLAN_DEFAUT[f][0] + 20000, PLAN_DEFAUT[f][1] + 20000] for f in ORDRE_ZONES}
        plan, _ = standards.creer_brique("adressage", "Plan de l'atelier", {"plages": plages})
        with self.assertRaises(RegleMetier):
            standards.creer_standard("Standard A", "", {"charte": "charte-ogias", "outils": "outils-topkapi",
                                                        "adressage": plan["ident"], "referentiel": self.a})
        c = perimetres.copier_depuis("briques_standards", ATELIER, f"adressage:{plan['ident']}", self.a)
        self.assertNotEqual(c["ident"], plan["ident"])
        self.assertEqual((c["perimetre"], c["provenance"]["element_source"]), (self.a, plan["ident"]))
        st = standards.creer_standard("Standard A", "", {"charte": "charte-ogias", "outils": "outils-topkapi",
                                                         "adressage": c["ident"], "referentiel": self.a})
        self.assertEqual(st["briques"]["adressage"]["plages"], plan["plages"])
        with self.assertRaises(CopieRefusee):                                      # brique immuable : pas d'écrasement
            perimetres.copier_depuis("briques_standards", ATELIER, f"adressage:{plan['ident']}", self.a)
        with self.assertRaises(CopieRefusee):
            perimetres.copier_depuis("briques_standards", SOCLE, "charte:charte-ogias", self.a)
        with self.assertRaises(RegleMetier):
            perimetres.apercu_copie("briques_standards", ATELIER, "inconnue", self.a)

    def test_refus_de_copie(self):
        reg = self.clients()
        f = fa.enregistrer("Format A", "es_physiques", "Outil", definition_format(), referentiel=self.a)
        with self.assertRaises(PerimetreRefuse):                                   # même périmètre
            perimetres.copier_depuis("formats_appris", self.a, f["ident"], self.a)
        with self.assertRaises(PerimetreRefuse):                                   # élément absent
            perimetres.copier_depuis("formats_appris", self.b, f["ident"], self.a)
        reg.archiver(self.b, "Client terminé")
        with self.assertRaises(PerimetreRefuse):                                   # cible archivée
            perimetres.copier_depuis("formats_appris", self.a, f["ident"], self.b)
        # une source archivée reste lisible : on peut en copier
        reg.desarchiver(self.b, "Reprise")
        g = fa.enregistrer("Format B", "es_physiques", "Outil", definition_format(), referentiel=self.b)
        reg.archiver(self.b, "Client terminé")
        perimetres.copier_depuis("formats_appris", self.b, g["ident"], self.a)
        self.assertEqual(len(fa.lister(self.a)), 2)
        with self.assertRaises(PerimetreRefuse):
            perimetres.copier_depuis("inconnue", ATELIER, "x", self.a)


class TestArchivage(Base):
    def test_referentiel_archive_lisible_jamais_modifiable(self):
        reg = self.clients()
        f = fa.enregistrer("Format A", "es_physiques", "Outil", definition_format(), referentiel=self.a)
        attributs.creer(ATTRIBUT, self.a)
        reg.archiver(self.a, "Client terminé")
        self.assertEqual([x["ident"] for x in fa.lister(self.a)], [f["ident"]])
        self.assertEqual(len(attributs.lister(referentiel=self.a)), 1)
        self.assertEqual(listes.lire(self.a)["types_ouvrage"], listes.DEFAUT["types_ouvrage"])
        for appel in (lambda: fa.enregistrer("Format A2", "es_physiques", "Outil", definition_format(),
                                             referentiel=self.a),
                      lambda: fa.supprimer(f["ident"], self.a),
                      lambda: attributs.creer({**ATTRIBUT, "code": "AUTRE"}, self.a),
                      lambda: ml.importer("Modèle", "m.csv", MODELE, referentiel=self.a),
                      lambda: gm.enregistrer(copy.deepcopy(GAMME), referentiel=self.a),
                      lambda: perimetres.ecrire("attributs", self.a, [])):
            with self.assertRaises(PerimetreRefuse):
                appel()
        with self.assertRaises(profils_import.ProfilRefuse):
            profils_import.enregistrer("Fichier A", "inventaire", {"repere": "Code"}, self.a)
        with self.assertRaises(RegleMetier):
            listes.modifier("ajouter", "types_ouvrage", "BX", "Bâche", referentiel=self.a)
        with self.assertRaises(RegleMetier):
            standards.creer_brique("outils", "Outils A", {"supervision": ""}, self.a)
        self.assertEqual([x["ident"] for x in fa.lister(self.a)], [f["ident"]])


class TestMigrationSansPerte(Base):
    def existant(self):
        """Bibliothèques de l'installation créées AVANT tout registre (comportement d'avant le lot 3)."""
        fa.enregistrer("Format existant", "es_physiques", "Outil", definition_format(xlsx=True), "x.xlsx", GABARIT)
        ml.importer("Modèle existant", "m.csv", MODELE)
        profils_import.enregistrer("Profil existant", "inventaire", {"repere": "Code"})
        gm.enregistrer(copy.deepcopy(GAMME))
        attributs.creer(ATTRIBUT)
        listes.modifier("ajouter", "types_ouvrage", "BX", "Bâche existante")
        standards.creer_brique("outils", "Outils existants", {"supervision": "TOPKAPI"})
        self.assertFalse(os.path.exists(os.path.join(self.base, "referentiels.json")))

    def test_existant_devient_l_atelier_sans_changement_d_octet(self):
        self.existant()
        s = self.ouvrage(ATELIER, "XTSTRV09")
        avant = instantane(self.base)
        lus = {c: perimetres.lire(c) for c in perimetres.CATEGORIES}
        self.clients()                                     # migration du registre + deux référentiels clients
        for c in perimetres.CATEGORIES:                    # l'Atelier lit exactement les mêmes éléments
            self.assertEqual(perimetres.lire(c, ATELIER), lus[c])
            self.assertEqual(perimetres.lire(c, self.a), [])
        self.assertEqual(materiel.gamme("XS-1000", ATELIER), "XS-1000")
        self.assertIsNone(materiel.gamme("XS-1000", self.a))
        self.assertIn("BX", {t["code"] for t in listes.lire()["types_ouvrage"]})
        self.assertNotIn("BX", {t["code"] for t in listes.lire(self.a)["types_ouvrage"]})
        self.assertIn("outils-existants", {b["ident"] for b in standards.bibliotheque()["outils"]})
        self.assertNotIn("outils-existants", {b["ident"] for b in standards.bibliotheque(self.a)["outils"]})
        Ouvrage.ouvrir(s.chemin)
        apres = instantane(self.base)
        for chemin, empreinte in avant.items():            # aucun fichier existant n'a changé ni bougé
            if chemin.startswith(os.path.join("Referentiel", "")) and chemin.endswith("journal_tracabilite.json"):
                continue
            self.assertEqual(apres.get(chemin), empreinte, chemin)

    def test_serialisation_identique_a_celle_d_avant_le_lot_3(self):
        self.existant()
        anciennes = {"formats_appris": ("formats_appris/index.json", "formats", 1),
                     "modeles_livrables": ("modeles_livrables/index.json", "modeles", 2),
                     "profils_import": ("profils_import/index.json", "profils", 1),
                     "gammes_materiel": ("gammes_materiel/index.json", "gammes", 1),
                     "attributs": ("attributs_equipements.json", "attributs", 2)}
        for c, (rel, champ, indent) in anciennes.items():
            f = os.path.join(self.base, *rel.split("/"))
            elements = json.loads(octets(f))[champ]
            attendu = (json.dumps({"version": 1, champ: elements}, ensure_ascii=False, indent=indent)
                       + "\n").encode("utf-8")
            self.assertEqual(octets(f), attendu, c)
            perimetres.ecrire(c, ATELIER, elements)       # réécriture à l'identique
            self.assertEqual(octets(f), attendu, c)
        self.assertFalse(any(n.endswith(".lock") for n in os.listdir(self.base)))


class TestAucuneRegleClient(unittest.TestCase):
    def test_aucun_identifiant_de_client_ni_copie_implicite_dans_le_code(self):
        """Les moteurs ne connaissent aucun référentiel particulier, et la copie n'est appelée par aucun module."""
        import re
        racine = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        definitions = {os.path.join("genvar", "perimetres.py"), os.path.join("genvar", "standards.py"),
                       os.path.join("sorep_web", "referentiel_ouvrage.py")}
        for paquet in ("genvar", "sorep_web"):
            for dossier, _, fichiers in os.walk(os.path.join(racine, paquet)):
                for nom in fichiers:
                    if not nom.endswith(".py"):
                        continue
                    f = os.path.join(dossier, nom)
                    texte = octets(f).decode("utf-8")
                    rel = os.path.relpath(f, racine)
                    with self.subTest(fichier=rel):
                        self.assertIsNone(re.search(r"['\"][0-9a-f]{32}['\"]", texte))
                        if rel not in definitions:
                            self.assertNotIn("copier_depuis(", texte)


class TestServeur(Base):
    def test_bibliotheques_creees_pendant_qu_un_ouvrage_du_client_est_ouvert(self):
        from sorep_web.serveur import Application
        self.clients()
        s = self.ouvrage(self.a, "XTSTRV01")
        app = Application()
        app.appeler("ouvrir", {"chemin": s.chemin})
        self.assertEqual(app._perimetre(), self.a)
        r = app.formats_appris_action({"action": "enregistrer", "fichier": "es.csv",
                                       "contenu": base64.b64encode(EXEMPLE_ES).decode(), "nature": "es_physiques",
                                       "logiciel": "Outil A", "nom": "Appris chez A", "reglages": {}})
        self.assertIsNotNone(fa.trouver(r["ident"], self.a))
        self.assertEqual((fa.lister(), fa.lister(self.b)), ([], []))
        r = app.modeles_livrables_action({"action": "importer", "nom": "Modèle A", "fichier": "m.csv",
                                          "contenu": base64.b64encode(MODELE).decode()})
        self.assertEqual([m["nom"] for m in ml.lister(self.a)], ["Modèle A"])
        self.assertEqual([m["nom"] for m in r["modeles"]], ["Modèle A"])
        app.profils_import_action({"action": "enregistrer", "nom": "Fichier A", "nature": "inventaire",
                                   "correspondances": {"repere": "Code"}})
        self.assertEqual(len(profils_import.lister(referentiel=self.a)), 1)
        app.attributs_action({"action": "creer", "definition": ATTRIBUT})
        self.assertEqual(len(attributs.lister(referentiel=self.a)), 1)
        app.gammes_materiel_action({"action": "enregistrer", "gamme": copy.deepcopy(GAMME)})
        self.assertEqual(len(gm.lister(self.a)), 1)
        app.listes_ouvrage_action({"action": "ajouter", "groupe": "types_ouvrage", "code": "BX", "libelle": "Bâche A"})
        self.assertIn("BX", {t["code"] for t in app.listes_ouvrage({})["types_ouvrage"]})
        app.standards_action({"action": "brique", "famille": "outils", "nom": "Outils A",
                              "contenu": {"supervision": "TOPKAPI"}})
        self.assertIn("outils-a", {b["ident"] for b in standards.bibliotheque(self.a)["outils"]})
        # rien n'est sorti du périmètre du client A
        for c in perimetres.CATEGORIES:
            self.assertEqual(perimetres.lire(c, ATELIER), [], c)
            self.assertEqual(perimetres.lire(c, self.b), [], c)
        self.assertNotIn("BX", {t["code"] for t in listes.lire()["types_ouvrage"]})
        app.appeler("fermer", {})
        self.assertEqual(app._perimetre(), ATELIER)
        self.assertEqual(app.formats_appris_web({})["formats"], [])
        self.assertNotIn("BX", {t["code"] for t in app.listes_ouvrage({})["types_ouvrage"]})


if __name__ == "__main__":
    unittest.main()
