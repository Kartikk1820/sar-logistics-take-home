import { ApplicationConfig, inject, provideAppInitializer, provideBrowserGlobalErrorListeners } from '@angular/core';
import { provideHttpClient, withFetch, withInterceptors, withXsrfConfiguration } from '@angular/common/http';
import { provideRouter, withComponentInputBinding } from '@angular/router';
import { firstValueFrom, catchError, of } from 'rxjs';
import { routes } from './app.routes';
import { AuthStore, authInterceptor } from './core/auth';

export const appConfig: ApplicationConfig = {
  providers: [
    provideBrowserGlobalErrorListeners(),
    // Django's CSRF cookie/header names, so every POST/PATCH carries the token.
    provideHttpClient(withFetch(), withXsrfConfiguration({ cookieName: 'csrftoken', headerName: 'X-CSRFToken' }), withInterceptors([authInterceptor])),
    provideRouter(routes, withComponentInputBinding()),
    // Find out who is signed in before the first screen is chosen.
    provideAppInitializer(() => firstValueFrom(inject(AuthStore).load().pipe(catchError(() => of(null))))),
  ],
};
