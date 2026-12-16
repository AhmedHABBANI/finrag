# Décisions

Une entrée par décision importante : date, choix, raison, alternatives écartées.

## 2026-12-16 — Initialisation
- **Choix** : Python 3.11+, uv, ruff, pytest, code dans `src/finrag`.
- **Pourquoi** : écosystème le plus complet pour le traitement de PDF, la recherche documentaire et l'évaluation.
- **Hypothèses à confirmer** : Python ; push direct sur `main` autorisé, push forcé interdit.

## 2026-12-16 — État réel de FinanceBench
Vérifié sur le dépôt `patronus-ai/financebench` (dernier commit : 3 décembre 2024).
- 150 questions, 32 entreprises, 84 documents, 12 013 pages (médiane 128,5, maximum 549).
- Les 84 PDF s'ouvrent et contiennent du texte. Aucun document cassé ou manquant n'a été constaté dans cette version, contrairement au point d'attention du cahier des charges.
- 189 extraits de preuve ; 35 questions en ont plusieurs. Les numéros de page annotés commencent à 0 et concordent avec le texte des PDF (comparaison par recouvrement de mots). 5 extraits ont un recouvrement inférieur à 80 % et restent à relire.
- `question_type` vaut `metrics-generated`, `domain-relevant` ou `novel-generated` (50 chacun). `question_reasoning` est vide pour 50 questions et souvent ambigu : la répartition extraction / calcul / raisonnement demandera une annotation de notre part.

## 2026-12-16 — Corpus complet
- **Choix** : indexer les 368 PDF, pas seulement les 84 cités par les questions.
- **Pourquoi** : plus réaliste, et proche du réglage « base partagée » de la littérature, donc comparable. Les 284 autres rapports servent de distracteurs.
- **Constaté** : 54 120 pages, 27,6 millions de mots, 530 pages presque vides, aucun PDF illisible, 8 PDF sans métadonnées.
- **Repères publiés, de source secondaire, à vérifier dans les articles** : 19 % de bonnes réponses pour la base partagée d'origine (2023) ; 42 à 55 % pour des travaux ultérieurs.

## 2026-12-16 — Modèles NVIDIA gratuits
- **Choix** : API compatible OpenAI `https://integrate.api.nvidia.com/v1`.
- **Candidats vus dans le catalogue** : `nvidia/nemotron-3.5-embed-1b` (recherche), `nvidia/nemotron-3-ultra-550b-a55b` (réponse), `z-ai/glm-5.3-flash` ou `moonshotai/kimi-k3.1-pro` (évaluation). À départager par un essai.
- **Risques** : limite d'environ 40 requêtes par minute selon des sources tierces, à lire dans le compte ; catalogue changeant ; conditions d'une démo publique non vérifiées.
- **Parades** : mettre en cache chaque réponse du modèle, enregistrer l'identifiant du modèle avec chaque résultat, garder le modèle configurable.

## Ouvert
- Clé API et limites réelles du compte, technologie de l'interface, hébergement de la démo, langue du README, échéance.
