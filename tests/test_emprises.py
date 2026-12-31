"""Tests des emprises calculees dans la piece d'essai : coffres de volets roulants, vantaux de fenetre et poutres.

Lancer : <python du venv> -m pytest
"""
import math
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from shapely.geometry import LineString, Polygon

from depot import piece_d_essai
from plan_logement.donnees.axes import ECHELLE_PX_PAR_M, px_x, px_y
from plan_logement.rendu.plan_svg import menuiseries_fixes_els
from plan_logement.rendu.svg import FAUX_MUR_COL, NOIR
from plan_logement.rendu.volumes import en_metres

PAN_COUPE = [[0, 3], [4, 3], [4, 1], [3, 0], [0, 0]]  # le coin sud-est est coupe par un mur a 45 degres, de (4, 1) a (3, 0)


def bornes_m(emprise: Polygon) -> tuple[float, float, float, float]:
    """(ouest, sud, est, nord) en metres d'une emprise en px."""
    x_min, y_min, x_max, y_max = emprise.bounds
    ouest, nord = en_metres(x_min, y_min)
    est, sud = en_metres(x_max, y_max)
    return ouest, sud, est, nord


def fenetre(numero: str, debut: list[float], fin: list[float]) -> dict:
    return {"numero": numero, "debut": debut, "fin": fin}


def coffres(menuiseries: list[str], **champs: object) -> dict:
    """La cle coffres_volets : des coffres de 20 cm de saillie qui debordent de 10 cm."""
    return {"menuiseries": menuiseries, "saillie_m": 0.2, "hauteur_m": 0.25, "debord_m": 0.1, **champs}


@pytest.mark.parametrize("debut, fin, attendu", [
    ([1.0, 3.0], [2.0, 3.0], (0.9, 2.7, 2.1, 2.9)),  # mur du nord
    ([1.0, 0.0], [2.0, 0.0], (0.9, 0.1, 2.1, 0.3)),  # mur du sud
    ([4.0, 1.0], [4.0, 2.0], (3.7, 0.9, 3.9, 2.1)),  # mur de l'est
    ([0.0, 1.0], [0.0, 2.0], (0.1, 0.9, 0.3, 2.1)),  # mur de l'ouest
])
def test_un_coffre_est_contre_la_face_interieure_et_deborde_de_chaque_cote(debut: list[float], fin: list[float], attendu: tuple, tmp_path: Path):
    plan = piece_d_essai(tmp_path, fenetres=[fenetre("F1", debut, fin)], coffres_volets=coffres(["F1"]))
    [(numero, emprise)] = plan.coffres_volets()
    assert numero == "F1"
    assert bornes_m(emprise) == pytest.approx(attendu, abs=1e-4)
    assert emprise.area / ECHELLE_PX_PAR_M**2 == pytest.approx(1.2 * 0.2, abs=1e-4)


def test_les_debords_d_une_menuiserie_nommee_suivent_le_debut_puis_la_fin_de_l_ouverture(tmp_path: Path):
    fenetres = [fenetre("F1", [1.6, 0.0], [1.0, 0.0]), fenetre("F2", [2.4, 0.0], [3.0, 0.0])]  # le debut de F1 est a sa droite
    plan = piece_d_essai(tmp_path, fenetres=fenetres, coffres_volets=coffres(["F1", "F2"], debords_m={"F1": [0.3, 0.05]}))
    emprises = dict(plan.coffres_volets())
    assert bornes_m(emprises["F1"]) == pytest.approx((0.95, 0.1, 1.9, 0.3), abs=1e-4)
    assert bornes_m(emprises["F2"]) == pytest.approx((2.3, 0.1, 3.1, 0.3), abs=1e-4)


def test_un_coffre_sur_un_mur_oblique_est_dans_le_contour_contre_la_face_du_mur(tmp_path: Path):
    plan = piece_d_essai(tmp_path, contour=PAN_COUPE, fenetres=[fenetre("F1", [3.8, 0.8], [3.2, 0.2])], coffres_volets=coffres(["F1"]))
    [(_, emprise)] = plan.coffres_volets()
    assert emprise.area / plan.S**2 == pytest.approx((0.6 * math.sqrt(2) + 0.2) * 0.2, abs=1e-4)
    assert Polygon(plan.contour).contains(emprise)
    axe = LineString([(px_x(3.8), px_y(0.8)), (px_x(3.2), px_y(0.2))])
    assert axe.distance(emprise) / plan.S == pytest.approx(0.1, abs=1e-4)  # le bord du coffre est sur la face, a la demi-epaisseur de l'axe
    assert emprise.intersection(plan.murs_pleins()).area < 0.01


def test_les_coffres_suivent_l_ordre_de_la_cle_porte_fixe_comprise(tmp_path: Path):
    porte = {"id": "porte_entree", "numero": "D1", "nom": "Entree", "debut": [1.0, 3.0], "fin": [1.8, 3.0], "gonds": "debut", "ouvre": "sud"}
    fenetres = [fenetre("F1", [1.0, 0.0], [1.5, 0.0]), fenetre("F2", [2.5, 0.0], [3.0, 0.0])]
    plan = piece_d_essai(tmp_path, fenetres=fenetres, portes_fixes=[porte], coffres_volets=coffres(["D1", "F2", "F1"]))
    obtenus = plan.coffres_volets()
    assert [numero for numero, _ in obtenus] == ["D1", "F2", "F1"]
    assert bornes_m(obtenus[0][1]) == pytest.approx((0.9, 2.7, 1.9, 2.9), abs=1e-4)


