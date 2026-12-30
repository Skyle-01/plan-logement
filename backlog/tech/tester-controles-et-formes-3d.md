# Tester les contrôles et les formes 3D

Priority: P2
Checked: 2026-12-30

## Contexte
Les tests du dépôt passent même si l'on casse une forme 3D ou la plupart des contrôles, car ils n'exécutent pas ce code. Mesuré le 2026-12-30 avec `coverage` sur toute la suite (254 tests) :

- `src/plan_logement/rendu/formes.py` : 30 % des lignes exécutées. Aucune des 23 formes du dictionnaire `FORMES` n'est construite par un test. `exemple/donnees/` n'utilise pas le champ `forme`. Seules des fonctions internes sont testées, dans `tests/test_maquette.py` (`elements_de_rangee`, par exemple).
- `src/plan_logement/modele/controles.py` : 72 % des lignes exécutées. 15 des 19 messages `ATTENTION` ne sont jamais produits.

Les 15 messages sans test :

- `murs_quittes` : symbole électrique loin d'un mur, radiateur loin d'un mur ;
- `ecarts_et_tailles` : petit écart avec un mur, petit écart entre deux objets, taille nominale non tenue ;
- `coffres_sur_objets` : coffre de volet sur un mur, coffre de volet sur un objet ;
- `poutres_sur_objets` : poutre sur un objet ;
- `controles` : montant de porte loin d'un mur, plan de travail dans un mur, équipement dans un mur, deux équipements qui se chevauchent, dégagement bloqué, largeur de couloir acceptée à revalider, bout de couloir hors d'un obstacle.

`docs/architecture.md` (section « Tests ») signale déjà ce manque.

## Terminé quand
- [ ] Chaque message `ATTENTION` de `controles.py` a un test qui le produit et un cas voisin où il n'apparaît pas.
- [ ] Un test construit chacune des formes de `FORMES` et vérifie au moins que ses sommets restent dans l'emprise et la hauteur attendues. Il parcourt `FORMES`, pour qu'une nouvelle forme sans données de test le fasse échouer.
- [ ] Une nouvelle mesure de couverture ne montre plus aucune forme ni aucun message jamais exécuté.
- [ ] Le dernier point de la section « Tests » de `docs/architecture.md` est mis à jour.

## Notes
- Dépendances : aucune.
- Risques et inconnues : certaines formes dépassent exprès du polygone de l'objet (couette, corniche, poignées, portes ouvertes) : la tolérance se choisit forme par forme. Les données de test sont inventées, jamais reprises d'un vrai logement.
- Issues et PR liées : aucune.

## Journal
- 2026-12-30 : sujet créé après la mesure de couverture. Rien n'est commencé.
