# plan-logement

Dessine le plan d'un logement à partir d'un fichier JSON : les murs, les portes et les fenêtres s'écrivent en mètres, l'outil calcule les surfaces et produit les plans.

![Plan futur du logement d'exemple](exemple/plans/futur.png)

## Ce que l'outil produit

- Le plan actuel et le plan futur, en SVG et en PNG, avec les surfaces, les cotes, les tableaux et une légende.
- Le plan de démolition et de construction : ce qui est à démolir, à créer et à conserver.
- Une maquette 3D du plan futur (OBJ), à ouvrir dans un logiciel comme Blender.
- Une fiche des longueurs à mesurer au laser, puis les écarts entre les mesures et le dessin.
- Un PDF à l'échelle et un dossier à présenter aux entreprises.

Il signale aussi les erreurs du projet : un meuble qui chevauche un mur, une porte qui s'ouvre sur un équipement, un passage à contrôler devenu trop étroit.

## Installer

Il faut Python 3.12 ou plus récent. Les PNG et les PDF demandent Windows et le navigateur Edge ; les autres fichiers n'en dépendent pas. Les tests passent sous Windows et sous Linux, et GitHub les relance à chaque changement ; macOS n'a pas été essayé.

Dans le dossier de l'outil, sous Windows (PowerShell) :

```powershell
py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install .
```

Sous Linux ou macOS :

```sh
python3 -m venv .venv
.venv/bin/python -m pip install .
```

## Essayer l'exemple

```powershell
cd exemple
..\.venv\Scripts\python.exe -I -m plan_logement tout
```

`-I` est l'option « mode isolé » de Python : il n'importe rien du dossier courant, donc un fichier qui y porterait le nom d'un module ne gêne pas.

Les fichiers sont dans `exemple/plans/`. Sous Linux ou macOS, dessiner un plan sans Edge :

```sh
cd exemple
../.venv/bin/python -I -m plan_logement plan donnees/futur.json plans/futur.svg
```

Pour dessiner un autre logement, suivre [docs/demarrage.md](docs/demarrage.md).

## Commandes

Elles se lancent depuis le dossier du logement, celui qui contient `donnees/`, sous la forme `<py> -I -m plan_logement <commande>`, où `<py>` est le Python du dossier `.venv` de l'outil.

| Commande | Résultat |
|---|---|
| `tout` | tous les fichiers de `plans/` |
| `plan <donnees.json> <sortie.svg>` | un seul plan (`--vue NOM` pour une vue, `--sans-filigrane` pour masquer le scan) |
| `travaux <sortie.svg>` | le plan de démolition et de construction |
| `maquette <sortie.obj>` | la maquette 3D du plan futur |
| `releve <sortie.md>` | la fiche des longueurs à mesurer |
| `ecarts` | les écarts entre le relevé laser et le plan |
| `dossier <sortie.pdf>` | le dossier de devis, à lancer après `tout` |

## Limites

- Un seul niveau par logement.
- L'outil ne connaît aucune norme (électricité, ventilation, accessibilité) ni la structure du bâtiment. Il dessine, il ne valide pas un projet.
- Les tableaux dessinés sous le plan tiennent 15 lignes chacun : 30 murs, 15 fenêtres et portes (13 avec un relevé laser), 14 pièces et le total. Au-delà, un message avertit qu'ils débordent sur la légende : les retirer (clé `tableaux`) ou agrandir leur place dans le code.
- Les retouches faites dans Inkscape sont perdues à la génération suivante : tout se change dans le JSON.
- L'outil et sa documentation sont en français.

## Documentation

- [docs/demarrage.md](docs/demarrage.md) : le premier plan, pas à pas.
- [docs/donnees.md](docs/donnees.md) : le format des fichiers JSON.
- [docs/architecture.md](docs/architecture.md) : la structure du code et ses règles.

## Modifier l'outil

```powershell
.venv\Scripts\python.exe -m pip install -e ".[dev]"
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe -m ruff check src tests
```

Les tests comparent les fichiers de `exemple/plans/` à une nouvelle génération. Après un changement voulu du dessin, relancer `tout` dans `exemple/` avant les tests.

## Licence

MIT, voir [LICENSE](LICENSE). Les icônes viennent de [Lucide](https://lucide.dev), sous licence ISC (et MIT pour celles issues de Feather) : voir [leur licence](src/plan_logement/rendu/icones/LICENSE).
