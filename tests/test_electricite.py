"""Tests du calque electricite (cle electricite) : symboles lus, etiquettes et liens dessines, commandes, prises existantes et legende.

Lancer : <python du venv> -m pytest
"""
import json
from pathlib import Path

import pytest

from depot import ecrire_json, piece_d_essai
from plan_logement.donnees.axes import px_x, px_y, resoudre
from plan_logement.donnees.chargement import charger
from plan_logement.modele.plan import GENRES_ELECTRIQUES, Plan, Symbole
from plan_logement.rendu.habillage import legende, symbole_el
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


def test_un_genre_inconnu_arrete_le_programme_a_la_construction_du_plan(tmp_path: Path):
    with pytest.raises(SystemExit, match="electricite essai : genre 'lampe' inconnu"):
        piece_d_essai(tmp_path, electricite=[["lampe", "essai", 1.0, 1.0]])


def test_un_bouton_de_volet_est_un_genre_dessine_comme_un_interrupteur_avec_la_lettre_v(tmp_path: Path):
    assert piece_d_essai(tmp_path, electricite=[["volet", "essai", 1.0, 1.0]]).electricite[0].genre == "volet"
    svg = electricite_el("volet", "essai", 0.0, 0.0, rang=3)
    assert ">V3</text>" in svg and "fill:none;stroke:#a07800" in svg and "<rect" in svg


def piece_avec_commandes(dossier: Path, commandes: dict) -> Plan:
    """Un interrupteur, une prise, un spot, une applique et un luminaire fixe, relies par la cle commandes."""
    electricite = [["interrupteur", "inter", 0.1, 1.0], ["spot", "spot1", 1.0, 1.0], ["applique", "applique1", 2.0, 2.9], ["prise", "prise1", 3.9, 1.0]]
    return piece_d_essai(dossier, electricite=electricite, luminaires_fixes=[["fixe1", 3.0, 1.5]], commandes=commandes)


def test_les_commandes_sont_lues_en_paires_interrupteur_lampe_dans_l_ordre(tmp_path: Path):
    plan = piece_avec_commandes(tmp_path, {"inter": ["spot1", "fixe1", "applique1"]})
    assert plan.commandes == [("inter", "spot1"), ("inter", "fixe1"), ("inter", "applique1")]


@pytest.mark.parametrize("commandes, message", [
    ({"absent": ["spot1"]}, "commandes : interrupteur 'absent' inconnu"),
    ({"prise1": ["spot1"]}, "commandes : interrupteur 'prise1' inconnu"),
    ({"inter": ["absente"]}, "commandes : lampe 'absente' de l'interrupteur 'inter' inconnue"),
    ({"inter": ["prise1"]}, "commandes : lampe 'prise1' de l'interrupteur 'inter' inconnue"),
], ids=["interrupteur absent", "interrupteur d'un autre genre", "lampe absente", "lampe d'un autre genre"])
def test_une_commande_avec_un_id_inconnu_arrete_le_programme(commandes: dict, message: str, tmp_path: Path):
    with pytest.raises(SystemExit, match=message):
        piece_avec_commandes(tmp_path, commandes)


def plan_avec_base(dossier: Path, electricite: list, base: list) -> Plan:
    """La piece d'essai avec la cle electricite donnee, derivee d'une base (base.json) : la meme piece avec la sienne."""
    piece_d_essai(dossier, electricite=base)
    (dossier / "essai.json").replace(dossier / "base.json")
    return piece_d_essai(dossier, base="base.json", electricite=electricite)


@pytest.mark.parametrize("ecart_m, existante", [(0.0, True), (0.049, True), (0.06, False)])
def test_une_prise_a_5_cm_ou_moins_d_une_prise_de_la_base_est_existante(ecart_m: float, existante: bool, tmp_path: Path):
    plan = plan_avec_base(tmp_path, [["prise", "a", 1.0 + ecart_m, 0.1]], [["prise", "p", 1.0, 0.1]])
    assert plan.prises_existantes == ({"a"} if existante else set())


@pytest.mark.parametrize("genre, genre_base", [("interrupteur", "prise"), ("prise", "interrupteur")])
def test_seul_le_genre_prise_compte_pour_une_prise_existante_des_deux_cotes(genre: str, genre_base: str, tmp_path: Path):
    assert plan_avec_base(tmp_path, [[genre, "a", 1.0, 0.1]], [[genre_base, "p", 1.0, 0.1]]).prises_existantes == set()


@pytest.mark.parametrize("nombre, nombre_base", [(3, 1), (1, 2)])
def test_le_nombre_ne_compte_pas_pour_une_prise_existante(nombre: int, nombre_base: int, tmp_path: Path):
    plan = plan_avec_base(tmp_path, [["prise", "a", 1.0, 0.1, nombre]], [["prise", "p", 1.0, 0.1, nombre_base]])
    assert plan.prises_existantes == {"a"}


def test_un_plan_sans_base_n_a_aucune_prise_existante(tmp_path: Path):
    assert piece_d_essai(tmp_path, electricite=[["prise", "a", 1.0, 0.1]]).prises_existantes == set()


