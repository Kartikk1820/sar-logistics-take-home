import { Routes } from '@angular/router';

export const routes: Routes = [
  { path: '', title: 'Dashboard · SAR', loadComponent: () => import('./pages/dashboard/dashboard').then((m) => m.DashboardPage) },
  { path: 'data-quality', title: 'Data quality · SAR', loadComponent: () => import('./pages/data-quality/data-quality').then((m) => m.DataQualityPage) },
  { path: 'definitions', title: 'Definitions · SAR', loadComponent: () => import('./pages/definitions/definitions').then((m) => m.DefinitionsPage) },
  { path: '**', redirectTo: '' },
];
