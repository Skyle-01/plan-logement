"""Tests de detail des formes 3D de la cuisine (rendu/formes.py) : plan de travail et meubles bas ("cuisine"), evier, meubles hauts, colonnes, four encastre,
et le refus d'une forme inconnue par la maquette. Les boites, les volumes fermes et les noms de chaque forme sont verifies pour tous les essais par test_formes.py,
le decoupage d'une rangee en caissons par test_maquette.py (elements_de_rangee) : ici, les hauteurs, les poignees, les creux et les refus.

Lancer : <python du venv> -m pytest
"""
from pathlib import Path

import pytest
from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from depot import objet_d_essai, piece_d_essai
from plan_logement.rendu.formes import (
    BAC_EVIER_M,
    CUVE_EVIER_M,
    DEBORD_PLATEAU_M,
    FACADE_M,
    HAUT_POIGNEE_FOUR_M,
    JOINT_M,
    MARGE_POIGNEE_FOUR_M,
    MITIGEUR_M,
    PLAGE_ROBINET_M,
    PLANCHE_M,
    PLATEAU_M,
    POIGNEE_COQUILLE_M,
    POIGNEE_FOUR_M,
    RELIEF_CADRE_M,
    REMPLISSAGE_MAX_M,
    RETRAIT_POIGNEE_BASSE_M,
    RETRAIT_POIGNEE_M,
    SOCLE_M,
    TRANCHES_COQUILLE,
    UNE_PORTE_MAX_M,
    VITRINE_MIN_M,
)
from plan_logement.rendu.maquette import objets_maquette, reglages_maquette
from plan_logement.rendu.volumes import Objet
from test_formes import (
    ESSAIS,
    PLAFOND_M,
    Essai,
    X,
    Y,
    boite,
    centres,
    construire,
    hauteurs,
    variante,
    volume,
)

FACES_PAVE = 8  # un pave : 4 faces de cote, et dessus et dessous en deux triangles chacun
FACES_POIGNEE = FACES_PAVE * TRANCHES_COQUILLE  # une poignee coquille : un pave par tranche
HAUTEUR_COQUILLE_M = POIGNEE_COQUILLE_M[1]
RETRAIT_FACADES_M = DEBORD_PLATEAU_M + FACADE_M  # du bord du plateau a l'arriere des facades
LIMITE_FACADES_M = RETRAIT_FACADES_M + RELIEF_CADRE_M + 1e-3  # du bord du plateau au devant du cadre en relief d'une facade, au mm pres


def objets(essai: Essai, dossier: Path) -> dict[str, Objet]:
    """Les objets 3D de l'essai, par nom."""
    return {objet.nom: objet for objet in construire(essai, dossier)}


def sans_champ(nom: str, cle: str) -> Essai:
    """L'essai `nom` de ESSAIS, sans ce champ."""
    essai = ESSAIS[nom]
    return essai._replace(champs={k: v for k, v in essai.champs.items() if k != cle})


def empreinte(objet: Objet, z: float) -> BaseGeometry:
    """La forme vue de dessus (m) des faces horizontales de `objet` a la hauteur z : l'union de leurs triangles."""
    return unary_union([Polygon([(x, n) for x, n, _ in face]) for face in objet.faces if all(abs(s[2] - z) < 1e-6 for s in face)])


def cote_de(essai: Essai, i: int) -> LineString:
    """Le cote i (du point i au suivant, voir objet_d_essai) du rectangle de l'essai, en m."""
    largeur, profondeur = essai.taille
    points = [(X, Y), (X + largeur, Y), (X + largeur, Y + profondeur), (X, Y + profondeur)]
    return LineString([points[i], points[(i + 1) % 4]])


def z_poignee_en_haut(z_haut_porte: float) -> float:
    """Le centre d'une poignee coquille posee en haut d'une porte (meuble bas), sous le haut de la porte."""
    return z_haut_porte - RETRAIT_POIGNEE_BASSE_M - HAUTEUR_COQUILLE_M / 2


