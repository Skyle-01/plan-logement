"""Modele du plan : la geometrie finale en px (Plan), ses zones et ses surfaces calculees par shapely, les cotes, les battants et les distances.

Le modele ne connait pas le SVG : il lit un dictionnaire charge par donnees/chargement.py (en px, voir donnees/axes.py) et calcule des polygones,
des surfaces et des longueurs. Le dessin est dans rendu/svg.py et rendu/plan_svg.py ; les messages "ATTENTION" sont dans modele/controles.py.
"""
import math
import re
from collections.abc import Iterable
from typing import NamedTuple

from shapely import get_parts
from shapely.geometry import LineString, MultiPoint, Point, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import nearest_points, unary_union

from plan_logement.donnees.axes import ECHELLE_PX_PAR_M, m_x, m_y
from plan_logement.donnees.segments import Segment, lire_segment

Pt = tuple[float, float]
TE_M = 0.20  # epaisseur (m) des murs en beton (contour et interieurs) sans la cle epaisseur_murs_m
RADIATEURS_HAUTEUR_M = 0.80  # hauteur du dessus des radiateurs sans la cle hauteur_radiateurs_m (supposee)
BOUCHES_DIAMETRE_M = 0.125  # diametre des bouches d'aeration (cercles) sans la cle diametre_bouches_m, une taille courante
MATIERE_MURS = "béton"  # materiau des murs exterieurs et des murs en beton ecrit dans les textes, sans la cle matiere_murs
LARGEUR_PASSAGE_M = 0.86  # largeur minimale d'un couloir sans la cle largeur_passage_m : une porte de 0,80 m plus 3 cm de chaque cote
EPS = 1e-3   # epaisseur (px) des portes fermees : un trait sans surface qui ferme la zone
TOLERANCE_M = 0.02  # ecart (m) en dessous duquel une porte est dans un mur et deux murs des deux plans sont les memes (les deux plans partagent leurs axes ; deux murs voisins sont toujours bien plus eloignes)
TOLERANCE_PX = 0.001  # ecart (px) en dessous duquel deux murs qui se touchent ferment quand meme une zone (voir Plan.zones), et un tuyau qui touche un mur ne le traverse pas (voir traversees)
PRISE_EXISTANTE_M = 0.05  # une prise du plan a moins de cette distance (m) d'une prise de la base est la meme prise (une cloison qui change d'epaisseur deplace sa face de quelques mm, et les positions le long d'un mur sont souvent arrondies)
DIRECTIONS = {"nord": (0, -1), "sud": (0, 1), "est": (1, 0), "ouest": (-1, 0)}  # sens d'ouverture d'un battant (y vers le bas) : nord = haut du plan, sud = bas, est = droite, ouest = gauche


class Mur(NamedTuple):
    """Un mur, sous une seule forme quelle que soit sa cle du JSON : son axe (x1, y1, x2, y2) en px, son genre et son epaisseur.
    Le genre et l'epaisseur viennent de la cle du JSON, jamais du numero."""
    x1: float
    y1: float
    x2: float
    y2: float
    genre: str  # "exterieur" (contour), "beton" (mur en beton interieur), "cloison", "colonne" (tuyau), "verriere", "separation" (faux mur) ou "limite" (limite ouverte)
    epaisseur: float | None  # px ; None pour une separation et une limite ouverte, qui n'ont pas d'epaisseur
    carre: bool = False  # bouts carres : la surface depasse l'axe d'une demi-epaisseur a chaque bout ; faux pour des bouts plats (cloison d'un joint en biais)
    numero: str | None = None  # E1, C1, V1, P1... ; sans numero, pas de pastille ni de ligne dans le tableau des murs
    dx: float = 0.0  # decalage (px) de la pastille du numero
    dy: float = 0.0
    style: str | None = None  # separation seulement : "plein" ou "tirets"

    def axe(self) -> LineString:
        return LineString([(self.x1, self.y1), (self.x2, self.y2)])

    def surface(self) -> Polygon:
        """La surface du mur : son axe epaissi (un mur avec une epaisseur seulement)."""
        return self.axe().buffer(self.epaisseur / 2, cap_style="square" if self.carre else "flat")


def mur_de_segment(s: Segment, genre: str, epaisseur: float | None, carre: bool) -> Mur:
    """Le mur d'un segment du JSON (donnees/segments.py), avec le genre, l'epaisseur (px) et les bouts que donne sa cle."""
    return Mur(s.x1, s.y1, s.x2, s.y2, genre, epaisseur, carre, s.numero, s.dx, s.dy, s.style)


def verifier_uniques(numeros: list[str], nature: str) -> None:
    """Arrete le programme si un numero (de mur ou de menuiserie, `nature` pour le message) est utilise deux fois."""
    for numero in sorted(set(numeros)):
        if numeros.count(numero) > 1:
            raise SystemExit(f"le numero de {nature} {numero} est utilise deux fois")


def verifier_numeros_connus(cle: str, numeros: Iterable[str], connus: set[str], nature: str) -> None:
    """Arrete le programme si un numero de la cle `cle` n'est pas dans `connus` (`nature` pour le message)."""
    inconnus = sorted(set(numeros) - connus)
    if inconnus:
        raise SystemExit(f"{cle} : {', '.join(inconnus)} n'est pas {nature} du plan")


def verifier_contour(contour: list[Pt]) -> None:
    """Arrete le programme si un point du contour est aligne avec ses deux voisins ou en repete un : les deux murs qui s'y rejoignent n'ont pas de coin (voir Plan.cotes)."""
    for i, (x, y) in enumerate(contour):
        (ax, ay), (bx, by) = contour[i - 1], contour[(i + 1) % len(contour)]
        ux, uy, vx, vy = x - ax, y - ay, bx - x, by - y
        longueurs = math.hypot(ux, uy) * math.hypot(vx, vy)
        if longueurs == 0 or abs(ux * vy - uy * vx) / longueurs < 1e-4:  # sinus de l'angle entre les deux murs
            raise SystemExit(f"contour : le point {i + 1} ({m_x(x):.2f}, {m_y(y):.2f}) est aligne avec ses voisins, ou en repete un : le retirer")


def numeros_murs(murs: list[Mur]) -> list[tuple[str, float, float]]:
    """Numero et position de la pastille de chaque mur (le milieu du mur, plus son decalage)."""
    return [(m.numero, (m.x1 + m.x2) / 2 + m.dx, (m.y1 + m.y2) / 2 + m.dy) for m in murs]


class Battant(NamedTuple):
    """Une porte a battant dans un mur, avec son arc (cle portes)."""
    id: str
    numero: str  # D5...
    charniere: Pt
    autre: Pt  # l'autre montant
    ouvre: str  # sens d'ouverture : nord, sud, est ou ouest
    decalage: Pt  # decalage (dx, dy) en px de la pastille du numero


class Fenetre(NamedTuple):
    """Une fenetre (cle fenetres), sur l'axe de son mur."""
    numero: str  # F1...
    debut: Pt
    fin: Pt


class PorteFixe(NamedTuple):
    """Une porte qu'un plan derive ne deplace pas (cle portes_fixes), sur l'axe de son mur."""
    id: str
    numero: str  # D1...
    nom: str  # texte du tableau des menuiseries
    debut: Pt
    fin: Pt
    gonds: str  # un de GONDS : le bout qui porte les gonds, ou "deux" vantaux qui se rejoignent au milieu
    ouvre: str  # sens d'ouverture : nord, sud, est ou ouest
    vitree: bool = False  # dessinee comme une fenetre, et vantaux vitres dans la maquette 3D


GONDS = ("debut", "fin", "deux")


def verifier_numero(cle: str, numero: str, lettre: str) -> None:
    """Arrete le programme si le numero d'une ouverture de la cle `cle` n'est pas `lettre` suivie de chiffres (la maquette 3D distingue les fenetres des portes par la lettre)."""
    if not re.fullmatch(lettre + r"[1-9]\d*", numero):
        raise SystemExit(f"{cle} : numero {numero!r} invalide (attendu : {lettre}1, {lettre}2...)")


def verifier_ouvre(cle: str, numero: str, ouvre: str) -> None:
    """Arrete le programme si le sens d'ouverture d'une porte de la cle `cle` n'est pas un de DIRECTIONS."""
    if ouvre not in DIRECTIONS:
        raise SystemExit(f"{cle} : ouvre {ouvre!r} de {numero} inconnu (attendu : {', '.join(DIRECTIONS)})")


