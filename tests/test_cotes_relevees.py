"""Tests des valeurs relevees au metre laser : dans les tableaux des plans, une longueur de mur (Int.) est noire quand une mesure de donnees/releve-actuel.json
va des memes faces, dans le meme sens, et donne sa longueur a 1 cm pres ; une largeur de menuiserie est noire quand la cle menuiseries la donne a 1 cm pres.
Une longueur de mur coupe par une cloison est noire quand la somme de ses troncons mesures (cle troncons) la donne a 1 cm pres, un mur en biais quand une visee
le long du mur (cle le_long) la donne a 1 cm pres.
Sinon elles sont rouges, ou grises pour un mur de la cle non_mesurables ; les autres colonnes ne le sont jamais.

Lancer : <python du venv> -m pytest
"""

from pathlib import Path

import pytest

from depot import piece_d_essai
from plan_logement.donnees.axes import px_x, px_y
from plan_logement.donnees.chargement import charger
from plan_logement.modele.plan import Plan, espace_libre, longueurs_murs
from plan_logement.modele.releve import (
    MUR_CONFIRME,
    MUR_NON_MESURABLE,
    MUR_NON_RELEVE,
    ReleveLaser,
    cote_relevee,
    largeur_relevee,
    longueurs_par_mur,
    longueurs_par_troncons,
    releve_des_tableaux,
    segments_releves,
    somme_relevee,
    statut_mur,
)
from plan_logement.rendu.svg import GRIS_FONCE, NON_RELEVE_COL
from plan_logement.rendu.tableaux import lignes_menuiseries, lignes_murs, tableaux_layer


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


def mesure(ident: str, x: float, y: float, sens: str, mesure_m: float, **champs: object) -> dict:
    return {"id": ident, "nom": ident, "point": [x, y], "sens": sens, "mesure_m": mesure_m, **champs}


def releves_d_essai(dossier: Path, plan: Plan, mesures: list[dict]) -> list:
    """Les mesures placees sur le plan de piece_d_essai ecrit dans `dossier` (segments_releves)."""
    return segments_releves(espace_libre(plan), charger(dossier / "essai.json")["axes"], mesures)


# la cloison de 7 cm en x = 2 fait deux pieces de meme largeur : de 0,1 a 1,965 et de 2,035 a 3,9, soit 1,865 m
GAUCHE_H = mesure("h", 1.0, 2.0, "horizontale", 1.874)


@pytest.mark.parametrize("debut, fin, longueur_m, visee, attendu", [
    ((0.1, 1.0), (1.965, 1.0), 1.865, GAUCHE_H, True),
    ((0.5, 0.1), (0.5, 2.9), 2.8, mesure("v", 1.5, 1.0, "verticale", 2.795), True),
    ((0.1, 1.0), (1.965, 1.0), 1.865, mesure("h", 1.0, 2.0, "horizontale", 1.935, dont_m=0.07), True),
    ((0.1, 1.0), (1.965, 1.0), 1.865, mesure("h", 1.0, 2.0, "horizontale", 1.88), False),
    ((2.035, 1.0), (3.9, 1.0), 1.865, GAUCHE_H, False),
    ((0.1, 1.0), (1.965, 1.0), 1.865, mesure("v", 1.0, 1.0, "verticale", 1.865), False),
    ((0.1, 0.1), (1.965, 2.9), 1.865, GAUCHE_H, False),
], ids=["ailleurs entre les memes faces", "verticale", "cloison comprise retranchee", "ecart de 15 mm", "autres faces", "autre sens", "cote en biais"])
def test_une_cote_est_confirmee_par_une_mesure_entre_les_memes_faces(
        debut: tuple, fin: tuple, longueur_m: float, visee: dict, attendu: bool, tmp_path: Path):
    plan = piece_d_essai(tmp_path, cloisons=[[2.0, 0.0, 2.0, 3.0]])
    releves = releves_d_essai(tmp_path, plan, [visee])
    assert cote_relevee((px_x(debut[0]), px_y(debut[1])), (px_x(fin[0]), px_y(fin[1])), longueur_m, releves) is attendu


@pytest.mark.parametrize("y_visee, attendu", [(1.5, True), (0.5, False)])
def test_une_cote_decalee_le_long_d_un_mur_en_biais_n_est_pas_confirmee(y_visee: float, attendu: bool, tmp_path: Path):
    # mur de l'est en biais, d'axe x = 3 + y / 3 : a y = 1,5 sa face interieure est a 3,5 - 0,1 x racine(10) / 3 = 3,3946
    plan = piece_d_essai(tmp_path, contour=[[0, 3], [4, 3], [3, 0], [0, 0]])
    releves = releves_d_essai(tmp_path, plan, [mesure("h", 1.0, y_visee, "horizontale", 3.2946)])  # la longueur convient, seul le bout de droite bouge
    assert cote_relevee((px_x(0.1), px_y(1.5)), (px_x(3.3946), px_y(1.5)), 3.2946, releves) is attendu


# la piece au coin sud-est coupe par un mur a 45 degres (E3), et une cloison en x = 1 : E1 (3,8 m) et E4 sont coupes en deux
LOGEMENT = {"contour": [[0, 3], [4, 3], [4, 1], [3, 0], [0, 0]], "cloisons": [[1.0, 0.0, 1.0, 3.0, "C1"]]}
OUEST_H = mesure("ouest-h", 0.5, 1.5, "horizontale", 0.865)
EST_H = mesure("est-h", 2.0, 2.0, "horizontale", 2.865)
RELEVE = {
    "mesures": [OUEST_H, EST_H, mesure("est-v", 2.0, 1.5, "verticale", 2.8)],
    "troncons": {"E1": {"mesures": ["ouest-h", "est-h"], "plus_m": 0.07}, "C1": {"mesures": ["est-v"], "plus_m": 0.0}},
    "le_long": {"E3": {"nom": "pan coupe", "mesure_m": 1.33}},
    "non_mesurables": {"E4": "pilier"},
}