def z_poignee_en_bas(z_bas_porte: float) -> float:
    """Le centre d'une poignee coquille posee en bas d'une porte (meuble haut), au-dessus du bas de la porte."""
    return z_bas_porte + RETRAIT_POIGNEE_BASSE_M + HAUTEUR_COQUILLE_M / 2


def test_cuisine_plateau_de_4_cm_creuse_de_l_evier_sur_un_caisson_en_retrait_des_facades(tmp_path: Path):
    essai = ESSAIS["cuisine"]
    haut = essai.champs["hauteur_m"]
    dessous = round(haut - PLATEAU_M, 4)
    lave_vaisselle, evier_creuse = (Polygon(voisin["polygone"]) for voisin in essai.voisins)
    plateau, caisson = (objets(essai, tmp_path)[nom] for nom in ("essai", "essai_caisson"))
    assert (plateau.materiau, caisson.materiau) == ("plan_de_travail", "facade_cuisine_bas")
    assert hauteurs(plateau) == {dessous, haut}
    assert hauteurs(caisson) == {0.0, SOCLE_M, dessous}  # le socle puis le caisson, sous le plateau
    dans_le_creux = evier_creuse.centroid
    assert not empreinte(plateau, haut).intersects(dans_le_creux) and not empreinte(caisson, dessous).intersects(dans_le_creux)
    devant_le_lave_vaisselle = lave_vaisselle.centroid
    assert empreinte(plateau, haut).contains(devant_le_lave_vaisselle) and empreinte(caisson, dessous).contains(devant_le_lave_vaisselle)
    sous_le_debord = Point(devant_le_lave_vaisselle.x, Y + essai.taille[1] - DEBORD_PLATEAU_M / 2)  # le plateau depasse des facades, le caisson s'arrete derriere elles
    assert empreinte(plateau, haut).contains(sous_le_debord) and not empreinte(caisson, dessous).intersects(sous_le_debord)


def test_cuisine_facades_le_long_du_cote_donne_avec_une_poignee_par_porte_et_par_panneau(tmp_path: Path):
    essai = ESSAIS["cuisine"]
    haut = essai.champs["hauteur_m"]
    o = objets(essai, tmp_path)
    facades, poignees = o["essai_facades"], o["essai_poignees"]
    assert (facades.materiau, poignees.materiau) == ("facade_cuisine_bas", "laiton")
    cote = cote_de(essai, 2)
    assert all(cote.distance(Point(x, n)) <= LIMITE_FACADES_M for face in facades.faces for x, n, _ in face)
    assert min(hauteurs(facades)) == pytest.approx(SOCLE_M + JOINT_M) and max(hauteurs(facades)) == pytest.approx(haut - PLATEAU_M - JOINT_M)
    # le caisson de 80 cm a deux portes, le panneau du lave-vaisselle une poignee, puis les caissons de 60 et de 40 cm une porte chacun
    assert len(poignees.faces) == 5 * FACES_POIGNEE
    milieux = centres(poignees, FACES_POIGNEE)
    lave_vaisselle = Polygon(essai.voisins[0]["polygone"])
    assert sum(lave_vaisselle.bounds[0] < c[0] < lave_vaisselle.bounds[2] for c in milieux) == 1
    assert all(c[2] == pytest.approx(z_poignee_en_haut(haut - PLATEAU_M - JOINT_M), abs=1e-3) for c in milieux)


def test_cuisine_une_poignee_par_tiroir_et_une_fileuse_plate_sans_poignee(tmp_path: Path):
    essai = ESSAIS["cuisine a tiroirs"]
    caissons = [largeur for largeur in essai.champs["caissons_m"]["2"][0] if largeur != "reste"]  # les largeurs donnees, le reste est une fileuse
    largeur_fileuse = essai.taille[0] - sum(caissons)
    assert 0.0 < largeur_fileuse < REMPLISSAGE_MAX_M
    o = objets(essai, tmp_path)
    facades, poignees = o["essai_facades"], o["essai_poignees"]
    tiroirs = essai.champs["tiroirs"]["2"]
    assert len(poignees.faces) == len(caissons) * tiroirs * FACES_POIGNEE
    milieux = centres(poignees, FACES_POIGNEE)
    assert len({round(c[2], 4) for c in milieux}) == tiroirs  # les tiroirs d'une colonne sont l'un sur l'autre
    assert min(c[0] for c in milieux) > X + largeur_fileuse  # la fileuse est au bout, sans poignee
    (ouest, _), _, _ = boite(facades.faces)
    assert ouest == pytest.approx(X + JOINT_M / 2, abs=1e-3)  # mais elle est dessinee


