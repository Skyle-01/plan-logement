"""Decodage des segments de mur des JSON : le seul endroit qui connait la position des champs d'une liste.

Un segment est une liste [x1, y1, x2, y2, ...] dont les champs suivants dependent de la cle du JSON (format : docs/donnees.md).
"""
from typing import NamedTuple


class Segment(NamedTuple):
    x1: float | str
    y1: float | str
    x2: float | str
    y2: float | str
    numero: str | None = None  # numero du mur (C1, V1, P1...) ; sans numero, pas de pastille
    dx: float = 0.0  # decalage de la pastille du numero (cloisons et murs en beton), en px du dessin
    dy: float = 0.0
    epaisseur_m: float | None = None  # epaisseur propre d'une cloison, en metres (cloison a galandage) ; sinon celle du plan
    style: str | None = None  # faux murs : "plein" ou "tirets"
    libelle: str | None = None  # faux murs : texte pose le long du mur (ex. "porte coulissante")


# nombre d'elements autorises par cle : 4 coordonnees, puis les champs facultatifs
ARITES = {
    "cloisons": (4, 5, 7, 8),  # numero, puis dx et dy ensemble, puis epaisseur_m
    "colonne": (4,),
    "verrieres": (5,),  # numero obligatoire
    "faux_murs": (5, 6, 7),  # style obligatoire, puis numero, puis libelle
    "limites_ouvertes": (4,),
    "murs_beton": (4, 5, 7),  # comme une cloison, sans epaisseur propre : tous les murs en beton ont celle de la cle epaisseur_murs_m
}
STYLES = ("plein", "tirets")


def lire_segment(cle: str, valeurs: list, indice: int | None = None) -> Segment:
    """Segment decode de la liste `valeurs` de la cle `cle` ; une arite ou un style invalide arrete le programme en nommant la cle et la position."""
    ou = f"{cle}[{indice}]" if indice is not None else cle
    if len(valeurs) not in ARITES[cle]:
        raise SystemExit(f"segment {ou} : {len(valeurs)} elements, attendu {' ou '.join(map(str, ARITES[cle]))}")
    coordonnees = tuple(valeurs[:4])
    if cle in ("cloisons", "murs_beton"):
        champs = dict(zip(("numero", "dx", "dy", "epaisseur_m"), valeurs[4:]))
        if "numero" in champs and not isinstance(champs["numero"], str):  # un nombre ici est une faute de saisie (numero oublie, champs decales)
            raise SystemExit(f"segment {ou} : le numero {champs['numero']!r} n'est pas un texte (numero, puis dx et dy, puis epaisseur_m)")
        return Segment(*coordonnees, **champs)
    if cle == "verrieres":
        return Segment(*coordonnees, numero=valeurs[4])
    if cle == "faux_murs":
        if valeurs[4] not in STYLES:
            raise SystemExit(f"segment {ou} : style {valeurs[4]!r} inconnu, attendu {' ou '.join(STYLES)}")
        return Segment(*coordonnees, style=valeurs[4], numero=valeurs[5] if len(valeurs) > 5 else None,
                       libelle=valeurs[6] if len(valeurs) > 6 else None)
    return Segment(*coordonnees)
