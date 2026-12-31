"""Ce que le generateur sait produire, une fonction par commande de cli.py : un plan, le plan de demolition et de construction,
la maquette 3D du plan futur, la fiche de releve laser, les ecarts au releve laser, et tous les fichiers de plans/ d'un coup.

Les deux plans (donnees/actuel.json et donnees/futur.json) sont lus par le meme code. Le format des JSON (cles, repere, axes, heritage base, numerotation)
est dans docs/donnees.md ; le total du plan actuel est controle a chaque generation contre celui de donnees/logement.json, celui du plan futur n'est pas force.
"""
import contextlib
import io
from pathlib import Path

from plan_logement.donnees.axes import ECHELLE_PX_PAR_M, alignements
from plan_logement.donnees.chargement import charger, lire_json, verifier_releve
from plan_logement.donnees.logement import lire_logement
from plan_logement.export import (
    TRAVAIL,
    echelle_qui_tient,
    exporter_dossier,
    exporter_pdf,
    exporter_png,
    taille_page,
)
from plan_logement.modele.controles import (
    coffres_sur_objets,
    controles,
    poutres_sur_objets,
    vantaux_sur_objets,
)
from plan_logement.modele.plan import (
    TOLERANCE_M,
    Plan,
    cotes_mobilier,
    espace_libre,
    longueurs_murs,
    pieces_au_dessus,
    surface_amenagement,
    surface_terrasse,
    traversees,
)
from plan_logement.modele.releve import (
    MUR_NON_MESURABLE,
    MUR_NON_RELEVE,
    ReleveLaser,
    hauteurs_connues,
    longueur_dessinee,
    longueur_mesuree,
    releve_des_tableaux,
    statut_mur,
)
from plan_logement.modele.travaux import (
    bilan,
    coins,
    comparer,
    longueur_m,
    numeros_reutilises,
    portes,
)
from plan_logement.projet import Projet
from plan_logement.rendu.fiche_releve import fiche_releve
from plan_logement.rendu.garage import garage_layer
from plan_logement.rendu.grille import grille_layer
from plan_logement.rendu.habillage import (
    HAUT_LEGENDE,
    cartouche_layer,
    legende,
    legende_plomberie,
    legende_travaux,
)
from plan_logement.rendu.maquette import (
    ecrire_maquette,
    hauteurs_menuiseries,
    reglages_maquette,
)
from plan_logement.rendu.notice import pages_html
from plan_logement.rendu.plan_svg import ecrire_svg
from plan_logement.rendu.svg import MARGE, page_du_plan
from plan_logement.rendu.tableaux import (
    HAUT_TABLEAUX,
    cotes_cloisons_layer,
    depassements_tableaux,
    tableaux_layer,
)
from plan_logement.rendu.terrasse import (
    bande_gauche,
    longueurs_terrasse,
    terrasse_layer,
)
from plan_logement.rendu.travaux_svg import ecrire_svg_travaux

LIBELLES = {"demolir": "a demolir", "conserve": "a conserver", "creer": "a creer", "existant": "existant"}  # statut d'un mur ou d'une porte -> mot du decompte des travaux
VUE_PLOMBERIE = "plomberie"  # la vue (cle vues de futur.json) qui porte sa propre legende
VUE_ELECTRIQUE = "electrique"  # la vue dont tous les calques, sauf ceux de CALQUES_PLEINS, sont dessines pales : seule l'electricite reste en couleur
CALQUES_PLEINS = ("electricite", "cartouche")
ECHELLES_DU_PDF = (50, 75, 100, 150, 200)  # 1/50, sinon la premiere ou la page tient sur A3
BANDE_SOUS_PLAN = HAUT_TABLEAUX + HAUT_LEGENDE  # hauteur ajoutee a la page sous le plan, la meme sur tous les plans : tableaux ou terrasse (HAUT_TABLEAUX), puis legende et cartouche (HAUT_LEGENDE)


