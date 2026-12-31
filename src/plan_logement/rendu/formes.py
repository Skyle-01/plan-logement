"""Formes plus parlantes qu'une boite pour un equipement, un meuble ou un plan de travail (champ `forme` : bibliotheque, lit, dressing, echelle, baignoire, vasque, wc, canape, fauteuil, table, chaise, piano, chaussures, banc, porte_manteau, miroir, meuble_vasque, cuisine, evier, meuble_haut, colonne, four, seche_serviette) : les objets de la maquette de chaque forme."""
import math
from collections.abc import Callable
from itertools import combinations, pairwise
from random import Random

from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

from plan_logement.modele.plan import MATELAS_M, Plan, etage
from plan_logement.modele.travaux import unir
from plan_logement.rendu.volumes import (
    Face,
    Objet,
    decaler,
    en_metres,
    extruder,
    repere_rectangle,
    tourner,
)

# couleurs des livres d'une bibliotheque, tons sourds : des materiaux comme les autres
COULEURS_LIVRES = {
    "livre_brique": (0.35, 0.08, 0.05),
    "livre_bleu": (0.05, 0.09, 0.20),
    "livre_vert": (0.06, 0.18, 0.10),
    "livre_ocre": (0.55, 0.35, 0.08),
    "livre_creme": (0.75, 0.68, 0.52),
    "livre_bordeaux": (0.25, 0.03, 0.06),
}
LIVRES = list(COULEURS_LIVRES)
# couleurs des vetements du dressing, tons sourds : des materiaux comme les autres
COULEURS_VETEMENTS = {
    "vetement_gris": (0.18, 0.18, 0.19),
    "vetement_marine": (0.02, 0.04, 0.10),
    "vetement_beige": (0.50, 0.42, 0.30),
    "vetement_noir": (0.02, 0.02, 0.02),
    "vetement_kaki": (0.12, 0.14, 0.06),
    "vetement_blanc_casse": (0.65, 0.62, 0.55),
}
VETEMENTS = list(COULEURS_VETEMENTS)
# bibliotheque (equipement de forme "bibliotheque") : dimensions en m
PLANCHE_M = 0.02  # epaisseur des planches et des montants
TRAVEE_M = 0.55  # largeur visee d'une travee (entre deux montants)
TOLERANCE_CASES_M = 1e-5  # ecart admis entre le bord d'une case et celui du meuble : la largeur relue du plan (coordonnees arrondies a 0,0001 px) s'ecarte de celle du JSON de 0,000004 m au plus
BAS_FERME_M = 0.55  # bibliotheque posee au sol : bas ferme, a hauteur de table de chevet
NICHE_M = 0.40  # bibliotheque posee au sol : niche vide au-dessus du bas ferme (lampe de chevet)
TELE_M = (1.00, 0.05)  # tele d'une bibliotheque a cases, ecran 16/9 : largeur sans le champ `largeur_tele_m`, epaisseur (supposees)
TETE_DE_LIT_M = 0.06  # epaisseur de la tete de lit d'un equipement de forme "lit" (supposee)
# linge d'un lit (supposes) : la couette couvre le lit du pied jusqu'a COUETTE_RETRAIT_M de la tete de lit, les oreillers sont entre les deux
COUETTE_RETRAIT_M = 0.50  # distance entre la tete de lit et le bord de la couette
DEBORD_M = 0.03  # la couette depasse du matelas sur les cotes et au pied
TOMBE_M = 0.25  # la couette tombe sous le dessus du matelas
EPAISSEUR_COUETTE_M = 0.06  # epaisseur de la couette au-dessus du matelas
OREILLER_LONGUEUR_M = 0.65  # en travers du lit
OREILLER_PROFONDEUR_M = 0.45  # le long du lit
OREILLER_RETRAIT_M = 0.02  # ecart entre la tete de lit et les oreillers
OREILLER_HAUTEUR_M = 0.12  # epaisseur d'un oreiller au-dessus du matelas
# echelle droite (equipement de forme "echelle") : dimensions en m, supposees
MONTANT_M = 0.04  # section d'un montant
BARREAU_M = 0.03  # section d'un barreau
PAS_BARREAUX_M = 0.28  # ecart entre deux barreaux ; le dessus du premier est a cette hauteur du sol
# baignoire et vasque (equipements de forme "baignoire" et "vasque") : dimensions en m, supposees
CUVE_BAIGNOIRE_M = (0.05, 0.15, 0.40)  # cuve : largeur du bord autour d'elle, rayon de ses coins vue de dessus, profondeur depuis le dessus du bord
CUVE_VASQUE_M = (0.02, 0.10, 0.12)
HAUTEUR_ROBINET_M = 0.20  # du dessus du bord au centre du corps du robinet
CORPS_ROBINET_M = (0.06, 0.16, 0.05)  # corps du robinet contre le mur : saillie, largeur, hauteur
BEC_M = (0.15, 0.03, 0.025)  # bec : saillie depuis le mur, largeur, hauteur ; sous le corps, au-dessus de la cuve
COLONNE_M = 0.025  # section du tube et du bras de la colonne de douche
COLONNE_HAUT_M = 2.05  # dessus du bras de la colonne de douche
BRAS_M = 0.35  # saillie du bras depuis le mur
POMME_M = 0.25  # cote de la pomme de douche, carree, sous le bout du bras
POMME_EPAISSEUR_M = 0.015
# WC a poser a reservoir attenant (equipement de forme "wc") : dimensions en m, supposees ; le reservoir est contre le mur
RESERVOIR_M = 0.17  # profondeur du reservoir
LARGEUR_RESERVOIR_M = 0.36
HAUTEUR_CUVETTE_M = 0.40  # dessus de la cuvette (et dessous du reservoir)
CUVETTE_M = 0.10  # epaisseur de la cuvette : sa cuve descend de 10 cm
BORD_CUVETTE_M = 0.04  # largeur du bord de la cuvette
RECUL_CUVETTE_M = 0.10  # du mur a l'arriere de la cuvette (sous le reservoir)
PIED_M = (0.12, 0.50, 0.22)  # pied ovale sous la cuvette : debut et fin depuis le mur, largeur

# canape et fauteuil (dimensions supposees)
DOSSIER_M = 0.15  # epaisseur du dossier
LARGEUR_ACCOUDOIR_M = {"canape": 0.15, "fauteuil": 0.08}  # plus etroit sur un fauteuil, pour lui garder une assise assez large
HAUTEUR_ACCOUDOIR_M = 0.60
CAISSE_M = 0.25  # dessus de la caisse sous les coussins d'assise
ASSISE_M = 0.43  # dessus des coussins d'assise
COUSSIN_M = 0.75  # largeur visee d'un coussin d'assise
JOINT_COUSSINS_M = 0.01  # ecart entre deux coussins d'assise
# table et chaise (dimensions supposees)
PLATEAU_M = 0.04  # epaisseur du plateau d'une table, de l'assise d'une chaise et du plateau du plan de travail de la cuisine (forme "cuisine")
PIED_TABLE_M = 0.05  # section d'un pied carre de table
PIED_CHAISE_M = 0.03  # section d'un pied carre de chaise, et de la barre de son repose-pieds
RETRAIT_PIED_M = 0.03  # du bord du plateau ou de l'assise au pied
ASSISE_CHAISE_M = 0.725  # dessus de l'assise d'une chaise
DOSSIER_CHAISE_M = 0.02  # epaisseur du dossier d'une chaise
REPOSE_PIEDS_M = 0.25  # dessus du repose-pieds d'une chaise
# piano numerique console (dimensions supposees)
JOUE_M = 0.04  # epaisseur d'une joue (cote du meuble)
CLAVIER_M = (0.64, 0.70, 0.72)  # dessous de la caisse du clavier, dessus de la caisse (dessous des touches), dessus des touches blanches
PROFONDEUR_CLAVIER_M = 0.16  # les touches blanches depassent du corps vers l'avant
TOUCHES_BLANCHES = 52  # 88 touches, de la au do
JEU_TOUCHES_M = 0.001  # ecart entre deux touches blanches
NOIRES_APRES = {0, 2, 3, 5, 6}  # rang d'une touche blanche dans l'octave depuis le la (la si do re mi fa sol) suivie d'une touche noire
NOIRE_M = (0.6, 0.10, 0.012)  # touche noire : largeur (part d'une blanche), longueur, hauteur au-dessus des blanches
PANNEAU_ARRIERE_M = (0.02, 0.10)  # epaisseur et hauteur du dessous du panneau arriere sous le clavier
PEDALIER_M = (0.30, 0.25, 0.08)  # boite des pedales, posee au sol : largeur, profondeur depuis le dos, hauteur
# meuble a chaussures a abattants (meuble de forme "chaussures") : dimensions supposees
LARGEUR_ABATTANT_M = 0.60  # largeur visee d'un abattant
RANGEES_ABATTANTS = 2
# banc-coffre a chaussures (meuble de forme "banc") : proportions supposees
ABATTANTS_BANC = 2
COUSSIN_BANC_M = 0.05  # epaisseur du coussin
BANDEAU_BANC_M = 0.08  # bandeau plein entre les abattants et le coussin
# porte-manteau (meuble de forme "porte_manteau"), une planche a crochets : dimensions en m, supposees
CROCHET_M = (0.02, 0.06)  # section et saillie d'un crochet
PAS_CROCHETS_M = 0.16  # ecart vise entre deux crochets
CADRE_MIROIR_M = 0.015  # largeur du cadre d'un miroir (supposee)
PAS_ARCHE = 32  # segments du demi-cercle d'un miroir en arche
RETRAIT_MIROIR_M = 0.01  # la glace est en retrait de l'avant du cadre
# meuble bas sous la vasque (meuble de forme "meuble_vasque") : proportions supposees
PIED_MEUBLE_VASQUE_M = (0.04, 0.10)  # section d'un pied, hauteur libre sous le caisson
TIROIR_BAS_M = 0.22  # hauteur des deux grands tiroirs du bas
COLONNE_TIROIRS_M = 0.28  # largeur d'une colonne de tiroirs, de chaque cote des portes
# dressing (equipement de forme "dressing") : dimensions en m, supposees
LARGEUR_PORTE_M = 0.45  # largeur visee d'une porte
SOCLE_M = 0.08  # hauteur du socle
RETRAIT_SOCLE_M = 0.05  # le socle est en retrait de la face avant
HAUT_BAS_M = 0.85  # hauteur du dessus des facades basses (portes basses et tiroirs)
CORNICHE_M = 0.10  # hauteur de la corniche, en haut
DEBORD_CORNICHE_M = 0.03  # la corniche depasse de la face avant
FACADE_M = 0.02  # epaisseur d'une facade (porte ou tiroir)
METAL_DORE = "laiton"  # materiau dore des poignees et des robinets
JOINT_M = 0.003  # jeu entre deux facades, et entre une facade et le socle ou la corniche
# angle d'ouverture d'une porte (etat ouvert) : a 90 degres, les portes de deux paires voisines, qui tournent autour de la meme cloison, se superposaient ; a 75, elles s'ecartent en V
OUVERTURE_PORTE_DEG = 75
CADRE_FACADE_M = 0.06  # largeur du cadre en relief d'une porte (style shaker)
CADRE_TIROIR_M = 0.04  # largeur du cadre en relief d'un tiroir
RELIEF_CADRE_M = 0.01  # le cadre depasse de la facade
POIGNEE_M = 0.012  # largeur d'une poignee barre (porte)
POIGNEE_HAUTE_M = 0.20  # hauteur de la poignee d'une porte haute
CENTRE_POIGNEE_HAUTE_M = 1.15  # hauteur du centre de la poignee d'une porte haute
POIGNEE_BASSE_M = 0.10  # hauteur de la poignee d'une porte basse
RETRAIT_POIGNEE_BASSE_M = 0.04  # distance entre le haut d'une porte basse et sa poignee
RETRAIT_POIGNEE_M = 0.05  # distance entre l'axe d'une poignee de porte et le bord ou les deux portes d'une paire se rejoignent
SAILLIE_POIGNEE_M = 0.025  # une poignee de porte depasse de la facade
LARGEUR_POIGNEE_TIROIR_M = 0.10
HAUTEUR_POIGNEE_TIROIR_M = 0.025
SAILLIE_POIGNEE_TIROIR_M = 0.02
PROFONDEUR_TIROIR_M = 0.45  # profondeur de la caisse d'un tiroir (supposee)
RETRAIT_CAISSE_M = 0.025  # la caisse d'un tiroir est plus basse que sa facade de 2,5 cm en haut et en bas (supposee)
TIRAGE_TIROIR_M = 0.25  # de combien un tiroir est tire dans l'etat ouvert
TABLETTE_PENDERIE_M = 2.15  # hauteur du dessus de la tablette d'une penderie (supposee)
HAUTEUR_TRINGLE_M = 2.05  # hauteur de l'axe d'une tringle (supposee)
TRINGLE_M = 0.02  # section carree d'une tringle
ETAGERES_MILIEU = 4  # nombre d'etageres au-dessus du haut d'une paire du milieu (supposee)
EPAISSEUR_HABIT_M = (0.02, 0.05)  # epaisseur d'un vetement suspendu (min, max ; supposee)
LARGEUR_HABIT_M = (0.40, 0.48)  # largeur d'un vetement suspendu, dans le sens de la profondeur (supposee)
LONGUEUR_HABIT_M = (0.60, 1.10)  # longueur d'un vetement suspendu (supposee)
GARNISSAGE_TRINGLE = (0.70, 0.90)  # part de la tringle garnie de vetements
RETRAIT_HABIT_M = 0.02  # le haut d'un vetement est sous l'axe de la tringle
GARDE_HABIT_M = 0.05  # un vetement suspendu finit au moins a 5 cm au-dessus du plancher de la partie haute
LARGEUR_PILE_M = (0.28, 0.32)  # largeur et profondeur d'une pile de linge plie (supposees)
HAUTEUR_PLI_M = (0.04, 0.06)  # hauteur d'un vetement plie (supposee)
NOMBRE_PLIS = (2, 6)  # nombre de vetements d'une pile
ECART_PILES_M = 0.03  # ecart entre deux piles cote a cote
MARGE_PILE_M = 0.03  # une pile ne monte pas a moins de 3 cm de la planche au-dessus
# cuisine a cadre (formes "cuisine", "evier", "meuble_haut", "colonne" et "four") : dimensions en m, supposees
DEBORD_PLATEAU_M = 0.02  # le plateau du plan de travail depasse des facades basses
UNE_PORTE_MAX_M = 0.60  # un caisson (bas ou haut) jusqu'a 60 cm de large a une porte, deux au-dela (courant)
REMPLISSAGE_MAX_M = 0.15  # un caisson plus etroit est une fileuse (panneau plein sans poignee)
POIGNEE_COQUILLE_M = (0.09, 0.03, 0.022)  # poignee coquille : largeur, hauteur, saillie
TRANCHES_COQUILLE = 6  # tranches du profil bombe d'une poignee coquille
BAC_EVIER_M = 0.40  # longueur interieure du bac d'un evier, le long du mur
PLAGE_ROBINET_M = 0.08  # bande a l'arriere d'un evier, contre le mur, ou se pose le mitigeur
CUVE_EVIER_M = (0.04, 0.04, 0.18)  # bord autour du bac, rayon de ses coins vu de dessus, profondeur (comme CUVE_VASQUE_M)
MITIGEUR_M = (0.025, 0.32, 0.20)  # mitigeur col de cygne : section du tube, hauteur du col au-dessus de l'evier, saillie du bec depuis l'axe du col
DESCENTE_BEC_M = 0.06  # le bec du mitigeur descend de 6 cm a son bout
MANETTE_M = (0.06, 0.015)  # manette du mitigeur : longueur, section
PETIT_BOIS_M = 0.015  # largeur des petits bois d'une porte vitree
EPAISSEUR_VITRE_PORTE_M = 0.004
VITRINE_MIN_M = 0.20  # hauteur minimale de la partie vitree d'un meuble haut
ASSIETTES_M = (0.11, 0.05)  # pile d'assiettes : rayon, hauteur
BOLS_M = (0.065, 0.08)  # pile de bols : rayon, hauteur
JEU_VAISSELLE_M = 0.005  # ecart minimal entre une pile d'assiettes et une pile de bols
POIGNEE_FOUR_M = (0.015, 0.04)  # poignee barre d'un four : section carree, distance de la porte (supposees)
MARGE_POIGNEE_FOUR_M = 0.08  # entre le bout de la poignee d'un four et le bord de sa porte (supposee)
HAUT_POIGNEE_FOUR_M = 0.05  # du haut de la porte d'un four au centre de sa poignee (supposee)
# seche-serviette electrique en echelle (equipement de forme "seche_serviette") : dimensions en m, supposees
TUBE_SECHE_M = 0.03  # diametre d'un montant (tube rond)
AXE_TUBES_M = 0.06  # distance du mur a l'axe des montants et des barreaux
BARREAU_SECHE_M = 0.02  # section d'un barreau (carre)
PAS_SECHE_M = 0.05  # ecart entre les axes de deux barreaux voisins
ESPACE_SECHE_M = 0.12  # espace sans barreau au milieu de la hauteur (pour glisser une serviette)
PATTE_SECHE_M = 0.02  # section d'une patte de fixation au mur
ECART_PATTE_M = 0.10  # distance de l'axe d'une patte au bas ou au haut du montant
BOITIER_SECHE_M = (0.12, 0.06, 0.03, 0.20)  # boitier de commande devant les barreaux, contre un montant : largeur, hauteur, epaisseur, du haut au centre


