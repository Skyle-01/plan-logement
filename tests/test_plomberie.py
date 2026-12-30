"""Tests du calque plomberie (cles arrivees_eau et tuyaux) : elements dessines et types controles.

Lancer : <python du venv> -m pytest
"""

import pytest

from plan_logement.rendu.svg import (
    EAU_COULEURS,
    TUYAU_COULEURS,
    arrivee_eau_el,
    diametre_mm,
    tuyau_el,
)


def test_une_arrivee_est_ecrite_avec_son_id_et_la_couleur_de_son_type():
    assert 'id="arrivee_eau_essai"' in arrivee_eau_el("essai", "froide", 10.0, 20.0)
    assert EAU_COULEURS["chaude"] in arrivee_eau_el("essai", "chaude", 10.0, 20.0)


def test_un_type_inconnu_arrete_le_programme():
    with pytest.raises(SystemExit):
        arrivee_eau_el("essai", "tiede", 10.0, 20.0)


def test_un_tuyau_est_ecrit_avec_son_id_ses_points_et_la_couleur_de_son_type():
    svg = tuyau_el("essai", "evacuation", [(1.0, 2.0), (3.0, 2.0)])
    assert 'id="tuyau_essai"' in svg and svg.count(",") == 2  # une ligne brisee de deux points
    assert TUYAU_COULEURS["evacuation"] in svg


def test_un_type_de_tuyau_inconnu_arrete_le_programme():
    with pytest.raises(SystemExit):
        tuyau_el("essai", "tiede", [(1.0, 2.0), (3.0, 2.0)])


def test_le_diametre_est_ecrit_en_mm_a_la_francaise():
    assert [diametre_mm(d) for d in (0.0125, 0.06, 0.1)] == ["12,5", "60", "100"]


def test_une_arrivee_condamnee_est_un_cercle_creux_a_fond_blanc():
    assert "fill:#ffffff" in arrivee_eau_el("essai", "froide", 10.0, 20.0, True)
    assert "fill:#ffffff" not in arrivee_eau_el("essai", "froide", 10.0, 20.0)


def test_la_lettre_s_est_ecrite_pour_une_arrivee_qui_sort_du_sol_et_pas_pour_un_mur():
    sol = arrivee_eau_el("essai", "chaude", 10.0, 20.0, sol=True)
    assert ">S</text>" in sol and 'id="sortie_sol_essai"' in sol and f"fill:{EAU_COULEURS['chaude']}" in sol
    assert "<text" not in arrivee_eau_el("essai", "chaude", 10.0, 20.0)