def test_cuisine_facades_sur_deux_cotes_qui_se_suivent_sans_se_chevaucher(tmp_path: Path):
    essai = variante("cuisine a tiroirs", facades=[1, 2], caissons_m={"1": [["reste"]], "2": [[ESSAIS["cuisine a tiroirs"].champs["caissons_m"]["2"][0][0], "reste"]]})
    facades = objets(essai, tmp_path)["essai_facades"]
    cotes = unary_union([cote_de(essai, 1), cote_de(essai, 2)])
    assert all(cotes.distance(Point(x, n)) <= LIMITE_FACADES_M for face in facades.faces for x, n, _ in face)
    largeur, profondeur = essai.taille
    sommets = [(x, n) for face in facades.faces for x, n, _ in face]
    assert any(x > X + largeur - LIMITE_FACADES_M and n < Y + profondeur - 2 * RETRAIT_FACADES_M for x, n in sommets)  # une rangee le long du cote est
    assert any(n > Y + profondeur - LIMITE_FACADES_M and x < X + largeur - 2 * RETRAIT_FACADES_M for x, n in sommets)  # une rangee le long du cote nord
    dessous = [Polygon([(x, n) for x, n, _ in face]) for face in facades.faces if all(abs(z - min(hauteurs(facades))) < 1e-6 for _, _, z in face)]
    assert sum(p.area for p in dessous) == pytest.approx(unary_union(dessous).area, rel=1e-6)  # chaque rangee s'arrete devant l'autre : aucun recouvrement


def test_cuisine_panneau_sur_toute_la_largeur_de_l_equipement_au_jeu_pres(tmp_path: Path):
    essai = ESSAIS["cuisine"]
    lave_vaisselle = Polygon(essai.voisins[0]["polygone"])
    haut_facades = essai.champs["hauteur_m"] - PLATEAU_M - JOINT_M
    facades = empreinte(objets(essai, tmp_path)["essai_facades"], haut_facades)
    devant = Point(lave_vaisselle.centroid.x, Y + essai.taille[1] - DEBORD_PLATEAU_M - FACADE_M / 2)
    panneau = next(p for p in facades.geoms if p.contains(devant))
    assert panneau.bounds[0] == pytest.approx(lave_vaisselle.bounds[0], abs=2 * JOINT_M)
    assert panneau.bounds[2] == pytest.approx(lave_vaisselle.bounds[2], abs=2 * JOINT_M)


@pytest.mark.parametrize("champs, message", [({"facades": []}, "facades doit nommer"), ({"facades": [2, 6]}, "facades hors du polygone"),
                                             ({"facades": [2, 3]}, r"caissons_m doit donner les caissons des cotes \[3\]"),
                                             ({"panneaux": ["lave_linge"]}, "panneaux : lave_linge n'est pas un equipement"),
                                             ({"trous": ["bassine"]}, "trous : bassine n'est pas un equipement"),
                                             ({"trous": ["bac_lointain"]}, "trous : bac_lointain ne touche pas le polygone"),
                                             ({"caissons_m": {"2": [["reste"]]}}, "caissons_m du cote 2 : 2 listes de caissons attendues"),
                                             ({"caissons_m": {"2": [["reste"], [ESSAIS["cuisine"].champs["caissons_m"]["2"][1][0]]]}}, "caissons_m du cote 2 : les caissons"),
                                             ({"tiroirs": {"3": 3}}, r"tiroirs hors des cotes de facades : \[3\]")])
