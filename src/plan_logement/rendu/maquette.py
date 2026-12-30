"""Maquette 3D du plan : murs a la hauteur sous plafond avec les ouvertures des portes et fenetres, vitres, sols par piece et dans les seuils des portes, et une boite (ou la forme de son champ `forme`) par meuble ou equipement,
ecrits en OBJ et MTL (a ouvrir dans Blender). Une fenetre qui a un vantail (cle ouvrants_fenetres) a son cadre et son vantail ouvert a angle droit vers la piece ;
les radiateurs ont leurs elements, les prises et interrupteurs leur plaque sur la face du mur, un lit sa couette et ses oreillers.
Un plafond (objet `plafond`) couvre tout le logement : le script de rendu le cache dans les vues d'en haut. Des plinthes au pied des murs, un chambranle plat autour
de chaque porte, et le vantail de chaque porte a battant grand ouvert (la porte coulissante est rentree dans sa cloison).
"Le script de rendu", dans les commentaires de ce module et de formes.py, est un script ecrit par l'utilisateur, hors de cet outil, qui ouvre l'OBJ dans Blender, pose les lumieres et les textures et fait les images.

Repere en metres : voir volumes.py (x vers l'est, n vers le nord, z vers le haut ; faces anti-horaires vues de l'exterieur). Le fichier OBJ est en convention Y vers le haut :
un sommet s'ecrit `v x z -n`, ce que l'import par defaut de Blender (avant -Z, haut Y) remet en x, n, z.
Le modele reste en px : la conversion en metres se fait ici, a l'ecriture. Les formes d'equipement et de meuble (lit, bibliotheque, seche_serviette... : la liste est le dict FORMES) sont dans formes.py.
"""
import math
import re
from collections.abc import Callable
from itertools import pairwise
from pathlib import Path
from typing import NamedTuple

from PIL import Image
from shapely import get_parts
from shapely.affinity import scale
from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import nearest_points, unary_union

from plan_logement.modele.plan import (
    TOLERANCE_M,
    Battant,
    Mur,
    Plan,
    Pt,
    Symbole,
    Vantail,
    bout_battant,
    etage,
    faces_du_mur,
    repere_segment,
)
from plan_logement.modele.releve import hauteurs_connues
from plan_logement.rendu.formes import COULEURS_LIVRES, COULEURS_VETEMENTS, FORMES
from plan_logement.rendu.volumes import (
    AIRE_MIN_M2,
    Face,
    Objet,
    Point3D,
    Texture,
    cylindre_horizontal,
    dessous,
    dessus,
    en_metres,
    extruder,
    laterales,
    polygones,
    repere_rectangle,
)

Ouverture = tuple[str, Polygon, float, float]  # (numero, emprise en px, allege_m, linteau_m)
Tranche = tuple[float, float, BaseGeometry]  # (z0, z1, geometrie en px) : la partie pleine d'un mur entre deux hauteurs

DECIMALES = 4  # precision des coordonnees ecrites : 0,1 mm
MARGE_OUVERTURE_M = 0.01  # l'emprise d'une ouverture depasse le mur de 1 cm de chaque cote : coupe nette
EPAISSEUR_VITRE_M = 0.01  # demi-epaisseur d'une vitre posee dans l'axe d'un mur (2 cm en tout) ; epaisseur entiere de la vitre d'un vantail
EPAISSEUR_REVETEMENT_M = 0.001  # epaisseur de la couche d'un revetement mural (papier peint), posee sur la face du mur
EPAISSEUR_PLAFOND_M = 0.20  # epaisseur de la dalle du plafond, posee sur les murs (supposee : elle arrete seulement la lumiere du ciel)
EPAISSEUR_PEINTURE_PLAFOND_M = 0.001  # la couche d'un plafond peint (cle plafonds_peints), sous la dalle
COULEUR = re.compile(r"#[0-9a-fA-F]{6}")  # une couleur de la cle couleurs
DOSSIER_TEXTURES_MTL = "../donnees/textures"  # dossier des images vu du MTL, ecrit dans plans/ : chemin fixe pour que le fichier genere ne depende pas du poste
# materiau -> couleur Kd, en lineaire (0,2 lineaire est deja un gris moyen a l'ecran) ; Blender la prend comme couleur de base, mais le script de rendu
# (hors de l'outil) la remplace quand il met une texture : la couleur du MTL ne sert que la ou il n'en met pas (la couleur du parquet vient de son image,
# et le verre est remplace en entier). La cle couleurs du JSON change une couleur ou ajoute un materiau (palette)
MATERIAUX = {
    "mur": (0.80, 0.80, 0.78),
    "plafond": (0.85, 0.85, 0.85),
    "verre": (0.80, 0.90, 0.95),
    "verre_interieur": (0.80, 0.90, 0.95),  # verrieres et bandes vitrees : le script de rendu le rend sans reflet
    "sol_parquet": (0.40, 0.22, 0.10),
    "sol_carrelage": (0.55, 0.55, 0.55),
    "plan_de_travail": (0.50, 0.36, 0.22),  # bois clair
    "equipement": (0.90, 0.90, 0.90),
    "inox": (0.62, 0.62, 0.64),  # clair : le script de rendu le fait metallique, et un metal fonce sort noir
    "plaque_de_cuisson": (0.02, 0.02, 0.02),
    "meuble": (0.35, 0.35, 0.37),
    "bibliotheque": (0.45, 0.30, 0.17),  # bois
    "tete_de_lit": (0.02, 0.02, 0.02),  # noire
    "menuiserie": (0.90, 0.90, 0.90),
    "radiateur": (0.90, 0.90, 0.90),
    "appareillage": (0.90, 0.90, 0.90),  # plaques des prises et des interrupteurs
    "plafonnier": (0.90, 0.90, 0.90),  # le script de rendu le remplace par une lumiere
    "applique": (0.90, 0.90, 0.90),  # idem
    "spot": (0.90, 0.90, 0.90),  # idem
    "matelas": (0.80, 0.80, 0.76),  # blanc casse, cache en grande partie par la couette
    "linge_de_lit": (0.55, 0.55, 0.52),  # couette et oreillers
    "laiton": (0.55, 0.38, 0.12),  # metal dore (le script de rendu le fait metallique) : poignees et robinets
    "sanitaire": (0.85, 0.85, 0.83),  # baignoire, vasque et WC, ceramique blanche : le script de rendu la fait brillante
    # meubles de la cuisine (facades, caissons, socles) :
    "facade_cuisine_bas": (0.45, 0.45, 0.43),  # meubles bas
    "facade_cuisine_haut": (0.80, 0.80, 0.77),  # meubles hauts et colonnes
    "meuble_blanc": (0.82, 0.82, 0.79),  # blanc d'un meuble peint
    "coupe": (0.03, 0.03, 0.03),  # dessus des murs coupes de la vue en coupe, fonce comme sur un plan 3D d'architecte (teinte supposee)
    "miroir": (0.90, 0.90, 0.90),  # glace d'un miroir : le script de rendu la fait reflechir
    "coussin_gris": (0.35, 0.35, 0.35),  # coussin d'un banc-coffre
}
# couleurs reprises d'autres materiaux : le tissu comme meuble, le bois comme le parquet, le noir comme la tete de lit
MATERIAUX["tissu"] = MATERIAUX["meuble"]
MATERIAUX["bois"] = MATERIAUX["sol_parquet"]
MATERIAUX["noir"] = MATERIAUX["tete_de_lit"]
# les couleurs des livres et des vetements sont dans formes.py
MATERIAUX.update(COULEURS_LIVRES)
MATERIAUX.update(COULEURS_VETEMENTS)
# radiateur : une rangee d'elements verticaux entre deux collecteurs horizontaux
ELEMENT_M = 0.05  # pas des elements, le long du radiateur
LARGEUR_ELEMENT_M = 0.04  # largeur d'un element, centre dans son pas
BAS_RADIATEUR_M = 0.15  # hauteur du dessous (supposee)
COLLECTEUR_M = 0.04  # hauteur des collecteurs du bas et du haut
# fenetre a vantail (cle ouvrants_fenetres) : dimensions en m, supposees
CADRE_M = 0.05  # section d'un montant ou d'une traverse (cadre dormant et cadre du vantail)
PROFONDEUR_CADRE_M = 0.06  # profondeur du cadre dormant, centre sur l'axe du mur
EPAISSEUR_VANTAIL_M = 0.06  # epaisseur du vantail ouvert
# cadres en acier noir des verrieres a bande vitree (cle bandes_vitrees) : dimensions en m, supposees
PROFIL_VERRIERE_M = 0.03  # largeur de face d'un profil (montant, traverse, meneau)
PROFONDEUR_VERRIERE_M = 0.04  # profondeur d'un profil, centre sur l'axe du mur
TRAVEE_VERRIERE_M = 0.40  # largeur visee d'une travee
# plaque des prises et des interrupteurs (cle electricite) : a la face du mur, de largeur PLAQUE_M pour un poste et PAS_PLAQUE_M de plus par poste suivant
PLAQUE_M = 0.08
PAS_PLAQUE_M = 0.071
HAUTEUR_PLAQUE_M = 0.08
EPAISSEUR_PLAQUE_M = 0.01
# hauteurs du centre d'une plaque : supposees, le plan est en 2D (pas une norme) ; la cle hauteurs_electricite en donne d'autres
HAUTEUR_PRISE_M = 0.30
HAUTEUR_INTERRUPTEUR_M = 1.10
HAUTEURS_PAR_GENRE = {"prise": HAUTEUR_PRISE_M, "interrupteur": HAUTEUR_INTERRUPTEUR_M, "volet": HAUTEUR_INTERRUPTEUR_M}
# plafonnier fixe (cle luminaires_fixes) : un disque sous le plafond, dimensions supposees (le modele n'est pas choisi) ; le script de rendu en fait une lampe
DIAMETRE_PLAFONNIER_M = 0.30
EPAISSEUR_PLAFONNIER_M = 0.06
# spot encastre (cle spots_maquette) : un petit disque sous le plafond, dimensions supposees (le modele n'est pas choisi) ; le script de rendu l'allume
DIAMETRE_SPOT_M = 0.08
EPAISSEUR_SPOT_M = 0.01
# bouche d'extraction (cle conduits_maquette) : un disque au debut du conduit, dimensions supposees (le modele n'est pas choisi)
DIAMETRE_BOUCHE_EXTRACTION_M = 0.16
EPAISSEUR_BOUCHE_EXTRACTION_M = 0.01
# bouches d'aeration collectives (cle bouches) : un disque pose sur la face du mur, saillie supposee (la forme reelle de la bouche n'est pas relevee)
SAILLIE_BOUCHE_M = 0.02
# applique murale (cle electricite) : un pave contre le mur, le modele n'est pas choisi (dimensions et hauteur supposees) ; le script de rendu l'allume.
# Le centre est a 1,85 m, au-dessus des yeux ; la cle appliques_verticales en met une debout, a une autre hauteur
LARGEUR_APPLIQUE_M = 0.30
HAUT_APPLIQUE_M = 0.06
SAILLIE_APPLIQUE_M = 0.08
HAUTEUR_APPLIQUE_M = 1.85
# tableau electrique (cle electricite) : un coffret contre le mur, dimensions en m, supposees ; la cle tableau_electrique en donne d'autres. bas_m : hauteur du dessous
TABLEAU_ELECTRIQUE = {"largeur_m": 0.30, "hauteur_m": 0.60, "saillie_m": 0.10, "bas_m": 1.10}
# plinthes, chambranles plats et vantaux des portes : dimensions en m, supposees
HAUTEUR_PLINTHE_M = 0.08
EPAISSEUR_PLINTHE_M = 0.015
LARGEUR_CHAMBRANLE_M = 0.04
EPAISSEUR_CHAMBRANLE_M = 0.015
EPAISSEUR_VANTAIL_PORTE_M = 0.04
# jeu (suppose) entre un vantail de porte ouvert et le tableau de sa charniere, et sous le vantail : deux faces dans le meme plan donnent des stries au rendu
JEU_PORTE_M = 0.01
# vue en coupe : les murs coupes a cette hauteur, les meubles entiers
COUPE_M = 1.20


