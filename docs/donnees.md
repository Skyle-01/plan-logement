# Données : le format des fichiers

Ce document décrit tout ce que le générateur lit et ce qu'il écrit. Il est la référence du format. Pour un premier plan pas à pas, lire d'abord [demarrage.md](demarrage.md). La structure du code est dans [architecture.md](architecture.md).

Dans ce document, `<py>` est le Python du venv où l'outil est installé. `-I` est l'option « mode isolé » de Python : il n'importe rien du dossier courant.

## Entrées et sorties

Un logement est un dossier. Les commandes se lancent depuis ce dossier : elles lisent `donnees/` et `sources/` et écrivent dans `plans/`. Lancée depuis un dossier sans `donnees/`, une commande s'arrête avec un message.

| Entrée | Rôle |
|---|---|
| `donnees/actuel.json` | le plan actuel : l'existant. Obligatoire |
| `donnees/futur.json` | le projet. Reprend `actuel.json` par sa clé `base`. Facultatif : sans lui, `tout` ne produit que le plan actuel et sa fiche de relevé, et les commandes `travaux` et `maquette` s'arrêtent en nommant le fichier |
| `donnees/logement.json` | ce qui n'appartient pas à un seul plan : total attendu, vue imprimée en PDF, dossier de devis (voir « Le fichier logement.json »). Facultatif |
| `donnees/releve-actuel.json` | les mesures au mètre laser du plan actuel (voir « Le relevé laser »). Facultatif |
| `donnees/textures/` | les images des papiers peints et crédences de la maquette 3D (clé `revetements_muraux`). Facultatif |
| `sources/` | le scan d'un plan d'origine, nommé par la clé `scan` de `actuel.json`. Jamais modifié, embarqué dans le calque `reference` des SVG des plans actuel et futur. Facultatif |

| Sortie de `<py> -I -m plan_logement tout` | Contenu |
|---|---|
| `plans/<plan>.svg` | le plan, à ouvrir dans un navigateur ou dans Inkscape |
| `plans/<plan>.png`, `plans/<plan>-filigrane.png` | le même plan, sans et avec le scan en filigrane (le second seulement avec un scan) |
| `plans/<plan>-<vue>.png` | une image par vue de la clé `vues` |
| `plans/<plan>-infos.json` | surfaces, fenêtres et contour |
| `plans/<plan>.pdf` | la vue de la clé `vue_pdf` de `logement.json`, en A3 paysage et à l'échelle |
| `plans/demolition-construction.svg` et `.png` | les murs à démolir, à créer et à conserver |
| `plans/futur.obj` et `plans/futur.mtl` | la maquette 3D du plan futur |
| `plans/actuel-releve.md` | une fiche des longueurs à mesurer au laser |
| `plans/dossier-devis.pdf` | des textes et des plans réunis en un PDF (clé `dossier` de `logement.json`) |

Tout le contenu de `plans/` se régénère. Une retouche faite à la main dans Inkscape n'existe que dans le SVG : elle est perdue à la génération suivante si elle n'est pas reportée dans le JSON.

## Le logement d'exemple

`exemple/` est un logement fictif de 10 x 8 m, avec un plan actuel et un plan futur. Il n'a ni scan, ni compteur, ni bouches d'aération. Il n'a pas non plus de relevé laser ni de dossier de devis : les commandes `ecarts` et `dossier` s'y arrêtent avec un message. `tests/test_exemple.py` régénère ses fichiers et les compare à ceux de `exemple/plans/`.

## Repère, unités et axes