def test_une_cuisine_invalide_arrete_le_programme(champs: dict, message: str, tmp_path: Path):
    voisin_lointain = objet_d_essai("bac_lointain", X, Y + 3 * ESSAIS["cuisine"].taille[1], *ESSAIS["evier"].taille)
    essai = variante("cuisine", **champs)._replace(voisins=(*ESSAIS["cuisine"].voisins, voisin_lointain))
    with pytest.raises(SystemExit, match=f"cuisine essai : {message}"):
        construire(essai, tmp_path)


@pytest.mark.parametrize("nom, au_bout_debut", [("evier", True), ("evier, bac a la fin", False)])
def test_evier_cuve_au_bout_du_bac_et_mitigeur_col_de_cygne_au_dessus_du_bord(nom: str, au_bout_debut: bool, tmp_path: Path):
    essai = ESSAIS[nom]
    largeur, profondeur = essai.taille
    base, hauteur = essai.champs["base_m"], essai.champs["hauteur_m"]
    haut = base + hauteur
    o = objets(essai, tmp_path)
    bloc, robinet = o["essai"], o["essai_robinet"]
    assert (bloc.materiau, robinet.materiau) == ("inox", "laiton")
    fond_du_bac = round(haut - CUVE_EVIER_M[2], 4)
    assert hauteurs(bloc) == {base, fond_du_bac, round(haut, 4)}
    ouest, sud, est, nord = empreinte(bloc, fond_du_bac).bounds
    assert est - ouest == pytest.approx(BAC_EVIER_M, abs=5e-3)
    bout = ouest - X if au_bout_debut else X + largeur - est
    assert bout == pytest.approx(CUVE_EVIER_M[0], abs=5e-3)  # le bac touche le bout, a un bord pres
    assert (sud, nord) == pytest.approx((Y + PLAGE_ROBINET_M + CUVE_EVIER_M[0], Y + profondeur - CUVE_EVIER_M[0]), abs=5e-3)  # la plage du mitigeur le long du mur, puis le bord
    (col_ouest, _), (_, bec_nord), (bas_robinet, haut_robinet) = boite(robinet.faces)
    assert (bas_robinet, haut_robinet) == pytest.approx((haut, haut + MITIGEUR_M[1]), abs=5e-4)
    assert col_ouest == pytest.approx((ouest + est) / 2 - MITIGEUR_M[0] / 2, abs=5e-3)  # le col est au milieu du bac
    assert bec_nord == pytest.approx(Y + PLAGE_ROBINET_M / 2 + MITIGEUR_M[2], abs=5e-4)  # le bec avance de MITIGEUR_M[2] depuis l'axe du col


@pytest.mark.parametrize("champs, message", [({"bac": "milieu"}, "bac doit etre"), ({"bac": None}, "bac doit etre"), ({"hauteur_m": CUVE_EVIER_M[2]}, "profondeur de la cuve")])
def test_un_evier_invalide_arrete_le_programme(champs: dict, message: str, tmp_path: Path):
    with pytest.raises(SystemExit, match=f"evier essai : .*{message}"):
        construire(variante("evier", **champs), tmp_path)


