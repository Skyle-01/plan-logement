"""Tests de la validation des JSON de plan : cles inconnues et segments mal formes.

Lancer : <python du venv> -m pytest
"""
import json
from pathlib import Path

import pytest

from depot import PROJET, ecrire_json, objet_d_essai, piece_d_essai
from plan_logement import generation
from plan_logement.donnees import axes, chargement
from plan_logement.donnees.chargement import charger
from plan_logement.donnees.logement import lire_logement
from plan_logement.donnees.segments import Segment, lire_segment
from plan_logement.modele.plan import Plan, cotes_mobilier

ACTUEL = charger(PROJET.actuel)


def test_murs_numerotes_genre_et_epaisseur_viennent_de_la_cle():
    murs = {m.numero: m for m in Plan(ACTUEL).murs_numerotes}
    assert [murs[f"E{i}"].genre for i in range(1, 6)] == ["exterieur"] * 5
    assert murs["C5"].genre == "cloison" and murs["C5"].epaisseur == Plan(ACTUEL).tc


def test_numero_de_mur_en_double_arrete_le_programme():
    donnees = {**ACTUEL, "cloisons": [*ACTUEL["cloisons"], ACTUEL["cloisons"][0]]}
    with pytest.raises(SystemExit, match="numero de mur C1 est utilise deux fois"):
        Plan(donnees)


def test_numero_de_menuiserie_en_double_arrete_le_programme():
    donnees = {**ACTUEL, "portes": [*ACTUEL["portes"], ACTUEL["portes"][0]]}
    with pytest.raises(SystemExit, match="numero de menuiserie .* est utilise deux fois"):
        Plan(donnees)


def test_numero_de_mur_du_contour_repris_par_une_cloison_arrete_le_programme():
    donnees = {**ACTUEL, "cloisons": [[*ACTUEL["cloisons"][0][:4], "E3"]]}
    with pytest.raises(SystemExit, match="numero de mur E3 est utilise deux fois"):
        Plan(donnees)


def test_cle_inconnue_nomme_la_cle_et_le_fichier(tmp_path: Path):
    donnees = json.loads(PROJET.actuel.read_text(encoding="utf-8"))
    donnees["cloisonz"] = []  # faute de frappe
    fichier = tmp_path / "essai.json"
    fichier.write_text(json.dumps(donnees), encoding="utf-8")
    with pytest.raises(SystemExit, match=r"essai\.json : cle inconnue cloisonz"):
        charger(fichier)


@pytest.mark.parametrize("cle", ["portes_internes_visibles", "ouvertures_cloisons"])
def test_cle_retiree_du_format_est_refusee(cle: str, tmp_path: Path):
    donnees = json.loads(PROJET.actuel.read_text(encoding="utf-8"))
    donnees[cle] = []
    fichier = tmp_path / "essai.json"
    fichier.write_text(json.dumps(donnees), encoding="utf-8")
    with pytest.raises(SystemExit, match=f"cle inconnue {cle}"):
        charger(fichier)


def ecrire(tmp_path: Path, **modifs: object) -> Path:
    """Copie de actuel.json dans tmp_path avec les cles de `modifs` remplacees (une valeur Ellipsis retire la cle)."""
    donnees = json.loads(PROJET.actuel.read_text(encoding="utf-8"))
    for cle, valeur in modifs.items():
        if valeur is Ellipsis:
            del donnees[cle]
        else:
            donnees[cle] = valeur
    fichier = tmp_path / "essai.json"
    fichier.write_text(json.dumps(donnees), encoding="utf-8")
    return fichier


def test_cle_obligatoire_absente_nomme_la_cle_et_le_fichier(tmp_path: Path):
    with pytest.raises(SystemExit, match=r"essai\.json : cle obligatoire absente contour"):
        charger(ecrire(tmp_path, contour=...))


