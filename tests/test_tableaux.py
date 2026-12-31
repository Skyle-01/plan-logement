"""Tests des tableaux sous le plan (murs, surfaces, menuiseries) et des cotes des cloisons, dans la piece d'essai.

Lancer : <python du venv> -m pytest
"""
import re
from pathlib import Path

import pytest

from depot import piece_d_essai
from plan_logement.donnees.axes import px_x
from plan_logement.modele.plan import Plan, longueurs_murs
from plan_logement.rendu.tableaux import (
    cotes_cloisons_layer,
    lignes_menuiseries,
    lignes_murs,
    lignes_surfaces,
)


def plan_des_murs(dossier: Path, **cles: object) -> Plan:
    """La piece avec un mur de chaque genre. La cloison C1 (x = 2,505) la traverse : ses faces sont a 2,47 et 2,54 m. C2, de 10 cm, la rejoint en son milieu."""
    return piece_d_essai(
        dossier,
        murs_beton=[[4.0, 2.0, 3.3, 2.0, "B1"]],  # part du mur de l'est, bout libre a 3,3 m
        cloisons=[[2.505, 0.0, 2.505, 3.0, "C1"], [0.0, 1.5, 2.505, 1.5, "C2", 0, 0, 0.1]],
        verrieres=[[0.0, 2.2, 2.505, 2.2, "V1"]], epaisseur_verrieres_m=0.05,
        faux_murs=[[2.505, 1.0, 4.0, 1.0, "plein", "P1"]],
        matiere_murs="brique", **cles)


def test_chaque_mur_a_sa_ligne_avec_sa_longueur_de_face_a_face_et_son_epaisseur(tmp_path: Path):
    plan = plan_des_murs(tmp_path)
    assert lignes_murs(longueurs_murs(plan), None, plan.matiere_murs) == [
        ("E1", "Extérieur (brique)", "20,0", "3,80", "4,20"),  # face interieure, puis face exterieure
        ("E2", "Extérieur (brique)", "20,0", "2,80", "3,20"),
        ("E3", "Extérieur (brique)", "20,0", "3,80", "4,20"),
        ("E4", "Extérieur (brique)", "20,0", "2,80", "3,20"),
        ("B1", "Intérieur (plein)", "20,0", "0,70", ""),  # de la face a 3,9 m au bout libre, 10 cm au-dela de l'axe a 3,3 m
        ("C1", "Cloison", "7,0", "2,80", ""),  # rejointe par le milieu, elle garde toute sa longueur
        ("C2", "Cloison", "10,0", "2,37", ""),  # du mur de l'ouest a la face de C1
        ("V1", "Cloison vitrée", "5,0", "2,37", ""),
        ("P1", "Séparation dure", "-", "1,36", ""),  # de la face de C1 au mur de l'est
    ]


def test_le_calque_des_cotes_est_masque_et_ne_cote_ni_le_contour_ni_le_beton(tmp_path: Path):
    plan = plan_des_murs(tmp_path)
    calque = cotes_cloisons_layer(plan, longueurs_murs(plan))
    assert 'id="cotes-cloisons" style="display:none"' in calque
    assert re.findall(r'id="cote_cloison_(\w+)"', calque) == ["C1", "C2", "V1", "P1"]
    assert re.findall(r">([\d,]+ m)</text>", calque) == ["2,80 m", "2,37 m", "2,37 m", "1,36 m"]


@pytest.mark.parametrize("retournees, ecart_px", [([], -3.0), (["C1"], 3.0)])
def test_une_cote_retournee_passe_de_l_autre_cote_de_sa_cloison(retournees: list[str], ecart_px: float, tmp_path: Path):
    plan = plan_des_murs(tmp_path, cotes_cloisons_retournees=retournees)
    calque = cotes_cloisons_layer(plan, longueurs_murs(plan))
    x = float(re.search(r'id="cote_cloison_C1"><line x1="([\d.]+)"', calque)[1])
    assert x == pytest.approx(px_x(2.505) + ecart_px, abs=1e-2)


