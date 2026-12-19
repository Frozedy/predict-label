import { Component, ElementRef, OnDestroy, inject, signal, viewChild } from '@angular/core';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { AdvisorStatus, Api, Job, Source } from '../core/api';
import { MarkdownPipe } from '../core/markdown';

interface Message { role: 'user' | 'assistant'; text: string; sources?: Source[]; streaming?: boolean; error?: string; }

@Component({
  selector: 'app-assistant',
  imports: [MarkdownPipe, RouterLink],
  template: `
    <div class="page-head">
      <div>
        <p class="eyebrow">Assistant accessibilité</p>
        <h1>Posez vos questions sur l'accessibilité et le label</h1>
        <p class="lead small">L'assistant répond à partir d'une base de {{ status()?.chunks || '…' }} fiches (critères WCAG,
          problèmes courants des portails publics, préparation du dossier) et indique ses sources. Vous pouvez enchaîner
          les questions : il se souvient de la conversation.</p>
      </div>
      <p class="mode-pill" [attr.data-llm]="status()?.backend !== 'none'">
        @if (status()?.backend === 'ollama') { Ollama · {{ status()?.model }} }
        @else if (status() && status()!.backend !== 'none') { {{ status()?.backend }} · {{ status()?.model }} }
        @else { Réponses tirées des fiches }
      </p>
    </div>

    @if (context()) {
      <p class="alert alert--info">Contexte : analyse de <strong>{{ context()!.url }}</strong>
        (score {{ context()!.prediction?.score }}/100). Les questions sur « mon site » utilisent ses critères bloquants.
        <a [routerLink]="['/analyse', context()!.job_id]">Revenir au résultat</a></p>
    }

    <section class="chat card" aria-label="Conversation">
      <div class="chat__toolbar">
        <span class="muted small">{{ messages().length ? exchanges() + ' échange(s)' : 'Nouvelle conversation' }}</span>
        <button class="btn btn--ghost" type="button" (click)="reset()" [disabled]="!messages().length">Nouvelle conversation</button>
      </div>
      <div class="chat__log" #log role="log" tabindex="0" aria-label="Messages de la conversation" aria-live="polite" aria-relevant="additions">
        @if (!messages().length) {
          <div class="chat__empty">
            <p>Exemples de questions :</p>
            <ul class="chips">
              @for (s of suggestions(); track s) {
                <li><button class="chip" type="button" (click)="ask(s)">{{ s }}</button></li>
              }
            </ul>
          </div>
        }
        @for (m of messages(); track $index) {
          <article class="msg" [attr.data-role]="m.role" [attr.aria-busy]="m.streaming ? 'true' : null">
            <h2 class="sr-only">{{ m.role === 'user' ? 'Votre question' : 'Réponse de l\\'assistant' }}</h2>
            @if (m.role === 'user') { <p>{{ m.text }}</p> }
            @else {
              @if (m.error) { <p class="msg__error">{{ m.error }}</p> }
              @if (!m.text && m.streaming) { <p class="muted">Réflexion en cours…</p> }
              <div class="md" [class.typing]="m.streaming" [innerHTML]="m.text | markdown"></div>
              @if (m.sources?.length && !m.streaming) {
                <div class="sources">
                  <span class="small muted">Sources :</span>
                  <ol class="sources__list">
                    @for (s of m.sources; track s.id) {
                      <li><span class="sources__n">[{{ s.n }}]</span> {{ s.title }} <span class="muted">— {{ s.document }}</span></li>
                    }
                  </ol>
                </div>
              }
            }
          </article>
        }
      </div>
      <form class="chat__form" (submit)="send($event)">
        <label for="question" class="sr-only">Votre question</label>
        <textarea id="question" rows="2" [value]="draft()" (input)="draft.set($any($event.target).value)"
                  (keydown.enter)="enter($event)" placeholder="Ex. : comment corriger les liens « cliquez ici » ?"></textarea>
        @if (busy()) {
          <button class="btn btn--secondary" type="button" (click)="stop()">Arrêter</button>
        } @else {
          <button class="btn btn--primary" type="submit" [disabled]="draft().trim().length < 1">Envoyer</button>
        }
      </form>
    </section>
    @if (status()?.backend === 'none') {
      <p class="muted small">Pour des réponses rédigées et une vraie conversation, démarrez Ollama sur ce PC
        (il est détecté automatiquement, sans configuration).</p>
    }
  `,
})
export class AssistantPage implements OnDestroy {
  private api = inject(Api);
  private log = viewChild<ElementRef<HTMLElement>>('log');
  status = signal<AdvisorStatus | null>(null);
  suggestions = signal<string[]>([]);
  messages = signal<Message[]>([]);
  draft = signal('');
  busy = signal(false);
  context = signal<Job | null>(null);
  exchanges = () => this.messages().filter((m) => m.role === 'user').length;
  private jobId: string | null = null;
  private controller: AbortController | null = null;

