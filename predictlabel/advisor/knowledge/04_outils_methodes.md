# Outils et méthodes de test

## Outils de test automatique
Critères:
- **axe DevTools** (extension navigateur, gratuite) : le moteur axe-core, celui qu'utilise Predict-Label ; peu de faux positifs.
- **WAVE** (WebAIM) : affiche les erreurs directement sur la page, pratique pour les contributeurs.
- **Lighthouse** (intégré à Chrome) : onglet « Accessibility », bon pour un premier aperçu, moins complet.
- **Colour Contrast Analyser** (TPGi) : mesure du contraste avec une pipette.
- **Predict-Label** : estime la note de labellisation et classe les critères bloquants.
Les tests automatiques ne détectent qu'une partie des problèmes ; ils se complètent toujours par des tests manuels.

## Tests manuels essentiels
Critères: 2.1.1, 2.1.2, 2.4.7, 2.4.3, 1.4.10, 1.4.4
1. **Clavier** : parcourir toute la page avec Tab et Maj+Tab ; vérifier que le focus est toujours visible, que l'ordre est logique, que tout est activable avec Entrée/Espace et qu'on ne reste jamais bloqué.
2. **Zoom** : zoomer à 200 % (texte lisible, rien ne se chevauche) puis à 400 % (pas de défilement horizontal).
3. **Lecteur d'écran** : NVDA (gratuit, Windows) avec Firefox ou Chrome ; écouter la page d'accueil et un formulaire complet. Touches utiles : H (titres), D (régions), K (liens), F (champs), T (tableaux), Insert+F7 (liste des liens).
4. **Images désactivées et CSS désactivé** : le contenu reste-t-il compréhensible et dans un ordre logique ?
5. **Formulaire avec erreurs** : soumettre volontairement un formulaire incomplet et vérifier que les erreurs sont décrites en texte et annoncées.

## Organiser la correction d'un site
Critères:
- Corriger d'abord le **gabarit commun** (en-tête, menu, pied de page, feuille de style) : une correction s'applique à toutes les pages.
- Traiter ensuite les **composants** réutilisés (cartes, formulaires, carrousels), puis les **contenus** (textes alternatifs, documents).
- Intégrer un test axe dans l'intégration continue (par exemple `@axe-core/playwright` ou `pa11y-ci`) pour éviter les régressions, et relancer Predict-Label à chaque sprint (cas d'usage CU3).
- Former les contributeurs : textes alternatifs, titres, liens explicites, documents accessibles.
