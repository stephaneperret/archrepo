# ArchDSL MCP server

Exposes the ArchDSL tooling to an MCP client (Claude Desktop, Claude Code, ...) over stdio.
It imports `archdsl.py` from the repository `src` folder; validation rules are the library's.

## Install

Python 3.10 or later. For Claude Desktop, this creates `.venv`, installs the dependencies and registers the
server (the previous configuration is backed up):

    python3 claude/mcp/install.py

Use `--dry-run` to only show the configuration. To install by hand:

    cd claude/mcp
    python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt

## Configure

Claude Code, from the repository root:

    claude mcp add archdsl -- "$PWD/claude/mcp/.venv/bin/python" "$PWD/claude/mcp/server.py"

Claude Desktop (`claude_desktop_config.json`), with absolute paths:

```json
{
  "mcpServers": {
    "archdsl": {
      "command": "/path/to/archrepo/claude/mcp/.venv/bin/python",
      "args": ["/path/to/archrepo/claude/mcp/server.py"]
    }
  }
}
```

## Paths

A client only gives the landscape entry file; no project folder is configured in the server.

- Give an absolute path. A relative one is resolved against the server working directory.
- Every `import` and `architecture` value, in any file, is relative to the folder of the entry file.
  `../` is allowed.
- The server can read and write wherever its user account can: there is no sandbox directory.

`ARCHDSL_HOME` only locates the tool code (`archdsl.py`, `dslcheck.py`, ...); it defaults to the repository's `src` folder.

## Naming

An interface is always written `kind:module/interface` (for example `api:trailers/install`), never with its
domain: a module may move to another domain. domains still appear in module names (`Assets.linker`).

## Tools

| Tool | Purpose |
|---|---|
| `validate_landscape` | errors, counts and warnings |
| `describe` | overview, or one actor, domain or module |
| `list_interfaces` | provided interfaces and number of consumers |
| `list_public_interfaces` | interfaces used by actors (as `dslpub.py`) |
| `public_interfaces_by_actor` | the same, grouped by actor |
| `interface_dependencies` | providers and consumers of an interface |
| `module_impact` | transitive consumers or providers of a module |
| `diff_landscapes` | `+/-` differences, optionally including services and flows |
| `create_landscape` | new empty landscape |
| `apply_changes` | atomic batch of editions, with `dry_run` |

`apply_changes` operations: `add_actor`, `remove_actor`, `add_domain`, `remove_domain`, `add_module`,
`update_module`, `rename_module`, `remove_module`, `add_interface`, `rename_interface`,
`remove_interface`, `add_use`, `remove_use`, `add_service`, `remove_service`, `add_flow`, `remove_flow`.

Example:

```json
{
  "landscape": "test/landscape.yml",
  "dry_run": true,
  "operations": [
    { "op": "add_interface", "module": "trucks", "type": "api", "name": "install" },
    { "op": "add_use", "consumer": "Organization", "target": "trucks/install" }
  ]
}
```

Editing guarantees:

- nothing is written if an operation fails, the result is invalid, or a new warning appears;
- YAML comments are preserved and untouched files are not rewritten;
- files of removed actors, domains and modules are kept and reported in `unreferenced_files`.

## Warnings added by the server

The server also reports duplicate interface names in a module
and `uses` whose type differs from the provided type.

## Test

    .venv/bin/pip install pytest
    .venv/bin/python -m pytest tests