def generer_plan(projet: Projet, chemin: Path, sortie: Path, filigrane: bool = True, vue: str | None = None) -> None:
    """Ecrit le SVG d'un plan et affiche ses surfaces et ses controles.
    filigrane : le calque reference (le scan) est visible, pale (opacite 35 %) et verrouille, et <sortie>-infos.json est ecrit a cote du SVG ;
    sans filigrane, le calque reference est masque (pour exporter un PNG) et le fichier d'infos n'est pas ecrit.
    vue : nom d'une vue de la cle "vues" du JSON : seuls les calques listes (ids du SVG) sont visibles. Sans vue, les calques gardent leur visibilite.
    La terrasse n'est dessinee que par une vue qui liste le calque terrasse."""
    donnees = charger(chemin)
    plan = Plan(donnees)
    est_actuel = chemin.resolve() == projet.actuel.resolve()
    nets = plan.nets()
    total = plan.total(nets)
    if est_actuel:  # le total du plan actuel est controle quel que soit le plan genere
        donnees_actuel, actuel = donnees, plan
        total_actuel = total
    else:
        donnees_actuel = charger(projet.actuel)
        actuel = Plan(donnees_actuel)
        total_actuel = actuel.total(actuel.nets())
    attendu = lire_logement(projet.logement).total_attendu_m2
    verifier_total(total_actuel, attendu)
    verifier_page(plan)
    afficher_surfaces(plan, nets, total, attendu if est_actuel else None)
    # les mesures laser sont faites sur le plan actuel : une longueur du futur n'est confirmee que si elle va des memes faces de mur que dans l'actuel
    releve_lu = releve_laser(projet)
    releve = None if releve_lu is None else releve_des_tableaux(releve_lu, actuel, donnees_actuel["axes"])
    menuiseries = hauteurs_connues([] if releve_lu is None else releve_lu.get("menuiseries", []), donnees.get("hauteurs_menuiseries", {}))
    for ligne in (alignements(donnees) + controles(plan) + vantaux_sur_objets(plan, menuiseries) + coffres_sur_objets(plan, menuiseries)
                  + poutres_sur_objets(plan, donnees.get("hauteur_plafond_m"))):
        print(ligne)
    for tuyau, mur, _ in traversees(plan):  # information, pas un avertissement : un tuyau qui passe dans un mur est a prevoir avant les travaux
        print(f"plomberie : le tuyau {tuyau} traverse {mur}")
    calques_extra, gauche, calques_de_la_vue = empiler_calques(plan, donnees, nets, total, vue, releve)
    pales = [c for c in calques_de_la_vue if c not in CALQUES_PLEINS] if vue == VUE_ELECTRIQUE else []
    ecrire_svg(plan, nets, sortie, filigrane, calques_de_la_vue, calques_extra, BANDE_SOUS_PLAN, gauche, cotes_mobilier(plan, donnees.get("cotes_mobilier", [])), pales,
                projet.sources)


def releve_laser(projet: Projet) -> dict | None:
    """Le releve au metre laser du plan actuel (donnees/releve-actuel.json) : cles mesures, troncons, le_long, non_mesurables et menuiseries. None sans le fichier. Un id en double arrete le programme (verifier_releve)."""
    if not projet.releve.is_file():
        return None
    releve = lire_json(projet.releve)
    verifier_releve(releve, projet.releve.name)
    return releve


def exiger_futur(projet: Projet, commande: str) -> None:
    """Arrete le programme, en nommant le fichier, si le logement n'a pas de plan futur."""
    if not projet.futur.is_file():
        raise SystemExit(f"{projet.futur.name} absent : la commande {commande} a besoin du plan futur (docs/donnees.md)")


def verifier_total(total_actuel: float, attendu: float | None) -> None:
    """Arrete le programme si le total du plan actuel s'ecarte de l'attendu (cle total_attendu_m2 de logement.json, rien sans elle) de 0,005 m2 ou plus : le seul total controle,
    celui du plan futur n'est pas force."""
    if attendu is not None and abs(total_actuel - attendu) >= 0.005:
        raise SystemExit(f"le total du plan actuel s'ecarte de {attendu} m2 : {total_actuel:.4f}")


def verifier_page(plan: Plan) -> None:
    """Arrete le programme si les faces exterieures des murs du contour sortent de la page (le cadre et sa marge), ce qu'un cadre_dessin mal donne peut faire."""
    page = page_du_plan(plan)
    x0, y0, x1, y1 = plan.contour_beton().bounds
    dehors = [cote for cote, sort in (("de gauche", x0 < page.gauche - MARGE), ("du haut", y0 < page.haut - MARGE),
                                      ("de droite", x1 > page.gauche + page.largeur + MARGE), ("du bas", y1 > page.haut + page.hauteur + MARGE)) if sort]
    if dehors:
        raise SystemExit(f"le mur {', '.join(dehors)} sort de la page : corriger ou retirer la cle cadre_dessin")