@pytest.mark.parametrize("base", [[["prise", "p", 1.0, 0.1]], []], ids=["base avec une prise", "base sans electricite"])
def test_un_plan_derive_porte_l_electricite_de_sa_base_meme_quand_il_redefinit_la_sienne(base: list, tmp_path: Path):
    plan_avec_base(tmp_path, [["prise", "a", 3.0, 0.1]], base)
    if not base:  # la base n'a pas la cle du tout
        contenu = json.loads((tmp_path / "base.json").read_text(encoding="utf-8"))
        del contenu["electricite"]
        ecrire_json(tmp_path / "base.json", contenu)
    attendu = charger(tmp_path / "base.json").get("electricite", [])
    assert [e[1] for e in attendu] == [e[1] for e in base]
    assert charger(tmp_path / "essai.json")["electricite_base"] == attendu


def test_un_plan_sans_base_n_a_pas_de_cle_electricite_base(tmp_path: Path):
    piece_d_essai(tmp_path, electricite=[["prise", "a", 1.0, 0.1]])
    assert "electricite_base" not in charger(tmp_path / "essai.json")


def entrees_de_legende(dossier: Path, calques: list[str] | None = None, **cles: object) -> list[tuple[str, str]]:
    """La legende de la piece d'essai avec les cles donnees."""
    return legende(piece_d_essai(dossier, **cles), avec_terrasse=False, calques=calques)


def test_la_legende_donne_les_lettres_des_seuls_types_de_points_lumineux_dessines(tmp_path: Path):
    assert "luminaire" not in dict(entrees_de_legende(tmp_path, electricite=[["prise", "a", 1.0, 0.1]]))
    fixe_et_spot = entrees_de_legende(tmp_path, electricite=[["spot", "s", 1.0, 1.0]], luminaires_fixes=[["f", 2.0, 1.0]])
    assert dict(fixe_et_spot)["luminaire"] == "Point lumineux\nF fixe, S spot"
    applique = entrees_de_legende(tmp_path, electricite=[["applique", "a", 1.0, 0.1]])
    assert dict(applique)["luminaire"] == "Point lumineux\nA applique"


def test_la_legende_montre_le_lien_seulement_avec_des_commandes(tmp_path: Path):
    electricite = [["interrupteur", "i", 0.1, 1.0], ["spot", "s", 1.0, 1.0]]
    avec = entrees_de_legende(tmp_path, electricite=electricite, commandes={"i": ["s"]})
    assert ("commande", "Lien interrupteur - lampe") in avec
    assert "commande" not in dict(entrees_de_legende(tmp_path, electricite=electricite))


@pytest.mark.parametrize("calques, attendues", [
    (None, True), (["murs", "electricite"], True), (["murs", "cloisons"], False),
], ids=["sans vue", "vue avec le calque", "vue sans le calque"])
def test_les_entrees_electriques_de_la_legende_suivent_le_calque_electricite_de_la_vue(calques: list[str] | None, attendues: bool, tmp_path: Path):
    electricite = [["prise", "p", 3.9, 1.0], ["interrupteur", "i", 0.1, 1.0], ["spot", "s", 1.0, 1.0]]
    genres = set(dict(entrees_de_legende(tmp_path, calques, electricite=electricite, commandes={"i": ["s"]})))
    electriques = {"electricite", "interrupteur", "luminaire", "commande"}
    assert genres & electriques == (electriques if attendues else set())


@pytest.mark.parametrize("genres, texte", [
    (["interrupteur"], "Interrupteur"),
    (["interrupteur", "volet"], "Interrupteur (I)\nvolet (V)"),
    (["volet"], "Interrupteur (I)\nvolet (V)"),
    (["prise"], None),
])
def test_l_entree_de_l_interrupteur_n_est_listee_que_s_il_est_dessine_et_nomme_le_volet_avec_un_volet(genres: list[str], texte: str | None, tmp_path: Path):
    electricite = [[genre, f"e{i}", 0.1, 1.0 + i] for i, genre in enumerate(genres)]
    entrees = dict(entrees_de_legende(tmp_path, electricite=electricite))
    assert entrees.get("interrupteur") == texte
    assert ("electricite" in entrees) == ("prise" in genres)  # l'entree des prises ne vient pas d'un interrupteur


def test_la_legende_remplace_l_entree_des_prises_a_la_meme_place_quand_une_prise_existe_deja(tmp_path: Path):
    base = [["prise", "p", 1.0, 0.1]]
    # l'interrupteur vient apres les prises dans la legende : sa presence verifie que la place est gardee
    inter = ["interrupteur", "i", 0.1, 1.0]
    nouvelle = legende(plan_avec_base(tmp_path, [["prise", "a", 3.0, 0.1], inter], base), avec_terrasse=False, calques=None)
    gardee = legende(plan_avec_base(tmp_path, [["prise", "a", 1.0, 0.1], inter], base), avec_terrasse=False, calques=None)
    assert ("electricite", "Prise, tableau électrique") in nouvelle
    assert gardee == [("prise_existante", "Prise existante / nouvelle\ntableau électrique") if genre == "electricite" else (genre, texte) for genre, texte in nouvelle]


@pytest.mark.parametrize("calques, listee", [(["murs", "electricite"], True), (["murs", "cloisons"], False)])
def test_l_entree_de_prise_existante_suit_le_filtre_par_calque_de_la_vue(calques: list[str], listee: bool, tmp_path: Path):
    plan = plan_avec_base(tmp_path, [["prise", "a", 1.0, 0.1]], [["prise", "p", 1.0, 0.1]])
    genres = dict(legende(plan, avec_terrasse=False, calques=calques))
    assert ("prise_existante" in genres) == listee
