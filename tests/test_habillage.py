"""Tests de la rose des vents de la bande du bas : angle lu dans la cle cartouche, absente quand la cle nord manque ; et de la legende.

Lancer : <python du venv> -m pytest
"""
import re

import pytest

from depot import PROJET
from plan_logement.donnees.chargement import charger
from plan_logement.modele.plan import Plan
from plan_logement.rendu.habillage import (
    HAUT_CADRE,
    HAUT_LEGENDE,
    LEGENDE_MAX,
    cartouche_layer,
    legende,
    legende_plomberie,
    legende_travaux,
    rose_el,
)
from plan_logement.rendu.svg import f

DONNEES = charger(PROJET.futur)


def pointe_du_n(svg: str) -> tuple[float, float]:
    x, y = re.search(r'<text x="([\d.-]+)" y="([\d.-]+)"[^>]*>N</text>', svg).groups()
    return float(x), float(y)


@pytest.mark.parametrize("angle, a_droite, en_haut", [(0, False, True), (90, True, False), (180, False, False), (270, False, False)])
def test_la_lettre_n_suit_l_angle(angle, a_droite, en_haut):
    x, y = pointe_du_n(rose_el(100.0, 50.0, 8.0, angle))
    if angle in (0, 180):
        assert x == pytest.approx(100.0) and (y < 50.0) == en_haut
    else:
        assert y == pytest.approx(50.0 + 1.4) and (x > 100.0) == a_droite


def test_rose_dessinee_seulement_avec_la_cle_nord():
    infos = {"titre": "t", "sous_titre": "s", "date": "d", "note": "n"}
    plan = Plan(DONNEES)
    entrees = legende(plan, avec_terrasse=False, calques=None)
    assert "<polygon" not in cartouche_layer(plan, 1.0, infos, entrees)
    assert "<polygon" in cartouche_layer(plan, 1.0, {**infos, "nord": 90}, entrees)


def test_les_lettres_du_point_lumineux_sont_ecrites_sous_son_titre():
    infos = {"titre": "t", "sous_titre": "s", "date": "d", "note": "n"}
    calque = cartouche_layer(Plan(DONNEES), 1.0, infos, [("luminaire", "Point lumineux\nF fixe, S spot")])
    assert ">Point lumineux</text>" in calque and ">F fixe, S spot</text>" in calque


def test_le_cadre_garde_sa_hauteur_quel_que_soit_le_nombre_d_entrees_de_legende():
    infos = {"titre": "t", "sous_titre": "s", "date": "d", "note": "n"}
    plan = Plan(DONNEES)
    for nombre in (3, 12, LEGENDE_MAX):
        assert f'height="{f(HAUT_CADRE)}"' in cartouche_layer(plan, 1.0, infos, [("cloison", "Cloison")] * nombre)
    assert HAUT_CADRE < HAUT_LEGENDE  # le cadre tient dans la bande ajoutee a la page


def test_plus_de_seize_entrees_de_legende_arretent_le_programme():
    infos = {"titre": "t", "sous_titre": "s", "date": "d", "note": "n"}
    with pytest.raises(SystemExit, match="legende : 17 entrees pour 16 places"):
        cartouche_layer(Plan(DONNEES), 1.0, infos, [("cloison", "Cloison")] * (LEGENDE_MAX + 1))


def test_les_legendes_du_plan_et_des_travaux_tiennent_dans_le_cadre():
    plan = Plan(DONNEES)
    assert len(legende_plomberie(plan)) <= LEGENDE_MAX and len(legende_travaux(plan, plan, (0.05, 4.0))) <= LEGENDE_MAX
    assert len(legende(plan, avec_terrasse=True, calques=None)) <= LEGENDE_MAX
