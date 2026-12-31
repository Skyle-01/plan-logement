"""Tests des messages ATTENTION (modele/controles.py) dans une piece d'essai : pour chaque message, un cas qui le produit et des cas voisins ou il n'apparait pas.
Les messages sur les fenetres et les portes fixes hors de leur mur sont dans test_ouvertures.py, celui sur un couloir trop etroit dans test_logement.py.

Lancer : <python du venv> -m pytest
"""
from pathlib import Path

import pytest

from depot import objet_d_essai, piece_d_essai
from plan_logement.modele.controles import (
    coffres_sur_objets,
    controles,
    poutres_sur_objets,
    vantaux_sur_objets,
)

CLOISON = [2.0, 0.0, 2.0, 3.0]
FENETRE = [{"numero": "F1", "debut": [1.0, 0.0], "fin": [2.0, 0.0]}]  # dans le mur du sud
HAUTEURS = {"F1": {"allege_m": 1.0, "linteau_m": 2.0}}


def porte(numero: str, charniere: list[float], autre: list[float], ouvre: str) -> dict:
    return {"id": f"porte_{numero}", "numero": numero, "charniere": charniere, "autre": autre, "ouvre": ouvre}


def equipements(*objets: dict) -> dict:
    return {"equipements": list(objets)}


def couloir(x_fin: float, **champs: object) -> list[dict]:
    """Un passage mesure a 1,5 m du mur du sud, depuis l'interieur du mur de l'ouest."""
    return [{"nom": "essai", "mesure": [0.0, 1.5, x_fin, 1.5], **champs}]


def coffre(**champs: object) -> dict:
    """La fenetre F1 et son coffre de volet, qui avance de 20 cm dans la piece."""
    return {"fenetres": FENETRE, "coffres_volets": {"menuiseries": ["F1"], "saillie_m": 0.2, "hauteur_m": 0.2, "debord_m": 0.1, **champs}}


A = objet_d_essai("a", 1.0, 1.0, 0.5, 0.5)
LIT_HAUT = {"poteaux_m": [0.08, 0.08], "couchage_m": 1.8, "hauteur_m": 1.95}
PORTE_FIXE = {"id": "porte_entree", "numero": "D1", "nom": "Entree", "debut": [1.0, 0.0], "fin": [1.8, 0.0], "gonds": "debut", "ouvre": "nord"}

ARRIVEE_FROIDE = [["arrivee", "froide", 1, 1, "mur"]]


def tuyau_d_eau(genre: str, x: float) -> list[dict]:
    """Un tuyau d'alimentation qui part de (x, 1)."""
    return [{"id": "essai", "type": genre, "points": [[x, 1], [3, 1]], "diametre_m": 0.016}]


