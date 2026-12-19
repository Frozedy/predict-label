import { DecimalPipe } from '@angular/common';
import { Component, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { Api, HistoryRow, SiteSummary } from '../core/api';

@Component({
  selector: 'app-history',
  imports: [RouterLink, DecimalPipe],
  template: `
    <p class="eyebrow">Cas d'usage CU3</p>
    <h1>Historique et alertes de régression</h1>
    <p class="lead small">Relancez l'analyse d'un site à chaque sprint : une baisse de 5 points ou plus depuis l'analyse
      précédente est signalée comme régression.</p>

    @if (!sites().length) {
      <section class="card"><p>Aucune analyse enregistrée pour l'instant. <a routerLink="/">Analysez un premier site</a>.</p></section>
    } @else {
      <section class="card" aria-labelledby="h-sites">
        <h2 id="h-sites" class="card__title">Sites suivis</h2>
        <table class="table">
          <caption class="sr-only">Sites analysés, dernier score et évolution</caption>
          <thead><tr><th scope="col">Site</th><th scope="col">Dernier score</th><th scope="col">Évolution</th>
            <th scope="col">Tendance</th><th scope="col">Analyses</th><th scope="col">Dernière analyse</th></tr></thead>
          <tbody>
            @for (s of sites(); track s.host) {
              <tr [class.row--alert]="s.regression">
                <th scope="row"><button class="linklike" type="button" (click)="open(s.host)" [attr.aria-expanded]="selected() === s.host">{{ s.host }}</button></th>
                <td><a [routerLink]="['/analyse', s.last_job]">{{ s.last_score | number: '1.0-0' }}/100</a></td>
                <td>
                  @if (s.delta === null) { <span class="muted">—</span> }
                  @else if (s.regression) { <span class="badge" data-status="fail">Régression {{ s.delta }}</span> }
                  @else { <span [class.pos]="s.delta > 0">{{ s.delta > 0 ? '+' : '' }}{{ s.delta }}</span> }
                </td>
                <td>
                  <svg class="spark" viewBox="0 0 100 28" width="100" height="28" role="img" [attr.aria-label]="sparkLabel(s)">
                    <line x1="0" x2="100" [attr.y1]="y(80)" [attr.y2]="y(80)" class="spark__th"/>
                    <polyline [attr.points]="points(s)" class="spark__line"/>
                  </svg>
                </td>
                <td>{{ s.analyses }}</td>
                <td>{{ s.last_at.slice(0, 16).replace('T', ' ') }}</td>
              </tr>
            }
          </tbody>
        </table>
      </section>
      @if (selected()) {
        <section class="card" aria-labelledby="h-detail">
          <h2 id="h-detail" class="card__title">Analyses de {{ selected() }}</h2>
          <ul class="plain-list">
            @for (r of rows(); track r.job_id) {
              <li><a [routerLink]="['/analyse', r.job_id]">{{ r.finished_at.slice(0, 16).replace('T', ' ') }}</a> —
                {{ r.score | number: '1.0-0' }}/100 · bloquants : {{ crit(r) }}</li>
            }
          </ul>
        </section>
      }
    }
  `,
})
export class HistoryPage {
  private api = inject(Api);
  sites = signal<SiteSummary[]>([]);
  rows = signal<HistoryRow[]>([]);
  selected = signal<string | null>(null);

  constructor() { this.api.sites().subscribe((s) => this.sites.set(s)); }

  open(host: string) {
    this.selected.set(host);
    this.api.history(host).subscribe((r) => this.rows.set(r));
  }
  y(score: number) { return 26 - (score / 100) * 24; }
  points(s: SiteSummary) {
    const n = s.scores.length;
    return s.scores.map((p, i) => `${n === 1 ? 50 : (i / (n - 1)) * 100},${this.y(p.score)}`).join(' ');
  }
  sparkLabel(s: SiteSummary) { return 'Scores successifs : ' + s.scores.map((p) => Math.round(p.score)).join(', '); }
  crit(r: HistoryRow) { return r.blockers.map((b) => b.criterion).join(', ') || 'aucun'; }
}
