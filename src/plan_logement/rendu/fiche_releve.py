"""Genere la fiche de releve au metre laser du plan actuel (Markdown) : une ligne par mur du contour (E1, E2..., numerotes comme sur le plan futur) et par cloison numerotee,
avec la longueur de face a face dessinee, les cotes interieures affichees sur le plan, les menuiseries, le compteur et le passage de tuyau s'il y en a, chacun avec une colonne a remplir (mesure).
"""
from shapely.geometry import Point

from plan_logement.modele.plan import (
    Plan,
    Pt,
    cote_du_plan,
    cotes_interieures,
    longueurs_murs,
)
from plan_logement.rendu.svg import virgule
from plan_logement.rendu.tableaux import lignes_menuiseries, texte_de


def piece_de(plan: Plan, debut: Pt, fin: Pt) -> str:
    """Nom de la piece qui contient le milieu d'une cote interieure."""
    milieu = Point((debut[0] + fin[0]) / 2, (debut[1] + fin[1]) / 2)
    zones = plan.zones()
    return next((nom for cle, (nom, _) in plan.noms.items() if zones[cle].contains(milieu)), "")


def dimensions(zone: tuple[float, float, float, float], echelle: float) -> str:
    """Largeur x profondeur (m) d'un rectangle (x1, y1, x2, y2) en px."""
    return f"{virgule(abs(zone[2] - zone[0]) / echelle)} x {virgule(abs(zone[3] - zone[1]) / echelle)}"


def fiche_releve(plan: Plan, epaisseur_cloisons_m: float) -> str:
    """Le texte de la fiche. epaisseur_cloisons_m : la cle du meme nom du JSON du plan actuel."""
    reperes = (("Compteur et tuyaux", plan.compteur), ("Passage de tuyau", plan.tuyau))
    reperes_lignes = [f"| {nom} (emprise, largeur x profondeur) | {dimensions(zone, plan.S)} | |" for nom, zone in reperes if zone is not None]
    section_reperes = ["## Compteur et passage de tuyau", "", "| Élément | Dessiné (m) | Mesuré (m) |", "| ------- | ----------- | ---------- |", *reperes_lignes, ""] if reperes_lignes else []
    lignes = [
        "# Fiche de relevé au mètre laser : plan actuel",
        "",
        f"Généré par la commande `releve`. Mesurer chaque mur de face intérieure à face intérieure (la longueur que donne le laser dans la pièce), à hauteur de poitrine, et noter la valeur en mètres. Les numéros des murs du contour (E1 à E{len(plan.contour)}) et des cloisons (C) sont ceux affichés sur `plans/actuel.png`.",
        "",
        "## Murs du contour",
        "",
        "| N° | Côté du plan | Dessiné (m) | Mesuré (m) | Écart (m) |",
        "| -- | ------------ | ----------- | ---------- | --------- |",
    ]
    for i, (_, _, normale, longueur_m) in enumerate(plan.cotes(), start=1):
        lignes.append(f"| E{i} | {cote_du_plan(normale)} | {virgule(longueur_m)} | | |")
    lignes += [
        "",
        "## Cloisons (de face à face)",
        "",
        "| N° | Dessiné (m) | Mesuré (m) | Écart (m) |",
        "| -- | ----------- | ---------- | --------- |",
        *[f"| {m['numero']} | {virgule(m['interieur_m'])} | | |" for m in longueurs_murs(plan) if m["genre"] == "cloison"],
        "",
        "## Cotes affichées sur le plan",
        "",
        "Chaque cote va d'une face de mur à l'autre, dans la pièce citée.",
        "",
        "| Pièce | Sens sur le plan | Dessinée (m) | Mesurée (m) | Écart (m) |",
        "| ----- | ---------------- | ------------ | ----------- | --------- |",
        *[f"| {piece_de(plan, debut, fin)} | {sens} | {virgule(longueur_m)} | | |" for debut, fin, sens, longueur_m in cotes_interieures(plan)],
        "",
        "## Épaisseurs",
        "",
        "| Élément | Supposé (m) | Mesuré (m) |",
        "| ------- | ----------- | ---------- |",
        f"| Mur extérieur ou mur en {plan.matiere_murs} | {virgule(plan.epaisseur_murs_m)} | |",
        f"| Cloison | {virgule(epaisseur_cloisons_m)} | |",
        "",
        "## Fenêtres et portes",
        "",
        "Numéros F (fenêtre) et D (porte) affichés sur `plans/actuel.png`.",
        "",
        "| Désignation | Largeur dessinée (m) | Largeur mesurée (m) | Hauteur mesurée (m) | Ouverture dessinée | Ouverture relevée (charnière, vers où) |",
        "| ----------- | -------------------- | ------------------- | ------------------- | ------------------ | -------------------------------------- |",
        *[f"| {designation} | {texte_de(largeur)} | | | {ouverture} | |" for designation, largeur, _, ouverture in lignes_menuiseries(plan, {})],
        "",
        *section_reperes,
        "## Contrôle d'échelle",
        "",
        "Si les longueurs mesurées sont toutes plus petites, ou toutes plus grandes, que les longueurs dessinées et dans le même rapport, l'échelle du dessin est fausse : corriger les coordonnées du JSON dans ce rapport.",
        "",
    ]
    return "\n".join(lignes)
