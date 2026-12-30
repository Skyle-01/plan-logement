"""Axes nommes : coordonnees en metres rattachees a des axes, controle des quasi-alignements, et repere du dessin (conversion en px).

Repere : x vers l'est (la droite du plan), y vers le nord (le haut du plan), en metres, depuis une origine choisie par l'auteur du JSON.
La cle "axes" d'un JSON est {"x": {nom: metres}, "y": {nom: metres}} : un axe porte le numero du mur
qu'il definit, ou un nom court (un axe de l'immeuble, un mur sans numero).
Une coordonnee est un nombre (metres) ou un texte "nom", "nom+0.035", "nom-0.035" (axe et decalage en metres) : x se lit dans axes.x, y dans axes.y.
resoudre() convertit un JSON en px du repere du dessin (le code de dessin ne change pas) et releve les coordonnees libres des bouts de murs
pour quasi_alignements().
"""
import re

from plan_logement.donnees.segments import ARITES, lire_segment

# repere du dessin : l'echelle (px par m) et le point du dessin qui est l'origine des mesures
# (l'origine des x et des y du JSON ; y est mesure vers le nord)
ECHELLE_PX_PAR_M = 27.111
X0_PX, Y0_PX = 37.0, 180.5
SEUIL_ALIGNEMENT_M = 0.05  # deux positions distinctes a moins de 5 cm l'une de l'autre sont signalees
COORDONNEE = re.compile(r"^(\w+?)([+-]\d+(?:\.\d+)?)?$")
# cles de premier niveau (voir CLES_CONNUES dans donnees/chargement.py) qui ne portent aucune coordonnee en metres : resoudre() les laisse telles quelles
CLES_SANS_COORDONNEES = {"fixes", "scan", "axes_immeuble", "cadre_dessin", "epaisseur_murs_m", "decalages_pastilles", "decalages_cotes", "cotes_cloisons_retournees", "epaisseur_cloisons_m", "epaisseur_verrieres_m", "hauteur_plafond_m", "hauteurs_menuiseries", "bandes_vitrees", "hauteurs_electricite", "appliques_verticales", "spots_maquette", "bouches_sous_plafond_m", "sols_carrelage", "plafonds_peints", "cotes_mobilier", "regroupements", "cartouche", "tableaux", "vues", "commandes", "ouvrants_fenetres", "coffres_volets", "sur_dalle", "diametre_bouches_m", "hauteur_radiateurs_m", "tableau_electrique", "couleurs", "matiere_murs", "largeur_passage_m"}


def px_x(m: float) -> float:
    """Position en px du repere du dessin d'une abscisse en metres (x vers l'est depuis l'origine du JSON)."""
    return X0_PX + m * ECHELLE_PX_PAR_M


def px_y(m: float) -> float:
    """Position en px du repere du dessin d'une ordonnee en metres (y vers le nord depuis l'origine du JSON : plus petit en px)."""
    return Y0_PX - m * ECHELLE_PX_PAR_M


def m_x(px: float) -> float:
    """Abscisse en metres d'une position en px du repere du dessin (l'inverse de px_x)."""
    return (px - X0_PX) / ECHELLE_PX_PAR_M


def m_y(px: float) -> float:
    """Ordonnee en metres d'une position en px du repere du dessin (l'inverse de px_y)."""
    return (Y0_PX - px) / ECHELLE_PX_PAR_M


def valeur_m(v: float | str, axes_direction: dict[str, float], contexte: str) -> float:
    """Position en metres d'une coordonnee : un nombre, ou un axe de la direction avec un decalage facultatif. Un axe inconnu arrete le programme."""
    if isinstance(v, (int, float)):
        return float(v)
    trouve = COORDONNEE.match(v) if isinstance(v, str) else None
    if trouve is None or trouve.group(1) not in axes_direction:
        raise SystemExit(f"coordonnee {v!r} ({contexte}) : axe inconnu ou ecriture invalide (attendu : un nombre, \"nom\", \"nom+0.1\" ou \"nom-0.1\")")
    return axes_direction[trouve.group(1)] + float(trouve.group(2) or 0.0)


