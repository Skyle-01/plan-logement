"""Tests du calque electricite (cle electricite) : symboles, etiquettes et liens dessines.

Lancer : <python du venv> -m pytest
"""
import pytest

from plan_logement.donnees.axes import px_x, px_y, resoudre
from plan_logement.modele.plan import GENRES_ELECTRIQUES, Symbole
from plan_logement.rendu.habillage import symbole_el
from plan_logement.rendu.plan_svg import electricite_numerotee_els, se_chevauchent
from plan_logement.rendu.svg import (
    ELEC_COL,
    ELEC_EXISTANT_COL,
    ELEC_ICONES,
    commande_el,
    electricite_el,
)


def test_un_symbole_est_ecrit_avec_son_id():
    svg = electricite_el("prise", "essai", px_x(1.0), px_y(1.0))
    assert svg.startswith('<g id="electricite_essai">') and "<circle" not in svg and "lucide" not in svg and "<path" in svg


def test_le_rendu_a_une_icone_pour_chaque_genre_et_pas_plus():
    assert set(ELEC_ICONES) == {*GENRES_ELECTRIQUES, "fixe"}


def test_un_point_lumineux_porte_la_lettre_de_son_type_puis_son_numero_puis_son_nombre():
    assert ">F1</text>" in electricite_el("fixe", "essai", 0.0, 0.0, rang=1)
    assert ">A2</text>" in electricite_el("applique", "essai", 0.0, 0.0, rang=2)
    assert ">S3 x4</text>" in electricite_el("spot", "essai", 0.0, 0.0, 4, rang=3)


def test_une_prise_et_un_interrupteur_portent_leur_numero_pas_le_tableau():
    assert ">P7</text>" in electricite_el("prise", "essai", 0.0, 0.0, rang=7)
    assert ">I2</text>" in electricite_el("interrupteur", "essai", 0.0, 0.0, rang=2)
    assert "<text" not in electricite_el("tableau", "essai", 0.0, 0.0, rang=1)


def test_chaque_genre_est_numerote_dans_l_ordre_de_la_liste():
    symboles = [Symbole("prise", "p1", 4.0, 4.0), Symbole("spot", "s1", 2.0, 2.0), Symbole("prise", "p2", 5.0, 5.0, 2),
                Symbole("spot", "s2", 2.5, 2.0), Symbole("fixe", "f1", 3.0, 3.0)]
    svg = "".join(electricite_numerotee_els(symboles))
    for etiquette in (">P1</text>", ">P2 x2</text>", ">S1</text>", ">S2</text>", ">F1</text>"):
        assert etiquette in svg


def test_une_etiquette_quitte_la_droite_de_son_icone_quand_elle_recouvre_l_icone_voisine():
    seule, = electricite_numerotee_els([Symbole("prise", "p1", 0.0, 0.0)])
    voisines = electricite_numerotee_els([Symbole("prise", "p1", 0.0, 0.0), Symbole("prise", "p2", 6.4, 0.0)])
    assert "text-anchor:start" in seule
    assert "text-anchor:end" in voisines[0]  # p2 est a droite : l'etiquette de p1 passe a gauche
    assert "text-anchor:start" in voisines[1]  # rien a droite de p2


def test_une_rangee_de_prises_serrees_garde_toutes_ses_etiquettes():
    svg = "".join(electricite_numerotee_els([Symbole("prise", f"p{i}", 6.4 * i, 0.0) for i in range(4)]))
    assert all(f">P{i}</text>" in svg for i in range(1, 5))


def test_un_lien_sans_obstacle_sur_son_trajet_est_droit_et_un_lien_qui_passe_sur_un_symbole_s_ecarte_en_arc():
    assert commande_el((0.0, 0.0), (20.0, 0.0)).startswith("<line")
    assert commande_el((0.0, 0.0), (20.0, 0.0), [(10.0, 20.0)]).startswith("<line")
    arc = commande_el((0.0, 0.0), (20.0, 0.0), [(10.0, 0.0)])
    assert arc.startswith("<path") and " Q " in arc and "stroke-dasharray" in arc


