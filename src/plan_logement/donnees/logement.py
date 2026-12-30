"""Lecture de donnees/logement.json, facultatif : ce qui est propre au logement et n'appartient pas a un seul plan (total attendu, vue du PDF, dossier de devis)."""
from pathlib import Path
from typing import NamedTuple

from plan_logement.donnees.chargement import lire_json


class Dossier(NamedTuple):
    avant: str  # texte Markdown de donnees/, avant les images
    images: tuple[str, ...]  # chemins depuis le dossier du logement, dans l'ordre de lecture (voir Projet.image)
    apres: str  # texte Markdown de donnees/, apres les images


class Logement(NamedTuple):
    total_attendu_m2: float | None  # surface totale nette du plan actuel, controlee a chaque generation d'un plan
    vue_pdf: tuple[str, str] | None  # (plan, vue) imprimes en PDF A3
    dossier: Dossier | None


def refuser_inconnues(objet: dict, cles: tuple[str, ...], contexte: str) -> None:
    """Arrete le programme si l'objet a une cle hors de `cles`."""
    inconnues = sorted(set(objet) - set(cles))
    if inconnues:
        raise SystemExit(f"{contexte} : cle inconnue {', '.join(inconnues)} (docs/donnees.md)")


def verifier_cles(objet: dict, cles: tuple[str, ...], contexte: str) -> None:
    """Arrete le programme si l'objet n'a pas exactement les cles `cles`."""
    refuser_inconnues(objet, cles, contexte)
    absentes = [cle for cle in cles if cle not in objet]
    if absentes:
        raise SystemExit(f"{contexte} : cle absente {', '.join(absentes)} (docs/donnees.md)")


def lire_logement(chemin: Path) -> Logement:
    """Le logement.json de `chemin` ; un fichier absent donne tout a None. Une cle inconnue, ou un vue_pdf ou un dossier incomplet, arrete le programme."""
    if not chemin.is_file():
        return Logement(None, None, None)
    brut = lire_json(chemin)
    refuser_inconnues(brut, Logement._fields, chemin.name)
    vue_pdf = dossier = None
    if "vue_pdf" in brut:
        verifier_cles(brut["vue_pdf"], ("plan", "vue"), f"{chemin.name} : vue_pdf")
        vue_pdf = (brut["vue_pdf"]["plan"], brut["vue_pdf"]["vue"])
    if "dossier" in brut:
        verifier_cles(brut["dossier"], Dossier._fields, f"{chemin.name} : dossier")
        dossier = Dossier(brut["dossier"]["avant"], tuple(brut["dossier"]["images"]), brut["dossier"]["apres"])
    return Logement(brut.get("total_attendu_m2"), vue_pdf, dossier)
