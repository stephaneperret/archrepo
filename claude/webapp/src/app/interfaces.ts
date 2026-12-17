import { Component, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { InterfaceInfo, InterfaceType, Landscape } from './landscape';

const STORAGE_KEY = 'archdsl.interfaces.collapsed';

const CATEGORIES: readonly { type: InterfaceType; label: string }[] = [
  { type: 'ui', label: 'UI' },
  { type: 'api', label: 'API' },
  { type: 'msg', label: 'MSG' },
];

/** Left panel listing the provided interfaces by category (UI, API, MSG) as module/interface. */
@Component({
  selector: 'app-interfaces',
  imports: [RouterLink],
  template: `
    <aside class="interfaces" [class.collapsed]="collapsed()" aria-label="Interfaces">
      <div class="inner">
      <button
        type="button"
        class="toggle"
        [attr.aria-expanded]="!collapsed()"
        aria-controls="interface-list"
        (click)="toggle()"
      >
        <span aria-hidden="true">{{ collapsed() ? '»' : '«' }}</span>
        <span class="label">Interfaces</span>
      </button>
      @if (!collapsed()) {
        <div id="interface-list" class="list">
          @for (c of categories; track c.type) {
            <section>
              <h3>
                <svg class="ico" viewBox="0 0 16 16" width="14" height="14" aria-hidden="true">
                  @switch (c.type) {
                    @case ('ui') {
                      <rect x="2" y="3" width="12" height="10" rx="1" />
                      <path d="M2 6 H14" />
                    }
                    @case ('api') {
                      <path d="M6 2.5 Q4 2.5 4 4.5 L4 6.5 Q4 8 2.5 8 Q4 8 4 9.5 L4 11.5 Q4 13.5 6 13.5" />
                      <path d="M10 2.5 Q12 2.5 12 4.5 L12 6.5 Q12 8 13.5 8 Q12 8 12 9.5 L12 11.5 Q12 13.5 10 13.5" />
                    }
                    @default {
                      <rect x="2" y="3.5" width="12" height="9" rx="1" />
                      <path d="M2 4 L8 9 L14 4" />
                    }
                  }
                </svg>
                <span>{{ c.label }} ({{ c.items.length }})</span>
              </h3>
              <ul>
                @for (i of c.items; track i.module + '/' + i.name) {
                  <li>
                    <a [routerLink]="['/module', i.module]" [title]="tooltip(i)">
                      <span>{{ i.module }}/{{ i.name }}</span>
                      @if (i.consumers !== undefined) {
                        <span class="uses">{{ i.consumers }}</span>
                      }
                    </a>
                  </li>
                }
              </ul>
            </section>
          }
        </div>
      }
      </div>
    </aside>
  `,
})
export class Interfaces {
  /** Interfaces per category, in the order UI, API, MSG, then by module and name. */
  protected readonly categories = CATEGORIES.map((c) => ({
    ...c,
    items: inject(Landscape)
      .interfaces.filter((i) => i.type === c.type)
      .sort(byModuleAndName),
  })).filter((c) => c.items.length > 0);

  protected readonly collapsed = signal(read());

  protected tooltip(i: InterfaceInfo): string {
    const used = i.consumers === undefined ? '' : ` - ${i.consumers} consumer(s)`;
    return `Module ${i.module}${used}`;
  }

  protected toggle(): void {
    this.collapsed.update((v) => !v);
    try {
      localStorage.setItem(STORAGE_KEY, String(this.collapsed()));
    } catch {
      // Storage unavailable: the state is only kept until the next page load.
    }
  }
}

function byModuleAndName(a: InterfaceInfo, b: InterfaceInfo): number {
  return a.module.localeCompare(b.module) || a.name.localeCompare(b.name);
}

function read(): boolean {
  try {
    return localStorage.getItem(STORAGE_KEY) === 'true';
  } catch {
    return false;
  }
}
