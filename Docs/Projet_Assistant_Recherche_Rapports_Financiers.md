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
- **Point d'attention** : une partie des questions renvoie à des documents cassés ou manquants. Il faut les identifier et documenter comment elles sont traitées.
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

