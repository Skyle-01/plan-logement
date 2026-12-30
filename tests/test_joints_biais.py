"""Tests des jonctions de cloisons en biais (bouts plats et joint a onglet).

Lancer : <python du venv> -m pytest
"""
from shapely.geometry import LineString
from shapely.ops import unary_union

from plan_logement.modele.plan import Mur, joints_en_biais, polygone_joint

EPAISSEUR = 2.0


def cloison(x1: float, y1: float, x2: float, y2: float) -> Mur:
    return Mur(x1, y1, x2, y2, "cloison", EPAISSEUR, True)


def test_deux_cloisons_a_45_degres_ont_un_joint_et_des_bouts_plats():
    joints, cloisons = joints_en_biais([cloison(0, 0, 0, 10), cloison(0, 10, 10, 20)])
    assert joints == [([(0, 0), (0, 10), (10, 20)], EPAISSEUR)]
    assert [c.carre for c in cloisons] == [False, False]


def test_deux_cloisons_a_angle_droit_gardent_leurs_bouts_carres():
    joints, cloisons = joints_en_biais([cloison(0, 0, 0, 10), cloison(0, 10, 10, 10)])
    assert joints == []
    assert [c.carre for c in cloisons] == [True, True]


def test_deux_cloisons_alignees_gardent_leurs_bouts_carres():
    joints, cloisons = joints_en_biais([cloison(0, 0, 0, 10), cloison(0, 10, 0, 20)])
    assert joints == []
    assert [c.carre for c in cloisons] == [True, True]


def test_le_joint_a_onglet_est_un_petit_coin_hors_des_deux_cloisons():
    points = [(0, 0), (0, 10), (10, 20)]
    joint = polygone_joint(points, EPAISSEUR)
    plats = unary_union([LineString(points[:2]).buffer(EPAISSEUR / 2, cap_style="flat"), LineString(points[1:]).buffer(EPAISSEUR / 2, cap_style="flat")])
    coin = joint.difference(plats)
    assert joint.contains(plats.buffer(-1e-6))  # le joint couvre les deux cloisons
    assert 0 < coin.area < EPAISSEUR * EPAISSEUR  # et ne leur ajoute qu'un coin
