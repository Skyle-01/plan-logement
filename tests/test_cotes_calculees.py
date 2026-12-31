"""Tests des cotes calculees dans la piece d'essai : passage d'un faux mur en tirets, couloir, profondeur d'un plan de travail, cote interieure.

Lancer : <python du venv> -m pytest
"""
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from depot import objet_d_essai, piece_d_essai
from plan_logement.donnees.axes import px_x, px_y
from plan_logement.modele.controles import controles
from plan_logement.modele.plan import (
    Plan,
    cotes_couloirs,
    cotes_interieures,
    cotes_profondeur,
    passages,
)
from plan_logement.rendu.plan_svg import (
    COULEURS_COTES,
    cote_calculee_el,
    ecrire_svg,
    faux_murs_els,
)
from plan_logement.rendu.svg import (
    EQUIP_COL,
    FAUX_MUR_COL,
    MOBILIER_COL,
    NOIR,
    RADIATEUR_COL,
)
from plan_logement.rendu.volumes import en_metres

TRAIT = [0.0, 1.5, 4.0, 1.5, "tirets"]  # un faux mur en travers de la piece, dont les bouts entrent dans les murs de l'ouest et de l'est
MEUBLE = objet_d_essai("meuble", 0.8, 1.3, 0.4, 0.4)  # a cheval sur le trait, pres du mur de l'ouest
TOUT_COUVERT = objet_d_essai("meuble", 0.0, 1.3, 4.0, 0.4)
L = [[0.5, 0.5], [2.5, 0.5], [2.5, 1.1], [0.9, 1.1], [0.9, 2.5], [0.5, 2.5]]  # plan de travail : un bras de 60 cm vers l'est, un de 40 cm vers le nord


@pytest.mark.parametrize("cles, debut, fin, nature, couleur", [
    ({}, (0.1, 1.5), (3.9, 1.5), "mur", NOIR),
    ({"mobilier": [MEUBLE]}, (1.2, 1.5), (3.9, 1.5), "mobilier", MOBILIER_COL),
    ({"equipements": [MEUBLE]}, (1.2, 1.5), (3.9, 1.5), "equipement", EQUIP_COL),
    ({"plans_de_travail": [MEUBLE]}, (1.2, 1.5), (3.9, 1.5), "equipement", EQUIP_COL),
    ({"radiateurs": [MEUBLE]}, (1.2, 1.5), (3.9, 1.5), "radiateur", RADIATEUR_COL),
    ({"verrieres": [[2.5, 1.5, 4.0, 1.5, "V1"]], "epaisseur_verrieres_m": 0.05}, (0.1, 1.5), (2.5, 1.5), "separation", FAUX_MUR_COL),
], ids=["mur", "mobilier", "equipement", "plan de travail", "radiateur", "verriere"])
def test_un_passage_va_d_un_obstacle_a_l_autre_et_prend_la_couleur_de_ce_qui_le_borne(
        cles: dict, debut: tuple, fin: tuple, nature: str, couleur: str, tmp_path: Path):
    [(rang, a, b, obtenue)] = passages(piece_d_essai(tmp_path, faux_murs=[TRAIT], **cles))
    assert rang == 1
    assert en_metres(*a) == pytest.approx(debut, abs=1e-4) and en_metres(*b) == pytest.approx(fin, abs=1e-4)
    assert obtenue == nature and COULEURS_COTES[obtenue] == couleur


@pytest.mark.parametrize("cles", [
    {"faux_murs": [[0.0, 1.5, 4.0, 1.5, "plein"]]},
    {"faux_murs": [TRAIT], "mobilier": [TOUT_COUVERT]},
], ids=["faux mur plein", "trait couvert"])
def test_un_faux_mur_plein_ou_entierement_couvert_n_a_pas_de_passage(cles: dict, tmp_path: Path):
    assert passages(piece_d_essai(tmp_path, **cles)) == []


def test_le_rang_d_un_passage_est_celui_du_faux_mur_dans_la_cle(tmp_path: Path):
    plan = piece_d_essai(tmp_path, faux_murs=[[0.0, 2.5, 4.0, 2.5, "plein"], TRAIT])
    assert [rang for rang, *_ in passages(plan)] == [2]