def debut_contre_mur(plan: Plan, point: Callable[[float, float], tuple[float, float]], longueur: float, largeur: float) -> bool:
    """Vrai si le milieu du petit cote s = 0 d'un rectangle (repere de repere_rectangle) est au moins aussi pres d'un mur du plan que celui du petit cote
    s = longueur. Le milieu, pas tout le cote : dans un coin, l'autre bout touche aussi le mur du grand cote par son extremite."""
    murs = plan.murs_pleins()
    return Point(point(0.0, largeur / 2)).distance(murs) <= Point(point(longueur, largeur / 2)).distance(murs)


def lit(e: dict, plan: Plan, plafond_m: float) -> list[Objet]:
    """Les objets d'un equipement de forme "lit" (polygone rectangle, en px) : le sommier (objet `<id>`, materiau de l'equipement), du sol au dessous
    du matelas, le matelas (objet `<id>_matelas`, materiau matelas), de MATELAS_M d'epaisseur sous `couchage_m`, et la tete de lit (objet `<id>_tete`,
    materiau de son champ `tete`, tete_de_lit sans lui), de TETE_DE_LIT_M d'epaisseur, du bas du sommier a `hauteur_m`, au bout dont le milieu est le plus proche d'un mur du plan, sur
    toute la largeur. Un lit haut (champ `poteaux_m` : section d'un poteau, le long du grand cote puis en travers) a un cadre de CADRE_LIT_M sous le matelas
    a la place du sommier, porte par 4 poteaux du sol au plafond aux coins de l'emprise (objet `<id>_poteaux`, materiau de l'equipement) ; son cadre et son matelas restent entre
    les poteaux, en travers. Le linge
    (materiau de son champ `linge`, linge_de_lit sans lui) : la couette (objet `<id>_couette`), du pied jusqu'a COUETTE_RETRAIT_M de la tete de lit, qui depasse du matelas de DEBORD_M
    et tombe de TOMBE_M, et deux oreillers cote a cote (objet `<id>_oreillers`) contre la tete de lit, un seul au milieu si le matelas est trop etroit pour deux. Un lit sans `couchage_m`, ou trop bas pour son matelas (et son
    cadre), arrete le programme."""
    if "couchage_m" not in e:
        raise SystemExit(f"lit {e['id']} : couchage_m absent (hauteur du dessus du matelas)")
    poteaux = e.get("poteaux_m")  # section d'un poteau d'un lit haut, None pour un lit pose au sol
    sous_matelas = e["couchage_m"] - MATELAS_M
    bas = etage(e)[0] if poteaux else 0.0  # bas du sommier ou du cadre (voir etage)
    if sous_matelas <= 0.0 or bas < 0.0:
        raise SystemExit(f"lit {e['id']} : couchage_m trop bas pour le matelas de {MATELAS_M} m")
    pave, point, longueur, largeur = repere_rectangle(e)
    t = TETE_DE_LIT_M * plan.S
    # le linge se place depuis la face de la tete de lit, vers le pied : sens vaut +1 si la tete est du cote s = 0, -1 sinon
    if debut_contre_mur(plan, point, longueur, largeur):
        tete, couchage, sens, face_tete, pied = (0.0, t), (t, longueur), 1, t, longueur
    else:
        tete, couchage, sens, face_tete, pied = (longueur - t, longueur), (0.0, longueur - t), -1, longueur - t, 0.0
    z = e["couchage_m"]
    # lit haut : le cadre et le matelas restent entre les poteaux, en travers ; la couette deborde du matelas de DEBORD_M, dans les poteaux (plus
    # epais que le debord) : elle ne sort de l'emprise qu'au pied, et ses cotes ne sont pas dans le plan de ceux du matelas (faces superposees, rayees au rendu)
    a, b = (c * plan.S for c in poteaux or (0.0, 0.0))
    debord = DEBORD_M * plan.S
    couette = pave(face_tete + sens * COUETTE_RETRAIT_M * plan.S, pied + sens * debord, b - debord, largeur - b + debord, z - TOMBE_M, z + EPAISSEUR_COUETTE_M)
    s0 = face_tete + sens * OREILLER_RETRAIT_M * plan.S
    s1 = s0 + sens * OREILLER_PROFONDEUR_M * plan.S
    demi = OREILLER_LONGUEUR_M * plan.S / 2
    # deux oreillers cote a cote s'ils tiennent sur le matelas (lit double), sinon un seul au milieu : sur un lit d'une place, deux depassaient
    centres = (largeur / 4, 3 * largeur / 4) if largeur - 2 * b >= 2 * OREILLER_LONGUEUR_M * plan.S else (largeur / 2,)
    oreillers = [face for centre in centres for face in pave(s0, s1, centre - demi, centre + demi, z, z + OREILLER_HAUTEUR_M)]
    materiau = e.get("materiau", "equipement")
    linge = e.get("linge", "linge_de_lit")
    objets = [Objet(e["id"], materiau, pave(*couchage, b, largeur - b, bas, sous_matelas)),
              Objet(f"{e['id']}_matelas", "matelas", pave(*couchage, b, largeur - b, sous_matelas, z)),
              Objet(f"{e['id']}_tete", e.get("tete", "tete_de_lit"), pave(*tete, 0.0, largeur, bas, e["hauteur_m"])),
              Objet(f"{e['id']}_couette", linge, couette),
              Objet(f"{e['id']}_oreillers", linge, oreillers)]
    if poteaux:
        faces_poteaux = [face for s0, s1 in ((0.0, a), (longueur - a, longueur)) for t0, t1 in ((0.0, b), (largeur - b, largeur))
                         for face in pave(s0, s1, t0, t1, 0.0, plafond_m)]
        objets.append(Objet(f"{e['id']}_poteaux", materiau, faces_poteaux))
    return objets


def bibliotheque(e: dict, plan: Plan, plafond_m: float) -> list[Objet]:
    """Les objets d'un equipement de forme "bibliotheque" (polygone rectangle, ou parallelogramme quand ses cotes ne sont pas d'equerre avec le mur, en px) : le bati (objet `<id>`, materiau de son champ `materiau`, bibliotheque sans lui :
    deux cotes, des montants tous les TRAVEE_M environ, une planche en bas, en haut et a chaque hauteur de `etageres_m`, sans fond pour laisser voir
    le mur) et les livres (un objet `<id>_<materiau>` par couleur). Une hauteur de `etageres_m` est celle du dessus de la planche, ou les livres sont
    poses : deux bibliotheques cote a cote qui ont les memes hauteurs ont leurs etageres alignees. Posee au sol (base_m 0), elle a un bas ferme de
    BAS_FERME_M, et au-dessus, avec le champ `niche` (vrai), une niche vide fermee par une planche dont le dessus est a BAS_FERME_M + NICHE_M. Les livres, de largeur, hauteur,
    profondeur et couleur variees, sont tires au hasard avec l'id pour graine : les memes a chaque generation. Avec le champ `cases`, le meuble suit ses
    cases a la place de la grille (voir bibliotheque_a_cases). Un autre polygone ou des hauteurs d'etageres hors de la bibliotheque
    ou pas croissantes arretent le programme. Avec le champ `vaisselle` (vrai), chaque case porte de la vaisselle (objet `<id>_vaisselle`, sanitaire, voir
    piles_de_vaisselle) a la place des livres."""
    if "cases" in e:
        return bibliotheque_a_cases(e, plan)
    pave, point, longueur, profondeur = repere_rectangle(e, biais=True)
    p = PLANCHE_M * plan.S
    base, haut = etage(e)
    travees = max(1, round(longueur / plan.S / TRAVEE_M))
    montants = [longueur * i / travees for i in range(travees + 1)]  # axes des cotes et des montants (px)
    debuts = [min(max(s - p / 2, 0.0), longueur - p) for s in montants]  # chaque montant fait une planche d'epaisseur, les cotes dans la bibliotheque
    bati = [face for s in debuts for face in pave(s, s + p, 0.0, profondeur, base, haut)]
    if base == 0.0:  # bas ferme, puis la niche vide s'il y en a une : le premier rang de livres est sur le bas ferme ou sur la planche qui ferme la niche
        bati += pave(0.0, longueur, 0.0, profondeur, 0.0, BAS_FERME_M)
        premier = BAS_FERME_M + NICHE_M if e.get("niche") else BAS_FERME_M
    else:  # le premier rang est sur la planche du bas
        premier = base + PLANCHE_M
    sols = [premier] + e["etageres_m"]  # dessus des planches qui portent des livres
    if any(b <= a + PLANCHE_M for a, b in pairwise(sols)) or sols[-1] >= haut - 2 * PLANCHE_M:
        raise SystemExit(f"bibliotheque {e['id']} : etageres_m doit croitre entre {premier + PLANCHE_M:.2f} et {haut - 2 * PLANCHE_M:.2f} m")
    bati += [face for z in sols + [haut] for face in pave(0.0, longueur, 0.0, profondeur, z - PLANCHE_M, z)]
    meuble = Objet(e["id"], e.get("materiau", "bibliotheque"), bati)
    if e.get("vaisselle"):
        piles = [face for z in sols for s0, s1 in pairwise(montants) for face in piles_de_vaisselle(point, plan.S, s0, s1, profondeur / 2, z)]
        return [meuble, Objet(f"{e['id']}_vaisselle", "sanitaire", piles)]
    plafonds = [z - PLANCHE_M for z in sols[1:]] + [haut - PLANCHE_M]  # dessous de la planche au-dessus de chaque rang

    tirage = Random(e["id"])
    livres: dict[str, list[Face]] = {nom: [] for nom in LIVRES}
    for z0, z1 in zip(sols, plafonds, strict=True):
        for s0, s1 in pairwise(montants):
            ranger_livres(tirage, livres, pave, plan.S, s0 + p, s1 - s0 - 2 * p, profondeur, z0, z1)
    return [meuble] + [Objet(f"{e['id']}_{nom}", nom, faces) for nom, faces in livres.items() if faces]


def ranger_livres(tirage: Random, livres: dict[str, list[Face]], pave: Callable[..., list[Face]], m: float, debut: float, ouverture: float, profondeur: float,
                  z0: float, z1: float) -> None:
    """Ajoute a `livres` (faces par materiau) les livres d'une case qui commence a `debut` et s'ouvre sur `ouverture` (px, le long du meuble), entre le
    dessus de sa planche du bas (z0, m) et le dessous de celle du haut (z1) : tasses depuis `debut`, la case garnie aux deux tiers environ."""
    libre = z1 - z0  # hauteur libre de la case
    s, fin = debut, debut + ouverture * tirage.uniform(0.6, 0.95)
    while True:
        if tirage.random() < 0.1:  # un vide entre deux rangees de livres
            s += tirage.uniform(0.04, 0.12) * m
        largeur = tirage.uniform(0.018, 0.045) * m
        if s + largeur > fin:
            break
        hauteur = min(libre - 0.01, tirage.uniform(0.18, 0.30))
        epaisseur = min(tirage.uniform(0.14, 0.20), profondeur / m - 0.02) * m  # profondeur du livre, au moins 1 cm de chaque cote
        t0 = (profondeur - epaisseur) / 2
        livres[tirage.choice(LIVRES)] += pave(s, s + largeur, t0, t0 + epaisseur, z0, z0 + hauteur)
        s += largeur


def ouvertures_cases(e: dict, largeur_m: float, base: float, haut: float) -> list[tuple[float, float, float, float]]:
    """Les ouvertures (gauche, droite, bas, haut, en m) des cases du champ `cases` d'une bibliotheque large de `largeur_m`, de `base` a `haut`. Une case
    est donnee par les axes des planches qui la bordent : son ouverture recule d'une demi-planche (champ `planche_m`, PLANCHE_M sans lui) sur un bord interieur et d'une
    planche entiere sur un bord du meuble, sauf en bas du meuble (le sol, entre deux pieds : pas de planche). Une case hors du meuble ou qui en
    chevauche une autre arrete le programme."""
    p = e.get("planche_m", PLANCHE_M)

    def recul(v: float, bord: float) -> float:
        return p if math.isclose(v, bord, abs_tol=TOLERANCE_CASES_M) else p / 2

    for (i, a), (j, b) in combinations(enumerate(e["cases"]), 2):
        if box(a[0], a[2], a[1], a[3]).intersection(box(b[0], b[2], b[1], b[3])).area > 1e-9:
            raise SystemExit(f"bibliotheque {e['id']} : les cases {i} et {j} se chevauchent")
    ouvertures = []
    for i, (g, d, b, h) in enumerate(e["cases"]):
        t = TOLERANCE_CASES_M
        if not (-t <= g < d <= largeur_m + t and base - t <= b < h <= haut + t):
            raise SystemExit(f"bibliotheque {e['id']} : la case {i} sort du meuble (0 a {largeur_m:.3f} m de large, {base} a {haut} m de haut)")
        bas = b if math.isclose(b, base, abs_tol=TOLERANCE_CASES_M) else b + p / 2
        ouvertures.append((round(g + recul(g, 0.0), 6), round(d - recul(d, largeur_m), 6), round(bas, 6), round(h - recul(h, haut), 6)))
    return ouvertures


