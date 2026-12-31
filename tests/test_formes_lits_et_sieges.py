"""Tests des formes 3D des lits, des sieges, des tables, des sanitaires et des meubles d'entree et de salle de bain (rendu/formes.py) : les noms et les materiaux,
les hauteurs, les details de chaque forme et les arrets du programme. La boite de chaque forme, ses volumes fermes et le bout du lit, du siege ou du WC contre le mur
sont deja dans test_formes.py ; une forme y est construite contre le mur du sud d'une piece d'essai, et ici aussi, sauf quand le test dit le contraire.

Lancer : <python du venv> -m pytest
"""
import math
from pathlib import Path

import pytest
from shapely import get_parts
from shapely.affinity import rotate
from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from depot import objet_d_essai, piece_d_essai
from plan_logement.modele.plan import CADRE_LIT_M, MATELAS_M
from plan_logement.rendu.formes import (
    ASSISE_CHAISE_M,
    ASSISE_M,
    BARREAU_M,
    BEC_M,
    BRAS_M,
    CADRE_MIROIR_M,
    CAISSE_M,
    CLAVIER_M,
    COLONNE_HAUT_M,
    CORPS_ROBINET_M,
    COUETTE_RETRAIT_M,
    COUSSIN_BANC_M,
    CROCHET_M,
    CUVE_BAIGNOIRE_M,
    CUVE_VASQUE_M,
    DEBORD_M,
    DOSSIER_M,
    EPAISSEUR_COUETTE_M,
    FORMES,
    HAUTEUR_ACCOUDOIR_M,
    HAUTEUR_CUVETTE_M,
    HAUTEUR_ROBINET_M,
    LARGEUR_ACCOUDOIR_M,
    LARGEUR_RESERVOIR_M,
    MONTANT_M,
    NOIRE_M,
    OREILLER_HAUTEUR_M,
    OREILLER_LONGUEUR_M,
    OREILLER_PROFONDEUR_M,
    OREILLER_RETRAIT_M,
    PAS_BARREAUX_M,
    PAS_SECHE_M,
    PIED_CHAISE_M,
    PIED_MEUBLE_VASQUE_M,
    PLANCHE_M,
    PLATEAU_M,
    POMME_M,
    RANGEES_ABATTANTS,
    REPOSE_PIEDS_M,
    RESERVOIR_M,
    RETRAIT_MIROIR_M,
    TETE_DE_LIT_M,
    TOMBE_M,
    TOUCHES_BLANCHES,
    TUBE_SECHE_M,
)
from plan_logement.rendu.volumes import Face, Objet
from test_formes import (
    ESSAIS,
    PLAFOND_M,
    Essai,
    X,
    Y,
    boite,
    construire,
    hauteurs,
    variante,
)

Y_NORD_M = 2.9  # le nord de l'interieur de la piece d'essai (voir piece_d_essai)
ANGLE_ESSAI_DEG = 31  # ni droit ni plat : un objet tourne de cet angle


def construire_objet(objet: dict, dossier: Path) -> list[Objet]:
    """Les objets 3D de l'equipement `objet`, seul dans la piece d'essai."""
    plan = piece_d_essai(dossier, equipements=[objet])
    return FORMES[objet["forme"]](plan.equipements[0], plan, PLAFOND_M)


def construire_au_nord(essai: Essai, dossier: Path) -> list[Objet]:
    """Comme construire, mais l'objet est contre le mur du nord : son cote 0 est a la profondeur de l'objet de la face de ce mur."""
    return construire_objet(objet_d_essai("essai", X, Y_NORD_M - essai.taille[1], *essai.taille, forme=essai.forme, **essai.champs), dossier)


def tourner_polygone(objet: dict, angle_deg: float) -> dict:
    """L'objet, son polygone tourne de `angle_deg` autour de son centre et ses coordonnees arrondies au dixieme de mm."""
    tourne = rotate(Polygon(objet["polygone"]), angle_deg, origin="center")
    return {**objet, "polygone": [[round(x, 4), round(y, 4)] for x, y in tourne.exterior.coords[:-1]]}


def verifier_boite(faces: list[Face], attendue: list[tuple[float, float]]) -> None:
    """La boite des faces (voir boite) est la boite attendue : x, n et z, chacun de son plus petit a son plus grand."""
    for obtenu, attendu in zip(boite(faces), attendue, strict=True):
        assert obtenu == pytest.approx(attendu, abs=5e-4)


