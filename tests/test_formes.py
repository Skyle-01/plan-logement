"""Tests des formes 3D des meubles et des equipements (rendu/formes.py) : chaque forme de FORMES est construite contre le mur du sud d'une piece d'essai.
Une nouvelle forme sans essai fait echouer test_chaque_forme_a_un_essai.

Lancer : <python du venv> -m pytest
"""
from collections import Counter
from itertools import pairwise
from pathlib import Path
from typing import NamedTuple

import pytest

from depot import objet_d_essai, piece_d_essai
from plan_logement.rendu.formes import FORMES, PLANCHE_M
from plan_logement.rendu.maquette import palette
from plan_logement.rendu.volumes import Face, Objet

PLAFOND_M = 2.5
X, Y = 1.0, 0.1  # coin sud-ouest de chaque objet : son cote 0 est contre la face du mur du sud (E3)


class Essai(NamedTuple):
    """Un objet a construire et la boite attendue autour de sa forme : ses hauteurs, et de combien elle depasse de l'emprise a l'ouest, a l'est, au sud (le mur)
    et au nord (l'avant), en m ; un debord negatif est un retrait."""
    forme: str
    taille: tuple[float, float]  # largeur le long du mur, profondeur
    champs: dict
    hauteurs: tuple[float, float]
    debords: tuple[float, float, float, float] = (0.0, 0.0, 0.0, 0.0)
    cle: str = "equipements"
    voisins: tuple[dict, ...] = ()  # les equipements que l'objet nomme


COQUILLE = 0.022  # saillie d'une poignee coquille, au dixieme de mm pres

