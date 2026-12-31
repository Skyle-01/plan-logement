"""Tests de la numerotation : un numero repris d'un plan a l'autre par un autre mur ou une autre porte est signale, et les pastilles des numeros.

Lancer : <python du venv> -m pytest
"""
import json
from pathlib import Path

import pytest

from depot import PROJET, copier_donnees, ecrire_json, piece_d_essai
from plan_logement import generation
from plan_logement.donnees.axes import px_x, px_y
from plan_logement.modele.plan import Plan
from plan_logement.modele.travaux import numeros_reutilises

MUR = "ATTENTION : le numero C1 designe un autre mur dans le plan futur que dans le plan actuel"
PORTE = "ATTENTION : le numero D1 designe une autre porte dans le plan futur que dans le plan actuel"
CLOISON = {"cloisons": [[2.0, 0.0, 2.0, 2.0, "C1"]]}


def battant(x: float, ouvre: str = "nord") -> dict:
    return {"portes": [{"id": "porte", "numero": "D1", "charniere": [x, 1.5], "autre": [x + 0.8, 1.5], "ouvre": ouvre}]}


def coulissante(debut: float, fin: float) -> dict:
    return {"portes_coulissantes": [{"id": "porte", "numero": "D1", "debut": [debut, 1.5], "fin": [fin, 1.5]}]}


def plan_dans(dossier: Path, cles: dict) -> Plan:
    dossier.mkdir()
    return piece_d_essai(dossier, **cles)


@pytest.mark.parametrize("actuel, futur, attendu", [
    (CLOISON, CLOISON, []),
    (CLOISON, {"cloisons": [[2.0, 0.0, 2.0, 1.0, "C1"]]}, []),  # raccourci
    (CLOISON, {"cloisons": [[2.0, 0.0, 2.0, 3.0, "C1"]]}, []),  # prolonge
    (CLOISON, {"cloisons": [[1.0, 0.0, 1.0, 2.0, "C2"]]}, []),  # chaque numero n'est que dans un des deux plans
    (CLOISON, {"cloisons": [[1.0, 0.0, 1.0, 2.0, "C1"]]}, [MUR]),
    (CLOISON, {"cloisons": [], "verrieres": [[2.0, 0.0, 2.0, 2.0, "C1"]], "epaisseur_verrieres_m": 0.05}, [MUR]),  # meme axe, autre genre
    (battant(1.0), battant(1.0), []),
    (battant(1.0), battant(2.0), [PORTE]),
    (battant(1.0), battant(1.0, "sud"), [PORTE]),
    (coulissante(1.0, 1.8), coulissante(1.0, 1.8), []),
    (coulissante(1.0, 1.8), coulissante(2.0, 2.8), [PORTE]),
    (coulissante(1.0, 1.8), coulissante(1.8, 1.0), [PORTE]),  # le vantail rentre de l'autre cote
], ids=["meme mur", "raccourci", "prolonge", "numeros distincts", "autre mur", "autre genre",
        "meme battant", "battant ailleurs", "battant dans l'autre sens", "meme coulissante", "coulissante ailleurs", "coulissante dans l'autre sens"])
def test_un_numero_repris_par_un_autre_mur_ou_une_autre_porte_est_signale(actuel: dict, futur: dict, attendu: list[str], tmp_path: Path):
    assert numeros_reutilises(plan_dans(tmp_path / "actuel", actuel), plan_dans(tmp_path / "futur", futur)) == attendu


def test_la_commande_travaux_affiche_les_numeros_repris(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    copie = copier_donnees(tmp_path)
    futur = json.loads((copie / "futur.json").read_text(encoding="utf-8"))
    echange = {"D4": "D5", "D5": "D4"}
    futur["portes"] = [{**p, "numero": echange.get(p["numero"], p["numero"])} for p in futur["portes"]]
    ecrire_json(copie / "futur.json", futur)
    generation.generer_travaux(PROJET._replace(donnees=copie), tmp_path / "travaux.svg")
    assert [ligne for ligne in capsys.readouterr().out.splitlines() if ligne.startswith("ATTENTION")] == [
        "ATTENTION : le numero D4 designe une autre porte dans le plan futur que dans le plan actuel",
        "ATTENTION : le numero D5 designe une autre porte dans le plan futur que dans le plan actuel",
    ]


def test_les_pastilles_des_menuiseries_sont_au_milieu_de_l_ouverture_plus_le_decalage_d_une_porte(tmp_path: Path):
    plan = piece_d_essai(
        tmp_path,
        portes_coulissantes=[{"id": "cellier", "numero": "D3", "debut": [2.5, 1.5], "fin": [3.3, 1.5], "decalage": [-2.0, 5.0]}],
        portes=[{"id": "chambre", "numero": "D2", "charniere": [1.0, 1.5], "autre": [1.8, 1.5], "ouvre": "sud", "decalage": [3.0, -4.0]}],
        portes_fixes=[{"id": "entree", "numero": "D1", "nom": "Entree", "debut": [2.0, 0.0], "fin": [2.9, 0.0], "gonds": "debut", "ouvre": "nord"}],
        fenetres=[{"numero": "F1", "debut": [0.0, 1.0], "fin": [0.0, 1.6]}])
    pastilles = plan.pastilles_menuiseries()
    assert [numero for numero, _, _ in plan.menuiseries()] == ["F1", "D1", "D2", "D3"]
    assert [numero for numero, _, _ in pastilles] == ["F1", "D1", "D2", "D3"]
    assert [v for _, x, y in pastilles for v in (x, y)] == pytest.approx([
        px_x(0.0), px_y(1.3),
        px_x(2.45), px_y(0.0),
        px_x(1.4) + 3.0, px_y(1.5) - 4.0,
        px_x(2.9) - 2.0, px_y(1.5) + 5.0,
    ], abs=1e-3)


def test_le_decalage_d_une_pastille_ne_deplace_que_celle_de_son_mur(tmp_path: Path):
    plan = piece_d_essai(tmp_path, decalages_pastilles={"E1": [10.0, -3.0]})
    assert [numero for numero, _, _ in plan.numeros_murs] == ["E1", "E2", "E3", "E4"]
    assert [v for _, x, y in plan.numeros_murs for v in (x, y)] == pytest.approx([
        px_x(2.0) + 10.0, px_y(3.0) - 3.0,
        px_x(4.0), px_y(1.5),
        px_x(2.0), px_y(0.0),
        px_x(0.0), px_y(1.5),
    ], abs=1e-3)
