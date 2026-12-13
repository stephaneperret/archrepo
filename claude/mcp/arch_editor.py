"""Incremental, atomic edition of ArchDSL YAML files.

All operations are applied in memory, the result is written to a temporary
directory and validated there. Real files are only touched when it is valid.
YAML comments and layout are preserved (ruamel.yaml round-trip).
"""

import difflib
import io
import os
import re
import tempfile
from pathlib import Path
from typing import Annotated, Literal, Optional, Union

from pydantic import BaseModel, ConfigDict, Field
from ruamel.yaml import YAML
from ruamel.yaml.comments import CommentedMap, CommentedSeq

import arch_queries as q
from arch_queries import ArchError

InterfaceType = Literal["api", "msg", "ui"]
ModuleKind = Literal["INGESTION", "CORE", "APP", "DATA", "EXTERNAL"]
ServiceKind = Literal["PROCESS", "STORAGE", "CACHE", "QUEUE", "BROKER"]
# Names end up in file names and in flow strings: no separator, no space, no leading dot.
Name = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-][A-Za-z0-9_.-]*$")]
Ref = Annotated[str, Field(pattern=r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$", description="module/interface")]
Endpoint = Annotated[str, Field(pattern=r"^[A-Za-z0-9_./-]+$", description="service name or module/interface")]


class Op(BaseModel):
    model_config = ConfigDict(extra="forbid")


class AddActor(Op):
    op: Literal["add_actor"]
    name: Name
    kind: Literal["PERSON", "MACHINE"]


class RemoveActor(Op):
    op: Literal["remove_actor"]
    name: Name


class AddSystem(Op):
    op: Literal["add_system"]
    name: Name


class RemoveSystem(Op):
    op: Literal["remove_system"]
    name: Name


class AddModule(Op):
    op: Literal["add_module"]
    system: Name
    name: Name
    kind: ModuleKind
    team: Optional[str] = None
    description: Optional[str] = None


class UpdateModule(Op):
    op: Literal["update_module"]
    name: Name
    kind: Optional[ModuleKind] = None
    team: Optional[str] = None
    description: Optional[str] = None


class RenameModule(Op):
    op: Literal["rename_module"]
    name: Name
    new_name: Name


class RemoveModule(Op):
    op: Literal["remove_module"]
    name: Name


class AddInterface(Op):
    op: Literal["add_interface"]
    module: Name
    type: InterfaceType
    name: Name


class RenameInterface(Op):
    op: Literal["rename_interface"]
    module: Name
    name: Name
    new_name: Name


class RemoveInterface(Op):
    op: Literal["remove_interface"]
    module: Name
    name: Name


class AddUse(Op):
    op: Literal["add_use"]
    consumer: Name = Field(description="actor or module")
    target: Ref


class RemoveUse(Op):
    op: Literal["remove_use"]
    consumer: Name
    target: Ref


class AddService(Op):
    op: Literal["add_service"]
    module: Name
    name: Name
    kind: ServiceKind
    description: Optional[str] = None


class RemoveService(Op):
    op: Literal["remove_service"]
    module: Name
    name: Name


class AddFlow(Op):
    op: Literal["add_flow"]
    module: Name
    source: Endpoint
    target: Endpoint
    description: Optional[str] = None


class RemoveFlow(Op):
    op: Literal["remove_flow"]
    module: Name
    source: Endpoint
    target: Endpoint


Operation = Annotated[
    Union[AddActor, RemoveActor, AddSystem, RemoveSystem, AddModule, UpdateModule, RenameModule,
          RemoveModule, AddInterface, RenameInterface, RemoveInterface, AddUse, RemoveUse,
          AddService, RemoveService, AddFlow, RemoveFlow],
    Field(discriminator="op"),
]


def _yaml():
    yaml = YAML()
    yaml.preserve_quotes = True
    yaml.width = 4096
    yaml.indent(mapping=2, sequence=4, offset=2)
    return yaml


def _map(**values):
    return CommentedMap((k, v) for k, v in values.items() if v is not None)


def _list(parent, key):
    """The list stored under parent[key], created (in block style) when missing."""
    if parent.get(key) is None:
        parent[key] = CommentedSeq()
    parent[key].fa.set_block_style()
    return parent[key]


def _parse_flow(text):
    parts = text.split(" ", 4)
    if len(parts) < 3 or parts[1] not in ("->", "<-"):
        return None, None
    return (parts[0], parts[2]) if parts[1] == "->" else (parts[2], parts[0])


class Workspace:
    """The files of one landscape, loaded in memory."""

    def __init__(self, landscape):
        self.entry = q.resolve(landscape)
        if not self.entry.is_file():
            raise ArchError(f"landscape file not found: {self.entry}")
        self.base = self.entry.parent
        try:
            files = q.referenced_files(self.entry)
        except Exception as exc:
            raise ArchError(f"cannot read the landscape ({type(exc).__name__}: {exc})") from None
        self.docs, self.before, self.dirty, self.orphans = {}, {}, set(), []
        for file in files:
            file = file.resolve()
            self.before[file] = file.read_text(encoding="utf-8")
            self.docs[file] = _yaml().load(self.before[file])
        self.entry_doc = self.docs[self.entry]["landscape"]

    def dump(self, file):
        out = io.StringIO()
        _yaml().dump(self.docs[file], out)
        return out.getvalue()

    # -- lookup -------------------------------------------------------------

    def file(self, relative):
        return q.imported_file(self.entry, relative).resolve()

    def entries(self, section, key):
        """Yield (index, data, file holding it) for every actor or system."""
        for index, entry in enumerate(self.entry_doc.get(section) or []):
            if "import" in entry:
                file = self.file(entry["import"])
                yield index, self.docs[file][key], file
            elif key in entry:
                yield index, entry[key], self.entry

    def actor(self, name):
        return next((x for x in self.entries("actors", "actor") if x[1]["name"] == name), None)

    def system(self, name):
        return next((x for x in self.entries("systems", "system") if x[1]["name"] == name), None)

    def all_modules(self):
        for _, system, file in self.entries("systems", "system"):
            for index, entry in enumerate(system.get("includes") or []):
                yield system, index, entry["module"], file

    def modules_named(self, name):
        return [x for x in self.all_modules() if name in (x[2]["name"], f"{x[0]['name']}.{x[2]['name']}")]

    def module(self, name):
        found = self.modules_named(name)
        if len(found) != 1:
            problem = "unknown" if not found else "ambiguous (use System.module)"
            raise ArchError(f"{problem} module: {name}")
        return found[0]

    def architecture(self, module):
        """(architecture mapping, file) of a module, or None."""
        if not module.get("architecture"):
            return None
        file = self.file(module["architecture"])
        return self.docs[file]["architecture"], file

    def directory_for(self, section, default):
        """Follow the layout already used by the landscape for new files."""
        for entry in self.entry_doc.get(section) or []:
            if "import" in entry:
                return Path(entry["import"]).parent.as_posix()
        return default

    def new_file(self, relative, content):
        file = self.file(relative)
        if file.exists() or file in self.docs:
            raise ArchError(f"file already exists, remove it or choose another name: {file}")
        self.docs[file], self.before[file] = content, ""
        self.dirty.add(file)

    # -- operations ---------------------------------------------------------

    def add_entity(self, section, key, default_dir, name, content):
        if (self.actor if key == "actor" else self.system)(name):
            raise ArchError(f"{key} already defined: {name}")
        directory = self.directory_for(section, default_dir)
        relative = name if directory == "." else f"{directory}/{name}"
        self.new_file(relative, _map(**{key: content}))
        _list(self.entry_doc, section).append(_map(**{"import": relative}))
        self.dirty.add(self.entry)

    def remove_entity(self, section, found, name):
        if not found:
            raise ArchError(f"unknown {section[:-1]}: {name}")
        index, _, file = found
        del self.entry_doc[section][index]
        self.dirty.add(self.entry)
        if file != self.entry:
            self.orphans.append(str(file))

    def add_actor(self, op):
        self.add_entity("actors", "actor", "actors", op.name, _map(name=op.name, kind=op.kind))

    def remove_actor(self, op):
        self.remove_entity("actors", self.actor(op.name), op.name)

    def add_system(self, op):
        self.add_entity("systems", "system", "systems", op.name,
                        _map(name=op.name, includes=CommentedSeq()))

    def remove_system(self, op):
        found = self.system(op.name)
        if found:
            for entry in found[1].get("includes") or []:
                if entry["module"].get("architecture"):
                    self.orphans.append(str(self.file(entry["module"]["architecture"])))
        self.remove_entity("systems", found, op.name)

    def check_new_module_name(self, name):
        if "." in name or self.modules_named(name):
            raise ArchError(f"module id must be unique in the landscape and contain no dot: {name}")

    def add_module(self, op):
        found = self.system(op.system)
        if not found:
            raise ArchError(f"unknown system: {op.system}")
        self.check_new_module_name(op.name)
        _list(found[1], "includes").append(_map(module=_map(
            name=op.name, kind=op.kind, team=op.team, description=op.description)))
        self.dirty.add(found[2])

    def update_module(self, op):
        _, _, module, file = self.module(op.name)
        for key in ("kind", "team", "description"):
            if getattr(op, key) is not None:
                module[key] = getattr(op, key)
        self.dirty.add(file)

    def rename_module(self, op):
        _, _, module, file = self.module(op.name)
        self.check_new_module_name(op.new_name)
        old = module["name"]
        module["name"] = op.new_name
        self.dirty.add(file)
        self.rewrite_refs(lambda m, i: (op.new_name, i) if m == old else (m, i))

    def remove_module(self, op):
        system, index, module, file = self.module(op.name)
        if module.get("architecture"):
            self.orphans.append(str(self.file(module["architecture"])))
        del system["includes"][index]
        self.dirty.add(file)

    def interfaces(self, module):
        return {name: (kind, index) for index, item in enumerate(module.get("provides") or [])
                for kind, name in item.items()}

    def add_interface(self, op):
        _, _, module, file = self.module(op.module)
        if op.name in self.interfaces(module):
            raise ArchError(f"module {op.module} already provides an interface named {op.name}")
        _list(module, "provides").append(_map(**{op.type: op.name}))
        self.dirty.add(file)

    def rename_interface(self, op):
        _, _, module, file = self.module(op.module)
        provided = self.interfaces(module)
        if op.name not in provided or op.new_name in provided:
            raise ArchError(f"cannot rename {op.name} to {op.new_name} in module {op.module}")
        kind, index = provided[op.name]
        module["provides"][index][kind] = op.new_name
        self.dirty.add(file)
        old = (module["name"], op.name)
        self.rewrite_refs(lambda m, i: (m, op.new_name) if (m, i) == old else (m, i))

    def remove_interface(self, op):
        _, _, module, file = self.module(op.module)
        provided = self.interfaces(module)
        if op.name not in provided:
            raise ArchError(f"interface not provided by {op.module}: {op.name}")
        del module["provides"][provided[op.name][1]]
        if not module["provides"]:
            del module["provides"]
        self.dirty.add(file)

    def rewrite_refs(self, change):
        """Apply change(module, interface) to every reference in uses and flows."""
        def ref(text):
            return "/".join(change(*text.split("/"))) if text.count("/") == 1 else text

        consumers = [(a, f) for _, a, f in self.entries("actors", "actor")]
        consumers += [(m, f) for _, _, m, f in self.all_modules()]
        for consumer, file in consumers:
            for item in consumer.get("uses") or []:
                for kind, value in list(item.items()):
                    if ref(value) != value:
                        item[kind] = ref(value)
                        self.dirty.add(file)
        for _, _, module, _ in self.all_modules():
            found = self.architecture(module)
            if not found:
                continue
            for item in found[0].get("flows") or []:
                parts = item["flow"].split(" ", 3)
                parts[0], parts[2] = ref(parts[0]), ref(parts[2])
                if " ".join(parts) != item["flow"]:
                    item["flow"] = " ".join(parts)
                    self.dirty.add(found[1])

    def consumer(self, name):
        actor = self.actor(name)
        found = self.modules_named(name)
        if bool(actor) + len(found) != 1:
            raise ArchError(f"unknown or ambiguous actor or module: {name}")
        return (actor[1], actor[2]) if actor else (found[0][2], found[0][3])

    def add_use(self, op):
        consumer, file = self.consumer(op.consumer)
        target, interface = op.target.split("/")
        provider = self.module(target)[2]
        provided = self.interfaces(provider)
        if interface not in provided:
            raise ArchError(f"interface not provided by {target}: {interface}")
        ref = f"{provider['name']}/{interface}"
        uses = _list(consumer, "uses")
        if any(ref in item.values() for item in uses):
            raise ArchError(f"{op.consumer} already uses {ref}")
        uses.append(_map(**{provided[interface][0]: ref}))
        self.dirty.add(file)

    def remove_use(self, op):
        consumer, file = self.consumer(op.consumer)
        uses = consumer.get("uses") or []
        for index, item in enumerate(uses):
            if op.target in item.values():
                del uses[index]
                if not uses:
                    del consumer["uses"]
                self.dirty.add(file)
                return
        raise ArchError(f"{op.consumer} does not use {op.target}")

    def add_service(self, op):
        _, _, module, file = self.module(op.module)
        if not self.architecture(module):
            stem = "".join(part[:1].upper() + part[1:] for part in module["name"].split("-"))
            relative = f"modules/{stem}"
            self.new_file(relative, _map(architecture=_map(services=CommentedSeq(), flows=CommentedSeq())))
            module["architecture"] = relative
            self.dirty.add(file)
        architecture, arch_file = self.architecture(module)
        services = _list(architecture, "services")
        if any(s["service"]["name"] == op.name for s in services):
            raise ArchError(f"service already defined: {op.name}")
        services.append(_map(service=_map(name=op.name, kind=op.kind, description=op.description)))
        self.dirty.add(arch_file)

    def required_architecture(self, name):
        found = self.architecture(self.module(name)[2])
        if not found:
            raise ArchError(f"module {name} has no internal architecture")
        return found

    def remove_service(self, op):
        architecture, file = self.required_architecture(op.module)
        services = architecture.get("services") or []
        index = next((i for i, s in enumerate(services) if s["service"]["name"] == op.name), None)
        if index is None:
            raise ArchError(f"unknown service: {op.name}")
        del services[index]
        # Flows of a removed service would be dangling: drop them with it.
        flows = architecture.get("flows") or []
        for i in reversed(range(len(flows))):
            if op.name in _parse_flow(flows[i]["flow"]):
                del flows[i]
        self.dirty.add(file)

    def add_flow(self, op):
        architecture, file = self.required_architecture(op.module)
        flows = _list(architecture, "flows")
        if any(_parse_flow(f["flow"]) == (op.source, op.target) for f in flows):
            raise ArchError(f"flow already defined: {op.source} -> {op.target}")
        text = f"{op.source} -> {op.target}"
        if op.description:
            text += " | " + " ".join(op.description.split())
        flows.append(_map(flow=text))
        self.dirty.add(file)

    def remove_flow(self, op):
        architecture, file = self.required_architecture(op.module)
        flows = architecture.get("flows") or []
        for index, item in enumerate(flows):
            if _parse_flow(item["flow"]) == (op.source, op.target):
                del flows[index]
                self.dirty.add(file)
                return
        raise ArchError(f"unknown flow: {op.source} -> {op.target}")


def apply_changes(landscape, operations, dry_run=False):
    workspace = Workspace(landscape)
    for number, operation in enumerate(operations, 1):
        try:
            getattr(workspace, operation.op)(operation)
        except ArchError as exc:
            raise ArchError(f"operation {number} ({operation.op}): {exc}. Nothing was written.") from None

    # The current state may be invalid (the changes can be a fix).
    try:
        current = q.load(workspace.entry)
        known_warnings = set(q.lint(workspace.entry, current))
    except ArchError:
        current, known_warnings = None, set()

    contents = {f: workspace.dump(f) if f in workspace.dirty else workspace.before[f]
                for f in workspace.docs}
    top = Path(os.path.commonpath([f.parent for f in contents]))
    with tempfile.TemporaryDirectory(prefix="archdsl-check-") as tmp:
        for file, text in contents.items():
            copy = Path(tmp) / file.relative_to(top)
            copy.parent.mkdir(parents=True, exist_ok=True)
            copy.write_text(text, encoding="utf-8")
        candidate_path = Path(tmp) / workspace.entry.relative_to(top)
        try:
            candidate = q.load(candidate_path)
        except ArchError as exc:
            message = str(exc).replace(tmp, str(top))
            raise ArchError(f"the result would be invalid, nothing was written.\n{message}") from None
        warnings = q.lint(candidate_path, candidate)
        new_warnings = [w for w in warnings if w not in known_warnings]
        if new_warnings:
            raise ArchError("the changes would introduce inconsistencies, nothing was written:\n"
                            + "\n".join(new_warnings))
        changes = q.diff_models(current, candidate, internals=True) if current else None

    changed = [f for f in workspace.dirty if contents[f] != workspace.before[f]]
    patch = []
    for file in sorted(changed):
        name = Path(os.path.relpath(file, workspace.base)).as_posix()
        patch += difflib.unified_diff(workspace.before[file].splitlines(), contents[file].splitlines(),
                                      f"a/{name}", f"b/{name}", lineterm="")
    if not dry_run:
        # Check permissions first so that a read-only file cannot leave a half applied change.
        for file in changed:
            directory = next(d for d in file.parents if d.exists())
            if not os.access(directory, os.W_OK) or (file.exists() and not os.access(file, os.W_OK)):
                raise ArchError(f"not writable, nothing was written: {file}")
        for file in changed:
            file.parent.mkdir(parents=True, exist_ok=True)
            temporary = file.with_name(file.name + ".tmp")
            temporary.write_text(contents[file], encoding="utf-8")
            os.replace(temporary, file)
    return {
        "written": not dry_run,
        "files": sorted(str(f) for f in changed),
        "model_changes": changes,
        "patch": "\n".join(patch),
        "unreferenced_files": workspace.orphans,
        "warnings": warnings,
    }


def create_landscape(landscape, title):
    path = q.resolve(landscape)
    if path.suffix != ".yml":
        raise ArchError("the landscape file name must end with .yml")
    if path.exists():
        raise ArchError(f"file already exists: {path}")
    path.parent.mkdir(parents=True, exist_ok=True)
    doc = _map(landscape=_map(title=title, actors=CommentedSeq(), systems=CommentedSeq()))
    with open(path, "x", encoding="utf-8") as handle:
        _yaml().dump(doc, handle)
    return {"created": str(path)}
