"""Tests du calque plomberie (cles arrivees_eau et tuyaux) : lecture, elements dessines, traversees, arrivees a condamner, legende et calque.

Lancer : <python du venv> -m pytest
"""
from pathlib import Path

import pytest

from depot import piece_d_essai
from plan_logement.modele.plan import arrivees_condamnees, traversees
from plan_logement.rendu.habillage import legende_plomberie
from plan_logement.rendu.plan_svg import ecrire_svg
from plan_logement.rendu.svg import (
    EAU_COULEURS,
    TUYAU_COULEURS,
    arrivee_eau_el,
    diametre_mm,
    tuyau_el,
)
from plan_logement.rendu.volumes import en_metres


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


def tuyau(ident: str, genre: str, *points: list[float], **champs: object) -> dict:
    """Un objet de la cle tuyaux ; une alimentation sans champs n'a pas de diametre."""
    return {"id": ident, "type": genre, "points": list(points), **champs}


def test_une_alimentation_demande_un_diametre(tmp_path: Path):
    with pytest.raises(SystemExit, match=r"tuyaux essai : diametre_m \(en m\) obligatoire"):
        piece_d_essai(tmp_path, tuyaux=[tuyau("essai", "froide", [1, 1], [3, 1])])
    plan = piece_d_essai(tmp_path, tuyaux=[tuyau("essai", "froide", [1, 1], [3, 1], diametre_m=0.016)])
    assert plan.tuyaux[0][3] == 0.016


def test_une_evacuation_avec_un_diametre_arrete_le_programme(tmp_path: Path):
    with pytest.raises(SystemExit, match="tuyaux essai : pas de diametre_m pour une evacuation"):
        piece_d_essai(tmp_path, evacuations=[["ev", 3, 1, 0.1]], tuyaux=[tuyau("essai", "evacuation", [1, 1], [3, 1], diametre_m=0.1)])


@pytest.mark.parametrize("evacuations", [[], [["ev", 3.02, 1, 0.1]]], ids=["aucun repere", "repere a 2 cm"])
def test_une_evacuation_qui_ne_finit_sur_aucun_repere_arrete_le_programme(evacuations: list, tmp_path: Path):
    with pytest.raises(SystemExit, match="tuyaux essai : l'evacuation ne finit sur aucun repere"):
        piece_d_essai(tmp_path, evacuations=evacuations, tuyaux=[tuyau("essai", "evacuation", [1, 1], [3, 1])])


def test_une_evacuation_prend_le_diametre_du_repere_sur_lequel_elle_finit(tmp_path: Path):
    plan = piece_d_essai(tmp_path, evacuations=[["petite", 3, 1, 0.04], ["grande", 3, 2, 0.1]],
                         tuyaux=[tuyau("a", "evacuation", [1, 1], [3, 1]), tuyau("b", "evacuation", [1, 2], [3.009, 2])])
    assert [diametre for _, _, _, diametre in plan.tuyaux] == [0.04, 0.1]


@pytest.mark.parametrize("sortie", [[], ["plafond"]], ids=["absente", "inconnue"])
def test_une_arrivee_sans_sortie_connue_arrete_le_programme(sortie: list[str], tmp_path: Path):
    with pytest.raises(SystemExit, match="arrivees_eau essai : sortie"):
        piece_d_essai(tmp_path, arrivees_eau=[["essai", "froide", 1, 1, *sortie]])


@pytest.mark.parametrize("sortie", ["mur", "sol"])
def test_la_sortie_d_une_arrivee_est_lue(sortie: str, tmp_path: Path):
    assert piece_d_essai(tmp_path, arrivees_eau=[["essai", "froide", 1, 1, sortie]]).arrivees_eau[0][4] == sortie


def test_un_tuyau_qui_traverse_une_cloison_donne_le_mur_et_le_centre_de_la_traversee(tmp_path: Path):
    plan = piece_d_essai(tmp_path, cloisons=[[2, 0, 2, 3, "C1"]], tuyaux=[tuyau("essai", "froide", [1, 1], [3, 1], diametre_m=0.016)])
    (ident, mur, centre), = traversees(plan)
    assert (ident, mur) == ("essai", "C1")
    assert en_metres(*centre) == pytest.approx((2.0, 1.0), abs=1e-3)


def test_un_tuyau_qui_s_arrete_sur_la_face_d_un_mur_ne_le_traverse_pas(tmp_path: Path):
    # cloison de 10 cm d'axe x = 2,5 m : sa face ouest est a 2,45 m
    plan = piece_d_essai(tmp_path, epaisseur_cloisons_m=0.1, cloisons=[[2.5, 0, 2.5, 3, "C1"]],
                         tuyaux=[tuyau("essai", "froide", [1, 1], [2.45, 1], diametre_m=0.016)])
    assert traversees(plan) == []


