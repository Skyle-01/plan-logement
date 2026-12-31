"""Tests des commandes de generation.py : ordre des calques, controles qui arretent le programme, vues, hauteur des pages, sortie affichee.

Lancer : <python du venv> -m pytest
"""
import contextlib
import io
import json
import re
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from PIL import Image

from depot import (
    calque_dessine,
    copier_donnees,
    ecrire_json,
    piece_d_essai,
    remplacer_exports,
)
from plan_logement import generation
from plan_logement.donnees.chargement import charger
from plan_logement.export import taille_page
from plan_logement.modele.plan import Plan
from plan_logement.projet import Projet, projet_du_dossier

# des ajouts au plan futur de l'exemple : une terrasse de 4 x 4 m a l'ouest, un amenagement de 2 x 2 m et un box de 2 x 2 m sous le sejour
AJOUTS = {
    "terrasse": {"limites": [[0, 6], [-4, 6], [-4, 2], [0, 2]], "cotes": [[-4, 2, -4, 6, "Gauche", 4.0]]},
    "amenagements_terrasse": [{"nom": "Gravier", "limites": [[-4, 2], [-2, 2], [-2, 4], [-4, 4]]}],
    "garage": {"nom": "Box", "note": "sous le sejour", "limites": [[2, 1], [4, 1], [4, 3], [2, 3]]},
}
VUES = {"terrasse": ["murs", "terrasse", "cartouche"], "garage": ["murs", "garage", "cartouche"]}
SOUS_TITRE = "Plan futur : cloisons et cotes"  # celui de la vue architecte de l'exemple
# la page de l'exemple : murs de -39,1 a 183,2 px, cadre de 224 px arrondi vers l'exterieur, deux marges de 20, puis 76 px de tableaux et 54 px de legende
HAUTEUR_PAGE = 394.0
LARGEUR_PAGE = 430.0  # le cadre minimal de 390 px et ses deux marges
# cadre de -22,5 px (bord gauche), terrasse a x = 37 - 4 x 27,111 = -71,444 px
BANDE_TERRASSE = 48.944


def logement_complet(dossier: Path) -> Projet:
    """L'exemple copie dans `dossier`, avec AJOUTS et les vues VUES dans futur.json."""
    donnees = copier_donnees(dossier)
    futur = json.loads((donnees / "futur.json").read_text(encoding="utf-8"))
    ecrire_json(donnees / "futur.json", {**futur, **AJOUTS, "vues": {**futur["vues"], **VUES}})
    return projet_du_dossier(dossier)


def empiler(projet: Projet, vue: str | None, **cles: object) -> tuple[list[str], float, list[str] | None]:
    donnees = {**charger(projet.futur), **cles}
    plan = Plan(donnees)
    nets = plan.nets()
    return generation.empiler_calques(plan, donnees, nets, plan.total(nets), vue, None)


def ids_des_calques(calques: list[str]) -> list[str]:
    return [re.search(r'\bid="([^"]+)"', calque)[1] for calque in calques]


def test_le_svg_dessine_les_cloisons_puis_les_murs_puis_les_fenetres(tmp_path: Path):
    plan = piece_d_essai(tmp_path, cloisons=[[2.0, 0.0, 2.0, 3.0]], fenetres=[{"numero": "F1", "debut": [0.5, 3.0], "fin": [1.5, 3.0]}])
    calque_dessine(plan, tmp_path, "murs")
    ids = [e.get("id") for e in ET.parse(tmp_path / "essai.svg").getroot()]
    assert [i for i in ids if i in ("cloisons", "murs", "fenetres")] == ["cloisons", "murs", "fenetres"]


@pytest.mark.parametrize("total, attendu", [(50.004, 50.0), (49.996, 50.0), (12.0, None)])
def test_un_total_a_moins_de_5_milliemes_ou_sans_attendu_passe(total: float, attendu: float | None):
    generation.verifier_total(total, attendu)


@pytest.mark.parametrize("total, attendu, message", [
    (0.005, 0.0, r"s'ecarte de 0\.0 m2 : 0\.0050"),  # la limite, sur des nombres sans erreur d'arrondi
    (49.99, 50.0, r"s'ecarte de 50\.0 m2 : 49\.9900"),
])
def test_un_total_a_5_milliemes_ou_plus_arrete_le_programme(total: float, attendu: float, message: str):
    with pytest.raises(SystemExit, match=message):
        generation.verifier_total(total, attendu)


@pytest.mark.parametrize("nom", ["actuel", "futur"])
def test_le_total_du_plan_actuel_est_controle_pour_les_deux_plans(nom: str, tmp_path: Path):
    donnees = copier_donnees(tmp_path)
    ecrire_json(donnees / "logement.json", {"total_attendu_m2": 60.0})
    with pytest.raises(SystemExit, match=r"s'ecarte de 60\.0 m2 : 73\.87"):  # le total actuel, meme en generant le futur (74,31)
        generation.generer_plan(projet_du_dossier(tmp_path), donnees / f"{nom}.json", tmp_path / "essai.svg")


