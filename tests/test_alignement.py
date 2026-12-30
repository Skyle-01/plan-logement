"""Tests des axes nommes : lecture d'une coordonnee, controle des quasi-alignements et lecture d'un JSON rattache aux axes.

Lancer : <python du venv> -m pytest
"""

import pytest

from plan_logement.donnees.axes import (
    ECHELLE_PX_PAR_M,
    X0_PX,
    Y0_PX,
    alignements,
    quasi_alignements,
    resoudre,
    valeur_m,
)

AXES = {"x": {"gauche": 0.0, "C1": 6.500}, "y": {"bas": 0.0, "C2": 3.400}}


def test_valeur_m_nombre_axe_et_decalage():
    assert valeur_m(1.5, AXES["x"], "test") == 1.5
    assert valeur_m("C1", AXES["x"], "test") == 6.500
    assert valeur_m("C1+0.035", AXES["x"], "test") == pytest.approx(6.535)
    assert valeur_m("C1-0.035", AXES["x"], "test") == pytest.approx(6.465)


def test_valeur_m_axe_inconnu_arrete_le_programme():
    with pytest.raises(SystemExit):
        valeur_m("C99", AXES["x"], "test")
    with pytest.raises(SystemExit):
        valeur_m("C2", AXES["x"], "test")  # C2 est un axe en y, pas en x


def test_deux_valeurs_a_30_mm_donnent_un_avertissement():
    messages = quasi_alignements([("C4 fin", 5.720), ("contour 1", 5.750)], "x")
    assert len(messages) == 1
    assert "C4 fin" in messages[0] and "contour 1" in messages[0] and "30 mm" in messages[0]


def test_valeurs_egales_ou_eloignees_sans_avertissement():
    assert quasi_alignements([("a", 6.500), ("b", 6.500)], "x") == []  # alignees
    assert quasi_alignements([("a", 6.500), ("b", 6.580)], "x") == []  # 80 mm : deux murs differents


def test_coordonnee_rattachee_a_un_axe_jamais_comparee():
    _, libres, utilises = resoudre({"cloisons": [["C1+0.030", 0.0, 6.500, 1.0]]}, AXES)  # x1 decale volontairement de 30 mm : rattache, donc pas comparee
    assert alignements({"axes": AXES, "libres": libres, "utilises": utilises}) == []
    _, libres, utilises = resoudre({"cloisons": [[6.530, 0.0, 6.500, 1.0]]}, AXES)  # le meme point tape comme un nombre : avertissement
    assert len(alignements({"axes": AXES, "libres": libres, "utilises": utilises})) > 0


def test_alignements_sur_un_json_charge():
    donnees = {"axes": {"x": {"C1": 6.500}, "y": {}}, "utilises": {("cloisons", "x", "C1")}, "libres": [("cloisons", "C4 fin", "x", 6.476), ("cloisons", "C3 debut", "y", 1.0)]}
    messages = alignements(donnees)
    assert len(messages) == 1 and "l'axe C1" in messages[0] and "C4 fin" in messages[0]


def test_resoudre_convertit_en_px_et_releve_les_libres():
    donnees = {"cloisons": [["C1", 0.0, "C1", "C2", "C3"]]}
    resolu, libres, _ = resoudre(donnees, AXES)
    x, y1, _x2, y2, numero = resolu["cloisons"][0]
    assert x == pytest.approx(X0_PX + 6.500 * ECHELLE_PX_PAR_M, abs=1e-3)
    assert y1 == pytest.approx(Y0_PX, abs=1e-3)  # y = 0 : l'axe bas
    assert y2 == pytest.approx(Y0_PX - 3.400 * ECHELLE_PX_PAR_M, abs=1e-3)  # y vers le nord : plus petit en px
    assert numero == "C3"
    assert [(d, v) for _, _, d, v in libres] == [("y", 0.0)]


def test_resoudre_convertit_le_point_d_une_cote_interieure():
    resolu, libres, _ = resoudre({"cotes_interieures": [{"point": ["C1+1", "C2"], "sens": "verticale"}]}, AXES)
    [cote] = resolu["cotes_interieures"]
    assert cote["sens"] == "verticale" and libres == []  # le point d'une cote n'est pas un bout de mur : il n'est pas compare aux axes
    assert cote["point"] == pytest.approx([X0_PX + 7.500 * ECHELLE_PX_PAR_M, Y0_PX - 3.400 * ECHELLE_PX_PAR_M], abs=1e-3)


def test_axe_non_utilise_pas_compare():
    donnees = {"axes": {"x": {"C1": 6.500, "C7": 6.526}, "y": {}}, "utilises": {("cloisons", "x", "C1")}, "libres": []}
    assert alignements(donnees) == []  # C7 n'est utilise par aucun mur du plan (par exemple un mur du plan de base remplace)
