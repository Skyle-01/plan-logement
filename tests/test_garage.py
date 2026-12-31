"""Tests du box du garage, sous la piece d'essai : sa surface, son calque, sa porte, sa trappe et les pieces qui sont au-dessus.

Lancer : <python du venv> -m pytest
"""
import re
from pathlib import Path

import pytest
from shapely.geometry import LineString, Point, Polygon

from depot import elements_texte, piece_d_essai
from plan_logement.donnees.axes import px_x, px_y
from plan_logement.modele.plan import pieces_au_dessus
from plan_logement.rendu.garage import garage_layer
from plan_logement.rendu.svg import GRIS, GRIS_FONCE, NOIR

LIMITES = [[1.0, 0.5], [3.0, 0.5], [3.0, 2.5], [1.0, 2.5]]
TRAPPE = {"nom": "trappe d'essai", "limites": [[1.4, 1.0], [2.2, 1.0], [2.2, 1.6], [1.4, 1.6]]}


def garage(limites: list, **champs: object) -> dict:
    return {"nom": "Box", "note": "note d'essai", "limites": limites, **champs}


def element(calque: str, ident: str) -> str:
    """La balise du polygone `ident` du calque."""
    return re.search(rf'<polygon id="{ident}"[^>]*>', calque)[0]


def test_un_box_non_rectangulaire_a_l_aire_de_son_polygone_et_les_dimensions_de_son_rectangle(tmp_path: Path):
    en_l = [[0.5, 0.2], [3.0, 0.2], [3.0, 1.2], [2.0, 1.2], [2.0, 2.2], [0.5, 2.2]]  # 2,5 x 1 m plus 1,5 x 1 m
    calque = garage_layer(piece_d_essai(tmp_path, garage=garage(en_l)))
    assert 'id="garage" style="display:none"' in calque
    assert [t.text for t in elements_texte(calque)] == ["Box : 2,50 x 2,00 m, 4,00 m²", "note d'essai"]


def test_le_box_est_en_trait_plein_et_la_trappe_en_tirets_d_une_couleur_qui_n_est_pas_celle_des_cotes(tmp_path: Path):
    calque = garage_layer(piece_d_essai(tmp_path, garage=garage(LIMITES, trappe=TRAPPE)))
    contour, trappe = element(calque, "garage_limites"), element(calque, "garage_trappe")
    assert "stroke-dasharray" not in contour and "stroke-dasharray" in trappe
    couleur = re.search(r"stroke:(#\w+)", contour)[1]
    assert f"stroke:{couleur}" in trappe
    assert couleur not in (NOIR, GRIS, GRIS_FONCE)
    assert [t.text for t in elements_texte(calque)][-2:] == ["trappe d'essai", "80 x 60 cm"]


@pytest.mark.parametrize("debut, fin", [
    ((1.2, 2.5), (2.2, 2.5)),
    ((2.2, 2.5), (1.2, 2.5)),
    ((1.2, 0.5), (2.2, 0.5)),
    ((1.0, 1.0), (1.0, 2.0)),
    ((3.0, 2.0), (3.0, 1.0)),
], ids=["haut", "haut a l'envers", "bas", "gauche", "droite"])
def test_la_porte_du_box_ecrit_son_nom_et_sa_largeur_hors_du_box(debut: tuple, fin: tuple, tmp_path: Path):
    calque = garage_layer(piece_d_essai(tmp_path, garage=garage(LIMITES, porte={"nom": "porte d'essai", "debut": list(debut), "fin": list(fin)})))
    assert element(calque, "garage_porte")
    [texte] = [t for t in elements_texte(calque) if t.text == "porte d'essai 1,00 m"]
    point = Point(float(texte.get("x")), float(texte.get("y")))
    assert not Polygon([(px_x(x), px_y(y)) for x, y in LIMITES]).contains(point)
    assert LineString([(px_x(x), px_y(y)) for x, y in (debut, fin)]).distance(point) < 5  # pres de la porte, pas de l'autre cote du box


def test_sans_les_cles_porte_et_trappe_ni_l_une_ni_l_autre_n_est_dessinee(tmp_path: Path):
    calque = garage_layer(piece_d_essai(tmp_path, garage=garage(LIMITES)))
    assert "garage_limites" in calque
    assert "garage_porte" not in calque and "garage_trappe" not in calque


def test_les_pieces_au_dessus_du_box_vont_de_la_plus_recoupee_a_la_moins_recoupee(tmp_path: Path):
    # deux cloisons a 1,5 et 2,5 m : le box, de 1 a 2,2 m sur 1 m de haut, couvre 0,465 m de la piece A, 0,665 m de la B et rien de la C
    pieces = {cle: {"nom": cle.upper(), "genre": "piece", "point": [x, 2.0]} for cle, x in (("a", 0.5), ("b", 2.0), ("c", 3.2))}
    plan = piece_d_essai(tmp_path, cloisons=[[1.5, 0.0, 1.5, 3.0], [2.5, 0.0, 2.5, 3.0]], pieces=pieces,
                         garage=garage([[1.0, 0.5], [2.2, 0.5], [2.2, 1.5], [1.0, 1.5]]))
    [(premiere, m2_premiere), (seconde, m2_seconde)] = pieces_au_dessus(plan)
    assert (premiere, seconde) == ("B", "A")
    assert (m2_premiere, m2_seconde) == pytest.approx((0.665, 0.465), abs=1e-3)


def test_le_garage_ne_change_pas_les_surfaces(tmp_path: Path):
    pieces = {"piece": {"nom": "Piece", "genre": "piece", "point": [0.5, 1.5]}}
    plan = piece_d_essai(tmp_path, pieces=pieces, garage=garage(LIMITES, trappe=TRAPPE))
    assert plan.nets() == pytest.approx({"piece": 3.8 * 2.8}, abs=1e-3)
