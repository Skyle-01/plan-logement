"""Controles du plan : avertit (sans corriger) quand un meuble, un battant ou un couloir ne convient pas."""
import math
import re

from shapely import get_parts
from shapely.geometry import Point, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import nearest_points, unary_union

from plan_logement.modele.plan import (
    TOLERANCE_M,
    TOLERANCE_PX,
    Plan,
    Pt,
    arc_balaye,
    au_cm_pres,
    avec_bouts_carres,
    balayage,
    etage,
    segment_libre,
    sol_libre,
)

SEUIL_PX2 = 0.1  # px2 : sous ce seuil, un recouvrement est un arrondi (un long meuble collé à un faux mur de 0,001 px d'épaisseur en fait 0,05)
CONTACT_M = 0.0005  # sous un demi-millimetre, un objet touche un mur ou un autre objet (les coordonnees sont a 0,1 mm)
FACE_M = 0.001  # un symbole electrique est sur la face d'un mur a 1 mm pres : les coordonnees sont a 0,1 mm, et un point saisi sur un mur en biais tombe jusqu'a 0,35 mm dans le mur
JEU_MAX_M = 0.05  # entre le contact et 5 cm, un ecart n'est ni un objet colle ni un passage : il est signale
TOLERANCE_TAILLE_M = 0.001  # ecart tolere entre un cote du polygone et la taille nominale
TAILLE_NOMINALE = re.compile(r"(\d+(?:,\d+)?) x (\d+(?:,\d+)?)$")  # fin du texte "dimensions" d'un objet, en cm : "160 x 200", "four 60 x 60", "62,5 x 10"


def zone_degagement(points: list, cote: int, profondeur: float) -> Polygon:
    """Rectangle d'espace libre devant le cote `cote` d'un polygone (du point `cote` au suivant), du cote oppose au centre ; profondeur en px."""
    (x1, y1), (x2, y2) = points[cote], points[(cote + 1) % len(points)]
    longueur = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5
    nx, ny = (y2 - y1) / longueur, (x1 - x2) / longueur
    centre = Polygon(points).centroid
    if (centre.x - x1) * nx + (centre.y - y1) * ny > 0:
        nx, ny = -nx, -ny
    return Polygon([(x1, y1), (x2, y2), (x2 + nx * profondeur, y2 + ny * profondeur), (x1 + nx * profondeur, y1 + ny * profondeur)])


def murs_quittes(plan: Plan) -> list[str]:
    """Messages ATTENTION pour ce qui doit rester contre un mur et n'y est plus : un symbole electrique (sauf un spot ou un symbole dans un plan de travail)
    a plus de FACE_M de la face d'un mur plein, un radiateur a JEU_MAX_M ou plus de tout mur (en dessous, le message de petit ecart de ecarts_et_tailles existe deja)."""
    lignes: list[str] = []
    murs = plan.murs_pleins()
    faces = murs.boundary
    plans_de_travail = unary_union([Polygon(p["polygone"]) for p in plan.plans_de_travail])
    for s in plan.electricite:
        # un spot est au plafond ; un symbole dans un plan de travail (un ilot) est au sol dessous ou au plafond dessus
        if s.genre == "spot" or plans_de_travail.contains(Point(s.x, s.y)):
            continue
        ecart = Point(s.x, s.y).distance(faces) / plan.S
        if ecart > FACE_M:
            lignes.append(f"ATTENTION : le symbole electrique {s.genre} {s.id} est a {ecart * 1000:.0f} mm de la face d'un mur")
    for r in plan.radiateurs:
        ecart = Polygon(r["polygone"]).distance(murs) / plan.S
        if ecart >= JEU_MAX_M:
            lignes.append(f"ATTENTION : le radiateur {r['id']} est a {ecart * 100:.0f} cm du mur le plus proche")
    return lignes


def dimension_m(cm: str) -> float:
    """Une taille en cm du texte "dimensions" (virgule decimale, "62,5"), en metres."""
    return float(cm.replace(",", ".")) / 100


def l_un_sur_l_autre(etages: dict[str, tuple[float, float]], a: str, b: str) -> bool:
    """Vrai si l'un des objets `a` et `b` est tout entier au-dessus de l'autre, d'apres `etages` (dessous et dessus en m par id ; un objet sans hauteur n'y est pas)."""
    return a in etages and b in etages and (etages[a][0] >= etages[b][1] or etages[b][0] >= etages[a][1])


