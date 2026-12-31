# Ne pas compter le bout d'un mur en béton qui dépasse d'une cloison

Priority: P3
Checked: 2026-12-31

## Contexte
Un mur de `murs_beton` a des bouts carrés : il dépasse de son axe de la moitié de son épaisseur (10 cm pour un mur de 20 cm). S'il finit sur l'axe d'une cloison, plus mince, son bout ressort de l'autre côté. `longueurs_murs` (`src/plan_logement/modele/plan.py`) compte alors ce bout et la cloison dans la longueur, car `partie_libre` va du premier au dernier morceau libre. Le SVG montre le même dépassement.

Pour le reproduire, dans la pièce d'essai de `tests/depot.py` : une cloison de 7 cm en x = 2 et un mur en béton de (2 ; 1,5) à (4 ; 1,5). Attendu : 1,865 m, de la face de la cloison à celle du mur. Obtenu : 2,00 m, sans message.

En faisant partir l'axe du mur à 10 cm de la face de la cloison (x = 2,135), le dessin et la longueur sont justes. `docs/donnees.md` ne le dit pas.

## Terminé quand
- [ ] Le cas ci-dessus donne 1,865 m, ou un `ATTENTION` nomme le mur ; à choisir.
- [ ] `docs/donnees.md` dit comment écrire un mur en béton qui s'arrête contre une cloison.
- [ ] Un test couvre le cas, et `exemple/plans/` ne change pas.

## Notes
- Dépendances : aucune.
- Risques et inconnues : couper le bout du mur à la face de la cloison change aussi le dessin et les surfaces des pièces.
- Issues et PR liées : aucune.

## Journal
- 2026-12-31 : trouvé en écrivant les tests des longueurs de murs, et observé avec trois positions du bout de l'axe.
