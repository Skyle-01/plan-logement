"""Comparaison du plan actuel et du plan futur, pour le plan de demolition et de construction.

Chaque mur interieur (cloison, colonne du tuyau, verriere, separation dure) est decoupe en troncons : a demolir ou conserve pour un mur du plan actuel,
a creer ou existant pour un mur du plan futur. La comparaison porte sur la matiere d'un mur : son axe moins les ouvertures des portes de son plan.
Une porte percee dans un mur conserve donne donc un troncon a demolir, une porte supprimee dans un mur conserve un troncon a creer.
Deux murs sont les memes quand ils sont du meme genre et que leurs axes sont paralleles et a moins de TOLERANCE_M l'un de l'autre ;
un ecart de moins de TOLERANCE_M le long de l'axe est ignore. Le contour et les murs en beton ne sont pas compares : ils ne bougent pas.
Le modele ne connait pas le SVG (le dessin est dans rendu/travaux_svg.py).
"""
import math
from typing import NamedTuple

from shapely.geometry import LineString, Polygon

from plan_logement.modele.plan import (
    TOLERANCE_M,
    Battant,
    Coulissante,
    Plan,
    Pt,
    coin_joint,
)

STATUTS = {"actuel": ("demolir", "conserve"), "futur": ("creer", "existant")}  # plan -> statut d'un troncon propre a ce plan, puis d'un troncon commun aux deux plans
Intervalle = tuple[float, float]  # debut et fin le long de l'axe d'un mur, en px depuis son premier point
Porte = Battant | Coulissante


class MurInterieur(NamedTuple):
    """Un mur que les travaux peuvent toucher, en px."""
    nom: str  # son numero, ou sa cle du JSON et son rang pour un mur sans numero ("colonne 1")
    genre: str  # "cloison" (colonne comprise), "verriere" ou "separation" : deux murs de genres differents ne sont jamais les memes
    a: Pt
    b: Pt
    epaisseur: float | None  # px ; None pour une separation, qui n'a pas d'epaisseur
    carre: bool  # bouts carres : la surface depasse l'axe d'une demi-epaisseur a chaque bout


class Troncon(NamedTuple):
    """Un morceau de mur d'un seul statut, entre deux points de l'axe du mur."""
    plan: str  # "actuel" ou "futur" : le plan du mur
    mur: MurInterieur
    statut: str  # "demolir" ou "conserve" (mur de l'actuel), "creer" ou "existant" (mur du futur) : voir STATUTS
    a: Pt
    b: Pt
    bout_a: bool  # a est un bout carre du mur : la surface depasse a d'une demi-epaisseur
    bout_b: bool


def murs_interieurs(plan: Plan) -> list[MurInterieur]:
    """Cloisons, colonne du tuyau, verrieres et separations dures (faux murs pleins) du plan. Les faux murs en tirets sont des limites fictives, pas des murs."""
    return [MurInterieur(m.numero or f"{m.genre} {rang}", "cloison" if m.genre == "colonne" else m.genre, (m.x1, m.y1), (m.x2, m.y2), m.epaisseur, m.carre)
            for murs in (plan.cloisons, plan.colonne, plan.verrieres, plan.faux_murs) for rang, m in enumerate(murs, start=1) if m.style != "tirets"]


def ouvertures(plan: Plan) -> list[tuple[Pt, Pt]]:
    """Les deux montants de chaque porte interieure du plan (battants et coulissantes)."""
    return [(p.charniere, p.autre) for p in plan.battants] + [(p.debut, p.fin) for p in plan.coulissantes]


def recouvrement(a: Pt, b: Pt, c: Pt, d: Pt, tol: float) -> Intervalle | None:
    """Partie du segment ab que recouvre le segment cd (abscisses le long de ab, depuis a), quand les deux bouts de cd sont a moins de tol
    de la droite ab : cd est alors parallele a ab, a tol pres. None sinon, ou si les deux segments ne font que se toucher."""
    longueur = math.dist(a, b)
    ux, uy = (b[0] - a[0]) / longueur, (b[1] - a[1]) / longueur
    if any(abs((p[0] - a[0]) * uy - (p[1] - a[1]) * ux) > tol for p in (c, d)):
        return None
    t0, t1 = sorted((p[0] - a[0]) * ux + (p[1] - a[1]) * uy for p in (c, d))
    t0, t1 = max(t0, 0.0), min(t1, longueur)
    return (t0, t1) if t1 > t0 else None