def ecarts_et_tailles(plan: Plan, murs: BaseGeometry, objets: dict[str, Polygon], etages: dict[str, tuple[float, float]]) -> list[str]:
    """Messages ATTENTION pour un objet de `objets` (equipement, meuble, radiateur, plan de travail) pose a un petit ecart (entre CONTACT_M et JEU_MAX_M)
    d'un mur ou d'un autre objet, sauf si un mur les separe ou si l'un est tout entier au-dessus de l'autre (`etages`, voir l_un_sur_l_autre), et pour un equipement, un meuble ou un radiateur dont un cote du polygone ne fait pas
    chaque dimension de sa taille nominale (texte "dimensions")."""
    lignes: list[str] = []
    noms = list(objets)
    for i, a in enumerate(noms):
        ecart = objets[a].distance(murs) / plan.S
        if CONTACT_M < ecart < JEU_MAX_M:
            lignes.append(f"ATTENTION : l'equipement {a} est a {ecart * 1000:.0f} mm d'un mur (ni colle, ni a plus de {JEU_MAX_M * 100:.0f} cm)")
        for b in noms[i + 1:]:
            ecart = objets[a].distance(objets[b]) / plan.S
            if CONTACT_M < ecart < JEU_MAX_M and not l_un_sur_l_autre(etages, a, b):
                pa, pb = nearest_points(objets[a], objets[b])
                if not murs.contains(Point((pa.x + pb.x) / 2, (pa.y + pb.y) / 2)):  # deux objets de part et d'autre d'un mur fin ne sont pas voisins
                    lignes.append(f"ATTENTION : les equipements {a} et {b} sont a {ecart * 1000:.0f} mm l'un de l'autre (ni colles, ni a plus de {JEU_MAX_M * 100:.0f} cm)")
    for e in plan.objets_poses():
        taille = TAILLE_NOMINALE.search(e["dimensions"])
        if taille is None:
            continue
        points = e["polygone"]
        cotes_m = [math.dist(points[k], points[(k + 1) % len(points)]) / plan.S for k in range(len(points))]
        dimensions = [dimension_m(cm) for cm in taille.groups()]
        sans_cote = [d for d in dimensions if all(abs(c - d) > TOLERANCE_TAILLE_M for c in cotes_m)]  # dimensions qu'aucun cote ne fait
        if sans_cote:
            lignes.append(f"ATTENTION : l'equipement {e['id']} ne fait pas sa taille nominale {taille.group(0)} (cotes du polygone : {', '.join(f'{c * 100:.1f}' for c in cotes_m)} cm)")
    return lignes


def vantaux_sur_objets(plan: Plan, menuiseries: dict[str, dict]) -> list[str]:
    """Messages ATTENTION pour un vantail de fenetre qui balaie un objet plus haut que l'allege de la fenetre (`menuiseries` : les hauteurs par numero, voir hauteurs_connues de modele/releve.py, cle allege_m).
    Sans allege connue (0 m), tout objet qui a une hauteur est controle ; un objet sans hauteur (hauteur_m) n'est pas controle (un radiateur, par exemple).
    La hauteur comparee est celle du dessus de l'objet (base_m + hauteur_m) : des etageres posees haut genent le vantail meme si elles sont peu hautes."""
    lignes: list[str] = []
    hauts = objets_hauts(plan)
    for v in plan.vantaux_fenetres():
        balaye = arc_balaye(v.charniere, v.autre, v.bout)
        allege = menuiseries.get(v.numero, {}).get("allege_m", 0.0)
        for e, hauteur, forme in hauts:
            if hauteur > allege and balaye.intersection(forme).area > SEUIL_PX2:
                lignes.append(f"ATTENTION : le vantail de la fenetre {v.numero} passe au-dessus de {e['id']} ({hauteur:.2f} m, allege {allege:.2f} m)")
    return lignes


def objets_hauts(plan: Plan) -> list[tuple[dict, float, Polygon]]:
    """Les equipements, meubles, radiateurs et plans de travail qui ont une hauteur (hauteur_m) : (objet, hauteur de son dessus, son polygone)."""
    return [(e, etage(e)[1], Polygon(e["polygone"])) for e in plan.objets_poses() + plan.plans_de_travail if "hauteur_m" in e]