def afficher_surfaces(plan: Plan, nets: dict[str, float], total: float, attendu: float | None) -> None:
    """Affiche l'echelle, la surface de chaque piece, de chaque zone hors total, puis le total (avec l'attendu, s'il est donne : le plan actuel)."""
    print(f"echelle {plan.S:.3f} px par m")
    for k, (nom, _) in plan.noms.items():
        print(f"{nom:<18} {nets[k]:7.2f} m2")
    for k, libelle in plan.libelles_hors_total().items():
        print(f"{k:<18} {nets[k]:7.2f} m2   ({libelle})")
    print(f"{'Total':<18} {total:7.2f} m2" + (f"   (attendu : {attendu})" if attendu is not None else ""))


def empiler_calques(plan: Plan, donnees: dict, nets: dict[str, float], total: float, vue: str | None,
                    releve: ReleveLaser | None) -> tuple[list[str], float, list[str] | None]:
    """Les calques ajoutes apres les cotes (grille, terrasse, garage, tableaux, cartouche), poses sous le plan dans BANDE_SOUS_PLAN, la largeur ajoutee a sa gauche (terrasse, 0 sans elle) et les calques visibles de la vue (None sans vue). Une vue inconnue arrete le programme,
    comme une vue qui liste la terrasse et les tableaux (ils prennent la meme place sous le plan).
    La terrasse n'est dessinee que par une vue qui liste son calque, jamais sans vue.
    releve : le releve laser, qui met en rouge les valeurs des tableaux qu'il ne confirme pas (en gris un mur non mesurable) ; None sans releve : tout en noir."""
    calques_extra = [grille_layer(plan, donnees["axes"])]  # calque masque : a afficher dans Inkscape
    gauche = 0.0
    calques_de_la_vue = None
    if vue is not None:  # une vue : seuls ses calques sont visibles (SVG de travail pour le PNG de la vue)
        calques_de_la_vue = donnees.get("vues", {}).get(vue)
        if calques_de_la_vue is None:
            raise SystemExit(f"vue inconnue : {vue} (cle vues du JSON)")
        if "terrasse" in calques_de_la_vue and "tableaux" in calques_de_la_vue:
            raise SystemExit(f"la vue {vue} liste la terrasse et les tableaux : ils prennent la meme place sous le plan (cle vues du JSON)")
    avec_terrasse = "terrasse" in donnees and calques_de_la_vue is not None and "terrasse" in calques_de_la_vue  # calque hors contour : sa page grandit a gauche du plan
    if avec_terrasse:
        amenagements = donnees.get("amenagements_terrasse", [])
        calques_extra.append(terrasse_layer(plan, donnees["terrasse"], amenagements))
        gauche = bande_gauche(donnees["terrasse"], page_du_plan(plan))
        print(f"{'Terrasse':<18} {surface_terrasse(plan, donnees['terrasse']).area / plan.S ** 2:7.2f} m2   (hors total)")
        for zone in amenagements:
            print(f"{zone['nom']:<18} {surface_amenagement(plan, zone):7.2f} m2   (hors total)")
    if plan.garage:  # box du garage sous le logement : calque masque, affiche par les vues qui le listent ("garage" et "terrasse")
        calques_extra.append(garage_layer(plan))
        print("box du garage sous : " + ", ".join(f"{nom} {m2:.2f} m2" for nom, m2 in pieces_au_dessus(plan)))
    if plan.tableaux:  # tableaux juste sous le plan (a la place de la terrasse), cotes des cloisons sur un calque a part
        murs = longueurs_murs(plan)
        for ligne in depassements_tableaux(plan, nets, murs, releve):
            print(ligne)
        calques_extra += [cotes_cloisons_layer(plan, murs), tableaux_layer(plan, nets, murs, releve)]
    if "cartouche" in donnees:  # bande du bas, sous les tableaux ou la terrasse : legende, echelle graphique, cartouche
        entrees = legende_plomberie(plan) if vue == VUE_PLOMBERIE else legende(plan, avec_terrasse, calques_de_la_vue)
        infos = donnees["cartouche"]
        if vue in infos.get("sous_titres_vues", {}):  # une vue peut avoir son propre sous-titre, qui dit ce qu'elle montre
            infos = {**infos, "sous_titre": infos["sous_titres_vues"][vue]}
        longueurs = longueurs_terrasse(plan, donnees["terrasse"]) if avec_terrasse else None
        calques_extra.append(cartouche_layer(plan, total, infos, entrees, HAUT_TABLEAUX, longueurs))
    return calques_extra, gauche, calques_de_la_vue


def decompte(noms: list[str]) -> str:
    return str(len(noms)) + (f" ({', '.join(noms)})" if noms else "")