def bati_hors_cases(ouvertures: list[tuple[float, float, float, float]], largeur_m: float, base: float, haut: float) -> list[tuple[float, float, float, float]]:
    """Les boites du bati (gauche, droite, bas, haut, en m) d'une bibliotheque a cases : le meuble decoupe en grille sur les bords des ouvertures, les
    cellules hors des ouvertures reunies en segments dans chaque rangee, une boite par segment. Les boites se touchent sans se recouvrir : pas de
    faces superposees dans un meme plan (elles scintillent au rendu)."""
    xs = sorted({0.0, round(largeur_m, 6)} | {x for o in ouvertures for x in o[:2]})
    zs = sorted({base, haut} | {z for o in ouvertures for z in o[2:]})

    def dans_une_case(x0: float, x1: float, zm: float) -> bool:
        xm = (x0 + x1) / 2
        return any(g < xm < d and b < zm < h for g, d, b, h in ouvertures)

    return [(x0, x1, z0, z1) for z0, z1 in pairwise(zs)
            for x0, x1 in unir([c for c in pairwise(xs) if not dans_une_case(*c, (z0 + z1) / 2)])]


def bibliotheque_a_cases(e: dict, plan: Plan) -> list[Objet]:
    """Les objets d'une bibliotheque de champ `cases` (liste de [gauche, droite, bas, haut] en m, vue de face, x depuis le bord gauche, z depuis le sol ;
    voir ouvertures_cases) : le bati (objet `<id>`), en planches pleines de toute la profondeur, sans fond, ou tout ce qui n'est pas une case (voir
    bati_hors_cases), les livres (un objet `<id>_<materiau>` par couleur, voir ranger_livres) dans chaque case sauf celle de la tele et celles du bas
    du meuble (le vide entre les pieds), et, si le champ `tele` donne le rang d'une case dans la liste, une tele (objet `<id>_tele`, materiau noir) de
    TELE_M (champ `largeur_tele_m` pour une autre largeur), centree dans cette case et posee sur sa planche. La gauche vue de face est le bout s = longueur du repere (repere_rectangle), ce qui
    suppose un polygone qui commence par la face avant et tourne dans le sens des aiguilles d'une montre sur le plan. Une tele
    plus grande que sa case ou un rang de case inconnu arrete le programme."""
    pave, _, longueur, profondeur = repere_rectangle(e)
    base, haut = etage(e)
    largeur_m = longueur / plan.S
    ouvertures = ouvertures_cases(e, largeur_m, base, haut)

    def de_face(g: float, d: float) -> tuple[float, float]:
        """L'intervalle s (px) d'un intervalle [g, d] (m) compte depuis la gauche vue de face."""
        return (largeur_m - d) * plan.S, (largeur_m - g) * plan.S

    bati = [face for g, d, b, h in bati_hors_cases(ouvertures, largeur_m, base, haut) for face in pave(*de_face(g, d), 0.0, profondeur, b, h)]
    tele = e.get("tele")
    if tele is not None and not 0 <= tele < len(ouvertures):
        raise SystemExit(f"bibliotheque {e['id']} : tele doit etre le rang d'une case, de 0 a {len(ouvertures) - 1}")
    tirage = Random(e["id"])
    livres: dict[str, list[Face]] = {nom: [] for nom in LIVRES}
    for i, (g, d, b, h) in enumerate(ouvertures):
        if i != tele and b != base:
            s0, s1 = de_face(g, d)
            ranger_livres(tirage, livres, pave, plan.S, s0, s1 - s0, profondeur, b, h)
    objets = [Objet(e["id"], e.get("materiau", "bibliotheque"), bati)] + [Objet(f"{e['id']}_{nom}", nom, faces) for nom, faces in livres.items() if faces]
    if tele is not None:
        g, d, b, h = ouvertures[tele]
        largeur, epaisseur = e.get("largeur_tele_m", TELE_M[0]), TELE_M[1]
        hauteur = largeur * 9 / 16
        if largeur > d - g or hauteur > h - b:
            raise SystemExit(f"bibliotheque {e['id']} : la tele de {largeur} x {hauteur:.3f} m ne rentre pas dans la case {tele}")
        milieu = (g + d) / 2
        t0 = (profondeur - epaisseur * plan.S) / 2
        objets.append(Objet(f"{e['id']}_tele", "noir", pave(*de_face(milieu - largeur / 2, milieu + largeur / 2), t0, t0 + epaisseur * plan.S, b, b + hauteur)))
    return objets


def suspendre_habits(boite: Callable[..., list[Face]], tirage: Random, habits: dict[str, list[Face]], m: float, s0: float, s1: float, d: float, z_tringle: float, z_plancher: float) -> None:
    """Ajoute a `habits` (faces par materiau) les vetements suspendus a la tringle de [s0, s1] (px), d est la profondeur de son axe (px) : des planches minces tassees depuis le bout s0 sur
    GARNISSAGE_TRINGLE de la longueur, avec de petits jeux, centrees sur la tringle, sous son axe de RETRAIT_HABIT_M et de longueur limitee pour finir a GARDE_HABIT_M au moins au-dessus de `z_plancher` (m)."""
    fin = s0 + (s1 - s0) * tirage.uniform(*GARNISSAGE_TRINGLE)
    haut = z_tringle - RETRAIT_HABIT_M
    s = s0
    while True:
        s += tirage.uniform(0.0, 0.01) * m
        epaisseur = tirage.uniform(*EPAISSEUR_HABIT_M) * m
        if s + epaisseur > fin:
            break
        hauteur = min(tirage.uniform(*LONGUEUR_HABIT_M), haut - z_plancher - GARDE_HABIT_M)
        demi = tirage.uniform(*LARGEUR_HABIT_M) * m / 2
        habits[tirage.choice(VETEMENTS)] += boite(s, s + epaisseur, d - demi, d + demi, haut - hauteur, haut)
        s += epaisseur