def vue_de_dessus(objet: Objet) -> BaseGeometry:
    """L'union des faces horizontales de l'objet, a toutes les hauteurs, vues de dessus."""
    return unary_union([Polygon([(x, n) for x, n, _ in face]) for face in objet.faces if len({round(z, 4) for *_, z in face}) == 1])


def dessus_a(objet: Objet, z: float) -> BaseGeometry:
    """L'union des faces horizontales de l'objet a la hauteur z, vues de dessus."""
    return unary_union([Polygon([(x, n) for x, n, _ in face]) for face in objet.faces if {round(c, 4) for *_, c in face} == {round(z, 4)}])


def de_face(faces: list[Face]) -> BaseGeometry:
    """L'union des faces vues de face, depuis le sud (x en abscisse, z en ordonnee) ; chaque face est grossie de 1 micron pour que deux faces qui se touchent n'en fassent qu'une."""
    vues = [Polygon([(x, z) for x, _, z in face]) for face in faces]
    return unary_union([vue.buffer(1e-6) for vue in vues if vue.area > 1e-9])


NOMS_ET_MATERIAUX = {
    "lit": [("", "equipement"), ("_matelas", "matelas"), ("_tete", "tete_de_lit"), ("_couette", "linge_de_lit"), ("_oreillers", "linge_de_lit")],
    "lit haut": [("", "equipement"), ("_matelas", "matelas"), ("_tete", "tete_de_lit"), ("_couette", "linge_de_lit"), ("_oreillers", "linge_de_lit"), ("_poteaux", "equipement")],
    "echelle": [("", "equipement")],
    "baignoire": [("", "sanitaire"), ("_robinet", "laiton")],
    "vasque": [("", "sanitaire"), ("_robinet", "laiton")],
    "wc": [("", "sanitaire")],
    "canape": [("", "meuble")],
    "fauteuil": [("", "meuble")],
    "table": [("", "meuble")],
    "chaise": [("", "meuble")],
    "piano": [("", "meuble"), ("_touches", "equipement")],
    "chaussures": [("", "meuble"), ("_poignees", "noir")],
    "banc": [("", "meuble"), ("_poignees", "inox"), ("_coussin", "coussin_gris")],
    "porte_manteau": [("", "meuble"), ("_crochets", "noir")],
    "miroir": [("", "miroir"), ("_cadre", "laiton")],
    "miroir en arche": [("", "miroir"), ("_cadre", "laiton")],
    "meuble_vasque": [("", "meuble"), ("_facades", "meuble"), ("_poignees", "laiton")],
    "seche_serviette": [("", "noir")],
}

# les objets qui prennent le materiau du champ `materiau` ; les sanitaires, la glace d'un miroir et les poignees gardent le leur
MATERIAU_DU_CHAMP = {
    "lit": [""],
    "lit haut": ["", "_poteaux"],
    "echelle": [""],
    "canape": [""],
    "fauteuil": [""],
    "table": [""],
    "chaise": [""],
    "piano": [""],
    "chaussures": [""],
    "banc": [""],
    "porte_manteau": [""],
    "miroir": ["_cadre"],
    "miroir en arche": ["_cadre"],
    "meuble_vasque": ["", "_facades"],
    "seche_serviette": [""],
}


@pytest.mark.parametrize("cle", NOMS_ET_MATERIAUX)
def test_les_objets_d_une_forme_ont_leur_nom_et_leur_materiau_par_defaut(cle: str, tmp_path: Path):
    objets = construire(ESSAIS[cle], tmp_path)
    assert [(objet.nom, objet.materiau) for objet in objets] == [(f"essai{suffixe}", materiau) for suffixe, materiau in NOMS_ET_MATERIAUX[cle]]


@pytest.mark.parametrize("cle", MATERIAU_DU_CHAMP)
def test_le_champ_materiau_est_le_materiau_de_l_objet_principal(cle: str, tmp_path: Path):
    objets = construire(variante(cle, materiau="materiau_d_essai"), tmp_path)
    assert {objet.nom for objet in objets if objet.materiau == "materiau_d_essai"} == {f"essai{suffixe}" for suffixe in MATERIAU_DU_CHAMP[cle]}


