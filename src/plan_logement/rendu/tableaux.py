"""Tableaux des plans (murs, surfaces, menuiseries) et cotes des cloisons, calcules sur le dessin.

Les tableaux sont dessines juste sous le plan, au-dessus de la bande de la legende (rendu/habillage.py), dans les HAUT_TABLEAUX que la page garde sous le plan sur tous les plans (BANDE_SOUS_PLAN de generation.py).
Les cotes des cloisons sont dans un calque a part, "cotes_cloisons", leger et masquable dans Inkscape.
Un plan les affiche quand son JSON porte la cle "tableaux" (les deux plans). Une longueur de mur (Int.) ou une largeur de menuiserie qu'aucune mesure
au metre laser ne confirme est en rouge, ou en gris pour un mur non mesurable (Cellule ; regle dans docs/donnees.md).
"""
import math

from plan_logement.modele.plan import (
    Plan,
    fenetres,
)
from plan_logement.modele.releve import (
    MUR_CONFIRME,
    MUR_NON_MESURABLE,
    ReleveLaser,
    hauteurs_connues,
    largeur_relevee,
    statut_mur,
)
from plan_logement.rendu.habillage import (
    texte_el,
)
from plan_logement.rendu.svg import (
    GRIS_FONCE,
    NOIR,
    NON_RELEVE_COL,
    cote_el,
    f,
    indenter,
    layer,
    page_du_plan,
    virgule,
)

