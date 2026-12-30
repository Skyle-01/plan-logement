"""Habillage de la feuille d'un plan (actuel et futur) : legende, echelle graphique, rose des vents et cartouche, dans une bande sous le plan.

Les coordonnees sont celles du plan (px du repere du dessin), comme les autres calques ; la bande commence sous la page du plan
et la page grandit de HAUT_LEGENDE, la meme hauteur sur tous les plans (BANDE_SOUS_PLAN de generation.py).
"""
import math
from xml.sax.saxutils import escape

from plan_logement.modele.plan import Plan, arrivees_condamnees, traversees
from plan_logement.rendu.svg import (
    CREER_COL,
    DEMOLIR_COL,
    DEMOLIR_TRAIT,
    EAU_COULEURS,
    ELEC_COL,
    ELEC_EXISTANT_COL,
    EQUIP_COL,
    LISERE,
    LUMINAIRES,
    MOBILIER_COL,
    MOTIF_SUR_DALLE,
    NOIR,
    NON_RELEVE_COL,
    RADIATEUR_COL,
    REPERE,
    STYLE_BOUCHE,
    STYLE_COMMANDE,
    STYLE_REPERE,
    STYLE_TRAVERSEE,
    TRAIT_BETON,
    TRAIT_TUYAU,
    TRAVERSEE_COTE,
    TUYAU_COULEURS,
    VERRIERE_COL,
    arrivee_eau_el,
    diametre_mm,
    f,
    indenter,
    layer,
    page_du_plan,
    style_equipement,
    style_faux_mur,
    symbole_electrique_el,
    virgule,
)
from plan_logement.rendu.terrasse import STYLE_TERRASSE

HAUT_LEGENDE = 54.0  # hauteur ajoutee a la page pour la legende et le cartouche (unites de la page), la meme sur tous les plans
HAUT_CADRE = 48.0    # hauteur du cadre : 4 lignes de legende (LEGENDE_MAX entrees)
EPAISSEUR_SYMBOLE_CLOISON = 1.9  # epaisseur (px) des symboles de cloison et de mur a creer : un echantillon, pas l'epaisseur du plan (7 cm donnent 1,90 px)
EPAISSEUR_SYMBOLE_VERRIERE = 1.4
COULEURS_MEUBLES = {"equipement": EQUIP_COL, "mobilier": MOBILIER_COL, "radiateur": RADIATEUR_COL}  # symbole de la legende -> couleur de l'emprise
LARGEUR_LEGENDE, LARGEUR_ECHELLE = 232.0, 92.0  # le cartouche prend le reste du cadre
LEGENDE = [  # (symbole, texte), rempli de gauche a droite sur 4 colonnes puis 4 lignes
    ("beton", "Mur {matiere} (fixe)"), ("cloison", "Cloison"), ("verriere", "Cloison vitrée"), ("plein", "Séparation dure"), ("tirets", "Séparation (tirets)"),
    ("equipement", "Équipement (emprise)"), ("repere", "Compteur, tuyau, évacuation"), ("bouche", "Bouche d'aération"), ("porte", "Porte (sens d'ouverture)"),
    ("mobilier", "Mobilier (taille exacte)"), ("radiateur", "Radiateur"), ("electricite", "Prise, tableau électrique"),
    ("interrupteur", "Interrupteur"), ("luminaire", "Point lumineux"), ("commande", "Lien interrupteur - lampe"), ("terrasse", "Terrasse (limites)"),
]
CALQUE_DU_SYMBOLE = {  # symbole de LEGENDE -> id du calque du SVG qui le dessine (rendu/plan_svg.py, rendu/terrasse.py) : une vue ne liste que les symboles de ses calques
    "beton": "murs", "cloison": "cloisons", "verriere": "cloisons", "plein": "faux-murs", "tirets": "faux-murs", "equipement": "equipements",
    "repere": "reperes", "bouche": "bouches", "porte": "portes", "mobilier": "mobilier", "radiateur": "radiateurs", "electricite": "electricite",
    "interrupteur": "electricite", "luminaire": "electricite", "commande": "electricite", "terrasse": "terrasse",
}
LEGENDE_MAX = 16  # entrees que le cadre contient (4 colonnes, 4 lignes)
LEGENDE_PLOMBERIE = [  # vue "plomberie" : tout ce qu'elle dessine
    ("beton", "Mur {matiere} (fixe)"), ("cloison", "Cloison"), ("porte", "Porte (sens d'ouverture)"), ("equipement", "Équipement (emprise)"),
    ("froide", "Eau froide (arrivée, tuyau)"), ("chaude", "Eau chaude (arrivée, tuyau)"), ("evacuation", "Évacuation (tuyau proposé)"),
    ("repere_evacuation", "Évacuation (repère)"), ("repere", "Compteur, tuyau (fixes)"),
    ("traversee", "Traversée de mur (calculée)"), ("arrivee_condamnee", "Arrivée sans tuyau (à condamner)"),
    ("sortie_sol", "Arrivée qui sort du sol"),
]


