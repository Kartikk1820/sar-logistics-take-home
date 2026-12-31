import { Component, inject } from '@angular/core';
import { Router, RouterOutlet } from '@angular/router';
import { AuthStore } from './core/auth';

@Component({
  selector: 'app-root',
  imports: [RouterOutlet],
  templateUrl: './app.html',
  styleUrl: './app.scss',
})
export class App {
  private readonly router = inject(Router);
  private readonly auth = inject(AuthStore);
  protected readonly user = this.auth.user;

  protected signOut() {
    this.auth.logout().subscribe(() => this.router.navigateByUrl('/login'));
  }
}
