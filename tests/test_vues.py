"""Tests des vues : seuls les calques listes sont visibles, la vue base ne change rien.

Lancer : <python du venv> -m pytest
"""
import re

import pytest

from plan_logement.rendu.plan_svg import appliquer_vue
from plan_logement.rendu.svg import layer

SVG = ('<g\n     inkscape:groupmode="layer"\n     inkscape:label="reference (image d\'origine)"\n     id="reference"\n     sodipodi:insensitive="true"\n     style="display:inline">\n</g>\n'
       + layer("murs", "murs", "")
       + layer("cotes-cloisons", "cotes_cloisons", "", masque=True)
       + layer("mobilier", "mobilier", ""))


def masques(svg: str) -> set[str]:
    return set(re.findall(r'id="([^"]+)" style="display:none"', svg))


def test_vue_masque_les_calques_hors_liste_et_affiche_ceux_de_la_liste():
    res = appliquer_vue(SVG, ["murs", "cotes-cloisons"])
    assert masques(res) == {"mobilier"}  # cotes-cloisons, masque a l'origine, devient visible


def test_vue_ne_touche_pas_au_calque_reference():
    assert 'id="reference"\n     sodipodi:insensitive="true"\n     style="display:inline"' in appliquer_vue(SVG, ["murs"])


def test_vue_avec_tous_les_calques_visibles_ne_masque_rien():
    assert masques(appliquer_vue(SVG, ["murs", "cotes-cloisons", "mobilier"])) == set()


def test_vue_attenue_donne_l_opacite_aux_calques_visibles_choisis_seulement():
    res = appliquer_vue(SVG + layer("electricite", "electricite", ""), ["murs", "mobilier", "electricite"], ["murs"])
    assert 'id="murs" style="opacity:0.3"' in res
    assert 'id="mobilier" style="' not in res and 'id="electricite" style="' not in res  # visibles et non attenues : intacts
    assert masques(res) == {"cotes-cloisons"}  # un calque masque garde display:none


def test_vue_calque_inconnu_arrete_le_programme():
    with pytest.raises(SystemExit):
        appliquer_vue(SVG, ["murs", "terrasse"])
