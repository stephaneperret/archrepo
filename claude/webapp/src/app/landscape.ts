import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { firstValueFrom } from 'rxjs';

interface LandscapeInfo {
  title?: string;
  summary?: string;
  modules?: string[];
}

/** Landscape description (diagrams/landscape.json), fetched again on every page load. */
@Injectable({ providedIn: 'root' })
export class Landscape {
  private readonly http = inject(HttpClient);

  /** Landscape title (landscape.yml), shown with the summary diagram. */
  title = '';
  /** File name of the summary diagram. */
  summary = 'summary.svg';
  /** Modules, each with a module-<name>.svg file. */
  modules: readonly string[] = [];

  async load(): Promise<void> {
    try {
      const info = await firstValueFrom(
        this.http.get<LandscapeInfo>('diagrams/landscape.json', { headers: NO_CACHE }),
      );
      this.title = info.title ?? '';
      this.summary = info.summary ?? this.summary;
      this.modules = info.modules ?? [];
    } catch {
      this.modules = [];
    }
  }

  diagramFile(module?: string): string {
    return module ? `module-${module}.svg` : this.summary;
  }
}

/** The diagrams change while the app is served: always ask the server for the current files. */
export const NO_CACHE = { 'Cache-Control': 'no-cache' };
