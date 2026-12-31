"""Tests des formes de rangement (rendu/formes.py) : la bibliotheque (grille, vaisselle, bas ferme et niche, cases et tele, etageres) et le dressing (facades, poignees,
tringles, vetements). Les tailles viennent de ESSAIS (test_formes.py) ; test_formes.py verifie deja la boite de chaque forme, les volumes fermes, un dressing ouvert dans la piece,
une case qui finit au bord du meuble et une case qui en depasse de 1 mm.

Lancer : <python du venv> -m pytest
"""
import math
from collections import defaultdict
from pathlib import Path

import pytest
from shapely.geometry import Point, Polygon

from depot import objet_d_essai, piece_d_essai
from plan_logement.rendu.formes import (
    BAS_FERME_M,
    CORNICHE_M,
    COULEURS_VETEMENTS,
    DEBORD_CORNICHE_M,
    FACADE_M,
    FORMES,
    HAUT_BAS_M,
    HAUTEUR_TRINGLE_M,
    JOINT_M,
    LIVRES,
    NICHE_M,
    OUVERTURE_PORTE_DEG,
    PLANCHE_M,
    RELIEF_CADRE_M,
    RETRAIT_POIGNEE_M,
    SAILLIE_POIGNEE_M,
    SOCLE_M,
    TABLETTE_PENDERIE_M,
    TIRAGE_TIROIR_M,
    TRINGLE_M,
)
from plan_logement.rendu.volumes import Face, Objet, Point3D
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
)

BIBLIOTHEQUE = ESSAIS["bibliotheque"]
EN_HAUTEUR = ESSAIS["bibliotheque en hauteur"]
A_NICHE = ESSAIS["bibliotheque a niche et vaisselle"]
A_CASES = ESSAIS["bibliotheque a cases"]
DRESSING = ESSAIS["dressing"]


def sommets_de(objets: list[Objet]) -> list[Point3D]:
    return [s for objet in objets for face in objet.faces for s in face]


def sans_vaisselle(essai: Essai) -> Essai:
    return essai._replace(champs={cle: valeur for cle, valeur in essai.champs.items() if cle != "vaisselle"})


def aires_du_dessus(faces: list[Face]) -> dict[float, float]:
    """Par hauteur z (au dixieme de mm), l'aire (m2) des faces horizontales tournees vers le haut (sens inverse des aiguilles d'une montre vues de dessus)."""
    aires: dict[float, float] = defaultdict(float)
    for face in faces:
        if len({round(z, 4) for _, _, z in face}) == 1:
            aire = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(face, face[1:] + face[:1], strict=True)) / 2
            if aire > 0:
                aires[round(face[0][2], 4)] += aire
    return aires


def test_une_bibliotheque_a_un_bati_et_des_livres_de_couleurs_variees_toujours_les_memes(tmp_path: Path):
    objets = construire(EN_HAUTEUR, tmp_path)
    bati, *livres = objets
    assert (bati.nom, bati.materiau) == ("essai", "bibliotheque")
    assert livres and len({o.materiau for o in livres}) == len(livres)  # un objet par couleur
    assert all(o.nom == f"essai_{o.materiau}" and o.materiau in LIVRES for o in livres)
    base, haut = EN_HAUTEUR.hauteurs
    hauteurs = [z for _, _, z in sommets_de(livres)]
    assert min(hauteurs) >= base + PLANCHE_M - 1e-6 and max(hauteurs) <= haut - PLANCHE_M + 1e-6  # entre la planche du bas et celle du haut
    assert construire(EN_HAUTEUR, tmp_path) == objets  # les memes livres a chaque generation


@pytest.mark.parametrize("champs, materiau", [({}, "bibliotheque"), ({"materiau": "bois"}, "bois")])
def test_le_bati_d_une_bibliotheque_a_le_materiau_de_son_champ(champs: dict, materiau: str, tmp_path: Path):
    essai = BIBLIOTHEQUE._replace(champs={**BIBLIOTHEQUE.champs, **champs})
    assert construire(essai, tmp_path)[0].materiau == materiau


