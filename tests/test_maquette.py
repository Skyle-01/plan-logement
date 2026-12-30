"""Tests de la maquette 3D (rendu/maquette.py) , sur des formes simples : tranches d'un mur, cylindre, caissons d'une rangee de cuisine.
La maquette de l'exemple entier est comparee par test_exemple.py.

Lancer : <python du venv> -m pytest
"""

import pytest
from shapely.geometry import box

from depot import PROJET
from plan_logement.donnees.chargement import charger
from plan_logement.modele.plan import Plan
from plan_logement.rendu.formes import (
    bibliotheque_a_cases,
    elements_de_rangee,
)
from plan_logement.rendu.maquette import (
    palette,
    repere_segment,
    texte_mtl,
    tranches,
)
from plan_logement.rendu.volumes import (
    COTES_CYLINDRE,
    Objet,
    cylindre_horizontal,
)


def test_tranches_un_mur_carre_avec_une_ouverture():
    opaque = box(0, 0, 10, 10)
    ouverture = ("F9", box(4, -1, 6, 11), 1.0, 2.0)
    res = tranches(opaque, [ouverture], 2.5)
    assert [(z0, z1) for z0, z1, _ in res] == [(0.0, 1.0), (1.0, 2.0), (2.0, 2.5)]
    assert [g.area for _, _, g in res] == [100, 80, 100]  # seule la tranche entre l'allege et le linteau perd l'aire de l'ouverture (2 x 10)


def test_tranches_ignore_une_hauteur_hors_du_mur():
    res = tranches(box(0, 0, 10, 10), [("D9", box(4, -1, 6, 11), 0.0, 3.0)], 2.5)
    assert [(z0, z1) for z0, z1, _ in res] == [(0.0, 2.5)]
    assert res[0][2].area == 80  # une porte plus haute que le plafond perce tout le mur


def test_un_cylindre_horizontal_a_des_normales_sortantes():
    a, b, z = (1.0, 2.0), (3.0, 3.0), 1.5  # axe oblique
    longueur, u, _ = repere_segment(a, b)
    faces = cylindre_horizontal(a, b, z, 0.1)
    assert len(faces) == 3 * COTES_CYLINDRE
    for face in faces:
        (x0, n0, z0), (x1, n1, z1), (x2, n2, z2) = face[:3]
        normale = ((n1 - n0) * (z2 - z0) - (z1 - z0) * (n2 - n0), (z1 - z0) * (x2 - x0) - (x1 - x0) * (z2 - z0), (x1 - x0) * (n2 - n0) - (n1 - n0) * (x2 - x0))
        centre = tuple(sum(p[i] for p in face) / len(face) for i in range(3))
        s = (centre[0] - a[0]) * u[0] + (centre[1] - a[1]) * u[1]  # abscisse du centre de la face le long de l'axe
        if len(face) == 4:  # cote : la normale s'eloigne de l'axe
            radial = (centre[0] - a[0] - s * u[0], centre[1] - a[1] - s * u[1], centre[2] - z)
            assert sum(c * r for c, r in zip(normale, radial)) > 0
        else:  # bout : la normale suit l'axe vers l'exterieur
            suivant_l_axe = normale[0] * u[0] + normale[1] * u[1]
            if s > longueur / 2:  # bout b
                assert suivant_l_axe > 0
            else:  # bout a
                assert suivant_l_axe < 0


def test_rangee_decoupee_en_caissons_donnes_autour_des_panneaux():
    # m = 1 px par m : de 0 a 1,9 m, un panneau de 0,5 a 1,1 m ; avant lui, tout le reste ; apres lui, 70 cm puis le reste (10 cm)
    elements = elements_de_rangee(0.0, 1.9, [(0.5, 1.1)], [["reste"], [0.7, "reste"]], 1.0, "rangee")
    assert [(round(a, 6), round(b, 6), genre) for a, b, genre in elements] == [(0.0, 0.5, "porte"), (0.5, 1.1, "panneau"), (1.1, 1.45, "porte"), (1.45, 1.8, "porte"), (1.8, 1.9, "fileuse")]


def test_rangee_un_caisson_de_60_cm_a_une_porte_et_un_reste_nul_n_est_pas_dessine():
    assert elements_de_rangee(0.0, 0.6, [], [[0.6, "reste"]], 1.0, "rangee") == [(0.0, 0.6, "porte")]


def test_rangee_de_tiroirs_un_tiroir_par_caisson_meme_large_et_la_fileuse_reste_plate():
    elements = elements_de_rangee(0.0, 1.0, [], [[0.9, "reste"]], 1.0, "rangee", tiroirs=True)
    assert [(round(a, 6), round(b, 6), genre) for a, b, genre in elements] == [(0.0, 0.9, "tiroir"), (0.9, 1.0, "fileuse")]


@pytest.mark.parametrize("panneaux, caissons", [([], [["reste"], ["reste"]]), ([], [["reste", "reste"]]), ([], [[1.5, "reste"]]), ([], [[0.5]]), ([(0.5, 1.1)], [["reste"]])])
def test_rangee_aux_caissons_invalides_arrete_le_programme(panneaux: list, caissons: list):
    with pytest.raises(SystemExit, match="rangee : "):
        elements_de_rangee(0.0, 1.0, panneaux, caissons, 1.0, "rangee")


def test_une_couleur_sombre_se_retrouve_apres_l_ecriture_du_mtl():
    """Le Kd est lineaire : ecrit a 2 decimales, une couleur sombre revenait fausse."""
    mtl = texte_mtl([Objet("essai", "meuble", [])], palette({"meuble": "#101010"}))
    lineaires = [float(v) for v in next(ligne for ligne in mtl.splitlines() if ligne.startswith("Kd ")).split()[1:]]
    srgb = [12.92 * c if c <= 0.0031308 else 1.055 * c ** (1 / 2.4) - 0.055 for c in lineaires]
    assert [round(c * 255) for c in srgb] == [16, 16, 16]


@pytest.mark.parametrize("champs, planche_m, tele_m", [({}, 0.02, 1.00), ({"planche_m": 0.04, "largeur_tele_m": 0.70}, 0.04, 0.70)])
def test_les_planches_et_la_tele_d_une_bibliotheque_a_cases_viennent_de_ses_champs(champs: dict, planche_m: float, tele_m: float):
    plan = Plan(charger(PROJET.actuel))
    x, y, m = 60.0, 60.0, plan.S  # px
    meuble = {"id": "essai", "hauteur_m": 1.0, "cases": [[0, 2, 0, 1]], "tele": 0, "polygone": [(x, y), (x + 2 * m, y), (x + 2 * m, y + 0.4 * m), (x, y + 0.4 * m)], **champs}
    bati, *_, tele = bibliotheque_a_cases(meuble, plan)
    xs = [x for face in tele.faces for x, _, _ in face]
    assert max(xs) - min(xs) == pytest.approx(tele_m, abs=1e-3)
    hauteurs = sorted({round(z, 4) for face in bati.faces for *_, z in face})
    assert hauteurs[-1] - hauteurs[-2] == pytest.approx(planche_m, abs=1e-4)
