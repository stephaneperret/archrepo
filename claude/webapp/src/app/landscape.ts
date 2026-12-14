import { Injectable, inject } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { firstValueFrom } from 'rxjs';

export type InterfaceType = 'ui' | 'api' | 'msg';

/** An interface provided by a module. */
export interface InterfaceInfo {
  type: InterfaceType;
  module: string;
  name: string;
  /** Number of consumers, when known. */
  consumers?: number;
}

interface LandscapeInfo {
  title?: string;
  summary?: string;
  modules?: string[];
  interfaces?: InterfaceInfo[];
}

/** Landscape description (diagrams/landscape.json), fetched again on every page load. */
@Injectable({ providedIn: 'root' })
export class Landscape {
  private readonly http = inject(HttpClient);

  /** Landscape title (landscape.yml), shown with the landscape diagram. */
  title = '';
  /** File name of the landscape diagram. */
  summary = 'landscape.svg';
  /** Modules, each with a module-<name>.svg file. */
  modules: readonly string[] = [];
  /** Interfaces provided by the modules (empty when the landscape file is unknown). */
  interfaces: readonly InterfaceInfo[] = [];

  async load(): Promise<void> {
    try {
      const info = await firstValueFrom(
        this.http.get<LandscapeInfo>('diagrams/landscape.json', { headers: NO_CACHE }),
      );
      this.title = info.title ?? '';
      this.summary = info.summary ?? this.summary;
      this.modules = info.modules ?? [];
      this.interfaces = info.interfaces ?? [];
    } catch {
      this.modules = [];
      this.interfaces = [];
    }
  }

  diagramFile(module?: string): string {
    return module ? `module-${module}.svg` : this.summary;
  }
}

/** The diagrams change while the app is served: always ask the server for the current files. */
export const NO_CACHE = { 'Cache-Control': 'no-cache' };
