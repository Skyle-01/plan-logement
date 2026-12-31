"""Tests des appareils de la maquette 3D (rendu/maquette.py) : plafond, plafonniers, spots, conduits d'extraction, bouches d'aeration, plaques electriques,
tableau et appliques, poses dans une piece d'essai.

Lancer : <python du venv> -m pytest
"""
import math
from pathlib import Path

import pytest

from depot import maquette_d_essai, objet_d_essai
from plan_logement.modele.plan import BOUCHES_DIAMETRE_M
from plan_logement.rendu.maquette import (
    DIAMETRE_BOUCHE_EXTRACTION_M,
    DIAMETRE_PLAFONNIER_M,
    DIAMETRE_SPOT_M,
    EPAISSEUR_BOUCHE_EXTRACTION_M,
    EPAISSEUR_PEINTURE_PLAFOND_M,
    EPAISSEUR_PLAFOND_M,
    EPAISSEUR_PLAFONNIER_M,
    EPAISSEUR_PLAQUE_M,
    EPAISSEUR_SPOT_M,
    HAUT_APPLIQUE_M,
    HAUTEUR_APPLIQUE_M,
    HAUTEUR_INTERRUPTEUR_M,
    HAUTEUR_PLAQUE_M,
    HAUTEUR_PRISE_M,
    LARGEUR_APPLIQUE_M,
    PAS_PLAQUE_M,
    PLAQUE_M,
    SAILLIE_APPLIQUE_M,
    SAILLIE_BOUCHE_M,
    TABLEAU_ELECTRIQUE,
)
from test_formes import PLAFOND_M, boite, verifier_boite

NORD, SUD, OUEST, EST = 2.9, 0.1, 0.1, 3.9  # les faces des murs de la piece d'essai, vues de l'interieur


def test_le_plafond_est_une_dalle_posee_sur_les_murs_face_exterieure_comprise(tmp_path: Path):
    plafond = maquette_d_essai(tmp_path)["plafond"]
    assert plafond.materiau == "plafond"
    verifier_boite(plafond.faces, (-0.1, 4.1), (-0.1, 3.1), (PLAFOND_M, PLAFOND_M + EPAISSEUR_PLAFOND_M))


def test_un_plafond_peint_couvre_sa_seule_piece_sous_la_dalle(tmp_path: Path):
    pieces = {cle: {"nom": cle, "genre": "piece", "point": [x, 1.5]} for cle, x in (("a", 1.0), ("b", 3.0))}
    objets = maquette_d_essai(tmp_path, cloisons=[[2.0, 0.0, 2.0, 3.0]], pieces=pieces, couleurs={"bleu": "#336699"}, plafonds_peints={"b": "bleu"})
    assert [nom for nom in objets if nom.startswith("plafond")] == ["plafond", "plafond_b"]
    peinture, sol = objets["plafond_b"], objets["sol_b"]
    assert peinture.materiau == "bleu"
    assert boite(peinture.faces)[2] == pytest.approx((PLAFOND_M - EPAISSEUR_PEINTURE_PLAFOND_M, PLAFOND_M), abs=1e-4)
    assert {(x, n) for face in peinture.faces for x, n, _ in face} == {(x, n) for face in sol.faces for x, n, _ in face}


def test_un_plafonnier_par_luminaire_fixe_dans_le_logement(tmp_path: Path):
    objets = maquette_d_essai(tmp_path, luminaires_fixes=[["dedans", 1.0, 2.0], ["dehors", 4.5, 1.5]])
    assert [nom for nom in objets if nom.startswith("plafonnier_")] == ["plafonnier_dedans"]
    objet = objets["plafonnier_dedans"]
    assert objet.materiau == "plafonnier"
    r = DIAMETRE_PLAFONNIER_M / 2
    verifier_boite(objet.faces, (1.0 - r, 1.0 + r), (2.0 - r, 2.0 + r), (PLAFOND_M - EPAISSEUR_PLAFONNIER_M, PLAFOND_M))


def test_un_spot_est_colle_sous_le_plafond_ou_sous_un_caisson_au_plafond(tmp_path: Path):
    spots = [["spot", "libre", 3.0, 2.0], ["spot", "sous_caisson", 0.5, 0.4], ["spot", "sur_meuble", 2.0, 0.4], ["spot", "non_montre", 2.0, 2.0]]
    meubles = [objet_d_essai("caisson", 0.1, 0.1, 1.0, 0.6, base_m=2.2, hauteur_m=0.3),
               objet_d_essai("meuble", 1.7, 0.1, 0.6, 0.6, base_m=1.0, hauteur_m=0.5)]  # ne monte pas jusqu'au plafond
    objets = maquette_d_essai(tmp_path, electricite=spots, equipements=meubles, spots_maquette=["libre", "sous_caisson", "sur_meuble"])
    assert [nom for nom in objets if nom.startswith("spot_")] == ["spot_libre", "spot_sous_caisson", "spot_sur_meuble"]
    r = DIAMETRE_SPOT_M / 2
    for nom, x, y, dessous in (("libre", 3.0, 2.0, PLAFOND_M), ("sous_caisson", 0.5, 0.4, 2.2), ("sur_meuble", 2.0, 0.4, PLAFOND_M)):
        assert objets[f"spot_{nom}"].materiau == "spot"
        verifier_boite(objets[f"spot_{nom}"].faces, (x - r, x + r), (y - r, y + r), (dessous - EPAISSEUR_SPOT_M, dessous))