def test_une_bibliotheque_a_vaisselle_n_a_pas_de_livres_et_une_pile_sur_chaque_planche(tmp_path: Path):
    bati, vaisselle = construire(A_NICHE, tmp_path)  # pas de livres
    assert (bati.nom, vaisselle.nom, vaisselle.materiau) == ("essai", "essai_vaisselle", "sanitaire")
    hauteurs = {round(z, 4) for _, _, z in sommets_de([vaisselle])}
    planches = [BAS_FERME_M + NICHE_M, *A_NICHE.champs["etageres_m"]]
    assert {round(z, 4) for z in planches} <= hauteurs
    assert min(hauteurs) == pytest.approx(BAS_FERME_M + NICHE_M)  # rien dans le bas ferme


def test_une_bibliotheque_au_sol_a_un_bas_ferme_et_une_niche_sans_livres(tmp_path: Path):
    livres = sommets_de(construire(sans_vaisselle(A_NICHE), tmp_path)[1:])
    assert min(z for _, _, z in livres) == pytest.approx(BAS_FERME_M + NICHE_M)  # ni dans le bas ferme, ni dans la niche


def test_une_bibliotheque_au_sol_sans_niche_a_des_livres_sur_le_bas_ferme(tmp_path: Path):
    livres = sommets_de(construire(BIBLIOTHEQUE, tmp_path)[1:])
    assert min(z for _, _, z in livres) == pytest.approx(BAS_FERME_M)


def test_une_bibliotheque_a_cases_a_des_planches_aux_bords_des_cases_et_une_tele_sans_livres(tmp_path: Path):
    largeur, _ = A_CASES.taille
    _, droite, bas, haut = A_CASES.champs["cases"][0]  # la case de la tele : du bout gauche du meuble vue de face jusqu'a `droite`
    objets = construire(A_CASES, tmp_path)
    bati, tele = objets[0], objets[-1]
    assert (bati.materiau, tele.nom, tele.materiau) == ("bibliotheque", "essai_tele", "noir")
    horizontales = {round(face[0][2], 4) for face in bati.faces if len({round(z, 4) for _, _, z in face}) == 1}
    # une planche de PLANCHE_M est centree sur le bord de la case du bas (dessous et dessus) ; en haut, la planche finit au bord du meuble
    attendues = {bas - PLANCHE_M / 2, bas + PLANCHE_M / 2, haut - PLANCHE_M, haut}
    assert {round(z, 4) for z in attendues} <= horizontales
    assert min(z for _, _, z in sommets_de([tele])) == pytest.approx(bas + PLANCHE_M / 2)  # posee sur la planche de sa case
    # la tele est dans la premiere case, du bout gauche vue de face, qui est l'est du plan : aucun livre dans cette case
    livres = sommets_de(objets[1:-1])
    assert livres
    assert all(x <= X + largeur - droite + 1e-4 for x, _, _ in livres)
    assert min(z for _, _, z in livres) == pytest.approx(bas + PLANCHE_M / 2)  # rien dans la case du bas, entre les pieds


@pytest.mark.parametrize("champs, message", [({"cases": [[0, 1.22, 0, 1.03], [0.31, 1.68, 0, 1.03]]}, "les cases 0 et 1 se chevauchent"),
                                             ({"cases": [[0, 1.68, 0, 1.03]], "tele": 1}, "tele doit etre le rang d'une case"),
                                             ({"cases": [[0, 1.68, 0, 1.03]], "tele": -1}, "tele doit etre le rang d'une case")])
def test_des_cases_fausses_arretent_le_programme(champs: dict, message: str, tmp_path: Path):
    essai = A_CASES._replace(champs={**A_CASES.champs, **champs})
    with pytest.raises(SystemExit, match=f"bibliotheque essai : .*{message}"):
        construire(essai, tmp_path)


@pytest.mark.parametrize("essai", [BIBLIOTHEQUE, EN_HAUTEUR], ids=["au sol", "en hauteur"])
def test_les_planches_d_une_bibliotheque_ont_leur_dessus_aux_hauteurs_donnees_sur_toute_la_surface(essai: Essai, tmp_path: Path):
    """Le dessus d'une planche est a la hauteur de etageres_m, quelle que soit la base du meuble : deux bibliotheques qui ont les memes hauteurs ont leurs etageres alignees."""
    base, haut = essai.hauteurs
    premier = BAS_FERME_M if base == 0.0 else base + PLANCHE_M  # le dessus de la planche du bas
    aires = aires_du_dessus(construire(essai, tmp_path)[0].faces)
    largeur, profondeur = essai.taille
    for z in [premier, *essai.champs["etageres_m"], haut]:
        assert aires[round(z, 4)] >= largeur * profondeur - 1e-6, z  # toute la longueur et toute la profondeur