def empiler_piles(boite: Callable[..., list[Face]], tirage: Random, habits: dict[str, list[Face]], m: float, s0: float, s1: float, d: float, z_sol: float, z_plafond: float) -> None:
    """Ajoute a `habits` les piles de linge plie posees sur la surface horizontale de [s0, s1] (px) a la hauteur `z_sol` (m), sous la planche dont le dessous est a `z_plafond` (m) :
    autant de piles que possible, espacees de ECART_PILES_M et centrees sur la surface, de 2 a 6 vetements plies (voir NOMBRE_PLIS), centrees a la profondeur `d` (px) ; une pile s'arrete a MARGE_PILE_M de la planche."""
    place = LARGEUR_PILE_M[1] * m  # chaque pile a sa place, la plus grande largeur possible : les piles ne se touchent jamais
    ecart = ECART_PILES_M * m
    nombre = int((s1 - s0 + ecart) // (place + ecart))
    debut = s0 + (s1 - s0 - nombre * place - (nombre - 1) * ecart) / 2
    for k in range(nombre):
        centre = debut + k * (place + ecart) + place / 2
        z = z_sol
        for hauteur in [tirage.uniform(*HAUTEUR_PLI_M) for _ in range(tirage.randint(*NOMBRE_PLIS))]:
            if z + hauteur > z_plafond - MARGE_PILE_M:
                break
            largeur = tirage.uniform(*LARGEUR_PILE_M) * m
            profondeur = tirage.uniform(*LARGEUR_PILE_M) * m
            habits[tirage.choice(VETEMENTS)] += boite(centre - largeur / 2, centre + largeur / 2, d - profondeur / 2, d + profondeur / 2, z, z + hauteur)
            z += hauteur


def facade_avec_cadre(boite: Callable[..., list[Face]], avant: float, m: float, s0: float, s1: float, z0: float, z1: float, cadre: float, traverse_milieu: bool = False) -> list[Face]:
    """Une facade et son cadre en relief : deux montants de `cadre` (m) aux bouts, deux traverses en bas et en haut, et une au milieu si demande. `boite(s0, s1, d0, d1, z0, z1)` donne
    les faces d'un pave (s le long de la facade, d la distance au fond, px) ; `avant` est la distance (px) du fond a la face avant de la facade, `m` le nombre de px par metre.
    La facade fait FACADE_M, derriere `avant` ; le cadre depasse de RELIEF_CADRE_M devant `avant`."""
    facade, relief, c = FACADE_M * m, RELIEF_CADRE_M * m, cadre * m
    faces = boite(s0, s1, avant - facade, avant, z0, z1)
    faces += boite(s0, s0 + c, avant, avant + relief, z0, z1) + boite(s1 - c, s1, avant, avant + relief, z0, z1)
    traverses = [(z0, z0 + cadre), (z1 - cadre, z1)] + ([((z0 + z1 - cadre) / 2, (z0 + z1 + cadre) / 2)] if traverse_milieu else [])
    for a, b in traverses:
        faces += boite(s0 + c, s1 - c, avant, avant + relief, a, b)
    return faces


def dressing(e: dict, plan: Plan, plafond_m: float) -> list[Objet]:
    """Les objets d'un equipement de forme "dressing" (polygone rectangle, en px), a l'etat ferme et a l'etat ouvert (les deux sont dans le fichier, le script Blender cache l'un ou l'autre) :
    le meuble (objet `<id>`, materiau bibliotheque), les tringles (`<id>_tringles`, inox), les facades et les poignees fermees (`<id>_facades_fermees`, bibliotheque ; `<id>_poignees_fermees`, laiton),
    les memes ouvertes (`<id>_facades_ouvertes`, `<id>_poignees_ouvertes`) et les vetements (un objet `<id>_vetements_<couleur>` par materiau vetement_*, voir COULEURS_VETEMENTS).
    La face avant est le grand cote le plus loin d'un mur du plan. Le meuble est creux, en planches de PLANCHE_M : un fond, deux cotes, un dessus sous la corniche, un plancher a SOCLE_M, une cloison entre
    deux paires voisines et une planche entre la partie haute et la partie basse (dont le dessus est a HAUT_BAS_M), plus un socle en retrait de RETRAIT_SOCLE_M et une corniche de CORNICHE_M
    (de `hauteur_m` - CORNICHE_M a `hauteur_m`) qui depasse de DEBORD_CORNICHE_M ; l'interieur va du fond a la face arriere des facades fermees. Les facades font FACADE_M, au ras de la face avant et
    espacees de JOINT_M. Il y a 2 * paires colonnes de portes de meme largeur (une paire pour LARGEUR_PORTE_M * 2 environ, au moins une), chacune une porte haute au-dessus de
    HAUT_BAS_M. En dessous, la premiere et la derniere paire ont deux portes basses, chaque autre paire une colonne de trois tiroirs de meme hauteur sur toute sa largeur.
    Chaque porte a un cadre en relief (style shaker, CADRE_FACADE_M, avec une traverse au milieu pour une porte haute), chaque tiroir un cadre de CADRE_TIROIR_M et une caisse
    (deux cotes, un fond, un arriere ; PROFONDEUR_TIROIR_M de profondeur) derriere sa facade. Les poignees sont des paves : une barre verticale par porte, pres du bord ou les deux portes de la paire
    se rejoignent, une poignee horizontale au centre d'un tiroir. Ouvertes, les portes tournent de OUVERTURE_PORTE_DEG vers la chambre autour de leur bord exterieur (a l'axe de la face avant),
    les tiroirs sont tires de TIRAGE_TIROIR_M, poignees avec eux. Dedans : la premiere et la derniere paire ont en haut une penderie (tablette dont le dessus est a TABLETTE_PENDERIE_M, tringle
    de section TRINGLE_M a HAUTEUR_TRINGLE_M, a mi-profondeur) ; les paires du milieu ont ETAGERES_MILIEU etageres reparties sur la partie haute ; en bas la premiere paire est vide
    et la derniere a une etagere a mi-hauteur. Les vetements (voir suspendre_habits et empiler_piles) sont tires avec l'id pour graine :
    les memes a chaque generation ; ils restent dans l'interieur du meuble."""
    pave, point, longueur, profondeur = repere_rectangle(e)
    m = plan.S
    murs = plan.murs_pleins()
    # le milieu de chaque grand cote : les bouts du cote avant touchent les murs de la chambre, comme ceux du cote du fond
    fond_en_t0 = Point(point(longueur / 2, 0.0)).distance(murs) <= Point(point(longueur / 2, profondeur)).distance(murs)

    def boite(s0: float, s1: float, d0: float, d1: float, z0: float, z1: float) -> list[Face]:
        """Le pave [s0, s1] x [d0, d1] x [z0, z1] ou d est la distance au fond (px) : le repere de repere_rectangle, retourne si le fond est du cote t = profondeur."""
        return pave(s0, s1, d0, d1, z0, z1) if fond_en_t0 else pave(s0, s1, profondeur - d1, profondeur - d0, z0, z1)

    base, haut = etage(e)
    avant = profondeur  # distance du plan des facades au fond
    facade, joint = FACADE_M * m, JOINT_M * m
    z_socle, z_bas, z_corniche = base + SOCLE_M, base + HAUT_BAS_M, haut - CORNICHE_M
    paires = max(1, round(longueur / m / (2 * LARGEUR_PORTE_M)))
    colonnes = 2 * paires
    largeur = longueur / colonnes

    p = PLANCHE_M * m
    fond = avant - facade  # face arriere des facades fermees : la limite avant de l'interieur
    d_milieu = (p + fond) / 2  # mi-profondeur de l'interieur
    z_haut_vide = z_corniche - PLANCHE_M  # dessous du dessus du meuble
    z_sol_bas, z_plafond_bas = z_socle + PLANCHE_M, z_bas - PLANCHE_M  # plancher et dessous de la planche du milieu, pour la partie basse

    def bornes(k: int) -> tuple[float, float]:
        """Les limites (px) de l'interieur de la paire k, de cote a cote ou de cloison a cloison."""
        return (p if k == 0 else 2 * k * largeur + p / 2), (longueur - p if k == paires - 1 else 2 * (k + 1) * largeur - p / 2)

    def metres(s: float, d: float) -> tuple[float, float]:
        """Le point (x, n) en metres de la position (s, d) en px."""
        return en_metres(*point(s, d if fond_en_t0 else profondeur - d))

    x0, n0 = metres(0.0, avant)
    x1, n1 = metres(0.0, avant + 1.0)
    avancee = math.hypot(x1 - x0, n1 - n0)
    normale = ((x1 - x0) / avancee, (n1 - n0) / avancee)  # vers la chambre

    # le meuble : fond, cotes, dessus, plancher, socle et corniche, puis cloisons, planche du milieu, tablettes et etageres
    meuble = boite(0.0, longueur, 0.0, p, z_socle, z_corniche)
    meuble += boite(0.0, p, 0.0, fond, z_socle, z_corniche) + boite(longueur - p, longueur, 0.0, fond, z_socle, z_corniche)
    meuble += boite(0.0, longueur, 0.0, fond, z_haut_vide, z_corniche) + boite(0.0, longueur, 0.0, fond, z_socle, z_sol_bas)
    meuble += boite(0.0, longueur, 0.0, avant - RETRAIT_SOCLE_M * m, base, z_socle)
    meuble += boite(0.0, longueur, 0.0, avant + DEBORD_CORNICHE_M * m, z_corniche, haut)
    meuble += boite(0.0, longueur, 0.0, fond, z_plafond_bas, z_bas)
    for k in range(1, paires):
        meuble += boite(2 * k * largeur - p / 2, 2 * k * largeur + p / 2, 0.0, fond, z_sol_bas, z_haut_vide)
    tringles: list[Face] = []
    habits: dict[str, list[Face]] = {nom: [] for nom in VETEMENTS}
    tirage = Random(e["id"] + "_vetements")
    for k in range(paires):
        sa, sb = bornes(k)
        if k in (0, paires - 1):  # penderie : une tablette, la tringle dessous, des vetements suspendus et du linge plie sur la tablette
            z_tablette, z_tringle = base + TABLETTE_PENDERIE_M, base + HAUTEUR_TRINGLE_M
            meuble += boite(sa, sb, 0.0, fond, z_tablette - PLANCHE_M, z_tablette)
            tringles += boite(sa, sb, d_milieu - TRINGLE_M * m / 2, d_milieu + TRINGLE_M * m / 2, z_tringle - TRINGLE_M / 2, z_tringle + TRINGLE_M / 2)
            suspendre_habits(boite, tirage, habits, m, sa, sb, d_milieu, z_tringle, z_bas)
            empiler_piles(boite, tirage, habits, m, sa, sb, d_milieu, z_tablette, z_haut_vide)
        else:  # paire du milieu : des etageres regulieres sur toute la partie haute
            dessus = [z_bas + (z_haut_vide - z_bas) * j / (ETAGERES_MILIEU + 1) for j in range(1, ETAGERES_MILIEU + 1)]
            for z in dessus:
                meuble += boite(sa, sb, 0.0, fond, z - PLANCHE_M, z)
            for z_sol, z_plafond in zip([z_bas] + dessus, [z - PLANCHE_M for z in dessus] + [z_haut_vide], strict=True):
                empiler_piles(boite, tirage, habits, m, sa, sb, d_milieu, z_sol, z_plafond)
        if k > 0 and k == paires - 1:  # en bas : vide pour la premiere paire, une etagere a mi-hauteur pour la derniere
            z_milieu = (z_sol_bas + z_plafond_bas) / 2
            meuble += boite(sa, sb, 0.0, fond, z_milieu - PLANCHE_M, z_milieu)
            empiler_piles(boite, tirage, habits, m, sa, sb, d_milieu, z_sol_bas, z_milieu - PLANCHE_M)
            empiler_piles(boite, tirage, habits, m, sa, sb, d_milieu, z_milieu, z_plafond_bas)
    fermees: list[Face] = []
    ouvertes: list[Face] = []
    poignees_fermees: list[Face] = []
    poignees_ouvertes: list[Face] = []

    def barre(centre: float, z0: float, z1: float) -> list[Face]:
        return boite(centre - POIGNEE_M * m / 2, centre + POIGNEE_M * m / 2, avant, avant + SAILLIE_POIGNEE_M * m, z0, z1)

    def ajouter_porte(i: int, s0: float, s1: float, facade_faces: list[Face], poignee: list[Face]) -> None:
        """Ajoute la porte de la colonne i (de s0 a s1) fermee, puis ouverte : tournee de OUVERTURE_PORTE_DEG autour de son bord exterieur (le gauche pour la colonne de gauche d'une paire,
        le droit pour l'autre), du sens qui met la porte du cote de la chambre."""
        pivot = metres(s0 if i % 2 == 0 else s1, avant)
        centre = metres((s0 + s1) / 2, avant)
        vx, vn = centre[0] - pivot[0], centre[1] - pivot[1]
        sens = 1.0 if -vn * normale[0] + vx * normale[1] > 0 else -1.0  # (vx, vn) tourne de +90 degres donne (-vn, vx) : le sens qui va vers la chambre
        angle = sens * math.radians(OUVERTURE_PORTE_DEG)
        fermees.extend(facade_faces)
        poignees_fermees.extend(poignee)
        ouvertes.extend(tourner(facade_faces, pivot, angle))
        poignees_ouvertes.extend(tourner(poignee, pivot, angle))

    z0_haute, z1_haute = z_bas + JOINT_M / 2, z_corniche - JOINT_M  # les portes hautes
    z0_basse, z1_basse = z_socle + JOINT_M, z_bas - JOINT_M / 2  # les facades basses
    for i in range(colonnes):
        s0, s1 = i * largeur + joint / 2, (i + 1) * largeur - joint / 2
        # le bord ou les deux portes de la paire se rejoignent : le bord droit de la porte de gauche, le bord gauche de celle de droite
        jonction, sens = (s1, 1) if i % 2 == 0 else (s0, -1)
        centre = jonction - sens * RETRAIT_POIGNEE_M * m
        ajouter_porte(i, s0, s1, facade_avec_cadre(boite, avant, m, s0, s1, z0_haute, z1_haute, CADRE_FACADE_M, traverse_milieu=True),
                      barre(centre, base + CENTRE_POIGNEE_HAUTE_M - POIGNEE_HAUTE_M / 2, base + CENTRE_POIGNEE_HAUTE_M + POIGNEE_HAUTE_M / 2))
        if i // 2 in (0, paires - 1):  # premiere et derniere paire : deux portes basses
            haut_poignee = z1_basse - RETRAIT_POIGNEE_BASSE_M
            ajouter_porte(i, s0, s1, facade_avec_cadre(boite, avant, m, s0, s1, z0_basse, z1_basse, CADRE_FACADE_M), barre(centre, haut_poignee - POIGNEE_BASSE_M, haut_poignee))
        elif i % 2 == 0:  # une paire du milieu : une colonne de trois tiroirs sur la largeur des deux colonnes
            s_fin = (i + 2) * largeur - joint / 2
            d0 = fond - PROFONDEUR_TIROIR_M * m
            for z0, z1 in pile(z0_basse, z1_basse, 3):
                hauteur = z1 - z0
                milieu, z_milieu = (s0 + s_fin) / 2, z0 + hauteur / 2
                # la caisse : deux cotes, un fond et un arriere, derriere la facade
                b0, b1, zb0, zb1 = s0 + p, s_fin - p, z0 + RETRAIT_CAISSE_M, z0 + hauteur - RETRAIT_CAISSE_M
                tiroir = facade_avec_cadre(boite, avant, m, s0, s_fin, z0, z0 + hauteur, CADRE_TIROIR_M)
                tiroir += boite(b0, b1, d0, fond, zb0, zb0 + p) + boite(b0, b0 + p, d0, fond, zb0, zb1) + boite(b1 - p, b1, d0, fond, zb0, zb1) + boite(b0, b1, d0, d0 + p, zb0, zb1)
                poignee = boite(milieu - LARGEUR_POIGNEE_TIROIR_M * m / 2, milieu + LARGEUR_POIGNEE_TIROIR_M * m / 2, avant, avant + SAILLIE_POIGNEE_TIROIR_M * m,
                                z_milieu - HAUTEUR_POIGNEE_TIROIR_M / 2, z_milieu + HAUTEUR_POIGNEE_TIROIR_M / 2)
                fermees += tiroir
                poignees_fermees += poignee
                ouvertes += decaler(tiroir, TIRAGE_TIROIR_M * normale[0], TIRAGE_TIROIR_M * normale[1])
                poignees_ouvertes += decaler(poignee, TIRAGE_TIROIR_M * normale[0], TIRAGE_TIROIR_M * normale[1])
    nom = e["id"]
    return [Objet(nom, "bibliotheque", meuble), Objet(f"{nom}_tringles", "inox", tringles),
            Objet(f"{nom}_facades_fermees", "bibliotheque", fermees), Objet(f"{nom}_poignees_fermees", "laiton", poignees_fermees),
            Objet(f"{nom}_facades_ouvertes", "bibliotheque", ouvertes), Objet(f"{nom}_poignees_ouvertes", "laiton", poignees_ouvertes)] + \
        [Objet(f"{nom}_{materiau.replace('vetement_', 'vetements_')}", materiau, faces) for materiau, faces in habits.items() if faces]


def echelle(e: dict, plan: Plan, plafond_m: float) -> list[Objet]:
    """L'objet d'un equipement de forme "echelle" (polygone rectangle, en px), une echelle droite (objet `<id>`, materiau de l'equipement) : deux montants
    de MONTANT_M aux bouts du grand cote, du sol a `hauteur_m`, et entre eux un barreau tous les PAS_BARREAUX_M, au milieu de la profondeur."""
    pave, _, longueur, profondeur = repere_rectangle(e)
    m, b = MONTANT_M * plan.S, BARREAU_M * plan.S
    haut = e["hauteur_m"]
    faces = pave(0.0, m, 0.0, profondeur, 0.0, haut) + pave(longueur - m, longueur, 0.0, profondeur, 0.0, haut)
    for i in range(1, int((haut - BARREAU_M) / PAS_BARREAUX_M) + 1):  # le dessus du dernier barreau reste sous le haut des montants
        faces += pave(m, longueur - m, (profondeur - b) / 2, (profondeur + b) / 2, i * PAS_BARREAUX_M - BARREAU_M, i * PAS_BARREAUX_M)
    return [Objet(e["id"], e.get("materiau", "equipement"), faces)]


def cote_contre_mur(plan: Plan, e: dict, point: Callable[[float, float], tuple[float, float]], longueur: float, largeur: float) -> tuple[tuple[float, float], tuple[float, float], tuple[float, float]]:
    """Le cote d'un rectangle (repere de repere_rectangle) contre le mur `robinet` de l'equipement (un numero de mur) : son milieu (px), un vecteur
    unitaire le long du cote et un vecteur unitaire vers l'interieur du rectangle. Un numero absent du plan, ou un rectangle qui ne touche pas ce mur
    (milieu du cote le plus proche a plus d'une demi-epaisseur et 2 cm de son axe), arrete le programme."""
    murs = {m.numero: m for m in plan.murs_numerotes}
    numero = e.get("robinet")
    if numero not in murs:
        raise SystemExit(f"{e['forme']} {e['id']} : robinet doit nommer un mur du plan (lu : {numero})")
    mur = murs[numero]
    axe = mur.axe()
    coins = [point(0.0, 0.0), point(longueur, 0.0), point(longueur, largeur), point(0.0, largeur)]
    centre = (sum(x for x, _ in coins) / 4, sum(y for _, y in coins) / 4)
    milieux = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(coins, coins[1:] + coins[:1], strict=True)]
    milieu = min(milieux, key=lambda m: Point(m).distance(axe))
    if Point(milieu).distance(axe) > (mur.epaisseur or 0.0) / 2 + 0.02 * plan.S:
        raise SystemExit(f"{e['forme']} {e['id']} : aucun cote contre le mur {numero}")
    d = math.dist(milieu, centre)
    n = ((centre[0] - milieu[0]) / d, (centre[1] - milieu[1]) / d)
    return milieu, (-n[1], n[0]), n


def boite_murale(plan: Plan, cote: tuple, large: float, d0: float, d1: float, z0: float, z1: float) -> list[Face]:
    """Les faces d'une boite centree sur le milieu du cote `cote` (voir cote_contre_mur), de largeur `large` le long du mur, de d0 a d1 depuis le mur
    vers l'interieur, de z0 a z1 (m)."""
    (mx, my), (ux, uy), (nx, ny) = cote
    coins = [(a, d) for a, d in ((-large / 2, d0), (large / 2, d0), (large / 2, d1), (-large / 2, d1))]  # (le long du mur, depuis le mur), en m
    return extruder(Polygon([(mx + (a * ux + d * nx) * plan.S, my + (a * uy + d * ny) * plan.S) for a, d in coins]), z0, z1)


def cuve_creusee(e: dict, plan: Plan, point: Callable[[float, float], tuple[float, float]], longueur: float, largeur: float, dimensions: tuple[float, float, float]) -> list[Face]:
    """Les faces d'un bloc de l'emprise rectangle de `base_m` a `base_m + hauteur_m`, creuse d'une cuve aux coins arrondis ; `dimensions` : largeur du
    bord autour de la cuve, rayon des coins de la cuve vue de dessus, profondeur de la cuve (m). Un bloc moins haut que sa cuve arrete le programme."""
    rebord, rayon, profondeur = dimensions
    base, haut = etage(e)
    if e["hauteur_m"] <= profondeur:
        raise SystemExit(f"{e['forme']} {e['id']} : hauteur_m doit depasser la profondeur de la cuve ({profondeur} m)")
    emprise = Polygon([point(s, t) for s, t in ((0.0, 0.0), (longueur, 0.0), (longueur, largeur), (0.0, largeur))])
    cuve = cuve_arrondie(emprise, rebord, rayon, plan)
    return extruder(emprise.difference(cuve), base, haut) + extruder(cuve, base, haut - profondeur)


def cuve_arrondie(emprise: Polygon, rebord: float, rayon: float, plan: Plan) -> Polygon:
    """La cuve d'une emprise rectangle (px) : le rectangle retreci du bord et du rayon, a angles vifs, puis regonfle du rayon : des coins arrondis de `rayon` (m) a `rebord` (m) des bords."""
    return emprise.buffer(-(rebord + rayon) * plan.S, join_style="mitre").buffer(rayon * plan.S)


def robinet(plan: Plan, cote: tuple, z: float) -> list[Face]:
    """Les faces d'un robinet mural au milieu du cote `cote` (voir cote_contre_mur) : un corps de CORPS_ROBINET_M centre a la hauteur z et, sous lui, un
    bec de BEC_M au-dessus de la cuve."""
    saillie, large, epais = CORPS_ROBINET_M
    return (boite_murale(plan, cote, large, 0.0, saillie, z - epais / 2, z + epais / 2)
            + boite_murale(plan, cote, BEC_M[1], saillie, BEC_M[0], z - epais / 2, z - epais / 2 + BEC_M[2]))


def baignoire(e: dict, plan: Plan, plafond_m: float) -> list[Objet]:
    """Les objets d'un equipement de forme "baignoire" (polygone rectangle, en px), une baignoire bain-douche : la baignoire (objet `<id>`, materiau
    sanitaire), un bloc creuse d'une cuve (CUVE_BAIGNOIRE_M, voir cuve_creusee), et sa robinetterie (objet `<id>_robinet`, materiau laiton) contre le mur
    `robinet` (voir cote_contre_mur) : le robinet, HAUTEUR_ROBINET_M au-dessus du bord, et une colonne de douche, un tube qui monte du robinet a
    COLONNE_HAUT_M, un bras horizontal et une pomme carree sous son bout."""
    _, point, longueur, largeur = repere_rectangle(e)
    cote = cote_contre_mur(plan, e, point, longueur, largeur)
    z = etage(e)[1] + HAUTEUR_ROBINET_M
    c = COLONNE_M
    colonne = (boite_murale(plan, cote, c, c, 2 * c, z + CORPS_ROBINET_M[2] / 2, COLONNE_HAUT_M - c)  # le tube, sur le corps du robinet
               + boite_murale(plan, cote, c, c, BRAS_M, COLONNE_HAUT_M - c, COLONNE_HAUT_M)  # le bras
               + boite_murale(plan, cote, POMME_M, BRAS_M - POMME_M, BRAS_M, COLONNE_HAUT_M - c - POMME_EPAISSEUR_M, COLONNE_HAUT_M - c))  # la pomme
    return [Objet(e["id"], "sanitaire", cuve_creusee(e, plan, point, longueur, largeur, CUVE_BAIGNOIRE_M)),
            Objet(f"{e['id']}_robinet", METAL_DORE, robinet(plan, cote, z) + colonne)]


