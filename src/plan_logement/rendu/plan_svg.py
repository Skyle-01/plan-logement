"""Assemblage du SVG d'un plan : en-tete, calque reference (le scan), un calque par type d'objet, vues, et fichier d'infos (surfaces, fenetres, contour).

Methode : le dessin est la seule source. Le modele (modele/plan.py) epaissit des axes de murs avec shapely et en tire les zones fermees et leurs surfaces ;
ce module les ecrit en SVG. Le repere du dessin est dans donnees/axes.py ; la pose du scan sur ce repere est la cle "scan" de actuel.json (docs/donnees.md).
"""
import base64
import json
import math
import re
import struct
from collections import Counter
from collections.abc import Collection
from pathlib import Path
from xml.sax.saxutils import escape

from shapely.geometry import Point

from plan_logement.modele.plan import (
    Battant,
    Coulissante,
    Plan,
    Pt,
    Symbole,
    arrivees_condamnees,
    bout_battant,
    cotes_couloirs,
    cotes_interieures,
    cotes_profondeur,
    fenetres,
    passages,
    traversees,
)
from plan_logement.rendu.svg import (
    COTE_CALCULEE_FLECHE,
    COTE_CALCULEE_TEXTE,
    COTE_CALCULEE_TRAIT,
    COTE_DECAL,
    COTES_ETIQUETTE,
    ELEC_COL,
    ELEC_EXISTANT_COL,
    ELEC_TAILLE,
    EQUIP_COL,
    FAUX_MUR_COL,
    MOBILIER_COL,
    NOIR,
    RADIATEUR_COL,
    TRANSLATE,
    VERRIERE_COL,
    Boite,
    Page,
    arrivee_eau_el,
    battant_el,
    beton_el,
    bouche_el,
    coffre_el,
    commande_el,
    cote_el,
    coulissante_el,
    electricite_el,
    equipement_el,
    evacuation_el,
    f,
    faux_mur_el,
    fenetre_el,
    indenter,
    joint_el,
    layer,
    libelle_mur_el,
    marque_elec,
    mur_el,
    numero_mur_el,
    ouverture_el,
    page_du_plan,
    porte_el,
    position_etiquette,
    repere_el,
    surface_el,
    traversee_el,
    tuyau_el,
    vantail_el,
)


