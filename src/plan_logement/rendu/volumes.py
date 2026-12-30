"""Volumes de base de la maquette 3D : faces, objets, extrusion, repere d'un rectangle, conversion en metres.

Repere : en metres, x vers l'est, n vers le nord, z vers le haut (main droite), x et n comme les axes du JSON (donnees/axes.py).
Les faces sont dans le sens anti-horaire vu de l'exterieur (normales sortantes).
"""
import math
from collections.abc import Callable
from typing import NamedTuple

from shapely import constrained_delaunay_triangles, set_precision
from shapely.affinity import affine_transform
from shapely.geometry import LineString, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.geometry.polygon import orient

from plan_logement.donnees.axes import ECHELLE_PX_PAR_M, X0_PX, Y0_PX, m_x, m_y

Point3D = tuple[float, float, float]  # (x, n, z) en metres
Face = list[Point3D]  # 3 ou 4 sommets, anti-horaires vus de l'exterieur

COTES_CYLINDRE = 16  # nombre de cotes du prisme qui represente un cylindre horizontal (cylindre_horizontal)
AIRE_MIN_M2 = 1e-6  # une partie plus petite est un residu de calcul, pas une surface
GRILLE_PX = 1e-3  # grille (px) sur laquelle on cale une geometrie avant de la mettre en metres : un sommet a 1e-13 px d'un bord rend sinon le polygone invalide (triangulation impossible)
TOLERANCE_PARALLELOGRAMME_PX = 0.01  # ecart tolere entre les sommes des points opposes d'un parallelogramme : l'arrondi des coordonnees au dixieme de mm
TOLERANCE_RECTANGLE = 2e-3  # ecart relatif d'aire tolere entre un polygone et son rectangle : les coordonnees d'un rectangle oblique sont arrondies au dixieme de mm (1e-4 pour un radiateur de 14 cm), et un objet tourne a la main dans Inkscape a des angles un peu faux (1,1e-3 pour 0,18 degre sur un meuble de 1,4 m)


class Texture(NamedTuple):
    """Une image plaquee sur un mur et repetee : u court le long du mur depuis `origine` dans le sens `direction` (de gauche a droite vu de la piece),
    v monte depuis le sol ; une image couvre largeur_m x hauteur_m."""
    image: str  # nom du fichier dans donnees/textures
    origine: tuple[float, float]  # (x, n) en metres
    direction: tuple[float, float]  # vecteur unitaire (x, n)
    largeur_m: float
    hauteur_m: float


class Objet(NamedTuple):
    """Un objet de la maquette : son nom, son materiau et ses faces ; un objet avec une texture porte aussi les coordonnees de l'image (vt)."""
    nom: str
    materiau: str
    faces: list[Face]
    texture: Texture | None = None


def polygones(geometrie_px: BaseGeometry) -> list[Polygon]:
    """Les polygones de la geometrie (calee sur la grille GRILLE_PX), en metres (x vers l'est, n vers le nord), exterieur anti-horaire et trous horaires ; sans les parties de moins de AIRE_MIN_M2."""
    s = ECHELLE_PX_PAR_M
    geometrie_m = affine_transform(set_precision(geometrie_px, GRILLE_PX), [1 / s, 0, 0, -1 / s, -X0_PX / s, Y0_PX / s])
    return [orient(p, 1.0) for p in getattr(geometrie_m, "geoms", [geometrie_m]) if p.geom_type == "Polygon" and p.area > AIRE_MIN_M2]


def laterales(polygone: Polygon, z0: float, z1: float) -> list[Face]:
    """Un quad par segment de chaque anneau, de z0 a z1 ; la matiere est a gauche de chaque anneau oriente, donc la normale (a droite) sort."""
    faces = []
    for anneau in [polygone.exterior, *polygone.interiors]:
        for (xa, na), (xb, nb) in zip(anneau.coords, anneau.coords[1:]):
            faces.append([(xa, na, z0), (xb, nb, z0), (xb, nb, z1), (xa, na, z1)])
    return faces


def dessus(polygone: Polygon, z: float) -> list[Face]:
    """Face horizontale a la hauteur z, tournee vers le haut, en triangles."""
    return [[(x, n, z) for x, n in orient(t, 1.0).exterior.coords[:3]] for t in constrained_delaunay_triangles(polygone).geoms]


def dessous(polygone: Polygon, z: float) -> list[Face]:
    """Face horizontale a la hauteur z, tournee vers le bas."""
    return [face[::-1] for face in dessus(polygone, z)]


def extruder(geometrie_px: BaseGeometry, z0: float, z1: float) -> list[Face]:
    """Les faces du volume de la geometrie de z0 a z1 : cotes, dessus et dessous."""
    faces = []
    for p in polygones(geometrie_px):
        faces += laterales(p, z0, z1) + dessus(p, z1) + dessous(p, z0)
    return faces