def hauteurs_menuiseries(plan: Plan, releve: list[dict], supposees: dict) -> dict[str, tuple[float, float]]:
    """Numero -> (allege_m, linteau_m) de chaque menuiserie du plan (allege 0 si absente), du releve laser ou de `supposees` (hauteurs_connues de modele/releve.py).
    Un numero de `supposees` inconnu du plan ou un numero du plan sans linteau arrete le programme."""
    connues = hauteurs_connues(releve, supposees)
    numeros = [numero for numero, _, _ in plan.menuiseries()]
    inconnus = sorted(set(supposees) - set(numeros))
    if inconnus:
        raise SystemExit(f"hauteurs_menuiseries : numero inconnu du plan : {', '.join(inconnus)}")
    hauteurs = {numero: (h.get("allege_m", 0.0), h["linteau_m"]) for numero, h in connues.items() if "linteau_m" in h}
    manquants = [numero for numero in numeros if numero not in hauteurs]
    if manquants:
        raise SystemExit(f"menuiserie sans hauteur (releve laser ou hauteurs_menuiseries) : {', '.join(manquants)}")
    return {numero: hauteurs[numero] for numero in numeros}


def ouvertures(plan: Plan, hauteurs: dict[str, tuple[float, float]]) -> list[Ouverture]:
    """L'ouverture de chaque menuiserie : (numero, emprise en px, allege_m, linteau_m). L'emprise traverse tout le mur (les portes sont dessinees par-dessus
    des murs continus) et coupe net aux montants."""
    largeur = plan.te / 2 + MARGE_OUVERTURE_M * plan.S
    return [(numero, LineString([debut, fin]).buffer(largeur, cap_style="flat"), *hauteurs[numero]) for numero, debut, fin in plan.menuiseries()]


def tranches(opaque: BaseGeometry, ouvertures: list[Ouverture], plafond_m: float) -> list[Tranche]:
    """Le mur plein coupe en tranches horizontales : les paliers sont 0, le plafond et les alleges et linteaux entre les deux ; pour chaque tranche [z0, z1],
    `opaque` moins les emprises des ouvertures qui la couvrent entierement (allege <= z0 et linteau >= z1)."""
    paliers = sorted({0.0, plafond_m} | {h for _, _, allege, linteau in ouvertures for h in (allege, linteau) if 0 < h < plafond_m})
    res = []
    for z0, z1 in pairwise(paliers):
        coupes = [emprise for _, emprise, allege, linteau in ouvertures if allege <= z0 and linteau >= z1]
        res.append((z0, z1, opaque.difference(unary_union(coupes)) if coupes else opaque))
    return res


def faces_murs(parties: list[Tranche]) -> list[Face]:
    """Les faces des tranches d'un mur, sans face interne : a un palier z entre la tranche k (dessous) et la tranche k+1 (dessus), le dessus de ce que k a de plus
    que k+1 et le dessous de ce que k+1 a de plus que k ; le dessous de la premiere tranche est a 0, le dessus de la derniere au plafond."""
    faces = []
    for z0, z1, geometrie in parties:
        for p in polygones(geometrie):
            faces += laterales(p, z0, z1)
    for p in polygones(parties[0][2]):
        faces += dessous(p, parties[0][0])
    for (_, z, sous), (_, _, sus) in pairwise(parties):
        for p in polygones(sous.difference(sus)):
            faces += dessus(p, z)
        for p in polygones(sus.difference(sous)):
            faces += dessous(p, z)
    for p in polygones(parties[-1][2]):
        faces += dessus(p, parties[-1][1])
    return faces


def tranches_entre(opaque: BaseGeometry, ouvertures: list[Ouverture], plafond_m: float, bas: float, haut: float) -> list[Tranche]:
    """Les tranches de `opaque` (voir tranches) coupees a [bas, haut] : la partie d'un mur entre deux hauteurs."""
    opaque = unary_union([g for g in getattr(opaque, "geoms", [opaque]) if g.geom_type == "Polygon"])  # sans le trait que laisse un bord commun au polygone d'un revetement et a la piece
    return [(max(z0, bas), min(z1, haut), g) for z0, z1, g in tranches(opaque, ouvertures, plafond_m) if z1 > bas and z0 < haut]


