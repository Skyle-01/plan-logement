# Donner au dessus et au bas d'un dressing l'épaisseur d'une planche

Priority: P2
Checked: 2026-12-31

## Contexte
Dans `dressing` (`src/plan_logement/rendu/formes.py`), `p = PLANCHE_M * m` est l'épaisseur d'une planche en px (environ 0,54 pour 2 cm). Deux lignes la retirent pourtant à des hauteurs en m : `z_haut_vide = z_corniche - p` et `z_sol_bas, z_plafond_bas = z_socle + p, z_bas - p`.

Pour le reproduire : l'essai `dressing` de `tests/test_formes.py` (2,7 x 0,6 m, 2,4 m de haut).

- Attendu : le dessous du dessus du meuble à 2,28 m (corniche à 2,3 m moins 2 cm), des vêtements et des piles de linge en haut et en bas.
- Obtenu : `z_haut_vide` vaut 1,758 m, le dessus est une dalle de 0,54 m ; `z_plafond_bas` (0,308 m) est sous `z_sol_bas` (0,622 m) ; aucun vêtement ni pile sur la tablette de la penderie ni dans la partie basse (le plus bas des vêtements est à 0,85 m).

Correction essayée dans une copie : remplacer `p` par `PLANCHE_M` dans ces deux lignes. Les tests des formes passent, et deux mutations qui survivent aujourd'hui (piles basses posées 5 cm plus bas, marge au-dessus des piles) font alors échouer `tests/test_formes_rangements.py`.

## Terminé quand
- [ ] Un test de `tests/test_formes_rangements.py` vérifie le dessous du dessus du meuble et la présence de piles dans la partie basse ; il échoue avant la correction.
- [ ] `exemple/plans/` reste identique (l'exemple n'a pas de dressing), et la maquette de l'essai est regardée dans un logiciel 3D.

## Notes
- Dépendances : aucune.
- Risques et inconnues : la maquette de tout logement qui a un dressing change ; à régénérer et committer.
- Issues et PR liées : aucune.

## Journal
- 2026-12-31 : trouvé en écrivant les tests du dressing. Cause lue dans le code et mesurée dans une copie, rien n'est corrigé.