def vasque(e: dict, plan: Plan, plafond_m: float) -> list[Objet]:
    """Les objets d'un equipement de forme "vasque" (polygone rectangle, en px), une vasque a poser : la vasque (objet `<id>`, materiau sanitaire), un bloc
    creuse d'une cuve (CUVE_VASQUE_M, voir cuve_creusee), et son robinet mural (objet `<id>_robinet`, materiau laiton) contre le mur `robinet` (voir
    cote_contre_mur), HAUTEUR_ROBINET_M au-dessus du bord."""
    _, point, longueur, largeur = repere_rectangle(e)
    cote = cote_contre_mur(plan, e, point, longueur, largeur)
    return [Objet(e["id"], "sanitaire", cuve_creusee(e, plan, point, longueur, largeur, CUVE_VASQUE_M)),
            Objet(f"{e['id']}_robinet", METAL_DORE, robinet(plan, cote, etage(e)[1] + HAUTEUR_ROBINET_M))]


def wc(e: dict, plan: Plan, plafond_m: float) -> list[Objet]:
    """L'objet d'un equipement de forme "wc" (polygone rectangle, en px), un WC a poser a reservoir attenant (objet `<id>`, materiau sanitaire) : le
    reservoir contre le mur du petit cote le plus proche d'un mur, de HAUTEUR_CUVETTE_M a `hauteur_m`, et une cuvette ovale jusqu'a l'autre bout, creusee
    de CUVETTE_M dans un bord de BORD_CUVETTE_M, sur un pied ovale plus petit."""
    _, point, longueur, largeur = repere_rectangle(e)
    bout, sens = (0.0, 1) if debut_contre_mur(plan, point, longueur, largeur) else (longueur, -1)

    def ovale(d0: float, d1: float, large: float) -> Polygon:
        """L'ovale de d0 a d1 (m) depuis le mur, centre sur la largeur, de largeur `large` (m), en px."""
        centre, a, b = (d0 + d1) / 2, (d1 - d0) / 2, large / 2
        angles = [2 * math.pi * i / 32 for i in range(32)]
        return Polygon([point(bout + sens * (centre + a * math.cos(u)) * plan.S, largeur / 2 + b * math.sin(u) * plan.S) for u in angles])

    def rectangle(d0: float, d1: float, large: float) -> Polygon:
        """Le rectangle de d0 a d1 (m) depuis le mur, centre sur la largeur, de largeur `large` (m), en px."""
        t0, t1 = (largeur - large * plan.S) / 2, (largeur + large * plan.S) / 2
        return Polygon([point(bout + sens * d * plan.S, t) for d, t in ((d0, t0), (d1, t0), (d1, t1), (d0, t1))])

    profondeur = longueur / plan.S
    large = largeur / plan.S - 0.02  # la cuvette a 1 cm du bord de l'emprise
    cuvette = ovale(RECUL_CUVETTE_M, profondeur, large)
    cuve = ovale(RECUL_CUVETTE_M + BORD_CUVETTE_M, profondeur - BORD_CUVETTE_M, large - 2 * BORD_CUVETTE_M)
    fond = HAUTEUR_CUVETTE_M - CUVETTE_M
    faces = (extruder(ovale(*PIED_M), 0.0, fond - 0.02) + extruder(cuvette, fond - 0.02, fond)  # pied, puis le fond de la cuvette (2 cm)
             + extruder(cuvette.difference(cuve), fond, HAUTEUR_CUVETTE_M)  # le bord, autour de la cuve
             + extruder(rectangle(0.0, RESERVOIR_M, LARGEUR_RESERVOIR_M), HAUTEUR_CUVETTE_M, e["hauteur_m"]))
    return [Objet(e["id"], "sanitaire", faces)]


def repere_dos(e: dict) -> tuple[Callable[..., list[Face]], Callable[[float, float], tuple[float, float]], float, float]:
    """Le repere de repere_rectangle depuis le cote numero `dos` du polygone (du point `dos` au suivant), le cote du dos d'un siege : t va du dos vers
    l'avant. Un `dos` absent ou qui n'est pas un numero de cote (0 a 3) arrete le programme."""
    if e.get("dos") not in range(4):
        raise SystemExit(f"{e['forme']} {e['id']} : dos doit etre le numero (0 a 3) du cote du dos dans le polygone (lu : {e.get('dos')})")
    return repere_rectangle(e, e["dos"])


def pieds(dessus: Polygon, pied_m: float, z0: float, z1: float, plan: Plan) -> list[Face]:
    """Les faces d'un pied carre de `pied_m`, aligne sur les axes du plan, de z0 a z1, dans chaque coin du polygone convexe `dessus` (px), a
    RETRAIT_PIED_M de ses bords."""
    centres = dessus.buffer(-(RETRAIT_PIED_M + pied_m / 2) * plan.S, join_style="mitre").exterior.coords[:-1]
    demi = pied_m / 2 * plan.S
    return [face for x, y in centres for face in extruder(box(x - demi, y - demi, x + demi, y + demi), z0, z1)]


def siege(e: dict, plan: Plan, plafond_m: float) -> list[Objet]:
    """L'objet d'un meuble de forme "canape" ou "fauteuil" (polygone rectangle, en px ; objet `<id>`, materiau de son champ `materiau`, meuble sans lui) :
    un dossier de DOSSIER_M sur tout le cote du dos (voir repere_dos), du sol a `hauteur_m`, un accoudoir de LARGEUR_ACCOUDOIR_M (selon la forme) et
    HAUTEUR_ACCOUDOIR_M a chaque bout, et entre eux une caisse jusqu'a CAISSE_M sous des coussins d'assise d'environ COUSSIN_M, jusqu'a ASSISE_M."""
    pave, _, longueur, profondeur = repere_dos(e)
    d, a = DOSSIER_M * plan.S, LARGEUR_ACCOUDOIR_M[e["forme"]] * plan.S
    faces = pave(0.0, longueur, 0.0, d, 0.0, e["hauteur_m"])
    faces += pave(0.0, a, d, profondeur, 0.0, HAUTEUR_ACCOUDOIR_M) + pave(longueur - a, longueur, d, profondeur, 0.0, HAUTEUR_ACCOUDOIR_M)
    faces += pave(a, longueur - a, d, profondeur, 0.0, CAISSE_M)
    n = max(1, round((longueur - 2 * a) / (COUSSIN_M * plan.S)))
    pas, joint = (longueur - 2 * a) / n, JOINT_COUSSINS_M * plan.S
    for i in range(n):  # un demi-joint de chaque cote d'un coussin : un joint entier entre deux coussins, un demi contre un accoudoir
        faces += pave(a + i * pas + joint / 2, a + (i + 1) * pas - joint / 2, d, profondeur, CAISSE_M, ASSISE_M)
    return [Objet(e["id"], e.get("materiau", "meuble"), faces)]


def table(e: dict, plan: Plan, plafond_m: float) -> list[Objet]:
    """L'objet d'un equipement ou d'un meuble de forme "table" (polygone convexe, pas forcement un rectangle, en px ; objet `<id>`, materiau de son champ
    `materiau`, meuble sans lui) : un plateau de la forme du polygone, de PLATEAU_M sous `hauteur_m`, sur un pied de PIED_TABLE_M dans chaque coin (voir
    pieds)."""
    base, haut = etage(e)
    dessus = Polygon(e["polygone"])
    faces = extruder(dessus, haut - PLATEAU_M, haut) + pieds(dessus, PIED_TABLE_M, base, haut - PLATEAU_M, plan)
    return [Objet(e["id"], e.get("materiau", "meuble"), faces)]


def chaise(e: dict, plan: Plan, plafond_m: float) -> list[Objet]:
    """L'objet d'un equipement ou d'un meuble de forme "chaise" (polygone rectangle, en px ; objet `<id>`, materiau de son champ `materiau`, meuble sans
    lui), une chaise haute : une assise de PLATEAU_M sous ASSISE_CHAISE_M sur un pied de PIED_CHAISE_M dans chaque coin (voir pieds), un repose-pieds, un
    cadre de barres de la meme section qui relie les pieds, dessus a REPOSE_PIEDS_M, et un dossier plein de DOSSIER_CHAISE_M d'epaisseur sur le cote du dos
    (voir repere_dos), de l'assise a `hauteur_m`."""
    pave, _, longueur, _ = repere_dos(e)
    if e["hauteur_m"] <= ASSISE_CHAISE_M:
        raise SystemExit(f"chaise {e['id']} : hauteur_m (haut du dossier) doit depasser l'assise ({ASSISE_CHAISE_M} m)")
    dessus = Polygon(e["polygone"])
    axes_pieds = dessus.buffer(-(RETRAIT_PIED_M + PIED_CHAISE_M / 2) * plan.S, join_style="mitre")  # le polygone qui passe par l'axe des pieds
    cadre = axes_pieds.exterior.buffer(PIED_CHAISE_M / 2 * plan.S, join_style="mitre")  # une barre de PIED_CHAISE_M de large sur ce polygone
    faces = extruder(dessus, ASSISE_CHAISE_M - PLATEAU_M, ASSISE_CHAISE_M) + pieds(dessus, PIED_CHAISE_M, 0.0, ASSISE_CHAISE_M - PLATEAU_M, plan)
    faces += extruder(cadre, REPOSE_PIEDS_M - PIED_CHAISE_M, REPOSE_PIEDS_M)
    faces += pave(0.0, longueur, 0.0, DOSSIER_CHAISE_M * plan.S, ASSISE_CHAISE_M, e["hauteur_m"])
    return [Objet(e["id"], e.get("materiau", "meuble"), faces)]


def piano(e: dict, plan: Plan, plafond_m: float) -> list[Objet]:
    """Les objets d'un meuble de forme "piano" (polygone rectangle, en px), un piano numerique console, le dos sur le cote `dos` (voir repere_dos) : le
    meuble (objet `<id>`, materiau de son champ `materiau`, meuble sans lui) : deux joues de JOUE_M du sol a `hauteur_m`, entre elles le corps au-dessus
    du clavier jusqu'a `hauteur_m`, la caisse du clavier (CLAVIER_M), un panneau arriere sous elle et un pedalier au sol, et les touches noires ; et les
    touches blanches (objet `<id>_touches`, materiau equipement), TOUCHES_BLANCHES sur la largeur entre les joues, sur PROFONDEUR_CLAVIER_M a l'avant."""
    pave, _, longueur, profondeur = repere_dos(e)
    S = plan.S
    j, avant, haut = JOUE_M * S, profondeur - PROFONDEUR_CLAVIER_M * S, e["hauteur_m"]
    dessous_caisse, dessus_caisse, dessus_touches = CLAVIER_M
    meuble = pave(0.0, j, 0.0, profondeur, 0.0, haut) + pave(longueur - j, longueur, 0.0, profondeur, 0.0, haut)
    meuble += pave(j, longueur - j, 0.0, avant, dessus_caisse, haut)  # le corps, derriere les touches
    meuble += pave(j, longueur - j, 0.0, profondeur, dessous_caisse, dessus_caisse)
    meuble += pave(j, longueur - j, 0.0, PANNEAU_ARRIERE_M[0] * S, PANNEAU_ARRIERE_M[1], dessous_caisse)
    large, fond, haut_pedalier = PEDALIER_M
    meuble += pave((longueur - large * S) / 2, (longueur + large * S) / 2, PANNEAU_ARRIERE_M[0] * S, fond * S, 0.0, haut_pedalier)
    pas, jeu = (longueur - 2 * j) / TOUCHES_BLANCHES, JEU_TOUCHES_M * S
    blanches = [face for i in range(TOUCHES_BLANCHES) for face in pave(j + i * pas + jeu / 2, j + (i + 1) * pas - jeu / 2, avant, profondeur, dessus_caisse, dessus_touches)]
    part, long_noire, haut_noire = NOIRE_M
    for i in range(TOUCHES_BLANCHES - 1):  # une touche noire a cheval sur la limite entre la blanche i et la suivante
        if i % 7 in NOIRES_APRES:
            limite = j + (i + 1) * pas
            meuble += pave(limite - part * pas / 2, limite + part * pas / 2, avant, profondeur - (PROFONDEUR_CLAVIER_M - long_noire) * S,
                           dessus_touches, dessus_touches + haut_noire)
    return [Objet(e["id"], e.get("materiau", "meuble"), meuble), Objet(f"{e['id']}_touches", "equipement", blanches)]


def chaussures(e: dict, plan: Plan, plafond_m: float) -> list[Objet]:
    """Les objets d'un meuble de forme "chaussures" (polygone rectangle, en px), un meuble a chaussures a abattants, le dos sur le cote `dos` (voir
    repere_dos) : le meuble (objet `<id>`, materiau de son champ `materiau`, meuble sans lui), un caisson ferme sur un socle de SOCLE_M en retrait de
    RETRAIT_SOCLE_M, un dessus de PLANCHE_M jusqu'a `hauteur_m` au ras des facades, et RANGEES_ABATTANTS rangees d'abattants fermes (facades de FACADE_M
    espacees de JOINT_M) en colonnes d'environ LARGEUR_ABATTANT_M ; et une poignee horizontale en haut de chaque abattant, ou on le tire pour le basculer
    (objet `<id>_poignees`, noir)."""
    pave, _, longueur, profondeur = repere_dos(e)
    S = plan.S
    haut = e["hauteur_m"]
    avant, joint = profondeur - FACADE_M * S, JOINT_M * S  # avant : face avant du caisson, derriere les facades
    z_dessus = haut - PLANCHE_M
    meuble = pave(0.0, longueur, 0.0, avant - RETRAIT_SOCLE_M * S, 0.0, SOCLE_M)
    meuble += pave(0.0, longueur, 0.0, avant, SOCLE_M, z_dessus) + pave(0.0, longueur, 0.0, profondeur, z_dessus, haut)
    colonnes = max(1, round(longueur / S / LARGEUR_ABATTANT_M))
    pas, hauteur = longueur / colonnes, (z_dessus - SOCLE_M) / RANGEES_ABATTANTS
    poignees: list[Face] = []
    for i in range(colonnes):
        milieu = (i + 0.5) * pas
        for k in range(RANGEES_ABATTANTS):
            z0, z1 = SOCLE_M + k * hauteur + JOINT_M / 2, SOCLE_M + (k + 1) * hauteur - JOINT_M / 2
            meuble += pave(i * pas + joint / 2, (i + 1) * pas - joint / 2, avant, profondeur, z0, z1)
            haut_poignee = z1 - RETRAIT_POIGNEE_BASSE_M
            poignees += pave(milieu - LARGEUR_POIGNEE_TIROIR_M * S / 2, milieu + LARGEUR_POIGNEE_TIROIR_M * S / 2, profondeur, profondeur + SAILLIE_POIGNEE_TIROIR_M * S,
                             haut_poignee - HAUTEUR_POIGNEE_TIROIR_M, haut_poignee)
    return [Objet(e["id"], e.get("materiau", "meuble"), meuble), Objet(f"{e['id']}_poignees", "noir", poignees)]