def test_sans_la_cle_il_n_y_a_pas_de_coffre(tmp_path: Path):
    assert piece_d_essai(tmp_path, fenetres=[fenetre("F1", [1.0, 0.0], [2.0, 0.0])]).coffres_volets() == []


def test_un_coffre_sur_une_menuiserie_inconnue_arrete_le_programme(tmp_path: Path):
    plan = piece_d_essai(tmp_path, fenetres=[fenetre("F1", [1.0, 0.0], [2.0, 0.0])], coffres_volets=coffres(["F1", "F9"]))
    with pytest.raises(SystemExit, match="coffres_volets : F9 n'est pas une menuiserie"):
        plan.coffres_volets()


def test_les_coffres_sont_dessines_en_tirets_noirs_apres_les_fenetres_et_leurs_vantaux(tmp_path: Path):
    plan = piece_d_essai(tmp_path, fenetres=[fenetre("F1", [1.0, 0.0], [1.5, 0.0]), fenetre("F2", [2.5, 0.0], [3.0, 0.0])],
                         ouvrants_fenetres={"F2": {"gonds": "debut"}}, coffres_volets=coffres(["F2", "F1"]))
    elements, _ = menuiseries_fixes_els(plan, FAUX_MUR_COL)
    dessins = [ET.fromstring(e) for e in elements]
    assert [d.get("id") for d in dessins] == ["fenetre1", "fenetre2", "vantailF2", "coffre_F2", "coffre_F1"]
    for dessin in dessins[-2:]:
        style = dessin.get("style")
        assert "fill:none" in style and f"stroke:{NOIR}" in style and "stroke-dasharray" in style


@pytest.mark.parametrize("gonds, largeur, charniere, autre, bout", [
    ("debut", {"largeur_m": 0.8}, (1.0, 0.0), (1.8, 0.0), (1.0, 0.8)),
    ("fin", {"largeur_m": 0.8}, (2.2, 0.0), (1.4, 0.0), (2.2, 0.8)),
    ("debut", {}, (1.0, 0.0), (2.2, 0.0), (1.0, 1.2)),
    ("fin", {}, (2.2, 0.0), (1.0, 0.0), (2.2, 1.2)),
])
def test_un_vantail_part_de_ses_gonds_et_s_ouvre_a_angle_droit_vers_l_interieur(
        gonds: str, largeur: dict, charniere: tuple, autre: tuple, bout: tuple, tmp_path: Path):
    plan = piece_d_essai(tmp_path, fenetres=[fenetre("F1", [1.0, 0.0], [2.2, 0.0])], ouvrants_fenetres={"F1": {"gonds": gonds, **largeur}})
    [vantail] = plan.vantaux_fenetres()
    assert vantail.numero == "F1"
    for obtenu, attendu in ((vantail.charniere, charniere), (vantail.autre, autre), (vantail.bout, bout)):
        assert en_metres(*obtenu) == pytest.approx(attendu, abs=1e-4)


def test_un_vantail_sur_un_mur_oblique_s_ouvre_a_angle_droit_vers_l_interieur(tmp_path: Path):
    plan = piece_d_essai(tmp_path, contour=PAN_COUPE, fenetres=[fenetre("F1", [3.8, 0.8], [3.2, 0.2])], ouvrants_fenetres={"F1": {"gonds": "debut"}})
    [vantail] = plan.vantaux_fenetres()
    assert en_metres(*vantail.charniere) == pytest.approx((3.8, 0.8), abs=1e-4)
    assert en_metres(*vantail.autre) == pytest.approx((3.2, 0.2), abs=1e-4)
    assert en_metres(*vantail.bout) == pytest.approx((3.2, 1.4), abs=1e-4)  # la largeur de la fenetre, au nord-ouest de la charniere


def test_les_vantaux_suivent_l_ordre_des_fenetres_et_pas_celui_de_la_cle(tmp_path: Path):
    fenetres = [fenetre("F1", [0.5, 0.0], [1.0, 0.0]), fenetre("F2", [1.5, 0.0], [2.0, 0.0]), fenetre("F3", [2.5, 0.0], [3.0, 0.0])]
    plan = piece_d_essai(tmp_path, fenetres=fenetres, ouvrants_fenetres={"F3": {"gonds": "fin"}, "F1": {"gonds": "debut"}})
    assert [v.numero for v in plan.vantaux_fenetres()] == ["F1", "F3"]


def test_une_poutre_a_l_epaisseur_d_un_mur_et_des_bouts_plats(tmp_path: Path):
    poutres = [{"debut": [0.5, 2.0], "fin": [3.0, 2.0], "retombee_m": 0.3}, {"debut": [2.0, 0.0], "fin": [2.0, 1.2], "retombee_m": 0.15}]
    plan = piece_d_essai(tmp_path, epaisseur_murs_m=0.3, poutres=poutres)
    [(premiere, retombee_1), (seconde, retombee_2)] = plan.emprises_poutres()
    assert (retombee_1, retombee_2) == (0.3, 0.15)
    assert bornes_m(premiere) == pytest.approx((0.5, 1.85, 3.0, 2.15), abs=1e-4)
    assert bornes_m(seconde) == pytest.approx((1.85, 0.0, 2.15, 1.2), abs=1e-4)


def test_sans_la_cle_il_n_y_a_pas_de_poutre(tmp_path: Path):
    assert piece_d_essai(tmp_path).emprises_poutres() == []
