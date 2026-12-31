"""Tests de la maquette 3D (rendu/maquette.py) sur des pieces inventees : revetements muraux, murs coupes, poutre, saisies refusees, et les fichiers OBJ et MTL avec une image.

Lancer : <python du venv> -m pytest
"""
import math
from pathlib import Path

import pytest
from PIL import Image

from depot import maquette_d_essai, objet_d_essai, piece_d_essai
from plan_logement.donnees.chargement import charger
from plan_logement.rendu.maquette import (
    COUPE_M,
    EPAISSEUR_REVETEMENT_M,
    ecrire_maquette,
    reglages_maquette,
)
from test_formes import PLAFOND_M, boite, hauteurs, verifier_boite, volume

# La piece d'essai : interieur de 0,1 a 3,9 m (x) et de 0,1 a 2,9 m (n), sous un plafond a PLAFOND_M
EPAISSEUR_PRES = 0.01  # la grille du dessin rend la couche de 1 mm epaisse de 0,996 mm
LARGEUR_M, FACE_NORD_M = 3.8, 2.9  # la face du mur E1
IMAGE, IMAGE_PX = "rayures.png", (40, 60)
# la meme piece coupee en deux par la cloison C1, en x = 2 (ses faces sont a 1,965 et 2,035)
DEUX_PIECES = {"cloisons": [[2, 0, 2, 3, "C1"]], "pieces": {cle: {"nom": cle.title(), "genre": "piece", "point": [x, 1.5]} for cle, x in (("ouest", 1), ("est", 3))}}


def ecrire_image(dossier: Path) -> None:
    (dossier / "textures").mkdir()
    Image.new("RGB", IMAGE_PX).save(dossier / "textures" / IMAGE)


def zone_du_nord(x0: float, x1: float) -> list[list[float]]:
    """Le polygone d'un revetement du mur E1 limite de x0 a x1."""
    return [[x0, 2.7], [x1, 2.7], [x1, 3.0], [x0, 3.0]]


def test_un_papier_peint_est_une_couche_sur_la_face_du_mur_limitee_par_son_polygone_et_haut_m(tmp_path: Path):
    ecrire_image(tmp_path)
    papier = {"piece": "piece", "mur": "E1", "image": IMAGE, "largeur_m": 0.5, "haut_m": 1.5, "polygone": zone_du_nord(1.0, 2.6)}
    objet = maquette_d_essai(tmp_path, revetements_muraux=[papier])["revetement_piece_E1_rayures"]
    assert objet.materiau == "rayures"
    for obtenu, attendu in zip(boite(objet.faces), [(1.0, 2.6), (FACE_NORD_M - EPAISSEUR_REVETEMENT_M, FACE_NORD_M), (0.0, 1.5)], strict=True):
        assert obtenu == pytest.approx(attendu, abs=1e-4)  # plus fin que verifier_boite : la couche fait 1 mm
    assert (objet.texture.image, objet.texture.largeur_m) == (IMAGE, 0.5)
    assert objet.texture.hauteur_m == pytest.approx(0.5 * IMAGE_PX[1] / IMAGE_PX[0])  # l'image garde sa proportion


def test_un_papier_peint_se_lit_a_l_endroit_des_deux_cotes_d_une_cloison(tmp_path: Path):
    ecrire_image(tmp_path)
    papiers = [{"piece": piece, "mur": "C1", "image": IMAGE, "largeur_m": 0.5} for piece in ("ouest", "est")]
    objets = maquette_d_essai(tmp_path, revetements_muraux=papiers, **DEUX_PIECES)
    ouest, est = objets["revetement_ouest_C1_rayures"], objets["revetement_est_C1_rayures"]
    assert boite(ouest.faces)[0] == pytest.approx((1.965 - EPAISSEUR_REVETEMENT_M, 1.965), abs=1e-4)
    assert boite(est.faces)[0] == pytest.approx((2.035, 2.035 + EPAISSEUR_REVETEMENT_M), abs=1e-4)
    # face au mur, depuis l'ouest on a le sud a droite, depuis l'est le nord
    assert ouest.texture.direction == pytest.approx((0.0, -1.0))
    assert est.texture.direction == pytest.approx((0.0, 1.0))


