"""Calque "garage" du plan futur : le box du garage (sous-sol) projete en trait plein brun sous le logement, sa porte, et une trappe entre les deux, en tirets.

La cle "garage" du JSON est {"nom", "note", "limites": [[x, y], ...], "porte"?, "trappe"?} : un polygone ferme, en metres rattaches aux axes (donnees/axes.py). La porte,
facultative, est {"nom", "debut", "fin"} : un segment du contour du box. La trappe,
facultative, est {"nom", "limites"} : un polygone ferme elle aussi, une proposition de dessin et pas un avis sur la structure. Le calque est dessine
seulement : il n'entre dans aucune zone ni dans aucune surface, et il est masque par defaut (les vues "garage" et "terrasse" l'affichent). Le box est sous le contour du logement :
la page ne grandit pas. Le nom, les dimensions du rectangle, la surface calculee et la note sont ecrits sous le mur du bas, hors du dessin du logement.
"""
from xml.sax.saxutils import escape

from shapely.geometry import Polygon

from plan_logement.modele.plan import Plan, repere_segment, surface_box
from plan_logement.rendu.svg import GARAGE_COL, f, indenter, layer, virgule

STYLE_TEXTE = f"font-family:sans-serif;text-anchor:middle;fill:{GARAGE_COL}"
TRAIT_GARAGE = 0.8
TRAIT_TRAPPE = 0.6
TRAIT_PORTE = 0.3
DEMI_PORTE = 0.8  # demi-epaisseur (px) du rectangle blanc de la porte, a cheval sur le contour : il couvre le trait plein, plus fin que lui
TEXTE_PORTE = 3.0  # du contour au milieu du texte de la porte (px), vers l'exterieur du box : la porte est sur la face exterieure d'un mur du contour, dedans le texte tomberait sur les hachures du mur
SOUS_FACADE = (6.5, 15.5)  # decalage (px) sous l'axe de la facade sud : la ligne du nom et des dimensions (entre le mur et la cote de la facade), puis celle de la note (sous cette cote)
TEXTE_TRAPPE = (-0.8, 2.4)  # decalage (px) depuis le centre de la trappe : la ligne du nom, puis celle des dimensions


def points(limites: list) -> str:
    """L'attribut points d'un polygone SVG."""
    return " ".join(f"{f(x)},{f(y)}" for x, y in limites)


def garage_layer(plan: Plan) -> str:
    """Calque "garage", masque (display:none) : le polygone du box en trait plein, puis sous la facade sud le nom avec les dimensions de son rectangle englobant
    (en m) et sa surface calculee par shapely, et la note ; la porte de la cle "porte" et la trappe de la cle "trappe", s'il y en a (voir porte_els et trappe_els)."""
    g = plan.garage
    xs, ys = zip(*g["limites"])
    largeur, profondeur = ((max(v) - min(v)) / plan.S for v in (xs, ys))
    dims = f"{virgule(largeur)} x {virgule(profondeur)} m, {virgule(surface_box(plan))} m²"
    x = (min(xs) + max(xs)) / 2
    corps = [f'<polygon id="garage_limites" points="{points(g["limites"])}" style="fill:none;stroke:{GARAGE_COL};stroke-width:{f(TRAIT_GARAGE)}" />',
             f'<text x="{f(x)}" y="{f(plan.y_sud + SOUS_FACADE[0])}" style="font-size:3.2px;{STYLE_TEXTE}">{escape(g["nom"])} : {dims}</text>',
             f'<text x="{f(x)}" y="{f(plan.y_sud + SOUS_FACADE[1])}" style="font-size:2.6px;{STYLE_TEXTE}">{escape(g["note"])}</text>']
    if "porte" in g:
        corps += porte_els(plan, g["porte"])
    if "trappe" in g:
        corps += trappe_els(plan, g["trappe"])
    return layer("garage", "garage", indenter(e for e in corps), masque=True)


def porte_els(plan: Plan, porte: dict) -> list[str]:
    """La porte {"nom", "debut", "fin"}, un segment du contour du box : un rectangle blanc au trait fin a cheval sur le contour, qui remplace le trait plein, et du
    cote oppose au centre du box son nom et sa largeur (en m)."""
    (x1, y1), (x2, y2) = porte["debut"], porte["fin"]
    largeur, _, (nx, ny) = repere_segment(porte["debut"], porte["fin"])  # la normale unitaire, tournee ci-dessous vers l'exterieur du box
    mx, my = (x1 + x2) / 2, (y1 + y2) / 2
    centre = Polygon(plan.garage["limites"]).centroid
    if (mx - centre.x) * nx + (my - centre.y) * ny < 0:
        nx, ny = -nx, -ny
    dx, dy = nx * DEMI_PORTE, ny * DEMI_PORTE
    coins = [(x1 + dx, y1 + dy), (x2 + dx, y2 + dy), (x2 - dx, y2 - dy), (x1 - dx, y1 - dy)]
    return [f'<polygon id="garage_porte" points="{points(coins)}" style="fill:#ffffff;stroke:{GARAGE_COL};stroke-width:{f(TRAIT_PORTE)}" />',
            f'<text x="{f(mx + nx * TEXTE_PORTE)}" y="{f(my + ny * TEXTE_PORTE + 0.9)}" style="font-size:2.6px;{STYLE_TEXTE}">{escape(porte["nom"])} {virgule(largeur / plan.S)} m</text>']


def trappe_els(plan: Plan, trappe: dict) -> list[str]:
    """La trappe {"nom", "limites"} : le polygone en tirets, de la couleur du box, et en son centre le nom puis les dimensions de son rectangle englobant (en cm)."""
    xs, ys = zip(*trappe["limites"])
    largeur, profondeur = (round((max(v) - min(v)) / plan.S * 100) for v in (xs, ys))
    x, y = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    style = f"font-size:2.4px;{STYLE_TEXTE}"
    return [f'<polygon id="garage_trappe" points="{points(trappe["limites"])}" style="fill:none;stroke:{GARAGE_COL};stroke-width:{f(TRAIT_TRAPPE)};stroke-dasharray:2,1.2" />',
            f'<text x="{f(x)}" y="{f(y + TEXTE_TRAPPE[0])}" style="{style}">{escape(trappe["nom"])}</text>',
            f'<text x="{f(x)}" y="{f(y + TEXTE_TRAPPE[1])}" style="{style}">{largeur} x {profondeur} cm</text>']
