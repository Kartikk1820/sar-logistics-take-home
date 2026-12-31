import { Component, inject } from '@angular/core';
import { DOCUMENT } from '@angular/common';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';

/** The enquiry tracker (Part C) is a separate app with its own login; link to it from the sidebar. */
const ENQUIRY_APP = { local: 'http://localhost:4201', live: 'https://kartik1820.pythonanywhere.com' };

@Component({
  selector: 'app-root',
  imports: [RouterOutlet, RouterLink, RouterLinkActive],
  templateUrl: './app.html',
  styleUrl: './app.scss',
})
export class App {
  private readonly host = inject(DOCUMENT).location.hostname;
  protected readonly enquiryUrl = ['localhost', '127.0.0.1'].includes(this.host) ? ENQUIRY_APP.local : ENQUIRY_APP.live;
}
