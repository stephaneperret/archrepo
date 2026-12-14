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
ARCHDSL_LANDSCAPE=/path/to/landscape.yml  # title and interfaces source, default: ../arch/landscape.yml
```

## Navigation

- The **Interfaces** panel on the left lists the provided interfaces by category (UI, then API, then MSG) as
  `module/interface`; clicking one opens its module's diagram. The « / » button folds and unfolds the panel
  (the choice is kept between page loads). The list comes from `diagrams/interfaces.json` (output of the archdsl `list_interfaces` tool, with the consumer count) when present, otherwise it reads the landscape file (`ARCHDSL_LANDSCAPE`, default `../arch/landscape.yml`); without it the panel is hidden.
- The landscape diagram is shown on startup, headed "Architecture: <title> - landscape diagram".
- Clicking a module (in the landscape, or on an external module in a module diagram), or using the
  pills in the header, displays that module's diagram.
- "← Landscape" or the "Landscape" pill goes back to the overview.
- Routes (hash-based, compatible with any static server): `#/` and `#/module/<name>`.

## Adding a module

Add its `module-<name>.svg` file to the diagrams folder and reload the page: the module list is generated.
