"""Tests de l'export (export.py), sans lancer Edge.

Lancer : <python du venv> -m pytest
"""
import sys
import threading
from pathlib import Path

import pytest

from plan_logement import export


@pytest.fixture(autouse=True)
def edge_factice(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Dossier de travail temporaire, un Edge qui existe sans etre lance, et une attente courte pour que le test d'un rendu absent reste rapide."""
    monkeypatch.setattr(export, "TRAVAIL", tmp_path)
    monkeypatch.setattr(export, "EDGE", Path(sys.executable))
    monkeypatch.setattr(export, "DELAI_S", 1.0)
    monkeypatch.setattr(export, "PAS_S", 0.05)


def test_un_rendu_ecrit_apres_le_retour_du_lanceur_est_attendu(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Le lanceur d'Edge rend la main avant la fin du rendu : le fichier apparait un peu plus tard et l'export le trouve."""
    sortie = tmp_path / "rendu.png"
    ecritures: list[threading.Timer] = []

    def lanceur_qui_rend_la_main_trop_tot(*args, **options):
        ecriture = threading.Timer(0.3, sortie.write_bytes, args=(b"rendu",))
        ecriture.start()
        ecritures.append(ecriture)

    monkeypatch.setattr(export.subprocess, "run", lanceur_qui_rend_la_main_trop_tot)
    export.rendre("<html></html>", sortie)
    assert sortie.read_bytes() == b"rendu"
    ecritures[0].join()


def test_un_rendu_absent_arrete_l_export(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Edge n'ecrit rien : le rendu d'un export precedent, reste au meme endroit, ne passe pas pour celui de cette fois."""
    monkeypatch.setattr(export.subprocess, "run", lambda *args, **options: None)
    (tmp_path / "rendu.png").write_bytes(b"rendu d'un export precedent")
    svg = tmp_path / "plan.svg"
    svg.write_text('<svg viewBox="0 0 100 50"></svg>', encoding="utf-8")
    with pytest.raises(SystemExit, match="Edge n'a pas produit"):
        export.exporter_png(svg, tmp_path / "plan.png")
    assert not (tmp_path / "plan.png").exists()


def test_un_edge_qui_ne_rend_pas_la_main_arrete_l_export(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Edge reste bloque : le delai du lancement est depasse et le programme s'arrete au lieu d'attendre sans fin."""
    def lanceur_bloque(*args, **options):
        raise export.subprocess.TimeoutExpired(args[0], options["timeout"])

    monkeypatch.setattr(export.subprocess, "run", lanceur_bloque)
    with pytest.raises(SystemExit, match="Edge n'a pas rendu la main apres"):
        export.rendre("<html></html>", tmp_path / "rendu.png")


def test_taille_page_lit_le_viewbox(tmp_path: Path):
    svg = tmp_path / "plan.svg"
    svg.write_text('<svg width="440.3" viewBox="0 0 440.25 220.125"></svg>', encoding="utf-8")
    assert export.taille_page(svg) == (440.25, 220.125)


def edge_qui_imprime(nombre_de_pages: int, pages: list[str]):
    """Un rendu factice : garde le HTML recu dans `pages` et ecrit un PDF qui a `nombre_de_pages` objets page, comme celui d'Edge."""
    def rendre(html: str, sortie: Path, *options: str) -> None:
        pages.append(html)
        sortie.write_bytes(b"<</Type /Pages /Count 9>>" + b"<</Type /Page /Parent 1 0 R>>" * nombre_de_pages)

    return rendre


def test_les_plans_du_dossier_sont_cales_en_bas_et_la_vue_3d_reste_centree(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    pages: list[str] = []
    monkeypatch.setattr(export, "rendre", edge_qui_imprime(2, pages))
    plan, vue_3d = tmp_path / "plan.png", tmp_path / "coupe.png"
    export.exporter_dossier([plan, vue_3d], [plan], tmp_path / "dossier.pdf")
    html = pages[0]
    assert ".en-bas{object-position:50% 100%}" in html and "object-fit:contain" in html  # le plan est ajuste a la zone puis cale en bas, centre
    assert f'<img class="plan en-bas" src="{plan.resolve().as_uri()}">' in html
    assert f'<img class="plan" src="{vue_3d.resolve().as_uri()}">' in html


@pytest.mark.parametrize("pages_du_pdf", [2, 3])
def test_une_page_de_texte_qui_deborde_est_signalee(pages_du_pdf: int, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]):
    """Un texte trop long pour sa page en ajoute une au PDF : le dossier a alors plus de pages que ses 2 elements, et l'export le dit."""
    monkeypatch.setattr(export, "rendre", edge_qui_imprime(pages_du_pdf, []))
    export.exporter_dossier(["<p>notice</p>", tmp_path / "plan.png"], [], tmp_path / "dossier.pdf")
    sortie = capsys.readouterr().out
    assert ("ATTENTION : dossier.pdf a 3 pages pour 2 attendues" in sortie) is (pages_du_pdf == 3)
    assert ("ATTENTION" in sortie) is (pages_du_pdf == 3)


def test_taille_page_lit_un_viewbox_elargi_a_gauche(tmp_path: Path):
    svg = tmp_path / "plan.svg"
    svg.write_text('<svg width="500" viewBox="-60.3 0 500.55 254.4"></svg>', encoding="utf-8")  # la terrasse depasse a gauche du plan
    assert export.taille_page(svg) == (500.55, 254.4)


def test_edge_introuvable_nomme_les_deux_dossiers(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(export, "EDGE", tmp_path / "absent.exe")
    with pytest.raises(SystemExit) as arret:
        export.rendre("<html></html>", tmp_path / "rendu.png")
    message = str(arret.value).replace("/", "\\")  # sous Linux, Path joint le dossier et la suite par un /
    assert "Edge introuvable" in message and "C:\\Program Files (x86)\\Microsoft" in message and "C:\\Program Files\\Microsoft" in message