- Les JSON sont en mètres. x va vers la droite du plan, y vers le haut. L'origine est au choix de l'auteur du JSON ; le coin en bas à gauche du logement est pratique.
- Les mots-clés des JSON (`ouvre`, `direction`) disent `nord` pour le haut du plan, `sud` pour le bas, `est` pour la droite et `ouest` pour la gauche. Le nord réel est la clé `nord` du cartouche : les textes écrits sur les plans disent donc « haut », « bas », « gauche », « droite ».
- La clé `axes` vaut `{"x": {nom: m}, "y": {nom: m}}`. Un axe est une position nommée : le numéro d'un mur (`"C1": 6.0`) ou un nom court (`"gauche": 0.0`).
- Un nombre s'écrit avec un point (`2.5`), jamais une virgule. Le nom d'un axe n'a que des lettres, des chiffres et `_`. Les fichiers sont en UTF-8, sans BOM.
- Une coordonnée est un nombre (mètres) ou un texte : `"C1"`, `"C1+0.035"`, `"C1-0.035"` (axe et décalage en mètres). x se lit dans `axes.x`, y dans `axes.y`. Un axe inconnu arrête le programme.
- Un mur s'écrit par son axe. Ses faces sont à la moitié de son épaisseur : ±0,035 pour une cloison de 0,07 m, ±0,1 pour un mur extérieur de 0,20 m.
- Un objet posé contre un mur droit s'écrit sur l'axe de ce mur (`"C1-0.035"`) : déplacer le mur déplace l'objet. Sa position le long du mur reste un nombre. Un objet contre un mur en biais s'écrit en nombres : il ne suit pas. Un `ATTENTION` le signale s'il chevauche le mur, ou s'en trouve à moins de 5 cm sans le toucher ; au-delà, seuls les radiateurs et les symboles électriques sont signalés.
- Un bout de mur écrit comme un nombre est une coordonnée libre. Un message avertit quand deux positions sont distinctes mais à moins de 5 cm : c'est souvent une erreur de saisie.
- Écrire les coordonnées à 0,1 mm près : au millimètre, deux objets collés peuvent se chevaucher un peu.
- En interne le code travaille en px du dessin : `px = 37 + 27,111 x m` en x et `px = 180,5 - 27,111 y m` en y. Quelques clés de mise en page (`decalages_pastilles`, `dx` et `dy` d'un mur) sont dans cette unité.
- Le calque `grille`, masqué dans chaque SVG, trace un trait par mètre entier depuis l'origine, sur toute l'étendue du logement : l'afficher dans Inkscape pour comparer le dessin au scan.

## Héritage entre plans

`futur.json` porte `"base": "actuel.json"`.

- Une clé du futur remplace celle de la base en entier, que ce soit une liste (`cloisons`) ou un objet (`pieces`, `cartouche`) : elle redonne tout, pas seulement ce qui change.
- Une clé absente du futur est reprise de la base. Pour ne rien reprendre, le futur écrit une liste vide (`"mobilier": []`).
- Les `axes` font exception : ils se complètent. Le futur ajoute ses axes et ne redéfinit aucun axe de la base, sinon le programme s'arrête.
- La clé `fixes` de la base nomme les clés que le futur n'a pas le droit de redéfinir : ce qui ne bouge pas, comme les murs extérieurs et les fenêtres d'une copropriété.

## Déplacer un mur du plan futur

1. Un mur créé par le futur : changer la valeur de son axe dans `axes`. Les coordonnées écrites sur cet axe suivent.
2. Un mur hérité de l'actuel : il n'est plus conservé s'il bouge. Lui donner un nouveau numéro et un nouvel axe dans `futur.json`, puis renommer l'axe dans les coordonnées qui visaient l'ancien mur.
3. Régénérer, lire les `ATTENTION`, puis regarder le plan : un meuble laissé à plus de 5 cm d'un mur déplacé n'est pas signalé.

## Clés d'un JSON de plan

Quatre clés sont obligatoires : `epaisseur_cloisons_m`, `contour`, `cloisons` et `pieces`. Elles peuvent venir de la base. Toutes les autres sont facultatives.

Un JSON mal formé (une virgule en trop, par exemple), une `base` introuvable, une clé de premier niveau inconnue, une clé obligatoire absente, un `id` en double ou un mur mal écrit arrêtent le programme avec un message. À l'intérieur d'un objet, le contrôle est moins complet : un champ facultatif mal orthographié est ignoré sans message, et un champ obligatoire absent affiche une erreur Python.

Dans les tableaux, un `?` marque un champ facultatif.

### Murs et pièces

| Clé | Forme | Sens |
|---|---|---|
| `axes` | `{"x": {nom: m}, "y": {nom: m}}` | positions nommées (voir plus haut) |
| `epaisseur_murs_m` | nombre | épaisseur des murs du contour, des murs en béton intérieurs et des poutres ; 0,20 sans elle |
| `matiere_murs` | texte | matière des murs du contour et des murs de `murs_beton`, écrite dans la légende et la fiche de relevé, et dans le tableau des murs pour ceux du contour ; `béton` sans elle. Exemple : `"brique"` |
| `epaisseur_cloisons_m` | nombre | épaisseur des cloisons. Obligatoire |
| `epaisseur_verrieres_m` | nombre | épaisseur des verrières. À donner dès que le plan a des `verrieres` : sans elle, elles ne ferment aucune pièce |
| `hauteur_plafond_m` | nombre | hauteur sous plafond, lue par la maquette 3D et le contrôle des poutres. Sans elle, `maquette` s'arrête, `tout` saute la maquette, et un plan qui a des `poutres` s'arrête |
| `contour` | liste de points `[x, y]` | l'axe des murs extérieurs, dans l'ordre, sans répéter le premier point. Chaque point est un coin : un point au milieu d'un mur droit arrête le programme. Obligatoire |
| `murs_beton` | `[x1, y1, x2, y2]`, plus `numero`, plus `dx, dy` | murs porteurs intérieurs, hachurés, de l'épaisseur `epaisseur_murs_m`. Les champs en plus sont ceux d'une cloison. Le mur dépasse chaque bout de son axe de la moitié de son épaisseur. Contre un autre mur en béton, finir l'axe sur l'axe de ce mur. Contre une cloison, plus mince, finir l'axe à une demi-épaisseur de sa face (10 cm pour un mur de 20 cm) : plus loin, le bout ressort derrière la cloison, la longueur du mur est trop grande et un `ATTENTION` le signale |
| `cloisons` | `[x1, y1, x2, y2]`, plus `numero`, plus `dx, dy`, plus `epaisseur_m` | cloisons. Les champs en plus s'ajoutent dans cet ordre. `numero` : `"C1"`... ; `dx, dy`, toujours les deux, déplacent la pastille du numéro (px du dessin) ; `epaisseur_m` donne une épaisseur propre et suit `dx, dy` (écrire `0, 0` pour ne rien déplacer). Obligatoire, même vide |
| `colonne` | segments `[x1, y1, x2, y2]` | cloisons fixes autour d'un passage de tuyau, sans numéro |
| `verrieres` | `[x1, y1, x2, y2, numero]` | cloisons vitrées, d'épaisseur `epaisseur_verrieres_m` |
| `faux_murs` | `[x1, y1, x2, y2, "plein" ou "tirets", numero?, libelle?]` | séparations sans épaisseur qui découpent les pièces. `tirets` : un passage libre entre deux zones, sans numéro. `plein` : une séparation numérotée `P1`... Le libellé est écrit au-dessus du trait |
| `limites_ouvertes` | segments `[x1, y1, x2, y2]` | traits fins qui ferment une zone sans être un mur |
| `poutres` | `[{"debut": [x, y], "fin": [x, y], "retombee_m"}]` | poutres sous le plafond, de l'épaisseur `epaisseur_murs_m`. Pas dessinées en 2D : elles servent à la maquette 3D et à un contrôle, qui signale un objet plus haut que leur dessous |
| `pieces` | `{cle: {nom, genre, point, etiquette?, angle?, inclut?}}` | une pièce est la zone fermée qui contient `point`. `genre` : `piece` ou `couloir`. `etiquette` : où écrire le nom, si `point` ne convient pas. `inclut` : zones hors total comptées dans la pièce. Les murs doivent se toucher, et chaque zone fermée du plan doit contenir le point d'une pièce, ou d'une zone de `zones_hors_total`, et d'une seule : sinon le programme s'arrête. Obligatoire |
| `zones_hors_total` | `{cle: [x, y]}` | zones mesurées mais pas comptées dans le total (un placard technique). Leur clé est écrite dans le tableau des surfaces : `placard` y devient « Placard (hors total) » |
| `regroupements` | `[{"nom", "pieces": [clés de pièces]}]` | sommes de surfaces, écrites dans le tableau des surfaces et le fichier d'infos |
| `fixes` | liste de noms de clés | clés qu'un plan dérivé n'a pas le droit de redéfinir. Seulement dans un plan sans `base` |
| `base` | nom de fichier | héritage (voir plus haut) |

### Fenêtres et portes

| Clé | Forme | Sens |
|---|---|---|
| `fenetres` | `[{"numero", "debut": [x, y], "fin": [x, y]}]` | fenêtres, chacune sur l'axe d'un mur extérieur ou en béton, même oblique. `numero` : `F1`, `F2`... Un bout à plus de 2 cm de l'axe d'un mur est signalé |
| `ouvrants_fenetres` | `{numero: {gonds, largeur_m?}}` | le vantail de chaque fenêtre, qui s'ouvre vers l'intérieur. `gonds` : `debut` ou `fin`, le bout qui porte les gonds. `largeur_m` : largeur du vantail, le reste de la fenêtre est fixe ; sans elle, il prend toute la fenêtre |
| `portes_fixes` | `[{"id", "numero", "nom", "debut": [x, y], "fin": [x, y], "gonds", "ouvre", "vitree"?}]` | portes des murs extérieurs ou en béton. `numero` : `D1`... ; `nom` : texte du tableau des menuiseries ; `gonds` : `debut`, `fin` ou `deux` (deux vantaux) ; `ouvre` : `nord`, `sud`, `est` ou `ouest`, le côté vers lequel la porte s'ouvre ; `vitree` : une porte-fenêtre |
| `portes` | `[{"id", "numero", "charniere": [x, y], "autre": [x, y], "ouvre", "decalage"?}]` | portes des cloisons, avec leur arc. `id` est écrit dans le tableau des menuiseries : `porte_chambre` y devient « Porte chambre ». `charniere` et `autre` : les deux bouts de l'ouverture, sur l'axe du mur. `ouvre` s'écarte du mur, sinon le programme s'arrête : `nord` ou `sud` dans un mur horizontal, `est` ou `ouest` dans un mur vertical. `decalage` : `[dx, dy]`, déplace la pastille (px du dessin) |
| `portes_coulissantes` | `[{"id", "numero", "debut": [x, y], "fin": [x, y], "decalage"?}]` | portes à galandage : le vantail rentre dans le mur du côté de `debut`. `id` est écrit dans le tableau des menuiseries, comme pour `portes` |
| `coffres_volets` | `{menuiseries, saillie_m, hauteur_m, debord_m, debords_m?}` | coffres de volets roulants à l'intérieur, au-dessus des ouvertures de la liste `menuiseries`. `saillie_m` : profondeur dans la pièce ; `debord_m` : débord de chaque côté ; `debords_m` : `{numero: [côté début, côté fin]}` pour un coffre arrêté par un mur. Dessinés en tirets, en boîte dans la maquette |
| `hauteurs_menuiseries` | `{numero: {allege_m?, linteau_m}}` | hauteurs des ouvertures, du sol au bas (`allege_m`, 0 sans elle ; à écrire pour une fenêtre, sinon le tableau des menuiseries dit sa hauteur inconnue) et du sol au haut (`linteau_m`). Pour la maquette 3D, qui demande un `linteau_m` pour chaque fenêtre et chaque porte, et pour les contrôles ; une ouverture de `coffres_volets` en demande un dès le dessin du plan. Le relevé laser peut les donner à la place : un `linteau_m` écrit aux deux endroits, ou un numéro absent du plan pour la maquette, arrête le programme |
| `bandes_vitrees` | `{numero: {bas_m, decalage?}}` | partie vitrée d'une cloison ou d'une verrière, de `bas_m` au plafond |

### Objets posés

| Clé | Forme | Sens |
|---|---|---|
| `equipements` | `[{"id", "etiquette", "dimensions", "polygone", ...}]` | ce qui est posé pour rester : baignoire, vasque, frigo. En violet, à sa taille exacte |
| `plans_de_travail` | même forme, plus `profondeur?` | plans de travail, dessinés sous les équipements. `profondeur` : un point `[x, y]` par lequel passe la cote de profondeur |
| `mobilier` | même forme | meubles mobiles, en orange |
| `radiateurs` | même forme | radiateurs, en rouge |
| `hauteur_radiateurs_m` | nombre | hauteur du dessus des radiateurs, la même pour tous, pour la maquette et les contrôles ; 0,80 sans elle |
| `cotes_mobilier` | `[{"meuble", "direction"}]` | distance d'un meuble au premier mur dans une direction, recalculée à chaque génération |

Champs d'un objet :

| Champ | Sens |
|---|---|
| `id` | nom unique, lu par la maquette et les messages |
| `etiquette`, `dimensions` | textes écrits sur l'objet, vides si rien n'est à écrire. Si `dimensions` finit par une taille en cm (`160 x 200`, `62,5 x 10` avec une virgule), un contrôle vérifie que le polygone fait bien cette taille, au millimètre (sauf pour un plan de travail) |
| `polygone` | liste de points `[x, y]`, l'emprise au sol |
| `icone`, `position`, `angle` | icône dessinée sur l'objet (le nom d'un fichier de `src/plan_logement/rendu/icones/`, sans `.svg`), place et angle du texte |
| `degagement` | `{cote, profondeur}` : un espace à garder libre devant l'objet. `cote` : le numéro d'un côté du polygone, de 0, du point `cote` au suivant. Une valeur de confort choisie par l'auteur du plan, pas une norme |
| `hauteur_m`, `base_m` | hauteur de l'objet et hauteur de son dessous (0 sans elle), pour la maquette et les contrôles. `hauteur_m` est obligatoire pour la commande `maquette`, sauf pour un radiateur, dont la hauteur est la clé `hauteur_radiateurs_m` |
| `materiau`, `forme` | aspect dans la maquette 3D (voir « Maquette 3D »), sans effet sur un radiateur |
| `encoche_coffre` | numéro de l'ouverture dont le coffre de volet entaille l'objet : le contrôle ne le signale plus |