ESSAIS = {
    "bibliotheque": Essai("bibliotheque", (1.14, 0.27), {"hauteur_m": 1.93, "etageres_m": [0.92, 1.33, 1.62]}, (0.0, 1.93)),
    "bibliotheque a niche et vaisselle": Essai("bibliotheque", (1.14, 0.27), {"hauteur_m": 1.93, "etageres_m": [1.31, 1.63], "niche": True, "vaisselle": True}, (0.0, 1.93)),
    "bibliotheque en hauteur": Essai("bibliotheque", (1.14, 0.27), {"base_m": 1.47, "hauteur_m": 0.83, "etageres_m": [1.88]}, (1.47, 2.3)),
    "bibliotheque a cases": Essai("bibliotheque", (1.68, 0.43), {"hauteur_m": 1.03, "cases": [[0, 1.22, 0.31, 1.03], [1.22, 1.68, 0.31, 1.03], [0, 1.68, 0, 0.31]], "tele": 0}, (0.0, 1.03)),
    # la couette depasse de 3 cm sur les cotes et au pied
    "lit": Essai("lit", (1.47, 2.04), {"hauteur_m": 0.97, "couchage_m": 0.53}, (0.0, 0.97), (0.03, 0.03, 0.0, 0.03)),
    # les poteaux montent au plafond, la couette ne depasse qu'au pied
    "lit haut": Essai("lit", (0.94, 2.07), {"hauteur_m": 2.13, "couchage_m": 1.83, "poteaux_m": [0.07, 0.07]}, (0.0, PLAFOND_M), (0.0, 0.0, 0.0, 0.03)),
    # la corniche ; l'etat ouvert a son propre test
    "dressing": Essai("dressing", (2.7, 0.6), {"hauteur_m": 2.4}, (0.0, 2.4), (0.0, 0.0, 0.0, 0.03)),
    "echelle": Essai("echelle", (0.5, 0.08), {"hauteur_m": 2.0}, (0.0, 2.0)),
    # le haut de la colonne de douche
    "baignoire": Essai("baignoire", (1.7, 0.75), {"hauteur_m": 0.55, "robinet": "E3"}, (0.0, 2.05)),
    # le robinet est 20 cm au-dessus du bord, son corps fait 5 cm de haut
    "vasque": Essai("vasque", (0.53, 0.37), {"base_m": 0.82, "hauteur_m": 0.16, "robinet": "E3"}, (0.82, 1.205)),
    "wc": Essai("wc", (0.41, 0.69), {"hauteur_m": 0.83}, (0.0, 0.83), (-0.01, -0.01, 0.0, 0.0)),
    "canape": Essai("canape", (2.07, 0.93), {"hauteur_m": 0.83, "dos": 0}, (0.0, 0.83)),
    "fauteuil": Essai("fauteuil", (0.87, 0.83), {"hauteur_m": 0.92, "dos": 0}, (0.0, 0.92)),
    "table": Essai("table", (1.23, 0.77), {"hauteur_m": 0.73}, (0.0, 0.73)),
    "chaise": Essai("chaise", (0.43, 0.41), {"hauteur_m": 1.03, "dos": 0}, (0.0, 1.03)),
    "piano": Essai("piano", (1.46, 0.47), {"hauteur_m": 0.93, "dos": 0}, (0.0, 0.93)),
    # les poignees
    "chaussures": Essai("chaussures", (1.13, 0.28), {"hauteur_m": 1.04, "dos": 0}, (0.0, 1.04), (0.0, 0.0, 0.0, 0.02)),
    # le relief des facades (1 cm) est dans l'emprise : une poignee en depasse d'autant moins
    "banc": Essai("banc", (1.2, 0.4), {"hauteur_m": 0.5, "dos": 0}, (0.0, 0.5), (0.0, 0.0, 0.0, COQUILLE - 0.01)),
    "meuble_vasque": Essai("meuble_vasque", (1.2, 0.5), {"hauteur_m": 0.8, "dos": 0}, (0.0, 0.8), (0.0, 0.0, 0.0, COQUILLE - 0.01)),
    # la planche (2 cm) et ses crochets (6 cm) : la profondeur de l'emprise est celle des vetements pendus
    "porte_manteau": Essai("porte_manteau", (1.0, 0.3), {"base_m": 1.5, "hauteur_m": 0.2, "dos": 0}, (1.5, 1.7), (0.0, 0.0, 0.0, 0.08 - 0.3)),
    "miroir": Essai("miroir", (0.57, 0.04), {"base_m": 1.23, "hauteur_m": 0.77, "dos": 0}, (1.23, 2.0)),
    "miroir en arche": Essai("miroir", (0.57, 0.04), {"base_m": 1.23, "hauteur_m": 0.77, "dos": 0, "arche": True}, (1.23, 2.0)),
    # les facades sont a 2 cm du bord du plateau
    "cuisine": Essai("cuisine", (2.4, 0.6), {"hauteur_m": 0.9, "facades": [2], "caissons_m": {"2": [[0.8, "reste"], [0.6, "reste"]]}, "panneaux": ["lave_vaisselle"], "trous": ["evier"]},
                     (0.0, 0.9), (0.0, 0.0, 0.0, COQUILLE - 0.02), "plans_de_travail",
                     (objet_d_essai("lave_vaisselle", 2.0, 0.1, 0.6, 0.58), objet_d_essai("evier", 1.1, 0.2, 0.5, 0.4))),
    "cuisine a tiroirs": Essai("cuisine", (1.8, 0.6), {"hauteur_m": 0.9, "facades": [2], "caissons_m": {"2": [[0.8, 0.9, "reste"]]}, "tiroirs": {"2": 3}},
                               (0.0, 0.9), (0.0, 0.0, 0.0, COQUILLE - 0.02), "plans_de_travail"),
    # le mitigeur monte a 32 cm au-dessus de l'evier
    "evier": Essai("evier", (1.04, 0.53), {"base_m": 0.7, "hauteur_m": 0.2, "dos": 0, "bac": "debut"}, (0.7, 1.22)),
    "evier, bac a la fin": Essai("evier", (1.04, 0.53), {"base_m": 0.7, "hauteur_m": 0.2, "dos": 0, "bac": "fin"}, (0.7, 1.22)),
    "meuble_haut vitre": Essai("meuble_haut", (0.83, 0.37), {"base_m": 1.43, "hauteur_m": 0.83, "dos": 0, "portes": "vitrees", "bandeau_m": 0.1}, (1.43, 2.26), (0.0, 0.0, 0.0, COQUILLE)),
    "meuble_haut plein": Essai("meuble_haut", (0.47, 0.37), {"base_m": 1.43, "hauteur_m": 0.83, "dos": 0, "portes": "pleines"}, (1.43, 2.26), (0.0, 0.0, 0.0, COQUILLE)),
    "colonne": Essai("colonne", (0.57, 0.63), {"hauteur_m": 2.17, "dos": 0, "portes_m": [0.83, 1.47]}, (0.0, 2.17), (0.0, 0.0, 0.0, COQUILLE)),
    "colonne en hauteur": Essai("colonne", (0.57, 0.63), {"base_m": 1.77, "hauteur_m": 0.52, "dos": 0}, (1.77, 2.29), (0.0, 0.0, 0.0, COQUILLE)),
    # une porte de 9 mm au bord avant de l'emprise, et sa poignee 4 cm devant
    "four": Essai("four", (0.63, 0.57), {"base_m": 0.1, "hauteur_m": 0.58, "dos": 0}, (0.1, 0.68), (-0.0015, -0.0015, 0.009 - 0.57, 0.04)),
    # le devant du boitier de commande est a 10 cm du mur
    "seche_serviette": Essai("seche_serviette", (0.54, 0.13), {"base_m": 0.78, "hauteur_m": 1.24, "dos": 0}, (0.78, 2.02), (0.0, 0.0, 0.0, 0.10 - 0.13)),
}