def cylindre_horizontal(a: tuple[float, float], b: tuple[float, float], z: float, rayon: float) -> list[Face]:
    """Les faces d'un prisme ferme de COTES_CYLINDRE cotes autour de l'axe horizontal de `a` a `b` (x, n en metres) a la hauteur `z` : des quads sur les cotes
    et, a chaque bout, des triangles tires du centre du disque ; toutes les faces sont anti-horaires vues de l'exterieur."""
    longueur = math.hypot(b[0] - a[0], b[1] - a[1])
    u = ((b[0] - a[0]) / longueur, (b[1] - a[1]) / longueur)  # le long de l'axe ; (u, v, haut) est direct, donc v x haut = u
    v = (-u[1], u[0])
    anneau = []
    for k in range(COTES_CYLINDRE):
        angle = 2 * math.pi * k / COTES_CYLINDRE
        c, s = rayon * math.cos(angle), rayon * math.sin(angle)
        anneau.append((c * v[0], c * v[1], s))  # decalage par rapport a l'axe : (x, n, z)

    def point(bout: tuple[float, float], decalage: Point3D) -> Point3D:
        return bout[0] + decalage[0], bout[1] + decalage[1], z + decalage[2]

    faces = []
    for k in range(COTES_CYLINDRE):
        d0, d1 = anneau[k], anneau[(k + 1) % COTES_CYLINDRE]
        faces.append([point(a, d0), point(a, d1), point(b, d1), point(b, d0)])
        faces.append([(b[0], b[1], z), point(b, d0), point(b, d1)])  # bout b : normale le long de +u
        faces.append([(a[0], a[1], z), point(a, d1), point(a, d0)])  # bout a : normale le long de -u
    return faces


def en_metres(x_px: float, y_px: float) -> tuple[float, float]:
    """Un point du dessin (px) en metres : (x vers l'est, n vers le nord)."""
    return m_x(x_px), m_y(y_px)


def est_parallelogramme(points: list[tuple[float, float]]) -> bool:
    """Vrai si les points (px) font un parallelogramme : 4 points, dont les opposes ont la meme somme a TOLERANCE_PARALLELOGRAMME_PX pres."""
    if len(points) != 4:
        return False
    a, b, c, d = points
    return math.dist((a[0] + c[0], a[1] + c[1]), (b[0] + d[0], b[1] + d[1])) <= TOLERANCE_PARALLELOGRAMME_PX


def repere_rectangle(e: dict, cote: int | None = None, biais: bool = False) -> tuple[Callable[..., list[Face]], Callable[[float, float], tuple[float, float]], float, float]:
    """Le repere d'un objet au polygone rectangle (px) : s le long du plus grand cote (ou du cote numero `cote`, du point `cote` au suivant), de 0 a
    `longueur`, et t sur l'autre, de 0 a `profondeur`, depuis ce cote ; rend (pave, point, longueur, profondeur), ou pave(s0, s1, t0, t1, z0, z1) donne
    les faces du pave [s0, s1] x [t0, t1] (px) de z0 a z1 (m) et point(s, t) le point du dessin (px). Un polygone qui n'est pas un rectangle arrete le
    programme. Avec `biais`, un parallelogramme est admis aussi : s et t suivent ses cotes, qui ne sont plus d'equerre."""
    points = e["polygone"]
    rectangle = len(points) == 4 and abs(Polygon(points).area - Polygon(points).minimum_rotated_rectangle.area) <= TOLERANCE_RECTANGLE * Polygon(points).area
    if not rectangle and not (biais and est_parallelogramme(points)):
        raise SystemExit(f"{e.get('forme', 'objet')} {e['id']} : le polygone doit etre un rectangle{' ou un parallelogramme' if biais else ''}")
    k = cote if cote is not None else max(range(4), key=lambda i: LineString([points[i], points[(i + 1) % 4]]).length)
    a, b, c = points[k], points[(k + 1) % 4], points[(k + 2) % 4]  # s de a vers b, t de b vers c
    longueur, profondeur = LineString([a, b]).length, LineString([b, c]).length
    us = ((b[0] - a[0]) / longueur, (b[1] - a[1]) / longueur)
    ut = ((c[0] - b[0]) / profondeur, (c[1] - b[1]) / profondeur)

    def point(s: float, t: float) -> tuple[float, float]:
        return a[0] + s * us[0] + t * ut[0], a[1] + s * us[1] + t * ut[1]

    def pave(s0: float, s1: float, t0: float, t1: float, z0: float, z1: float) -> list[Face]:
        return extruder(Polygon([point(s, t) for s, t in [(s0, t0), (s1, t0), (s1, t1), (s0, t1)]]), z0, z1)

    return pave, point, longueur, profondeur


def tourner(faces: list[Face], pivot: tuple[float, float], angle: float) -> list[Face]:
    """Les faces tournees de `angle` (radians, sens direct vu d'en haut) autour de l'axe vertical qui passe par `pivot` (x, n) en metres ; une rotation garde le sens des faces."""
    c, s = math.cos(angle), math.sin(angle)
    px, pn = pivot
    return [[(px + c * (x - px) - s * (n - pn), pn + s * (x - px) + c * (n - pn), z) for x, n, z in face] for face in faces]


def decaler(faces: list[Face], dx: float, dn: float) -> list[Face]:
    """Les faces decalees de (dx, dn) metres dans le plan horizontal."""
    return [[(x + dx, n + dn, z) for x, n, z in face] for face in faces]