### Eau, air et électricité

Ces clés dessinent un existant ou une proposition. Elles ne disent rien d'une norme.

Un `id` en double dans une de ces listes arrête le programme. `electricite` et `luminaires_fixes` comptent comme une seule liste, car `commandes` nomme les lampes des deux. `tuyaux` compte comme une seule liste avec les autres objets qui ont un champ `id` : meubles, équipements, portes. Dans tous les autres cas, le même `id` est permis dans deux listes, par exemple une prise et une arrivée d'eau.

| Clé | Forme | Sens |
|---|---|---|
| `compteur`, `tuyau` | `[x1, y1, x2, y2]` | rectangles de repère : un compteur, un passage de tuyau |
| `bouches` | `[id, x, y]` | bouches d'aération, sur la face d'un mur |
| `diametre_bouches_m` | nombre | diamètre des bouches, le même pour toutes ; 0,125 sans elle |
| `evacuations` | `[id, x, y, diametre_m]` | évacuations d'eau existantes |
| `arrivees_eau` | `[id, type, x, y, sortie]` | arrivées d'eau existantes. `type` : `froide` ou `chaude` ; `sortie` : `mur` ou `sol`. Dans le calque `plomberie` |
| `tuyaux` | `[{"id", "type", "points", "diametre_m"?}]` | tracé proposé d'un tuyau, une ligne brisée. `type` : `froide` ou `chaude`, avec `diametre_m`, qui part à 1 cm près d'une arrivée du même type, sinon un `ATTENTION` le signale ; ou `evacuation`, sans `diametre_m`, qui finit à 1 cm près sur une évacuation et prend son diamètre. Les murs traversés sont trouvés par le programme et affichés |
| `luminaires_fixes` | `[id, x, y]` | points lumineux qui ne bougent pas, marqués F. Dans la maquette, un plafonnier pour chacun, sauf hors du contour |
| `electricite` | `[genre, id, x, y, nombre?]` | symboles électriques. `genre` : `prise`, `interrupteur`, `volet` (bouton de volet), `tableau`, `applique` ou `spot`. `nombre` : plusieurs au même endroit. Un point est sur la face d'un mur, sauf un spot ou un symbole placé dans un plan de travail |
| `commandes` | `{id d'interrupteur: [id de lampe, ...]}` | un trait en pointillé de l'interrupteur à chaque lampe qu'il commande |

