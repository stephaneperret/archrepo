import { Component, inject } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { Interfaces } from './interfaces';
import { Landscape } from './landscape';
import { OperationDialog, OperationViewer } from './operation-dialog';

@Component({
  selector: 'app-root',
  imports: [RouterOutlet, RouterLink, RouterLinkActive, Interfaces, OperationDialog],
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
    @if (viewer.selected(); as op) {
      <app-operation-dialog [op]="op" (closed)="viewer.close()" />
    }
  `,
})
export class App {
  protected readonly viewer = inject(OperationViewer);
  private readonly landscape = inject(Landscape);
  protected readonly modules = this.landscape.modules;
  protected readonly hasInterfaces = this.landscape.interfaces.length > 0;
}