def construire(essai: Essai, dossier: Path) -> list[Objet]:
    """Les objets 3D de l'essai, d'id "essai"."""
    objet = objet_d_essai("essai", X, Y, *essai.taille, forme=essai.forme, **essai.champs)
    if "cases" in essai.champs:  # son polygone commence par la face avant et tourne dans le sens des aiguilles d'une montre
        objet["polygone"].reverse()
    cles: dict[str, list[dict]] = {"equipements": list(essai.voisins)}
    cles[essai.cle] = [*cles.get(essai.cle, []), objet]
    plan = piece_d_essai(dossier, **cles)
    lu = next(e for e in plan.equipements + plan.plans_de_travail if e["id"] == "essai")
    return FORMES[essai.forme](lu, plan, PLAFOND_M)


def boite(faces: list[Face]) -> list[tuple[float, float]]:
    """Le plus petit et le plus grand x, n et z des faces, en m."""
    return [(min(valeurs), max(valeurs)) for valeurs in zip(*(sommet for face in faces for sommet in face), strict=True)]


def verifier_boite(faces: list[Face], *attendue: tuple[float, float]) -> None:
    """Les faces vont du plus petit au plus grand x, n puis z attendus (m), au demi-millimetre pres."""
    for obtenu, attendu in zip(boite(faces), attendue, strict=True):
        assert obtenu == pytest.approx(attendu, abs=5e-4)


def volume(faces: list[Face]) -> float:
    """Le volume (m3) entoure par les faces, positif si elles sont tournees vers l'exterieur : la somme des tetraedres tires de l'origine, chaque face decoupee en triangles."""
    total = 0.0
    for (ax, an, az), *suite in faces:
        for (bx, bn, bz), (cx, cn, cz) in pairwise(suite):
            total += ax * (bn * cz - bz * cn) - an * (bx * cz - bz * cx) + az * (bx * cn - bn * cx)
    return total / 6


def variante(nom: str, **champs: object) -> Essai:
    """L'essai `nom` de ESSAIS, avec ces champs en plus ou a la place des siens."""
    essai = ESSAIS[nom]
    return essai._replace(champs={**essai.champs, **champs})


def hauteurs(objet: Objet) -> set[float]:
    """Les hauteurs z (m, au dixieme de mm) des sommets de l'objet."""
    return {round(z, 4) for face in objet.faces for _, _, z in face}


def centres(objet: Objet, faces: int = 8) -> list[tuple[float, float, float]]:
    """Le centre de chaque groupe de `faces` faces de l'objet, dans l'ordre (un pave : 8 faces, 4 de cote et le dessus et le dessous en deux triangles chacun)."""
    groupes = [objet.faces[i:i + faces] for i in range(0, len(objet.faces), faces)]
    return [tuple(sum(s[k] for face in groupe for s in face) / sum(len(face) for face in groupe) for k in range(3)) for groupe in groupes]


def test_chaque_forme_a_un_essai():
    assert {essai.forme for essai in ESSAIS.values()} == set(FORMES)


@pytest.mark.parametrize("essai", ESSAIS.values(), ids=ESSAIS)
def test_une_forme_remplit_son_emprise_et_sa_hauteur(essai: Essai, tmp_path: Path):
    faces = [face for objet in construire(essai, tmp_path) if not objet.nom.endswith("_ouvertes") for face in objet.faces]
    ouest, est, sud, nord = essai.debords
    largeur, profondeur = essai.taille
    verifier_boite(faces, (X - ouest, X + largeur + est), (Y - sud, Y + profondeur + nord), essai.hauteurs)


@pytest.mark.parametrize("essai", ESSAIS.values(), ids=ESSAIS)
def test_les_objets_d_une_forme_sont_des_volumes_fermes_nommes_et_de_materiau_connu(essai: Essai, tmp_path: Path):
    objets = construire(essai, tmp_path)
    noms = [objet.nom for objet in objets]
    assert noms[0] == "essai" and all(nom.startswith("essai_") for nom in noms[1:]) and len(set(noms)) == len(noms)
    assert {objet.materiau for objet in objets} <= set(palette({}))
    for objet in objets:
        # un volume ferme : chaque arete est parcourue autant de fois dans un sens que dans l'autre
        sommets = [[tuple(round(v, 6) for v in sommet) for sommet in face] for face in objet.faces]
        aretes = Counter((a, b) for face in sommets for a, b in zip(face, face[1:] + face[:1]))
        assert all(nombre == aretes[b, a] for (a, b), nombre in aretes.items()), objet.nom
        assert volume(objet.faces) > 0, objet.nom