Chaque symbole, sauf le tableau, porte une lettre (P prise, I interrupteur, V volet, F lampe fixe, A applique, S spot) et son rang parmi ceux du même genre, dans l'ordre du JSON : ajouter un symbole en fin de liste garde les numéros des autres. Une prise du plan futur à 5 cm au plus d'une prise de l'actuel est reconnue comme existante et dessinée en brun.

### Cotes, contrôles et mise en page

| Clé | Forme | Sens |
|---|---|---|
| `cotes_interieures` | `[{"point": [x, y], "sens"}]` | une cote d'un mur à l'autre qui passe par `point`, `horizontale` ou `verticale`. Ses bouts et sa longueur sont calculés |
| `couloirs` | `[{"nom", "mesure": [x1, y1, x2, y2], "cote"?, "accepte_m"?}]` | un passage dont la largeur est contrôlée. Les deux bouts du segment `mesure` entrent dans les obstacles, pour que la largeur suive. `cote: true` écrit la largeur sur le plan. Un `ATTENTION` signale une largeur sous `largeur_passage_m` ; `accepte_m` est une largeur plus petite, acceptée telle quelle |
| `largeur_passage_m` | nombre | largeur sous laquelle un passage de `couloirs` est signalé ; 0,86 sans elle (une porte de 0,80 m et 3 cm de chaque côté). Un choix de confort, pas une norme |
| `tableaux` | booléen | ajoute sous le plan les tableaux des murs, des surfaces et des menuiseries. La hauteur d'une ouverture vient de `hauteurs_menuiseries` ou du relevé laser. Elle est « inconnue » sans `linteau_m`, ou sans `allege_m` pour une fenêtre |
| `cartouche` | `{titre, sous_titre, sous_titres_vues?, date, note, nord?}` | la bande du bas : légende, échelle et cartouche. `sous_titres_vues` : `{nom de vue: sous-titre}`. `nord` : angle du nord réel en degrés, dans le sens horaire depuis le haut de la feuille. Sans la clé, `travaux` s'arrête et `tout` saute le plan de démolition |
| `vues` | `{nom: [ids de calques visibles]}` | une image par vue. Deux noms ont un effet : `electrique` dessine en pâle tout sauf l'électricité, `plomberie` prend sa propre légende |
| `scan` | `{fichier, echelle, origine, nom?}` | le scan de `sources/`, un PNG, et sa position (voir « Poser un scan sous le plan ») |
| `cadre_dessin` | `[gauche, haut, largeur, hauteur]` (px du dessin) | impose le cadre du plan sur la page. Sans elle, le cadre suit les murs |
| `axes_immeuble` | `{"x": [noms], "y": [noms]}` | axes tracés et nommés dans le calque `grille` |
| `decalages_pastilles` | `{numero: [dx, dy]}` (px du dessin) | déplace la pastille d'un mur du contour. Utile quand une fenêtre ou une porte est au milieu du mur : les deux pastilles sont au même endroit, et celle du mur est cachée |
| `decalages_cotes` | `{numero: px}` | décale le texte de la cote d'un mur du contour |
| `cotes_cloisons_retournees` | liste de numéros | cloisons dont la cote est posée de l'autre côté du mur |
| `sur_dalle` | `{piece, epaisseur_m}` | une sur-dalle à déposer, sur toute une pièce de l'actuel, à écrire dans `actuel.json` : hachurée en jaune sur le plan de démolition |

