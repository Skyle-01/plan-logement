"""Primitives du dessin SVG : constantes de dessin (couleurs, traits, page), un element par objet du plan (murs, portes, fenetres, cotes, surfaces)
et le calque (layer). Les elements lisent le modele (modele/plan.py) et ne calculent aucune surface de piece."""
import math
import re
from collections.abc import Iterable
from pathlib import Path
from typing import NamedTuple
from xml.sax.saxutils import escape

from shapely.geometry import Polygon
from shapely.geometry.base import BaseGeometry

from plan_logement.modele.plan import (
    Plan,
    Pt,
    bout_battant,
    polygone_joint,
    repere_segment,
)

# --- traits (px) et couleurs ; les epaisseurs des murs et des cloisons sont dans le JSON de chaque plan
TF = 1.0    # fenetres, portes, arcs (une seule epaisseur de trait fin)
NOIR = "#000000"  # murs, textes et cadres
GRIS = "#8c8c8c"  # texte et cadre des pastilles de numero
GRIS_FONCE = "#7a7a7a"  # traits et textes secondaires : grille, cotes de cloisons
TERRASSE_COL = "#2e8b57"  # vert : limites de la terrasse (pas de rouge, bleu, cyan, violet, orange ni magenta, deja pris)
GARAGE_COL = "#8b4513"  # brun : box du garage et trappe, ce qui est sous le logement et pas dedans (ni le gris des cotes, ni une couleur deja prise)
TRAIT_BETON = 0.6  # contour des murs en beton
LISERE = 0.3  # trait (px) du bord d'un mur du plan de demolition et de construction : jaune fonce autour du jaune, invisible autour du vert et du noir

REPERE = "#1f5fbf"  # couleur du repere du compteur (bleu, pour le distinguer des murs)
BOUCHE_COL = "#e6007e"  # magenta, une couleur qui detonne un peu (pas de bleu, rouge ni vert deja pris par les reperes et les murs)
TRAIT_MEUBLE = 0.4  # contour des equipements et du mobilier : fin, pour ne pas cacher le mur contre lequel ils sont colles (le contour deborde de la moitie de ce trait)
FAUX_MUR_COL = "#00bfff"  # cyan : faux murs (separations, fronts de placard, passages), traits sans epaisseur
VERRIERE_COL = "#5b7f9e"  # bleu acier : verrieres (couleur du verre, distincte du cyan des faux murs et du bleu des reperes d'eau)
EQUIP_COL = "#96237a"     # violet : equipements (lits, baignoire, machine) dessines a leur emprise
RADIATEUR_COL = "#d62828"  # rouge : radiateurs (emprise mesuree : encombrement reel et profondeur)
MOBILIER_COL = "#e07b00"  # orange : mobilier mobile (lit, table, canape), dessine a sa taille exacte
# plan de demolition et de construction : jaune = a demolir, vert = a creer, noir = conserve (pas de rouge pour ce qui est cree : il se lit comme une suppression)
DEMOLIR_COL = "#ffd500"    # jaune : remplissage d'un mur a demolir
DEMOLIR_TRAIT = "#a67c00"  # jaune fonce : lisere d'un mur a demolir et trait d'une porte a deposer (le jaune seul ne se lit pas sur le blanc)
CREER_COL = "#1e9e3a"      # vert : mur et porte a creer (le rouge se lit comme une suppression)
NON_RELEVE_COL = "#e02020"  # rouge : valeur d'un tableau du plan qu'aucune mesure au metre laser ne confirme (modele/releve.py)
ELEC_COL = "#a07800"  # jaune fonce : symboles electriques (prises, interrupteurs, tableau), une couleur pas encore prise par un autre calque
ELEC_EXISTANT_COL = "#5a3200"  # brun fonce : prise du plan qui existe deja dans la base
# les points lumineux partagent une icone : une lettre ecrite a cote dit leur type (genre -> lettre, nom dans la legende)
LUMINAIRES = {"fixe": ("F", "fixe"), "applique": ("A", "applique"), "spot": ("S", "spot")}
LETTRES_ELEC = {"prise": "P", "interrupteur": "I", "volet": "V"} | {genre: lettre for genre, (lettre, _) in LUMINAIRES.items()}  # genre -> lettre de l'etiquette (le tableau n'en a pas)
ELEC_ICONES = {"prise": "plug", "tableau": "zap", "interrupteur": "toggle-right", "volet": "toggle-right"} | dict.fromkeys(LUMINAIRES, "lightbulb")  # genre -> icone Lucide (rendu/icones)
ELEC_TAILLE = 6.0  # cote (px) de l'icone d'un symbole electrique : un signe lisible sur le plan, pas la taille d'une prise (pas mesuree)
Boite = tuple[float, float, float, float]  # rectangle (x0, y0, x1, y1), en px
ETIQUETTE_TAILLE = 2.4  # hauteur (px) du texte de l'etiquette d'un symbole electrique
ETIQUETTE_LARGEUR_CAR = 1.6  # largeur estimee (px) d'un caractere de l'etiquette (un peu plus que la realite : un petit blanc entre deux etiquettes)
COTES_ETIQUETTE = ("droite", "gauche", "dessus", "dessous")  # ou ecrire l'etiquette d'un symbole electrique, dans l'ordre d'essai
COURBURES_COMMANDE = (0.0, 5.0, -5.0, 9.0, -9.0, 16.0, -16.0)  # fleches (px) essayees pour le lien d'un interrupteur a une lampe : 0 est le trait droit
EAU_COULEURS = {"froide": REPERE, "chaude": RADIATEUR_COL}  # type d'une arrivee d'eau (cle arrivees_eau) -> couleur : bleu pour l'eau froide, rouge pour l'eau chaude
ARRIVEE_EAU_RAYON = 1.6  # rayon (px) du point d'une arrivee d'eau : un signe lisible sur le plan, pas le diametre d'un tuyau (pas mesure)
TUYAU_COULEURS = {**EAU_COULEURS, "evacuation": GRIS_FONCE}  # type d'un tuyau (cle tuyaux) -> couleur : l'alimentation reprend la couleur de l'arrivee, l'evacuation est grise
TRAIT_TUYAU = 1.0  # epaisseur (px) du trace d'un tuyau : un signe lisible, pas son diametre (environ 12,5 mm pour l'alimentation, soit 0,34 px)
TRAVERSEE_COTE = 3.0  # cote (px) du carre creux qui marque la traversee d'un mur par un tuyau
STYLE_TRAVERSEE = f"fill:none;stroke:{GRIS_FONCE};stroke-width:0.4"  # ce carre, sur le plan et dans la legende
STYLE_REPERE = f"fill:none;stroke:{REPERE};stroke-width:0.8;stroke-dasharray:2,1.5"  # repere en pointilles (compteur, tuyau)
STYLE_BOUCHE = f"fill:{BOUCHE_COL};stroke:{BOUCHE_COL};stroke-width:0.6"
STYLE_COMMANDE = f"fill:none;stroke:{ELEC_COL};stroke-width:0.35;stroke-dasharray:1.5,1"  # lien d'un interrupteur a une lampe : trait fin en tirets

