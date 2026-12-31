# Refuser un id en double dans l'électricité et les arrivées d'eau

Priority: P3
Checked: 2026-12-31

## Contexte
Le chargement arrête le programme quand deux objets ont le même id (`verifier`, `src/plan_logement/donnees/chargement.py`), mais seulement pour les clés de `CLES_AVEC_ID`, dont les entrées sont des objets avec une clé `id`. Les clés dont les entrées sont des listes n'y sont pas : `electricite`, `luminaires_fixes`, `arrivees_eau`, `evacuations`, `bouches`.

Pour le reproduire : deux prises de même id, ou deux arrivées d'eau de même id. Attendu : le programme s'arrête et nomme l'id et le fichier. Obtenu : le plan se charge, et le SVG a deux éléments de même id. Avec deux interrupteurs ou deux lampes de même id, la clé `commandes` ne dit plus lequel est relié.

L'id est à la 2e place dans `electricite`, à la 1re dans les autres listes (voir `docs/donnees.md`).

## Terminé quand
- [ ] Un id en double dans chacune de ces listes arrête le programme avec le message actuel, un cas de test par clé.
- [ ] Le même id dans deux clés différentes est refusé ou permis de façon explicite, et `docs/donnees.md` le dit.
- [ ] `exemple/plans/` ne change pas.

## Notes
- Dépendances : aucune.
- Risques et inconnues : un logement existant peut avoir le même id dans deux listes différentes ; regarder d'abord les ids du SVG (`electricite_...`, `arrivee_eau_...`), qui portent un préfixe par clé.
- Issues et PR liées : aucune.

## Journal
- 2026-12-31 : trouvé en écrivant les tests de l'électricité et de la plomberie. Vu dans le code et observé pour `electricite` et `arrivees_eau`, lu seulement dans le code pour les trois autres.
