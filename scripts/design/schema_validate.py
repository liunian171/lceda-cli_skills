#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""schema_validate.py -- LCEDA-Pro generic schematic pipeline schema validator.

Pure Python standard library (no jsonschema / third-party dependency).

Usage:
    python scripts/design/schema_validate.py <doc.json> [<doc2.json> ...]
    python scripts/design/schema_validate.py examples/requirements examples/selection \
        examples/wiring examples/pages
    python scripts/design/schema_validate.py "examples/**/*.json"      # glob, recursive
    python scripts/design/schema_validate.py --recursive examples      # directory, recursive
    python scripts/design/schema_validate.py --json <doc.json>
    python scripts/design/schema_validate.py --schema requirements <doc.json>
    python scripts/design/schema_validate.py --strict <doc.json>

What is checked
---------------
1. JSON Schema subset, read directly from ``schemas/*.schema.json``:
   schema const / required / types / enum / pattern / numeric + length + array bounds /
   oneOf / anyOf / $ref (including wiring-plan -> cluster-spec.schema.json file refs).
2. Semantic checks per document kind (see ``check_semantics``):
   - requirements: rail / function / interface / constraint ids unique, connections format,
     each pin in at most one net.
   - selection: ref + pin uniqueness, BOM refs/qty consistency, nets point at component.pin.
   - connections: standalone netlist document (lceda-connections-v1) -- net names unique,
     member format REF.pin, duplicate members, each pin in at most one net.
   - pipeline-run: run summary written by run_pipeline.py (lceda-pipeline-run-v1) -- generated
     cluster ids unique, generated[] not larger than clusters, failed generations and partial
     generation are warnings.
   - cluster-spec: 5-unit grid (component anchors, wire endpoints, flags, labels), orthogonal
     non-zero segments, no duplicate / overlapping segments, each wire one connected acyclic
     tree, no endpoint strictly inside another segment, net members refer to component.pin,
     pins unique and not coincident, flags on a same-net wire endpoint and not on a device pin,
     labels not coincident, box geometry, box containment (warning), label-on-wire (warning).
   - wiring-plan: cluster-spec checks per cluster + cluster ids unique, component refs unique
     across clusters, pageName consistency (warning).
   - page-plan: page id/name uniqueness, pageCount, maxClustersPerPage, titleBlockPolicy,
     duplicate entries, component/cluster assigned to at most one page.
3. Cross-file checks, run automatically when matching documents are passed together:
   - requirements -> selection: selection.requirementsId == requirements.id
   - connections -> selection: every member must resolve to a selection component.pin;
     agreement with selection.nets (warning)
   - connections -> wiring-plan: every connection net should be realised by the wiring plan
     (missing net / member mismatch are warnings)
   - selection -> wiring-plan: component refs / partKey / pin numbers agree;
     selection.nets and requirements.connections memberships (warnings);
     requirements.connections -> wiring-plan (warnings).
   - wiring-plan -> page-plan: every cluster reference resolves (id or name), each cluster on
     exactly one page, pages[].components equals the union of its clusters' components,
     crossPageNets exist and really span pages (warnings), expected netCount/connCount agree
     (warnings).
   - pipeline-run -> referenced docs: when the selection / wiring-plan / page-plan referenced
     by a pipeline summary are passed alongside it (same directory or the recorded path), the
     summary counts (components, selectionNets, clusters, wiredNets, pages, ...) and
     generated[].counts are compared with the referenced documents (errors for count drift,
     warnings for generated counts drift).
   Pairing is heuristic when several documents of one kind are passed: documents are paired by
   matching ids / overlapping refs / matching cluster references, and unrelated documents are
   skipped rather than reported as failures.

Exit codes: 0 = no error (warnings do not fail unless --strict); 1 = at least one error;
2 = command-line usage error.
"""

from __future__ import annotations

import argparse
import glob as _glob
import json
import math
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SCHEMA_DIR = REPO_ROOT / "schemas"
SCHEMA_ID_BASE = "https://lceda-pro.local/schemas/"

SCHEMA_FILES = {
    "lceda-requirements-v1": "requirements.schema.json",
    "lceda-selection-v1": "selection.schema.json",
    "lceda-connections-v1": "connections.schema.json",
    "lceda-cluster-spec-v1": "cluster-spec.schema.json",
    "lceda-wiring-plan-v1": "wiring-plan.schema.json",
    "lceda-cluster-to-pages-v1": "page-plan.schema.json",
    "lceda-pipeline-run-v1": "pipeline-run.schema.json",
}

SHORT_NAMES = {
    "requirements": "lceda-requirements-v1",
    "req": "lceda-requirements-v1",
    "selection": "lceda-selection-v1",
    "sel": "lceda-selection-v1",
    "connections": "lceda-connections-v1",
    "conn": "lceda-connections-v1",
    "netlist": "lceda-connections-v1",
    "cluster-spec": "lceda-cluster-spec-v1",
    "cluster": "lceda-cluster-spec-v1",
    "wiring-plan": "lceda-wiring-plan-v1",
    "wiring": "lceda-wiring-plan-v1",
    "page-plan": "lceda-cluster-to-pages-v1",
    "pages": "lceda-cluster-to-pages-v1",
    "pipeline-run": "lceda-pipeline-run-v1",
    "pipeline": "lceda-pipeline-run-v1",
    "pipeline-summary": "lceda-pipeline-run-v1",
}

GRID = 5.0
EPS = 1e-6


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def issue(rule, path, message):
    return {"rule": rule, "path": path, "message": message}


def _json_type(value):
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "boolean"
    if isinstance(value, int):
        return "integer"
    if isinstance(value, float):
        return "number"
    if isinstance(value, str):
        return "string"
    if isinstance(value, list):
        return "array"
    if isinstance(value, dict):
        return "object"
    return type(value).__name__


def _type_matches(value, expected):
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    if expected == "string":
        return isinstance(value, str)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "null":
        return value is None
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return (
            isinstance(value, (int, float))
            and not isinstance(value, bool)
            and math.isfinite(float(value))
        )
    return False


def _json_equal(a, b):
    if isinstance(a, bool) != isinstance(b, bool):
        return False
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return float(a) == float(b)
    if type(a) is not type(b):
        return False
    if isinstance(a, list):
        return len(a) == len(b) and all(_json_equal(x, y) for x, y in zip(a, b))
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(_json_equal(a[k], b[k]) for k in a)
    return a == b


def _short(value, limit=140):
    try:
        text = json.dumps(value, ensure_ascii=False)
    except (TypeError, ValueError):
        text = repr(value)
    if len(text) <= limit:
        return text
    return text[: limit - 3] + "..."


def _is_num(value):
    return (
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(float(value))
    )


def _on_grid(value):
    return abs(float(value) / GRID - round(float(value) / GRID)) < EPS


def _rotate(x, y, rotation):
    """Rotate an (unrotated) symbol-frame pin offset by the component rotation.

    Convention (verified against design/uno-mp-geom-v6-virtual.json, 150/150 pins):
    world = anchor + R_ccw(rotation) * pin, with
    R(90)(x,y) = (-y, x), R(180) = (-x, -y), R(270) = (y, -x).
    """
    r = int(round(float(rotation or 0))) % 360
    if r == 90:
        return (-float(y), float(x))
    if r == 180:
        return (-float(x), -float(y))
    if r == 270:
        return (float(y), -float(x))
    return (float(x), float(y))


def _coord(x, y):
    return (round(float(x), 6), round(float(y), 6))


def _fmt_num(value):
    f = float(value)
    if f.is_integer():
        return str(int(f))
    return ("%.3f" % f).rstrip("0").rstrip(".")


def _fmt_pt(x, y):
    return "(%s,%s)" % (_fmt_num(x), _fmt_num(y))


def _fmt_seg(rec):
    (x1, y1), (x2, y2) = rec["a"], rec["b"]
    return "[%s,%s,%s,%s]" % (_fmt_num(x1), _fmt_num(y1), _fmt_num(x2), _fmt_num(y2))


def _parse_member(member):
    if not isinstance(member, str) or member.count(".") != 1:
        return None, None
    ref, pin = member.split(".", 1)
    if not ref or not pin:
        return None, None
    return ref, pin


def _reject_constant(name):
    raise ValueError("invalid JSON constant %s (NaN/Infinity are not allowed)" % name)


def load_json_file(path):
    text = Path(path).read_text(encoding="utf-8-sig")
    return json.loads(text, parse_constant=_reject_constant)


# ---------------------------------------------------------------------------
# Reports
# ---------------------------------------------------------------------------

class Report:
    def __init__(self, path, schema_id=None):
        self.path = path
        self.schema_id = schema_id
        self.errors = []
        self.warnings = []
        self.document = None

    def err(self, rule, path, message):
        self.errors.append(issue(rule, path, message))

    def warn(self, rule, path, message):
        self.warnings.append(issue(rule, path, message))

    @property
    def ok(self):
        return not self.errors


class CrossResult:
    def __init__(self, name, detail=""):
        self.name = name
        self.detail = detail
        self.errors = []
        self.warnings = []

    def err(self, rule, path, message):
        self.errors.append(issue(rule, path, message))

    def warn(self, rule, path, message):
        self.warnings.append(issue(rule, path, message))

    @property
    def ok(self):
        return not self.errors


# ---------------------------------------------------------------------------
# Mini JSON Schema validator (draft 2020-12 subset)
# ---------------------------------------------------------------------------

class SchemaValidator:
    """Validates the subset of JSON Schema used by schemas/*.schema.json."""

    def __init__(self, schema_dir=DEFAULT_SCHEMA_DIR):
        self.schema_dir = Path(schema_dir).resolve()
        self._docs = {}

    def load(self, path):
        path = Path(path).resolve()
        if path not in self._docs:
            self._docs[path] = json.loads(path.read_text(encoding="utf-8"))
        return self._docs[path]

    def schema_path(self, schema_id):
        return (self.schema_dir / SCHEMA_FILES[schema_id]).resolve()

    def _resolve_ref(self, ref, base_file):
        if ref.startswith("#"):
            return Path(base_file), ref[1:]
        if ref.startswith(SCHEMA_ID_BASE):
            ref = ref[len(SCHEMA_ID_BASE):]
        target = (Path(base_file).parent / ref).resolve()
        if not target.exists():
            fallback = (self.schema_dir / Path(ref).name).resolve()
            if fallback.exists():
                target = fallback
        return target, ""

    @staticmethod
    def _pointer(doc, pointer):
        if pointer in ("", "/"):
            return doc
        current = doc
        for raw in pointer.lstrip("/").split("/"):
            part = raw.replace("~1", "/").replace("~0", "~")
            if isinstance(current, list):
                current = current[int(part)]
            else:
                current = current[part]
        return current

    @staticmethod
    def _branch_hint(branch_errors):
        if not branch_errors:
            return "(no variants)"
        best = min(branch_errors, key=len)
        return " | ".join(err["message"] for err in best[:2])

    def validate(self, instance, schema, path, schema_file, errors):
        if schema is True or schema == {}:
            return
        if schema is False:
            errors.append(issue("schema.false", path, "no value is allowed here"))
            return
        if not isinstance(schema, dict):
            return

        if "$ref" in schema:
            try:
                target_file, pointer = self._resolve_ref(schema["$ref"], schema_file)
                target_doc = self.load(target_file)
                target_schema = self._pointer(target_doc, pointer)
            except Exception as exc:  # broken schema reference
                errors.append(
                    issue("schema.ref", path, "cannot resolve $ref %r: %s" % (schema["$ref"], exc))
                )
                return
            self.validate(instance, target_schema, path, target_file, errors)
            # draft 2020-12: keywords next to $ref still apply

        if "type" in schema:
            expected = schema["type"] if isinstance(schema["type"], list) else [schema["type"]]
            if not any(_type_matches(instance, t) for t in expected):
                errors.append(
                    issue(
                        "schema.type",
                        path,
                        "expected %s, got %s (%s)"
                        % (" or ".join(expected), _json_type(instance), _short(instance)),
                    )
                )
                return

        if "const" in schema and not _json_equal(instance, schema["const"]):
            errors.append(
                issue(
                    "schema.const",
                    path,
                    "expected %s, got %s" % (_short(schema["const"]), _short(instance)),
                )
            )
        if "enum" in schema:
            if not any(_json_equal(instance, option) for option in schema["enum"]):
                errors.append(
                    issue(
                        "schema.enum",
                        path,
                        "expected one of %s, got %s"
                        % (_short(schema["enum"], 170), _short(instance)),
                    )
                )

        if isinstance(instance, str):
            if "minLength" in schema and len(instance) < schema["minLength"]:
                errors.append(
                    issue(
                        "schema.minLength",
                        path,
                        "string shorter than %d character(s): %s"
                        % (schema["minLength"], _short(instance)),
                    )
                )
            if "maxLength" in schema and len(instance) > schema["maxLength"]:
                errors.append(
                    issue(
                        "schema.maxLength",
                        path,
                        "string longer than %d character(s)" % schema["maxLength"],
                    )
                )
            if "pattern" in schema and re.search(schema["pattern"], instance) is None:
                errors.append(
                    issue(
                        "schema.pattern",
                        path,
                        "%s does not match pattern %s" % (_short(instance), schema["pattern"]),
                    )
                )

        if isinstance(instance, (int, float)) and not isinstance(instance, bool):
            if "minimum" in schema and instance < schema["minimum"]:
                errors.append(
                    issue(
                        "schema.minimum",
                        path,
                        "%s < minimum %s" % (_short(instance), schema["minimum"]),
                    )
                )
            if "maximum" in schema and instance > schema["maximum"]:
                errors.append(
                    issue(
                        "schema.maximum",
                        path,
                        "%s > maximum %s" % (_short(instance), schema["maximum"]),
                    )
                )

        if isinstance(instance, dict):
            for name in schema.get("required", []):
                if name not in instance:
                    errors.append(
                        issue("schema.required", path, "missing required field '%s'" % name)
                    )
            properties = schema.get("properties", {})
            additional = schema.get("additionalProperties", True)
            for key, value in instance.items():
                if re.match(r"^[A-Za-z_][A-Za-z0-9_]*$", key):
                    child = "%s.%s" % (path, key)
                else:
                    child = "%s[%r]" % (path, key)
                if key in properties:
                    self.validate(value, properties[key], child, schema_file, errors)
                elif additional is False:
                    errors.append(
                        issue(
                            "schema.additionalProperties",
                            child,
                            "property '%s' is not allowed here" % key,
                        )
                    )
                elif isinstance(additional, dict):
                    self.validate(value, additional, child, schema_file, errors)
            if "minProperties" in schema and len(instance) < schema["minProperties"]:
                errors.append(
                    issue(
                        "schema.minProperties",
                        path,
                        "object needs at least %d field(s), got %d"
                        % (schema["minProperties"], len(instance)),
                    )
                )
            if "maxProperties" in schema and len(instance) > schema["maxProperties"]:
                errors.append(
                    issue(
                        "schema.maxProperties",
                        path,
                        "object allows at most %d field(s)" % schema["maxProperties"],
                    )
                )

        if isinstance(instance, list):
            if "minItems" in schema and len(instance) < schema["minItems"]:
                errors.append(
                    issue(
                        "schema.minItems",
                        path,
                        "array needs at least %d item(s), got %d"
                        % (schema["minItems"], len(instance)),
                    )
                )
            if "maxItems" in schema and len(instance) > schema["maxItems"]:
                errors.append(
                    issue(
                        "schema.maxItems",
                        path,
                        "array allows at most %d item(s), got %d"
                        % (schema["maxItems"], len(instance)),
                    )
                )
            prefix = schema.get("prefixItems")
            items = schema.get("items", True)
            if prefix is not None:
                for index, sub in enumerate(prefix):
                    if index < len(instance):
                        self.validate(
                            instance[index], sub, "%s[%d]" % (path, index), schema_file, errors
                        )
                start = len(prefix)
            else:
                start = 0
            if isinstance(items, dict):
                for index in range(start, len(instance)):
                    self.validate(
                        instance[index], items, "%s[%d]" % (path, index), schema_file, errors
                    )
            elif items is False and len(instance) > start:
                errors.append(
                    issue(
                        "schema.items",
                        "%s[%d]" % (path, start),
                        "additional array items are not allowed",
                    )
                )
            if schema.get("uniqueItems"):
                seen = []
                for index, value in enumerate(instance):
                    if any(_json_equal(value, previous) for previous in seen):
                        errors.append(
                            issue(
                                "schema.uniqueItems",
                                "%s[%d]" % (path, index),
                                "duplicate array item %s" % _short(value),
                            )
                        )
                    seen.append(value)

        for sub in schema.get("allOf", []):
            self.validate(instance, sub, path, schema_file, errors)

        if "anyOf" in schema:
            branch_errors = []
            matched = False
            for sub in schema["anyOf"]:
                sub_errors = []
                self.validate(instance, sub, path, schema_file, sub_errors)
                if not sub_errors:
                    matched = True
                    break
                branch_errors.append(sub_errors)
            if not matched:
                errors.append(
                    issue(
                        "schema.anyOf",
                        path,
                        "does not match any allowed shape: " + self._branch_hint(branch_errors),
                    )
                )

        if "oneOf" in schema:
            branch_errors = []
            matches = 0
            for sub in schema["oneOf"]:
                sub_errors = []
                self.validate(instance, sub, path, schema_file, sub_errors)
                if not sub_errors:
                    matches += 1
                else:
                    branch_errors.append(sub_errors)
            if matches == 0:
                errors.append(
                    issue(
                        "schema.oneOf",
                        path,
                        "does not match any allowed shape: " + self._branch_hint(branch_errors),
                    )
                )
            elif matches > 1:
                errors.append(
                    issue("schema.oneOf", path, "matches more than one allowed shape")
                )


# ---------------------------------------------------------------------------
# Semantic checks: requirements
# ---------------------------------------------------------------------------

def _check_nets(nets, base, rep, scope, pins_by_ref=None):
    """Semantic checks for a list of {name, members}.

    pins_by_ref=None skips component.pin existence (requirements stage).
    Returns {net name: net index}.
    """
    net_names = {}
    pin_owner = {}
    for ni, net in enumerate(nets):
        if not isinstance(net, dict):
            continue
        nbase = "%s[%d]" % (base, ni)
        name = net.get("name")
        if not isinstance(name, str):
            continue
        if name in net_names:
            rep.err(
                scope + ".net_duplicate",
                nbase + ".name",
                "duplicate net name '%s' (also %s[%d])" % (name, base, net_names[name]),
            )
        else:
            net_names[name] = ni
        members = net.get("members") if isinstance(net.get("members"), list) else []
        seen = set()
        for mi, member in enumerate(members):
            mbase = "%s.members[%d]" % (nbase, mi)
            if not isinstance(member, str):
                continue
            if member in seen:
                rep.err(
                    scope + ".net_member_duplicate",
                    mbase,
                    "net '%s' lists member '%s' more than once" % (name, member),
                )
                continue
            seen.add(member)
            ref, pin_n = _parse_member(member)
            if ref is None:
                rep.err(
                    scope + ".net_member_format",
                    mbase,
                    "net member '%s' must be 'REF.pin'" % member,
                )
                continue
            if pins_by_ref is not None:
                if ref not in pins_by_ref:
                    rep.err(
                        scope + ".net_member_ref",
                        mbase,
                        "net '%s' member '%s' refers to unknown component '%s'"
                        % (name, member, ref),
                    )
                    continue
                if pin_n not in pins_by_ref[ref]:
                    known = ", ".join(sorted(pins_by_ref[ref])) or "(none)"
                    rep.err(
                        scope + ".net_member_pin",
                        mbase,
                        "net '%s' member '%s' refers to unknown pin '%s' of component '%s' (known pins: %s)"
                        % (name, member, pin_n, ref, known),
                    )
                    continue
            if member in pin_owner and pin_owner[member] != name:
                rep.err(
                    scope + ".pin_multi_net",
                    mbase,
                    "pin %s belongs to multiple nets: '%s' and '%s'"
                    % (member, pin_owner[member], name),
                )
            else:
                pin_owner[member] = name
    return net_names


def _check_duplicate_ids(items, base, rep, rule, label, key="id"):
    seen = {}
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        value = item.get(key)
        if not isinstance(value, str):
            continue
        if value in seen:
            rep.err(
                rule,
                "%s[%d].%s" % (base, i, key),
                "duplicate %s '%s' (also [%d])" % (label, value, seen[value]),
            )
        else:
            seen[value] = i


def check_requirements(doc, rep):
    power = doc.get("power") if isinstance(doc.get("power"), dict) else {}
    rails = power.get("rails") if isinstance(power.get("rails"), list) else []
    _check_duplicate_ids(rails, "$.power.rails", rep, "requirements.rail_duplicate", "power rail", "name")

    functions = doc.get("functions") if isinstance(doc.get("functions"), list) else []
    _check_duplicate_ids(functions, "$.functions", rep, "requirements.function_id_duplicate", "function id")

    interfaces = doc.get("interfaces") if isinstance(doc.get("interfaces"), list) else []
    _check_duplicate_ids(interfaces, "$.interfaces", rep, "requirements.interface_id_duplicate", "interface id")

    constraints = doc.get("constraints")
    if isinstance(constraints, list):
        _check_duplicate_ids(constraints, "$.constraints", rep, "requirements.constraint_id_duplicate", "constraint id")

    connections = doc.get("connections")
    if isinstance(connections, list):
        _check_nets(connections, "$.connections", rep, "requirements", pins_by_ref=None)


# ---------------------------------------------------------------------------
# Semantic checks: selection
# ---------------------------------------------------------------------------

def check_selection(doc, rep):
    components = doc.get("components") if isinstance(doc.get("components"), list) else []
    refs = {}
    pins_by_ref = {}
    for ci, comp in enumerate(components):
        if not isinstance(comp, dict):
            continue
        cbase = "$.components[%d]" % ci
        ref = comp.get("ref")
        if isinstance(ref, str):
            if ref in refs:
                rep.err(
                    "selection.component_ref",
                    cbase + ".ref",
                    "duplicate component ref '%s' (also components[%d])" % (ref, refs[ref]),
                )
            else:
                refs[ref] = ci
        pins = comp.get("pins") if isinstance(comp.get("pins"), list) else []
        seen = {}
        for pi, pin in enumerate(pins):
            if not isinstance(pin, dict):
                continue
            n = pin.get("n")
            if isinstance(n, str):
                if n in seen:
                    rep.err(
                        "selection.pin_duplicate",
                        "%s.pins[%d].n" % (cbase, pi),
                        "component '%s' has duplicate pin number '%s' (also pins[%d])"
                        % (ref, n, seen[n]),
                    )
                else:
                    seen[n] = pi
        if isinstance(ref, str):
            pins_by_ref[ref] = set(seen)
        lcsc = comp.get("lcsc")
        if isinstance(lcsc, str) and lcsc.strip().upper() == "C000000":
            rep.warn(
                "selection.placeholder_lcsc",
                cbase + ".lcsc",
                "component '%s' uses placeholder LCSC 'C000000' -- acceptable only in clearly-labelled examples, never as a real part number"
                % ref,
            )

    # BOM: ref/refs must exist, no ref in two lines, qty must match the line's refs.
    bom = doc.get("bom") if isinstance(doc.get("bom"), list) else []
    bom_refs = {}
    for bi, line in enumerate(bom):
        if not isinstance(line, dict):
            continue
        bbase = "$.bom[%d]" % bi
        line_refs = []
        if isinstance(line.get("ref"), str):
            line_refs.append(line["ref"])
        if isinstance(line.get("refs"), list):
            line_refs.extend(r for r in line["refs"] if isinstance(r, str))
        if not line_refs:
            continue  # schema anyOf already flags this line
        for ref in line_refs:
            if ref not in refs:
                rep.err(
                    "selection.bom_unknown_ref",
                    bbase,
                    "BOM line references unknown component '%s'" % ref,
                )
            if ref in bom_refs:
                rep.err(
                    "selection.bom_duplicate_ref",
                    bbase,
                    "component '%s' appears in multiple BOM lines (also bom[%d])"
                    % (ref, bom_refs[ref]),
                )
            else:
                bom_refs[ref] = bi
        qty = line.get("qty")
        if isinstance(qty, int) and not isinstance(qty, bool) and qty != len(line_refs):
            rep.err(
                "selection.bom_qty",
                bbase + ".qty",
                "BOM line qty=%d does not match its %d reference(s): %s"
                % (qty, len(line_refs), ", ".join(line_refs)),
            )
    missing = [ref for ref in refs if ref not in bom_refs]
    if missing:
        rep.warn(
            "selection.bom_coverage",
            "$.bom",
            "component(s) missing from BOM: %s" % ", ".join(missing),
        )

    nets = doc.get("nets")
    if isinstance(nets, list):
        _check_nets(nets, "$.nets", rep, "selection", pins_by_ref)


# ---------------------------------------------------------------------------
# Semantic checks: connections (standalone explicit netlist)
# ---------------------------------------------------------------------------

def check_connections(doc, rep):
    """Same net semantics as every other nets[] list.

    Within-document: net names unique, member format REF.pin, no duplicate members,
    each pin belongs to at most one net.  Member existence against selection components
    and agreement with a wiring plan are checked by the cross-file checks.
    """
    nets = doc.get("nets") if isinstance(doc.get("nets"), list) else []
    _check_nets(nets, "$.nets", rep, "connections", pins_by_ref=None)


# ---------------------------------------------------------------------------
# Semantic checks: cluster-spec
# ---------------------------------------------------------------------------

def _point_strictly_inside(point, rec):
    """True when point lies on the interior of the orthogonal segment rec."""
    if rec["zero"]:
        return False
    x, y = point
    if rec["horizontal"]:
        x1, x2 = sorted([rec["a"][0], rec["b"][0]])
        return abs(y - rec["a"][1]) < EPS and x1 + EPS < x < x2 - EPS
    if rec["vertical"]:
        y1, y2 = sorted([rec["a"][1], rec["b"][1]])
        return abs(x - rec["a"][0]) < EPS and y1 + EPS < y < y2 - EPS
    return False


def _point_on_segment(point, rec):
    if rec["zero"]:
        return False
    x, y = point
    if rec["horizontal"]:
        x1, x2 = sorted([rec["a"][0], rec["b"][0]])
        return abs(y - rec["a"][1]) < EPS and x1 - EPS <= x <= x2 + EPS
    if rec["vertical"]:
        y1, y2 = sorted([rec["a"][1], rec["b"][1]])
        return abs(x - rec["a"][0]) < EPS and y1 - EPS <= y <= y2 + EPS
    return False


def _segments_overlap(a, b):
    """True when two orthogonal segments are collinear and overlap by positive length."""
    if a["horizontal"] and b["horizontal"]:
        if abs(a["a"][1] - b["a"][1]) >= EPS:
            return False
        a1, a2 = sorted([a["a"][0], a["b"][0]])
        b1, b2 = sorted([b["a"][0], b["b"][0]])
        return min(a2, b2) - max(a1, b1) > EPS
    if a["vertical"] and b["vertical"]:
        if abs(a["a"][0] - b["a"][0]) >= EPS:
            return False
        a1, a2 = sorted([a["a"][1], a["b"][1]])
        b1, b2 = sorted([b["a"][1], b["b"][1]])
        return min(a2, b2) - max(a1, b1) > EPS
    return False


def check_cluster(doc, rep, base="$"):
    """Semantic checks for one lceda-cluster-spec-v1 object (standalone or embedded)."""
    # ---- box -------------------------------------------------------------
    box = doc.get("box")
    box_tuple = None
    if isinstance(box, list) and len(box) == 4 and all(_is_num(v) for v in box):
        x1, y1, x2, y2 = (float(v) for v in box)
        if x2 <= x1 or y2 <= y1:
            rep.err(
                "cluster.box",
                base + ".box",
                "box [%s,%s,%s,%s] must satisfy x2>x1 and y2>y1"
                % (_fmt_num(x1), _fmt_num(y1), _fmt_num(x2), _fmt_num(y2)),
            )
        else:
            box_tuple = (x1, y1, x2, y2)

    # ---- components ------------------------------------------------------
    components = doc.get("components") if isinstance(doc.get("components"), list) else []
    refs = {}
    pins_by_ref = {}
    pin_points = {}
    abs_pins = []
    for ci, comp in enumerate(components):
        if not isinstance(comp, dict):
            continue
        cbase = "%s.components[%d]" % (base, ci)
        ref = comp.get("ref")
        if isinstance(ref, str):
            if ref in refs:
                rep.err(
                    "cluster.component_ref",
                    cbase + ".ref",
                    "duplicate component ref '%s' (also components[%d])" % (ref, refs[ref]),
                )
            else:
                refs[ref] = ci
        x, y = comp.get("x"), comp.get("y")
        anchor_ok = _is_num(x) and _is_num(y)
        if anchor_ok and not (_on_grid(x) and _on_grid(y)):
            rep.err(
                "cluster.grid",
                cbase,
                "component '%s' anchor %s is not on the %g-unit grid"
                % (ref, _fmt_pt(x, y), GRID),
            )
        pins = comp.get("pins") if isinstance(comp.get("pins"), list) else []
        seen_n = {}
        for pi, pin in enumerate(pins):
            if not isinstance(pin, dict):
                continue
            pbase = "%s.pins[%d]" % (cbase, pi)
            n = pin.get("n")
            if isinstance(n, str):
                if n in seen_n:
                    rep.err(
                        "cluster.pin_duplicate",
                        pbase + ".n",
                        "component '%s' has duplicate pin number '%s' (also pins[%d])"
                        % (ref, n, seen_n[n]),
                    )
                else:
                    seen_n[n] = pi
            px, py = pin.get("x"), pin.get("y")
            if anchor_ok and _is_num(px) and _is_num(py):
                rx, ry = _rotate(px, py, comp.get("rotation", 0))
                ax, ay = float(x) + rx, float(y) + ry
                label = "%s.%s" % (ref, n if isinstance(n, str) else "?")
                abs_pins.append((label, ax, ay, pbase))
                key = _coord(ax, ay)
                if key in pin_points:
                    rep.err(
                        "cluster.pin_coincide",
                        pbase,
                        "pin %s at %s coincides with pin %s (pins must not share coordinates)"
                        % (label, _fmt_pt(ax, ay), pin_points[key]),
                    )
                else:
                    pin_points[key] = label
                if not (_on_grid(ax) and _on_grid(ay)):
                    rep.warn(
                        "cluster.pin_grid",
                        pbase,
                        "pin %s absolute endpoint %s is off the %g-unit grid"
                        % (label, _fmt_pt(ax, ay), GRID),
                    )
        if isinstance(ref, str):
            pins_by_ref[ref] = set(seen_n)

    # ---- nets ------------------------------------------------------------
    nets = doc.get("nets") if isinstance(doc.get("nets"), list) else []
    net_names = _check_nets(nets, base + ".nets", rep, "cluster", pins_by_ref)

    # ---- wires -----------------------------------------------------------
    wires = doc.get("wires") if isinstance(doc.get("wires"), list) else []
    wire_keys = {}
    segs = []
    wire_endpoints = {}
    for wi, wire in enumerate(wires):
        if not isinstance(wire, dict):
            continue
        wbase = "%s.wires[%d]" % (base, wi)
        wkey = wire.get("key")
        wnet = wire.get("net")
        if isinstance(wkey, str):
            if wkey in wire_keys:
                rep.err(
                    "cluster.wire_key_duplicate",
                    wbase + ".key",
                    "duplicate wire key '%s' (also wires[%d])" % (wkey, wire_keys[wkey]),
                )
            else:
                wire_keys[wkey] = wi
        if isinstance(wnet, str) and wnet not in net_names:
            rep.err(
                "cluster.wire_net_unknown",
                wbase + ".net",
                "wire '%s' uses net '%s' which is not declared in nets[]" % (wkey, wnet),
            )
        wsegs = wire.get("segments") if isinstance(wire.get("segments"), list) else []
        parent = {}

        def find(a):
            parent.setdefault(a, a)
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        def union(a, b):
            ra, rb = find(a), find(b)
            if ra == rb:
                return False
            parent[ra] = rb
            return True

        vertices = set()
        cycle_reported = False
        for si, seg in enumerate(wsegs):
            sbase = "%s.segments[%d]" % (wbase, si)
            if not (isinstance(seg, list) and len(seg) == 4 and all(_is_num(v) for v in seg)):
                continue
            x1, y1, x2, y2 = (float(v) for v in seg)
            if not all(_on_grid(v) for v in (x1, y1, x2, y2)):
                rep.err(
                    "cluster.grid",
                    sbase,
                    "wire '%s' segment [%s,%s,%s,%s] endpoint is off the %g-unit grid"
                    % (wkey, _fmt_num(x1), _fmt_num(y1), _fmt_num(x2), _fmt_num(y2), GRID),
                )
            horizontal = abs(y1 - y2) < EPS
            vertical = abs(x1 - x2) < EPS
            if not horizontal and not vertical:
                rep.err(
                    "cluster.wire_orthogonal",
                    sbase,
                    "wire '%s' segment [%s,%s,%s,%s] is not orthogonal (need x1==x2 or y1==y2)"
                    % (wkey, _fmt_num(x1), _fmt_num(y1), _fmt_num(x2), _fmt_num(y2)),
                )
            if abs(x1 - x2) < EPS and abs(y1 - y2) < EPS:
                rep.err(
                    "cluster.wire_zero",
                    sbase,
                    "wire '%s' segment [%s,%s,%s,%s] has zero length"
                    % (wkey, _fmt_num(x1), _fmt_num(y1), _fmt_num(x2), _fmt_num(y2)),
                )
            a, b = _coord(x1, y1), _coord(x2, y2)
            rec = {
                "wire": wi,
                "wkey": wkey,
                "net": wnet,
                "seg": si,
                "base": sbase,
                "a": a,
                "b": b,
                "horizontal": horizontal,
                "vertical": vertical,
                "zero": a == b,
            }
            segs.append(rec)
            vertices.add(a)
            vertices.add(b)
            if a == b:
                continue
            if not union(a, b) and not cycle_reported:
                rep.err(
                    "cluster.wire_cycle",
                    sbase,
                    "wire '%s' segments form a cycle (wire groups must be trees)" % wkey,
                )
                cycle_reported = True
            if isinstance(wnet, str):
                wire_endpoints.setdefault(wnet, set()).update((a, b))
        if len(vertices) > 1:
            roots = {find(v) for v in vertices}
            if len(roots) > 1:
                rep.err(
                    "cluster.wire_disconnected",
                    wbase,
                    "wire '%s' has %d disconnected pieces; each wires[] item must be one connected tree (use separate wire entries for separate stubs)"
                    % (wkey, len(roots)),
                )

    # ---- global segment checks ------------------------------------------
    seen_segments = {}
    for rec in segs:
        if rec["zero"]:
            continue
        key = tuple(sorted([rec["a"], rec["b"]]))
        if key in seen_segments:
            previous = seen_segments[key]
            rep.err(
                "cluster.segment_duplicate",
                rec["base"],
                "segment %s is duplicated (also wire '%s' segments[%d])"
                % (_fmt_seg(rec), previous["wkey"], previous["seg"]),
            )
        else:
            seen_segments[key] = rec
    for i in range(len(segs)):
        for j in range(i + 1, len(segs)):
            a, b = segs[i], segs[j]
            if a["zero"] or b["zero"]:
                continue
            same_endpoints = tuple(sorted([a["a"], a["b"]])) == tuple(sorted([b["a"], b["b"]]))
            if not same_endpoints and _segments_overlap(a, b):
                rep.err(
                    "cluster.segment_overlap",
                    b["base"],
                    "segment %s overlaps wire '%s' segments[%d] %s (collinear overlap; wires would short)"
                    % (_fmt_seg(b), a["wkey"], a["seg"], _fmt_seg(a)),
                )
            for point in (a["a"], a["b"]):
                if _point_strictly_inside(point, b):
                    rep.err(
                        "cluster.endpoint_on_segment",
                        a["base"],
                        "endpoint %s of wire '%s' segments[%d] lies on the interior of wire '%s' segments[%d]; split the segment at the junction or remove the contact"
                        % (_fmt_pt(*point), a["wkey"], a["seg"], b["wkey"], b["seg"]),
                    )
            for point in (b["a"], b["b"]):
                if _point_strictly_inside(point, a):
                    rep.err(
                        "cluster.endpoint_on_segment",
                        b["base"],
                        "endpoint %s of wire '%s' segments[%d] lies on the interior of wire '%s' segments[%d]; split the segment at the junction or remove the contact"
                        % (_fmt_pt(*point), b["wkey"], b["seg"], a["wkey"], a["seg"]),
                    )

    # ---- flags -----------------------------------------------------------
    flags = doc.get("flags") if isinstance(doc.get("flags"), list) else []
    flag_keys = {}
    flag_points = {}
    for fi, flag in enumerate(flags):
        if not isinstance(flag, dict):
            continue
        fbase = "%s.flags[%d]" % (base, fi)
        fkey = flag.get("key")
        fnet = flag.get("net")
        if isinstance(fkey, str):
            if fkey in flag_keys:
                rep.err(
                    "cluster.flag_key_duplicate",
                    fbase + ".key",
                    "duplicate flag key '%s' (also flags[%d])" % (fkey, flag_keys[fkey]),
                )
            else:
                flag_keys[fkey] = fi
        if isinstance(fnet, str) and fnet not in net_names:
            rep.err(
                "cluster.flag_net_unknown",
                fbase + ".net",
                "flag '%s' uses net '%s' which is not declared in nets[]" % (fkey, fnet),
            )
        x, y = flag.get("x"), flag.get("y")
        if _is_num(x) and _is_num(y):
            if not (_on_grid(x) and _on_grid(y)):
                rep.err(
                    "cluster.grid",
                    fbase,
                    "flag '%s' anchor %s is not on the %g-unit grid"
                    % (fkey, _fmt_pt(x, y), GRID),
                )
            point = _coord(x, y)
            if point in flag_points:
                rep.err(
                    "cluster.flag_coincide",
                    fbase,
                    "flag '%s' at %s coincides with flag '%s'"
                    % (fkey, _fmt_pt(x, y), flag_points[point]),
                )
            else:
                flag_points[point] = fkey
            if point in pin_points:
                rep.err(
                    "cluster.flag_pin_coincide",
                    fbase,
                    "flag '%s' at %s coincides with component pin %s (the symbol pin must not sit on a device pin)"
                    % (fkey, _fmt_pt(x, y), pin_points[point]),
                )
            if isinstance(fnet, str):
                endpoints = wire_endpoints.get(fnet, set())
                if point not in endpoints:
                    rep.err(
                        "cluster.flag_anchor",
                        fbase,
                        "flag '%s' (net '%s') at %s is not an endpoint of any wire on net '%s' (the flag pin must land on a same-net wire endpoint)"
                        % (fkey, fnet, _fmt_pt(x, y), fnet),
                    )

    # ---- labels ----------------------------------------------------------
    labels = doc.get("labels") if isinstance(doc.get("labels"), list) else []
    label_points = {}
    for li, label in enumerate(labels):
        if not isinstance(label, dict):
            continue
        lbase = "%s.labels[%d]" % (base, li)
        lnet = label.get("net")
        if isinstance(lnet, str) and lnet not in net_names:
            rep.err(
                "cluster.label_net_unknown",
                lbase + ".net",
                "label '%s' uses net '%s' which is not declared in nets[]" % (lnet, lnet),
            )
        x, y = label.get("x"), label.get("y")
        if _is_num(x) and _is_num(y):
            if not (_on_grid(x) and _on_grid(y)):
                rep.err(
                    "cluster.grid",
                    lbase,
                    "label '%s' anchor %s is not on the %g-unit grid"
                    % (lnet, _fmt_pt(x, y), GRID),
                )
            point = _coord(x, y)
            if point in label_points:
                rep.err(
                    "cluster.label_coincide",
                    lbase,
                    "label '%s' at %s coincides with label '%s' (labels must not share coordinates)"
                    % (lnet, _fmt_pt(x, y), label_points[point]),
                )
            else:
                label_points[point] = lnet
            if point in pin_points:
                rep.warn(
                    "cluster.label_on_pin",
                    lbase,
                    "label '%s' anchor %s coincides with component pin %s"
                    % (lnet, _fmt_pt(x, y), pin_points[point]),
                )
            if point in flag_points:
                rep.warn(
                    "cluster.label_on_flag",
                    lbase,
                    "label '%s' anchor %s coincides with flag '%s'"
                    % (lnet, _fmt_pt(x, y), flag_points[point]),
                )
            if isinstance(lnet, str):
                on_wire = any(
                    rec["net"] == lnet and _point_on_segment((x, y), rec) for rec in segs
                )
                if not on_wire:
                    rep.warn(
                        "cluster.label_off_wire",
                        lbase,
                        "label '%s' at %s is not on any wire segment of net '%s'"
                        % (lnet, _fmt_pt(x, y), lnet),
                    )

    # ---- box containment (warnings) -------------------------------------
    if box_tuple is not None:
        bx1, by1, bx2, by2 = box_tuple
        box_text = "[%s,%s,%s,%s]" % (
            _fmt_num(bx1), _fmt_num(by1), _fmt_num(bx2), _fmt_num(by2)
        )

        def inside(px, py):
            return bx1 - EPS <= px <= bx2 + EPS and by1 - EPS <= py <= by2 + EPS

        for ci, comp in enumerate(components):
            if (
                isinstance(comp, dict)
                and _is_num(comp.get("x"))
                and _is_num(comp.get("y"))
                and not inside(float(comp["x"]), float(comp["y"]))
            ):
                rep.warn(
                    "cluster.outside_box",
                    "%s.components[%d]" % (base, ci),
                    "component '%s' anchor %s is outside box %s"
                    % (comp.get("ref"), _fmt_pt(comp["x"], comp["y"]), box_text),
                )
        for label, ax, ay, pbase in abs_pins:
            if not inside(ax, ay):
                rep.warn(
                    "cluster.outside_box",
                    pbase,
                    "pin %s absolute endpoint %s is outside box %s"
                    % (label, _fmt_pt(ax, ay), box_text),
                )
        for rec in segs:
            for px, py in (rec["a"], rec["b"]):
                if not inside(px, py):
                    rep.warn(
                        "cluster.outside_box",
                        rec["base"],
                        "wire '%s' endpoint %s is outside box %s"
                        % (rec["wkey"], _fmt_pt(px, py), box_text),
                    )
        for fi, flag in enumerate(flags):
            if (
                isinstance(flag, dict)
                and _is_num(flag.get("x"))
                and _is_num(flag.get("y"))
                and not inside(float(flag["x"]), float(flag["y"]))
            ):
                rep.warn(
                    "cluster.outside_box",
                    "%s.flags[%d]" % (base, fi),
                    "flag '%s' anchor %s is outside box %s"
                    % (flag.get("key"), _fmt_pt(flag["x"], flag["y"]), box_text),
                )
        for li, label in enumerate(labels):
            if (
                isinstance(label, dict)
                and _is_num(label.get("x"))
                and _is_num(label.get("y"))
                and not inside(float(label["x"]), float(label["y"]))
            ):
                rep.warn(
                    "cluster.outside_box",
                    "%s.labels[%d]" % (base, li),
                    "label '%s' anchor %s is outside box %s"
                    % (label.get("net"), _fmt_pt(label["x"], label["y"]), box_text),
                )


# ---------------------------------------------------------------------------
# Semantic checks: wiring-plan
# ---------------------------------------------------------------------------

def check_wiring_plan(doc, rep):
    clusters = doc.get("clusters") if isinstance(doc.get("clusters"), list) else []
    ids = {}
    refs = {}
    names = {}
    page_names = {}
    for ci, cluster in enumerate(clusters):
        if not isinstance(cluster, dict):
            continue
        cbase = "$.clusters[%d]" % ci
        cid = cluster.get("id")
        if isinstance(cid, (str, int)) and not isinstance(cid, bool):
            key = str(cid)
            if key in ids:
                rep.err(
                    "wiring.cluster_id_duplicate",
                    cbase + ".id",
                    "duplicate cluster id '%s' (also clusters[%d])" % (cid, ids[key]),
                )
            else:
                ids[key] = ci
        name = cluster.get("name")
        if isinstance(name, str):
            if name in names:
                rep.warn(
                    "wiring.cluster_name_duplicate",
                    cbase + ".name",
                    "duplicate cluster name '%s' (also clusters[%d]); page-plan should reference it by id"
                    % (name, names[name]),
                )
            else:
                names[name] = ci
        check_cluster(cluster, rep, cbase)
        components = cluster.get("components") if isinstance(cluster.get("components"), list) else []
        for mi, comp in enumerate(components):
            if isinstance(comp, dict) and isinstance(comp.get("ref"), str):
                ref = comp["ref"]
                if ref in refs:
                    rep.err(
                        "wiring.component_ref_duplicate",
                        "%s.components[%d].ref" % (cbase, mi),
                        "component ref '%s' appears in multiple clusters (also clusters[%d])"
                        % (ref, refs[ref]),
                    )
                else:
                    refs[ref] = ci
        page = cluster.get("page")
        page_name = cluster.get("pageName")
        if (
            isinstance(page, (str, int))
            and not isinstance(page, bool)
            and isinstance(page_name, str)
        ):
            pkey = str(page)
            if pkey in page_names and page_names[pkey] != page_name:
                rep.warn(
                    "wiring.page_name_mismatch",
                    cbase + ".pageName",
                    "clusters on page '%s' use different pageName values ('%s' vs '%s')"
                    % (pkey, page_name, page_names[pkey]),
                )
            else:
                page_names.setdefault(pkey, page_name)


# ---------------------------------------------------------------------------
# Semantic checks: page-plan
# ---------------------------------------------------------------------------

def check_page_plan(doc, rep):
    strategy = doc.get("strategy") if isinstance(doc.get("strategy"), dict) else {}
    pages = doc.get("pages") if isinstance(doc.get("pages"), list) else []

    page_count = strategy.get("pageCount")
    if isinstance(page_count, int) and not isinstance(page_count, bool) and page_count != len(pages):
        rep.err(
            "pageplan.page_count",
            "$.strategy.pageCount",
            "strategy.pageCount=%d does not match len(pages)=%d" % (page_count, len(pages)),
        )
    max_clusters = strategy.get("maxClustersPerPage")
    if isinstance(max_clusters, int) and not isinstance(max_clusters, bool) and max_clusters > 3:
        rep.warn(
            "pageplan.max_clusters_gt3",
            "$.strategy.maxClustersPerPage",
            "maxClustersPerPage=%d exceeds the design guideline of 2~3 clusters per page"
            % max_clusters,
        )
    policy = strategy.get("titleBlockPolicy")

    ids = {}
    names = {}
    comp_pages = {}
    cluster_pages = {}
    show_true = 0
    for pi, page in enumerate(pages):
        if not isinstance(page, dict):
            continue
        pbase = "$.pages[%d]" % pi
        pid = page.get("id")
        pkey = (
            str(pid)
            if isinstance(pid, (str, int)) and not isinstance(pid, bool)
            else "#%d" % pi
        )
        if pkey in ids:
            rep.err(
                "pageplan.page_id_duplicate",
                pbase + ".id",
                "duplicate page id '%s' (also pages[%d])" % (pid, ids[pkey]),
            )
        else:
            ids[pkey] = pi
        name = page.get("name")
        if isinstance(name, str):
            if name in names:
                rep.err(
                    "pageplan.page_name_duplicate",
                    pbase + ".name",
                    "duplicate page name '%s' (also pages[%d]); page names must be unique"
                    % (name, names[name]),
                )
            else:
                names[name] = pi
        clusters = page.get("clusters") if isinstance(page.get("clusters"), list) else []
        components = page.get("components") if isinstance(page.get("components"), list) else []
        cross = page.get("crossPageNets") if isinstance(page.get("crossPageNets"), list) else []

        for field, values in (
            ("clusters", clusters),
            ("components", components),
            ("crossPageNets", cross),
        ):
            seen = {}
            for vi, value in enumerate(values):
                if not isinstance(value, (str, int)) or isinstance(value, bool):
                    continue
                vkey = str(value)
                if vkey in seen:
                    rep.err(
                        "pageplan.duplicate_entry",
                        "%s.%s[%d]" % (pbase, field, vi),
                        "duplicate %s entry '%s' (also [%d])" % (field, value, seen[vkey]),
                    )
                else:
                    seen[vkey] = vi

        for vi, value in enumerate(clusters):
            if isinstance(value, (str, int)) and not isinstance(value, bool):
                vkey = str(value)
                if vkey in cluster_pages and cluster_pages[vkey] != pkey:
                    rep.err(
                        "pageplan.cluster_duplicate",
                        "%s.clusters[%d]" % (pbase, vi),
                        "cluster '%s' is assigned to multiple pages ('%s' and '%s')"
                        % (value, cluster_pages[vkey], pkey),
                    )
                else:
                    cluster_pages.setdefault(vkey, pkey)
        for vi, value in enumerate(components):
            if isinstance(value, str):
                if value in comp_pages and comp_pages[value] != pkey:
                    rep.err(
                        "pageplan.component_duplicate",
                        "%s.components[%d]" % (pbase, vi),
                        "component '%s' is assigned to multiple pages ('%s' and '%s')"
                        % (value, comp_pages[value], pkey),
                    )
                else:
                    comp_pages.setdefault(value, pkey)

        if (
            isinstance(max_clusters, int)
            and not isinstance(max_clusters, bool)
            and len(clusters) > max_clusters
        ):
            rep.err(
                "pageplan.max_clusters",
                pbase + ".clusters",
                "page '%s' has %d clusters, exceeding maxClustersPerPage=%d"
                % (pid, len(clusters), max_clusters),
            )
        if len(clusters) == 0 and page.get("showTitleBlock") is not True:
            rep.warn(
                "pageplan.empty_page",
                pbase,
                "page '%s' has no clusters and showTitleBlock is not true (only a dedicated detail page may be empty)"
                % pid,
            )
        if len(clusters) > 3 and isinstance(max_clusters, int) and max_clusters > 3:
            rep.warn(
                "pageplan.clusters_gt3",
                pbase + ".clusters",
                "page '%s' has %d clusters (>3, design guideline is 2~3 per page)"
                % (pid, len(clusters)),
            )
        if page.get("showTitleBlock") is True:
            show_true += 1

    if policy == "only-detail-page":
        if show_true > 1:
            rep.err(
                "pageplan.titleblock_policy",
                "$.pages",
                "titleBlockPolicy='only-detail-page' allows at most one page with showTitleBlock=true, got %d"
                % show_true,
            )
    elif policy == "all":
        if show_true != len(pages):
            rep.err(
                "pageplan.titleblock_policy",
                "$.pages",
                "titleBlockPolicy='all' requires every page showTitleBlock=true, got %d of %d"
                % (show_true, len(pages)),
            )
    elif policy == "none":
        if show_true != 0:
            rep.err(
                "pageplan.titleblock_policy",
                "$.pages",
                "titleBlockPolicy='none' requires showTitleBlock=false on every page, got %d true"
                % show_true,
            )
    elif isinstance(policy, str):
        rep.warn(
            "pageplan.titleblock_policy_unknown",
            "$.strategy.titleBlockPolicy",
            "unrecognized titleBlockPolicy '%s'; expected 'only-detail-page', 'all' or 'none' -- no title-block invariant applied"
            % policy,
        )

    expected = doc.get("expected") if isinstance(doc.get("expected"), dict) else {}
    drc = expected.get("drcTotal")
    if isinstance(drc, int) and not isinstance(drc, bool) and drc > 0:
        rep.warn(
            "pageplan.drc_expected",
            "$.expected.drcTotal",
            "expected.drcTotal=%d > 0 -- a plan normally expects DRC 0" % drc,
        )


# ---------------------------------------------------------------------------
# Semantic checks: pipeline-run summary (run_pipeline.py output)
# ---------------------------------------------------------------------------

def check_pipeline_run(doc, rep):
    """Within-document checks for lceda-pipeline-run-v1.

    Count consistency against the referenced selection / wiring-plan / page-plan documents is
    handled by the cross-file check (only when those documents are passed alongside).
    """
    generated = doc.get("generated") if isinstance(doc.get("generated"), list) else []
    clusters = doc.get("clusters")
    seen = {}
    for gi, item in enumerate(generated):
        if not isinstance(item, dict):
            continue
        gid = item.get("id")
        if isinstance(gid, str):
            if gid in seen:
                rep.err(
                    "pipelinerun.generated_id_duplicate",
                    "$.generated[%d].id" % gi,
                    "duplicate generated id '%s' (also generated[%d])" % (gid, seen[gid]),
                )
            else:
                seen[gid] = gi
        if item.get("ok") is False:
            errors = item.get("errors") if isinstance(item.get("errors"), list) else []
            rep.warn(
                "pipelinerun.generated_not_ok",
                "$.generated[%d]" % gi,
                "generated cluster '%s' has ok=false (%d error(s) recorded)"
                % (gid, len(errors)),
            )
    if isinstance(clusters, int) and not isinstance(clusters, bool):
        if len(generated) > clusters:
            rep.err(
                "pipelinerun.generated_count",
                "$.generated",
                "generated has %d entries but clusters=%d; generated[] cannot cover more clusters than the wiring plan has"
                % (len(generated), clusters),
            )
        elif 0 < len(generated) < clusters:
            rep.warn(
                "pipelinerun.generated_partial",
                "$.generated",
                "generated covers %d of %d cluster(s) (e.g. --cluster filter or --no-js); generated[] is a subset"
                % (len(generated), clusters),
            )


# ---------------------------------------------------------------------------
# Semantic dispatch
# ---------------------------------------------------------------------------

SEMANTIC_CHECKS = {
    "lceda-requirements-v1": check_requirements,
    "lceda-selection-v1": check_selection,
    "lceda-connections-v1": check_connections,
    "lceda-cluster-spec-v1": lambda doc, rep: check_cluster(doc, rep, "$"),
    "lceda-wiring-plan-v1": check_wiring_plan,
    "lceda-cluster-to-pages-v1": check_page_plan,
    "lceda-pipeline-run-v1": check_pipeline_run,
}


# ---------------------------------------------------------------------------
# Cross-file checks
# ---------------------------------------------------------------------------

def _selection_component_index(selection_doc):
    index = {}
    components = selection_doc.get("components")
    if isinstance(components, list):
        for comp in components:
            if isinstance(comp, dict) and isinstance(comp.get("ref"), str):
                index[comp["ref"]] = comp
    return index


def _wiring_component_index(wiring_doc):
    index = {}
    clusters = wiring_doc.get("clusters")
    if isinstance(clusters, list):
        for cluster in clusters:
            if not isinstance(cluster, dict):
                continue
            components = cluster.get("components")
            if not isinstance(components, list):
                continue
            for comp in components:
                if isinstance(comp, dict) and isinstance(comp.get("ref"), str):
                    index[comp["ref"]] = (cluster, comp)
    return index


def _cluster_net_map(clusters):
    """net name -> list of member strings, union across the given clusters."""
    nets = {}
    for cluster in clusters or []:
        if not isinstance(cluster, dict):
            continue
        cluster_nets = cluster.get("nets")
        if not isinstance(cluster_nets, list):
            continue
        for net in cluster_nets:
            if isinstance(net, dict) and isinstance(net.get("name"), str):
                nets.setdefault(net["name"], [])
                members = net.get("members") if isinstance(net.get("members"), list) else []
                nets[net["name"]].extend(m for m in members if isinstance(m, str))
    return nets


def _cluster_ref_strings(cluster):
    refs = set()
    cid = cluster.get("id")
    if isinstance(cid, (str, int)) and not isinstance(cid, bool):
        refs.add(str(cid))
    if isinstance(cluster.get("name"), str):
        refs.add(cluster["name"])
    return refs


def _connection_ref_set(doc):
    """Set of component refs mentioned in a connections/selection document's nets."""
    refs = set()
    nets = doc.get("nets")
    if isinstance(nets, list):
        for net in nets:
            if not isinstance(net, dict):
                continue
            members = net.get("members")
            if not isinstance(members, list):
                continue
            for member in members:
                ref, _pin = _parse_member(member)
                if ref:
                    refs.add(ref)
    return refs


def _connections_net_map(doc):
    """net name -> set of member strings (works for connections and selection docs)."""
    result = {}
    nets = doc.get("nets")
    if isinstance(nets, list):
        for net in nets:
            if isinstance(net, dict) and isinstance(net.get("name"), str):
                result.setdefault(net["name"], set()).update(
                    m for m in (net.get("members") or []) if isinstance(m, str)
                )
    return result


def _cross_connections_selection(connections_docs, sels):
    """connections -> selection: members must resolve to selection component.pin;
    agreement with selection.nets is a warning (selection.nets is optional)."""
    results = []
    for conn in connections_docs:
        conn_nets = _connections_net_map(conn.document)
        conn_refs = _connection_ref_set(conn.document)
        total_members = sum(len(members) for members in conn_nets.values())
        scored = []
        for sel in sels:
            scomp = _selection_component_index(sel.document)
            sel_refs = set(scomp)
            valid_members = 0
            for members in conn_nets.values():
                for member in members:
                    ref, pin = _parse_member(member)
                    if ref in scomp:
                        pins = {
                            p.get("n")
                            for p in (scomp[ref].get("pins") or [])
                            if isinstance(p, dict) and isinstance(p.get("n"), str)
                        }
                        if pin in pins:
                            valid_members += 1
            sel_nets = (
                _connections_net_map(sel.document)
                if isinstance(sel.document.get("nets"), list)
                else {}
            )
            agree = sum(
                1
                for name, members in conn_nets.items()
                if name in sel_nets and sel_nets[name] == members
            )
            score = (
                1 if total_members > 0 and valid_members == total_members else 0,
                len(conn_refs & sel_refs),
                valid_members,
                agree,
            )
            scored.append((score, sel))
        scored.sort(key=lambda item: item[0], reverse=True)
        if not scored:
            results.append(
                CrossResult("connections -> selection", "skipped: no selection document provided")
            )
            continue
        best_score, sel = scored[0]
        if len(scored) > 1 and best_score[1] == 0:
            results.append(
                CrossResult(
                    "connections -> selection",
                    "skipped: no shared component refs with any of %d selection documents"
                    % len(scored),
                )
            )
            continue
        result = CrossResult(
            "connections -> selection",
            "paired with %s (%d shared ref(s), %d/%d members resolve)"
            % (sel.path, best_score[1], best_score[2], total_members),
        )
        scomp = _selection_component_index(sel.document)
        conn_nets_list = (
            conn.document.get("nets") if isinstance(conn.document.get("nets"), list) else []
        )
        for ni, net in enumerate(conn_nets_list):
            if not isinstance(net, dict):
                continue
            name = net.get("name")
            members = net.get("members") if isinstance(net.get("members"), list) else []
            for mi, member in enumerate(members):
                ref, pin = _parse_member(member)
                if ref is None:
                    continue
                where = "%s:$.nets[%d].members[%d]" % (conn.path, ni, mi)
                if ref not in scomp:
                    result.err(
                        "cross.connection_ref_unknown",
                        where,
                        "connections net '%s' member '%s' refers to component '%s' which is not in selection components (%s)"
                        % (name, member, ref, sel.path),
                    )
                    continue
                s_pins = {
                    p.get("n")
                    for p in (scomp[ref].get("pins") or [])
                    if isinstance(p, dict) and isinstance(p.get("n"), str)
                }
                if pin not in s_pins:
                    result.err(
                        "cross.connection_pin_unknown",
                        where,
                        "connections net '%s' member '%s' refers to unknown pin '%s' of component '%s' (selection pins: %s)"
                        % (name, member, pin, ref, ", ".join(sorted(s_pins)) or "-"),
                    )
        sel_nets = (
            _connections_net_map(sel.document)
            if isinstance(sel.document.get("nets"), list)
            else {}
        )
        if sel_nets:
            for name in sorted(set(sel_nets) | set(conn_nets)):
                if name not in conn_nets:
                    result.warn(
                        "cross.connection_selection_mismatch",
                        "%s:$.nets" % conn.path,
                        "selection.nets has net '%s' but the connections document does not" % name,
                    )
                elif name not in sel_nets:
                    result.warn(
                        "cross.connection_selection_mismatch",
                        "%s:$.nets" % conn.path,
                        "connections has net '%s' but selection.nets does not" % name,
                    )
                elif sel_nets[name] != conn_nets[name]:
                    result.warn(
                        "cross.connection_selection_mismatch",
                        "%s:$.nets" % conn.path,
                        "net '%s' members differ between connections and selection.nets: missing=%s extra=%s"
                        % (
                            name,
                            sorted(sel_nets[name] - conn_nets[name]) or "-",
                            sorted(conn_nets[name] - sel_nets[name]) or "-",
                        ),
                    )
        results.append(result)
    return results


def _cross_connections_wiring(connections_docs, wirings):
    """connections -> wiring-plan: every connection net should be realised.

    Missing nets and member mismatches are warnings (consistent with
    requirements.connections -> wiring-plan); unresolved nets are noted in the message.
    """
    results = []
    for conn in connections_docs:
        conn_nets = _connections_net_map(conn.document)
        conn_refs = _connection_ref_set(conn.document)
        scored = []
        for wiring in wirings:
            wiring_nets = _cluster_net_map(wiring.document.get("clusters") or [])
            wiring_refs = set(_wiring_component_index(wiring.document))
            exact_nets = sum(
                1
                for name, members in conn_nets.items()
                if name in wiring_nets and set(wiring_nets[name]) == members
            )
            shared_refs = len(conn_refs & wiring_refs)
            score = (exact_nets, 1 if conn_refs == wiring_refs else 0, shared_refs)
            scored.append((score, wiring))
        scored.sort(key=lambda item: item[0], reverse=True)
        if not scored:
            results.append(
                CrossResult(
                    "connections -> wiring-plan", "skipped: no wiring-plan document provided"
                )
            )
            continue
        best_score, wiring = scored[0]
        if len(scored) > 1 and best_score[2] == 0:
            results.append(
                CrossResult(
                    "connections -> wiring-plan",
                    "skipped: no shared component refs with any of %d wiring plans"
                    % len(scored),
                )
            )
            continue
        result = CrossResult(
            "connections -> wiring-plan",
            "paired with %s (%d/%d net(s) match exactly, exact ref set: %s)"
            % (
                wiring.path,
                best_score[0],
                len(conn_nets),
                "yes" if best_score[1] else "no",
            ),
        )
        wiring_nets = _cluster_net_map(wiring.document.get("clusters") or [])
        unresolved_nets = set()
        for item in (wiring.document.get("unresolved") or []):
            if isinstance(item, dict) and isinstance(item.get("net"), str):
                unresolved_nets.add(item["net"])
        for name in sorted(conn_nets):
            expected = conn_nets[name]
            if name not in wiring_nets:
                note = (
                    " (listed as unresolved in the wiring plan)" if name in unresolved_nets else ""
                )
                result.warn(
                    "cross.connections_net_missing",
                    "%s:$.nets" % conn.path,
                    "connection net '%s' (%d member(s)) is not present in the wiring plan%s"
                    % (name, len(expected), note),
                )
            elif set(wiring_nets[name]) != expected:
                actual = set(wiring_nets[name])
                result.warn(
                    "cross.connections_net_mismatch",
                    "%s:$.nets" % conn.path,
                    "net '%s' members differ from the connections spec: missing=%s extra=%s"
                    % (
                        name,
                        sorted(expected - actual) or "-",
                        sorted(actual - expected) or "-",
                    ),
                )
        results.append(result)
    return results


def _cross_requirements_selection(reqs, sels):
    results = []
    for sel in sels:
        sid = sel.document.get("requirementsId")
        matches = [r for r in reqs if r.document.get("id") == sid]
        if matches:
            for _req in matches:
                results.append(
                    CrossResult(
                        "requirements -> selection",
                        "selection.requirementsId == requirements.id (%r)" % sid,
                    )
                )
        elif len(reqs) == 1 and len(sels) == 1:
            # 1:1 pair with no matching id: this is a genuine requirementsId mismatch.
            # With several selections/requirements present, non-matching documents are
            # unrelated examples and are skipped instead of reported as failures.
            req = reqs[0]
            result = CrossResult("requirements -> selection")
            result.err(
                "cross.requirements_id",
                "%s:$.requirementsId" % sel.path,
                "selection.requirementsId=%r does not match requirements.id=%r (%s)"
                % (sid, req.document.get("id"), req.path),
            )
            results.append(result)
        else:
            results.append(
                CrossResult(
                    "requirements -> selection",
                    "skipped: no requirements document with id %r among %d provided"
                    % (sid, len(reqs)),
                )
            )
    return results


def _selection_wiring_pair_score(wiring_doc, selection_doc):
    """How strongly a selection document looks like the source of a wiring plan.

    Several examples often reuse the same refs (U1/R1/C1), so shared refs alone are not
    enough.  Priority: exact ref-set match, partKey agreement, small symmetric difference,
    shared refs, selection.nets agreement.
    """
    wiring_index = _wiring_component_index(wiring_doc)
    selection_index = _selection_component_index(selection_doc)
    wiring_refs = set(wiring_index)
    selection_refs = set(selection_index)
    shared = wiring_refs & selection_refs
    same_partkey = 0
    for ref in shared:
        wiring_key = wiring_index[ref][1].get("partKey")
        selection_key = selection_index[ref].get("partKey")
        if isinstance(wiring_key, str) and wiring_key == selection_key:
            same_partkey += 1
    exact = 1 if wiring_refs == selection_refs else 0
    symmetric_diff = len(wiring_refs ^ selection_refs)
    wiring_nets = _cluster_net_map(wiring_doc.get("clusters") or [])
    net_agreement = 0
    selection_nets = selection_doc.get("nets") if isinstance(selection_doc.get("nets"), list) else []
    for net in selection_nets:
        if isinstance(net, dict) and isinstance(net.get("name"), str):
            expected = {m for m in (net.get("members") or []) if isinstance(m, str)}
            if net["name"] in wiring_nets and set(wiring_nets[net["name"]]) == expected:
                net_agreement += 1
    return (exact, same_partkey, -symmetric_diff, len(shared), net_agreement)


def _cross_selection_wiring(sels, wirings, reqs):
    results = []
    for wiring in wirings:
        wcomp = _wiring_component_index(wiring.document)
        scored = []
        for sel in sels:
            scored.append((_selection_wiring_pair_score(wiring.document, sel.document), sel))
        scored.sort(key=lambda item: item[0], reverse=True)
        if not scored:
            results.append(
                CrossResult("selection -> wiring-plan", "skipped: no selection document provided")
            )
            continue
        best_score, sel = scored[0]
        if len(scored) > 1 and best_score[3] == 0:
            results.append(
                CrossResult(
                    "selection -> wiring-plan",
                    "skipped: no shared component refs with any of %d selection documents"
                    % len(scored),
                )
            )
            continue
        result = CrossResult(
            "selection -> wiring-plan",
            "paired with %s (%d shared ref(s), %d partKey match(es), exact ref set: %s)"
            % (sel.path, best_score[3], best_score[1], "yes" if best_score[0] else "no"),
        )
        scomp = _selection_component_index(sel.document)
        for ref in sorted(wcomp):
            cluster, wc = wcomp[ref]
            cid = cluster.get("id")
            where = "%s:$.clusters[%s].components[%s]" % (wiring.path, cid, ref)
            if ref not in scomp:
                result.err(
                    "cross.selection_ref",
                    where,
                    "wiring component '%s' is not in selection components (%s)" % (ref, sel.path),
                )
                continue
            sc = scomp[ref]
            if (
                isinstance(sc.get("partKey"), str)
                and isinstance(wc.get("partKey"), str)
                and sc["partKey"] != wc["partKey"]
            ):
                result.err(
                    "cross.partkey_mismatch",
                    where + ".partKey",
                    "wiring partKey '%s' != selection partKey '%s'"
                    % (wc["partKey"], sc["partKey"]),
                )
            s_pins = {
                p.get("n")
                for p in (sc.get("pins") if isinstance(sc.get("pins"), list) else [])
                if isinstance(p, dict) and isinstance(p.get("n"), str)
            }
            w_pins = {
                p.get("n")
                for p in (wc.get("pins") if isinstance(wc.get("pins"), list) else [])
                if isinstance(p, dict) and isinstance(p.get("n"), str)
            }
            unknown = sorted(w_pins - s_pins)
            if unknown:
                result.err(
                    "cross.pin_unknown",
                    where + ".pins",
                    "wiring pin(s) %s not present in selection component '%s' (selection pins: %s)"
                    % (", ".join(unknown), ref, ", ".join(sorted(s_pins)) or "-"),
                )
            missing = sorted(s_pins - w_pins)
            if missing:
                result.warn(
                    "cross.pin_missing",
                    where + ".pins",
                    "selection pin(s) %s are not listed in the wiring cluster component '%s'"
                    % (", ".join(missing), ref),
                )

        clusters = wiring.document.get("clusters") if isinstance(wiring.document.get("clusters"), list) else []
        wiring_nets = _cluster_net_map(clusters)
        sel_nets = sel.document.get("nets")
        if isinstance(sel_nets, list) and sel_nets:
            for net in sel_nets:
                if not isinstance(net, dict) or not isinstance(net.get("name"), str):
                    continue
                name = net["name"]
                expected = {m for m in (net.get("members") or []) if isinstance(m, str)}
                if name not in wiring_nets:
                    result.warn(
                        "cross.selection_net_missing",
                        "%s:$.clusters" % wiring.path,
                        "selection net '%s' (%d member(s)) is not present in the wiring plan"
                        % (name, len(expected)),
                    )
                else:
                    actual = set(wiring_nets[name])
                    if actual != expected:
                        result.warn(
                            "cross.selection_net_mismatch",
                            "%s:$.clusters" % wiring.path,
                            "net '%s' members differ from selection.nets: missing=%s extra=%s"
                            % (
                                name,
                                sorted(expected - actual) or "-",
                                sorted(actual - expected) or "-",
                            ),
                        )

        # requirements.connections -> wiring-plan, paired through selection.requirementsId
        sid = sel.document.get("requirementsId")
        req = next((r for r in reqs if r.document.get("id") == sid), None)
        if req is not None and isinstance(req.document.get("connections"), list) and req.document["connections"]:
            conn_result = CrossResult(
                "requirements.connections -> wiring-plan",
                "paired via selection %s" % sel.path,
            )
            for net in req.document["connections"]:
                if not isinstance(net, dict) or not isinstance(net.get("name"), str):
                    continue
                name = net["name"]
                expected = {m for m in (net.get("members") or []) if isinstance(m, str)}
                if name not in wiring_nets:
                    conn_result.warn(
                        "cross.connection_net_missing",
                        "%s:$.clusters" % wiring.path,
                        "requirements connection net '%s' (%d member(s)) is not present in the wiring plan"
                        % (name, len(expected)),
                    )
                elif set(wiring_nets[name]) != expected:
                    actual = set(wiring_nets[name])
                    conn_result.warn(
                        "cross.connection_net_mismatch",
                        "%s:$.clusters" % wiring.path,
                        "net '%s' members differ from requirements.connections: missing=%s extra=%s"
                        % (
                            name,
                            sorted(expected - actual) or "-",
                            sorted(actual - expected) or "-",
                        ),
                    )
            results.append(conn_result)

        results.append(result)
    return results


def _cross_wiring_page(wirings, pages):
    results = []
    for page in pages:
        scored = []
        for wiring in wirings:
            page_doc = page.document
            wiring_refs = set()
            for cluster in (wiring.document.get("clusters") or []):
                if isinstance(cluster, dict):
                    wiring_refs |= _cluster_ref_strings(cluster)
            matched = 0
            for pg in (page_doc.get("pages") or []):
                if isinstance(pg, dict):
                    for ref in (pg.get("clusters") or []):
                        if isinstance(ref, (str, int)) and not isinstance(ref, bool) and str(ref) in wiring_refs:
                            matched += 1
            scored.append((matched, wiring))
        scored.sort(key=lambda item: -item[0])
        if not scored:
            results.append(
                CrossResult("wiring-plan -> page-plan", "skipped: no wiring-plan document provided")
            )
            continue
        if scored[0][0] == 0 and len(scored) > 1:
            results.append(
                CrossResult(
                    "wiring-plan -> page-plan",
                    "skipped: no page-plan cluster reference matches any of %d wiring plans"
                    % len(scored),
                )
            )
            continue
        wiring = scored[0][1]
        result = CrossResult(
            "wiring-plan -> page-plan",
            "paired with %s (%d cluster reference(s) matched)" % (wiring.path, scored[0][0]),
        )

        wclusters = [
            cl for cl in (wiring.document.get("clusters") or []) if isinstance(cl, dict)
        ]
        by_id = {}
        by_name = {}
        name_counts = {}
        for i, cluster in enumerate(wclusters):
            cid = cluster.get("id")
            if isinstance(cid, (str, int)) and not isinstance(cid, bool):
                by_id.setdefault(str(cid), i)
            if isinstance(cluster.get("name"), str):
                by_name.setdefault(cluster["name"], i)
                name_counts[cluster["name"]] = name_counts.get(cluster["name"], 0) + 1
        for name, count in name_counts.items():
            if count > 1:
                by_name.pop(name, None)  # ambiguous names cannot be used as references

        assigned = {}  # cluster index -> page key
        page_cluster_idx = []
        page_doc = page.document
        for pi, pg in enumerate(page_doc.get("pages") or []):
            if not isinstance(pg, dict):
                continue
            pkey = str(pg.get("id", "P%d" % (pi + 1)))
            idxs = []
            for ri, ref in enumerate(pg.get("clusters") or []):
                if not isinstance(ref, (str, int)) or isinstance(ref, bool):
                    continue
                key = str(ref)
                candidates = []
                if key in by_id:
                    candidates.append(by_id[key])
                if key in by_name and by_name[key] not in candidates:
                    candidates.append(by_name[key])
                if not candidates:
                    result.err(
                        "cross.unknown_cluster",
                        "%s:$.pages[%d].clusters[%d]" % (page.path, pi, ri),
                        "page '%s' references cluster %r which is not an id or name of any cluster in %s"
                        % (pkey, ref, wiring.path),
                    )
                    continue
                if len(candidates) > 1:
                    result.err(
                        "cross.ambiguous_cluster",
                        "%s:$.pages[%d].clusters[%d]" % (page.path, pi, ri),
                        "page '%s' cluster reference %r matches multiple clusters (id and name of different clusters); reference it by unique id"
                        % (pkey, ref),
                    )
                    continue
                idx = candidates[0]
                if idx in assigned and assigned[idx] != pkey:
                    result.err(
                        "cross.cluster_multi_page",
                        "%s:$.pages[%d].clusters[%d]" % (page.path, pi, ri),
                        "cluster '%s' is assigned to pages '%s' and '%s'"
                        % (wclusters[idx].get("id"), assigned[idx], pkey),
                    )
                else:
                    assigned[idx] = pkey
                idxs.append(idx)
            page_cluster_idx.append((pkey, pi, pg, idxs))

        unassigned = [i for i in range(len(wclusters)) if i not in assigned]
        if unassigned:
            result.err(
                "cross.unassigned_cluster",
                "%s:$.pages" % page.path,
                "wiring cluster(s) not assigned to any page: %s"
                % ", ".join(
                    "%s(%s)" % (wclusters[i].get("id"), wclusters[i].get("name"))
                    for i in unassigned
                ),
            )

        page_net_map = {}
        for pkey, pi, pg, idxs in page_cluster_idx:
            expected_refs = set()
            nets_on_page = set()
            for idx in idxs:
                cluster = wclusters[idx]
                for comp in (cluster.get("components") or []):
                    if isinstance(comp, dict) and isinstance(comp.get("ref"), str):
                        expected_refs.add(comp["ref"])
                for net in (cluster.get("nets") or []):
                    if isinstance(net, dict) and isinstance(net.get("name"), str):
                        nets_on_page.add(net["name"])
            page_net_map[pkey] = nets_on_page
            actual_refs = {x for x in (pg.get("components") or []) if isinstance(x, str)}
            missing = sorted(expected_refs - actual_refs)
            extra = sorted(actual_refs - expected_refs)
            if missing:
                result.err(
                    "cross.page_component_missing",
                    "%s:$.pages[%d].components" % (page.path, pi),
                    "page '%s' is missing component(s) belonging to its clusters: %s"
                    % (pkey, ", ".join(missing)),
                )
            if extra:
                result.err(
                    "cross.page_component_extra",
                    "%s:$.pages[%d].components" % (page.path, pi),
                    "page '%s' lists component(s) not belonging to its clusters: %s"
                    % (pkey, ", ".join(extra)),
                )

        all_refs = set()
        for cluster in wclusters:
            for comp in (cluster.get("components") or []):
                if isinstance(comp, dict) and isinstance(comp.get("ref"), str):
                    all_refs.add(comp["ref"])
        page_refs = set()
        for _pkey, _pi, pg, _idxs in page_cluster_idx:
            for value in (pg.get("components") or []):
                if isinstance(value, str):
                    page_refs.add(value)
        uncovered = sorted(all_refs - page_refs)
        if uncovered:
            result.err(
                "cross.unassigned_component",
                "%s:$.pages" % page.path,
                "wiring component(s) not listed on any page: %s" % ", ".join(uncovered),
            )

        defined_nets = set()
        for cluster in wclusters:
            for net in (cluster.get("nets") or []):
                if isinstance(net, dict) and isinstance(net.get("name"), str):
                    defined_nets.add(net["name"])
        spanning = {}
        for pkey, nets_on_page in page_net_map.items():
            for net in nets_on_page:
                spanning.setdefault(net, set()).add(pkey)
        spanning = {net: pages_ for net, pages_ in spanning.items() if len(pages_) >= 2}

        for pkey, pi, pg, _idxs in page_cluster_idx:
            declared = {x for x in (pg.get("crossPageNets") or []) if isinstance(x, str)}
            for net in sorted(declared - defined_nets):
                result.err(
                    "cross.crosspage_unknown_net",
                    "%s:$.pages[%d].crossPageNets" % (page.path, pi),
                    "page '%s' crossPageNets entry '%s' is not defined by any cluster net in %s (cross-page nets must not be invented)"
                    % (pkey, net, wiring.path),
                )
            touched = {net for net, pages_ in spanning.items() if pkey in pages_}
            for net in sorted((declared & defined_nets) - touched):
                result.warn(
                    "cross.crosspage_not_on_page",
                    "%s:$.pages[%d].crossPageNets" % (page.path, pi),
                    "page '%s' lists cross-page net '%s' but has no members of it"
                    % (pkey, net),
                )
            for net in sorted(touched - declared):
                result.warn(
                    "cross.crosspage_missing",
                    "%s:$.pages[%d].crossPageNets" % (page.path, pi),
                    "page '%s' has members of cross-page net '%s' but does not list it in crossPageNets"
                    % (pkey, net),
                )

        expected = page_doc.get("expected") if isinstance(page_doc.get("expected"), dict) else {}
        total_members = 0
        for cluster in wclusters:
            for net in (cluster.get("nets") or []):
                if isinstance(net, dict) and isinstance(net.get("members"), list):
                    total_members += len([m for m in net["members"] if isinstance(m, str)])
        exp_net_count = expected.get("netCount")
        if (
            isinstance(exp_net_count, int)
            and not isinstance(exp_net_count, bool)
            and exp_net_count != len(defined_nets)
        ):
            result.warn(
                "cross.expected_netcount",
                "%s:$.expected.netCount" % page.path,
                "expected.netCount=%d != %d distinct net(s) in %s"
                % (exp_net_count, len(defined_nets), wiring.path),
            )
        exp_conn_count = expected.get("connCount")
        if (
            isinstance(exp_conn_count, int)
            and not isinstance(exp_conn_count, bool)
            and exp_conn_count != total_members
        ):
            result.warn(
                "cross.expected_conncount",
                "%s:$.expected.connCount" % page.path,
                "expected.connCount=%d != %d net member(s) in %s"
                % (exp_conn_count, total_members, wiring.path),
            )

        results.append(result)
    return results


def _pipeline_ref_paths(ref, base_dir):
    """Candidate resolved paths for a path recorded in a pipeline summary."""
    if not isinstance(ref, str) or not ref.strip():
        return []
    raw = Path(ref)
    candidates = []
    if raw.is_absolute():
        candidates.append(raw)
    else:
        candidates.append(base_dir / raw)
        candidates.append(Path.cwd() / raw)
    resolved = []
    for cand in candidates:
        try:
            rp = cand.resolve()
        except OSError:
            continue
        if rp not in resolved:
            resolved.append(rp)
    return resolved


def _cross_pipeline_run(pipeline_docs, usable_reports):
    """pipeline-run -> referenced selection / wiring-plan / page-plan (+ generated specs).

    The summary written by run_pipeline.py records relative/absolute paths of the documents it
    produced or consumed.  When those documents are passed alongside the summary (e.g. the
    whole out-dir or examples/**/*.json), compare the recorded counts with the real documents.
    """
    results = []
    by_resolved = {}
    for report in usable_reports:
        try:
            by_resolved[Path(report.path).resolve()] = report
        except OSError:
            continue
    for pr in pipeline_docs:
        summary = pr.document
        base_dir = Path(pr.path).resolve().parent

        def resolve_ref(ref, expected_schema):
            for rp in _pipeline_ref_paths(ref, base_dir):
                report = by_resolved.get(rp)
                if report is not None and report is not pr and report.schema_id == expected_schema:
                    return report
            return None

        sel = resolve_ref(summary.get("selection"), "lceda-selection-v1")
        wiring = resolve_ref(summary.get("wiringPlan"), "lceda-wiring-plan-v1")
        page = resolve_ref(summary.get("pagePlan"), "lceda-cluster-to-pages-v1")
        paired = []
        if sel is not None:
            paired.append("selection")
        if wiring is not None:
            paired.append("wiring-plan")
        if page is not None:
            paired.append("page-plan")
        if not paired:
            results.append(
                CrossResult(
                    "pipeline-run -> referenced docs",
                    "skipped: none of the referenced selection / wiring-plan / page-plan documents were passed alongside %s"
                    % pr.path,
                )
            )
            continue
        result = CrossResult(
            "pipeline-run -> referenced docs", "paired with: %s" % ", ".join(paired)
        )

        def check_count(field, actual, rule, label):
            claimed = summary.get(field)
            if isinstance(claimed, int) and not isinstance(claimed, bool) and claimed != actual:
                result.err(
                    rule,
                    "%s:$.%s" % (pr.path, field),
                    "summary %s=%d does not match %s (%d)" % (field, claimed, label, actual),
                )

        if sel is not None:
            sdoc = sel.document
            s_components = sdoc.get("components") if isinstance(sdoc.get("components"), list) else []
            s_nets = sdoc.get("nets") if isinstance(sdoc.get("nets"), list) else []
            s_unresolved = sdoc.get("unresolved") if isinstance(sdoc.get("unresolved"), list) else []
            check_count("components", len(s_components), "cross.pipelinerun_selection_counts", "selection.components (%s)" % sel.path)
            check_count("selectionNets", len(s_nets), "cross.pipelinerun_selection_counts", "selection.nets (%s)" % sel.path)
            check_count("selectionUnresolved", len(s_unresolved), "cross.pipelinerun_selection_counts", "selection.unresolved (%s)" % sel.path)

        wiring_clusters_by_id = {}
        if wiring is not None:
            wdoc = wiring.document
            w_clusters = wdoc.get("clusters") if isinstance(wdoc.get("clusters"), list) else []
            w_unresolved = wdoc.get("unresolved") if isinstance(wdoc.get("unresolved"), list) else []
            w_summary = wdoc.get("summary") if isinstance(wdoc.get("summary"), dict) else {}
            check_count("clusters", len(w_clusters), "cross.pipelinerun_wiring_counts", "wiring-plan.clusters (%s)" % wiring.path)
            check_count("wiringUnresolved", len(w_unresolved), "cross.pipelinerun_wiring_counts", "wiring-plan.unresolved (%s)" % wiring.path)
            wired_net_entries = sum(
                len([n for n in (c.get("nets") or []) if isinstance(n, dict)])
                for c in w_clusters
                if isinstance(c, dict)
            )
            check_count("wiredNets", wired_net_entries, "cross.pipelinerun_wiring_counts", "sum(len(cluster.nets)) across wiring-plan.clusters (%s)" % wiring.path)
            claimed_crossings = summary.get("wiringCrossings")
            actual_crossings = w_summary.get("crossings")
            if (
                isinstance(claimed_crossings, int)
                and not isinstance(claimed_crossings, bool)
                and isinstance(actual_crossings, int)
                and not isinstance(actual_crossings, bool)
                and claimed_crossings != actual_crossings
            ):
                result.err(
                    "cross.pipelinerun_wiring_counts",
                    "%s:$.wiringCrossings" % pr.path,
                    "summary wiringCrossings=%d does not match wiring-plan.summary.crossings (%d)"
                    % (claimed_crossings, actual_crossings),
                )
            for cluster in w_clusters:
                if not isinstance(cluster, dict):
                    continue
                cid = cluster.get("id")
                if isinstance(cid, (str, int)) and not isinstance(cid, bool):
                    wiring_clusters_by_id.setdefault(str(cid), cluster)

        if page is not None:
            pdoc = page.document
            p_pages = pdoc.get("pages") if isinstance(pdoc.get("pages"), list) else []
            check_count("pages", len(p_pages), "cross.pipelinerun_page_counts", "page-plan.pages (%s)" % page.path)

        generated = summary.get("generated") if isinstance(summary.get("generated"), list) else []
        for gi, item in enumerate(generated):
            if not isinstance(item, dict):
                continue
            gid = item.get("id")
            gkey = str(gid) if isinstance(gid, (str, int)) and not isinstance(gid, bool) else None
            cluster = wiring_clusters_by_id.get(gkey) if gkey is not None else None
            if wiring is not None and gkey is not None and cluster is None:
                result.err(
                    "cross.pipelinerun_generated_cluster",
                    "%s:$.generated[%d].id" % (pr.path, gi),
                    "generated cluster id '%s' is not a cluster in %s" % (gid, wiring.path),
                )
            spec_report = resolve_ref(item.get("spec"), "lceda-cluster-spec-v1")
            if spec_report is not None and gkey is not None:
                sid = spec_report.document.get("id")
                if str(sid) != gkey:
                    result.err(
                        "cross.pipelinerun_generated_spec",
                        "%s:$.generated[%d].spec" % (pr.path, gi),
                        "generated id '%s' does not match spec id %r in %s"
                        % (gid, sid, spec_report.path),
                    )
            counts = item.get("counts") if isinstance(item.get("counts"), dict) else None
            if counts is None:
                continue
            if spec_report is not None:
                source_doc = spec_report.document
                source_label = spec_report.path
            elif cluster is not None:
                source_doc = cluster
                source_label = wiring.path
            else:
                continue
            src_components = source_doc.get("components") if isinstance(source_doc.get("components"), list) else []
            src_wires = source_doc.get("wires") if isinstance(source_doc.get("wires"), list) else []
            src_flags = source_doc.get("flags") if isinstance(source_doc.get("flags"), list) else []
            src_labels = source_doc.get("labels") if isinstance(source_doc.get("labels"), list) else []
            actual_counts = {
                "components": len(src_components),
                "wireGroups": len(src_wires),
                "segments": sum(
                    len(w.get("segments") or []) for w in src_wires if isinstance(w, dict)
                ),
                "flags": len(src_flags),
                "labels": len(src_labels),
            }
            for key, actual_value in actual_counts.items():
                claimed = counts.get(key)
                if (
                    isinstance(claimed, int)
                    and not isinstance(claimed, bool)
                    and claimed != actual_value
                ):
                    result.warn(
                        "cross.pipelinerun_generated_counts",
                        "%s:$.generated[%d].counts.%s" % (pr.path, gi, key),
                        "generated counts.%s=%d does not match %s (%d)"
                        % (key, claimed, source_label, actual_value),
                    )
        results.append(result)
    return results


def run_cross_checks(reports):
    usable = [
        r for r in reports if r.ok and isinstance(r.document, dict) and r.schema_id in SCHEMA_FILES
    ]
    reqs = [r for r in usable if r.schema_id == "lceda-requirements-v1"]
    sels = [r for r in usable if r.schema_id == "lceda-selection-v1"]
    conns = [r for r in usable if r.schema_id == "lceda-connections-v1"]
    wirings = [r for r in usable if r.schema_id == "lceda-wiring-plan-v1"]
    pages = [r for r in usable if r.schema_id == "lceda-cluster-to-pages-v1"]
    pipelines = [r for r in usable if r.schema_id == "lceda-pipeline-run-v1"]

    results = []
    results.extend(_cross_requirements_selection(reqs, sels))
    results.extend(_cross_connections_selection(conns, sels))
    results.extend(_cross_connections_wiring(conns, wirings))
    results.extend(_cross_selection_wiring(sels, wirings, reqs))
    results.extend(_cross_wiring_page(wirings, pages))
    results.extend(_cross_pipeline_run(pipelines, usable))
    return results


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------

def _expand_inputs(raw_paths, recursive=False):
    """Returns list of (display_path, exception_or_None).

    - plain file: validated as-is
    - directory: ``*.json`` inside; with recursive=True, ``**/*.json`` (sorted, files only)
    - glob pattern (``*``, ``?`` or ``[``): expanded with glob.glob(..., recursive=True),
      files only -- e.g. ``examples/**/*.json``
    Duplicate resolved paths are validated once (first occurrence wins).
    """
    entries = []
    seen = set()

    def add(display, exc=None):
        if exc is None:
            try:
                key = str(Path(display).resolve())
            except OSError:
                key = display
            if key in seen:
                return
            seen.add(key)
        entries.append((display, exc))

    for raw in raw_paths:
        if any(ch in raw for ch in "*?["):
            matches = sorted(_glob.glob(raw, recursive=True))
            files = [match for match in matches if Path(match).is_file()]
            if not files:
                add(raw, FileNotFoundError("pattern matched no files: %s" % raw))
            for match in files:
                add(str(Path(match)), None)
            continue
        path = Path(raw)
        if not path.exists():
            add(raw, FileNotFoundError("file or directory not found: %s" % raw))
        elif path.is_dir():
            children = sorted(path.rglob("*.json") if recursive else path.glob("*.json"))
            children = [child for child in children if child.is_file()]
            if not children:
                add(raw, ValueError("directory contains no *.json files: %s" % raw))
            for child in children:
                add(str(child), None)
        else:
            add(str(path), None)
    return entries


def validate_documents(docs, schema_dir=DEFAULT_SCHEMA_DIR, forced_schema=None, strict=False,
                       cross=True):
    """Validate a list of (display_path, document_or_exception) and return a report dict."""
    validator = SchemaValidator(schema_dir)
    reports = []
    for display, item in docs:
        rep = Report(display)
        reports.append(rep)
        if isinstance(item, Exception):
            rep.err("io", "$", str(item))
            continue
        doc = item
        rep.document = doc
        if not isinstance(doc, dict):
            rep.err(
                "schema.root",
                "$",
                "document root must be a JSON object, got %s" % _json_type(doc),
            )
            continue
        if forced_schema:
            schema_id = forced_schema
        else:
            raw_schema = doc.get("schema")
            if not isinstance(raw_schema, str):
                rep.err(
                    "schema.missing",
                    "$.schema",
                    "missing or non-string 'schema' field; cannot determine document type (known: %s)"
                    % ", ".join(SCHEMA_FILES),
                )
                continue
            if raw_schema not in SCHEMA_FILES:
                rep.err(
                    "schema.unknown",
                    "$.schema",
                    "unknown schema id '%s'; known: %s"
                    % (raw_schema, ", ".join(SCHEMA_FILES)),
                )
                continue
            schema_id = raw_schema
        rep.schema_id = schema_id
        schema_path = validator.schema_path(schema_id)
        try:
            schema = validator.load(schema_path)
        except Exception as exc:
            rep.err("schema.load", "$", "cannot load schema %s: %s" % (schema_path, exc))
            continue
        schema_errors = []
        validator.validate(doc, schema, "$", schema_path, schema_errors)
        rep.errors.extend(schema_errors)
        if not schema_errors:
            checker = SEMANTIC_CHECKS.get(schema_id)
            if checker is not None:
                checker(doc, rep)

    cross_results = run_cross_checks(reports) if cross else []
    return _build_report(reports, cross_results, strict)


def run_validation(paths, schema_dir=DEFAULT_SCHEMA_DIR, forced_schema=None, strict=False,
                   cross=True, recursive=False):
    entries = _expand_inputs(paths, recursive=recursive)
    docs = []
    for display, exc in entries:
        if exc is not None:
            docs.append((display, exc))
            continue
        try:
            docs.append((display, load_json_file(display)))
        except Exception as exc:  # OSError, UnicodeDecodeError, JSONDecodeError, ValueError
            docs.append((display, exc))
    return validate_documents(
        docs, schema_dir=schema_dir, forced_schema=forced_schema, strict=strict, cross=cross
    )


def _build_report(reports, cross_results, strict):
    files = []
    for rep in reports:
        ok = rep.ok and (not strict or not rep.warnings)
        files.append(
            {
                "path": rep.path,
                "schema": rep.schema_id,
                "ok": ok,
                "errors": rep.errors,
                "warnings": rep.warnings,
            }
        )
    cross_list = []
    for result in cross_results:
        ok = result.ok and (not strict or not result.warnings)
        cross_list.append(
            {
                "name": result.name,
                "detail": result.detail,
                "ok": ok,
                "errors": result.errors,
                "warnings": result.warnings,
            }
        )
    errors = sum(len(f["errors"]) for f in files) + sum(len(c["errors"]) for c in cross_list)
    warnings = sum(len(f["warnings"]) for f in files) + sum(len(c["warnings"]) for c in cross_list)
    passed = sum(1 for f in files if f["ok"])
    overall_ok = errors == 0 and (not strict or warnings == 0)
    return {
        "ok": overall_ok,
        "strict": strict,
        "files": files,
        "crossChecks": cross_list,
        "summary": {
            "files": len(files),
            "passed": passed,
            "failed": len(files) - passed,
            "errors": errors,
            "warnings": warnings,
        },
    }


def _print_issue(prefix, item):
    print(
        "  %-5s [%s] %s: %s"
        % (prefix, item["rule"], item["path"], item["message"])
    )


def print_human_report(report):
    for entry in report["files"]:
        status = "PASS" if entry["ok"] else "FAIL"
        print(
            "%s %s  [%s]  (%d error(s), %d warning(s))"
            % (
                status,
                entry["path"],
                entry["schema"] or "unknown-schema",
                len(entry["errors"]),
                len(entry["warnings"]),
            )
        )
        for item in entry["errors"]:
            _print_issue("ERROR", item)
        for item in entry["warnings"]:
            _print_issue("WARN", item)
    for cross in report["crossChecks"]:
        status = "PASS" if cross["ok"] else "FAIL"
        detail = (" -- " + cross["detail"]) if cross["detail"] else ""
        print("%s cross %s%s" % (status, cross["name"], detail))
        for item in cross["errors"]:
            _print_issue("ERROR", item)
        for item in cross["warnings"]:
            _print_issue("WARN", item)
    summary = report["summary"]
    print(
        "Summary: %d file(s), %d passed, %d failed; %d error(s), %d warning(s)%s"
        % (
            summary["files"],
            summary["passed"],
            summary["failed"],
            summary["errors"],
            summary["warnings"],
            " (strict: warnings fail)" if report["strict"] else "",
        )
    )


def _resolve_forced_schema(value, schema_dir):
    if value in SCHEMA_FILES:
        return value
    if value.lower() in SHORT_NAMES:
        return SHORT_NAMES[value.lower()]
    path = Path(value)
    if path.exists():
        try:
            schema_doc = load_json_file(path)
            schema_id = (
                schema_doc.get("properties", {}).get("schema", {}).get("const")
                if isinstance(schema_doc, dict)
                else None
            )
        except Exception:
            schema_id = None
        if schema_id in SCHEMA_FILES and path.resolve() == (
            Path(schema_dir) / SCHEMA_FILES[schema_id]
        ).resolve():
            return schema_id
    raise ValueError(
        "unknown --schema %r; use one of %s (or short names: %s)"
        % (value, ", ".join(SCHEMA_FILES), ", ".join(sorted(SHORT_NAMES)))
    )


def build_parser():
    parser = argparse.ArgumentParser(
        prog="schema_validate.py",
        description=(
            "Validate LCEDA-Pro generic schematic pipeline documents against schemas/*.schema.json "
            "(pure Python standard library). Exit 0 = pass, 1 = validation error, 2 = usage error."
        ),
    )
    parser.add_argument(
        "paths",
        nargs="*",
        help="JSON document(s), directory/directories containing *.json (non-recursive unless "
        "--recursive), or glob patterns such as 'examples/**/*.json' (expanded recursively). "
        "Pass related requirements/selection/wiring-plan/page-plan together to enable cross-file checks.",
    )
    parser.add_argument(
        "--recursive",
        "-r",
        action="store_true",
        help="expand directory arguments recursively (**/*.json); glob patterns are always recursive",
    )
    parser.add_argument(
        "--schema",
        "-s",
        metavar="ID|SHORT",
        help="force one schema for all inputs (e.g. requirements, selection, connections, cluster-spec, "
        "wiring-plan, page-plan, pipeline-run). "
        "By default the document's own 'schema' field selects the schema.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="treat warnings as failures (exit 1 when any warning is present)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="emit a machine-readable JSON report on stdout",
    )
    parser.add_argument(
        "--no-cross",
        action="store_true",
        help="skip cross-file checks (validate each document on its own)",
    )
    parser.add_argument(
        "--schema-dir",
        metavar="DIR",
        default=None,
        help="directory containing *.schema.json (default: <repo>/schemas)",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="list known schema ids and exit",
    )
    return parser


def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
    parser = build_parser()
    args = parser.parse_args(argv)

    schema_dir = Path(args.schema_dir).resolve() if args.schema_dir else DEFAULT_SCHEMA_DIR
    if args.list:
        print("Known schema ids (schema file in %s):" % schema_dir)
        for schema_id, filename in SCHEMA_FILES.items():
            print("  %-28s %s" % (schema_id, filename))
        return 0
    if not args.paths:
        parser.error("no input paths given (use --list to see known schema ids)")

    forced_schema = None
    if args.schema:
        try:
            forced_schema = _resolve_forced_schema(args.schema, schema_dir)
        except ValueError as exc:
            parser.error(str(exc))

    report = run_validation(
        args.paths,
        schema_dir=schema_dir,
        forced_schema=forced_schema,
        strict=args.strict,
        cross=not args.no_cross,
        recursive=args.recursive,
    )
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print_human_report(report)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