def test_une_peinture_sans_polygone_couvre_ce_que_le_papier_peint_de_la_face_laisse(tmp_path: Path):
    ecrire_image(tmp_path)
    papier = {"piece": "piece", "mur": "E1", "image": IMAGE, "largeur_m": 0.5, "haut_m": 1.5, "polygone": zone_du_nord(1.0, 2.6)}
    objets = maquette_d_essai(tmp_path, revetements_muraux=[papier, {"piece": "piece", "mur": "E1", "materiau": "bois"}])
    peinture = objets["revetement_piece_E1_bois"]
    assert (peinture.materiau, peinture.texture) == ("bois", None)
    assert boite(peinture.faces)[0] == pytest.approx((0.1, 3.9), abs=1e-4)
    assert boite(peinture.faces)[2] == (0.0, PLAFOND_M)
    # toute la face moins le papier peint, au-dessus duquel la peinture reprend
    assert volume(peinture.faces) == pytest.approx((LARGEUR_M * PLAFOND_M - 1.6 * 1.5) * EPAISSEUR_REVETEMENT_M, rel=EPAISSEUR_PRES)


def test_un_soubassement_sans_polygone_s_arrete_a_haut_m(tmp_path: Path):
    objets = maquette_d_essai(tmp_path, revetements_muraux=[{"piece": "piece", "mur": "E1", "materiau": "bois", "haut_m": 0.9}])
    faces = objets["revetement_piece_E1_bois"].faces
    assert boite(faces)[2] == (0.0, 0.9)
    assert volume(faces) == pytest.approx(LARGEUR_M * 0.9 * EPAISSEUR_REVETEMENT_M, rel=EPAISSEUR_PRES)


def test_un_revetement_est_perce_aux_fenetres(tmp_path: Path):
    objets = maquette_d_essai(tmp_path, revetements_muraux=[{"piece": "piece", "mur": "E1", "materiau": "bois"}],
                              fenetres=[{"numero": "F1", "debut": [1.0, 3.0], "fin": [2.2, 3.0]}], hauteurs_menuiseries={"F1": {"allege_m": 1.0, "linteau_m": 2.2}})
    assert volume(objets["revetement_piece_E1_bois"].faces) == pytest.approx((LARGEUR_M * PLAFOND_M - 1.2 * 1.2) * EPAISSEUR_REVETEMENT_M, rel=EPAISSEUR_PRES)


@pytest.mark.parametrize("champs, message", [
    ({"piece": "grenier"}, "piece 'grenier' ou mur 'E4' inconnu du plan"),
    ({"mur": "C9"}, "piece 'ouest' ou mur 'C9' inconnu du plan"),
    ({"mur": "E2"}, "le mur E2 ne borde pas la piece ouest"),
    ({"image": "absente.png"}, "image absente : donnees/textures/absente.png"),
    ({"haut_m": 3.0}, "haut_m 3.0 hors du mur"),
    ({"haut_m": 0}, "haut_m 0 hors du mur"),
    ({"materiau": "marbre"}, r"materiau inconnu : revetement_ouest_E4 \(marbre\)"),
])
def test_un_revetement_invalide_arrete_le_programme(champs: dict, message: str, tmp_path: Path):
    ecrire_image(tmp_path)
    revetement = {"piece": "ouest", "mur": "E4", "image": IMAGE, "largeur_m": 0.5, **champs}
    with pytest.raises(SystemExit, match=message):
        maquette_d_essai(tmp_path, revetements_muraux=[revetement], **DEUX_PIECES)


