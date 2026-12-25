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
- **Constaté** : 366 PDF indexés, 53 901 pages. `INTEL_2023_8K_dated-2023-02-10` et `INTEL_2023_8K_dated-2023-08-16` sont tronqués : PDFium les refuse, ils sont exclus. Aucune question ne les utilise. 8 PDF n'ont pas de métadonnées.
- **Repère de 2023**, calculé depuis les notes humaines publiées par FinanceBench : GPT-4 Turbo obtient 29/150 (19,3 %) en base partagée et 75/150 (50 %) avec le bon rapport fourni.
- **Repères ultérieurs, de source secondaire, à vérifier** : 42 à 55 % en base partagée.

## 2026-12-16 — Modèles NVIDIA gratuits
- **Choix** : API compatible OpenAI `https://integrate.api.nvidia.com/v1`.
- **Candidats vus dans le catalogue** : `nvidia/nemotron-3.5-embed-1b` (recherche), `nvidia/nemotron-3-ultra-550b-a55b` (réponse), `z-ai/glm-5.3-flash` ou `moonshotai/kimi-k3.1-pro` (évaluation). À départager par un essai.
- **Risques** : limite d'environ 40 requêtes par minute selon des sources tierces, à lire dans le compte ; catalogue changeant ; conditions d'une démo publique non vérifiées.
- **Parades** : mettre en cache chaque réponse du modèle, enregistrer l'identifiant du modèle avec chaque résultat, garder le modèle configurable.

## 2026-12-16 — Référence simple (étape 1)
- **Choix** : une page = une unité de recherche et de citation ; BM25 sur le texte brut ; 10 pages données au modèle ; un seul appel, sans outil de calcul. Réponse : `nemotron-3-ultra`. Juge : `qwen4-35b`. PDFium plutôt que PyMuPDF, pour sa licence permissive.
- **Réglages mesurés** : `shared` (tout le corpus) et `single` (bon rapport fourni). Dans FinanceBench, « oracle » désigne autre chose : la bonne page fournie.
- **Juge** : 97,3 % d'accord avec les notes humaines sur 150 réponses (75 justes, 75 fausses) ; 4 désaccords.
- **Séparation dev / test** : par entreprise, 45 / 105 questions. Les réglages se font sur dev. Dev est plus facile que test avec la référence (13/45 contre 14/105) : ne pas comparer l'un à l'autre. Les erreurs des deux groupes ont été lues lors de l'analyse de la référence.

