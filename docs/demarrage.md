# Le premier plan, pas à pas

Cette page dessine un petit logement de deux pièces, puis un projet de travaux. Elle suppose l'outil installé (voir le [README](../README.md)).

Les commandes sont écrites pour Windows (PowerShell), avec l'outil rangé dans `C:\outils\plan-logement`. Remplacer ce chemin par le bon. Sous Linux ou macOS, le Python est `.venv/bin/python`, et la commande `tout` ne marche pas, car les PNG demandent Edge : utiliser `plan`.

## 1. Créer le dossier du logement

Ce dossier est à part, hors de celui de l'outil. Il contient un dossier `donnees`.

```powershell
mkdir C:\plans\mon-logement\donnees
cd C:\plans\mon-logement
```

## 2. Écrire les murs

Créer le fichier `donnees\actuel.json` :

```json
{
  "epaisseur_cloisons_m": 0.07,
  "contour": [[0, 4], [6, 4], [6, 0], [0, 0]],
  "cloisons": [
    [4, 4, 4, 0, "C1"]
  ],
  "pieces": {
    "sejour": {"nom": "Séjour", "genre": "piece", "point": [2, 2]},
    "chambre": {"nom": "Chambre", "genre": "piece", "point": [5, 2]}
  }
}
```

- Tout est en mètres. x va vers la droite, y vers le haut. Ici, l'origine est le coin en bas à gauche.
- `contour` : les coins des murs extérieurs, dans l'ordre. Un mur s'écrit par son axe, la ligne au milieu de son épaisseur (0,20 m sans autre indication). Entre ses faces intérieures, ce logement fait donc 5,80 x 3,80 m.
- `cloisons` : une cloison par ligne, de `x1, y1` à `x2, y2`, puis son numéro.
- `pieces` : le nom de chaque pièce, et un point à l'intérieur. L'outil trouve seul la zone fermée qui entoure ce point.

Générer :

```powershell
C:\outils\plan-logement\.venv\Scripts\python.exe -I -m plan_logement tout
```

La commande affiche les surfaces : 14,69 m2 pour le séjour, 7,09 m2 pour la chambre, 21,77 m2 au total. Le plan est dans `plans\actuel.png` et `plans\actuel.svg`.

## 3. Ajouter les portes et les fenêtres

Remplacer tout le contenu de `donnees\actuel.json` :

```json
{
  "axes": {
    "x": {"gauche": 0, "droite": 6, "C1": 4},
    "y": {"bas": 0, "haut": 4}
  },
  "epaisseur_cloisons_m": 0.07,
  "contour": [["gauche", "haut"], ["droite", "haut"], ["droite", "bas"], ["gauche", "bas"]],
  "cloisons": [
    ["C1", "haut", "C1", "bas", "C1"]
  ],
  "fenetres": [
    {"numero": "F1", "debut": [1.0, "haut"], "fin": [2.4, "haut"]},
    {"numero": "F2", "debut": ["droite", 3.4], "fin": ["droite", 2.4]}
  ],
  "ouvrants_fenetres": {
    "F1": {"gonds": "debut", "largeur_m": 0.7},
    "F2": {"gonds": "debut", "largeur_m": 0.6}
  },
  "portes_fixes": [
    {"id": "entree", "numero": "D1", "nom": "Porte d'entrée", "debut": [1.2, "bas"], "fin": [2.1, "bas"], "gonds": "debut", "ouvre": "nord"}
  ],
  "portes": [
    {"id": "porte_chambre", "numero": "D2", "charniere": ["C1", 0.4], "autre": ["C1", 1.2], "ouvre": "est"}
  ],
  "tableaux": true,
  "cartouche": {"titre": "Mon logement", "sous_titre": "Plan actuel", "date": "2027", "note": "Premier essai"},
  "pieces": {
    "sejour": {"nom": "Séjour", "genre": "piece", "point": [2, 2]},
    "chambre": {"nom": "Chambre", "genre": "piece", "point": [5, 2]}
  }
}
```

- `axes` donne un nom à une position. Les murs, les portes et les meubles s'écrivent ensuite sur ce nom : pour déplacer la cloison, il suffit de changer la valeur de `C1`.
- `fenetres` et `portes_fixes` sont sur les murs extérieurs, `portes` sur les cloisons.
- `ouvre` dit de quel côté la porte s'ouvre : `nord` est le haut du plan, `est` la droite.
- `tableaux` et `cartouche` ajoutent les tableaux, la légende et le titre sous le plan.

Relancer la commande `tout`. Les surfaces n'ont pas changé.

## 4. Écrire le projet

Créer `donnees\futur.json`. Il ne contient que ce qui change :

```json
{
  "base": "actuel.json",
  "axes": {"x": {"C2": 3.6}},
  "cloisons": [
    ["C2", "haut", "C2", "bas", "C2"]
  ],
  "portes": [
    {"id": "porte_chambre", "numero": "D3", "charniere": ["C2", 2.2], "autre": ["C2", 3.0], "ouvre": "est"}
  ],
  "mobilier": [
    {"id": "lit", "etiquette": "lit", "dimensions": "140 x 190", "hauteur_m": 0.5, "polygone": [["droite-2.0", "bas+0.1"], ["droite-0.1", "bas+0.1"], ["droite-0.1", "bas+1.5"], ["droite-2.0", "bas+1.5"]]}
  ],
  "cartouche": {"titre": "Mon logement", "sous_titre": "Plan futur", "date": "2027", "note": "Premier essai"}
}
```

- Une cloison déplacée est un nouveau mur : elle prend un nouveau numéro, `C2`. La porte aussi.
- `"droite-0.1"` est la face intérieure du mur de droite : son axe, moins la moitié de ses 20 cm.

Relancer `tout`. Il y a deux nouveaux plans : `plans\futur.png` (13,17 m2 pour le séjour, 8,61 m2 pour la chambre) et `plans\demolition-construction.png`, avec `C1` en jaune (à démolir) et `C2` en vert (à créer).

## 5. Lire les avertissements

Dans `futur.json`, remplacer `"C2": 3.6` par `"C2": 4.2` et relancer. La commande écrit :

```
ATTENTION : l'equipement lit chevauche un mur
```

Une ligne `ATTENTION` signale un problème sans rien corriger : la cloison entre dans le lit. Remettre `3.6`.

## 6. Aller plus loin

- Obtenir la maquette 3D : ajouter `"hauteur_plafond_m": 2.5` dans `actuel.json`, et dans `futur.json` le bas (`allege_m`) et le haut (`linteau_m`) de chaque ouverture, depuis le sol :

  ```json
  "hauteurs_menuiseries": {
    "F1": {"allege_m": 0.9, "linteau_m": 2.1},
    "F2": {"allege_m": 0.9, "linteau_m": 2.1},
    "D1": {"linteau_m": 2.04},
    "D3": {"linteau_m": 2.04}
  }
  ```

- S'inspirer de `exemple\donnees\`, qui utilise plus de clés : cuisine, salle de bain, électricité, vues.
- Consulter toutes les clés dans [donnees.md](donnees.md).
- Contrôler le dessin avec un mètre laser : la commande `releve` écrit la fiche à remplir.