@pytest.mark.parametrize("etageres_m", [[1.93], [1.62, 1.33], [BAS_FERME_M]], ids=["trop haute", "decroissantes", "dans le bas ferme"])
def test_des_etageres_hors_de_la_bibliotheque_arretent_le_programme(etageres_m: list[float], tmp_path: Path):
    essai = BIBLIOTHEQUE._replace(champs={**BIBLIOTHEQUE.champs, "etageres_m": etageres_m})
    with pytest.raises(SystemExit, match="bibliotheque essai : etageres_m doit croitre"):
        construire(essai, tmp_path)


@pytest.mark.parametrize("forme_du_polygone", ["triangle", "trapeze"])
def test_une_bibliotheque_qui_n_est_pas_un_rectangle_ni_un_parallelogramme_arrete_le_programme(forme_du_polygone: str, tmp_path: Path):
    objet = objet_d_essai("essai", X, Y, *BIBLIOTHEQUE.taille, forme="bibliotheque", **BIBLIOTHEQUE.champs)
    plan = piece_d_essai(tmp_path, equipements=[objet])
    lu = plan.equipements[0]
    (xa, ya), *autres = lu["polygone"]
    polygone = lu["polygone"][:3] if forme_du_polygone == "triangle" else [(xa + 0.31 * plan.S, ya), *autres]  # le premier cote est plus court que celui d'en face
    with pytest.raises(SystemExit, match="bibliotheque essai : le polygone doit etre un rectangle ou un parallelogramme"):
        FORMES["bibliotheque"]({**lu, "polygone": polygone}, plan, PLAFOND_M)


# le dressing de ESSAIS : 2,7 m de large, soit trois paires de portes (six colonnes) ; le mur du sud est derriere lui, la face avant est au nord
PAIRES = 3
COLONNES = 2 * PAIRES
LARGEUR, PROFONDEUR = DRESSING.taille
LARGEUR_COLONNE = LARGEUR / COLONNES
HAUTEUR = DRESSING.hauteurs[1]
NOMBRE_POIGNEES = COLONNES + 4 + 3 * (PAIRES - 2)  # les portes hautes, les quatre portes basses des paires des bouts, trois tiroirs par paire du milieu
FERMES = ("essai", "essai_tringles", "essai_facades_fermees", "essai_poignees_fermees")


@pytest.fixture(scope="module")
def dressing(tmp_path_factory: pytest.TempPathFactory) -> dict[str, Objet]:
    return {objet.nom: objet for objet in construire(DRESSING, tmp_path_factory.mktemp("dressing"))}


def faces_de(dressing: dict[str, Objet], *noms: str) -> list[Face]:
    return [face for nom in noms for face in dressing[nom].faces]


def distance_au_fond(n: float) -> float:
    """La distance d'un point au fond du dressing, contre le mur du sud."""
    return n - Y


def au_milieu(x: float) -> bool:
    """Vrai si x est dans la paire du milieu, celle des tiroirs."""
    return X + 2 * LARGEUR_COLONNE < x < X + LARGEUR - 2 * LARGEUR_COLONNE


def test_un_dressing_ferme_ne_depasse_de_son_emprise_que_par_la_corniche_les_cadres_et_les_poignees(dressing: dict[str, Objet]):
    assert (dressing["essai"].materiau, dressing["essai_facades_fermees"].materiau) == ("bibliotheque", "bibliotheque")
    nord = Y + PROFONDEUR
    # chaque objet depasse de l'avant de sa propre saillie : le meuble par la corniche, les facades par le relief de leurs cadres, les poignees par leur saillie
    for nom, saillie in (("essai", DEBORD_CORNICHE_M), ("essai_facades_fermees", RELIEF_CADRE_M), ("essai_poignees_fermees", SAILLIE_POIGNEE_M)):
        _, (sud, haut_nord), _ = boite(dressing[nom].faces)
        assert haut_nord == pytest.approx(nord + saillie, abs=5e-4), nom
        assert sud >= Y - 5e-4, nom  # rien ne passe dans le mur du fond
    ferme = boite([face for nom in FERMES for face in dressing[nom].faces])
    assert ferme[2] == pytest.approx((0.0, HAUTEUR), abs=1e-6)


