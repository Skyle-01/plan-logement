"""Les dossiers d'un logement : le seul module qui connait l'arborescence.

cli.py construit le projet depuis le dossier courant et le passe a generation.py. Aucun module de donnees/, modele/ ou rendu/ ne l'importe :
ils recoivent les dossiers en argument.
"""
from pathlib import Path
from typing import NamedTuple


class Projet(NamedTuple):
    donnees: Path  # les JSON des plans, du releve laser et du logement, les textes du dossier de devis
    sources: Path  # les scans, jamais modifies
    plans: Path  # les sorties, toutes regenerables
    vues_3d: Path  # les vues 3D rendues a partir de la maquette, hors de l'outil

    @property
    def actuel(self) -> Path:
        return self.donnees / "actuel.json"

    @property
    def futur(self) -> Path:
        return self.donnees / "futur.json"

    @property
    def releve(self) -> Path:
        return self.donnees / "releve-actuel.json"

    @property
    def logement(self) -> Path:
        return self.donnees / "logement.json"

    def image(self, chemin: str) -> Path:
        """Le fichier d'une image du dossier de devis (cle dossier.images de logement.json), ecrite "plans/x.png" ou "vues-3d/x.png" ; un autre dossier arrete le programme."""
        dossiers = {"plans": self.plans, "vues-3d": self.vues_3d}
        dossier, _, nom = chemin.partition("/")
        if dossier not in dossiers or not nom or "/" in nom or "\\" in nom:
            raise SystemExit(f"logement.json : dossier.images : {chemin!r} n'est pas une image de plans/ ou de vues-3d/")
        return dossiers[dossier] / nom

    @property
    def textures(self) -> Path:
        """Les images des revetements de la maquette 3D (cle revetements_muraux)."""
        return self.donnees / "textures"


def projet_du_dossier(dossier: Path) -> Projet:
    """Le projet d'un dossier de logement : donnees/, sources/, plans/ et vues-3d/ sous `dossier`. Arrete le programme si `dossier` n'a pas de dossier donnees/."""
    if not (dossier / "donnees").is_dir():
        raise SystemExit(f"{dossier} n'est pas un dossier de logement (pas de dossier donnees/) : lancer la commande depuis le dossier du logement")
    return Projet(dossier / "donnees", dossier / "sources", dossier / "plans", dossier / "vues-3d")