def revetement_mural(plan: Plan, revetement: dict, revetements: list[dict], ouvertures: list[Ouverture], plafond_m: float, textures: Path) -> Objet:
    """Le revetement d'une face de mur (une entree de la cle revetements_muraux, parmi toutes : `revetements`) : une couche de EPAISSEUR_REVETEMENT_M sur
    la face du mur `mur` cote piece `piece`, du sol au plafond, percee aux ouvertures. Soit un papier peint : l'image `image` (dans le dossier `textures`)
    repetee tous les `largeur_m` le long du mur, a sa proportion ; soit une peinture : le materiau `materiau` (controle par objets_maquette). Avec un `polygone` (px), la
    couche s'arrete a ce polygone, et en hauteur a `haut_m` (le plafond sans lui) ; sans polygone, elle couvre ce que les entrees a polygone de la meme
    face laissent, au-dessus de leur `haut_m` compris, et en hauteur jusqu'a `haut_m` (le plafond sans lui : un soubassement si `haut_m` est bas). Une piece
    ou un mur inconnu, un mur qui ne borde pas la piece, une image absente ou un `haut_m` hors du mur arrete le programme."""
    cle, numero = revetement["piece"], revetement["mur"]
    zones = plan.zones()
    murs = {m.numero: m for m in plan.murs_numerotes}
    if cle not in zones or numero not in murs:
        raise SystemExit(f"revetements_muraux : piece {cle!r} ou mur {numero!r} inconnu du plan")
    mur = murs[numero]
    couche = zones[cle].intersection(mur.surface().buffer(EPAISSEUR_REVETEMENT_M * plan.S))  # la bande de la piece collee a la face du mur
    if couche.area < AIRE_MIN_M2 * plan.S ** 2:  # aire en px2
        raise SystemExit(f"revetements_muraux : le mur {numero} ne borde pas la piece {cle}")
    haut = revetement.get("haut_m", plafond_m)
    if not 0.0 < haut <= plafond_m:
        raise SystemExit(f"revetements_muraux : haut_m {haut} hors du mur (0 a {plafond_m} m)")
    if "polygone" in revetement:
        faces = faces_murs(tranches_entre(couche.intersection(Polygon(revetement["polygone"])), ouvertures, plafond_m, 0.0, haut))
    else:  # le reste de la face, jusqu'a haut : hors des polygones des autres entrees, et au-dessus de leur haut_m
        autres = [(Polygon(r["polygone"]), r.get("haut_m", plafond_m)) for r in revetements if (r["piece"], r["mur"]) == (cle, numero) and "polygone" in r]
        faces = faces_murs(tranches_entre(couche.difference(unary_union([p for p, _ in autres])), ouvertures, plafond_m, 0.0, haut))
        for polygone, haut_autre in autres:
            if haut_autre < haut:
                faces += faces_murs(tranches_entre(couche.intersection(polygone), ouvertures, plafond_m, haut_autre, haut))
    if "materiau" in revetement:
        return Objet(f"revetement_{cle}_{numero}_{revetement['materiau']}", revetement["materiau"], faces)
    image = revetement["image"]
    if not (textures / image).is_file():
        raise SystemExit(f"revetements_muraux : image absente : donnees/textures/{image}")
    (xa, na), (xb, nb) = en_metres(mur.x1, mur.y1), en_metres(mur.x2, mur.y2)
    longueur = math.hypot(xb - xa, nb - na)
    dx, dn = (xb - xa) / longueur, (nb - na) / longueur
    # quelqu'un dans la piece, face au mur, a sa droite le sens de l'axe si la piece est a droite de l'axe, le sens inverse si elle est a gauche
    # (produit vectoriel positif) : l'image se lit alors a l'endroit, pas en miroir
    xp, np_ = en_metres(*plan.points[cle])
    if dx * (np_ - na) - dn * (xp - xa) > 0:
        dx, dn = -dx, -dn
    largeur_px, hauteur_px = Image.open(textures / image).size
    texture = Texture(image, (xa, na), (dx, dn), revetement["largeur_m"], revetement["largeur_m"] * hauteur_px / largeur_px)
    return Objet(f"revetement_{cle}_{numero}_{Path(image).stem}", Path(image).stem, faces, texture)


def radiateur(e: dict, plan: Plan) -> Objet:
    """Le radiateur `e` (polygone rectangle, en px) : des elements verticaux de LARGEUR_ELEMENT_M tous les ELEMENT_M environ le long du grand cote (au moins un, repartis
    a egale distance, chacun centre dans son pas) sur toute la profondeur, de BAS_RADIATEUR_M a Plan.hauteur_radiateurs_m, et deux collecteurs horizontaux de COLLECTEUR_M de haut
    sur toute la longueur et la profondeur, en bas et en haut. Rend un objet `<id>` de materiau radiateur."""
    pave, _, longueur, profondeur = repere_rectangle(e)
    nombre = max(1, round(longueur / plan.S / ELEMENT_M))
    pas = longueur / nombre
    largeur = LARGEUR_ELEMENT_M * plan.S
    faces = [face for i in range(nombre) for face in pave(i * pas + (pas - largeur) / 2, i * pas + (pas + largeur) / 2, 0.0, profondeur, BAS_RADIATEUR_M, plan.hauteur_radiateurs_m)]
    faces += pave(0.0, longueur, 0.0, profondeur, BAS_RADIATEUR_M, BAS_RADIATEUR_M + COLLECTEUR_M)
    faces += pave(0.0, longueur, 0.0, profondeur, plan.hauteur_radiateurs_m - COLLECTEUR_M, plan.hauteur_radiateurs_m)
    return Objet(e["id"], "radiateur", faces)


def murs_et_faces(plan: Plan) -> tuple[BaseGeometry, list[LineString]]:
    """Les murs pleins (Plan.murs_pleins()) et les cotes de leurs faces, un segment par cote : de quoi poser un objet contre un mur (voir pave_contre_mur)."""
    murs = plan.murs_pleins()
    return murs, [LineString(c) for ligne in get_parts(murs.boundary) for c in pairwise(ligne.coords)]


def plaque_electrique(s: Symbole, hauteur_m: float, plan: Plan, murs: BaseGeometry, segments: list[LineString]) -> Objet:
    """La plaque du symbole `s` (prise ou interrupteur) a `hauteur_m` (son centre) sur la face du mur plein le plus proche (`murs` et `segments` : voir murs_et_faces) :
    un pave de PLAQUE_M + (nombre - 1) * PAS_PLAQUE_M de large, centre sur le symbole le long de la face, de HAUTEUR_PLAQUE_M de haut, de la face jusqu'a
    EPAISSEUR_PLAQUE_M dans la piece."""
    faces = pave_contre_mur(s, PLAQUE_M + (s.nombre - 1) * PAS_PLAQUE_M, hauteur_m - HAUTEUR_PLAQUE_M / 2, hauteur_m + HAUTEUR_PLAQUE_M / 2, EPAISSEUR_PLAQUE_M,
                            plan, murs, segments)
    return Objet(f"elec_{s.id}", "appareillage", faces)


def repere_face(x: float, y: float, murs: BaseGeometry, segments: list[LineString]) -> tuple[Point, float, float, float, float]:
    """Le repere de la face du mur plein la plus proche du point (x, y) en px (`murs` et `segments` : voir murs_et_faces) : le point de la face le plus proche,
    le vecteur unitaire le long de la face (tx, ty) et la normale unitaire (nx, ny), qui sort du mur, dans la piece."""
    point = Point(x, y)
    segment = min(segments, key=point.distance)  # le cote de la face le plus proche : sa direction est celle de la face
    centre = nearest_points(segment, point)[0]
    (xa, ya), (xb, yb) = segment.coords
    longueur = math.hypot(xb - xa, yb - ya)
    tx, ty = (xb - xa) / longueur, (yb - ya) / longueur
    nx, ny = ty, -tx
    if murs.contains(Point(centre.x + nx, centre.y + ny)):  # la normale sort du mur : un point a 1 px de la face, dans la piece, n'est pas dans les murs
        nx, ny = -nx, -ny
    return centre, tx, ty, nx, ny


def pave_contre_mur(s: Symbole, largeur_m: float, z0: float, z1: float, saillie_m: float, plan: Plan, murs: BaseGeometry, segments: list[LineString]) -> list[Face]:
    """Un pave colle a la face du mur plein le plus proche du symbole `s` (`murs` et `segments` : voir murs_et_faces) : `largeur_m` le long de la face, centre
    sur le symbole, de z0 a z1, de la face jusqu'a `saillie_m` dans la piece."""
    centre, tx, ty, nx, ny = repere_face(s.x, s.y, murs, segments)
    demi = largeur_m * plan.S / 2
    epaisseur = saillie_m * plan.S
    cx, cy = centre.x, centre.y  # noms courts : la ligne suivante les ecrit huit fois
    plaque = Polygon([(cx - tx * demi, cy - ty * demi), (cx + tx * demi, cy + ty * demi),
                      (cx + tx * demi + nx * epaisseur, cy + ty * demi + ny * epaisseur), (cx - tx * demi + nx * epaisseur, cy - ty * demi + ny * epaisseur)])
    return extruder(plaque, z0, z1)


def plaques_electriques(plan: Plan, hauteurs: dict[str, float]) -> list[Objet]:
    """Une plaque (voir plaque_electrique) pour chaque prise et chaque interrupteur de la cle electricite, sauf ceux dans un plan de travail (ils sont au sol dessous
    ou au plafond dessus : ce n'est pas un mur). `hauteurs` (cle hauteurs_electricite) : identifiant -> hauteur du centre en m ; sans lui, HAUTEUR_PRISE_M ou
    HAUTEUR_INTERRUPTEUR_M (aussi pour un bouton de volet). Un identifiant de `hauteurs` qui n'est ni une prise ni un interrupteur ni un volet du plan arrete le programme."""
    appareils = [s for s in plan.electricite if s.genre in HAUTEURS_PAR_GENRE]
    inconnus = sorted(set(hauteurs) - {s.id for s in appareils})
    if inconnus:
        raise SystemExit(f"hauteurs_electricite : ni prise, ni interrupteur, ni volet de la cle electricite : {', '.join(inconnus)}")
    murs, segments = murs_et_faces(plan)
    plans_de_travail = unary_union([Polygon(p["polygone"]) for p in plan.plans_de_travail])
    return [plaque_electrique(s, hauteurs.get(s.id, HAUTEURS_PAR_GENRE[s.genre]), plan, murs, segments) for s in appareils
            if not plans_de_travail.contains(Point(s.x, s.y))]


