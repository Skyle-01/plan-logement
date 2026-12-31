"""Tests des cles fenetres et portes_fixes : des ouvertures sur n'importe quel mur, oblique compris.

Lancer : <python du venv> -m pytest
"""
from pathlib import Path

import pytest

from depot import PROJET, piece_d_essai
from plan_logement.donnees.chargement import charger
from plan_logement.modele.controles import controles
from plan_logement.modele.plan import Plan, bout_battant, fenetres
from plan_logement.rendu.svg import NOIR, battant_el, ouverture_el

ACTUEL = charger(PROJET.actuel)
CARRE = [[0.0, 0.0], [100.0, 0.0], [100.0, 100.0], [0.0, 100.0]]  # contour d'essai en px (y vers le bas)


def fenetre(numero: str = "F1", debut: tuple[float, float] = (20.0, 0.0), fin: tuple[float, float] = (60.0, 0.0)) -> dict:
    return {"numero": numero, "debut": list(debut), "fin": list(fin)}


def porte(**modifs: object) -> dict:
    return {"id": "porte_test", "numero": "D99", "nom": "Porte d'essai", "debut": [20.0, 0.0], "fin": [60.0, 0.0], "gonds": "debut", "ouvre": "sud", **modifs}


@pytest.mark.parametrize("cle, ouverture, message", [
    ("fenetres", fenetre("D9"), r"fenetres : .*'D9'"),
    ("fenetres", fenetre("F"), r"fenetres : .*'F'"),
    ("portes_fixes", porte(numero="F9"), r"portes_fixes : .*'F9'"),
    ("portes_fixes", porte(gonds="milieu"), r"portes_fixes : gonds 'milieu' de D99"),
    ("portes_fixes", porte(ouvre="haut"), r"portes_fixes : ouvre 'haut' de D99"),
])
def test_une_ouverture_mal_ecrite_arrete_le_programme(cle: str, ouverture: dict, message: str):
    with pytest.raises(SystemExit, match=message):
        Plan({**ACTUEL, cle: [ouverture]})


@pytest.mark.parametrize("debut, fin, cote", [
    ((20.0, 0.0), (60.0, 0.0), "haut"),
    ((60.0, 100.0), (20.0, 100.0), "bas"),
    ((0.0, 20.0), (0.0, 60.0), "gauche"),
    ((100.0, 20.0), (100.0, 60.0), "droite"),
])
def test_le_cote_d_une_fenetre_vient_de_son_mur(debut: tuple[float, float], fin: tuple[float, float], cote: str):
    plan = Plan({**ACTUEL, "contour": CARRE, "fenetres": [fenetre("F3", debut, fin)], "ouvrants_fenetres": {}})
    assert [(w["numero"], w["facade"]) for w in fenetres(plan)] == [(3, cote)]


@pytest.mark.parametrize("cle", ["portes", "portes_coulissantes"])
def test_une_porte_interieure_dont_le_numero_n_est_pas_un_d_arrete_le_programme(cle: str):
    """La maquette 3D reconnait une fenetre a la lettre F : une porte numerotee F9 y serait une vitre."""
    with pytest.raises(SystemExit, match=rf"{cle} : .*'F9'"):
        Plan({**ACTUEL, cle: [{"id": "essai", "numero": "F9"}]})


@pytest.mark.parametrize("ouvrants, message", [
    ({"F9": {"gonds": "debut"}}, "ouvrants_fenetres : .*F9"),
    ({"F1": {"gonds": "milieu"}}, "ouvrants_fenetres : gonds 'milieu' de F1"),
    ({"F1": {"gonds": "debut", "largeur_m": 1.3}}, r"ouvrants_fenetres : le vantail de F1 \(1.3 m\) est plus large que la fenetre \(1.20 m\)"),
])
def test_un_vantail_de_fenetre_mal_ecrit_arrete_le_programme(ouvrants: dict, message: str, tmp_path: Path):
    plan = piece_d_essai(tmp_path, fenetres=[{"numero": "F1", "debut": [1.0, 3.0], "fin": [2.2, 3.0]}], ouvrants_fenetres=ouvrants)
    with pytest.raises(SystemExit, match=message):
        plan.vantaux_fenetres()


def test_le_cote_des_fenetres_de_l_exemple_mur_oblique_compris():
    facades = {w["numero"]: w["facade"] for w in fenetres(Plan(ACTUEL))}
    assert facades == {1: "haut", 2: "haut", 3: "droite", 4: "bas (oblique)", 5: "gauche"}


def test_battant_d_un_mur_oblique_ouvert_a_angle_droit_du_cote_demande():
    assert bout_battant((0.0, 0.0), (3.0, 4.0), "est") == pytest.approx((4.0, -3.0))
    assert bout_battant((0.0, 0.0), (3.0, 4.0), "ouest") == pytest.approx((-4.0, 3.0))


def test_battant_ouvert_le_long_de_son_mur_arrete_le_programme():
    with pytest.raises(SystemExit, match="le long du mur"):
        bout_battant((0.0, 0.0), (10.0, 0.0), "est")


@pytest.mark.parametrize("gonds, attendus", [
    ("debut", [("porte_test", (20.0, 0.0), (60.0, 0.0))]),
    ("fin", [("porte_test", (60.0, 0.0), (20.0, 0.0))]),
    ("deux", [("porte_test_1", (20.0, 0.0), (40.0, 0.0)), ("porte_test_2", (60.0, 0.0), (40.0, 0.0))]),
])
def test_les_battants_d_une_porte_fixe_suivent_ses_gonds(gonds: str, attendus: list):
    plan = Plan({**ACTUEL, "portes_fixes": [porte(gonds=gonds)]})
    assert [(b.id, b.charniere, b.autre) for b in plan.battants_base()] == attendus


@pytest.mark.parametrize("cle, ouverture, nom", [
    ("fenetres", fenetre(debut=(150.0, 140.0), fin=(150.0, 160.0)), "un bout de la fenetre F1"),
    ("portes_fixes", porte(debut=[150.0, 140.0], fin=[150.0, 160.0], ouvre="est"), "un montant de la porte D99"),
])
def test_une_ouverture_hors_de_son_mur_est_signalee(cle: str, ouverture: dict, nom: str):
    donnees = {**ACTUEL, cle: [ouverture], "ouvrants_fenetres": {}}
    assert any(a.startswith(f"ATTENTION : {nom} est a ") for a in controles(Plan(donnees)))


def test_les_ouvertures_de_l_exemple_sont_dans_leur_mur():
    assert not [a for a in controles(Plan(ACTUEL)) if "un bout de la fenetre" in a or "un montant de la porte" in a]


def test_ouverture_rectangle_dans_un_mur_droit_et_polygone_dans_un_mur_oblique():
    assert ouverture_el((10.0, 5.0), (30.0, 5.0), 2.0, NOIR).startswith('<rect x="10" y="3" width="20" height="4"')
    assert ouverture_el((5.0, 30.0), (5.0, 10.0), 2.0, NOIR).startswith('<rect x="3" y="10" width="4" height="20"')
    assert ouverture_el((0.0, 0.0), (30.0, 40.0), 5.0, NOIR).startswith('<polygon points="-4,3 26,43 34,37 4,-3"')
    assert battant_el("porte_test", (0.0, 0.0), (30.0, 40.0), "est", 5.0, NOIR).startswith("<polygon")
