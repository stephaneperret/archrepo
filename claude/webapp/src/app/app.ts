import { Component, inject } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { Landscape } from './landscape';

@Component({
  selector: 'app-root',
  imports: [RouterOutlet, RouterLink, RouterLinkActive],
  template: `
    <header>
      <h1>ArchDSL Viewer</h1>
      <nav aria-label="Diagrams">
        <a routerLink="/" routerLinkActive="active" [routerLinkActiveOptions]="{ exact: true }">Summary</a>
        @for (m of modules; track m) {
          <a [routerLink]="['/module', m]" routerLinkActive="active">{{ m }}</a>
        }
      </nav>
    </header>
    <main>
      <router-outlet />
    </main>
  `,
})
export class App {
  protected readonly modules = inject(Landscape).modules;
}