def appliques(plan: Plan, verticales: dict[str, float]) -> list[Objet]:
    """Une applique (objet `applique_<id>`, materiau applique, que le script de rendu allume) pour chaque applique de la cle electricite : un pave de
    LARGEUR_APPLIQUE_M sur HAUT_APPLIQUE_M contre la face du mur le plus proche (voir pave_contre_mur), centre a HAUTEUR_APPLIQUE_M, de SAILLIE_APPLIQUE_M.
    `verticales` (cle appliques_verticales) : identifiant -> hauteur du centre (m) d'une applique posee debout. Un identifiant qui n'est pas une applique arrete le programme."""
    lampes = [s for s in plan.electricite if s.genre == "applique"]
    inconnues = sorted(set(verticales) - {s.id for s in lampes})
    if inconnues:
        raise SystemExit(f"appliques_verticales : pas une applique de la cle electricite : {', '.join(inconnues)}")
    murs, segments = murs_et_faces(plan)
    objets = []
    for s in lampes:
        large, haut = (HAUT_APPLIQUE_M, LARGEUR_APPLIQUE_M) if s.id in verticales else (LARGEUR_APPLIQUE_M, HAUT_APPLIQUE_M)
        centre = verticales.get(s.id, HAUTEUR_APPLIQUE_M)
        objets.append(Objet(f"applique_{s.id}", "applique", pave_contre_mur(s, large, centre - haut / 2, centre + haut / 2, SAILLIE_APPLIQUE_M, plan, murs, segments)))
    return objets


def tableaux_electriques(plan: Plan, coffret: dict[str, float]) -> list[Objet]:
    """Un coffret (objet `elec_<id>`, materiau appareillage) pour chaque tableau de la cle electricite : un pave contre la
    face du mur le plus proche (voir pave_contre_mur). `coffret` : ses dimensions, voir TABLEAU_ELECTRIQUE."""
    murs, segments = murs_et_faces(plan)
    return [Objet(f"elec_{s.id}", "appareillage", pave_contre_mur(s, coffret["largeur_m"], coffret["bas_m"], coffret["bas_m"] + coffret["hauteur_m"], coffret["saillie_m"], plan, murs, segments))
            for s in plan.electricite if s.genre == "tableau"]


def bouches_aeration(plan: Plan, plafond_m: float, sous_plafond_m: dict[str, float]) -> list[Objet]:
    """Une bouche d'aeration (objet `bouche_aeration_<id>`, materiau noir) pour chaque bouche de la cle bouches : un disque de Plan.diametre_bouches_m de diametre
    et de SAILLIE_BOUCHE_M, pose sur la face du mur plein le plus proche. Son bord haut est a `sous_plafond_m[id]` metres sous le plafond (cle bouches_sous_plafond_m,
    mesure). Une bouche sans entree, ou un identifiant qui n'est pas une bouche, arrete le programme."""
    ids = [i for i, _, _ in plan.bouches]
    ecart = sorted(set(ids) ^ set(sous_plafond_m))
    if ecart:
        raise SystemExit(f"bouches_sous_plafond_m : doit donner exactement les bouches de la cle bouches ({', '.join(ids)}), ecart : {', '.join(ecart)}")
    murs, segments = murs_et_faces(plan)
    objets = []
    for ident, x, y in plan.bouches:
        centre, _, _, nx, ny = repere_face(x, y, murs, segments)
        sur_la_face = en_metres(centre.x, centre.y)
        saillie = en_metres(centre.x + nx * SAILLIE_BOUCHE_M * plan.S, centre.y + ny * SAILLIE_BOUCHE_M * plan.S)
        z = plafond_m - sous_plafond_m[ident] - plan.diametre_bouches_m / 2
        objets.append(Objet(f"bouche_aeration_{ident}", "noir", cylindre_horizontal(sur_la_face, saillie, z, plan.diametre_bouches_m / 2)))
    return objets


def disque_sous_plafond(plan: Plan, x: float, y: float, diametre_m: float, epaisseur_m: float, plafond_m: float) -> list[Face]:
    """Les faces d'un disque de `diametre_m` centre en (x, y) (px), colle sous le plafond, de `epaisseur_m`."""
    return extruder(Point(x, y).buffer(diametre_m / 2 * plan.S, quad_segs=8), plafond_m - epaisseur_m, plafond_m)


def plafonniers(plan: Plan, plafond_m: float) -> list[Objet]:
    """Un disque colle sous le plafond (objet `plafonnier_<id>`) pour chaque luminaire fixe dans le logement ; les appliques exterieures n'en ont pas."""
    lot = Polygon(plan.contour)
    return [Objet(f"plafonnier_{s.id}", "plafonnier", disque_sous_plafond(plan, s.x, s.y, DIAMETRE_PLAFONNIER_M, EPAISSEUR_PLAFONNIER_M, plafond_m))
            for s in plan.luminaires_fixes if lot.contains(Point(s.x, s.y))]


def spots(plan: Plan, plafond_m: float, ids: list[str]) -> list[Objet]:
    """Un disque colle sous le plafond (objet `spot_<id>`, materiau spot, que le script de rendu allume) pour chaque identifiant de `ids` (cle spots_maquette), dans
    l'ordre de `ids`. Un spot sous un caisson au plafond (un objet pose qui ne touche pas le sol et monte jusqu'au plafond) est colle sous ce caisson.
    Un identifiant qui n'est pas un spot de la cle electricite arrete le programme."""
    par_id = {s.id: s for s in plan.electricite if s.genre == "spot"}
    inconnus = [i for i in ids if i not in par_id]
    if inconnus:
        raise SystemExit(f"spots_maquette : pas un spot de la cle electricite : {', '.join(inconnus)}")
    etages = [(Polygon(e["polygone"]), *etage(e)) for e in plan.objets_poses() if "hauteur_m" in e]
    caissons = [(emprise, bas) for emprise, bas, haut in etages if bas > 0.0 and haut >= plafond_m - 1e-6]  # (emprise, dessous en m)

    def dessous(s: Symbole) -> float:
        return next((z for emprise, z in caissons if emprise.contains(Point(s.x, s.y))), plafond_m)

    return [Objet(f"spot_{i}", "spot", disque_sous_plafond(plan, par_id[i].x, par_id[i].y, DIAMETRE_SPOT_M, EPAISSEUR_SPOT_M, dessous(par_id[i]))) for i in ids]


def sur_axe(debut: tuple[float, float], u: tuple[float, float], s: float) -> tuple[float, float]:
    """Le point a `s` metres de `debut` dans la direction unitaire `u`."""
    return debut[0] + s * u[0], debut[1] + s * u[1]


def conduits(plafond_m: float, entrees: list[dict]) -> list[Objet]:
    """Pour chaque conduit de `entrees` (cle conduits_maquette), sans caisson : le conduit rond (objet `conduit_<id>`, materiau inox) de `debut` a `fin`, le corps
    du ventilateur en ligne (objet `ventilateur_<id>`, materiau equipement : un cylindre coaxial a `debut_m` metres de `debut`) et la bouche d'extraction (objet
    `bouche_<id>`, materiau appareillage : un disque coaxial, du cote de `debut` oppose a `fin`). Un ventilateur qui ne tient pas dans la longueur du conduit,
    ou un conduit ou un ventilateur qui sort de l'espace entre le sol et le plafond arrete le programme."""
    objets = []
    for c in entrees:
        debut, fin = en_metres(*c["debut"]), en_metres(*c["fin"])
        longueur, u, _ = repere_segment(debut, fin)
        z, rayon = c["z_m"], c["diametre_m"] / 2
        v = c["ventilateur"]
        s0, s1 = v["debut_m"], v["debut_m"] + v["longueur_m"]
        rayon_v = v["diametre_m"] / 2
        if s0 < 0 or s1 > longueur:
            raise SystemExit(f"conduits_maquette {c['id']} : le ventilateur (de {s0:.3f} a {s1:.3f} m) ne tient pas dans le conduit ({longueur:.3f} m)")
        if z - max(rayon, rayon_v) < 0 or z + max(rayon, rayon_v) > plafond_m:
            raise SystemExit(f"conduits_maquette {c['id']} : le conduit ou le ventilateur sort de l'espace entre le sol et le plafond (axe a {z} m, plafond a {plafond_m} m)")
        objets += [
            Objet(f"conduit_{c['id']}", "inox", cylindre_horizontal(debut, fin, z, rayon)),
            Objet(f"ventilateur_{c['id']}", "equipement", cylindre_horizontal(sur_axe(debut, u, s0), sur_axe(debut, u, s1), z, rayon_v)),
            Objet(f"bouche_{c['id']}", "appareillage", cylindre_horizontal(sur_axe(debut, u, -EPAISSEUR_BOUCHE_EXTRACTION_M), debut, z, DIAMETRE_BOUCHE_EXTRACTION_M / 2)),
        ]
    return objets


def pave_oriente(origine: tuple[float, float], u: tuple[float, float], n: tuple[float, float], s0: float, s1: float, t0: float, t1: float, z0: float, z1: float) -> list[Face]:
    """Les faces du pave [s0, s1] x [t0, t1] (px) de z0 a z1 (m), dans le repere du dessin (px) d'origine `origine` et de vecteurs unitaires u (s) et n (t)."""
    points = [(origine[0] + s * u[0] + t * n[0], origine[1] + s * u[1] + t * n[1]) for s, t in [(s0, t0), (s1, t0), (s1, t1), (s0, t1)]]
    return extruder(Polygon(points), z0, z1)


