# Lancer les tests sur GitHub, sous Windows et Linux

Priority: P2
Checked: 2026-12-30

## Contexte
Le dépôt n'a pas de dossier `.github/` : les tests et ruff ne tournent que sur le poste de celui qui modifie l'outil. GitHub Actions peut les lancer à chaque push et à chaque pull request.

Le README dit que l'outil n'a été essayé que sous Windows, alors qu'il donne une installation pour Linux et macOS. Un essai automatique sous Linux vérifierait cette partie. Les tests ne lancent pas Edge : ils remplacent les exports PNG et PDF.

Les commandes, après `pip install -e ".[dev]"` : `python -m pytest` et `python -m ruff check src tests`. Python 3.12 au minimum (`requires-python` de `pyproject.toml`).

Un échec est attendu sous Linux : `test_edge_introuvable_nomme_les_deux_dossiers` (`tests/test_export.py`) cherche `C:\Program Files (x86)\Microsoft` dans le message, mais un chemin construit sous Linux y met un `/` avant `Microsoft` (vérifié avec `PurePosixPath`, pas sur une machine Linux).

## Terminé quand
- [ ] Un fichier de `.github/workflows/` lance pytest et ruff sous Windows et sous Linux, à chaque push sur `main` et à chaque pull request.
- [ ] Les deux systèmes passent sur `main`, sans test supprimé ni affaibli.
- [ ] La phrase du README « l'outil n'a été essayé que sous Windows » dit ce qui est maintenant vérifié sous Linux.

## Notes
- Dépendances : aucune.
- Risques et inconnues : `tests/test_exemple.py` compare les fichiers générés à ceux de `exemple/plans/`. Un arrondi différent d'un système à l'autre le ferait échouer : inconnu tant que la suite n'a pas tourné sous Linux. Lire la documentation de GitHub Actions pour les versions à utiliser, et limiter les droits du workflow à la lecture.
- Issues et PR liées : aucune.

## Journal
- 2026-12-30 : sujet créé. Rien n'est commencé.
- 2026-12-31 : `.github/workflows/tests.yml` écrit, ses étapes essayées sous Windows dans un clone neuf. `test_edge_introuvable_nomme_les_deux_dossiers` accepte le `/` que Linux met dans le chemin. Étape suivante : pousser `main`, lire le résultat sous les deux systèmes, puis corriger la phrase du README.
