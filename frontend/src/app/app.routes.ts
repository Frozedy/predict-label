import { Routes } from '@angular/router';

export const routes: Routes = [
  { path: '', title: 'Analyser un site - Predict-Label', loadComponent: () => import('./pages/analyze').then((m) => m.AnalyzePage) },
  { path: 'analyse/:id', title: 'Résultat de l\'analyse - Predict-Label', loadComponent: () => import('./pages/result').then((m) => m.ResultPage) },
  { path: 'criteres', title: 'Les critères WCAG expliqués - Predict-Label', loadComponent: () => import('./pages/criteria').then((m) => m.CriteriaPage) },
  { path: 'assistant', title: 'Assistant WCAG - Predict-Label', loadComponent: () => import('./pages/assistant').then((m) => m.AssistantPage) },
  { path: 'comparatif', title: 'Comparatif de portails - Predict-Label', loadComponent: () => import('./pages/benchmark').then((m) => m.BenchmarkPage) },
  { path: 'historique', title: 'Historique et régressions - Predict-Label', loadComponent: () => import('./pages/history').then((m) => m.HistoryPage) },
  { path: 'methode', title: 'Méthode et modèle - Predict-Label', loadComponent: () => import('./pages/method').then((m) => m.MethodPage) },
  { path: '**', redirectTo: '' },
];