def cadre_rectangle(barre: Callable[[float, float, float, float], list[Face]], a: float, b: float, z0: float, z1: float, cadre: float) -> list[Face]:
    """Les quatre barres d'un cadre de menuiserie, de a a b (px, le long du cadre) et de z0 a z1 (m) : deux montants de `cadre` (px) de large aux bouts,
    sur toute la hauteur, et deux traverses de CADRE_M de haut entre eux, en bas et en haut ; barre(s0, s1, z0, z1) donne les faces d'une barre."""
    return barre(a, a + cadre, z0, z1) + barre(b - cadre, b, z0, z1) + barre(a + cadre, b - cadre, z0, z0 + CADRE_M) + barre(a + cadre, b - cadre, z1 - CADRE_M, z1)


def fenetre_a_vantail(plan: Plan, vantail: Vantail, debut: tuple[float, float], fin: tuple[float, float], allege: float, linteau: float) -> list[Objet]:
    """Les objets d'une fenetre qui a un vantail (voir Plan.vantaux_fenetres), de `debut` a `fin` (px, sur l'axe du mur) et de l'allege au linteau :
    le cadre dormant (objet `dormant_<F>`, materiau menuiserie : deux montants aux bouts, deux traverses, et un meneau sur le bord du vantail s'il y a une partie fixe),
    la vitre de la partie fixe (objet `vitre_<F>`, seulement s'il y en a une), le vantail ouvert a angle droit vers la piece (objet `vantail_<F>` : deux montants
    et deux traverses de menuiserie) et sa vitre (objet `vantail_<F>_vitre`), et le meme vantail ferme, dans le cadre dormant et centre sur l'axe du mur
    (objets `vantail_<F>_ferme` et `vantail_<F>_vitre_ferme`, caches par le script de rendu sauf dans une vue qui demande la fenetre fermee). Le vantail est dans l'ouverture, jamais dans le mur : il commence a CADRE_M de la
    charniere, de l'epaisseur EPAISSEUR_VANTAIL_M du cote de l'autre bord, et va du bord du cadre dormant jusqu'a la largeur du vantail depuis l'axe du mur."""
    echelle = plan.S
    numero = vantail.numero
    cadre, profondeur, vitre = CADRE_M * echelle, PROFONDEUR_CADRE_M * echelle, EPAISSEUR_VITRE_M * echelle
    longueur, u, n = repere_segment(debut, fin)  # n : le cadre et la vitre sont centres sur l'axe du mur, son sens ne compte pas
    bas, haut = allege + CADRE_M, linteau - CADRE_M  # entre les traverses du cadre dormant, et du bas du vantail a son haut
    s_charniere = (vantail.charniere[0] - debut[0]) * u[0] + (vantail.charniere[1] - debut[1]) * u[1]  # positions (px) le long de la fenetre, depuis son debut
    s_autre = (vantail.autre[0] - debut[0]) * u[0] + (vantail.autre[1] - debut[1]) * u[1]
    fixe = longueur - abs(s_autre - s_charniere) > TOLERANCE_M * echelle  # une partie fixe reste entre le vantail et le bout de la fenetre

    def dormant(s0: float, s1: float, z0: float, z1: float) -> list[Face]:
        return pave_oriente(debut, u, n, s0, s1, -profondeur / 2, profondeur / 2, z0, z1)

    cadre_dormant = cadre_rectangle(dormant, 0.0, longueur, allege, linteau, cadre)
    objets = []
    if fixe:
        cadre_dormant += dormant(s_autre - cadre / 2, s_autre + cadre / 2, bas, haut)  # meneau, au bord du vantail
        sens = 1 if s_autre > s_charniere else -1  # de la charniere vers l'autre bord du vantail, donc vers la partie fixe
        s0, s1 = sorted((s_autre + sens * cadre / 2, longueur - cadre if sens > 0 else cadre))  # du meneau au montant du bout
        objets.append(Objet(f"vitre_{numero}", "verre", pave_oriente(debut, u, n, s0, s1, -vitre, vitre, bas, haut)))
    # le vantail : u_v le long du vantail ferme (de la charniere vers l'autre bord), n_v a angle droit vers la piece ; t part de l'axe du mur
    r, u_v, _ = repere_segment(vantail.charniere, vantail.autre)
    n_v = ((vantail.bout[0] - vantail.charniere[0]) / r, (vantail.bout[1] - vantail.charniere[1]) / r)
    p0 = (vantail.charniere[0] + u_v[0] * cadre, vantail.charniere[1] + u_v[1] * cadre)
    t0 = profondeur / 2  # le vantail commence au bord du cadre dormant
    epaisseur = EPAISSEUR_VANTAIL_M * echelle
    p_ferme = (p0[0] - n_v[0] * epaisseur / 2, p0[1] - n_v[1] * epaisseur / 2)  # ferme : l'epaisseur le long de n_v, centree sur l'axe du mur
    return [Objet(f"dormant_{numero}", "menuiserie", cadre_dormant), *objets,
            *vantail_vitre(plan, f"vantail_{numero}", p0, u_v, n_v, epaisseur, t0, r, bas, haut),
            *vantail_vitre(plan, f"vantail_{numero}", p_ferme, n_v, u_v, epaisseur, 0.0, r - 2 * cadre, bas, haut, ferme=True)]


def vantail_vitre(plan: Plan, nom: str, origine: tuple[float, float], u: tuple[float, float], n: tuple[float, float], epaisseur: float,
                  t0: float, t1: float, bas: float, haut: float, ferme: bool = False) -> list[Objet]:
    """Un vantail vitre ouvert, dans le repere du dessin d'origine `origine` (px) et de vecteurs unitaires u (son epaisseur, de 0 a `epaisseur` px) et n (sa
    largeur, de t0 a t1 px), de bas a haut (m) : son cadre de menuiserie (objet `nom` : deux montants et deux traverses de CADRE_M) et sa vitre au milieu de
    l'epaisseur (objet `<nom>_vitre`). ferme : le vantail ferme, objets `<nom>_ferme` et `<nom>_vitre_ferme` (au script de rendu de choisir l'etat a montrer)."""
    cadre, vitre = CADRE_M * plan.S, EPAISSEUR_VITRE_M * plan.S

    def barre(t_a: float, t_b: float, z0: float, z1: float) -> list[Face]:
        return pave_oriente(origine, u, n, 0.0, epaisseur, t_a, t_b, z0, z1)

    verre = pave_oriente(origine, u, n, (epaisseur - vitre) / 2, (epaisseur + vitre) / 2, t0 + cadre, t1 - cadre, bas + CADRE_M, haut - CADRE_M)
    suffixe = "_ferme" if ferme else ""
    return [Objet(f"{nom}{suffixe}", "menuiserie", cadre_rectangle(barre, t0, t1, bas, haut, cadre)), Objet(f"{nom}_vitre{suffixe}", "verre", verre)]


def chambranle(plan: Plan, opaque: BaseGeometry, numero: str, debut: Pt, fin: Pt, linteau: float) -> Objet:
    """Le chambranle plat de la porte `numero` (objet `chambranle_<numero>`, materiau menuiserie) sur chaque face de son mur qui donne dans le logement (la porte
    d'entree n'en a pas sur le palier) : deux montants de LARGEUR_CHAMBRANLE_M contre les tableaux, du sol a LARGEUR_CHAMBRANLE_M au-dessus du linteau, et une
    traverse entre eux au-dessus du linteau, de EPAISSEUR_CHAMBRANLE_M depuis la face du mur. L'epaisseur du mur dans l'ouverture reste nue."""
    longueur, u, n = repere_segment(debut, fin)  # le meme n que faces_du_mur
    largeur, epaisseur = LARGEUR_CHAMBRANLE_M * plan.S, EPAISSEUR_CHAMBRANLE_M * plan.S
    haut = linteau + LARGEUR_CHAMBRANLE_M
    lot = Polygon(plan.contour)
    milieu = ((debut[0] + fin[0]) / 2, (debut[1] + fin[1]) / 2)
    faces = []
    for face, sens in zip(faces_du_mur(opaque, debut, fin), (-1, 1), strict=True):
        dehors = face + sens * epaisseur  # le devant du chambranle
        if not lot.contains(Point(milieu[0] + n[0] * dehors, milieu[1] + n[1] * dehors)):
            continue
        t0, t1 = sorted((face, dehors))
        faces += pave_oriente(debut, u, n, -largeur, 0.0, t0, t1, 0.0, haut) + pave_oriente(debut, u, n, longueur, longueur + largeur, t0, t1, 0.0, haut)
        faces += pave_oriente(debut, u, n, 0.0, longueur, t0, t1, linteau, haut)
    return Objet(f"chambranle_{numero}", "menuiserie", faces)


def portes_vitrees(plan: Plan) -> set[str]:
    """Les numeros des portes fixes vitrees : vantaux vitres, sans chambranle."""
    return {p.numero for p in plan.portes_fixes if p.vitree}


