"""Le logement d'exemple : exemple/, un appartement fictif sans scan, sans releve laser, sans compteur ni bouches, et les absences que le generateur accepte.

Ses fichiers commites (exemple/plans/) sont regeneres et compares. Apres un changement voulu, les refaire depuis
exemple/ avec la commande tout, qui refait aussi les PNG commites, que ces tests ne comparent pas.

Lancer : <python du venv> -m pytest
"""
import contextlib
import io
import json
from pathlib import Path

import pytest

from depot import (
    EXEMPLE,
    copier_donnees,
    ecrire_json,
    generer,
    lire,
    premier_ecart,
    remplacer_exports,
)
from plan_logement import generation
from plan_logement.donnees.chargement import charger
from plan_logement.modele.plan import Plan, longueurs_murs
from plan_logement.projet import Projet, projet_du_dossier
from plan_logement.rendu.habillage import (
    legende,
    legende_plomberie,
    legende_travaux,
    note_numeros,
)
from plan_logement.rendu.maquette import (
    MATERIAUX,
    hauteurs_menuiseries,
    objets_maquette,
    palette,
    reglages_maquette,
)
from plan_logement.rendu.plan_svg import cotes_contour_els
from plan_logement.rendu.svg import NOIR, NON_RELEVE_COL
from plan_logement.rendu.tableaux import lignes_menuiseries, lignes_murs

# commande -> fichiers commites qu'elle ecrit dans plans/
COMMANDES = {
    ("plan", "donnees/actuel.json", "actuel.svg"): ("actuel.svg", "actuel-infos.json"),
    ("plan", "donnees/futur.json", "futur.svg"): ("futur.svg", "futur-infos.json"),
    ("travaux", "demolition-construction.svg"): ("demolition-construction.svg",),
    ("maquette", "futur.obj"): ("futur.obj", "futur.mtl"),
    ("releve", "actuel-releve.md"): ("actuel-releve.md",),
}


def plan_minimal() -> dict:
    """Les quatre cles obligatoires : une piece de 4 m x 3 m (axes des murs), sans rien d'autre."""
    return {"epaisseur_cloisons_m": 0.07, "contour": [[0, 3], [4, 3], [4, 0], [0, 0]], "cloisons": [],
            "pieces": {"piece": {"nom": "Pièce", "genre": "piece", "point": [2, 1.5]}}}


def ecrire_donnees(dossier: Path, **fichiers: dict) -> Projet:
    """Un logement dans `dossier`, avec un JSON de donnees/ par argument nomme."""
    (dossier / "donnees").mkdir()
    for nom, contenu in fichiers.items():
        ecrire_json(dossier / "donnees" / f"{nom}.json", contenu)
    (dossier / "plans").mkdir()
    return projet_du_dossier(dossier)


def copier_exemple(dossier: Path) -> Projet:
    copier_donnees(dossier)
    return projet_du_dossier(dossier)