def test_les_champs_linge_et_tete_donnent_leur_materiau_au_linge_et_a_la_tete_de_lit(tmp_path: Path):
    sommier, _, tete, couette, oreillers = construire(variante("lit", linge="linge_d_essai", tete="tete_d_essai"), tmp_path)
    assert (sommier.materiau, tete.materiau, couette.materiau, oreillers.materiau) == ("equipement", "tete_d_essai", "linge_d_essai", "linge_d_essai")


def test_le_sommier_le_matelas_et_la_tete_d_un_lit_ont_leurs_hauteurs(tmp_path: Path):
    essai = ESSAIS["lit"]
    largeur, profondeur = essai.taille
    couchage, haut = essai.champs["couchage_m"], essai.champs["hauteur_m"]
    dessous = round(couchage - MATELAS_M, 4)  # le matelas fait MATELAS_M sous couchage_m
    sommier, matelas, tete, *_ = construire(essai, tmp_path)
    assert hauteurs(sommier) == {0.0, dessous}
    assert hauteurs(matelas) == {dessous, couchage}
    assert hauteurs(tete) == {0.0, haut}
    verifier_boite(tete.faces, [(X, X + largeur), (Y, Y + TETE_DE_LIT_M), (0.0, haut)])  # sur toute la largeur, contre le mur
    verifier_boite(matelas.faces, [(X, X + largeur), (Y + TETE_DE_LIT_M, Y + profondeur), (dessous, couchage)])


def test_un_lit_haut_a_son_cadre_sous_le_matelas_entre_quatre_poteaux_du_sol_au_plafond(tmp_path: Path):
    essai = variante("lit haut", poteaux_m=[0.07, 0.08])  # la section d'un poteau : 7 cm le long du lit, 8 cm en travers
    largeur, profondeur = essai.taille
    couchage, haut = essai.champs["couchage_m"], essai.champs["hauteur_m"]
    dessous = round(couchage - MATELAS_M, 4)
    bas = round(dessous - CADRE_LIT_M, 4)
    cadre, matelas, tete, _, _, poteaux = construire(essai, tmp_path)
    assert hauteurs(cadre) == {bas, dessous}
    assert hauteurs(matelas) == {dessous, couchage}
    assert hauteurs(tete) == {bas, haut}
    assert hauteurs(poteaux) == {0.0, PLAFOND_M}
    entre_les_poteaux = (X + 0.08, X + largeur - 0.08)
    verifier_boite(cadre.faces, [entre_les_poteaux, (Y + TETE_DE_LIT_M, Y + profondeur), (bas, dessous)])
    verifier_boite(matelas.faces, [entre_les_poteaux, (Y + TETE_DE_LIT_M, Y + profondeur), (dessous, couchage)])
    coins = sorted(tuple(round(v, 3) for v in morceau.bounds) for morceau in get_parts(dessus_a(poteaux, PLAFOND_M)))
    attendus = sorted((round(x, 3), round(n, 3), round(x + dx, 3), round(n + 0.07, 3)) for x, dx in ((X, 0.08), (X + largeur - 0.08, 0.08)) for n in (Y, Y + profondeur - 0.07))
    assert coins == attendus  # 4 poteaux separes, un a chaque coin


@pytest.mark.parametrize("cle, epaisseur_m", [("lit", TETE_DE_LIT_M), ("lit haut", TETE_DE_LIT_M), ("wc", RESERVOIR_M)])
def test_la_tete_de_lit_et_le_reservoir_sont_au_bout_le_plus_proche_d_un_mur_au_nord_comme_au_sud(cle: str, epaisseur_m: float, tmp_path: Path):
    """Le bout contre le mur du sud est dans test_formes.py."""
    haut = ESSAIS[cle].champs["hauteur_m"]
    en_haut = [n for objet in construire_au_nord(ESSAIS[cle], tmp_path) for face in objet.faces for _, n, z in face if z == pytest.approx(haut)]
    assert (min(en_haut), max(en_haut)) == pytest.approx((Y_NORD_M - epaisseur_m, Y_NORD_M), abs=5e-4)