# (message, cles qui le produisent, cles voisines qui n'en produisent aucun)
CAS = {
    "tuyau d'eau qui part a cote de l'arrivee": (
        "le tuyau essai ne part pas d'une arrivee d'eau froide",
        {"arrivees_eau": ARRIVEE_FROIDE, "tuyaux": tuyau_d_eau("froide", 1.02)},
        [{"arrivees_eau": ARRIVEE_FROIDE, "tuyaux": tuyau_d_eau("froide", 1.009)}],
    ),
    "tuyau d'eau qui part d'une arrivee de l'autre type": (
        "le tuyau essai ne part pas d'une arrivee d'eau chaude",
        {"arrivees_eau": ARRIVEE_FROIDE, "tuyaux": tuyau_d_eau("chaude", 1)},
        [{"evacuations": [["ev", 3, 1, 0.1]], "tuyaux": [{"id": "essai", "type": "evacuation", "points": [[1, 1], [3, 1]]}]}],  # une evacuation part d'un appareil
    ),
    "mur en beton qui depasse d'une cloison": (
        "le bout du mur en beton E9 depasse de 6.5 cm derriere le mur ou il s'arrete",
        {"cloisons": [CLOISON], "murs_beton": [[2.0, 1.5, 4.0, 1.5, "E9"]]},
        [{"cloisons": [CLOISON], "murs_beton": [[2.135, 1.5, 4.0, 1.5, "E9"]]},  # le bout carre finit sur la face de la cloison
         {"cloisons": [CLOISON], "murs_beton": [[2.1, 1.5, 4.0, 1.5, "E9"]]},  # il finit dans la cloison
         {"cloisons": [CLOISON], "murs_beton": [[1.0, 1.5, 4.0, 1.5, "E9"]]},  # il traverse la cloison
         {"cloisons": [[2.0, 1.5, 2.0, 3.0]], "murs_beton": [[2.0, 1.5, 4.0, 1.5, "E9"]]},  # la cloison part du bout du mur
         {"murs_beton": [[2.0, 0.0, 2.0, 3.0, "E8"], [2.0, 1.5, 4.0, 1.5, "E9"]]},  # il s'arrete contre un mur en beton, aussi epais
         {"contour": [[0, 3], [4, 3], [3, 0], [0, 0]], "murs_beton": [[1.0, 1.5, 3.5, 1.5, "E9"]]}],  # et contre un mur du contour en biais
    ),
    "mur en beton sans numero qui depasse par sa fin": (
        "le bout du mur en beton murs_beton[1] depasse de 3.0 cm derriere le mur ou il s'arrete",
        {"cloisons": [CLOISON], "murs_beton": [[2.135, 0.5, 4.0, 0.5], [0.0, 1.5, 1.965, 1.5]]},
        [{"cloisons": [CLOISON], "murs_beton": [[2.135, 0.5, 4.0, 0.5], [0.0, 1.5, 1.865, 1.5]]}],
    ),
    "porte hors de son mur": (
        "un montant de la porte D1 est a 5.0 cm de l'axe d'un mur",
        {"cloisons": [CLOISON], "portes": [porte("D1", [2.05, 1.0], [2.05, 1.8], "est")]},
        [{"cloisons": [CLOISON], "portes": [porte("D1", [2.01, 1.0], [2.01, 1.8], "est")]}],
    ),
    "porte coulissante hors de son mur": (
        "un montant de la porte D1 est a 5.0 cm de l'axe d'un mur",
        {"cloisons": [CLOISON], "portes_coulissantes": [{"id": "porte_D1", "numero": "D1", "debut": [2.05, 1.0], "fin": [2.05, 1.8]}]},
        [{"cloisons": [CLOISON], "portes_coulissantes": [{"id": "porte_D1", "numero": "D1", "debut": [2.01, 1.0], "fin": [2.01, 1.8]}]}],
    ),
    "plan de travail dans un mur": (
        "le plan de travail a chevauche un mur",
        {"plans_de_travail": [objet_d_essai("a", 0.05, 1.0, 0.6, 1.0)]},
        [{"plans_de_travail": [objet_d_essai("a", 0.1, 1.0, 0.6, 1.0)]}],
    ),
    "equipement dans un mur": (
        "l'equipement a chevauche un mur",
        equipements(objet_d_essai("a", 0.05, 1.0, 0.6, 1.0)),
        [equipements(objet_d_essai("a", 0.1, 1.0, 0.6, 1.0))],
    ),
    "deux objets l'un sur l'autre": (
        "les equipements a et b se chevauchent",
        equipements({**A, "hauteur_m": 1.0}, objet_d_essai("b", 1.2, 1.0, 0.5, 0.5, base_m=0.9, hauteur_m=0.5)),
        [equipements({**A, "hauteur_m": 1.0}, objet_d_essai("b", 1.2, 1.0, 0.5, 0.5, base_m=1.0, hauteur_m=0.5)),  # b est au-dessus de a
         equipements(A, objet_d_essai("b", 1.5, 1.0, 0.5, 0.5)),  # b est colle a a
         {"plans_de_travail": [objet_d_essai("ilot", 0.8, 0.8, 1.0, 1.0)], **equipements(A)}],  # a est dans un plan de travail
    ),
    "etagere dans un radiateur": (
        "les equipements b et a se chevauchent",
        {"hauteur_radiateurs_m": 0.9, "radiateurs": [objet_d_essai("a", 0.1, 1.0, 0.1, 0.8)], "mobilier": [objet_d_essai("b", 0.1, 1.0, 0.2, 0.8, base_m=0.85, hauteur_m=0.04)]},
        [{"hauteur_radiateurs_m": 0.9, "radiateurs": [objet_d_essai("a", 0.1, 1.0, 0.1, 0.8)], "mobilier": [objet_d_essai("b", 0.1, 1.0, 0.2, 0.8, base_m=0.9, hauteur_m=0.04)]}],
    ),
    "bureau dans le cadre d'un lit haut": (  # le dessous du cadre est a 1,80 - 0,25 (matelas) - 0,10 (cadre) = 1,45 m
        "les equipements a et b se chevauchent",
        equipements({**A, **LIT_HAUT}, objet_d_essai("b", 1.2, 1.0, 0.5, 0.5, hauteur_m=1.5)),
        [equipements({**A, **LIT_HAUT}, objet_d_essai("b", 1.2, 1.0, 0.5, 0.5, hauteur_m=1.45))],
    ),
    "meuble sous un lit pose au sol": (  # sans poteaux_m, un lit commence au sol
        "les equipements a et b se chevauchent",
        equipements({**A, "couchage_m": 0.55, "hauteur_m": 0.95}, objet_d_essai("b", 1.2, 1.0, 0.5, 0.5, hauteur_m=0.15)),
        [equipements({**A, "couchage_m": 0.55, "hauteur_m": 0.95}, objet_d_essai("b", 1.2, 1.0, 0.5, 0.5, base_m=0.95, hauteur_m=0.15))],
    ),
    "degagement bloque par un objet": (
        "le degagement de 0.60 m devant a est bloque par b",
        equipements({**A, "degagement": {"cote": 2, "profondeur": 0.6}}, objet_d_essai("b", 1.0, 2.0, 0.5, 0.5)),
        [equipements({**A, "degagement": {"cote": 2, "profondeur": 0.4}}, objet_d_essai("b", 1.0, 2.0, 0.5, 0.5)),
         equipements({**A, "degagement": {"cote": 0, "profondeur": 0.6}}, objet_d_essai("b", 1.0, 2.0, 0.5, 0.5))],  # devant un autre cote
    ),
    "degagement bloque par un mur": (
        "le degagement de 1.00 m devant a est bloque par un mur",
        equipements({**A, "degagement": {"cote": 0, "profondeur": 1.0}}),
        [equipements({**A, "degagement": {"cote": 0, "profondeur": 0.8}})],
    ),
    "battant sur un objet": (
        "le battant de porte_D1 touche a",
        {"cloisons": [CLOISON], "portes": [porte("D1", [2.0, 1.0], [2.0, 1.8], "ouest")], **equipements(A)},
        [{"cloisons": [CLOISON], "portes": [porte("D1", [2.0, 1.0], [2.0, 1.8], "est")], **equipements(A)}],
    ),
    "battant d'une porte fixe sur un objet": (
        "le battant de porte_entree touche a",
        {"portes_fixes": [PORTE_FIXE], **equipements(objet_d_essai("a", 1.0, 0.1, 0.5, 0.5))},
        [{"portes_fixes": [PORTE_FIXE], **equipements(objet_d_essai("a", 2.5, 0.1, 0.5, 0.5))}],
    ),
    "battant sur un autre battant": (
        "le battant de porte_D1 touche porte_D2",
        {"cloisons": [CLOISON], "portes": [porte("D1", [2.0, 1.4], [2.0, 0.6], "est"), porte("D2", [2.0, 1.5], [2.0, 0.7], "est")]},
        [{"cloisons": [CLOISON], "portes": [porte("D1", [2.0, 1.4], [2.0, 0.6], "est"), porte("D2", [2.0, 1.5], [2.0, 2.3], "est")]}],
    ),
    "petit ecart avec un mur": (
        "l'equipement a est a 20 mm d'un mur",
        equipements(objet_d_essai("a", 0.12, 1.0, 0.5, 0.5)),
        [equipements(objet_d_essai("a", 0.1, 1.0, 0.5, 0.5)), equipements(objet_d_essai("a", 0.16, 1.0, 0.5, 0.5))],
    ),
    "petit ecart d'un plan de travail avec un mur": (
        "l'equipement a est a 20 mm d'un mur",
        {"plans_de_travail": [objet_d_essai("a", 0.12, 1.0, 0.6, 1.0)]},
        [{"plans_de_travail": [objet_d_essai("a", 0.1, 1.0, 0.6, 1.0)]}],
    ),
    "petit ecart d'un radiateur avec un mur": (  # et pas le message d'un radiateur loin d'un mur
        "l'equipement a est a 20 mm d'un mur",
        {"radiateurs": [objet_d_essai("a", 0.12, 1.0, 0.1, 0.8)]},
        [{"radiateurs": [objet_d_essai("a", 0.1, 1.0, 0.1, 0.8)]}],
    ),
    "petit ecart entre deux objets": (
        "les equipements a et b sont a 30 mm l'un de l'autre",
        equipements(A, objet_d_essai("b", 1.53, 1.0, 0.5, 0.5)),
        [equipements(A, objet_d_essai("b", 1.56, 1.0, 0.5, 0.5)),
         equipements({**A, "hauteur_m": 1.0}, objet_d_essai("b", 1.53, 1.0, 0.5, 0.5, base_m=1.0, hauteur_m=0.5)),  # b est plus haut que a
         {"cloisons": [[1.515, 0.0, 1.515, 3.0, "C1", 0, 0, 0.03]], **equipements(A, objet_d_essai("b", 1.53, 1.0, 0.5, 0.5))}],  # une cloison de 3 cm les separe
    ),
    "petit ecart entre deux objets a la meme hauteur": (
        "les equipements a et b sont a 30 mm l'un de l'autre",
        equipements({**A, "hauteur_m": 1.0}, objet_d_essai("b", 1.53, 1.0, 0.5, 0.5, base_m=0.9, hauteur_m=0.5)),
        [equipements({**A, "hauteur_m": 1.0}, objet_d_essai("b", 1.5, 1.0, 0.5, 0.5, base_m=0.9, hauteur_m=0.5))],
    ),
    "taille nominale a quelques mm pres": (
        "l'equipement a ne fait pas sa taille nominale 60 x 50",
        equipements(objet_d_essai("a", 1.0, 1.0, 0.603, 0.5, dimensions="60 x 50")),
        [equipements(objet_d_essai("a", 1.0, 1.0, 0.6005, 0.5, dimensions="60 x 50"))],  # sous la tolerance de 1 mm
    ),
    "taille nominale": (
        "l'equipement a ne fait pas sa taille nominale 50 x 60",
        equipements({**A, "dimensions": "four 50 x 60"}),
        [equipements({**A, "dimensions": "four 50 x 50"}), equipements(objet_d_essai("a", 1.0, 1.0, 0.625, 0.5, dimensions="62,5 x 50")), equipements({**A, "dimensions": "four"})],
    ),
    "symbole electrique hors d'un mur": (
        "le symbole electrique prise p est a 50 mm de la face d'un mur",
        {"electricite": [["prise", "p", 0.15, 1.5]]},
        [{"electricite": [["prise", "p", 0.1, 1.5]]}, {"electricite": [["spot", "p", 2.0, 1.5]]},
         {"electricite": [["prise", "p", 2.0, 1.5]], "plans_de_travail": [objet_d_essai("ilot", 1.5, 1.0, 1.0, 1.0)]}],
    ),
    "applique hors d'un mur": (
        "le symbole electrique applique p est a 50 mm de la face d'un mur",
        {"electricite": [["applique", "p", 0.15, 1.5]]},
        [{"electricite": [["applique", "p", 0.1, 1.5]]}],
    ),
    "radiateur loin d'un mur": (
        "le radiateur a est a 8 cm du mur le plus proche",
        {"radiateurs": [objet_d_essai("a", 0.18, 1.0, 0.1, 0.8)]},
        [{"radiateurs": [objet_d_essai("a", 0.1, 1.0, 0.1, 0.8)]}],
    ),
    "largeur acceptee qui a change": (
        "ATTENTION : accepte a 0.70 m, a revalider",
        {"cloisons": [[0.935, 0.0, 0.935, 3.0]], "couloirs": couloir(1.0, accepte_m=0.7)},  # 0,80 m entre le mur et la cloison
        [{"cloisons": [[0.935, 0.0, 0.935, 3.0]], "couloirs": couloir(1.0, accepte_m=0.8)}],
    ),
    "bout d'un couloir dans le vide": (
        "un bout du couloir essai n'entre pas dans un obstacle",
        {"couloirs": couloir(2.0)},
        [{"couloirs": couloir(4.0)}],
    ),
    "bout d'un couloir pose sur la face d'un mur": (
        "un bout du couloir essai n'entre pas dans un obstacle",
        {"couloirs": couloir(3.9)},
        [{"couloirs": couloir(4.0)}],
    ),
}