CONDUIT = {"id": "essai", "debut": [EST, 1.5], "fin": [5.0, 1.5], "z_m": 2.3, "diametre_m": 0.125, "ventilateur": {"debut_m": 0.2, "longueur_m": 0.4, "diametre_m": 0.2}}


def test_un_conduit_d_extraction_a_son_ventilateur_en_ligne_et_sa_bouche_dans_la_piece(tmp_path: Path):
    """Le conduit part de la face du mur de l'est et le traverse : la bouche est du cote oppose a `fin`, dans la piece."""
    objets = maquette_d_essai(tmp_path, conduits_maquette=[CONDUIT])
    v = CONDUIT["ventilateur"]
    attendus = [("conduit_essai", "inox", CONDUIT["diametre_m"], (EST, 5.0)),
                ("ventilateur_essai", "equipement", v["diametre_m"], (EST + v["debut_m"], EST + v["debut_m"] + v["longueur_m"])),
                ("bouche_essai", "appareillage", DIAMETRE_BOUCHE_EXTRACTION_M, (EST - EPAISSEUR_BOUCHE_EXTRACTION_M, EST))]
    for nom, materiau, diametre, etendue_x in attendus:
        objet = objets[nom]
        assert objet.materiau == materiau
        assert boite(objet.faces)[0] == pytest.approx(etendue_x, abs=1e-3)
        rayon = max(math.hypot(n - 1.5, z - CONDUIT["z_m"]) for face in objet.faces for _, n, z in face)  # la distance a l'axe
        assert rayon == pytest.approx(diametre / 2, abs=1e-3)


def test_une_bouche_d_aeration_sort_du_mur_dans_la_piece_a_l_ecart_donne_du_plafond(tmp_path: Path):
    objets = maquette_d_essai(tmp_path, bouches=[["sud", 2.0, SUD], ["ouest", OUEST, 1.5]], bouches_sous_plafond_m={"sud": 0.15, "ouest": 0.3})
    r = BOUCHES_DIAMETRE_M / 2
    sud, ouest = objets["bouche_aeration_sud"], objets["bouche_aeration_ouest"]
    assert sud.materiau == ouest.materiau == "noir"
    verifier_boite(sud.faces, (2.0 - r, 2.0 + r), (SUD, SUD + SAILLIE_BOUCHE_M), (PLAFOND_M - 0.15 - 2 * r, PLAFOND_M - 0.15))
    verifier_boite(ouest.faces, (OUEST, OUEST + SAILLIE_BOUCHE_M), (1.5 - r, 1.5 + r), (PLAFOND_M - 0.3 - 2 * r, PLAFOND_M - 0.3))


def test_une_plaque_est_sur_la_face_du_mur_large_de_ses_postes_a_la_hauteur_donnee(tmp_path: Path):
    plaque = maquette_d_essai(tmp_path, electricite=[["prise", "double", 1.0, NORD, 2]], hauteurs_electricite={"double": 0.8})["elec_double"]
    assert plaque.materiau == "appareillage"
    demi = (PLAQUE_M + PAS_PLAQUE_M) / 2
    verifier_boite(plaque.faces, (1.0 - demi, 1.0 + demi), (NORD - EPAISSEUR_PLAQUE_M, NORD), (0.8 - HAUTEUR_PLAQUE_M / 2, 0.8 + HAUTEUR_PLAQUE_M / 2))


def test_les_plaques_sans_hauteur_donnee_ont_celle_de_leur_genre_et_ni_spot_ni_plan_de_travail_n_en_ont(tmp_path: Path):
    electricite = [["prise", "prise", OUEST, 1.0], ["interrupteur", "interrupteur", OUEST, 1.5], ["volet", "volet", OUEST, 2.0],
                   ["spot", "spot", 2.0, 2.0], ["prise", "dans_l_ilot", 2.0, 1.0]]
    ilot = objet_d_essai("ilot", 1.5, 0.7, 1.0, 0.6, hauteur_m=0.9)
    objets = maquette_d_essai(tmp_path, electricite=electricite, plans_de_travail=[ilot])
    assert [nom for nom in objets if nom.startswith("elec_")] == ["elec_prise", "elec_interrupteur", "elec_volet"]
    for nom, y, hauteur in (("prise", 1.0, HAUTEUR_PRISE_M), ("interrupteur", 1.5, HAUTEUR_INTERRUPTEUR_M), ("volet", 2.0, HAUTEUR_INTERRUPTEUR_M)):
        verifier_boite(objets[f"elec_{nom}"].faces, (OUEST, OUEST + EPAISSEUR_PLAQUE_M), (y - PLAQUE_M / 2, y + PLAQUE_M / 2),
                       (hauteur - HAUTEUR_PLAQUE_M / 2, hauteur + HAUTEUR_PLAQUE_M / 2))


