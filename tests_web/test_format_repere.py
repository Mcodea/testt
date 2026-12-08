"""Lot O3 (08/12/2026) : « Nouveau standard… » › « Composer le format du repère… », parcours guidé en quatre étapes
(segments du catalogue, ordre et longueurs, listes de valeurs, aperçu contrôlé par le serveur puis enregistrement),
puis choix du standard pour un nouvel ouvrage : la fiche demande les segments du format et affiche le repère."""
from support import ServeurNavigateur


class TestFormatRepere(ServeurNavigateur):
    def setUp(self):
        self.context = self.browser.new_context(viewport={'width': 1440, 'height': 900})
        self.addCleanup(self.context.close)
        self.page = self.context.new_page()
        self.erreurs = []
        self.page.on('pageerror', lambda e: self.erreurs.append(str(e)))

    def tearDown(self):
        self.assertEqual(self.erreurs, [])

    def apercu(self, texte):
        self.page.wait_for_function("t => document.querySelector('#charte-apercu')?.innerText.includes(t)", arg=texte)

    def test_composer_le_format_puis_creer_un_ouvrage(self):
        self.page.goto(self.url + '#/standards', wait_until='networkidle')
        self.page.locator('#std-nouveau').click()
        self.page.locator('#std-nom').fill('Client format fictif')
        self.page.locator('#std-composer').click()
        # Étape 1 : segments choisis dans le catalogue complet (partant de la charte d'exemple)
        self.apercu('XTSTRV01PM01')
        for segment in ('lieu', 'site', 'unite', 'equipement', 'famille_equipement', 'code_equipement', 'numero_equipement'):
            self.page.locator(f'[data-segment="{segment}"]').click()
        self.apercu('au moins une famille')                    # refus expliqué en français, en direct
        self.page.locator('#fr-suivant').click()
        # Étape 2 : ordre (site, unité avant le type), longueurs, séparateur
        rangs = self.page.locator('.std-seg[data-partie="ouvrage"] b').all_inner_texts()
        self.assertEqual(rangs, ['Site / installation', 'Unité de process', "Type d'ouvrage", "Numéro d'ouvrage"])
        self.page.locator('.std-seg[data-partie="ouvrage"][data-i="1"] [data-champ="source"]').select_option('saisie')
        self.page.locator('.std-seg[data-partie="ouvrage"][data-i="1"] [data-champ="caracteres"]').select_option('chiffres')
        self.page.locator('#charte-separateur').select_option('_')
        self.page.locator('#fr-suivant').click()
        # Étape 3 : listes de valeurs (site importé dans la liste commune, table des familles figée dans le format)
        self.page.locator('#fr-import-site').fill('USF;Usine fictive')
        self.page.locator('[data-importer="segment:site"]').click()
        self.page.wait_for_function("() => document.querySelector('.fr-liste')?.innerText.includes('USF')")
        self.page.locator('#fr-familles').fill('P;Pompes;PM SU\nV;Vannes;HV MV')
        self.page.locator('#fr-familles').dispatch_event('input')
        self.apercu('USI_12_RV_01_P_PM_01')
        self.page.locator('#fr-suivant').click()
        # Étape 4 : nom, bilan des contrôles, enregistrement ; retour au standard avec le format retenu
        self.page.locator('#brique-nom').fill('Format fictif')
        self.page.wait_for_function("() => document.querySelector('#fr-bilan')?.innerText.includes('Repère identifiable')")
        self.page.locator('#fr-suivant').click()
        self.page.wait_for_function("() => document.querySelector('#modale h2')?.innerText.includes('Nouveau standard')")
        brique = next(b for b in self.api('/api/standards')['bibliotheque']['charte'] if b['nom'] == 'Format fictif')
        self.assertEqual(self.page.locator('#std-charte').input_value(), brique['ident'])
        self.assertEqual(self.page.locator('#std-nom').input_value(), 'Client format fictif')
        self.page.locator('#std-ok').click()
        self.page.wait_for_function("() => document.querySelector('.std-detail h2')?.innerText.includes('Client format fictif')")
        standard = next(s for s in self.api('/api/standards')['standards'] if s['nom'] == 'Client format fictif')
        self.assertEqual([x['type'] for x in standard['motifs']['segments']], ['site', 'unite'])
        # Choix du standard pour un nouvel ouvrage : la fiche demande site et unité, le repère suit le format
        self.api('/api/nouveau', {'mode': 'Neuf'})
        self.page.goto(self.url + '#/inventaire', wait_until='networkidle')
        self.page.wait_for_function("() => document.querySelectorAll('#standard-choix option').length > 1")
        self.page.locator('#standard-choix').select_option(standard['ident'])
        self.page.locator('#seg-site').wait_for()
        self.page.locator('#lieu').select_option('EXPL')
        self.page.locator('#type_ouvrage').select_option('RV')
        self.page.locator('#seg-site').select_option('USF')
        self.page.locator('#seg-unite').fill('20')
        self.page.locator('#seg-unite').dispatch_event('input')
        self.page.wait_for_function("() => /^USF_20_RV_[0-9]{2}$/.test(document.querySelector('#code-ouvrage-affiche')?.textContent)")
