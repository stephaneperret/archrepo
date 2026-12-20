#!/usr/bin/env python3
"""MCP server (stdio) exposing the ArchDSL tools."""

import functools
from typing import Any, Literal, Optional

from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from mcp.types import ToolAnnotations

import arch_editor
import arch_queries as q

INSTRUCTIONS = """Tools to capture, explore and evolve a software architecture written in ArchDSL (YAML).

Model: actors (PERSON, MACHINE) use interfaces; domains (PascalCase) group modules (kebab-case);
a module provides interfaces (ui, api, msg; camelCase with dots) and uses interfaces of other modules,
written module/interface. A module may describe internal services connected by flows.
A landscape is designated by its entry file (usually landscape.yml); give its absolute path
(a relative one is resolved against the server working directory). Every 'import' and 'architecture'
value, in any file of the landscape, is relative to the folder of that entry file.

To evolve an architecture: explore it first, keep a baseline copy (or rely on version control),
preview with apply_changes(dry_run=true), apply, then compare with diff_landscapes."""

server = MCPServer("archdsl", instructions=INSTRUCTIONS)

READ = ToolAnnotations(read_only_hint=True, open_world_hint=False)
WRITE = ToolAnnotations(read_only_hint=False, destructive_hint=True, open_world_hint=False)


def tool(annotations):
    """Register a tool and report anticipated failures to the client."""
    def register(function):
        @functools.wraps(function)
        def wrapper(*args, **kwargs):
            try:
                return function(*args, **kwargs)
            except q.ArchError as exc:
                raise ToolError(str(exc)) from None
            except OSError as exc:
                raise ToolError(f"file domain error: {exc}") from None
        server.tool(annotations=annotations)(wrapper)
        return wrapper
    return register


@tool(READ)
def validate_landscape(landscape: str) -> dict[str, Any]:
    """Check syntax, identifiers and consistency of a landscape. Returns the error or counts and warnings."""
    return q.validate(landscape)


@tool(READ)
def describe(landscape: str, name: Optional[str] = None) -> dict[str, Any]:
    """Describe the whole landscape, or one actor, domain or module (by its name)."""
    return q.describe(landscape, name)


@tool(READ)
def list_interfaces(landscape: str, module: Optional[str] = None,
                    type: Optional[Literal["api", "msg", "ui"]] = None) -> list[dict[str, Any]]:
    """List provided interfaces (kind:module/interface) with their number of consumers."""
    return q.list_interfaces(landscape, module, type)


@tool(READ)
def list_public_interfaces(landscape: str) -> list[str]:
    """List public interfaces, i.e. those used by at least one actor, as kind:module/interface."""
    return q.public_interfaces(landscape)


@tool(READ)
def public_interfaces_by_actor(landscape: str) -> list[dict[str, Any]]:
    """For each actor, the public interfaces it uses (kind:module/interface)."""
    return q.public_interfaces_by_actor(landscape)


@tool(READ)
def interface_dependencies(landscape: str, interface: str) -> list[dict[str, Any]]:
    """Providers and consumers of an interface: 'name', 'module/name' or 'kind:module/name'."""
    return q.dependencies(landscape, interface)


@tool(READ)
def module_impact(landscape: str, module: str,
                  direction: Literal["consumers", "providers"] = "consumers") -> dict[str, Any]:
    """Transitive dependencies of a module: who is impacted by it (consumers) or what it needs (providers)."""
    return q.impact(landscape, module, direction)


@tool(READ)
def diff_landscapes(baseline: str, target: str, include_internals: bool = False) -> dict[str, Any]:
    """Differences (+/- lines) between two landscapes: actors, modules, interfaces, references,
    and optionally services and flows. An empty result means no difference."""
    return q.diff(baseline, target, include_internals)


@tool(WRITE)
def create_landscape(landscape: str, title: str) -> dict[str, Any]:
    """Create a new empty landscape file. Fails if the file exists."""
    return arch_editor.create_landscape(landscape, title)


@tool(WRITE)
def apply_changes(landscape: str, operations: list[arch_editor.Operation], dry_run: bool = False) -> dict[str, Any]:
    """Evolve a landscape with an ordered list of operations, applied all together or not at all.

    Only the final state has to be valid, so put dependent changes in the same call (for example
    remove_use with remove_interface). Returns the model changes and the YAML patch.
    Use dry_run=true to preview without writing. Removed actors, domains and modules leave their
    YAML file on disk (listed in unreferenced_files)."""
    return arch_editor.apply_changes(landscape, operations, dry_run)


if __name__ == "__main__":
    server.run("stdio")
