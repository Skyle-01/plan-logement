# Backlog

Un fichier Markdown par sujet ouvert, dans `bug/`, `feat/` ou `tech/`. Pas de numéro : un sujet porte le nom de son fichier, une courte description en minuscules avec des tirets. Un sujet est ouvert tant que son fichier existe. Le clore, c'est supprimer le fichier et sa ligne dans l'index ; git garde l'historique.

Sous le titre, deux champs d'une ligne : `Priority: P1|P2|P3` (P1 passe en premier) et `Checked: AAAA-MM-JJ`, le jour de la dernière vérification dans le code. Chaque sujet a une ligne dans l'index, avec la même priorité.

Le dépôt est public : aucun sujet ne cite un vrai logement (voir les règles de `CLAUDE.md`).

## Modèle

```markdown
# <Le but, à l'infinitif>

Priority: P2
Checked: AAAA-MM-JJ

## Contexte
Pourquoi c'est utile, où c'est dans le code (chemins, fonctions, commandes, liens), ce qui est déjà connu.
Pour un bug : les étapes pour le reproduire, le résultat attendu, le résultat obtenu.

## Terminé quand
- [ ] <résultat vérifiable : quelque chose à lancer ou à lire>

## Notes
- Dépendances :
- Risques et inconnues :
- Issues et PR liées :

## Journal
- AAAA-MM-JJ : <ce qui a été essayé, trouvé ou décidé, et l'étape suivante>
```

## Index

| Type | Priorité | Sujet |
| ---- | -------- | ----- |
| tech | P2 | [Lancer les tests sur GitHub, sous Windows et Linux](tech/tests-automatiques-github.md) |
| bug | P3 | [Refuser un id en double dans l'électricité et les arrivées d'eau](bug/id-en-double-electricite-et-eau.md) |
| bug | P3 | [Ne pas compter comme une traversée un tuyau qui s'arrête sur la face d'un mur](bug/traversee-au-contact-d-un-mur.md) |
| bug | P3 | [Ne pas compter le bout d'un mur en béton qui dépasse d'une cloison](bug/longueur-d-un-mur-en-beton-contre-une-cloison.md) |
| bug | P3 | [Refuser un numéro inconnu ou une mesure en double dans le relevé laser](bug/releve-numero-inconnu-ou-mesure-en-double.md) |
| feat | P3 | [Produire des images 3D du logement](feat/images-3d-du-logement.md) |
