# Refuser un numéro inconnu ou une mesure en double dans le relevé laser

Priority: P3
Checked: 2026-12-31

## Contexte
`releve_des_tableaux` (`src/plan_logement/modele/releve.py`) lit `donnees/releve-actuel.json` sans vérifier deux choses :
- un numéro de mur de `troncons`, `le_long` ou `non_mesurables` qui n'est pas dans le plan actuel est ignoré sans message : une faute de frappe laisse le mur en rouge, sans dire pourquoi. Un `id` de `menuiseries` qui n'est pas le numéro d'une fenêtre ou d'une porte est ignoré de la même façon ;
- deux entrées de même `id` dans `mesures` ou `menuiseries` sont acceptées, et la dernière l'emporte : la somme d'un mur coupé peut prendre la mauvaise mesure.

Pour le reproduire : un relevé avec un tronçon `E99`, ou deux mesures `a` de longueurs différentes. Attendu : le programme s'arrête et nomme le numéro ou l'`id`. Obtenu : aucun message.

`verifier_numeros_connus` et `verifier_uniques` (`src/plan_logement/modele/plan.py`) font déjà ces contrôles pour d'autres clés.

## Terminé quand
- [ ] Un numéro de mur inconnu dans chacune des trois clés, ou dans `menuiseries`, arrête le programme en nommant la clé et le numéro, un cas de test par clé.
- [ ] Un `id` en double dans `mesures` et dans `menuiseries` arrête le programme en le nommant.
- [ ] `docs/donnees.md` dit que ces cas sont refusés.

## Notes
- Dépendances : aucune.
- Risques et inconnues : le relevé est fait sur le plan actuel, donc les numéros se vérifient sur ce plan, pas sur le futur.
- Issues et PR liées : aucune.

## Journal
- 2026-12-31 : trouvé en écrivant les tests du relevé laser, et observé pour les trois clés de murs et les deux listes.