def vantail_porte(plan: Plan, b: Battant, allege: float, linteau: float) -> list[Objet]:
    """Le vantail de la porte a battant `b`, grand ouvert comme sur le plan (a angle droit du mur, vers b.ouvre), de l'axe du mur a sa largeur, contre le
    tableau de la charniere et de JEU_PORTE_M au-dessus de l'allege a JEU_PORTE_M sous le linteau, a JEU_PORTE_M pres : un panneau plein de
    EPAISSEUR_VANTAIL_PORTE_M (objet `vantail_<id>`, materiau menuiserie), sauf ceux d'une porte vitree (voir vantail_vitre). Chaque porte a aussi
    son vantail ferme (objet `vantail_<id>_ferme`), dans la baie, de l'axe du mur vers le cote ou elle s'ouvre : le script de rendu le cache, sauf dans
    une vue qui demande la porte fermee (au script de rendu de choisir), ou il cache le vantail ouvert."""
    r, u, _ = repere_segment(b.charniere, b.autre)  # u : le long du mur, de la charniere vers l'autre montant
    bout = bout_battant(b.charniere, b.autre, b.ouvre)
    n = ((bout[0] - b.charniere[0]) / r, (bout[1] - b.charniere[1]) / r)  # le long du vantail ouvert
    jeu, epaisseur = JEU_PORTE_M * plan.S, EPAISSEUR_VANTAIL_PORTE_M * plan.S
    bas, haut = allege + JEU_PORTE_M, linteau - JEU_PORTE_M
    if b.numero in portes_vitrees(plan):
        return (vantail_vitre(plan, f"vantail_{b.id}", (b.charniere[0] + u[0] * jeu, b.charniere[1] + u[1] * jeu), u, n, epaisseur, 0.0, r, bas, haut)
                + vantail_vitre(plan, f"vantail_{b.id}", b.charniere, n, u, epaisseur, jeu, r - jeu, bas, haut, ferme=True))
    return [Objet(f"vantail_{b.id}", "menuiserie", pave_oriente(b.charniere, u, n, jeu, jeu + epaisseur, 0.0, r, bas, haut)),
            Objet(f"vantail_{b.id}_ferme", "menuiserie", pave_oriente(b.charniere, u, n, jeu, r - jeu, 0.0, epaisseur, bas, haut))]


def plinthes(plan: Plan, opaque: BaseGeometry, hauteurs: dict[str, tuple[float, float]], carrelage: BaseGeometry) -> list[Objet]:
    """Les plinthes : une bande de EPAISSEUR_PLINTHE_M sur le sol du logement le long des faces des murs pleins (`opaque`, voir murs_opaques : pas le long d'une
    verriere vitree du sol au plafond), de 0 a HAUTEUR_PLINTHE_M, coupee aux ouvertures plus basses que la plinthe (`hauteurs` : numero -> (allege, linteau))
    et a leurs chambranles. Elle passe derriere les meubles. Deux objets : `plinthes` (menuiserie) et `plinthes_carrelage` (materiau sol_carrelage, la
    couleur du carrelage) dans `carrelage`, les zones carrelees."""
    sol = Polygon(plan.contour).difference(plan.murs_pleins())
    bande = sol.intersection(opaque.buffer(EPAISSEUR_PLINTHE_M * plan.S, join_style="mitre"))
    demi = plan.te / 2 + (MARGE_OUVERTURE_M + EPAISSEUR_PLINTHE_M) * plan.S  # au-dela de la plinthe du mur le plus epais
    coupes = []
    for numero, debut, fin in plan.menuiseries():
        if hauteurs[numero][0] < HAUTEUR_PLINTHE_M:
            allonge = 1 + 2 * LARGEUR_CHAMBRANLE_M * plan.S / math.dist(debut, fin)  # l'ouverture et un chambranle de chaque cote
            coupes.append(scale(LineString([debut, fin]), allonge, allonge).buffer(demi, cap_style="flat"))
    bande = bande.difference(unary_union(coupes))
    return [Objet("plinthes", "menuiserie", extruder(bande.difference(carrelage), 0.0, HAUTEUR_PLINTHE_M)),
            Objet("plinthes_carrelage", "sol_carrelage", extruder(bande.intersection(carrelage), 0.0, HAUTEUR_PLINTHE_M))]


def murs_opaques(plan: Plan) -> BaseGeometry:
    """Les murs pleins (px) : le beton, les cloisons et les verrieres qui ont une bande vitree (pleines sous la bande), sans les autres verrieres
    (vitrees du sol au plafond, elles sont des objets de verre a part). Les bandes vitrees sont des ouvertures (voir bandes_vitrees)."""
    return unary_union([plan.beton()] + [surface for mur, surface in plan.surfaces_cloisons()
                                         if mur is None or mur.genre != "verriere" or mur.numero in plan.bandes_vitrees])


def bandes_vitrees(plan: Plan, plafond_m: float) -> list[tuple[Ouverture, BaseGeometry]]:
    """La bande vitree de chaque mur de la cle bandes_vitrees : l'ouverture, du bas de la bande au plafond, sur la partie du mur qu'aucun autre mur ne
    couvre (un coin partage reste plein, comme un montant), et sa vitre (px), dans l'axe du mur."""
    res = []
    beton, surfaces = plan.beton(), plan.surfaces_cloisons()
    for mur in plan.cloisons + plan.verrieres:
        if mur.numero not in plan.bandes_vitrees:
            continue
        autres = unary_union([beton] + [s for m, s in surfaces if m is not mur])
        # comme une ouverture de menuiserie, l'emprise depasse les faces du mur : coupe nette
        emprise = mur.axe().buffer(mur.epaisseur / 2 + MARGE_OUVERTURE_M * plan.S, cap_style="flat").difference(autres)
        vitre = mur.axe().buffer(EPAISSEUR_VITRE_M * plan.S, cap_style="flat").intersection(emprise)
        res.append(((mur.numero, emprise, plan.bandes_vitrees[mur.numero], plafond_m), vitre))
    return res


def cadre_verriere(plan: Plan, mur: Mur, bas: float, haut: float, vitre: BaseGeometry) -> Objet:
    """Le cadre en acier noir (objet `cadre_<numero>`, materiau noir) de la bande vitree de `vitre` (px, voir bandes_vitrees), de `bas` a `haut` (m) sur la verriere `mur` : des profils
    de PROFIL_VERRIERE_M de face et PROFONDEUR_VERRIERE_M de profondeur, centres sur l'axe du mur, sur la longueur de la vitre (sa projection sur l'axe) : un montant a chaque bout,
    une traverse en bas (a 1 mm au-dessus du bas de la bande) et une en haut (a 1 mm sous le haut) entre eux, et des meneaux entre les traverses qui partagent la longueur en
    max(1, round(longueur / TRAVEE_VERRIERE_M)) travees egales. Pas de traverse intermediaire."""
    debut = (mur.x1, mur.y1)
    _, u, n = repere_segment(debut, (mur.x2, mur.y2))
    s = [(x - debut[0]) * u[0] + (y - debut[1]) * u[1] for p in get_parts(vitre) for x, y in p.exterior.coords]
    s0, s1 = min(s), max(s)
    profil, demi = PROFIL_VERRIERE_M * plan.S, PROFONDEUR_VERRIERE_M * plan.S / 2
    z0, z1 = bas + 0.001, haut - 0.001

    def barre(a: float, b: float, za: float, zb: float) -> list[Face]:
        return pave_oriente(debut, u, n, a, b, -demi, demi, za, zb)

    travees = max(1, round((s1 - s0) / plan.S / TRAVEE_VERRIERE_M))
    faces = barre(s0, s0 + profil, z0, z1) + barre(s1 - profil, s1, z0, z1)  # les montants
    faces += barre(s0 + profil, s1 - profil, z0, z0 + PROFIL_VERRIERE_M) + barre(s0 + profil, s1 - profil, z1 - PROFIL_VERRIERE_M, z1)  # les traverses
    for i in range(1, travees):
        milieu = s0 + (s1 - s0) * i / travees
        faces += barre(milieu - profil / 2, milieu + profil / 2, z0 + PROFIL_VERRIERE_M, z1 - PROFIL_VERRIERE_M)
    return Objet(f"cadre_{mur.numero}", "noir", faces)


def cadres_verrieres(plan: Plan, bandes: list[tuple[Ouverture, BaseGeometry]]) -> list[Objet]:
    """Les cadres noirs (voir cadre_verriere) des verrieres du plan dont la bande vitree est dans `bandes` (voir bandes_vitrees) ; les bandes des cloisons n'ont pas de cadre."""
    verrieres = {mur.numero: mur for mur in plan.verrieres}
    return [cadre_verriere(plan, verrieres[numero], bas, haut, vitre) for (numero, _, bas, haut), vitre in bandes if numero in verrieres]


def faces_sol(geometrie_px: BaseGeometry) -> list[Face]:
    """Les faces d'un sol a la hauteur 0, tournees vers le haut."""
    return [face for p in polygones(geometrie_px) for face in dessus(p, 0.0)]


