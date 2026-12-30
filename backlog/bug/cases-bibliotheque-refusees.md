# Dessiner juste une case qui finit au bord d'une bibliothèque

Priority: P2
Checked: 2026-12-30

## Contexte
Une bibliothèque de forme `bibliotheque` avec le champ `cases` est parfois refusée, ou dessinée avec une planche de bord trop mince, alors que ses cases remplissent exactement sa largeur.

Pour le reproduire : dans la pièce d'essai de `tests/depot.py`, un meuble de 1,64 x 0,40 m posé en x = 1,0 m, avec `"hauteur_m": 1.0` et `"cases": [[0, 1.64, 0.3, 1.0]]`.

- Attendu : le meuble est dessiné.
- Obtenu : le programme s'arrête avec « la case 0 sort du meuble (0 a 1.640 m de large, ...) ».

Cause mesurée : `resoudre` (`src/plan_logement/donnees/axes.py`) arrondit les coordonnées à 0,0001 px, donc la largeur relue s'écarte de celle du JSON de quelques millionièmes de mètre (0,000004 m au plus dans les essais). `ouvertures_cases` (`src/plan_logement/rendu/formes.py`) ne tolère que 0,000001 m. Sur 93 essais (31 largeurs de 0,80 à 2,00 m, tous les 4 cm, avec x = 0,5, 1,0 et 1,37 m), 26 sont refusés.

La même tolérance sert, dans la même fonction, à reconnaître le bord du meuble (`recul`). Quand la largeur relue est un peu trop grande, la case est acceptée mais la planche du bord n'a que la moitié de son épaisseur, sans aucun message : 12 des 93 essais.

## Terminé quand
- [ ] Un test construit des bibliothèques à cases de plusieurs largeurs et positions, dont 1,64 m en x = 1,0 m, sans arrêt. Il échoue avant la correction.
- [ ] Le même test vérifie que la planche du bord a son épaisseur entière.
- [ ] Une case qui dépasse du meuble de 1 mm arrête toujours le programme.

## Notes
- Dépendances : aucune.
- Risques et inconnues : `exemple/plans/` doit rester identique.
- Issues et PR liées : aucune.

## Journal
- 2026-12-30 : trouvé en écrivant les tests des formes 3D. Cause mesurée, rien n'est corrigé.