def lire_fenetre(f: dict) -> Fenetre:
    verifier_numero("fenetres", f["numero"], "F")
    return Fenetre(f["numero"], tuple(f["debut"]), tuple(f["fin"]))


def lire_porte_fixe(p: dict) -> PorteFixe:
    """Porte d'une entree de la cle portes_fixes ; un numero, des gonds ou un sens d'ouverture inconnu arrete le programme."""
    verifier_numero("portes_fixes", p["numero"], "D")
    if p["gonds"] not in GONDS:
        raise SystemExit(f"portes_fixes : gonds {p['gonds']!r} de {p['numero']} inconnus (attendu : {', '.join(GONDS)})")
    verifier_ouvre("portes_fixes", p["numero"], p["ouvre"])
    return PorteFixe(p["id"], p["numero"], p["nom"], tuple(p["debut"]), tuple(p["fin"]), p["gonds"], p["ouvre"], p.get("vitree", False))


class Vantail(NamedTuple):
    """Le vantail ouvrant d'une fenetre (cle ouvrants_fenetres), dessine comme un battant de porte."""
    numero: str  # F1...
    charniere: Pt
    autre: Pt  # l'autre bord du vantail ferme, sur la ligne de la fenetre
    bout: Pt  # bout du vantail ouvert, a angle droit de la fenetre, vers l'interieur


class Symbole(NamedTuple):
    """Un symbole electrique (cle electricite, ou luminaire fixe de la cle luminaires_fixes), dessine seulement : sur la face d'un mur, sauf un spot ou un luminaire fixe (au plafond ou en applique exterieure)."""
    genre: str  # un de GENRES_ELECTRIQUES, ou "fixe"
    id: str
    x: float
    y: float
    nombre: int = 1  # symboles du meme genre au meme endroit


# genres de la cle electricite ; le rendu a une icone pour chacun et pour "fixe" (ELEC_ICONES de rendu/svg.py)
GENRES_ELECTRIQUES = ("prise", "tableau", "interrupteur", "volet", "applique", "spot")  # "volet" : bouton de volet roulant, dessine comme un interrupteur


def lire_symbole(valeurs: list) -> Symbole:
    """Symbole d'une entree de la cle electricite ; un genre inconnu arrete le programme, meme pour une commande qui ne dessine pas."""
    s = Symbole(*valeurs)
    if s.genre not in GENRES_ELECTRIQUES:
        raise SystemExit(f"electricite {s.id} : genre {s.genre!r} inconnu (attendu : {', '.join(GENRES_ELECTRIQUES)})")
    return s


SORTIES_EAU = ("mur", "sol")  # d'ou sort le tuyau d'une arrivee d'eau (5e valeur de la cle arrivees_eau)


def lire_arrivee_eau(valeurs: list) -> tuple:
    """Arrivee d'eau d'une entree de la cle arrivees_eau : (id, type, x, y, sortie) ; une sortie absente ou autre que SORTIES_EAU arrete le programme."""
    sortie = valeurs[4] if len(valeurs) > 4 else None
    if sortie not in SORTIES_EAU:
        raise SystemExit(f"arrivees_eau {valeurs[0]} : sortie {sortie!r} inconnue ou absente (attendu : {', '.join(SORTIES_EAU)}, en 5e valeur)")
    return tuple(valeurs)


class Coulissante(NamedTuple):
    """Une porte coulissante a galandage (cle portes_coulissantes) : ouverture de debut a fin (axe du mur), le vantail rentre dans le mur cote debut."""
    id: str
    numero: str  # D6...
    debut: Pt
    fin: Pt
    decalage: Pt  # decalage (dx, dy) en px de la pastille du numero


def joints_en_biais(cloisons: list[Mur]) -> tuple[list[tuple[list[Pt], float]], list[Mur]]:
    """Cherche les cloisons qui se rejoignent par leur bout (a 0,01 px pres) ni a angle droit ni dans le prolongement l'une de l'autre.
    Un bout carre y laisserait un petit retour : ces cloisons passent en bouts plats (carre = False) et chaque jonction recoit un joint a onglet,
    la ligne brisee (bout de l'une, jonction, bout de l'autre) et l'epaisseur, que le rendu et les surfaces ajoutent."""
    joints, en_biais = [], set()
    for i, a in enumerate(cloisons):
        for j in range(i + 1, len(cloisons)):
            b = cloisons[j]
            for ea in (0, 2):
                for eb in (0, 2):
                    p, q = a[ea:ea + 2], b[eb:eb + 2]
                    if math.dist(p, q) > 0.01:
                        continue
                    u, v = (a[2 - ea] - p[0], a[3 - ea] - p[1]), (b[2 - eb] - q[0], b[3 - eb] - q[1])
                    cos = abs(u[0] * v[0] + u[1] * v[1]) / (math.hypot(*u) * math.hypot(*v))
                    if 1e-3 < cos < 1 - 1e-3:  # ni perpendiculaires ni alignees
                        joints.append(([(a[2 - ea], a[3 - ea]), p, (b[2 - eb], b[3 - eb])], a.epaisseur))
                        en_biais |= {i, j}
    return joints, [c._replace(carre=c.carre and i not in en_biais) for i, c in enumerate(cloisons)]


def polygone_joint(points: list[Pt], w: float) -> Polygon:
    """Polygone du joint a onglet de deux cloisons de points (bout, jonction, bout) et d'epaisseur w : les deux cloisons a bouts plats et leur coin net."""
    return LineString(points).buffer(w / 2, cap_style="flat", join_style="mitre", mitre_limit=10)


def coin_joint(points: list[Pt], w: float) -> Polygon:
    """Le coin a onglet seul : le joint moins les deux cloisons a bouts plats (le joint entier les couvrirait)."""
    deux_cloisons = unary_union([LineString(points[:2]).buffer(w / 2, cap_style="flat"), LineString(points[1:]).buffer(w / 2, cap_style="flat")])
    return polygone_joint(points, w).difference(deux_cloisons)


def au_cm_pres(a: Pt, b: Pt, S: float) -> bool:
    """Deux points (px) a 1 cm pres : le bout d'un tuyau est sur une arrivee d'eau ou sur un repere d'evacuation."""
    return math.dist(a, b) <= 0.01 * S


def diametre_tuyau(t: dict, evacuations: list[tuple], S: float) -> float:
    """Diametre (m) du tuyau `t` (un objet de la cle tuyaux). Une alimentation (froide, chaude) porte sa cle diametre_m, obligatoire. Une evacuation n'en a pas :
    son diametre est celui du repere d'evacuation sur lequel elle finit (a 1 cm pres), une seule source ; l'une ou l'autre faute arrete le programme."""
    if t["type"] != "evacuation":
        if t.get("diametre_m", 0) <= 0:
            raise SystemExit(f"tuyaux {t['id']} : diametre_m (en m) obligatoire pour une alimentation")
        return t["diametre_m"]
    if "diametre_m" in t:
        raise SystemExit(f"tuyaux {t['id']} : pas de diametre_m pour une evacuation (son diametre est celui du repere de la cle evacuations ou elle finit)")
    fin = tuple(t["points"][-1])
    for _, x, y, diametre in evacuations:
        if au_cm_pres(fin, (x, y), S):
            return diametre
    raise SystemExit(f"tuyaux {t['id']} : l'evacuation ne finit sur aucun repere de la cle evacuations")