def a_des_portes(plan: Plan) -> bool:
    return bool(plan.portes_fixes or plan.battants or plan.coulissantes)


def legende_travaux(actuel: Plan, futur: Plan, sur_dalle: tuple[float, float] | None) -> list[tuple[str, str]]:
    """Les entrees du plan de demolition et de construction. sur_dalle : (epaisseur en m, surface calculee en m2) de la sur-dalle a deposer, None sans elle.
    Les portes et les reperes (compteur, passage de tuyau, ceux de l'actuel) ne sont listes que s'il y en a."""
    entrees = [("demolir", "À démolir"), ("creer", "À créer")]
    if sur_dalle is not None:
        epaisseur_m, surface_m2 = sur_dalle
        entrees.append(("sur_dalle", f"Sur-dalle à déposer ({round(epaisseur_m * 100)} cm)\n{virgule(surface_m2)} m²"))
    entrees += [("cloison", "Cloison conservée"), ("beton", f"Mur {actuel.matiere_murs} (fixe)")]
    if a_des_portes(actuel) or a_des_portes(futur):
        entrees.append(("porte", "Porte (sens d'ouverture)"))
    if actuel.compteur or actuel.tuyau:
        entrees.append(("repere", "Compteur, tuyau (fixes)"))
    return entrees


def legende(plan: Plan, avec_terrasse: bool, calques: list[str] | None) -> list[tuple[str, str]]:
    """Les entrees de LEGENDE dont l'objet est dessine sur le plan ;
    avec_terrasse : le calque terrasse est visible ; calques : les calques visibles de la vue (None sans vue : tous), une entree dont le calque est masque est omise."""
    lumieres = {e.genre for e in plan.electricite + plan.luminaires_fixes if e.genre in LUMINAIRES}
    presents = {
        "cloison": bool(plan.colonne or plan.cloisons),
        "verriere": bool(plan.verrieres),
        "plein": any(m.style == "plein" for m in plan.faux_murs),
        "tirets": any(m.style == "tirets" for m in plan.faux_murs),
        "equipement": bool(plan.equipements),
        "repere": bool(plan.compteur or plan.tuyau or plan.evacuations),
        "bouche": bool(plan.bouches),
        "porte": a_des_portes(plan),
        "mobilier": bool(plan.mobilier),
        "radiateur": bool(plan.radiateurs),
        "electricite": any(e.genre in ("prise", "tableau") for e in plan.electricite),
        "interrupteur": any(e.genre in ("interrupteur", "volet") for e in plan.electricite),
        "luminaire": bool(lumieres),
        "commande": bool(plan.commandes),
        "terrasse": avec_terrasse,
    }
    # les points lumineux partagent une icone : leur entree donne les lettres des types dessines, dans l'ordre de LUMINAIRES
    lettres = ", ".join(f"{lettre} {nom}" for genre, (lettre, nom) in LUMINAIRES.items() if genre in lumieres)
    # le bouton de volet partage l'entree de l'interrupteur (le cadre n'a plus de place) : son texte donne la lettre de chacun, sur deux lignes (une colonne est trop etroite)
    textes = {"interrupteur": "Interrupteur (I)\nvolet (V)"} if any(e.genre == "volet" for e in plan.electricite) else {}
    entrees = [(genre, f"{texte}\n{lettres}" if genre == "luminaire" else textes.get(genre, texte.replace("{matiere}", plan.matiere_murs))) for genre, texte in LEGENDE
               if presents.get(genre, True) and (calques is None or CALQUE_DU_SYMBOLE[genre] in calques)]
    # une prise deja dans la base (dessinee d'une autre couleur) : l'entree des prises montre les deux couleurs, a la meme place (le cadre n'a plus de place pour une entree de plus)
    if plan.prises_existantes:
        entrees = [("prise_existante", "Prise existante / nouvelle\ntableau électrique") if genre == "electricite" else (genre, texte) for genre, texte in entrees]
    return entrees


