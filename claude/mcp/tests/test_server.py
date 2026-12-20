"""End to end tests through the MCP protocol, on a temporary copy of the repository examples."""

import asyncio
import os
import shutil
import sys
from pathlib import Path

import pytest
from mcp import Client, StdioServerParameters

HERE = Path(__file__).resolve().parent.parent
EXAMPLES = HERE / "tests" / "fixture"  # self-contained: independent from the repository examples
L = "landscape.yml"


@pytest.fixture
def root(tmp_path):
    for name in ("arch", "baseline"):
        shutil.copytree(EXAMPLES, tmp_path / name)
    for path in [tmp_path, *tmp_path.rglob("*")]:
        path.chmod(path.stat().st_mode | 0o200)  # the source checkout may be read-only
    return tmp_path


def call(root, tool_name, /, **arguments):
    """Start the real server process, call one tool, return (is_error, value or message)."""
    async def run():
        params = StdioServerParameters(
            command=sys.executable, args=[str(HERE / "server.py")],
            env=dict(os.environ), cwd=str(root))
        async with Client(params) as client:
            result = await client.call_tool(tool_name, arguments)
            if result.is_error:
                return True, result.content[0].text
            data = result.structured_content
            if data is None:
                return False, result.content[0].text
            return False, data.get("result", data) if set(data) == {"result"} else data
    return asyncio.run(run())


def ok(root, tool_name, /, **arguments):
    error, value = call(root, tool_name, **arguments)
    assert not error, value
    return value


def ko(root, tool_name, /, **arguments):
    error, value = call(root, tool_name, **arguments)
    assert error, value
    return value


def snapshot(directory):
    return {p.relative_to(directory): p.read_bytes() for p in directory.rglob("*") if p.is_file()}


def change(root, *operations, **extra):
    return ok(root, "apply_changes", landscape=f"arch/{L}", operations=list(operations), **extra)


def test_read_tools(root):
    assert ok(root, "validate_landscape", landscape=f"arch/{L}")["valid"]
    assert ok(root, "describe", landscape=f"arch/{L}", name="linker")["module"] == "Assets.linker"
    listed = ok(root, "list_interfaces", landscape=f"arch/{L}")
    assert len(listed) == 12 and all("." not in i["id"].split("/")[0] for i in listed)
    assert sorted(ok(root, "list_public_interfaces", landscape=f"arch/{L}")) == sorted([
        "ui:linker/manage", "ui:tracker/track", "ui:tracer/activity", "api:trailers/install",
        "api:trailers/park", "api:linker/list", "msg:linker/geolocEvent.enter", "msg:linker/geolocEvent.leave"])
    by_actor = {a["actor"]: a for a in ok(root, "public_interfaces_by_actor", landscape=f"arch/{L}")}
    assert by_actor["Dispatcher"]["interfaces"] == ["ui:linker/manage", "ui:tracker/track", "ui:tracer/activity"]
    assert by_actor["Organization"]["kind"] == "MACHINE" and len(by_actor["Organization"]["interfaces"]) == 5
    found = ok(root, "interface_dependencies", landscape=f"arch/{L}", interface="position")
    assert {d["interface"] for d in found} == {
        "msg:trailers/position", "msg:trucks/position", "msg:linker/position"}
    impact = ok(root, "module_impact", landscape=f"arch/{L}", module="geoloc")
    assert {d["from"] for d in impact["dependencies"]} >= {"linker", "tracker", "actor:Dispatcher"}
    assert ok(root, "diff_landscapes", baseline=f"baseline/{L}", target=f"arch/{L}") == {}


def test_errors(root):
    assert "not found" in ko(root, "describe", landscape="missing.yml")
    assert "Available" in ko(root, "interface_dependencies", landscape=f"arch/{L}", interface="nope")
    (root / "arch/domains/LiveMap.yml").write_text("domain:\n  name: liveMap\n  includes: []\n")
    report = ok(root, "validate_landscape", landscape=f"arch/{L}")
    assert not report["valid"] and "PascalCase" in report["error"]


def test_module_id_is_unique_across_domains(root):
    path = root / "arch/domains/LiveMap.yml"
    # an extra module nobody depends on, named like Trips.tracer
    path.write_text(path.read_text().rstrip() + "\n    - module:\n        name: tracer\n        kind: APP\n")
    report = ok(root, "validate_landscape", landscape=f"arch/{L}")
    assert not report["valid"] and "module already defined: tracer" in report["error"]


