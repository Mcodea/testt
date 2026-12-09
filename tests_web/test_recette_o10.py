"""Lot O10 (09/12/2026) : cahier de recette (docs/AUDIT_OUVERTURE.md § 15), navigateur réel.

Fiche client chargée une fois (Référentiel › Gérer les référentiels › Fiche client…), reprise par le cahier d'un
ouvrage de ce client ; regroupement FAT par carte et voie ; matériel propre au site du cahier SAT saisi, modifié en
place puis vidé. Captures en thèmes clair et sombre."""
import io
import os
import tempfile
import zipfile
from pathlib import Path

from support import ServeurNavigateur


class TestRecetteO10(ServeurNavigateur):
    def setUp(self):
        type(self).numero += 1
        refs = self.api('/api/referentiels')['referentiels']
        client = next((r for r in refs if r['nom'] == 'Client fictif web'), None)
        if client is None:
            client = self.api('/api/referentiels/action', {'action': 'creer', 'nom': 'Client fictif web',
                                                          'client': 'Syndicat fictif', 'source': 'socle'})['referentiel']
        self.ident = client['ident']
        if not any(s['nom'] == 'Standard fictif web' for s in self.api('/api/standards')['standards']):
            self.api('/api/standards/action', {'action': 'creer', 'nom': 'Standard fictif web', 'choix': {
                'charte': 'charte-ogias', 'adressage': 'adressage-defaut', 'outils': 'outils-topkapi',
                'referentiel': self.ident}})
        std = next(s for s in self.api('/api/standards')['standards'] if s['nom'] == 'Standard fictif web')
        self.api('/api/nouveau', {'mode': 'Neuf'})
        if not any(x['code'] == 'XTST' for x in self.api('/api/listes-ouvrage')['lieux']):
            self.api('/api/listes-ouvrage/action', {'action': 'ajouter', 'groupe': 'lieux', 'code': 'XTST',
                                                   'libelle': 'Lieu fictif'})
        self.api('/api/fiche-ouvrage', {'action': 'creer', 'standard': std['ident'], 'identification': {
            'lieu': 'XTST', 'code_ouvrage': 'RV', 'numero_ouvrage': f'{40 + self.numero:02d}',
            'libelle': 'Recette O10 fictive', 'automate': 'Sch - M340', 'revision': 'A'}})
        idents = []
        for t, n in (('HV', '01'), ('PM', '01')):
            i = self.api('/api/equipement/ajouter', {'type': t, 'numero': n, 'se': '00'})['ident']
            self.api('/api/equipement/proposition', {'ident_eq': i, 'decision': 'retenir'})
            idents.append(i)
        self.api('/api/equipement/valider', {'idents': idents, 'valide': True})
        self.context = self.browser.new_context(viewport={'width': 1440, 'height': 900}, accept_downloads=True)
        self.addCleanup(self.context.close)
        self.page = self.context.new_page()
        self.erreurs = []
        self.page.on('pageerror', lambda e: self.erreurs.append(str(e)))

    def tearDown(self):
        self.assertEqual(self.erreurs, [])

    def ouvrir(self, route):
        self.page.goto('about:blank')                     # rechargement complet, même depuis un autre écran
        self.page.goto(self.url + route, wait_until='networkidle')
        self.page.locator('#o-explorateur .o-panneau-tete').wait_for()

    def captures(self, nom):
        dossier = Path(os.environ.get('OGIAS_CAPTURE_DIR', 'artifacts/ci/captures'))
        dossier.mkdir(parents=True, exist_ok=True)
        for theme in ('light', 'dark'):
            self.page.evaluate("t => { document.documentElement.dataset.theme = t; }", theme)
            self.page.wait_for_timeout(400)
            self.page.screenshot(path=str(dossier / f'{nom}-{theme}-1440.png'))
            fond = self.page.evaluate("() => getComputedStyle(document.querySelector('.boite') || document.body).backgroundColor")
            self.assertNotEqual(fond, 'rgba(0, 0, 0, 0)')
        self.page.evaluate("() => { document.documentElement.dataset.theme = 'light'; }")

    def toast(self, texte):
        self.page.wait_for_function("t => document.querySelector('#toasts')?.innerText.includes(t)", arg=texte)

    def test_fiche_client_logo_charge_une_fois_et_repris_par_le_cahier(self):
        from PIL import Image
        dossier = Path(tempfile.mkdtemp())
        logo = dossier / 'logo_client.png'
        tampon = io.BytesIO()
        Image.new('RGB', (360, 120), (14, 110, 140)).save(tampon, 'PNG')
        logo.write_bytes(tampon.getvalue())
        self.ouvrir('#/referentiel')
        self.page.locator('#rc-gerer').click()
        boite = self.page.locator('.boite')
        boite.locator(f'[data-rc-fiche="{self.ident}"]').click()
        boite.locator('#fc-client').wait_for()
        self.assertIn('Pas encore de fiche', boite.locator('#fc-version').inner_text())
        faux = dossier / 'faux.png'
        faux.write_bytes(b'pas une image')
        boite.locator('#fc-fichier').set_input_files(str(faux))
        self.page.wait_for_function("() => document.querySelector('#m-err')?.textContent.includes('PNG')")
        boite.locator('#fc-fichier').set_input_files(str(logo))
        boite.locator('#fc-apercu img').wait_for()
        self.assertIn('v1', boite.locator('#fc-version').inner_text())
        boite.locator('#fc-pied').fill('Pied du client fictif')
        self.captures('o10-fiche-client')
        boite.locator('#m-ok').click()
        self.toast('Fiche client enregistrée')
        self.page.locator(f'tr[data-rc="{self.ident}"] .badge', has_text='logo v2').wait_for()
        self.page.locator('.boite [data-fermer]').last.click()
        # Recette : le cahier de cet ouvrage prend la fiche du client (aucun nouveau chargement)
        self.ouvrir('#/recette')
        zone = self.page.locator('#rc-essais')
        zone.locator('[data-essai="SAT"]').wait_for()
        zone.locator('#rc-personnaliser').click()
        self.assertIn('fiche de son client', self.page.locator('#pc-source').inner_text())
        self.page.locator('.boite [data-fermer]').last.click()
        with self.page.expect_download() as telechargement:
            zone.locator('[data-cahier-recette="FAT"][data-format="docx"]').click()
        chemin = dossier / telechargement.value.suggested_filename
        telechargement.value.save_as(chemin)
        with zipfile.ZipFile(chemin) as z:
            self.assertIn('word/media/logo.png', z.namelist())
            self.assertIn('Pied du client fictif', z.read('word/footer1.xml').decode('utf-8'))
            self.assertIn('Syndicat fictif', z.read('word/document.xml').decode('utf-8'))

    def test_regroupement_et_materiel_du_site(self):
        self.ouvrir('#/recette')
        zone = self.page.locator('#rc-essais')
        zone.locator('#rc-regroupement').wait_for()
        zone.locator('#rc-regroupement').select_option('carte')
        self.toast('par carte puis par voie')
        self.assertEqual(self.api('/api/essais')['recette']['regroupement_fat'], 'carte')
        zone.locator('#rc-materiel-site').click()
        boite = self.page.locator('.boite')
        boite.locator('[data-k="designation"]').first.fill('Armoire de commande')
        boite.locator('[data-k="repere"]').first.fill('AR01')
        boite.locator('#ms-ajouter').click()
        boite.locator('[data-i="1"][data-k="designation"]').fill('Poste de télégestion')
        boite.locator('[data-i="1"][data-k="quantite"]').fill('2')
        self.captures('o10-materiel-site')
        boite.locator('#m-ok').click()
        self.toast('2 ligne(s)')
        zone.locator('#rc-materiel-site', has_text='Modifier').wait_for()
        # modification en place puis vidage confirmé
        zone.locator('#rc-materiel-site').click()
        boite.locator('[data-i="0"][data-k="observation"]').fill('IP55')
        boite.locator('#m-ok').click()
        self.toast('Matériel propre au site enregistré')
        self.assertEqual(self.api('/api/essais')['recette']['materiel_site'][0]['observation'], 'IP55')
        self.captures('o10-recette')
        zone.locator('#rc-materiel-site').click()
        boite.locator('#ms-vider').click()
        boite.locator('#ms-vider-oui').click()
        self.toast('vidé')
        self.assertEqual(self.api('/api/essais')['recette']['materiel_site'], [])
        zone.locator('#rc-materiel-site', has_text='Saisir').wait_for()