@pytest.mark.parametrize("cle, oreillers", [("lit", 2), ("lit haut", 1)], ids=["lit double", "lit trop etroit pour deux oreillers"])
@pytest.mark.parametrize("mur", ["sud", "nord"])
def test_la_couette_et_les_oreillers_se_posent_depuis_la_tete_de_lit_vers_le_pied(cle: str, oreillers: int, mur: str, tmp_path: Path):
    essai = ESSAIS[cle]
    largeur, profondeur = essai.taille
    couchage = essai.champs["couchage_m"]
    entre_poteaux = essai.champs.get("poteaux_m", [0.0, 0.0])[1]  # le matelas est en travers, entre les poteaux
    if mur == "sud":
        objets, sens, face_tete, pied = construire(essai, tmp_path), 1, Y + TETE_DE_LIT_M, Y + profondeur
    else:
        objets, sens, face_tete, pied = construire_au_nord(essai, tmp_path), -1, Y_NORD_M - TETE_DE_LIT_M, Y_NORD_M - profondeur
    couette, oreiller = objets[3], objets[4]
    n_couette = sorted((face_tete + sens * COUETTE_RETRAIT_M, pied + sens * DEBORD_M))
    verifier_boite(couette.faces, [(X + entre_poteaux - DEBORD_M, X + largeur - entre_poteaux + DEBORD_M), (n_couette[0], n_couette[1]), (couchage - TOMBE_M, couchage + EPAISSEUR_COUETTE_M)])
    centres = [largeur / 4, 3 * largeur / 4] if oreillers == 2 else [largeur / 2]
    n_oreillers = sorted((face_tete + sens * OREILLER_RETRAIT_M, face_tete + sens * (OREILLER_RETRAIT_M + OREILLER_PROFONDEUR_M)))
    verifier_boite(oreiller.faces, [(X + centres[0] - OREILLER_LONGUEUR_M / 2, X + centres[-1] + OREILLER_LONGUEUR_M / 2), (n_oreillers[0], n_oreillers[1]), (couchage, couchage + OREILLER_HAUTEUR_M)])
    assert len(get_parts(dessus_a(oreiller, couchage + OREILLER_HAUTEUR_M))) == oreillers


@pytest.mark.parametrize("champs", [{"couchage_m": MATELAS_M}, {"couchage_m": MATELAS_M + CADRE_LIT_M / 2, "poteaux_m": [0.07, 0.07]}], ids=["lit", "lit haut"])
def test_un_lit_trop_bas_pour_son_matelas_arrete_le_programme(champs: dict, tmp_path: Path):
    with pytest.raises(SystemExit, match="lit essai : couchage_m trop bas"):
        construire(variante("lit", **champs), tmp_path)


def test_un_lit_sans_couchage_arrete_le_programme(tmp_path: Path):
    sans = ESSAIS["lit"]._replace(champs={cle: valeur for cle, valeur in ESSAIS["lit"].champs.items() if cle != "couchage_m"})
    with pytest.raises(SystemExit, match="lit essai : couchage_m absent"):
        construire(sans, tmp_path)


def test_une_echelle_a_deux_montants_et_un_barreau_tous_les_pas_sous_le_haut_des_montants(tmp_path: Path):
    essai = ESSAIS["echelle"]
    largeur, profondeur = essai.taille
    haut = essai.champs["hauteur_m"]
    (objet,) = construire(essai, tmp_path)
    montants = sorted(get_parts(dessus_a(objet, haut)), key=lambda morceau: morceau.bounds[0])
    assert [v for montant in montants for v in (montant.bounds[0], montant.bounds[2])] == pytest.approx([X, X + MONTANT_M, X + largeur - MONTANT_M, X + largeur], abs=5e-4)
    dessus_barreaux = sorted({round(face[0][2], 4) for face in objet.faces if len({round(z, 4) for _, _, z in face}) == 1} - {0.0, haut})
    assert dessus_barreaux == pytest.approx([z for i in range(1, 8) for z in (i * PAS_BARREAUX_M - BARREAU_M, i * PAS_BARREAUX_M)])  # 7 barreaux sous 2 m : le 8e serait au-dessus des montants
    premier = dessus_a(objet, PAS_BARREAUX_M)
    assert premier.bounds == pytest.approx((X + MONTANT_M, Y + (profondeur - BARREAU_M) / 2, X + largeur - MONTANT_M, Y + (profondeur + BARREAU_M) / 2), abs=5e-4)  # entre les montants, au milieu de la profondeur