def legende_plomberie(plan: Plan) -> list[tuple[str, str]]:
    """Les entrees de LEGENDE_PLOMBERIE dont l'objet est dessine sur le plan : une porte, un repere du compteur ou du tuyau, une traversee de mur, une arrivee sans tuyau et une arrivee qui sort du sol ne sont listes que s'il y en a.
    L'eau froide et l'eau chaude ont, sous leur texte, le diametre de leurs tuyaux (plusieurs diametres d'un meme type sont separes par « ou »)."""
    presents = {"porte": a_des_portes(plan), "repere": bool(plan.compteur or plan.tuyau), "traversee": bool(traversees(plan)), "arrivee_condamnee": bool(arrivees_condamnees(plan)),
                "sortie_sol": any(sortie == "sol" for *_, sortie in plan.arrivees_eau)}
    entrees = []
    for genre, texte in LEGENDE_PLOMBERIE:
        if not presents.get(genre, True):
            continue
        diametres = sorted({d for _, g, _, d in plan.tuyaux if g == genre}) if genre in EAU_COULEURS else []
        if diametres:  # sur une seconde ligne, plus petite (voir cartouche_layer) : le texte ne tient pas dans sa colonne
            texte += "\ntuyau " + " ou ".join(f"Ø{diametre_mm(d)}" for d in diametres)
        entrees.append((genre, texte.replace("{matiere}", plan.matiere_murs)))
    return entrees


def note_numeros(plan: Plan) -> str:
    """Les lettres des numeros ecrits sur le plan, seulement celles dont il porte un mur ou une menuiserie."""
    types = [("E", "mur fixe", True), ("C", "cloison", bool(plan.cloisons)), ("V", "cloison vitrée", bool(plan.verrieres)),
             ("P", "séparation dure", any(m.style == "plein" for m in plan.faux_murs)), ("F", "fenêtre", bool(plan.fenetres)), ("D", "porte", a_des_portes(plan))]
    return "Numéros : " + ", ".join(f"{lettre} {nom}" for lettre, nom, present in types if present)


