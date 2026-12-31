# Backlog

Un fichier Markdown par sujet ouvert, dans `bug/`, `feat/` ou `tech/`. Pas de numéro : un sujet porte le nom de son fichier, une courte description en minuscules avec des tirets. Un sujet est ouvert tant que son fichier existe. Le clore, c'est supprimer le fichier et sa ligne dans l'index ; git garde l'historique.

Sous le titre, deux champs d'une ligne : `Priority: P1|P2|P3` (P1 passe en premier) et `Checked: AAAA-MM-JJ`, le jour de la dernière vérification dans le code. Chaque sujet a une ligne dans l'index, avec la même priorité.

Le dépôt est public : aucun sujet ne cite un vrai logement (adresse, nom, mesure, choix d'un occupant).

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
| bug | P2 | [Donner au dessus et au bas d'un dressing l'épaisseur d'une planche](bug/dressing-planches-en-px.md) |
| tech | P2 | [Lancer les tests sur GitHub, sous Windows et Linux](tech/tests-automatiques-github.md) |
| feat | P3 | [Produire des images 3D du logement](feat/images-3d-du-logement.md) |