def generer_travaux(projet: Projet, sortie: Path) -> None:
    """Ecrit le plan de demolition et de construction (SVG) : les murs interieurs de donnees/actuel.json compares a ceux de donnees/futur.json,
    a demolir en jaune, a creer en vert, conserves en noir (regle de comparaison : modele/travaux.py), et affiche le decompte des murs par statut, puis un ATTENTION par numero de mur ou de porte
    qui ne designe pas la meme chose dans les deux plans (numeros_reutilises).
    Le plan n'a ni scan en filigrane ni fichier d'infos : tout vient des deux JSON. Sans la cle sur_dalle, pas de zone de sur-dalle."""
    exiger_futur(projet, "travaux")
    donnees, donnees_actuel = charger(projet.futur), charger(projet.actuel)
    if "cartouche" not in donnees:
        raise SystemExit(f"{projet.futur.name} : cle cartouche absente, demandee par la commande travaux (docs/donnees.md)")
    actuel, futur = Plan(donnees_actuel), Plan(donnees)
    troncons = comparer(actuel, futur)
    beton = actuel.beton()
    longueurs: dict[tuple[str, str], dict[str, float]] = {}  # (plan, nom du mur) -> statut -> longueur en m
    for t in troncons:
        par_statut = longueurs.setdefault((t.plan, t.mur.nom), {})
        par_statut[t.statut] = par_statut.get(t.statut, 0.0) + longueur_m(t, beton, actuel.S)
    print(f"murs interieurs : longueur d'axe en m, hors murs en beton et hors portes (deux murs sont les memes a {TOLERANCE_M} m pres)")
    for (plan, nom), par_statut in longueurs.items():
        print(f"{plan + ' ' + nom:<20} " + "   ".join(f"{LIBELLES[statut]} {m:.2f}" for statut, m in par_statut.items()))
    for statut, (entiers, partiels) in bilan(troncons).items():
        print(f"murs {LIBELLES[statut]} : {decompte(entiers)} en entier, {decompte(partiels)} en partie")
    portes_par_statut = portes(actuel.battants + actuel.coulissantes, futur.battants + futur.coulissantes, TOLERANCE_M * actuel.S)
    print("portes interieures : " + ", ".join(f"{p.numero} {LIBELLES[statut]}" for statut, p in portes_par_statut))
    for ligne in numeros_reutilises(actuel, futur):
        print(ligne)
    total = futur.total(futur.nets())
    print(f"surface du plan futur (cartouche) : {total:.2f} m2")
    zone, legende_sur_dalle = None, None
    if "sur_dalle" in donnees_actuel:
        sur_dalle = donnees_actuel["sur_dalle"]  # la zone est celle de la piece (calculee sur le dessin), l'epaisseur est un fait donne
        zone = actuel.zones()[sur_dalle["piece"]]
        surface_m2 = zone.area / actuel.S**2
        print(f"sur-dalle a deposer : {surface_m2:.2f} m2 sur {sur_dalle['epaisseur_m'] * 100:.0f} cm, soit {surface_m2 * sur_dalle['epaisseur_m']:.2f} m3")
        legende_sur_dalle = (sur_dalle["epaisseur_m"], surface_m2)
    entrees = legende_travaux(actuel, futur, legende_sur_dalle)
    cartouche = cartouche_layer(futur, total, {**donnees["cartouche"], "sous_titre": "Plan de démolition et de construction"}, entrees, HAUT_TABLEAUX)
    ecrire_svg_travaux(actuel, futur, troncons, coins("actuel", actuel, troncons) + coins("futur", futur, troncons), portes_par_statut, zone,
                       cartouche, BANDE_SOUS_PLAN, sortie)


def generer_releve(projet: Projet, sortie: Path) -> None:
    """Ecrit la fiche de releve au metre laser du plan actuel (Markdown, voir rendu/fiche_releve.py)."""
    donnees = charger(projet.actuel)
    sortie.write_text(fiche_releve(Plan(donnees), donnees["epaisseur_cloisons_m"]), encoding="utf-8", newline="\n")
    print("ecrit", sortie)