def resoudre(donnees: dict, axes: dict[str, dict[str, float]]) -> tuple[dict, list[tuple[str, str, str, float]], set[tuple[str, str, str]]]:
    """JSON en metres -> meme JSON en px, coordonnees libres (nombres sans axe) des bouts de murs : (cle du JSON, etiquette, "x" ou "y", metres),
    et axes utilises par des bouts de murs : (cle du JSON, "x" ou "y", nom de l'axe)."""
    libres: list[tuple[str, str, str, float]] = []
    utilises: set[tuple[str, str, str]] = set()

    def conv(cle: str, i: int, valeurs: list, directions: str, etiquette: str = "") -> list[float]:
        """Convertit valeurs ; directions : un caractere "x" ou "y" par valeur. Une etiquette non vide releve les coordonnees libres."""
        px = []
        for v, d in zip(valeurs, directions):
            m = valeur_m(v, axes[d], f"{cle}[{i}]")
            if etiquette:  # bout de mur : un nombre est une coordonnee libre, un texte un axe utilise
                if isinstance(v, str):
                    utilises.add((cle, d, COORDONNEE.match(v).group(1)))
                else:
                    libres.append((cle, etiquette, d, float(v)))
            px.append(round(px_x(m) if d == "x" else px_y(m), 4))
        return px

    res = dict(donnees)
    for cle in ARITES:  # les cles de segments de mur : listes de [x1, y1, x2, y2, ...]
        if cle in donnees:
            # lire_segment verifie l'arite de chaque segment ; sans numero, le segment est nomme par sa position
            res[cle] = [[*conv(cle, i, s[:4], "xyxy", lire_segment(cle, s, i).numero or f"{cle} {i + 1}"), *s[4:]] for i, s in enumerate(donnees[cle])]
    if "cotes_interieures" in donnees:
        res["cotes_interieures"] = [{**c, "point": conv("cotes_interieures", i, c["point"], "xy")} for i, c in enumerate(donnees["cotes_interieures"])]
    if "contour" in donnees:
        res["contour"] = [conv("contour", i, p, "xy", f"point {i + 1} du contour") for i, p in enumerate(donnees["contour"])]
    for cle, directions in (("compteur", "xyxy"), ("tuyau", "xyxy")):
        if cle in donnees:
            res[cle] = conv(cle, 0, donnees[cle], directions)
    for cle in ("fenetres", "portes_fixes"):  # les ouvertures du contour et des murs en beton
        if cle in donnees:
            res[cle] = [{**o, **{k: conv(cle, i, o[k], "xy") for k in ("debut", "fin")}} for i, o in enumerate(donnees[cle])]
    for cle in ("bouches", "luminaires_fixes"):  # [id, x, y]
        if cle in donnees:
            res[cle] = [[b[0], *conv(cle, i, b[1:], "xy")] for i, b in enumerate(donnees[cle])]
    if "electricite" in donnees:
        res["electricite"] = [[e[0], e[1], *conv("electricite", i, e[2:4], "xy"), *e[4:]] for i, e in enumerate(donnees["electricite"])]
    if "evacuations" in donnees:
        res["evacuations"] = [[e[0], *conv("evacuations", i, e[1:3], "xy"), e[3]] for i, e in enumerate(donnees["evacuations"])]
    if "arrivees_eau" in donnees:
        res["arrivees_eau"] = [[a[0], a[1], *conv("arrivees_eau", i, a[2:4], "xy"), *a[4:]] for i, a in enumerate(donnees["arrivees_eau"])]
    if "tuyaux" in donnees:
        res["tuyaux"] = [{**t, "points": [conv("tuyaux", i, p, "xy") for p in t["points"]]} for i, t in enumerate(donnees["tuyaux"])]
    if "portes" in donnees:
        res["portes"] = [{**p, **{k: conv("portes", i, p[k], "xy", f"porte {p['id']} ({k})") for k in ("charniere", "autre")}} for i, p in enumerate(donnees["portes"])]
    if "portes_coulissantes" in donnees:
        res["portes_coulissantes"] = [{**p, **{k: conv("portes_coulissantes", i, p[k], "xy") for k in ("debut", "fin")}} for i, p in enumerate(donnees["portes_coulissantes"])]
    if "conduits_maquette" in donnees:
        res["conduits_maquette"] = [{**c, **{k: conv("conduits_maquette", i, c[k], "xy") for k in ("debut", "fin")}} for i, c in enumerate(donnees["conduits_maquette"])]
    if "poutres" in donnees:
        res["poutres"] = [{**p, **{k: conv("poutres", i, p[k], "xy") for k in ("debut", "fin")}} for i, p in enumerate(donnees["poutres"])]
    for cle in ("equipements", "plans_de_travail", "mobilier", "radiateurs"):
        if cle in donnees:
            res[cle] = []
            for i, e in enumerate(donnees[cle]):
                converti = {**e, "polygone": [conv(cle, i, p, "xy") for p in e["polygone"]]}
                if "position" in e:  # position de l'etiquette
                    converti["position"] = conv(cle, i, e["position"], "xy")
                if "profondeur" in e:  # plan de travail : point par lequel passe la cote de profondeur
                    converti["profondeur"] = conv(cle, i, e["profondeur"], "xy")
                res[cle].append(converti)
    if "revetements_muraux" in donnees:  # polygone facultatif : la partie du plan ou s'arrete le revetement
        res["revetements_muraux"] = []
        for i, r in enumerate(donnees["revetements_muraux"]):
            converti = dict(r)
            if "polygone" in r:
                converti["polygone"] = [conv("revetements_muraux", i, p, "xy") for p in r["polygone"]]
            res["revetements_muraux"].append(converti)
    if "terrasse" in donnees:
        t = donnees["terrasse"]
        res["terrasse"] = {"limites": [conv("terrasse", i, p, "xy") for i, p in enumerate(t["limites"])], "cotes": [[*conv("terrasse", i, c[:4], "xyxy"), *c[4:]] for i, c in enumerate(t["cotes"])]}
    if "amenagements_terrasse" in donnees:
        res["amenagements_terrasse"] = [{**z, "limites": [conv("amenagements_terrasse", i, p, "xy") for p in z["limites"]],
                                         **({"etiquette": conv("amenagements_terrasse", i, z["etiquette"], "xy")} if "etiquette" in z else {})}
                                        for i, z in enumerate(donnees["amenagements_terrasse"])]
    if "garage" in donnees:
        g = donnees["garage"]
        res["garage"] = {**g, "limites": [conv("garage", i, p, "xy") for i, p in enumerate(g["limites"])]}
        if "porte" in g:  # porte du box : un segment de son contour
            res["garage"]["porte"] = {**g["porte"], "debut": conv("garage", 0, g["porte"]["debut"], "xy"), "fin": conv("garage", 1, g["porte"]["fin"], "xy")}
        if "trappe" in g:  # trappe entre le logement et le box : un polygone ferme, comme le box
            res["garage"]["trappe"] = {**g["trappe"], "limites": [conv("garage", i, p, "xy") for i, p in enumerate(g["trappe"]["limites"])]}
    if "couloirs" in donnees:
        res["couloirs"] = [{**c, "mesure": conv("couloirs", i, c["mesure"], "xyxy")} for i, c in enumerate(donnees["couloirs"])]
    if "zones_hors_total" in donnees:
        res["zones_hors_total"] = {k: conv("zones_hors_total", 0, v, "xy") for k, v in donnees["zones_hors_total"].items()}
    if "pieces" in donnees:
        res["pieces"] = {k: {**p, "point": conv("pieces", 0, p["point"], "xy"), **({"etiquette": conv("pieces", 0, p["etiquette"], "xy")} if "etiquette" in p else {})}
                         for k, p in donnees["pieces"].items()}
    # une cle convertie est un objet neuf, une cle laissee telle quelle est le meme objet : sans ce controle, une cle a coordonnees que resoudre() ne convertit pas
    # resterait en metres et serait lue comme des px, sans message
    oubliees = sorted(cle for cle in donnees if res[cle] is donnees[cle] and cle not in CLES_SANS_COORDONNEES)
    if oubliees:
        raise SystemExit(f"cle {', '.join(oubliees)} : resoudre() ne la convertit pas en px (donnees/axes.py) ; si elle ne porte aucune coordonnee, l'ajouter a CLES_SANS_COORDONNEES")
    return res, libres, utilises


