# ArchDSL Viewer

Angular (TypeScript) application that displays the SVG diagrams from the `diagrams/` folder:
the landscape diagram, then one diagram per module.

## Usage

```bash
npm install
npm start        # http://localhost:4200
npm run build    # static output in dist/webapp/browser
```

`npm start` copies the `*.svg` files from `../diagrams/` to `public/diagrams/` (a generated folder, ignored by git),
writes `public/diagrams/landscape.json` (landscape title and module list, from the `module-<name>.svg` file names),
then keeps watching the diagrams folder while it serves the app. Regenerate the SVGs and **reload the page**:
the diagrams, the module list and the title are fetched again at each page load, without restarting.
`npm run build` copies the diagrams once before building.

Two optional environment variables:

```bash
ARCHDSL_DIAGRAMS=/path/to/diagrams        # default: ../diagrams
ARCHDSL_LANDSCAPE=/path/to/landscape.yml  # title, interfaces, module OpenAPI/AsyncAPI files (default: ../landscape.yml)
```

## Navigation

- The **Interfaces** panel on the left lists the provided interfaces by category (UI, then API, then MSG) as
  `module/interface`; clicking one opens its module's diagram. The « / » button folds and unfolds the panel
  (the choice is kept between page loads). It needs `diagrams/interfaces.json` or the landscape (default `../landscape.yml`, else set `ARCHDSL_LANDSCAPE`), otherwise the panel is hidden.
- The landscape diagram is shown on startup, headed "Architecture: <title> - landscape diagram".
- Clicking a module (in the landscape, or on an external module in a module diagram), or using the
  pills in the header, displays that module's diagram.
- In a module diagram, clicking an interface pill opens a pop-up with the details of the interface when the module
  describes it (see below); a pill without description does nothing.
- "← Landscape" or the "Landscape" pill goes back to the overview.
- Routes (hash-based, compatible with any static server): `#/` and `#/module/<name>`.

## Interface details (optional)

A module folder next to `landscape.yml` may hold, under `modules/<module>/` (the landscape folder is the one of
`ARCHDSL_LANDSCAPE`, default `../landscape.yml`):

- `openapi.yml` (OpenAPI 3): the `operationId` of an operation is the identifier of an `api` interface of the module.
  The pop-up shows the REST signature: method and path, parameters, request body, responses.
- `asyncapi.yml` (AsyncAPI 2): the `messageId` (or `name`) of the `message` of an operation is the identifier of a
  `msg` interface. The pop-up shows the channel (`module/<provider>/<message>`), the action (`publish` for the
  provider, `subscribe` for a user), the `operationId` and the payload. The title shows the provider module.

`scripts/copy-diagrams.mjs` reads these files at each copy and writes `public/diagrams/openapi.json`
(`{ operations: { "<module>/<interface>": ... } }`; `$ref`s are resolved, including references to other files next
to the spec). Without these files, or without the landscape, the file is empty and the viewer works as before.

## Adding a module

Add its `module-<name>.svg` file to the diagrams folder and reload the page: the module list is generated.

In this project the landscape is `../arch/landscape.yml` (used when there is no `../landscape.yml`).