### Poser un scan sous le plan

Mesurer sur le scan deux choses : `p`, le nombre de px du scan pour un mètre, et `X, Y`, le pixel du scan où se trouve le point `(0, 0)` des JSON. Alors :

- `echelle` = `p / 27.111` ;
- `origine` = `[X - 37 * echelle, Y - 180.5 * echelle]`.

Le scan doit être droit. Le calque `grille` aide à vérifier la position dans Inkscape.

### Hors du logement

| Clé | Forme | Sens |
|---|---|---|
| `terrasse` | `{limites, cotes}` | une ligne brisée qui part d'un mur et finit sur un mur, et des cotes `[x1, y1, x2, y2, nom?, mesure_m?]`. Sa surface est calculée, hors du total. Dessinée seulement par une vue qui liste le calque `terrasse`, et pas avec `tableaux` (même place sous le plan) |
| `amenagements_terrasse` | `[{"nom", "limites", "etiquette"?}]` | des zones de la terrasse, avec leur surface |
| `garage` | `{nom, note, limites, porte?, trappe?}` | un box situé sous le logement, dans un calque masqué. `porte` : `{nom, debut, fin}` ; `trappe` : `{nom, limites}` |

## Maquette 3D

La commande `maquette` monte le plan futur en volumes : `plans/futur.obj`, avec ses couleurs dans `plans/futur.mtl`. Un logiciel 3D comme Blender ouvre ces fichiers. L'outil ne fait pas l'image : la lumière, les vues et les textures se règlent dans ce logiciel.

