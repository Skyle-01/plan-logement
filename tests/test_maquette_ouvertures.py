"""Tests des ouvertures de la maquette 3D (rendu/maquette.py) : bandes vitrees et cadres de verriere, hauteurs des menuiseries, fenetres a vantail, plinthes,
chambranles, vantaux des portes, seuils et coffres de volets, sur la piece d'essai de 4 x 3 m.

Lancer : <python du venv> -m pytest
"""
from pathlib import Path

import pytest
from shapely.geometry import Point, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from depot import maquette_d_essai, piece_d_essai
from plan_logement.rendu.maquette import (
    CADRE_M,
    EPAISSEUR_CHAMBRANLE_M,
    EPAISSEUR_PLINTHE_M,
    EPAISSEUR_VANTAIL_M,
    EPAISSEUR_VANTAIL_PORTE_M,
    EPAISSEUR_VITRE_M,
    HAUTEUR_PLINTHE_M,
    JEU_PORTE_M,
    LARGEUR_CHAMBRANLE_M,
    PROFIL_VERRIERE_M,
    PROFONDEUR_CADRE_M,
    PROFONDEUR_VERRIERE_M,
    TRAVEE_VERRIERE_M,
    hauteurs_menuiseries,
)
from plan_logement.rendu.volumes import Objet
from test_formes import PLAFOND_M, boite, centres, hauteurs, verifier_boite


def a_plat(objet: Objet, z: float) -> BaseGeometry:
    """La surface (x, n en m) que couvrent les faces horizontales de l'objet a la hauteur z."""
    return unary_union([Polygon([(x, n) for x, n, _ in face]) for face in objet.faces if all(abs(sommet[2] - z) < 1e-6 for sommet in face)])


# --- bandes vitrees et cadres de verriere

# des murs qui partent du mur du nord (face interieure a n = 2,9) vers le sud, a l'abscisse X_MUR, jusqu'a n = BOUT_MUR
X_MUR = {"C1": 0.6, "C2": 1.2, "V1": 1.8, "V2": 2.4, "V3": 3.0}
BOUT_MUR = {"C1": 2.0, "C2": 2.0, "V1": 1.4, "V2": 0.8, "V3": 2.0}
BAS_BANDE = {"C1": 2.0, "V1": 1.0, "V2": 1.2}  # C2 et V3 n'ont pas de bande


@pytest.fixture(scope="module")
def vitrages(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Objet]:
    murs = {numero: [x, 3, x, BOUT_MUR[numero], numero] for numero, x in X_MUR.items()}
    return maquette_d_essai(tmp_path_factory.mktemp("vitrages"), epaisseur_verrieres_m=0.05, cloisons=[murs["C1"], murs["C2"]],
                            verrieres=[murs["V1"], murs["V2"], murs["V3"]], bandes_vitrees={numero: {"bas_m": bas} for numero, bas in BAS_BANDE.items()})


@pytest.mark.parametrize("numero", ["C1", "V1"])
def test_un_mur_a_bande_vitree_est_plein_sous_la_bande_et_vitre_jusqu_au_plafond(numero: str, vitrages: dict[str, Objet]):
    milieu, bas = Point(X_MUR[numero], (2.9 + BOUT_MUR[numero]) / 2), BAS_BANDE[numero]
    assert a_plat(vitrages["murs"], bas).contains(milieu) and not a_plat(vitrages["murs"], PLAFOND_M).contains(milieu)
    vitrage = vitrages[f"vitrage_{numero}"]
    assert vitrage.materiau == "verre_interieur" and hauteurs(vitrage) == {bas, PLAFOND_M}
    assert f"verriere_{numero}" not in vitrages  # pas de verre du sol au plafond en plus de la bande


def test_sans_bande_une_cloison_est_pleine_et_une_verriere_est_vitree_du_sol_au_plafond(vitrages: dict[str, Objet]):
    assert a_plat(vitrages["murs"], PLAFOND_M).contains(Point(X_MUR["C2"], 2.5)) and "vitrage_C2" not in vitrages
    assert hauteurs(vitrages["verriere_V3"]) == {0.0, PLAFOND_M} and "vitrage_V3" not in vitrages
    assert not a_plat(vitrages["murs"], PLAFOND_M).contains(Point(X_MUR["V3"], 2.5))  # pas de mur plein derriere son verre