# --- page : marge autour du plan (les cotes sont dessinees dans la marge)
MARGE = 20.0
LARGEUR_CADRE_MIN = 390.0  # largeur (px) que demandent les tableaux, la legende et le cartouche : un plan plus etroit est centre dans un cadre de cette largeur
TRANSLATE = f"translate({MARGE:g},{MARGE:g})"  # le repere du dessin, decale de la marge : le cadre du plan (Page) commence a (MARGE, MARGE) du coin de la page
ICONES = Path(__file__).resolve().parent / "icones"  # icones Lucide (licence ISC, voir icones/LICENSE), SVG de 24 x 24


class Page(NamedTuple):
    """Le cadre du plan, en px du repere du dessin, sans la marge ; la page l'entoure de MARGE, et la bande du bas (tableaux ou terrasse, puis legende) commence sous elle."""
    gauche: float
    haut: float
    largeur: float
    hauteur: float

    @property
    def largeur_totale(self) -> float:
        return self.largeur + 2 * MARGE

    @property
    def hauteur_totale(self) -> float:
        return self.hauteur + 2 * MARGE

    @property
    def bande_x0(self) -> float:
        """Bord gauche du cadre de la bande du bas (repere du dessin)."""
        return self.gauche - MARGE + 4.0

    @property
    def bande_x1(self) -> float:
        return self.bande_x0 + self.largeur_totale - 8.0

    @property
    def bande_y(self) -> float:
        """Haut de la bande du bas, sous la page du plan."""
        return self.hauteur_totale - MARGE + self.haut + 2.0


def page_du_plan(plan: Plan) -> Page:
    """La page d'un plan : le cadre de la cle cadre_dessin, sinon les faces exterieures des murs du contour, arrondies au px vers l'exterieur, et elargies
    de la meme valeur des deux cotes jusqu'a LARGEUR_CADRE_MIN."""
    if plan.cadre_dessin is not None:
        return Page(*plan.cadre_dessin)
    x0, y0, x1, y1 = (round(v, 5) for v in plan.contour_beton().bounds)
    gauche, haut = math.floor(x0), math.floor(y0)
    largeur, hauteur = math.ceil(x1) - gauche, math.ceil(y1) - haut
    if largeur < LARGEUR_CADRE_MIN:
        gauche, largeur = round(gauche - (LARGEUR_CADRE_MIN - largeur) / 2, 5), LARGEUR_CADRE_MIN
    return Page(gauche, haut, largeur, hauteur)

# --- cotes des murs exterieurs
COTE_DECAL, COTE_TEXTE = 7.0, 5.5  # decalage de la ligne de cote par rapport a la face du mur, taille du texte (px)
# cotes calculees (passage, couloir, meuble, profondeur d'un plan de travail) : discretes, le texte a la taille de l'etiquette d'un equipement
COTE_CALCULEE_TEXTE, COTE_CALCULEE_FLECHE, COTE_CALCULEE_TRAIT = 3.2, 1.8, 0.3  # taille du texte, longueur d'une fleche, epaisseur du trait (px)


def f(v: float) -> str:
    return (f"{v:.3f}").rstrip("0").rstrip(".")