def coffres_sur_objets(plan: Plan, menuiseries: dict[str, dict]) -> list[str]:
    """Messages ATTENTION pour un coffre de volet roulant (voir Plan.coffres_volets) qui chevauche un mur plein, ou un objet dont le dessus est plus haut que le dessous du coffre
    (le linteau de l'ouverture : `menuiseries`, les hauteurs par numero, voir hauteurs_connues de modele/releve.py, cle linteau_m). Un objet sans hauteur (hauteur_m) n'est pas controle.
    Un coffre dont l'ouverture n'a pas de linteau_m arrete le programme. Un objet dont le champ encoche_coffre nomme l'ouverture (il est entaille
    autour du bout du coffre) n'est pas signale pour ce coffre."""
    lignes: list[str] = []
    murs = plan.murs_pleins()
    hauts = objets_hauts(plan)
    for numero, emprise in plan.coffres_volets():
        if "linteau_m" not in menuiseries.get(numero, {}):
            raise SystemExit(f"coffres_volets : {numero} n'a pas de linteau_m (le dessous du coffre), ni dans le releve laser ni dans hauteurs_menuiseries")
        linteau = menuiseries[numero]["linteau_m"]
        if emprise.intersection(murs).area > SEUIL_PX2:
            lignes.append(f"ATTENTION : le coffre de volet de {numero} chevauche un mur")
        for e, hauteur, forme in hauts:
            if hauteur > linteau and e.get("encoche_coffre") != numero and emprise.intersection(forme).area > SEUIL_PX2:
                lignes.append(f"ATTENTION : le coffre de volet de {numero} (dessous a {linteau:.2f} m) chevauche {e['id']} ({hauteur:.2f} m)")
    return lignes


def poutres_sur_objets(plan: Plan, plafond_m: float | None) -> list[str]:
    """Messages ATTENTION pour un objet dont le dessus est plus haut que le dessous d'une poutre (le plafond moins sa retombee) et dont le polygone chevauche l'emprise
    de la poutre (voir Plan.emprises_poutres). Un objet sans hauteur (hauteur_m) n'est pas controle ; une poutre traverse les cloisons : pas de controle contre les murs.
    plafond_m : la cle hauteur_plafond_m ; son absence (None) arrete le programme s'il y a une poutre."""
    if plan.poutres and plafond_m is None:
        raise SystemExit("poutres : cle hauteur_plafond_m absente, qui donne le dessous d'une poutre (docs/donnees.md)")
    lignes: list[str] = []
    hauts = objets_hauts(plan)
    for rang, (emprise, retombee_m) in enumerate(plan.emprises_poutres(), start=1):
        dessous = plafond_m - retombee_m
        for e, hauteur, forme in hauts:
            if hauteur > dessous and emprise.intersection(forme).area > SEUIL_PX2:
                lignes.append(f"ATTENTION : la poutre {rang} (dessous a {dessous:.2f} m) chevauche {e['id']} ({hauteur:.2f} m)")
    return lignes


def murs_beton_qui_depassent(plan: Plan) -> list[str]:
    """Messages ATTENTION pour un mur en beton interieur dont le bout carre ressort derriere le mur, plus mince, ou il s'arrete : longueurs_murs compte ce bout.
    C'est un morceau du mur, coupe du reste par les autres murs, qui n'a rien de la partie le long de l'axe. Un mur qui traverse une cloison n'est pas signale."""
    lignes: list[str] = []
    contour = plan.contour_beton()
    surfaces = plan.surfaces_beton() + plan.surfaces_cloisons()
    for i, m in enumerate(plan.murs_beton):
        demi = m.epaisseur / 2
        le_long_de_l_axe = m.axe().buffer(demi, cap_style="flat")
        axe = avec_bouts_carres(m.axe(), demi)
        morceaux = get_parts(m.surface().difference(unary_union([contour] + [s for source, s in surfaces if source is not m])))
        for bout in (Point(axe.coords[0]), Point(axe.coords[-1])):
            for morceau in morceaux:
                if morceau.distance(bout) < TOLERANCE_PX and morceau.area > SEUIL_PX2 and morceau.intersection(le_long_de_l_axe).area <= SEUIL_PX2:
                    lignes.append(f"ATTENTION : le bout du mur en beton {m.numero or f'murs_beton[{i}]'} depasse de {axe.intersection(morceau).length / plan.S * 100:.1f} cm derriere le mur ou il s'arrete, "
                                  f"et sa longueur le compte : arreter son axe a {demi / plan.S * 100:.0f} cm de la face de ce mur")
    return lignes


