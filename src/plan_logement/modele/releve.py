"""Mesures au metre laser (donnees/releve-actuel.json) comparees au plan dessine : ecarts (commande ecarts) et valeurs relevees (en rouge dans les tableaux sinon).

Pour chaque mesure, la longueur du dessin est celle du segment d'espace libre (entre deux faces de mur) qui passe par le point donne,
le long d'une horizontale ou d'une verticale : le meme calcul que pour une cote interieure du plan (entre_faces de modele/plan.py).
Aucune donnee n'est modifiee."""
from typing import NamedTuple

from shapely.geometry import LineString
from shapely.geometry.base import BaseGeometry

from plan_logement.donnees.axes import ECHELLE_PX_PAR_M, px_x, px_y, valeur_m
from plan_logement.modele.plan import (
    Plan,
    Pt,
    entre_faces,
    espace_libre,
    verifier_numeros_connus,
)

TOLERANCE_RELEVE_M = 0.01  # ecart (m) au-dela duquel une cote n'est pas confirmee par une mesure : bouts sur d'autres faces, ou longueur differente
# statut de la longueur d'un mur face au releve : la regle est dans statut_mur
MUR_CONFIRME = "confirme"
MUR_NON_MESURABLE = "non_mesurable"
MUR_NON_RELEVE = "non_releve"


class ReleveLaser(NamedTuple):
    """Ce que les tableaux des plans lisent du releve laser pour mettre en rouge (ou en gris) les valeurs qu'il ne confirme pas (releve_des_tableaux)."""
    segments: list[tuple[Pt, Pt, float]]  # segments_releves : bouts (px) sur le plan actuel et longueur mesuree (m) de chaque mesure
    par_mur: dict[str, float]  # longueurs_par_mur : numero de mur -> longueur mesuree (m), cles troncons et le_long
    non_mesurables: dict[str, str]  # cle non_mesurables : numero de mur -> raison
    menuiseries: dict[str, dict]  # cle menuiseries, par numero (F1, D3...)


def segment_dessine(libre: BaseGeometry, axes: dict, mesure: dict) -> LineString:
    """Segment (px) entre les deux faces du dessin, le long de la droite horizontale ou verticale de la mesure. libre : espace_libre() du plan actuel."""
    x_m, y_m = (valeur_m(v, axes[d], mesure["id"]) for v, d in zip(mesure["point"], "xy"))
    segment = entre_faces(libre, (px_x(x_m), px_y(y_m)), mesure["sens"])
    if segment is None:
        raise SystemExit(f"mesure {mesure['id']} : le point tombe dans un mur")
    return segment


def longueur_dessinee(libre: BaseGeometry, axes: dict, mesure: dict) -> float:
    """Longueur (m) du segment dessine de la mesure (voir segment_dessine)."""
    return segment_dessine(libre, axes, mesure).length / ECHELLE_PX_PAR_M


def longueur_mesuree(mesure: dict) -> float:
    """Longueur mesuree (m), l'epaisseur de cloison comprise dans la mesure (dont_m) retranchee."""
    return mesure["mesure_m"] - mesure.get("dont_m", 0.0)


def segments_releves(libre: BaseGeometry, axes: dict, mesures: list[dict]) -> list[tuple[Pt, Pt, float]]:
    """Pour chaque mesure : debut et fin (px) de son segment dessine sur le plan actuel, et la longueur mesuree (m)."""
    releves = []
    for m in mesures:
        segment = segment_dessine(libre, axes, m)
        releves.append((segment.coords[0], segment.coords[-1], longueur_mesuree(m)))
    return releves


def cote_relevee(debut: Pt, fin: Pt, longueur_m: float, releves: list[tuple[Pt, Pt, float]]) -> bool:
    """Vrai si une mesure confirme la cote : meme sens (horizontale ou verticale), bouts sur les memes faces (a TOLERANCE_RELEVE_M pres le long de la cote ;
    la mesure peut passer ailleurs entre deux murs paralleles) et longueur mesuree egale a longueur_m a TOLERANCE_RELEVE_M pres.
    Une cote en biais n'est jamais confirmee ici : les mesures sont horizontales ou verticales (un mur en biais l'est par la cle le_long, voir somme_relevee)."""
    tolerance = TOLERANCE_RELEVE_M * ECHELLE_PX_PAR_M
    if abs(fin[1] - debut[1]) < tolerance:
        rang = 0  # cote horizontale : on compare les x des bouts
    elif abs(fin[0] - debut[0]) < tolerance:
        rang = 1  # cote verticale : on compare les y
    else:
        return False
    bouts = sorted((debut[rang], fin[rang]))
    for a, b, mesure_m in releves:
        if abs(b[rang] - a[rang]) < abs(b[1 - rang] - a[1 - rang]):  # la mesure n'est pas dans le sens de la cote
            continue
        if all(abs(c - m) <= tolerance for c, m in zip(bouts, sorted((a[rang], b[rang])))) and abs(mesure_m - longueur_m) <= TOLERANCE_RELEVE_M:
            return True
    return False


def longueurs_par_troncons(troncons: dict[str, dict], mesures: list[dict]) -> dict[str, float]:
    """Longueur mesuree (m) de chaque mur que la cle troncons du releve rend en plusieurs visees : somme des mesures citees (longueur_mesuree) plus plus_m,
    l'epaisseur supposee des cloisons qui coupent le mur. Une mesure citee absente de la cle mesures arrete le programme."""
    par_id = {m["id"]: m for m in mesures}
    for numero, troncon in troncons.items():
        inconnues = [i for i in troncon["mesures"] if i not in par_id]
        if inconnues:
            raise SystemExit(f"troncons {numero} : mesure inconnue dans la cle mesures : {', '.join(inconnues)}")
    return {numero: sum(longueur_mesuree(par_id[i]) for i in t["mesures"]) + t["plus_m"] for numero, t in troncons.items()}