def test_un_dressing_a_une_poignee_de_laiton_par_porte_et_par_tiroir_fermee_et_ouverte(dressing: dict[str, Objet]):
    for nom in ("essai_poignees_fermees", "essai_poignees_ouvertes"):
        assert dressing[nom].materiau == "laiton"
        assert len(dressing[nom].faces) == NOMBRE_POIGNEES * 8  # un pave : 4 cotes, 2 triangles dessus et 2 dessous


def test_un_dressing_ouvert_a_les_memes_facades_que_ferme(dressing: dict[str, Objet]):
    assert len(dressing["essai_facades_ouvertes"].faces) == len(dressing["essai_facades_fermees"].faces)


def test_un_dressing_ouvre_ses_portes_du_cote_de_la_piece(dressing: dict[str, Objet]):
    sommets = [s for s in sommets_de([dressing["essai_facades_ouvertes"], dressing["essai_poignees_ouvertes"]]) if not au_milieu(s[0])]  # sans les tiroirs de la paire du milieu
    assert sommets
    # de l'avant a l'avant + une largeur de porte ; ouverte a moins de 90 degres, le bord de la charniere reste dans l'epaisseur de la facade fermee
    assert all(PROFONDEUR - FACADE_M - 1e-4 <= distance_au_fond(n) <= PROFONDEUR + LARGEUR_COLONNE + 1e-3 for _, n, _ in sommets)


def test_deux_portes_ouvertes_de_deux_paires_voisines_s_ecartent(dressing: dict[str, Objet]):
    # les poignees des portes hautes ouvertes, de gauche a droite : deux portes voisines de deux paires tournent chacune autour d'un bord de la meme cloison
    poignees = sorted(c[0] for c in centres(dressing["essai_poignees_ouvertes"]) if c[2] > HAUT_BAS_M)
    assert len(poignees) == COLONNES
    # chaque poignee est a une largeur de porte, moins le jeu et le retrait de la poignee, du bord qui pivote ; tournee de OUVERTURE_PORTE_DEG, son centre (a une demi-saillie devant la
    # facade) est a cette largeur multipliee par le cosinus de l'angle de la cloison, moins la demi-saillie multipliee par son sinus : a 90 degres les deux portes seraient l'une contre l'autre
    angle = math.radians(OUVERTURE_PORTE_DEG)
    rapproche = (LARGEUR_COLONNE - JOINT_M - RETRAIT_POIGNEE_M) * math.cos(angle) - SAILLIE_POIGNEE_M / 2 * math.sin(angle)
    ecarts = [poignees[2 * k + 2] - poignees[2 * k + 1] for k in range(PAIRES - 1)]
    assert ecarts == pytest.approx([JOINT_M + 2 * rapproche] * (PAIRES - 1), abs=2e-3)


def test_un_dressing_tire_ses_tiroirs_de_leur_course_vers_la_piece(dressing: dict[str, Objet]):
    fermees, ouvertes = (centres(dressing[f"essai_poignees_{etat}"]) for etat in ("fermees", "ouvertes"))
    tiroirs = [(f, o) for f, o in zip(fermees, ouvertes, strict=True) if au_milieu(f[0]) and f[2] < HAUT_BAS_M]
    assert len(tiroirs) == 3
    for f, o in tiroirs:
        assert o[2] == pytest.approx(f[2])
        assert distance_au_fond(o[1]) - distance_au_fond(f[1]) == pytest.approx(TIRAGE_TIROIR_M, abs=1e-4)  # plus pres de la piece
        assert math.hypot(o[0] - f[0], o[1] - f[1]) == pytest.approx(TIRAGE_TIROIR_M, abs=1e-4)  # et rien d'autre
    # chaque sommet des facades fermees des tiroirs se retrouve decale de la meme facon dans les facades ouvertes
    decalage = (tiroirs[0][1][0] - tiroirs[0][0][0], tiroirs[0][1][1] - tiroirs[0][0][1])
    ouverts = {(round(x, 3), round(n, 3), round(z, 3)) for x, n, z in sommets_de([dressing["essai_facades_ouvertes"]])}
    de_tiroir = [(x, n, z) for x, n, z in sommets_de([dressing["essai_facades_fermees"]]) if au_milieu(x) and z < HAUT_BAS_M]
    assert de_tiroir
    assert all((round(x + decalage[0], 3), round(n + decalage[1], 3), round(z, 3)) in ouverts for x, n, z in de_tiroir)


