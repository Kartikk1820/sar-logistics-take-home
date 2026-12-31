import { inject } from '@angular/core';
import { CanActivateFn, Router, Routes } from '@angular/router';
import { AuthStore } from './core/auth';

const signedIn: CanActivateFn = () => (inject(AuthStore).user() ? true : inject(Router).createUrlTree(['/login']));
const signedOut: CanActivateFn = () => (inject(AuthStore).user() ? inject(Router).createUrlTree(['/']) : true);

export const routes: Routes = [
  { path: 'login', title: 'Sign in · SAR Enquiries', canActivate: [signedOut], loadComponent: () => import('./pages/login/login').then((m) => m.LoginPage) },
  { path: '', title: 'Enquiries · SAR', canActivate: [signedIn], loadComponent: () => import('./pages/enquiries/enquiries').then((m) => m.EnquiriesPage) },
  { path: '**', redirectTo: '' },
];
