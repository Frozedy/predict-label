# Critères WCAG 2.1 mesurés par Predict-Label

## 1.1.1 Contenu non textuel (niveau A)
Critères: 1.1.1
Exigence : toute image porteuse d'information a une alternative textuelle (attribut `alt`) qui transmet la même information. Les images décoratives ont un `alt=""` vide pour être ignorées par les lecteurs d'écran.
Problèmes fréquents :
- images sans attribut `alt` (logos, pictogrammes de services, bannières d'actualité) ;
- `alt` générique ou inutile : « image », « photo », « logo », ou le nom du fichier (`banniere_2024.jpg`) ;
- images de texte (affiches, communiqués scannés) dont le texte n'est repris nulle part ;
- icônes en police (Font Awesome) ou SVG utilisés comme bouton sans nom accessible ;
- CAPTCHA image sans alternative.
Comment tester : désactiver les images ou utiliser axe / WAVE ; vérifier chaque `alt` en se demandant « que dirait-on au téléphone à quelqu'un qui ne voit pas l'image ? ».
Correction :
```html
<img src="logo-ministere.png" alt="Ministère de la Santé - accueil">
<img src="separateur.png" alt="">            <!-- décorative -->
<svg role="img" aria-label="Télécharger le formulaire">...</svg>
```
Indicateurs Predict-Label : `img_alt_missing_ratio`, `img_alt_generic_ratio`, nœuds axe `image-alt`.
Effort typique : faible (quelques heures dans le gabarit + consigne aux contributeurs du CMS).

## 1.3.1 Information et relations (niveau A)
Critères: 1.3.1
Exigence : la structure visible (titres, listes, tableaux, formulaires, régions) est aussi exprimée dans le code, pour que les technologies d'assistance la restituent.
Problèmes fréquents :
- titres simulés par du texte en gras au lieu de `<h1>`–`<h6>` ;
- tableaux de données sans cellules d'en-tête `<th>` ni `scope` ;
- champs de formulaire non reliés à leur étiquette ;
- mise en page uniquement à base de `<div>` sans régions (`<header>`, `<nav>`, `<main>`, `<footer>`) ;
- listes de liens écrites avec des `<br>` au lieu de `<ul><li>`.
Comment tester : extension « HeadingsMap », inspection du DOM, lecteur d'écran NVDA (touche H pour les titres, D pour les régions, T pour les tableaux).
Correction :
```html
<table>
  <caption>Délais de délivrance des documents</caption>
  <tr><th scope="col">Document</th><th scope="col">Délai</th></tr>
  <tr><td>Extrait de naissance</td><td>48 h</td></tr>
</table>
```
Indicateurs Predict-Label : `table_header_ratio`, `landmarks`, `heading_skips`, `input_label_ratio`.

## 1.4.3 Contraste minimum (niveau AA)
Critères: 1.4.3
Exigence : rapport de contraste d'au moins 4,5:1 entre le texte et son fond (3:1 pour le texte de grande taille : 24 px, ou 18,66 px en gras).
Problèmes fréquents :
- texte gris clair sur fond blanc (dates d'actualités, pieds de page, mentions) ;
- texte blanc sur photo ou sur dégradé (bannières, carrousels) ;
- liens colorés (rouge, doré, vert de la charte) trop pâles ;
- texte de substitution (`placeholder`) gris utilisé comme seule étiquette.
Comment tester : Colour Contrast Analyser (TPGi), onglet Accessibilité des DevTools, règle axe `color-contrast`.
Correction : foncer les couleurs de texte dans la charte (par ex. `#767676` est le gris le plus clair qui passe 4,5:1 sur blanc) ; ajouter un voile sombre derrière le texte posé sur une image.
```css
.date-actualite { color: #595959; }               /* 7:1 sur blanc */
.banniere-texte { background: rgba(0,0,0,.65); color: #fff; }
```
Indicateurs Predict-Label : `contrast_fail_ratio`, nœuds axe `color-contrast`.
Effort typique : faible à moyen (feuille de style centrale).

## 1.4.10 Redistribution (Reflow, niveau AA)
Critères: 1.4.10
Exigence : le contenu reste lisible sans défilement horizontal à 320 px de large (équivalent d'un zoom à 400 %).
Problèmes fréquents : largeur fixe du `body` ou du conteneur (`width: 1200px`), tableaux de mise en page, menus non adaptatifs, iframes de cartes à largeur fixe.
Comment tester : zoom navigateur à 400 % sur un écran de 1280 px, ou mode responsive des DevTools à 320 px.
Correction : `max-width` au lieu de `width`, grilles flexibles (`flex-wrap`, `grid` avec `minmax`), `img, iframe { max-width: 100%; }`, menu repliable.
Indicateurs Predict-Label : `reflow_overflow`.

## 2.1.1 Clavier (niveau A)
Critères: 2.1.1
Exigence : toutes les fonctionnalités sont utilisables au clavier seul.
Problèmes fréquents : éléments cliquables construits en `<div onclick>` ou `<span>`, menus déroulants qui ne s'ouvrent qu'au survol de la souris, sélecteurs de date et carrousels non pilotables, cartes interactives.
Comment tester : débrancher la souris ; parcourir la page avec Tab, Maj+Tab, Entrée, Espace et les flèches.
Correction : utiliser les éléments natifs `<button>` et `<a href>` ; sinon `role="button"`, `tabindex="0"` et gestion des touches Entrée/Espace.
Indicateurs Predict-Label : `tab_coverage`, règles axe liées au clavier.

## 2.1.2 Pas de piège au clavier (niveau A)
Critères: 2.1.2
Exigence : le focus clavier peut toujours sortir d'un composant.
Problèmes fréquents : fenêtres modales qui retiennent le focus sans touche Échap, lecteurs vidéo ou widgets tiers (chat, cartes) qui capturent la touche Tab, scripts qui appellent `preventDefault()` sur Tab.
Correction : ne jamais bloquer Tab ; dans une modale, boucler le focus à l'intérieur mais fermer avec Échap et rendre le focus à l'élément d'origine.
Indicateurs Predict-Label : `keyboard_trap` (un piège détecté sur une seule page suffit à faire échouer le critère).

## 2.4.1 Contourner des blocs (niveau A)
Critères: 2.4.1
Exigence : un moyen permet de sauter les blocs répétés (en-tête, menu) pour aller au contenu principal.
Problèmes fréquents : pas de lien d'évitement, ou lien présent mais pointant vers une ancre inexistante ; absence de région `<main>`.
Correction :
```html
<a class="evitement" href="#contenu">Aller au contenu</a>
...
<main id="contenu" tabindex="-1">...</main>
```
Le lien peut être masqué visuellement tant qu'il n'a pas le focus.
Indicateurs Predict-Label : `skip_link`, `landmarks`.

## 2.4.2 Titre de page (niveau A)
Critères: 2.4.2
Exigence : chaque page a un `<title>` qui décrit son sujet ou sa fonction.
Problèmes fréquents : titre absent, identique sur toutes les pages (« Accueil »), ou titre du CMS par défaut. Dans une application Angular/React, le titre ne change pas quand on change de route.
Correction : format recommandé « Sujet de la page - Nom du site ». En Angular, utiliser le `TitleStrategy` ou la propriété `title` des routes.
Indicateurs Predict-Label : `has_title`.

## 2.4.3 Parcours du focus (niveau A)
Critères: 2.4.3
Exigence : l'ordre de tabulation suit un ordre logique.
Problèmes fréquents : `tabindex` positifs (1, 2, 3...) qui bouleversent l'ordre naturel ; contenu réordonné visuellement en CSS (`order`, `float`) ; focus non déplacé à l'ouverture d'une modale.
Correction : supprimer tous les `tabindex` supérieurs à 0, ordonner le code source comme l'ordre visuel.
Indicateurs Predict-Label : `positive_tabindex`.

## 2.4.4 Fonction du lien (selon le contexte, niveau A)
Critères: 2.4.4
Exigence : la fonction de chaque lien se comprend à partir de son intitulé (ou de son contexte immédiat).
Problèmes fréquents : liens « cliquez ici », « en savoir plus », « lire la suite » répétés ; liens-icônes (réseaux sociaux, télécharger) sans nom ; liens vers des PDF sans indication de format et de poids.
Correction :
```html
<a href="/guide.pdf">Télécharger le guide des démarches (PDF, 1,2 Mo)</a>
<a href="/actu/42">Lire la suite<span class="sr-only"> : ouverture du guichet unique</span></a>
<a href="https://facebook.com/..." aria-label="Page Facebook du ministère"><svg aria-hidden="true">...</svg></a>
```
Indicateurs Predict-Label : `generic_link_ratio`, `empty_link_ratio`, règle axe `link-name`.

## 2.4.6 En-têtes et étiquettes (niveau AA)
Critères: 2.4.6
Exigence : les titres et étiquettes décrivent le sujet ou la fonction. La hiérarchie des titres est cohérente (un `h1` par page, pas de saut de niveau).
Problèmes fréquents : niveaux sautés (h2 puis h5) choisis pour la taille de police ; plusieurs `h1` ; titres vides.
Correction : choisir le niveau selon la structure, la taille se règle en CSS.
Indicateurs Predict-Label : `heading_skips`, `single_h1`.

## 2.4.7 Visibilité du focus (niveau AA)
Critères: 2.4.7
Exigence : l'élément qui a le focus clavier est visible.
Problèmes fréquents : `outline: none` ou `*:focus { outline: 0 }` dans la feuille de style (souvent hérité d'un reset CSS ou d'un thème WordPress) sans style de remplacement.
Correction :
```css
:focus-visible { outline: 3px solid #0b4f9c; outline-offset: 2px; }
```
Indicateurs Predict-Label : `focus_visible_ratio`.
Effort typique : très faible (une règle CSS), gain souvent important.

## 3.1.1 Langue de la page (niveau A)
Critères: 3.1.1
Exigence : la langue principale de la page est déclarée sur `<html>`.
Problèmes fréquents : attribut `lang` absent ; `lang="en"` laissé par défaut sur une page en français ou en arabe ; version arabe servie avec `lang="fr"`.
Correction : `<html lang="fr">` pour la version française, `<html lang="ar" dir="rtl">` pour la version arabe.
Indicateurs Predict-Label : `has_lang`, règle axe `html-has-lang`.
Effort typique : très faible.

## 3.1.2 Langue d'un passage (niveau AA)
Critères: 3.1.2
Exigence : les passages dans une autre langue que celle de la page sont balisés.
Problèmes fréquents sur les portails tunisiens : blocs en arabe dans une page française (nom du ministère, slogans, liens « عربي ») sans `lang="ar"`, ce qui fait lire l'arabe par une voix française.
Correction : `<span lang="ar" dir="rtl">وزارة الصحة</span>` ; le lien de changement de langue : `<a href="/ar" lang="ar" hreflang="ar">العربية</a>`.

## 3.3.2 Étiquettes ou instructions (niveau A)
Critères: 3.3.2
Exigence : chaque champ de formulaire a une étiquette visible et, si besoin, des instructions (format attendu, champs obligatoires).
Problèmes fréquents : `placeholder` utilisé comme seule étiquette ; champs obligatoires signalés uniquement par une couleur ou un astérisque non expliqué ; format de date ou de CIN non précisé.
Correction :
```html
<label for="cin">Numéro de carte d'identité (8 chiffres) <span aria-hidden="true">*</span></label>
<input id="cin" name="cin" inputmode="numeric" required aria-describedby="cin-aide">
<p id="cin-aide">Exemple : 01234567</p>
```
Indicateurs Predict-Label : `input_label_ratio`, règle axe `label`.

## 4.1.1 Analyse syntaxique (niveau A)
Critères: 4.1.1
Exigence (WCAG 2.1) : code sans erreur bloquante, en particulier pas d'identifiants `id` dupliqués. Note : ce critère est considéré comme toujours satisfait en WCAG 2.2, mais il figure dans le référentiel WCAG 2.1 utilisé pour la labellisation.
Problèmes fréquents : composants répétés (cartes d'actualité, widgets) qui réutilisent le même `id` ; ce qui casse aussi les associations `label for` et `aria-labelledby`.
Correction : générer des identifiants uniques (`id="carte-{{index}}"`).
Indicateurs Predict-Label : `duplicate_ids`.

## 4.1.2 Nom, rôle et valeur (niveau A)
Critères: 4.1.2
Exigence : chaque composant d'interface a un nom accessible, un rôle et un état exposés aux technologies d'assistance.
Problèmes fréquents : boutons-icônes vides (recherche, menu burger, fermer) ; iframes sans `title` (cartes Google Maps, vidéos YouTube, widgets de réseaux sociaux) ; onglets, accordéons et menus déroulants sans `aria-expanded` ; cases à cocher personnalisées.
Correction :
```html
<button type="button" aria-label="Ouvrir le menu" aria-expanded="false" aria-controls="menu"><svg aria-hidden="true">...</svg></button>
<iframe src="https://www.google.com/maps/embed?..." title="Carte d'accès au ministère"></iframe>
```
Indicateurs Predict-Label : `unnamed_button_ratio`, `iframe_untitled_ratio`, `empty_link_ratio`, règles axe `button-name`, `frame-title`.
