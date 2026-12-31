import { HttpClient, HttpErrorResponse, HttpInterceptorFn } from '@angular/common/http';
import { Service, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { Observable, catchError, tap, throwError } from 'rxjs';
import { User } from './models';

/** Who is signed in. `undefined` = not asked yet, `null` = signed out. */
@Service()
export class AuthStore {
  private readonly http = inject(HttpClient);
  readonly user = signal<User | null | undefined>(undefined);

  /** Asks the server who we are (this also plants the CSRF cookie). Never fails: errors mean signed out. */
  load(): Observable<User> {
    return this.http.get<User>('/api/auth/me/').pipe(
      tap((u) => this.user.set(u.authenticated ? u : null)),
      catchError((e) => { this.user.set(null); return throwError(() => e); }),
    );
  }
  login(username: string, password: string): Observable<User> {
    return this.http.post<User>('/api/auth/login/', { username, password }).pipe(tap((u) => this.user.set(u)));
  }
  logout(): Observable<unknown> {
    return this.http.post('/api/auth/logout/', {}).pipe(tap(() => this.user.set(null)));
  }
}

/** Any 401 from the API means the session ended: go back to the login page. */
export const authInterceptor: HttpInterceptorFn = (req, next) => {
  const auth = inject(AuthStore);
  const router = inject(Router);
  return next(req).pipe(
    catchError((err: HttpErrorResponse) => {
      if (err.status === 401 && !req.url.includes('/api/auth/')) {
        auth.user.set(null);
        router.navigateByUrl('/login');
      }
      return throwError(() => err);
    }),
  );
};
