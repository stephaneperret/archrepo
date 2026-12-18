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

/** Schema of an OpenAPI body or parameter (references already resolved). */
export interface OpenApiSchema {
  type?: string;
  format?: string;
  description?: string;
  enum?: unknown[];
  required?: string[];
  properties?: Record<string, OpenApiSchema>;
  items?: OpenApiSchema;
  circular?: string;
}

export interface OperationContent {
  mediaType: string;
  schema?: OpenApiSchema;
}

/** An operation described in modules/<module>/openapi.yml (`api` interface) or asyncapi.yml (`msg` interface). */
export interface Operation {
  module: string;
  kind: 'api' | 'msg';
  /** Interface identifier: the operationId of an api, the message id of a msg. */
  interface: string;
  operationId: string;
  /** msg: AsyncAPI action, channel and message. */
  action?: string;
  channel?: string;
  message?: { name?: string; title?: string; contentType?: string; payload?: OpenApiSchema; headers?: OpenApiSchema };
  method: string;
  path: string;
  server: string;
  summary?: string;
  description?: string;
  tags: string[];
  security: string[];
  parameters?: { name: string; in: string; required?: boolean; description?: string; schema?: OpenApiSchema }[];
  requestBody?: { required: boolean; contents: OperationContent[] };
  responses?: { status: string; description?: string; contents: OperationContent[] }[];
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
  /** REST operations by `module/operationId` (diagrams/openapi.json). */
  operations: Readonly<Record<string, Operation>> = {};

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
    await this.loadOperations();
  }

  /** Reads the OpenAPI / AsyncAPI descriptions again (they change while the app is served). */
  async loadOperations(): Promise<void> {
    try {
      const api = await firstValueFrom(
        this.http.get<{ operations?: Record<string, Operation> }>('diagrams/openapi.json', { headers: NO_CACHE }),
      );
      this.operations = api.operations ?? {};
    } catch {
      this.operations = {};
    }
  }

  diagramFile(module?: string): string {
    return module ? `module-${module}.svg` : this.summary;
  }
}

/** The diagrams change while the app is served: always ask the server for the current files. */
export const NO_CACHE = { 'Cache-Control': 'no-cache' };