def virgule(valeur: float, decimales: int = 2) -> str:
    """Nombre ecrit a la francaise (virgule decimale)."""
    return f"{valeur:.{decimales}f}".replace(".", ",")


def mur_el(i: int, x1: float, y1: float, x2: float, y2: float, w: float, carre: bool, col: str, prefix: str) -> str:
    cap = "square" if carre else "butt"
    return (f'<line id="{prefix}{i}" x1="{f(x1)}" y1="{f(y1)}" x2="{f(x2)}" y2="{f(y2)}" '
            f'style="stroke:{col};stroke-width:{f(w)};stroke-linecap:{cap}" />')


def joint_el(i: int, points: list[Pt], w: float, col: str) -> str:
    """Joint a onglet de deux cloisons qui se rejoignent en biais (voir joints_en_biais) : la ligne brisee epaissie, sans retour au coin."""
    contour = polygone_joint(points, w).exterior.coords
    pts = " ".join(f(x) + "," + f(y) for x, y in contour)
    return f'<polygon id="joint{i}" points="{pts}" style="fill:{col};stroke:none" />'


def trace_d(geom: BaseGeometry) -> str:
    """Attribut d d'un chemin SVG : tous les anneaux (bords et trous) des polygones d'une geometrie shapely, a remplir en evenodd."""
    return " ".join("M " + " ".join(f(x) + "," + f(y) for x, y in ring.coords[:-1]) + " Z"
                    for poly in getattr(geom, "geoms", [geom]) for ring in [poly.exterior, *poly.interiors])


def beton_el(plan: Plan, col: str) -> str:
    """Murs en beton hachures : un motif de traits a 45 degres dans un contour fin (un anneau du trace par face : le contour et les murs interieurs)."""
    d = trace_d(plan.beton())
    motif = (f'<pattern id="hachure-beton" patternUnits="userSpaceOnUse" width="2.4" height="2.4" patternTransform="rotate(45)">'
             f'<rect width="2.4" height="2.4" style="fill:#ffffff" /><line x1="0" y1="0" x2="0" y2="2.4" style="stroke:{col};stroke-width:0.5" /></pattern>')
    return motif + f'<path id="contour" d="{d}" style="fill:url(#hachure-beton);fill-rule:evenodd;stroke:{col};stroke-width:{TRAIT_BETON};stroke-linejoin:miter" />'


MOTIF_SUR_DALLE = "hachure-sur-dalle"


def sur_dalle_el(zone: Polygon) -> str:
    """Zone de la sur-dalle a deposer : traits jaunes a 45 degres sans fond ni bord, pour ne pas la confondre avec un mur a demolir (plein jaune a lisere)."""
    motif = (f'<pattern id="{MOTIF_SUR_DALLE}" patternUnits="userSpaceOnUse" width="3.2" height="3.2" patternTransform="rotate(45)">'
             f'<line x1="0" y1="0" x2="0" y2="3.2" style="stroke:{DEMOLIR_COL};stroke-width:1.1" /></pattern>')
    return motif + f'<path id="sur-dalle-zone" d="{trace_d(zone)}" style="fill:url(#{MOTIF_SUR_DALLE});fill-rule:evenodd;stroke:none" />'


def fenetre_el(i: int, a: Pt, b: Pt, h: float, col: str) -> str:
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dy)
    nx, ny = -dy / n * h, dx / n * h  # decalage perpendiculaire au mur
    pts = [(a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny), (b[0] - nx, b[1] - ny), (a[0] - nx, a[1] - ny)]
    points = " ".join(f(x) + "," + f(y) for x, y in pts)
    return (f'<g id="fenetre{i}" style="fill:#ffffff;stroke:{col};stroke-width:{f(TF)}">'
            f'<polygon points="{points}" />'
            f'<line x1="{f(a[0])}" y1="{f(a[1])}" x2="{f(b[0])}" y2="{f(b[1])}" /></g>')


def porte_el(i: int, charniere: Pt, autre: Pt, bout: Pt, col: str) -> str:
    """Porte fixe ouverte : le trait de la charniere au bout du battant ouvert, et l'arc de ce bout a l'autre montant."""
    (hx, hy), (cx, cy), (ox, oy) = charniere, autre, bout
    r = math.dist(charniere, autre)
    sweep = 0 if (cx - hx) * (oy - hy) - (cy - hy) * (ox - hx) > 0 else 1  # sens de l'arc, du vantail ouvert au vantail ferme (l'inverse de vantail_el)
    return (f'<g id="porte{i}" style="fill:none;stroke:{col};stroke-width:{f(TF)};stroke-linecap:butt">'
            f'<line x1="{f(hx)}" y1="{f(hy)}" x2="{f(ox)}" y2="{f(oy)}" />'
            f'<path d="M {f(ox)},{f(oy)} A {f(r)},{f(r)} 0 0 {sweep} {f(cx)},{f(cy)}" /></g>')