def lancer_tout(projet: Projet, travail: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[list[str], str]:
    """La commande tout avec les exports par Edge remplaces : (noms des PNG et PDF demandes, sortie affichee)."""
    exports = remplacer_exports(monkeypatch, travail)
    with contextlib.redirect_stdout(io.StringIO()) as sortie:
        generation.generer_tout(projet)
    return exports, sortie.getvalue()


@pytest.mark.parametrize("commande", list(COMMANDES), ids=[" ".join(c[:-1]) for c in COMMANDES])
def test_fichiers_de_l_exemple_regeneres_identiques_aux_commites(commande: tuple[str, ...], tmp_path: Path):
    resultat = generer(*commande[:-1], str(tmp_path / commande[-1]))
    assert resultat.returncode == 0, f"{commande[0]} a echoue :\n{resultat.stdout}\n{resultat.stderr}"
    assert "ATTENTION" not in resultat.stdout, resultat.stdout
    for nom in COMMANDES[commande]:
        attendu, obtenu = lire(EXEMPLE / "plans" / nom), lire(tmp_path / nom)
        assert obtenu == attendu, f"exemple/plans/{nom} differe de la generation : {premier_ecart(attendu, obtenu)}"


def test_les_cotes_des_murs_verticaux_se_lisent_de_bas_en_haut():
    """Le mur de gauche et celui de droite de l'exemple sont verticaux : le texte de leur cote est tourne de -90 degres, jamais de 90 (a l'envers)."""
    plan = Plan(charger(EXEMPLE / "donnees" / "actuel.json"))
    cotes = cotes_contour_els(plan, NOIR)
    assert "rotate(-90)" in cotes[1] and "rotate(-90)" in cotes[4]


def test_sans_releve_l_allege_vient_de_hauteurs_menuiseries(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    """Le plan de travail (0,90 m) est sous l'allege de F1 (1,10 m) : pas de message ; sans la hauteur de F1, son vantail est signale."""
    projet = copier_exemple(tmp_path)
    generation.generer_plan(projet, projet.futur, tmp_path / "futur.svg")
    assert "ATTENTION" not in capsys.readouterr().out
    futur = json.loads(projet.futur.read_text(encoding="utf-8"))
    del futur["hauteurs_menuiseries"]["F1"]
    ecrire_json(projet.futur, futur)
    generation.generer_plan(projet, projet.futur, tmp_path / "futur.svg")
    assert "ATTENTION : le vantail de la fenetre F1" in capsys.readouterr().out


def test_un_plan_avec_les_seules_cles_obligatoires_se_genere(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    projet = ecrire_donnees(tmp_path, actuel=plan_minimal())
    generation.generer_plan(projet, projet.actuel, tmp_path / "actuel.svg")
    svg = (tmp_path / "actuel.svg").read_text(encoding="utf-8")
    assert 'id="reference"' not in svg and 'id="compteur"' not in svg and 'id="bouches"' not in svg
    assert "ATTENTION" not in capsys.readouterr().out
    plan = Plan(charger(projet.actuel))
    assert [genre for genre, _ in legende(plan, avec_terrasse=False, calques=None)] == ["beton"]
    assert note_numeros(plan) == "Numéros : E mur fixe"


def test_les_legendes_ne_listent_que_les_objets_du_plan(tmp_path: Path):
    projet = ecrire_donnees(tmp_path, actuel=plan_minimal())
    plan = Plan(charger(projet.actuel))
    assert [genre for genre, _ in legende_travaux(plan, plan, None)] == ["demolir", "creer", "cloison", "beton"]
    assert not {"porte", "repere"} & {genre for genre, _ in legende_plomberie(plan)}


def test_sans_releve_les_tableaux_sont_en_noir_et_sans_note():
    resultat = lire(EXEMPLE / "plans" / "actuel.svg")
    assert 'id="tableaux"' in resultat and "En rouge" not in resultat and "En gris" not in resultat


def test_sans_releve_les_longueurs_des_murs_ne_sont_ni_rouges_ni_grises():
    plan = Plan(charger(EXEMPLE / "donnees" / "actuel.json"))
    murs = longueurs_murs(plan)
    lignes = lignes_murs(murs, None, plan.matiere_murs) + lignes_menuiseries(plan, None)
    assert all(isinstance(cellule, str) for ligne in lignes for cellule in ligne)


def test_le_tableau_des_menuiseries_donne_les_hauteurs_connues():
    """Le plan futur donne ses hauteurs (hauteurs_menuiseries), le plan actuel non."""
    futur, actuel = ({ligne[0].split()[0]: ligne[2] for ligne in lignes_menuiseries(Plan(charger(EXEMPLE / "donnees" / f"{nom}.json")), None)} for nom in ("futur", "actuel"))
    assert futur["F1"] == "1,00" and futur["D1"] == "2,04"  # de 1,10 a 2,10 m ; du sol a 2,04 m
    assert set(actuel.values()) == {"inconnue"}


def test_avec_un_releve_une_hauteur_qu_il_ne_donne_pas_est_en_rouge():
    plan = Plan(charger(EXEMPLE / "donnees" / "futur.json"))
    plan.hauteurs_menuiseries = {"D1": {"linteau_m": 2.04}}
    releve = {"F1": {"id": "F1", "largeur_m": 1.2, "allege_m": 1.1, "linteau_m": 2.1}, "F2": {"id": "F2", "largeur_m": 1.2, "linteau_m": 2.1}}
    hauteurs = {ligne[0].split()[0]: ligne[2] for ligne in lignes_menuiseries(plan, releve)}
    assert hauteurs["F1"] == "1,00" and hauteurs["D1"] == ("2,04", NON_RELEVE_COL)
    assert hauteurs["F2"] == "inconnue"  # une fenetre sans allege


def test_les_reglages_du_logement_changent_la_maquette(tmp_path: Path):
    """Les cles couleurs, tableau_electrique, hauteur_radiateurs_m et diametre_bouches_m : des valeurs courantes sans elles, celles du JSON avec."""
    projet = copier_exemple(tmp_path)
    futur = json.loads(projet.futur.read_text(encoding="utf-8"))
    futur |= {
        "couleurs": {"meuble": "#ffffff", "mur_bleu": "#000080"}, "tableau_electrique": {"bas_m": 1.3}, "hauteur_radiateurs_m": 0.6, "diametre_bouches_m": 0.2,
        "radiateurs": [{"id": "radiateur", "etiquette": "", "dimensions": "", "polygone": [[0.1, 1.9], [0.2, 1.9], [0.2, 0.9], [0.1, 0.9]]}],
        "bouches": [["cuisine", 6.0, 7.0]], "bouches_sous_plafond_m": {"cuisine": 0.1},
        "revetements_muraux": [{"piece": "chambre", "mur": "C1", "materiau": "mur_bleu"}],
    }
    futur["electricite"].append(["tableau", "tableau", "C1-0.035", 1.2])
    ecrire_json(projet.futur, futur)
    donnees = charger(projet.futur)
    plan, reglages = Plan(donnees), reglages_maquette(donnees)
    objets = {o.nom: o for o in objets_maquette(plan, hauteurs_menuiseries(plan, [], donnees["hauteurs_menuiseries"]), reglages, projet.textures)}

    def hauteurs(nom: str) -> list[float]:
        z = [sommet[2] for face in objets[nom].faces for sommet in face]
        return [min(z), max(z)]

    assert hauteurs("radiateur") == pytest.approx([0.15, 0.6])
    assert hauteurs("elec_tableau") == pytest.approx([1.3, 1.9])  # 60 cm de haut : la valeur courante
    assert hauteurs("bouche_aeration_cuisine") == pytest.approx([2.2, 2.4], abs=5e-3)
    assert reglages.couleurs["meuble"] == (1.0, 1.0, 1.0) and objets["revetement_chambre_C1_mur_bleu"].materiau == "mur_bleu"
    assert reglages.couleurs["mur"] == MATERIAUX["mur"]


@pytest.mark.parametrize("couleur", ["bleu", "#12345", "123456"])
def test_une_couleur_mal_ecrite_arrete_le_programme(couleur: str):
    with pytest.raises(SystemExit, match="couleurs : .* de meuble n'est pas une couleur"):
        palette({"meuble": couleur})


def test_sans_sur_dalle_le_plan_de_travaux_n_en_dessine_pas(tmp_path: Path, capsys: pytest.CaptureFixture[str]):
    generation.generer_travaux(projet_du_dossier(EXEMPLE), tmp_path / "travaux.svg")
    assert 'id="sur-dalle"' not in (tmp_path / "travaux.svg").read_text(encoding="utf-8")
    assert "sur-dalle" not in capsys.readouterr().out


def test_tout_sur_l_exemple(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    projet = copier_exemple(tmp_path)
    exports, _ = lancer_tout(projet, tmp_path / "travail", monkeypatch)
    assert exports == ["actuel.png", "futur.png", "futur-architecte.png", "futur.pdf", "demolition-construction.png"]  # sans scan, pas de -filigrane.png
    assert (projet.plans / "futur.obj").is_file() and (projet.plans / "actuel-releve.md").is_file()


def test_tout_sans_plan_futur(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    projet = copier_exemple(tmp_path)
    projet.futur.unlink()
    exports, sortie = lancer_tout(projet, tmp_path / "travail", monkeypatch)
    assert exports == ["actuel.png"]
    assert sorted(p.name for p in projet.plans.iterdir()) == ["actuel-infos.json", "actuel-releve.md", "actuel.svg"]
    assert "pas de futur.json" in sortie


def test_tout_sans_hauteur_sous_plafond_saute_la_maquette(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    projet = copier_exemple(tmp_path)
    actuel = json.loads(projet.actuel.read_text(encoding="utf-8"))
    del actuel["hauteur_plafond_m"]
    ecrire_json(projet.actuel, actuel)
    _, sortie = lancer_tout(projet, tmp_path / "travail", monkeypatch)
    assert not (projet.plans / "futur.obj").exists() and (projet.plans / "actuel-releve.md").is_file()
    assert "pas de maquette 3D (cle hauteur_plafond_m absente)" in sortie
    with pytest.raises(SystemExit, match="cle hauteur_plafond_m absente"):
        generation.generer_maquette(projet, tmp_path / "essai.obj")


def test_tout_sans_cartouche_saute_le_plan_de_demolition(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    projet = copier_exemple(tmp_path)
    for fichier in (projet.actuel, projet.futur):
        donnees = json.loads(fichier.read_text(encoding="utf-8"))
        del donnees["cartouche"]
        for calques in donnees.get("vues", {}).values():  # une vue ne peut pas lister un calque absent
            calques.remove("cartouche")
        ecrire_json(fichier, donnees)
    exports, sortie = lancer_tout(projet, tmp_path / "travail", monkeypatch)
    assert "demolition-construction.png" not in exports and "pas de plan de demolition et de construction" in sortie
    assert (projet.plans / "futur.obj").is_file() and (projet.plans / "actuel-releve.md").is_file()


def test_une_poutre_sans_hauteur_sous_plafond_arrete_le_programme(tmp_path: Path):
    poutres = [{"debut": [0, 1], "fin": [4, 1], "retombee_m": 0.2}]
    projet = ecrire_donnees(tmp_path, actuel={**plan_minimal(), "poutres": poutres})
    with pytest.raises(SystemExit, match="poutres : cle hauteur_plafond_m absente"):
        generation.generer_plan(projet, projet.actuel, tmp_path / "actuel.svg")


def test_ecarts_sans_releve(tmp_path: Path):
    with pytest.raises(SystemExit, match=r"releve-actuel\.json absent"):
        generation.afficher_ecarts(copier_exemple(tmp_path))


def test_dossier_sans_cle_dossier(tmp_path: Path):
    with pytest.raises(SystemExit, match=r"logement\.json : cle dossier absente"):
        generation.generer_dossier(copier_exemple(tmp_path), tmp_path / "dossier.pdf")


@pytest.mark.parametrize(("commande", "fonction"), [("travaux", generation.generer_travaux), ("maquette", generation.generer_maquette)])
def test_une_commande_du_plan_futur_sans_futur_json(commande: str, fonction, tmp_path: Path):
    projet = copier_exemple(tmp_path)
    projet.futur.unlink()
    with pytest.raises(SystemExit, match=rf"futur\.json absent : la commande {commande}"):
        fonction(projet, tmp_path / "essai")


def test_la_maquette_accepte_un_releve_sans_menuiseries(tmp_path: Path):
    """La cle menuiseries du releve laser est facultative : les hauteurs viennent alors toutes de hauteurs_menuiseries."""
    projet = copier_exemple(tmp_path)
    ecrire_json(projet.releve, {"mesures": []})
    generation.generer_maquette(projet, tmp_path / "futur.obj")
    assert lire(tmp_path / "futur.obj") == lire(EXEMPLE / "plans" / "futur.obj")