### Enseignements
- La recherche est le premier frein : toutes les pages de preuve sont trouvées pour 18 questions sur 150 en `shared`, 61 sur 150 en `single`. Quand elles le sont, 16/18 et 50/61 réponses sont justes.
- Les questions `metrics-generated` échouent presque toutes en `shared` (1/50) : leurs longues consignes noient le nom de l'entreprise et l'année.
- L'exercice fiscal est ambigu : pour Ulta Beauty, FinanceBench appelle FY2023 ce que l'entreprise appelle fiscal 2022.
- L'absence est mal interprétée : si la page de garde ne liste aucune dette cotée, la réponse attendue est « aucune », pas une abstention.
- Quelques réponses de référence sont discutables (par exemple la scission d'Upjohn par Pfizer au T2 2023). Elles ne sont pas modifiées.
- `citation_hit` est une borne basse : un même chiffre figure souvent sur plusieurs pages ou dans le rapport d'une autre année.

## 2026-12-17 — Recherche (étape 2)
- **Choix** : variante `rerank` : analyse de la question, BM25 + vecteurs fusionnés par rang (RRF), puis reclassement des 40 premières pages. Même prompt de réponse qu'à l'étape 1, pour isoler l'effet de la recherche.
- **Catalogue** : entreprise, type et période viennent du nom de fichier. L'entreprise filtre ; la période et le type favorisent sans exclure. Sans année dans la question, le rapport le plus récent est favorisé.
- **Unité** : la page reste le chunk, précédée d'une ligne « entreprise, type, exercice » pour les vecteurs (`nemotron-3.5-embed-1b`, 1 024 dimensions).
- **Sélection** : règle fixée avant la mesure, à exactitude égale sur dev on garde le plus simple. Dev : 13, 30, 36 et 38 justes sur 45 pour `bm25`, `targeted`, `hybrid` et `rerank`.
- **Résultat** : 122/150, dont 84/105 sur test. `hybrid` fait 119/150 : 7 questions gagnées et 4 perdues par le reclassement, écart non concluant.
- **Robustesse** : le reclassement a échoué sur 6 questions sur 150 (réponse coupée) ; le classement fusionné sert alors de repli. Le rapport compte ces échecs.
- **Temps** : `median_seconds` ne couvre que la réponse (19 s). Sur dev, l'analyse de la question prend environ 20 s et le reclassement 22 s, attente de débit comprise. Trop lent pour l'interface : à traiter, `hybrid` étant le repli rapide.

### Erreurs restantes (28 sur 150)
- **Définition financière différente de la référence** : quick ratio, fonds de roulement, intensité capitalistique. Afficher la formule et ses entrées rendrait l'écart visible.
- **Abstention à tort quand l'absence est la réponse** : dette cotée d'American Express.
- **Entreprise absente de la question** : « What drove the reduction in SG&A… in FY2023? » reçoit une réponse sur Amcor au lieu d'Ulta Beauty. L'assistant devrait demander l'entreprise.
- **Mauvaise période ou mauvais rapport** : « this 10K report » sans année, acquisitions de Pfizer.
- **Référence discutable** : scission d'Upjohn, terminée en 2020 selon le rapport. Non modifiée.

## 2026-12-17 — Réponse contrôlée et vitesse (étape 3)
- **Choix** : le modèle relève les chiffres et écrit les formules, le code calcule (`calc.py`), contrôle la présence de chaque chiffre sur sa page (`numbers.py`) et demande une seule correction en cas de défaut (`reliable.py`).
- **Pourquoi** : la traçabilité. Sur dev, l'exactitude est équivalente à la réponse simple (37 contre 38 sur 45).
- **Résultat sur 150 questions, à recherche identique** : 119 justes et 21 fausses avec contrôle, 116 et 24 sans. Écart non concluant. L'objectif de réduire nettement les erreurs n'est pas atteint.
- **Par rapport à l'étape 2** (122 justes, 23 fausses) : 3 réponses justes de moins, dont 2 questions sans nom d'entreprise où l'assistant demande maintenant une précision.
- **Limite du contrôle** : les 21 réponses fausses le passent toutes. Les chiffres existent, mais la définition, la période ou l'interprétation diffère de la référence.
- **Questions pièges** : 60 sur 60 refusées, avec ou sans contrôle. Elles ne départagent donc pas les deux versions. Leur caractère sans réponse est établi par le catalogue pour les entreprises et les périodes, et par jugement pour les 15 détails non publiés.
- **Correction issue du groupe test** : « JPM » n'était pas reconnu comme JPMorgan. Une question test en bénéficie (118 avant, 119 après).

### Vitesse
- **Cause** : la réflexion écrite par les modèles avant leur réponse. L'analyse de la question produisait environ 2 300 tokens pour 70 utiles.
- **Analyse et reclassement sans réflexion** : recherche en 2,6 s, contre une trentaine de secondes. Année et entreprise sont lues par du code, la consigne de reclassement est placée après les pages, et 15 pages sont transmises au lieu de 10. Page de preuve dans les 10 premières : 80,0 %, contre 88,0 % à l'étape 2.
- **Rédaction** : 55 s avec réflexion, 8 s sans (médiane sur 8 questions, un utilisateur). Sans réflexion : 111 justes et 31 fausses. Le mode approfondi reste donc le mode par défaut ; le mode rapide est une option.
- **Reproduire l'étape 2** : ses résultats utilisaient la réflexion pour l'analyse et le reclassement. Il faut repartir du commit `d6595ee`.

## 2026-12-17 — Ni base vectorielle, ni framework
- **Choix** : vecteurs dans un fichier `numpy` (53 901 × 1 024, 221 Mo), recherche exacte par produit scalaire, appels HTTP directs.
- **Pourquoi** : une recherche exacte prend environ 9 ms. Une base vectorielle n'accélérerait rien de perceptible et ajouterait un service. Sans framework, chaque étape reste visible et mesurable.
- **À revoir si** : millions de pages, ajouts en continu, plusieurs serveurs ou droits d'accès par client. Candidats : PostgreSQL + pgvector, ou Qdrant.

## 2026-12-19 — Interface web (étape 4)
- **Choix** : Next.js 16 (App Router, TypeScript, CSS simple) pour le site, FastAPI pour l'API, dans le même dépôt (`web/` et `src/finrag/api.py`). Maquette validée : tout en anglais, noir, blanc et `#751200`, mode approfondi par défaut.
- **Suivi en direct** : `POST /api/ask` renvoie un flux d'événements (`plan`, `pages`, `result` ou `error`). Les pages trouvées s'affichent après quelques secondes, avant la réponse.
- **Surlignage** : pdf.js affiche la page et donne la position de chaque texte. Le site y cherche les chiffres relevés par le modèle, dans leurs écritures possibles (`4,835`, `4835`, `(1,577)`).
- **Appels directs** : le site appelle l'API sur le port 8000, avec CORS limité à `localhost:3000` (variable `FINRAG_WEB_ORIGIN`). Pas de proxy Next, qui pourrait retenir le flux.
- **PDF** : servis par l'API, seulement pour les noms du catalogue, jamais à partir d'un chemin fourni.
- **Résultats** : la page d'évaluation lit `results/` et les notes humaines de FinanceBench. Aucun chiffre n'est écrit en dur.
- **Pannes** : le 19 décembre, NVIDIA a renvoyé « DEGRADED function cannot be invoked » pour le modèle de sens puis pour celui de réponse. Le site passe alors aux mots-clés seuls et l'affiche ; l'évaluation, elle, s'arrête (`Searcher(fallback=False)`). Une panne du modèle de réponse affiche un message clair.
- **Cache** : une réponse déjà calculée s'affiche en moins d'une seconde. Le site donne aussi la durée d'origine, pour ne pas suggérer une vitesse fausse.

## 2026-12-20 — Interface en conversation
- **Choix** : le site devient une conversation (historique à gauche, fil au centre, panneau Sources à droite), sur le modèle des assistants de chat, à la demande d'Ahmed. Thème clair, même palette. L'ancienne adresse `/ask?q=` redirige vers `/?q=`, qui ouvre une conversation avec cette question.
- **Historique dans le navigateur** (`localStorage`, 50 conversations) : pas de compte ni de base de données pour une démo. Les questions tournent hors des composants, donc une réponse continue si l'on passe sur la page d'évaluation ; une question interrompue par un rechargement est marquée comme telle.
- **Questions indépendantes** : chaque question d'une conversation est traitée seule, comme dans l'évaluation. Les questions de suivi (« Et en 2021 ? ») viendront ensuite, avec une réécriture de la question et des questions de test écrites pour le projet, car FinanceBench ne couvre pas ce cas.
- **Mode retenu** : le dernier mode choisi est gardé dans le navigateur ; approfondi par défaut.

## 2026-12-23 — Finition (étape 5)
- **README en anglais**, écrit pour un recruteur : résultats, fonctionnement, erreurs, choix techniques, captures. Le cahier des charges et ce journal restent en français.
- **Analyse des 21 erreurs** (`Docs/error-analysis.md`) : lecture une par une, classées par cause. Le classement est un jugement, pas une mesure : aucun score n'en est modifié.
- **Pas de vidéo** de démonstration, à la demande d'Ahmed : les captures du README suffisent.
- **Version stable** avant les améliorations progressives (questions de suivi, définitions des ratios, période manquante, signes).

## 2026-12-25 — Intention du message
- **Problème** : « Hey » recevait « Which company? ». Tout message était traité comme une question financière.
- **Choix** : un classifieur séparé (modèle rapide, réflexion coupée), lancé en parallèle de l'analyse de la question, donc sans attente en plus. Libellés : `filing_question`, `greeting`, `thanks`, `about`, `off_topic`. Les réponses aux messages hors rapports sont des textes fixes, sans appel au modèle de réponse.
- **Pourquoi séparé** : ajouter un champ à l'analyse existante aurait changé ses requêtes, donc la recherche mesurée. Séparé, rien ne bouge : l'évaluation complète relancée donne les mêmes 119/150 et 60/60 pièges, question par question (`results/step4-intent-*`).
- **Règle de sécurité dans le code** : un message où l'analyse trouve une entreprise reste une question sur les rapports, sauf s'il porte sur finrag lui-même. Dans le doute, le modèle répond `filing_question`.
- **Mesure** (`results/intents-v4`, jeu `eval/intents.jsonl` de 56 messages écrits pour le projet + les 150 questions et 60 pièges) : 150/150 questions FinanceBench et 59/60 pièges gardés sur le chemin des rapports, 52/56 messages du jeu bien classés (27/28 sur la partie test). Réglé en trois versions sur le groupe dev ; le test n'a servi qu'à la mesure finale.
- **Erreurs restantes** : « How many Big Macs did McDonald's sell in France? » (piège) est classé hors sujet, la réponse reste un refus ; « Can you read 10-Q filings? » reçoit « Which company? ».
- **Panne** : le 25 décembre, le modèle de réponse `nemotron-3-ultra` renvoie « Not Found » (peut-être retiré du catalogue NVIDIA) et la recherche par le sens est toujours « DEGRADED ». Seules les réponses en cache et les réponses directes fonctionnent.

## 2026-12-25 — Vecteurs de sens calculés sur la machine
- **Constat** : `nemotron-3.5-embed-1b` n'apparaît plus parmi les modèles « Free Endpoint » du catalogue NVIDIA ; l'API renvoie « DEGRADED » depuis le 19 décembre. Aucun modèle de vecteurs n'y reste gratuit.
- **Choix** : les poids officiels du même modèle (`nvidia/Nemotron-3.5-Embed-1B-BF16`, Hugging Face, licence OpenMDW), exécutés sur le processeur avec `sentence-transformers` et PyTorch. Les 2 048 dimensions sont réduites aux 1 024 premières puis renormalisées, comme le fait l'API. `FINRAG_EMBED=api` rétablit l'API.
- **Vérification** : sur les 153 requêtes des 45 questions dev, similarité cosinus entre vecteurs locaux et vecteurs de l'API mis en cache : minimum 0,9997 en bfloat16, 1,0000 en float32. Les 53 901 vecteurs de pages restent valables.
- **Vitesse** : float32 retenu, 1,6 s par question en médiane (4,2 s au maximum), contre 4,9 s en bfloat16. Chargement du modèle : environ 7 s, une fois.
- **Recherche** : les 15 premières pages du premier classement sont identiques pour les 45 questions dev ; seules des inversions de rang au-delà de la 12ᵉ place apparaissent, entre pages presque à égalité. Le reclassement par le modèle, sensible à l'ordre reçu, donne alors 88,9 % de bonne page dans les 10 premières au lieu de 84,4 % : du bruit, pas un gain. Les résultats publiés restent ceux des vecteurs de l'API, conservés en cache.
- **Coût** : PyTorch en dépendance (environ 1 Go) et 3 Go de poids dans `data/models/`, non versionnés. Le projet ne dépend plus d'un service externe pour la recherche.
- **Modèle de réponse** : `nemotron-3-ultra` est toujours listé « Free Endpoint » mais renvoie « Not Found » pour ce compte. En attente ; le site affiche un message clair.

## 2026-12-25 — Questions de suivi
- **Choix** : réécrire le dernier message en question autonome avec le modèle rapide (`followup.py`), à partir des 3 derniers échanges (question telle que comprise, réponse coupée à 300 caractères). La question réécrite suit le chemin habituel ; le modèle de réponse ne voit jamais la conversation.
- **Rejeté** : renvoyer tout l'historique au modèle de réponse. Chaque réponse s'appuie sur 15 pages, le contexte grossirait à chaque tour, et la recherche ne saurait toujours pas quoi chercher pour « Et en 2021 ? ».
- **Garde-fous en code** : un message complet (entreprise et année écrites, au moins 6 mots, ne commençant pas par « and », « what about »…) ou une politesse n'est pas réécrit. Le modèle reformulait sinon « Thanks! » en question sur AMD, ce qui l'aurait envoyé vers la recherche.
- **Mesure** : 40 conversations écrites pour le projet (`eval/followups.jsonl`), avec l'entreprise, l'année et le sujet attendus, ou le message inchangé. Réglages sur dev : 17/21 (v1), 17/21 (v2, réponse SAME), 20/21 (v3, garde-fous et exemples), 21/21 (v4). Mesure finale v4 : 38/40, dont 17/19 sur test. Les deux erreurs sont dans des conversations à plusieurs tours : une comparaison perd une des deux entreprises ; « Same for Costco » reprend l'année d'un échange plus ancien que le dernier.
- **Interface** : le site envoie les échanges terminés de la conversation ; la question réécrite s'affiche sous le message (« Read as … »). Le bouton de précision de l'entreprise reste inchangé ; répondre « Nike » dans le fil marche aussi.
- **Non mesuré** : l'effet sur les réponses finales, faute de modèle de réponse disponible (Ultra renvoie « Not Found »).

## 2026-12-25 — Modèle de réponse indisponible
- Nouvelle clé testée : `nemotron-3-ultra-550b-a55b` est listé pour la clé mais renvoie toujours « Not Found ». La panne est côté NVIDIA, pas la clé.
- Autres grands modèles gratuits testés (un appel chacun) : `nemotron-3.5-super-vl-120b-a12b` répond en 1,2 s ; `kimi-k3.1-pro`, `glm-5.3-flash`, `step-5-preview` et `minimax-m3.1-flash` dépassent 150 s.

## 2026-12-25 — Demander la période
- **Choix** : quand la question nomme une entreprise couverte sans année ni trimestre, un appel séparé du modèle rapide (`period.py`) décide s'il faut demander la période (« ask ») ou prendre le dernier rapport (« latest »). L'analyse de la question n'est pas modifiée : les plans en cache, la recherche et les réponses mesurées restent identiques.
- **Garde-fou en code** : une formulation de tendance ou de présent (historically, over the years, stable, still, current, latest…) garde le dernier rapport sans appeler le modèle, qui demandait sinon la période pour « stable over the years » et pour une question de FinanceBench sur Best Buy jusque-là juste.
- **Interface** : la demande propose les rapports de l'entreprise (un rapport annuel par année, plus le dernier rapport trimestriel s'il est plus récent). Choisir un rapport renvoie la question avec ce rapport ; taper « 2022 » passe par la réécriture des questions de suivi.
- **Bug corrigé** : « Q22023 » (trimestre collé à l'année) n'était pas lu comme 2023.
- **Mesure** : 30 questions sans période écrites pour le projet (`eval/periods.jsonl`, 15 « ask », 15 « latest »), exemples du prompt écrits sur « the company » pour ne recouper aucune question évaluée. v1 dev 14/16 ; v2 dev 16/16, puis mesure complète 28/30 dont test **12/14** (mesure aveugle de référence). v3 : ajout de « seasonal or cyclical » et « locations » après un essai dans le site (« Is Boeing's business cyclical? » demandait la période) ; ce changement touche aussi une erreur du groupe test (PG&E), donc v3 (29/30, test 13/14) n'est plus aveugle.
- **FinanceBench** (`step5-period-shared`, rejoué depuis le cache) : 119 justes inchangées, 19 fausses, 6 abstentions, 6 demandes. Trois questions demandent la période : les deux Pfizer fausses et Foot Locker « new CEO » (abstention avant). Pièges (`step5-period-traps`) : 60/60 refusés ; Stranger Things demande la période au lieu de refuser.
- **Publication** : le tableau du README reste la mesure v1.0 ; la mesure avec demande de période est donnée à côté.

## 2026-12-25 — Super remplace Ultra pour les réponses
- **Contexte** : `nemotron-3-ultra-550b-a55b` renvoie toujours « Not Found ». `nemotron-3.5-super-vl-120b-a12b` est le seul autre grand modèle gratuit qui répond en temps raisonnable.
- **Réponses coupées** : Super raisonne parfois au-delà de 8 000 jetons et la réponse était coupée (4 questions dev sur 45). Une seule reprise à 16 000 jetons quand la réponse est coupée (`TruncatedResponse`). Les réponses d'Ultra en cache ne sont pas touchées : aucune n'était coupée.
- **Mesure dev** (`step6-super-dev-v2`) : 38 justes, 5 fausses, 1 abstention, 1 demande, contre 37/6/1/1 pour Ultra ; temps médian 30 s contre 38 s.
- **Mesure complète** (`step6-super-shared`, avec la demande de période) : 119 justes, 17 fausses, 8 abstentions, 6 demandes, contre 119/19/6/6 pour Ultra (`step5-period-shared`) ; test 81/105 contre 82/105. Pièges (`step6-super-traps`) : 60/60 refusés. Écarts question par question : 4 fausses deviennent justes, 3 justes deviennent fausses, 2 passent en abstention. Différence non significative : Super est au moins aussi bon et plus rapide.
- **Choix** : Super devient le modèle de réponse par défaut ; `FINRAG_ANSWER_MODEL` permet d'en mesurer un autre. Le tableau principal du README reste la mesure v1.0 (Ultra), la mesure Super est donnée à côté. Le mode rapide n'a pas été remesuré.

## 2026-12-25 — Hébergement de la démo
- **Contrainte** : gratuit, sans carte bancaire. L'API a besoin de 4 à 6 Go de mémoire (modèle de vecteurs de 3 Go, index, vecteurs des pages).
- **Rejeté** : Render, Koyeb (512 Mo gratuits), Back4app (256 Mo), Railway (essai limité), Oracle Cloud et Google Cloud Run (carte bancaire demandée), Space Docker Hugging Face (réservé aux comptes payants).
- **Choix** : l'API dans un Space Hugging Face gratuit sur ZeroGPU (Gradio obligatoire, Python 3.12, torch ≤ 2.13), le site sur Vercel (offre Hobby). Les routes FastAPI de finrag sont ajoutées à l'application Gradio (`deploy/space/app.py`) ; `deploy/push_space.py` envoie le code.
- **Essai** (Space jetable) : la carte graphique n'est prêtée qu'aux appels passant par l'interface Gradio, pas aux routes de l'API. Les vecteurs sont donc calculés sur le processeur du Space : 0,18 s pour 3 requêtes, sans quota de carte graphique.
- **Données** : index, texte des pages, PDF, liste des rapports et questions publiques dans un dépôt de données Hugging Face privé (`ahmedhabbani/finrag-data`, 1,2 Go, licence CC BY-NC 4.0 rappelée), téléchargé au démarrage avec une clé en lecture seule. Les questions publiques ne servent qu'à la page d'évaluation (réponse attendue des erreurs).
- **Mesure** : démarrage en environ 50 s (données 17 s, moteur 19 s) ; « 3M capital expenditure FY2018 » répond 1 577 M$ en 20 s, page 60 vérifiée.
- **Clés** : clé NVIDIA et clé Hugging Face en lecture seule dans les secrets du Space, jamais dans le code.

## 2026-12-25 — Limites d'usage de la démo
- **But** : une fois le Space public, n'importe qui peut appeler l'API et consommer la clé NVIDIA gratuite.
- **Choix** (`limits.py`) : fenêtres glissantes en mémoire, 10 questions par heure et par visiteur, 200 par jour au total ; réponse 429 avec la raison et le délai, affichée telle quelle par le site. Désactivées par défaut ; le Space les active (`FINRAG_LIMIT_PER_HOUR`, `FINRAG_LIMIT_PER_DAY`).
- **Visiteur** : la dernière adresse de `X-Forwarded-For`, celle qu'ajoute le relais de Hugging Face. Vérifié sur le Space : une adresse envoyée par le client reste avant celle du relais, et `X-Real-IP` est recopié tel quel (falsifiable). Essai en ligne : la 11ᵉ question de l'heure est refusée, y compris avec un `X-Forwarded-For` inventé.
- **Limite connue** : un redémarrage du Space remet les compteurs à zéro. Le plafond du jour reste la vraie protection de la clé.

## 2026-12-25 — Exemples enregistrés
- **But** : le premier clic d'un visiteur sur un exemple ne doit dépendre ni du réveil du serveur (environ 1 min), ni de NVIDIA.
- **Choix** : les réponses des 4 exemples sont enregistrées en posant les questions au Space (`deploy/record_examples.py`) et livrées avec le site (`web/lib/examples.json`). Le site les rejoue étape par étape (question comprise, pages, réponse) en 8 s environ au lieu de 27 à 61 s, et le pied de la réponse dit « example recorded from the live system » avec la vraie durée. Une question tapée, ou « Try again », passe par le serveur.
- **Rejeté** : une réponse instantanée (ne montre pas le travail fait) ; livrer les PDF avec le site (ils entreraient dans le dépôt public). La page du PDF s'affiche donc quand le serveur est réveillé.
- **Constat** : en ligne, « Is 3M a capital-intensive business based on FY2022 data? » a répondu « Yes, moderately » (mesure : « No », jugé juste). Le Space n'a pas le cache des évaluations et les modèles NVIDIA ne sont pas parfaitement reproductibles : l'analyse de la question a changé, la recherche a ramené d'autres pages, et la conclusion a basculé sur les mêmes chiffres. Les mesures décrivent une exécution, pas chaque réponse en ligne. L'exemple est remplacé par Adobe (conversion du flux de trésorerie disponible), dont la réponse en ligne correspond à la référence.

## 2026-12-26 — Contrôles automatiques sur GitHub
- **Choix** : GitHub Actions lance `checks/check.sh` (lint, format, tests, types du site) à chaque push sur `main` et à chaque pull request ; badge dans le README.
- **Sans données** : les tests tournent sans `data/`, absent du dépôt. Deux tests de l'API chargeaient le vrai index sans en avoir besoin ; ils utilisent maintenant le faux moteur (et passent en 1 s au lieu de 5 en local).
- **PyTorch** : sur Linux, la version pour processeur publiée par PyTorch (`torch 2.16.0+cpu`), au lieu de celle de PyPI qui tire 15 paquets NVIDIA pour cartes graphiques (plusieurs Go inutiles). Windows et macOS gardent PyPI ; l'environnement local ne change pas.

## Ouvert
