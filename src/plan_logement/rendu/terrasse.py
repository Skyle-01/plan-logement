"""Calque "terrasse" de la vue terrasse du plan futur (cle de actuel.json, reprise par le futur) : les limites de la terrasse (hors du contour du logement) et leurs cotes.

La cle "terrasse" du JSON est {"limites": [[x, y], ...], "cotes": [[x1, y1, x2, y2], ...]} : une ligne brisee en tirets (les coordonnees sont
en metres rattaches aux axes, voir donnees/axes.py) et des cotes entre deux points. Le calque est dessine seulement : il n'entre dans aucune zone ni
dans le total des surfaces (sa propre surface est affichee a part). Comme le mobilier, il se deplace a la main dans Inkscape : avant de regenerer, relire ses coordonnees dans le SVG et les reporter dans le JSON.
La cle "amenagements_terrasse" (plan futur) est une liste de {"nom", "limites", "etiquette"?} : des polygones fermes (l'extension de la terrasse, par exemple) dessines dans le meme calque, avec leur nom et leur surface calculee par shapely, hors du total,
au point "etiquette" s'il est donne (une zone qui en contient d'autres), sinon au centre du polygone. La surface de la terrasse ne change pas.
Le calque n'est dessine que par une vue qui le liste (la vue "terrasse" du plan futur). La page garde alors la meme hauteur que sur les autres plans (BANDE_SOUS_PLAN de generation.py) : la terrasse
prend sous le plan la place des tableaux (HAUT_TABLEAUX de rendu/tableaux.py), et la page s'elargit vers la gauche de bande_gauche() quand la terrasse depasse a gauche du plan.
"""
import math

from shapely.geometry import Polygon

from plan_logement.modele.plan import Plan, surface_amenagement, surface_terrasse
from plan_logement.rendu.svg import (
    TERRASSE_COL,
    Page,
    cote_el,
    f,
    indenter,
    layer,
    surface_el,
    virgule,
)

TRAIT_TERRASSE = 1.0
STYLE_TERRASSE = f"stroke:{TERRASSE_COL};stroke-width:{f(TRAIT_TERRASSE)};stroke-dasharray:4,2"  # limites en tirets
COTE_DECAL_TERRASSE, COTE_TEXTE_TERRASSE = 5.0, 4.0
ECART_MESURE_M = 0.01  # au-dela, la longueur dessinee d'un cote ne suit pas sa mesure : elle est a reverifier (en rouge dans la legende)


def bande_gauche(terrasse: dict, page: Page) -> float:
    """Largeur ajoutee a la page, a gauche du plan, pour que la terrasse y tienne avec la marge habituelle (0 si elle tient deja).
    Un point du dessin d'abscisse x est a x + MARGE - page.gauche du bord gauche de la page : il lui faut page.gauche - x de plus pour etre a MARGE du bord."""
    return max(0.0, round(page.gauche - min(x for x, _ in terrasse["limites"]), 4))


def longueurs_terrasse(plan: Plan, terrasse: dict) -> list[tuple[str, bool]]:
    """Pour la legende : le texte de chaque cote nommee ("Bas 6,20 m") et s'il est a reverifier, c'est-a-dire si sa longueur dessinee s'ecarte de plus de
    ECART_MESURE_M de sa mesure (6e element de la cote) ; le texte donne alors aussi la mesure. Une cote sans nom n'est pas listee."""
    longueurs = []
    for x1, y1, x2, y2, *reste in terrasse["cotes"]:
        if not reste:
            continue
        nom, mesure = reste[0], reste[1] if len(reste) > 1 else None
        dessin = math.hypot(x2 - x1, y2 - y1) / plan.S
        a_reverifier = mesure is not None and abs(dessin - mesure) > ECART_MESURE_M
        longueurs.append((f"{nom} {virgule(dessin)} m" + (f" (mesuré {virgule(mesure)} m)" if a_reverifier else ""), a_reverifier))
    return longueurs


def terrasse_layer(plan: Plan, terrasse: dict, amenagements: list[dict]) -> str:
    """Calque "terrasse" : la ligne brisee des limites, son nom et sa surface au centre, comme une piece, et les cotes (sous une cote horizontale, a l'est d'une cote verticale),
    puis chaque amenagement (polygone ferme, nom et surface au point "etiquette" s'il est donne, sinon au centre ; l'etiquette est tournee de 90 degres quand le polygone est plus haut que large).
    terrasse : la cle "terrasse" du JSON charge ({"limites", "cotes"} en px).
    amenagements : la cle "amenagements_terrasse" du JSON charge ([{"nom", "limites", "etiquette"?}] en px, [] sans cle)."""
    limites = terrasse["limites"]
    points = " ".join(f"{f(x)},{f(y)}" for x, y in limites)
    surface = surface_terrasse(plan, terrasse)
    centre = surface.centroid
    corps = [f'<polyline id="terrasse_limites" points="{points}" style="fill:none;{STYLE_TERRASSE}" />',
             surface_el("Terrasse", (centre.x, centre.y, 0.0), surface.area / plan.S ** 2, plan.tableaux)]
    for i, (x1, y1, x2, y2, *nom) in enumerate((c[:5] for c in terrasse["cotes"]), start=1):
        longueur = math.hypot(x2 - x1, y2 - y1)
        nx, ny = -(y2 - y1) / longueur, (x2 - x1) / longueur  # perpendiculaire au cote
        if ny < 0 or (ny == 0 and nx < 0):  # vers le bas du plan (px), ou vers l'est pour un cote vertical
            nx, ny = -nx, -ny
        corps.append(cote_el(f"_terrasse{i}", (x1, y1), (x2, y2), (nx, ny), longueur / plan.S, TERRASSE_COL,
                             decal=COTE_DECAL_TERRASSE, texte=COTE_TEXTE_TERRASSE, fleche=2.0, nom=nom[0] if nom else ""))
    for i, zone in enumerate(amenagements, start=1):
        polygone = Polygon(zone["limites"])
        points = " ".join(f"{f(x)},{f(y)}" for x, y in zone["limites"])
        x_min, y_min, x_max, y_max = polygone.bounds
        angle = -90.0 if y_max - y_min > x_max - x_min else 0.0
        x, y = zone.get("etiquette", (polygone.centroid.x, polygone.centroid.y))
        corps += [f'<polygon id="terrasse_amenagement{i}" points="{points}" style="fill:none;{STYLE_TERRASSE}" />',
                  surface_el(zone["nom"], (x, y, angle), surface_amenagement(plan, zone), plan.tableaux)]
    return layer("terrasse", "terrasse", indenter(e for e in corps))