def test_les_surfaces_listent_les_pieces_les_zones_hors_total_les_sommes_et_le_total_non_arrondi(tmp_path: Path):
    # bureau et chambre : 1,155 x 2,8 = 3,234 m2 chacun, soit 3,23 + 3,23 = 6,46 une fois arrondis, mais 6,468 en tout ; placard : 1,35 x 2,8 = 3,78 m2
    pieces = {"a": {"nom": "Bureau", "genre": "piece", "point": [0.5, 1.5]}, "b": {"nom": "Chambre", "genre": "piece", "point": [2.0, 1.5]}}
    plan = piece_d_essai(tmp_path, cloisons=[[1.29, 0.0, 1.29, 3.0], [2.515, 0.0, 2.515, 3.0]], pieces=pieces,
                         zones_hors_total={"placard": [3.2, 1.5]}, regroupements=[{"nom": "Nuit", "pieces": ["a", "b"]}])
    lignes, total = lignes_surfaces(plan, plan.nets())
    assert lignes == [("Bureau", "3,23"), ("Chambre", "3,23"), ("Placard (hors total)", "3,78"), ("Somme : Nuit", "6,47")]
    assert total == "6,47"


def test_le_joint_en_biais_de_deux_cloisons_n_est_retire_que_d_une_piece(tmp_path: Path):
    # deux cloisons en chevron, de (1,5 ; 0) a (2,5 ; 1,5) puis a (1,5 ; 3) : en travers, chacune occupe 0,07 x racine(13) / 3 = 0,08413 m, soit 0,2356 m2 entre les murs
    pieces = {"ouest": {"nom": "Ouest", "genre": "piece", "point": [0.5, 1.5]}, "est": {"nom": "Est", "genre": "piece", "point": [3.5, 1.5]}}
    plan = piece_d_essai(tmp_path, cloisons=[[1.5, 0.0, 2.5, 1.5], [2.5, 1.5, 1.5, 3.0]], pieces=pieces)
    nets = plan.nets()
    assert nets == pytest.approx({"ouest": 5.2956, "est": 5.1089}, abs=2e-4)
    assert sum(nets.values()) + 0.2356 == pytest.approx(3.8 * 2.8, abs=2e-4)


def test_les_menuiseries_sont_listees_par_genre_avec_leur_largeur_et_leur_ouverture(tmp_path: Path):
    plan = piece_d_essai(
        tmp_path,
        fenetres=[{"numero": "F1", "debut": [0.4, 3.0], "fin": [1.0, 3.0]}, {"numero": "F2", "debut": [1.5, 3.0], "fin": [2.5, 3.0]},
                  {"numero": "F3", "debut": [0.5, 0.0], "fin": [1.7, 0.0]}],
        ouvrants_fenetres={"F2": {"gonds": "debut"}, "F3": {"gonds": "fin", "largeur_m": 0.5}},
        portes_coulissantes=[{"id": "porte_cellier", "numero": "D4", "debut": [2.5, 1.5], "fin": [3.23, 1.5]}],
        portes=[{"id": "porte_chambre", "numero": "D3", "charniere": [1.0, 1.5], "autre": [1.83, 1.5], "ouvre": "sud"}],
        portes_fixes=[{"id": "entree", "numero": "D1", "nom": "Entrée", "debut": [2.0, 0.0], "fin": [2.9, 0.0], "gonds": "debut", "ouvre": "nord"},
                      {"id": "double", "numero": "D2", "nom": "Porte double", "debut": [0.0, 0.5], "fin": [0.0, 1.9], "gonds": "deux", "ouvre": "est"}])
    assert lignes_menuiseries(plan, None) == [
        ("F1 Fenêtre, haut", "0,60", "inconnue", "inconnue"),
        ("F2 Fenêtre, haut", "1,00", "inconnue", "1 vantail, intérieur"),
        ("F3 Fenêtre, bas", "1,20", "inconnue", "1 vantail + fixe, intérieur"),
        ("D1 Entrée", "0,90", "inconnue", "vers le haut"),
        ("D2 Porte double", "1,40", "inconnue", "2 vantaux, vers la droite"),
        ("D3 Porte chambre", "0,83", "inconnue", "vers le bas"),
        ("D4 Porte cellier (galandage)", "0,73", "inconnue", "vantail dans la cloison"),
    ]