def symbole_el(genre: str, x: float, y: float) -> str:
    """Symbole de la legende : 10 de large, centre verticalement sur y, qui commence en x."""
    trait = f"stroke:{NOIR};stroke-width:0.5"
    if genre == "beton":
        return f'<rect x="{f(x)}" y="{f(y - 2.5)}" width="10" height="5" style="fill:url(#hachure-beton);stroke:{NOIR};stroke-width:{TRAIT_BETON}" />'
    if genre == "cloison":
        return f'<line x1="{f(x)}" y1="{f(y)}" x2="{f(x + 10)}" y2="{f(y)}" style="{trait};stroke-width:{EPAISSEUR_SYMBOLE_CLOISON}" />'
    if genre == "demolir":
        return f'<rect x="{f(x)}" y="{f(y - 1)}" width="10" height="2" style="fill:{DEMOLIR_COL};stroke:{DEMOLIR_TRAIT};stroke-width:{LISERE}" />'
    if genre == "sur_dalle":
        return f'<rect x="{f(x)}" y="{f(y - 2.5)}" width="10" height="5" style="fill:url(#{MOTIF_SUR_DALLE});stroke:{DEMOLIR_TRAIT};stroke-width:0.3" />'
    if genre == "creer":
        return f'<line x1="{f(x)}" y1="{f(y)}" x2="{f(x + 10)}" y2="{f(y)}" style="stroke:{CREER_COL};stroke-width:{EPAISSEUR_SYMBOLE_CLOISON}" />'
    if genre == "verriere":
        return f'<line x1="{f(x)}" y1="{f(y)}" x2="{f(x + 10)}" y2="{f(y)}" style="stroke:{VERRIERE_COL};stroke-width:{EPAISSEUR_SYMBOLE_VERRIERE}" />'
    if genre in ("plein", "tirets"):
        return f'<line x1="{f(x)}" y1="{f(y)}" x2="{f(x + 10)}" y2="{f(y)}" style="{style_faux_mur(genre)}" />'
    if genre in COULEURS_MEUBLES:
        return f'<rect x="{f(x)}" y="{f(y - 2.5)}" width="10" height="5" style="{style_equipement(COULEURS_MEUBLES[genre])}" />'
    if genre == "terrasse":
        return f'<line x1="{f(x)}" y1="{f(y)}" x2="{f(x + 10)}" y2="{f(y)}" style="{STYLE_TERRASSE}" />'
    if genre == "repere":
        return f'<rect x="{f(x)}" y="{f(y - 2.5)}" width="10" height="5" style="{STYLE_REPERE}" />'
    if genre in TUYAU_COULEURS:  # un trait de la couleur du tuyau, avec le point de l'arrivee a son debut pour l'eau
        point = "" if genre == "evacuation" else f'<circle cx="{f(x)}" cy="{f(y)}" r="1.6" style="fill:{TUYAU_COULEURS[genre]}" />'
        return f'<line x1="{f(x)}" y1="{f(y)}" x2="{f(x + 10)}" y2="{f(y)}" style="stroke:{TUYAU_COULEURS[genre]};stroke-width:{TRAIT_TUYAU}" />' + point
    if genre == "traversee":
        return f'<rect x="{f(x + 3.5)}" y="{f(y - TRAVERSEE_COTE / 2)}" width="{f(TRAVERSEE_COTE)}" height="{f(TRAVERSEE_COTE)}" style="{STYLE_TRAVERSEE}" />'
    if genre == "arrivee_condamnee":
        return arrivee_eau_el("legende", "froide", x + 5, y, condamnee=True)
    if genre == "sortie_sol":  # la lettre « S » ecrite a cote d'une arrivee qui sort du sol
        return f'<text x="{f(x + 5)}" y="{f(y + 1.4)}" style="font-size:4px;font-family:sans-serif;font-weight:bold;text-anchor:middle;fill:{NOIR}">S</text>'
    if genre == "repere_evacuation":
        return f'<circle cx="{f(x + 5)}" cy="{f(y)}" r="2.2" style="fill:none;stroke:{REPERE};stroke-width:0.8" />'
    if genre == "bouche":
        return f'<circle cx="{f(x + 5)}" cy="{f(y)}" r="1.6" style="{STYLE_BOUCHE}" />'
    if genre == "electricite":
        return symbole_electrique_el("prise", x + 5, y)
    if genre == "prise_existante":  # la prise existante, puis la nouvelle
        return symbole_electrique_el("prise", x + 2, y, ELEC_EXISTANT_COL) + symbole_electrique_el("prise", x + 8, y, ELEC_COL)
    if genre == "interrupteur":
        return symbole_electrique_el("interrupteur", x + 5, y)
    if genre == "luminaire":
        return symbole_electrique_el("fixe", x + 5, y)
    if genre == "commande":
        return f'<line x1="{f(x)}" y1="{f(y)}" x2="{f(x + 10)}" y2="{f(y)}" style="{STYLE_COMMANDE}" />'
    if genre == "porte":  # battant ouvert a 90 degres, son arc et le trait de la porte fermee
        x0, y0 = x + 2, y + 2.5
        return (f'<g style="fill:none;{trait}"><line x1="{f(x0)}" y1="{f(y0)}" x2="{f(x0)}" y2="{f(y0 - 5)}" />'
                f'<path d="M {f(x0)},{f(y0 - 5)} A 5,5 0 0 1 {f(x0 + 5)},{f(y0)}" /><line x1="{f(x0)}" y1="{f(y0)}" x2="{f(x0 + 5)}" y2="{f(y0)}" /></g>')
    raise ValueError(f"symbole inconnu : {genre}")


