"""Tests des valeurs relevees au metre laser : dans les tableaux des plans, une longueur de mur (Int.) est noire quand une mesure de donnees/releve-actuel.json
va des memes faces, dans le meme sens, et donne sa longueur a 1 cm pres ; une largeur de menuiserie est noire quand la cle menuiseries la donne a 1 cm pres.
Une longueur de mur coupe par une cloison est noire quand la somme de ses troncons mesures (cle troncons) la donne a 1 cm pres, un mur en biais quand une visee
le long du mur (cle le_long) la donne a 1 cm pres.
Sinon elles sont rouges, ou grises pour un mur de la cle non_mesurables ; les autres colonnes ne le sont jamais.

Lancer : <python du venv> -m pytest
"""

import pytest

from plan_logement.modele.releve import (
    MUR_CONFIRME,
    MUR_NON_MESURABLE,
    MUR_NON_RELEVE,
    ReleveLaser,
    largeur_relevee,
    longueurs_par_mur,
    longueurs_par_troncons,
    somme_relevee,
    statut_mur,
)


def test_somme_des_troncons():
    mesures = [{"id": "a", "mesure_m": 1.0}, {"id": "b", "mesure_m": 2.0, "dont_m": 0.5}]
    par_troncons = longueurs_par_troncons({"X": {"mesures": ["a", "b"], "plus_m": 0.07}}, mesures)
    assert par_troncons["X"] == pytest.approx(2.57)
    assert somme_relevee("X", 2.575, par_troncons)
    assert not somme_relevee("X", 2.60, par_troncons)
    assert not somme_relevee("Y", 2.57, par_troncons)


def test_une_visee_le_long_d_un_mur_s_ajoute_aux_troncons():
    releve = {"mesures": [{"id": "a", "mesure_m": 1.0}], "troncons": {"X": {"mesures": ["a"], "plus_m": 0.07}}, "le_long": {"B": {"mesure_m": 4.2}}}
    par_mur = longueurs_par_mur(releve)
    assert par_mur["X"] == pytest.approx(1.07)
    assert somme_relevee("B", 4.205, par_mur)
    assert not somme_relevee("B", 4.22, par_mur)


def test_troncons_avec_une_mesure_inconnue_arretent_le_programme():
    with pytest.raises(SystemExit, match="inconnue"):
        longueurs_par_troncons({"X": {"mesures": ["absente"], "plus_m": 0.0}}, [])


MUR = {"numero": "X", "debut": (0.0, 0.0), "fin": (100.0, 0.0), "interieur_m": 2.5}  # une entree de longueurs_murs, reduite aux cles que lit statut_mur


def test_un_mur_dont_une_mesure_ou_la_longueur_par_numero_donne_la_longueur_est_confirme():
    assert statut_mur(MUR, ReleveLaser([((0.0, 0.0), (100.0, 0.0), 2.5)], {}, {}, {})) == MUR_CONFIRME  # une mesure entre les memes faces
    assert statut_mur(MUR, ReleveLaser([], {"X": 2.5}, {}, {})) == MUR_CONFIRME  # somme de ses troncons, ou visee le long du mur
    assert statut_mur(MUR, ReleveLaser([], {"X": 2.5}, {"X": "raison"}, {})) == MUR_CONFIRME  # confirme : la cle non_mesurables ne compte plus


def test_un_mur_non_confirme_de_la_cle_non_mesurables_est_non_mesurable():
    assert statut_mur(MUR, ReleveLaser([], {}, {"X": "raison"}, {})) == MUR_NON_MESURABLE
    assert statut_mur(MUR, ReleveLaser([], {"X": 2.6}, {"X": "raison"}, {})) == MUR_NON_MESURABLE  # mesure a 10 cm du dessin : pas confirme


def test_un_mur_non_confirme_hors_de_la_cle_non_mesurables_est_non_releve():
    assert statut_mur(MUR, ReleveLaser([], {}, {}, {})) == MUR_NON_RELEVE
    assert statut_mur(MUR, ReleveLaser([((0.0, 0.0), (100.0, 0.0), 2.6)], {}, {"Y": "raison"}, {})) == MUR_NON_RELEVE  # la raison est celle d'un autre mur


def test_largeur_de_menuiserie():
    menuiseries = {"F1": {"largeur_m": 1.195}}
    assert largeur_relevee("F1", 1.20, menuiseries)
    assert not largeur_relevee("F1", 1.10, menuiseries)
    assert not largeur_relevee("F2", 0.50, menuiseries)
