# Fiche de relevé au mètre laser : plan actuel

Généré par la commande `releve`. Mesurer chaque mur de face intérieure à face intérieure (la longueur que donne le laser dans la pièce), à hauteur de poitrine, et noter la valeur en mètres. Les numéros des murs du contour (E1 à E5) et des cloisons (C) sont ceux affichés sur `plans/actuel.png`.

## Murs du contour

| N° | Côté du plan | Dessiné (m) | Mesuré (m) | Écart (m) |
| -- | ------------ | ----------- | ---------- | --------- |
| E1 | haut | 9,80 | | |
| E2 | droite | 6,36 | | |
| E3 | bas (oblique) | 2,04 | | |
| E4 | bas | 8,36 | | |
| E5 | gauche | 7,80 | | |

## Cloisons (de face à face)

| N° | Dessiné (m) | Mesuré (m) | Écart (m) |
| -- | ----------- | ---------- | --------- |
| C1 | 7,80 | | |
| C2 | 3,86 | | |
| C3 | 3,86 | | |
| C4 | 3,36 | | |
| C5 | 2,86 | | |

## Cotes affichées sur le plan

Chaque cote va d'une face de mur à l'autre, dans la pièce citée.

| Pièce | Sens sur le plan | Dessinée (m) | Mesurée (m) | Écart (m) |
| ----- | ---------------- | ------------ | ----------- | --------- |
| Séjour | horizontale | 5,87 | | |
| Chambre | horizontale | 3,87 | | |
| Séjour | verticale | 7,80 | | |

## Épaisseurs

| Élément | Supposé (m) | Mesuré (m) |
| ------- | ----------- | ---------- |
| Mur extérieur ou mur en béton | 0,20 | |
| Cloison | 0,07 | |

## Fenêtres et portes

Numéros F (fenêtre) et D (porte) affichés sur `plans/actuel.png`.

| Désignation | Largeur dessinée (m) | Largeur mesurée (m) | Hauteur mesurée (m) | Ouverture dessinée | Ouverture relevée (charnière, vers où) |
| ----------- | -------------------- | ------------------- | ------------------- | ------------------ | -------------------------------------- |
| F1 Fenêtre, haut | 1,20 | | | 1 vantail + fixe, intérieur | |
| F2 Fenêtre, haut | 1,20 | | | inconnue | |
| F3 Fenêtre, droite | 1,40 | | | 1 vantail + fixe, intérieur | |
| F4 Fenêtre, bas (oblique) | 0,99 | | | 1 vantail, intérieur | |
| F5 Fenêtre, gauche | 1,20 | | | inconnue | |
| D1 Porte d'entrée, bas | 0,90 | | | vers le haut | |
| D2 Porte-fenêtre, bas | 1,60 | | | 2 vantaux, vers le haut | |
| D3 Porte cuisine | 0,80 | | | vers le haut | |
| D4 Porte chambre | 0,80 | | | vers la droite | |
| D5 Porte salle de bain | 0,73 | | | vers la droite | |
| D6 Porte bureau | 0,80 | | | vers la droite | |

## Contrôle d'échelle

Si les longueurs mesurées sont toutes plus petites, ou toutes plus grandes, que les longueurs dessinées et dans le même rapport, l'échelle du dessin est fausse : corriger les coordonnées du JSON dans ce rapport.
