# Problèmes courants sur les sites publics

## Les erreurs les plus fréquentes sur le web
Critères: 1.4.3, 1.1.1, 3.3.2, 2.4.4, 4.1.2, 3.1.1
Les études à grande échelle (par exemple le rapport annuel « WebAIM Million », qui teste un million de pages d'accueil) retrouvent chaque année les mêmes six familles d'erreurs automatiquement détectables, qui représentent l'essentiel des problèmes : texte à faible contraste, images sans texte alternatif, liens vides, champs de formulaire sans étiquette, boutons vides, langue du document absente. Corriger ces six points dans le gabarit commun d'un site supprime souvent la majorité des erreurs détectées par axe. Ce sont aussi les points que Predict-Label mesure en priorité.

## Particularités des portails publics tunisiens
Critères: 3.1.1, 3.1.2, 1.1.1, 1.4.3, 2.4.4, 4.1.2
Plusieurs schémas reviennent souvent sur les portails administratifs multilingues (arabe, français, anglais) :
- **Bilinguisme mal déclaré** : la version arabe garde `lang="fr"` ou n'a pas `dir="rtl"`, ou des passages arabes dans les pages françaises ne sont pas balisés (`lang="ar"`). Le lecteur d'écran lit alors l'arabe avec une voix française, de façon incompréhensible.
- **Actualités en image** : communiqués, affiches et avis publiés sous forme d'image ou de PDF scanné, sans texte équivalent.
- **Documents PDF** : formulaires administratifs à télécharger, non balisés, parfois scannés ; il faut publier une version HTML ou un PDF balisé, et indiquer format et poids dans le lien.
- **Carrousels en page d'accueil** : défilement automatique sans bouton pause (critère 2.2.2), texte blanc sur photo (contraste), contrôles non utilisables au clavier.
- **Couleurs de la charte** : le rouge et l'or utilisés pour du petit texte ou des liens n'atteignent souvent pas 4,5:1.
- **Widgets tiers** : cartes, vidéos YouTube, fils Facebook intégrés en iframe sans `title`.
- **CAPTCHA image** sur les formulaires de contact ou de réclamation, sans alternative (audio ou autre méthode).
- **Thèmes CMS non maintenus** (WordPress, Drupal, Joomla) qui suppriment le contour de focus et utilisent des titres pour la mise en forme.

## Formulaires de démarches en ligne
Critères: 1.3.1, 3.3.1, 3.3.2, 4.1.2, 1.3.5, 2.1.1
Les services transactionnels (demande de document, réclamation, inscription, paiement) concentrent les blocages les plus graves, car un seul champ inutilisable empêche d'aller au bout de la démarche :
- étiquettes absentes ou remplacées par le `placeholder` ;
- erreurs signalées seulement en rouge, sans message texte relié au champ (`aria-describedby`) ni annonce (`role="alert"`) ;
- délais de session courts sans avertissement (critère 2.2.1) ;
- sélecteurs de date et listes personnalisées non utilisables au clavier ;
- champs personnels sans attribut `autocomplete` (critère 1.3.5 : `autocomplete="family-name"`, `"email"`, `"tel"`...).
Bonne pratique : regrouper les champs liés avec `<fieldset>` et `<legend>` (adresse, boutons radio), résumer les erreurs en haut du formulaire avec des liens vers les champs.

## Problèmes liés aux applications monopage (Angular, React, Vue)
Critères: 2.4.2, 4.1.2, 2.4.3, 4.1.3
- Le titre de la page ne change pas lors de la navigation : définir un titre par route.
- Le focus reste sur le lien cliqué après un changement de vue : déplacer le focus vers le `h1` de la nouvelle vue.
- Les messages dynamiques (chargement, succès, erreur) ne sont pas annoncés : utiliser une région `aria-live="polite"` ou, en Angular, le service `LiveAnnouncer` du CDK.
- Les composants maison (onglets, menus, modales) n'ont pas les rôles et états ARIA : préférer les composants accessibles du CDK Angular ou de bibliothèques éprouvées.
- Les `div` cliquables remplacent les boutons : utiliser `<button>`.

## Problèmes liés à WordPress et Drupal
Critères: 2.4.7, 1.1.1, 2.4.6, 1.4.3
- Choisir un thème marqué « accessibility-ready » (WordPress) ou Olivero / Claro (Drupal, conçus pour WCAG AA).
- Rendre le champ « texte alternatif » obligatoire dans la médiathèque et former les contributeurs.
- Vérifier que le thème ne supprime pas le contour de focus.
- Les extensions de « barre d'accessibilité » (overlays) qui promettent une conformité automatique ne corrigent pas le code et ne suffisent pas pour un label ; elles peuvent même gêner les utilisateurs de lecteurs d'écran.