class ReglagesMaquette(NamedTuple):
    """Ce que la maquette lit des cles du JSON du plan en plus du Plan (reglages_maquette)."""
    plafond_m: float  # cle hauteur_plafond_m
    sols_carrelage: list[str]  # cle du meme nom : zones au sol carrele
    plafonds_peints: dict[str, str]  # cle du meme nom : zone -> materiau de son plafond
    revetements: list[dict]  # cle revetements_muraux
    hauteurs_electricite: dict[str, float]  # cle du meme nom
    appliques_verticales: dict[str, float]  # cle du meme nom
    spots_maquette: list[str]  # cle du meme nom
    conduits_maquette: list[dict]  # cle du meme nom
    bouches_sous_plafond_m: dict[str, float]  # cle du meme nom
    tableau_electrique: dict[str, float]  # cle du meme nom, completee par TABLEAU_ELECTRIQUE
    couleurs: dict[str, tuple[float, float, float]]  # palette : tous les materiaux permis et leur couleur


def palette(couleurs: dict[str, str]) -> dict[str, tuple[float, float, float]]:
    """MATERIAUX, complete ou change par la cle couleurs du JSON : nom de materiau -> "#rrvvbb" (sRGB, la couleur vue a l'ecran), convertie en lineaire. Une autre ecriture arrete le programme."""
    def lineaire(octet: int) -> float:
        c = octet / 255
        return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4

    res = dict(MATERIAUX)
    for nom, couleur in couleurs.items():
        if not COULEUR.fullmatch(couleur):
            raise SystemExit(f"couleurs : {couleur!r} de {nom} n'est pas une couleur (attendu #rrvvbb, par exemple #7a7a7a)")
        r, v, b = (lineaire(int(couleur[i:i + 2], 16)) for i in (1, 3, 5))
        res[nom] = (r, v, b)
    return res


def reglages_maquette(donnees: dict) -> ReglagesMaquette:
    """Les reglages de la maquette lus dans les donnees d'un plan (charger) ; une cle absente, sauf hauteur_plafond_m, donne une liste ou un dictionnaire vide."""
    return ReglagesMaquette(donnees["hauteur_plafond_m"], donnees.get("sols_carrelage", []), donnees.get("plafonds_peints", {}), donnees.get("revetements_muraux", []), donnees.get("hauteurs_electricite", {}),
                            donnees.get("appliques_verticales", {}), donnees.get("spots_maquette", []), donnees.get("conduits_maquette", []), donnees.get("bouches_sous_plafond_m", {}),
                            {**TABLEAU_ELECTRIQUE, **donnees.get("tableau_electrique", {})}, palette(donnees.get("couleurs", {})))


def objets_maquette(plan: Plan, hauteurs: dict[str, tuple[float, float]], reglages: ReglagesMaquette, textures: Path) -> list[Objet]:
    """Les objets de la maquette, dans un ordre fixe : les murs (un seul objet), les memes murs coupes a COUPE_M sans leur dessus (`murs_coupe`) et ce dessus
    (`coupe`, fonce), pour la vue en coupe (le script de rendu ne les montre que la), le plafond (une dalle de EPAISSEUR_PLAFOND_M sur tout le logement, murs du contour
    compris, du plafond vers le haut), une couche de peinture de EPAISSEUR_PEINTURE_PLAFOND_M dessous par zone de `plafonds_peints` (objet `plafond_<zone>`), les revetements muraux (cle revetements_muraux, voir revetement_mural),
    les vitres (fenetres, puis verrieres sans bande vitree, puis bandes vitrees, voir bandes_vitrees ; une fenetre a vantail donne son cadre, sa vitre fixe et son vantail, voir fenetre_a_vantail), les cadres noirs des verrieres a bande vitree (objet `cadre_<numero>`, materiau noir, voir cadres_verrieres), les coffres de volets roulants (objet `coffre_<numero>`, materiau menuiserie : l'emprise de Plan.coffres_volets(), du linteau de l'ouverture a la hauteur de la cle coffres_volets au-dessus), les poutres (objet `poutre_<rang>`, materiau mur : l'emprise de Plan.emprises_poutres() sans les murs, du dessous de la poutre au plafond),
    les sols dans l'ordre de Plan.zones()
    (materiau sol_carrelage pour les zones de `sols_carrelage`, sol_parquet sinon), les seuils (objet `seuil_<numero>` : le sol de l'emprise d'une ouverture
    d'allege 0 dans le mur, que les sols des pieces ne couvrent pas ; sol_carrelage si l'ouverture touche une zone de `sols_carrelage`, sol_parquet sinon), les plans de travail (materiau `plan_de_travail`) et les equipements (materiau `equipement`), ou celui de
    leur champ `materiau`, le mobilier (materiau meuble, ou celui de leur champ `materiau`) ; un equipement ou un meuble de champ `forme` "bibliotheque" donne plusieurs objets (voir bibliotheque), "lit" un couchage, une tete de lit
    et son linge (voir lit), "dressing" un meuble creux a portes et tiroirs, ferme et ouvert, ses poignees, ses tringles et ses vetements (voir dressing), "baignoire" une baignoire creusee, son robinet et sa colonne de douche (voir baignoire), "vasque" une vasque a poser et son robinet (voir vasque), "wc" un WC a reservoir (voir wc), "canape" et "fauteuil" un dossier, des accoudoirs et des coussins (voir siege), "table" un plateau sur un pied dans chaque coin (voir table), "chaise" une assise sur 4 pieds, un repose-pieds et un dossier (voir chaise), "piano" un piano numerique et son clavier (voir piano), "chaussures" un meuble a abattants (voir chaussures), "cuisine" (un plan de travail) un plateau en bois, un caisson, des facades a cadre et leurs poignees (voir cuisine), "evier" un evier creuse et son mitigeur (voir evier), "meuble_haut" un meuble vitre avec sa vaisselle (voir meuble_haut), "colonne" une colonne a portes empilees (voir colonne), "four" une porte de four et sa poignee (voir four), "seche_serviette" un seche-serviette en echelle (voir seche_serviette), une boite sinon ; puis les radiateurs (voir radiateur) et les plaques des prises et interrupteurs (voir plaques_electriques,
    `hauteurs_electricite` : cle du meme nom), le tableau electrique (voir tableaux_electriques), les plafonniers (voir plafonniers), les spots de `spots_maquette` (voir spots), les conduits de `conduits_maquette` (conduit, ventilateur et bouche, voir conduits), les bouches d'aeration (voir bouches_aeration, `bouches_sous_plafond_m` : cle du meme nom), les appliques (voir appliques), les plinthes (voir plinthes), le chambranle de chaque porte sauf la
    porte vitree (voir chambranle) et le vantail de chaque porte a battant, les portes fixes d'abord (voir vantail_porte). Un plan de travail, un equipement ou un meuble sans `hauteur_m`, un `materiau` absent de la palette (cle couleurs, voir palette), une autre `forme`,
    une zone de `sols_carrelage` ou de `plafonds_peints` inconnue du plan ou un identifiant de `hauteurs_electricite` qui n'est ni une prise ni un interrupteur ou un identifiant de `spots_maquette` qui n'est pas un spot
    ou un conduit de `conduits_maquette` mal dimensionne (voir conduits) ou une cle `bouches_sous_plafond_m` qui ne donne pas exactement les bouches du plan arrete le programme.
    `reglages` : voir ReglagesMaquette. `textures` : le dossier des images des revetements muraux."""
    plafond_m, sols_carrelage = reglages.plafond_m, reglages.sols_carrelage
    for cle_json, cles in (("sols_carrelage", sols_carrelage), ("plafonds_peints", reglages.plafonds_peints)):
        inconnues = sorted(set(cles) - set(plan.zones()))
        if inconnues:
            raise SystemExit(f"{cle_json} : zone inconnue du plan : {', '.join(inconnues)} (zones : {', '.join(plan.zones())})")
    formes = [f"{e['id']} ({e['forme']})" for e in plan.plans_de_travail + plan.equipements + plan.mobilier if "forme" in e and e["forme"] not in FORMES]
    if formes:
        raise SystemExit(f"forme inconnue : {', '.join(formes)} (formes : {', '.join(FORMES)})")
    boites = [(e, e.get("materiau", "plan_de_travail")) for e in plan.plans_de_travail] + [(e, e.get("materiau", "equipement")) for e in plan.equipements]
    boites += [(e, e.get("materiau", "meuble")) for e in plan.mobilier]
    sans_hauteur = [e["id"] for e, _ in boites if "hauteur_m" not in e]
    if sans_hauteur:
        raise SystemExit(f"objet sans hauteur_m : {', '.join(sans_hauteur)}")
    materiau_inconnu = [f"{e['id']} ({materiau})" for e, materiau in boites if materiau not in reglages.couleurs]
    materiau_inconnu += [f"revetement_{r['piece']}_{r['mur']} ({r['materiau']})" for r in reglages.revetements if "materiau" in r and r["materiau"] not in reglages.couleurs]
    materiau_inconnu += [f"plafond_{cle} ({materiau})" for cle, materiau in reglages.plafonds_peints.items() if materiau not in reglages.couleurs]
    if materiau_inconnu:
        raise SystemExit(f"materiau inconnu : {', '.join(materiau_inconnu)} (materiaux : {', '.join(reglages.couleurs)})")
    opaque = murs_opaques(plan)
    bandes = bandes_vitrees(plan, plafond_m)
    emprises = ouvertures(plan, hauteurs) + [ouverture for ouverture, _ in bandes]
    objets = [Objet("murs", "mur", faces_murs(tranches(opaque, emprises, plafond_m)))]
    # les murs coupes a COUPE_M : les memes tranches arretees a cette hauteur ; leur dessus (les faces a COUPE_M) est un objet fonce a part
    coupes, dessus_coupe = [], []
    for face in faces_murs(tranches(opaque, emprises, COUPE_M)):
        (dessus_coupe if all(z == COUPE_M for *_, z in face) else coupes).append(face)
    objets += [Objet("murs_coupe", "mur", coupes), Objet("coupe", "coupe", dessus_coupe)]
    lot = unary_union([Polygon(plan.contour), plan.contour_beton()])  # le logement et ses murs exterieurs, comme pour la surface de la terrasse
    objets.append(Objet("plafond", "plafond", extruder(lot, plafond_m, plafond_m + EPAISSEUR_PLAFOND_M)))
    objets += [Objet(f"plafond_{cle}", materiau, extruder(plan.zones()[cle], plafond_m - EPAISSEUR_PEINTURE_PLAFOND_M, plafond_m)) for cle, materiau in reglages.plafonds_peints.items()]
    objets += [revetement_mural(plan, revetement, reglages.revetements, emprises, plafond_m, textures) for revetement in reglages.revetements]
    vantaux = {v.numero: v for v in plan.vantaux_fenetres()}
    for numero, debut, fin in plan.menuiseries():
        if numero.startswith("F"):
            allege, linteau = hauteurs[numero]
            if numero in vantaux:
                objets += fenetre_a_vantail(plan, vantaux[numero], debut, fin, allege, linteau)
            else:
                objets.append(Objet(f"vitre_{numero}", "verre", extruder(LineString([debut, fin]).buffer(EPAISSEUR_VITRE_M * plan.S, cap_style="flat"), allege, linteau)))
    objets += [Objet(f"verriere_{mur.numero or rang}", "verre_interieur", extruder(mur.surface(), 0.0, plafond_m)) for rang, mur in enumerate(plan.verrieres, start=1)
               if mur.numero not in plan.bandes_vitrees]
    objets += [Objet(f"vitrage_{numero}", "verre_interieur", extruder(vitre, bas, haut)) for (numero, _, bas, haut), vitre in bandes]
    objets += cadres_verrieres(plan, bandes)
    objets += [Objet(f"coffre_{numero}", "menuiserie", extruder(emprise, hauteurs[numero][1], hauteurs[numero][1] + plan.coffres["hauteur_m"]))
               for numero, emprise in plan.coffres_volets()]
    objets += [Objet(f"poutre_{rang}", "mur", extruder(emprise.difference(opaque), plafond_m - retombee_m, plafond_m))
               for rang, (emprise, retombee_m) in enumerate(plan.emprises_poutres(), start=1)]
    zones = plan.zones()
    objets += [Objet(f"sol_{cle}", "sol_carrelage" if cle in sols_carrelage else "sol_parquet", faces_sol(zone)) for cle, zone in zones.items()]
    # les sols des pieces s'arretent aux murs : un sol dans le seuil de chaque ouverture qui part du sol (allege 0), de ce que les sols ne couvrent pas
    sols = unary_union(list(zones.values()))
    carrelage = unary_union([zones[cle] for cle in sols_carrelage])
    for numero, emprise, allege, _ in emprises:
        if allege != 0.0:
            continue
        faces = faces_sol(emprise.intersection(opaque).difference(sols))
        if faces:
            carreles = emprise.intersection(carrelage).area > AIRE_MIN_M2 * plan.S ** 2  # aire en px2 : l'ouverture touche une zone carrelee
            objets.append(Objet(f"seuil_{numero}", "sol_carrelage" if carreles else "sol_parquet", faces))
    for e, materiau in boites:
        if "forme" in e:
            objets += FORMES[e["forme"]](e, plan, plafond_m)
        else:
            objets.append(Objet(e["id"], materiau, extruder(Polygon(e["polygone"]), *etage(e))))
    objets += [radiateur(e, plan) for e in plan.radiateurs]
    objets += plaques_electriques(plan, reglages.hauteurs_electricite)
    objets += tableaux_electriques(plan, reglages.tableau_electrique)
    objets += plafonniers(plan, plafond_m)
    objets += spots(plan, plafond_m, reglages.spots_maquette)
    objets += conduits(plafond_m, reglages.conduits_maquette)
    objets += bouches_aeration(plan, plafond_m, reglages.bouches_sous_plafond_m)
    objets += appliques(plan, reglages.appliques_verticales)
    objets += plinthes(plan, opaque, hauteurs, carrelage)
    objets += [chambranle(plan, opaque, numero, debut, fin, hauteurs[numero][1]) for numero, debut, fin in plan.menuiseries()
               if numero.startswith("D") and numero not in portes_vitrees(plan)]
    for b in plan.battants_base() + plan.battants:  # la porte coulissante, grande ouverte, est dans sa cloison : pas de vantail
        objets += vantail_porte(plan, b, *hauteurs[b.numero])
    return objets


