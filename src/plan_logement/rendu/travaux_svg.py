"""SVG du plan de demolition et de construction : les murs interieurs par statut (a demolir, a creer, conserves), sur le beton et les menuiseries du plan actuel.

Les statuts viennent de modele/travaux.py ; les elements communs aux deux plans (fenetres et portes fixes, reperes, cotes du contour) de rendu/plan_svg.py.
"""
from pathlib import Path
from xml.sax.saxutils import escape

from shapely.geometry import Polygon
from shapely.ops import unary_union

from plan_logement.modele.plan import Battant, Coulissante, Plan
from plan_logement.modele.travaux import Troncon, surface
from plan_logement.rendu.plan_svg import (
    cotes_contour_els,
    entete_svg,
    menuiseries_fixes_els,
    porte_interieure_el,
    reperes_fixes_els,
)
from plan_logement.rendu.svg import (
    CREER_COL,
    DEMOLIR_COL,
    DEMOLIR_TRAIT,
    GRIS,
    LISERE,
    NOIR,
    TF,
    beton_el,
    f,
    indenter,
    layer,
    libelle_mur_el,
    mur_el,
    numero_mur_el,
    page_du_plan,
    sur_dalle_el,
    trace_d,
)


def ecrire_svg_travaux(actuel: Plan, futur: Plan, troncons: list[Troncon], coins: list[tuple[str, Polygon]], portes: list[tuple[str, Battant | Coulissante]],
                       sur_dalle: Polygon | None, cartouche: str, bande_bas: float, out: Path) -> None:
    """Ecrit le SVG du plan de demolition et de construction : la zone de la sur-dalle a deposer (sur_dalle, hachuree en jaune, sous les murs ; None : rien),
    beton, fenetres, portes fixes et reperes fixes en noir, puis les murs interieurs
    par statut (a demolir en jaune, a creer en vert, conserves en noir), les portes interieures de la couleur de leur statut, les noms des pieces du futur
    en gris et les numeros du futur. troncons, coins (des joints en biais) et portes viennent de modele/travaux.py ; la terrasse n'est pas dessinee ;
    cartouche : le calque de la bande du bas ; bande_bas : la hauteur ajoutee sous le plan (BANDE_SOUS_PLAN de generation.py, comme les autres plans). Les portes sont dessinees avant les murs : le rectangle blanc de leur ouverture n'efface pas le mur a demolir d'un percement."""
    remplissages = {"demolir": DEMOLIR_COL, "creer": CREER_COL, "conserve": NOIR}
    traits = {"demolir": DEMOLIR_TRAIT, "creer": CREER_COL, "conserve": NOIR}  # couleur d'un trait fin : porte, separation sans epaisseur
    fens, ports = menuiseries_fixes_els(actuel, NOIR)
    ports += [porte_interieure_el(actuel if statut == "demolir" else futur, p, traits[statut]) for statut, p in portes]
    beton = actuel.beton()
    murs = ""
    for statut, label in (("demolir", "a demolir"), ("creer", "a creer"), ("conserve", "conserves")):  # les murs conserves en dernier : un coin commun reste noir
        surfaces = [surface(t) for t in troncons if t.statut == statut and t.mur.epaisseur is not None] + [coin for s, coin in coins if s == statut]
        els = []
        if surfaces:  # une seule forme par statut, arretee a la face des murs en beton : pas de trait entre deux murs qui se touchent
            forme = unary_union(surfaces).difference(beton).buffer(-LISERE / 2, join_style="mitre")  # le lisere est pris dans l'epaisseur du mur : son bord est la face du mur
            style = f"fill:{remplissages[statut]};fill-rule:evenodd;stroke:{traits[statut]};stroke-width:{LISERE};stroke-linejoin:miter"
            els.append(f'<path id="murs-{statut}" d="{trace_d(forme)}" style="{style}" />')
        fins = [t for t in troncons if t.statut == statut and t.mur.epaisseur is None]
        els += [mur_el(i, *t.a, *t.b, TF, False, traits[statut], f"separation-{statut}") for i, t in enumerate(fins, start=1)]
        if els:
            murs += layer(statut, label, indenter(e for e in els))
    pieces = []
    for cle, (nom, _) in futur.noms.items():
        x, y, angle = futur.etiquettes[cle]
        rot = f' transform="rotate({f(angle)} {f(x)} {f(y)})"' if angle else ""
        pieces.append(f'<text x="{f(x)}" y="{f(y)}"{rot} style="font-size:4.4px;font-family:sans-serif;text-anchor:middle;fill:{GRIS}">{escape(nom)}</text>')
    numeros = [numero_mur_el(*n) for n in futur.numeros_murs + futur.numeros_menuiseries] + [libelle_mur_el(*lib) for lib in futur.libelles_murs]

    def calque(lid: str, label: str, els: list[str]) -> str:
        return layer(lid, label, indenter(e for e in els))

    zone = calque("sur-dalle", "sur-dalle a deposer", [sur_dalle_el(sur_dalle)]) if sur_dalle is not None else ""
    body = (zone + calque("murs", "murs", [beton_el(actuel, NOIR)]) + calque("fenetres", "fenetres", fens) + calque("portes", "portes", ports) + murs
            + calque("reperes", "reperes", reperes_fixes_els(actuel)) + calque("pieces", "pieces du plan futur", pieces)
            + calque("cotes", "cotes", cotes_contour_els(actuel, NOIR)) + calque("numeros-murs", "numeros des murs, portes et fenetres du plan futur", numeros)
            + cartouche + "</svg>\n")
    out.write_text(entete_svg(out.name, page_du_plan(actuel), bande_bas) + body, encoding="utf-8", newline="\n")
    print("ecrit", out)