def banc(e: dict, plan: Plan, plafond_m: float) -> list[Objet]:
    """Les objets d'un meuble de forme "banc" (polygone rectangle, en px), un banc-coffre a chaussures, le dos sur le cote `dos` (voir repere_dos) : le coffre
    (objet `<id>`, materiau de son champ `materiau`, meuble sans lui), avec un socle, ABATTANTS_BANC abattants a cadre et un bandeau plein au-dessus ; une
    poignee coquille en inox au milieu du haut de chaque abattant (objet `<id>_poignees`) ; un coussin de COUSSIN_BANC_M dont le dessus est a `hauteur_m`
    (objet `<id>_coussin`, coussin_gris)."""
    pave, _, longueur, profondeur = repere_dos(e)
    m = plan.S
    assise, avant = e["hauteur_m"] - COUSSIN_BANC_M, profondeur - RELIEF_CADRE_M * m  # le cadre des abattants arrive au ras de l'emprise
    haut = assise - BANDEAU_BANC_M
    coffre = pave(0.0, longueur, 0.0, avant - FACADE_M * m, 0.0, assise)
    for z0, z1 in ((0.0, SOCLE_M), (haut, assise)):
        coffre += pave(0.0, longueur, avant - FACADE_M * m, profondeur, z0, z1)
    poignees: list[Face] = []
    pas, joint = longueur / ABATTANTS_BANC, JOINT_M * m / 2
    for k in range(ABATTANTS_BANC):
        coffre += facade_avec_cadre(pave, avant, m, k * pas + joint, (k + 1) * pas - joint, SOCLE_M + JOINT_M, haut - JOINT_M, CADRE_FACADE_M)
        poignees += coquille(pave, avant, m, (k + 0.5) * pas, haut - CADRE_FACADE_M - 2 * POIGNEE_COQUILLE_M[1])
    coussin = pave(0.0, longueur, 0.0, profondeur, assise, e["hauteur_m"])
    return [Objet(e["id"], e.get("materiau", "meuble"), coffre), Objet(f"{e['id']}_poignees", "inox", poignees), Objet(f"{e['id']}_coussin", "coussin_gris", coussin)]


def porte_manteau(e: dict, plan: Plan, plafond_m: float) -> list[Objet]:
    """Les objets d'un meuble de forme "porte_manteau" (polygone rectangle, en px), le dos au mur sur le cote `dos` (voir repere_dos) : une planche
    entre les hauteurs donnees par etage (objet `<id>`, materiau de son champ `materiau`, meuble sans lui), et des crochets espaces
    d'environ PAS_CROCHETS_M (objet `<id>_crochets`, noir). La profondeur du polygone compte les vetements pendus : la planche est moins profonde."""
    pave, _, longueur, _ = repere_dos(e)
    m = plan.S
    bas, haut = etage(e)
    nombre = max(1, round(longueur / m / PAS_CROCHETS_M))
    demi, milieu = CROCHET_M[0] * m / 2, (bas + haut) / 2
    crochets: list[Face] = []
    for k in range(nombre):
        s = (k + 0.5) * longueur / nombre
        crochets += pave(s - demi, s + demi, PLANCHE_M * m, (PLANCHE_M + CROCHET_M[1]) * m, milieu - CROCHET_M[0] / 2, milieu + CROCHET_M[0] / 2)
    return [Objet(e["id"], e.get("materiau", "meuble"), pave(0.0, longueur, 0.0, PLANCHE_M * m, bas, haut)), Objet(f"{e['id']}_crochets", "noir", crochets)]


def meuble_vasque(e: dict, plan: Plan, plafond_m: float) -> list[Objet]:
    """Les objets d'un meuble de forme "meuble_vasque" (polygone rectangle, en px), le meuble bas sous une vasque, le dos sur le cote `dos` (voir repere_dos), du sol a
    `hauteur_m`, dispose ainsi : le caisson plein sur quatre pieds de PIED_MEUBLE_VASQUE_M, ceux de l'avant montant jusqu'en haut (objet `<id>`) ;
    les facades a cadre (`<id>_facades`), deux grands tiroirs en bas, et au-dessus deux portes au milieu entre deux colonnes de deux tiroirs ; une poignee coquille par facade
    (`<id>_poignees`, laiton), centree sur un tiroir, en haut d'une porte pres de l'autre. Caisson et facades du materiau de son champ `materiau`, meuble sans lui."""
    pave, _, longueur, profondeur = repere_dos(e)
    m, haut = plan.S, e["hauteur_m"]
    pied, z_pieds = PIED_MEUBLE_VASQUE_M
    p, colonne_px, joint = pied * m, COLONNE_TIROIRS_M * m, JOINT_M * m / 2
    avant = profondeur - RELIEF_CADRE_M * m  # le cadre des facades arrive au ras de l'emprise
    fond = avant - FACADE_M * m  # face arriere des facades
    caisson = pave(0.0, longueur, 0.0, fond, z_pieds, haut)
    for s in (0.0, longueur - p):
        caisson += pave(s, s + p, 0.0, p, 0.0, z_pieds) + pave(s, s + p, profondeur - p, fond, 0.0, z_pieds) + pave(s, s + p, fond, profondeur, 0.0, haut)
    debut, fin, milieu, z_haut = p, longueur - p, longueur / 2, z_pieds + TIROIR_BAS_M
    tiroirs = [(debut, milieu, z_pieds, z_haut), (milieu, fin, z_pieds, z_haut)]
    z_mi = (z_haut + haut) / 2
    tiroirs += [(s, s + colonne_px, z0, z1) for s in (debut, fin - colonne_px) for z0, z1 in ((z_haut, z_mi), (z_mi, haut))]
    facades: list[Face] = []
    poignees: list[Face] = []
    for s0, s1, z0, z1 in tiroirs:
        facades += facade_avec_cadre(pave, avant, m, s0 + joint, s1 - joint, z0 + JOINT_M / 2, z1 - JOINT_M / 2, CADRE_TIROIR_M)
        poignees += coquille(pave, avant, m, (s0 + s1) / 2, (z0 + z1 - POIGNEE_COQUILLE_M[1]) / 2)
    for s0, s1, s_poignee in ((debut + colonne_px, milieu, milieu - RETRAIT_POIGNEE_M * m), (milieu, fin - colonne_px, milieu + RETRAIT_POIGNEE_M * m)):
        facades += facade_avec_cadre(pave, avant, m, s0 + joint, s1 - joint, z_haut + JOINT_M / 2, haut - JOINT_M / 2, CADRE_FACADE_M)
        poignees += coquille(pave, avant, m, s_poignee, haut - RETRAIT_POIGNEE_BASSE_M - POIGNEE_COQUILLE_M[1])
    materiau = e.get("materiau", "meuble")
    return [Objet(e["id"], materiau, caisson), Objet(f"{e['id']}_facades", materiau, facades), Objet(f"{e['id']}_poignees", METAL_DORE, poignees)]


def miroir(e: dict, plan: Plan, plafond_m: float) -> list[Objet]:
    """Les objets d'un meuble de forme "miroir" (polygone rectangle, en px), le dos au mur sur le cote `dos` (voir repere_dos), entre les hauteurs donnees par
    etage : la glace (objet `<id>`, miroir) et son cadre (objet `<id>_cadre`, materiau de son champ `materiau`, laiton sans lui). Avec le champ `arche` (vrai), le haut
    est un demi-cercle de la largeur du miroir ; un miroir plus large que deux fois sa hauteur arrete alors le programme."""
    pave, point, longueur, profondeur = repere_dos(e)
    base, haut = etage(e)
    if e.get("arche"):
        return miroir_en_arche(e, plan, point, longueur, profondeur)
    c, cadre_px = CADRE_MIROIR_M, CADRE_MIROIR_M * plan.S
    cadre = pave(0.0, longueur, 0.0, profondeur, base, base + c) + pave(0.0, longueur, 0.0, profondeur, haut - c, haut)
    cadre += pave(0.0, cadre_px, 0.0, profondeur, base + c, haut - c) + pave(longueur - cadre_px, longueur, 0.0, profondeur, base + c, haut - c)
    glace = pave(cadre_px, longueur - cadre_px, 0.0, profondeur - RETRAIT_MIROIR_M * plan.S, base + c, haut - c)
    return [Objet(e["id"], "miroir", glace), Objet(f"{e['id']}_cadre", e.get("materiau", "laiton"), cadre)]


def miroir_en_arche(e: dict, plan: Plan, point: Callable[[float, float], tuple[float, float]], longueur: float, profondeur: float) -> list[Objet]:
    """La glace et le cadre d'un miroir en arche (voir miroir) : deux contours concentriques, un bas droit et un demi-cercle, tires du mur vers l'avant."""
    base, haut = etage(e)
    rayon = longueur / plan.S / 2
    if haut - base <= rayon:
        raise SystemExit(f"miroir {e['id']} : une arche doit etre plus haute que la moitie de sa largeur ({rayon:.3f} m)")

    def contour(retrait: float, t: float) -> list[tuple[float, float, float]]:
        """Le contour a `retrait` (m) du bord exterieur, a la distance t (px) du mur : les deux coins du bas, puis l'arc, dans le sens anti-horaire vu de la face avant."""
        r = rayon - retrait
        arc = [(rayon + r * math.cos(math.pi * k / PAS_ARCHE), haut - rayon + r * math.sin(math.pi * k / PAS_ARCHE)) for k in range(PAS_ARCHE + 1)]
        return [(*en_metres(*point(longueur - s * plan.S, t)), z) for s, z in [(retrait, base + retrait), (2 * rayon - retrait, base + retrait), *arc]]

    def bande(a: list, b: list) -> list[Face]:
        """Les quads entre deux contours de meme nombre de points."""
        n = len(a)
        return [[a[k], a[(k + 1) % n], b[(k + 1) % n], b[k]] for k in range(n)]

    avant = profondeur - RETRAIT_MIROIR_M * plan.S  # la face de la glace, en retrait de l'avant du cadre
    dehors, dedans = [[contour(retrait, t) for t in (0.0, avant, profondeur)] for retrait in (0.0, CADRE_MIROIR_M)]
    cadre = bande(dehors[0], dehors[2]) + bande(dehors[2], dedans[2]) + bande(dedans[2], dedans[0]) + bande(dedans[0], dehors[0])

    def fond(bord: list) -> list[Face]:
        """Un contour rempli de triangles tires de son premier point."""
        return [[bord[0], bord[k], bord[k + 1]] for k in range(1, len(bord) - 1)]

    glace = bande(dedans[0], dedans[1]) + fond(dedans[1]) + fond(dedans[0][::-1])
    return [Objet(e["id"], "miroir", glace), Objet(f"{e['id']}_cadre", e.get("materiau", "laiton"), cadre)]


def coquille(boite: Callable[..., list[Face]], avant: float, m: float, centre: float, z0: float) -> list[Face]:
    """Une poignee coquille (POIGNEE_COQUILLE_M) centree sur `centre` (px, le long de la facade), de son bas z0 (m), en saillie devant `avant` (voir facade_avec_cadre) :
    TRANCHES_COQUILLE tranches horizontales dont la saillie suit un demi-cercle sur la hauteur (un profil bombe, pas un pave plat)."""
    large, haut, saillie = POIGNEE_COQUILLE_M
    faces = []
    for k in range(TRANCHES_COQUILLE):
        milieu = (k + 0.5) / TRANCHES_COQUILLE * 2 - 1  # position du milieu de la tranche sur la hauteur, de -1 (bas) a 1 (haut)
        z = z0 + k * haut / TRANCHES_COQUILLE
        faces += boite(centre - large * m / 2, centre + large * m / 2, avant, avant + saillie * m * math.sqrt(1 - milieu ** 2), z, z + haut / TRANCHES_COQUILLE)
    return faces


def emprises_equipements(plan: Plan, e: dict, champ: str, dessus: Polygon) -> list[Polygon]:
    """Les emprises (px) des equipements du plan que le champ `champ` de `e` nomme par leur id. Un id qui n'est pas un equipement du plan, ou une emprise qui ne
    touche pas `dessus` (le polygone de `e`), arrete le programme."""
    par_id = {q["id"]: Polygon(q["polygone"]) for q in plan.equipements}
    emprises = []
    for ident in e.get(champ, []):
        if ident not in par_id:
            raise SystemExit(f"{e['forme']} {e['id']} : {champ} : {ident} n'est pas un equipement du plan")
        if not par_id[ident].intersects(dessus):
            raise SystemExit(f"{e['forme']} {e['id']} : {champ} : {ident} ne touche pas le polygone")
        emprises.append(par_id[ident])
    return emprises


def repere_cote(e: dict, dessus: Polygon, i: int, profondeur: float) -> tuple[Callable[..., list[Face]], Callable[[float, float], tuple[float, float]], float]:
    """Le repere (voir repere_rectangle) du rectangle de `profondeur` (px) le long du cote i du polygone `dessus` (du point i au suivant), vers l'interieur du polygone :
    s le long du cote, t depuis lui. Rend (pave, point, longueur du cote). L'interieur est du cote de la normale dont le point a 1 px du milieu du cote est dans le polygone."""
    a, b = e["polygone"][i], e["polygone"][(i + 1) % len(e["polygone"])]
    longueur = math.dist(a, b)
    n = ((b[1] - a[1]) / longueur, (a[0] - b[0]) / longueur)
    if not dessus.contains(Point((a[0] + b[0]) / 2 + n[0], (a[1] + b[1]) / 2 + n[1])):
        n = (-n[0], -n[1])
    rectangle = [a, b, (b[0] + n[0] * profondeur, b[1] + n[1] * profondeur), (a[0] + n[0] * profondeur, a[1] + n[1] * profondeur)]
    pave, point, _, _ = repere_rectangle({"id": e["id"], "forme": e["forme"], "polygone": rectangle}, 0)
    return pave, point, longueur


def depuis_l_arriere(pave: Callable[..., list[Face]], profondeur: float) -> Callable[..., list[Face]]:
    """La fonction boite(s0, s1, d0, d1, z0, z1) de facade_avec_cadre pour un repere de pave(s0, s1, t0, t1, z0, z1) dont t part de l'avant : d est la distance a l'arriere,
    a `profondeur` (px) de l'avant."""
    return lambda s0, s1, d0, d1, z0, z1: pave(s0, s1, profondeur - d1, profondeur - d0, z0, z1)


def portes_du_caisson(s0: float, s1: float, m: float) -> list[tuple[float, float]]:
    """Les portes (s0, s1, px, sans les jeux) d'un caisson qui va de s0 a s1 : une seule jusqu'a UNE_PORTE_MAX_M de large (au mm pres), deux egales au-dela."""
    n = 1 if s1 - s0 <= (UNE_PORTE_MAX_M + 0.001) * m else 2
    return [(s0 + (s1 - s0) * k / n, s0 + (s1 - s0) * (k + 1) / n) for k in range(n)]


