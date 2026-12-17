# finrag

Assistant de questions-réponses sur rapports financiers. Il cite ses sources (document et page), calcule les ratios et variations, et s'abstient quand l'information est absente des documents.

## Résultats

Évaluation sur les 150 questions ouvertes de [FinanceBench](https://github.com/patronus-ai/financebench), avec 366 rapports (53 901 pages).

| Système | Recherche | Justes | Fausses | Abstentions |
|---|---|---|---|---|
| **finrag, chaîne complète** | tout le corpus | **122 (81,3 %)** | 23 | 5 |
| GPT-4 Turbo, FinanceBench 2023 | tout le corpus | 29 (19,3 %) | 20 | 101 |
| **finrag, chaîne complète** | bon rapport fourni | **125 (83,3 %)** | 19 | 6 |
| GPT-4 Turbo, FinanceBench 2023 | bon rapport fourni | 75 (50,0 %) | 17 | 58 |

### Apport de chaque composant

Recherche dans tout le corpus, même modèle de réponse (Nemotron 3 Ultra).

| Variante | Bonne page dans les 10 premières | Justes (150) | Justes hors réglage (105) |
|---|---|---|---|
| BM25 sur la question brute | 12,7 % | 27 (18,0 %) | 14 (13,3 %) |
| + entreprise, période et requêtes ciblées | 62,0 % | 99 (66,0 %) | 69 (65,7 %) |
| + recherche par le sens | 85,3 % | 119 (79,3 %) | 83 (79,0 %) |
| + reclassement par un modèle | 88,0 % | 122 (81,3 %) | 84 (80,0 %) |

L'écart entre les deux dernières lignes est trop faible pour être concluant. Les réglages ont été faits sur 45 questions, réparties par entreprise.

### Limites

- Quand le système répond, il se trompe encore dans 16 % des cas. Réduire ce taux est l'objectif de la prochaine étape.
- L'écart avec 2023 vient aussi de modèles plus récents, pas seulement de la recherche.
- Une réponse prend de l'ordre d'une minute avec l'API gratuite.

Nos réponses sont notées par un modèle (Qwen4 35B), en accord avec les notes humaines dans 97,3 % des cas sur un échantillon de 150. Les lignes GPT-4 Turbo viennent des notes humaines publiées par FinanceBench.

**État :** recherche terminée. Prochaine étape : fiabilité des réponses (calculs par code, citations vérifiées, abstention), puis interface web.

## Utilisation

Prérequis : [uv](https://docs.astral.sh/uv/) et une clé gratuite [NVIDIA](https://build.nvidia.com), à placer dans `.env` (modèle : `.env.example`).

Copier `data/*.jsonl` et `pdfs/` du dépôt FinanceBench dans `data/financebench/`, puis :

```bash
uv sync
uv run python -m finrag.extract      # texte des PDF
uv run python -m finrag.retrieval    # index BM25
uv run python -m finrag.embed        # vecteurs de sens (environ 30 min)
uv run python -m finrag.evaluate --variant rerank --name mon-essai
bash checks/check.sh                 # lint et tests
```

## Documentation

- [Cahier des charges](Docs/Projet_Assistant_Recherche_Rapports_Financiers.md)
- [Décisions](Docs/decisions.md)

## Données

FinanceBench (Patronus AI) est sous licence CC BY-NC 4.0. Il n'est pas redistribué dans ce dépôt.