class Plan:
    """Toute la geometrie finale, en px, arrondie comme elle sera ecrite dans le SVG. Les valeurs viennent d'un JSON de donnees
    (format commun aux deux plans : docs/donnees.md) ; l'echelle (px par m, ECHELLE_PX_PAR_M) donne les epaisseurs."""

    def __init__(self, donnees: dict) -> None:
        S = ECHELLE_PX_PAR_M
        self.S = round(S, 4)
        self.epaisseur_murs_m = donnees.get("epaisseur_murs_m", TE_M)
        self.te = round(self.epaisseur_murs_m * S, 3)
        self.scan = donnees.get("scan")  # pose du scan sur le repere du dessin : {"echelle", "origine"}, lue par calque_reference ; None sans scan
        self.cadre_dessin = donnees.get("cadre_dessin")  # [gauche, haut, largeur, hauteur] en px : le cadre du plan sur la page, sinon celui des murs (page_du_plan de rendu/svg.py)
        self.tc = round(donnees["epaisseur_cloisons_m"] * S, 3)
        self.tv = round(donnees.get("epaisseur_verrieres_m", 0.0) * S, 3)  # epaisseur des cloisons vitrees (px)
        self.contour = [tuple(p) for p in donnees["contour"]]
        verifier_contour(self.contour)
        self.y_sud = max(y for _, y in self.contour)  # axe du mur du bas (lu par le dessin du garage)
        cloisons = [lire_segment("cloisons", c, i) for i, c in enumerate(donnees["cloisons"])]
        # une cloison peut porter une epaisseur propre en metres : cloison d'une porte a galandage
        self.cloisons = [mur_de_segment(c, "cloison", round(c.epaisseur_m * S, 3) if c.epaisseur_m is not None else self.tc, True) for c in cloisons]
        self.joints_biais, self.cloisons = joints_en_biais(self.cloisons)  # deux cloisons qui se rejoignent ni a angle droit ni dans le prolongement : bouts plats et joint a onglet
        # colonne du passage de tuyau (elle traverse l'etage) : cloisons fixes, toujours noires, autour du repere ; le plan futur l'herite de la base
        self.colonne = [mur_de_segment(lire_segment("colonne", c, i), "colonne", self.tc, True) for i, c in enumerate(donnees.get("colonne", []))]
        # murs en beton interieurs : de l'epaisseur du contour
        self.murs_beton = [mur_de_segment(lire_segment("murs_beton", m, i), "beton", self.te, True) for i, m in enumerate(donnees.get("murs_beton", []))]
        self.compteur = tuple(donnees["compteur"]) if "compteur" in donnees else None  # repere dessine seulement : aucun effet sur les zones ni sur les surfaces
        self.tuyau = tuple(donnees["tuyau"]) if "tuyau" in donnees else None  # repere du passage de tuyau, dessine seulement
        self.evacuations = [tuple(e) for e in donnees.get("evacuations", [])]  # (id, x, y, diametre en m) : reperes des evacuations d'eau, dessines seulement
        self.arrivees_eau = [lire_arrivee_eau(a) for a in donnees.get("arrivees_eau", [])]  # (id, type "froide" ou "chaude", x, y, sortie "mur" ou "sol") : arrivees d'eau existantes, dessinees seulement
        self.tuyaux = [(t["id"], t["type"], [tuple(p) for p in t["points"]], diametre_tuyau(t, self.evacuations, self.S)) for t in donnees.get("tuyaux", [])]  # (id, type "froide", "chaude" ou "evacuation", points, diametre en m) : trace de chaque tuyau, une ligne brisee, dessinee seulement
        self.bouches = [tuple(b) for b in donnees.get("bouches", [])]  # (id, x, y), dessinees seulement : aucun effet sur les zones ni sur les surfaces
        self.electricite = [lire_symbole(e) for e in donnees.get("electricite", [])]  # prises, interrupteurs, tableau, appliques et spots, dessines seulement (voir Symbole)
        # ids des prises du plan qui sont deja dans la base (meme endroit a PRISE_EXISTANTE_M pres) : dessinees d'une autre couleur ; vide pour un plan sans base
        prises_base = [(s.x, s.y) for s in (lire_symbole(e) for e in donnees.get("electricite_base", [])) if s.genre == "prise"]
        self.prises_existantes: set[str] = {s.id for s in self.electricite if s.genre == "prise" and any(math.dist((s.x, s.y), p) <= PRISE_EXISTANTE_M * self.S for p in prises_base)}
        # luminaires fixes (plafonnier pris dans la dalle de beton, ou applique exterieure) : ils ne bougent pas, le plan futur les herite de la base
        self.luminaires_fixes = [Symbole("fixe", i, x, y) for i, x, y in donnees.get("luminaires_fixes", [])]
        # liens interrupteur - lampe (cle commandes : id d'interrupteur -> ids de lampes), traits dessines seulement : liste de paires (interrupteur, lampe)
        self.commandes = self.lire_commandes(donnees.get("commandes", {}))
        self.limites_ouvertes = [mur_de_segment(lire_segment("limites_ouvertes", c, i), "limite", None, False) for i, c in enumerate(donnees.get("limites_ouvertes", []))]  # traits fins sans mur qui ferment une zone (une porte fermee, par exemple)
        faux_lus = [lire_segment("faux_murs", m, i) for i, m in enumerate(donnees.get("faux_murs", []))]
        self.faux_murs = [mur_de_segment(s, "separation", None, False) for s in faux_lus]  # traits cyan qui decoupent les zones, sans epaisseur : style "plein" ou "tirets"
        self.libelles_murs = [(s.libelle, (s.x1 + s.x2) / 2, (s.y1 + s.y2) / 2 - 5.5) for s in faux_lus if s.libelle]  # (texte, x, y) : libelle d'un faux mur, pose au-dessus de son milieu (au-dessus de la pastille du numero)
        verrieres_lues = [lire_segment("verrieres", v, i) for i, v in enumerate(donnees.get("verrieres", []))]
        self.verrieres = [mur_de_segment(v, "verriere", self.tv, False) for v in verrieres_lues]  # cloisons vitrees d'epaisseur tv, a bouts plats (coupes a l'axe), qui ferment les zones comme une cloison
        # reglages de mise en page par numero de mur : decalage (dx, dy) en px de la pastille d'un mur du contour, decalage (px) du texte de sa cote le long de
        # la cote, et cloisons dont la cote est posee de l'autre cote du mur
        self.decalages_pastilles = donnees.get("decalages_pastilles", {})
        self.decalages_cotes = donnees.get("decalages_cotes", {})
        contour = {f"E{i + 1}" for i in range(len(self.contour))}
        verifier_numeros_connus("decalages_pastilles", self.decalages_pastilles, contour, "un mur du contour")
        verifier_numeros_connus("decalages_cotes", self.decalages_cotes, contour, "un mur du contour")
        self.axes_immeuble = donnees.get("axes_immeuble", {})  # {"x": noms, "y": noms} : axes traces dans le calque grille
        self.murs_numerotes = self.numeroter_murs()  # les murs qui ont un numero, avec le decalage de leur pastille
        self.numeros_murs = numeros_murs(self.murs_numerotes)  # (numero, x, y) : numero d'un mur, pose au milieu du mur
        # numero d'une cloison ou d'une verriere -> {"bas_m" : hauteur du bas de sa bande vitree, qui monte jusqu'au plafond (maquette 3D), "decalage" (facultatif) :
        # position (px) du libelle par rapport a la pastille du numero}. Une cloison qui en a une porte le libelle "imposte vitree" dans le sens du mur, au-dessus
        # de sa pastille sans decalage (une verriere est deja dessinee vitree)
        bandes = donnees.get("bandes_vitrees", {})
        inconnus = sorted(set(bandes) - {m.numero for m in self.cloisons + self.verrieres})
        if inconnus:
            raise SystemExit(f"bandes_vitrees : {', '.join(inconnus)} n'est ni une cloison ni une verriere du plan")
        self.bandes_vitrees = {numero: b["bas_m"] for numero, b in bandes.items()}  # numero -> bas de la bande (m)
        self.cotes_cloisons_retournees = set(donnees.get("cotes_cloisons_retournees", []))
        verifier_numeros_connus("cotes_cloisons_retournees", self.cotes_cloisons_retournees, {m.numero for m in self.murs_numerotes}, "un mur")
        pastilles = {numero: (x, y) for numero, x, y in self.numeros_murs}
        for c in self.cloisons:
            if c.numero in bandes:
                dx, dy = bandes[c.numero].get("decalage", (0.0, -5.5))
                # ramene dans [-90, 90) : texte jamais a l'envers ; un mur vertical se lit de bas en haut
                angle = (math.degrees(math.atan2(c.y2 - c.y1, c.x2 - c.x1)) + 90) % 180 - 90
                self.libelles_murs.append(("imposte vitrée", pastilles[c.numero][0] + dx, pastilles[c.numero][1] + dy, angle))
        # le decalage de la pastille est facultatif : il l'ecarte d'une cote ou d'un autre numero
        for cle in ("portes", "portes_coulissantes"):
            for p in donnees.get(cle, []):
                verifier_numero(cle, p["numero"], "D")
        for p in donnees.get("portes", []):
            verifier_ouvre("portes", p["numero"], p["ouvre"])
        self.battants = [Battant(p["id"], p["numero"], tuple(p["charniere"]), tuple(p["autre"]), p["ouvre"], tuple(p.get("decalage", (0.0, 0.0)))) for p in donnees.get("portes", [])]
        self.coulissantes = [Coulissante(p["id"], p["numero"], tuple(p["debut"]), tuple(p["fin"]), tuple(p.get("decalage", (0.0, 0.0)))) for p in donnees.get("portes_coulissantes", [])]
        lire = lambda e: {**e, "polygone": [tuple(p) for p in e["polygone"]], "position": tuple(e["position"]) if "position" in e else None}
        self.equipements = [lire(e) for e in donnees.get("equipements", [])]  # emprise d'un equipement : id, etiquette, dimensions (texte), polygone (liste de points), position et angle de l'etiquette (facultatifs)
        self.plans_de_travail = [lire(e) for e in donnees.get("plans_de_travail", [])]  # plans de travail (meme format qu'un equipement) : grands rectangles, avec des equipements dessous ou dessus ; non controles contre les equipements ; "profondeur" (facultatif) : point par lequel passe la cote de profondeur (voir cotes_profondeur)
        self.mobilier = [lire(e) for e in donnees.get("mobilier", [])]  # meubles mobiles (meme format qu'un equipement), dessines en orange dans leur propre calque
        self.radiateurs = [lire(e) for e in donnees.get("radiateurs", [])]  # radiateurs (meme format qu'un equipement), dessines en rouge dans leur propre calque
        self.hauteur_radiateurs_m = donnees.get("hauteur_radiateurs_m", RADIATEURS_HAUTEUR_M)  # hauteur du dessus, la meme pour tous
        self.diametre_bouches_m = donnees.get("diametre_bouches_m", BOUCHES_DIAMETRE_M)  # le meme pour toutes les bouches d'aeration
        self.matiere_murs: str = donnees.get("matiere_murs", MATIERE_MURS)
        self.largeur_passage_m = donnees.get("largeur_passage_m", LARGEUR_PASSAGE_M)  # un couloir plus etroit est signale (voir controles)
        self.hauteurs_menuiseries: dict[str, dict] = donnees.get("hauteurs_menuiseries", {})  # numero -> {"allege_m"?, "linteau_m"} : hauteurs que le releve ne donne pas
        self.couloirs = [(c["nom"], *c["mesure"], c.get("cote", False), c.get("accepte_m")) for c in donnees.get("couloirs", [])]  # (nom, x1, y1, x2, y2, cote, accepte) : segment a travers un couloir, pour mesurer sa largeur ; cote : la largeur mesuree est ecrite sur le plan (voir cotes_couloirs) ; accepte : largeur (m) sous le minimum acceptee dans le JSON, None sinon (voir controles)
        self.regroupements = [(g["nom"], g["pieces"]) for g in donnees.get("regroupements", [])]  # (nom, cles des pieces) : somme de surfaces, ecrite dans le tableau des surfaces et le fichier d'infos
        self.cotes_interieures = [(tuple(c["point"]), c["sens"]) for c in donnees.get("cotes_interieures", [])]  # (point, sens) : cote horizontale ou verticale qui passe par le point, d'une face de mur a l'autre (voir cotes_interieures)
        self.tableaux = donnees.get("tableaux", False)  # plan futur : tableaux sous le plan, cotes de cloisons, etiquettes de surface reduites (rendu/tableaux.py)
        self.garage: dict = donnees.get("garage", {})  # box du garage, sous le logement : {"nom", "note", "limites", "porte"?, "trappe"?} en px, dessine seulement (rendu/garage.py)
        self.fenetres = [lire_fenetre(w) for w in donnees.get("fenetres", [])]
        self.portes_fixes = [lire_porte_fixe(p) for p in donnees.get("portes_fixes", [])]
        self.ouvrants_fenetres = donnees.get("ouvrants_fenetres", {})  # numero de fenetre -> {"gonds": "debut" ou "fin", "largeur_m" (facultatif : sinon le vantail prend toute la fenetre)} ; voir vantaux_fenetres
        self.coffres = donnees.get("coffres_volets", {})  # {"menuiseries": numeros, "saillie_m", "hauteur_m", "debord_m"} : coffres des volets roulants au-dessus de ces ouvertures ; voir coffres_volets
        self.poutres = donnees.get("poutres", [])  # [{"debut": (x, y), "fin": (x, y), "retombee_m"}] en px : poutres en beton sous le plafond, de l'axe du debut a l'axe de la fin, de l'epaisseur d'un mur en beton ; voir emprises_poutres
        self.noms = {k: (p["nom"], p["genre"]) for k, p in donnees["pieces"].items()}  # pieces affichees (cle -> (nom, genre)) ; la somme de leurs surfaces est le total
        # un point a l'interieur de chaque zone fermee : sert a l'identifier et a poser son etiquette
        self.points = {k: tuple(p["point"]) for k, p in donnees["pieces"].items()}
        self.points.update({k: tuple(v) for k, v in donnees.get("zones_hors_total", {}).items()})  # ex. le placard : mesure, sans etiquette
        self.etiquettes = {k: (*p.get("etiquette", p["point"]), p.get("angle", 0.0)) for k, p in donnees["pieces"].items()}  # (x, y, angle en degres) du texte de chaque piece
        self.inclus = {k: p["inclut"] for k, p in donnees["pieces"].items() if "inclut" in p}  # piece -> zones fermees comptees dans sa surface (ex. le placard)
        self.numeros_menuiseries = self.pastilles_menuiseries()  # (numero, x, y) : numero d'une fenetre ou d'une porte, pose au milieu

    def lire_commandes(self, commandes: dict) -> list[tuple[str, str]]:
        """Paires (interrupteur, lampe) de la cle commandes ; un id inconnu arrete le programme (un interrupteur de la cle electricite, une lampe applique, spot ou luminaire fixe)."""
        interrupteurs = {e.id for e in self.electricite if e.genre == "interrupteur"}
        lampes = {e.id for e in self.electricite if e.genre in ("applique", "spot")} | {e.id for e in self.luminaires_fixes}
        paires = []
        for interrupteur, ids in commandes.items():
            if interrupteur not in interrupteurs:
                raise SystemExit(f"commandes : interrupteur {interrupteur!r} inconnu")
            for lampe in ids:
                if lampe not in lampes:
                    raise SystemExit(f"commandes : lampe {lampe!r} de l'interrupteur {interrupteur!r} inconnue")
                paires.append((interrupteur, lampe))
        return paires

    def numeroter_murs(self) -> list[Mur]:
        """Murs numerotes : E1, E2... le contour (d'abord, dans l'ordre du contour), puis les murs en beton interieurs,
        les cloisons (C), les verrieres (V) et les faux murs (P) qui ont un numero (sans numero, pas de pastille). Un numero en double arrete le programme."""
        n = len(self.contour)
        murs = []
        for i in range(n):
            numero = f"E{i + 1}"
            dx, dy = self.decalages_pastilles.get(numero, (0.0, 0.0))
            murs.append(Mur(*self.contour[i], *self.contour[(i + 1) % n], "exterieur", self.te, numero=numero, dx=dx, dy=dy))
        murs += [m for m in self.murs_beton + self.cloisons + self.verrieres + self.faux_murs if m.numero]
        verifier_uniques([m.numero for m in murs], "mur")
        return murs

    def vantaux_fenetres(self) -> list[Vantail]:
        """Le vantail ouvrant de chaque fenetre de la cle ouvrants_fenetres, dans l'ordre des fenetres : il s'ouvre vers l'interieur, a angle droit de la fenetre (meme oblique).
        Un numero inconnu, des gonds autres que "debut" ou "fin", ou une largeur plus longue que la fenetre arrete le programme."""
        verifier_numeros_connus("ouvrants_fenetres", self.ouvrants_fenetres, {w.numero for w in self.fenetres}, "une fenetre")
        interieur = Polygon(self.contour)
        res = []
        for numero, a, b in self.fenetres:
            if numero not in self.ouvrants_fenetres:
                continue
            ouvrant = self.ouvrants_fenetres[numero]
            if ouvrant["gonds"] not in ("debut", "fin"):
                raise SystemExit(f"ouvrants_fenetres : gonds {ouvrant['gonds']!r} de {numero} inconnus (attendu : debut ou fin)")
            charniere, loin = (b, a) if ouvrant["gonds"] == "fin" else (a, b)
            longueur = math.dist(a, b)
            if "largeur_m" in ouvrant and ouvrant["largeur_m"] - longueur / self.S > TOLERANCE_M:
                raise SystemExit(f"ouvrants_fenetres : le vantail de {numero} ({ouvrant['largeur_m']} m) est plus large que la fenetre ({longueur / self.S:.2f} m)")
            r = ouvrant["largeur_m"] * self.S if "largeur_m" in ouvrant else longueur
            ux, uy = (loin[0] - charniere[0]) / longueur, (loin[1] - charniere[1]) / longueur
            sens = sens_interieur(interieur, a, b, (uy, -ux))
            nx, ny = sens * uy, -sens * ux
            res.append(Vantail(numero, charniere, (charniere[0] + ux * r, charniere[1] + uy * r), (charniere[0] + nx * r, charniere[1] + ny * r)))
        return res

    def emprises_poutres(self) -> list[tuple[Polygon, float]]:
        """Chaque poutre de la cle poutres, dans l'ordre de la cle : (emprise en px, retombee en m). L'emprise est un rectangle de l'epaisseur d'un mur en beton autour de l'axe,
        qui passe dans les murs : la maquette la coupe aux faces."""
        return [(LineString([tuple(p["debut"]), tuple(p["fin"])]).buffer(self.te / 2, cap_style="flat"), p["retombee_m"]) for p in self.poutres]

    def coffres_volets(self) -> list[tuple[str, Polygon]]:
        """Le coffre de volet roulant de chaque menuiserie de la cle coffres_volets, dans l'ordre de la cle : (numero, emprise en px). L'emprise est un rectangle contre la face
        interieure du mur de l'ouverture, de saillie_m dans la piece, qui deborde de debord_m de chaque cote de l'ouverture le long du mur (meme oblique) ; debords_m
        (facultatif, numero -> [debord du cote du debut, debord du cote de la fin] de l'ouverture, en m) remplace debord_m pour un coffre arrete par un mur.
        Un numero qui n'est pas une menuiserie du plan arrete le programme. L'emprise est a plat : le dessous du coffre (le linteau de l'ouverture) et sa hauteur_m sont a part."""
        if not self.coffres:
            return []
        ouvertures = {numero: (debut, fin) for numero, debut, fin in self.menuiseries()}
        verifier_numeros_connus("coffres_volets", self.coffres["menuiseries"], set(ouvertures), "une menuiserie")
        opaque, interieur = self.murs_pleins(), Polygon(self.contour)
        saillie, debord_m = self.coffres["saillie_m"] * self.S, self.coffres["debord_m"]
        res = []
        for numero in self.coffres["menuiseries"]:
            debut, fin = ouvertures[numero]
            longueur, u, n = repere_segment(debut, fin)
            face_a, face_b = faces_du_mur(opaque, debut, fin)  # positions des deux faces sur n
            sens = sens_interieur(interieur, debut, fin, n)
            face = face_b if sens == 1 else face_a
            t0, t1 = sorted((face, face + sens * saillie))
            avant, apres = (d * self.S for d in self.coffres.get("debords_m", {}).get(numero, (debord_m, debord_m)))
            coins = [(-avant, t0), (longueur + apres, t0), (longueur + apres, t1), (-avant, t1)]
            res.append((numero, Polygon([(debut[0] + s * u[0] + t * n[0], debut[1] + s * u[1] + t * n[1]) for s, t in coins])))
        return res

    def menuiseries(self) -> list[tuple[str, Pt, Pt]]:
        """Numero, debut et fin (px, sur l'axe du mur) de chaque fenetre et porte : les fenetres (cle fenetres), les portes fixes (cle portes_fixes),
        puis chaque battant (cle portes : charniere, autre montant) et chaque coulissante (debut, fin), dans l'ordre des cles. Un numero en double arrete le programme."""
        res = [(w.numero, w.debut, w.fin) for w in self.fenetres]
        res += [(p.numero, p.debut, p.fin) for p in self.portes_fixes]
        res += [(b.numero, b.charniere, b.autre) for b in self.battants]
        res += [(c.numero, c.debut, c.fin) for c in self.coulissantes]
        verifier_uniques([numero for numero, _, _ in res], "menuiserie")
        return res

    def battants_base(self) -> list[Battant]:
        """Les battants des portes fixes (cle portes_fixes) : un seul, d'id celui de la porte, ou deux (`_1` au debut, `_2` a la fin) qui se rejoignent au milieu."""
        res = []
        for p in self.portes_fixes:
            if p.gonds == "deux":
                milieu = ((p.debut[0] + p.fin[0]) / 2, (p.debut[1] + p.fin[1]) / 2)
                vantaux = [(f"{p.id}_1", p.debut, milieu), (f"{p.id}_2", p.fin, milieu)]
            else:
                vantaux = [(p.id, p.debut, p.fin) if p.gonds == "debut" else (p.id, p.fin, p.debut)]
            res += [Battant(ident, p.numero, charniere, autre, p.ouvre, (0.0, 0.0)) for ident, charniere, autre in vantaux]
        return res

    def pastilles_menuiseries(self) -> list[tuple[str, float, float]]:
        """Numero et position (milieu, plus le decalage d'un battant ou d'une coulissante) de chaque fenetre et porte, dans l'ordre de menuiseries()."""
        decalages = {p.numero: p.decalage for p in self.battants + self.coulissantes}
        return [(numero, (a[0] + b[0]) / 2 + decalages.get(numero, (0.0, 0.0))[0], (a[1] + b[1]) / 2 + decalages.get(numero, (0.0, 0.0))[1]) for numero, a, b in self.menuiseries()]

    def contour_beton(self) -> Polygon:
        """Surface des murs exterieurs en beton."""
        return Polygon(self.contour).exterior.buffer(self.te / 2, join_style="mitre", mitre_limit=10)

    def surfaces_beton(self) -> list[tuple[Mur | None, Polygon]]:
        """Surface de chaque mur en beton interieur, avec son mur."""
        return [(m, m.surface()) for m in self.murs_beton]

    def beton(self) -> BaseGeometry:
        """Surface des murs en beton : le contour et les murs interieurs."""
        return unary_union([self.contour_beton()] + [surface for _, surface in self.surfaces_beton()])

    def murs_pleins(self) -> BaseGeometry:
        """Les murs epais : le beton (contour et murs interieurs), les cloisons, la colonne, les verrieres et les coins des joints en biais, sans faux murs ni limites ouvertes."""
        return unary_union([self.beton()] + [surface for _, surface in self.surfaces_cloisons()])

    def autres_murs(self, mur: Mur) -> BaseGeometry:
        """Les murs epais sans `mur`, un des objets de murs_beton, cloisons, colonne ou verrieres. Elargis de TOLERANCE_PX, qui bouche les franges de quelques millipixels
        entre deux murs qui se touchent (voir zones)."""
        surfaces = self.surfaces_beton() + self.surfaces_cloisons()
        return unary_union([self.contour_beton()] + [surface for source, surface in surfaces if source is not mur]).buffer(TOLERANCE_PX)

    def objets_poses(self) -> list[dict]:
        """Les equipements, les meubles et les radiateurs (les plans de travail sont a part)."""
        return self.equipements + self.mobilier + self.radiateurs

    def surfaces_cloisons(self) -> list[tuple[Mur | None, Polygon]]:
        """Surface de chaque cloison, de la colonne et de chaque verriere, avec son mur ; celle d'un coin de joint en biais n'a pas de mur (None)."""
        surfaces = [(m, m.surface()) for m in self.cloisons + self.colonne + self.verrieres]
        surfaces += [(None, coin_joint(p, w)) for p, w in self.joints_biais]
        return surfaces

    def murs(self, avec_tirets: bool = True) -> list[BaseGeometry]:
        """Surfaces des murs et des traits qui ferment les zones (contour, beton, cloisons, limites ouvertes, faux murs).
        Sans les faux murs en tirets (limites fictives entre deux espaces ouverts) quand avec_tirets est False : un meuble peut les traverser."""
        murs = [self.beton()]
        murs += [surface for _, surface in self.surfaces_cloisons()]
        murs += [m.axe().buffer(EPS, cap_style="flat") for m in self.limites_ouvertes]
        murs += [m.axe().buffer(EPS, cap_style="flat") for m in self.faux_murs if avec_tirets or m.style != "tirets"]
        return murs

    def zones(self) -> dict[str, Polygon]:
        """La zone fermee (polygone en px) de chaque piece ou zone hors total, calculee par shapely sur les murs tels qu'ils sont dessines."""
        interieur = Polygon(self.contour)
        # une fermeture de TOLERANCE_PX bouche les fentes de quelques millipixels entre deux murs qui se touchent (coordonnees en metres arrondies au mm) sans changer les surfaces
        murs = unary_union(self.murs()).buffer(TOLERANCE_PX).buffer(-TOLERANCE_PX)
        zones = list(get_parts(interieur.difference(murs)))  # get_parts : sans mur interieur, le logement est une seule zone, un Polygon
        res = {}
        cles_par_zone: list[list[str]] = [[] for _ in zones]
        for k, (x, y) in self.points.items():
            trouvees = [i for i, z in enumerate(zones) if z.contains(Point(x, y))]
            if len(trouvees) != 1:
                raise SystemExit(f"la zone '{k}' n'est pas fermee ou son point tombe dans un mur")
            res[k] = zones[trouvees[0]]
            cles_par_zone[trouvees[0]].append(k)
        for cles in cles_par_zone:
            if len(cles) > 1:
                raise SystemExit(f"{', '.join(cles[:-1])} et {cles[-1]} sont dans la meme zone fermee : un mur ne va pas jusqu'au suivant (cles cloisons, faux_murs...), ou un point est mal place")
        sans_nom = [zone.representative_point() for zone, cles in zip(zones, cles_par_zone) if not cles]
        if sans_nom:
            raise SystemExit("\n".join(f"la zone fermee autour du point ({m_x(p.x):.2f}, {m_y(p.y):.2f}) n'a pas de nom : "
                                       "ajouter une piece (cle pieces) ou une zone hors total (cle zones_hors_total) qui contient ce point" for p in sans_nom))
        return res

    def nets(self) -> dict[str, float]:
        """Surface nette de chaque zone fermee (m2) ;
        la surface d'une piece qui en inclut d'autres (cle "inclut") les contient, et les zones incluses restent listees."""
        res = {k: z.area / (self.S * self.S) for k, z in self.zones().items()}
        for piece, incluses in self.inclus.items():
            res[piece] += sum(res[z] for z in incluses)
        return res

    def total(self, nets: dict[str, float]) -> float:
        """Surface totale (m2) : la somme des pieces de `nets` (le resultat de nets()), sans les zones hors total."""
        return sum(nets[k] for k in self.noms)

    def libelles_hors_total(self) -> dict[str, str]:
        """Pour chaque zone mesuree qui n'est pas une piece : "hors total", ou "compris dans <piece>" quand une piece l'inclut."""
        dans = {z: self.noms[piece][0] for piece, zones in self.inclus.items() for z in zones}
        return {k: f"compris dans {dans[k]}" if k in dans else "hors total" for k in self.points if k not in self.noms}

    def cotes(self, exterieur: bool = False) -> list[tuple[Pt, Pt, Pt, float]]:
        """Pour chaque mur du contour : debut et fin de la face interieure (px), normale sortante, longueur de la face (m), celle que mesure un metre laser.
        Avec exterieur, la face exterieure (le tableau des murs donne les deux)."""
        cote_face = 1 if exterieur else -1  # la face est a l'exterieur (+) ou a l'interieur (-) de l'axe du mur
        n = len(self.contour)
        interieur = Polygon(self.contour)
        h = self.te / 2
        droites = []  # (point sur la face interieure, direction, normale sortante)
        for i in range(n):
            (ax, ay), (bx, by) = self.contour[i], self.contour[(i + 1) % n]
            longueur = math.hypot(bx - ax, by - ay)
            ux, uy = (bx - ax) / longueur, (by - ay) / longueur
            nx, ny = uy, -ux
            if interieur.contains(Point(ax + (bx - ax) / 2 + nx * h, ay + (by - ay) / 2 + ny * h)):
                nx, ny = -nx, -ny
            droites.append(((ax + cote_face * nx * h, ay + cote_face * ny * h), (ux, uy), (nx, ny)))
        sommets = []  # sommet i = coin interieur entre le mur i-1 et le mur i
        for i in range(n):
            (px, py), (ux, uy), _ = droites[i - 1]
            (qx, qy), (vx, vy), _ = droites[i]
            t = ((qx - px) * vy - (qy - py) * vx) / (ux * vy - uy * vx)
            sommets.append((px + t * ux, py + t * uy))
        return [(sommets[i], sommets[(i + 1) % n], droites[i][2], math.dist(sommets[i], sommets[(i + 1) % n]) / self.S) for i in range(n)]


