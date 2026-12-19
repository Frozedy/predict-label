import { Component, computed, inject, signal } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { Api, GuideCriterion } from '../core/api';

const PRINCIPLES = [
  { name: 'Perceptible', intro: 'Tout le monde peut percevoir le contenu : voir, entendre ou lire ce qui est affiché, quelle que soit sa façon d\'accéder au site.' },
  { name: 'Utilisable', intro: 'Tout le monde peut se servir du site : au clavier, sans limite de temps trop courte, sans se perdre.' },
  { name: 'Compréhensible', intro: 'Le contenu et le fonctionnement sont clairs : langue indiquée, comportement prévisible, erreurs expliquées.' },
  { name: 'Robuste', intro: 'Le code est propre et standard, pour fonctionner avec les navigateurs et les technologies d\'assistance (lecteurs d\'écran).' },
];

@Component({
  selector: 'app-criteria',
  imports: [RouterLink],
  template: `
    <p class="eyebrow">Comprendre les règles</p>
    <h1>Les critères WCAG 2.1 expliqués simplement</h1>
    <p class="lead small">Les {{ guide().length }} critères WCAG 2.1 vérifiés par Predict-Label ({{ countA() }} de niveau A,
      {{ countAA() }} de niveau AA). Pour chacun : ce que c'est, à quoi il sert, et comment l'assurer.</p>

    <section class="card filters" aria-label="Filtrer les critères">
      <div class="field filters__search">
        <label for="q">Rechercher un critère</label>
        <input id="q" type="text" [value]="query()" (input)="query.set($any($event.target).value)"
               placeholder="Ex. : contraste, clavier, 1.4.3, vidéo…" aria-describedby="nb">
      </div>
      <fieldset class="filters__group">
        <legend>Niveau</legend>
        @for (l of levels; track l.value) {
          <label class="radio"><input type="radio" name="level" [value]="l.value" [checked]="level() === l.value"
                 (change)="level.set(l.value)"> {{ l.label }}</label>
        }
      </fieldset>
      <p id="nb" class="muted small filters__count" role="status">{{ filtered().length }} critère(s) affiché(s)</p>
    </section>

    @for (p of principles; track p.name) {
      @let items = byPrinciple()[p.name];
      @if (items?.length) {
        <section class="principle" [attr.aria-labelledby]="'pr-' + p.name">
          <h2 [id]="'pr-' + p.name">{{ p.name }}</h2>
          <p class="muted">{{ p.intro }}</p>
          <div class="crit-grid">
            @for (c of items; track c.id) {
              <article class="crit card" [id]="'critere-' + c.id" [class.crit--target]="target() === c.id">
                <header class="crit__head">
                  <span class="crit__id">{{ c.id }}</span>
                  <span class="crit__level" [attr.data-level]="c.level">Niveau {{ c.level }}</span>
                </header>
                <h3 class="crit__title">{{ c.title }}</h3>
                <dl class="crit__body">
                  <dt>Ce que c'est</dt><dd>{{ c.what }}</dd>
                  <dt>À quoi ça sert</dt><dd>{{ c.why }}</dd>
                </dl>
                <p class="crit__hint"><span class="crit__hint-label">Comment l'assurer</span>{{ c.hint }}</p>
                <a class="crit__ask" [routerLink]="['/assistant']" [queryParams]="{ q: 'Comment respecter le critère ' + c.id + ' ' + c.title + ' ?' }">
                  Plus de détails avec l'assistant<span class="sr-only"> sur le critère {{ c.id }}</span></a>
              </article>
            }
          </div>
        </section>
      }
    }
    @if (!filtered().length) { <p class="card">Aucun critère ne correspond à cette recherche.</p> }
  `,
})
export class CriteriaPage {
  private route = inject(ActivatedRoute);
  guide = signal<GuideCriterion[]>([]);
  query = signal('');
  level = signal<'all' | 'A' | 'AA'>('all');
  target = signal<string | null>(null);
  principles = PRINCIPLES;
  levels = [{ value: 'all' as const, label: 'Tous' }, { value: 'A' as const, label: 'A' }, { value: 'AA' as const, label: 'AA' }];

  countA = computed(() => this.guide().filter((c) => c.level === 'A').length);
  countAA = computed(() => this.guide().filter((c) => c.level === 'AA').length);
  filtered = computed(() => {
    const norm = (t: string) => t.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
    const q = norm(this.query().trim());
    return this.guide().filter((c) =>
      (this.level() === 'all' || c.level === this.level()) &&
      (!q || norm(`${c.id} ${c.title} ${c.what} ${c.why} ${c.hint}`).includes(q)));
  });
  byPrinciple = computed(() => {
    const groups: Record<string, GuideCriterion[]> = {};
    for (const c of this.filtered()) (groups[c.principle] ||= []).push(c);
    return groups;
  });

  constructor() {
    inject(Api).guide().subscribe((g) => {
      this.guide.set(g.filter((c) => c.measured));
      this.route.fragment.subscribe((frag) => this.goTo(frag));
    });
  }

  private goTo(frag: string | null) {
    if (!frag?.startsWith('critere-')) { this.target.set(null); return; }
    this.target.set(frag.slice(8));
    this.query.set(''); this.level.set('all');
    setTimeout(() => {
      const el = document.getElementById(frag);
      if (el) { el.scrollIntoView({ block: 'center' }); el.setAttribute('tabindex', '-1'); el.focus({ preventScroll: true }); }
    }, 50);
  }
}
