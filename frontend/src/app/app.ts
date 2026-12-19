import { Component, inject, signal } from '@angular/core';
import { NavigationEnd, Router, RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { filter } from 'rxjs';

@Component({
  selector: 'app-root',
  imports: [RouterOutlet, RouterLink, RouterLinkActive],
  template: `
    <a class="skip" href="#contenu" (click)="focusMain($event)">Aller au contenu</a>
    <header class="topbar">
      <div class="wrap topbar__inner">
        <a routerLink="/" class="brand" aria-label="Predict-Label, accueil">
          <span class="brand__mark" aria-hidden="true">
            <svg viewBox="0 0 32 32" width="32" height="32"><rect width="32" height="32" rx="7" fill="#0b2545"/>
              <path d="M8 22 L13 15 L17 18 L24 9" stroke="#fff" stroke-width="2.6" fill="none" stroke-linecap="round" stroke-linejoin="round"/>
              <circle cx="24" cy="9" r="2.6" fill="#e4002b"/></svg>
          </span>
          <span><span class="brand__name">Predict-Label</span>
            <span class="brand__sub">Estimateur de conformité WCAG 2.1</span></span>
        </a>
        <button class="menu-btn" type="button" [attr.aria-expanded]="menuOpen()" aria-controls="nav-principale"
                (click)="menuOpen.set(!menuOpen())">Menu</button>
        <nav id="nav-principale" aria-label="Navigation principale" [class.open]="menuOpen()">
          <ul>
            @for (item of nav; track item.path) {
              <li><a [routerLink]="item.path" routerLinkActive="active" [routerLinkActiveOptions]="{ exact: item.path === '/' }"
                     ariaCurrentWhenActive="page" (click)="menuOpen.set(false)">{{ item.label }}</a></li>
            }
          </ul>
        </nav>
      </div>
    </header>
    <main id="contenu" tabindex="-1" class="wrap main">
      <router-outlet />
    </main>
    <footer class="footer">
      <div class="wrap footer__inner">
        <span>© 2026 Predict-Label</span>
        <span class="muted">Le score est une estimation et ne remplace pas l'avis de la commission de labellisation.</span>
      </div>
    </footer>
  `,
})
export class App {
  private router = inject(Router);
  protected menuOpen = signal(false);
  protected nav = [
    { path: '/', label: 'Analyser un site' },
    { path: '/criteres', label: 'Critères WCAG' },
    { path: '/assistant', label: 'Assistant' },
    { path: '/comparatif', label: 'Comparatif' },
    { path: '/historique', label: 'Historique' },
    { path: '/methode', label: 'Méthode et modèle' },
  ];

  constructor() {
    // After each navigation, move focus to the page heading so screen readers announce the new view.
    this.router.events.pipe(filter((e) => e instanceof NavigationEnd)).subscribe(() => {
      setTimeout(() => {
        const h1 = document.querySelector<HTMLElement>('main h1');
        if (h1) { h1.setAttribute('tabindex', '-1'); h1.focus({ preventScroll: false }); }
      });
    });
  }

  focusMain(event: Event) {
    event.preventDefault();
    document.getElementById('contenu')?.focus();
  }
}