def longueurs_colorees(dossier: Path, plan: Plan) -> dict:
    """La cellule Int. de chaque mur de `plan`, avec le releve RELEVE fait sur le plan actuel (LOGEMENT, ecrit dans `dossier`/actuel)."""
    (dossier / "actuel").mkdir()
    actuel = piece_d_essai(dossier / "actuel", **LOGEMENT)
    releve = releve_des_tableaux(RELEVE, actuel, charger(dossier / "actuel" / "essai.json")["axes"])
    return {ligne[0]: ligne[3] for ligne in lignes_murs(longueurs_murs(plan), releve, plan.matiere_murs)}


@pytest.mark.parametrize("cle, valeur, nature", [
    ("troncons", {"E99": {"mesures": ["ouest-h"], "plus_m": 0.0}}, "un mur"),
    ("le_long", {"E99": {"nom": "faute", "mesure_m": 1.0}}, "un mur"),
    ("non_mesurables", {"E99": "faute"}, "un mur"),
    ("menuiseries", [{"id": "F99", "largeur_m": 1.0}], "une fenetre ni une porte"),
], ids=["troncons", "le_long", "non_mesurables", "menuiseries"])
def test_un_numero_du_releve_inconnu_du_plan_actuel_arrete_le_programme(cle: str, valeur: object, nature: str, tmp_path: Path):
    actuel = piece_d_essai(tmp_path, **LOGEMENT)
    with pytest.raises(SystemExit, match=rf"releve laser du plan actuel, {cle} : [EF]99 n'est pas {nature} du plan"):
        releve_des_tableaux({**RELEVE, cle: valeur}, actuel, charger(tmp_path / "essai.json")["axes"])


def test_la_longueur_d_un_mur_est_noire_grise_ou_rouge_selon_le_releve(tmp_path: Path):
    plan = piece_d_essai(tmp_path, **LOGEMENT)
    assert longueurs_colorees(tmp_path, plan) == {
        "E1": "3,80",  # somme des troncons
        "E2": ("1,86", NON_RELEVE_COL),
        "E3": "1,33",  # visee le long du mur en biais
        "E4": ("2,86", GRIS_FONCE),  # non mesurable
        "E5": "2,80",  # la mesure passe a 2 m du mur, entre les memes faces
        "C1": "2,80",
    }


def test_le_releve_de_l_actuel_ne_confirme_pas_un_mur_deplace_et_raccourci_du_futur(tmp_path: Path):
    futur = piece_d_essai(tmp_path, contour=LOGEMENT["contour"], cloisons=[[1.5, 1.0, 1.5, 3.0, "C1"]])
    cellules = longueurs_colorees(tmp_path, futur)
    assert cellules["E1"] == "3,80"  # inchange
    assert cellules["C1"] == ("1,90", NON_RELEVE_COL)


def test_l_epaisseur_et_la_face_exterieure_ne_sont_jamais_colorees(tmp_path: Path):
    plan = piece_d_essai(tmp_path, **LOGEMENT)
    lignes = lignes_murs(longueurs_murs(plan), ReleveLaser([], {}, {"E4": "pilier"}, {}), plan.matiere_murs)  # aucune longueur confirmee
    assert [(ligne[2], ligne[4]) for ligne in lignes] == [("20,0", "4,20"), ("20,0", "2,14"), ("20,0", "1,50"), ("20,0", "3,14"), ("20,0", "3,20"), ("7,0", "")]


def test_dans_le_tableau_des_menuiseries_seule_la_largeur_non_confirmee_est_rouge(tmp_path: Path):
    fenetres = [{"numero": "F1", "debut": [1.0, 3.0], "fin": [2.2, 3.0]}, {"numero": "F2", "debut": [1.0, 0.0], "fin": [2.0, 0.0]},
                {"numero": "F3", "debut": [4.0, 1.0], "fin": [4.0, 1.8]}]
    plan = piece_d_essai(tmp_path, fenetres=fenetres, ouvrants_fenetres={"F2": {"gonds": "debut"}})
    lignes = lignes_menuiseries(plan, {"F1": {"id": "F1", "largeur_m": 1.209}, "F2": {"id": "F2", "largeur_m": 1.02}})  # F3 n'est pas mesuree
    assert {ligne[0].split()[0]: ligne[1] for ligne in lignes} == {"F1": "1,20", "F2": ("1,00", NON_RELEVE_COL), "F3": ("0,80", NON_RELEVE_COL)}
    assert [ligne[3] for ligne in lignes] == ["inconnue", "1 vantail, intérieur", "inconnue"]


def test_avec_un_releve_les_tableaux_expliquent_les_deux_couleurs(tmp_path: Path):
    plan = piece_d_essai(tmp_path)
    calque = tableaux_layer(plan, {}, longueurs_murs(plan), ReleveLaser([], {}, {}, {}))
    assert f'fill:{NON_RELEVE_COL}">En rouge : valeur non relevée au laser<' in calque
    assert f'fill:{GRIS_FONCE}">En gris : longueur non mesurable au laser, ou écart accepté<' in calque