def test_un_seche_serviette_a_un_barreau_tous_les_pas_sauf_dans_l_espace_du_milieu(tmp_path: Path):
    essai = ESSAIS["seche_serviette"]
    longueur = essai.taille[0]
    base = essai.champs["base_m"]
    (objet,) = construire(essai, tmp_path)
    # dessous et dessus des barreaux : les faces horizontales presque aussi longues que le seche-serviette (les pattes et le boitier sont plus courts)
    plats = sorted({round(face[0][2], 4) for face in objet.faces if len({round(z, 4) for _, _, z in face}) == 1 and max(math.dist(p[:2], q[:2]) for p in face for q in face) > longueur - 2 * TUBE_SECHE_M})
    centres = [(dessous + dessus) / 2 for dessous, dessus in zip(plats[::2], plats[1::2], strict=True)]
    # 24 barreaux sous 1,24 m de haut a 5 cm d'ecart ; l'espace de 12 cm au milieu de la hauteur retire les 12e et 13e
    assert centres == pytest.approx([base + k * PAS_SECHE_M for k in range(1, 25) if k not in (12, 13)], abs=1e-4)


def test_un_seche_serviette_trop_peu_profond_arrete_le_programme(tmp_path: Path):
    largeur, profondeur = ESSAIS["seche_serviette"].taille
    with pytest.raises(SystemExit, match="seche_serviette essai : le polygone doit avoir au moins"):
        construire(ESSAIS["seche_serviette"]._replace(taille=(largeur, profondeur / 2)), tmp_path)


def test_une_baignoire_a_une_cuve_creusee_et_sa_robinetterie_au_milieu_du_cote_contre_le_mur_du_robinet(tmp_path: Path):
    essai = ESSAIS["baignoire"]
    largeur, _ = essai.taille
    haut = essai.champs["hauteur_m"]
    cuve, robinetterie = construire(essai, tmp_path)
    assert hauteurs(cuve) == {0.0, round(haut - CUVE_BAIGNOIRE_M[2], 4), haut}
    milieu = X + largeur / 2
    bas_du_bec = haut + HAUTEUR_ROBINET_M - CORPS_ROBINET_M[2] / 2
    # de la pomme de douche (la partie la plus large) au bras (la plus saillante) et de sous le bec au haut de la colonne
    verifier_boite(robinetterie.faces, [(milieu - POMME_M / 2, milieu + POMME_M / 2), (Y, Y + BRAS_M), (bas_du_bec, COLONNE_HAUT_M)])


def test_une_vasque_a_une_cuve_creusee_et_son_robinet_au_dessus_du_bord_au_milieu_du_cote_contre_le_mur(tmp_path: Path):
    essai = ESSAIS["vasque"]
    largeur, _ = essai.taille
    base, haut = essai.champs["base_m"], essai.champs["base_m"] + essai.champs["hauteur_m"]
    cuve, robinetterie = construire(essai, tmp_path)
    assert hauteurs(cuve) == {base, round(haut - CUVE_VASQUE_M[2], 4), round(haut, 4)}
    milieu = X + largeur / 2
    centre_du_corps = haut + HAUTEUR_ROBINET_M
    verifier_boite(robinetterie.faces, [(milieu - CORPS_ROBINET_M[1] / 2, milieu + CORPS_ROBINET_M[1] / 2), (Y, Y + BEC_M[0]),
                                        (centre_du_corps - CORPS_ROBINET_M[2] / 2, centre_du_corps + CORPS_ROBINET_M[2] / 2)])


@pytest.mark.parametrize("cle, champs, message", [
    ("baignoire", {"hauteur_m": CUVE_BAIGNOIRE_M[2]}, "baignoire essai : hauteur_m doit depasser la profondeur de la cuve"),
    ("baignoire", {"robinet": "E99"}, "baignoire essai : robinet doit nommer un mur"),
    ("baignoire", {"robinet": "E1"}, "baignoire essai : aucun cote contre le mur E1"),
    ("vasque", {"hauteur_m": CUVE_VASQUE_M[2]}, "vasque essai : hauteur_m doit depasser la profondeur de la cuve"),
    ("vasque", {"robinet": "E4"}, "vasque essai : aucun cote contre le mur E4"),
])
def test_une_baignoire_ou_une_vasque_invalide_arrete_le_programme(cle: str, champs: dict, message: str, tmp_path: Path):
    with pytest.raises(SystemExit, match=message):
        construire(variante(cle, **champs), tmp_path)