def test_meuble_haut_vitre_avec_deux_portes_leurs_poignees_et_de_la_vaisselle_dans_le_caisson(tmp_path: Path):
    essai = ESSAIS["meuble_haut vitre"]
    largeur, profondeur = essai.taille
    base, hauteur, bandeau = essai.champs["base_m"], essai.champs["hauteur_m"], essai.champs["bandeau_m"]
    haut = base + hauteur
    o = objets(essai, tmp_path)
    assert list(o) == ["essai", "essai_portes", "essai_vitres", "essai_poignees", "essai_vaisselle"]
    assert [objet.materiau for objet in o.values()] == ["facade_cuisine_haut", "facade_cuisine_haut", "verre_interieur", "laiton", "sanitaire"]
    assert len(o["essai_vitres"].faces) == 2 * FACES_PAVE  # une vitre par porte
    assert len(o["essai_poignees"].faces) == 2 * FACES_POIGNEE
    assert min(hauteurs(o["essai_portes"])) == pytest.approx(base + bandeau + JOINT_M / 2)  # les portes sont au-dessus du bandeau
    gauche, droite = sorted(centres(o["essai_poignees"], FACES_POIGNEE))
    ecart = RETRAIT_POIGNEE_M + JOINT_M / 2  # une poignee est a RETRAIT_POIGNEE_M du bord ou les portes se rejoignent, au demi-joint pres
    assert (gauche[0], droite[0]) == pytest.approx((X + largeur / 2 - ecart, X + largeur / 2 + ecart), abs=1e-3)
    vaisselle = [sommet for face in o["essai_vaisselle"].faces for sommet in face]
    emprise = box(X, Y, X + largeur, Y + profondeur).buffer(1e-4)
    assert all(emprise.contains(Point(x, n)) for x, n, _ in vaisselle)  # dans l'emprise du meuble
    assert min(z for _, _, z in vaisselle) >= base + bandeau - 1e-6  # sur le plancher, au haut du bandeau
    assert max(z for _, _, z in vaisselle) <= haut - PLANCHE_M + 1e-6  # sous le dessus
    assert round(base + bandeau, 4) in {round(z, 4) for _, _, z in vaisselle}  # une pile est posee sur le plancher


def test_meuble_haut_pose_sa_vaisselle_a_mi_profondeur(tmp_path: Path):
    essai = ESSAIS["meuble_haut vitre"]
    profondeur = essai.taille[1]
    vaisselle = [sommet for face in objets(essai, tmp_path)["essai_vaisselle"].faces for sommet in face]
    milieu = (Y + PLANCHE_M + Y + profondeur - FACADE_M) / 2  # entre le fond (les planches) et l'arriere des portes
    assert (min(n for _, n, _ in vaisselle) + max(n for _, n, _ in vaisselle)) / 2 == pytest.approx(milieu, abs=5e-3)


@pytest.mark.parametrize("bandeau", [-JOINT_M, ESSAIS["meuble_haut vitre"].champs["hauteur_m"] - VITRINE_MIN_M, ESSAIS["meuble_haut vitre"].champs["hauteur_m"]], ids=["negatif", "sans_vitrine", "toute_la_hauteur"])
def test_un_meuble_haut_au_bandeau_invalide_arrete_le_programme(bandeau: float, tmp_path: Path):
    with pytest.raises(SystemExit, match="meuble_haut essai : bandeau_m doit etre"):
        construire(variante("meuble_haut vitre", bandeau_m=bandeau), tmp_path)


@pytest.mark.parametrize("portes", [None, "vitre"])
def test_un_meuble_haut_au_genre_de_portes_invalide_arrete_le_programme(portes: str | None, tmp_path: Path):
    with pytest.raises(SystemExit, match="meuble_haut essai : portes doit etre"):
        construire(variante("meuble_haut plein", portes=portes), tmp_path)


@pytest.mark.parametrize("largeur", [ESSAIS["meuble_haut plein"].taille[0], UNE_PORTE_MAX_M])
def test_meuble_haut_de_60_cm_ou_moins_a_portes_pleines_sans_bandeau_a_une_porte_et_sa_poignee_au_milieu(largeur: float, tmp_path: Path):
    essai = ESSAIS["meuble_haut plein"]._replace(taille=(largeur, ESSAIS["meuble_haut plein"].taille[1]))
    o = objets(essai, tmp_path)
    assert [(nom, objet.materiau) for nom, objet in o.items()] == [("essai", "facade_cuisine_haut"), ("essai_portes", "facade_cuisine_haut"), ("essai_poignees", "laiton")]
    assert min(hauteurs(o["essai_portes"])) == pytest.approx(essai.champs["base_m"] + JOINT_M / 2)  # la porte descend jusqu'en bas : pas de bandeau
    (poignee,) = centres(o["essai_poignees"], FACES_POIGNEE)
    assert poignee[0] == pytest.approx(X + largeur / 2, abs=1e-3)  # au milieu de la largeur
    assert poignee[2] == pytest.approx(z_poignee_en_bas(essai.champs["base_m"] + JOINT_M / 2), abs=1e-3)  # en bas de la porte


