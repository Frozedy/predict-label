import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable } from 'rxjs';

export type ServiceType = 'info' | 'form' | 'transactional' | 'unknown';
export type CheckStatus = 'pass' | 'warn' | 'fail';

export interface Blocker { criterion: string; name: string; impact_points: number; }
export interface Prediction {
  score: number; interval: [number, number]; interval_coverage: number; top_blockers: Blocker[];
  out_of_range: string[]; model_version: string; model_name: string;
}
export interface PlanStep { id: string; label: string; criteria: string[]; effort: string; gain: number; score_after: number; }
export interface Fix { id: string; label: string; criteria: string[]; effort: string; gain_alone: number; }
export interface ActionPlan {
  base_score: number; target: number; steps: PlanStep[]; final_score: number;
  steps_to_target: number | null; target_reachable: boolean; fixes: Fix[]; error?: string;
}
export interface CheckItem { feature: string; label: string; criterion: string; value: number; status: CheckStatus; }
export interface Checklist { items: CheckItem[]; counts: Record<CheckStatus, number>; ready: boolean; }
export interface Advice {
  criterion: string; name: string; title?: string; available: boolean; requirement?: string;
  common_problems?: string; how_to_test?: string; fix?: string; effort?: string; markdown?: string;
}
export interface Job {
  job_id: string; url: string; status: 'queued' | 'running' | 'done' | 'failed'; stage: string; submitted_at: string;
  service_type?: ServiceType; prediction?: Prediction; pages?: string[]; timings?: Record<string, number>;
  duration_s?: number; features?: Record<string, number | string>; checklist?: Checklist; action_plan?: ActionPlan;
  advice?: Record<string, Advice>; previous?: { score: number; finished_at: string; job_id: string; delta: number } | null;
  regression?: boolean; error?: { code: string; message: string }; report_url?: string; disclaimer: string;
}
export interface Simulation { fixes: string[]; base_score: number; score: number; gain: number; interval: [number, number]; }
export interface Source { n: number; id: string; title: string; document: string; criteria: string[]; score: number; }
export interface AdvisorAnswer { question: string; answer: string; mode: string; sources: Source[]; }
export interface AdvisorStatus { backend: string; model: string | null; provider_setting: string; chunks: number; suggestions: string[]; }
export interface GuideCriterion {
  id: string; level: 'A' | 'AA'; principle: string; title: string; what: string; why: string; hint: string;
  measured: boolean; has_details: boolean;
}
export type ChatEvent =
  | { type: 'meta'; mode: string; model: string | null; sources: Source[] }
  | { type: 'token'; text: string }
  | { type: 'error'; message: string }
  | { type: 'done' };
export interface Preset { name: string; url: string; service_type: ServiceType; sector: string; }
export interface BenchmarkItem {
  url: string; job_id: string; status: Job['status']; stage: string; score: number | null; interval: [number, number] | null;
  top_blockers: Blocker[] | null; error: { code: string; message: string } | null; checklist: Record<CheckStatus, number> | null;
}
export interface Benchmark {
  id: string; name: string; created_at: string; items: BenchmarkItem[]; finished: boolean; ranking: string[];
  average_score: number | null; common_blockers: [string, number][];
}
export interface HistoryRow {
  job_id: string; url: string; host: string; finished_at: string; score: number; low: number; high: number;
  model_version: string; blockers: Blocker[];
}
export interface SiteSummary {
  host: string; url: string; analyses: number; last_score: number; last_at: string; last_job: string;
  delta: number | null; regression: boolean; scores: { score: number; finished_at: string; job_id: string }[];
}

@Injectable({ providedIn: 'root' })
export class Api {
  private http = inject(HttpClient);

  analyse(url: string, service_type: ServiceType, lang: 'fr' | 'en'): Observable<Job> {
    return this.http.post<Job>('/analyses', { url, service_type, lang });
  }
  job(id: string): Observable<Job> { return this.http.get<Job>(`/analyses/${id}`); }
  simulate(id: string, fixes: string[]): Observable<Simulation> {
    return this.http.post<Simulation>(`/analyses/${id}/simulate`, { fixes });
  }
  ask(question: string, job_id?: string | null): Observable<AdvisorAnswer> {
    return this.http.post<AdvisorAnswer>('/advisor/ask', { question, job_id: job_id || null });
  }
  guide(): Observable<GuideCriterion[]> { return this.http.get<GuideCriterion[]>('/guide/criteria'); }

  /** Streamed assistant answer: calls onEvent for each line of the NDJSON response. */
  async chat(question: string, history: { role: 'user' | 'assistant'; content: string }[], jobId: string | null,
             onEvent: (e: ChatEvent) => void, signal?: AbortSignal): Promise<void> {
    const res = await fetch('/advisor/chat', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, signal,
      body: JSON.stringify({ question, history, job_id: jobId }),
    });
    if (!res.ok || !res.body) throw new Error(`HTTP ${res.status}`);
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      let nl: number;
      while ((nl = buffer.indexOf('\n')) >= 0) {
        const line = buffer.slice(0, nl).trim();
        buffer = buffer.slice(nl + 1);
        if (line) onEvent(JSON.parse(line) as ChatEvent);
      }
    }
    if (buffer.trim()) onEvent(JSON.parse(buffer) as ChatEvent);
  }

  advisorStatus(): Observable<AdvisorStatus> { return this.http.get<AdvisorStatus>('/advisor/status'); }
  presets(): Observable<Preset[]> { return this.http.get<Preset[]>('/benchmarks/presets'); }
  startBenchmark(name: string, urls: string[]): Observable<Benchmark> {
    return this.http.post<Benchmark>('/benchmarks', { name, urls });
  }
  benchmark(id: string): Observable<Benchmark> { return this.http.get<Benchmark>(`/benchmarks/${id}`); }
  sites(): Observable<SiteSummary[]> { return this.http.get<SiteSummary[]>('/history/sites'); }
  history(host?: string): Observable<HistoryRow[]> {
    return this.http.get<HistoryRow[]>('/history', { params: host ? { host } : {} });
  }
  model(): Observable<any> { return this.http.get('/model'); }
}

export const STAGES = [
  { id: 'crawling', label: 'Chargement des pages dans un navigateur' },
  { id: 'extracting', label: 'Mesure des caractéristiques d\'accessibilité' },
  { id: 'predicting', label: 'Prédiction du score et conseils' },
  { id: 'reporting', label: 'Rédaction du rapport PDF' },
];

export const ERROR_TEXT: Record<string, string> = {
  unreachable: 'Le site est injoignable depuis le serveur d\'analyse (adresse erronée, site hors ligne ou réseau filtré).',
  blocked: 'Le site refuse les accès automatisés (protection anti-robot). Essayez une autre page du site.',
  login_required: 'Cette page demande une authentification : seules les pages publiques peuvent être analysées.',
  robots_disallowed: 'Le fichier robots.txt du site interdit l\'analyse de cette page.',
  http_error: 'Le site a répondu par une erreur HTTP.',
  internal_error: 'Erreur interne pendant l\'analyse.',
};

export function verdict(p: Prediction, threshold = 80): { text: string; tone: 'good' | 'mid' | 'bad' } {
  const [low, high] = p.interval;
  if (low >= threshold) return { text: 'Probablement au-dessus du seuil de labellisation (80/100)', tone: 'good' };
  if (high >= threshold) return { text: 'Proche du seuil de 80/100 : corrigez les critères bloquants avant le dépôt', tone: 'mid' };
  return { text: 'Sous le seuil de 80/100 : un dépôt du dossier serait prématuré', tone: 'bad' };
}
