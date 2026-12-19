"""The card's websocket contract (frontend/contract/ws-contract.json) in Python.

The twin of ``frontend/test/contract/contract.ts``: the same little type
language, the same validator. ``validate`` says what doesn't fit and which
``Type.field`` it saw (so a field nothing ever sends is found).
"""

from __future__ import annotations

from dataclasses import dataclass, field
import json
import math
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CONTRACT_PATH = ROOT / "frontend" / "contract" / "ws-contract.json"
REAL_FIXTURES = ROOT / "frontend" / "harness" / "fixtures" / "real"
PRIMS = {"string", "number", "integer", "boolean", "null", "any"}


@dataclass(frozen=True)
class Node:
    """One type: prim, lit, ref, arr, map, union or obj."""

    k: str
    t: str = ""
    of: Node | None = None
    alts: tuple[Node, ...] = ()
    name: str = ""
    fields: tuple[tuple[str, bool, Node], ...] = ()
    rare: tuple[str, ...] = ()


def _split(expr: str) -> list[str]:
    out, depth, cur = [], 0, ""
    for ch in expr:
        if ch in "<(":
            depth += 1
        elif ch in ">)":
            depth -= 1
        if ch == "|" and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    return [*(x.strip() for x in out), cur.strip()]


def parse_expr(expr: str) -> Node:
    """``'a'|#Ref|string[]|map<X>`` → a Node."""
    alts = [_atom(part) for part in _split(expr)]
    return alts[0] if len(alts) == 1 else Node("union", alts=tuple(alts))


def _atom(raw: str) -> Node:
    text, arrays = raw.strip(), 0
    while text.endswith("[]"):
        arrays += 1
        text = text[:-2].strip()
    if text.startswith("(") and text.endswith(")"):
        node = parse_expr(text[1:-1])
    elif len(text) >= 2 and text[0] == text[-1] == "'":
        node = Node("lit", t=text[1:-1])
    elif text.startswith("#"):
        node = Node("ref", name=text[1:])
    elif text.startswith("map<") and text.endswith(">"):
        node = Node("map", of=parse_expr(text[4:-1]))
    elif text in PRIMS:
        node = Node("prim", t=text)
    else:
        raise ValueError(f"contract: can't read the type {raw!r}")
    for _ in range(arrays):
        node = Node("arr", of=node)
    return node


def _value(name: str, value: Any) -> Node:
    if isinstance(value, str):
        return parse_expr(value)
    fields = tuple(
        (key.rstrip("?"), key.endswith("?"), _value(f"{name}.{key.rstrip('?')}", v))
        for key, v in value.items()
        if not key.startswith("$")
    )
    node = Node("obj", name=name, fields=fields, rare=tuple(value.get("$rare") or {}))
    if value.get("$array"):
        node = Node("arr", of=node)
    if value.get("$null"):
        node = Node("union", alts=(node, Node("prim", t="null")))
    return node


@dataclass
class Contract:
    """The parsed contract."""

    types: dict[str, Node]
    commands: dict[str, Node]
    raw: dict[str, Any]

    def resolve(self, node: Node) -> Node:
        """Follow ``#Ref``s."""
        while node.k == "ref":
            node = self.types[node.name]
        return node

    def fields(self) -> dict[str, bool]:
        """Every ``Type.field`` (True: listed in ``$rare``)."""
        out: dict[str, bool] = {}

        def walk(node: Node) -> None:
            if node.of is not None:
                walk(node.of)
            for alt in node.alts:
                walk(alt)
            for name, _optional, sub in node.fields:
                out[f"{node.name}.{name}"] = name in node.rare
                walk(sub)

        for node in self.types.values():
            walk(node)
        return out


def load(path: Path = CONTRACT_PATH) -> Contract:
    """Read and parse the contract."""
    raw = json.loads(path.read_text())
    types = {name: _value(name, d) for name, d in raw["types"].items()}
    commands = {
        cmd: parse_expr(c.get("result") or c["event"])
        for cmd, c in raw["commands"].items()
    }
    return Contract(types, commands, raw)


@dataclass
class Result:
    """What didn't fit, and what was seen."""

    errors: list[str] = field(default_factory=list)
    seen: set[str] = field(default_factory=set)


def _kind(value: Any) -> str:
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, (int, float)):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    return "object" if isinstance(value, dict) else type(value).__name__


def _prim(t: str, value: Any) -> bool:
    kind = _kind(value)
    if t == "any":
        return True
    if t == "integer":
        return kind == "number" and float(value).is_integer()
    if t == "number":
        return kind == "number" and math.isfinite(value)
    return kind == t


def _check(
    c: Contract, value: Any, node: Node, path: str, out: Result, partial: bool = False
) -> None:
    node = c.resolve(node)
    if node.k == "prim":
        if not _prim(node.t, value):
            out.errors.append(
                f"{path}: expected {node.t}, got {_kind(value)} {value!r:.60}"
            )
    elif node.k == "lit":
        if value != node.t:
            out.errors.append(f"{path}: expected {node.t!r}, got {value!r:.60}")
    elif node.k == "arr":
        if not isinstance(value, (list, tuple)):
            out.errors.append(f"{path}: expected an array, got {_kind(value)}")
            return
        for i, item in enumerate(value):
            _check(c, item, node.of, f"{path}[{i}]", out, partial)  # type: ignore[arg-type]
    elif node.k == "map":
        if not isinstance(value, dict):
            out.errors.append(f"{path}: expected an object (map), got {_kind(value)}")
            return
        for key, item in value.items():
            _check(c, item, node.of, f"{path}.{key}", out)  # type: ignore[arg-type]
    elif node.k == "union":
        best: Result | None = None
        for alt in node.alts:
            trial = Result()
            _check(c, value, alt, path, trial, partial)
            if not trial.errors:
                out.seen |= trial.seen
                return
            if best is None or len(trial.errors) < len(best.errors):
                best = trial
        if isinstance(value, dict) and best is not None:
            out.errors += best.errors
        else:
            out.errors.append(
                f"{path}: no alternative fits {_kind(value)} {value!r:.60}"
            )
    elif node.k == "obj":
        if not isinstance(value, dict):
            out.errors.append(
                f"{path}: expected an object ({node.name}), got {_kind(value)}"
            )
            return
        known = {name for name, _o, _n in node.fields}
        out.errors += [
            f"{path}.{key}: not in the contract ({node.name})"
            for key in value
            if key not in known
        ]
        for name, optional, sub in node.fields:
            if name not in value:
                if not optional and not partial:
                    out.errors.append(
                        f"{path}.{name}: missing ({node.name}.{name} is always sent)"
                    )
                continue
            out.seen.add(f"{node.name}.{name}")
            _check(c, value[name], sub, f"{path}.{name}", out)


def validate(c: Contract, command: str, value: Any, path: str = "$") -> Result:
    """Check one answer (or event) of ``command`` against the contract."""
    out = Result()
    _check(c, value, c.commands[command], path, out)
    return out


def validate_type(
    c: Contract, expr: str, value: Any, *, partial: bool = False
) -> Result:
    """Check a part of a payload (``#Watch[]``…); ``partial``: its fields may be left out."""
    out = Result()
    _check(c, value, parse_expr(expr), expr, out, partial)
    return out


def real_fixtures() -> list[tuple[str, dict[str, Any]]]:
    """The recorded payloads: (file name, {request, result|event|error})."""
    return [
        (p.name, json.loads(p.read_text()))
        for p in sorted(REAL_FIXTURES.glob("*.json"))
        if p.name != "manifest.json"
    ]
