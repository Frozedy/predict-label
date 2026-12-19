import { DecimalPipe } from '@angular/common';
import { Component, OnDestroy, computed, effect, inject, input, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { Api, ERROR_TEXT, Job, STAGES, Simulation, verdict } from '../core/api';
import { MarkdownPipe } from '../core/markdown';

const FEATURE_LABELS: Record<string, string> = {
  img_alt_missing_ratio: 'Images sans alt', img_alt_generic_ratio: 'Alt génériques', input_label_ratio: 'Champs étiquetés',
  heading_skips: 'Sauts de niveau de titre', single_h1: 'Un seul h1', has_lang: 'Langue déclarée', has_title: 'Titre de page',
  landmarks: 'Régions de page', duplicate_ids: 'Id dupliqués', positive_tabindex: 'Tabindex positifs',
  generic_link_ratio: 'Liens génériques', empty_link_ratio: 'Liens vides', unnamed_button_ratio: 'Boutons sans nom',
  aria_usage_ratio: 'Usage d\'ARIA', table_header_ratio: 'Tableaux avec en-têtes', iframe_untitled_ratio: 'Iframes sans titre',
  skip_link: 'Lien d\'évitement', axe_critical: 'Erreurs axe critiques (moy./page)', axe_serious: 'Erreurs axe sérieuses (moy./page)',
  axe_moderate: 'Erreurs axe modérées', axe_minor: 'Erreurs axe mineures', contrast_fail_ratio: 'Textes à contraste insuffisant',
  focus_visible_ratio: 'Focus visible', tab_coverage: 'Couverture au clavier', keyboard_trap: 'Piège clavier',
  reflow_overflow: 'Défilement horizontal à 320 px', load_time_ms: 'Temps de chargement (ms)', page_weight_kb: 'Poids de page (Ko)',
  third_party_scripts: 'Scripts tiers', pages_sampled: 'Pages analysées', framework: 'Technologie détectée',
};
const STATUS_TEXT = { pass: 'Conforme', warn: 'À vérifier', fail: 'Non conforme' };
const TIMING_TEXT: Record<string, string> = {
  crawl_and_render_s: 'Exploration et tests navigateur', static_analysis_s: 'Analyse du code HTML', prediction_s: 'Prédiction',
  advice_s: 'Plan d\'action et conseils', report_s: 'Rapport PDF',
};

@Component({
  selector: 'app-result',
  imports: [RouterLink, DecimalPipe, MarkdownPipe],
  template: `
    @let j = job();
    @if (!j || j.status === 'queued' || j.status === 'running') {
      <h1>Analyse en cours</h1>
      <section class="card progress" aria-labelledby="prog-title">
        <h2 id="prog-title" class="card__title">{{ j?.url || 'Préparation…' }}</h2>
        <ol class="stepper">
          @for (s of stages; track s.id; let i = $index) {
            <li [class.done]="stageIndex() > i" [class.active]="stageIndex() === i">
              <span class="stepper__dot" aria-hidden="true"></span>{{ s.label }}
              @if (stageIndex() > i) { <span class="sr-only"> (terminé)</span> }
              @if (stageIndex() === i) { <span class="sr-only"> (en cours)</span> }
            </li>
          }
        </ol>
        <div class="bar" aria-hidden="true"><div class="bar__fill" [style.width.%]="progress()"></div></div>
        <p class="muted" role="status" aria-live="polite">{{ liveText() }}</p>
        <p class="muted small">{{ elapsed() }} s écoulées · moins d'une minute en général, 3 minutes au plus.</p>
      </section>
    } @else if (j.status === 'failed') {
      <h1>L'analyse n'a pas pu aboutir</h1>
      <section class="card card--error" role="alert">
        <p><strong>{{ errorText() }}</strong></p>
        <p class="muted small">Détail technique : {{ j.error?.code }} — {{ j.error?.message }}</p>
        <a class="btn btn--primary" routerLink="/">Analyser un autre site</a>
      </section>
    } @else {
      @let p = j.prediction!;
      <div class="result-head">
        <div>
          <p class="eyebrow">Résultat de l'analyse</p>
          <h1 class="result-head__title">{{ host() }}</h1>
          <p class="muted small">{{ j.url }} · {{ j.pages?.length }} page(s) · {{ j.duration_s }} s</p>
        </div>
        <div class="result-head__actions">
          <a class="btn btn--secondary" [href]="j.report_url" download>Télécharger le rapport PDF</a>
          <a class="btn btn--ghost" [routerLink]="['/assistant']" [queryParams]="{ job: j.job_id }">Demander conseil à l'assistant</a>
        </div>
      </div>

      @if (j.regression) {
        <p class="alert alert--bad" role="alert"><strong>Régression détectée :</strong> le score a baissé de
          {{ -j.previous!.delta }} points depuis l'analyse du {{ j.previous!.finished_at.slice(0, 10) }}
          ({{ j.previous!.score }}/100). Vérifiez les dernières modifications du site.</p>
      } @else if (j.previous) {
        <p class="alert alert--info">Analyse précédente le {{ j.previous.finished_at.slice(0, 10) }} :
          {{ j.previous.score }}/100 (écart {{ j.previous.delta > 0 ? '+' : '' }}{{ j.previous.delta }}).</p>
      }

      <div class="grid-2">
        <section class="card score-card" aria-labelledby="score-title">
          <h2 id="score-title" class="card__title">Score prédit</h2>
          <p class="score"><span class="score__value" [attr.data-tone]="tone()">{{ p.score | number: '1.0-0' }}</span><span class="score__max">/100</span></p>
          <p class="verdict" [attr.data-tone]="tone()">{{ verdictText() }}</p>
          <div class="scale" role="img" [attr.aria-label]="scaleLabel()">
            <div class="scale__band" [style.left.%]="p.interval[0]" [style.width.%]="p.interval[1] - p.interval[0]"></div>
            <div class="scale__marker" [style.left.%]="p.score"></div>
            <div class="scale__threshold" style="left: 80%"><span>80</span></div>
          </div>
          <div class="scale__labels" aria-hidden="true"><span>0</span><span>50</span><span>100</span></div>
          <p class="muted small">Intervalle probable : {{ p.interval[0] | number: '1.0-0' }} à {{ p.interval[1] | number: '1.0-0' }}
            ({{ p.interval_coverage * 100 | number: '1.0-0' }} % de couverture).</p>
          @if (p.out_of_range.length) {
            <p class="notice small">Ce site diffère des sites d'entraînement ({{ p.out_of_range.length }} mesure(s) hors de la
              plage connue : {{ p.out_of_range.join(', ') }}). Interprétez le score avec prudence.</p>
          }
        </section>

        <section class="card" aria-labelledby="check-title">
          <h2 id="check-title" class="card__title">Check-list d'éligibilité au label</h2>
          @let c = j.checklist!;
          <div class="counts">
            <span class="count count--pass"><strong>{{ c.counts.pass }}</strong> conformes</span>
            <span class="count count--warn"><strong>{{ c.counts.warn }}</strong> à vérifier</span>
            <span class="count count--fail"><strong>{{ c.counts.fail }}</strong> non conformes</span>
          </div>
          <ul class="checklist" tabindex="0" aria-label="Points de la check-list">
            @for (it of sortedChecks(); track it.feature) {
              <li [attr.data-status]="it.status">
                <span class="badge" [attr.data-status]="it.status">{{ statusText[it.status] }}</span>
                <span>{{ it.label }}</span>
                @if (it.criterion) { <a class="crit-code" routerLink="/criteres" [fragment]="'critere-' + it.criterion"
                    [attr.aria-label]="'Critère ' + it.criterion + ' expliqué'">{{ it.criterion }}</a> }
              </li>
            }
          </ul>
        </section>
      </div>

      <section class="card" aria-labelledby="block-title">
        <h2 id="block-title" class="card__title">Les critères les plus bloquants</h2>
        <p class="muted small">Critères WCAG qui font le plus baisser le score prédit, selon l'effet estimé par le modèle.
          Dépliez un critère pour voir la correction recommandée.</p>
        @if (!p.top_blockers.length) { <p>Aucun critère ne fait baisser le score de façon notable.</p> }
        <ol class="blockers">
          @for (b of p.top_blockers; track b.criterion) {
            @let a = j.advice?.[b.criterion];
            <li class="blocker">
              <details>
                <summary>
                  <span class="blocker__crit">{{ b.criterion }}</span>
                  <span class="blocker__name">{{ cleanTitle(a?.title || b.name) }}</span>
                  <span class="blocker__bar" aria-hidden="true"><span [style.width.%]="barWidth(b.impact_points)"></span></span>
                  <span class="blocker__pts">{{ b.impact_points | number: '1.1-1' }} pts</span>
                </summary>
                @if (a?.available) {
                  <div class="advice">
                    @if (a!.requirement) { <p><strong>Exigence :</strong> {{ a!.requirement }}</p> }
                    @if (a!.common_problems) { <div><strong>Problèmes fréquents</strong><div [innerHTML]="a!.common_problems | markdown"></div></div> }
                    @if (a!.how_to_test) { <p><strong>Comment tester :</strong> {{ a!.how_to_test }}</p> }
                    @if (a!.fix) { <div><strong>Correction</strong><div [innerHTML]="a!.fix | markdown"></div></div> }
                    @if (a!.effort) { <p class="muted small">Effort typique : {{ a!.effort }}</p> }
                    <a class="blocker__guide" routerLink="/criteres" [fragment]="'critere-' + b.criterion">Comprendre le critère {{ b.criterion }} : à quoi il sert</a>
                  </div>
                } @else {
                  <p class="muted small advice">Pas de fiche détaillée pour ce critère : interrogez l'assistant.</p>
                }
              </details>
            </li>
          }
        </ol>
      </section>

      @let plan = j.action_plan;
      @if (plan && !plan.error) {
        <section class="card" aria-labelledby="plan-title">
          <h2 id="plan-title" class="card__title">Plan d'action et simulateur</h2>
          <p class="muted small">Cochez des corrections pour voir le score que prédirait le modèle si elles étaient faites.
            Il s'agit d'une simulation : le gain réel dépend de la qualité des corrections.</p>
          <div class="sim">
            <div class="sim__score" aria-live="polite">
              <span class="muted small">Score simulé</span>
              <span class="sim__value" [attr.data-tone]="simTone()">{{ (sim()?.score ?? p.score) | number: '1.0-0' }}</span>
              @if (sim() && sim()!.gain > 0) { <span class="sim__gain">+{{ sim()!.gain | number: '1.1-1' }} pts</span> }
            </div>
            <div class="sim__actions">
              <button class="btn btn--primary" type="button" (click)="applyPlan()" [disabled]="!plan.steps.length">Appliquer le plan recommandé</button>
              <button class="btn btn--ghost" type="button" (click)="reset()">Tout décocher</button>
            </div>
          </div>
          @if (plan.steps_to_target) {
            <p class="alert alert--good">Le seuil de 80/100 serait atteint après les <strong>{{ plan.steps_to_target }}</strong>
              première(s) étape(s) du plan recommandé.</p>
          } @else if (plan.base_score < 80) {
            <p class="alert alert--info">Les corrections mesurables ne suffisent pas à atteindre 80/100 selon le modèle
              (score final simulé : {{ plan.final_score }}). Une revue manuelle des critères non mesurés est nécessaire.</p>
          }
          <table class="table">
            <caption class="sr-only">Corrections possibles et gain estimé</caption>
            <thead><tr><th scope="col">Appliquer</th><th scope="col">Correction</th><th scope="col">Critères</th>
              <th scope="col">Effort</th><th scope="col">Gain seul</th><th scope="col">Ordre du plan</th></tr></thead>
            <tbody>
              @for (f of plan.fixes; track f.id) {
                <tr>
                  <td><input type="checkbox" [id]="'fix-' + f.id" [checked]="selected().has(f.id)" (change)="toggle(f.id)"></td>
                  <td><label [for]="'fix-' + f.id">{{ f.label }}</label></td>
                  <td>{{ f.criteria.join(', ') }}</td>
                  <td><span class="effort" [attr.data-effort]="f.effort">{{ f.effort }}</span></td>
                  <td>{{ f.gain_alone > 0 ? '+' : '' }}{{ f.gain_alone | number: '1.1-1' }}</td>
                  <td>{{ planOrder(f.id) }}</td>
                </tr>
              }
            </tbody>
          </table>
        </section>
      }

      <section class="card" aria-labelledby="det-title">
        <h2 id="det-title" class="card__title">Détails de la mesure</h2>
        <div class="grid-2 grid-2--flat">
          <div>
            <h3 class="h-small">Pages analysées</h3>
            <ul class="plain-list">@for (u of j.pages; track u) { <li><a [href]="u" rel="noopener" target="_blank">{{ u }}</a></li> }</ul>
            <h3 class="h-small">Durées</h3>
            <dl class="kv">@for (t of timings(); track t[0]) { <dt>{{ t[0] }}</dt><dd>{{ t[1] }} s</dd> }</dl>
          </div>
          <div>
            <h3 class="h-small">Indicateurs mesurés</h3>
            <dl class="kv kv--dense">@for (f of features(); track f[0]) { <dt>{{ f[0] }}</dt><dd>{{ f[1] }}</dd> }</dl>
          </div>
        </div>
      </section>
    }
  `,
})
export class ResultPage implements OnDestroy {
  private api = inject(Api);
  id = input.required<string>();
  job = signal<Job | null>(null);
  elapsed = signal(0);
  sim = signal<Simulation | null>(null);
  selected = signal<Set<string>>(new Set());
  stages = STAGES;
  statusText = STATUS_TEXT;
  private poll?: ReturnType<typeof setInterval>;
  private tick?: ReturnType<typeof setInterval>;

  stageIndex = computed(() => {
    const st = this.job()?.stage || 'queued';
    return st === 'done' ? 4 : STAGES.findIndex((s) => s.id === st);
  });
  progress = computed(() => Math.max(6, ((this.stageIndex() + 0.5) / STAGES.length) * 100));
  liveText = computed(() => {
    const st = this.job()?.stage;
    return st === 'queued' || !st ? 'En attente d\'un analyseur disponible' : STAGES.find((s) => s.id === st)?.label || '';
  });
  host = computed(() => { try { return new URL(this.job()!.url).hostname; } catch { return this.job()?.url; } });
  tone = computed(() => verdict(this.job()!.prediction!).tone);
  verdictText = computed(() => verdict(this.job()!.prediction!).text);
  errorText = computed(() => ERROR_TEXT[this.job()?.error?.code || ''] || this.job()?.error?.message || 'Erreur inconnue');
  scaleLabel = computed(() => {
    const p = this.job()!.prediction!;
    return `Score ${Math.round(p.score)} sur 100, intervalle de ${Math.round(p.interval[0])} à ${Math.round(p.interval[1])}, seuil de labellisation à 80`;
  });
  sortedChecks = computed(() => {
    const order = { fail: 0, warn: 1, pass: 2 };
    return [...(this.job()?.checklist?.items || [])].sort((a, b) => order[a.status] - order[b.status]);
  });
  timings = computed(() => Object.entries(this.job()?.timings || {}).map(([k, v]) => [TIMING_TEXT[k] || k, v]));
  features = computed(() =>
    Object.entries(this.job()?.features || {}).map(([k, v]) => [FEATURE_LABELS[k] || k, typeof v === 'number' ? Math.round(v * 100) / 100 : v]));
  simTone = computed(() => ((this.sim()?.score ?? this.job()?.prediction?.score ?? 0) >= 80 ? 'good' : 'mid'));

  constructor() {
    effect(() => {
      const id = this.id();
      this.stop();
      this.job.set(null);
      this.elapsed.set(0);
      const start = Date.now();
      this.tick = setInterval(() => this.elapsed.set(Math.round((Date.now() - start) / 1000)), 1000);
      const load = () => this.api.job(id).subscribe({
        next: (j) => {
          this.job.set(j);
          if (j.status === 'done' || j.status === 'failed') {
            this.stop();
            setTimeout(() => document.querySelector<HTMLElement>('main h1')?.focus());
          }
        },
        error: () => { this.stop(); this.job.set({ job_id: id, url: '', status: 'failed', stage: 'failed', submitted_at: '',
          disclaimer: '', error: { code: 'not_found', message: 'Analyse introuvable (le serveur a peut-être redémarré).' } }); },
      });
      load();
      this.poll = setInterval(load, 1500);
    });
  }

  barWidth(points: number) {
    const max = Math.max(...this.job()!.prediction!.top_blockers.map((b) => Math.abs(b.impact_points)), 0.01);
    return (Math.abs(points) / max) * 100;
  }

  cleanTitle(t: string) { return t.replace(/^\d\.\d\.\d+\s+/, ''); }

  planOrder(id: string) {
    const i = this.job()?.action_plan?.steps.findIndex((s) => s.id === id) ?? -1;
    return i >= 0 ? `${i + 1}` : '—';
  }

  toggle(id: string) {
    const next = new Set(this.selected());
    next.has(id) ? next.delete(id) : next.add(id);
    this.selected.set(next);
    this.runSimulation();
  }

  applyPlan() {
    this.selected.set(new Set(this.job()!.action_plan!.steps.map((s) => s.id)));
    this.runSimulation();
  }

  reset() { this.selected.set(new Set()); this.sim.set(null); }

  private runSimulation() {
    const fixes = [...this.selected()];
    if (!fixes.length) { this.sim.set(null); return; }
    this.api.simulate(this.job()!.job_id, fixes).subscribe((s) => this.sim.set(s));
  }

  private stop() { clearInterval(this.poll); clearInterval(this.tick); }
  ngOnDestroy() { this.stop(); }
}