@pytest.mark.parametrize("numero", ["V1", "V2"])  # vitres de 1,50 et 2,10 m : 3,75 travees de 40 cm arrondies a 4, 5,25 a 5
def test_le_cadre_noir_d_une_verriere_suit_sa_bande_vitree(numero: str, vitrages: dict[str, Objet]):
    x, bout, bas = X_MUR[numero], BOUT_MUR[numero], BAS_BANDE[numero]
    cadre = vitrages[f"cadre_{numero}"]
    assert cadre.materiau == "noir"
    travees = round((2.9 - bout) / TRAVEE_VERRIERE_M)
    assert len(cadre.faces) == (2 + 2 + travees - 1) * 8  # deux montants, deux traverses et un meneau entre deux travees (8 faces par pave)
    # sur la longueur de la vitre (de la face du mur du nord au bout de la verriere), centre sur l'axe
    verifier_boite(cadre.faces, (x - PROFONDEUR_VERRIERE_M / 2, x + PROFONDEUR_VERRIERE_M / 2), (bout, 2.9), (bas + 0.001, PLAFOND_M - 0.001))
    (n_min, n_max) = boite(cadre.faces[:8])[1]  # le premier pave est un montant
    assert n_max - n_min == pytest.approx(PROFIL_VERRIERE_M, abs=1e-3)


def test_seule_une_verriere_a_bande_vitree_a_un_cadre_noir(vitrages: dict[str, Objet]):
    assert {nom for nom in vitrages if nom.startswith("cadre_")} == {"cadre_V1", "cadre_V2"}


def test_une_bande_vitree_sur_un_mur_qui_n_est_ni_cloison_ni_verriere_arrete_le_programme(tmp_path: Path):
    with pytest.raises(SystemExit, match="bandes_vitrees : E4 n'est ni une cloison ni une verriere du plan"):
        piece_d_essai(tmp_path, bandes_vitrees={"E4": {"bas_m": 2.0}})


# --- hauteurs des menuiseries

FENETRE_ET_PORTE = {
    "fenetres": [{"numero": "F1", "debut": [1, 0], "fin": [2, 0]}],
    "portes_fixes": [{"id": "porte", "numero": "D1", "nom": "Porte", "debut": [1, 3], "fin": [1.8, 3], "gonds": "debut", "ouvre": "sud"}],
}


def test_les_hauteurs_viennent_du_releve_ou_des_hauteurs_donnees_dans_l_ordre_du_plan(tmp_path: Path):
    plan = piece_d_essai(tmp_path, **FENETRE_ET_PORTE)
    releve = [{"id": "F1", "allege_m": 0.95, "linteau_m": 2.15}, {"id": "D1", "largeur_m": 0.8}]  # la porte n'est mesuree qu'en largeur
    obtenu = hauteurs_menuiseries(plan, releve, {"D1": {"linteau_m": 2.04}})
    assert list(obtenu.items()) == [("F1", (0.95, 2.15)), ("D1", (0.0, 2.04))]  # sans allege, une porte part du sol
    assert hauteurs_menuiseries(plan, [{"id": "D1", "linteau_m": 2.02}], {"F1": {"allege_m": 1.0, "linteau_m": 2.1}})["D1"] == (0.0, 2.02)


@pytest.mark.parametrize("supposees, message", [
    ({"F1": {"linteau_m": 2.1}, "D1": {"linteau_m": 2.04}}, "donnee deux fois.*F1"),
    ({}, "menuiserie sans hauteur.*D1"),
    ({"D1": {"linteau_m": 2.04}, "D9": {"linteau_m": 2.04}}, "numero inconnu du plan : D9"),
])
def test_des_hauteurs_de_menuiserie_en_double_manquantes_ou_inconnues_arretent_le_programme(supposees: dict, message: str, tmp_path: Path):
    plan = piece_d_essai(tmp_path, **FENETRE_ET_PORTE)
    with pytest.raises(SystemExit, match=message):
        hauteurs_menuiseries(plan, [{"id": "F1", "allege_m": 0.95, "linteau_m": 2.15}, {"id": "D1", "largeur_m": 0.8}], supposees)  # D1 mesuree en largeur seule


