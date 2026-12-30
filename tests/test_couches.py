"""Sens des dependances du paquet (docs/architecture.md) : une couche n'importe que les couches du dessous.

Lancer : <python du venv> -m pytest
"""
import ast
from pathlib import Path

import pytest

from depot import RACINE

PAQUET = RACINE / "src" / "plan_logement"
COUCHES = ["donnees", "modele", "rendu"]  # du bas vers le haut ; cli.py, generation.py, export.py et projet.py sont au-dessus et importent ce qu'ils veulent
MODULES_3D = ("maquette", "formes", "volumes")  # les modules de rendu/ qui font la maquette 3D : ils ne partagent rien avec le dessin 2D (svg.py et les autres modules de rendu/)


def modules_importes(fichier: Path) -> set[str]:
    """Noms des modules qu'importe un fichier Python (import x, from x import y)."""
    noms: set[str] = set()
    for noeud in ast.walk(ast.parse(fichier.read_text(encoding="utf-8"))):
        if isinstance(noeud, ast.ImportFrom) and noeud.module:
            noms.add(noeud.module)
        elif isinstance(noeud, ast.Import):
            noms.update(alias.name for alias in noeud.names)
    return noms


@pytest.mark.parametrize("rang", range(len(COUCHES)))
def test_une_couche_n_importe_que_les_couches_du_dessous(rang: int):
    permis = tuple(f"plan_logement.{couche}" for couche in COUCHES[:rang + 1])
    for fichier in sorted((PAQUET / COUCHES[rang]).glob("*.py")):
        interdits = sorted(m for m in modules_importes(fichier) if m.startswith("plan_logement") and not m.startswith(permis))
        assert not interdits, f"{COUCHES[rang]}/{fichier.name} importe {', '.join(interdits)}"


def test_aucun_import_relatif():
    """modules_importes ne lit que des noms absolus : un import relatif (from . import x) echapperait au controle des couches."""
    for fichier in sorted(PAQUET.rglob("*.py")):
        relatifs = [noeud for noeud in ast.walk(ast.parse(fichier.read_text(encoding="utf-8"))) if isinstance(noeud, ast.ImportFrom) and noeud.level > 0]
        assert not relatifs, f"{fichier.relative_to(PAQUET)} a un import relatif (ligne {relatifs[0].lineno}) : ecrire le nom complet plan_logement..."


def test_la_maquette_3d_n_importe_pas_le_dessin_2d():
    permis = [f"plan_logement.rendu.{nom}" for nom in MODULES_3D]
    for nom in MODULES_3D:
        interdits = sorted(m for m in modules_importes(PAQUET / "rendu" / f"{nom}.py") if m.startswith("plan_logement.rendu") and m not in permis)
        assert not interdits, f"rendu/{nom}.py importe {', '.join(interdits)} (dessin 2D)"


def test_la_couche_donnees_n_importe_pas_shapely():
    for fichier in sorted((PAQUET / "donnees").glob("*.py")):
        assert not any(m.startswith("shapely") for m in modules_importes(fichier)), f"donnees/{fichier.name} importe shapely"
