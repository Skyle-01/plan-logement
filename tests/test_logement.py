"""Tests de ce qui est propre a un logement : le fichier donnees/logement.json et les cles de mise en page et de faits des JSON de plan.

Lancer : <python du venv> -m pytest
"""
import contextlib
import io
import json
import re
from pathlib import Path

import pytest
from PIL import Image

from depot import PROJET, copier_donnees, ecrire_json, remplacer_exports
from plan_logement import generation
from plan_logement.donnees.axes import px_x, px_y
from plan_logement.donnees.chargement import charger
from plan_logement.donnees.logement import Logement, lire_logement
from plan_logement.modele.controles import controles
from plan_logement.modele.plan import Plan, longueurs_murs
from plan_logement.rendu.fiche_releve import fiche_releve
from plan_logement.rendu.grille import grille_layer
from plan_logement.rendu.habillage import legende, legende_plomberie, legende_travaux
from plan_logement.rendu.plan_svg import calque_reference, ecrire_infos
from plan_logement.rendu.tableaux import contenu_tableaux

ACTUEL = charger(PROJET.actuel)
DOSSIER = {"avant": "avant.md", "images": ["plans/actuel.png"], "apres": "apres.md"}


def test_sans_logement_json_tout_est_absent(tmp_path: Path):
    assert lire_logement(tmp_path / "logement.json") == Logement(None, None, None)


@pytest.mark.parametrize("contenu, message", [
    ({"total": 60.0}, r"logement\.json : cle inconnue total"),
    ({"vue_pdf": {"plan": "futur", "vue": "architecte", "echelle": 50}}, r"logement\.json : vue_pdf : cle inconnue echelle"),
    ({"vue_pdf": {"plan": "futur"}}, r"logement\.json : vue_pdf : cle absente vue"),
    ({"dossier": {**DOSSIER, "titre": "x"}}, r"logement\.json : dossier : cle inconnue titre"),
    ({"dossier": {"avant": "avant.md"}}, r"logement\.json : dossier : cle absente images, apres"),
])
def test_logement_json_mal_ecrit_arrete_le_programme(tmp_path: Path, contenu: dict, message: str):
    with pytest.raises(SystemExit, match=message):
        lire_logement(ecrire_json(tmp_path / "logement.json", contenu))


@pytest.mark.parametrize("image", ["sources/scan.png", "plans/../x.png", "x.png"])
def test_une_image_du_dossier_hors_de_plans_et_des_vues_3d_est_refusee(image: str):
    with pytest.raises(SystemExit, match=r"logement\.json : dossier\.images"):
        PROJET.image(image)