La maquette contient les murs percés de leurs ouvertures, les sols, un plafond, les plinthes, les portes ouvertes, les fenêtres, les radiateurs, les prises et une boîte par objet posé. Chaque objet porte un nom tiré de son `id` ou de son numéro (`vitre_F1`, `sol_cuisine`), et chaque matériau un nom de la constante `MATERIAUX` de `src/plan_logement/rendu/maquette.py` ou de la clé `couleurs`, ou celui de son image pour un papier peint. Une porte à battant, une fenêtre à vantail et un dressing y sont en deux états superposés, ouvert et fermé : cacher l'un des deux dans le logiciel 3D. De même, `murs_coupe` et `coupe` sont les murs coupés à 1,20 m, pour une vue d'en haut.

Les dimensions des formes sont supposées.

| Clé | Forme | Sens |
|---|---|---|
| `couleurs` | `{matériau: "#rrvvbb"}` | change la couleur d'un matériau, ou en ajoute un, à citer ensuite dans un `materiau`, un `revetements_muraux` ou un `plafonds_peints`. Exemple : `{"meuble": "#8a8a8a", "mur_chambre": "#c9d6df"}` |
| `sols_carrelage` | liste de clés de pièces | pièces au sol carrelé ; les autres ont du parquet |
| `plafonds_peints` | `{cle de pièce: matériau}` | plafonds de couleur |
| `revetements_muraux` | `[{"piece", "mur", "image", "largeur_m", "polygone"?, "haut_m"?}]` ou `[{"piece", "mur", "materiau", "polygone"?, "haut_m"?}]` | revêtement de la face du mur `mur` du côté de la pièce `piece`. Papier peint : `image` est un fichier de `donnees/textures/`, répété tous les `largeur_m`. Peinture : `materiau`. `polygone` limite le revêtement le long du mur, `haut_m` en hauteur |
| `hauteurs_electricite` | `{id: hauteur_m}` | hauteur d'une prise (0,30 m sans elle), d'un interrupteur ou d'un bouton de volet (1,10 m). Des valeurs supposées, pas une norme |
| `tableau_electrique` | `{largeur_m?, hauteur_m?, saillie_m?, bas_m?}` | dimensions du coffret du `tableau` et hauteur de son dessous ; 0,30 x 0,60 x 0,10 m à 1,10 m du sol sans elle |
| `appliques_verticales` | `{id: hauteur_m}` | appliques posées debout, et hauteur de leur centre. Les autres sont couchées, à 1,85 m |
| `spots_maquette` | liste d'`id` | spots de `electricite` à montrer dans la maquette. Un spot sous un caisson qui monte au plafond est collé sous ce caisson |
| `bouches_sous_plafond_m` | `{id: écart_m}` | distance du haut de chaque bouche au plafond. Doit nommer toutes les bouches de `bouches` |
| `conduits_maquette` | `[{"id", "debut", "fin", "z_m", "diametre_m", "ventilateur": {"debut_m", "longueur_m", "diametre_m"}}]` | conduits d'extraction horizontaux, avec un ventilateur en ligne |

### Le champ `forme`

Sans `forme`, un objet est une boîte. Avec elle, le polygone doit être un rectangle, sauf pour `table` et `cuisine` (et `bibliotheque` sans `cases`, qui admet un parallélogramme). Le champ `dos` donne le côté de l'objet qui touche le mur : le numéro d'un côté du polygone, de 0, du point `dos` au suivant.