def test_les_arrivees_d_ou_ne_part_aucune_alimentation_sont_a_condamner(tmp_path: Path):
    plan = piece_d_essai(tmp_path, evacuations=[["ev", 3, 2, 0.1]],
                         arrivees_eau=[["servie", "froide", 1, 1, "mur"], ["libre", "chaude", 1, 2, "mur"]],
                         tuyaux=[tuyau("alim", "froide", [1, 1], [3, 1], diametre_m=0.016), tuyau("vidange", "evacuation", [1, 2], [3, 2])])
    assert arrivees_condamnees(plan) == ["libre"]  # l'evacuation qui part du meme point ne compte pas


def test_un_plan_sans_tuyau_n_a_aucune_arrivee_a_condamner(tmp_path: Path):
    assert arrivees_condamnees(piece_d_essai(tmp_path, arrivees_eau=[["essai", "froide", 1, 1, "mur"]])) == []


def test_la_legende_donne_le_diametre_des_alimentations_sous_leur_texte(tmp_path: Path):
    plan = piece_d_essai(tmp_path, evacuations=[["ev", 3, 2.5, 0.1]], tuyaux=[
        tuyau("f1", "froide", [1, 0.5], [3, 0.5], diametre_m=0.016),
        tuyau("f2", "froide", [1, 1], [3, 1], diametre_m=0.0125),
        tuyau("c1", "chaude", [1, 1.5], [3, 1.5], diametre_m=0.0125),
        tuyau("c2", "chaude", [1, 2], [3, 2], diametre_m=0.0125),
        tuyau("e", "evacuation", [1, 2.5], [3, 2.5])])
    textes = dict(legende_plomberie(plan))
    assert textes["froide"] == "Eau froide (arrivée, tuyau)\ntuyau Ø12,5 ou Ø16"
    assert textes["chaude"] == "Eau chaude (arrivée, tuyau)\ntuyau Ø12,5"
    assert textes["evacuation"] == "Évacuation (tuyau proposé)"


@pytest.mark.parametrize("cles, entree", [
    ({"cloisons": [[2, 0, 2, 3, "C1"]], "tuyaux": [tuyau("t", "froide", [1, 1], [3, 1], diametre_m=0.016)]}, "traversee"),
    ({"arrivees_eau": [["a", "froide", 1, 2, "mur"]], "tuyaux": [tuyau("t", "froide", [1, 1], [3, 1], diametre_m=0.016)]}, "arrivee_condamnee"),
    ({"arrivees_eau": [["a", "froide", 1, 1, "sol"]]}, "sortie_sol"),
], ids=["traversee", "arrivee condamnee", "sortie du sol"])
def test_la_legende_de_la_plomberie_ne_liste_une_marque_que_s_il_y_en_a(cles: dict, entree: str, tmp_path: Path):
    marques = {"traversee", "arrivee_condamnee", "sortie_sol"}
    assert marques & set(dict(legende_plomberie(piece_d_essai(tmp_path, **cles)))) == {entree}


def test_une_arrivee_qui_sort_d_un_mur_et_dont_part_un_tuyau_ne_demande_aucune_marque_en_legende(tmp_path: Path):
    plan = piece_d_essai(tmp_path, arrivees_eau=[["a", "froide", 1, 1, "mur"]], tuyaux=[tuyau("t", "froide", [1, 1], [3, 1], diametre_m=0.016)])
    assert not {"traversee", "arrivee_condamnee", "sortie_sol"} & set(dict(legende_plomberie(plan)))


def svg_de_la_piece(dossier: Path, vue: list[str] | None, **cles: object) -> str:
    """Le SVG, sans scan ni habillage, de la piece d'essai avec les cles donnees."""
    plan = piece_d_essai(dossier, pieces={"piece": {"nom": "Piece", "genre": "piece", "point": [2, 1.5]}}, **cles)
    ecrire_svg(plan, plan.nets(), dossier / "essai.svg", False, vue, [], 0.0, 0.0, [], [], dossier)
    return (dossier / "essai.svg").read_text(encoding="utf-8")


@pytest.mark.parametrize("vue, entete", [(None, 'id="plomberie" style="display:none"\n'), (["murs", "plomberie"], 'id="plomberie"\n')], ids=["sans vue", "vue qui le liste"])
def test_le_calque_plomberie_est_masque_sauf_dans_une_vue_qui_le_liste(vue: list[str] | None, entete: str, tmp_path: Path):
    assert entete in svg_de_la_piece(tmp_path, vue, arrivees_eau=[["essai", "froide", 1, 1, "mur"]])


def test_un_plan_sans_plomberie_n_a_pas_de_calque_plomberie(tmp_path: Path):
    assert 'id="plomberie"' not in svg_de_la_piece(tmp_path, None)