def test_le_releve_lu_est_celui_du_projet(tmp_path: Path):
    donnees = copier_donnees(tmp_path)
    visee = {"id": "mesure_de_la_copie", "nom": "essai", "point": ["axe_absent", 1.0], "sens": "horizontale", "mesure_m": 1.0}
    ecrire_json(donnees / "releve-actuel.json", {"mesures": [visee]})
    with pytest.raises(SystemExit, match="mesure_de_la_copie"):
        generation.generer_plan(projet_du_dossier(tmp_path), donnees / "actuel.json", tmp_path / "actuel.svg")


def test_le_plan_de_travaux_nomme_le_fichier_sans_cartouche(tmp_path: Path):
    donnees = copier_donnees(tmp_path)
    for nom in ("actuel.json", "futur.json"):
        brut = json.loads((donnees / nom).read_text(encoding="utf-8"))
        del brut["cartouche"]
        ecrire_json(donnees / nom, brut)
    with pytest.raises(SystemExit, match=r"futur\.json : cle cartouche absente"):
        generation.generer_travaux(projet_du_dossier(tmp_path), tmp_path / "travaux.svg")


def test_la_sur_dalle_couvre_sa_piece_et_donne_sa_surface_et_son_volume(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    donnees = copier_donnees(tmp_path)
    actuel = json.loads((donnees / "actuel.json").read_text(encoding="utf-8"))
    ecrire_json(donnees / "actuel.json", {**actuel, "sur_dalle": {"piece": "sdb", "epaisseur_m": 0.05}})
    generation.generer_travaux(projet_du_dossier(tmp_path), tmp_path / "travaux.svg")
    assert "sur-dalle a deposer : 7.07 m2 sur 5 cm, soit 0.35 m3" in capsys.readouterr().out  # 3,865 x 1,83 m
    svg = (tmp_path / "travaux.svg").read_text(encoding="utf-8")
    assert ">Sur-dalle à déposer (5 cm)<" in svg and ">7,07 m²<" in svg
    trace = re.search(r'id="sur-dalle-zone" d="([^"]+)"', svg)[1]
    xs, ys = zip(*(map(float, point.split(",")) for point in re.findall(r"[\d.]+,[\d.]+", trace)))
    # la salle de bain va de x = 6,035 a 9,9 et de y = 2,635 a 4,465 m
    assert (min(xs), max(xs), min(ys), max(ys)) == pytest.approx((200.615, 305.399, 59.449, 109.063), abs=0.01)


# la piece d'essai, faces exterieures comprises, va de 34,3 a 148,2 px en x et de 96,5 a 183,2 px en y ; la marge de la page est de 20 px
@pytest.mark.parametrize("cles", [{}, {"cadre_dessin": [50.0, 110.0, 80.0, 60.0]}], ids=["cadre des murs", "murs dans la marge"])
def test_un_plan_qui_tient_dans_la_page_passe(cles: dict, tmp_path: Path):
    generation.verifier_page(piece_d_essai(tmp_path, **cles))


@pytest.mark.parametrize("cadre, cote", [
    ([60.0, 0.0, 390.0, 200.0], "de gauche"),
    ([0.0, 120.0, 390.0, 200.0], "du haut"),
    ([0.0, 0.0, 120.0, 200.0], "de droite"),
    ([0.0, 0.0, 390.0, 140.0], "du bas"),
])
def test_un_mur_hors_de_la_page_arrete_le_programme(cadre: list, cote: str, tmp_path: Path):
    plan = piece_d_essai(tmp_path, cadre_dessin=cadre)
    with pytest.raises(SystemExit, match=f"^le mur {cote} sort de la page : .*cadre_dessin"):
        generation.verifier_page(plan)


def test_les_calques_d_un_plan_qui_a_tout_sans_vue(tmp_path: Path):
    calques, gauche, visibles = empiler(logement_complet(tmp_path), None)
    assert ids_des_calques(calques) == ["grille", "garage", "cotes-cloisons", "tableaux", "cartouche"]  # la terrasse n'est dessinee que par sa vue
    assert gauche == 0.0 and visibles is None


def test_une_vue_qui_liste_la_terrasse_la_dessine_avec_ses_cotes_et_elargit_la_page(tmp_path: Path):
    calques, gauche, visibles = empiler(logement_complet(tmp_path), "terrasse")
    assert ids_des_calques(calques) == ["grille", "terrasse", "garage", "cotes-cloisons", "tableaux", "cartouche"]
    assert gauche == pytest.approx(BANDE_TERRASSE, abs=1e-3)
    assert visibles == VUES["terrasse"]
    assert "Côtés de la terrasse" in calques[-1]  # les longueurs des cotes, dans la legende


def test_une_vue_sans_la_terrasse_ne_la_dessine_pas(tmp_path: Path):
    calques, gauche, visibles = empiler(logement_complet(tmp_path), "garage")
    assert ids_des_calques(calques) == ["grille", "garage", "cotes-cloisons", "tableaux", "cartouche"]
    assert gauche == 0.0
    assert visibles == VUES["garage"]
    assert "Côtés de la terrasse" not in calques[-1]


@pytest.mark.parametrize("vue, message", [
    ("nulle part", "vue inconnue : nulle part"),
    ("double", "la vue double liste la terrasse et les tableaux"),
])
def test_une_vue_impossible_arrete_le_programme(vue: str, message: str, tmp_path: Path):
    with pytest.raises(SystemExit, match=message):
        empiler(logement_complet(tmp_path), vue, vues={"double": ["murs", "terrasse", "tableaux"]})


@pytest.mark.parametrize("vue, sous_titre", [("architecte", SOUS_TITRE), ("garage", "Plan futur"), (None, "Plan futur")])
def test_le_cartouche_porte_le_sous_titre_de_sa_vue(vue: str | None, sous_titre: str, tmp_path: Path):
    cartouche = empiler(logement_complet(tmp_path), vue)[0][-1]
    assert f">{sous_titre}<" in cartouche


@pytest.mark.parametrize("vue, largeur", [
    (None, LARGEUR_PAGE), ("architecte", LARGEUR_PAGE), ("garage", LARGEUR_PAGE), ("terrasse", LARGEUR_PAGE + BANDE_TERRASSE),
])
def test_toutes_les_vues_ont_la_meme_hauteur_de_page(vue: str | None, largeur: float, tmp_path: Path):
    projet = logement_complet(tmp_path)
    generation.generer_plan(projet, projet.futur, tmp_path / "futur.svg", filigrane=False, vue=vue)
    assert taille_page(tmp_path / "futur.svg") == pytest.approx((largeur, HAUTEUR_PAGE), abs=1e-3)


def test_le_plan_de_demolition_n_a_pas_de_terrasse_et_a_la_hauteur_d_un_plan(tmp_path: Path):
    generation.generer_travaux(logement_complet(tmp_path), tmp_path / "travaux.svg")
    assert 'id="terrasse"' not in (tmp_path / "travaux.svg").read_text(encoding="utf-8")
    assert taille_page(tmp_path / "travaux.svg") == pytest.approx((LARGEUR_PAGE, HAUTEUR_PAGE))


@pytest.mark.parametrize("vue, masque", [(None, True), ("architecte", True), ("garage", False)])
def test_le_calque_du_garage_n_est_affiche_que_par_une_vue_qui_le_liste(vue: str | None, masque: bool, tmp_path: Path):
    projet = logement_complet(tmp_path)
    generation.generer_plan(projet, projet.futur, tmp_path / "futur.svg", filigrane=False, vue=vue)
    svg = (tmp_path / "futur.svg").read_text(encoding="utf-8")
    assert 'id="garage"' in svg
    assert ('id="garage" style="display:none"' in svg) is masque


def test_la_sortie_donne_la_terrasse_et_le_box_hors_du_total(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    projet = logement_complet(tmp_path)
    generation.generer_plan(projet, projet.futur, tmp_path / "futur.svg", filigrane=False, vue="terrasse")
    lignes = [" ".join(ligne.split()) for ligne in capsys.readouterr().out.splitlines()]
    assert "Terrasse 15.60 m2 (hors total)" in lignes  # 3,9 x 4 m : jusqu'a la face exterieure du mur de l'ouest
    assert "Gravier 4.00 m2 (hors total)" in lignes
    assert "box du garage sous : Séjour 4.00 m2" in lignes
    assert "Total 74.31 m2" in lignes  # celui de l'exemple sans ces ajouts


def test_tout_s_arrete_a_la_premiere_erreur(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    donnees = copier_donnees(tmp_path)
    futur = json.loads((donnees / "futur.json").read_text(encoding="utf-8"))
    ecrire_json(donnees / "futur.json", {**futur, "cle_de_trop": 1})
    ecrire_json(donnees / "logement.json", {})  # sans vue_pdf, qui ferait lire futur.json avant le premier export
    exports = remplacer_exports(monkeypatch, tmp_path / "travail")
    projet = projet_du_dossier(tmp_path)
    with pytest.raises(SystemExit, match="cle inconnue cle_de_trop"), contextlib.redirect_stdout(io.StringIO()):
        generation.generer_tout(projet)
    assert exports == ["actuel.png"]
    assert [p.name for p in projet.plans.glob("*.svg")] == ["actuel.svg"]


def test_tout_exporte_en_plus_un_png_de_chaque_plan_avec_le_scan(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    donnees = copier_donnees(tmp_path)
    (tmp_path / "sources").mkdir()
    Image.new("RGB", (40, 20), "white").save(tmp_path / "sources" / "scan.png")
    actuel = json.loads((donnees / "actuel.json").read_text(encoding="utf-8"))
    ecrire_json(donnees / "actuel.json", {**actuel, "scan": {"fichier": "scan.png", "echelle": 1.6, "origine": [4.0, 2.0]}})  # le futur en herite
    exports = remplacer_exports(monkeypatch, tmp_path / "travail")
    with contextlib.redirect_stdout(io.StringIO()):
        generation.generer_tout(projet_du_dossier(tmp_path))
    assert [nom for nom in exports if "filigrane" in nom] == ["actuel-filigrane.png", "futur-filigrane.png"]