def texte_el(x: float, y: float, taille: float, texte: str, gras: bool = False, a_droite: bool = False, col: str = NOIR) -> str:
    """Texte (noir par defaut) qui commence en x ; a_droite : qui finit en x."""
    poids = ";font-weight:bold" if gras else ""
    ancre = ";text-anchor:end" if a_droite else ""
    return f'<text x="{f(x)}" y="{f(y)}" style="font-size:{taille}px;font-family:sans-serif;fill:{col}{poids}{ancre}">{escape(texte)}</text>'


def echelle_el(x: float, y: float, S: float) -> str:
    """Echelle graphique de 2 m : 4 segments de 50 cm, repères 0, 1 et 2 m. Commence en (x, y) (haut de la barre)."""
    seg = 0.5 * S
    barres = "".join(f'<rect x="{f(x + i * seg)}" y="{f(y)}" width="{f(seg)}" height="2.2" style="fill:{NOIR if i % 2 == 0 else "#ffffff"};stroke:{NOIR};stroke-width:0.4" />'
                     for i in range(4))
    reperes = "".join(f'<text x="{f(x + m * S)}" y="{f(y + 6.4)}" style="font-size:3.4px;font-family:sans-serif;text-anchor:middle;fill:{NOIR}">{m if m < 2 else "2 m"}</text>'
                      for m in (0, 1, 2))
    return barres + reperes


def rose_el(cx: float, cy: float, r: float, angle: float) -> str:
    """Rose des vents centree en (cx, cy), de rayon r (sans la lettre N, posee a r + 3,5). angle : sens du nord en degres, dans le sens horaire depuis le haut de la feuille.
    Quatre branches principales (une moitie noire, une blanche) et quatre diagonales blanches plus courtes."""
    def pt(dist: float, cap: float) -> str:
        a = math.radians(cap + angle)
        return f"{f(cx + dist * math.sin(a))},{f(cy - dist * math.cos(a))}"

    centre, base = f"{f(cx)},{f(cy)}", 0.22 * r
    style = f"stroke:{NOIR};stroke-width:0.3;stroke-linejoin:round"
    corps = [f'<circle cx="{f(cx)}" cy="{f(cy)}" r="{f(0.62 * r)}" style="fill:none;stroke:{NOIR};stroke-width:0.3" />']
    corps += [f'<polygon points="{centre} {pt(0.6 * r, cap)} {pt(base, cap - 22.5)} {pt(0.6 * r, cap)} {pt(base, cap + 22.5)}" style="fill:#ffffff;{style}" />'
              for cap in (45, 135, 225, 315)]
    for cap in (0, 90, 180, 270):
        corps.append(f'<polygon points="{centre} {pt(r, cap)} {pt(base, cap - 45)}" style="fill:#ffffff;{style}" />')
        corps.append(f'<polygon points="{centre} {pt(r, cap)} {pt(base, cap + 45)}" style="fill:{NOIR};{style}" />')
    x_n, y_n = pt(r + 3.5, 0).split(",")
    corps.append(f'<text x="{x_n}" y="{f(float(y_n) + 1.4)}" style="font-size:3.8px;font-family:sans-serif;font-weight:bold;text-anchor:middle;fill:{NOIR}">N</text>')
    return "".join(corps)