def alertes(dossier: Path, cles: dict) -> list[str]:
    return [ligne for ligne in controles(piece_d_essai(dossier, **cles)) if "ATTENTION" in ligne]


@pytest.mark.parametrize("message, cles, voisins", CAS.values(), ids=CAS)
def test_un_defaut_donne_son_message_et_lui_seul(message: str, cles: dict, voisins: list[dict], tmp_path: Path):
    obtenues = alertes(tmp_path, cles)
    assert len(obtenues) == 1 and message in obtenues[0], obtenues
    for voisin in voisins:
        assert alertes(tmp_path, voisin) == []


def test_une_largeur_acceptee_est_ecrite_sans_alerte(tmp_path: Path):
    [ligne] = controles(piece_d_essai(tmp_path, cloisons=[[0.935, 0.0, 0.935, 3.0]], couloirs=couloir(1.0, accepte_m=0.8)))
    assert ligne.startswith("couloir essai") and ligne.endswith("0.80 m   accepte")


@pytest.mark.parametrize("x, champs, hauteurs, attendu", [
    (1.2, {"hauteur_m": 1.2}, HAUTEURS, ["ATTENTION : le vantail de la fenetre F1 passe au-dessus de a (1.20 m, allege 1.00 m)"]),
    (1.2, {"base_m": 0.8, "hauteur_m": 0.3}, HAUTEURS, ["ATTENTION : le vantail de la fenetre F1 passe au-dessus de a (1.10 m, allege 1.00 m)"]),  # compare par son dessus
    (1.2, {"hauteur_m": 0.1}, {}, ["ATTENTION : le vantail de la fenetre F1 passe au-dessus de a (0.10 m, allege 0.00 m)"]),  # allege inconnue
    (1.2, {"hauteur_m": 0.9}, HAUTEURS, []),  # plus bas que l'allege
    (1.2, {}, HAUTEURS, []),  # sans hauteur, pas de controle
    (2.5, {"hauteur_m": 1.2}, HAUTEURS, []),  # a cote du vantail
])
def test_un_vantail_de_fenetre_sur_un_objet_plus_haut_que_l_allege(x: float, champs: dict, hauteurs: dict, attendu: list[str], tmp_path: Path):
    plan = piece_d_essai(tmp_path, fenetres=FENETRE, ouvrants_fenetres={"F1": {"gonds": "debut"}}, equipements=[objet_d_essai("a", x, 0.1, 0.5, 0.5, **champs)])
    assert vantaux_sur_objets(plan, hauteurs) == attendu