def generer_maquette(projet: Projet, sortie: Path) -> None:
    """Ecrit la maquette 3D du plan futur (OBJ, et le MTL de meme nom a cote, voir rendu/maquette.py) : murs a la hauteur sous plafond (hauteur_plafond_m),
    ouvertures des menuiseries (hauteurs du releve laser ou de la cle hauteurs_menuiseries de futur.json), sols (carrelage pour les zones de la cle
    sols_carrelage, parquet sinon), revetements muraux (cle revetements_muraux), vitres et vantaux des fenetres, une boite (ou la forme de son champ `forme`) par meuble ou equipement, les radiateurs
    et les plaques des prises et interrupteurs (a la hauteur de la cle hauteurs_electricite, ou une hauteur supposee), et les conduits de la cle conduits_maquette
    (conduit rond, ventilateur en ligne et bouche, sans caisson) et les bouches d'aeration de la cle bouches (a la hauteur de la cle bouches_sous_plafond_m)."""
    exiger_futur(projet, "maquette")
    donnees = charger(projet.futur)
    if "hauteur_plafond_m" not in donnees:
        raise SystemExit(f"{projet.futur.name} : cle hauteur_plafond_m absente, demandee par la commande maquette (docs/donnees.md)")
    plan = Plan(donnees)
    releve = releve_laser(projet)
    hauteurs = hauteurs_menuiseries(plan, [] if releve is None else releve.get("menuiseries", []), donnees.get("hauteurs_menuiseries", {}))
    nombre = ecrire_maquette(plan, hauteurs, reglages_maquette(donnees), projet.textures, sortie)
    print("ecrit", sortie, f"({nombre} objets)")


def generer_dossier(projet: Projet, sortie: Path) -> None:
    """Ecrit le PDF du dossier de devis (cle dossier de logement.json) : le texte "avant", les images, puis le texte "apres".
    Lit les PNG de plans/ (lancer `tout` avant) et, s'il en liste, les images de vues-3d/ (rendues hors de l'outil, a partir de la maquette)."""
    dossier = lire_logement(projet.logement).dossier
    if dossier is None:
        raise SystemExit("logement.json : cle dossier absente, demandee par la commande dossier (docs/donnees.md)")
    images = [projet.image(chemin) for chemin in dossier.images]
    manquants = [f"{png.parent.name}/{png.name}" for png in images if not png.is_file()]
    if manquants:
        raise SystemExit(f"PNG manquants (lancer `tout` pour plans/ ; les images de vues-3d/ se rendent hors de l'outil) : {', '.join(manquants)}")
    avant, apres = (pages_html((projet.donnees / nom).read_text(encoding="utf-8")) for nom in (dossier.avant, dossier.apres))
    exporter_dossier([*avant, *images, *apres], [png for png in images if png.parent == projet.plans], sortie)


def afficher_ecarts(projet: Projet) -> None:
    """Affiche, pour chaque mesure de donnees/releve-actuel.json, la longueur dessinee, la longueur mesuree et leur ecart (voir modele/releve.py),
    puis les murs du plan actuel dont le releve ne confirme pas la longueur (en rouge dans le tableau des murs) et ceux qui sont non mesurables
    (en gris), avec la raison donnee par la cle non_mesurables du releve (statut_mur)."""
    releve_lu = releve_laser(projet)
    if releve_lu is None:
        raise SystemExit(f"{projet.releve.name} absent : la commande ecarts compare le releve laser au plan actuel (docs/donnees.md)")
    donnees = charger(projet.actuel)
    plan = Plan(donnees)
    releve = releve_des_tableaux(releve_lu, plan, donnees["axes"])
    libre = espace_libre(plan)
    print(f"{'mesure':<14} {'dessine':>8} {'mesure':>8} {'ecart':>8} {'%':>6}  nom")
    for m in releve_lu["mesures"]:
        dessine = longueur_dessinee(libre, donnees["axes"], m)
        mesure = longueur_mesuree(m)
        ecart = mesure - dessine
        print(f"{m['id']:<14} {dessine:8.3f} {mesure:8.3f} {ecart:+8.3f} {ecart / dessine * 100:+6.1f}  {m['nom']}")
    statuts = [(m["numero"], statut_mur(m, releve)) for m in longueurs_murs(plan)]
    non_releves = [numero for numero, statut in statuts if statut == MUR_NON_RELEVE]
    non_mesurables = [f"{numero} ({releve.non_mesurables[numero]})" for numero, statut in statuts if statut == MUR_NON_MESURABLE]
    print("murs non confirmes par le releve : " + (", ".join(non_releves) or "aucun"))
    print("murs non mesurables : " + (", ".join(non_mesurables) or "aucun"))


