"""Le depot, vu des tests : le seul endroit des tests qui situe la racine et le logement d'exemple (voir plan_logement/projet.py),
et ce que partagent les tests : lancer une commande, comparer a un fichier commite, construire une piece d'essai, copier les donnees de l'exemple, remplacer les exports par Edge."""
import json
import re
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from plan_logement import generation
from plan_logement.donnees.chargement import charger
from plan_logement.modele.plan import Plan
from plan_logement.projet import projet_du_dossier
from plan_logement.rendu.maquette import (
    hauteurs_menuiseries,
    objets_maquette,
    reglages_maquette,
)
from plan_logement.rendu.plan_svg import ecrire_svg
from plan_logement.rendu.volumes import Objet

RACINE = Path(__file__).resolve().parents[1]
EXEMPLE = RACINE / "exemple"
PROJET = projet_du_dossier(EXEMPLE)

BASE64 = re.compile(r"base64,[A-Za-z0-9+/=]+")


def generer(*arguments: str) -> subprocess.CompletedProcess[str]:
    """Lance une commande du generateur en mode isole (python -I -m plan_logement ...) depuis exemple/."""
    return subprocess.run(
        [sys.executable, "-I", "-m", "plan_logement", *arguments],
        check=False, cwd=EXEMPLE, capture_output=True, text=True, encoding="utf-8", errors="replace",  # la console ecrit en cp1252 : la sortie ne sert qu'au message d'echec
    )


def ecrire_json(chemin: Path, contenu: dict) -> Path:
    chemin.write_text(json.dumps(contenu, ensure_ascii=False), encoding="utf-8", newline="\n")
    return chemin


def piece_d_essai(dossier: Path, **cles: object) -> Plan:
    """Le plan d'une piece inventee de 4 x 3 m d'axe en axe, avec les cles donnees en plus (en m). Ses murs font 20 cm : l'interieur va de 0,1 a 3,9 m et de 0,1 a 2,9 m.
    E1 est le mur du nord, E2 celui de l'est, E3 celui du sud et E4 celui de l'ouest."""
    donnees = {"epaisseur_murs_m": 0.2, "epaisseur_cloisons_m": 0.07, "contour": [[0, 3], [4, 3], [4, 0], [0, 0]], "cloisons": [], "pieces": {}, **cles}
    return Plan(charger(ecrire_json(dossier / "essai.json", donnees)))


def maquette_d_essai(dossier: Path, **cles: object) -> dict[str, Objet]:
    """Les objets 3D, par nom, de la piece de piece_d_essai (cle `piece`) avec les cles donnees en plus ou a la place des siennes, sous un plafond a 2,5 m.
    Une cloison qui la coupe demande donc aussi la cle `pieces`. Les images des revetements sont lues dans `dossier`/textures."""
    pieces = {"piece": {"nom": "Piece", "genre": "piece", "point": [2, 1.5]}}
    plan = piece_d_essai(dossier, **{"hauteur_plafond_m": 2.5, "pieces": pieces, **cles})
    donnees = charger(dossier / "essai.json")
    hauteurs = hauteurs_menuiseries(plan, [], donnees.get("hauteurs_menuiseries", {}))
    objets = objets_maquette(plan, hauteurs, reglages_maquette(donnees), dossier / "textures")
    par_nom = {objet.nom: objet for objet in objets}
    assert len(par_nom) == len(objets), "deux objets de meme nom"
    return par_nom


def objet_d_essai(ident: str, x: float, y: float, largeur: float, profondeur: float, **champs: object) -> dict:
    """Un objet rectangle (en m) dont le coin sud-ouest est en (x, y). Ses cotes : 0 au sud, 1 a l'est, 2 au nord, 3 a l'ouest."""
    polygone = [[x, y], [x + largeur, y], [x + largeur, y + profondeur], [x, y + profondeur]]
    return {"id": ident, "etiquette": "", "dimensions": "", "polygone": polygone, **champs}


def tuyau(ident: str, genre: str, *points: list[float], **champs: object) -> dict:
    """Un objet de la cle tuyaux ; une alimentation sans champs n'a pas de diametre."""
    return {"id": ident, "type": genre, "points": list(points), **champs}


def calque_dessine(plan: Plan, dossier: Path, calque: str, vue: list[str] | None = None) -> ET.Element | None:
    """Le calque d'id `calque` dans le SVG du plan, ecrit dans `dossier` sans scan, surfaces ni habillage ; None s'il n'y est pas. vue : les calques visibles, tous sans elle."""
    svg = dossier / "essai.svg"
    ecrire_svg(plan, {}, svg, False, vue, [], 0.0, 0.0, [], [], dossier)
    return ET.parse(svg).getroot().find(f".//*[@id='{calque}']")


def elements_texte(fragment: str) -> list[ET.Element]:
    """Les elements <text>, dans l'ordre, d'un morceau de SVG (un calque, un objet) ; une erreur si son XML n'est pas valide."""
    return ET.fromstring(f'<svg xmlns:inkscape="inkscape">{fragment}</svg>').findall(".//text")


def copier_donnees(dossier: Path) -> Path:
    """Copie de exemple/donnees/ dans `dossier`."""
    return Path(shutil.copytree(EXEMPLE / "donnees", dossier / "donnees"))


def remplacer_exports(monkeypatch: pytest.MonkeyPatch, travail: Path) -> list[str]:
    """Remplace les exports par Edge de generation.py ; rend la liste, remplie au fil des appels, des noms des PNG et PDF demandes."""
    exports: list[str] = []
    monkeypatch.setattr(generation, "TRAVAIL", travail)
    monkeypatch.setattr(generation, "exporter_png", lambda svg, png: exports.append(png.name))
    monkeypatch.setattr(generation, "exporter_pdf", lambda svg, pdf, px_par_m, echelle: exports.append(pdf.name))
    monkeypatch.setattr(generation, "exporter_dossier", lambda pages, plans, pdf: exports.append(pdf.name))
    return exports


def lire(chemin: Path) -> str:
    """Contenu du fichier tel quel (newline='' : pas de conversion des fins de ligne), sans le scan embarque."""
    with chemin.open(encoding="utf-8", newline="") as f:
        return BASE64.sub("base64,...", f.read())


def premier_ecart(attendu: str, obtenu: str) -> str:
    """Premiere ligne qui differe, pour le message d'echec."""
    if attendu.replace("\r\n", "\n") == obtenu.replace("\r\n", "\n"):
        return "seules les fins de ligne different (CRLF et LF) : elles sont fixees par .gitattributes"
    a, b = attendu.splitlines(), obtenu.splitlines()
    for i, (la, lb) in enumerate(zip(a, b), start=1):
        if la != lb:
            return f"ligne {i}\n  commite   : {la[:200]}\n  regenere  : {lb[:200]}"
    return f"longueurs differentes : {len(a)} lignes commitees, {len(b)} regenerees"
