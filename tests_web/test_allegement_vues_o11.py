"""Lot O11 (10/12/2026) : première vague d'allègement des vues (docs/AUDIT_VUES.md, lots V1, V2, V3, V4, V7).

Navigateur réel, ouvrage fictif. Vérifie que la synthèse remplace la liste (points à traiter groupés par règle), que le
dépliage fonctionne, qu'il n'y a qu'un bouton plein par écran, que le motif d'un blocage est affiché, que les colonnes
entièrement vides et les compteurs nuls sont masqués sans rien rendre inaccessible, et qu'un message technique brut
n'est jamais montré tel quel. Présentation seulement : le fichier de l'ouvrage n'est jamais modifié par ces essais."""
import os
from pathlib import Path

from support import ServeurNavigateur

PRIMAIRES = r"""() => [...document.querySelectorAll('#vue button, #o-ruban button')].filter(b => {
  const r = b.getBoundingClientRect(), s = getComputedStyle(b);
  return r.width > 0 && r.height > 0 && s.display !== 'none' && s.visibility !== 'hidden'
    && b.matches('.prim, .v31-primary, .v31-primary-action') && !b.disabled; }).map(b => b.textContent.trim())"""


class TestAllegementVuesO11(ServeurNavigateur):
    def setUp(self):
        type(self).numero += 1
        self.api('/api/nouveau', {'mode': 'Neuf'})
        if not any(x['code'] == 'XTST' for x in self.api('/api/listes-ouvrage')['lieux']):
            self.api('/api/listes-ouvrage/action', {'action': 'ajouter', 'groupe': 'lieux', 'code': 'XTST',
                                                   'libelle': 'Lieu fictif'})
        self.api('/api/fiche-ouvrage', {'action': 'creer', 'identification': {
            'lieu': 'XTST', 'code_ouvrage': 'RV', 'numero_ouvrage': f'{60 + self.numero:02d}',
            'libelle': 'Allègement O11 fictif', 'automate': 'Sch - M340', 'revision': 'A'}})
        self.idents = []
        for t, n in (('HV', '01'), ('PM', '01'), ('PM', '02')):
            i = self.api('/api/equipement/ajouter', {'type': t, 'numero': n, 'se': '00'})['ident']
            self.api('/api/equipement/proposition', {'ident_eq': i, 'decision': 'retenir'})
            self.idents.append(i)
        self.api('/api/equipement/valider', {'idents': self.idents, 'valide': True})
        self.projet = Path(self.api('/api/ouvrage')['chemin'])
        self.context = self.browser.new_context(viewport={'width': 1440, 'height': 900})
        self.addCleanup(self.context.close)
        self.page = self.context.new_page()
        self.erreurs = []
        self.page.on('pageerror', lambda e: self.erreurs.append(str(e)))

    def tearDown(self):
        self.assertEqual(self.erreurs, [])

    def ouvrir(self, route):
        self.page.goto('about:blank')
        self.page.goto(self.url + route, wait_until='networkidle')
        self.page.locator('#o-explorateur .o-panneau-tete').wait_for()

    def capture(self, nom):
        dossier = Path(os.environ.get('OGIAS_CAPTURE_DIR', 'artifacts/ci/captures'))
        dossier.mkdir(parents=True, exist_ok=True)
        for theme in ('light', 'dark'):
            self.page.evaluate("t => { document.documentElement.dataset.theme = t; }", theme)
            self.page.wait_for_timeout(300)
            self.page.screenshot(path=str(dossier / f'o11-{nom}-{theme}-1440.png'))
        self.page.evaluate("() => { document.documentElement.dataset.theme = 'light'; }")

    def primaires(self):
        return self.page.evaluate(PRIMAIRES)

    def test_tableau_de_bord_points_groupes_par_regle_et_bandeau(self):
        recette = self.api('/api/recette')
        constats = recette['erreurs'] + recette['alertes']
        groupes = [g for g in recette['par_regle'] if g['niveau'] in ('Erreur', 'Alerte')]
        self.assertGreater(constats, len(groupes), 'Jeu d\'essai : plusieurs constats d\'une même règle')
        avant = self.projet.read_bytes()
        self.ouvrir('#/dashboard')
        self.page.locator('.v31-dashboard').wait_for()
        # La synthèse remplace la liste : une ligne par règle (et non par constat), au plus 3 visibles
        self.assertEqual(self.page.locator('.v31-issue').count(), 0)
        self.assertEqual(self.page.locator('.v31-groupe').count(), len(groupes))
        visibles = self.page.locator('.v31-dash-recette > .v31-groupes > .v31-groupe')
        self.assertEqual(visibles.count(), min(3, len(groupes)))
        premier = groupes[0]
        ligne = self.page.locator(f'.v31-groupe[data-regle="{premier["regle"]}"]').first
        self.assertIn(f'{premier["nombre"]} constat', ligne.inner_text())
        # Plus de pourcentage rassurant : le nombre de règles en défaut, sur combien
        self.assertEqual(self.page.locator('.v31-ring').count(), 0)
        texte = self.page.locator('.v31-regles').inner_text()
        self.assertIn('en défaut', texte)
        self.assertIn(f'sur {recette["controles_total"]}', texte)
        self.assertEqual(self.page.locator('.v31-dash-recent').count(), 0, 'Ouvrages récents retirés du tableau de bord')
        # Bandeau de synthèse : une étape, une action, un seul bouton plein ; « Détails » déplie le reste
        bandeau = self.page.locator('.v31-dashboard .bandeau-synthese')
        self.assertEqual(bandeau.count(), 1)
        self.assertEqual(self.primaires(), [bandeau.locator('button.prim').inner_text().strip()])
        details = self.page.locator('.v31-dashboard .bs-details')
        if details.count():
            self.assertTrue(details.is_hidden())
            bandeau.locator('[data-bs-details]').click()
            self.assertTrue(details.is_visible())
            self.assertEqual(bandeau.locator('[data-bs-details]').get_attribute('aria-expanded'), 'true')
        self.capture('tableau-de-bord')
        # « Détail » d'une règle : la Recette s'ouvre sur les constats de cette règle
        ligne.locator('[data-dash-regle]').click()
        self.page.wait_for_function("() => location.hash === '#/recette'")
        self.page.locator('table[data-o-cle="recette-controles"]').wait_for(state='attached')
        regles = set(self.page.locator('table[data-o-cle="recette-controles"] td.rc-regle').all_text_contents())
        self.assertEqual({r.strip() for r in regles}, {premier['regle']})
        self.assertEqual(self.projet.read_bytes(), avant)

    def test_tableau_de_bord_plus_de_trois_regles_se_deplie(self):
        constats = [{'niveau': 'Erreur' if k % 2 else 'Alerte', 'regle': f'R-ZZ-{k:02d}', 'etape': 'Variables',
                     'message': f'Constat fictif {k}', 'regle_detail': {'titre': f'Règle fictive {k}'}} for k in range(1, 6)]
        self.page.route('**/api/recette', lambda r: r.fulfill(status=200, json={
            'erreurs': 3, 'alertes': 2, 'controles': constats, 'controles_total': 10, 'controles_conformes': 5}))
        self.ouvrir('#/dashboard')
        self.page.locator('.v31-groupes-plus').wait_for(state='attached')
        self.assertEqual(self.page.locator('.v31-dash-recette > .v31-groupes > .v31-groupe').count(), 3)
        plus = self.page.locator('.v31-groupes-plus')
        self.assertIn('2 autre', plus.locator('summary').inner_text())
        self.assertTrue(plus.locator('.v31-groupe').first.is_hidden())
        plus.locator('summary').click()
        self.assertTrue(plus.locator('.v31-groupe').first.is_visible())
        # Erreurs d'abord (gravité), puis alertes
        niveaux = self.page.locator('.v31-groupe .v31-pill').all_inner_texts()
        self.assertEqual(niveaux, sorted(niveaux, key=lambda n: n != 'Erreur'))
        self.assertIn('5 règles en défaut', self.page.locator('.v31-regles').inner_text())

    def test_etape_suivante_desactivee_avec_motif_affiche(self):
        self.api('/api/equipement/valider', {'idents': [self.idents[0]], 'valide': False})
        avant = self.projet.read_bytes()
        self.ouvrir('#/inventaire')
        pied = self.page.locator('.pied-etape')
        pied.wait_for()
        suivant = pied.locator('button[data-nav="#/es"]')
        self.assertTrue(suivant.is_disabled())
        motif = pied.locator('#pied-motif')
        self.assertTrue(motif.is_visible())
        self.assertIn('Étape suivante bloquée', motif.inner_text())
        self.assertIn('à valider avant la liste des E/S', motif.inner_text())
        self.assertEqual(suivant.get_attribute('aria-describedby'), 'pied-motif')
        self.assertEqual(pied.locator('button.prim').count(), 0, 'Étape bloquée : le pied ne porte pas le bouton plein')
        self.assertEqual(self.projet.read_bytes(), avant)

    def test_recette_un_seul_primaire_controles_en_haut_livrer_bloque(self):
        recette = self.api('/api/recette')
        self.assertGreater(recette['erreurs'], 0)
        self.ouvrir('#/recette')
        self.page.locator('#rc-indices #ri-livrer').wait_for()
        self.page.locator('#rc-essais [data-essai]').first.wait_for()
        self.assertEqual(self.primaires(), ['Corriger : ouvrir Variables'] if recette['par_regle'][0]['etape'] == 'Variables'
                         else self.primaires()[:1])
        self.assertEqual(len(self.primaires()), 1)
        self.assertEqual(self.page.locator('#vue [data-export].prim, #vue [data-cahier-recette].prim').count(), 0)
        # Contrôles consolidés avant les livrables
        ordre = self.page.evaluate("""() => { const c = document.querySelector('.rc-controles'), l = document.querySelector('.rc-groupes');
            return !!(c.compareDocumentPosition(l) & Node.DOCUMENT_POSITION_FOLLOWING); }""")
        self.assertTrue(ordre)
        # Livrer : désactivé, motif affiché ; la diffusion provisoire reste accessible en un clic
        self.assertTrue(self.page.locator('#ri-livrer').is_disabled())
        self.assertIn(f'{recette["erreurs"]} erreur(s)', self.page.locator('#ri-motif-bloque').inner_text())
        self.assertTrue(self.page.locator('#ri-livrer-malgre').is_visible())
        # Livrables non applicables repliés, puis affichés
        vijeo = self.page.locator('.rc-carte', has_text='IHM Vijeo')
        self.assertTrue(vijeo.is_hidden())
        self.page.locator('#rc-voir-na').click()
        self.assertTrue(vijeo.is_visible())
        self.assertEqual(self.page.locator('#rc-voir-na').get_attribute('aria-expanded'), 'true')
        self.capture('recette')

    def test_fiche_ouvrage_outils_replies_avec_resume(self):
        self.ouvrir('#/inventaire')
        bloc = self.page.locator('#bloc-outils')
        bloc.locator('.outils-grille').wait_for(state='attached')
        self.assertFalse(bloc.evaluate('e => e.open'))
        resume = bloc.locator('summary .fiche-resume').inner_text()
        self.assertIn('Sch - M340', resume)
        self.assertIn('règle', resume)
        self.assertTrue(bloc.locator('#outil-supervision').is_hidden())
        bloc.locator('summary').click()
        self.assertTrue(bloc.locator('#outil-supervision').is_visible())
        # État mémorisé sur le poste, dès le clic (l'événement « toggle » est asynchrone : on ne s'y fie pas)
        self.assertEqual(self.page.evaluate("() => localStorage.getItem('ogias-o11-outils')"), 'ouvert')
        self.page.reload(wait_until='networkidle')
        self.page.locator('#bloc-outils .outils-grille').wait_for()
        self.assertTrue(self.page.locator('#bloc-outils').evaluate('e => e.open'))

    def test_colonnes_vides_masquees_et_reaffichables(self):
        self.ouvrir('#/dashboard')
        self.page.evaluate("""() => { document.getElementById('vue').insertAdjacentHTML('beforeend',
          `<div id="essai-o11"><table data-o-tableau data-o-cle="essai-o11"><thead><tr><th>Nom</th><th>Vide</th><th>Tiret</th><th>Saisie</th></tr></thead>
           <tbody><tr><td>A</td><td></td><td>—</td><td><input></td></tr><tr><td>B</td><td> </td><td>—</td><td><input></td></tr></tbody></table></div>`); }""")
        t = self.page.locator('#essai-o11 table')
        self.page.wait_for_function("() => document.querySelector('#essai-o11 table')?.dataset.oPret === '1'")
        self.assertEqual(t.get_attribute('data-o-colonnes-vides'), '2')
        self.assertEqual([th.is_visible() for th in t.locator('thead th').all()], [True, False, False, True])
        mention = self.page.locator('#essai-o11 .o-colonnes-vides')
        self.assertIn('2 colonnes vides masquées : Vide, Tiret', mention.inner_text())
        mention.locator('button').click()
        self.assertTrue(t.locator('thead th').nth(1).is_visible())
        self.assertEqual(mention.locator('button').inner_text(), 'Masquer')

    def test_compteurs_nuls_masques_adressage(self):
        self.ouvrir('#/adressage')
        cartes = self.page.locator('.niveaux-adr .carte-niv')
        cartes.first.wait_for()
        texte = ' '.join(cartes.all_inner_texts())
        self.assertIn('validée(s)', texte)                     # compteur de référence toujours présent (x / total)
        for nul in ('0 conflit', '0 non résolue', '0 à valider', '0 proposée'):
            self.assertNotIn(nul, texte)
        self.assertLessEqual(len(self.primaires()), 1)

    def test_message_technique_traduit_au_journal(self):
        self.ouvrir('#/dashboard')
        self.page.evaluate("() => toast(\"Cannot read properties of null (reading 'nature')\", true)")
        message = self.page.locator('#toasts .toast.err').last
        self.assertIn("Erreur inattendue de l'interface", message.inner_text())
        self.assertNotIn('Cannot read', message.inner_text())
        self.page.locator('[data-o-sortie="journal"]').click()
        entree = self.page.locator('.o-journal li').first
        self.assertIn("Erreur inattendue de l'interface", entree.inner_text())
        technique = entree.locator('.o-journal-technique')
        self.assertTrue(technique.locator('code').is_hidden())
        technique.locator('summary').click()
        self.assertIn("Cannot read properties of null", technique.locator('code').inner_text())
        # Un message métier en français reste inchangé
        self.page.evaluate("() => toast('Choisissez un autre ouvrage enregistré.', true)")
        self.assertIn('Choisissez un autre ouvrage enregistré.', self.page.locator('#toasts .toast.err').last.inner_text())