| Forme | Champs en plus | Ce qui est dessiné |
|---|---|---|
| `bibliotheque` | `etageres_m` (hauteurs des planches, croissantes) ou `cases` ; `niche?`, `vaisselle?`, `tele?`, `planche_m?`, `largeur_tele_m?` | des étagères garnies de livres. Posée au sol, le bas est fermé jusqu'à 0,55 m et `etageres_m` commence au-dessus de 0,57 m ; `niche: true` ajoute une niche vide de 0,55 à 0,95 m, et `etageres_m` commence alors au-dessus de 0,97 m. `vaisselle: true` : des assiettes à la place des livres. `cases` remplace `etageres_m`, `niche` et `vaisselle` pour un meuble irrégulier : une liste de `[gauche, droite, bas, haut]` en mètres, vue de face, avec un polygone qui commence par la face avant et tourne dans le sens des aiguilles d'une montre. Avec `cases` seulement : `tele`, le rang, de 0, de la case qui porte une télé, large de `largeur_tele_m` (1,00 m sans lui) ; `planche_m`, l'épaisseur des planches (0,02 m sans lui) |
| `lit` | `couchage_m` (dessus du matelas), `poteaux_m?`, `tete?`, `linge?` | sommier, matelas de 25 cm, tête de lit, couette et oreillers. `poteaux_m` : la section des poteaux d'un lit haut. `tete` et `linge` : des matériaux |
| `echelle` | aucun | deux montants et des barreaux |
| `dressing` | aucun | un placard à portes et tiroirs, ouvert et fermé |
| `canape`, `fauteuil`, `chaise` | `dos` | un siège avec son dossier ; `chaise` est une chaise haute |
| `table` | aucun | un plateau de la forme du polygone, un pied par coin |
| `piano`, `chaussures`, `banc`, `porte_manteau` | `dos` | un piano numérique, un meuble à chaussures, un banc-coffre, une planche à crochets |
| `miroir` | `dos`, `arche?` | une glace et son cadre ; `arche: true` pour un haut arrondi |
| `baignoire`, `vasque` | `robinet` (numéro du mur qui porte la robinetterie) | une cuve creusée et son robinet, avec une colonne de douche pour la baignoire |
| `wc` | aucun | un WC à poser, réservoir contre le mur le plus proche |
| `meuble_vasque` | `dos` | un meuble bas à tiroirs et à portes |
| `seche_serviette` | `dos` | un radiateur en échelle, d'au moins 10 cm de profondeur |
| `cuisine` (sur un plan de travail) | `facades`, `caissons_m`, `panneaux?`, `trous?`, `tiroirs?` | une rangée de meubles bas sous un plateau (voir plus bas) |
| `evier` | `dos`, `bac` (`debut` ou `fin`) | un bac, un égouttoir et un mitigeur |
| `meuble_haut` | `dos`, `portes` (`pleines` ou `vitrees`), `bandeau_m?` | un meuble mural |
| `colonne` | `dos`, `portes_m?` (hauteurs des séparations) | un meuble de toute hauteur, ou suspendu avec `base_m` |
| `four` | `dos` | un four encastré, nommé aussi dans les `panneaux` de la cuisine |

Champs de `cuisine` :

- `facades` : les numéros des côtés du polygone qui portent des façades.
- `caissons_m` : pour chacun de ces côtés (son numéro, en texte), une liste de largeurs par intervalle libre entre les panneaux. Une largeur peut être `"reste"`, une fois par intervalle. Exemple, pour un côté coupé par un panneau : `{"1": [[0.4, "reste"], [0.6, "reste"]]}`. Les largeurs doivent remplir l'intervalle au millimètre. Quand deux côtés voisins ont des façades, la rangée est plus courte de quelques centimètres à l'angle : y mettre un `"reste"`.
- `panneaux` : les `id` d'équipements encastrés qui prennent une seule façade (lave-vaisselle, four).
- `trous` : les `id` d'équipements découpés dans le plateau (évier).
- `tiroirs` : `{côté: nombre}`, des tiroirs à la place des portes.

## Le fichier logement.json

| Clé | Forme | Sens |
|---|---|---|
| `total_attendu_m2` | nombre | surface totale du plan actuel. Chaque génération d'un plan s'arrête si le total calculé s'en écarte de 0,005 m2 ou plus : un garde-fou contre une modification involontaire. Sans elle, aucun contrôle |
| `vue_pdf` | `{plan, vue}` | la vue imprimée en PDF A3 par `tout`, à l'échelle 1/50, ou la première de 1/75, 1/100, 1/150 et 1/200 à laquelle la page tient. Sans elle, pas de PDF |
| `dossier` | `{avant, images, apres}` | le dossier de devis : `avant` et `apres` sont des textes Markdown de `donnees/` (titres, puces, paragraphes, `---` pour changer de page), `images` la liste des PNG entre les deux (`plans/...` ou `vues-3d/...`). `vues-3d/` est un dossier pour des images rendues hors de l'outil. Sans elle, pas de dossier |

Une autre clé, ou une clé incomplète, arrête le programme.

## Le relevé laser

`donnees/releve-actuel.json` contient les mesures faites sur place. La commande `ecarts` les compare au plan dessiné. Dans les tableaux, une longueur ou une largeur qu'aucune mesure ne confirme à 1 cm près est écrite en rouge, comme la hauteur d'une ouverture que le relevé ne donne pas. Sans ce fichier, tout est noir.