  constructor() {
    this.api.advisorStatus().subscribe((s) => { this.status.set(s); if (!this.context()) this.suggestions.set(s.suggestions); });
    inject(ActivatedRoute).queryParamMap.subscribe((q) => {
      this.jobId = q.get('job');
      const question = q.get('q');
      if (question) setTimeout(() => this.ask(question));
      if (this.jobId) {
        this.api.job(this.jobId).subscribe((j) => {
          if (j.status === 'done') {
            this.context.set(j);
            this.suggestions.set(['Que dois-je corriger en priorité sur mon site ?', 'Mon site peut-il obtenir le label ?',
              'Explique-moi le premier critère bloquant de mon site', ...(this.status()?.suggestions || []).slice(0, 3)]);
          }
        });
      }
    });
  }

  enter(e: Event) {
    const k = e as KeyboardEvent;
    if (!k.shiftKey) { k.preventDefault(); this.send(e); }
  }

  send(e: Event) { e.preventDefault(); this.ask(this.draft()); }

  reset() { this.stop(); this.messages.set([]); document.getElementById('question')?.focus(); }

  stop() { this.controller?.abort(); }

  private patchLast(fn: (m: Message) => Message) {
    this.messages.update((list) => [...list.slice(0, -1), fn(list[list.length - 1])]);
  }

  async ask(question: string) {
    question = question.trim();
    if (!question || this.busy()) return;
    const history = this.messages().filter((m) => m.text && !m.error).map((m) => ({ role: m.role, content: m.text }));
    this.messages.update((m) => [...m, { role: 'user', text: question }, { role: 'assistant', text: '', streaming: true }]);
    this.draft.set('');
    this.busy.set(true);
    this.controller = new AbortController();
    this.scroll();
    try {
      await this.api.chat(question, history, this.context() ? this.jobId : null, (e) => {
        if (e.type === 'meta') this.patchLast((m) => ({ ...m, sources: e.sources }));
        else if (e.type === 'token') { this.patchLast((m) => ({ ...m, text: m.text + e.text })); this.scroll(); }
        else if (e.type === 'error') this.patchLast((m) => ({ ...m, error: e.message }));
      }, this.controller.signal);
    } catch (err) {
      const aborted = (err as Error)?.name === 'AbortError';
      this.patchLast((m) => ({ ...m, text: m.text + (aborted ? '\n\n_(réponse arrêtée)_' : ''),
        error: aborted ? undefined : 'Le serveur ne répond pas. Réessayez dans un instant.' }));
    } finally {
      this.patchLast((m) => ({ ...m, streaming: false }));
      this.busy.set(false);
      this.controller = null;
      this.scroll();
    }
  }

  private scroll() {
    setTimeout(() => { const el = this.log()?.nativeElement; if (el) el.scrollTop = el.scrollHeight; });
  }

  ngOnDestroy() { this.stop(); }
}
