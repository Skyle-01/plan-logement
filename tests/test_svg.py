"""Tests de l'ecriture des textes dans le SVG : un nom de piece ou une etiquette avec & ou < donne un SVG valide.

Lancer : <python du venv> -m pytest
"""
import xml.etree.ElementTree as ET

from depot import PROJET
from plan_logement.donnees.chargement import charger
from plan_logement.modele.plan import Plan
from plan_logement.rendu.garage import garage_layer
from plan_logement.rendu.habillage import texte_el
from plan_logement.rendu.plan_svg import entete_svg
from plan_logement.rendu.svg import (
    Page,
    equipement_el,
    libelle_mur_el,
    repere_el,
    surface_el,
)

TEXTE = "Cuisine & <séjour>"


def lire(fragment: str) -> ET.Element:
    """Parse un fragment SVG : leve une erreur si le XML n'est pas valide."""
    return ET.fromstring(f'<svg xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape">{fragment}</svg>')


def textes(fragment: str) -> list[str]:
    return ["".join(t.itertext()) for t in lire(fragment).iter() if t.tag.endswith("text")]


def test_nom_de_piece_avec_esperluette_et_chevrons():
    assert TEXTE in textes(surface_el(TEXTE, (0.0, 0.0, 0.0), 12.3))[0]
    assert TEXTE in textes(surface_el(TEXTE, (0.0, 0.0, 0.0), 12.3, reduite=True))[0]


def test_etiquette_et_dimensions_d_un_equipement():
    e = {"id": "essai", "etiquette": TEXTE, "dimensions": "60 x 60 & <1>", "polygone": [(0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0)]}
    assert textes(equipement_el(e)) == [TEXTE + "60 x 60 & <1>"]


def test_autres_textes_des_donnees():
    assert textes(libelle_mur_el(TEXTE, 0.0, 0.0)) == [TEXTE]
    assert textes(repere_el("essai", (0.0, 0.0, 1.0, 1.0), TEXTE, "a < b")) == [TEXTE + "a < b"]
    assert textes(texte_el(0.0, 0.0, 3.0, TEXTE)) == [TEXTE]


def test_nom_et_note_du_garage():
    limites = [(150.0, 60.0), (250.0, 60.0), (250.0, 120.0), (150.0, 120.0)]
    plan = Plan({**charger(PROJET.futur), "garage": {"nom": "Box & <1>", "note": "a < b", "limites": limites}})
    assert any("Box & <1> : " in t for t in textes(garage_layer(plan))) and any(t == "a < b" for t in textes(garage_layer(plan)))


def test_l_en_tete_est_du_xml_sans_l_etat_d_un_poste():
    racine = ET.fromstring(entete_svg("essai.svg", Page(30.0, 10.0, 400.0, 180.0), 130.0).encode() + b"</svg>")
    vue = next(e for e in racine.iter() if e.tag.endswith("namedview"))
    noms = {nom.rpartition("}")[2] for e in (racine, vue) for nom in e.attrib}
    assert "current-layer" in noms
    assert not noms & {"zoom", "cx", "cy", "window-width", "window-height", "window-x", "window-y", "window-maximized"}
    assert not any(nom.startswith("{http://www.inkscape.org/namespaces/inkscape}version") for nom in racine.attrib)