@pytest.mark.parametrize("cles, message", [
    ({"mobilier": [objet_d_essai("coffre", 1.0, 1.0, 0.5, 0.5)]}, "objet sans hauteur_m : coffre"),
    ({"mobilier": [objet_d_essai("coffre", 1.0, 1.0, 0.5, 0.5, hauteur_m=0.5, materiau="marbre")]}, r"materiau inconnu : coffre \(marbre\)"),
    ({"sols_carrelage": ["piece", "grenier"]}, "sols_carrelage : zone inconnue du plan : grenier"),
])
def test_une_saisie_refusee_par_la_maquette_arrete_le_programme(cles: dict, message: str, tmp_path: Path):
    with pytest.raises(SystemExit, match=message):
        maquette_d_essai(tmp_path, **cles)


def test_les_murs_coupes_ont_un_dessus_a_part_et_les_baies_ouvertes(tmp_path: Path):
    """Une porte dans la cloison et une fenetre dont l'allege est plus haute que la coupe."""
    porte = {"id": "porte", "numero": "D1", "charniere": [2, 1.0], "autre": [2, 1.9], "ouvre": "est"}
    objets = maquette_d_essai(tmp_path, portes=[porte], fenetres=[{"numero": "F1", "debut": [0.5, 3.0], "fin": [1.5, 3.0]}],
                              hauteurs_menuiseries={"D1": {"linteau_m": 2.05}, "F1": {"allege_m": COUPE_M + 0.2, "linteau_m": 2.2}}, **DEUX_PIECES)
    murs, dessus = objets["murs_coupe"], objets["coupe"]
    assert (murs.materiau, dessus.materiau) == ("mur", "coupe")
    assert (min(hauteurs(murs)), max(hauteurs(murs))) == (0.0, COUPE_M)
    assert hauteurs(dessus) == {COUPE_M}
    assert not [face for face in murs.faces if all(z == COUPE_M for *_, z in face)]  # le dessus est dans l'objet coupe seulement

    def couvert(x: float, n: float) -> bool:
        return any(min(p[0] for p in f) <= x <= max(p[0] for p in f) and min(p[1] for p in f) <= n <= max(p[1] for p in f) for f in dessus.faces)

    assert not couvert(2.0, 1.45)  # la baie de la porte
    assert couvert(2.0, 0.5) and couvert(1.0, 3.0)  # la cloison a cote de la porte, et le mur sous la fenetre


def test_une_poutre_va_d_une_face_de_mur_a_l_autre_sous_le_plafond(tmp_path: Path):
    poutre = maquette_d_essai(tmp_path, poutres=[{"debut": [0, 1.5], "fin": [4, 1.5], "retombee_m": 0.3}])["poutre_1"]
    assert poutre.materiau == "mur"
    verifier_boite(poutre.faces, (0.1, 3.9), (1.4, 1.6), (PLAFOND_M - 0.3, PLAFOND_M))  # de l'epaisseur d'un mur (20 cm)


def test_une_poutre_est_coupee_a_la_face_d_un_mur_oblique_et_finit_d_equerre_au_bout_de_son_axe(tmp_path: Path):
    # le mur oblique suit la droite x + n = 1,5 ; sa face interieure est a 10 cm de son axe
    poutre = maquette_d_essai(tmp_path, contour=[[0, 3], [4, 3], [4, 0], [1.5, 0], [0, 1.5]], poutres=[{"debut": [0.75, 0.75], "fin": [3, 0.75], "retombee_m": 0.3}])["poutre_1"]
    face = 1.5 + 0.1 * math.sqrt(2)
    coins = {(round(x, 3), round(n, 3)) for f in poutre.faces for x, n, _ in f}
    attendus = [(face - 0.65, 0.65), (face - 0.85, 0.85), (3, 0.65), (3, 0.85)]
    assert sorted(coins) == [pytest.approx(coin, abs=1e-3) for coin in sorted(attendus)]


def lire_obj(chemin: Path) -> tuple[list[tuple[float, ...]], list[tuple[float, ...]], dict[str, tuple[str, list[list[str]]]]]:
    """Les sommets (v) et les coordonnees d'image (vt) du fichier OBJ, et pour chaque objet son materiau et ses faces."""
    sommets, images, objets, nom = [], [], {}, ""
    for ligne in chemin.read_text(encoding="utf-8").splitlines():
        cle, *mots = ligne.split()
        if cle == "o":
            nom = mots[0]
        elif cle == "usemtl":
            objets[nom] = (mots[0], [])
        elif cle == "v":
            sommets.append(tuple(float(v) for v in mots))
        elif cle == "vt":
            images.append(tuple(float(v) for v in mots))
        elif cle == "f":
            objets[nom][1].append(mots)
    return sommets, images, objets


