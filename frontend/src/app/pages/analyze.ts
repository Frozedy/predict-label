import { Component, inject, signal } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { Api, Preset } from '../core/api';

@Component({
  selector: 'app-analyze',
  imports: [RouterLink],
  template: `
    <section class="hero">
      <p class="eyebrow">Avant le dépôt du dossier de labellisation</p>
      <h1>Estimez la note WCAG de votre site en moins de 3 minutes</h1>
      <p class="lead">Saisissez l'adresse d'un site public. L'outil ouvre jusqu'à trois pages du site, vérifie une
        trentaine de points d'accessibilité et vous donne la note probable du site, avec les corrections à faire pour
        atteindre 80/100, la note demandée pour le label.</p>
    </section>

    <div class="grid-2 grid-2--wide-left">
      <section class="card" aria-labelledby="form-title">
        <h2 id="form-title" class="card__title">Nouvelle analyse</h2>
        <form (submit)="submit($event)" novalidate>
          <div class="field">
            <label for="url">Adresse du site</label>
            <input id="url" type="url" inputmode="url" autocomplete="url" required [value]="url()"
                   (input)="url.set($any($event.target).value)" placeholder="https://www.exemple.gov.tn"
                   aria-describedby="url-aide url-erreur" [attr.aria-invalid]="error() ? 'true' : null">
            <p id="url-aide" class="hint">Pages publiques uniquement : les espaces protégés par identifiant ne sont pas analysés.</p>
            @if (error()) { <p id="url-erreur" class="field-error">{{ error() }}</p> }
          </div>
          <div class="field field--narrow">
            <label for="lang">Langue du rapport PDF</label>
            <select id="lang" [value]="lang()" (change)="lang.set($any($event.target).value)">
              <option value="fr">Français</option>
              <option value="en">English</option>
            </select>
          </div>
          <button class="btn btn--primary btn--lg" type="submit" [disabled]="busy()">
            {{ busy() ? 'Envoi…' : 'Analyser le site' }}
          </button>
        </form>
      </section>

      <aside class="card card--soft" aria-labelledby="ex-title">
        <h2 id="ex-title" class="card__title">Essayer avec un portail public</h2>
        <p class="muted small">Sites publics tunisiens de la liste de référence du comparatif.</p>
        <ul class="chips">
          @for (p of presets().slice(0, 8); track p.url) {
            <li><button type="button" class="chip" (click)="pick(p)">{{ p.name }}</button></li>
          }
        </ul>
        <p class="small"><a routerLink="/comparatif">Comparer plusieurs portails à la fois</a></p>
      </aside>
    </div>

    <section class="steps-intro" aria-labelledby="how-title">
      <h2 id="how-title">Ce que vous obtenez</h2>
      <ol class="feature-list">
        <li><strong>Une note sur 100</strong><span>La note que votre site obtiendrait probablement, avec une marge d'erreur.</span></li>
        <li><strong>Les problèmes principaux</strong><span>Les 5 points qui font le plus baisser la note, et comment les corriger.</span></li>
        <li><strong>Un plan pour progresser</strong><span>Les corrections à faire en premier pour gagner le plus de points avec le moins d'effort.</span></li>
        <li><strong>Un rapport à télécharger</strong><span>Un document PDF qui résume l'analyse, à partager avec votre équipe.</span></li>
      </ol>
    </section>
  `,
})
export class AnalyzePage {
  private api = inject(Api);
  private router = inject(Router);
  url = signal('');
  lang = signal<'fr' | 'en'>('fr');
  error = signal('');
  busy = signal(false);
  presets = signal<Preset[]>([]);

  constructor() {
    this.api.presets().subscribe((p) => this.presets.set(p));
  }

  pick(p: Preset) {
    this.url.set(p.url);
    document.getElementById('url')?.focus();
  }

  submit(event: Event) {
    event.preventDefault();
    let value = this.url().trim();
    if (value && !/^https?:\/\//i.test(value)) value = 'https://' + value;
    try {
      const u = new URL(value);
      if (!['http:', 'https:'].includes(u.protocol) || !u.hostname.includes('.')) throw new Error();
    } catch {
      this.error.set('Saisissez une adresse complète, par exemple https://www.exemple.gov.tn');
      document.getElementById('url')?.focus();
      return;
    }
    this.error.set('');
    this.busy.set(true);
    this.api.analyse(value, 'unknown', this.lang()).subscribe({
      next: (job) => this.router.navigate(['/analyse', job.job_id]),
      error: () => { this.busy.set(false); this.error.set('Le serveur d\'analyse ne répond pas. Vérifiez qu\'il est démarré.'); },
    });
  }
}