def verifier_vue_pdf(projet: Projet, vue_pdf: tuple[str, str] | None) -> None:
    """Arrete le programme si la cle vue_pdf de logement.json nomme un autre plan que actuel ou futur, ou une vue absente de la cle vues de ce plan."""
    if vue_pdf is None:
        return
    nom, vue = vue_pdf
    if nom not in ("actuel", "futur"):
        raise SystemExit(f"logement.json : vue_pdf : plan {nom!r} inconnu (attendu : actuel ou futur)")
    if nom == "futur" and not projet.futur.is_file():  # sans plan futur, tout ne produit rien de ce qui le concerne
        return
    if vue not in charger(projet.donnees / f"{nom}.json").get("vues", {}):
        raise SystemExit(f"logement.json : vue_pdf : la vue {vue!r} n'est pas dans la cle vues de {nom}.json")


def generer_tout(projet: Projet) -> None:
    """Regenere tous les fichiers de plans/ : pour chaque plan (actuel, futur) le SVG, son fichier d'infos, le PNG sans filigrane, le PNG avec filigrane
    et un PNG sans filigrane par vue (cle "vues" du JSON), le PDF A3 de la vue de la cle vue_pdf de logement.json, puis le plan de demolition et de construction
    (SVG et PNG), la maquette 3D du plan futur (OBJ et MTL), la fiche de releve du plan actuel et le PDF du dossier de devis (cle dossier de logement.json ; il demande aussi les images de vues-3d/ qu'il liste, non produites ici).
    Sans scan, pas de PNG avec filigrane ; sans futur.json, seuls le plan actuel et sa fiche de releve ; sans cartouche, pas de plan de demolition et de construction ; sans hauteur_plafond_m, pas de maquette 3D.
    Une erreur arrete tout : aucun fichier n'est ecrit apres elle."""
    logement = lire_logement(projet.logement)
    verifier_vue_pdf(projet, logement.vue_pdf)
    TRAVAIL.mkdir(parents=True, exist_ok=True)
    projet.plans.mkdir(exist_ok=True)
    avec_futur = projet.futur.is_file()
    if not avec_futur:
        print("pas de futur.json : seuls le plan actuel et sa fiche de releve sont generes (ni travaux, ni maquette 3D, ni dossier de devis)")
    for nom in ("actuel", "futur") if avec_futur else ("actuel",):
        donnees = projet.donnees / f"{nom}.json"
        svg = projet.plans / f"{nom}.svg"
        generer_plan(projet, donnees, svg)
        sans_filigrane = {None: projet.plans / f"{nom}.png", **{vue: projet.plans / f"{nom}-{vue}.png" for vue in charger(donnees).get("vues", {})}}  # vue (None : tous les calques) -> PNG
        for vue, png in sans_filigrane.items():
            svg_de_travail = TRAVAIL / f"{png.stem}.svg"
            with contextlib.redirect_stdout(io.StringIO()):  # les surfaces et les controles sont deja affiches
                generer_plan(projet, donnees, svg_de_travail, filigrane=False, vue=vue)
            exporter_png(svg_de_travail, png)
            if (nom, vue) == logement.vue_pdf:
                echelle = echelle_qui_tient(*taille_page(svg_de_travail), ECHELLE_PX_PAR_M, ECHELLES_DU_PDF)
                if echelle != ECHELLES_DU_PDF[0]:
                    print(f"{nom}.pdf : la page ne tient pas sur A3 a 1/{ECHELLES_DU_PDF[0]}, echelle 1/{echelle}")
                exporter_pdf(svg_de_travail, projet.plans / f"{nom}.pdf", ECHELLE_PX_PAR_M, echelle)  # la vue n'a pas d'autre page que celle de son PNG : le meme SVG
        if "scan" in charger(donnees):
            exporter_png(svg, projet.plans / f"{nom}-filigrane.png")
    if avec_futur:
        futur = charger(projet.futur)
        if "cartouche" in futur:
            travaux = projet.plans / "demolition-construction.svg"
            generer_travaux(projet, travaux)
            exporter_png(travaux, projet.plans / "demolition-construction.png")
        else:
            print("pas de plan de demolition et de construction (cle cartouche absente)")
        if "hauteur_plafond_m" in futur:
            generer_maquette(projet, projet.plans / "futur.obj")
        else:
            print("pas de maquette 3D (cle hauteur_plafond_m absente)")
    generer_releve(projet, projet.plans / "actuel-releve.md")
    if avec_futur and logement.dossier is None:
        print("pas de dossier de devis (cle dossier absente de logement.json)")
    elif avec_futur:
        generer_dossier(projet, projet.plans / "dossier-devis.pdf")