MATELAS_M = 0.25  # epaisseur du matelas, la meme pour tous les lits
CADRE_LIT_M = 0.10  # epaisseur du cadre sous le matelas d'un lit haut (supposee)


def etage(e: dict) -> tuple[float, float]:
    """Hauteurs (dessous, dessus) en m d'un objet qui a un `hauteur_m` : de `base_m` (0 sans lui) a `base_m + hauteur_m`. Un lit haut (champ `poteaux_m`)
    commence sous son cadre, a `couchage_m` - MATELAS_M - CADRE_LIT_M : l'espace dessous est libre (un bureau s'y glisse), ses poteaux mis a part."""
    if "poteaux_m" in e:
        return e["couchage_m"] - MATELAS_M - CADRE_LIT_M, e["hauteur_m"]
    base = e.get("base_m", 0.0)
    return base, base + e["hauteur_m"]


def repere_segment(debut: Pt, fin: Pt) -> tuple[float, Pt, Pt]:
    """La longueur du segment de `debut` a `fin`, son vecteur unitaire u (de debut vers fin) et la normale n = (-u_y, u_x), u tourne d'un quart de tour."""
    longueur = math.dist(debut, fin)
    u = ((fin[0] - debut[0]) / longueur, (fin[1] - debut[1]) / longueur)
    return longueur, u, (-u[1], u[0])


