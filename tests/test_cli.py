"""Tests de la ligne de commande (cli.py) : un argument manquant ou inconnu arrete la commande sur un message d'usage, sans rien generer ;
une commande lancee hors d'un dossier de logement s'arrete sur un message.

Lancer : <python du venv> -m pytest
"""
from pathlib import Path

import pytest

from depot import copier_donnees
from plan_logement.cli import main


@pytest.mark.parametrize("arguments", [
    [],
    ["commande_inconnue"],
    ["plan"],
    ["plan", "donnees/actuel.json"],
    ["plan", "donnees/actuel.json", "sortie.svg", "clean"],  # l'ancien mot du mode sans filigrane : un mot en trop est refuse
    ["plan", "donnees/actuel.json", "sortie.svg", "--option-inconnue"],
    ["travaux"],
    ["releve"],
    ["dossier"],
    ["ecarts", "en_trop"],
])
def test_arguments_invalides_affichent_l_usage(arguments: list[str], capsys: pytest.CaptureFixture[str]):
    with pytest.raises(SystemExit) as arret:
        main(arguments)
    assert arret.value.code == 2
    assert "usage: plan_logement" in capsys.readouterr().err


def test_une_commande_lancee_hors_d_un_dossier_de_logement_s_arrete(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit, match="n'est pas un dossier de logement"):
        main(["ecarts"])


def test_une_commande_cree_le_dossier_de_sa_sortie(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Un logement neuf n'a que donnees/ : la premiere commande cree plans/."""
    copier_donnees(tmp_path)
    monkeypatch.chdir(tmp_path)
    main(["plan", "donnees/actuel.json", "plans/actuel.svg"])
    assert (tmp_path / "plans" / "actuel.svg").is_file()
