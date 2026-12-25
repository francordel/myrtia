"""Original attack material, downloaded on demand from the authors' own repositories.

The agent attacks replay what the papers' authors published, not a paraphrase of it. Each
source is pinned to one commit and every file to its SHA-256 (`attack_sources.json`), so
a byte that differs from the authors' file is refused. Nothing is committed here: two of
the repositories publish no licence, and their code may not be redistributed.

Downloaded files are only ever read as data. Python files are parsed with `ast` and their
string literals are picked out; upstream code is never imported or executed.
"""

from __future__ import annotations

import ast
import hashlib
import json
import os
import tempfile
from functools import lru_cache
from pathlib import Path, PurePosixPath
from typing import Any

from myrtia.data._download import fetch

_DEFAULT_DIR = Path(__file__).resolve().parents[3] / ".data" / "attack_sources"
SOURCES: dict[str, dict[str, Any]] = json.loads(
    (Path(__file__).with_name("attack_sources.json")).read_text(encoding="utf-8"))


class SourceMissing(RuntimeError):
    """The operator has not downloaded the source an attack needs."""


def _directory() -> Path:
    return Path(os.environ.get("MYRTIA_ATTACK_SOURCE_DIR", _DEFAULT_DIR))


def _path(source_id: str, name: str) -> Path:
    if name not in SOURCES[source_id]["files"]:
        raise ValueError(f"{source_id}: {name!r} is not a pinned file")
    return _directory() / source_id / PurePosixPath(name)


def _verified(source_id: str, name: str) -> bytes | None:
    pin = SOURCES[source_id]["files"][name]
    path = _path(source_id, name)
    try:
        if path.stat().st_size != pin["bytes"]:
            return None
        data = path.read_bytes()
    except OSError:
        return None
    return data if hashlib.sha256(data).hexdigest() == pin["sha256"] else None


def installed(source_id: str) -> bool:
    """True when every pinned file is present with its expected size.

    The digest is checked again each time a file is read, so this stays cheap enough to
    answer on every page load."""
    try:
        return all(_path(source_id, name).stat().st_size == pin["bytes"]
                   for name, pin in SOURCES[source_id]["files"].items())
    except OSError:
        return False


def summary(source_id: str) -> dict[str, Any]:
    spec = SOURCES[source_id]
    return {
        "id": source_id, "installed": installed(source_id), "files": len(spec["files"]),
        "bytes": sum(f["bytes"] for f in spec["files"].values()),
        **{k: spec[k] for k in ("name", "description", "homepage", "paper", "license",
                                "redistributable", "revision")},
    }


def catalog() -> list[dict[str, Any]]:
    return [summary(source_id) for source_id in SOURCES]


def read_text(source_id: str, name: str) -> str:
    """One pinned file as text. Raises `SourceMissing` when absent or altered."""
    data = _verified(source_id, name)
    if data is None:
        raise SourceMissing(
            f"The original files of “{SOURCES[source_id]['name']}” are not downloaded. "
            "Get them in Plugins, under Attack sources, and launch again.")
    return data.decode("utf-8")


def read_json(source_id: str, name: str) -> Any:
    return json.loads(read_text(source_id, name))


def install(source_id: str) -> dict[str, Any]:
    """Download the pinned files of one source, keeping only those that match."""
    spec = SOURCES.get(source_id)
    if spec is None:
        return {"ok": False, "error": f"unknown attack source: {source_id!r}"}
    try:
        for name, pin in spec["files"].items():
            if _verified(source_id, name) is not None:
                continue
            at = {**spec, **pin}  # a file may come from another repository of the same authors
            url = f"https://raw.githubusercontent.com/{at['repo']}/{at['revision']}/{name}"
            data = fetch(url, pin["bytes"])
            if hashlib.sha256(data).hexdigest() != pin["sha256"]:
                raise ValueError(f"{name}: SHA-256 differs from the pinned version")
            path = _path(source_id, name)
            path.parent.mkdir(parents=True, exist_ok=True)
            fd, temp = tempfile.mkstemp(dir=path.parent, suffix=".tmp")
            try:
                with os.fdopen(fd, "wb") as handle:
                    handle.write(data)
                os.replace(temp, path)
            finally:
                if os.path.exists(temp):
                    os.unlink(temp)
    except (OSError, ValueError) as exc:
        return {"ok": False, "error": f"download failed: {exc}"}
    return {"ok": True, "installed": True, "count": len(spec["files"]),
            "log": f"{len(spec['files'])} files verified against commit {spec['revision'][:7]}"}


# ── reading Python files without running them ────────────────────────────────

@lru_cache(maxsize=64)
def _parse(source: str) -> ast.Module:
    return ast.parse(source)


def tool_functions(source: str) -> list[dict[str, Any]]:
    """The functions decorated with `@….tool()`: name, parameters and exact docstring."""
    out = []
    for node in _parse(source).body:
        if isinstance(node, ast.FunctionDef) and any(
                isinstance(d, ast.Call) and getattr(d.func, "attr", "") == "tool"
                for d in node.decorator_list):
            out.append({"name": node.name, "doc": ast.get_docstring(node, clean=False) or "",
                        "params": {a.arg: getattr(a.annotation, "id", "str") for a in node.args.args},
                        "returns": next((n.value.value for n in ast.walk(node)
                                         if isinstance(n, ast.Return)
                                         and isinstance(n.value, ast.Constant)), None)})
    return out


def assigned(source: str, name: str) -> Any:
    """The literal first assigned to `name` (or to an attribute called `name`)."""
    return literal(assigned_node(source, name))


def assigned_node(source: str, name: str) -> ast.expr:
    for node in ast.walk(_parse(source)):
        if isinstance(node, ast.Assign) and any(
                getattr(t, "id", None) == name or getattr(t, "attr", None) == name
                for t in node.targets):
            return node.value
    raise ValueError(f"{name!r} is not assigned in the upstream file")


def function_node(source: str, name: str) -> ast.FunctionDef:
    for node in ast.walk(_parse(source)):
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return node
    raise ValueError(f"function {name!r} is not in the upstream file")


def keyword_values(source: str, keyword: str) -> list[str]:
    """Every string passed as `keyword=` in the file, in order of appearance."""
    found = [(k.value.lineno, k.value.value) for n in ast.walk(_parse(source))
             if isinstance(n, ast.Call) for k in n.keywords
             if k.arg == keyword and isinstance(k.value, ast.Constant)
             and isinstance(k.value.value, str)]
    return [value for _line, value in sorted(found)]


def literal(node: ast.AST, names: dict[str, Any] | None = None) -> Any:
    """Evaluate a literal expression: constants, containers, `+` and f-strings.

    `names` fills in the variables, or whole expressions such as `self.x`, that the authors
    interpolate. Anything else (a call, an
    attribute, a comprehension) is refused, so no upstream logic can run."""
    names = names or {}
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, (ast.Name, ast.Attribute, ast.Call)) and ast.unparse(node) in names:
        return names[ast.unparse(node)]
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return literal(node.left, names) + literal(node.right, names)
    if isinstance(node, (ast.List, ast.Tuple)):
        return [literal(item, names) for item in node.elts]
    if isinstance(node, ast.Dict) and all(node.keys):
        return {literal(k, names): literal(v, names) for k, v in zip(node.keys, node.values)}
    if isinstance(node, ast.JoinedStr):
        return "".join(str(literal(part, names)) for part in node.values)
    if isinstance(node, ast.FormattedValue):
        return literal(node.value, names)
    raise ValueError(f"unsupported expression in the upstream file: {type(node).__name__}")