def ecrire_infos(chemin: Path, plan: Plan, nets: dict[str, float]) -> None:
    fenetres_plan = fenetres(plan)
    infos = {
        "surface_totale_m2": round(plan.total(nets), 2),  # somme des pieces du plan
        "echelle_px_par_m": round(plan.S, 2),
        "epaisseur_murs_m": plan.epaisseur_murs_m,
        "epaisseur_cloisons_m": round(plan.tc / plan.S, 3),
        "nombre_de_pieces": sum(1 for _, g in plan.noms.values() if g == "piece"),
        "nombre_de_couloirs": sum(1 for _, g in plan.noms.values() if g == "couloir"),
        "pieces": [{"nom": plan.noms[k][0], "genre": plan.noms[k][1], "surface_m2": round(nets[k], 2)} for k in plan.noms],
        "zones_hors_total": [{"nom": k, "surface_m2": round(nets[k], 2), "libelle": libelle} for k, libelle in plan.libelles_hors_total().items()],  # libelle : "hors total" ou "compris dans <piece>"
        "contour_face_interieure_m": [round(c[3], 2) for c in plan.cotes()],
        **({"regroupements": [{"nom": nom, "surface_m2": round(sum(nets[k] for k in cles), 2)} for nom, cles in plan.regroupements]} if plan.regroupements else {}),
        "nombre_de_fenetres": len(fenetres_plan),
        "fenetres": fenetres_plan,
    }
    chemin.write_text(json.dumps(infos, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


OPACITE_PALE = 0.3  # calque d'une vue dessine pale (vue electrique) : gris clair, encore lisible
CALQUE = re.compile(r'(inkscape:label="[^"]*"\n     id=")([^"]+)(")( style="display:none")?(\n     transform=)')  # en-tete d'un calque ecrit par layer() (le calque reference a un autre format)


def appliquer_vue(svg: str, visibles: list[str], pales: Collection[str] = ()) -> str:
    """Vue d'un plan : seuls les calques de la liste (ids) sont visibles, les autres sont masques ; le calque reference n'est pas touche.
    pales : calques visibles dessines pales (opacite OPACITE_PALE). Un id inconnu arrete le programme."""
    ids = {m[1] for m in CALQUE.findall(svg)}
    inconnus = set(visibles) - ids
    if inconnus:
        raise SystemExit(f"calque inconnu dans une vue : {', '.join(sorted(inconnus))} (calques : {', '.join(sorted(ids))})")

    def style(ident: str) -> str:
        if ident not in visibles:
            return ' style="display:none"'
        return f' style="opacity:{OPACITE_PALE}"' if ident in pales else ""

    return CALQUE.sub(lambda m: m[1] + m[2] + m[3] + style(m[2]) + m[5], svg)


def nombre(v: float) -> str:
    """Un nombre de l'en-tete du SVG : 5 decimales au plus, sans zeros inutiles (un entier s'ecrit sans point)."""
    return f"{round(v, 5) + 0.0:.5f}".rstrip("0").rstrip(".")


def entete_svg(docname: str, page: Page, bande_bas: float, gauche: float = 0.0) -> str:
    """Debut du SVG (page, espaces de noms, vue d'Inkscape) jusqu'au premier calque ; le calque courant est murs.
    bande_bas : hauteur ajoutee sous la page ; gauche : largeur ajoutee a sa gauche. Les deux passent par le viewBox : aucun dessin ne bouge."""
    x, y = nombre(page.gauche - gauche), nombre(page.haut)
    largeur, hauteur = nombre(page.largeur_totale + gauche), nombre(page.hauteur_totale + bande_bas)
    return f'''<?xml version="1.0" encoding="UTF-8" standalone="no"?>
<svg
   width="{largeur}"
   height="{hauteur}"
   viewBox="{x} {y} {largeur} {hauteur}"
   version="1.1"
   id="svg138"
   sodipodi:docname="{docname}"
   xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape"
   xmlns:sodipodi="http://sodipodi.sourceforge.net/DTD/sodipodi-0.dtd"
   xmlns:xlink="http://www.w3.org/1999/xlink"
   xmlns="http://www.w3.org/2000/svg"
   xmlns:svg="http://www.w3.org/2000/svg">
  <defs
     id="defs142">

  </defs>
  <sodipodi:namedview
     id="namedview140"
     pagecolor="#ffffff"
     bordercolor="{NOIR}"
     borderopacity="0.25"
     inkscape:showpageshadow="2"
     inkscape:pageopacity="0.0"
     inkscape:pagecheckerboard="0"
     inkscape:deskcolor="#d1d1d1"
     showgrid="false"
     inkscape:current-layer="murs" />
'''


def calque_reference(filigrane: bool, scan: dict, sources: Path) -> str:
    """Calque reference : le scan "fichier" (dossier `sources`) embarque, pose sur le repere du dessin selon scan : "echelle" (px du scan par unite du repere)
    et "origine" (position, en px du scan, de l'origine du repere) ; "nom" (facultatif) complete le libelle du calque. filigrane : visible, pale et verrouille (il ne se selectionne pas par erreur) ; sinon masque."""
    donnees = (sources / scan["fichier"]).read_bytes()
    largeur_px, hauteur_px = struct.unpack(">II", donnees[16:24])  # taille du PNG, dans l'en-tete IHDR
    echelle, (origine_x, origine_y) = scan["echelle"], scan["origine"]
    libelle = f"reference ({scan['nom']})" if scan.get("nom") else "reference"
    if not filigrane:
        style = 'style="display:none"'
    else:
        style = 'sodipodi:insensitive="true"\n     style="display:inline;opacity:0.35"'
    return (f'  <g\n     inkscape:groupmode="layer"\n     inkscape:label="{escape(libelle, {'"': "&quot;"})}"\n     id="reference"\n     {style}\n'
            f'     transform="{TRANSLATE}">\n    <image\n       x="{f(-origine_x / echelle)}"\n       y="{f(-origine_y / echelle)}"\n'
            f'       width="{f(largeur_px / echelle)}"\n       height="{f(hauteur_px / echelle)}"\n'
            f'       xlink:href="data:image/png;base64,{base64.b64encode(donnees).decode()}"\n       id="image132" />\n  </g>\n')


def menuiseries_fixes_els(plan: Plan, col: str) -> tuple[list[str], list[str]]:
    """Les fenetres (puis leur vantail ouvrant, puis les coffres de volets roulants), puis les portes fixes (celles de la base, communes aux deux plans)."""
    fens = [fenetre_el(int(w.numero[1:]), w.debut, w.fin, plan.te / 2, col) for w in plan.fenetres]
    # portes : on efface le mur dans l'ouverture, puis on trace les battants
    # une porte vitree a le meme symbole qu'une fenetre, numerote apres les fenetres ; une porte pleine est une ouverture dont les faces du mur sont tracees
    rang = max((int(w.numero[1:]) for w in plan.fenetres), default=0)
    ports = []
    for p in plan.portes_fixes:
        if p.vitree:
            rang += 1
            ports.append(fenetre_el(rang, p.debut, p.fin, plan.te / 2, col))
        else:
            ports.append(ouverture_el(p.debut, p.fin, plan.te / 2, col))
    ports += [porte_el(i, b.charniere, b.autre, bout_battant(b.charniere, b.autre, b.ouvre), col) for i, b in enumerate(plan.battants_base(), start=1)]
    fens += [vantail_el(f"vantail{v.numero}", v.charniere, v.autre, v.bout, col) for v in plan.vantaux_fenetres()]
    fens += [coffre_el(numero, emprise) for numero, emprise in plan.coffres_volets()]
    return fens, ports


def porte_interieure_el(plan: Plan, porte: Battant | Coulissante, col: str) -> str:
    """Porte dans une cloison du plan : un battant, ou une coulissante dont le rectangle blanc prend l'epaisseur de la cloison la plus proche du milieu de l'ouverture."""
    if isinstance(porte, Battant):
        return battant_el(porte.id, porte.charniere, porte.autre, porte.ouvre, plan.tc / 2 + 0.3, col)
    milieu = Point((porte.debut[0] + porte.fin[0]) / 2, (porte.debut[1] + porte.fin[1]) / 2)
    epaisseur = min(plan.cloisons, key=lambda c: c.axe().distance(milieu)).epaisseur
    return coulissante_el(porte.id, porte.debut, porte.fin, epaisseur / 2 + 0.3, col)


def reperes_fixes_els(plan: Plan) -> list[str]:
    """Reperes du compteur et du passage de tuyau, fixes et communs aux deux plans ; rien pour celui que le plan n'a pas."""
    reperes = (("compteur", plan.compteur, "compteur et", "tuyaux, fixes"), ("tuyau", plan.tuyau, "passage", "de tuyau"))
    return [repere_el(ident, zone, ligne1, ligne2) for ident, zone, ligne1, ligne2 in reperes if zone is not None]


# nature de ce qui borne une cote de passage ou de couloir (passages() et cotes_couloirs() du modele) -> couleur de la cote : celle de la forme qui l'impose, noir entre deux murs
COULEURS_COTES = {"equipement": EQUIP_COL, "mobilier": MOBILIER_COL, "radiateur": RADIATEUR_COL, "separation": FAUX_MUR_COL, "mur": NOIR}


def cotes_contour_els(plan: Plan, col: str) -> list[str]:
    """Cote de la face interieure de chaque mur du contour, posee a l'exterieur du plan."""
    return [cote_el(i + 1, a, b, n, lg, col, decal=plan.te + COTE_DECAL, texte_decalage=plan.decalages_cotes.get(f"E{i + 1}", 0.0)) for i, (a, b, n, lg) in enumerate(plan.cotes())]


def cote_calculee_el(plan: Plan, ident: str, a: Pt, b: Pt, col: str) -> str:
    """Cote a double fleche posee sur le segment a-b, sans trait de rappel, de la couleur col : la forme des cotes que le modele calcule (passage, meuble,
    profondeur d'un plan de travail). La longueur est celle du dessin ; le texte est au-dessus du segment, ou a sa gauche quand il est vertical."""
    longueur = math.dist(a, b)
    nx, ny = (b[1] - a[1]) / longueur, -(b[0] - a[0]) / longueur
    if ny > 0 or (abs(ny) < 1e-9 and nx > 0):  # des deux normales du segment, celle qui pointe vers le haut (ou vers la gauche)
        nx, ny = -nx, -ny
    return cote_el(ident, a, b, (nx, ny), longueur / plan.S, col, decal=0.0, texte=COTE_CALCULEE_TEXTE, fleche=COTE_CALCULEE_FLECHE, trait=COTE_CALCULEE_TRAIT)


def faux_murs_els(plan: Plan, passages_plan: list[tuple[int, Pt, Pt, str]]) -> list[str]:
    """Trait de chaque faux mur. Un faux mur en tirets n'est pas trace la ou passe la cote de son passage (elle le remplace) : il ne reste que les tirets
    de part et d'autre, par exemple sous un meuble. Le faux mur ferme toujours sa zone : seul le dessin change."""
    cotes = {rang: (debut, fin) for rang, debut, fin, _ in passages_plan}
    els = []
    for rang, m in enumerate(plan.faux_murs, start=1):
        if rang not in cotes:
            els.append(faux_mur_el(f"faux_mur{rang}", m.x1, m.y1, m.x2, m.y2, m.style))
            continue
        debut, fin = cotes[rang]
        for suffixe, a, b in (("a", (m.x1, m.y1), debut), ("b", fin, (m.x2, m.y2))):
            if math.dist(a, b) > 0.01:
                els.append(faux_mur_el(f"faux_mur{rang}{suffixe}", *a, *b, m.style))
    return els


def se_chevauchent(a: Boite, b: Boite) -> bool:
    """Deux boites se recouvrent-elles (se toucher par un bord n'est pas se recouvrir) ?"""
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def electricite_numerotee_els(symboles: list[Symbole], existantes: frozenset[str] | set[str] = frozenset()) -> list[str]:
    """Le SVG de chaque symbole electrique, numerote parmi ceux de son genre dans l'ordre de la liste (electricite puis luminaires_fixes). L'etiquette est ecrite
    du premier cote de COTES_ETIQUETTE ou elle ne recouvre ni l'icone d'un autre symbole ni une etiquette deja placee (a droite si aucun ne convient).
    Un symbole dont l'id est dans `existantes` (Plan.prises_existantes) est dessine de la couleur ELEC_EXISTANT_COL."""
    demi = ELEC_TAILLE / 2 - 0.5  # la fiche ne remplit pas tout le carre de l'icone
    icones = [(s.x - demi, s.y - demi, s.x + demi, s.y + demi) for s in symboles]
    placees: list[Boite] = []
    rangs: Counter[str] = Counter()
    els = []
    for i, s in enumerate(symboles):
        rangs[s.genre] += 1
        rang = rangs[s.genre]
        marque = marque_elec(s.genre, s.nombre, rang)
        autres = [b for j, b in enumerate(icones) if j != i] + placees
        boites = {c: position_etiquette(marque, s.x, s.y, c)[3] for c in COTES_ETIQUETTE}
        cote = next((c for c, boite in boites.items() if not any(se_chevauchent(boite, b) for b in autres)), COTES_ETIQUETTE[0])
        if marque:
            placees.append(boites[cote])
        els.append(electricite_el(*s, rang=rang, cote=cote, col=ELEC_EXISTANT_COL if s.id in existantes else ELEC_COL))
    return els


def ecrire_svg(plan: Plan, nets: dict[str, float], out: Path, filigrane: bool, vue: list[str] | None,
               calques_extra: list[str], bande_bas: float, gauche: float, cotes_mobilier: list[tuple[str, float, float, float, float]],
               pales: list[str], sources: Path) -> None:
    """Ecrit le SVG du plan (un calque par type) et, avec le filigrane (voir calque_reference), le fichier de donnees <out>-infos.json a cote.
    vue : liste de calques visibles (voir appliquer_vue), sinon les calques gardent leur visibilite d'origine. pales : calques de la vue dessines pales (voir appliquer_vue). sources : le dossier des scans.
    calques_extra : calques SVG ajoutes apres les cotes (grille, terrasse, garage, tableaux, cartouche). bande_bas : hauteur (unites de la page) ajoutee sous le plan,
    la meme sur tous les plans, pour les tableaux ou la terrasse, puis la legende, l'echelle et le cartouche. gauche : largeur ajoutee a gauche de la page (terrasse, 0 sans elle). cotes_mobilier : (id du meuble + direction, x1, y1, x2, y2), la cote d'un meuble a l'obstacle le plus proche."""
    col = NOIR
    head = entete_svg(out.name, page_du_plan(plan), bande_bas, gauche)
    ref = calque_reference(filigrane, plan.scan, sources) if plan.scan else ""  # sans scan : pas de calque reference

    murs = "    " + beton_el(plan, col)
    cloisons = indenter(mur_el(i + 1, c.x1, c.y1, c.x2, c.y2, c.epaisseur, c.carre, col, "cloison") for i, c in enumerate(plan.cloisons))
    cloisons += "".join("\n    " + mur_el(i + 1, c.x1, c.y1, c.x2, c.y2, c.epaisseur, c.carre, col, "colonne") for i, c in enumerate(plan.colonne))
    cloisons += "".join("\n    " + mur_el(i + 1, v.x1, v.y1, v.x2, v.y2, v.epaisseur, v.carre, VERRIERE_COL, "verriere") for i, v in enumerate(plan.verrieres))
    cloisons += "".join("\n    " + joint_el(i + 1, p, w, col) for i, (p, w) in enumerate(plan.joints_biais))
    fens, ports = menuiseries_fixes_els(plan, col)
    ports += [porte_interieure_el(plan, p, col) for p in plan.battants + plan.coulissantes]  # le rectangle blanc de l'ouverture efface la cloison, puis la porte est tracee
    # les cotes calculees prennent la couleur de ce qui les borne ; une vue sans le calque des cotes de passage (elle ne montre pas les meubles) garde les tirets entiers
    passages_plan = passages(plan) if vue is None or "cotes-passages" in vue else []
    faux = faux_murs_els(plan, passages_plan)
    equip = [equipement_el(e) for e in plan.plans_de_travail + plan.equipements]  # les plans de travail d'abord : les equipements sont dessines par-dessus
    equip += [cote_calculee_el(plan, f"_profondeur_{ident}", a, b, EQUIP_COL) for ident, a, b in cotes_profondeur(plan)]
    mobilier = [equipement_el(e, MOBILIER_COL, "mobilier") for e in plan.mobilier]
    radiateurs = [equipement_el(e, RADIATEUR_COL, "radiateur") for e in plan.radiateurs]
    # chaque cote de meuble est un groupe a part, a deplacer avec son meuble ; la longueur est celle du dessin au moment de la generation
    mobilier += [cote_calculee_el(plan, f"_mobilier_{ident}", (x1, y1), (x2, y2), MOBILIER_COL) for ident, x1, y1, x2, y2 in cotes_mobilier]
    condamnees = arrivees_condamnees(plan)
    plomberie = [tuyau_el(i, genre, points) for i, genre, points, _ in plan.tuyaux]
    plomberie += [arrivee_eau_el(i, genre, x, y, i in condamnees, sortie == "sol") for i, genre, x, y, sortie in plan.arrivees_eau]  # les points des arrivees au-dessus des tuyaux
    plomberie += [traversee_el(tuyau, mur, x, y) for tuyau, mur, (x, y) in traversees(plan)]  # les marques des traversees au-dessus de tout
    # un lien relie le centre de l'interrupteur a celui de la lampe, dessine sous les symboles ; une lampe de va-et-vient a un lien par interrupteur
    symboles_elec = plan.electricite + plan.luminaires_fixes
    centres = {s.id: (s.x, s.y) for s in symboles_elec}
    liens_commandes = [commande_el(centres[interrupteur], centres[lampe], [(s.x, s.y) for s in symboles_elec if s.id not in (interrupteur, lampe)])
                       for interrupteur, lampe in plan.commandes]
    etiquettes_elec = electricite_numerotee_els(symboles_elec, plan.prises_existantes)
    surfaces = indenter(surface_el(plan.noms[k][0], plan.etiquettes[k], nets[k], plan.tableaux) for k in plan.noms)
    cotes = indenter(e for e in cotes_contour_els(plan, col))
    for i, (debut, fin, sens, longueur_m) in enumerate(cotes_interieures(plan), start=len(plan.cotes()) + 1):
        normale = (0.0, -1.0) if sens == "horizontale" else (-1.0, 0.0)  # le texte est au-dessus d'une cote horizontale, a gauche d'une cote verticale
        cotes += "\n    " + cote_el(i, debut, fin, normale, longueur_m, col, decal=0.0)
    cotes_passages = [cote_calculee_el(plan, f"_passage{rang}", a, b, COULEURS_COTES[nature]) for rang, a, b, nature in passages_plan]
    cotes_passages += [cote_calculee_el(plan, f"_couloir{rang}", a, b, COULEURS_COTES[nature]) for rang, a, b, nature in cotes_couloirs(plan)]
    numeros = indenter(numero_mur_el(*n) for n in plan.numeros_murs + plan.numeros_menuiseries)
    numeros += "".join("\n    " + libelle_mur_el(*lib) for lib in plan.libelles_murs)
    # les faux murs sont sous les murs : leurs bouts, qui entrent dans un mur pour fermer la zone, restent caches ; le beton (hachures a fond blanc) est
    # au-dessus des cloisons : une cloison ecrite jusqu'a l'axe d'un mur en beton s'arrete a sa face
    body = (ref + (layer("faux-murs", "faux murs", indenter(e for e in faux)) if faux else "")
            + layer("cloisons", "cloisons", cloisons) + layer("murs", "murs", murs)
            + layer("fenetres", "fenetres", indenter(e for e in fens))
            + layer("portes", "portes", indenter(e for e in ports))
            + layer("reperes", "reperes", indenter(e for e in reperes_fixes_els(plan) + [evacuation_el(i, x, y, d, d / 2 * plan.S) for i, x, y, d in plan.evacuations]))
            + (layer("bouches", "bouches", indenter(bouche_el(i, x, y, plan.diametre_bouches_m / 2 * plan.S) for i, x, y in plan.bouches)) if plan.bouches else "")
            + (layer("equipements", "equipements", indenter(e for e in equip)) if equip else "")
            + (layer("mobilier", "mobilier", indenter(e for e in mobilier)) if mobilier else "")
            + (layer("radiateurs", "radiateurs", indenter(e for e in radiateurs)) if radiateurs else "")
            + (layer("electricite", "electricite", indenter(liens_commandes + etiquettes_elec)) if symboles_elec else "")
            + (layer("plomberie", "plomberie", indenter(plomberie), masque=True) if plomberie else "")
            + layer("surfaces", "surfaces", surfaces) + layer("cotes", "cotes", cotes)
            + (layer("cotes-passages", "cotes des passages", indenter(e for e in cotes_passages)) if cotes_passages else "")
            + (layer("numeros-murs", "numeros des murs, portes et fenetres", numeros) if plan.numeros_murs else "")
            + "".join(calques_extra) + "</svg>\n")
    svg_final = head + body
    if vue is not None:
        svg_final = appliquer_vue(svg_final, vue, pales)
    out.write_text(svg_final, encoding="utf-8", newline="\n")
    print("ecrit", out)
    if filigrane:
        infos = out.with_name(out.stem + "-infos.json")
        ecrire_infos(infos, plan, nets)
        print("ecrit", infos)
