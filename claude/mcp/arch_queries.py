"""Read-only services on top of the ArchDSL library (archdsl.py)."""

import contextlib
import io
import os
import sys
from pathlib import Path

import yaml

# Folder holding archdsl.py: <repository>/src unless overridden.
ARCHDSL_HOME = Path(os.environ.get("ARCHDSL_HOME") or Path(__file__).resolve().parents[2] / "src").resolve()

sys.path.insert(0, str(ARCHDSL_HOME))
import archdsl  # noqa: E402


class ArchError(Exception):
    """An anticipated failure, reported verbatim to the MCP client."""


def resolve(path):
    """Absolute path of the landscape entry file given by the client."""
    return Path(path).expanduser().resolve()


def imported_file(landscape, reference):
    """File named by an 'import' or 'architecture' value.

    As in the library, it is always relative to the folder of the landscape entry file,
    including when it is written in an imported file.
    """
    return Path(f"{landscape.parent}/{reference}.yml")


def load(path):
    """Validate a landscape file and return the ArchLandscape object."""
    full = resolve(path)
    if not full.is_file():
        raise ArchError(f"landscape file not found: {full}")
    arch = archdsl.ArchLandscape(str(full))
    errors = io.StringIO()
    try:
        # The library prints its diagnostics on stderr before raising.
        with contextlib.redirect_stderr(errors):
            arch.check()
    except archdsl.ArchException:
        raise ArchError(errors.getvalue().strip() or "Architecture DSL error") from None
    except Exception as exc:  # malformed structure that the library does not guard
        raise ArchError(f"malformed architecture file ({type(exc).__name__}: {exc})") from None
    return arch


def modules(model):
    for system, system_data in model["systems"].items():
        for module, data in system_data["modules"].items():
            yield system, module, data


def lint(path, arch):
    """Problems that ArchLandscape.check() accepts but that are very likely mistakes."""
    model = arch.get_model()
    warnings = []
    provided = {(m, i): d["type"] for _, m, data in modules(model) for i, d in data["interfaces"].items()}
    consumers = [(name, a["deps"]) for name, a in model["actors"].items()]
    consumers += [(m, data["deps"]) for _, m, data in modules(model)]
    for name, deps in consumers:
        for dep in deps:
            real = provided.get((dep["module"], dep["interface"]))
            if real and real != dep["type"]:
                warnings.append(f"{name} uses {dep['module']}/{dep['interface']} as '{dep['type']}' "
                                f"but it is provided as '{real}'")

    for file in referenced_files(resolve(path)):
        doc = read_yaml(file) or {}
        for entry in (doc.get("system") or {}).get("includes") or []:
            module = entry["module"]
            names = [n for item in module.get("provides") or [] for n in item.values()]
            for name in sorted({n for n in names if names.count(n) > 1}):
                warnings.append(f"{module['name']}: interface '{name}' is provided more than once")
    return warnings