def test_un_wc_a_son_reservoir_de_la_hauteur_de_la_cuvette_a_hauteur_m_au_milieu_de_sa_largeur(tmp_path: Path):
    essai = ESSAIS["wc"]
    largeur, _ = essai.taille
    haut = essai.champs["hauteur_m"]
    (objet,) = construire(essai, tmp_path)
    assert {HAUTEUR_CUVETTE_M, haut} <= hauteurs(objet)
    reservoir = [sommet for face in objet.faces for sommet in face if sommet[2] > HAUTEUR_CUVETTE_M + 1e-6]
    xs, ns, zs = (sorted(sommet[i] for sommet in reservoir) for i in range(3))
    milieu = X + largeur / 2
    assert (xs[0], xs[-1]) == pytest.approx((milieu - LARGEUR_RESERVOIR_M / 2, milieu + LARGEUR_RESERVOIR_M / 2), abs=5e-4)
    assert (ns[0], ns[-1]) == pytest.approx((Y, Y + RESERVOIR_M), abs=5e-4)
    assert zs[-1] == pytest.approx(haut, abs=5e-4)


@pytest.mark.parametrize("cle, coussins", [("canape", 2), ("fauteuil", 1)])
def test_un_siege_a_ses_hauteurs_ses_deux_accoudoirs_et_ses_coussins(cle: str, coussins: int, tmp_path: Path):
    essai = ESSAIS[cle]
    largeur, _ = essai.taille
    accoudoir = LARGEUR_ACCOUDOIR_M[cle]  # plus etroit sur un fauteuil
    (objet,) = construire(essai, tmp_path)
    assert hauteurs(objet) == {0.0, CAISSE_M, ASSISE_M, HAUTEUR_ACCOUDOIR_M, essai.champs["hauteur_m"]}
    accoudoirs = sorted(get_parts(dessus_a(objet, HAUTEUR_ACCOUDOIR_M)), key=lambda morceau: morceau.bounds[0])
    assert [v for morceau in accoudoirs for v in (morceau.bounds[0], morceau.bounds[2])] == pytest.approx([X, X + accoudoir, X + largeur - accoudoir, X + largeur], abs=5e-4)
    assert len(get_parts(dessus_a(objet, ASSISE_M))) == coussins  # un coussin d'environ COUSSIN_M entre les accoudoirs, au moins un


@pytest.mark.parametrize("dos", [0, 1, 2, 3])
def test_un_siege_tourne_a_son_dossier_sur_le_cote_du_dos_et_dans_son_emprise(dos: int, tmp_path: Path):
    essai = ESSAIS["fauteuil"]
    brut = objet_d_essai("essai", X, 1.2, *essai.taille, forme="fauteuil", **{**essai.champs, "dos": dos})
    objet = tourner_polygone(brut, ANGLE_ESSAI_DEG)
    (siege,) = construire_objet(objet, tmp_path)
    points = objet["polygone"]
    cote_dossier = LineString([points[dos], points[(dos + 1) % 4]])
    au_dessus_des_accoudoirs = [(x, n) for face in siege.faces for x, n, z in face if z > HAUTEUR_ACCOUDOIR_M]
    assert au_dessus_des_accoudoirs
    assert all(cote_dossier.distance(Point(p)) <= DOSSIER_M + 1e-3 for p in au_dessus_des_accoudoirs)
    emprise = Polygon(points).buffer(1e-3)
    assert all(emprise.contains(Point(x, n)) for face in siege.faces for x, n, _ in face)
    assert dessus_a(siege, ASSISE_M).geom_type == "Polygon"  # un seul coussin entre les accoudoirs


@pytest.mark.parametrize("dos", [None, 4])
@pytest.mark.parametrize("cle", ["canape", "fauteuil", "chaise", "piano", "chaussures", "banc", "porte_manteau", "miroir", "meuble_vasque", "seche_serviette"])
def test_un_meuble_sans_numero_de_cote_du_dos_arrete_le_programme(cle: str, dos: int | None, tmp_path: Path):
    with pytest.raises(SystemExit, match=f"{ESSAIS[cle].forme} essai : dos doit etre le numero"):
        construire(variante(cle, dos=dos), tmp_path)


