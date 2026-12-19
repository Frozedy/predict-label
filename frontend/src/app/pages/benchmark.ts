import { DecimalPipe } from '@angular/common';
import { Component, OnDestroy, computed, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { Api, Benchmark, ERROR_TEXT, Preset } from '../core/api';

@Component({
  selector: 'app-benchmark',
  imports: [RouterLink, DecimalPipe],
  template: `
    <p class="eyebrow">Cas d'usage CU2</p>
    <h1>Comparer plusieurs portails</h1>
    <p class="lead small">Analysez jusqu'à 30 sites en une fois pour prioriser les refontes et répartir les ressources
      avant la campagne de labellisation.</p>

    @if (!bench()) {
      <section class="card" aria-labelledby="b-form">
        <h2 id="b-form" class="card__title">Sites à comparer</h2>
        <form (submit)="start($event)">
          <div class="field">
            <label for="b-name">Nom du comparatif</label>
            <input id="b-name" type="text" [value]="name()" (input)="name.set($any($event.target).value)">
          </div>
          <div class="field">
            <label for="b-urls">Adresses (une par ligne)</label>
            <textarea id="b-urls" rows="8" [value]="urls()" (input)="urls.set($any($event.target).value)"
                      aria-describedby="b-hint"></textarea>
            <p id="b-hint" class="hint">{{ urlList().length }} adresse(s) valide(s). Les sites sont analysés deux par deux.</p>
          </div>
          <div class="row-actions">
            <button type="button" class="btn btn--ghost" (click)="loadPresets()">Charger les portails publics tunisiens ({{ presets().length }})</button>
            <button type="submit" class="btn btn--primary" [disabled]="!urlList().length">Lancer le comparatif</button>
          </div>
          @if (formError()) { <p class="field-error">{{ formError() }}</p> }
        </form>
      </section>
    } @else {
      @let b = bench()!;
      <section class="card" aria-labelledby="b-res">
        <div class="card__head">
          <h2 id="b-res" class="card__title">{{ b.name }}</h2>
          <p class="muted small" role="status" aria-live="polite">{{ doneCount() }} / {{ b.items.length }} analyses terminées
            @if (b.average_score !== null) { · moyenne {{ b.average_score }}/100 }</p>
        </div>
        <div class="bar" aria-hidden="true"><div class="bar__fill" [style.width.%]="(doneCount() / b.items.length) * 100"></div></div>

        <div class="ranking" role="list" aria-label="Classement par score prédit">
          @for (r of rows(); track r.job_id; let i = $index) {
            <div class="ranking__row" role="listitem">
              <span class="ranking__rank">{{ r.score !== null ? i + 1 : '–' }}</span>
              <span class="ranking__name"><span class="ranking__label">{{ label(r.url) }}</span>
                <span class="muted small">{{ hostOf(r.url) }}</span></span>
              <span class="ranking__bar" aria-hidden="true">
                @if (r.score !== null) {
                  <span class="ranking__fill" [attr.data-tone]="r.score >= 80 ? 'good' : r.score >= 60 ? 'mid' : 'bad'" [style.width.%]="r.score"></span>
                }
                <span class="ranking__threshold"></span>
              </span>
              <span class="ranking__score">
                @switch (r.status) {
                  @case ('done') { <a [routerLink]="['/analyse', r.job_id]">{{ r.score | number: '1.0-0' }}/100</a> }
                  @case ('failed') { <span class="badge" data-status="fail" [title]="r.error?.message || ''">{{ errorShort(r.error?.code) }}</span> }
                  @default { <span class="muted small">{{ r.status === 'queued' ? 'en attente' : 'en cours…' }}</span> }
                }
              </span>
            </div>
          }
        </div>

        @if (b.common_blockers.length) {
          <h3 class="h-small">Critères bloquants les plus fréquents dans ce groupe</h3>
          <ul class="chips">
            @for (c of b.common_blockers; track c[0]) { <li><span class="chip chip--static">{{ c[0] }} · {{ c[1] }} site(s)</span></li> }
          </ul>
        }
        <div class="row-actions">
          <button class="btn btn--ghost" type="button" (click)="bench.set(null)">Nouveau comparatif</button>
        </div>
      </section>
    }
  `,
})
export class BenchmarkPage implements OnDestroy {
  private api = inject(Api);
  name = signal('Portails publics');
  urls = signal('');
  presets = signal<Preset[]>([]);
  bench = signal<Benchmark | null>(null);
  formError = signal('');
  private poll?: ReturnType<typeof setInterval>;

  urlList = computed(() => this.urls().split(/\s+/).map((u) => u.trim()).filter((u) => /^https?:\/\/[^\s.]+\.[^\s]+/.test(u)));
  doneCount = computed(() => this.bench()?.items.filter((i) => i.status === 'done' || i.status === 'failed').length ?? 0);
  rows = computed(() => [...(this.bench()?.items || [])].sort((a, b) => (b.score ?? -1) - (a.score ?? -1)));

  constructor() { this.api.presets().subscribe((p) => this.presets.set(p)); }

  loadPresets() {
    this.urls.set(this.presets().map((p) => p.url).join('\n'));
    this.name.set('Portails publics tunisiens');
  }

  label(url: string) {
    const preset = this.presets().find((p) => p.url === url)?.name;
    if (preset) return preset;
    try { const u = new URL(url); return u.pathname.length > 1 ? u.pathname : u.hostname; } catch { return url; }
  }
  hostOf(url: string) { try { return new URL(url).hostname; } catch { return url; } }
  errorShort(code?: string) {
    return ({ unreachable: 'injoignable', blocked: 'bloqué', login_required: 'connexion', robots_disallowed: 'robots.txt', http_error: 'erreur HTTP' } as Record<string, string>)[code || ''] || 'échec';
  }

  start(e: Event) {
    e.preventDefault();
    const list = [...new Set(this.urlList())].slice(0, 30);
    if (!list.length) return;
    this.api.startBenchmark(this.name() || 'Comparatif', list).subscribe({
      next: (b) => {
        this.bench.set(b);
        this.poll = setInterval(() => this.api.benchmark(b.id).subscribe((x) => {
          this.bench.set(x);
          if (x.finished) clearInterval(this.poll);
        }), 2000);
      },
      error: (err) => this.formError.set(err?.error?.detail?.[0]?.msg || 'Impossible de lancer le comparatif.'),
    });
  }

  ngOnDestroy() { clearInterval(this.poll); }
  protected readonly ERROR_TEXT = ERROR_TEXT;
}
