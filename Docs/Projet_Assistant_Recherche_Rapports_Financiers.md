# Assistant de recherche sur rapports financiers

## Contexte

Les analystes, gérants de portefeuille et équipes de conformité passent beaucoup de temps à chercher des informations dans des rapports financiers longs : rapports annuels, rapports trimestriels, communiqués de résultats. Un rapport annuel fait souvent plus d'une centaine de pages. Les chiffres utiles sont dispersés dans des tableaux, des notes annexes et des commentaires de la direction.

Les banques et les sociétés de gestion déploient des assistants d'IA générative pour accélérer ce travail. Dans ce métier, une réponse fausse donnée avec assurance coûte plus cher que pas de réponse du tout. L'assistant doit donc être exact, montrer d'où vient chaque information et savoir dire quand il ne sait pas.

## Le besoin

Un utilisateur pose une question en langage naturel sur une entreprise cotée, par exemple :

- « Quel était le chiffre d'affaires de l'entreprise X sur l'exercice 2022 ? »
- « Quelle est la marge opérationnelle de l'entreprise Y et comment a-t-elle évolué ? »
- « Quels facteurs expliquent la baisse de la trésorerie disponible ? »

L'assistant doit :

1. retrouver l'information dans le bon document ;
2. calculer la réponse quand elle n'est pas écrite telle quelle (ratio, variation, marge) ;
3. citer sa source avec le document et la page ;
4. s'abstenir lorsque l'information ne se trouve pas dans les documents.

## Objectif du projet

Construire cet assistant, puis mesurer honnêtement ses performances sur un jeu de questions de référence utilisé dans la recherche. La comparaison doit se faire face à une approche simple servant de point de départ.

## Jeu de données : FinanceBench

FinanceBench est un benchmark public de questions-réponses financières sur des documents, publié par Patronus AI en 2023.

- **Échantillon ouvert** : 150 questions annotées, chacune avec une réponse de référence et l'extrait du document qui la justifie.
- **Documents** : les rapports officiels d'entreprises américaines cotées (10-K, 10-Q, 8-K, communiqués de résultats), fournis en PDF.
- **Types de questions** :
  - extraction d'un chiffre précis ;
  - calcul à partir de plusieurs chiffres ;
  - raisonnement financier, comme expliquer une évolution.
- **État des documents** : vérifié le 16 décembre 2026, 366 des 368 PDF du dépôt sont lisibles (53 901 pages). Deux 8-K d'Intel sont tronqués et exclus ; aucune question ne les utilise. 8 PDF n'ont pas de fiche descriptive et devront être complétés à la main.
- **Licence** : CC BY-NC 4.0, utilisation non commerciale. Ça convient pour un projet de portfolio, mais pas pour un usage commercial.
- **Accès** :
  - GitHub : https://github.com/patronus-ai/financebench
  - Hugging Face : https://huggingface.co/datasets/PatronusAI/financebench

## Ce qu'il faudra mesurer

- **Exactitude** : la part des questions correctement répondues.
- **Fiabilité des sources** : la part des citations qui pointent vraiment vers l'information utilisée.
- **Abstention** : la capacité à ne pas répondre quand la preuve manque, plutôt que d'inventer.
- **Performance par type de question** : extraction, calcul, raisonnement.
- **Comparaison** avec une approche de référence simple.
- **Coût et temps de réponse**, à titre indicatif.

## Choix retenus

- **Recherche dans tout le corpus** : l'assistant cherche dans les 366 rapports lisibles à la fois, sans qu'on lui indique le bon. C'est la situation réelle d'un analyste. Le cas « bon rapport fourni » est mesuré à part, pour distinguer les erreurs de recherche des erreurs de réponse.
- **Modèles** : modèles du catalogue NVIDIA (build.nvidia.com) accessibles gratuitement. Le modèle qui évalue les réponses est d'une autre famille que celui qui les produit.
- **Interface web** : une vraie interface pour analyste, dont l'expérience utilisateur fait partie du projet.
- **Positionnement** : IA appliquée à la finance. L'exactitude des chiffres, la traçabilité et l'abstention passent avant le nombre de fonctionnalités.

## Exigences propres à la finance

- Les calculs sont faits par du code, pas par le modèle. La formule et les chiffres d'entrée sont affichés, chacun avec sa source.
- L'unité (milliers, millions), la devise et l'exercice fiscal sont explicites dans chaque réponse chiffrée.
- L'abstention est testée avec des questions dont la réponse est absente du corpus, ajoutées aux 150 questions de FinanceBench.

## Expérience utilisateur visée

1. L'utilisateur pose sa question ; l'entreprise et la période comprises par l'assistant sont affichées et corrigibles.
2. La réponse courte vient en premier, suivie du calcul détaillé s'il y en a un.
3. Un clic sur une citation ouvre le PDF à la bonne page, passage surligné.
4. En cas d'abstention, l'assistant dit ce qu'il a cherché et ce qui manque.
5. Une page présente les résultats de l'évaluation, erreurs comprises.