def trou_el(debut: Pt, fin: Pt, demi: float, style: str) -> str:
    """Le trou d'une ouverture dans un mur, de `demi` de chaque cote de son axe : un rectangle dans un mur horizontal ou vertical, un polygone dans un mur oblique."""
    (ax, ay), (bx, by) = debut, fin
    if ay == by:  # mur horizontal
        return f'<rect x="{f(min(ax, bx))}" y="{f(ay - demi)}" width="{f(abs(bx - ax))}" height="{f(2 * demi)}" style="{style}" />'
    if ax == bx:  # mur vertical
        return f'<rect x="{f(ax - demi)}" y="{f(min(ay, by))}" width="{f(2 * demi)}" height="{f(abs(by - ay))}" style="{style}" />'
    _, _, (nx, ny) = repere_segment(debut, fin)
    nx, ny = nx * demi, ny * demi
    points = " ".join(f(x) + "," + f(y) for x, y in ((ax + nx, ay + ny), (bx + nx, by + ny), (bx - nx, by - ny), (ax - nx, ay - ny)))
    return f'<polygon points="{points}" style="{style}" />'


def ouverture_el(debut: Pt, fin: Pt, demi: float, col: str) -> str:
    """Ouverture d'une porte pleine : un trou blanc qui efface le mur, avec les faces du mur tracees."""
    return trou_el(debut, fin, demi, f"fill:#ffffff;stroke:{col};stroke-width:{f(TF)}")


def battant_el(ident: str, charniere: Pt, autre: Pt, sens: str, demi: float, col: str) -> str:
    """Porte dans un mur droit ou oblique : un trou blanc qui efface le mur, le battant ouvert et son arc."""
    return trou_el(charniere, autre, demi, "fill:#ffffff;stroke:none") + vantail_el(ident, charniere, autre, bout_battant(charniere, autre, sens), col)


def vantail_el(ident: str, charniere: Pt, autre: Pt, bout: Pt, col: str) -> str:
    """Vantail ouvert (porte ou fenetre) : le trait de la charniere au bout du vantail ouvert, et l'arc de l'autre montant a ce bout."""
    (hx, hy), (cx, cy), (ox, oy) = charniere, autre, bout
    r = math.dist(charniere, autre)
    sweep = 1 if (cx - hx) * (oy - hy) - (cy - hy) * (ox - hx) > 0 else 0  # sens de l'arc, du vantail ferme au vantail ouvert
    return (f'<g id="{ident}" style="fill:none;stroke:{col};stroke-width:{f(TF)};stroke-linecap:butt">'
            f'<line x1="{f(hx)}" y1="{f(hy)}" x2="{f(ox)}" y2="{f(oy)}" />'
            f'<path d="M {f(cx)},{f(cy)} A {f(r)},{f(r)} 0 0 {sweep} {f(ox)},{f(oy)}" /></g>')


def coffre_el(numero: str, emprise: Polygon) -> str:
    """Coffre de volet roulant, au-dessus de l'ouverture `numero` : le contour de son emprise, un trait noir fin en tirets, sans remplissage (il est au-dessus du plan de coupe)."""
    points = " ".join(f(x) + "," + f(y) for x, y in emprise.exterior.coords[:-1])
    return f'<polygon id="coffre_{numero}" points="{points}" style="fill:none;stroke:{NOIR};stroke-width:{f(TF / 2)};stroke-dasharray:2,1.5" />'


def coulissante_el(ident: str, debut: Pt, fin: Pt, demi: float, col: str) -> str:
    """Porte coulissante a galandage dans un mur droit (ou incline) : l'ouverture efface le mur (rectangle blanc, montants traces), le vantail ferme est un trait,
    le vantail ouvert, dans le mur du cote de debut, un trait blanc en tirets sur le mur noir."""
    dx, dy = fin[0] - debut[0], fin[1] - debut[1]
    n = math.hypot(dx, dy)
    nx, ny = -dy / n * demi, dx / n * demi  # demi-epaisseur du mur, perpendiculaire a l'axe
    coins = [(debut[0] + nx, debut[1] + ny), (fin[0] + nx, fin[1] + ny), (fin[0] - nx, fin[1] - ny), (debut[0] - nx, debut[1] - ny)]
    points = " ".join(f(x) + "," + f(y) for x, y in coins)
    fond = (f'<polygon points="{points}" style="fill:#ffffff;stroke:none" />'
            f'<line x1="{f(coins[0][0])}" y1="{f(coins[0][1])}" x2="{f(coins[3][0])}" y2="{f(coins[3][1])}" style="stroke:{col};stroke-width:{f(TF)}" />'
            f'<line x1="{f(coins[1][0])}" y1="{f(coins[1][1])}" x2="{f(coins[2][0])}" y2="{f(coins[2][1])}" style="stroke:{col};stroke-width:{f(TF)}" />')
    return (fond + f'<g id="{ident}" style="fill:none;stroke-linecap:butt">'
            f'<line x1="{f(debut[0])}" y1="{f(debut[1])}" x2="{f(fin[0])}" y2="{f(fin[1])}" style="stroke:{col};stroke-width:{f(TF)}" />'
            f'<line x1="{f(debut[0] - dx)}" y1="{f(debut[1] - dy)}" x2="{f(debut[0])}" y2="{f(debut[1])}" style="stroke:#ffffff;stroke-width:{f(TF)};stroke-dasharray:2,1.5" /></g>')


