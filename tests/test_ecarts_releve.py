"""Tests des ecarts entre le releve laser et le plan actuel (modele/releve.py et la commande ecarts).

Lancer : <python du venv> -m pytest
"""
from pathlib import Path

import pytest

from depot import ecrire_json, piece_d_essai
from plan_logement import cli, generation
from plan_logement.donnees.chargement import charger
from plan_logement.modele.plan import espace_libre
from plan_logement.modele.releve import longueur_dessinee
from plan_logement.projet import projet_du_dossier
from test_cotes_relevees import EST_H, LOGEMENT, OUEST_H, mesure


@pytest.mark.parametrize("x, sens, attendu", [
    (0.5, "horizontale", 0.865),  # du mur de l'ouest a la cloison
    (2.0, "horizontale", 2.865),  # de la cloison au mur de l'est
    (2.0, "verticale", 2.8),
])
def test_la_longueur_dessinee_va_d_une_face_a_l_autre_par_le_point(x: float, sens: str, attendu: float, tmp_path: Path):
    plan = piece_d_essai(tmp_path, cloisons=[[1.0, 0.0, 1.0, 3.0]])
    axes = charger(tmp_path / "essai.json")["axes"]
    assert longueur_dessinee(espace_libre(plan), axes, mesure("m", x, 1.5, sens, 1.0)) == pytest.approx(attendu, abs=1e-4)


def test_une_mesure_dont_le_point_est_dans_un_mur_arrete_le_programme(tmp_path: Path):
    plan = piece_d_essai(tmp_path, cloisons=[[1.0, 0.0, 1.0, 3.0]])
    axes = charger(tmp_path / "essai.json")["axes"]
    with pytest.raises(SystemExit, match="mesure dans-la-cloison : le point tombe dans un mur"):
        longueur_dessinee(espace_libre(plan), axes, mesure("dans-la-cloison", 1.0, 1.5, "horizontale", 1.0))


def ecrire_logement(dossier: Path, releve: dict) -> None:
    """Le logement de test_cotes_relevees (LOGEMENT) et son releve, dans `dossier`/donnees."""
    (dossier / "donnees").mkdir()
    ecrire_json(dossier / "donnees" / "actuel.json", {"epaisseur_murs_m": 0.2, "epaisseur_cloisons_m": 0.07, "pieces": {}, **LOGEMENT})
    ecrire_json(dossier / "donnees" / "releve-actuel.json", releve)


# est-v a 3 cm du dessin ne confirme ni E5 ni C1 ; la somme des troncons confirme E1 (0,869 + 2,93 - 0,07 + 0,07 = 3,799 pour 3,8)
ECARTS = {
    "mesures": [{**OUEST_H, "nom": "Chambre, largeur", "mesure_m": 0.869}, {**EST_H, "nom": "Salon, largeur", "mesure_m": 2.93, "dont_m": 0.07},
                mesure("est-v", 2.0, 1.5, "verticale", 2.77)],
    "troncons": {"E1": {"mesures": ["ouest-h", "est-h"], "plus_m": 0.07}},
    "non_mesurables": {"E4": "pilier", "E3": "meuble"},
}


def test_les_ecarts_donnent_une_ligne_par_mesure_puis_les_deux_lignes_des_murs(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    ecrire_logement(tmp_path, ECARTS)
    generation.afficher_ecarts(projet_du_dossier(tmp_path))
    lignes = capsys.readouterr().out.splitlines()
    assert [ligne.split() for ligne in lignes[:-2]] == [
        ["mesure", "dessine", "mesure", "ecart", "%", "nom"],
        ["ouest-h", "0.865", "0.869", "+0.004", "+0.5", "Chambre,", "largeur"],
        ["est-h", "2.865", "2.860", "-0.005", "-0.2", "Salon,", "largeur"],
        ["est-v", "2.800", "2.770", "-0.030", "-1.1", "est-v"],
    ]
    assert lignes[-2:] == ["murs non confirmes par le releve : E2, E5, C1", "murs non mesurables : E3 (meuble), E4 (pilier)"]  # l'ordre du tableau des murs


def test_sans_la_somme_des_troncons_le_mur_passe_dans_les_non_confirmes(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    ecrire_logement(tmp_path, {cle: valeur for cle, valeur in ECARTS.items() if cle != "troncons"})
    generation.afficher_ecarts(projet_du_dossier(tmp_path))
    assert capsys.readouterr().out.splitlines()[-2] == "murs non confirmes par le releve : E1, E2, E5, C1"


def test_les_deux_lignes_des_murs_disent_aucun_quand_tout_est_confirme(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    longueurs = {"E1": 3.8, "E2": 1.86, "E3": 1.33, "E4": 2.86, "E5": 2.8, "C1": 2.8}
    ecrire_logement(tmp_path, {"mesures": [], "le_long": {numero: {"nom": numero, "mesure_m": m} for numero, m in longueurs.items()}})
    generation.afficher_ecarts(projet_du_dossier(tmp_path))
    assert capsys.readouterr().out.splitlines()[1:] == ["murs non confirmes par le releve : aucun", "murs non mesurables : aucun"]


@pytest.mark.parametrize("cle, entree", [("mesures", OUEST_H), ("menuiseries", {"id": "F1", "largeur_m": 1.0})], ids=["mesures", "menuiseries"])
def test_un_id_en_double_dans_le_releve_arrete_le_programme(cle: str, entree: dict, tmp_path: Path):
    ecrire_logement(tmp_path, {**ECARTS, cle: [entree, {**entree, "mesure_m": 2.0}]})
    with pytest.raises(SystemExit, match=rf"releve-actuel\.json : id en double {entree['id']} \(cle {cle}\)"):
        generation.releve_laser(projet_du_dossier(tmp_path))


def test_la_commande_ecarts_se_lance_depuis_le_dossier_du_logement(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]):
    ecrire_logement(tmp_path, ECARTS)
    monkeypatch.chdir(tmp_path)
    cli.main(["ecarts"])
    assert "murs non confirmes par le releve : E2, E5, C1" in capsys.readouterr().out
