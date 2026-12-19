# Revue complète du projet Predict-Label (CAD-eAcc-A2)

Revue réalisée le 19 décembre 2026 sur le dépôt `Frozedy/predict-label` (commit `a89403d`), au regard du cahier des
charges CAD-eAcc-A2 (IDEA LAB). Elle couvre ce qui existait, ce qui a été corrigé, ce qui a été ajouté, le test sur des
sites tunisiens réels et ce qui reste à faire.

## 1. Synthèse

Le prototype existant était **bien conçu** : chaîne d'extraction unique pour l'entraînement et le service, validation
croisée groupée par organisation, jeu de test verrouillé avec journal d'accès, intervalle de prédiction conforme,
explications SHAP ramenées aux critères WCAG, rapport PDF balisé, 31 tests. Mais il **ne pouvait pas démarrer** depuis
le dépôt : le module `predictlabel/data` (génération du corpus et ingestion) n'avait jamais été versionné.

Après intervention :

- le projet démarre et les **64 tests passent** (31 d'origine adaptés, 33 nouveaux) ;
- le modèle atteint l'objectif MAE ≤ 10 sur le corpus proxy (voir §4) ;
- une interface **Angular** professionnelle remplace l'interface minimale ; elle passe axe-core sans violation ;
- un **assistant RAG** répond aux questions sur l'accessibilité et la labellisation, avec sources ;
- le **plan d'action simulé** (CU1), le **comparatif** (CU2) et l'**historique avec alerte de régression** (CU3) sont implémentés ;
- le modèle a été **testé sur 3 portails publics tunisiens réels**, ce qui a révélé et permis de corriger des biais du corpus proxy.

## 2. Conformité au cahier des charges

| Exigence | Avant | Après |
|---|---|---|
| Modèle RF / XGBoost (+ LightGBM), MAE ≤ 10 | code présent, non exécutable | exécuté ; Ridge retenu (MAE CV et test verrouillé sous 10, voir §4) |
| 5 critères WCAG bloquants classés (SHAP) | oui | oui + fiche de correction par critère |
| Interface de saisie, rapport < 3 minutes | interface HTML minimale | Angular (6 pages), 15 à 90 s mesurées par site |
| Validation sur 30 dossiers réservés | protocole présent | exécuté sur le proxy ; à rejouer sur les 30 dossiers UGE |
| Features statiques / dynamiques / contextuelles | oui | + liens et alternatives génériques en arabe ; comptages en échelle log |
| Corpus ≥ 150 dossiers annotés (D1.1) | générateur manquant | 217 dossiers proxy (187 entraînement, 30 verrouillés) ; ingestion des vrais dossiers prête |
| Modèle sérialisé (D2.1), rapport d'évaluation (D2.2) | oui | régénérés |
| Prototype d'interface (D3.1), modèle de rapport PDF (D3.2) | oui | refaits : plan d'action, check-list, conseils, régression dans le PDF |
| Rapport de validation (D4.1) | oui | régénéré |
| CU1 plan d'action priorisé pour atteindre 80/100 | non | simulateur « what-if » et plan glouton gain/effort |
| CU2 comparaison de portails | non | page Comparatif + commande `benchmark` + liste de 20 portails tunisiens |
| CU3 alerte de régression | non | historique SQLite, régression ≥ 5 points signalée |
| Tests utilisateurs (5 responsables), satisfaction ≥ 3,5/5 | — | à organiser : voir `docs/GUIDE_TEST.md` |

## 3. Problèmes trouvés dans le code existant, et corrections

### Bloquant

1. **Module `predictlabel/data` absent du dépôt.** La règle `data/` du `.gitignore` excluait aussi `predictlabel/data/`.
   `run.py`, `build-corpus`, `train` et 4 fichiers de tests sur 6 échouaient à l'import. Le module a été **réécrit**
   (`proxy.py`, `ingest.py`) en respectant les interfaces attendues par la CLI, l'entraînement et les tests, et la règle
   est devenue `/data/` (dossier racine seulement).

### Importants

2. **SSRF** : l'API acceptait n'importe quelle URL, y compris `localhost` ou le réseau interne du serveur. Ajout d'un
   garde (`PL_BLOCK_PRIVATE_URLS=1`, activé dans Docker) qui refuse les adresses privées, avec test.
3. **Analyses perdues au redémarrage** : les tâches n'existaient qu'en mémoire. Elles sont maintenant enregistrées
   (SQLite) et retrouvées après redémarrage, rapport PDF compris.
4. **Extrapolation sur les vrais sites** : les comptages (id dupliqués, erreurs axe, régions) étaient utilisés tels quels ;
   un vrai site en a souvent 5 à 10 fois plus que les sites d'entraînement. Ils passent désormais en `log1p` (voir §5).
5. **Bilinguisme ignoré** : les intitulés de liens génériques n'étaient reconnus qu'en français et en anglais. Ajout de
   l'arabe (« اضغط هنا », « المزيد »...) et des alternatives génériques (« صورة »).

### Mineurs

6. Le README et l'interface étaient en anglais pour des utilisateurs francophones : tout est en français.
7. Le plan d'action plantait si les mesures contenaient un champ non numérique (trouvé pendant le test réel) : corrigé et testé.
8. Le générateur proxy avait des caractéristiques constantes (`skip_link`, `aria_usage_ratio`, `third_party_scripts`) :
   le lien d'évitement n'était jamais écrit dans la page. Corrigé.

## 4. Modèle : résultats et limites

Résultats sur le corpus proxy (scores simulés) :

| Indicateur | Valeur | Objectif |
|---|---|---|
| Modèle retenu | Ridge (régression linéaire régularisée) | — |
| MAE en validation croisée groupée (187 dossiers, 60 organisations) | **6,49** (IC 95 % 5,7 – 7,3) | ≤ 10 |
| MAE de référence (moyenne) | 15,07 | — |
| XGBoost / LightGBM / Random Forest | 7,20 / 7,31 / 8,10 | — |
| MAE sur les 30 dossiers verrouillés (10 organisations jamais vues) | **7,71** (IC 95 % 5,8 – 10,1) | ≤ 10, atteint |
| Accord sur le seuil de 80/100 | 87 % | — |
| Couverture de l'intervalle à 90 % (± 13,5 points) | 87 % | 90 % |
| Recouvrement des 5 critères bloquants avec la référence | 62 % | — |

Le modèle linéaire bat les modèles d'arbres : avec moins de 200 dossiers, c'est attendu, et c'est un avantage
(stable, explicable, pas de sur-apprentissage : MAE d'entraînement 5,45 contre 1,74 pour LightGBM). Avec de vrais
dossiers, plus nombreux et moins linéaires, la comparaison est à refaire : le protocole le fait automatiquement.
La borne haute de l'IC de la MAE sur le jeu verrouillé (10,1) touche l'objectif : avec 30 dossiers, l'incertitude est grande.

Limites à garder en tête :

- **Le corpus est simulé.** Le score cible est construit par une formule (taux de critères WCAG satisfaits, pondérés A/AA,
  plus des critères non mesurables et un bruit). Les métriques valident la chaîne de traitement, pas la précision réelle.
  La priorité absolue reste la convention de données avec l'UGE (livrable D1.2) ; le pipeline est prêt :
  `python -m predictlabel build-corpus --manifest dossiers_uge.csv` (colonnes décrites dans `predictlabel/data/ingest.py`).
- **Intervalle de largeur fixe** (± constante) : un intervalle conditionnel (régression quantile conformalisée) serait plus
  informatif, plus étroit pour les sites typiques et plus large pour les sites atypiques.
- **3 pages analysées**, choisies dans l'ordre des liens : souvent des pages du même gabarit. Mieux : viser des gabarits
  différents (contact, formulaire, recherche, démarche) comme le recommande WCAG-EM.
- Le critère **4.1.1** (identifiants dupliqués) est obsolète en WCAG 2.2 ; à confirmer avec l'UGE s'il compte encore.

## 5. Test sur des sites tunisiens réels

Le réseau de l'environnement de développement bloque les domaines `.tn`. Le test a donc été fait dans le navigateur
intégré du poste de l'utilisateur (connexion réelle), avec **les mêmes mesures que le pipeline** : axe-core 4.10 avec les
mêmes règles WCAG 2.0/2.1 A et AA, un portage JavaScript de l'extracteur statique (vérifié identique au Python sur 64 pages,
0 écart), un vrai parcours au clavier (40 appuis sur Tab) et un test de redistribution à 320 px. Une seule page (l'accueil)
par site, alors que l'application en analyse 3.

| Site (page d'accueil) | Score prédit | Intervalle | Critères bloquants principaux | Défauts mesurés marquants |
|---|---|---|---|---|
| idaraty.tn | **81,4** | 67,9 – 94,8 | 1.4.10, 2.4.1, 3.3.2 | défilement horizontal à 320 px, 15 SVG sans alternative, iframes sans titre, pas de lien d'évitement |
| pm.gov.tn | **64,9** | 51,4 – 78,4 | 4.1.1, 2.4.7, 4.1.2, 2.4.1 | 19 id dupliqués, 39 % de boutons sans nom, 12 % de liens vides, focus visible sur 5 % des éléments |
| cnss.tn | **66,4** | 52,9 – 79,9 | 4.1.1, 1.3.1, 4.1.2, 3.3.2 | 1/3 des images sans `alt`, champs sans étiquette, tableau sans en-têtes, `lang="ar-SA"`, pas de `viewport` |

Plans d'action proposés par l'outil : pm.gov.tn atteindrait 80/100 en 2 étapes (identifiants uniques, nommer les
boutons-icônes), la CNSS en 2 étapes (identifiants, en-têtes de tableau), Idaraty y est déjà (structure et
alternatives pour consolider). Ces scores sont des estimations d'un modèle entraîné sur des données simulées :
ils ne disent pas la note que donnerait la commission.

Ce que le test réel a appris :

- Les **classements sont cohérents** avec les défauts observés : Idaraty, qui a le moins de défauts mesurés, obtient le
  meilleur score ; la CNSS (champs sans étiquette, images sans alternative, 10 erreurs axe critiques) et le portail de
  la Présidence du Gouvernement (19 id dupliqués, 39 % de boutons sans nom, focus visible sur 2 éléments sur 40) sont sous 80.
- **Biais corrigés** grâce à ce test : avant correction, 19 id dupliqués coûtaient à eux seuls −13 points (effet linéaire
  hors de la plage d'entraînement) ; et 4 caractéristiques sur 30 sortaient de la plage connue sur chaque site, car les
  sites proxy n'avaient pas de champ de recherche dans l'en-tête, peu d'attributs ARIA et peu de régions.
- Défauts réels typiques, qui alimentent la base de l'assistant : boutons-icônes sans nom, liens vides (icônes de réseaux
  sociaux), contour de focus supprimé, `lang="ar-SA"` sur un site tunisien, absence de balise `viewport`, SVG sans
  alternative, iframes sans titre, défilement horizontal à 320 px.
- Pour un test complet sur vos postes : `benchmark.bat` (20 portails, 3 pages chacun, un PDF par site).

## 6. Ajouts

| Ajout | Fichiers | Intérêt |
|---|---|---|
| Interface Angular 22 (6 pages, accessible, responsive) | `frontend/`, compilée dans `predictlabel/serving/web/` | interface professionnelle, sans Node.js pour l'utilisateur |
| Assistant RAG | `predictlabel/advisor/` | conseils sourcés ; conversation en direct avec Ollama (détecté automatiquement), mode fiches hors ligne |
| Guide des 50 critères WCAG 2.1 | `predictlabel/advisor/criteria_guide.json`, page `/criteres` | chaque critère : ce que c'est, à quoi ça sert, comment l'assurer |
| Plan d'action et simulateur | `predictlabel/serving/planner.py`, `POST /analyses/{id}/simulate` | CU1 : quelles corrections pour atteindre 80/100 |
| Check-list d'éligibilité | `planner.checklist` | « mon site a-t-il le profil d'un site labellisable ? » |
| Historique et régressions | `predictlabel/serving/history.py` | CU3, analyses conservées après redémarrage |
| Comparatif | `POST /benchmarks`, `python -m predictlabel benchmark`, `sites_tn.csv` | CU2 |
| Rapport PDF enrichi | `predictlabel/reports/template.html` | plan, check-list, conseils, régression |
| Vérification d'installation | `scripts/smoke_test.py`, `test.bat` | test en une commande |
| Docker (+ Ollama) | `Dockerfile`, `docker-compose.yml` | déploiement sur un serveur |
| Garde SSRF | `api.check_target` | sécurité en déploiement |

## 7. Recommandations pour la suite (par priorité)

1. **Obtenir les dossiers UGE** (convention D1.2), les ingérer, réentraîner, puis rejouer `evaluate-final` une seule fois
   sur les 30 dossiers réservés. Tant que ce n'est pas fait, présenter le score comme une tendance.
2. **Calibrer sur des audits réels** : faute de dossiers UGE à court terme, faire auditer manuellement 20 à 30 portails
   (grille WCAG 2.1 AA) par des étudiants partenaires (ENIT, ENSI, ESPRIT) et s'en servir comme premier corpus réel.
3. **Mesures à ajouter** : cohérence `lang` / langue réelle du texte (arabe/français), présence de `meta viewport`,
   documents PDF liés (balisés ou non), vidéos sans sous-titres (`<track>`), carrousels sans pause, `autocomplete` sur les
   champs personnels (1.3.5).
4. **Choix des pages** : échantillonner des gabarits différents et au moins une page de démarche.
5. **Intervalle conditionnel** (CQR) et suivi de la dérive (les sites changent entre le dépôt et l'instruction).
6. **Tests utilisateurs** avec 5 responsables de projets publics (KPI satisfaction ≥ 3,5/5) en suivant `docs/GUIDE_TEST.md`.
7. **Production** : authentification, file de tâches (RQ/Celery) si plusieurs utilisateurs, limite de débit, journalisation.
8. **Interface en arabe** (RTL) : la structure Angular le permet (fichiers de messages), à prévoir avant un déploiement national.