# --- fenetres a vantail

DEBUT, FIN, LARGEUR_VANTAIL = 0.9, 2.1, 0.7  # la fenetre, dans le mur du sud (axe a n = 0), et son vantail
ALLEGE, LINTEAU = 1.0, 2.1


def fenetre(dossier: Path, **ouvrant: object) -> dict[str, Objet]:
    """Les objets de la fenetre F1, avec ce vantail."""
    objets = maquette_d_essai(dossier, fenetres=[{"numero": "F1", "debut": [DEBUT, 0], "fin": [FIN, 0]}], ouvrants_fenetres={"F1": ouvrant},
                              hauteurs_menuiseries={"F1": {"allege_m": ALLEGE, "linteau_m": LINTEAU}})
    return {nom: objet for nom, objet in objets.items() if "_F1" in nom}


@pytest.mark.parametrize("gonds", ["debut", "fin"])
def test_une_fenetre_a_partie_fixe_a_un_cadre_un_verre_fixe_et_un_vantail_ouvert_et_ferme(gonds: str, tmp_path: Path):
    def cote(a: float, b: float) -> tuple[float, float]:
        """L'intervalle [a, b] compte depuis le bout des gonds, en x."""
        return (DEBUT + a, DEBUT + b) if gonds == "debut" else (FIN - b, FIN - a)

    objets = fenetre(tmp_path, gonds=gonds, largeur_m=LARGEUR_VANTAIL)
    assert {nom: objet.materiau for nom, objet in objets.items()} == {
        "dormant_F1": "menuiserie", "vitre_F1": "verre", "vantail_F1": "menuiserie", "vantail_F1_vitre": "verre",
        "vantail_F1_ferme": "menuiserie", "vantail_F1_vitre_ferme": "verre"}
    dormant, profondeur = objets["dormant_F1"], PROFONDEUR_CADRE_M / 2
    verifier_boite(dormant.faces, (DEBUT, FIN), (-profondeur, profondeur), (ALLEGE, LINTEAU))
    assert centres(dormant)[-1][0] == pytest.approx(sum(cote(LARGEUR_VANTAIL, LARGEUR_VANTAIL)) / 2, abs=1e-3)  # le meneau, au bord du vantail
    entre_traverses = (ALLEGE + CADRE_M, LINTEAU - CADRE_M)
    longueur = FIN - DEBUT
    verifier_boite(objets["vitre_F1"].faces, cote(LARGEUR_VANTAIL + CADRE_M / 2, longueur - CADRE_M), (-EPAISSEUR_VITRE_M, EPAISSEUR_VITRE_M), entre_traverses)
    # ouvert a angle droit dans la piece (n > 0), jusqu'a sa largeur depuis l'axe du mur, sans entrer dans le mur
    verifier_boite(objets["vantail_F1"].faces, cote(CADRE_M, CADRE_M + EPAISSEUR_VANTAIL_M), (profondeur, LARGEUR_VANTAIL), entre_traverses)
    verifier_boite(objets["vantail_F1_ferme"].faces, cote(CADRE_M, LARGEUR_VANTAIL - CADRE_M), (-EPAISSEUR_VANTAIL_M / 2, EPAISSEUR_VANTAIL_M / 2), entre_traverses)


def test_une_fenetre_sans_partie_fixe_n_a_ni_verre_fixe_ni_meneau(tmp_path: Path):
    objets = fenetre(tmp_path, gonds="debut")
    assert list(objets) == ["dormant_F1", "vantail_F1", "vantail_F1_vitre", "vantail_F1_ferme", "vantail_F1_vitre_ferme"]
    assert len(objets["dormant_F1"].faces) == 4 * 8  # deux montants et deux traverses


# --- portes, plinthes, seuils et coffres

# une cloison (C1, x = 2) separe la piece a, en parquet, de la piece b, carrelee. D1 : porte dans la cloison ; D4 : porte coulissante dans la cloison ;
# D2 : porte pleine dans le mur du nord (axe a n = 3) ; D3 : porte-fenetre a deux vantaux a cote ; F1 : fenetre dans le mur du sud
EPAISSEUR_C1 = 0.07
FACE_OUEST, FACE_EST = 2 - EPAISSEUR_C1 / 2, 2 + EPAISSEUR_C1 / 2  # les faces de C1
D1_SUD, D1_NORD, LINTEAU_D1 = 1.4, 2.2, 2.04
ALLEGE_D3, LINTEAU_D3 = 0.1, 2.15
COFFRE = {"menuiseries": ["D3", "F1"], "saillie_m": 0.15, "hauteur_m": 0.23, "debord_m": 0.05, "debords_m": {"F1": [0.02, 0.04]}}


