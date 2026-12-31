# CLAUDE.md

Générateur de plans d'un logement : des JSON en mètres donnent des SVG, des PNG, une maquette 3D et des surfaces calculées. Langue du projet : français. Dépôt public.

## Où lire

- `README.md` : ce que fait l'outil, installation, commandes, limites.
- `docs/donnees.md` : le format des JSON, la référence. Toute clé ajoutée ou changée s'y écrit dans le même commit.
- `docs/demarrage.md` : le premier plan, pas à pas. Ses commandes et ses JSON doivent marcher tels quels.
- `docs/architecture.md` : principes, règles à ne jamais enfreindre, couches, modules, décisions écartées. À lire avant de changer la structure.

## Commandes

Depuis la racine du dépôt, `<py>` étant le Python d'un venv où l'outil est installé par `pip install -e ".[dev]"` :

| Action | Commande |
|---|---|
| Tests | `<py> -m pytest` |
| Lint | `<py> -m ruff check src tests` |
| Régénérer l'exemple, depuis `exemple/` | `<py> -I -m plan_logement tout` (Windows et Edge) |

## Règles

- Aucune donnée d'un vrai logement dans le dépôt, messages de commit compris : ni plan, ni disposition, ni adresse, ni nom, ni scan, ni choix d'un occupant. Une taille courante (profondeur d'un meuble, largeur d'une porte, tolérance) peut être la même que dans un vrai logement. Le seul logement est celui de `exemple/`, fictif ; un test qui demande d'autres données les invente.
- Une valeur qui change d'un logement à l'autre est une clé du JSON, avec une valeur courante par défaut, jamais une constante du code.
- Après un changement voulu du dessin, régénérer l'exemple, lire la sortie (aucun `ATTENTION`), regarder les PNG, puis lancer les tests.
- Un changement qui ne vise pas le dessin laisse `exemple/plans/` identique.
- Une nouvelle clé s'ajoute à `CLES_CONNUES` (`donnees/chargement.py`) et, si elle ne porte aucune coordonnée, à `CLES_SANS_COORDONNEES` (`donnees/axes.py`).
- Fins de ligne : LF. Un programme qui écrit un fichier texte passe `newline="\n"`.
- Commits : `type: short imperative description`, en anglais.