def style_faux_mur(style: str) -> str:
    """Trait d'un faux mur : plein ou en tirets (style de la cle faux_murs)."""
    dash = ";stroke-dasharray:3,2" if style == "tirets" else ""
    return f"stroke:{FAUX_MUR_COL};stroke-width:{f(TF)}{dash}"


def faux_mur_el(ident: str, ax: float, ay: float, bx: float, by: float, style: str) -> str:
    return f'<line id="{ident}" x1="{f(ax)}" y1="{f(ay)}" x2="{f(bx)}" y2="{f(by)}" style="{style_faux_mur(style)}" />'


def style_equipement(col: str) -> str:
    """Emprise d'un equipement, d'un meuble ou d'un radiateur de la couleur col : remplissage pale, contour fin."""
    return f"fill:{col};fill-opacity:0.12;stroke:{col};stroke-width:{TRAIT_MEUBLE}"


def icone_el(nom: str, cx: float, cy: float, taille: float, col: str, remplissage: str = "none") -> str:
    """Icone Lucide (rendu/icones/<nom>.svg) centree en (cx, cy), de cote `taille` px, tracee de la couleur col ; remplissage : couleur des formes fermees (aucune par defaut)."""
    corps = re.search(r"<svg[^>]*>(.*)</svg>", (ICONES / f"{nom}.svg").read_text(encoding="utf-8"), re.DOTALL).group(1).strip()
    return (f'<g transform="translate({f(cx - taille / 2)},{f(cy - taille / 2)}) scale({f(taille / 24)})" '
            f'style="fill:{remplissage};stroke:{col};stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round">{corps}</g>')


def equipement_el(e: dict, col: str = EQUIP_COL, prefixe: str = "equipement") -> str:
    """Emprise d'un equipement (polygone, a sa taille nominale) avec son etiquette et, en plus petit, ses dimensions, de la couleur col.
    Avec une icone (cle "icone"), l'icone est posee au-dessus du texte ; une etiquette vide est omise (l'icone suffit a nommer l'equipement)."""
    cx, cy = e.get("position") or Polygon(e["polygone"]).centroid.coords[0]
    icone, ty = "", cy
    if e.get("icone"):
        xs, ys = zip(*e["polygone"])
        taille = min(12.0, (0.4 if e["etiquette"] else 0.5) * min(max(xs) - min(xs), max(ys) - min(ys)))
        haut = taille + (7.0 if e["etiquette"] else 3.6)  # l'icone, l'etiquette et la taille nominale, centrees sur l'emprise
        icone = icone_el(e["icone"], cx, cy - haut / 2 + taille / 2, taille, col)
        ty = cy - haut / 2 + taille + 3.4
    rot = f' transform="rotate({f(e["angle"])} {f(cx)} {f(cy)})"' if e.get("angle") else ""
    points = " ".join(f(x) + "," + f(y) for x, y in e["polygone"])
    return (f'<g id="{prefixe}_{e["id"]}"><polygon points="{points}" style="{style_equipement(col)}" /><g{rot}>{icone}</g>'
            f'<text{rot} style="font-size:3.2px;font-family:sans-serif;text-anchor:middle;fill:{col}">'
            + (f'<tspan x="{f(cx)}" y="{f(ty)}">{escape(e["etiquette"])}</tspan>' if e["etiquette"] else "")
            + f'<tspan x="{f(cx)}" y="{f(ty + (3.2 if e["etiquette"] else 0))}" style="font-size:2.4px">{escape(e["dimensions"])}</tspan></text></g>')


def repere_el(ident: str, zone: tuple[float, float, float, float], ligne1: str, ligne2: str) -> str:
    """Repere en pointilles d'une emprise fixe, avec son etiquette sur deux lignes au centre du rectangle."""
    x1, y1, x2, y2 = zone
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    return (f'<g id="{ident}" style="{STYLE_REPERE}">'
            f'<rect x="{f(x1)}" y="{f(y1)}" width="{f(x2 - x1)}" height="{f(y2 - y1)}" />'
            f'<text style="font-size:3.2px;font-family:sans-serif;text-anchor:middle;stroke:none;fill:{REPERE}">'
            f'<tspan x="{f(cx)}" y="{f(cy - 0.6)}">{escape(ligne1)}</tspan><tspan x="{f(cx)}" y="{f(cy + 3)}">{escape(ligne2)}</tspan></text></g>')


def evacuation_el(ident: str, x: float, y: float, diametre_m: float, rayon: float) -> str:
    """Repere d'une evacuation d'eau : un cercle simple au diametre du tuyau (rayon en px), son diametre en mm au-dessus."""
    return (f'<g id="evacuation_{ident}" style="fill:none;stroke:{REPERE};stroke-width:0.8">'
            f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(rayon)}" />'
            f'<text style="font-size:3.2px;font-family:sans-serif;text-anchor:middle;stroke:none;fill:{REPERE}">'
            f'<tspan x="{f(x)}" y="{f(y - rayon - 2.5)}">Ø{diametre_mm(diametre_m)}</tspan></text></g>')