def read_yaml(path):
    with open(path, encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def referenced_files(landscape):
    """All files that make up a landscape, the entry point first."""
    files = [landscape]
    root = read_yaml(landscape)["landscape"]
    systems = []
    for key in ("actors", "systems"):
        for entry in root.get(key) or []:
            if "import" in entry:
                files.append(imported_file(landscape, entry["import"]))
                if key == "systems":
                    systems.append(read_yaml(files[-1])["system"])
            elif "system" in entry:
                systems.append(entry["system"])
    for system in systems:
        for entry in system.get("includes") or []:
            architecture = entry["module"].get("architecture")
            if architecture:
                files.append(imported_file(landscape, architecture))
    return files


def validate(path):
    try:
        arch = load(path)
    except ArchError as exc:
        return {"valid": False, "error": str(exc), "warnings": []}
    model = arch.get_model()
    return {
        "valid": True,
        "title": model["landscape"],
        "counts": {
            "actors": len(model["actors"]),
            "systems": len(model["systems"]),
            "modules": len(list(modules(model))),
            "interfaces": len(arch.build_interfaces()),
            "references": len(arch.build_references()),
        },
        "warnings": lint(path, arch),
    }


def consumers_of(model, module, interface):
    found = [{"actor": name} for name, actor in model["actors"].items()
             for d in actor["deps"] if (d["module"], d["interface"]) == (module, interface)]
    found += [{"module": f"{s}.{m}"} for s, m, data in modules(model)
              for d in data["deps"] if (d["module"], d["interface"]) == (module, interface)]
    return found


def list_interfaces(path, module=None, kind=None):
    model = load(path).get_model()
    return [{"id": f"{d['type']}:{m}/{name}", "consumers": len(consumers_of(model, m, name))}
            for s, m, data in modules(model) if module in (None, m, f"{s}.{m}")
            for name, d in data["interfaces"].items() if kind in (None, d["type"])]


def public_interfaces(path):
    """Interfaces used by at least one actor, as kind:module/interface (what dslpub.py lists).

    An interface is always named kind:module/interface: the system is left out on purpose,
    a module may move to another system.
    """
    return load(path).get_all_interfaces(public_only=True)


def public_interfaces_by_actor(path):
    """For each actor, the interfaces it uses (kind:module/interface), in landscape order."""
    arch = load(path)
    return [{"actor": name, "kind": data["kind"],
             "interfaces": [arch.format_interface(d["type"], d["module"], d["interface"]) for d in data["deps"]]}
            for name, data in arch.get_model()["actors"].items()]


def dependencies(path, interface):
    """Accepts 'name', 'module/name' or 'kind:module/name'."""
    model = load(path).get_model()
    kind, _, rest = interface.rpartition(":")
    owner, _, name = rest.rpartition("/")
    matches = [
        {"interface": f"{d['type']}:{m}/{i}", "consumers": consumers_of(model, m, i)}
        for s, m, data in modules(model)
        for i, d in data["interfaces"].items()
        if i == name and owner in ("", m, f"{s}.{m}") and kind in ("", d["type"])
    ]
    if not matches:
        available = sorted(f"{m}/{i}" for _, m, data in modules(model) for i in data["interfaces"])
        raise ArchError(f"interface not found: {interface}. Available: {', '.join(available)}")
    return matches


def find_module(model, name):
    found = [(s, m, d) for s, m, d in modules(model) if name in (m, f"{s}.{m}")]
    if len(found) != 1:
        problem = "unknown" if not found else "ambiguous (use System.module)"
        raise ArchError(f"{problem} module: {name}")
    return found[0]


def describe(path, name=None):
    model = load(path).get_model()
    if name is None:
        return {
            "title": model["landscape"],
            "actors": {n: a["kind"] for n, a in model["actors"].items()},
            "systems": {s: {m: d["kind"] for m, d in data["modules"].items()}
                        for s, data in model["systems"].items()},
        }
    if name in model["actors"]:
        actor = model["actors"][name]
        return {"actor": name, "kind": actor["kind"], "uses": actor["deps"]}
    if name in model["systems"]:
        return {"system": name, "modules": {
            m: {"kind": d["kind"], "provides": {i: x["type"] for i, x in d["interfaces"].items()},
                "uses": d["deps"]}
            for m, d in model["systems"][name]["modules"].items()}}
    system, module, data = find_module(model, name)
    return {
        "module": f"{system}.{module}",
        "kind": data["kind"],
        "team": data["team"],
        "description": data["description"],
        "provides": [{"interface": f"{d['type']}:{module}/{i}", "consumers": consumers_of(model, module, i)}
                     for i, d in data["interfaces"].items()],
        "uses": data["deps"],
        "services": {n: s for n, s in data["services"].items() if s["kind"] != archdsl.PLACEHOLDER_KIND},
    }


def impact(path, module, direction="consumers"):
    """Transitive walk of the 'uses' graph, with the distance from the starting module."""
    model = load(path).get_model()
    system, name, _ = find_module(model, module)
    edges = [(a, d["module"], d) for a, actor in model["actors"].items() for d in actor["deps"]]
    edges = [(f"actor:{a}", target, d) for a, target, d in edges]
    edges += [(m, d["module"], d) for _, m, data in modules(model) for d in data["deps"]]

    distance, queue, found = {name: 0}, [name], []
    while queue:
        current = queue.pop(0)
        for consumer, provider, dep in edges:
            here, other = (provider, consumer) if direction == "consumers" else (consumer, provider)
            if here != current:
                continue
            found.append({"from": consumer, "uses": f"{dep['type']}:{provider}/{dep['interface']}",
                          "distance": distance[current] + 1})
            if other not in distance:
                distance[other] = distance[current] + 1
                queue.append(other)
    return {"module": f"{system}.{name}", "direction": direction, "dependencies": found}


def _facts(arch, internals):
    model = arch.get_model()
    facts = {
        "actors": {f"{n} ({a['kind']})" for n, a in model["actors"].items()},
        "modules": {f"{s}.{m} ({d['kind']})" for s, m, d in modules(model)},
        "interfaces": set(arch.build_interfaces()),
        "references": set(arch.build_references()),
    }
    if internals:
        facts["services"], facts["flows"] = set(), set()
        for _, module, data in modules(model):
            for service, sd in data["services"].items():
                if sd["kind"] == archdsl.PLACEHOLDER_KIND:
                    continue
                facts["services"].add(f"{module}/{service} ({sd['kind']})")
                for flow in sd["local"]:
                    facts["flows"].add(f"{module}: {service} -> {flow['service']} | {flow['description']}")
                for key in ("inbound", "outbound"):
                    for ref in sd[key]:
                        ends = [f"{ref['module']}/{ref['interface']}", service]
                        source, target = ends if key == "inbound" else ends[::-1]
                        facts["flows"].add(f"{module}: {source} -> {target} | {ref['description']}")
    return facts


def diff_models(base, target, internals=False):
    before, after = _facts(base, internals), _facts(target, internals)
    result = {}
    for section in before:
        lines = [f"- {x}" for x in sorted(before[section] - after[section])]
        lines += [f"+ {x}" for x in sorted(after[section] - before[section])]
        if lines:
            result[section] = lines
    return result


def diff(baseline, target, internals=False):
    return diff_models(load(baseline), load(target), internals)