def pile(z0: float, z1: float, nombre: int) -> list[tuple[float, float]]:
    """Les (bas, haut) en m de `nombre` facades de meme hauteur empilees de z0 a z1, de bas en haut, separees par JOINT_M (une colonne de tiroirs)."""
    hauteur = (z1 - z0 - (nombre - 1) * JOINT_M) / nombre
    return [(z0 + k * (hauteur + JOINT_M), z0 + k * (hauteur + JOINT_M) + hauteur) for k in range(nombre)]


def elements_de_rangee(debut: float, fin: float, panneaux: list[tuple[float, float]], caissons: list[list[float | str]], m: float, nom: str,
                       tiroirs: bool = False) -> list[tuple[float, float, str]]:
    """Le decoupage de la rangee de facades de `debut` a `fin` (px, le long du cote) en (s0, s1, genre), sans les jeux : chaque intervalle de `panneaux` est un panneau.
    `caissons` donne une liste par intervalle libre (avant le premier panneau, entre deux panneaux, apres le dernier, dans l'ordre du cote, meme de longueur nulle) : les
    largeurs (m) de ses caissons dans l'ordre du cote, dont au plus une "reste", la longueur qui reste. Un caisson plus etroit que REMPLISSAGE_MAX_M est une fileuse, un autre a
    une ou deux portes (voir portes_du_caisson), ou, avec `tiroirs`, un seul element "tiroir" sur toute sa largeur (la colonne de tiroirs, voir cuisine) ; un caisson de JOINT_M ou moins n'est pas dessine. Un nombre de listes
    faux, plus d'un "reste" dans une liste, ou des largeurs qui ne remplissent pas leur intervalle au mm pres arretent le programme (`nom` commence le message)."""
    panneaux = sorted(panneaux)
    bornes = [debut, *[s for panneau in panneaux for s in panneau], fin]
    libres = list(zip(bornes[::2], bornes[1::2]))
    if len(caissons) != len(libres):
        raise SystemExit(f"{nom} : {len(libres)} listes de caissons attendues (une par intervalle entre les panneaux), {len(caissons)} lues")
    elements: list[tuple[float, float, str]] = []
    for k, ((a, b), largeurs) in enumerate(zip(libres, caissons)):
        reste = b - a - sum(w for w in largeurs if w != "reste") * m
        trop_de_restes = largeurs.count("reste") > 1
        trop_long = reste < -0.001 * m
        trop_court = "reste" not in largeurs and reste > 0.001 * m
        if trop_de_restes or trop_long or trop_court:
            raise SystemExit(f"{nom} : les caissons {largeurs} ne remplissent pas l'intervalle {k}, de {(b - a) / m:.3f} m (au plus un \"reste\")")
        s = a
        for w in largeurs:
            largeur = reste if w == "reste" else w * m
            if largeur > JOINT_M * m:
                if largeur < REMPLISSAGE_MAX_M * m:
                    elements.append((s, s + largeur, "fileuse"))
                elif tiroirs:
                    elements.append((s, s + largeur, "tiroir"))
                else:
                    elements.extend((s0, s1, "porte") for s0, s1 in portes_du_caisson(s, s + largeur, m))
            s += largeur
        if k < len(panneaux):
            elements.append((*panneaux[k], "panneau"))
    return elements


def cuisine(e: dict, plan: Plan, plafond_m: float) -> list[Objet]:
    """Les objets d'un plan de travail de forme "cuisine" (polygone quelconque, en px), des meubles bas a facades a cadre (style shaker) sous un plateau en bois :
    le plateau (objet `<id>`, materiau plan_de_travail), de `hauteur_m` - PLATEAU_M a `hauteur_m`, le caisson et le socle (`<id>_caisson`, facade_cuisine_bas), les facades
    (`<id>_facades`, facade_cuisine_bas) et leurs poignees coquille (`<id>_poignees`, laiton). Le champ `facades` donne les numeros des cotes (le cote i va du point i au suivant)
    qui portent des facades : une rangee de facades de FACADE_M, dont la face avant est a DEBORD_PLATEAU_M du bord du plateau, raccourcie de DEBORD_PLATEAU_M + FACADE_M a un
    bout partage avec un autre de ces cotes ; le caisson s'arrete derriere elles et le socle est en retrait de RETRAIT_SOCLE_M de plus. Le champ `panneaux` (facultatif) donne
    les id d'equipements dont la facade est un seul panneau (un lave-vaisselle integre) ; le champ `trous` (facultatif), les id d'equipements decoupes dans le plateau et
    le caisson (un evier). Le champ `caissons_m` donne, pour chaque cote de `facades` (cle : son numero en texte), les largeurs des caissons de la rangee entre les panneaux
    (voir elements_de_rangee) : fileuses et portes. Le champ `tiroirs` (facultatif) donne, pour des cotes de `facades` (cle : son numero en texte), le nombre de tiroirs de
    chaque caisson : une colonne de tiroirs de meme hauteur sur toute la hauteur des facades, a la place de ses portes. Panneaux, portes et tiroirs ont un cadre en relief (voir
    facade_avec_cadre ; CADRE_TIROIR_M pour un tiroir), une fileuse est plate ; la poignee est centree, son haut a RETRAIT_POIGNEE_BASSE_M sous le haut de la facade. Un champ `facades` absent, vide ou hors du polygone, un cote de `facades` absent de
    `caissons_m`, un cote de `tiroirs` hors de `facades`, un id inconnu ou qui ne touche pas le polygone arretent le programme."""
    points = e["polygone"]
    n = len(points)
    cotes = e.get("facades")
    if not cotes:
        raise SystemExit(f"cuisine {e['id']} : facades doit nommer au moins un cote du polygone")
    hors = [i for i in cotes if i not in range(n)]
    if hors:
        raise SystemExit(f"cuisine {e['id']} : facades hors du polygone (cotes 0 a {n - 1}) : {hors}")
    caissons = e.get("caissons_m", {})
    sans_caissons = [i for i in cotes if str(i) not in caissons]
    if sans_caissons:
        raise SystemExit(f"cuisine {e['id']} : caissons_m doit donner les caissons des cotes {sans_caissons}")
    tiroirs = e.get("tiroirs", {})
    hors_facades = [int(c) for c in tiroirs if int(c) not in cotes]
    if hors_facades:
        raise SystemExit(f"cuisine {e['id']} : tiroirs hors des cotes de facades : {hors_facades}")
    dessus = Polygon(points)
    panneaux = emprises_equipements(plan, e, "panneaux", dessus)
    trous = unary_union(emprises_equipements(plan, e, "trous", dessus))
    m, haut = plan.S, e["hauteur_m"]
    retrait = (DEBORD_PLATEAU_M + FACADE_M) * m  # du bord du plateau a l'arriere des facades
    lignes = [LineString([points[i], points[(i + 1) % n]]) for i in cotes]
    sous_plateau = dessus.difference(unary_union([ligne.buffer(retrait, cap_style="flat") for ligne in lignes])).difference(trous)
    socle = dessus.difference(unary_union([ligne.buffer(retrait + RETRAIT_SOCLE_M * m, cap_style="flat") for ligne in lignes]))
    z0, z1 = SOCLE_M + JOINT_M, haut - PLATEAU_M - JOINT_M  # les facades
    facades: list[Face] = []
    poignees: list[Face] = []
    for i, cote in zip(cotes, lignes, strict=True):
        pave, point, longueur = repere_cote(e, dessus, i, retrait)
        boite = depuis_l_arriere(pave, retrait)
        avant = FACADE_M * m  # distance de l'arriere des facades a leur face avant
        debut = retrait if (i - 1) % n in cotes else 0.0  # un bout partage avec un autre cote : l'angle
        fin = longueur - retrait if (i + 1) % n in cotes else longueur
        (x0, y0), (x1, y1) = point(0.0, 0.0), point(1.0, 0.0)
        intervalles = []
        for emprise in panneaux:  # un panneau du cote touche le cote (a l'epaisseur des facades pres) ; il est la ou sa projection sur le cote est dans la rangee
            if emprise.distance(cote) > retrait + 0.001 * m:  # un panneau d'un autre cote (un four sur le cote voisin)
                continue
            s = [(px - x0) * (x1 - x0) + (py - y0) * (y1 - y0) for px, py in emprise.exterior.coords]  # s de chaque sommet de l'emprise
            lo, hi = max(debut, min(s)), min(fin, max(s))
            if hi - lo > 0.001 * m:
                intervalles.append((lo, hi))
        for s0, s1, genre in elements_de_rangee(debut, fin, intervalles, caissons[str(i)], m, f"cuisine {e['id']} : caissons_m du cote {i}", tiroirs=str(i) in tiroirs):
            s0, s1 = s0 + JOINT_M * m / 2, s1 - JOINT_M * m / 2
            if genre == "fileuse":
                facades += boite(s0, s1, 0.0, avant, z0, z1)
                continue
            for b, h in pile(z0, z1, tiroirs[str(i)]) if genre == "tiroir" else [(z0, z1)]:
                facades += facade_avec_cadre(boite, avant, m, s0, s1, b, h, CADRE_TIROIR_M if genre == "tiroir" else CADRE_FACADE_M)
                poignees += coquille(boite, avant, m, (s0 + s1) / 2, h - RETRAIT_POIGNEE_BASSE_M - POIGNEE_COQUILLE_M[1])
    return [Objet(e["id"], "plan_de_travail", extruder(dessus.difference(trous), haut - PLATEAU_M, haut)),
            Objet(f"{e['id']}_caisson", "facade_cuisine_bas", extruder(sous_plateau, SOCLE_M, haut - PLATEAU_M) + extruder(socle, 0.0, SOCLE_M)),
            Objet(f"{e['id']}_facades", "facade_cuisine_bas", facades), Objet(f"{e['id']}_poignees", METAL_DORE, poignees)]


def evier(e: dict, plan: Plan, plafond_m: float) -> list[Objet]:
    """Les objets d'un equipement de forme "evier" (polygone rectangle, en px), un evier a un bac et un egouttoir, le dos contre le mur sur le cote `dos` (voir repere_dos) :
    l'evier (objet `<id>`, materiau de l'equipement, inox sinon), un bloc plein de `base_m` a `base_m` + `hauteur_m` creuse d'un bac (CUVE_EVIER_M, voir cuve_arrondie) a
    l'un des bouts du dos (champ `bac` : "debut" ou "fin"), de BAC_EVIER_M de long le long du dos, a PLAGE_ROBINET_M + le bord du mur ; le reste est l'egouttoir, plat ; et
    son mitigeur col de cygne (objet `<id>_robinet`, laiton) sur la plage a l'arriere du bac : un col vertical de MITIGEUR_M[0] de section et de MITIGEUR_M[1] de haut au-dessus
    de l'evier, un bec horizontal vers l'avant jusqu'a MITIGEUR_M[2] de l'axe du col, une descente de DESCENTE_BEC_M au bout du bec, et une manette sur le cote du col.
    Un champ `bac` invalide ou un bloc moins haut que sa cuve arretent le programme."""
    pave, point, longueur, largeur = repere_dos(e)
    if e.get("bac") not in ("debut", "fin"):
        raise SystemExit(f"evier {e['id']} : bac doit etre \"debut\" ou \"fin\" (lu : {e.get('bac')})")
    rebord, rayon, profondeur = CUVE_EVIER_M
    if e["hauteur_m"] <= profondeur:
        raise SystemExit(f"evier {e['id']} : hauteur_m doit depasser la profondeur de la cuve ({profondeur} m)")
    m = plan.S
    base, haut = etage(e)
    emprise = Polygon([point(s, t) for s, t in ((0.0, 0.0), (longueur, 0.0), (longueur, largeur), (0.0, largeur))])
    taille_bac = (BAC_EVIER_M + 2 * rebord) * m
    s_bac = (0.0, taille_bac) if e["bac"] == "debut" else (longueur - taille_bac, longueur)
    plage = PLAGE_ROBINET_M * m
    bac = Polygon([point(s, t) for s, t in ((s_bac[0], plage), (s_bac[1], plage), (s_bac[1], largeur), (s_bac[0], largeur))])
    cuve = cuve_arrondie(bac, rebord, rayon, plan)
    bloc = extruder(emprise.difference(cuve), base, haut) + extruder(cuve, base, haut - profondeur)
    section, hauteur_col, portee = MITIGEUR_M
    c, axe, t_axe = section * m, sum(s_bac) / 2, plage / 2
    z_bec = haut + hauteur_col  # dessus du bec
    longueur_manette, section_manette = MANETTE_M
    robinet = pave(axe - c / 2, axe + c / 2, t_axe - c / 2, t_axe + c / 2, haut, z_bec - section)  # le col
    robinet += pave(axe - c / 2, axe + c / 2, t_axe - c / 2, t_axe + portee * m, z_bec - section, z_bec)  # le bec
    robinet += pave(axe - c / 2, axe + c / 2, t_axe + portee * m - c, t_axe + portee * m, z_bec - section - DESCENTE_BEC_M, z_bec - section)  # la descente
    z_manette = haut + hauteur_col / 2
    robinet += pave(axe + c / 2, axe + c / 2 + longueur_manette * m, t_axe - section_manette * m / 2, t_axe + section_manette * m / 2,
                    z_manette - section_manette / 2, z_manette + section_manette / 2)  # la manette
    return [Objet(e["id"], e.get("materiau", "inox"), bloc), Objet(f"{e['id']}_robinet", METAL_DORE, robinet)]


def piles_de_vaisselle(point: Callable[[float, float], tuple[float, float]], m: float, s0: float, s1: float, t: float, z: float) -> list[Face]:
    """Une pile d'assiettes (ASSIETTES_M) et une pile de bols (BOLS_M) posees a la hauteur `z` (m), a la profondeur `t` (px), au premier et au deuxieme tiers de
    la largeur de `s0` a `s1` (px), ecartees d'au moins JEU_VAISSELLE_M si les tiers les feraient se toucher."""
    (rayon_a, haut_a), (rayon_b, haut_b) = ASSIETTES_M, BOLS_M
    milieu = (s0 + s1) / 2
    ecart = max((s1 - s0) / 3, (rayon_a + rayon_b + JEU_VAISSELLE_M) * m)
    return [face for s, rayon, hauteur in ((milieu - ecart / 2, rayon_a, haut_a), (milieu + ecart / 2, rayon_b, haut_b))
            for face in extruder(Point(point(s, t)).buffer(rayon * m), z, z + hauteur)]