def arrivee_eau_el(ident: str, genre: str, x: float, y: float, condamnee: bool = False, sol: bool = False) -> str:
    """Arrivee d'eau existante : un point plein, bleu pour l'eau froide, rouge pour l'eau chaude (genre de EAU_COULEURS).
    condamnee : aucun tuyau n'en part (a condamner), le point est un cercle creux a fond blanc.
    sol : le tuyau sort du sol, un « S » de la couleur du point est ecrit en haut a droite de lui (en diagonale : deux arrivees
    voisines, cote a cote ou l'une au-dessus de l'autre, ne sont qu'a quelques px, et la lettre de l'une ne touche pas l'autre)."""
    if genre not in EAU_COULEURS:
        raise SystemExit(f"arrivees_eau {ident} : type {genre!r} inconnu (attendu : {', '.join(EAU_COULEURS)})")
    couleur = EAU_COULEURS[genre]
    style = f"fill:#ffffff;stroke:{couleur};stroke-width:0.6" if condamnee else f"fill:{couleur};stroke:{couleur};stroke-width:0.4"
    point = f'<circle id="arrivee_eau_{ident}" cx="{f(x)}" cy="{f(y)}" r="{f(ARRIVEE_EAU_RAYON)}" style="{style}" />'
    if not sol:
        return point
    lettre = (f'<text id="sortie_sol_{ident}" x="{f(x + ARRIVEE_EAU_RAYON + 0.4)}" y="{f(y - ARRIVEE_EAU_RAYON - 0.4)}" style="font-size:{ETIQUETTE_TAILLE}px;'
              f'font-family:sans-serif;fill:{couleur};stroke:#ffffff;stroke-width:0.6;paint-order:stroke">S</text>')
    return point + lettre


def diametre_mm(diametre_m: float) -> str:
    """Diametre ecrit en millimetres a la francaise, sans decimale quand il est entier : 12,5 ou 60."""
    mm = round(diametre_m * 1000, 1)
    return str(round(mm)) if mm == round(mm) else virgule(mm, 1)


def tuyau_el(ident: str, genre: str, points: list[Pt]) -> str:
    """Trace d'un tuyau : une ligne brisee qui passe par points (px), de la couleur de son type (genre de TUYAU_COULEURS). Son diametre n'est pas ecrit sur le trace
    (les etiquettes se chevauchaient pres d'arrivees voisines) : celui des alimentations est dans la legende de la vue plomberie, celui d'une evacuation sur son repere."""
    if genre not in TUYAU_COULEURS:
        raise SystemExit(f"tuyaux {ident} : type {genre!r} inconnu (attendu : {', '.join(TUYAU_COULEURS)})")
    trace = " ".join(f"{f(x)},{f(y)}" for x, y in points)
    return f'<polyline id="tuyau_{ident}" points="{trace}" style="fill:none;stroke:{TUYAU_COULEURS[genre]};stroke-width:{TRAIT_TUYAU};stroke-linejoin:round" />'


def traversee_el(tuyau: str, mur: str, x: float, y: float) -> str:
    """Marque d'une traversee de mur par un tuyau (calculee, voir traversees de modele/plan.py) : un carre creux gris centre en (x, y)."""
    demi = TRAVERSEE_COTE / 2
    return (f'<rect id="traversee_{tuyau}_{mur}" x="{f(x - demi)}" y="{f(y - demi)}" width="{f(TRAVERSEE_COTE)}" height="{f(TRAVERSEE_COTE)}" '
            f'style="{STYLE_TRAVERSEE}" />')


def bouche_el(ident: str, x: float, y: float, rayon: float) -> str:
    return f'<circle id="bouche_{ident}" cx="{f(x)}" cy="{f(y)}" r="{f(rayon)}" style="{STYLE_BOUCHE}" />'


def symbole_electrique_el(genre: str, x: float, y: float, col: str = ELEC_COL) -> str:
    """Symbole electrique (genre de ELEC_ICONES : prise, tableau, interrupteur ou point lumineux) centre en (x, y), de la couleur `col` : l'icone Lucide remplie, sans fond (le mur ou le meuble
    se voit au travers). L'interrupteur et le bouton de volet sont en trait seul : remplis, leur cercle dans un rectangle arrondi ne serait qu'une tache."""
    return icone_el(ELEC_ICONES[genre], x, y, ELEC_TAILLE, col, remplissage="none" if genre in ("interrupteur", "volet") else col)


def marque_elec(genre: str, nombre: int = 1, rang: int = 0) -> str:
    """Texte de l'etiquette d'un symbole electrique : la lettre du genre (LETTRES_ELEC) et `rang` (numero du symbole parmi ceux de son genre, 0 : ni lettre ni numero),
    puis, au-dela de 1, "x" et `nombre` (symboles au meme endroit)."""
    nom = f"{LETTRES_ELEC[genre]}{rang}" if rang and genre in LETTRES_ELEC else ""
    return (nom + (f" x{nombre}" if nombre > 1 else "")).strip()


