"""Lot 5 du référentiel par client : interface (navigateur et serveur réels, données temporaires).

Sélecteur et gestion des référentiels (création par copie, renommage, archivage motivé, journal), ouvrage lié au
référentiel de son standard (référence figée visible), migration contrôlée par duplication, packages d'échange
(export puis import avec conflit refusé), politique de sélection des matériels (tableau, masquage local, adoption
d'une révision qui ne change que la politique, avertissement et refus), accessibilité de base (focus dans les
fenêtres), zéro erreur JavaScript, captures 1366 × 768 en clair et en sombre."""
import base64
import os
from pathlib import Path
import tempfile
from unittest.mock import patch

from genvar import chemins, packages, politique_materiel as pm
from genvar.referentiels import SOCLE, Registre
from genvar.modele import Equipement
from genvar.session import Session
from support import ServeurNavigateur

CAPTURES = Path(os.environ.get("OGIAS_CAPTURE_DIR", "artifacts/ci/captures"))


class Base(ServeurNavigateur):
    def setUp(self):
        type(self).numero += 1
        self.context = self.browser.new_context(viewport={"width": 1366, "height": 768}, accept_downloads=True)
        self.addCleanup(self.context.close)
        self.page = self.context.new_page()
        self.erreurs = []
        self.page.on("pageerror", lambda e: self.erreurs.append(str(e)))

    def tearDown(self):
        self.assertEqual(self.erreurs, [])

    def aller(self, route, attendre, etat="visible"):
        self.page.goto("about:blank")                  # rechargement complet, même si seule l'ancre change
        self.page.goto(self.url + route, wait_until="networkidle")
        self.page.wait_for_selector(attendre, state=etat)

    def capture(self, nom):
        CAPTURES.mkdir(parents=True, exist_ok=True)
        # transitions coupées : la capture sombre ne doit pas saisir un état intermédiaire du changement de thème
        self.page.add_style_tag(content="*, *::before, *::after { transition: none !important; animation: none !important; }")
        for theme in ("light", "dark"):
            self.page.evaluate("t => document.documentElement.dataset.theme = t", theme)
            self.page.evaluate("() => new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)))")
            self.page.screenshot(path=str(CAPTURES / f"lot5-{nom}-{'clair' if theme == 'light' else 'sombre'}-1366.png"))
        self.page.evaluate("() => document.documentElement.dataset.theme = 'light'")

    def focus_dans_modale(self):
        return self.page.evaluate("() => !!document.activeElement && !!document.activeElement.closest('#modale .boite')")

    def verifier_piege(self):
        """Focus dans la fenêtre, Tab et Maj+Tab ne la quittent pas (fenêtre de dialogue modale)."""
        self.assertTrue(self.focus_dans_modale())
        boite = self.page.locator("#modale .boite")
        self.assertEqual(boite.get_attribute("role"), "dialog")
        self.assertEqual(boite.get_attribute("aria-modal"), "true")
        for _ in range(25):
            self.page.keyboard.press("Tab")
            self.assertTrue(self.focus_dans_modale())
        self.page.keyboard.press("Shift+Tab")
        self.assertTrue(self.focus_dans_modale())

    def creer_referentiel(self, nom, source="socle"):
        return self.api("/api/referentiels/action", {"action": "creer", "nom": nom, "client": nom, "source": source,
                                                     "motif": "Essai lot 5"})["referentiel"]["ident"]

    def ouvrage_fictif(self, nom, protege=False, automate="Sch - M340"):
        """Ouvrage du référentiel Atelier, rattaché à sa révision publiée, rangé dans « Mes ouvrages »."""
        with patch.dict(os.environ, {"SOREP_DATA_DIR": str(self.data)}):
            chemin = Path(chemins.dossier_projets()) / f"{nom}.ouvrage.json"
            s = Session()
            s.nouveau(False)
            s.definir("lieu", "XTST")
            s.definir("code_ouvrage", "RV")
            s.ouvrage.numero_ouvrage = f"{type(self).numero:02d}"
            s.ouvrage.libelle = f"Ouvrage fictif {nom}"
            s.ouvrage.automate = automate
            s.lier_referentiel("atelier")
            s.ajouter_sous_ensemble("00")
            e = s.ajouter_equipement(Equipement("00", "EV", "01"))
            s.decider_propositions(e.ident, "retenir")
            s.valider_equipements([e.ident])
            if protege:
                s.ouvrage.deja_exporte = True
            s.enregistrer(str(chemin))
        return chemin