@pytest.mark.parametrize("biais", [False, True], ids=["rectangle", "bout en biais"])
def test_une_table_a_un_plateau_de_la_forme_du_polygone_et_un_pied_par_coin(biais: bool, tmp_path: Path):
    essai = ESSAIS["table"]
    largeur, profondeur = essai.taille
    haut = essai.champs["hauteur_m"]
    droite_en_haut = X + largeur - (profondeur if biais else 0.0)  # le bout de l'est est coupe a 45 degres
    points = [[X, Y], [X + largeur, Y], [droite_en_haut, Y + profondeur], [X, Y + profondeur]]
    (objet,) = construire_objet({**objet_d_essai("essai", X, Y, largeur, profondeur, forme="table", **essai.champs), "polygone": points}, tmp_path)
    assert hauteurs(objet) == {0.0, round(haut - PLATEAU_M, 4), haut}
    plateau = dessus_a(objet, haut)
    assert plateau.symmetric_difference(Polygon(points)).area == pytest.approx(0.0, abs=1e-4)
    assert len(get_parts(dessus_a(objet, 0.0))) == 4
    assert all(plateau.buffer(1e-3).contains(Point(x, n)) for face in objet.faces if face[0][2] == 0.0 for x, n, _ in face)  # les pieds sont sous le plateau


def test_une_chaise_haute_a_ses_hauteurs_quatre_pieds_et_un_repose_pieds_en_cadre_ferme(tmp_path: Path):
    essai = ESSAIS["chaise"]
    (objet,) = construire(essai, tmp_path)
    assert hauteurs(objet) == {0.0, round(REPOSE_PIEDS_M - PIED_CHAISE_M, 4), REPOSE_PIEDS_M, round(ASSISE_CHAISE_M - PLATEAU_M, 4), ASSISE_CHAISE_M, essai.champs["hauteur_m"]}
    assert len(get_parts(dessus_a(objet, 0.0))) == 4
    repose_pieds = dessus_a(objet, REPOSE_PIEDS_M)
    assert repose_pieds.geom_type == "Polygon" and len(repose_pieds.interiors) == 1  # un cadre ferme, d'un seul tenant


def test_une_chaise_moins_haute_que_son_assise_arrete_le_programme(tmp_path: Path):
    with pytest.raises(SystemExit, match="chaise essai : hauteur_m"):
        construire(variante("chaise", hauteur_m=ASSISE_CHAISE_M), tmp_path)


def test_un_piano_a_ses_touches_blanches_et_ses_touches_noires(tmp_path: Path):
    essai = ESSAIS["piano"]
    meuble, touches = construire(essai, tmp_path)
    assert max(hauteurs(meuble)) == essai.champs["hauteur_m"]
    assert len(get_parts(dessus_a(touches, CLAVIER_M[2]))) == TOUCHES_BLANCHES
    # une touche noire entre deux blanches voisines sur cinq sur sept, soit 36 pour les 51 limites entre les 52 blanches
    assert len(get_parts(dessus_a(meuble, CLAVIER_M[2] + NOIRE_M[2]))) == 36


def test_un_meuble_a_chaussures_a_des_abattants_a_poignee_devant_sa_facade(tmp_path: Path):
    essai = ESSAIS["chaussures"]
    _, profondeur = essai.taille
    meuble, poignees = construire(essai, tmp_path)
    assert len(get_parts(vue_de_dessus(poignees))) == 2  # vues de dessus, les poignees des deux rangees se superposent : une par colonne, 2 pour 1,13 m
    assert len(hauteurs(poignees)) == 2 * RANGEES_ABATTANTS  # le dessous et le dessus de la poignee de chaque rangee
    assert min(n for face in poignees.faces for _, n, _ in face) == pytest.approx(Y + profondeur, abs=5e-4)  # devant la facade
    devant = [face for face in meuble.faces if all(n == pytest.approx(Y + profondeur, abs=1e-4) for _, n, _ in face)]
    assert len(get_parts(de_face(devant))) == 2 * RANGEES_ABATTANTS + 1  # les 4 abattants, separes par des joints, et le dessus


def test_un_banc_a_un_coussin_sur_son_coffre_et_une_poignee_au_milieu_de_chaque_abattant(tmp_path: Path):
    essai = ESSAIS["banc"]
    largeur, profondeur = essai.taille
    haut = essai.champs["hauteur_m"]
    assise = round(haut - COUSSIN_BANC_M, 4)
    coffre, poignees, coussin = construire(essai, tmp_path)
    assert max(hauteurs(coffre)) == assise
    verifier_boite(coussin.faces, [(X, X + largeur), (Y, Y + profondeur), (assise, haut)])
    centres = sorted(morceau.centroid.x for morceau in get_parts(vue_de_dessus(poignees)))
    assert centres == pytest.approx([X + largeur / 4, X + 3 * largeur / 4], abs=5e-4)  # 2 abattants