def cartouche_layer(plan: Plan, total_m2: float, infos: dict, entrees: list[tuple[str, str]], decalage_y: float = 0.0, longueurs: list[tuple[str, bool]] | None = None) -> str:
    """Calque de la bande du bas : legende (gauche), echelle graphique et rose des vents (milieu), cartouche (droite) ;
    infos : titre, sous_titre, date, note, et nord (facultatif : angle du nord en degres, sens horaire depuis le haut de la feuille).
    entrees : les (symbole, texte) de la legende (legende(plan, avec_terrasse, calques) pour un plan, legende_travaux(...) pour le plan de demolition et de construction).
    decalage_y : hauteur posee entre le plan et la bande (celle des tableaux ou de la terrasse, BANDE_SOUS_PLAN de generation.py moins HAUT_LEGENDE).
    longueurs : les longueurs des cotes de la terrasse (longueurs_terrasse de rendu/terrasse.py), ecrites sur la ligne qui suit les entrees, en rouge celles a reverifier.
    Le cadre a toujours la meme hauteur (HAUT_CADRE) : plus de LEGENDE_MAX entrees, ou plus de LEGENDE_MAX - 4 avec des longueurs, arrete le programme."""
    lignes_entrees = -(-len(entrees) // 4)  # arrondi au-dessus
    if len(entrees) > LEGENDE_MAX or (longueurs and lignes_entrees * 4 >= LEGENDE_MAX):
        raise SystemExit(f"legende : {len(entrees)} entrees pour {LEGENDE_MAX} places dans le cadre (rendu/habillage.py)")
    page = page_du_plan(plan)
    gauche, droite = page.bande_x0, page.bande_x1
    haut = page.bande_y + decalage_y
    x_echelle, x_cartouche = gauche + LARGEUR_LEGENDE, gauche + LARGEUR_LEGENDE + LARGEUR_ECHELLE
    corps = [f'<rect x="{f(gauche)}" y="{f(haut)}" width="{f(droite - gauche)}" height="{f(HAUT_CADRE)}" style="fill:none;stroke:{NOIR};stroke-width:0.8" />']
    corps += [f'<line x1="{f(x)}" y1="{f(haut)}" x2="{f(x)}" y2="{f(haut + HAUT_CADRE)}" style="stroke:{NOIR};stroke-width:0.5" />' for x in (x_echelle, x_cartouche)]
    corps.append(texte_el(gauche + 3, haut + 6, 3.8, "Légende", gras=True))
    corps.append(texte_el(gauche + 28, haut + 6, 3.0, note_numeros(plan)))
    colonne = (LARGEUR_LEGENDE - 6) / 4
    for i, (genre, texte) in enumerate(entrees):
        x, y = gauche + 3 + (i % 4) * colonne, haut + 14 + (i // 4) * 10
        titre, _, detail = texte.partition("\n")
        if detail:  # les lettres des points lumineux : trop longues pour une colonne, ecrites sous le titre, plus petites
            corps += [symbole_el(genre, x, y), texte_el(x + 13, y - 0.6, 3.4, titre), texte_el(x + 13, y + 3.4, 2.8, detail)]
        else:
            corps += [symbole_el(genre, x, y), texte_el(x + 13, y + 1.3, 3.4, texte)]
    if longueurs:
        morceaux = [f'<tspan style="fill:{NON_RELEVE_COL if rouge else NOIR}">{escape(texte)}</tspan>' for texte, rouge in longueurs]
        note = " (en rouge : à revérifier)" if any(rouge for _, rouge in longueurs) else ""
        corps.append(f'<text x="{f(gauche + 3)}" y="{f(haut + 14 + lignes_entrees * 10 + 1.3)}" style="font-size:3.2px;font-family:sans-serif;fill:{NOIR}">'
                     f'<tspan style="font-weight:bold">Côtés de la terrasse : </tspan>{", ".join(morceaux)}{escape(note)}</text>')
    corps.append(texte_el(x_echelle + 4, haut + 6, 3.8, "Échelle graphique", gras=True))
    corps.append(echelle_el(x_echelle + 8, haut + 13, plan.S))
    if "nord" in infos:  # a droite de l'echelle ; 12,7 de demi-largeur au plus avec la lettre N, la case fait 92 de large et 48 de haut
        corps.append(rose_el(x_echelle + 78, haut + 21.5, 8.0, infos["nord"]))
    x = x_cartouche + 3
    total = virgule(total_m2)
    corps += [texte_el(x, haut + 7.5, 5.4, infos["titre"], gras=True), texte_el(x, haut + 13, 4.0, infos["sous_titre"]),
              texte_el(x, haut + 18.5, 3.6, f"Surface totale : {total} m²"), texte_el(x, haut + 23, 3.6, f"Date : {infos['date']}"),
              texte_el(x, haut + 28.5, 2.8, infos["note"])]
    return layer("cartouche", "cartouche", indenter(e for e in corps))