@pytest.mark.parametrize("champs, attendu", [
    ({"hauteur_m": 2.2}, ["ATTENTION : le coffre de volet de F1 (dessous a 2.00 m) chevauche a (2.20 m)"]),
    ({"hauteur_m": 2.2, "encoche_coffre": "F2"}, ["ATTENTION : le coffre de volet de F1 (dessous a 2.00 m) chevauche a (2.20 m)"]),  # entaille pour une autre fenetre
    ({"hauteur_m": 1.9}, []),  # plus bas que le coffre
    ({"base_m": 1.8, "hauteur_m": 0.1}, []),  # accroche sous le coffre
    ({}, []),  # sans hauteur, pas de controle
    ({"hauteur_m": 2.2, "encoche_coffre": "F1"}, []),  # entaille autour du coffre
])
def test_un_coffre_de_volet_sur_un_objet_plus_haut_que_le_linteau(champs: dict, attendu: list[str], tmp_path: Path):
    plan = piece_d_essai(tmp_path, **coffre(), equipements=[objet_d_essai("a", 1.2, 0.1, 0.5, 0.5, **champs)])
    assert coffres_sur_objets(plan, HAUTEURS) == attendu


@pytest.mark.parametrize("champs, attendu", [
    ({"debord_m": 0.4}, ["ATTENTION : le coffre de volet de F1 chevauche un mur"]),
    ({"debord_m": 0.1}, []),
    ({"debord_m": 0.4, "debords_m": {"F1": [0.4, 0.1]}}, []),  # arrete avant la cloison
])
def test_un_coffre_de_volet_sur_un_mur(champs: dict, attendu: list[str], tmp_path: Path):
    plan = piece_d_essai(tmp_path, cloisons=[[2.3, 0.0, 2.3, 3.0]], **coffre(**champs))
    assert coffres_sur_objets(plan, HAUTEURS) == attendu


