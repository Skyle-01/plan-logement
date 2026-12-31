# Architecture

Ce document décrit la structure du code, ses règles et les décisions écartées. Le format des fichiers JSON est dans [donnees.md](donnees.md).

## Principes

- KISS : la conception la plus simple qui répond au besoin, lisible par un développeur junior.
- YAGNI : rien n'est construit avant d'être nécessaire. Pas d'option ni de point d'extension spéculatif.
- DRY : un seul endroit par fait, règle ou calcul. On factorise à la deuxième utilisation réelle.

## Règles à ne jamais enfreindre

- Le JSON est la seule source de vérité : tout `plans/` se régénère.
- Les scans de `sources/` ne sont jamais modifiés.
- Les surfaces sont calculées par shapely sur le dessin, jamais saisies.
- Les contrôles avertissent sans corriger : le programme n'édite jamais les données.
- Une valeur propre à un logement va dans son dossier `donnees/`, jamais dans `src/`.
- Aucune règle de salubrité ou de norme n'est affirmée sans source.

Hors périmètre : lire en retour un SVG modifié dans Inkscape, les normes, la structure du bâtiment, une interface graphique.

## Chaîne de traitement

```
sources/<scan>.png -----------------------------+
donnees/actuel.json --+                         |
donnees/futur.json  --+-> charger() --> Plan ---+--> ecrire_svg() --> plans/<plan>.svg, <plan>-infos.json
   (m, axes, base)       axes -> px    (shapely)|
                                                +--> controles() (lignes ATTENTION)
plans/<plan>.svg --> exporter_png (Edge sans fenêtre, puis Pillow) --> plans/<plan>*.png
```

- `generer_plan()` (`generation.py`) orchestre un plan : il charge le JSON, construit `Plan`, vérifie le total du plan actuel, calcule les surfaces, affiche les contrôles et passe le tout à `ecrire_svg`.
- `Plan` n'est jamais modifié après sa construction.
- `generer_travaux()` construit les deux `Plan` ; `modele/travaux.py` compare leurs murs intérieurs et `rendu/travaux_svg.py` les dessine.
- `generer_maquette()` part du plan futur : les murs sont coupés en tranches horizontales aux hauteurs des allèges et des linteaux, et chaque tranche est montée en volume.
- `generer_tout()` enchaîne toutes les sorties. Une erreur arrête tout.

## Les couches

```
rendu      SVG, tableaux, maquette 3D, textes
   |
modele     Plan (zones, surfaces, cotes), contrôles, travaux, relevé
   |
donnees    lecture et validation des JSON, axes, segments
```

Un module n'importe que sa couche et celles du dessous. `tests/test_couches.py` le vérifie, avec trois règles de plus : `donnees` n'importe pas shapely, la maquette 3D n'importe pas le dessin 2D, aucun import n'est relatif.

Au-dessus des couches, les points d'entrée ne font que les appeler : `cli.py`, `generation.py`, `export.py` et `projet.py`.

| Module | Rôle |
|---|---|
| `cli.py` | lecture des arguments, rien d'autre |
| `projet.py` | les dossiers d'un logement. Le seul module qui connaît l'arborescence ; les couches reçoivent leurs chemins en argument |
| `generation.py` | une fonction par commande |
| `export.py` | SVG vers PNG et PDF avec Edge sans fenêtre, à l'échelle ; dossier de devis |
| `donnees/chargement.py` | `charger()` : lecture d'un JSON, héritage par `base`, contrôle des clés et des `id` |
| `donnees/axes.py` | repère du dessin, coordonnées nommées converties en px, positions presque alignées |
| `donnees/segments.py` | décodage d'un segment de mur : le seul endroit qui connaît la position de ses champs facultatifs |
| `donnees/logement.py` | lecture de `logement.json` |
| `modele/plan.py` | `Plan` et ses enregistrements (`Mur`, `Battant`, `Fenetre`...), surfaces, cotes, passages |
| `modele/controles.py` | les lignes `ATTENTION` |
| `modele/travaux.py` | comparaison des murs et des portes des deux plans |
| `modele/releve.py` | relevé laser comparé au dessin |
| `rendu/svg.py` | couleurs, traits, page, et un élément SVG par objet |
| `rendu/plan_svg.py`, `rendu/travaux_svg.py` | assemblage des deux sortes de plans, vues, fichier d'infos |
| `rendu/tableaux.py`, `rendu/habillage.py` | tableaux ; légende, échelle, rose des vents, cartouche |
| `rendu/grille.py`, `rendu/terrasse.py`, `rendu/garage.py` | un calque chacun |
| `rendu/fiche_releve.py`, `rendu/notice.py` | fiche de relevé ; pages de texte du dossier de devis |
| `rendu/maquette.py` | maquette 3D : murs, sols, menuiseries, revêtements, matériaux, écriture OBJ et MTL |
| `rendu/formes.py`, `rendu/volumes.py` | formes des meubles (champ `forme`) ; volumes de base |