def test_un_dressing_a_une_tringle_dans_la_premiere_et_la_derniere_paire(dressing: dict[str, Objet]):
    tringles = dressing["essai_tringles"]
    assert tringles.materiau == "inox"
    hauteurs = [z for _, _, z in sommets_de([tringles])]
    assert min(hauteurs) == pytest.approx(HAUTEUR_TRINGLE_M - TRINGLE_M / 2)
    assert max(hauteurs) == pytest.approx(HAUTEUR_TRINGLE_M + TRINGLE_M / 2)
    assert len(tringles.faces) == 2 * 8  # une tringle (un pave) dans chacune des deux penderies


def test_le_dessus_le_plancher_et_le_milieu_d_un_dressing_ont_l_epaisseur_d_une_planche(dressing: dict[str, Objet]):
    dessous_du_dessus = HAUTEUR - CORNICHE_M - PLANCHE_M
    attendues = {round(z, 4) for z in (SOCLE_M + PLANCHE_M, HAUT_BAS_M - PLANCHE_M, dessous_du_dessus)}
    assert attendues <= hauteurs(dressing["essai"])


def test_un_dressing_a_du_linge_plie_en_bas_et_sur_la_tablette_des_penderies(dressing: dict[str, Objet]):
    poses = {z for nom, objet in dressing.items() if nom.startswith("essai_vetements_") for z in hauteurs(objet)}
    plancher, plafond = SOCLE_M + PLANCHE_M, HAUT_BAS_M - PLANCHE_M
    # en bas de la derniere paire : une pile sur le plancher, une autre sur l'etagere a mi-hauteur ; en haut des paires des bouts : une pile sur la tablette
    assert {round(z, 4) for z in (plancher, (plancher + plafond) / 2, TABLETTE_PENDERIE_M)} <= poses


def test_les_vetements_d_un_dressing_sont_dans_le_meuble_entre_le_plancher_et_le_dessus(dressing: dict[str, Objet], tmp_path: Path):
    vetements = [objet for nom, objet in dressing.items() if nom.startswith("essai_vetements_")]
    assert vetements and all(objet.materiau in COULEURS_VETEMENTS for objet in vetements)
    sommets = sommets_de(vetements)
    emprise = Polygon([(X, Y), (X + LARGEUR, Y), (X + LARGEUR, Y + PROFONDEUR), (X, Y + PROFONDEUR)]).buffer(1e-6)
    assert all(emprise.contains(Point(x, n)) for x, n, _ in sommets)
    assert all(distance_au_fond(n) <= PROFONDEUR - FACADE_M + 1e-6 for _, n, _ in sommets)  # jamais devant la face arriere des facades fermees
    assert all(distance_au_fond(n) >= PLANCHE_M - 1e-6 for _, n, _ in sommets)  # ni dans le fond
    assert min(z for _, _, z in sommets) >= SOCLE_M + PLANCHE_M - 1e-6  # au-dessus du plancher du meuble
    assert max(z for _, _, z in sommets) <= HAUTEUR - CORNICHE_M - PLANCHE_M + 1e-6  # sous le dessus
    assert construire(DRESSING, tmp_path) == list(dressing.values())  # les memes a chaque generation


def test_un_dressing_qui_n_est_pas_un_rectangle_arrete_le_programme(tmp_path: Path):
    objet = objet_d_essai("essai", X, Y, *DRESSING.taille, forme="dressing", **DRESSING.champs)
    plan = piece_d_essai(tmp_path, equipements=[objet])
    lu = plan.equipements[0]
    with pytest.raises(SystemExit, match="dressing essai : le polygone doit etre un rectangle$"):
        FORMES["dressing"]({**lu, "polygone": lu["polygone"][:3]}, plan, PLAFOND_M)