def test_colonne_au_sol_a_trois_portes_et_trois_poignees(tmp_path: Path):
    essai = ESSAIS["colonne"]
    hauteur = essai.champs["hauteur_m"]
    bas, milieu = essai.champs["portes_m"]
    o = objets(essai, tmp_path)
    assert [objet.materiau for objet in o.values()] == ["facade_cuisine_haut", "facade_cuisine_haut", "laiton"]
    assert max(hauteurs(o["essai"])) == pytest.approx(hauteur)
    assert max(hauteurs(o["essai_portes"])) == pytest.approx(hauteur - JOINT_M)
    assert len(o["essai_poignees"].faces) == 3 * FACES_POIGNEE
    z_bas, z_milieu, z_haut = (c[2] for c in sorted(centres(o["essai_poignees"], FACES_POIGNEE), key=lambda c: c[2]))
    # celle de la porte du bas est en haut de sa porte (comme un meuble bas), les autres en bas de la leur
    assert (z_bas, z_milieu, z_haut) == pytest.approx((z_poignee_en_haut(bas - JOINT_M / 2), z_poignee_en_bas(bas + JOINT_M / 2), z_poignee_en_bas(milieu + JOINT_M / 2)), abs=1e-3)


@pytest.mark.parametrize("portes", [[ESSAIS["colonne"].champs["portes_m"][1], ESSAIS["colonne"].champs["portes_m"][0]],
                                    [ESSAIS["colonne"].champs["portes_m"][0]] * 2,
                                    [SOCLE_M, ESSAIS["colonne"].champs["portes_m"][1]],
                                    [ESSAIS["colonne"].champs["portes_m"][0], ESSAIS["colonne"].champs["hauteur_m"]]], ids=["decroissantes", "egales", "au_socle", "au_sommet"])
def test_une_colonne_aux_separations_invalides_arrete_le_programme(portes: list[float], tmp_path: Path):
    with pytest.raises(SystemExit, match="colonne essai : portes_m doit etre croissant"):
        construire(variante("colonne", portes_m=portes), tmp_path)


def test_colonne_en_l_air_sans_socle_a_une_porte_et_une_poignee_en_bas(tmp_path: Path):
    essai = ESSAIS["colonne en hauteur"]
    base, haut = essai.champs["base_m"], essai.champs["base_m"] + essai.champs["hauteur_m"]
    o = objets(essai, tmp_path)
    assert [objet.materiau for objet in o.values()] == ["facade_cuisine_haut", "facade_cuisine_haut", "laiton"]
    assert hauteurs(o["essai"]) == {base, round(haut, 4)}  # un seul caisson de la base au dessus : pas de socle sous lui
    assert min(hauteurs(o["essai_portes"])) == pytest.approx(base + JOINT_M) and max(hauteurs(o["essai_portes"])) == pytest.approx(haut - JOINT_M)
    (poignee,) = centres(o["essai_poignees"], FACES_POIGNEE)
    assert poignee[2] == pytest.approx(z_poignee_en_bas(base + JOINT_M), abs=1e-3)  # en bas de la porte, comme un meuble haut


def test_colonne_au_sol_sans_separations_a_une_porte_et_sa_poignee_en_haut(tmp_path: Path):
    essai = sans_champ("colonne", "portes_m")
    hauteur = essai.champs["hauteur_m"]
    o = objets(essai, tmp_path)
    assert min(hauteurs(o["essai"])) == 0.0 and SOCLE_M in hauteurs(o["essai"])  # le socle est conserve au sol
    assert len(o["essai_poignees"].faces) == FACES_POIGNEE
    (poignee,) = centres(o["essai_poignees"], FACES_POIGNEE)
    assert poignee[2] == pytest.approx(z_poignee_en_haut(hauteur - JOINT_M), abs=1e-3)


def test_une_colonne_en_l_air_aux_separations_invalides_arrete_le_programme(tmp_path: Path):
    essai = ESSAIS["colonne en hauteur"]
    base, haut = essai.champs["base_m"], essai.champs["base_m"] + essai.champs["hauteur_m"]
    with pytest.raises(SystemExit, match=f"colonne essai : portes_m doit etre croissant, entre {base} et {round(haut, 4)}"):
        construire(variante("colonne en hauteur", portes_m=[base]), tmp_path)


