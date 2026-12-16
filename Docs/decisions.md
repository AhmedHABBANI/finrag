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

## Ouvert
- Périmètre de recherche, modèles, approche de référence, mesure de l'abstention, interface, langue.