def traits(elements: list[str]) -> list[tuple]:
    """(id, abscisse du debut, abscisse de la fin, en m) de chaque trait dessine."""
    lignes = [ET.fromstring(e) for e in elements]
    return [(e.get("id"), *(pytest.approx(en_metres(float(e.get(x)), 0)[0], abs=1e-3) for x in ("x1", "x2"))) for e in lignes]


def test_les_tirets_ne_sont_pas_traces_sous_la_cote_du_passage(tmp_path: Path):
    plan = piece_d_essai(tmp_path, faux_murs=[TRAIT], mobilier=[MEUBLE])
    # jusqu'a la fin du meuble (les tirets restent dessous), puis dans le mur d'en face
    assert traits(faux_murs_els(plan, passages(plan))) == [("faux_mur1a", 0.0, 1.2), ("faux_mur1b", 3.9, 4.0)]
    # sans cote de passage (une vue qui masque son calque) : le trait entier
    assert traits(faux_murs_els(plan, [])) == [("faux_mur1", 0.0, 4.0)]


def test_une_cote_calculee_porte_son_id_sa_longueur_sa_couleur_et_deux_fleches(tmp_path: Path):
    plan = piece_d_essai(tmp_path)
    cote = cote_calculee_el(plan, "_essai", (px_x(0.5), px_y(1.0)), (px_x(3.0), px_y(1.0)), FAUX_MUR_COL)
    assert 'id="cote_essai"' in cote and FAUX_MUR_COL in cote
    assert ">2,50 m<" in cote
    assert cote.count("<polygon") == 2


def calque_des_passages(plan: Plan, dossier: Path) -> ET.Element | None:
    """Le calque cotes-passages du SVG ecrit pour le plan, ou None."""
    ecrire_svg(plan, {}, dossier / "essai.svg", False, None, [], 0.0, 0.0, [], [], dossier)
    return ET.parse(dossier / "essai.svg").getroot().find(".//*[@id='cotes-passages']")


def test_le_svg_a_la_cote_de_chaque_faux_mur_en_tirets_dans_leur_calque(tmp_path: Path):
    plan = piece_d_essai(tmp_path, faux_murs=[TRAIT, [0.0, 2.5, 4.0, 2.5, "plein"], [0.0, 0.8, 4.0, 0.8, "tirets"]])
    calque = calque_des_passages(plan, tmp_path)
    assert [e.get("id") for e in calque] == ["cote_passage1", "cote_passage3"]


def test_le_svg_d_un_plan_sans_tirets_n_a_pas_de_calque_de_passages(tmp_path: Path):
    assert calque_des_passages(piece_d_essai(tmp_path, faux_murs=[[0.0, 1.5, 4.0, 1.5, "plein"]]), tmp_path) is None


def test_la_cote_d_un_couloir_marque_est_sa_partie_libre(tmp_path: Path):
    mesure = [1.0, 1.5, 4.0, 1.5]  # du milieu du meuble jusque dans le mur d'en face
    plan = piece_d_essai(tmp_path, mobilier=[MEUBLE], couloirs=[{"nom": "sans cote", "mesure": mesure}, {"nom": "avec cote", "cote": True, "mesure": mesure}])
    [(rang, debut, fin, nature)] = cotes_couloirs(plan)
    assert rang == 2 and nature == "mobilier"
    assert en_metres(*debut) == pytest.approx((1.2, 1.5), abs=1e-4)
    assert en_metres(*fin) == pytest.approx((3.9, 1.5), abs=1e-4)
    [ligne] = [ligne for ligne in controles(plan) if ligne.startswith("couloir avec cote")]
    assert "2.70 m" in ligne  # la cote dessinee est la largeur controlee


def test_un_couloir_dont_le_milieu_n_est_pas_libre_n_a_pas_de_cote(tmp_path: Path):
    plan = piece_d_essai(tmp_path, mobilier=[TOUT_COUVERT], couloirs=[{"nom": "couvert", "cote": True, "mesure": [0.0, 1.5, 4.0, 1.5]}])
    assert cotes_couloirs(plan) == []


