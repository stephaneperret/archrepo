import { Component, HostListener, Injectable, input, output, signal } from '@angular/core';
import { OpenApiSchema, Operation, OperationContent } from './landscape';

interface Row {
  name: string;
  type: string;
  required: boolean;
  description?: string;
}

/** One line per field of a schema; nested objects and arrays get dotted names (`items[].name`). */
export function schemaRows(schema: OpenApiSchema | undefined, prefix = '', required = false): Row[] {
  if (!schema) {
    return [];
  }
  if (schema.circular) {
    return [{ name: prefix || '(body)', type: `recursive ${schema.circular}`, required }];
  }
  if (schema.type === 'array' && schema.items && !prefix) {
    // Body that is an array (e.g. a list of places): describe the fields of one item.
    return schemaRows(schema.items, '[]', required);
  }
  if (schema.type === 'object' || schema.properties) {
    const rows: Row[] = [];
    for (const [name, child] of Object.entries(schema.properties ?? {})) {
      const path = prefix ? (prefix === '[]' ? `[].${name}` : `${prefix}.${name}`) : name;
      const isRequired = schema.required?.includes(name) ?? false;
      const nested = child.type === 'object' || child.properties || child.type === 'array';
      rows.push({ name: path, type: label(child), required: isRequired, description: child.description });
      if (nested) {
        rows.push(...schemaRows(child.type === 'array' ? child.items : child, child.type === 'array' ? `${path}[]` : path, isRequired).filter((r) => r.name !== path && r.name !== `${path}[]`));
      }
    }
    return rows;
  }
  return [{ name: prefix || '(body)', type: label(schema), required, description: schema.description }];
}

function label(s: OpenApiSchema): string {
  if (s.circular) {
    return `recursive ${s.circular}`;
  }
  if (s.enum) {
    return s.enum.join(' | ');
  }
  if (s.type === 'array') {
    return `array of ${s.items ? label(s.items) : 'any'}`;
  }
  return (s.type ?? 'object') + (s.format ? ` (${s.format})` : '');
}

/** Operation currently shown in the pop-up (one pop-up for the whole app). */
@Injectable({ providedIn: 'root' })
export class OperationViewer {
  readonly selected = signal<Operation | undefined>(undefined);

  open(op: Operation): void {
    this.selected.set(op);
  }

  close(): void {
    this.selected.set(undefined);
  }
}

/** Pop-up showing the signature of a REST operation (OpenAPI 3) of an `api` interface. */
@Component({
  selector: 'app-operation-dialog',
  template: `
    <div class="backdrop" (click)="closed.emit()">
      <section class="dialog" role="dialog" aria-modal="true" [attr.aria-label]="provider() + '/' + op().interface" (click)="$event.stopPropagation()">
        <header class="dialog-head">
          <h2>{{ provider() }}/{{ op().interface }}</h2>
          <button type="button" class="close" aria-label="Close" (click)="closed.emit()">&times;</button>
        </header>
        @if (op().kind === 'msg') {
          <p class="signature">
            <span class="method m-msg">{{ op().action?.toUpperCase() }}</span>
            <code>{{ op().channel }}</code>
          </p>
          @if (op().summary) {
            <p class="summary">{{ op().summary }}</p>
          }
          @if (op().description) {
            <p class="hint">{{ op().description }}</p>
          }
          <p class="hint">
            operationId <code>{{ op().operationId }}</code>
            &middot; message <code>{{ op().message?.name }}</code>
            @if (op().message?.contentType) { &middot; {{ op().message?.contentType }} }
          </p>
          @if (provider() !== op().module) {
            <p class="hint">Used by <code>{{ op().module }}</code>, provided by <code>{{ provider() }}</code>.</p>
          }
          <h3>Payload</h3>
          @if (payloadRows().length) {
            <table>
              <tr><th>Field</th><th>Type</th><th></th></tr>
              @for (r of payloadRows(); track r.name) {
                <tr><td><code>{{ r.name }}</code></td><td>{{ r.type }}</td><td>{{ r.required ? 'required' : '' }} {{ r.description }}</td></tr>
              }
            </table>
          } @else {
            <p class="hint">Payload not described yet.</p>
          }
        } @else {
        <p class="signature">
          <span class="method m-{{ op().method.toLowerCase() }}">{{ op().method }}</span>
          <code>{{ op().server }}{{ op().path }}</code>
        </p>
        @if (op().summary) {
          <p class="summary">{{ op().summary }}</p>
        }
        @if (op().description) {
          <p class="hint">{{ op().description }}</p>
        }
        <p class="hint">
          operationId <code>{{ op().operationId }}</code>
          @if (op().tags.length) { &middot; tags {{ op().tags.join(', ') }} }
          &middot;
          @if (op().security.length) { security: {{ op().security.join(', ') }} } @else { no authentication declared }
        </p>
        @if (op().parameters?.length) {
          <h3>Parameters</h3>
          <table>
            <tr><th>Name</th><th>In</th><th>Type</th><th></th></tr>
            @for (p of op().parameters ?? []; track p.name) {
              <tr>
                <td><code>{{ p.name }}</code></td><td>{{ p.in }}</td>
                <td>{{ p.schema ? typeOf(p.schema) : '' }}</td>
                <td>{{ p.required ? 'required' : '' }} {{ p.description }}</td>
              </tr>
            }
          </table>
        }
        @if (op().requestBody; as body) {
          <h3>Request body{{ body.required ? ' (required)' : '' }}</h3>
          @for (c of body.contents; track c.mediaType) {
            <p class="media">{{ c.mediaType }}</p>
            <table>
              <tr><th>Field</th><th>Type</th><th></th></tr>
              @for (r of rows(c); track r.name) {
                <tr><td><code>{{ r.name }}</code></td><td>{{ r.type }}</td><td>{{ r.required ? 'required' : '' }} {{ r.description }}</td></tr>
              }
            </table>
          }
        }
        <h3>Responses</h3>
        @for (r of op().responses ?? []; track r.status) {
          <p class="response"><span class="status s-{{ r.status.charAt(0) }}">{{ r.status }}</span> {{ r.description }}</p>
          @for (c of r.contents; track c.mediaType) {
            <p class="media">{{ c.mediaType }}</p>
            <table>
              <tr><th>Field</th><th>Type</th><th></th></tr>
              @for (x of rows(c); track x.name) {
                <tr><td><code>{{ x.name }}</code></td><td>{{ x.type }}</td><td>{{ x.required ? 'required' : '' }} {{ x.description }}</td></tr>
              }
            </table>
          }
        }
        }
      </section>
    </div>
  `,
})
export class OperationDialog {
  readonly op = input.required<Operation>();
  readonly closed = output<void>();

  protected rows(c: OperationContent): Row[] {
    return schemaRows(c.schema);
  }

  /** Provider module of a message: `module/<provider>/<message>` channel. */
  protected provider(): string {
    return this.op().channel?.split('/')[1] ?? this.op().module;
  }

  protected payloadRows(): Row[] {
    return schemaRows(this.op().message?.payload);
  }

  protected typeOf(s: OpenApiSchema): string {
    return label(s);
  }

  @HostListener('document:keydown.escape')
  protected onEscape(): void {
    this.closed.emit();
  }
}
