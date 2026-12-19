# Test sur des sites tunisiens réels (19 décembre 2026)

Mesures relevées dans un navigateur réel (page d'accueil de chaque site) avec les mêmes règles que le pipeline, puis
passées au modèle. Résultats commentés dans `docs/REVUE.md` §5.

- `*.tn.json` : mesures brutes par site (entrées du modèle) ;
- `resultats_sites_tunisiens.json` : score, intervalle, critères bloquants, check-list et plan d'action ;
- `static_port.js` : portage JavaScript de `extractors/static.py` (vérifié identique sur 64 pages) ;
- `setup.js` : script injecté dans la page (axe-core, extracteur, parcours clavier, test à 320 px).

Pour refaire ce test avec l'outil complet (3 pages par site) depuis un poste connecté : `benchmark.bat`.
