"""Test de l'aide des tests (depot.py) : le message d'une comparaison qui echoue.

Lancer : <python du venv> -m pytest
"""
from depot import premier_ecart


def test_premier_ecart_nomme_une_difference_de_fins_de_ligne():
    assert "fins de ligne" in premier_ecart("a\r\nb\r\n", "a\nb\n")
    assert premier_ecart("a\nb\n", "a\nc\n").startswith("ligne 2")