def test_deux_boites_qui_se_touchent_par_un_bord_ne_se_recouvrent_pas():
    assert not se_chevauchent((0.0, 0.0, 1.0, 1.0), (1.0, 0.0, 2.0, 1.0))
    assert se_chevauchent((0.0, 0.0, 1.0, 1.0), (0.5, 0.5, 2.0, 2.0))


def test_les_luminaires_fixes_sont_convertis_en_px():
    resolu, _, _ = resoudre({"luminaires_fixes": [["essai", 1.0, 2.0]]}, {"x": {}, "y": {}})
    assert resolu["luminaires_fixes"] == [["essai", pytest.approx(px_x(1.0), abs=1e-3), pytest.approx(px_y(2.0), abs=1e-3)]]


def test_un_lien_de_commande_est_un_trait_en_tirets_entre_les_deux_points():
    svg = commande_el((1.0, 2.0), (3.5, 4.0))
    assert svg.startswith("<line") and 'x1="1" y1="2" x2="3.5" y2="4"' in svg and "stroke-dasharray" in svg and "stroke:#a07800" in svg


def test_le_nombre_de_prises_est_ecrit_au_dela_de_un():
    assert "<text" not in electricite_el("prise", "essai", 0.0, 0.0) and "<text" not in electricite_el("prise", "essai", 0.0, 0.0, 1)
    assert ">x3</text>" in electricite_el("prise", "essai", 0.0, 0.0, 3)


def test_le_symbole_est_rempli():
    assert "fill:#a07800" in electricite_el("tableau", "essai", 0.0, 0.0)


def test_l_interrupteur_est_dessine_en_trait_seul():
    svg = electricite_el("interrupteur", "essai", 0.0, 0.0)
    assert svg.startswith('<g id="electricite_essai">') and "fill:none;stroke:#a07800" in svg and "<rect" in svg


def test_un_symbole_existant_prend_la_couleur_demandee_pour_son_icone_et_son_etiquette():
    svg = electricite_el("prise", "essai", 0.0, 0.0, rang=2, col=ELEC_EXISTANT_COL)
    assert svg.count(ELEC_EXISTANT_COL) >= 2 and ELEC_COL not in svg  # le trait ou le remplissage, et le texte
    assert f"fill:{ELEC_EXISTANT_COL};stroke:#ffffff" in svg
    sans_couleur = electricite_el("prise", "essai", 0.0, 0.0, rang=2)
    assert "#a07800" in sans_couleur and ELEC_EXISTANT_COL not in sans_couleur


def test_seules_les_prises_existantes_sont_dessinees_de_la_couleur_des_prises_existantes():
    p1, p2 = electricite_numerotee_els([Symbole("prise", "p1", 0.0, 0.0), Symbole("prise", "p2", 30.0, 0.0)], {"p1"})
    assert ELEC_EXISTANT_COL in p1 and ELEC_COL not in p1
    assert ELEC_COL in p2 and ELEC_EXISTANT_COL not in p2


def test_le_symbole_de_la_legende_de_prise_existante_porte_les_deux_couleurs():
    svg = symbole_el("prise_existante", 0.0, 0.0)
    assert ELEC_EXISTANT_COL in svg and ELEC_COL in svg


def test_le_nombre_d_une_entree_du_json_est_garde_par_la_conversion_en_px():
    resolu, _, _ = resoudre({"electricite": [["prise", "essai", 1.0, 1.0, 2], ["tableau", "autre", 1.0, 1.0]]}, {"x": {}, "y": {}})
    assert resolu["electricite"] == [["prise", "essai", px_x(1.0), px_y(1.0), 2], ["tableau", "autre", px_x(1.0), px_y(1.0)]]
