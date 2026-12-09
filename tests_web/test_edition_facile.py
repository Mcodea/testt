"""Lot O8 (09/12/2026) : modifier FACILEMENT un standard et le référentiel dans OGIAS (docs/AUDIT_OUVERTURE.md § 13).

Navigateur réel : édition en place (cellules), ajout de ligne en un clic, suppression avec confirmation, « Annuler la
dernière modification », recherche, enregistrement en un geste ; boutons « Exporter pour modifier (Excel) » et
« Importer le fichier modifié » visibles sur les deux écrans. Captures en thèmes clair et sombre."""
import os
from pathlib import Path

from support import ServeurNavigateur


class TestEditionFacile(ServeurNavigateur):
    def setUp(self):
        cycle = self.api('/api/referentiel/cycle')
        if cycle['brouillon']:
            self.api('/api/referentiel/cycle/action', {'action': 'abandonner'})
        self.context = self.browser.new_context(viewport={'width': 1440, 'height': 900})
        self.addCleanup(self.context.close)
        self.page = self.context.new_page()
        self.erreurs = []
        self.page.on('pageerror', lambda e: self.erreurs.append(str(e)))

    def tearDown(self):
        self.assertEqual(self.erreurs, [])

    def captures(self, nom):
        dossier = Path(os.environ.get('OGIAS_CAPTURE_DIR', 'artifacts/ci/captures'))
        dossier.mkdir(parents=True, exist_ok=True)
        for theme in ('light', 'dark'):                    # bouton du thème de l'interface (même geste qu'un opérateur)
            if self.page.locator('html').get_attribute('data-theme') != theme:
                self.page.locator('#v31-settings').click()
                self.page.wait_for_timeout(600)             # fin des transitions de couleur avant la capture
            self.page.evaluate("() => document.querySelectorAll('*').forEach(e => { if (e.scrollTop) e.scrollTop = 0; })")
            self.page.screenshot(path=str(dossier / f'{nom}-{theme}-1440.png'))
        self.page.locator('#v31-settings').click()

    def etat(self, texte):
        self.page.wait_for_function("t => document.querySelector('#se-etat')?.innerText.includes(t)", arg=texte)

    # --- Standard -----------------------------------------------------------------------------------------------------

    def test_modifier_un_standard_en_place_puis_enregistrer(self):
        self.page.goto(self.url + '#/standards', wait_until='networkidle')
        for ident in ('std-modifier', 'std-exporter', 'std-importer'):
            self.assertTrue(self.page.locator('#' + ident).is_visible())
        self.assertEqual(self.page.locator('#std-exporter').inner_text(), 'Exporter pour modifier (Excel)')
        self.assertEqual(self.page.locator('#std-importer').inner_text(), 'Importer le fichier modifié')
        avant = self.api('/api/standards')
        self.page.locator('#std-modifier').click()
        self.page.wait_for_selector('.std-editeur')
        self.etat('Aucun changement')
        self.page.wait_for_function("() => document.querySelector('#se-repere')?.innerText.includes('XTSTRV01PM01')")
        self.captures('standard-editeur-charte')
        self.assertTrue(self.page.locator('#se-enregistrer').is_disabled())
        for ident in ('se-exporter', 'se-importer'):
            self.assertTrue(self.page.locator('#' + ident).is_visible())
        # Plan d'adressage : une cellule modifiée en place, contrôlée aussitôt par le serveur
        self.page.locator('[data-se-onglet="adressage"]').click()
        cellule = self.page.locator('[data-se="adressage.plages.TS.1"]')
        valeur = int(cellule.input_value())
        cellule.fill(str(valeur + 500))
        cellule.press('Enter')
        self.etat('erreur')                                                  # recouvrement des plages : refus expliqué
        self.assertTrue(self.page.locator('#se-enregistrer').is_disabled())
        self.assertTrue(cellule.evaluate('el => el === document.activeElement'))   # la saisie garde le focus
        # « Annuler la dernière modification » rend la valeur d'avant
        self.page.locator('#se-annuler').click()
        self.etat('Aucun changement')
        self.assertEqual(self.page.locator('[data-se="adressage.plages.TS.1"]').input_value(), str(valeur))
        cellule = self.page.locator('[data-se="adressage.plages.TS.1"]')
        cellule.fill(str(valeur - 9))
        cellule.press('Enter')
        self.etat('1 changement')
        # Listes de valeurs : ajout de ligne en un clic, recherche
        self.page.locator('[data-se-onglet="listes"]').click()
        self.page.locator('#se-liste-ajouter').click()
        n = self.page.locator('.se-nouveau').count()
        self.assertEqual(n, 1)
        self.page.locator('.se-nouveau [data-se$=".code"]').fill('ZQ')
        self.page.locator('.se-nouveau [data-se$=".libelle"]').fill('Zone essai')
        self.page.locator('.se-nouveau [data-se$=".libelle"]').press('Tab')
        self.etat('2 changement')
        self.page.locator('#se-filtre').fill('Zone essai')
        self.page.wait_for_function("() => document.querySelectorAll('.se-table tbody tr').length === 1")
        self.assertEqual(self.page.locator('#se-filtre').evaluate('el => el === document.activeElement'), True)
        self.captures('standard-editeur')
        # Enregistrement en un geste : nouveau standard (le standard d'exemple n'est jamais modifié)
        self.page.locator('#se-nom').fill('Client essai O8')
        self.page.locator('#se-enregistrer').click()
        self.page.wait_for_function("() => !document.querySelector('.std-editeur') && document.body.innerText.includes('Client essai O8')")
        apres = self.api('/api/standards')
        noms = [s['nom'] for s in apres['standards']]
        self.assertIn('Client essai O8', noms)
        def resume(d):
            s = next(s for s in d['standards'] if s['ident'] == 'standard-initial')
            return s['version'], {f: b.get('ident') for f, b in s['briques'].items()}
        self.assertEqual(resume(apres), resume(avant))                    # le standard d'exemple n'a pas changé
        nouveau = next(s for s in apres['standards'] if s['nom'] == 'Client essai O8')
        self.assertEqual(nouveau['briques']['adressage']['plages']['TS'][1], valeur - 9)

    def test_quitter_sans_enregistrer_demande_confirmation(self):
        self.page.goto(self.url + '#/standards', wait_until='networkidle')
        avant = self.api('/api/standards')['standards']
        self.page.locator('#std-modifier').click()
        self.page.locator('[data-se-onglet="general"]').click()
        self.page.locator('[data-se="description"]').fill('Description changée')
        self.page.locator('#se-quitter').click()
        self.page.wait_for_selector('#m-ok')
        self.page.locator('#m-ok').click()
        self.page.wait_for_selector('#std-modifier')
        self.assertEqual([(s['ident'], s['version']) for s in self.api('/api/standards')['standards']],
                         [(s['ident'], s['version']) for s in avant])

    # --- Référentiel ----------------------------------------------------------------------------------------------------

    def test_referentiel_edition_en_place_ajout_annulation(self):
        self.page.goto(self.url + '#/referentiel', wait_until='networkidle')
        self.page.wait_for_selector('#rf-exp')
        self.assertEqual(self.page.locator('#rf-exp').inner_text(), 'Exporter pour modifier (Excel)')
        self.assertEqual(self.page.locator('#rf-imp').inner_text(), 'Importer le fichier modifié')   # aussi en révision publiée
        self.assertEqual(self.page.locator('.rf-cell').count(), 0)                                   # publiée : lecture seule
        self.page.locator('#rf-creer').click()
        self.page.wait_for_selector('#rf-voir-pub')
        self.page.locator('[data-o="fonct"]').click()
        cellule = self.page.locator('.rf-cell[data-champ="information"]').first
        ident = cellule.get_attribute('data-sig')
        ancien = cellule.input_value()
        cellule.fill('Information modifiée en place')
        cellule.press('Enter')
        selecteur = f'.rf-cell[data-sig="{ident}"][data-champ="information"]'
        self.page.wait_for_function("s => document.querySelector(s)?.closest('tr').classList.contains('modifie')", arg=selecteur)

        def signal(source='brouillon'):
            vue = self.api('/api/referentiel/vue?source=' + source)
            return next(s for t in vue['types'] for s in t['fonctionnelles'] if s['id'] == ident)
        self.assertEqual(signal()['information'], 'Information modifiée en place')
        self.assertEqual(signal('publie')['information'], ancien)                 # la révision publiée ne change pas
        # Ajout d'une ligne en un clic (Entrée), puis filtre des lignes
        self.page.locator('#rf-n-code').fill('ESSAIO8')
        self.page.locator('#rf-n-info').fill('Signal ajouté en ligne')
        self.page.locator('#rf-n-info').press('Enter')
        self.page.wait_for_function("() => document.body.innerText.includes('ESSAIO8')")
        self.page.locator('.rf-filtre-lignes').fill('ESSAIO8')
        self.assertEqual(self.page.locator('.rf-table tbody tr:not([hidden])').count(), 1)
        self.captures('referentiel-edition-en-place')
        self.page.locator('.rf-filtre-lignes').fill('')
        # Annuler : l'ajout, puis la modification
        self.page.locator('#rf-annuler').click()
        self.page.wait_for_function("() => !document.body.innerText.includes('ESSAIO8')")
        self.page.locator('#rf-annuler').click()
        self.page.wait_for_function("([s, v]) => document.querySelector(s)?.value === v", arg=[selecteur, ancien])
        self.assertEqual(signal()['information'], ancien)
        self.assertTrue(self.page.locator('#rf-annuler').is_disabled())
        # Suppression avec confirmation, rétablie par « Annuler » (sur une ligne ajoutée : aucune règle ne l'emploie)
        self.page.locator('#rf-n-code').fill('ESSAIO8')
        self.page.locator('#rf-n-ok').click()
        self.page.wait_for_function("() => document.body.innerText.includes('ESSAIO8')")
        cible = next(s['id'] for t in self.api('/api/referentiel/vue?source=brouillon')['types']
                     for s in t['fonctionnelles'] if s['code'] == 'ESSAIO8')
        self.page.locator(f'.rf-sig-sup[data-id="{cible}"]').click()
        self.page.wait_for_selector('#m-ok')
        self.page.locator('#m-ok').click()
        self.page.wait_for_function("() => !document.body.innerText.includes('ESSAIO8')")

        def present():
            return any(s['id'] == cible for t in self.api('/api/referentiel/vue?source=brouillon')['types']
                       for s in t['fonctionnelles'])
        self.assertFalse(present())
        self.page.locator('#rf-annuler').click()
        self.page.wait_for_function("() => document.body.innerText.includes('ESSAIO8')")
        self.assertTrue(present())
