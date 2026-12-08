"""Supervision choisie par ouvrage, sans dépendance à un constructeur (PcVue, InTouch, TOPKAPI)."""
from genvar import outils
from genvar.cibles import supervision_connue
from genvar.modele import Ouvrage


def _o(sup):
    o = Ouvrage()
    o.supervision = sup
    return o


def test_pcvue_reconnue_sans_libelle_impose():
    assert supervision_connue("PcVue")["nom_max"] == 255
    assert supervision_connue(" pc-vue ")["nom_max"] == 255
    assert outils.libelle_max(_o("PcVue")) is None
    assert outils.nom_max_supervision(_o("PcVue")) == 255


def test_intouch_reconnue():
    assert supervision_connue("Wonderware InTouch")["nom_max"] == 128
    assert supervision_connue("InTouch 2023")["libelle_max"] == 160


def test_topkapi_inchangee():
    assert outils.libelle_max(_o("TOPKAPI")) == 40
    assert outils.nom_max_supervision(_o("TOPKAPI")) is None


def test_inconnue_aucune_contrainte():
    assert supervision_connue("Autre SCADA") is None
    assert outils.libelle_max(_o("Autre SCADA")) is None
    assert outils.nom_max_supervision(_o("")) is None


def test_resume_cite_pcvue():
    assert any("PcVue" in c and "255" in c for c in outils.resume(_o("PcVue"))["contraintes"])