def test_un_porte_manteau_a_une_planche_et_un_crochet_tous_les_pas_au_milieu_de_sa_hauteur(tmp_path: Path):
    essai = ESSAIS["porte_manteau"]
    largeur, _ = essai.taille
    base, haut = essai.champs["base_m"], essai.champs["base_m"] + essai.champs["hauteur_m"]
    planche, crochets = construire(essai, tmp_path)
    verifier_boite(planche.faces, [(X, X + largeur), (Y, Y + PLANCHE_M), (base, haut)])  # rien dessous : le mur se voit jusqu'au sol
    milieu = (base + haut) / 2
    # 6 crochets pour 1 m, repartis chacun au milieu de sa part de la largeur
    verifier_boite(crochets.faces, [(X + largeur / 12 - CROCHET_M[0] / 2, X + largeur - largeur / 12 + CROCHET_M[0] / 2), (Y + PLANCHE_M, Y + PLANCHE_M + CROCHET_M[1]),
                                    (milieu - CROCHET_M[0] / 2, milieu + CROCHET_M[0] / 2)])
    assert len(get_parts(vue_de_dessus(crochets))) == 6


def test_un_miroir_plat_a_sa_glace_en_retrait_dans_son_cadre(tmp_path: Path):
    essai = ESSAIS["miroir"]
    largeur, profondeur = essai.taille
    base, haut = essai.champs["base_m"], essai.champs["base_m"] + essai.champs["hauteur_m"]
    glace, cadre = construire(essai, tmp_path)
    verifier_boite(cadre.faces, [(X, X + largeur), (Y, Y + profondeur), (base, haut)])
    verifier_boite(glace.faces, [(X + CADRE_MIROIR_M, X + largeur - CADRE_MIROIR_M), (Y, Y + profondeur - RETRAIT_MIROIR_M), (base + CADRE_MIROIR_M, haut - CADRE_MIROIR_M)])


def test_un_miroir_en_arche_a_un_haut_en_demi_cercle_et_une_glace_dans_son_cadre(tmp_path: Path):
    essai = ESSAIS["miroir en arche"]
    largeur, profondeur = essai.taille
    base, haut = essai.champs["base_m"], essai.champs["base_m"] + essai.champs["hauteur_m"]
    glace, cadre = construire(essai, tmp_path)
    verifier_boite(cadre.faces, [(X, X + largeur), (Y, Y + profondeur), (base, haut)])
    verifier_boite(glace.faces, [(X + CADRE_MIROIR_M, X + largeur - CADRE_MIROIR_M), (Y, Y + profondeur - RETRAIT_MIROIR_M), (base + CADRE_MIROIR_M, haut - CADRE_MIROIR_M)])
    rayon = largeur / 2
    centre = Point(X + rayon, haut - rayon)  # vu de face, le centre du demi-cercle
    arc = [Point(x, z) for face in cadre.faces for x, _, z in face if z > haut - rayon + 1e-6]
    # chaque sommet de l'arc est sur le bord exterieur du cadre ou sur son bord interieur, un demi-cercle sans coin
    assert all(min(abs(centre.distance(p) - r) for r in (rayon, rayon - CADRE_MIROIR_M)) < 1e-3 for p in arc)


def test_un_miroir_en_arche_moins_haut_que_la_moitie_de_sa_largeur_arrete_le_programme(tmp_path: Path):
    with pytest.raises(SystemExit, match="miroir essai : une arche doit etre plus haute"):
        construire(variante("miroir en arche", hauteur_m=ESSAIS["miroir en arche"].taille[0] / 4), tmp_path)


def test_un_meuble_sous_une_vasque_a_un_caisson_sur_pieds_et_une_poignee_par_facade(tmp_path: Path):
    essai = ESSAIS["meuble_vasque"]
    caisson, _, poignees = construire(essai, tmp_path)
    assert hauteurs(caisson) == {0.0, PIED_MEUBLE_VASQUE_M[1], essai.champs["hauteur_m"]}
    assert len(get_parts(dessus_a(caisson, 0.0))) == 4  # le caisson est sur quatre pieds : seuls leurs bouts touchent le sol
    # deux grands tiroirs en bas, deux portes au milieu entre deux colonnes de deux tiroirs : 2 + 2 + 4 = 8 facades, vues de face les poignees sont separees
    assert len(get_parts(de_face(poignees.faces))) == 8
