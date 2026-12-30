# Produire des images 3D du logement

Priority: P3
Checked: 2026-12-30

## Contexte
La commande `maquette` écrit la maquette 3D (`plans/futur.obj` et `plans/futur.mtl`), mais l'outil n'en fait aucune image : il faut l'ouvrir dans Blender et régler soi-même la caméra et la lumière. Un script de rendu fourni avec l'outil donnerait des images sans ce travail.

La maquette est déjà prévue pour un script de rendu extérieur : voir l'en-tête de `src/plan_logement/rendu/maquette.py`. Certains objets y sont écrits deux fois, à l'état fermé et à l'état ouvert, et c'est au script de choisir.

Aucun besoin constaté pour l'instant : à commencer quand quelqu'un veut ces images pour son logement.

## Terminé quand
- [ ] Les vues, le nord et les réglages de lumière se lisent dans un fichier de données du logement, décrit dans `docs/donnees.md` ; le script n'en contient aucun.
- [ ] Le script produit une vue d'ensemble et une vue intérieure du logement de `exemple/`.
- [ ] Une page de `docs/` explique l'installation de Blender et la commande, essayée à la lettre.
- [ ] Le code et les images ne contiennent rien d'un vrai logement.

## Notes
- Dépendances : [tester les formes 3D](../tech/tester-controles-et-formes-3d.md) d'abord, car les images montrent ces formes.
- Risques et inconnues : gros travail. Le Python de Blender n'a pas le paquet `plan_logement` : le script ne peut que lire des fichiers. Vérifier la licence de toute texture avant de l'ajouter.
- Issues et PR liées : aucune.

## Journal
- 2026-12-30 : sujet créé. Rien n'est commencé.
