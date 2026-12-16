# finrag

Assistant de questions-réponses sur rapports financiers. Il cite ses sources (document et page), calcule les ratios et variations, et s'abstient quand l'information est absente des documents.

## Résultats

Évaluation sur les 150 questions ouvertes de [FinanceBench](https://github.com/patronus-ai/financebench), avec 366 rapports (53 901 pages).

| Système | Recherche | Justes | Fausses | Abstentions |
|---|---|---|---|---|
| Référence simple (BM25 + Nemotron 3 Ultra) | tout le corpus | 27 (18,0 %) | 9 | 114 |
| GPT-4 Turbo, FinanceBench 2023 | tout le corpus | 29 (19,3 %) | 20 | 101 |
| Référence simple (BM25 + Nemotron 3 Ultra) | bon rapport fourni | 71 (47,3 %) | 13 | 66 |
| GPT-4 Turbo, FinanceBench 2023 | bon rapport fourni | 75 (50,0 %) | 17 | 58 |

Nos réponses sont notées par un modèle (Qwen4 35B), en accord avec les notes humaines dans 97,3 % des cas sur un échantillon de 150. Les lignes GPT-4 Turbo viennent des notes humaines publiées par FinanceBench.

**État :** référence simple mesurée. Prochaine étape : améliorer la recherche, principale cause d'échec.

## Utilisation

Prérequis : [uv](https://docs.astral.sh/uv/) et une clé gratuite [NVIDIA](https://build.nvidia.com), à placer dans `.env` (modèle : `.env.example`).

Copier `data/*.jsonl` et `pdfs/` du dépôt FinanceBench dans `data/financebench/`, puis :

```bash
uv sync
uv run python -m finrag.extract      # texte des PDF
uv run python -m finrag.retrieval    # index BM25
uv run python -m finrag.evaluate --setting shared --name mon-essai
bash checks/check.sh                 # lint et tests
```

## Documentation

- [Cahier des charges](Docs/Projet_Assistant_Recherche_Rapports_Financiers.md)
- [Décisions](Docs/decisions.md)

## Données

FinanceBench (Patronus AI) est sous licence CC BY-NC 4.0. Il n'est pas redistribué dans ce dépôt.