@pytest.mark.parametrize("nom, epaisseur_m", [("canape", 0.15), ("fauteuil", 0.15), ("chaise", 0.02), ("wc", 0.17), ("lit", 0.06)])
def test_le_haut_d_un_siege_d_un_lit_ou_d_un_wc_est_du_cote_du_mur(nom: str, epaisseur_m: float, tmp_path: Path):
    """Le dossier, la tete de lit ou le reservoir, de l'epaisseur donnee."""
    essai = ESSAIS[nom]
    en_haut = [n for objet in construire(essai, tmp_path) for face in objet.faces for _, n, z in face if z == pytest.approx(essai.hauteurs[1])]
    assert (min(en_haut), max(en_haut)) == pytest.approx((Y, Y + epaisseur_m), abs=5e-4)


def test_un_dressing_ouvert_a_ses_portes_et_ses_tiroirs_dans_la_piece(tmp_path: Path):
    objets = {objet.nom: objet for objet in construire(ESSAIS["dressing"], tmp_path)}
    largeur, profondeur = ESSAIS["dressing"].taille
    (ouest, est), (sud, nord), _ = boite(objets["essai_facades_ouvertes"].faces)
    porte = largeur / 6  # trois paires de portes
    assert Y + profondeur + 0.9 * porte < nord < Y + profondeur + porte + 0.01  # une porte ouverte a 75 degres
    assert sud > Y and ouest == pytest.approx(X, abs=0.01) and est == pytest.approx(X + largeur, abs=0.01)
    assert volume(objets["essai_facades_ouvertes"].faces) == pytest.approx(volume(objets["essai_facades_fermees"].faces))


def bibliotheque_a_une_case(dossier: Path, x: float, largeur: float, case: list[float]) -> list[Objet]:
    """Les objets d'une bibliotheque de 1,07 m de haut et 37 cm de profond, au coin sud-ouest (x, Y), avec la seule case donnee."""
    objet = objet_d_essai("essai", x, Y, largeur, 0.37, forme="bibliotheque", hauteur_m=1.07, cases=[case])
    objet["polygone"].reverse()  # le polygone commence par la face avant et tourne dans le sens des aiguilles d'une montre
    plan = piece_d_essai(dossier, equipements=[objet])
    return FORMES["bibliotheque"](plan.equipements[0], plan, PLAFOND_M)


@pytest.mark.parametrize("x", [0.5, 1.0, 1.37])
def test_une_case_qui_finit_au_bord_d_une_bibliotheque_a_des_planches_de_bord_entieres(x: float, tmp_path: Path):
    """La largeur relue du plan s'ecarte de quelques millioniemes de m de celle du JSON (coordonnees arrondies en px) : la case qui finit au bord est
    acceptee et la planche du bord garde son epaisseur. Le bati est tout le meuble moins l'ouverture de la case, qui recule d'une planche a gauche, a droite
    et en haut, et d'une demi-planche en bas (une planche interieure)."""
    p, bas, haut, profondeur = PLANCHE_M, 0.34, 1.07, 0.37
    ecarts = []
    for largeur in [round(0.8 + 0.04 * i, 2) for i in range(31)]:
        bati = bibliotheque_a_une_case(tmp_path, x, largeur, [0, largeur, bas, haut])[0]
        attendu = profondeur * (largeur * haut - (largeur - 2 * p) * (haut - p - bas - p / 2))
        if volume(bati.faces) != pytest.approx(attendu, abs=1e-4):  # une demi-planche de bord manquante retire 0,0028 m3, l'arrondi en px quelques millioniemes
            ecarts.append(largeur)
    assert ecarts == []


@pytest.mark.parametrize("case", [[-0.001, 1.64, 0.34, 1.07], [0, 1.641, 0.34, 1.07], [0, 1.64, 0.34, 1.071]], ids=["gauche", "droite", "haut"])
def test_une_case_qui_depasse_d_une_bibliotheque_de_1_mm_arrete_le_programme(case: list[float], tmp_path: Path):
    with pytest.raises(SystemExit, match="la case 0 sort du meuble"):
        bibliotheque_a_une_case(tmp_path, 1.0, 1.64, case)