def quasi_alignements(valeurs: list[tuple[str, float]], direction: str) -> list[str]:
    """Avertissements pour chaque paire de positions (etiquette, metres) d'une direction distinctes (plus de 0,1 mm) mais a moins de SEUIL_ALIGNEMENT_M l'une de l'autre."""
    messages = []
    for i, (a, va) in enumerate(valeurs):
        for b, vb in valeurs[i + 1:]:
            ecart = abs(va - vb)
            if 1e-4 < ecart < SEUIL_ALIGNEMENT_M:
                messages.append(f"ATTENTION : {a} ({direction} {va:.3f} m) est a {ecart * 1000:.0f} mm de {b} ({direction} {vb:.3f} m) : meme axe ?")
    return messages


def alignements(donnees: dict) -> list[str]:
    """Avertissements de quasi-alignement d'un JSON charge : les axes utilises par le plan et les coordonnees libres des bouts de murs
    (une coordonnee rattachee a un axe n'est jamais comparee : son decalage est voulu ; un axe que le plan n'utilise pas, par exemple celui d'un mur
    du plan de base que le projet demolit, n'est pas compare)."""
    messages = []
    for d in ("x", "y"):
        utilises = {nom for _, direction, nom in donnees["utilises"] if direction == d}
        valeurs = [(f"l'axe {nom}", v) for nom, v in donnees["axes"][d].items() if nom in utilises]
        valeurs += [(etiquette, v) for _, etiquette, direction, v in donnees["libres"] if direction == d]
        messages += quasi_alignements(valeurs, d)
    return messages