def unir(intervalles: list[Intervalle]) -> list[Intervalle]:
    """Les intervalles tries, ceux qui se touchent ou se recouvrent reunis en un seul."""
    res: list[Intervalle] = []
    for t0, t1 in sorted(intervalles):
        if res and t0 <= res[-1][1]:
            res[-1] = (res[-1][0], max(res[-1][1], t1))
        else:
            res.append((t0, t1))
    return res


def soustraire(base: list[Intervalle], retires: list[Intervalle]) -> list[Intervalle]:
    """Ce qui reste des intervalles de base une fois les intervalles retires enleves ; un bout de base qui reste garde sa valeur exacte."""
    res = []
    for t0, t1 in base:
        debut = t0
        for r0, r1 in unir(retires):
            if r1 <= debut or r0 >= t1:
                continue
            if r0 > debut:
                res.append((debut, r0))
            debut = max(debut, r1)
        if debut < t1:
            res.append((debut, t1))
    return res


def point(mur: MurInterieur, t: float) -> Pt:
    """Point de l'axe du mur a l'abscisse t (px depuis son premier point)."""
    longueur = math.dist(mur.a, mur.b)
    return (mur.a[0] + (mur.b[0] - mur.a[0]) * t / longueur, mur.a[1] + (mur.b[1] - mur.a[1]) * t / longueur)


def matiere(mur: MurInterieur, portes_du_plan: list[tuple[Pt, Pt]], tol: float) -> list[Intervalle]:
    """L'axe du mur moins les ouvertures des portes qui sont dans ce mur."""
    trous = [recouvrement(mur.a, mur.b, c, d, tol) for c, d in portes_du_plan]
    return soustraire([(0.0, math.dist(mur.a, mur.b))], [trou for trou in trous if trou is not None])


def decouper(murs: dict[str, list[MurInterieur]], portes_des_plans: dict[str, list[tuple[Pt, Pt]]], tol: float) -> list[Troncon]:
    """Troncons des murs des deux plans (cles "actuel" et "futur" des deux dictionnaires), ceux de l'actuel d'abord : la matiere d'un mur que l'autre plan
    n'a pas est a demolir (actuel) ou a creer (futur), le reste est conserve (actuel) ou existant (futur). tol : tolerance en px."""
    matieres = {nom: [(mur, matiere(mur, portes_des_plans[nom], tol)) for mur in murs[nom]] for nom in STATUTS}
    troncons = []
    for nom, autre in (("actuel", "futur"), ("futur", "actuel")):
        seul, commun = STATUTS[nom]
        for mur, pleins in matieres[nom]:
            longueur = math.dist(mur.a, mur.b)
            en_face = [(point(m, t0), point(m, t1)) for m, intervalles in matieres[autre] if m.genre == mur.genre for t0, t1 in intervalles]
            communs = [recouvrement(mur.a, mur.b, c, d, tol) for c, d in en_face]
            communs = [i for i in communs if i is not None and i[1] - i[0] > tol]
            seuls = [i for i in soustraire(pleins, communs) if i[1] - i[0] > tol]  # un ecart plus court que la tolerance n'est pas un troncon
            for statut, intervalles in ((seul, seuls), (commun, soustraire(pleins, seuls))):
                troncons += [Troncon(nom, mur, statut, point(mur, t0), point(mur, t1), mur.carre and t0 == 0.0, mur.carre and t1 == longueur) for t0, t1 in intervalles]
    return troncons


def comparer(actuel: Plan, futur: Plan) -> list[Troncon]:
    """Troncons des murs interieurs des deux plans (voir decouper)."""
    plans = {"actuel": actuel, "futur": futur}
    return decouper({nom: murs_interieurs(p) for nom, p in plans.items()}, {nom: ouvertures(p) for nom, p in plans.items()}, TOLERANCE_M * actuel.S)


def surface(troncon: Troncon) -> Polygon:
    """Surface d'un troncon de mur epais : son axe epaissi, prolonge d'une demi-epaisseur a un bout carre du mur."""
    demi = troncon.mur.epaisseur / 2
    (ax, ay), (bx, by) = troncon.a, troncon.b
    longueur = math.dist(troncon.a, troncon.b)
    ux, uy = (bx - ax) / longueur * demi, (by - ay) / longueur * demi
    debut = (ax - ux, ay - uy) if troncon.bout_a else troncon.a
    fin = (bx + ux, by + uy) if troncon.bout_b else troncon.b
    return LineString([debut, fin]).buffer(demi, cap_style="flat")


