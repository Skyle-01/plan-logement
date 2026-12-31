"""Tests de la terrasse : sa surface, ses cotes, ses amenagements et la place qu'elle prend a gauche de la page, a cote de la piece d'essai.

Lancer : <python du venv> -m pytest
"""
import re
from pathlib import Path

import pytest

from depot import elements_texte, piece_d_essai
from plan_logement.donnees.axes import px_x, px_y
from plan_logement.donnees.chargement import charger
from plan_logement.modele.plan import Plan
from plan_logement.rendu.svg import page_du_plan
from plan_logement.rendu.terrasse import (
    bande_gauche,
    longueurs_terrasse,
    terrasse_layer,
)

LIMITES = [[0.5, 0.0], [0.5, -2.0], [3.5, -2.0], [3.5, 0.0]]  # sous le mur du sud ; la ligne qui la ferme est sur l'axe de ce mur


def terrasse_d_essai(dossier: Path, cotes: list[list] | None = None, **cles: object) -> tuple[Plan, dict]:
    """La piece et sa terrasse : (plan, donnees chargees, en px)."""
    plan = piece_d_essai(dossier, terrasse={"limites": LIMITES, "cotes": cotes or []}, **cles)
    return plan, charger(dossier / "essai.json")


def test_la_surface_de_la_terrasse_s_arrete_a_la_face_exterieure_des_murs(tmp_path: Path):
    plan, donnees = terrasse_d_essai(tmp_path)
    calque = terrasse_layer(plan, donnees["terrasse"], [])
    assert 'id="terrasse"' in calque and 'inkscape:label="terrasse"' in calque
    [etiquette] = elements_texte(calque)
    assert [t.text for t in etiquette] == ["Terrasse", "5,70 m²"]  # 3 m sur 1,90 m : la face exterieure du mur est a 10 cm sous son axe


def test_une_cote_de_terrasse_ecrit_son_nom_et_sa_longueur_ou_sa_longueur_seule(tmp_path: Path):
    plan, donnees = terrasse_d_essai(tmp_path, cotes=[[0.5, -2.0, 3.5, -2.0, "Bas"], [3.5, 0.0, 3.5, -2.0]])
    calque = terrasse_layer(plan, donnees["terrasse"], [])
    assert re.findall(r">([^<>]+ m)</text>", calque) == ["Bas 3,00 m", "2,00 m"]


def test_la_legende_signale_une_cote_nommee_a_plus_de_1_cm_de_sa_mesure(tmp_path: Path):
    plan, donnees = terrasse_d_essai(tmp_path, cotes=[
        [0.5, -2.0, 3.5, -2.0, "Bas", 3.02],
        [0.5, 0.0, 0.5, -2.0, "Gauche", 1.98],
        [3.5, 0.0, 3.5, -2.0, "Droite", 2.008],
        [0.5, -1.0, 3.5, -1.0, "Milieu"],
        [0.5, -0.5, 3.5, -0.5],
    ])
    assert longueurs_terrasse(plan, donnees["terrasse"]) == [
        ("Bas 3,00 m (mesuré 3,02 m)", True),
        ("Gauche 2,00 m (mesuré 1,98 m)", True),
        ("Droite 2,00 m", False),
        ("Milieu 3,00 m", False),
    ]


@pytest.mark.parametrize("largeur, nord, etiquette, point, tournee", [
    (2.0, -3.0, {}, (1.5, -3.5), False),  # sans etiquette : au centre
    (1.0, -2.0, {}, (1.0, -3.0), True),
    (2.0, -3.0, {"etiquette": [0.8, -3.2]}, (0.8, -3.2), False),
], ids=["large", "haut", "avec etiquette"])
def test_un_amenagement_ecrit_son_nom_et_sa_surface_le_long_de_son_grand_cote(
        largeur: float, nord: float, etiquette: dict, point: tuple, tournee: bool, tmp_path: Path):
    ouest, est, sud = 0.5, 0.5 + largeur, -4.0
    zone = {"nom": "Gravier", "limites": [[ouest, nord], [est, nord], [est, sud], [ouest, sud]], **etiquette}
    plan, donnees = terrasse_d_essai(tmp_path, amenagements_terrasse=[zone])
    _, texte = elements_texte(terrasse_layer(plan, donnees["terrasse"], donnees["amenagements_terrasse"]))
    assert [t.text for t in texte] == ["Gravier", "2,00 m²"]
    assert (float(texte.get("x")), float(texte.get("y"))) == pytest.approx((px_x(point[0]), px_y(point[1])), abs=3)  # en px : le texte commence un peu au-dessus du point
    assert texte.get("transform", "").startswith("rotate(-90 ") is tournee


@pytest.mark.parametrize("x_min, attendu", [
    (-1.0, 20.111),  # le point est a 37 - 27,111 = 9,889 px, le cadre commence a 30 px
    (0.0, 0.0),  # a 37 px : dans le cadre
])
def test_la_page_s_elargit_a_gauche_jusqu_au_point_le_plus_a_gauche_de_la_terrasse(x_min: float, attendu: float, tmp_path: Path):
    plan = piece_d_essai(tmp_path, cadre_dessin=[30, 90, 200, 100], terrasse={"limites": [[x_min, 0.0], [x_min, -1.0], [2.0, 0.0]], "cotes": []})
    donnees = charger(tmp_path / "essai.json")
    assert bande_gauche(donnees["terrasse"], page_du_plan(plan)) == pytest.approx(attendu, abs=1e-3)


def test_la_terrasse_et_ses_amenagements_ne_changent_ni_les_surfaces_ni_le_total(tmp_path: Path):
    zone = {"nom": "Gravier", "limites": [[0.5, -3.0], [2.5, -3.0], [2.5, -4.0]]}
    pieces = {"piece": {"nom": "Piece", "genre": "piece", "point": [2, 1.5]}}
    plan, _ = terrasse_d_essai(tmp_path, pieces=pieces, amenagements_terrasse=[zone])
    nets = plan.nets()
    assert nets == pytest.approx({"piece": 3.8 * 2.8}, abs=1e-3)
    assert plan.total(nets) == pytest.approx(3.8 * 2.8, abs=1e-3)