@pytest.fixture(scope="module")
def logement(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Objet]:
    return maquette_d_essai(
        tmp_path_factory.mktemp("portes"),
        cloisons=[[2, 3, 2, 0, "C1"]],
        pieces={"a": {"nom": "A", "genre": "piece", "point": [1, 1.5]}, "b": {"nom": "B", "genre": "piece", "point": [3, 1.5]}},
        sols_carrelage=["b"],
        fenetres=[{"numero": "F1", "debut": [0.4, 0], "fin": [1.6, 0]}],
        portes=[{"id": "d1", "numero": "D1", "charniere": [2, D1_SUD], "autre": [2, D1_NORD], "ouvre": "est"}],
        portes_coulissantes=[{"id": "d4", "numero": "D4", "debut": [2, 0.3], "fin": [2, 1.0]}],
        portes_fixes=[{"id": "d2", "numero": "D2", "nom": "Porte", "debut": [0.5, 3], "fin": [1.4, 3], "gonds": "debut", "ouvre": "sud"},
                      {"id": "d3", "numero": "D3", "nom": "Porte-fenetre", "debut": [2.4, 3], "fin": [3.6, 3], "gonds": "deux", "ouvre": "sud", "vitree": True}],
        hauteurs_menuiseries={"F1": {"allege_m": 1.0, "linteau_m": 2.1}, "D1": {"linteau_m": LINTEAU_D1}, "D2": {"linteau_m": 2.04},
                              "D3": {"allege_m": ALLEGE_D3, "linteau_m": LINTEAU_D3}, "D4": {"linteau_m": 2.04}},
        coffres_volets=COFFRE,
    )


def test_la_plinthe_s_arrete_aux_chambranles_d_une_porte(logement: dict[str, Objet]):
    plinthe = unary_union([a_plat(logement[nom], HAUTEUR_PLINTHE_M) for nom in ("plinthes", "plinthes_carrelage")])
    for nom in ("plinthes", "plinthes_carrelage"):
        assert hauteurs(logement[nom]) == {0.0, HAUTEUR_PLINTHE_M}
    for x in (FACE_OUEST - EPAISSEUR_PLINTHE_M / 2, FACE_EST + EPAISSEUR_PLINTHE_M / 2):  # des deux cotes de la cloison
        for bout, sens in ((D1_SUD - LARGEUR_CHAMBRANLE_M, 1), (D1_NORD + LARGEUR_CHAMBRANLE_M, -1)):  # sens : vers la porte
            assert plinthe.contains(Point(x, bout - sens * 0.005)) and not plinthe.contains(Point(x, bout + sens * 0.005))


def test_la_plinthe_passe_sous_une_ouverture_plus_haute_qu_elle(logement: dict[str, Objet]):
    assert a_plat(logement["plinthes"], HAUTEUR_PLINTHE_M).contains(Point(1.0, 0.1 + EPAISSEUR_PLINTHE_M / 2))  # sous F1


def test_la_plinthe_est_de_la_couleur_du_carrelage_dans_les_pieces_carrelees(logement: dict[str, Objet]):
    parquet, carrelage = logement["plinthes"], logement["plinthes_carrelage"]
    assert (parquet.materiau, carrelage.materiau) == ("menuiserie", "sol_carrelage")
    assert boite(parquet.faces)[0][1] <= FACE_OUEST + 1e-3 and boite(carrelage.faces)[0][0] >= FACE_EST - 1e-3