def test_cle_connue_que_resoudre_ne_convertit_pas_arrete_le_programme(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(chargement, "CLES_CONNUES", chargement.CLES_CONNUES | {"cotes_nouvelles"})  # une cle ajoutee au format, sans conversion dans resoudre()
    with pytest.raises(SystemExit, match=r"cle cotes_nouvelles : resoudre\(\) ne la convertit pas"):
        charger(ecrire(tmp_path, cotes_nouvelles=[[1.0, 1.0, 2.0, 1.0]]))


def test_cle_sans_coordonnee_est_laissee_telle_quelle(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(chargement, "CLES_CONNUES", chargement.CLES_CONNUES | {"note"})
    monkeypatch.setattr(axes, "CLES_SANS_COORDONNEES", axes.CLES_SANS_COORDONNEES | {"note"})
    assert charger(ecrire(tmp_path, note="x"))["note"] == "x"


def test_id_en_double_nomme_l_id_et_le_fichier(tmp_path: Path):
    radiateur = {"id": "radiateur_C1", "etiquette": "", "dimensions": "", "polygone": [[5.8, 1.0], [5.965, 1.0], [5.965, 2.0], [5.8, 2.0]]}
    with pytest.raises(SystemExit, match=r"essai\.json : id en double radiateur_C1"):
        charger(ecrire(tmp_path, radiateurs=[radiateur, radiateur]))


PRISE = ["prise", "a", 1, 0.1]
LUMINAIRE = ["a", 2, 1.5]
ARRIVEE = ["a", "froide", 1, 1, "mur"]
EVACUATION = ["a", 1, 1, 0.1]
BOUCHE = ["a", 0.1, 1]


@pytest.mark.parametrize("cles", [
    {"electricite": [PRISE, ["interrupteur", "a", 2, 0.1]]},
    {"luminaires_fixes": [LUMINAIRE, LUMINAIRE]},
    {"arrivees_eau": [ARRIVEE, ARRIVEE]},
    {"evacuations": [EVACUATION, EVACUATION]},
    {"bouches": [BOUCHE, BOUCHE]},
    {"electricite": [PRISE], "luminaires_fixes": [LUMINAIRE]},  # la cle commandes nomme les lampes des deux listes
], ids=lambda cles: " et ".join(cles))
def test_un_id_en_double_dans_une_liste_nomme_l_id_et_le_fichier(cles: dict, tmp_path: Path):
    with pytest.raises(SystemExit, match=r"essai\.json : id en double a$"):
        piece_d_essai(tmp_path, **cles)


def test_le_meme_id_est_permis_dans_des_listes_sans_lien(tmp_path: Path):
    piece_d_essai(tmp_path, electricite=[PRISE], arrivees_eau=[ARRIVEE], evacuations=[EVACUATION], bouches=[BOUCHE], mobilier=[objet_d_essai("a", 1, 1, 0.5, 0.5)])


def test_un_plan_derive_reprend_les_cles_de_la_base_et_remplace_en_entier_celles_qu_il_redefinit(tmp_path: Path):
    piece_d_essai(tmp_path, poutres=[{"debut": [1, 0], "fin": [1, 3], "retombee_m": 0.3}], hauteurs_menuiseries={"F1": {"linteau_m": 2.0}})
    derive = charger(ecrire_json(tmp_path / "derive.json", {"base": "essai.json", "hauteurs_menuiseries": {"F2": {"linteau_m": 2.1}}}))
    assert derive["poutres"] == charger(tmp_path / "essai.json")["poutres"]
    assert derive["hauteurs_menuiseries"] == {"F2": {"linteau_m": 2.1}}


def test_axe_de_la_base_redefini_arrete_le_programme(tmp_path: Path):
    ecrire(tmp_path)  # essai.json : copie de actuel.json, la base
    fichier = tmp_path / "projet.json"
    fichier.write_text(json.dumps({"base": "essai.json", "axes": {"x": {"C1": 7.5, "C9": 3.0}, "y": {}}}), encoding="utf-8")
    with pytest.raises(SystemExit, match=r"projet\.json : axe de essai\.json redefini \(x C1\)"):
        charger(fichier)


def test_cle_fixe_de_la_base_redefinie_arrete_le_programme(tmp_path: Path):
    ecrire(tmp_path, fixes=["contour", "murs_beton"])  # essai.json : la base, dont le contour et les murs en beton ne bougent pas
    fichier = tmp_path / "projet.json"
    fichier.write_text(json.dumps({"base": "essai.json", "murs_beton": []}), encoding="utf-8")
    with pytest.raises(SystemExit, match=r"projet\.json : cle fixe de essai\.json redefinie \(murs_beton\)"):
        charger(fichier)


def test_un_plan_derive_ne_redefinit_pas_la_liste_des_cles_fixes(tmp_path: Path):
    ecrire(tmp_path, fixes=["contour"])
    fichier = tmp_path / "projet.json"
    fichier.write_text(json.dumps({"base": "essai.json", "fixes": []}), encoding="utf-8")
    with pytest.raises(SystemExit, match=r"projet\.json : cle fixe de essai\.json redefinie \(fixes\)"):
        charger(fichier)


def test_cle_fixe_inconnue_arrete_le_programme(tmp_path: Path):
    with pytest.raises(SystemExit, match=r"essai\.json : cle fixe inconnue contours"):
        charger(ecrire(tmp_path, fixes=["contours"]))  # faute de frappe : elle ne protegerait rien


def test_cote_de_meuble_inconnu_arrete_le_programme_avec_un_message():
    with pytest.raises(SystemExit, match="meuble fantome"):
        cotes_mobilier(Plan(ACTUEL), [{"meuble": "fantome", "direction": "nord"}])


def test_cloison_avec_epaisseur_propre():
    assert lire_segment("cloisons", ["C1", "C2", "C3", "C4", "C8", 3, -4, 0.05]) == Segment("C1", "C2", "C3", "C4", numero="C8", dx=3, dy=-4, epaisseur_m=0.05)


def test_mur_en_beton_numerote_comme_une_cloison():
    assert lire_segment("murs_beton", [1, 2, 3, 4, "E9", 3, -4]) == Segment(1, 2, 3, 4, numero="E9", dx=3, dy=-4)
    assert lire_segment("murs_beton", [1, 2, 3, 4]).numero is None


def test_mur_en_beton_sans_epaisseur_propre():
    """Un mur en beton n'a pas d'epaisseur propre : un 8e element (epaisseur) arrete le programme."""
    with pytest.raises(SystemExit, match=r"murs_beton\[0\] : 8 elements, attendu 4 ou 5 ou 7"):
        lire_segment("murs_beton", [1, 2, 3, 4, "E9", 3, -4, 0.1], 0)


def test_numero_de_mur_qui_n_est_pas_un_texte_arrete_le_programme():
    with pytest.raises(SystemExit, match=r"murs_beton\[2\] : le numero 0\.05 n'est pas un texte"):
        lire_segment("murs_beton", [1, 2, 3, 4, 0.05], 2)
    with pytest.raises(SystemExit, match=r"cloisons\[1\] : le numero 3 n'est pas un texte"):
        lire_segment("cloisons", [1, 2, 3, 4, 3], 1)


MURS_BETON = [[60.0, 100.0, 90.0, 100.0, "E9"]]  # un mur en beton interieur (px), que l'exemple n'a pas


def test_une_cloison_garde_son_epaisseur_propre_et_un_mur_en_beton_interieur_a_celle_du_contour():
    plan = Plan({**ACTUEL, "murs_beton": MURS_BETON, "cloisons": [*ACTUEL["cloisons"], [60.0, 80.0, 90.0, 80.0, "C8", 0, 0, 0.05]]})
    murs = {m.numero: m for m in plan.murs_numerotes}
    assert murs["C8"].genre == "cloison" and murs["E9"].genre == "beton"
    # une cloison arrondit son epaisseur a 0,001 px, pas un mur en beton
    assert murs["C8"].epaisseur == pytest.approx(0.05 * plan.S, abs=1e-3) and murs["E9"].epaisseur == plan.te


def test_numero_de_mur_en_beton_repris_par_une_cloison_arrete_le_programme():
    donnees = {**ACTUEL, "murs_beton": MURS_BETON, "cloisons": [[*ACTUEL["cloisons"][0][:4], "E9"]]}
    with pytest.raises(SystemExit, match="numero de mur E9 est utilise deux fois"):
        Plan(donnees)


def test_faux_mur_plein_numerote_et_tirets_sans_numero():
    assert lire_segment("faux_murs", [1, 2, 3, 4, "plein", "P1"]).numero == "P1"
    assert lire_segment("faux_murs", [1, 2, 3, 4, "tirets"]).numero is None
    assert lire_segment("faux_murs", [1, 2, 3, 4, "plein", "P1", "porte coulissante"]).libelle == "porte coulissante"


@pytest.mark.parametrize("cle, segment", [
    ("cloisons", [1, 2, 3, 4, "C1", 3]),  # dx sans dy
    ("verrieres", [1, 2, 3, 4]),  # numero obligatoire
    ("murs_beton", [1, 2, 3]),  # coordonnee manquante
    ("faux_murs", [1, 2, 3, 4, "pointille"]),  # style inconnu
])
def test_segment_mal_forme_arrete_le_programme(cle: str, segment: list):
    with pytest.raises(SystemExit, match=cle):
        lire_segment(cle, segment, 0)


def piece_unique(tmp_path: Path, **cles: object) -> Path:
    """Un futur.json dans tmp_path : une piece de 4 m x 3 m (axes des murs), avec les cles de `cles` ajoutees ou remplacees."""
    donnees = {"epaisseur_cloisons_m": 0.07, "contour": [[0, 3], [4, 3], [4, 0], [0, 0]], "cloisons": [],
               "pieces": {"sejour": {"nom": "Séjour", "genre": "piece", "point": [1.0, 1.5]}}}
    return ecrire_json(tmp_path / "futur.json", {**donnees, **cles})


@pytest.mark.parametrize("contour, point", [
    ([[0, 4], [3, 4], [6, 4], [6, 0], [0, 0]], r"2 \(3\.00, 4\.00\)"),  # point au milieu d'un mur
    ([[0, 4], [4, 4], [5.5, 2], [7, 0], [0, 0]], r"3 \(5\.50, 2\.00\)"),  # point au milieu d'un mur en biais
    ([[0, 4], [4, 4], [4, 0], [0, 0], [0, 4]], r"1 \(0\.00, 4\.00\)"),  # premier point repete a la fin
])
def test_un_point_du_contour_aligne_ou_repete_arrete_le_programme(contour: list, point: str, tmp_path: Path):
    donnees = charger(piece_unique(tmp_path, contour=contour))
    with pytest.raises(SystemExit, match=rf"contour : le point {point} est aligne avec ses voisins, ou en repete un : le retirer"):
        Plan(donnees)


def test_des_pieces_dans_la_meme_zone_sont_nommees(tmp_path: Path):
    pieces = {cle: {"nom": cle, "genre": "piece", "point": [x, 1.5]} for cle, x in (("sejour", 1.0), ("chambre", 3.0), ("cuisine", 3.5))}
    plan = Plan(charger(piece_unique(tmp_path, cloisons=[[2, 0, 2, 2]], pieces=pieces)))  # la cloison s'arrete avant le mur du haut
    with pytest.raises(SystemExit, match=r"^sejour, chambre et cuisine sont dans la meme zone fermee : un mur ne va pas jusqu'au suivant \(cles cloisons, faux_murs\.\.\.\), ou un point est mal place$"):
        plan.zones()


def test_une_zone_sans_nom_est_situee(tmp_path: Path):
    plan = Plan(charger(piece_unique(tmp_path, cloisons=[[2, 0, 2, 3]])))
    with pytest.raises(SystemExit, match=r"^la zone fermee autour du point \(2\.9\d, 1\.50\) n'a pas de nom : ajouter une piece \(cle pieces\) ou une zone hors total \(cle zones_hors_total\) qui contient ce point$"):
        plan.zones()


JSON_MAL_FORME = '{\n  "contour": [],\n  "cloisons": [],\n}\n'  # virgule en trop avant l'accolade


@pytest.mark.parametrize("nom, lire", [
    ("futur.json", charger),
    ("logement.json", lire_logement),
    ("releve-actuel.json", lambda chemin: generation.releve_laser(PROJET._replace(donnees=chemin.parent))),
])
def test_un_json_mal_forme_nomme_le_fichier_et_la_ligne(nom: str, lire, tmp_path: Path):
    fichier = tmp_path / nom
    fichier.write_text(JSON_MAL_FORME, encoding="utf-8", newline="\n")
    with pytest.raises(SystemExit, match=rf"{nom} : JSON mal forme, ligne 4, colonne 1 : "):
        lire(fichier)


def test_une_base_absente_est_nommee(tmp_path: Path):
    with pytest.raises(SystemExit, match=r"futur\.json : base actuelle\.json introuvable dans ce dossier"):
        charger(piece_unique(tmp_path, base="actuelle.json"))


def test_un_sens_d_ouverture_inconnu_d_une_porte_arrete_le_programme():
    porte = {"id": "essai", "numero": "D9", "charniere": [60.0, 80.0], "autre": [80.0, 80.0], "ouvre": "droite"}
    with pytest.raises(SystemExit, match=r"portes : ouvre 'droite' de D9 inconnu \(attendu : nord, sud, est, ouest\)"):
        Plan({**ACTUEL, "portes": [porte]})
