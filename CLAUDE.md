# finrag
Assistant de questions-réponses sur rapports financiers (10-K, 10-Q, 8-K), avec citations et abstention, évalué sur FinanceBench. Projet de portfolio.

## Commandes
- Installer : `uv sync`
- Vérifier : `bash checks/check.sh` (doit passer avant de considérer un travail comme terminé)
- Évaluer : `uv run python -m finrag.evaluate --variant bm25|targeted|hybrid|rerank --split dev --name <nom>` (réponses en cache dans `data/cache/`)

## Ce qu'on fait différemment
- `evidence_page_num` de FinanceBench commence à 0 ; toute page affichée à l'utilisateur commence à 1.
- Les réglages se font sur le groupe `dev` de `bench.py` ; `test` ne sert qu'au score final.

## Erreurs récurrentes
- Les modèles renvoient des formats variables (`8`, `"8"`, `["8"]`) : tolérer et tester le format, et vérifier qu'un composant agit vraiment avant de conclure sur son effet.
<!-- Ajouter une ligne quand Claude fait deux fois la même erreur. -->

## Limites
- Les réponses et extraits de référence de FinanceBench servent uniquement à l'évaluation : jamais dans l'index, les prompts ou les exemples.
- Tout chiffre de performance publié vient d'une exécution enregistrée, jamais d'une estimation.
- Les PDF et le jeu de données (CC BY-NC 4.0) ne sont pas commités : ils vont dans `data/`, ignoré par git.

## Où trouver quoi
- Lis `Docs/Projet_Assistant_Recherche_Rapports_Financiers.md` pour le besoin et les mesures attendues
- Lis `Docs/decisions.md` avant de changer une dépendance ou un choix d'architecture