def tuyaux_sans_arrivee(plan: Plan) -> list[str]:
    """Messages ATTENTION pour un tuyau d'eau froide ou chaude dont le premier point n'est pas, a 1 cm pres, sur une arrivee d'eau du meme type."""
    return [f"ATTENTION : le tuyau {ident} ne part pas d'une arrivee d'eau {genre}" for ident, genre, points, _ in plan.tuyaux
            if genre != "evacuation" and not any(type_arrivee == genre and au_cm_pres(points[0], (x, y), plan.S) for _, type_arrivee, x, y, _ in plan.arrivees_eau)]


def ecart_aux_axes(points: tuple[Pt, Pt], axes: list[BaseGeometry]) -> float:
    """Distance (px) du point le plus ecarte a l'axe le plus proche de lui."""
    return max(min(axe.distance(Point(p)) for axe in axes) for p in points)


def controles(plan: Plan) -> list[str]:
    """Les lignes a afficher, sans rien corriger : un message ATTENTION pour un equipement, un meuble ou un radiateur dans un mur ou sur un autre
    (sauf un objet tout entier au-dessus de l'autre, d'apres base_m et hauteur_m ; sous un lit haut, champ poteaux_m, l'espace libre commence sous son cadre : un bureau plus bas que le cadre n'est pas signale), un battant sur un equipement ou un autre battant, un degagement (cle degagement) bloque devant un equipement et un couloir plus etroit que la cle largeur_passage_m (Plan.largeur_passage_m) ;
    un petit ecart entre un objet et un mur ou un autre objet, une taille nominale non tenue (voir ecarts_et_tailles) ;
    un symbole electrique qui n'est plus sur la face d'un mur et un radiateur a 5 cm ou plus de tout mur (voir murs_quittes) ; un mur en beton dont le bout ressort derriere une cloison (voir murs_beton_qui_depassent) ; un tuyau d'eau qui ne part pas d'une arrivee du meme type (voir tuyaux_sans_arrivee) ;
    un montant de porte a plus de 2 cm de l'axe d'un mur ; un bout de fenetre ou de porte fixe a plus de 2 cm de l'axe du contour et des murs en beton ; un couloir dont un bout n'entre pas
    dans un obstacle ; la largeur de chaque couloir, meme sans alerte (un couloir etroit dont la largeur est acceptee, cle accepte_m, n'est pas une alerte).
    Les quasi-alignements sont dans alignements() de axes.py."""
    lignes: list[str] = []
    axes_murs = [m.axe() for m in plan.cloisons + plan.colonne + plan.murs_beton + plan.verrieres + plan.limites_ouvertes + plan.faux_murs]
    for numero, montants in [(b.numero, (b.charniere, b.autre)) for b in plan.battants] + [(c.numero, (c.debut, c.fin)) for c in plan.coulissantes]:
        ecart = ecart_aux_axes(montants, axes_murs) / plan.S
        if ecart > TOLERANCE_M:  # meme tolerance que travaux.py pour dire qu'une porte est dans un mur
            lignes.append(f"ATTENTION : un montant de la porte {numero} est a {ecart * 100:.1f} cm de l'axe d'un mur (plus de {TOLERANCE_M * 100:.0f} cm)")
    axes_beton = [Polygon(plan.contour).exterior] + [m.axe() for m in plan.murs_beton]
    ouvertures = [(f"un bout de la fenetre {w.numero}", w) for w in plan.fenetres] + [(f"un montant de la porte {p.numero}", p) for p in plan.portes_fixes]
    for nom, o in ouvertures:
        ecart = ecart_aux_axes((o.debut, o.fin), axes_beton) / plan.S
        if ecart > TOLERANCE_M:
            lignes.append(f"ATTENTION : {nom} est a {ecart * 100:.1f} cm de l'axe d'un mur exterieur ou en beton (plus de {TOLERANCE_M * 100:.0f} cm)")
    murs = unary_union(plan.murs(avec_tirets=False))
    objets = {e["id"]: Polygon(e["polygone"]) for e in plan.objets_poses()}
    # hauteurs (dessous, dessus) en m des objets qui ont un hauteur_m : un objet tout entier au-dessus d'un autre (etageres au-dessus d'un lit) ou sous le cadre
    # d'un lit haut (un bureau, voir etage) ne le chevauche pas ; un radiateur n'a pas de hauteur_m, ils ont tous la meme hauteur
    etages = {r["id"]: (0.0, plan.hauteur_radiateurs_m) for r in plan.radiateurs} | {e["id"]: etage(e) for e in plan.objets_poses() + plan.plans_de_travail if "hauteur_m" in e}
    balayages = {b.id: balayage(b.charniere, b.autre, b.ouvre) for b in plan.battants_base() + plan.battants}
    for e in plan.plans_de_travail:  # un equipement est dans un plan de travail : seul le mur est controle
        if Polygon(e["polygone"]).intersection(murs).area > SEUIL_PX2:
            lignes.append(f"ATTENTION : le plan de travail {e['id']} chevauche un mur")
    for i, (a, ga) in enumerate(objets.items()):
        if ga.intersection(murs).area > SEUIL_PX2:
            lignes.append(f"ATTENTION : l'equipement {a} chevauche un mur")
        for b, gb in list(objets.items())[i + 1:]:
            if ga.intersection(gb).area > SEUIL_PX2 and not l_un_sur_l_autre(etages, a, b):
                lignes.append(f"ATTENTION : les equipements {a} et {b} se chevauchent")
    for e in plan.objets_poses():
        if "degagement" not in e:
            continue
        m = e["degagement"]["profondeur"]
        zone = zone_degagement(e["polygone"], e["degagement"]["cote"], m * plan.S)
        obstacles = {"un mur": murs, **{b: gb for b, gb in objets.items() if b != e["id"]}}
        for nom, g in obstacles.items():
            if zone.intersection(g).area > SEUIL_PX2:
                lignes.append(f"ATTENTION : le degagement de {m:.2f} m devant {e['id']} est bloque par {nom}")
    suivants = list(balayages.items())
    for i, (a, ga) in enumerate(suivants):  # chaque paire de battants une seule fois : seuls les battants suivants sont controles
        for b, gb in {**objets, **dict(suivants[i + 1:])}.items():
            if ga.intersection(gb).area > SEUIL_PX2:
                lignes.append(f"ATTENTION : le battant de {a} touche {b}")
    # un plan de travail est controle pour le petit ecart, pas pour le chevauchement d'un equipement (voir plus haut)
    lignes += ecarts_et_tailles(plan, murs, {**objets, **{e["id"]: Polygon(e["polygone"]) for e in plan.plans_de_travail}}, etages)
    lignes += murs_quittes(plan)
    lignes += murs_beton_qui_depassent(plan)
    lignes += tuyaux_sans_arrivee(plan)
    libre = sol_libre(plan)
    for nom, x1, y1, x2, y2, _, accepte in plan.couloirs:
        segment = segment_libre(libre, x1, y1, x2, y2)
        largeur = segment.length / plan.S if segment is not None else 0.0
        if accepte is None:
            suite = f"   ATTENTION : moins de {plan.largeur_passage_m} m" if largeur < plan.largeur_passage_m - 0.005 else ""
        elif f"{largeur:.2f}" == f"{accepte:.2f}":  # la largeur affichee est celle que la cle accepte_m accepte
            suite = "   accepte"
        else:
            suite = f"   ATTENTION : accepte a {accepte:.2f} m, a revalider"
        lignes.append(f"couloir {nom:<40} {largeur:5.2f} m{suite}")
        # la partie libre doit finir sur deux obstacles : si elle finit sur un bout du segment, la largeur est celle du segment, pas celle du passage
        if segment is None:
            continue
        bouts = ((x1, y1), (x2, y2))
        fins_libres = (segment.coords[0], segment.coords[-1])
        if any(math.dist(bout, fin) < CONTACT_M * plan.S for bout in bouts for fin in fins_libres):
            lignes.append(f"ATTENTION : un bout du couloir {nom} n'entre pas dans un obstacle (mur ou objet) : la largeur mesuree ne suit pas")
    return lignes

