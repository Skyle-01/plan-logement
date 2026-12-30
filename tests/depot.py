"""Le depot, vu des tests : le seul endroit des tests qui situe la racine et le logement d'exemple (voir plan_logement/projet.py),
et ce que partagent les tests : lancer une commande, comparer a un fichier commite, copier les donnees de l'exemple, remplacer les exports par Edge."""
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from plan_logement import generation
from plan_logement.projet import projet_du_dossier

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
