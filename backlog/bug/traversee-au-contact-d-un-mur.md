# Ne pas compter comme une traversée un tuyau qui s'arrête sur la face d'un mur

Priority: P3
Checked: 2026-12-31

## Contexte
`traversees` (`src/plan_logement/modele/plan.py`) dit qu'un simple contact ne compte pas, mais garde toute longueur strictement positive (`dedans.length > 0`). Les coordonnées et les épaisseurs sont arrondies en px : un tuyau qui finit sur la face d'un mur y entre souvent de quelques dix-millièmes de px.

Pour le reproduire : dans une pièce, une cloison de 7 cm d'axe x = 2 m et un tuyau d'eau qui finit à x = 1,965 m, sur sa face. Attendu : aucune traversée. Obtenu : une traversée, donc une marque sur le plan et l'entrée « Traversée de mur (calculée) » dans la légende. Même résultat avec une cloison de 10 cm et un tuyau qui finit à x = 1,95 m.

`tests/test_plomberie.py` a un test de ce contact (cloison de 10 cm d'axe x = 2,5 m, tuyau qui finit à 2,45 m) : il passe seulement parce que l'arrondi tombe du bon côté à cet endroit. Le remplacer par le test paramétré ci-dessous.

Le module a déjà une tolérance pour ce cas, `TOLERANCE_PX`.

## Terminé quand
- [ ] Un test paramétré de `tests/test_plomberie.py` donne aucune traversée pour les deux cas ci-dessus et pour l'autre face ; il échoue sans la correction.
- [ ] Un tuyau qui traverse vraiment une cloison est toujours compté, et `exemple/plans/` ne change pas.

## Notes
- Dépendances : aucune.
- Risques et inconnues : aucun connu.
- Issues et PR liées : aucune.

## Journal
- 2026-12-31 : trouvé en écrivant les tests de la plomberie, et reproduit.
