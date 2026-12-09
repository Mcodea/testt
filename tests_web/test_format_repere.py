"""Lot O3 (08/12/2026) : « Nouveau standard… » › « Composer le format du repère… », puis choix du standard pour un
nouvel ouvrage : la fiche demande les segments du format et affiche le repère.

Lot O7 (09/12/2026) : le parcours en quatre étapes est remplacé par un composeur sur UN SEUL écran (grand aperçu en
temps réel calculé par le serveur, modèles prêts à l'emploi, pastilles réordonnables, réglages avancés repliés).
Le premier essai garde le même format et le même résultat attendus qu'au lot O3 ; seuls les gestes changent."""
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

    def pastille(self, partie, i):
        return self.page.locator(f'.fr-pastille[data-partie="{partie}"][data-i="{i}"]')

    def test_composer_le_format_puis_creer_un_ouvrage(self):
        # Lot O7 : même format qu'au lot O3 (site, unité, type, numéro ; famille, code, numéro), composé sur UN SEUL
        # écran (pastilles, liste « Ajouter un segment », réglages avancés) au lieu du parcours en quatre étapes.
        self.page.goto(self.url + '#/standards', wait_until='networkidle')
        self.page.locator('#std-nouveau').click()
        self.page.locator('#std-nom').fill('Client format fictif')
        self.page.locator('#std-composer').click()
        self.apercu('XTSTRV01PM01')                            # modèle d'exemple au départ
        self.pastille('ouvrage', 0).locator('[data-retirer]').click()             # lieu retiré
        for segment in ('site', 'unite'):
            self.page.locator('[data-ajouter="ouvrage"]').select_option(segment)
        self.pastille('equipement', 0).locator('[data-retirer]').click()          # code et numéro d'équipement retiré
        for segment in ('famille_equipement', 'code_equipement', 'numero_equipement'):
            self.page.locator('[data-ajouter="equipement"]').select_option(segment)
        self.apercu('au moins une famille')                    # refus expliqué en français, en direct
        self.assertTrue(self.page.locator('#fr-avance').evaluate('d => d.open'))   # table des familles à remplir : ouverte
        # Ordre : site, unité avant le type (rang du catalogue), puis librement déplaçables
        rangs = self.page.locator('.fr-pastille[data-partie="ouvrage"] .fr-p-tete b').all_inner_texts()
        self.assertEqual(rangs, ['Site / installation', 'Unité de process', "Type d'ouvrage", "Numéro d'ouvrage"])
        # Réglages avancés : unité en saisie libre de chiffres ; séparateur « _ »
        self.page.locator('.fr-av-ligne[data-partie="ouvrage"][data-i="1"] [data-champ="source"]').select_option('saisie')
        self.page.locator('.fr-av-ligne[data-partie="ouvrage"][data-i="1"] [data-champ="caracteres"]').select_option('chiffres')
        self.page.locator('input[name="fr-sep"][value="_"]').check()
        # Listes de valeurs (site importé dans la liste commune, table des familles figée dans le format)
        self.page.locator('#fr-import-site').fill('USF;Usine fictive')
        self.page.locator('[data-importer="segment:site"]').click()
        self.page.wait_for_function("() => [...document.querySelectorAll('.fr-liste')].some(x => x.innerText.includes('USF'))")
        self.page.locator('#fr-familles').fill('P;Pompes;PM SU\nV;Vannes;HV MV')
        self.page.locator('#fr-familles').dispatch_event('input')
        self.apercu('USI_12_RV_01_P_PM_01')
        # Nom, bilan des contrôles, enregistrement en un clic ; retour au standard avec le format retenu
        self.page.locator('#brique-nom').fill('Format fictif')
        self.page.wait_for_function("() => document.querySelector('#fr-bilan')?.textContent.includes('Repère identifiable')")
        self.page.locator('#fr-enregistrer').click()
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

    # --- Lot O7 : composeur sur un seul écran ------------------------------------------------------------------------
    def ouvrir_composeur(self):
        self.page.goto(self.url + '#/standards', wait_until='networkidle')
        self.page.locator('[data-nouvelle-brique="charte"]').click()
        self.apercu('XTSTRV01PM01')

    def grand_apercu(self):
        return self.page.locator('#charte-apercu .fr-seg b').all_inner_texts()

    def attendre_segments(self, valeurs):
        self.page.wait_for_function("v => JSON.stringify([...document.querySelectorAll('#charte-apercu .fr-seg b')]"
                                    ".map(x => x.innerText)) === JSON.stringify(v)", arg=valeurs)

    def test_apercu_en_temps_reel_a_chaque_clic(self):
        """Chaque clic (modèle, longueur, ordre, séparateur, retrait) met à jour le grand aperçu, sans bouton."""
        self.ouvrir_composeur()
        self.assertEqual(self.grand_apercu(), ['XTST', 'RV', '01', 'PM01'])
        self.assertEqual(self.page.locator('#charte-apercu .fr-seg small').all_inner_texts(),
                         ['Lieu', 'Type', 'N° ouvrage', 'Équipement'])           # légende sous chaque segment
        self.page.locator('[data-modele="site"]').click()
        self.attendre_segments(['USI', 'RV', '01', 'PM01'])
        self.apercu('USI_RV_01_PM01')
        self.assertEqual(self.page.locator('[data-modele="site"]').get_attribute('aria-pressed'), 'true')
        self.pastille('ouvrage', 0).locator('[data-long="1"]').click()            # site sur 4 caractères
        self.attendre_segments(['USIU', 'RV', '01', 'PM01'])
        self.assertEqual(self.page.locator('[data-modele="site"]').get_attribute('aria-pressed'), 'false')
        self.pastille('ouvrage', 0).locator('[data-bouger="1"]').click()          # site après le type
        self.attendre_segments(['RV', 'USIU', '01', 'PM01'])
        self.page.locator('input[name="fr-sep"][value=""]').check()
        self.apercu('RVUSIU01PM01')
        self.apercu('TS_RVUSIU01PM01_DEF')                     # nom de variable obtenu (nommage d'exemple)
        self.pastille('ouvrage', 1).drag_to(self.pastille('ouvrage', 0))          # glisser-déposer
        self.attendre_segments(['USIU', 'RV', '01', 'PM01'])
        self.page.locator('.fr-pastille[data-partie="ouvrage"][data-i="0"] [data-retirer]').click()
        self.attendre_segments(['RV', '01', 'PM01'])

    def test_modeles_et_completion_automatique(self):
        """Les modèles s'appliquent d'un clic ; un format incomplet n'est pas bloquant : le serveur propose de le
        compléter, un clic suffit, puis l'enregistrement se fait en un clic."""
        self.ouvrir_composeur()
        meta = self.api('/api/standards')['charte_meta']
        for m in meta['modeles']:
            self.page.locator(f'[data-modele="{m["ident"]}"]').click()
            self.apercu(m['exemple']['equipement'])
            self.page.wait_for_function("i => document.querySelector(`[data-modele='${i}']`).getAttribute('aria-pressed') === 'true'", arg=m['ident'])
        self.page.locator('[data-modele="simple"]').click()
        self.apercu('RV01PM01')
        self.pastille('equipement', 0).locator('[data-retirer]').click()
        self.page.locator('#fr-completer').wait_for()
        self.assertIn('Format à compléter', self.page.locator('#fr-etat').inner_text())
        self.assertNotIn('std-erreur', self.page.locator('#charte-apercu').inner_html())     # plus de refus rouge
        self.assertIn('ajouter le code et le numéro', self.page.locator('#fr-completer').inner_text())
        self.page.locator('#fr-completer').click()
        self.apercu('Format complet')
        self.attendre_segments(['RV', '01', 'PM01'])
        self.page.locator('#fr-enregistrer').click()                              # nom manquant : message, rien d'écrit
        self.page.wait_for_function("() => document.querySelector('#fr-message')?.innerText.includes('Nom')")
        self.page.locator('#brique-nom').fill('Format simple fictif')
        self.page.locator('#fr-enregistrer').click()
        self.page.wait_for_function("() => document.querySelector('#modale').hidden")
        brique = next(b for b in self.api('/api/standards')['bibliotheque']['charte'] if b['nom'] == 'Format simple fictif')
        self.assertEqual(brique['exemple']['equipement'], 'RV01PM01')

