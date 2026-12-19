# Guide de test de Predict-Label

Durée : environ 30 minutes (installation comprise). Tous ces tests ont été exécutés avant la livraison ; les résultats
attendus sont indiqués pour chaque étape.

## 0. Installation (une fois)

1. `setup.bat` → doit se terminer par « Installation terminée ».
2. `start.bat` → au premier lancement : « building the proxy corpus » puis « Training the model », puis le navigateur
   s'ouvre sur http://127.0.0.1:8000. Laisser la fenêtre ouverte tant que vous testez.

## 1. Vérification automatique

Lancer `test.bat` (dans une autre fenêtre, l'application peut rester ouverte). Résultats attendus :

- `smoke_test` : 8/8 vérifications réussies (la 8e analyse le vrai site pm.gov.tn ; si votre réseau ou le site bloque,
  seule celle-ci échoue) ;
- `pytest` : **64 passed** ;
- benchmark : 5 portails tunisiens analysés, résultats dans `benchmarks\benchmark-AAAAMMJJ-HHMM.md`.

## 2. Analyse d'un vrai site (CU1)

1. Page « Analyser un site » : cliquer sur un portail proposé (par exemple « Présidence du Gouvernement ») ou saisir une
   adresse, choisir le type de service, cliquer « Analyser le site ».
2. La page de progression affiche 4 étapes ; durée attendue : 15 à 90 s selon le site (objectif du cahier des charges :
   moins de 3 minutes).
3. Vérifier sur le résultat :
   - score, intervalle et verdict par rapport à 80/100 ;
   - le message « hors de la plage connue » apparaît souvent sur les vrais sites : c'est normal avec le corpus proxy ;
   - check-list d'éligibilité (conformes / à vérifier / non conformes) ;
   - critères bloquants : déplier un critère → exigence, problèmes fréquents, correction avec code ;
   - **simulateur** : cocher « Rendre le focus clavier visible » → le score simulé change ; « Appliquer le plan
     recommandé » coche les étapes du plan ;
   - « Télécharger le rapport PDF » → rapport avec plan d'action, check-list et conseils.
4. Tester une erreur : saisir `https://localhost:9` → message « Le site est injoignable » ; saisir `pas une url` → message
   de validation sous le champ.

## 3. Assistant (RAG)

1. Page « Assistant WCAG » : cliquer sur une question d'exemple.
2. Questions à essayer : « Quelles caractéristiques doit avoir un site pour obtenir le label WCAG ? », « Comment gérer une
   page en arabe et en français ? », « mon focus clavier a disparu », « 1.4.10 ».
3. Depuis un résultat, « Demander conseil à l'assistant » → bandeau « Contexte : analyse de… » ; demander « Que dois-je
   corriger en priorité sur mon site ? » → la réponse porte sur les critères bloquants du site.
4. Avec Ollama démarré sur le PC : le badge en haut à droite affiche « Ollama · nom-du-modèle ». Les réponses s'écrivent
   au fil de l'eau ; enchaîner « Comment corriger le contraste ? » puis « Et pour les boutons ? » : la 2e réponse tient
   compte de la 1re. Le bouton « Arrêter » coupe une réponse, « Nouvelle conversation » efface l'historique.
   Si le badge affiche « Réponses tirées des fiches » : vérifier qu'Ollama tourne (`ollama list` dans un terminal doit
   montrer au moins un modèle), puis recharger la page.

## 3 bis. Guide des critères

Page « Critères WCAG » : 50 critères (30 de niveau A, 20 de niveau AA) regroupés par principe. Tester la recherche
(« vidéo », « clavier », « 1.4.3 »), les filtres A / AA et « Seulement ceux vérifiés par Predict-Label » (16 critères).
Depuis un résultat d'analyse, le lien « Comprendre le critère… » d'un critère bloquant ouvre directement sa fiche.

## 4. Comparatif de portails (CU2)

Page « Comparatif » → « Charger les portails publics tunisiens » → « Lancer le comparatif ». Les 20 sites sont analysés
deux par deux (5 à 10 minutes). Attendu : classement, barres avec le seuil de 80, critères bloquants communs. Certains
sites peuvent échouer (injoignable, protection anti-robot) : ils sont signalés sans bloquer les autres.

En ligne de commande : `benchmark.bat` produit un tableau Markdown, un CSV et un PDF par site dans `benchmarks\`.

## 5. Historique et régression (CU3)

Analyser deux fois le même site, puis ouvrir « Historique » : le site apparaît avec 2 analyses et sa courbe. Une baisse de
5 points ou plus entre deux analyses est affichée comme « Régression » (dans l'historique, sur le résultat et dans le PDF).

## 6. Accessibilité de l'outil lui-même

- Naviguer uniquement au clavier (Tab, Maj+Tab, Entrée) : le focus est toujours visible (contour jaune), le lien
  « Aller au contenu » apparaît au premier Tab.
- Zoom à 400 % : pas de défilement horizontal, le menu devient un bouton « Menu ».
- Lors de nos tests, axe-core n'a relevé **aucune** violation WCAG 2.1 A/AA sur les 6 pages de l'interface.

## 7. Si quelque chose ne marche pas

| Symptôme | Piste |
|---|---|
| `setup.bat` : « Python 3.10 ou plus récent est requis » | installer Python 3.12 et cocher « Add Python to PATH » |
| « No matching distribution found for numpy==2.5.4 » | ancienne version de `setup.bat` avec Python 3.10 : relancer le nouveau `setup.bat` |
| « The saved model cannot be loaded here… retraining it » | normal avec Python 3.10 : le modèle est réentraîné (1 minute) |
| « Executable doesn't exist » (Chromium) | `.venv\Scripts\python -m playwright install chromium` |
| La page reste sur « Analyse en cours » plus de 3 minutes | site très lent : réessayer ou analyser une page intérieure |
| « Le site refuse les accès automatisés » | protection anti-robot (Cloudflare…) : limite connue |
| Port 8000 occupé | `start.bat --port 8080` |