def test_sans_total_attendu_ni_controle_ni_attendu_affiche(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    copie = copier_donnees(tmp_path)
    (copie / "logement.json").unlink()
    generation.generer_plan(PROJET._replace(donnees=copie), copie / "actuel.json", tmp_path / "actuel.svg")
    sortie = capsys.readouterr().out
    assert "Total" in sortie and "(attendu" not in sortie


def test_la_commande_dossier_sans_cle_dossier_arrete_le_programme(tmp_path: Path):
    copie = copier_donnees(tmp_path)
    ecrire_json(copie / "logement.json", {"total_attendu_m2": 73.87})
    with pytest.raises(SystemExit, match=r"logement\.json : cle dossier absente"):
        generation.generer_dossier(PROJET._replace(donnees=copie), tmp_path / "dossier.pdf")


def test_tout_sans_vue_pdf_ni_dossier_n_ecrit_pas_de_pdf(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    copie = copier_donnees(tmp_path)
    ecrire_json(copie / "logement.json", {"total_attendu_m2": 73.87})
    exports = remplacer_exports(monkeypatch, tmp_path / "travail")
    with contextlib.redirect_stdout(io.StringIO()) as sortie:
        generation.generer_tout(PROJET._replace(donnees=copie, plans=tmp_path / "plans"))
    assert "demolition-construction.png" in exports and not [nom for nom in exports if nom.endswith(".pdf")]
    assert "pas de dossier de devis" in sortie.getvalue()


@pytest.mark.parametrize("cle, valeur", [
    ("decalages_pastilles", {"C1": [1.0, 1.0]}),
    ("decalages_cotes", {"E99": 1.0}),
    ("cotes_cloisons_retournees", ["C99"]),
])
def test_un_numero_de_mur_inconnu_arrete_le_programme(cle: str, valeur: object):
    with pytest.raises(SystemExit, match=rf"{cle} : .*(C1|E99|C99)"):
        Plan({**ACTUEL, cle: valeur})


def test_la_grille_ne_nomme_que_les_axes_de_l_immeuble():
    sans = grille_layer(Plan(ACTUEL), ACTUEL["axes"])
    assert "<line" in sans and "<text" not in sans
    avec = grille_layer(Plan({**ACTUEL, "axes_immeuble": {"x": ["gauche"], "y": []}}), ACTUEL["axes"])
    assert ">gauche</text>" in avec
    with pytest.raises(SystemExit, match=r"axe de l'immeuble absent \(x absent\)"):
        grille_layer(Plan({**ACTUEL, "axes_immeuble": {"x": ["absent"], "y": []}}), ACTUEL["axes"])


def test_une_autre_epaisseur_des_murs_change_les_surfaces_et_le_fichier_d_infos(tmp_path: Path):
    plan, epais = Plan(ACTUEL), Plan({**ACTUEL, "epaisseur_murs_m": 0.30})
    nets = epais.nets()
    assert epais.total(nets) < plan.total(plan.nets()) - 0.5
    ecrire_infos(tmp_path / "infos.json", epais, nets)
    assert json.loads((tmp_path / "infos.json").read_text(encoding="utf-8"))["epaisseur_murs_m"] == 0.30


def test_le_scan_est_embarque_dans_le_calque_reference_avec_son_nom(tmp_path: Path):
    Image.new("RGB", (40, 20), "white").save(tmp_path / "scan.png")
    scan = {"fichier": "scan.png", "echelle": 1.6, "origine": [4.0, 2.0]}
    calque = calque_reference(True, {**scan, "nom": "plan du notaire"}, tmp_path)
    assert 'inkscape:label="reference (plan du notaire)"' in calque and "base64," in calque
    assert 'inkscape:label="reference"' in calque_reference(True, scan, tmp_path)


def test_une_image_absente_arrete_le_dossier(tmp_path: Path):
    copie = copier_donnees(tmp_path)
    ecrire_json(copie / "logement.json", {"dossier": {**DOSSIER, "images": ["plans/absent.png"]}})
    with pytest.raises(SystemExit, match="PNG manquants"):
        generation.generer_dossier(PROJET._replace(donnees=copie, plans=tmp_path / "plans"), tmp_path / "dossier.pdf")


def test_le_materiau_des_murs_vient_de_la_cle(tmp_path: Path):
    copie = copier_donnees(tmp_path)
    actuel = json.loads((copie / "actuel.json").read_text(encoding="utf-8"))
    ecrire_json(copie / "actuel.json", {**actuel, "matiere_murs": "brique"})
    plan = Plan(charger(copie / "futur.json"))  # le plan futur l'herite de sa base
    for entrees in (legende(plan, avec_terrasse=False, calques=None), legende_plomberie(plan), legende_travaux(plan, plan, None)):
        assert dict(entrees)["beton"] == "Mur brique (fixe)"
    murs = contenu_tableaux(plan, plan.nets(), longueurs_murs(plan), None)[0]
    assert murs[2][0][1] == "Extérieur (brique)"
    fiche = fiche_releve(plan, 0.07)
    assert "| Mur extérieur ou mur en brique |" in fiche and "béton" not in fiche


def test_la_largeur_de_passage_vient_de_la_cle(tmp_path: Path):
    donnees = {"epaisseur_cloisons_m": 0.07, "contour": [[0, 3], [4, 3], [4, 0], [0, 0]], "cloisons": [[0.9, 0, 0.9, 3]], "pieces": {},
               "couloirs": [{"nom": "essai", "mesure": [-0.5, 1.5, 1.5, 1.5]}]}  # environ 0,77 m entre le mur et la cloison

    def ligne(**cles: object) -> str:
        plan = Plan(charger(ecrire_json(tmp_path / "actuel.json", {**donnees, **cles})))
        return next(l for l in controles(plan) if l.startswith("couloir essai"))

    assert "ATTENTION : moins de 0.86 m" in ligne()
    assert "ATTENTION" not in ligne(largeur_passage_m=0.70)
    assert "ATTENTION : moins de 0.8 m" in ligne(largeur_passage_m=0.80)


def test_la_fiche_dit_de_corriger_les_coordonnees_si_l_echelle_est_fausse():
    fiche = fiche_releve(Plan(ACTUEL), 0.07)
    assert "corriger les coordonnées du JSON dans ce rapport." in fiche and "ECHELLE_PX_PAR_M" not in fiche
    assert "| Cloison | 0,07 | |" in fiche


def test_la_grille_couvre_un_contour_loin_de_l_origine(tmp_path: Path):
    donnees = {"epaisseur_cloisons_m": 0.07, "contour": [[100, -10], [106, -10], [106, -14], [100, -14]], "cloisons": [], "pieces": {}}
    calque = grille_layer(Plan(charger(ecrire_json(tmp_path / "actuel.json", donnees))), {"x": {}, "y": {}})
    traits = [tuple(map(float, t)) for t in re.findall(r'<line x1="([\d.-]+)" y1="([\d.-]+)" x2="([\d.-]+)" y2="([\d.-]+)"', calque)]
    verticaux, horizontaux = [t for t in traits if t[0] == t[2]], [t for t in traits if t[1] == t[3]]
    assert len(verticaux) == 7 and len(horizontaux) == 5
    assert [t[0] for t in verticaux] == pytest.approx([px_x(m) for m in range(100, 107)], abs=0.01)
    assert [t[1] for t in horizontaux] == pytest.approx([px_y(m) for m in range(-14, -9)], abs=0.01)
