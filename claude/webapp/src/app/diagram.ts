import { Component, ElementRef, effect, inject, input, signal, viewChild } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Router, RouterLink } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { Landscape, NO_CACHE, Operation } from './landscape';
import { OperationViewer } from './operation-dialog';

@Component({
  selector: 'app-diagram',
  imports: [RouterLink],
  template: `
    <div class="toolbar">
      @if (name()) {
        <a class="back" routerLink="/">← Landscape</a>
        <h2>Module {{ name() }}</h2>
      } @else {
        <h2>{{ title ? 'Architecture: ' + title + ' - landscape diagram' : 'Landscape diagram' }}</h2>
        <span class="hint">Click a module to display its diagram.</span>
      }
    </div>
    @if (error()) {
      <p class="error">{{ error() }}</p>
    }
    <div class="diagram" #host></div>
  `,
})
export class DiagramComponent {
  /** Module name (route parameter); absent for the landscape. */
  readonly name = input<string>();

  private readonly http = inject(HttpClient);
  private readonly landscape = inject(Landscape);
  private readonly router = inject(Router);
  private readonly viewer = inject(OperationViewer);
  private readonly host = viewChild.required<ElementRef<HTMLElement>>('host');
  protected readonly error = signal('');
  /** Landscape title (landscape.yml), shown with the landscape diagram. */
  protected readonly title = this.landscape.title;

  constructor() {
    effect(() => {
      const module = this.name();
      void this.load(module);
    });
  }

  private async load(module?: string): Promise<void> {
    const host = this.host().nativeElement;
    if (module && !this.landscape.modules.includes(module)) {
      host.innerHTML = '';
      this.error.set(`Unknown module: ${module}`);
      return;
    }
    try {
      const svg = await firstValueFrom(
        this.http.get(`diagrams/${this.landscape.diagramFile(module)}`, { responseType: 'text', headers: NO_CACHE }),
      );
      // The SVG comes from the diagrams folder: insert it as is (Angular's sanitizer
      // would strip <style> and the arrowhead markers).
      host.innerHTML = svg;
      this.error.set('');
      this.makeModulesClickable(host, module);
      this.makeInterfacesClickable(host, module);
    } catch {
      host.innerHTML = '';
      this.error.set(`Unable to load ${this.landscape.diagramFile(module)}.`);
    }
  }

  /** Makes boxes titled with a module name clickable (except the displayed module). */
  private makeModulesClickable(host: HTMLElement, current?: string): void {
    host.querySelectorAll<SVGTextElement>('text.th').forEach((text) => {
      const label = text.textContent?.trim() ?? '';
      if (!this.landscape.modules.includes(label) || label === current) {
        return;
      }
      const target = text.closest('g.c-teal') ?? text.previousElementSibling ?? text;
      if (target.tagName === 'rect' && target.parentElement?.classList.contains('c-gray')) {
        return;
      }
      for (const el of [target, text]) {
        el.classList.add('nav');
        el.addEventListener('click', () => this.router.navigate(['/module', label]));
      }
      target.setAttribute('role', 'link');
      target.setAttribute('tabindex', '0');
      target.addEventListener('keydown', (e) => {
        if ((e as KeyboardEvent).key === 'Enter') {
          this.router.navigate(['/module', label]);
        }
      });
    });
  }

  /**
   * Operation of the interface `name`: the one of the displayed module, else the only one with that id.
   * `ref` (`data-ref="<provider>/<name>"` on a pill) names the provider when the label is ambiguous.
   */
  private operation(name: string, current?: string, ref?: string): Operation | undefined {
    const operations = this.landscape.operations;
    if (ref) {
      const provider = ref.split('/')[0];
      // A message of the displayed module on the provider's channel (subscribe for a user).
      const message = [operations[`${current}/${ref}`], operations[`${current}/${name}`]].find(
        (o) => o?.channel?.split('/')[1] === provider,
      );
      return message ?? operations[ref];
    }
    if (current && operations[`${current}/${name}`]) {
      return operations[`${current}/${name}`];
    }
    const found = Object.values(operations).filter((o) => o.interface === name);
    return found.length === 1 ? found[0] : undefined;
  }

  /** Interface pills whose REST operation is described (openapi.yml) open the operation pop-up. */
  private makeInterfacesClickable(host: HTMLElement, current?: string): void {
    host.querySelectorAll<SVGGElement>('g.box').forEach((pill) => {
      const label = pill.querySelector(':scope > rect[rx="12"]') && pill.querySelector(':scope > text.ts');
      const op = label ? this.operation(label.textContent?.trim() ?? '', current, pill.dataset['ref']) : undefined;
      if (!op) {
        return;
      }
      // The descriptions are fetched again at each click: a changed openapi.yml / asyncapi.yml
      // shows in the pop-up without reloading the page.
      const open = async () => {
        await this.landscape.loadOperations();
        const name = label?.textContent?.trim() ?? '';
        this.viewer.open(this.operation(name, current, pill.dataset['ref']) ?? op);
      };
      pill.classList.add('nav');
      pill.setAttribute('role', 'button');
      pill.setAttribute('tabindex', '0');
      pill.addEventListener('click', open);
      pill.addEventListener('keydown', (e) => {
        if ((e as KeyboardEvent).key === 'Enter') {
          open();
        }
      });
    });
  }
}
