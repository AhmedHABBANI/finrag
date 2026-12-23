# finrag

Assistant de questions-réponses sur rapports financiers. Il cite ses sources (document et page), calcule les ratios et variations, et s'abstient quand l'information est absente des documents.

## Résultats

Évaluation sur les 150 questions ouvertes de [FinanceBench](https://github.com/patronus-ai/financebench), avec 366 rapports (53 901 pages).

| Système | Justes | Fausses | Abstentions | Précisions demandées |
|---|---|---|---|---|
| **finrag, mode approfondi** (version actuelle) | **119 (79,3 %)** | 21 | 7 | 3 |
| finrag, mode rapide | 111 (74,0 %) | 31 | 5 | 3 |
| GPT-4 Turbo, FinanceBench 2023 | 29 (19,3 %) | 20 | 101 | – |

Toutes ces lignes cherchent dans l'ensemble du corpus, sans connaître le bon rapport.

**Questions sans réponse** : 60 questions écrites pour ce projet ([eval/unanswerable.jsonl](eval/unanswerable.jsonl)) portent sur une entreprise, une période ou un détail absent des documents. Les 60 sont refusées. Une version sans contrôles les refuse aussi : ce résultat tient surtout au modèle et à la consigne d'abstention.

**Temps de réponse**, un utilisateur seul, médiane sur 8 questions : 58 s en mode approfondi, environ 11 s en mode rapide.

### Ce que fait la version actuelle

- Le modèle relève les chiffres et écrit la formule ; **le code fait le calcul**.
- Chaque chiffre relevé est **recherché sur la page citée**. S'il n'y est pas, le modèle doit corriger ou s'abstenir.
- Sans nom d'entreprise, l'assistant demande laquelle au lieu de deviner.

### Apport de chaque composant de recherche

Mesuré à l'étape 2, avec une réponse en un seul appel, sans calcul par code ni contrôle.

| Variante | Bonne page dans les 10 premières | Justes (150) | Justes hors réglage (105) |
|---|---|---|---|
| BM25 sur la question brute | 12,7 % | 27 (18,0 %) | 14 (13,3 %) |
| + entreprise, période et requêtes ciblées | 62,0 % | 99 (66,0 %) | 69 (65,7 %) |
| + recherche par le sens | 85,3 % | 119 (79,3 %) | 83 (79,0 %) |
| + reclassement par un modèle | 88,0 % | 122 (81,3 %) | 84 (80,0 %) |

La version actuelle utilise la dernière ligne, avec une analyse de la question et un reclassement accélérés (2,6 s au total) : la bonne page est alors dans les 10 premières pour 80,0 % des questions, et le modèle reçoit 15 pages au lieu de 10.

L'écart entre les deux dernières lignes est trop faible pour être concluant. Les réglages ont été faits sur 45 questions, réparties par entreprise.

### Limites

- Quand le système répond, il se trompe dans 15 % des cas. Les contrôles n'ont pas nettement réduit ce taux (21 réponses fausses, contre 24 sans eux à recherche identique).
- Un chiffre vérifié est un chiffre présent sur la page citée. Cela ne garantit ni le bon poste comptable, ni la bonne définition du ratio.
- L'écart avec 2023 vient aussi de modèles plus récents, pas seulement de la recherche.

Nos réponses sont notées par un modèle (Qwen4 35B), en accord avec les notes humaines dans 97,3 % des cas sur un échantillon de 150. Les lignes GPT-4 Turbo viennent des notes humaines publiées par FinanceBench.

**État :** recherche et réponse contrôlée terminées. Prochaine étape : interface web.

## Utilisation

Prérequis : [uv](https://docs.astral.sh/uv/) et une clé gratuite [NVIDIA](https://build.nvidia.com), à placer dans `.env` (modèle : `.env.example`).

Copier `data/*.jsonl` et `pdfs/` du dépôt FinanceBench dans `data/financebench/`, puis :

```bash
uv sync
uv run python -m finrag.extract      # texte des PDF
uv run python -m finrag.retrieval    # index BM25
uv run python -m finrag.embed        # vecteurs de sens (environ 30 min)
uv run python -m finrag.evaluate --name mon-essai
uv run python -m finrag.evaluate --traps --name mes-pieges
bash checks/check.sh                 # lint, tests et types du site
```

### Interface web

Prérequis supplémentaire : [Node.js](https://nodejs.org) 20 ou plus. Deux terminaux :

```bash
uv run uvicorn finrag.api:app --port 8000     # API : recherche, réponse, PDF, résultats
cd web && npm install && npm run dev          # site : http://localhost:3000
```

Le site se présente comme une conversation :
- **Accueil** : la zone de question, le mode (approfondi par défaut, environ 1 min, ou rapide, environ 11 s) et quatre exemples, dont une question piège.
- **Fil de conversation** : chaque réponse montre ses étapes (en direct pendant l'attente, puis repliées), le résultat, le calcul ligne par ligne et le contrôle des chiffres. Sans entreprise nommée, l'assistant demande laquelle ; si les rapports ne répondent pas, il le dit et liste les derniers rapports disponibles.
- **Panneau Sources** à droite : la page du rapport, chaque chiffre utilisé surligné. Cliquer sur un chiffre ou sur une page lue l'ouvre. Sur téléphone, le panneau s'ouvre par-dessus le fil.
- **Historique** à gauche : les conversations, groupées par jour et gardées dans le navigateur (aucun compte).
- **Évaluation** (`/results`) : les scores et les 21 erreurs, lus dans `results/`.

Chaque question est traitée seule : « Et en 2021 ? » n'est pas encore compris comme une suite.

Une question déjà posée revient du cache en moins d'une seconde ; le site l'indique avec la durée d'origine. Si la recherche par le sens de NVIDIA est indisponible, le site continue avec les mots-clés et l'affiche ; l'évaluation, elle, s'arrête plutôt que de mélanger les deux modes.

## Documentation

- [Cahier des charges](Docs/Projet_Assistant_Recherche_Rapports_Financiers.md)
- [Décisions](Docs/decisions.md)

## Données

FinanceBench (Patronus AI) est sous licence CC BY-NC 4.0. Il n'est pas redistribué dans ce dépôt.