def longueur_m(troncon: Troncon, beton: Polygon, echelle: float) -> float:
    """Longueur de l'axe du troncon (m) hors des murs en beton : un mur qui part de l'axe d'un mur exterieur ne se voit qu'a partir de sa face."""
    return LineString([troncon.a, troncon.b]).difference(beton).length / echelle


def coins(nom: str, plan: Plan, troncons: list[Troncon]) -> list[tuple[str, Polygon]]:
    """Coin a onglet de chaque joint en biais du plan `nom`, avec le statut du premier troncon de ce plan qui arrive a la jonction."""
    res = []
    for points, w in plan.joints_biais:
        statut = next((t.statut for t in troncons if t.plan == nom and min(math.dist(points[1], t.a), math.dist(points[1], t.b)) < 0.01), None)
        if statut is not None:
            res.append((statut, coin_joint(points, w)))
    return res


def meme_porte(p: Porte, q: Porte, tol: float) -> bool:
    """Deux portes sont la meme quand elles sont du meme type, entre les memes montants (a tol pres) et s'ouvrent dans le meme sens."""
    if type(p) is not type(q):
        return False
    if isinstance(p, Battant):
        return p.ouvre == q.ouvre and math.dist(p.charniere, q.charniere) <= tol and math.dist(p.autre, q.autre) <= tol
    return math.dist(p.debut, q.debut) <= tol and math.dist(p.fin, q.fin) <= tol


def portes(de_actuel: list[Porte], de_futur: list[Porte], tol: float) -> list[tuple[str, Porte]]:
    """(statut, porte) : une porte de l'actuel absente du futur est a demolir ; une porte du futur est conservee quand la meme existe dans l'actuel, a creer sinon.
    Une porte conservee n'est rendue qu'une fois, par le futur (elle porte le meme numero dans les deux plans)."""
    res = [("demolir", p) for p in de_actuel if not any(meme_porte(p, q, tol) for q in de_futur)]
    return res + [("conserve" if any(meme_porte(p, q, tol) for q in de_actuel) else "creer", p) for p in de_futur]


def numeros_reutilises(actuel: Plan, futur: Plan) -> list[str]:
    """Messages ATTENTION pour un numero present dans les deux plans qui n'y designe pas la meme chose : un mur interieur (murs_interieurs, par son nom)
    d'un autre genre ou dont l'axe ne recouvre pas celui du plan actuel a TOLERANCE_M pres (un mur conserve peut etre raccourci ou prolonge),
    une porte interieure (battants et coulissantes) qui n'est pas la meme (meme_porte). Avertit sans corriger, comme controles()."""
    tol = TOLERANCE_M * actuel.S
    lignes = []
    murs_du_futur = {m.nom: m for m in murs_interieurs(futur)}
    for a in murs_interieurs(actuel):
        f = murs_du_futur.get(a.nom)
        if f is not None and (a.genre != f.genre or recouvrement(a.a, a.b, f.a, f.b, tol) is None):
            lignes.append(f"ATTENTION : le numero {a.nom} designe un autre mur dans le plan futur que dans le plan actuel")
    portes_du_futur = {p.numero: p for p in futur.battants + futur.coulissantes}
    for p in actuel.battants + actuel.coulissantes:
        q = portes_du_futur.get(p.numero)
        if q is not None and not meme_porte(p, q, tol):
            lignes.append(f"ATTENTION : le numero {p.numero} designe une autre porte dans le plan futur que dans le plan actuel")
    return lignes


def bilan(troncons: list[Troncon]) -> dict[str, tuple[list[str], list[str]]]:
    """Par statut (demolir, creer, conserve) : les noms des murs qui l'ont en entier, puis de ceux qui l'ont en partie.
    Un mur de l'actuel conserve en partie est aussi demoli en partie ; demolir et conserve nomment des murs de l'actuel, creer des murs du futur
    (un mur conserve porte le meme numero dans les deux plans)."""
    statuts: dict[tuple[str, str], set[str]] = {}
    for t in troncons:
        statuts.setdefault((t.plan, t.mur.nom), set()).add(t.statut)
    return {statut: ([nom for (_, nom), vus in statuts.items() if vus == {statut}], [nom for (_, nom), vus in statuts.items() if statut in vus and len(vus) > 1])
            for statut in ("demolir", "creer", "conserve")}
