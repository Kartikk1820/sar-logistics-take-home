import { Component, inject, signal } from '@angular/core';
import { NonNullableFormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router } from '@angular/router';
import { AuthStore } from '../../core/auth';

@Component({
  selector: 'app-login',
  imports: [ReactiveFormsModule],
  template: `
    <div class="wrap">
      <form class="card box" [formGroup]="form" (ngSubmit)="submit()" novalidate>
        <h1>Sign in</h1>
        <p class="muted small">Each salesperson sees only their own enquiries.</p>
        @if (error()) { <p class="callout bad" role="alert">{{ error() }}</p> }
        <div class="field">
          <label for="u">Username</label>
          <input id="u" class="input" formControlName="username" autocomplete="username" autocapitalize="none" spellcheck="false" />
        </div>
        <div class="field">
          <label for="p">Password</label>
          <input id="p" class="input" type="password" formControlName="password" autocomplete="current-password" />
        </div>
        <button class="btn primary" type="submit" [disabled]="busy()">{{ busy() ? 'Signing in…' : 'Sign in' }}</button>
        <p class="small muted hint">Demo accounts are named <code>firstname.lastname</code>, e.g. <code>rahul.sharma</code>. The password is in the README.</p>
      </form>
    </div>
  `,
  styles: `
    .wrap { display: grid; place-items: center; min-height: 70vh; padding: 24px; }
    .box { width: min(380px, 100%); padding: 22px; display: flex; flex-direction: column; gap: 14px; }
    h1 { margin: 0; }
    .hint { margin: 0; }
  `,
})
export class LoginPage {
  private readonly auth = inject(AuthStore);
  private readonly router = inject(Router);
  protected readonly error = signal('');
  protected readonly busy = signal(false);
  protected readonly form = inject(NonNullableFormBuilder).group({
    username: ['', Validators.required],
    password: ['', Validators.required],
  });

  protected submit() {
    this.form.markAllAsTouched();
    if (this.form.invalid) { this.error.set('Enter your username and password.'); return; }
    const { username, password } = this.form.getRawValue();
    this.busy.set(true);
    this.error.set('');
    this.auth.login(username.trim(), password).subscribe({
      next: () => this.router.navigateByUrl('/'),
      error: (e) => {
        this.busy.set(false);
        this.error.set(e.status === 429 ? 'Too many attempts. Wait a minute and try again.' : e.error?.detail ?? 'Could not sign in. Please try again.');
      },
    });
  }
}
