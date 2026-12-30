"""Tests des pages de texte du dossier de devis (rendu/notice.py).

Lancer : <python du venv> -m pytest
"""


from plan_logement.rendu.notice import notice_html, pages_html


def test_une_ligne_de_tirets_commence_une_nouvelle_page():
    assert pages_html("# Titre\n- un\n---\n## Suite\n- deux") == ["<h1>Titre</h1>\n<ul><li>un</li></ul>", "<h2>Suite</h2>\n<ul><li>deux</li></ul>"]
    assert pages_html("Une phrase.") == ["<p>Une phrase.</p>"]


def test_titres_puces_et_paragraphes():
    texte = "# Titre\n\nUne phrase.\n\n## Partie\n\n- un\n- deux\n\nFin."
    assert notice_html(texte) == "<h1>Titre</h1>\n<p>Une phrase.</p>\n<h2>Partie</h2>\n<ul><li>un</li><li>deux</li></ul>\n<p>Fin.</p>"


def test_le_html_de_la_notice_est_echappe():
    assert notice_html("a < b & <script>") == "<p>a &lt; b &amp; &lt;script&gt;</p>"
