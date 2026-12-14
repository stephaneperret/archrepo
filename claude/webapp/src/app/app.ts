import { Component, inject } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { Interfaces } from './interfaces';
import { Landscape } from './landscape';

@Component({
  selector: 'app-root',
  imports: [RouterOutlet, RouterLink, RouterLinkActive, Interfaces],
  template: `
    <header>
      <h1>ArchDSL Viewer</h1>
      <nav aria-label="Diagrams">
        <a routerLink="/" routerLinkActive="active" [routerLinkActiveOptions]="{ exact: true }">Landscape</a>
        @for (m of modules; track m) {
          <a [routerLink]="['/module', m]" routerLinkActive="active">{{ m }}</a>
        }
      </nav>
    </header>
    <div class="layout">
      @if (hasInterfaces) {
        <app-interfaces />
      }
      <main>
        <router-outlet />
      </main>
    </div>
  `,
})
export class App {
  private readonly landscape = inject(Landscape);
  protected readonly modules = this.landscape.modules;
  protected readonly hasInterfaces = this.landscape.interfaces.length > 0;
}