@pytest.mark.parametrize("hauteurs", [{}, {"F1": {"allege_m": 1.0}}])
def test_un_coffre_de_volet_sans_linteau_arrete_le_programme(hauteurs: dict, tmp_path: Path):
    with pytest.raises(SystemExit, match="F1 n'a pas de linteau_m"):
        coffres_sur_objets(piece_d_essai(tmp_path, **coffre()), hauteurs)


@pytest.mark.parametrize("x, champs, attendu", [
    (1.8, {"hauteur_m": 2.3}, ["ATTENTION : la poutre 1 (dessous a 2.20 m) chevauche a (2.30 m)"]),
    (1.8, {"hauteur_m": 2.1}, []),  # sous la poutre
    (1.8, {"base_m": 1.8, "hauteur_m": 0.2}, []),  # accroche sous la poutre
    (1.8, {}, []),  # sans hauteur, pas de controle
    (2.5, {"hauteur_m": 2.3}, []),  # a cote de la poutre
])
def test_une_poutre_sur_un_objet_plus_haut_que_son_dessous(x: float, champs: dict, attendu: list[str], tmp_path: Path):
    plan = piece_d_essai(tmp_path, poutres=[{"debut": [2.0, 0.0], "fin": [2.0, 3.0], "retombee_m": 0.3}], equipements=[objet_d_essai("a", x, 1.0, 0.5, 0.5, **champs)])
    assert poutres_sur_objets(plan, 2.5) == attendu