La grille, la terrasse, le garage, les tableaux, les cotes des cloisons et le cartouche ont chacun une fonction `<nom>_layer(...) -> str` ; les autres calques sont assemblés dans `ecrire_svg`. Il n'y a ni registre ni greffon.

## Unités

Les JSON sont en mètres. `charger()` convertit une fois en px du dessin, et le code travaille ensuite en px. Les surfaces n'en dépendent pas : l'aire est divisée par le carré de l'échelle.

## Tests

- `.github/workflows/tests.yml` lance ruff et les tests sur GitHub, sous Windows et sous Linux, à chaque push sur `main` et à chaque pull request.
- `tests/test_exemple.py` régénère les SVG, les infos, la maquette et la fiche de l'exemple, et les compare à ceux de `exemple/plans/`, avec la première ligne qui diffère. Les PNG ne sont pas comparés.
- Les autres tests portent sur un module, avec des formes simples ou les données de l'exemple.
- L'exemple n'utilise pas toutes les clés. Les messages `ATTENTION` et les formes 3D se testent donc dans une pièce d'essai (`piece_d_essai` de `tests/depot.py`) : `tests/test_controles.py` donne pour un message un cas qui le produit et des cas voisins sans message, `tests/test_formes.py` construit chaque forme de `FORMES` et échoue si une nouvelle forme n'a pas d'essai.
- `tests/test_formes.py` vérifie pour chaque forme l'encombrement, que les matériaux existent et que les volumes sont fermés. Le détail de chaque forme (nombre de coussins, de poignées ou de touches, hauteurs tirées des constantes, saisies refusées) se teste sur les mêmes essais dans `tests/test_formes_lits_et_sieges.py`, `tests/test_formes_rangements.py` et `tests/test_formes_cuisine.py`. Ces tests ne jugent pas l'allure : après un changement voulu d'une forme, la regarder dans un logiciel 3D.
- Le reste de la maquette se teste dans la même pièce d'essai, montée en entier par `maquette_d_essai` (`tests/depot.py`) : `tests/test_maquette_ouvertures.py` (fenêtres, portes, bandes vitrées, plinthes, seuils, coffres de volets), `tests/test_maquette_appareils.py` (plafond, luminaires, conduits, bouches, plaques électriques) et `tests/test_maquette_revetements.py` (revêtements muraux, murs coupés, poutres, fichiers OBJ et MTL).
- Les calculs du plan 2D se testent aussi dans la pièce d'essai : `tests/test_emprises.py` (coffres de volets, vantaux, poutres), `tests/test_cotes_calculees.py` (passages, couloirs, profondeur, cotes intérieures), `tests/test_electricite.py`, `tests/test_plomberie.py`, `tests/test_tableaux.py`, `tests/test_terrasse.py`, `tests/test_garage.py` et `tests/test_numerotation.py` (numéros repris d'un plan à l'autre, pastilles). `calque_dessine` (`tests/depot.py`) rend un calque du SVG écrit, pour vérifier ce qui y est dessiné ou masqué.
- Le relevé laser se teste avec des mesures inventées : `tests/test_cotes_relevees.py` (longueurs confirmées, couleurs des tableaux) et `tests/test_ecarts_releve.py` (commande `ecarts`). `tests/test_generation.py` teste les commandes sur l'exemple, complété d'une terrasse et d'un box : ordre des calques, vues, hauteur des pages, arrêts du programme.

## Décisions écartées

- Modèle interne en mètres : une refonte large sans gain constaté.
- PNG sans Edge : attend un besoin hors Windows. Les SVG, les surfaces et la maquette marchent partout.
- Segments de mur en objets nommés dans le JSON : un seul décodeur des listes suffit.
- glTF à la place de l'OBJ : l'OBJ s'écrit en texte sans dépendance et se compare dans les tests.
- Outil de contrôle des couches : un test court fait le même travail.
- Commande installée (`plan-logement.exe`) : `python -m plan_logement` suffit, une seule façon de lancer.
- Lecture du SVG par expression régulière (`taille_page`, `appliquer_vue`) : gardée, car le même paquet écrit ce texte, et le programme s'arrête s'il ne le retrouve pas.
- Total attendu dans le JSON du plan : un garde-fou rangé avec les données qu'il contrôle se modifie avec elles. Il est dans `logement.json`.
- Objet rattaché à un numéro de mur (`"C3"`, distance depuis un bout) : change le format et demande la géométrie de chaque mur. Les axes nommés font déjà suivre un mur droit, et les contrôles signalent une partie de ce qui ne suit pas.
- Contrôle de la façon d'écrire les coordonnées d'un objet collé : il demande un jugement, et les contrôles de taille et d'écart signalent déjà les conséquences.
- Cache de `Plan.zones()` : la génération est rapide, un cache serait un état de plus.
- Limite de longueur de ligne : il n'y en a pas, une donnée et son commentaire restent sur une ligne.
- Dimensions des formes 3D (épaisseur d'un dossier, d'un pied de table) dans le JSON : ce sont des constantes du code, supposées. Ce qui varie d'un logement à l'autre est dans le JSON, couleurs comprises.