def test_incremental_change_and_preservation(root):
    before = snapshot(root / "arch")
    operations = [
        {"op": "add_interface", "module": "trucks", "type": "api", "name": "install"},
        {"op": "add_use", "consumer": "Organization", "target": "trucks/install"},
    ]
    preview = change(root, *operations, dry_run=True)
    assert not preview["written"] and snapshot(root / "arch") == before
    change(root, *operations)
    delta = ok(root, "diff_landscapes", baseline=f"baseline/{L}", target=f"arch/{L}")
    assert delta == {"interfaces": ["+ api:trucks/install"],
                     "references": ["+ api:trucks/install -> Organization"]}
    after = snapshot(root / "arch")
    assert {str(p) for p in after if after[p] != before[p]} == {
        "domains/Connectivity.yml", "actors/Organization.yml"}
    assert b"# DSL landscape single domains" in (root / "arch/domains/Connectivity.yml").read_bytes()


def test_paths_are_relative_to_the_entry_file(root):
    """The client only gives the entry file: the server can run from anywhere."""
    arch = root / "arch"
    (root / "shared").mkdir()
    (arch / "actors/Organization.yml").rename(root / "shared/Organization.yml")
    entry = arch / L
    entry.write_text(entry.read_text().replace("actors/Organization", "../shared/Organization"))
    elsewhere = root / "elsewhere"
    elsewhere.mkdir()
    assert ok(elsewhere, "validate_landscape", landscape=str(entry))["valid"]
    result = ok(elsewhere, "apply_changes", landscape=str(entry), operations=[
        {"op": "add_interface", "module": "trucks", "type": "api", "name": "install"},
        {"op": "add_use", "consumer": "Organization", "target": "trucks/install"}])
    assert result["written"] and "trucks/install" in (root / "shared/Organization.yml").read_text()
    assert not list(elsewhere.iterdir())


def test_capture_from_scratch(root):
    path = "new/landscape.yml"
    ok(root, "create_landscape", landscape=path, title="Demo")
    ok(root, "apply_changes", landscape=path, operations=[
        {"op": "add_domain", "name": "Shop"},
        {"op": "add_module", "domain": "Shop", "name": "order-book", "kind": "CORE", "team": "blue"},
        {"op": "add_interface", "module": "order-book", "type": "api", "name": "create"},
        {"op": "add_actor", "name": "Partner", "kind": "MACHINE"},
        {"op": "add_use", "consumer": "Partner", "target": "order-book/create"},
        {"op": "add_service", "module": "order-book", "name": "Api", "kind": "PROCESS"},
        {"op": "add_flow", "module": "order-book", "source": "order-book/create", "target": "Api",
         "description": "new order"},
    ])
    assert ok(root, "validate_landscape", landscape=path)["warnings"] == []
    assert (root / "new/modules/OrderBook.yml").is_file()


def test_rename_updates_references(root):
    change(root, {"op": "rename_module", "name": "linker", "new_name": "binder"},
           {"op": "rename_interface", "module": "geoloc", "name": "places", "new_name": "sites"})
    assert ok(root, "validate_landscape", landscape=f"arch/{L}")["valid"]
    text = (root / "arch/modules/Linker.yml").read_text()
    assert "binder/list -> WebApp" in text and "geoloc/sites" in text and "# web flow" in text


@pytest.mark.parametrize("operations", [
    # dangling consumers
    [{"op": "remove_interface", "module": "linker", "name": "list"}],
    # a person cannot use an API (rejected by the library)
    [{"op": "add_use", "consumer": "Dispatcher", "target": "geoloc/places"}],
    # flow towards an interface missing from 'uses' (rejected by the library)
    [{"op": "add_flow", "module": "geoloc", "source": "WebApp", "target": "linker/list"}],
    # same for an undeclared msg listed after an api flow
    [{"op": "add_flow", "module": "geoloc", "source": "trailers/position", "target": "WebApp"}],
    # the second operation fails: the first one must not be written
    [{"op": "add_domain", "name": "Billing"}, {"op": "remove_module", "name": "ghost"}],
    # path traversal in a name
    [{"op": "add_actor", "name": "../evil", "kind": "PERSON"}],
])
def test_rejected_changes_write_nothing(root, operations):
    before = snapshot(root)
    ko(root, "apply_changes", landscape=f"arch/{L}", operations=operations)
    assert snapshot(root) == before


def test_removals(root):
    result = change(root, {"op": "remove_service", "module": "geoloc", "name": "Storage"},
                    {"op": "remove_use", "consumer": "tracer", "target": "trailers/park"},
                    {"op": "remove_module", "name": "tracer"},
                    {"op": "remove_use", "consumer": "Dispatcher", "target": "tracer/activity"},
                    {"op": "remove_domain", "name": "Trips"})
    assert result["model_changes"]["modules"] == ["- Trips.tracer (APP)"]
    assert "Storage" not in (root / "arch/modules/Geoloc.yml").read_text()