def test_colonne_en_l_air_a_deux_portes_a_les_deux_poignees_en_bas_de_leur_porte(tmp_path: Path):
    essai = ESSAIS["colonne en hauteur"]
    base, hauteur = essai.champs["base_m"], essai.champs["hauteur_m"]
    separation = base + hauteur / 2  # entre la base et le haut
    o = objets(variante("colonne en hauteur", portes_m=[separation]), tmp_path)
    bas, haut = sorted(centres(o["essai_poignees"], FACES_POIGNEE), key=lambda c: c[2])
    assert (bas[2], haut[2]) == pytest.approx((z_poignee_en_bas(base + JOINT_M), z_poignee_en_bas(separation + JOINT_M / 2)), abs=1e-3)


def test_four_encastre_porte_noire_au_ras_du_plateau_et_poignee_doree_devant(tmp_path: Path):
    essai = ESSAIS["four"]
    largeur, profondeur = essai.taille
    base, hauteur = essai.champs["base_m"], essai.champs["hauteur_m"]
    haut = base + hauteur
    o = objets(essai, tmp_path)
    porte, poignee = o["essai"], o["essai_poignee"]
    assert (porte.materiau, poignee.materiau) == ("noir", "laiton")
    (ouest, est), (sud, nord), (bas_porte, haut_porte) = boite(porte.faces)
    assert (bas_porte, haut_porte) == pytest.approx((base, haut), abs=5e-4)
    assert (ouest, est) == pytest.approx((X + JOINT_M / 2, X + largeur - JOINT_M / 2), abs=5e-4)  # sur toute la largeur, a un demi-joint de chaque bout
    assert nord == pytest.approx(Y + profondeur, abs=5e-4)  # la face avant est au ras du bord avant du plateau
    assert sud == pytest.approx(Y + profondeur - (DEBORD_PLATEAU_M - RELIEF_CADRE_M) + 1e-3, abs=5e-4)  # la face arriere est devant le relief du cadre du panneau
    (ouest_p, est_p), (_, nord_p), (bas_p, haut_p) = boite(poignee.faces)
    assert nord_p == pytest.approx(Y + profondeur + POIGNEE_FOUR_M[1], abs=5e-4)  # a POIGNEE_FOUR_M[1] devant la porte
    assert (ouest_p, est_p) == pytest.approx((X + MARGE_POIGNEE_FOUR_M, X + largeur - MARGE_POIGNEE_FOUR_M), abs=5e-4)
    assert (bas_p + haut_p) / 2 == pytest.approx(haut - HAUT_POIGNEE_FOUR_M, abs=5e-4)  # pres du haut de la porte, sous lui
    assert haut_p - bas_p == pytest.approx(POIGNEE_FOUR_M[0], abs=5e-4)
    section, saillie = POIGNEE_FOUR_M
    longueur_barre = largeur - 2 * MARGE_POIGNEE_FOUR_M
    assert volume(poignee.faces) == pytest.approx(section * section * (longueur_barre + 2 * (saillie - section)), rel=1e-3)  # la barre et deux pattes de meme section


@pytest.mark.parametrize("cle", ["plans_de_travail", "equipements", "mobilier"])
def test_une_forme_inconnue_arrete_le_programme(cle: str, tmp_path: Path):
    table = ESSAIS["table"]
    objet = objet_d_essai("essai", X, Y, *table.taille, forme="armoire", hauteur_m=table.champs["hauteur_m"])
    plan = piece_d_essai(tmp_path, pieces={"salle": {"nom": "salle", "genre": "piece", "point": [X + table.taille[0] / 2, Y + table.taille[1] / 2]}}, **{cle: [objet]})
    with pytest.raises(SystemExit, match=r"forme inconnue : essai \(armoire\)"):
        objets_maquette(plan, {}, reglages_maquette({"hauteur_plafond_m": PLAFOND_M}), tmp_path)