class TestDefautInchange(Base):
    """Un seul référentiel (Atelier) : écran Référentiel identique, pas de sélecteur, une commande discrète."""

    def test_un_seul_referentiel_aucun_selecteur(self):
        self.aller("#/referentiel", ".bandeau-ref h1")
        self.assertEqual(self.page.locator(".bandeau-ref h1").inner_text().strip(), "Référentiel métier")
        self.assertEqual(self.page.locator("#rc-choix").count(), 0)
        self.assertTrue(self.page.locator(".o-ruban #rc-gerer").is_visible())
        self.page.locator("#rc-gerer").click()
        self.page.wait_for_selector("#modale [data-rc]")
        self.assertEqual(self.page.locator("#modale [data-rc]").count(), 1)
        self.assertIn("Atelier (par défaut)", self.page.locator("#modale tbody").inner_text())
        self.assertEqual(self.page.locator("#modale [data-rc-statut]").count(), 0)   # le défaut ne s'archive pas
        self.verifier_piege()
        self.page.keyboard.press("Escape")
        self.assertTrue(self.page.locator("#modale").is_hidden())


class TestReferentielsInterface(Base):
    def test_creer_par_copie_renommer_archiver_journal(self):
        self.aller("#/referentiel", ".bandeau-ref h1")
        self.page.locator("#rc-gerer").click()
        self.page.wait_for_selector("#rc-creer")
        self.page.locator("#rc-creer").click()
        self.page.wait_for_selector("#rc-nom")
        self.assertTrue(self.focus_dans_modale())
        self.page.locator("#m-ok").click()
        self.assertIn("Indiquez le nom", self.page.locator("#m-err").inner_text())
        self.page.fill("#rc-nom", "Client Alpha")
        self.page.fill("#rc-client", "Alpha")
        self.page.select_option("#rc-source", "socle")
        self.page.fill("#rc-motif", "Nouveau client")
        self.page.locator("#m-ok").click()
        self.page.wait_for_selector('#modale tr[data-rc]:has-text("Client Alpha")')
        ligne = self.page.locator('#modale tr[data-rc]:has-text("Client Alpha")')
        self.assertIn("copie du socle livré", ligne.inner_text())
        self.assertIn("R0001", ligne.inner_text())
        self.capture("gestion-referentiels")
        # Nom déjà pris : refus clair, rien n'est créé
        self.page.locator("#rc-creer").click()
        self.page.fill("#rc-nom", "client alpha")
        self.page.locator("#m-ok").click()
        self.page.wait_for_function("() => document.querySelector('#m-err').textContent.length > 0")
        self.assertTrue(self.page.locator("#m-err").inner_text().strip())
        self.page.locator("#rc-retour").click()
        self.page.wait_for_selector("#rc-creer")
        self.assertEqual(self.page.locator('#modale tr[data-rc]:has-text("Client Alpha")').count(), 1)
        # Renommer
        ident = ligne.get_attribute("data-rc")
        self.page.locator(f'[data-rc-renommer="{ident}"]').click()
        self.page.fill("#rc-nom", "Client Alpha (eau)")
        self.page.locator("#m-ok").click()
        self.page.wait_for_selector('#modale tr[data-rc]:has-text("Client Alpha (eau)")')
        # Archiver : motif obligatoire puis confirmation explicite
        self.page.locator(f'[data-rc-statut="{ident}"]').click()
        self.page.wait_for_selector("#rc-motif")
        self.page.locator("#m-ok").click()
        self.assertIn("motif", self.page.locator("#m-err").inner_text())
        self.page.fill("#rc-motif", "Contrat terminé")
        self.page.locator("#m-ok").click()
        self.assertIn("confirmation", self.page.locator("#m-err").inner_text())
        self.assertEqual(self.api("/api/referentiels")["referentiels"][-1]["statut"], "actif")
        self.page.locator("#rc-confirme").check()
        self.page.locator("#m-ok").click()
        self.page.wait_for_selector(f'tr[data-rc="{ident}"] .badge.b-al')
        # Journal consultable
        self.page.locator(f'[data-rc-journal="{ident}"]').click()
        self.page.wait_for_selector("#modale h2:has-text('Journal')")
        journal = self.page.locator("#modale .boite-corps").inner_text()
        for action in ("création", "renommage", "archivage"):
            self.assertIn(action, journal)
        self.assertIn("Contrat terminé", journal)
        self.assertIn("Chaînage du journal intact", journal)
        self.page.locator("#rc-retour").click()
        # Désarchiver
        self.page.locator(f'[data-rc-statut="{ident}"]').click()
        self.page.fill("#rc-motif", "Contrat renouvelé")
        self.page.locator("#rc-confirme").check()
        self.page.locator("#m-ok").click()
        self.page.wait_for_selector(f'tr[data-rc="{ident}"] .badge.b-ok')
        self.page.keyboard.press("Escape")
        # Le sélecteur discret apparaît (plus d'un référentiel) ; l'écran suit le référentiel choisi
        self.page.wait_for_selector("#rc-choix")
        self.page.select_option("#rc-choix", ident)
        self.page.wait_for_function("() => document.querySelector('.bandeau-ref h1').textContent.includes('Client Alpha')")
        self.assertEqual(self.api("/api/referentiels")["courant"], ident)
        self.capture("selecteur-referentiel")
        self.page.select_option("#rc-choix", "atelier")
        self.page.wait_for_function("() => !document.querySelector('.bandeau-ref h1').textContent.includes('Client Alpha')")

    def test_ouvrage_lie_au_referentiel_du_standard(self):
        ident = self.creer_referentiel("Client Bêta")
        st = self.api("/api/standards/action", {"action": "creer", "nom": "Standard Bêta", "choix": {
            "charte": "charte-ogias", "adressage": "adressage-defaut", "outils": "outils-topkapi", "referentiel": ident}})
        standard = next(s for s in st["standards"] if s["nom"] == "Standard Bêta") if "standards" in st else None
        ident_std = standard["ident"] if standard else self.api("/api/standards")["standards"][-1]["ident"]
        # Création : le choix du standard affiche le référentiel qu'il détermine (lecture seule)
        self.api("/api/nouveau", {"mode": "Neuf"})
        self.aller("#/inventaire", f'#standard-choix option[value="{ident_std}"]', "attached")
        self.page.select_option("#standard-choix", ident_std)
        self.page.wait_for_function("() => document.querySelector('#standard-referentiel').textContent.includes('Client Bêta')")
        self.api("/api/listes-ouvrage/action", {"action": "ajouter", "groupe": "lieux", "code": "XTST", "libelle": "Lieu fictif"})
        self.api("/api/fiche-ouvrage", {"action": "creer", "standard": ident_std, "identification": {
            "lieu": "XTST", "code_ouvrage": "RV", "numero_ouvrage": "61", "libelle": "Ouvrage Bêta", "revision": "A"}})
        self.aller("#/inventaire", "#ref-ouvrage")
        texte = self.page.locator("#ref-ouvrage").inner_text()
        self.assertIn("Client Bêta", texte)
        self.assertIn("R0001", texte)
        self.assertRegex(texte, r"empreinte [0-9a-f]{12}")
        self.assertEqual(self.page.locator("#ref-version-recente").count(), 0)
        # Une nouvelle révision de SON référentiel : bandeau « version plus récente de votre référentiel »
        dep_action = "/api/referentiel/cycle/action"
        self.api(dep_action, {"action": "creer_brouillon"})
        self.api("/api/referentiel/politique-materiel/action", {"gamme": "S7-1500", "statut": "deconseillee", "motif": "Hors standard"})
        v = self.api(dep_action, {"action": "valider"})
        self.api(dep_action, {"action": "publier", "motif": "Politique de sélection", "empreinte": v["empreinte_validee"]})
        self.aller("#/inventaire", "#ref-version-recente")
        bandeau = self.page.locator("#ref-version-recente").inner_text()
        self.assertIn("votre référentiel « Client Bêta »", bandeau)
        self.assertIn("R0002", bandeau)
        self.assertIn("R0001", self.page.locator("#ref-ouvrage").inner_text())     # référence figée inchangée
        self.capture("fiche-ouvrage-referentiel")
        self.api("/api/fermer", {})

    def test_migration_par_duplication_avec_apercu(self):
        self.creer_referentiel("Client Gamma")
        chemin = self.ouvrage_fictif("migration-gamma", protege=True)
        avant = chemin.read_bytes()
        self.api("/api/ouvrir", {"chemin": str(chemin)})
        self.aller("#/inventaire", "#ref-ouvrage")
        self.page.wait_for_selector("#ref-migrer:not([hidden])")
        self.page.locator("#ref-migrer").click()
        self.page.wait_for_selector("#mg-cible")
        self.assertTrue(self.focus_dans_modale())
        self.page.select_option("#mg-cible", label="Client Gamma · Client Gamma")
        self.page.locator("#m-ok").click()
        self.page.wait_for_selector("#mg-precedent")
        corps = self.page.locator("#modale .boite-corps").inner_text()
        self.assertIn("Recommandation : DUPLICATION", corps)
        self.assertIn("Aucun blocage", corps)
        self.assertEqual(self.page.locator(".rc-etapes [aria-current='step']").inner_text().strip()[-18:], "Analyse des écarts")
        self.capture("migration-analyse")
        self.page.locator("#m-ok").click()
        self.page.wait_for_selector("#mg-motif")
        self.assertTrue(self.page.locator('input[name="mg-mode"][value="duplication"]').is_checked())
        # Changement en place d'un ouvrage protégé : la confirmation renforcée apparaît
        self.page.locator('input[name="mg-mode"][value="en_place"]').check()
        self.assertTrue(self.page.locator("#mg-renforcee-l").is_visible())
        self.page.locator('input[name="mg-mode"][value="duplication"]').check()
        self.assertTrue(self.page.locator("#mg-renforcee-l").is_hidden())
        self.page.locator("#m-ok").click()
        self.assertIn("motif", self.page.locator("#m-err").inner_text())
        self.page.fill("#mg-motif", "Reprise par le client Gamma")
        self.page.locator("#m-ok").click()
        self.assertIn("confirmation", self.page.locator("#m-err").inner_text())
        self.assertEqual(chemin.read_bytes(), avant)                   # rien n'est écrit sans confirmation
        self.page.locator("#mg-relu").check()
        self.page.locator("#m-ok").click()
        self.page.wait_for_selector("#mg-ouvrir")
        self.assertIn("Nouvel ouvrage créé", self.page.locator("#modale .boite-corps").inner_text())
        self.assertEqual(chemin.read_bytes(), avant)                   # l'ouvrage d'origine est intact
        copies = sorted(chemin.parent.glob("migration-gamma_migration*.ouvrage.json"))
        self.assertEqual(len(copies), 1)
        self.page.locator("#mg-ouvrir").click()
        self.page.wait_for_function("() => (document.querySelector('#ref-ouvrage')?.textContent || '').includes('Client Gamma')")
        self.api("/api/fermer", {})

    def test_packages_export_puis_import_conflit_refuse(self):
        # Export par l'interface (Fichier › Échanger des packages) : un package .zip contrôlable
        ident = self.creer_referentiel("Client Delta")
        self.aller("#/ouvrages", "#o-menus")
        self.page.locator('[data-o-menu="0"]').click()
        self.page.locator('.o-menu [role="menuitem"]:has-text("Échanger des packages")').click()
        self.page.wait_for_selector("#pk-referentiel")
        self.verifier_piege()
        self.page.select_option("#pk-referentiel", ident)
        self.page.locator("#pk-bibliotheques").check()
        with self.page.expect_download() as telechargement:
            self.page.locator("#m-ok").click()
        package = Path(tempfile.mkdtemp(prefix="ogias-lot5-")) / "delta.zip"
        telechargement.value.save_as(str(package))
        self.assertTrue(package.read_bytes().startswith(b"PK"))
        self.assertIn("identique", str(self.api("/api/packages/import/apercu", {
            "contenu": base64.b64encode(package.read_bytes()).decode()})["resume"]))
        self.page.keyboard.press("Escape")
        # Conflit réel : un autre poste publie R0002 du référentiel « Epsilon », ce poste publie SA propre R0002
        autre = tempfile.mkdtemp(prefix="ogias-lot5-poste-b-")
        with patch.dict(os.environ, {"SOREP_DATA_DIR": autre}):
            reg = Registre()
            eps = reg.creer_par_copie("Client Epsilon", SOCLE, client="Epsilon")["ident"]
            _, p1 = packages.exporter({"contenu": "referentiel", "referentiel": eps})
        ap = self.api("/api/packages/import/apercu", {"contenu": base64.b64encode(p1).decode()})
        self.api("/api/packages/import/appliquer", {"jeton": ap["jeton"], "decisions": {f"referentiel:{eps}": "importer"},
                                                    "empreinte": ap["empreinte"], "confirmer": True})
        with patch.dict(os.environ, {"SOREP_DATA_DIR": autre}):
            dep = Registre().depot_de(eps)
            dep.creer_brouillon("poste B")
            pm.modifier_brouillon(dep, "M580", "interdite", "Poste B")
            dep.publier("R0002 du poste B", dep.valider("poste B")["empreinte_validee"], "poste B")
            _, p2 = packages.exporter({"contenu": "referentiel", "referentiel": eps})
        self.api("/api/fermer", {})
        self.api("/api/referentiels/action", {"action": "choisir", "ident": eps})
        self.api("/api/referentiel/cycle/action", {"action": "creer_brouillon"})
        self.api("/api/referentiel/politique-materiel/action", {"gamme": "STB", "statut": "deconseillee"})
        v = self.api("/api/referentiel/cycle/action", {"action": "valider"})
        self.api("/api/referentiel/cycle/action", {"action": "publier", "motif": "R0002 locale", "empreinte": v["empreinte_validee"]})
        self.api("/api/referentiels/action", {"action": "choisir", "ident": "atelier"})
        package.write_bytes(p2)
        avant = self.api("/api/referentiels")["referentiels"]
        # Import en deux temps : fichier, aperçu élément par élément, confirmation, compte rendu
        self.page.evaluate("() => ouvrirEchangePackages('importer')")
        self.page.wait_for_selector("#pk-fichier")
        self.page.locator("#m-ok").click()
        self.assertIn("Choisissez le fichier", self.page.locator("#m-err").inner_text())
        self.page.set_input_files("#pk-fichier", str(package))
        self.page.locator("#m-ok").click()
        self.page.wait_for_selector("[data-pk-decision]")
        ligne = self.page.locator(f'tr[data-pk-cle="referentiel:{eps}"]')
        self.assertIn("Conflit", ligne.inner_text())
        self.assertIn("R0002", ligne.inner_text())
        options = ligne.locator("option").all_inner_texts()
        self.assertNotIn("Importer", options)                          # aucun écrasement proposé
        self.assertEqual(ligne.locator("select").input_value(), "ignorer")
        self.capture("package-apercu")
        self.page.locator("#m-ok").click()
        self.assertIn("confirmation", self.page.locator("#m-err").inner_text())
        self.page.locator("#pk-confirme").check()
        self.page.locator("#m-ok").click()
        self.page.wait_for_selector("#modale h2:has-text('Compte rendu')")
        self.assertIn("ignoré", self.page.locator("#modale tbody").inner_text())
        self.assertEqual(self.api("/api/referentiels")["referentiels"], avant)
        self.page.keyboard.press("Escape")

    def test_politique_gammes_adoption_avertissement_et_refus(self):
        chemin = self.ouvrage_fictif("politique-atelier")
        # Brouillon de l'Atelier : tableau des gammes, statut et motif, masquage local distinct
        self.api("/api/referentiel/cycle/action", {"action": "creer_brouillon"})
        self.aller("#/referentiel", '[data-ref-objet="gammes"]')
        self.page.locator('[data-ref-objet="gammes"]').click()
        self.page.wait_for_selector('[data-pol-statut="M580"]')
        self.page.fill('[data-pol-motif="M580"]', "Standard 2027 : M340 seulement")
        for gamme, statut, libelle in (("M580", "interdite", "Interdite"), ("S7-1500", "deconseillee", "Déconseillée"),
                                       ("M340", "preferee", "Préférée")):
            self.page.select_option(f'[data-pol-statut="{gamme}"]', statut)
            self.page.wait_for_selector(f".toast:has-text('{gamme} : {libelle} (brouillon)')")
            self.page.wait_for_function(f"() => document.querySelector('[data-pol-statut=\"{gamme}\"]')?.value === '{statut}'")
        self.page.wait_for_function("() => document.querySelector('tr[data-pol]')?.dataset.pol === 'M340'")
        ordre = self.page.locator("tr[data-pol]").evaluate_all("l => l.map(x => x.dataset.pol)")
        self.assertEqual(ordre[0], "M340")                              # préférée en tête
        self.assertEqual(ordre[-1], "M580")                             # interdite en dernier
        pol = self.api("/api/referentiel/politique-materiel?source=brouillon")
        self.assertIn({"gamme": "M580", "reference": "", "statut": "interdite", "motif": "Standard 2027 : M340 seulement"}, pol["regles"])
        self.page.locator('[data-pol-masquer="STB"]').check()
        self.page.wait_for_selector(".toast:has-text('préférence d')")
        self.assertEqual(self.api("/api/referentiel/politique-materiel?source=brouillon")["masquees"], ["STB"])
        self.assertNotIn("STB", [r["gamme"] for r in self.api("/api/referentiel/politique-materiel?source=brouillon")["regles"]])
        self.capture("politique-gammes")
        v = self.api("/api/referentiel/cycle/action", {"action": "valider"})
        self.api("/api/referentiel/cycle/action", {"action": "publier", "motif": "Politique 2027", "empreinte": v["empreinte_validee"]})
        # L'ouvrage reste sur sa révision : bandeau, puis adoption d'une révision qui ne change que la politique
        self.api("/api/ouvrir", {"chemin": str(chemin)})
        self.aller("#/inventaire", "#ref-adopter-revision")
        self.page.locator("#ref-adopter-revision").click()
        self.page.wait_for_selector("#ar-relu")
        corps = self.page.locator("#modale .boite-corps").inner_text()
        self.assertIn("M580", corps)
        self.assertIn("Interdite", corps)
        self.capture("adoption-revision")
        self.page.locator("#m-ok").click()
        self.assertIn("analyse d'impact", self.page.locator("#m-err").inner_text())
        self.page.locator("#ar-relu").check()
        self.page.locator("#m-ok").click()
        self.page.wait_for_selector("#ref-annuler-adoption")
        self.assertEqual(self.page.locator("#ref-version-recente").count(), 0)
        ra = self.api("/api/ouvrage")["referentiel"]["rattachement"]
        self.assertEqual(ra["revision"], ra["revision_publiee"])
        self.assertFalse(ra["plus_recente"])
        self.assertIn(f"R{ra['revision']:04d}", self.page.locator("#ref-ouvrage").inner_text())
        # Source d'acquisition : statuts affichés ; interdite refusée, déconseillée avec avertissement
        self.page.wait_for_selector('#automate option[data-statut="interdite"]', state="attached")
        self.assertIn("(interdite)", self.page.locator('#automate option[value="Sch - M580"]').text_content())
        self.assertIn("(préférée)", self.page.locator('#automate option[value="Sch - M340"]').text_content())
        premier = self.page.evaluate("""() => { const o = document.querySelector('#automate option[value="Sch - M340"]');
            const g = o.parentElement; return [...g.querySelectorAll('option')].find(x => !x.hidden && x.value).value; }""")
        self.assertEqual(premier, "Sch - M340")                         # préférée en tête de sa famille
        self.page.locator("#fiche-ouvrage > summary").click()
        self.page.select_option("#automate", "Sch - M580")
        self.page.locator("#fiche-modifier").click()
        self.page.wait_for_function("() => document.querySelector('#fiche-erreur').textContent.includes('nterdite')")
        self.assertIn("Sch - M340", self.api("/api/ouvrage")["identification"]["automate"])
        self.page.select_option("#automate", "Sie - S7-1500")
        self.page.locator("#fiche-modifier").click()
        self.page.wait_for_selector(".toast.alerte:has-text('Avertissement')")
        self.assertEqual(self.api("/api/ouvrage")["identification"]["automate"], "Sie - S7-1500")
        self.api("/api/fermer", {})