def plan_de_travail(dossier: Path, **champs: object) -> Plan:
    return piece_d_essai(dossier, plans_de_travail=[{"id": "plan", "etiquette": "", "dimensions": "", "polygone": L, **champs}])


@pytest.mark.parametrize("point, debut, fin", [
    ([2.0, 0.8], (2.0, 1.1), (2.0, 0.5)),  # bras est : 60 cm, du nord au sud
    ([0.7, 2.0], (0.5, 2.0), (0.9, 2.0)),  # bras nord : 40 cm, d'ouest en est
])
def test_la_profondeur_est_la_plus_courte_traversee_par_le_point(point: list[float], debut: tuple, fin: tuple, tmp_path: Path):
    [(ident, a, b)] = cotes_profondeur(plan_de_travail(tmp_path, profondeur=point))
    assert ident == "plan"
    assert en_metres(*a) == pytest.approx(debut, abs=1e-4) and en_metres(*b) == pytest.approx(fin, abs=1e-4)


def test_un_point_de_profondeur_hors_du_plan_de_travail_arrete_le_programme(tmp_path: Path):
    with pytest.raises(SystemExit, match="plan de travail plan : le point de la cle profondeur"):
        cotes_profondeur(plan_de_travail(tmp_path, profondeur=[2.0, 2.0]))


def test_sans_la_cle_profondeur_pas_de_cote(tmp_path: Path):
    assert cotes_profondeur(plan_de_travail(tmp_path)) == []


def cote_interieure(dossier: Path, x_cloison: float, point: list[float], sens: str) -> tuple:
    """La cote interieure qui passe par le point, dans la piece coupee par une cloison de 7 cm a l'abscisse x_cloison."""
    plan = piece_d_essai(dossier, cloisons=[[x_cloison, 0.0, x_cloison, 3.0]], cotes_interieures=[{"point": point, "sens": sens}])
    [cote] = cotes_interieures(plan)
    return cote


@pytest.mark.parametrize("point, sens, debut, fin, longueur", [
    ([1.0, 1.5], "horizontale", (0.1, 1.5), (2.465, 1.5), 2.365),  # du mur a la cloison, de gauche a droite
    ([3.0, 1.5], "horizontale", (2.535, 1.5), (3.9, 1.5), 1.365),  # de la cloison au mur
    ([1.0, 1.5], "verticale", (1.0, 2.9), (1.0, 0.1), 2.8),  # de haut en bas
])
def test_une_cote_interieure_va_d_une_face_de_mur_a_l_autre(point: list[float], sens: str, debut: tuple, fin: tuple, longueur: float, tmp_path: Path):
    a, b, obtenu, longueur_m = cote_interieure(tmp_path, 2.5, point, sens)
    assert obtenu == sens
    assert en_metres(*a) == pytest.approx(debut, abs=1e-4) and en_metres(*b) == pytest.approx(fin, abs=1e-4)
    assert longueur_m == pytest.approx(longueur, abs=1e-4)


def test_une_cote_interieure_est_arrondie_au_dixieme_de_mm(tmp_path: Path):
    # 1,6 - 0,035 - 0,1 = 1,465 m ; la distance entre les faces dessinees, 1,4649994 m, s'ecrirait 1,46
    *_, longueur_m = cote_interieure(tmp_path, 1.6, [0.5, 1.5], "horizontale")
    assert f"{longueur_m:.2f}" == "1.47"


def test_une_cote_interieure_dont_le_point_est_dans_un_mur_arrete_le_programme(tmp_path: Path):
    with pytest.raises(SystemExit, match="cote interieure 1 : le point tombe dans un mur"):
        cote_interieure(tmp_path, 2.5, [2.48, 1.5], "horizontale")  # dans la cloison, pres de sa face


def test_une_cote_interieure_de_sens_inconnu_arrete_le_programme(tmp_path: Path):
    with pytest.raises(SystemExit, match="sens 'oblique' inconnu"):
        cote_interieure(tmp_path, 2.5, [1.0, 1.5], "oblique")