def position_etiquette(marque: str, x: float, y: float, cote: str) -> tuple[float, float, str, Boite]:
    """Ou ecrire l'etiquette `marque` d'un symbole centre en (x, y), de ce `cote` de l'icone (COTES_ETIQUETTE) : (x, y de la ligne de base, ancre du texte,
    boite occupee, largeur estimee a ETIQUETTE_LARGEUR_CAR par caractere)."""
    largeur = ETIQUETTE_LARGEUR_CAR * len(marque)
    # sur les cotes droit et gauche, le corps de la fiche fait la moitie de l'icone : le texte commence contre lui et son liseré blanc mord un peu sur l'icone
    dx = ELEC_TAILLE * 0.35
    if cote == "droite":
        tx, ty, ancre, x0 = x + dx, y + 1.1, "start", x + dx
    elif cote == "gauche":
        tx, ty, ancre, x0 = x - dx, y + 1.1, "end", x - dx - largeur
    elif cote == "dessus":
        tx, ty, ancre, x0 = x, y - 4.2, "middle", x - largeur / 2
    else:
        tx, ty, ancre, x0 = x, y + 7.0, "middle", x - largeur / 2
    return tx, ty, ancre, (x0, ty - ETIQUETTE_TAILLE, x0 + largeur, ty)


def electricite_el(genre: str, ident: str, x: float, y: float, nombre: int = 1, rang: int = 0, cote: str = COTES_ETIQUETTE[0], col: str = ELEC_COL) -> str:
    """Symbole electrique avec son id et, a son `cote` (COTES_ETIQUETTE), son etiquette (voir marque_elec), avec un liseré blanc qui la lit sur un mur hachure.
    `col` colore l'icone et l'etiquette."""
    texte = ""
    marque = marque_elec(genre, nombre, rang)
    if marque:
        tx, ty, ancre, _ = position_etiquette(marque, x, y, cote)
        texte = (f'<text x="{f(tx)}" y="{f(ty)}" style="font-size:{ETIQUETTE_TAILLE}px;font-family:sans-serif;text-anchor:{ancre};fill:{col};'
                 f'stroke:#ffffff;stroke-width:0.6;paint-order:stroke">{marque}</text>')
    return f'<g id="electricite_{ident}">{symbole_electrique_el(genre, x, y, col)}{texte}</g>'


def commande_el(a: Pt, b: Pt, obstacles: Iterable[Pt] = ()) -> str:
    """Lien d'un interrupteur (en a) a la lampe qu'il commande (en b) : un trait en tirets, sous les symboles. Droit, sauf s'il passe sur un autre symbole
    (`obstacles` : leurs centres) : un arc de la fleche (px) de COURBURES_COMMANDE qui en touche le moins, le plus droit d'abord."""
    obstacles = list(obstacles)
    dx, dy = b[0] - a[0], b[1] - a[1]
    longueur = math.hypot(dx, dy) or 1.0
    normale = (-dy / longueur, dx / longueur)

    def controle(fleche: float) -> Pt:  # point de controle de la courbe de Bezier : a mi-chemin, decale de 2 x fleche, pour que la courbe s'ecarte de fleche
        return ((a[0] + b[0]) / 2 + 2 * fleche * normale[0], (a[1] + b[1]) / 2 + 2 * fleche * normale[1])

    def touches(fleche: float) -> int:
        c = controle(fleche)
        trace = [((1 - t) ** 2 * a[0] + 2 * t * (1 - t) * c[0] + t * t * b[0], (1 - t) ** 2 * a[1] + 2 * t * (1 - t) * c[1] + t * t * b[1])
                 for t in (k / 20 for k in range(21))]
        return sum(1 for o in obstacles if any(math.dist(o, p) < ELEC_TAILLE / 2 for p in trace))

    fleche = min(COURBURES_COMMANDE, key=touches)
    if fleche == 0:
        return f'<line x1="{f(a[0])}" y1="{f(a[1])}" x2="{f(b[0])}" y2="{f(b[1])}" style="{STYLE_COMMANDE}" />'
    cx, cy = controle(fleche)
    return f'<path d="M {f(a[0])},{f(a[1])} Q {f(cx)},{f(cy)} {f(b[0])},{f(b[1])}" style="{STYLE_COMMANDE}" />'


def surface_el(nom: str, etiquette: tuple[float, float, float], m2: float, reduite: bool = False) -> str:
    """Etiquette d'une piece : nom et surface sur deux lignes ; reduite (plan avec tableaux) : sur une seule ligne, en plus petit."""
    x, y, angle = etiquette
    txt = virgule(m2) + " m²"
    rot = f' transform="rotate({f(angle)} {f(x)} {f(y)})"' if angle else ""
    if reduite:
        return (f'<text x="{f(x)}" y="{f(y)}"{rot} style="font-size:4.4px;font-family:sans-serif;text-anchor:middle;fill:{NOIR}">'
                f'{escape(nom)} <tspan style="font-weight:bold">{txt}</tspan></text>')
    return (f'<text x="{f(x)}" y="{f(y - 2)}"{rot} style="font-size:6.5px;font-family:sans-serif;text-anchor:middle;text-align:center;fill:{NOIR}">'
            f'<tspan x="{f(x)}" y="{f(y - 2)}">{escape(nom)}</tspan><tspan x="{f(x)}" y="{f(y + 6.5)}" style="font-weight:bold">{txt}</tspan></text>')