def sens_interieur(interieur: Polygon, debut: Pt, fin: Pt, n: Pt) -> int:
    """1 si la normale unitaire n d'une ouverture de `debut` a `fin` pointe vers l'interieur du logement (`interieur`, le polygone du contour), -1 sinon."""
    milieu = ((debut[0] + fin[0]) / 2, (debut[1] + fin[1]) / 2)
    return 1 if interieur.contains(Point(milieu[0] + n[0], milieu[1] + n[1])) else -1


def faces_du_mur(opaque: BaseGeometry, debut: Pt, fin: Pt) -> tuple[float, float]:
    """Les positions (px) des deux faces du mur d'une ouverture de `debut` a `fin`, sur la normale n de repere_segment, depuis l'axe :
    le mur plein `opaque` est continu sous les ouvertures (voir ouvertures de rendu/maquette.py), une perpendiculaire au milieu de l'ouverture le traverse d'une face a l'autre."""
    longueur, _, (nx, ny) = repere_segment(debut, fin)
    milieu = Point((debut[0] + fin[0]) / 2, (debut[1] + fin[1]) / 2)
    portee = longueur  # plus long que l'epaisseur de tout mur qui porte une ouverture
    coupe = LineString([(milieu.x - nx * portee, milieu.y - ny * portee), (milieu.x + nx * portee, milieu.y + ny * portee)]).intersection(opaque)
    morceau = next(m for m in get_parts(coupe) if m.distance(milieu) < TOLERANCE_PX)
    t = sorted((x - milieu.x) * nx + (y - milieu.y) * ny for x, y in morceau.coords)
    return t[0], t[-1]