def longueurs_par_mur(releve: dict) -> dict[str, float]:
    """Longueur mesuree (m) de chaque mur que le releve donne par son numero : cle troncons (longueurs_par_troncons) et cle le_long (une visee le long d'un mur
    en biais, de face a face : une mesure de la cle mesures est horizontale ou verticale et ne le suit pas)."""
    le_long = {numero: m["mesure_m"] for numero, m in releve.get("le_long", {}).items()}
    return longueurs_par_troncons(releve.get("troncons", {}), releve["mesures"]) | le_long


def verifier_ids(releve: dict, nom: str) -> None:
    """Arrete le programme, en nommant le fichier `nom`, si deux entrees de la cle mesures, ou deux de la cle menuiseries, ont le meme id : la derniere remplacerait l'autre."""
    for cle in ("mesures", "menuiseries"):
        ids = [entree["id"] for entree in releve.get(cle, [])]
        doubles = sorted({i for i in ids if ids.count(i) > 1})
        if doubles:
            raise SystemExit(f"{nom} : id en double {', '.join(doubles)} (cle {cle})")


def verifier_numeros(releve: dict, actuel: Plan) -> None:
    """Arrete le programme si le releve nomme un mur, une fenetre ou une porte que le plan actuel n'a pas : la mesure serait ignoree sans message."""
    murs = {m.numero for m in actuel.murs_numerotes}
    for cle in ("troncons", "le_long", "non_mesurables"):
        verifier_numeros_connus(f"releve laser du plan actuel, {cle}", releve.get(cle, {}), murs, "un mur")
    ouvertures = {numero for numero, _, _ in actuel.menuiseries()}
    verifier_numeros_connus("releve laser du plan actuel, menuiseries", [m["id"] for m in releve.get("menuiseries", [])], ouvertures, "une fenetre ni une porte")


def releve_des_tableaux(releve: dict, actuel: Plan, axes: dict) -> ReleveLaser:
    """Les valeurs du releve laser (donnees/releve-actuel.json lu) que les tableaux comparent au dessin. actuel et axes : le plan actuel, sur lequel les mesures
    ont ete faites, et sa cle axes. Un numero inconnu de ce plan arrete le programme (verifier_numeros)."""
    verifier_numeros(releve, actuel)
    return ReleveLaser(segments_releves(espace_libre(actuel), axes, releve["mesures"]), longueurs_par_mur(releve), releve.get("non_mesurables", {}),
                       {m["id"]: m for m in releve.get("menuiseries", [])})


def hauteurs_connues(releve: list[dict], supposees: dict[str, dict]) -> dict[str, dict]:
    """Numero -> hauteurs (allege_m, linteau_m) d'une menuiserie : celles du releve (sa cle menuiseries), completees par `supposees` (cle hauteurs_menuiseries d'un
    JSON de plan). Un linteau donne par les deux sources arrete le programme."""
    mesurees = {m["id"]: m for m in releve}
    doubles = sorted(numero for numero in supposees if "linteau_m" in mesurees.get(numero, {}))
    if doubles:
        raise SystemExit(f"hauteur de menuiserie donnee deux fois (releve laser et hauteurs_menuiseries) : {', '.join(doubles)} ; une seule source")
    return {**mesurees, **{numero: {**mesurees.get(numero, {}), **h} for numero, h in supposees.items()}}


def somme_relevee(numero: str, longueur_m: float, par_mur: dict[str, float]) -> bool:
    """Vrai si le mur a une longueur mesuree par son numero (longueurs_par_mur : cle troncons ou le_long du releve) qui vaut longueur_m a TOLERANCE_RELEVE_M pres.
    Une mesure seule ne couvre pas un mur coupe par une cloison qui s'y appuie (la visee ne la traverse pas), ni un mur en biais."""
    mesuree = par_mur.get(numero)
    return mesuree is not None and abs(mesuree - longueur_m) <= TOLERANCE_RELEVE_M


def statut_mur(mur: dict, releve: ReleveLaser) -> str:
    """Statut de la longueur d'un mur (une entree de longueurs_murs de modele/plan.py : numero, debut, fin, interieur_m) face au releve :
    MUR_CONFIRME quand une mesure (cote_relevee) ou sa longueur mesuree par numero (somme_relevee : somme de ses troncons, ou visee le long d'un mur en biais)
    la confirme, sinon MUR_NON_MESURABLE quand le mur est dans la cle non_mesurables du releve, sinon MUR_NON_RELEVE."""
    if cote_relevee(mur["debut"], mur["fin"], mur["interieur_m"], releve.segments) or somme_relevee(mur["numero"], mur["interieur_m"], releve.par_mur):
        return MUR_CONFIRME
    return MUR_NON_MESURABLE if mur["numero"] in releve.non_mesurables else MUR_NON_RELEVE


def largeur_relevee(numero: str, largeur_m: float, menuiseries: dict[str, dict]) -> bool:
    """Vrai si la menuiserie (F1, D3...) est dans la cle menuiseries du releve et que sa largeur mesuree vaut largeur_m a TOLERANCE_RELEVE_M pres."""
    mesure = menuiseries.get(numero)
    return mesure is not None and abs(mesure["largeur_m"] - largeur_m) <= TOLERANCE_RELEVE_M