def cote_el(i: int | str, a: Pt, b: Pt, normale: Pt, longueur_m: float, col: str, decal: float = COTE_DECAL, texte: float = COTE_TEXTE, fleche: float = 2.4, texte_decalage: float = 0.0, trait: float = 0.5, nom: str = "") -> str:
    """Ligne de cote entre a et b (les deux points mesures), decalee de decal le long de la normale, avec une fleche pleine a chaque bout
    (taille fleche : longueur en px) et la longueur au milieu, precedee de nom s'il est donne (texte : taille en px, texte_decalage : decalage le long de la cote en px). Si decal > 0, un trait de rappel fin relie chaque point mesure a la ligne de cote."""
    nx, ny = normale
    a2, b2 = (a[0] + nx * decal, a[1] + ny * decal), (b[0] + nx * decal, b[1] + ny * decal)
    ux, uy = b2[0] - a2[0], b2[1] - a2[1]
    norme = math.hypot(ux, uy)
    ux, uy = ux / norme, uy / norme
    pointes = ""
    for tip, sens in ((a2, 1.0), (b2, -1.0)):  # la pointe touche le trait de rappel, la base de la fleche est du cote interieur de la cote
        bx, by = tip[0] + sens * ux * fleche, tip[1] + sens * uy * fleche
        demi = fleche * 0.3
        pointes += f'<polygon points="{f(tip[0])},{f(tip[1])} {f(bx - uy * demi)},{f(by + ux * demi)} {f(bx + uy * demi)},{f(by - ux * demi)}" style="fill:{col};stroke:none" />'
    rappels = ""
    if decal > 0:
        rappels = "".join(f'<line x1="{f(p[0])}" y1="{f(p[1])}" x2="{f(p[0] + nx * (decal + 1.5))}" y2="{f(p[1] + ny * (decal + 1.5))}" />' for p in (a, b))
        rappels = f'<g style="stroke:{col};stroke-width:0.25">{rappels}</g>'
    angle = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
    # texte lisible : de gauche a droite ou de bas en haut (la marge : un arrondi donne -90,0000001 ou 89,9999999 a une cote verticale, qui serait ecrite a l'envers)
    if angle > 90 - 1e-6:
        angle -= 180
    elif angle < -90 - 1e-6:
        angle += 180
    mx, my = (a2[0] + b2[0]) / 2 + nx * (texte * 0.8) + ux * texte_decalage, (a2[1] + b2[1]) / 2 + ny * (texte * 0.8) + uy * texte_decalage
    txt = escape(f"{nom} " if nom else "") + virgule(longueur_m) + " m"
    return (f'<g id="cote{i}"><line x1="{f(a2[0])}" y1="{f(a2[1])}" x2="{f(b2[0])}" y2="{f(b2[1])}" style="stroke:{col};stroke-width:{f(trait)}" />{pointes}{rappels}'
            f'<text transform="translate({f(mx)},{f(my)}) rotate({f(angle)})" y="{f(texte * 0.35)}" '
            f'style="font-size:{texte}px;font-family:sans-serif;text-anchor:middle;fill:{col}">{txt}</text></g>')


def numero_mur_el(numero: str, x: float, y: float) -> str:
    """Numero d'un mur : petite pastille, texte gris clair ; le groupe est semi-transparent pour laisser voir une porte ou une cote dessous."""
    larg = 2.0 * len(numero) + 1.6
    return (f'<g id="numero_{numero}" style="opacity:0.75"><rect x="{f(x - larg / 2)}" y="{f(y - 2.1)}" width="{f(larg)}" height="4.2" rx="0.8" style="fill:#ffffff;stroke:{GRIS};stroke-width:0.2" />'
            f'<text x="{f(x)}" y="{f(y + 1.0)}" style="font-size:2.8px;font-family:sans-serif;text-anchor:middle;fill:#777777">{numero}</text></g>')


def libelle_mur_el(texte: str, x: float, y: float, angle: float = 0.0) -> str:
    """Libelle d'un mur (ex. "porte coulissante"), centre sur x, texte gris moyen, tourne de `angle` degres autour de (x, y)."""
    rot = f' transform="rotate({f(angle)} {f(x)} {f(y)})"' if angle else ""
    return f'<text x="{f(x)}" y="{f(y)}"{rot} style="font-size:3px;font-family:sans-serif;text-anchor:middle;fill:#555555">{escape(texte)}</text>'


def indenter(elements: Iterable[str]) -> str:
    """Les elements d'un calque, un par ligne, indentes comme layer() les attend."""
    return "\n".join("    " + e for e in elements)


def layer(lid: str, label: str, body: str, masque: bool = False) -> str:
    """Calque Inkscape ; masque : cache par defaut (display:none), une vue peut l'afficher. L'en-tete est lu par CALQUE (rendu/plan_svg.py)."""
    cache = ' style="display:none"' if masque else ""
    return (f'  <g\n     inkscape:groupmode="layer"\n     inkscape:label="{label}"\n     id="{lid}"{cache}\n     transform="{TRANSLATE}">\n{body}\n  </g>\n')