def bout_battant(charniere: Pt, autre: Pt, sens: str) -> Pt:
    """Bout du battant ouvert (a angle droit du mur, meme oblique, du cote de `sens`). Un sens le long du mur arrete le programme."""
    r, _, (nx, ny) = repere_segment(charniere, autre)
    dx, dy = DIRECTIONS[sens]
    vers = nx * dx + ny * dy
    if abs(vers) < 1e-6:
        raise SystemExit(f"battant de charniere {charniere} : le sens d'ouverture {sens!r} est le long du mur, il faut un sens qui s'en ecarte")
    if vers < 0:
        nx, ny = -nx, -ny
    return charniere[0] + nx * r, charniere[1] + ny * r


def balayage(charniere: Pt, autre: Pt, sens: str) -> Polygon:
    """Quart de disque balaye par le battant, de la porte fermee a la porte ouverte."""
    return arc_balaye(charniere, autre, bout_battant(charniere, autre, sens))


def arc_balaye(charniere: Pt, autre: Pt, bout: Pt) -> Polygon:
    """Quart de disque balaye par un vantail (porte ou fenetre) de son bord ferme `autre` a son bout ouvert `bout`."""
    ox, oy = bout
    r = math.dist(charniere, autre)
    a0 = math.atan2(autre[1] - charniere[1], autre[0] - charniere[0])
    da = math.atan2(oy - charniere[1], ox - charniere[0]) - a0
    da = (da + math.pi) % (2 * math.pi) - math.pi  # le plus court chemin (un quart de tour)
    return Polygon([charniere] + [(charniere[0] + r * math.cos(a0 + da * i / 12), charniere[1] + r * math.sin(a0 + da * i / 12)) for i in range(13)])


