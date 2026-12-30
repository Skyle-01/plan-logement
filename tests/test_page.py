"""Tests de la page qui suit la taille du logement (cle cadre_dessin, page_du_plan), de l'echelle du PDF, de la place des tableaux et de la vue du PDF.

Lancer : <python du venv> -m pytest
"""
import contextlib
import io
import json
import math
from pathlib import Path

import pytest

from depot import PROJET, copier_donnees, ecrire_json, remplacer_exports
from plan_logement import export, generation
from plan_logement.donnees.chargement import charger
from plan_logement.modele.plan import Plan, longueurs_murs
from plan_logement.modele.releve import ReleveLaser
from plan_logement.rendu.plan_svg import entete_svg
from plan_logement.rendu.svg import Page, page_du_plan
from plan_logement.rendu.tableaux import depassements_tableaux

ACTUEL = charger(PROJET.actuel)
FUTUR = charger(PROJET.futur)
PAGE = Page(30.0, 10.0, 400.0, 180.0)


def plan_rectangle(x1: float, y1: float, x2: float, y2: float) -> Plan:
    """Le plan actuel avec un contour rectangulaire (px)."""
    return Plan({**ACTUEL, "contour": [[x1, y1], [x2, y1], [x2, y2], [x1, y2]]})


def test_la_cle_cadre_dessin_donne_le_cadre():
    assert page_du_plan(Plan({**ACTUEL, "cadre_dessin": [30.0, 10.0, 400.0, 180.0]})) == PAGE


# murs de 0,20 m = 5,422 px : les faces exterieures sont a 2,711 px de l'axe ; le cadre est arrondi au px entier vers l'exterieur
@pytest.mark.parametrize("contour, attendu", [
    ((100.0, 50.0, 200.0, 150.0), (-45.0, 47.0, 390.0, 106.0)),  # etroit : 97 a 203, elargi de (390 - 106) / 2 = 142 de chaque cote
    ((0.0, 0.0, 1000.0, 100.0), (-3.0, -3.0, 1006.0, 106.0)),  # large
    ((0.0, 0.0, 100.0, 1000.0), (-145.0, -3.0, 390.0, 1006.0)),  # haut
])
def test_sans_cadre_dessin_le_cadre_est_celui_des_faces_exterieures(contour: tuple, attendu: tuple):
    assert page_du_plan(plan_rectangle(*contour)) == pytest.approx(attendu, abs=1e-5)


def test_viewbox_d_un_cadre_qui_ne_part_pas_de_l_origine():
    svg = entete_svg("essai.svg", Page(-10.0, 30.0, 400.0, 100.0), 130.0)
    assert 'viewBox="-10 30 440 270"' in svg and 'width="440"' in svg and 'height="270"' in svg
    assert 'viewBox="30 10 440 350"' in entete_svg("essai.svg", PAGE, 130.0)
    assert 'viewBox="-30.3 10 500.3 350"' in entete_svg("essai.svg", PAGE, 130.0, 60.3)


@pytest.mark.parametrize("origine", ["-48.25 16.2", "12 -7.5"])
def test_taille_page_lit_un_viewbox_de_toute_origine(tmp_path: Path, origine: str):
    svg = tmp_path / "plan.svg"
    svg.write_text(f'<svg viewBox="{origine} 440 270"></svg>', encoding="utf-8")
    assert export.taille_page(svg) == (440.0, 270.0)


# a 1/50 et 27,111 px par m, le cadre de 400 x 277 mm tient 542,22 x 375,487 px
@pytest.mark.parametrize("largeur, hauteur, echelle", [(542.21, 100.0, 50), (542.23, 100.0, 75), (100.0, 375.48, 50), (100.0, 375.50, 75), (2168.0, 100.0, 200)])
def test_echelle_du_pdf_la_premiere_ou_la_page_tient(largeur: float, hauteur: float, echelle: int):
    assert export.echelle_qui_tient(largeur, hauteur, 27.111, (50, 75, 100, 150, 200)) == echelle


def test_page_trop_grande_pour_toute_echelle_arrete_le_programme():
    with pytest.raises(SystemExit, match="ne tient"):
        export.echelle_qui_tient(2170.0, 100.0, 27.111, (50, 75, 100, 150, 200))


@pytest.mark.parametrize("donnees", [ACTUEL, FUTUR])
def test_les_tableaux_de_l_exemple_tiennent(donnees: dict):
    plan = Plan(donnees)
    assert depassements_tableaux(plan, plan.nets(), longueurs_murs(plan), ReleveLaser([], {}, {}, {})) == []


def test_un_tableau_trop_long_est_nomme_avec_le_nombre_de_lignes_en_trop():
    plan = Plan(FUTUR)
    murs = longueurs_murs(plan) * 5
    lignes = depassements_tableaux(plan, plan.nets(), murs, ReleveLaser([], {}, {}, {}))
    premiere, seconde = math.ceil(len(murs) / 2) - 15, len(murs) // 2 - 15
    assert premiere > 0 and seconde > 0
    assert [ligne.startswith("ATTENTION : le tableau « Murs") for ligne in lignes] == [True, True]
    assert f"{premiere} ligne(s) de trop" in lignes[0] and f"{seconde} ligne(s) de trop" in lignes[1]
    assert all(ligne.endswith("(15 au plus) et deborde sur la legende : retirer la cle tableaux du JSON, ou agrandir HAUT_TABLEAUX dans rendu/tableaux.py") for ligne in lignes)


def test_la_generation_affiche_le_tableau_trop_long(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    copie = copier_donnees(tmp_path)
    futur = json.loads((copie / "futur.json").read_text(encoding="utf-8"))
    futur["portes"] += [{**futur["portes"][0], "id": f"essai_{i}", "numero": f"D{i}"} for i in range(20, 30)]
    futur["hauteurs_menuiseries"] |= {f"D{i}": {"linteau_m": 2.04} for i in range(20, 30)}
    ecrire_json(copie / "futur.json", futur)
    generation.generer_plan(PROJET._replace(donnees=copie), copie / "futur.json", tmp_path / "futur.svg")
    assert "ATTENTION : le tableau « Menuiseries" in capsys.readouterr().out


@pytest.mark.parametrize("vue_pdf, message", [
    ({"plan": "projet", "vue": "architecte"}, r"logement\.json : vue_pdf : plan 'projet' inconnu"),
    ({"plan": "futur", "vue": "archi"}, r"logement\.json : vue_pdf : la vue 'archi'"),
])
def test_une_vue_pdf_inconnue_arrete_tout_avant_d_ecrire(vue_pdf: dict, message: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    copie = copier_donnees(tmp_path)
    ecrire_json(copie / "logement.json", {"vue_pdf": vue_pdf})
    exports = remplacer_exports(monkeypatch, tmp_path / "travail")
    with pytest.raises(SystemExit, match=message), contextlib.redirect_stdout(io.StringIO()):
        generation.generer_tout(PROJET._replace(donnees=copie, plans=tmp_path / "plans"))
    assert exports == [] and not (tmp_path / "plans").exists() and not (tmp_path / "travail").exists()