def test_un_chambranle_entoure_une_porte_sur_les_faces_de_son_mur_qui_donnent_dans_le_logement(logement: dict[str, Objet]):
    chambranle = logement["chambranle_D1"]
    assert chambranle.materiau == "menuiserie"
    verifier_boite(chambranle.faces, (FACE_OUEST - EPAISSEUR_CHAMBRANLE_M, FACE_EST + EPAISSEUR_CHAMBRANLE_M),
                   (D1_SUD - LARGEUR_CHAMBRANLE_M, D1_NORD + LARGEUR_CHAMBRANLE_M), (0.0, LINTEAU_D1 + LARGEUR_CHAMBRANLE_M))
    assert boite(logement["chambranle_D2"].faces)[1] == pytest.approx((2.9 - EPAISSEUR_CHAMBRANLE_M, 2.9), abs=5e-4)  # rien dehors, a n = 3,1
    assert {nom for nom in logement if nom.startswith("chambranle_")} == {"chambranle_D1", "chambranle_D2", "chambranle_D4"}  # pas la porte-fenetre


def test_le_vantail_d_une_porte_est_grand_ouvert_contre_le_tableau_de_la_charniere_ou_ferme_dans_la_baie(logement: dict[str, Objet]):
    ouvert, ferme = logement["vantail_d1"], logement["vantail_d1_ferme"]
    assert ouvert.materiau == ferme.materiau == "menuiserie"
    z = (JEU_PORTE_M, LINTEAU_D1 - JEU_PORTE_M)
    contre_tableau = D1_SUD + JEU_PORTE_M
    verifier_boite(ouvert.faces, (2, 2 + D1_NORD - D1_SUD), (contre_tableau, contre_tableau + EPAISSEUR_VANTAIL_PORTE_M), z)
    verifier_boite(ferme.faces, (2, 2 + EPAISSEUR_VANTAIL_PORTE_M), (contre_tableau, D1_NORD - JEU_PORTE_M), z)


def test_une_porte_fenetre_a_deux_vantaux_a_des_vantaux_vitres_et_une_porte_coulissante_n_en_a_pas(logement: dict[str, Objet]):
    vantaux = [nom for nom in logement if nom.startswith("vantail_d3")]
    assert vantaux == [f"vantail_d3_{i}{suite}" for i in (1, 2) for suite in ("", "_vitre", "_ferme", "_vitre_ferme")]
    assert [logement[nom].materiau for nom in vantaux] == ["menuiserie", "verre"] * 4
    for nom in ("vantail_d3_1", "vantail_d3_2_ferme"):
        assert boite(logement[nom].faces)[2] == pytest.approx((ALLEGE_D3 + JEU_PORTE_M, LINTEAU_D3 - JEU_PORTE_M), abs=1e-4)
    assert not [nom for nom in logement if nom.startswith("vantail_d4")]


def test_chaque_porte_au_ras_du_sol_a_un_seuil_du_revetement_des_pieces_qu_elle_touche(logement: dict[str, Objet]):
    seuils = {nom: objet.materiau for nom, objet in logement.items() if nom.startswith("seuil_")}
    # D2 ne touche que la piece a ; rien pour la fenetre ni pour la porte-fenetre, qui ont une allege
    assert seuils == {"seuil_D1": "sol_carrelage", "seuil_D2": "sol_parquet", "seuil_D4": "sol_carrelage"}
    verifier_boite(logement["seuil_D1"].faces, (FACE_OUEST, FACE_EST), (D1_SUD, D1_NORD), (0.0, 0.0))  # toute l'epaisseur du mur dans la porte
    verifier_boite(logement["seuil_D2"].faces, (0.5, 1.4), (2.9, 3.1), (0.0, 0.0))


def test_un_coffre_de_volet_est_pose_au_dessus_du_linteau_contre_la_face_interieure_du_mur(logement: dict[str, Objet]):
    assert [nom for nom in logement if nom.startswith("coffre_")] == ["coffre_D3", "coffre_F1"]
    assert logement["coffre_F1"].materiau == "menuiserie"
    saillie, haut, debord = COFFRE["saillie_m"], COFFRE["hauteur_m"], COFFRE["debord_m"]
    avant, apres = COFFRE["debords_m"]["F1"]
    verifier_boite(logement["coffre_F1"].faces, (0.4 - avant, 1.6 + apres), (0.1, 0.1 + saillie), (2.1, 2.1 + haut))
    verifier_boite(logement["coffre_D3"].faces, (2.4 - debord, 3.6 + debord), (2.9 - saillie, 2.9), (LINTEAU_D3, LINTEAU_D3 + haut))