def texte_obj(objets: list[Objet], nom_mtl: str) -> str:
    """Le fichier OBJ : un objet par bloc (o, usemtl, sommets, faces), les indices de sommets etant globaux (a partir de 1) ; un sommet n'est ecrit qu'une fois par objet.
    Un objet avec une texture ecrit aussi une coordonnee d'image (vt u v) par sommet, dans le meme ordre, et ses faces en `f sommet/vt`."""
    lignes = [
        "# Maquette 3D du plan futur, generee par plan_logement : ne pas editer, regenerer avec la commande maquette.",
        "# Unites : metres. Convention Y vers le haut : v x z -n (x vers l'est, n vers le nord, z en haut).",
        f"mtllib {nom_mtl}",
    ]
    depart, depart_vt = 1, 1
    for objet in objets:
        indices: dict[Point3D, int] = {}
        faces = []
        for face in objet.faces:
            sommets = [(round(x, DECIMALES) + 0.0, round(n, DECIMALES) + 0.0, round(z, DECIMALES) + 0.0) for x, n, z in face]
            for sommet in sommets:
                indices.setdefault(sommet, depart + len(indices))
            faces.append([indices[sommet] for sommet in sommets])
        lignes += [f"o {objet.nom}", f"usemtl {objet.materiau}"]
        lignes += [f"v {x:.{DECIMALES}f} {z:.{DECIMALES}f} {-n + 0.0:.{DECIMALES}f}" for x, n, z in indices]
        t = objet.texture
        if t is None:
            lignes += ["f " + " ".join(str(i) for i in face) for face in faces]
        else:
            (ox, on), (dx, dn) = t.origine, t.direction
            lignes += [f"vt {((x - ox) * dx + (n - on) * dn) / t.largeur_m + 0.0:.{DECIMALES}f} {z / t.hauteur_m + 0.0:.{DECIMALES}f}" for x, n, z in indices]
            lignes += ["f " + " ".join(f"{i}/{i - depart + depart_vt}" for i in face) for face in faces]
            depart_vt += len(indices)
        depart += len(indices)
    return "\n".join(lignes) + "\n"


def texte_mtl(objets: list[Objet], couleurs: dict[str, tuple[float, float, float]]) -> str:
    """Le fichier MTL : les materiaux utilises par les objets, dans l'ordre d'apparition ; ceux de `couleurs` (palette) par leur couleur, celui d'un objet avec une
    texture par son image (map_Kd, chemin vu de plans/), sur un blanc qui ne la teinte pas. Un materiau sans couleur (le champ `linge` ou `tete` d'un lit) arrete le programme."""
    lignes = []
    images = {objet.materiau: objet.texture.image for objet in objets if objet.texture is not None}
    for nom in dict.fromkeys(objet.materiau for objet in objets):
        if nom in images:
            lignes += [f"newmtl {nom}", "Kd 1.0000 1.0000 1.0000", f"map_Kd {DOSSIER_TEXTURES_MTL}/{images[nom]}"]
            continue
        if nom not in couleurs:
            raise SystemExit(f"materiau inconnu : {nom} (materiaux : {', '.join(couleurs)})")
        lignes += [f"newmtl {nom}", "Kd " + " ".join(f"{c:.4f}" for c in couleurs[nom])]
    return "\n".join(lignes) + "\n"


def ecrire_maquette(plan: Plan, hauteurs: dict[str, tuple[float, float]], reglages: ReglagesMaquette, textures: Path, sortie_obj: Path) -> int:
    """Ecrit `sortie_obj` et le MTL de meme nom a cote ; rend le nombre d'objets de la maquette (`reglages`, `textures` : voir objets_maquette)."""
    objets = objets_maquette(plan, hauteurs, reglages, textures)
    mtl = texte_mtl(objets, reglages.couleurs)
    sortie_obj.write_text(texte_obj(objets, sortie_obj.with_suffix(".mtl").name), encoding="utf-8", newline="\n")
    sortie_obj.with_suffix(".mtl").write_text(mtl, encoding="utf-8", newline="\n")
    return len(objets)