@pytest.mark.parametrize("cles", [{}, {"largeur_m": 0.45, "hauteur_m": 0.5, "saillie_m": 0.07, "bas_m": 1.25}], ids=["valeurs courantes", "cle tableau_electrique"])
def test_le_tableau_electrique_est_un_coffret_contre_le_mur_centre_sur_son_symbole(tmp_path: Path, cles: dict):
    objet = maquette_d_essai(tmp_path, electricite=[["tableau", "coffret", EST, 1.2]], tableau_electrique=cles)["elec_coffret"]
    t = {**TABLEAU_ELECTRIQUE, **cles}
    assert objet.materiau == "appareillage"
    verifier_boite(objet.faces, (EST - t["saillie_m"], EST), (1.2 - t["largeur_m"] / 2, 1.2 + t["largeur_m"] / 2), (t["bas_m"], t["bas_m"] + t["hauteur_m"]))


def test_une_applique_est_couchee_sauf_celle_d_appliques_verticales_posee_debout(tmp_path: Path):
    objets = maquette_d_essai(tmp_path, electricite=[["applique", "couchee", 1.0, NORD], ["applique", "debout", 3.0, SUD]], appliques_verticales={"debout": 1.6})
    couchee, debout = objets["applique_couchee"], objets["applique_debout"]
    assert couchee.materiau == debout.materiau == "applique"
    large, haut = LARGEUR_APPLIQUE_M / 2, HAUT_APPLIQUE_M / 2
    verifier_boite(couchee.faces, (1.0 - large, 1.0 + large), (NORD - SAILLIE_APPLIQUE_M, NORD), (HAUTEUR_APPLIQUE_M - haut, HAUTEUR_APPLIQUE_M + haut))
    verifier_boite(debout.faces, (3.0 - haut, 3.0 + haut), (SUD, SUD + SAILLIE_APPLIQUE_M), (1.6 - large, 1.6 + large))  # les deux dimensions echangees


APPAREILS = [["prise", "prise", OUEST, 1.0], ["spot", "spot", 2.0, 2.0], ["applique", "applique", 1.0, NORD]]
BOUCHE = {"bouches": [["bouche", 2.0, SUD]]}


def conduit(**champs: object) -> dict:
    return {"conduits_maquette": [{**CONDUIT, **champs}]}


@pytest.mark.parametrize(("cles", "message"), [
    ({"plafonds_peints": {"grenier": "noir"}}, "plafonds_peints : zone inconnue du plan : grenier"),
    ({"plafonds_peints": {"piece": "fuchsia"}}, r"materiau inconnu : plafond_piece \(fuchsia\)"),
    ({"spots_maquette": ["inconnu"]}, "spots_maquette : .*inconnu"),
    ({"spots_maquette": ["applique"]}, "spots_maquette : .*applique"),
    ({"appliques_verticales": {"inconnu": 1.0}}, "appliques_verticales : .*inconnu"),
    ({"appliques_verticales": {"spot": 1.0}}, "appliques_verticales : .*spot"),
    ({"hauteurs_electricite": {"inconnu": 1.0}}, "hauteurs_electricite : .*inconnu"),
    ({"hauteurs_electricite": {"spot": 1.0}}, "hauteurs_electricite : .*spot"),
    (BOUCHE, "bouches_sous_plafond_m : .*ecart : bouche"),
    ({**BOUCHE, "bouches_sous_plafond_m": {"bouche": 0.1, "autre": 0.1}}, "bouches_sous_plafond_m : .*ecart : autre"),
    (conduit(ventilateur={**CONDUIT["ventilateur"], "longueur_m": 2.0}), "conduits_maquette essai : le ventilateur"),
    (conduit(ventilateur={**CONDUIT["ventilateur"], "debut_m": -0.1}), "conduits_maquette essai : le ventilateur"),
    (conduit(z_m=PLAFOND_M - 0.08), "conduits_maquette essai : le conduit"),  # le ventilateur depasse le plafond, pas le conduit
    (conduit(z_m=0.08), "conduits_maquette essai : le conduit"),
])
def test_un_appareil_mal_decrit_arrete_le_programme(tmp_path: Path, cles: dict, message: str):
    with pytest.raises(SystemExit, match=message):
        maquette_d_essai(tmp_path, electricite=APPAREILS, **cles)
