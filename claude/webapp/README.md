# ArchDSL Viewer

Angular (TypeScript) application that displays the SVG diagrams from the `diagrams/` folder:
the summary diagram, then one diagram per module.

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
ARCHDSL_LANDSCAPE=/path/to/landscape.yml  # title source, default: ../arch/target/landscape.yml
```

## Navigation

- The summary diagram is shown on startup, headed "Architecture: <title> - summary diagram".
- Clicking a module (in the summary, or on an external module in a module diagram), or using the
  pills in the header, displays that module's diagram.
- "← Summary" or the "Summary" pill goes back to the overview.
- Routes (hash-based, compatible with any static server): `#/` and `#/module/<name>`.

## Adding a module

Add its `module-<name>.svg` file to the diagrams folder and reload the page: the module list is generated.
