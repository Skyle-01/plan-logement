"""Tests de la comparaison des murs du plan actuel et du plan futur (modele/travaux.py), sur des murs de synthese en px.

Lancer : <python du venv> -m pytest
"""
import math

import pytest

from plan_logement.modele.plan import Battant, Coulissante
from plan_logement.modele.travaux import (
    MurInterieur,
    Troncon,
    bilan,
    decouper,
    portes,
    recouvrement,
    soustraire,
    surface,
    unir,
)

TOL = 0.5  # px
EPAISSEUR = 2.0


def mur(nom: str, x1: float, y1: float, x2: float, y2: float, genre: str = "cloison") -> MurInterieur:
    return MurInterieur(nom, genre, (x1, y1), (x2, y2), EPAISSEUR, True)


def comparer(actuel: list[MurInterieur], futur: list[MurInterieur], portes_actuel: tuple = (), portes_futur: tuple = ()) -> list[Troncon]:
    return decouper({"actuel": actuel, "futur": futur}, {"actuel": list(portes_actuel), "futur": list(portes_futur)}, TOL)


def resume(troncons: list[Troncon]) -> list[tuple[str, str, float]]:
    """(nom du mur, statut, longueur) de chaque troncon."""
    return [(t.mur.nom, t.statut, round(math.dist(t.a, t.b), 3)) for t in troncons]


def test_recouvrement_de_deux_segments_paralleles():
    assert recouvrement((0, 0), (10, 0), (4, 0.3), (16, 0.3), TOL) == (4, 10)
    assert recouvrement((0, 0), (10, 0), (16, 0), (4, 0), TOL) == (4, 10)  # le sens du second segment ne compte pas


@pytest.mark.parametrize("c, d", [((4, 1), (16, 1)), ((5, 0), (5, 10)), ((10, 0), (20, 0))])
def test_pas_de_recouvrement_pour_un_segment_trop_loin_perpendiculaire_ou_qui_ne_fait_que_toucher(c, d):
    assert recouvrement((0, 0), (10, 0), c, d, TOL) is None


def test_unir_et_soustraire_des_intervalles():
    assert unir([(5, 8), (0, 2), (2, 3), (7, 9)]) == [(0, 3), (5, 9)]
    assert soustraire([(0, 10)], [(3, 6), (9, 12)]) == [(0, 3), (6, 9)]
    assert soustraire([(0, 10)], []) == [(0, 10)]


def test_un_mur_present_dans_les_deux_plans_est_conserve():
    assert resume(comparer([mur("A", 0, 0, 10, 0)], [mur("F", 0, 0, 10, 0)])) == [("A", "conserve", 10), ("F", "existant", 10)]


def test_un_mur_decale_de_moins_que_la_tolerance_est_le_meme():
    assert resume(comparer([mur("A", 0, 0, 10, 0)], [mur("F", 0, 0.3, 10, 0.3)])) == [("A", "conserve", 10), ("F", "existant", 10)]


def test_un_mur_decale_de_plus_que_la_tolerance_est_demoli_et_recree():
    assert resume(comparer([mur("A", 0, 0, 10, 0)], [mur("F", 0, 1, 10, 1)])) == [("A", "demolir", 10), ("F", "creer", 10)]


def test_un_recouvrement_partiel_coupe_les_deux_murs():
    troncons = comparer([mur("A", 0, 0, 10, 0)], [mur("F", 4, 0, 16, 0)])
    assert resume(troncons) == [("A", "demolir", 4), ("A", "conserve", 6), ("F", "creer", 6), ("F", "existant", 6)]
    a_demolir = troncons[0]
    assert (a_demolir.bout_a, a_demolir.bout_b) == (True, False)  # le bout du mur est carre, la coupe est plate
    assert surface(a_demolir).area == pytest.approx((4 + EPAISSEUR / 2) * EPAISSEUR)


def test_un_mur_perpendiculaire_qui_touche_n_est_pas_le_meme():
    assert resume(comparer([mur("A", 0, 0, 10, 0)], [mur("F", 5, 0, 5, 10)])) == [("A", "demolir", 10), ("F", "creer", 10)]


def test_un_ecart_plus_court_que_la_tolerance_le_long_de_l_axe_est_ignore():
    assert resume(comparer([mur("A", 0, 0, 10, 0)], [mur("F", 0, 0, 10.3, 0)])) == [("A", "conserve", 10), ("F", "existant", 10.3)]


def test_une_cloison_et_une_separation_sur_le_meme_axe_ne_sont_pas_le_meme_mur():
    futur = [mur("P", 0, 0, 10, 0, genre="separation")]
    assert resume(comparer([mur("A", 0, 0, 10, 0)], futur)) == [("A", "demolir", 10), ("P", "creer", 10)]


def test_une_porte_percee_dans_un_mur_conserve_est_un_troncon_a_demolir():
    troncons = comparer([mur("A", 0, 0, 10, 0)], [mur("F", 0, 0, 10, 0)], portes_futur=(((3, 0), (6, 0)),))
    assert resume(troncons) == [("A", "demolir", 3), ("A", "conserve", 3), ("A", "conserve", 4), ("F", "existant", 3), ("F", "existant", 4)]


def test_une_porte_supprimee_dans_un_mur_conserve_est_un_troncon_a_creer():
    troncons = comparer([mur("A", 0, 0, 10, 0)], [mur("F", 0, 0, 10, 0)], portes_actuel=(((3, 0), (6, 0)),))
    assert resume(troncons) == [("A", "conserve", 3), ("A", "conserve", 4), ("F", "creer", 3), ("F", "existant", 3), ("F", "existant", 4)]


def test_une_porte_gardee_dans_un_mur_conserve_ne_change_rien():
    porte = ((3, 0), (6, 0))
    troncons = comparer([mur("A", 0, 0, 10, 0)], [mur("F", 0, 0, 10, 0)], portes_actuel=(porte,), portes_futur=(porte,))
    assert resume(troncons) == [("A", "conserve", 3), ("A", "conserve", 4), ("F", "existant", 3), ("F", "existant", 4)]


def test_bilan_compte_les_murs_en_entier_et_en_partie():
    actuel = [mur("A1", 0, 0, 10, 0), mur("A2", 0, 5, 10, 5), mur("A3", 0, 9, 10, 9)]
    futur = [mur("F1", 4, 0, 16, 0), mur("F2", 0, 9, 10, 9), mur("F3", 20, 0, 20, 10)]
    assert bilan(comparer(actuel, futur)) == {"demolir": (["A2"], ["A1"]), "creer": (["F3"], ["F1"]), "conserve": (["A3"], ["A1"])}


def test_une_porte_est_conservee_quand_la_meme_existe_dans_les_deux_plans():
    gardee = Battant("a", "D4", (0, 0), (0, 8), "est", (0, 0))
    deposee = Battant("b", "D5", (30, 0), (30, 8), "est", (0, 0))
    retournee = Battant("c", "D7", (30, 0), (30, 8), "ouest", (0, 0))  # memes montants, autre sens : une autre porte
    coulissante = Coulissante("d", "D6", (50, 0), (50, 8), (0, 0))
    resultat = portes([gardee, deposee], [gardee._replace(id="e", numero="D8"), retournee, coulissante], TOL)
    assert [(statut, p.numero) for statut, p in resultat] == [("demolir", "D5"), ("conserve", "D8"), ("creer", "D7"), ("creer", "D6")]