HAUT_TABLEAUX = 76.0  # hauteur ajoutee a la page, sous le plan, pour les tableaux ou la terrasse (unites de la page)
PAS = 4.0             # hauteur d'une ligne de tableau
TAILLE = 2.9          # taille du texte d'un tableau
ECART = 12.0          # espace entre deux tableaux
# lignes qu'un tableau tient sous son titre et son entete, dans le cadre (HAUT_TABLEAUX - 3, a 2 du haut) ; le dernier a en plus ses deux notes dessous
LIGNES_MAX = int((HAUT_TABLEAUX - 3.0 - 2.0 - (PAS + 1.0) - PAS) // PAS)
NOTES_DU_DERNIER = 2
INCONNUE = "inconnue"  # hauteur ou sens d'ouverture que les donnees ne disent pas
GENRES = {"exterieur": "Extérieur ({matiere})", "beton": "Intérieur (plein)", "cloison": "Cloison", "verriere": "Cloison vitrée", "separation": "Séparation dure"}  # genre d'un Mur -> libelle du tableau
VERS = {"nord": "vers le haut", "sud": "vers le bas", "est": "vers la droite", "ouest": "vers la gauche"}  # mot-cle de la cle ouvre -> texte du tableau (le code appelle nord le haut du plan)
NON_RELEVE = "En rouge : valeur non relevée au laser"  # note sous le tableau des menuiseries
NON_MESURABLE = "En gris : longueur non mesurable au laser, ou écart accepté"  # note sous la precedente
Cellule = str | tuple[str, str]  # texte noir, ou (texte, couleur)
COTE_CLOISON_COL = GRIS_FONCE  # gris fin des cotes de cloisons


def rouge_si(texte: str, non_releve: bool) -> Cellule:
    return (texte, NON_RELEVE_COL) if non_releve else texte


def texte_de(cellule: Cellule) -> str:
    """Le texte d'une cellule, sans sa couleur."""
    return cellule[0] if isinstance(cellule, tuple) else cellule


def cellule_interieure(m: dict, releve: ReleveLaser | None) -> Cellule:
    """La longueur Int. d'un mur, de la couleur de son statut face au releve (statut_mur de modele/releve.py) : noire quand le releve la confirme,
    grise quand le mur est non mesurable (cle non_mesurables du releve), rouge sinon. Sans releve (None), noire."""
    texte = virgule(m["interieur_m"])
    if releve is None:
        return texte
    statut = statut_mur(m, releve)
    if statut == MUR_CONFIRME:
        return texte
    return (texte, GRIS_FONCE if statut == MUR_NON_MESURABLE else NON_RELEVE_COL)


def lignes_murs(murs: list[dict], releve: ReleveLaser | None, matiere: str) -> list[tuple[Cellule, ...]]:
    """Une ligne par mur ; la longueur Int. est rouge quand aucune mesure ne la confirme (cellule_interieure). L'epaisseur et la face exterieure ne se
    mesurent pas depuis une piece : jamais rouges. matiere : Plan.matiere_murs."""
    return [(m["numero"], GENRES[m["genre"]].replace("{matiere}", matiere), "-" if m["epaisseur_m"] is None else virgule(m["epaisseur_m"] * 100, 1),
             cellule_interieure(m, releve),
             virgule(m["exterieur_m"]) if "exterieur_m" in m else "") for m in murs]


def lignes_surfaces(plan: Plan, nets: dict[str, float]) -> tuple[list[tuple[str, ...]], str]:
    """Les lignes du tableau des surfaces (pieces, zones mesurees hors total, regroupements) et le total (somme non arrondie)."""
    lignes = [(nom, virgule(nets[k])) for k, (nom, _) in plan.noms.items()]
    lignes += [(f"{k.capitalize()} ({libelle})", virgule(nets[k])) for k, libelle in plan.libelles_hors_total().items()]
    lignes += [(f"Somme : {nom}", virgule(sum(nets[k] for k in cles))) for nom, cles in plan.regroupements]
    return lignes, virgule(plan.total(nets))


def lignes_menuiseries(plan: Plan, menuiseries: dict[str, dict] | None) -> list[tuple[Cellule, ...]]:
    """Fenetres, portes fixes, portes dessinees avec un battant : largeur, hauteur, sens d'ouverture.
    La hauteur est celle de l'ouverture : du bas (allege_m) au haut (linteau_m), donnes par le releve ou par la cle hauteurs_menuiseries (hauteurs_connues) ; inconnue sans linteau, ou sans
    allege pour une fenetre. Le sens d'ouverture d'une fenetre est connu quand la cle ouvrants_fenetres la nomme (vers l'interieur). La largeur est rouge quand la cle menuiseries du releve (menuiseries, par numero)
    ne la confirme pas (largeur_relevee), la hauteur quand elle ne vient pas du releve. Sans releve (menuiseries None), tout est noir."""
    connues = hauteurs_connues(list((menuiseries or {}).values()), plan.hauteurs_menuiseries)

    def hauteur(numero: str) -> Cellule:
        h = connues.get(numero, {})
        if "linteau_m" not in h or (numero.startswith("F") and "allege_m" not in h):
            return INCONNUE
        return rouge_si(virgule(h["linteau_m"] - h.get("allege_m", 0.0)), menuiseries is not None and "linteau_m" not in menuiseries.get(numero, {}))

    def ouverture_fenetre(numero: str) -> str:
        if numero not in plan.ouvrants_fenetres:
            return INCONNUE
        return "1 vantail + fixe, intérieur" if "largeur_m" in plan.ouvrants_fenetres[numero] else "1 vantail, intérieur"

    menuiseries_du_plan = [(f"F{w['numero']}", f"Fenêtre, {w['facade']}", w["longueur_m"], ouverture_fenetre(f"F{w['numero']}")) for w in fenetres(plan)]
    menuiseries_du_plan += [(p.numero, p.nom, math.dist(p.debut, p.fin) / plan.S, ("2 vantaux, " if p.gonds == "deux" else "") + VERS[p.ouvre]) for p in plan.portes_fixes]
    menuiseries_du_plan += [(b.numero, b.id.replace("_", " ").capitalize(), math.dist(b.charniere, b.autre) / plan.S, VERS[b.ouvre]) for b in plan.battants]
    menuiseries_du_plan += [(c.numero, c.id.replace("_", " ").capitalize() + " (galandage)", math.dist(c.debut, c.fin) / plan.S, "vantail dans la cloison") for c in plan.coulissantes]
    return [(f"{numero} {designation}", rouge_si(virgule(largeur_m), menuiseries is not None and not largeur_relevee(numero, largeur_m, menuiseries)), hauteur(numero), ouverture)
            for numero, designation, largeur_m, ouverture in menuiseries_du_plan]


def tableau_el(x: float, y: float, titre: str, colonnes: list[tuple[str, float, str]], lignes: list[tuple[Cellule, ...]], derniere_en_gras: bool = False) -> str:
    """Tableau de texte dont le coin haut-gauche est (x, y) ; colonnes : (entete, largeur, alignement "g" ou "d") ; une ligne fine sous l'entete.
    Une cellule est un texte noir ou un couple (texte, couleur)."""
    largeur = sum(c[1] for c in colonnes)
    corps = [texte_el(x, y + 3.2, 3.4, titre, gras=True)]
    y += PAS + 1.0

    def ligne(texte: tuple[Cellule, ...], y_ligne: float, gras: bool) -> None:
        pos = x
        for cellule, (_, larg, align) in zip(texte, colonnes):
            contenu, col = cellule if isinstance(cellule, tuple) else (cellule, NOIR)
            if contenu:
                droite = align == "d"
                corps.append(texte_el(pos + larg - 1.0 if droite else pos + 1.0, y_ligne, TAILLE, contenu, gras, a_droite=droite, col=col))
            pos += larg

    ligne(tuple(c[0] for c in colonnes), y + 2.8, True)
    corps.append(f'<line x1="{f(x)}" y1="{f(y + PAS)}" x2="{f(x + largeur)}" y2="{f(y + PAS)}" style="stroke:{NOIR};stroke-width:0.3" />')
    for i, texte in enumerate(lignes):
        ligne(texte, y + PAS * (i + 1) + 2.8, derniere_en_gras and i == len(lignes) - 1)
    return indenter(e for e in corps)


def contenu_tableaux(plan: Plan, nets: dict[str, float], murs: list[dict], releve: ReleveLaser | None) -> list[tuple[str, list[tuple[str, float, str]], list[tuple[Cellule, ...]], bool]]:
    """Les tableaux, de gauche a droite : (titre, colonnes, lignes, derniere ligne en gras). Les murs sont sur deux colonnes ; le tableau des menuiseries est le dernier."""
    colonnes_murs = [("N°", 8.0, "g"), ("Type", 33.0, "g"), ("Ép.", 11.0, "d"), ("Int.", 12.0, "d"), ("Ext.", 12.0, "d")]
    moitie = math.ceil(len(murs) / 2)
    lignes_m = lignes_murs(murs, releve, plan.matiere_murs)
    lignes_s, total = lignes_surfaces(plan, nets)
    colonnes_s = [("Pièce", 78.0, "g"), ("m²", 16.0, "d")]
    colonnes_p = [("Désignation", 58.0, "g"), ("Larg.", 13.0, "d"), ("Haut.", 15.0, "d"), ("Ouverture", 30.0, "g")]
    return [
        ("Murs (ép. en cm, longueurs en m)", colonnes_murs, lignes_m[:moitie], False),
        ("Murs, suite (Int. : face intérieure ou de face à face)", colonnes_murs, lignes_m[moitie:], False),
        ("Surfaces nettes", colonnes_s, lignes_s + [("Total (somme non arrondie)", total)], True),
        ("Menuiseries (ouvertures, en m)", colonnes_p, lignes_menuiseries(plan, None if releve is None else releve.menuiseries), False),
    ]


def depassements_tableaux(plan: Plan, nets: dict[str, float], murs: list[dict], releve: ReleveLaser | None) -> list[str]:
    """Une ligne ATTENTION par tableau qui a plus de lignes que la place sous le plan n'en tient : il recouvrirait la legende."""
    tableaux = contenu_tableaux(plan, nets, murs, releve)
    lignes_max = [LIGNES_MAX] * (len(tableaux) - 1) + [LIGNES_MAX - (0 if releve is None else NOTES_DU_DERNIER)]  # sans releve, pas de notes
    return [f"ATTENTION : le tableau « {titre} » a {len(lignes) - maximum} ligne(s) de trop ({maximum} au plus) et deborde sur la legende : retirer la cle tableaux du JSON, ou agrandir HAUT_TABLEAUX dans rendu/tableaux.py"
            for (titre, _, lignes, _), maximum in zip(tableaux, lignes_max) if len(lignes) > maximum]


def tableaux_layer(plan: Plan, nets: dict[str, float], murs: list[dict], releve: ReleveLaser | None) -> str:
    """Calque des tableaux (contenu_tableaux) et son cadre, juste sous le plan, au-dessus de la bande de la legende.
    releve : le releve laser (releve_des_tableaux de modele/releve.py) ; une longueur Int. ou une largeur qu'il ne confirme pas est rouge, ou grise pour un mur
    non mesurable (voir lignes_murs et lignes_menuiseries). Sans releve (None), les valeurs sont noires et les deux notes ne sont pas ecrites."""
    page = page_du_plan(plan)
    x, y = page.bande_x0 + 3.0, page.bande_y + 2.0
    corps = [f'    <rect x="{f(page.bande_x0)}" y="{f(page.bande_y)}" width="{f(page.bande_x1 - page.bande_x0)}" height="{f(HAUT_TABLEAUX - 3.0)}" style="fill:none;stroke:{NOIR};stroke-width:0.8" />']
    for titre, colonnes, lignes, gras in contenu_tableaux(plan, nets, murs, releve):
        corps.append(tableau_el(x, y, titre, colonnes, lignes, gras))
        x_dernier, bas_dernier = x, y + PAS * (len(lignes) + 2) + 1.0  # le tableau des menuiseries est le dernier
        x += sum(c[1] for c in colonnes) + ECART
    if releve is not None:
        corps.append("    " + texte_el(x_dernier + 1.0, bas_dernier + 4.0, TAILLE, NON_RELEVE, col=NON_RELEVE_COL))
        corps.append("    " + texte_el(x_dernier + 1.0, bas_dernier + 4.0 + PAS, TAILLE, NON_MESURABLE, col=GRIS_FONCE))
    return layer("tableaux", "tableaux", "\n".join(corps))


def cotes_cloisons_layer(plan: Plan, murs: list[dict]) -> str:
    """Calque "cotes_cloisons" : la longueur de face a face de chaque cloison, verriere et separation dure, en gris fin et en petit.
    Masque (display:none) sur le plan sans vue : a afficher dans Inkscape. Une vue qui le liste (architecte, terrasse) l'affiche dans son PNG."""
    cotes = []
    for m in murs:
        if m["genre"] in ("exterieur", "beton"):  # la cote d'un mur en beton est dans le tableau des murs, pas sur le plan
            continue
        (ax, ay), (bx, by) = m["debut"], m["fin"]
        if bx < ax or (bx == ax and by > ay):  # meme sens pour tous : le texte est du meme cote
            ax, ay, bx, by = bx, by, ax, ay
        ux, uy = (bx - ax) / math.hypot(bx - ax, by - ay), (by - ay) / math.hypot(bx - ax, by - ay)
        cote = -1 if m["numero"] in plan.cotes_cloisons_retournees else 1
        cotes.append("    " + cote_el(f"_cloison_{m['numero']}", (ax, ay), (bx, by), (cote * uy, -cote * ux), m["interieur_m"], COTE_CLOISON_COL, decal=3.0, texte=2.4, fleche=1.2))
    return layer("cotes-cloisons", "cotes_cloisons", "\n".join(cotes), masque=True)
