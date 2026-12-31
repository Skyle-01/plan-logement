"""Chargement d'un JSON de plan : heritage par la cle "base", controle des cles, conversion en px (donnees/axes.py). Ne produit que des dictionnaires."""
import json
from pathlib import Path

from plan_logement.donnees.axes import resoudre

# cles de premier niveau d'un JSON de plan (docs/donnees.md) : une autre cle est une faute de frappe, que le code ignorerait en silence
CLES_CONNUES = {
    "base", "fixes", "axes", "axes_immeuble", "scan", "cadre_dessin", "epaisseur_murs_m", "decalages_pastilles", "decalages_cotes", "cotes_cloisons_retournees", "epaisseur_cloisons_m", "epaisseur_verrieres_m", "hauteur_plafond_m", "contour", "murs_beton", "poutres", "cloisons", "colonne", "verrieres", "faux_murs",
    "limites_ouvertes", "fenetres", "portes_fixes", "ouvrants_fenetres", "coffres_volets", "portes",
    "portes_coulissantes", "hauteurs_menuiseries", "bandes_vitrees", "hauteurs_electricite", "appliques_verticales", "spots_maquette", "conduits_maquette", "bouches_sous_plafond_m", "sols_carrelage", "plafonds_peints", "revetements_muraux", "equipements", "plans_de_travail", "mobilier", "radiateurs", "cotes_mobilier", "couloirs", "cotes_interieures", "compteur", "tuyau",
    "evacuations", "arrivees_eau", "tuyaux", "bouches", "electricite", "luminaires_fixes", "commandes", "pieces", "sur_dalle", "zones_hors_total", "regroupements", "cartouche", "tableaux", "terrasse", "amenagements_terrasse", "garage", "vues",
    "diametre_bouches_m", "hauteur_radiateurs_m", "tableau_electrique", "couleurs", "matiere_murs", "largeur_passage_m",
}

# cles que le code lit sans valeur par defaut (elles peuvent venir de la base) ; une cle absente arreterait le programme par une trace Python
CLES_OBLIGATOIRES = ("epaisseur_cloisons_m", "contour", "cloisons", "pieces")
# listes d'objets qui ont un "id" : un id en double remplacerait un objet par l'autre dans les controles
CLES_AVEC_ID = ("equipements", "plans_de_travail", "mobilier", "radiateurs", "portes_fixes", "portes", "portes_coulissantes", "tuyaux", "conduits_maquette")
# listes dont une entree est elle-meme une liste : (cle, place de l'id dans l'entree). Un id est unique dans son groupe ; electricite et luminaires_fixes n'en font qu'un, car la cle commandes nomme les lampes des deux
GROUPES_DE_LISTES_AVEC_ID = (
    (("electricite", 1), ("luminaires_fixes", 0)),
    (("arrivees_eau", 0),),
    (("evacuations", 0),),
    (("bouches", 0),),
)


def ids_en_double(ids: list[str]) -> list[str]:
    return sorted({i for i in ids if ids.count(i) > 1})


def verifier(donnees: dict, nom: str) -> None:
    """Arrete le programme, en nommant le fichier, si une cle obligatoire manque ou si un id est en double (CLES_AVEC_ID, GROUPES_DE_LISTES_AVEC_ID)."""
    manquantes = [cle for cle in CLES_OBLIGATOIRES if cle not in donnees]
    if manquantes:
        raise SystemExit(f"{nom} : cle obligatoire absente {', '.join(manquantes)} (cles du format : docs/donnees.md)")
    groupes = [[objet["id"] for cle in CLES_AVEC_ID for objet in donnees.get(cle, [])]]
    groupes += [[entree[place] for cle, place in groupe for entree in donnees.get(cle, [])] for groupe in GROUPES_DE_LISTES_AVEC_ID]
    doubles = sorted({i for ids in groupes for i in ids_en_double(ids)})
    if doubles:
        raise SystemExit(f"{nom} : id en double {', '.join(doubles)}")


def verifier_releve(releve: dict, nom: str) -> None:
    """Arrete le programme, en nommant le fichier `nom`, si deux entrees de la cle mesures du releve laser, ou deux de sa cle menuiseries, ont le meme id : la derniere remplacerait l'autre."""
    for cle in ("mesures", "menuiseries"):
        doubles = ids_en_double([entree["id"] for entree in releve.get(cle, [])])
        if doubles:
            raise SystemExit(f"{nom} : id en double {', '.join(doubles)} (cle {cle})")


