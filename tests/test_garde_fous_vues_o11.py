"""Lot O11 (10/12/2026) : allègement des vues, garde-fous statiques (le comportement est vérifié au navigateur réel
par tests_web/test_allegement_vues_o11.py).

- le bloc CSS du lot n'écrit aucune couleur en dur ni « !important » (jetons --o-* seulement) ;
- le bandeau de synthèse et la traduction des messages techniques existent et sont utilisés ;
- le bouton de livraison bloqué porte son motif (aria-describedby) et la diffusion provisoire reste accessible ;
- le tableau de bord groupe les points à traiter par règle et n'affiche plus d'anneau de pourcentage.
"""
from __future__ import annotations

from pathlib import Path
import re
import unittest

STATIC = Path(__file__).resolve().parents[1] / "sorep_web" / "static"
OGIAS = (STATIC / "ogias.css").read_text(encoding="utf-8")
APP = (STATIC / "app.js").read_text(encoding="utf-8")
DASH = (STATIC / "v031-variables.js").read_text(encoding="utf-8")
COMPOSANTS = (STATIC / "ogias-composants.js").read_text(encoding="utf-8")


class TestAllegementVuesO11(unittest.TestCase):
    def bloc_css(self) -> str:
        debut = OGIAS.index("Lot O11 (10/12/2026)")
        return re.sub(r"/\*.*?\*/", "", OGIAS[debut:].split("*/", 1)[1], flags=re.S)

    def test_bloc_css_jetons_seulement(self):
        bloc = self.bloc_css()
        self.assertGreater(len(bloc), 1000)
        self.assertIsNone(re.search(r"#[0-9a-fA-F]{3,8}\b|rgba?\(|hsla?\(", bloc))
        self.assertNotIn("!important", bloc)
        for regle in re.findall(r"([^{}]+)\{", bloc):
            for selecteur in re.split(r",(?![^()]*\))", regle):     # virgules hors parenthèses (:is(…))
                s = selecteur.strip()
                if s and not s.startswith("@") and not s[0].isdigit() and s not in ("from", "to"):
                    self.assertTrue(s.startswith("html[data-theme]"), s)

    def test_bandeau_de_synthese_et_messages_clairs(self):
        self.assertIn("function bandeauSynthese(", APP)
        self.assertIn("function messageClair(", APP)
        self.assertIn("bandeauSynthese(", DASH)
        self.assertGreaterEqual(APP.count("bandeau-synthese"), 3)   # composant + équipement + matériel
        self.assertIn("Coque.journal(m.clair", APP)

    def test_blocages_avec_motif(self):
        self.assertIn('aria-describedby="pied-motif"', APP)
        self.assertIn("Étape suivante bloquée", APP)
        self.assertIn('aria-describedby="ri-motif-bloque"', APP)
        self.assertIn('id="ri-livrer-malgre"', APP)

    def test_tableau_de_bord_groupe_par_regle(self):
        self.assertIn("par_regle", DASH)
        self.assertIn("v31-groupes-plus", DASH)
        self.assertNotIn("v31-ring", DASH)
        self.assertNotIn("v31-issue", DASH)

    def test_colonnes_vides_reaffichables(self):
        self.assertIn("function masquerColonnesVides(", COMPOSANTS)
        self.assertIn('data-o-colonnes', COMPOSANTS)
        self.assertIn("colonnesVides", COMPOSANTS)


if __name__ == "__main__":
    unittest.main()