def test_les_fichiers_obj_et_mtl_se_tiennent_avec_une_image_sur_un_mur(tmp_path: Path):
    ecrire_image(tmp_path)
    plan = piece_d_essai(tmp_path, hauteur_plafond_m=PLAFOND_M, pieces={"piece": {"nom": "Piece", "genre": "piece", "point": [2, 1.5]}},
                         sols_carrelage=["piece"],
                         revetements_muraux=[{"piece": "piece", "mur": "E1", "image": IMAGE, "largeur_m": 0.5, "haut_m": 1.5, "polygone": zone_du_nord(1.0, 2.6)}],
                         plans_de_travail=[objet_d_essai("planche", 0.1, 0.1, 1.0, 0.6, hauteur_m=0.9)],
                         equipements=[objet_d_essai("appareil", 1.5, 0.1, 0.6, 0.6, hauteur_m=0.8), objet_d_essai("cuve", 2.5, 0.1, 0.5, 0.4, hauteur_m=0.8, materiau="inox")],
                         mobilier=[objet_d_essai("coffre", 1.0, 1.0, 0.5, 0.5, hauteur_m=0.5)])
    sortie = tmp_path / "essai.obj"
    nombre = ecrire_maquette(plan, {}, reglages_maquette(charger(tmp_path / "essai.json")), tmp_path / "textures", sortie)
    sommets, images, objets = lire_obj(sortie)
    assert nombre == len(objets)
    assert "mtllib essai.mtl" in sortie.read_text(encoding="utf-8").splitlines()
    attendus = {"sol_piece": "sol_carrelage", "planche": "plan_de_travail", "appareil": "equipement", "cuve": "inox", "coffre": "meuble"}
    assert {nom: objets[nom][0] for nom in attendus} == attendus
    mtl = (tmp_path / "essai.mtl").read_text(encoding="utf-8").splitlines()
    assert {materiau for materiau, _ in objets.values()} == {ligne.split()[1] for ligne in mtl if ligne.startswith("newmtl ")}
    assert mtl[mtl.index("newmtl rayures") + 2] == f"map_Kd ../donnees/textures/{IMAGE}"
    assert all(1 <= int(coin.split("/")[0]) <= len(sommets) for _, faces in objets.values() for face in faces for coin in face)
    # Y vers le haut : un sommet s'ecrit x, z, -n ; le plan de travail va de n = 0,1 a 0,7 et monte a 0,9 m
    planche = [sommets[int(coin) - 1] for face in objets["planche"][1] for coin in face]
    assert (min(y for _, y, _ in planche), max(y for _, y, _ in planche)) == (0.0, 0.9)
    assert (min(z for _, _, z in planche), max(z for _, _, z in planche)) == pytest.approx((-0.7, -0.1), abs=1e-4)
    # seules les faces du papier peint ont des coordonnees d'image : en largeurs d'image le long du mur, en hauteurs d'image depuis le sol
    assert [nom for nom, (_, faces) in objets.items() if any("/" in coin for face in faces for coin in face)] == ["revetement_piece_E1_rayures"]
    coins = [coin.split("/") for face in objets["revetement_piece_E1_rayures"][1] for coin in face]
    assert {int(vt) for _, vt in coins} == set(range(1, len(images) + 1))
    for v, vt in coins:
        x, y, _ = sommets[int(v) - 1]
        u, hauteur = images[int(vt) - 1]
        assert u == pytest.approx(x / 0.5, abs=2e-4)  # le mur va vers l'est, comme le regard de gauche a droite face au nord
        assert hauteur == pytest.approx(y / (0.5 * IMAGE_PX[1] / IMAGE_PX[0]), abs=2e-4)