def lire_json(chemin: Path) -> dict:
    """Le contenu d'un JSON ecrit a la main (UTF-8) ; un JSON mal forme arrete le programme, qui nomme le fichier, la ligne et la colonne."""
    try:
        return json.loads(chemin.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise SystemExit(f"{chemin.name} : JSON mal forme, ligne {e.lineno}, colonne {e.colno} : {e.msg}")


def charger(chemin: Path) -> dict:
    """Lit le JSON d'un plan (en metres, rattache aux axes) et le rend en px. La cle "base" (nom d'un JSON du meme dossier) reprend tout de la base ;
    les cles du fichier remplacent celles de la base, sauf "axes" : les axes se completent direction par direction. Un axe de la base ne se redefinit pas
    (un mur garde le meme nom d'axe dans les deux plans) : le programme s'arrete sinon. La cle "fixes" d'un plan sans base liste les cles qu'un plan
    derive ne redefinit pas (ce qui ne bouge pas : les parties communes d'une copropriete, par exemple) : un fichier avec une base qui porte l'une d'elles, ou "fixes" elle-meme, arrete le programme,
    comme un nom de "fixes" qui n'est pas une cle du format. Le resultat porte aussi "axes" (en m),
    "libres" (coordonnees libres des bouts de murs) et "utilises" (axes utilises), pour alignements(). Un fichier avec une cle "base" porte aussi "electricite_base"
    (la cle electricite de la base telle que charger la rend, [] si la base n'en a pas), pour reconnaitre les prises qui existent deja ; un plan sans base n'a pas cette cle."""
    brut = lire_json(chemin)
    inconnues = sorted(set(brut) - CLES_CONNUES)
    if inconnues:
        raise SystemExit(f"{chemin.name} : cle inconnue {', '.join(inconnues)} (cles du format : docs/donnees.md)")
    fixes_inconnues = sorted(set(brut.get("fixes", [])) - CLES_CONNUES)
    if fixes_inconnues:
        raise SystemExit(f"{chemin.name} : cle fixe inconnue {', '.join(fixes_inconnues)} (cle fixes ; cles du format : docs/donnees.md)")
    if "base" in brut and not (chemin.parent / brut["base"]).is_file():
        raise SystemExit(f"{chemin.name} : base {brut['base']} introuvable dans ce dossier")
    base = charger(chemin.parent / brut["base"]) if "base" in brut else {}
    if "base" in brut:
        fixes_redefinies = sorted(set(brut) & {"fixes", *base.get("fixes", [])})
        if fixes_redefinies:
            raise SystemExit(f"{chemin.name} : cle fixe de {brut['base']} redefinie ({', '.join(fixes_redefinies)}) : ce que la base declare fixe (cle fixes) ne change pas dans un plan derive")
    redefinis = sorted(f"{d} {nom}" for d in ("x", "y") for nom in brut.get("axes", {}).get(d, {}) if nom in base.get("axes", {}).get(d, {}))
    if redefinis:
        raise SystemExit(f"{chemin.name} : axe de {brut['base']} redefini ({', '.join(redefinis)}) : un axe garde son nom et sa valeur dans les deux plans")
    axes = {d: {**base.get("axes", {}).get(d, {}), **brut.get("axes", {}).get(d, {})} for d in ("x", "y")}
    propre = {k: v for k, v in brut.items() if k not in ("base", "axes")}
    resolu, libres, utilises = resoudre(propre, axes)
    # le futur remplace par exemple les cloisons de la base : leurs coordonnees libres et leurs axes ne comptent plus
    libres_base = [lib for lib in base.get("libres", []) if lib[0] not in propre]
    utilises_base = {u for u in base.get("utilises", set()) if u[0] not in propre}
    fusion = {**{k: v for k, v in base.items() if k not in ("axes", "libres", "utilises")}, **resolu, "axes": axes, "libres": libres_base + libres, "utilises": utilises_base | utilises}
    if "base" in brut:
        fusion["electricite_base"] = base.get("electricite", [])
    verifier(fusion, chemin.name)
    return fusion