La commande `releve` écrit une fiche à remplir (`plans/actuel-releve.md`). Le programme ne la relit pas : reporter les mesures dans ce JSON. Seule la clé `mesures` est obligatoire. Deux entrées de même `id` dans `mesures` ou dans `menuiseries` arrêtent le programme, comme un numéro de mur, de fenêtre ou de porte que le plan actuel n'a pas.

| Clé | Forme | Sens |
|---|---|---|
| `mesures` | `[{"id", "nom", "point": [x, y], "sens", "mesure_m", "dont_m"?}]` | une visée laser qui passe par `point`, `horizontale` ou `verticale`, d'une face de mur à l'autre. `dont_m` : une épaisseur de cloison comprise dans la mesure |
| `menuiseries` | `[{"id", "largeur_m", "allege_m"?, "linteau_m"?}]` | fenêtres et portes mesurées ; `id` est leur numéro sur le plan |
| `troncons` | `{numero de mur: {mesures, plus_m}}` | un mur coupé par une cloison : la somme des mesures citées, plus `plus_m`, l'épaisseur des cloisons entre elles, saisie à la main |
| `le_long` | `{numero de mur: {nom, mesure_m}}` | un mur en biais, mesuré le long du mur |
| `non_mesurables` | `{numero de mur: raison}` | un mur qu'aucune visée ne couvre : sa longueur est en gris |

Une mesure confirme un mur seulement si elle va des mêmes faces, dans le même sens : une largeur de pièce ne confirme pas toujours les murs qui la bordent.

## Numérotation

Les numéros sont écrits sur le plan, dans des pastilles, et servent à en parler.

- `E1`, `E2`... : les murs du contour. Le programme les numérote lui-même, dans l'ordre de la clé `contour`.
- `C1`... : cloisons ; `V1`... : verrières ; `P1`... : faux murs pleins ; `F1`... : fenêtres ; `D1`... : portes. Un mur en béton intérieur prend un numéro `E` libre.
- Les deux plans partagent une seule numérotation : un mur gardé porte le même numéro dans les deux. La commande `travaux` affiche un `ATTENTION` quand le numéro d'un mur intérieur ou d'une porte de cloison désigne autre chose dans le futur.
- Un numéro en double dans un plan arrête le programme.

## Ce que le programme contrôle

Une ligne `ATTENTION` avertit et ne corrige rien. Les contrôles signalent :

- un objet qui chevauche un mur ou un autre objet, sauf s'il est tout entier au-dessus ou au-dessous (`base_m`, `hauteur_m`) ;
- un objet à moins de 5 cm d'un mur ou d'un autre objet sans le toucher : il doit être collé ou franchement écarté ;
- un polygone qui ne fait pas la taille écrite dans `dimensions` ;
- une porte hors de son mur, ou qui s'ouvre sur un équipement ;
- un dégagement bloqué, ou un passage de la clé `couloirs` trop étroit ;
- un vantail de fenêtre au-dessus d'un objet plus haut que l'allège, un objet trop haut sous un coffre de volet ou une poutre ;
- un symbole électrique qui n'est plus sur la face d'un mur, un radiateur loin de tout mur ;
- un tuyau d'eau qui ne part pas d'une arrivée du même type (`froide` ou `chaude`) ;
- un mur en béton intérieur dont le bout ressort derrière la cloison où il s'arrête ;
- un tableau trop long pour sa place (15 lignes, soit 30 murs en deux colonnes ; 13 lignes pour les menuiseries avec un relevé laser).

Les surfaces sont calculées sur le dessin : chaque pièce est la zone fermée entre les faces des murs. Elles ne se saisissent jamais.

## Calques d'un SVG

Les noms qu'une vue (clé `vues`) peut citer. Un calque dont la clé est absente du plan n'existe pas, et le citer arrête le programme.

- Toujours présents : `cloisons`, `murs`, `fenetres`, `portes`, `reperes`, `surfaces`, `cotes`, `grille` (masqué).
- Selon les données : `faux-murs`, `bouches`, `equipements`, `mobilier`, `radiateurs`, `electricite`, `plomberie` (masqué), `cotes-passages`, `numeros-murs`, `terrasse`, `garage` (masqué), `tableaux`, `cotes-cloisons` (masqué), `cartouche`.

Le calque `reference` (le scan) n'est jamais touché par une vue.

## Plan de démolition et de construction

La commande `travaux` compare les murs intérieurs des deux plans et dessine en jaune ce qui est à démolir, en vert ce qui est à créer et en noir ce qui reste. Elle affiche aussi la longueur de chaque statut par mur et le nombre de murs concernés.

- Deux murs sont les mêmes quand ils sont du même genre et que leurs axes sont parallèles et à moins de 2 cm l'un de l'autre.
- Une porte percée dans un mur gardé donne un morceau à démolir, une porte bouchée un morceau à créer.
- Une porte est gardée quand le futur en a une du même type, entre les mêmes montants et de même sens d'ouverture.
