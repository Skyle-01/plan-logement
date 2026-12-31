"""Tests des pages de texte du dossier de devis (rendu/notice.py) et de l'ordre de ses pages (generation.generer_dossier), sans lancer Edge.

Lancer : <python du venv> -m pytest
"""
from pathlib import Path

import pytest

from depot import ecrire_json
from plan_logement import generation
from plan_logement.projet import projet_du_dossier
from plan_logement.rendu.notice import notice_html, pages_html


def test_une_ligne_de_tirets_commence_une_nouvelle_page():
    assert pages_html("# Titre\n- un\n---\n## Suite\n- deux") == ["<h1>Titre</h1>\n<ul><li>un</li></ul>", "<h2>Suite</h2>\n<ul><li>deux</li></ul>"]
    assert pages_html("Une phrase.") == ["<p>Une phrase.</p>"]


def test_titres_puces_et_paragraphes():
    texte = "# Titre\n\nUne phrase.\n\n## Partie\n\n- un\n- deux\n\nFin."
    assert notice_html(texte) == "<h1>Titre</h1>\n<p>Une phrase.</p>\n<h2>Partie</h2>\n<ul><li>un</li><li>deux</li></ul>\n<p>Fin.</p>"


def test_le_html_de_la_notice_est_echappe():
    assert notice_html("a < b & <script>") == "<p>a &lt; b &amp; &lt;script&gt;</p>"


def test_le_dossier_enchaine_le_texte_avant_les_images_et_le_texte_apres(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    for dossier in ("donnees", "plans", "vues-3d"):
        (tmp_path / dossier).mkdir()
    images = ["plans/b.png", "vues-3d/vue.png", "plans/a.png"]
    for image in images:
        (tmp_path / image).touch()
    ecrire_json(tmp_path / "donnees" / "logement.json", {"dossier": {"avant": "avant.md", "images": images, "apres": "apres.md"}})
    (tmp_path / "donnees" / "avant.md").write_text("# Un\n---\n# Deux", encoding="utf-8", newline="\n")
    (tmp_path / "donnees" / "apres.md").write_text("Fin.", encoding="utf-8", newline="\n")
    appels = []
    monkeypatch.setattr(generation, "exporter_dossier", lambda pages, plans, pdf: appels.append((pages, plans, pdf)))
    generation.generer_dossier(projet_du_dossier(tmp_path), tmp_path / "dossier.pdf")
    b, vue, a = (tmp_path / image for image in images)
    assert appels == [(["<h1>Un</h1>", "<h1>Deux</h1>", b, vue, a, "<p>Fin.</p>"], [b, a], tmp_path / "dossier.pdf")]