def cote_du_plan(normale: tuple[float, float]) -> str:
    """Cote du plan (image) que regarde la face exterieure d'un mur, avec " (oblique)" pour un mur en biais : l'orientation geographique n'est pas connue."""
    nx, ny = normale
    if abs(ny) > 0.5:
        cote = "haut" if ny < 0 else "bas"
    else:
        cote = "droite" if nx > 0 else "gauche"
    return cote + (" (oblique)" if abs(nx) > 0.05 and abs(ny) > 0.05 else "")


def fenetres(plan: Plan) -> list[dict]:
    """Les fenetres : numero (entier, F3 -> 3), facade (le cote du plan que regarde son mur), longueur (m, arrondie au cm)."""
    interieur = Polygon(plan.contour)
    res = []
    for numero, debut, fin in plan.fenetres:
        _, _, n = repere_segment(debut, fin)
        sens = sens_interieur(interieur, debut, fin, n)
        res.append({"numero": int(numero[1:]), "facade": cote_du_plan((-sens * n[0], -sens * n[1])), "longueur_m": round(math.dist(debut, fin) / plan.S, 2)})
    return res


def partie_libre(axe: LineString, autres: BaseGeometry) -> tuple[Pt, Pt]:
    """Debut et fin de l'axe d'un mur une fois retirees les surfaces des murs qu'il rejoint : de face a face.
    Un mur rejoint par le milieu garde toute sa longueur (on prend du premier au dernier morceau qui reste de l'axe)."""
    libre = axe.difference(autres)
    if libre.is_empty:
        raise SystemExit("un mur est entierement dans d'autres murs")
    positions = [axe.project(Point(c)) for g in getattr(libre, "geoms", [libre]) for c in g.coords]
    return axe.interpolate(min(positions)).coords[0], axe.interpolate(max(positions)).coords[0]


def avec_bouts_carres(axe: LineString, demi: float) -> LineString:
    """L'axe d'un mur prolonge de `demi` (sa demi-epaisseur) a chaque bout : l'axe d'un mur dont les bouts sont carres."""
    (ax, ay), (bx, by) = axe.coords
    longueur = math.hypot(bx - ax, by - ay)
    ux, uy = (bx - ax) / longueur * demi, (by - ay) / longueur * demi
    return LineString([(ax - ux, ay - uy), (bx + ux, by + uy)])


def longueurs_murs(plan: Plan) -> list[dict]:
    """Une entree par mur numerote : numero, genre (celui du Mur), epaisseur_m (None pour une separation sans epaisseur),
    interieur_m (de face a face ; pour un mur exterieur, la face interieure), exterieur_m (mur exterieur seulement), debut et fin (px) de la partie libre (pour un mur exterieur, de sa face interieure)."""
    interieures, exterieures = plan.cotes(), plan.cotes(exterieur=True)
    res = []
    for i, m in enumerate(plan.murs_numerotes):  # les murs exterieurs viennent d'abord, dans l'ordre du contour : i est leur indice dans interieures
        mur = {"numero": m.numero, "genre": m.genre, "epaisseur_m": None if m.epaisseur is None else m.epaisseur / plan.S}
        if m.genre == "exterieur":
            res.append({**mur, "interieur_m": interieures[i][3], "exterieur_m": exterieures[i][3], "debut": interieures[i][0], "fin": interieures[i][1]})
            continue
        axe = m.axe()
        if m.genre == "beton":  # bouts carres : le mur commence une demi-epaisseur avant le bout de son axe ; sans elle, un mur qui part de la face d'une cloison n'aurait aucune longueur de face
            axe = avec_bouts_carres(axe, m.epaisseur / 2)
        debut, fin = partie_libre(axe, plan.autres_murs(m))
        res.append({**mur, "interieur_m": math.dist(debut, fin) / plan.S, "debut": debut, "fin": fin})
    return res


def cotes_mobilier(plan: Plan, demandes: list[dict]) -> list[tuple[str, float, float, float, float]]:
    """Cote de chaque meuble demande (id, direction nord/sud/est/ouest) jusqu'au premier mur dans cette direction, depuis le milieu du bord du meuble."""
    murs = unary_union(plan.murs(avec_tirets=False))
    cotes = []
    for d in demandes:
        points = next((e["polygone"] for e in plan.mobilier if e["id"] == d["meuble"]), None)
        if points is None:
            raise SystemExit(f"cotes_mobilier : le meuble {d['meuble']} n'est pas dans la cle mobilier")
        if d["direction"] not in DIRECTIONS:
            raise SystemExit(f"cotes_mobilier : direction {d['direction']!r} inconnue pour {d['meuble']} (attendu : {', '.join(DIRECTIONS)})")
        x1, y1, x2, y2 = Polygon(points).bounds
        dx, dy = DIRECTIONS[d["direction"]]
        depart = Point((x1 + x2) / 2 + dx * (x2 - x1) / 2, (y1 + y2) / 2 + dy * (y2 - y1) / 2)
        rayon = LineString([depart, (depart.x + dx * 1000, depart.y + dy * 1000)])
        arrivee = nearest_points(depart, rayon.intersection(murs))[1]
        cotes.append((f"{d['meuble']}_{d['direction']}", depart.x, depart.y, arrivee.x, arrivee.y))
    return cotes


def sol_libre(plan: Plan) -> BaseGeometry:
    """Le sol ou l'on passe : l'interieur du contour moins les murs (sans les faux murs en tirets, que l'on traverse), les equipements, le mobilier,
    les radiateurs et les plans de travail."""
    objets = [Polygon(e["polygone"]) for e in plan.objets_poses() + plan.plans_de_travail]
    return Polygon(plan.contour).difference(unary_union(plan.murs(avec_tirets=False) + objets))


def espace_libre(plan: Plan) -> BaseGeometry:
    """L'interieur du contour moins les murs en beton, les cloisons, la colonne et les verrieres : l'espace que traverse un metre laser.
    Les portes sont ouvertes : un trait de porte fermee ou un faux mur ne coupe pas une mesure."""
    return Polygon(plan.contour).difference(plan.murs_pleins())


def morceaux(ligne: LineString, forme: BaseGeometry) -> list[LineString]:
    """Les morceaux de la ligne qui sont dans la forme."""
    dedans = ligne.intersection(forme)
    return [g for g in getattr(dedans, "geoms", [dedans]) if g.geom_type == "LineString" and not g.is_empty]


def morceau_contenant(ligne: LineString, forme: BaseGeometry, point: Point) -> LineString | None:
    """Le morceau de la ligne, dans la forme, qui contient le point ; None si le point n'est pas dans la forme."""
    return next((g for g in morceaux(ligne, forme) if g.distance(point) < 1e-6), None)


def entre_faces(libre: BaseGeometry, point: Pt, sens: str) -> LineString | None:
    """Le segment horizontal ou vertical (sens : "horizontale" ou "verticale") qui passe par le point et va d'une face de mur a l'autre, dans l'espace libre
    (voir espace_libre) : ce que mesure un metre laser, de gauche a droite ou de haut en bas. None si le point est dans un mur."""
    if sens not in ("horizontale", "verticale"):
        raise SystemExit(f"sens {sens!r} inconnu (attendu : horizontale ou verticale)")
    x, y = point
    droite = LineString([(x - 1000, y), (x + 1000, y)]) if sens == "horizontale" else LineString([(x, y - 1000), (x, y + 1000)])
    return morceau_contenant(droite, libre, Point(x, y))


def cotes_interieures(plan: Plan) -> list[tuple[Pt, Pt, str, float]]:
    """Cote de chaque entree de la cle cotes_interieures (un point et un sens) : (debut, fin, sens, longueur en m) du segment qui passe par le point,
    d'une face de mur a l'autre (voir entre_faces). Un point dans un mur arrete le programme.
    La longueur est arrondie a 0,1 mm, la precision des coordonnees : l'epaisseur d'un mur, arrondie au millieme de px, deplace une face de quelques
    microns, ce qui ferait ecrire 0,90 m pour un espace de 0,905 m dans les donnees."""
    libre = espace_libre(plan)
    cotes = []
    for rang, (point, sens) in enumerate(plan.cotes_interieures, start=1):
        segment = entre_faces(libre, point, sens)
        if segment is None:
            raise SystemExit(f"cote interieure {rang} : le point tombe dans un mur")
        cotes.append((segment.coords[0], segment.coords[-1], sens, round(segment.length / plan.S, 4)))
    return cotes


