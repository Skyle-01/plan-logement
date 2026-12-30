"""Pages de texte du dossier de devis : le Markdown des textes `avant` et `apres` (cle dossier de donnees/logement.json) converti en HTML.

Trois formes seulement : titre (# ou ##), puce (- ) et paragraphe, plus une ligne `---` qui commence une nouvelle page (un texte trop long pour
sa page A3 en ajoute une au PDF, ce que exporter_dossier signale par un ATTENTION). Le texte est echappe : aucun HTML n'est lu depuis la notice.
"""
import html


def pages_html(texte: str) -> list[str]:
    """Le HTML de chaque page d'un texte du dossier : le texte coupe a chaque ligne `---`."""
    pages: list[list[str]] = [[]]
    for ligne in texte.splitlines():
        if ligne.strip() == "---":
            pages.append([])
        else:
            pages[-1].append(ligne)
    return [notice_html("\n".join(page)) for page in pages]


def notice_html(texte: str) -> str:
    """HTML d'une page de texte : <h1>, <h2>, <ul><li> pour des puces qui se suivent, <p> pour une ligne de texte. Les lignes vides sont ignorees."""
    blocs: list[str] = []
    puces: list[str] = []

    def fermer_liste() -> None:
        if puces:
            blocs.append("<ul>" + "".join(puces) + "</ul>")
            puces.clear()

    for ligne in texte.splitlines():
        ligne = ligne.strip()
        if ligne.startswith("- "):
            puces.append(f"<li>{html.escape(ligne[2:])}</li>")
            continue
        fermer_liste()
        if ligne.startswith("## "):
            blocs.append(f"<h2>{html.escape(ligne[3:])}</h2>")
        elif ligne.startswith("# "):
            blocs.append(f"<h1>{html.escape(ligne[2:])}</h1>")
        elif ligne:
            blocs.append(f"<p>{html.escape(ligne)}</p>")
    fermer_liste()
    return "\n".join(blocs)
