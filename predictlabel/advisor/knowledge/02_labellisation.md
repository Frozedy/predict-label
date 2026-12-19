# Labellisation WCAG : profil d'un site labellisable

## Quelles caractéristiques doit avoir un site pour obtenir le label WCAG ?
Critères: 1.1.1, 1.3.1, 1.4.3, 2.1.1, 2.4.1, 2.4.2, 3.1.1, 3.3.2, 4.1.2
Le label vise la conformité WCAG 2.1 niveau AA. Le cahier des charges de Predict-Label fixe le seuil de labellisation à 80/100. Un site qui a de bonnes chances d'être labellisé présente en général ces caractéristiques :
- **Structure** : langue déclarée (`lang`), titre unique par page, un seul `h1` et une hiérarchie de titres sans saut, régions `header` / `nav` / `main` / `footer`, lien d'évitement.
- **Images** : toutes les images ont un `alt` pertinent, les décoratives un `alt=""`, aucune image de texte sans équivalent.
- **Formulaires** : chaque champ a une étiquette visible reliée par `for`/`id`, les erreurs sont décrites en texte, les champs obligatoires sont annoncés.
- **Clavier** : tout est utilisable au clavier, le focus est toujours visible, aucun piège, aucun `tabindex` positif.
- **Couleurs** : contraste d'au moins 4,5:1 pour le texte, l'information n'est jamais donnée par la couleur seule.
- **Liens et boutons** : intitulés explicites, aucun bouton ou lien vide, iframes titrées.
- **Adaptabilité** : pas de défilement horizontal à 320 px, texte agrandissable à 200 %.
- **Multimédia** : vidéos sous-titrées, transcription des contenus audio.
- **Documents** : PDF balisés (ou équivalent HTML), pas de documents scannés sans texte.
- **Gouvernance** : une déclaration d'accessibilité publiée, un moyen de contact pour signaler un problème, une personne responsable de l'accessibilité.
Dans Predict-Label, la « check-list d'éligibilité » de chaque analyse vérifie automatiquement les points mesurables de cette liste.

## Préparer le dossier de labellisation
Critères:
Le contexte du projet : le dépôt d'un dossier complet est suivi d'une instruction longue (plusieurs semaines) ; beaucoup de dossiers sont déposés alors que le site a encore des défauts majeurs, ce qui provoque des allers-retours coûteux. Démarche conseillée avant le dépôt :
1. Lancer une analyse Predict-Label sur la page d'accueil et sur les pages clés (contact, formulaire principal, recherche, page de démarche).
2. Corriger d'abord les critères bloquants listés par l'outil, en suivant le plan d'action priorisé (les corrections à fort gain et faible effort en premier).
3. Relancer l'analyse : viser un score prédit dont la borne basse de l'intervalle dépasse 80, pas seulement le score central.
4. Compléter par une vérification humaine de ce que l'outil ne mesure pas : sous-titres, ordre de lecture, messages d'erreur, documents PDF, parcours complets.
5. Rédiger la déclaration d'accessibilité et rassembler les preuves (rapport Predict-Label, grilles d'audit, captures).

## Méthode d'évaluation : l'échantillon de pages
Critères:
La méthode WCAG-EM du W3C (Website Accessibility Conformance Evaluation Methodology) recommande d'évaluer un échantillon représentatif : la page d'accueil, les pages de contact, d'aide et mentions légales, une page de chaque modèle (gabarit) du site, les pages de chaque processus complet (par exemple toutes les étapes d'une démarche en ligne, de l'identification à la confirmation), et quelques pages choisies au hasard. Un processus n'est conforme que si toutes ses étapes le sont. Predict-Label analyse automatiquement jusqu'à 3 pages publiques : c'est une estimation rapide, pas un audit complet de l'échantillon.

## Ce que l'outil automatique ne peut pas vérifier
Critères: 1.2.2, 1.3.2, 1.4.1, 3.3.1, 2.4.5
Les tests automatiques (axe-core et mesures de Predict-Label) détectent une partie seulement des non-conformités ; plusieurs critères demandent un jugement humain :
- 1.2.2 Sous-titres des vidéos et 1.2.1 transcriptions ;
- 1.3.2 Ordre de lecture logique ;
- 1.4.1 Information donnée par la couleur seule ;
- 3.3.1 et 3.3.3 Identification des erreurs et suggestions de correction ;
- 2.4.5 Plusieurs moyens d'accéder aux pages (plan du site, recherche) ;
- pertinence réelle des textes alternatifs et des intitulés de liens.
Ces critères pèsent dans la note de la commission : c'est la principale source d'erreur du modèle. Une revue manuelle avec un lecteur d'écran (NVDA, gratuit) reste indispensable avant le dépôt.

## Comment lire le score prédit et l'intervalle
Critères:
- Le **score prédit** (0 à 100) est l'estimation de la note que donnerait la commission, à partir des mesures automatiques.
- L'**intervalle de prédiction** (90 %) donne la plage probable : dans 9 cas sur 10, la vraie note tombe dedans. Si la borne basse est au-dessus de 80, le site est probablement labellisable ; si l'intervalle contient 80, il est « limite » ; si la borne haute est sous 80, un dépôt serait prématuré.
- Le message « hors de la plage connue » signale un site très différent des sites d'entraînement (par exemple des centaines d'erreurs axe) : les valeurs sont ramenées dans la plage connue et le score est à prendre avec prudence.
- Les **critères bloquants** sont classés par leur effet estimé sur le score : ce sont les corrections qui font gagner le plus de points.
- Le modèle actuel est entraîné sur un corpus proxy (scores simulés) tant que les dossiers historiques de l'UGE ne sont pas disponibles : le score indique une tendance, pas une note officielle.

## Déclaration d'accessibilité
Critères:
Une déclaration d'accessibilité est une page publique qui indique : le niveau de conformité visé (WCAG 2.1 AA), l'état de conformité (totalement, partiellement, non conforme) et la date de l'évaluation, la liste des contenus non accessibles et les raisons, les alternatives proposées, un moyen de contact pour signaler un problème d'accès, et les voies de recours. Elle se place en lien dans le pied de page de toutes les pages.
