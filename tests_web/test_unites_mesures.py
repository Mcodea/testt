"""Unité d'une mesure choisie par équipement (décision du 06/12/2026) : liste proposée par le référentiel, saisie libre
acceptée, aucune valeur convertie. Détecteur de gaz : aucune unité par défaut, elle se choisit dans la fiche."""
from support import ServeurNavigateur


class TestUnitesMesures(ServeurNavigateur):
    numero = 0

    def setUp(self):
        type(self).numero += 1
        self.api('/api/nouveau', {'mode': 'Neuf'})
        if not any(x['code'] == 'XTST' for x in self.api('/api/listes-ouvrage')['lieux']):
            self.api('/api/listes-ouvrage/action', {'action': 'ajouter', 'groupe': 'lieux', 'code': 'XTST', 'libelle': 'Lieu fictif'})
        self.api('/api/fiche-ouvrage', {'action': 'creer', 'identification': {
            'lieu': 'XTST', 'code_ouvrage': 'RV', 'numero_ouvrage': f'{70 + self.numero:02d}',
            'libelle': 'Essai unités', 'automate': 'Sch - M340', 'revision': 'A'}})
        self.ident = self.api('/api/equipement/ajouter', {'type': 'DG', 'numero': '01', 'se': '00'})['ident']
        self.api('/api/equipement/configurer', {'action': 'option', 'ident_eq': self.ident,
                                                'option': 'Mesure de concentration', 'active': True})
        self.context = self.browser.new_context(viewport={'width': 1366, 'height': 768})
        self.addCleanup(self.context.close)
        self.page = self.context.new_page()
        self.erreurs = []
        self.page.on('pageerror', lambda e: self.erreurs.append(str(e)))

    def tearDown(self):
        self.assertEqual(self.erreurs, [])

    def fiche(self):
        return self.api(f'/api/equipement?ident={self.ident}')

    def test_unite_a_choisir_puis_choisie_dans_la_fiche(self):
        mesure = next(u for u in self.fiche()['unites_mesures'] if u['cle'] == 'TM_VAL')
        self.assertEqual((mesure['unite'], mesure['possibles']), ('', ['ppm', '% LIE', '% vol']))
        self.page.goto(self.url + '#/inventaire', wait_until='networkidle')
        self.page.locator('#vue [data-v]', has_text='DG01').first.click()
        champ = self.page.locator('#unites-mesures input.e-unite[data-cle="TM_VAL"]')
        champ.wait_for(state='attached')
        self.page.evaluate("document.querySelector('#configuration-es').hidden = false")
        self.assertIn('à choisir', self.page.locator('#unites-mesures').inner_text())
        options = self.page.locator('#dl-unite-TM_VAL option').evaluate_all('o => o.map(x => x.value)')
        self.assertEqual(options, ['ppm', '% LIE', '% vol'])
        champ.fill('% LIE')
        champ.dispatch_event('change')
        self.page.wait_for_function("document.querySelector('#unites-mesures input.e-unite[data-cle=\"TM_VAL\"]')"
                                    " && document.querySelector('#unites-mesures').textContent.includes('choisie')")
        self.assertEqual(next(u for u in self.fiche()['unites_mesures'] if u['cle'] == 'TM_VAL')['unite'], '% LIE')
        # Saisie libre acceptée (unité hors liste), jamais convertie
        r = self.api('/api/equipement/configurer', {'action': 'unite', 'ident_eq': self.ident, 'cle': 'TM_VAL', 'unite': 'mg/m³'})
        self.assertTrue(r['hors_liste'])
        self.assertEqual(r['unite'], 'mg/m³')
