import { DecimalPipe, PercentPipe } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { Api } from '../core/api';

@Component({
  selector: 'app-method',
  imports: [DecimalPipe, PercentPipe],
  template: `
    <p class="eyebrow">Transparence</p>
    <h1>Méthode et modèle</h1>
    @let m = model();
    @if (m) {
      @if (m.corpus?.is_proxy) {
        <p class="alert alert--warn"><strong>Données d'entraînement.</strong> Le modèle a appris sur {{ m.corpus.train_rows }} dossiers simulés.</p>
      }
      <div class="stats">
        <div class="stat"><span class="stat__label">Modèle retenu</span><span class="stat__value">{{ m.model_name }}</span></div>
        <div class="stat"><span class="stat__label">Erreur moyenne (MAE, validation croisée)</span><span class="stat__value">{{ selectedMae() | number: '1.1-1' }} pts</span></div>
        @if (m.validation) {
          <div class="stat"><span class="stat__label">MAE sur le jeu de test verrouillé ({{ m.validation.n }} dossiers)</span><span class="stat__value">{{ m.validation.metrics.mae | number: '1.1-1' }} pts</span></div>
        }
        <div class="stat"><span class="stat__label">Intervalle de prédiction</span><span class="stat__value">± {{ m.interval_halfwidth | number: '1.0-1' }} pts</span></div>
      </div>

      <section class="card" aria-labelledby="m-cmp">
        <h2 id="m-cmp" class="card__title">Comparaison des modèles (validation croisée groupée par organisation)</h2>
        <table class="table">
          <thead><tr><th scope="col">Modèle</th><th scope="col">MAE</th><th scope="col">RMSE</th><th scope="col">À 10 pts près</th></tr></thead>
          <tbody>
            @for (r of results(); track r.name) {
              <tr [class.row--selected]="r.name === m.model_name"><th scope="row">{{ r.name }} @if (r.name === m.model_name) { <span class="badge" data-status="pass">retenu</span> }</th>
                <td>{{ r.cv.mae | number: '1.2-2' }}</td>
                <td>{{ r.cv.rmse | number: '1.2-2' }}</td><td>{{ r.cv.within_10 | percent: '1.0-0' }}</td></tr>
            }
          </tbody>
        </table>
      </section>

      <section class="card" aria-labelledby="m-crit">
        <h2 id="m-crit" class="card__title">Poids des critères WCAG dans le modèle (effet moyen sur la note)</h2>
        <ul class="hbars">
          @for (c of criteria(); track c[0]) {
            <li><span class="hbars__label">{{ c[0] }}</span><span class="hbars__bar" aria-hidden="true"><span [style.width.%]="(c[1] / maxCrit()) * 100"></span></span><span class="hbars__val">{{ c[1] | number: '1.2-2' }}</span></li>
          }
        </ul>
      </section>
    }

    <section class="card" aria-labelledby="m-pipe">
      <h2 id="m-pipe" class="card__title">Comment fonctionne l'analyse</h2>
      <ol class="feature-list">
        <li><strong>Visite du site</strong><span>L'outil ouvre jusqu'à 3 pages publiques du site, comme le ferait un visiteur, en respectant les règles du site.</span></li>
        <li><strong>Lecture du code</strong><span>Il vérifie les textes des images, les étiquettes des formulaires, les titres, les liens, les boutons et les tableaux.</span></li>
        <li><strong>Tests en conditions réelles</strong><span>Il contrôle les couleurs, la navigation au clavier et l'affichage sur un petit écran, et lance des tests automatiques reconnus (axe-core).</span></li>
        <li><strong>Calcul de la note</strong><span>Un modèle d'apprentissage automatique estime la note sur 100, avec une marge d'erreur.</span></li>
        <li><strong>Explications et conseils</strong><span>Il indique les critères qui font baisser la note, propose un plan de corrections et donne des conseils pour chaque critère.</span></li>
      </ol>
      <p class="muted small">Limites : les critères qui demandent un jugement humain (sous-titres, ordre de lecture, messages d'erreur,
        documents PDF) ne sont pas mesurés.</p>
    </section>
  `,
})
export class MethodPage {
  model = signal<any>(null);
  results = computed(() => Object.entries(this.model()?.training?.results || {}).filter(([name]) => !name.includes('baseline')).map(([name, r]: [string, any]) => ({ name, ...r })));
  selectedMae = computed(() => this.model()?.training?.results?.[this.model()?.model_name]?.cv?.mae);
  criteria = computed<[string, number][]>(() => Object.entries(this.model()?.training?.criteria_importance || {}) as [string, number][]);
  maxCrit = computed(() => Math.max(...this.criteria().map((c) => c[1]), 0.01));
  constructor() { inject(Api).model().subscribe((m) => this.model.set(m)); }
}
