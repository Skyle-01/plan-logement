"""Ligne de commande du generateur : <python du venv> -I -m plan_logement <commande>. Ne fait que lire les arguments et appeler generation.py.
Les commandes se lancent depuis le dossier du logement, celui qui contient donnees/.

  plan <donnees.json> <sortie.svg> [--sans-filigrane] [--vue NOM]   un plan (SVG) et, avec le filigrane, <sortie>-infos.json a cote
  travaux <sortie.svg>    plan de demolition et de construction
  maquette <sortie.obj>   maquette 3D du plan futur (OBJ, et le MTL de meme nom a cote), pour Blender
  releve <sortie.md>      fiche de releve laser du plan actuel
  dossier <sortie.pdf>    PDF du dossier de devis (cle dossier de donnees/logement.json), a partir des PNG qu'elle liste
  ecarts                  ecarts entre le releve laser et le plan actuel
  tout                    tous les fichiers de plans/ (SVG, PNG, PDF, maquette 3D, fiche de releve, dossier de devis)
"""
import argparse
from pathlib import Path

from plan_logement import generation
from plan_logement.projet import projet_du_dossier


def main(arguments: list[str] | None = None) -> None:
    lecteur = argparse.ArgumentParser(prog="plan_logement", description="Generateur de plans d'un logement.")
    commandes = lecteur.add_subparsers(dest="commande", required=True)
    plan = commandes.add_parser("plan", help="un plan (SVG) a partir de donnees/actuel.json ou donnees/futur.json")
    plan.add_argument("donnees", type=Path, help="donnees/actuel.json ou donnees/futur.json")
    plan.add_argument("sortie", type=Path, help="SVG a ecrire")
    plan.add_argument("--sans-filigrane", action="store_true", help="calque reference (le scan) masque, pour un PNG sans filigrane ; n'ecrit pas le fichier d'infos")
    plan.add_argument("--vue", help='nom d\'une vue de la cle "vues" du JSON : seuls ses calques sont visibles')
    travaux = commandes.add_parser("travaux", help="plan de demolition et de construction (SVG)")
    travaux.add_argument("sortie", type=Path, help="SVG a ecrire")
    maquette = commandes.add_parser("maquette", help="maquette 3D du plan futur, OBJ et MTL pour Blender")
    maquette.add_argument("sortie", type=Path, help="OBJ a ecrire (le MTL est ecrit a cote)")
    releve = commandes.add_parser("releve", help="fiche de releve laser du plan actuel (Markdown)")
    releve.add_argument("sortie", type=Path, help="fichier Markdown a ecrire")
    dossier = commandes.add_parser("dossier", help="PDF du dossier de devis (cle dossier de donnees/logement.json), a partir des PNG qu'elle liste")
    dossier.add_argument("sortie", type=Path, help="PDF a ecrire")
    commandes.add_parser("ecarts", help="ecarts entre le releve laser et le plan actuel")
    commandes.add_parser("tout", help="tous les fichiers de plans/")
    choix = lecteur.parse_args(arguments)
    projet = projet_du_dossier(Path.cwd())
    if "sortie" in choix:  # le dossier plans/ d'un logement neuf n'existe pas encore
        choix.sortie.parent.mkdir(parents=True, exist_ok=True)
    if choix.commande == "plan":
        generation.generer_plan(projet, choix.donnees, choix.sortie, filigrane=not choix.sans_filigrane, vue=choix.vue)
    elif choix.commande == "travaux":
        generation.generer_travaux(projet, choix.sortie)
    elif choix.commande == "maquette":
        generation.generer_maquette(projet, choix.sortie)
    elif choix.commande == "releve":
        generation.generer_releve(projet, choix.sortie)
    elif choix.commande == "dossier":
        generation.generer_dossier(projet, choix.sortie)
    elif choix.commande == "ecarts":
        generation.afficher_ecarts(projet)
    else:
        generation.generer_tout(projet)