def passages(plan: Plan) -> list[tuple[int, Pt, Pt, str]]:
    """Le passage de chaque faux mur en tirets : (rang du faux mur dans la cle faux_murs, debut, fin, nature) de la plus longue partie de son trait qui reste libre
    (voir sol_libre), du debut vers la fin du faux mur. C'est la regle de la cote ecrite a la place du trait ; un trait entierement couvert n'a pas de passage.
    nature : ce qui borne le passage et donne sa couleur a la cote, le premier de cette liste que touche l'un des deux bouts : "equipement" (ou plan de travail),
    "mobilier", "radiateur", "separation" (verriere ou faux mur plein, le passage les prolonge), sinon "mur"."""
    libre, bornes = sol_libre(plan), bornes_des_cotes(plan)
    res = []
    for rang, m in enumerate(plan.faux_murs, start=1):
        if m.style != "tirets":
            continue
        axe = m.axe()
        segments = morceaux(axe, libre)
        if segments:
            plus_long = max(segments, key=lambda g: g.length)
            debut, fin = sorted((plus_long.coords[0], plus_long.coords[-1]), key=lambda p: axe.project(Point(p)))
            res.append((rang, debut, fin, nature_de_la_cote(bornes, debut, fin)))
    return res


def bornes_des_cotes(plan: Plan) -> list[tuple[str, BaseGeometry]]:
    """Les formes qui donnent sa nature a une cote calculee, par priorite : (nature, forme). Voir nature_de_la_cote."""
    objets = [("equipement", plan.equipements + plan.plans_de_travail), ("mobilier", plan.mobilier), ("radiateur", plan.radiateurs)]
    bornes = [(nature, Polygon(e["polygone"])) for nature, liste in objets for e in liste]
    return bornes + [("separation", v.surface()) for v in plan.verrieres] + [("separation", m.axe()) for m in plan.faux_murs if m.style == "plein"]


def nature_de_la_cote(bornes: list[tuple[str, BaseGeometry]], debut: Pt, fin: Pt) -> str:
    """Nature de la premiere borne (voir bornes_des_cotes) que touche l'un des deux bouts de la cote ; "mur" si aucune : la cote va d'un mur a un autre."""
    bouts = MultiPoint([debut, fin])
    return next((nature for nature, forme in bornes if forme.distance(bouts) < TOLERANCE_PX), "mur")


def segment_libre(libre: BaseGeometry, x1: float, y1: float, x2: float, y2: float) -> LineString | None:
    """La partie du segment qui reste libre (voir sol_libre) et qui contient son milieu : la largeur d'un couloir, d'un obstacle a l'autre.
    None si le milieu du segment est dans un mur ou sous un objet."""
    return morceau_contenant(LineString([(x1, y1), (x2, y2)]), libre, Point((x1 + x2) / 2, (y1 + y2) / 2))


def cotes_couloirs(plan: Plan) -> list[tuple[int, Pt, Pt, str]]:
    """Cote de chaque couloir marque "cote" (cle couloirs) : (rang du couloir, debut, fin, nature) de la partie libre de son segment, celle que mesure controles().
    nature : comme pour un passage. Un couloir dont le milieu n'est pas libre n'a pas de cote (controles() ecrit 0,00 m)."""
    libre, bornes = sol_libre(plan), bornes_des_cotes(plan)
    res = []
    for rang, (_, x1, y1, x2, y2, avec_cote, _) in enumerate(plan.couloirs, start=1):
        segment = segment_libre(libre, x1, y1, x2, y2) if avec_cote else None
        if segment is not None:
            debut, fin = segment.coords[0], segment.coords[-1]
            res.append((rang, debut, fin, nature_de_la_cote(bornes, debut, fin)))
    return res


def cotes_profondeur(plan: Plan) -> list[tuple[str, Pt, Pt]]:
    """Cote de profondeur de chaque plan de travail qui porte la cle "profondeur" (un point du plan de travail) : (id, debut, fin) de la plus courte traversee
    du polygone qui passe par ce point, parmi les traversees perpendiculaires a l'un de ses cotes."""
    cotes = []
    for e in plan.plans_de_travail:
        if "profondeur" not in e:
            continue
        point, points = Point(e["profondeur"]), e["polygone"]
        traversees = []
        for (x1, y1), (x2, y2) in zip(points, points[1:] + points[:1]):
            longueur = math.hypot(x2 - x1, y2 - y1)
            nx, ny = (y2 - y1) / longueur * 1000, (x1 - x2) / longueur * 1000  # perpendiculaire a ce cote, plus longue que le plan
            traversee = morceau_contenant(LineString([(point.x - nx, point.y - ny), (point.x + nx, point.y + ny)]), Polygon(points), point)
            if traversee is not None:
                traversees.append(traversee)
        if not traversees:
            raise SystemExit(f"plan de travail {e['id']} : le point de la cle profondeur n'est pas dans le plan de travail")
        plus_courte = min(traversees, key=lambda g: g.length)
        debut, fin = sorted((plus_courte.coords[0], plus_courte.coords[-1]))  # meme ordre quel que soit le cote qui a donne la traversee
        cotes.append((e["id"], debut, fin))
    return cotes


def traversees(plan: Plan) -> list[tuple[str, str, Pt]]:
    """Les passages des tuyaux dans les murs, calcules sur le dessin : (id du tuyau, numero du mur, centre en px de la partie du tuyau dans le mur) pour chaque tuyau
    et chaque mur numerote qui a une epaisseur dont la surface, amincie de TOLERANCE_PX de chaque cote, coupe le trace : un tuyau qui touche une face, ou la longe, n'y entre que d'un arrondi et ne compte pas. Dans l'ordre des tuyaux, puis des murs."""
    res = []
    murs = [(m.numero, m.surface().buffer(-TOLERANCE_PX)) for m in plan.murs_numerotes if m.epaisseur is not None]
    for ident, _, points, _ in plan.tuyaux:
        trace = LineString(points)
        for numero, surface in murs:
            dedans = trace.intersection(surface)
            if dedans.length > 0:
                res.append((ident, numero, (dedans.centroid.x, dedans.centroid.y)))
    return res


def arrivees_condamnees(plan: Plan) -> list[str]:
    """Les id des arrivees d'eau d'un plan qui a des tuyaux et dont aucune alimentation (froide ou chaude) ne part, a 1 cm pres du premier point : celles a condamner.
    Un plan sans tuyau (le plan actuel) n'en a pas : ses arrivees sont toutes existantes."""
    if not plan.tuyaux:
        return []
    departs = [points[0] for _, genre, points, _ in plan.tuyaux if genre != "evacuation"]
    return [i for i, _, x, y, _ in plan.arrivees_eau if not any(au_cm_pres(d, (x, y), plan.S) for d in departs)]


def pieces_au_dessus(plan: Plan) -> list[tuple[str, float]]:
    """Les pieces du logement que le box recoupe : (nom, surface en m2 de l'intersection), de la plus grande a la plus petite."""
    box = Polygon(plan.garage["limites"])
    zones = plan.zones()
    recoupe = [(plan.noms[k][0], zones[k].intersection(box).area / (plan.S * plan.S)) for k in plan.noms]
    return sorted(((nom, m2) for nom, m2 in recoupe if m2 > 0.005), key=lambda p: -p[1])


def surface_terrasse(plan: Plan, terrasse: dict) -> Polygon:
    """La surface de la terrasse (px), calculee par shapely : le polygone ferme par ses limites, moins le logement et ses murs exterieurs
    (la ligne brisee s'arrete sur la face d'un mur : le segment qui la ferme traverse le mur). Hors du total des pieces."""
    return Polygon(terrasse["limites"]).difference(unary_union([Polygon(plan.contour), plan.contour_beton()]))


def surface_amenagement(plan: Plan, zone: dict) -> float:
    """La surface en m2 d'un amenagement de la terrasse (son polygone ferme), calculee par shapely."""
    return Polygon(zone["limites"]).area / plan.S ** 2


def surface_box(plan: Plan) -> float:
    """La surface en m2 du box (son polygone ferme, tel qu'il est dessine), calculee par shapely. Hors du total des pieces."""
    return Polygon(plan.garage["limites"]).area / plan.S ** 2