def meuble_haut(e: dict, plan: Plan, plafond_m: float) -> list[Objet]:
    """Les objets d'un equipement de forme "meuble_haut" (polygone rectangle, en px), un meuble haut de cuisine, le dos contre le mur sur le cote `dos` (voir repere_dos), de
    `base_m` a `base_m` + `hauteur_m`, du materiau de son champ `materiau` (facade_cuisine_haut sans lui) : le caisson (objet `<id>`), en planches de PLANCHE_M (fond, deux cotes, dessus, dessous), avec une etagere au milieu de
    la hauteur des portes, et le bandeau (champ facultatif `bandeau_m` : hauteur d'un panneau plat de FACADE_M en bas de la face avant, sur toute la largeur, qui cache le
    moteur de la hotte ; un plancher interieur a son haut) ; les portes (`<id>_portes`) au-dessus du bandeau, une ou deux selon la largeur (voir
    portes_du_caisson). Le champ `portes` dit leur genre : "pleines", a cadre en relief (voir facade_avec_cadre) ; "vitrees", un cadre de CADRE_FACADE_M et des petits bois
    de PETIT_BOIS_M (un montant au milieu, deux traverses aux tiers de la hauteur vitree), avec leurs vitres (`<id>_vitres`, verre_interieur) de EPAISSEUR_VITRE_PORTE_M au
    milieu de l'epaisseur de la porte, et de la vaisselle (`<id>_vaisselle`, sanitaire) derriere chaque porte, sur le plancher et sur l'etagere, a
    mi-profondeur (voir piles_de_vaisselle). Une poignee coquille par porte (`<id>_poignees`, laiton), en bas de la porte : au milieu d'une porte seule, a RETRAIT_POIGNEE_M du bord ou les deux portes
    d'une paire se rejoignent. Un champ `portes` invalide, ou un `bandeau_m` qui ne laisse pas VITRINE_MIN_M de porte, arretent le programme."""
    pave, point, longueur, profondeur = repere_dos(e)
    base, haut = etage(e)
    genre = e.get("portes")
    if genre not in ("vitrees", "pleines"):
        raise SystemExit(f"meuble_haut {e['id']} : portes doit etre \"vitrees\" ou \"pleines\" (lu : {genre})")
    vitrees = genre == "vitrees"
    bandeau = e.get("bandeau_m", 0.0)
    if not 0.0 <= bandeau < e["hauteur_m"] - VITRINE_MIN_M:
        raise SystemExit(f"meuble_haut {e['id']} : bandeau_m doit etre entre 0 et {e['hauteur_m'] - VITRINE_MIN_M:.2f} m (lu : {bandeau})")
    m = plan.S
    p, facade, joint = PLANCHE_M * m, FACADE_M * m, JOINT_M * m
    fond = profondeur - facade  # face arriere des portes et du bandeau : la limite avant de l'interieur
    z_plancher = base + max(bandeau, PLANCHE_M)  # dessus du plancher interieur : le haut du bandeau, ou le dessous du caisson sans bandeau
    z_etagere = (z_plancher + haut - PLANCHE_M) / 2  # dessus de l'etagere, au milieu de la hauteur des portes
    caisson = pave(0.0, longueur, 0.0, p, base, haut) + pave(0.0, p, p, fond, base, haut) + pave(longueur - p, longueur, p, fond, base, haut)
    caisson += pave(p, longueur - p, p, fond, haut - PLANCHE_M, haut) + pave(p, longueur - p, p, fond, base, base + PLANCHE_M)
    caisson += [face for z in (z_plancher, z_etagere) if z > base + PLANCHE_M for face in pave(p, longueur - p, p, fond, z - PLANCHE_M, z)]
    if bandeau:
        caisson += pave(0.0, longueur, fond, profondeur, base, base + bandeau - JOINT_M / 2)  # le bandeau
    portes: list[Face] = []
    vitres: list[Face] = []
    poignees: list[Face] = []
    vaisselle: list[Face] = []
    cadre, bois, vitre = CADRE_FACADE_M * m, PETIT_BOIS_M * m, EPAISSEUR_VITRE_PORTE_M * m
    z0, z1 = base + bandeau + JOINT_M / 2, haut - JOINT_M / 2  # les portes
    z_a, z_b = z0 + CADRE_FACADE_M, z1 - CADRE_FACADE_M  # l'ouverture vitree d'une porte
    t_pile = (p + fond) / 2  # mi-profondeur de l'interieur
    vantaux = portes_du_caisson(0.0, longueur, m)
    for k, (s0, s1) in enumerate(vantaux):
        s0, s1 = s0 + joint / 2, s1 - joint / 2
        milieu = (s0 + s1) / 2
        if len(vantaux) == 1:
            s_poignee = milieu
        else:  # a RETRAIT_POIGNEE_M du bord ou les deux portes se rejoignent
            s_poignee = s1 - RETRAIT_POIGNEE_M * m if k == 0 else s0 + RETRAIT_POIGNEE_M * m
        poignees += coquille(pave, profondeur, m, s_poignee, z0 + RETRAIT_POIGNEE_BASSE_M)
        if not vitrees:
            portes += facade_avec_cadre(pave, profondeur, m, s0, s1, z0, z1, CADRE_FACADE_M)
            continue
        portes += pave(s0, s0 + cadre, fond, profondeur, z0, z1) + pave(s1 - cadre, s1, fond, profondeur, z0, z1)
        portes += pave(s0 + cadre, s1 - cadre, fond, profondeur, z0, z_a) + pave(s0 + cadre, s1 - cadre, fond, profondeur, z_b, z1)
        portes += pave(milieu - bois / 2, milieu + bois / 2, fond, profondeur, z_a, z_b)  # le montant du milieu
        for j in (1, 2):  # les traverses aux tiers, de part et d'autre du montant du milieu
            z = z_a + (z_b - z_a) * j / 3
            portes += pave(s0 + cadre, milieu - bois / 2, fond, profondeur, z - PETIT_BOIS_M / 2, z + PETIT_BOIS_M / 2)
            portes += pave(milieu + bois / 2, s1 - cadre, fond, profondeur, z - PETIT_BOIS_M / 2, z + PETIT_BOIS_M / 2)
        vitres += pave(s0 + cadre, s1 - cadre, fond + (facade - vitre) / 2, fond + (facade + vitre) / 2, z_a, z_b)
        for z in (z_plancher, z_etagere):
            vaisselle += piles_de_vaisselle(point, m, s0, s1, t_pile, z)
    materiau = e.get("materiau", "facade_cuisine_haut")
    if not vitrees:
        return [Objet(e["id"], materiau, caisson), Objet(f"{e['id']}_portes", materiau, portes), Objet(f"{e['id']}_poignees", METAL_DORE, poignees)]
    return [Objet(e["id"], materiau, caisson), Objet(f"{e['id']}_portes", materiau, portes), Objet(f"{e['id']}_vitres", "verre_interieur", vitres),
            Objet(f"{e['id']}_poignees", METAL_DORE, poignees), Objet(f"{e['id']}_vaisselle", "sanitaire", vaisselle)]


def colonne(e: dict, plan: Plan, plafond_m: float) -> list[Objet]:
    """Les objets d'un equipement de forme "colonne" (polygone rectangle, en px), le dos contre le mur sur le cote `dos` (voir repere_dos), de
    `base_m` (0 sans lui : au sol) a `base_m` + `hauteur_m` : le caisson plein (objet `<id>`, facade_cuisine_haut), en retrait de FACADE_M de la face avant, sur un socle de SOCLE_M en
    retrait de RETRAIT_SOCLE_M s'il est au sol, sans socle s'il est en l'air (un placard en hauteur) ; les portes (`<id>_portes`, facade_cuisine_haut), empilees, sur toute la
    largeur a JOINT_M pres, a cadre en relief (voir facade_avec_cadre) ; et une poignee coquille par porte (`<id>_poignees`, laiton), centree : en haut de la porte du bas d'une
    colonne au sol (comme un meuble bas, voir cuisine), en bas des autres, et de toutes celles d'une colonne en l'air (comme un meuble haut). Le champ `portes_m` (facultatif)
    donne les hauteurs, croissantes, entre le bas des portes (SOCLE_M au sol, `base_m` en l'air) et le haut de la colonne, des separations entre portes : il y a une porte de plus
    que de separations, donc une seule porte sans lui. Un champ `portes_m` non croissant ou hors de cet intervalle arrete le programme."""
    pave, _, longueur, profondeur = repere_dos(e)
    base, haut = etage(e)
    au_sol = base == 0.0
    bas_portes = SOCLE_M if au_sol else base
    separations = e.get("portes_m") or []
    if any(b <= a for a, b in pairwise(separations)) or (separations and (separations[0] <= bas_portes or separations[-1] >= haut)):
        raise SystemExit(f"colonne {e['id']} : portes_m doit etre croissant, entre {bas_portes} et {haut} m (lu : {separations})")
    m = plan.S
    facade, joint = FACADE_M * m, JOINT_M * m
    caisson = pave(0.0, longueur, 0.0, profondeur - RETRAIT_SOCLE_M * m, 0.0, SOCLE_M) if au_sol else []
    caisson += pave(0.0, longueur, 0.0, profondeur - facade, bas_portes, haut)
    portes: list[Face] = []
    poignees: list[Face] = []
    paliers = [bas_portes, *separations, haut]
    for k, (bas, dessus) in enumerate(pairwise(paliers)):
        z0 = bas + (JOINT_M if k == 0 else JOINT_M / 2)
        z1 = dessus - (JOINT_M if k == len(paliers) - 2 else JOINT_M / 2)
        portes += facade_avec_cadre(pave, profondeur, m, joint / 2, longueur - joint / 2, z0, z1, CADRE_FACADE_M)
        z_poignee = z1 - RETRAIT_POIGNEE_BASSE_M - POIGNEE_COQUILLE_M[1] if k == 0 and au_sol else z0 + RETRAIT_POIGNEE_BASSE_M
        poignees += coquille(pave, profondeur, m, longueur / 2, z_poignee)
    return [Objet(e["id"], "facade_cuisine_haut", caisson), Objet(f"{e['id']}_portes", "facade_cuisine_haut", portes), Objet(f"{e['id']}_poignees", METAL_DORE, poignees)]


def four(e: dict, plan: Plan, plafond_m: float) -> list[Objet]:
    """Les objets d'un equipement de forme "four" (polygone rectangle, en px), un four encastre dans une rangee de meubles de cuisine, le dos contre le mur sur le cote `dos` (voir
    repere_dos), de `base_m` a `base_m` + `hauteur_m` ; son cote avant (t = profondeur) est le bord avant du plateau du plan de travail, qui dessine deja un panneau a cadre
    devant lui (le champ `panneaux` de la forme cuisine nomme l'id du four) : la porte (objet `<id>`, materiau de son champ `materiau`, noir sans lui), une dalle sur toute la
    longueur a JOINT_M / 2 pres de chaque bout, dont la face avant est au ras du bord du plateau et la face arriere juste devant le relief du cadre du panneau ; et sa poignee
    (objet `<id>_poignee`, laiton) : une barre horizontale de section carree POIGNEE_FOUR_M[0], a POIGNEE_FOUR_M[1] devant la porte, qui s'arrete a MARGE_POIGNEE_FOUR_M de chaque bout de
    la longueur, centree a HAUT_POIGNEE_FOUR_M sous le haut de la porte, tenue par deux pattes de meme section a ses bouts."""
    pave, _, longueur, profondeur = repere_dos(e)
    m = plan.S
    base, haut = etage(e)
    joint = JOINT_M * m / 2
    arriere = profondeur - (DEBORD_PLATEAU_M - RELIEF_CADRE_M) * m + 0.001 * m  # devant le relief du cadre du panneau de la cuisine : pas de faces dans le meme plan
    section, saillie = POIGNEE_FOUR_M[0] * m, POIGNEE_FOUR_M[1] * m
    s0, s1 = MARGE_POIGNEE_FOUR_M * m, longueur - MARGE_POIGNEE_FOUR_M * m
    z = haut - HAUT_POIGNEE_FOUR_M
    z0, z1 = z - POIGNEE_FOUR_M[0] / 2, z + POIGNEE_FOUR_M[0] / 2
    poignee = pave(s0, s1, profondeur + saillie - section, profondeur + saillie, z0, z1)
    poignee += pave(s0, s0 + section, profondeur, profondeur + saillie - section, z0, z1) + pave(s1 - section, s1, profondeur, profondeur + saillie - section, z0, z1)
    return [Objet(e["id"], e.get("materiau", "noir"), pave(joint, longueur - joint, arriere, profondeur, base, haut)), Objet(f"{e['id']}_poignee", METAL_DORE, poignee)]


def seche_serviette(e: dict, plan: Plan, plafond_m: float) -> list[Objet]:
    """L'objet d'un equipement de forme "seche_serviette" (polygone rectangle, en px), un seche-serviette electrique en echelle, le dos contre le mur sur le
    cote `dos` (voir repere_dos), de `base_m` a `base_m` + `hauteur_m` (objet `<id>`, materiau de son champ `materiau`, noir sans lui) : deux montants ronds
    de TUBE_SECHE_M aux bouts du grand cote, d'axe a AXE_TUBES_M du mur, tenus chacun par deux pattes ; entre eux un barreau carre tous les PAS_SECHE_M, sauf
    dans un espace de ESPACE_SECHE_M au milieu de la hauteur ; et un boitier de commande devant les barreaux, contre le montant de la fin du cote, en haut.
    Un polygone moins profond que le seche-serviette arrete le programme."""
    pave, point, longueur, profondeur = repere_dos(e)
    m = plan.S
    base, haut = etage(e)
    r, axe, b = TUBE_SECHE_M / 2 * m, AXE_TUBES_M * m, BARREAU_SECHE_M * m
    large, haut_boitier, epais, haut_centre = BOITIER_SECHE_M
    profondeur_min_m = max(AXE_TUBES_M + TUBE_SECHE_M / 2, AXE_TUBES_M + BARREAU_SECHE_M / 2 + epais)  # devant des montants ou du boitier
    if profondeur_min_m * m > profondeur + 1e-6 * m:
        raise SystemExit(f"seche_serviette {e['id']} : le polygone doit avoir au moins {profondeur_min_m:.3f} m de profondeur")
    faces: list[Face] = []
    p = PATTE_SECHE_M * m
    for s in (r, longueur - r):
        faces += extruder(Point(point(s, axe)).buffer(r, quad_segs=4), base, haut)
        for z in (base + ECART_PATTE_M, haut - ECART_PATTE_M):
            faces += pave(s - p / 2, s + p / 2, 0.0, axe - r, z - PATTE_SECHE_M / 2, z + PATTE_SECHE_M / 2)
    milieu = (base + haut) / 2
    for k in range(1, round((haut - base) / PAS_SECHE_M)):  # le dernier barreau reste a un pas du haut des montants
        z = base + k * PAS_SECHE_M
        if abs(z - milieu) >= ESPACE_SECHE_M / 2:
            faces += pave(r, longueur - r, axe - b / 2, axe + b / 2, z - BARREAU_SECHE_M / 2, z + BARREAU_SECHE_M / 2)
    faces += pave(longueur - 2 * r - large * m, longueur - 2 * r, axe + b / 2, axe + b / 2 + epais * m, haut - haut_centre - haut_boitier / 2, haut - haut_centre + haut_boitier / 2)
    return [Objet(e["id"], e.get("materiau", "noir"), faces)]


FORMES = {"bibliotheque": bibliotheque, "lit": lit, "dressing": dressing, "echelle": echelle, "baignoire": baignoire, "vasque": vasque, "wc": wc, "canape": siege,
          "fauteuil": siege, "table": table, "chaise": chaise, "piano": piano, "chaussures": chaussures, "banc": banc, "porte_manteau": porte_manteau, "miroir": miroir, "meuble_vasque": meuble_vasque, "cuisine": cuisine, "evier": evier, "meuble_haut": meuble_haut,
          "colonne": colonne, "four": four, "seche_serviette": seche_serviette}  # champ `forme` d'un equipement ou d'un meuble -> fonction qui donne ses objets a la place d'une boite
