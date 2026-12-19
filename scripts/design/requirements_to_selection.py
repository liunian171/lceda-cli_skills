#!/usr/bin/env python3
"""Requirements -> selection stage for the generic hardware schematic pipeline.

Contract
--------
Input : requirements JSON, ``schema == "lceda-requirements-v1"``::

    {
      "schema": "lceda-requirements-v1",
      "id": "...", "title": "...", "text": "...",
      "power": {"input": "...", "rails": [{"name": "+5V", "voltage": 5.0}, ...]},
      "functions": [{"id": "...", "kind": "...", "qty": 1, "params": {...}}, ...],
      "interfaces": [...],
      "constraints": {...} | [...],
      "connections": [{"name": "NET", "members": ["U1.4", ...]}, ...]   # optional
    }

Output: selection JSON, ``schema == "lceda-selection-v1"``::

    {
      "schema": "lceda-selection-v1",
      "id": "sel-...", "requirementsId": "...", "title": "...",
      "catalog": {"schema", "version", "path", "partCount", "sha256"},
      "components": [{ref, partKey, lcsc, mpn, name, value, role, reason,
                      confidence, source, functionId, functionKind, package,
                      footprint, symbol, libraryUuid, symbolUuid, bbox, pins, tags}, ...],
      "bom": [{ref, partKey, lcsc, name, qty, role, reason}, ...],
      "nets": [{"name": "NET", "members": ["U1.4", ...]}, ...],
      "unresolved": [{functionId?, kind?, qty?, reason, detail}, ...],
      "assumptions": ["...", ...],
      "summary": {...}
    }

The stage is deterministic: the same requirements + catalog produce
byte-identical JSON (no timestamps, no randomness, no absolute paths unless the
catalog lives outside the repository).

It never invents LCSC numbers or part names.  Every part comes from
``scripts/design/catalog/parts.json``, which is extracted from existing UNO R3
repository evidence (design/uno-probeD.json, design/uno-plan.json,
design/uno-comp-props.json, design/uno-cluster-plan.json).  When a requirement
cannot be matched (unsupported kind, unknown parameter value, unknown LCSC,
missing footprint evidence, ...) the function is never dropped silently: an
entry is added to ``unresolved[]``.

Supported function kinds
------------------------
``usb_c_connector``, ``usb_uart_bridge``, ``mcu``, ``ldo``, ``decoupling``,
``status_led``, ``reset_button``, ``crystal``, ``crystal_load_caps``,
``usb_cc_resistors``, ``usb_series_resistors``, ``reset_pullup``,
``led_resistor``, ``diode``, ``header``.

Recipes (kind + params -> catalog part)
---------------------------------------
* ``usb_c_connector``      params.connector = USB-C / Type-C -> TYPEC (optional params.pins=16)
* ``usb_uart_bridge``      params.interface = USB-UART -> U_USB
* ``mcu``                  params.family = ATmega328P (or full part name) -> U_MCU
* ``ldo``                  params.voltage = 3.3V -> U_LDO; 5.0V has no catalog part -> unresolved
* ``decoupling``           params.value = 100nF -> C_100N; 10uF -> C_10U
* ``status_led``           params.color = green -> LED_G; yellow -> LED_Y
* ``reset_button``         (no discriminating params) -> SW
* ``crystal``              params.frequency = 16MHz -> XTAL
* ``crystal_load_caps``    params.value = 22pF -> C_22P
* ``usb_cc_resistors``     params.value = 5.1k -> R_5K1
* ``usb_series_resistors`` params.value = 22 (22Ω) -> R_22R
* ``reset_pullup``         params.value = 10k -> R_10K
* ``led_resistor``         params.value = 1k -> R_1K
* ``diode``                params.part = SS14 -> D_SS14 (no params -> default D_SS14)
* ``header``               params.pins/positions (+ params.rows or params.layout "2x3")
                            -> HDR_6 / HDR_8 / HDR_10 / HDR_2X3

Any recipe also accepts an explicit catalog hint (``params.partKey``,
``params.lcsc``, or ``params.part``/``chip``/``model``/``mpn`` matching a
catalog name/manufacturerPart/attributes.part).  Hints are strict: an unknown
LCSC or part name becomes ``unresolved[]``; it is never echoed into the
selection or silently replaced with a different part.

Reference designators are allocated deterministically in ``functions`` order
using the catalog ``refPrefix`` (J, U, R, C, LED, SW, Y, D), skipping
``constraints.reservedRefs`` and any already-used ref.  Optional
``params.ref`` / ``params.refs`` hints are honoured when they match the prefix
and are free; otherwise the next free ref is allocated and an assumption notes
the adjustment.

CLI
---
::

    python scripts/design/requirements_to_selection.py \
        --input examples/requirements/uno-like.json \
        --out examples/selection/uno-like.selection.json \
        [--catalog scripts/design/catalog/parts.json]

Importable API: ``load_catalog``, ``load_requirements``, ``validate_catalog``,
``validate_requirements``, ``build_selection``, ``selection_from_files``,
``write_selection``, ``main``.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple

REQUIREMENTS_SCHEMA = "lceda-requirements-v1"
SELECTION_SCHEMA = "lceda-selection-v1"
CATALOG_SCHEMA = "lceda-parts-catalog-v1"

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parents[1]
DEFAULT_CATALOG = SCRIPT_DIR / "catalog" / "parts.json"

__all__ = [
    "REQUIREMENTS_SCHEMA",
    "SELECTION_SCHEMA",
    "CATALOG_SCHEMA",
    "DEFAULT_CATALOG",
    "SelectionError",
    "CatalogError",
    "RequirementsError",
    "KIND_RECIPES",
    "load_catalog",
    "load_requirements",
    "validate_catalog",
    "validate_requirements",
    "build_selection",
    "selection_from_files",
    "write_selection",
    "main",
]


class SelectionError(ValueError):
    """Base error for the requirements -> selection stage."""


class CatalogError(SelectionError):
    """Raised when the parts catalog is missing or malformed."""


class RequirementsError(SelectionError):
    """Raised when the requirements document is missing or malformed."""


# ---------------------------------------------------------------------------
# Value normalisation
# ---------------------------------------------------------------------------


def _strip(value: Any) -> str:
    return str(value).strip()


def normalize_token(value: Any) -> Optional[str]:
    """Lower-case alphanumeric token (``USB-C`` -> ``usbc``)."""
    if value is None:
        return None
    token = re.sub(r"[^a-z0-9]+", "", _strip(value).lower())
    return token or None


def normalize_capacitance(value: Any) -> Optional[float]:
    """Return capacitance in farads, or None if the value cannot be parsed."""
    if value is None or isinstance(value, bool):
        return None
    text = _strip(value).lower().replace(" ", "")
    text = text.replace("µ", "u").replace("μ", "u")
    match = re.fullmatch(r"(\d+(?:\.\d+)?)([pnu])?f?", text)
    if not match:
        return None
    number = float(match.group(1))
    unit = match.group(2) or ""
    if unit == "":
        # A bare number is ambiguous (farads?); only accept it with an explicit unit.
        return None
    scale = {"p": 1e-12, "n": 1e-9, "u": 1e-6}[unit]
    return number * scale


def normalize_resistance(value: Any) -> Optional[float]:
    """Return resistance in ohms, accepting ``5.1k``, ``5k1``, ``22R``, ``22Ω``."""
    if value is None or isinstance(value, bool):
        return None
    text = _strip(value).lower().replace(" ", "")
    text = text.replace("Ω", "").replace("ω", "")
    text = text.replace("ohms", "").replace("ohm", "")
    match = re.fullmatch(r"(\d+(?:\.\d+)?)([rkm]?)(\d*)", text)
    if not match:
        return None
    base, unit, frac = match.groups()
    if frac:
        if not unit or "." in base:
            return None
        number = float(base + "." + frac)
    else:
        number = float(base)
    scale = {"": 1.0, "r": 1.0, "k": 1e3, "m": 1e6}[unit]
    return number * scale


def normalize_voltage(value: Any) -> Optional[float]:
    """Return voltage in volts, accepting ``3.3V``, ``3V3``, ``+3V3``, ``5.0``."""
    if value is None or isinstance(value, bool):
        return None
    text = _strip(value).upper().replace(" ", "")
    if text.startswith("+"):
        text = text[1:]
    if text.endswith("V"):
        text = text[:-1]
    match = re.fullmatch(r"(\d+)V(\d+)", text)
    if match:
        return float(match.group(1) + "." + match.group(2))
    if re.fullmatch(r"\d+(?:\.\d+)?", text):
        return float(text)
    return None


def normalize_frequency(value: Any) -> Optional[float]:
    """Return frequency in hertz, accepting ``16MHz``, ``16M``, ``16000000``."""
    if value is None or isinstance(value, bool):
        return None
    text = _strip(value).lower().replace(" ", "")
    text = text.replace("hertz", "").replace("hz", "")
    match = re.fullmatch(r"(\d+(?:\.\d+)?)([kmg]?)", text)
    if not match:
        return None
    number = float(match.group(1))
    scale = {"": 1.0, "k": 1e3, "m": 1e6, "g": 1e9}[match.group(2)]
    return number * scale


def normalize_color(value: Any) -> Optional[str]:
    token = normalize_token(value)
    aliases = {"green": "green", "g": "green", "yellow": "yellow", "y": "yellow"}
    if token is None:
        return None
    return aliases.get(token, token)


def normalize_connector(value: Any) -> Optional[str]:
    token = normalize_token(value)
    aliases = {
        "usbc": "usbc",
        "typec": "usbc",
        "usbctype": "usbc",
        "usbtypecconnector": "usbc",
    }
    if token is None:
        return None
    return aliases.get(token, token)


def normalize_interface(value: Any) -> Optional[str]:
    token = normalize_token(value)
    aliases = {"uart": "usbuart", "usb": "usbuart", "usbuart": "usbuart"}
    if token is None:
        return None
    return aliases.get(token, token)


def normalize_int(value: Any) -> Optional[int]:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str) and re.fullmatch(r"\s*[0-9]+\s*", value):
        return int(value)
    return None


def normalize_layout(value: Any) -> Optional[Dict[str, int]]:
    """Parse ``2x3`` / ``2×3`` / ``2 by 3`` into rows/cols/positions."""
    if value is None:
        return None
    text = _strip(value).lower().replace("×", "x").replace(" ", "")
    match = re.fullmatch(r"(\d+)x(\d+)", text)
    if not match:
        return None
    rows, cols = int(match.group(1)), int(match.group(2))
    if rows < 1 or cols < 1:
        return None
    return {"rows": rows, "cols": cols, "positions": rows * cols}


# ---------------------------------------------------------------------------
# Recipe table (function kind -> catalog part)
# ---------------------------------------------------------------------------

KIND_RECIPES: Dict[str, Dict[str, Any]] = {
    "usb_c_connector": {
        "mode": "attr",
        "attr": "connector",
        "params": ("connector", "standard", "type"),
        "normalize": normalize_connector,
        "label": "connector type",
        "required": False,
        "defaultPart": "TYPEC",
        "desc": "USB-C receptacle",
        "checks": [
            {"params": ("pins", "positions", "pinCount"), "normalize": normalize_int, "target": "pinCount"},
        ],
    },
    "usb_uart_bridge": {
        "mode": "attr",
        "attr": "interface",
        "params": ("interface", "bridge"),
        "normalize": normalize_interface,
        "label": "interface",
        "required": False,
        "defaultPart": "U_USB",
        "desc": "USB-UART bridge",
    },
    "mcu": {
        "mode": "attr",
        "attr": "family",
        "params": ("family", "arch", "architecture"),
        "normalize": normalize_token,
        "label": "MCU family",
        "required": False,
        "defaultPart": "U_MCU",
        "desc": "microcontroller",
    },
    "ldo": {
        "mode": "attr",
        "attr": "outputVoltage",
        "params": ("voltage", "outputVoltage", "vout"),
        "normalize": normalize_voltage,
        "label": "output voltage",
        "required": True,
        "desc": "LDO regulator",
    },
    "decoupling": {
        "mode": "attr",
        "attr": "capacitance",
        "params": ("value", "capacitance", "cap"),
        "normalize": normalize_capacitance,
        "label": "capacitance",
        "required": True,
        "desc": "decoupling capacitor",
    },
    "status_led": {
        "mode": "attr",
        "attr": "color",
        "params": ("color",),
        "normalize": normalize_color,
        "label": "color",
        "required": True,
        "desc": "status LED",
    },
    "reset_button": {
        "mode": "default",
        "defaultPart": "SW",
        "desc": "reset button",
    },
    "crystal": {
        "mode": "attr",
        "attr": "frequency",
        "params": ("frequency", "freq"),
        "normalize": normalize_frequency,
        "label": "frequency",
        "required": True,
        "desc": "crystal",
    },
    "crystal_load_caps": {
        "mode": "attr",
        "attr": "capacitance",
        "params": ("value", "capacitance", "cap"),
        "normalize": normalize_capacitance,
        "label": "capacitance",
        "required": True,
        "desc": "crystal load capacitor",
    },
    "usb_cc_resistors": {
        "mode": "attr",
        "attr": "resistance",
        "params": ("value", "resistance"),
        "normalize": normalize_resistance,
        "label": "resistance",
        "required": True,
        "desc": "USB-C CC pull-down resistor",
    },
    "usb_series_resistors": {
        "mode": "attr",
        "attr": "resistance",
        "params": ("value", "resistance"),
        "normalize": normalize_resistance,
        "label": "resistance",
        "required": True,
        "desc": "USB series resistor",
    },
    "reset_pullup": {
        "mode": "attr",
        "attr": "resistance",
        "params": ("value", "resistance"),
        "normalize": normalize_resistance,
        "label": "resistance",
        "required": True,
        "desc": "reset pull-up resistor",
    },
    "led_resistor": {
        "mode": "attr",
        "attr": "resistance",
        "params": ("value", "resistance"),
        "normalize": normalize_resistance,
        "label": "resistance",
        "required": True,
        "desc": "LED current-limit resistor",
    },
    "diode": {
        "mode": "attr",
        "attr": "part",
        "params": ("part", "diode", "model"),
        "normalize": normalize_token,
        "label": "part",
        "required": False,
        "defaultPart": "D_SS14",
        "desc": "diode",
    },
    "header": {
        "mode": "header",
        "desc": "pin header",
    },
}


# ---------------------------------------------------------------------------
# Small result types
# ---------------------------------------------------------------------------


@dataclass
class Resolved:
    part: Dict[str, Any]
    reason: str
    confidence: float = 1.0


@dataclass
class Unresolved:
    reason: str
    detail: str


# ---------------------------------------------------------------------------
# Catalog / requirements loading + validation
# ---------------------------------------------------------------------------


def validate_catalog(catalog: Any) -> Dict[str, Any]:
    if not isinstance(catalog, dict):
        raise CatalogError("catalog must be a JSON object")
    if catalog.get("schema") != CATALOG_SCHEMA:
        raise CatalogError(
            f"catalog.schema must be {CATALOG_SCHEMA!r}, got {catalog.get('schema')!r}"
        )
    parts = catalog.get("parts")
    if not isinstance(parts, dict) or not parts:
        raise CatalogError("catalog.parts must be a non-empty object keyed by partKey")
    seen_lcsc: Dict[str, str] = {}
    for key, part in parts.items():
        if not isinstance(part, dict):
            raise CatalogError(f"catalog part {key!r} must be an object")
        for field in ("partKey", "lcsc", "name", "role", "refPrefix", "functions", "pins", "bbox", "source"):
            if field not in part:
                raise CatalogError(f"catalog part {key!r} is missing required field {field!r}")
        if part["partKey"] != key:
            raise CatalogError(
                f"catalog part key {key!r} does not match partKey {part['partKey']!r}"
            )
        lcsc = str(part["lcsc"])
        if not re.fullmatch(r"C[0-9]+", lcsc):
            raise CatalogError(f"catalog part {key!r} has an invalid LCSC number {lcsc!r}")
        if lcsc in seen_lcsc:
            raise CatalogError(
                f"duplicate LCSC number {lcsc!r} in catalog parts {seen_lcsc[lcsc]!r} and {key!r}"
            )
        seen_lcsc[lcsc] = key
        if not isinstance(part["refPrefix"], str) or not re.fullmatch(r"[A-Z]+", part["refPrefix"]):
            raise CatalogError(f"catalog part {key!r} has an invalid refPrefix {part['refPrefix']!r}")
        if not isinstance(part["functions"], list) or not part["functions"]:
            raise CatalogError(f"catalog part {key!r} must declare at least one function kind")
        if not isinstance(part["pins"], list) or not part["pins"]:
            raise CatalogError(f"catalog part {key!r} must declare at least one pin")
        for pin in part["pins"]:
            if not isinstance(pin, dict) or "n" not in pin or "x" not in pin or "y" not in pin:
                raise CatalogError(f"catalog part {key!r} has a malformed pin {pin!r}")
            if not isinstance(pin["x"], (int, float)) or not isinstance(pin["y"], (int, float)):
                raise CatalogError(f"catalog part {key!r} pin {pin['n']!r} has non-numeric x/y")
        if not isinstance(part["bbox"], dict) or not all(k in part["bbox"] for k in ("minX", "minY", "maxX", "maxY")):
            raise CatalogError(f"catalog part {key!r} has a malformed bbox")
    return catalog


def load_catalog(path: Any = DEFAULT_CATALOG) -> Dict[str, Any]:
    catalog_path = Path(path)
    try:
        raw = catalog_path.read_bytes()
    except OSError as exc:
        raise CatalogError(f"cannot read catalog {catalog_path}: {exc}") from exc
    try:
        catalog = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise CatalogError(f"catalog {catalog_path} is not valid UTF-8 JSON: {exc}") from exc
    return validate_catalog(catalog)


def validate_requirements(requirements: Any) -> Dict[str, Any]:
    if not isinstance(requirements, dict):
        raise RequirementsError("requirements must be a JSON object")
    schema = requirements.get("schema")
    if schema != REQUIREMENTS_SCHEMA:
        raise RequirementsError(
            f"requirements.schema must be {REQUIREMENTS_SCHEMA!r}, got {schema!r}"
        )
    for field in ("id", "title"):
        value = requirements.get(field)
        if not isinstance(value, str) or not value.strip():
            raise RequirementsError(f"requirements.{field} must be a non-empty string")
    text = requirements.get("text")
    if not isinstance(text, str) or not text.strip():
        raise RequirementsError("requirements.text must be a non-empty string")
    power = requirements.get("power")
    if not isinstance(power, dict):
        raise RequirementsError("requirements.power must be an object")
    rails = power.get("rails")
    if not isinstance(rails, list) or not rails:
        raise RequirementsError("requirements.power.rails must be a non-empty list")
    for index, rail in enumerate(rails):
        if not isinstance(rail, dict):
            raise RequirementsError(f"requirements.power.rails[{index}] must be an object")
        if not isinstance(rail.get("name"), str) or not rail["name"].strip():
            raise RequirementsError(f"requirements.power.rails[{index}].name must be a non-empty string")
        if not isinstance(rail.get("voltage"), (int, float)) or isinstance(rail.get("voltage"), bool):
            raise RequirementsError(f"requirements.power.rails[{index}].voltage must be a number")
    functions = requirements.get("functions")
    if not isinstance(functions, list) or not functions:
        raise RequirementsError("requirements.functions must be a non-empty list")
    seen_ids = set()
    for index, fn in enumerate(functions):
        if not isinstance(fn, dict):
            raise RequirementsError(f"requirements.functions[{index}] must be an object")
        for key in ("id", "kind", "qty", "params"):
            if key not in fn:
                raise RequirementsError(
                    f"requirements.functions[{index}] is missing required key {key!r}"
                )
        fn_id = fn["id"]
        if not isinstance(fn_id, str) or not fn_id.strip():
            raise RequirementsError(f"requirements.functions[{index}].id must be a non-empty string")
        if fn_id in seen_ids:
            raise RequirementsError(f"duplicate function id {fn_id!r}")
        seen_ids.add(fn_id)
        if not isinstance(fn["kind"], str) or not fn["kind"].strip():
            raise RequirementsError(f"requirements.functions[{index}].kind must be a non-empty string")
        if not isinstance(fn["params"], dict):
            raise RequirementsError(f"requirements.functions[{index}].params must be an object")
    if not isinstance(requirements.get("interfaces"), list):
        raise RequirementsError("requirements.interfaces must be a list")
    if "constraints" not in requirements:
        raise RequirementsError("requirements.constraints is required")
    if not isinstance(requirements["constraints"], (dict, list)):
        raise RequirementsError("requirements.constraints must be an object or a list")
    connections = requirements.get("connections")
    if connections is not None and not isinstance(connections, (list, dict)):
        raise RequirementsError("requirements.connections must be a list of {name, members} or an object")
    return requirements


def load_requirements(path: Any) -> Dict[str, Any]:
    requirements_path = Path(path)
    try:
        raw = requirements_path.read_bytes()
    except OSError as exc:
        raise RequirementsError(f"cannot read requirements {requirements_path}: {exc}") from exc
    try:
        requirements = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RequirementsError(
            f"requirements {requirements_path} is not valid UTF-8 JSON: {exc}"
        ) from exc
    return validate_requirements(requirements)


# ---------------------------------------------------------------------------
# Recipe resolution
# ---------------------------------------------------------------------------

_HINT_KEYS = ("partKey", "lcsc", "part", "chip", "model", "mpn")


def _first_param(params: Dict[str, Any], names: Sequence[str]) -> Tuple[Optional[str], Any]:
    for name in names:
        if name in params and params[name] is not None and params[name] != "":
            return name, params[name]
    return None, None


def _describe_available(catalog: Dict[str, Any], kind: str, attr: Optional[str] = None) -> str:
    entries: List[str] = []
    for part in sorted(catalog["parts"].values(), key=lambda p: p["partKey"]):
        if kind not in part.get("functions", []):
            continue
        if attr and attr in part.get("attributes", {}):
            entries.append(f"{part['partKey']} ({attr}={part['attributes'][attr]})")
        else:
            entries.append(part["partKey"])
    return ", ".join(entries) if entries else "none"


def _part_matches_attr(
    part: Dict[str, Any], attr: str, normalized: Any, normalizer: Callable[[Any], Any]
) -> bool:
    candidates: List[Any] = []
    attributes = part.get("attributes", {}) or {}
    if attr in attributes:
        candidates.append(attributes[attr])
    if "part" in attributes:
        candidates.append(attributes["part"])
    candidates.append(part.get("name"))
    for candidate in candidates:
        if candidate is None:
            continue
        value = normalizer(candidate)
        if value is None:
            continue
        if isinstance(normalized, float) and isinstance(value, (int, float)):
            if math.isclose(float(value), float(normalized), rel_tol=1e-9, abs_tol=1e-15):
                return True
        elif value == normalized:
            return True
    return False


def _explicit_lookup(
    params: Dict[str, Any], catalog: Dict[str, Any], kind: str
) -> Tuple[Optional[Dict[str, Any]], Optional[Unresolved], Optional[str]]:
    """Resolve an explicit catalog hint.  Returns (part, error, how)."""
    raw_key = params.get("partKey")
    if raw_key is not None and str(raw_key).strip() != "":
        key = str(raw_key).strip()
        part = catalog["parts"].get(key)
        if part is None:
            return None, Unresolved(
                "unknown_part",
                f"params.partKey={key!r} is not in the catalog; no substitution was made.",
            ), None
        if kind not in part.get("functions", []):
            return None, Unresolved(
                "incompatible_part",
                f"params.partKey={key!r} matches catalog part {key!r} but that part does not "
                f"declare function kind {kind!r} (declared: {', '.join(part.get('functions', []))}).",
            ), None
        return part, None, f"params.partKey={key!r}"

    raw_lcsc = params.get("lcsc")
    if raw_lcsc is not None and str(raw_lcsc).strip() != "":
        lcsc = str(raw_lcsc).strip().upper()
        for part in catalog["parts"].values():
            if str(part["lcsc"]).upper() == lcsc:
                if kind not in part.get("functions", []):
                    return None, Unresolved(
                        "incompatible_part",
                        f"params.lcsc={lcsc!r} matches catalog part {part['partKey']!r} but that part "
                        f"does not declare function kind {kind!r}.",
                    ), None
                return part, None, f"params.lcsc={lcsc!r}"
        return None, Unresolved(
            "unknown_lcsc",
            f"params.lcsc={lcsc!r} is not in the catalog; no LCSC number is invented or echoed into "
            "components/bom.",
        ), None

    for key in ("part", "chip", "model", "mpn"):
        raw = params.get(key)
        if raw is None or str(raw).strip() == "":
            continue
        raw_text = str(raw).strip()
        token = normalize_token(raw_text)
        matches: List[Dict[str, Any]] = []
        for part in catalog["parts"].values():
            names = [
                part.get("name"),
                part.get("manufacturerPart"),
                part.get("partKey"),
                (part.get("attributes") or {}).get("part"),
            ]
            if any(name is not None and normalize_token(name) == token for name in names):
                matches.append(part)
        if not matches:
            return None, Unresolved(
                "unknown_part",
                f"params.{key}={raw_text!r} does not match any catalog part (name, manufacturerPart, "
                "partKey or attributes.part); no substitution was made.",
            ), None
        compatible = [p for p in matches if kind in p.get("functions", [])]
        if not compatible:
            return None, Unresolved(
                "incompatible_part",
                f"params.{key}={raw_text!r} matches catalog part(s) "
                f"{', '.join(sorted(p['partKey'] for p in matches))} but none declares function kind "
                f"{kind!r}.",
            ), None
        part = sorted(compatible, key=lambda p: p["partKey"])[0]
        return part, None, f"params.{key}={raw_text!r}"
    return None, None, None


def _apply_checks(recipe: Dict[str, Any], part: Dict[str, Any], params: Dict[str, Any]) -> Optional[Unresolved]:
    for check in recipe.get("checks", []):
        key, raw = _first_param(params, check["params"])
        if raw is None:
            continue
        normalized = check["normalize"](raw)
        target_name = check["target"]
        target = (part.get("attributes") or {}).get(target_name, part.get(target_name))
        if normalized is None or target is None or normalized != target:
            return Unresolved(
                "no_matching_part",
                f"{part['partKey']} does not satisfy params.{key}={raw!r} "
                f"(catalog {target_name}={target!r}).",
            )
    return None


def _resolve_header(params: Dict[str, Any], catalog: Dict[str, Any]) -> Any:
    layout_key, raw_layout = _first_param(params, ("layout", "arrangement"))
    pins_key, raw_pins = _first_param(params, ("pins", "positions", "pinCount", "count"))
    rows_key, raw_rows = _first_param(params, ("rows",))

    layout: Optional[Dict[str, int]] = None
    if raw_layout is not None:
        layout = normalize_layout(raw_layout)
        if layout is None:
            return Unresolved(
                "invalid_param",
                f"cannot interpret params.{layout_key}={raw_layout!r}; expected a layout such as '2x3'.",
            )
    positions: Optional[int] = None
    rows: Optional[int] = None
    if layout is not None:
        positions = layout["positions"]
        rows = layout["rows"]
    if raw_pins is not None:
        parsed = normalize_int(raw_pins)
        if parsed is None or parsed < 1:
            return Unresolved(
                "invalid_param",
                f"cannot interpret params.{pins_key}={raw_pins!r}; expected a positive integer.",
            )
        if positions is not None and parsed != positions:
            return Unresolved(
                "invalid_param",
                f"params.{pins_key}={parsed} conflicts with layout {raw_layout!r} ({positions} pins).",
            )
        positions = parsed
    if raw_rows is not None:
        parsed_rows = normalize_int(raw_rows)
        if parsed_rows is None or parsed_rows < 1:
            return Unresolved(
                "invalid_param",
                f"cannot interpret params.{rows_key}={raw_rows!r}; expected a positive integer.",
            )
        if rows is not None and parsed_rows != rows:
            return Unresolved(
                "invalid_param",
                f"params.{rows_key}={parsed_rows} conflicts with layout/pins ({rows} row(s)).",
            )
        rows = parsed_rows
    if positions is None:
        return Unresolved(
            "missing_param",
            "header requires params.pins (or params.layout such as '2x3'); no header was selected.",
        )

    candidates = [
        part
        for part in sorted(catalog["parts"].values(), key=lambda p: p["partKey"])
        if "header" in part.get("functions", [])
    ]
    matched = []
    for part in candidates:
        attributes = part.get("attributes") or {}
        if attributes.get("positions") != positions:
            continue
        if rows is not None and attributes.get("rows") != rows:
            continue
        matched.append(part)
    if not matched:
        available = _describe_available(catalog, "header")
        return Unresolved(
            "no_matching_part",
            f"no catalog header with pins={positions}"
            + (f", rows={rows}" if rows is not None else "")
            + f"; available: {available}",
        )
    if len(matched) > 1:
        options = ", ".join(
            f"{p['partKey']} (positions={(p.get('attributes') or {}).get('positions')}, "
            f"rows={(p.get('attributes') or {}).get('rows')})"
            for p in matched
        )
        return Unresolved(
            "ambiguous_match",
            f"header pins={positions}"
            + (f", rows={rows}" if rows is not None else "")
            + f" matches multiple catalog parts: {options}; add params.rows or params.layout.",
        )
    part = matched[0]
    layout_desc = f"{positions} pins"
    attributes = part.get("attributes") or {}
    if attributes.get("layout"):
        layout_desc = f"{attributes['layout']} ({positions} pins, {attributes.get('rows')} rows)"
    elif attributes.get("rows") == 1:
        layout_desc = f"{positions} pins, single row"
    reason = (
        f"pin header with {layout_desc} -> catalog match {part['partKey']} "
        f"({part['name']}, LCSC {part['lcsc']})."
    )
    return Resolved(part, reason, confidence=1.0)


def _resolve_attr(
    kind: str, recipe: Dict[str, Any], params: Dict[str, Any], catalog: Dict[str, Any]
) -> Any:
    key, raw = _first_param(params, recipe["params"])
    if raw is None:
        default_key = recipe.get("defaultPart")
        if default_key:
            part = catalog["parts"].get(default_key)
            if part is None:
                return Unresolved(
                    "catalog_incomplete",
                    f"default part {default_key!r} for kind {kind!r} is missing from the catalog.",
                )
            reason = (
                f"{recipe['desc']} (no discriminating parameter given) -> default catalog part "
                f"{part['partKey']} ({part['name']}, LCSC {part['lcsc']})."
            )
            return Resolved(part, reason, confidence=0.9)
        return Unresolved(
            "missing_param",
            f"function kind {kind!r} requires params.{recipe['params'][0]} ({recipe['label']}); "
            "function was not silently dropped.",
        )

    normalizer = recipe["normalize"]
    normalized = normalizer(raw)
    if normalized is None:
        return Unresolved(
            "invalid_param",
            f"cannot interpret {recipe['label']} {raw!r} (params.{key}) for function kind {kind!r}.",
        )

    matches = []
    for part in sorted(catalog["parts"].values(), key=lambda p: p["partKey"]):
        if kind not in part.get("functions", []):
            continue
        if _part_matches_attr(part, recipe["attr"], normalized, normalizer):
            matches.append(part)
    if not matches:
        available = _describe_available(catalog, kind, recipe["attr"])
        return Unresolved(
            "no_matching_part",
            f"no catalog part for kind {kind!r} with {recipe['label']}={raw!r} "
            f"(params.{key}); available: {available}.",
        )
    if len(matches) > 1:
        options = ", ".join(p["partKey"] for p in matches)
        return Unresolved(
            "ambiguous_match",
            f"{recipe['label']}={raw!r} matches multiple catalog parts for kind {kind!r}: {options}.",
        )
    part = matches[0]
    reason = (
        f"{recipe['desc']} with {recipe['label']} {raw} -> catalog match {part['partKey']} "
        f"({part['name']}, LCSC {part['lcsc']})."
    )
    return Resolved(part, reason, confidence=1.0)


def resolve_function(fn: Dict[str, Any], catalog: Dict[str, Any]) -> Any:
    """Resolve one requirement function to a catalog part or an Unresolved entry."""
    kind = str(fn.get("kind", "")).strip()
    params = fn.get("params") or {}
    if not isinstance(params, dict):
        return Unresolved("invalid_params", "function params must be an object; function was not dropped silently.")
    recipe = KIND_RECIPES.get(kind)
    if recipe is None:
        supported = ", ".join(sorted(KIND_RECIPES))
        return Unresolved(
            "unsupported_function_kind",
            f"no recipe for function kind {kind!r}; function was not silently dropped. Supported kinds: {supported}.",
        )

    part, error, how = _explicit_lookup(params, catalog, kind)
    if error is not None:
        return error
    if part is not None:
        check_error = _apply_checks(recipe, part, params)
        if check_error is not None:
            return check_error
        reason = (
            f"{recipe['desc']} selected from explicit catalog match ({how}) -> "
            f"{part['partKey']} ({part['name']}, LCSC {part['lcsc']})."
        )
        return Resolved(part, reason, confidence=1.0)

    if recipe["mode"] == "header":
        return _resolve_header(params, catalog)
    if recipe["mode"] == "default":
        part = catalog["parts"].get(recipe["defaultPart"])
        if part is None:
            return Unresolved(
                "catalog_incomplete",
                f"default part {recipe['defaultPart']!r} for kind {kind!r} is missing from the catalog.",
            )
        reason = (
            f"{recipe['desc']} -> catalog part {part['partKey']} ({part['name']}, LCSC {part['lcsc']})."
        )
        return Resolved(part, reason, confidence=0.9)
    return _resolve_attr(kind, recipe, params, catalog)


# ---------------------------------------------------------------------------
# Reference designators
# ---------------------------------------------------------------------------


class RefAllocator:
    """Deterministic per-prefix reference allocator (J1, U1, R1, C1, LED1, ...)."""

    def __init__(self, reserved: Iterable[str] = ()) -> None:
        self.used: set = set()
        for ref in reserved:
            self.reserve(ref)

    def reserve(self, ref: str) -> None:
        self.used.add(str(ref).strip().upper())

    def allocate(self, prefix: str, preferred: Optional[str] = None) -> Tuple[str, Optional[str]]:
        note: Optional[str] = None
        if preferred is not None and str(preferred).strip() != "":
            candidate = str(preferred).strip().upper()
            if re.fullmatch(rf"{re.escape(prefix)}[0-9]+", candidate) and candidate not in self.used:
                self.used.add(candidate)
                return candidate, None
            if not re.fullmatch(rf"{re.escape(prefix)}[0-9]+", candidate):
                note = (
                    f"ref hint {preferred!r} does not match prefix {prefix!r}; "
                    "allocated the next free ref instead."
                )
            else:
                note = (
                    f"ref hint {candidate!r} is already used or reserved; "
                    "allocated the next free ref instead."
                )
        number = 1
        while f"{prefix}{number}" in self.used:
            number += 1
        ref = f"{prefix}{number}"
        self.used.add(ref)
        if note is not None:
            note = f"{note} Allocated {ref!r}."
        return ref, note


def _normalize_qty(raw: Any) -> Optional[int]:
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, int):
        return raw if raw >= 1 else None
    if isinstance(raw, float) and raw.is_integer():
        return int(raw) if raw >= 1 else None
    if isinstance(raw, str) and re.fullmatch(r"\s*[0-9]+\s*", raw):
        value = int(raw)
        return value if value >= 1 else None
    return None


def _ref_hints(fn: Dict[str, Any]) -> List[str]:
    params = fn.get("params") or {}
    raw = fn.get("refs", params.get("refs"))
    if raw is None:
        raw = fn.get("ref", params.get("ref"))
    if raw is None:
        return []
    if isinstance(raw, str):
        return [raw]
    if isinstance(raw, list):
        return [str(item) for item in raw]
    return []


def _extract_reserved_refs(constraints: Any) -> List[str]:
    if not isinstance(constraints, dict):
        return []
    raw = constraints.get("reservedRefs", constraints.get("reserved_refs", []))
    if isinstance(raw, str):
        raw = [raw]
    if not isinstance(raw, list):
        return []
    reserved: List[str] = []
    for item in raw:
        token = str(item).strip().upper()
        if re.fullmatch(r"[A-Z]+[0-9]+", token):
            reserved.append(token)
    return reserved


# ---------------------------------------------------------------------------
# Connections (requirements.connections -> selection.nets)
# ---------------------------------------------------------------------------


def _match_pin(component: Dict[str, Any], pin: str) -> Optional[str]:
    for item in component["pins"]:
        if str(item["n"]) == pin:
            return str(item["n"])
    upper = pin.upper()
    for item in component["pins"]:
        if str(item["n"]).upper() == upper:
            return str(item["n"])
    return None


def _process_connections(
    raw: Any, components: List[Dict[str, Any]]
) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]], List[str]]:
    """Validate requirements.connections and return selection.nets.

    Accepts the canonical ``[{name, members: ["U1.4", ...]}]`` list, an object
    mapping net name -> member list, or ``{"nets": [...]}``.  Invalid members
    are excluded from the output net and reported in ``unresolved[]``; valid
    members are passed through in their original order.
    """
    unresolved: List[Dict[str, Any]] = []
    notes: List[str] = []
    if raw is None:
        return [], unresolved, notes

    entries: List[Tuple[str, List[Any]]] = []
    if isinstance(raw, dict):
        if "nets" in raw and isinstance(raw["nets"], list):
            raw = raw["nets"]
        else:
            for name, members in raw.items():
                if isinstance(members, list):
                    entries.append((str(name), list(members)))
                else:
                    entries.append((str(name), [members]))
            raw = None
    if isinstance(raw, list):
        for index, item in enumerate(raw):
            if not isinstance(item, dict):
                unresolved.append(
                    {
                        "scope": "connections",
                        "index": index,
                        "reason": "malformed_connection",
                        "detail": f"connection entry #{index} is not an object; it was not dropped silently.",
                    }
                )
                continue
            name = item.get("name", item.get("net"))
            members = item.get("members", item.get("pins"))
            if name is None or not isinstance(name, str) or not name.strip() or not isinstance(members, list):
                unresolved.append(
                    {
                        "scope": "connections",
                        "index": index,
                        "reason": "malformed_connection",
                        "detail": f"connection entry #{index} must be {{name, members: [...]}}; it was not dropped silently.",
                    }
                )
                continue
            entries.append((name.strip(), list(members)))
    elif raw is not None:
        unresolved.append(
            {
                "scope": "connections",
                "reason": "malformed_connection",
                "detail": "requirements.connections must be a list of {name, members} or an object mapping net name to member list.",
            }
        )
        return [], unresolved, notes

    merged: Dict[str, List[Any]] = {}
    order: List[str] = []
    for name, members in entries:
        if name in merged:
            notes.append(f"Net {name!r} was declared more than once in connections; its member lists were merged.")
            merged[name].extend(members)
        else:
            merged[name] = list(members)
            order.append(name)

    by_ref = {component["ref"]: component for component in components}
    nets: List[Dict[str, Any]] = []
    pin_to_net: Dict[str, str] = {}

    for name in order:
        seen: set = set()
        valid: List[str] = []
        dropped = 0
        for member in merged[name]:
            if not isinstance(member, str) or "." not in member:
                unresolved.append(
                    {
                        "scope": "connections",
                        "net": name,
                        "member": member,
                        "reason": "malformed_pin_ref",
                        "detail": f"member {member!r} in net {name!r} must be 'REF.PIN'; member was excluded.",
                    }
                )
                dropped += 1
                continue
            ref, pin = member.rsplit(".", 1)
            component = by_ref.get(ref)
            if component is None:
                unresolved.append(
                    {
                        "scope": "connections",
                        "net": name,
                        "member": member,
                        "reason": "unknown_ref",
                        "detail": f"ref {ref!r} in net {name!r} is not among the selected components; member was excluded.",
                    }
                )
                dropped += 1
                continue
            canonical_pin = _match_pin(component, pin)
            if canonical_pin is None:
                available = ", ".join(str(p["n"]) for p in component["pins"])
                unresolved.append(
                    {
                        "scope": "connections",
                        "net": name,
                        "member": member,
                        "reason": "unknown_pin",
                        "detail": f"pin {pin!r} does not exist on {ref} ({component['partKey']}); available pins: {available}; member was excluded.",
                    }
                )
                dropped += 1
                continue
            canonical = f"{ref}.{canonical_pin}"
            if canonical in seen:
                notes.append(f"Net {name!r} listed duplicate member {canonical!r}; duplicate removed.")
                continue
            if canonical in pin_to_net and pin_to_net[canonical] != name:
                unresolved.append(
                    {
                        "scope": "connections",
                        "net": name,
                        "member": canonical,
                        "reason": "pin_in_multiple_nets",
                        "detail": f"member {canonical} is already assigned to net {pin_to_net[canonical]!r}; excluded from net {name!r}.",
                    }
                )
                dropped += 1
                continue
            seen.add(canonical)
            pin_to_net[canonical] = name
            valid.append(canonical)
        if len(valid) < 2:
            unresolved.append(
                {
                    "scope": "connections",
                    "net": name,
                    "reason": "net_underfilled",
                    "detail": f"net {name!r} has {len(valid)} valid member(s) after validation ({dropped} invalid); a net needs at least 2 members.",
                }
            )
        if valid:
            nets.append({"name": name, "members": valid})
    return nets, unresolved, notes


# ---------------------------------------------------------------------------
# Constraints
# ---------------------------------------------------------------------------

_KNOWN_CONSTRAINT_KEYS = {
    "reservedRefs",
    "reserved_refs",
    "supplier",
    "referenceDesignatorStyle",
    "allowSubstitution",
    "footprint",
    "requireFootprint",
    "package",
}


def _process_constraints(
    constraints: Any, components: List[Dict[str, Any]]
) -> Tuple[List[Dict[str, Any]], List[str]]:
    unresolved: List[Dict[str, Any]] = []
    notes: List[str] = []
    if not constraints:
        return unresolved, notes
    if not isinstance(constraints, dict):
        notes.append("requirements.constraints is not an object; it was recorded but not interpreted by the selection stage.")
        return unresolved, notes
    for key in constraints:
        if key not in _KNOWN_CONSTRAINT_KEYS:
            notes.append(f"constraints.{key} was recorded but is not interpreted by the selection stage.")
    supplier = constraints.get("supplier")
    if supplier is not None:
        if normalize_token(supplier) != "lcsc":
            unresolved.append(
                {
                    "scope": "constraints",
                    "reason": "unsupported_supplier",
                    "detail": f"constraints.supplier={supplier!r}; the catalog only carries LCSC part numbers.",
                }
            )
        else:
            notes.append("constraints.supplier=LCSC: every selected part carries an LCSC number copied from the catalog.")
    footprint_request = None
    for key in ("footprint", "requireFootprint", "package"):
        value = constraints.get(key)
        if value not in (None, False, "", []):
            footprint_request = (key, value)
            break
    if footprint_request is not None:
        key, value = footprint_request
        missing = sorted(
            {c["partKey"] for c in components if not c.get("package") and not c.get("footprint")}
        )
        if missing:
            unresolved.append(
                {
                    "scope": "constraints",
                    "reason": "footprint_unverified",
                    "detail": f"constraints.{key}={value!r} requests footprint/package data, but the catalog has package=null and footprint=null for: {', '.join(missing)}; no footprint is invented.",
                }
            )
        else:
            notes.append(f"constraints.{key}={value!r} is satisfied by the catalog metadata.")
    if constraints.get("allowSubstitution") is False:
        notes.append("constraints.allowSubstitution=false: only exact catalog matches were used; unmatched functions remain in unresolved[].")
    style = constraints.get("referenceDesignatorStyle")
    if style is not None and normalize_token(style) not in ("prefixnumber", "prefixnum"):
        notes.append(f"constraints.referenceDesignatorStyle={style!r} is not interpreted; refs use <refPrefix><number>.")
    return unresolved, notes


# ---------------------------------------------------------------------------
# Selection builder
# ---------------------------------------------------------------------------


def _selection_id(requirements: Dict[str, Any]) -> str:
    explicit = requirements.get("selectionId")
    if isinstance(explicit, str) and explicit.strip():
        return explicit.strip()
    req_id = str(requirements["id"]).strip()
    if req_id.startswith("req-"):
        req_id = req_id[4:]
    return "sel-" + req_id


def _catalog_info(catalog: Dict[str, Any], catalog_path: Any) -> Dict[str, Any]:
    info: Dict[str, Any] = {
        "schema": catalog.get("schema"),
        "version": catalog.get("version"),
        "partCount": len(catalog["parts"]),
    }
    if catalog_path is None:
        info["path"] = None
        info["sha256"] = None
        return info
    path = Path(catalog_path)
    info["path"] = str(catalog_path)
    try:
        resolved = path.resolve()
        try:
            info["path"] = resolved.relative_to(REPO_ROOT.resolve()).as_posix()
        except ValueError:
            info["path"] = str(catalog_path)
        info["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        info["sha256"] = None
    return info


def build_selection(
    requirements: Dict[str, Any],
    catalog: Dict[str, Any],
    catalog_path: Any = DEFAULT_CATALOG,
) -> Dict[str, Any]:
    """Build a deterministic ``lceda-selection-v1`` document.

    ``catalog_path`` is only used to record the catalog path + sha256 in the
    output; pass ``None`` when using an in-memory catalog.
    """
    validate_requirements(requirements)
    validate_catalog(catalog)

    functions = requirements["functions"]
    constraints = requirements.get("constraints")
    allocator = RefAllocator(_extract_reserved_refs(constraints))

    components: List[Dict[str, Any]] = []
    bom: List[Dict[str, Any]] = []
    unresolved: List[Dict[str, Any]] = []
    assumptions: List[str] = []
    part_counts: Dict[str, int] = {}
    functions_resolved = 0

    for index, fn in enumerate(functions):
        fn_id = str(fn.get("id") or f"fn{index + 1}")
        kind = str(fn.get("kind", "")).strip()
        raw_qty = fn.get("qty", 1)
        qty = _normalize_qty(raw_qty)
        if qty is None:
            unresolved.append(
                {
                    "functionId": fn_id,
                    "kind": kind,
                    "qty": raw_qty,
                    "reason": "invalid_qty",
                    "detail": "qty must be an integer >= 1; function was not silently dropped.",
                }
            )
            continue

        result = resolve_function(fn, catalog)
        if isinstance(result, Unresolved):
            unresolved.append(
                {
                    "functionId": fn_id,
                    "kind": kind,
                    "qty": qty,
                    "reason": result.reason,
                    "detail": result.detail,
                }
            )
            continue

        part = result.part
        hints = _ref_hints(fn)
        for unit in range(qty):
            preferred = hints[unit] if unit < len(hints) else None
            ref, ref_note = allocator.allocate(part["refPrefix"], preferred)
            if ref_note:
                assumptions.append(f"function {fn_id!r}: {ref_note}")
            component = {
                "ref": ref,
                "partKey": part["partKey"],
                "lcsc": part["lcsc"],
                "mpn": part.get("manufacturerPart"),
                "name": part["name"],
                "value": part.get("value"),
                "role": part["role"],
                "reason": result.reason,
                "confidence": result.confidence,
                "source": part["source"],
                "functionId": fn_id,
                "functionKind": kind,
                "package": part.get("package"),
                "footprint": part.get("footprint"),
                "symbol": None,
                "libraryUuid": part.get("libraryUuid"),
                "symbolUuid": part.get("symbolUuid"),
                "bbox": copy.deepcopy(part.get("bbox")),
                "pins": copy.deepcopy(part["pins"]),
                "tags": list(part.get("tags", [])),
            }
            components.append(component)
            bom.append(
                {
                    "ref": ref,
                    "partKey": part["partKey"],
                    "lcsc": part["lcsc"],
                    "name": part["name"],
                    "qty": 1,
                    "role": part["role"],
                    "reason": result.reason,
                }
            )
            part_counts[part["partKey"]] = part_counts.get(part["partKey"], 0) + 1
        functions_resolved += 1

    nets, net_unresolved, net_notes = _process_connections(
        requirements.get("connections"), components
    )
    unresolved.extend(net_unresolved)
    assumptions.extend(net_notes)

    constraint_unresolved, constraint_notes = _process_constraints(constraints, components)
    unresolved.extend(constraint_unresolved)
    assumptions.extend(constraint_notes)

    base_assumptions: List[str] = [
        "Selection is derived only from the catalog (LCSC codes, names, UUIDs, bboxes and pins are copied from existing UNO R3 repo evidence); no part numbers or specifications were invented.",
    ]
    if any(not c.get("package") and not c.get("footprint") for c in components):
        base_assumptions.append(
            "All catalog parts have package=null and footprint=null because the repo evidence contains no footprint/package data; confirm footprint mappings in the EDA library before schematic/PCB placement."
        )
    base_assumptions.append(
        "Reference designators are allocated deterministically in requirements.functions order using each catalog part's refPrefix; they are stable for a fixed input but do not necessarily match the original UNO R3 designators."
    )
    base_assumptions.append(
        "Electrical verification (voltage/tolerance/current ratings, ERC/DRC) is out of scope for this selection stage."
    )
    base_assumptions.append(
        "requirements.power and requirements.interfaces are carried as context only; part selection is driven by functions[].kind + params."
    )
    if requirements.get("connections") is not None:
        base_assumptions.append(
            "requirements.connections was validated against the selected components and catalog pins and passed through as nets[] (same net names and member order; invalid members are listed in unresolved[])."
        )
    assumptions = base_assumptions + assumptions

    summary = {
        "functionCount": len(functions),
        "functionsResolved": functions_resolved,
        "functionsUnresolved": len(functions) - functions_resolved,
        "componentCount": len(components),
        "bomLines": len(bom),
        "bomQtyTotal": sum(line["qty"] for line in bom),
        "netCount": len(nets),
        "netMemberCount": sum(len(net["members"]) for net in nets),
        "unresolvedCount": len(unresolved),
        "assumptionCount": len(assumptions),
        "partCounts": part_counts,
    }

    selection = {
        "schema": SELECTION_SCHEMA,
        "id": _selection_id(requirements),
        "requirementsId": requirements["id"],
        "title": requirements["title"],
        "catalog": _catalog_info(catalog, catalog_path),
        "components": components,
        "bom": bom,
        "nets": nets,
        "unresolved": unresolved,
        "assumptions": assumptions,
        "summary": summary,
    }
    return selection


def selection_from_files(
    input_path: Any, catalog_path: Any = DEFAULT_CATALOG
) -> Dict[str, Any]:
    """Load requirements + catalog from disk and build the selection."""
    requirements = load_requirements(input_path)
    catalog = load_catalog(catalog_path)
    return build_selection(requirements, catalog, catalog_path=catalog_path)


def write_selection(selection: Dict[str, Any], out_path: Any) -> Path:
    """Write selection JSON deterministically (UTF-8, LF, 2-space indent)."""
    path = Path(out_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(selection, ensure_ascii=False, indent=2) + "\n"
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)
    return path


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Requirements -> selection stage: reads lceda-requirements-v1 JSON and writes "
            "deterministic lceda-selection-v1 JSON using the parts catalog."
        )
    )
    parser.add_argument("--input", "-i", required=True, help="requirements JSON path")
    parser.add_argument("--out", "-o", required=True, help="selection JSON output path")
    parser.add_argument(
        "--catalog",
        "-c",
        default=str(DEFAULT_CATALOG),
        help="parts catalog path (default: scripts/design/catalog/parts.json)",
    )
    parser.add_argument("--quiet", action="store_true", help="suppress the summary line")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        selection = selection_from_files(args.input, args.catalog)
        out_path = write_selection(selection, args.out)
    except SelectionError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not args.quiet:
        summary = selection["summary"]
        print(
            f"selection written: {out_path} | components={summary['componentCount']} "
            f"bomLines={summary['bomLines']} nets={summary['netCount']} "
            f"unresolved={summary['unresolvedCount']} assumptions={summary['assumptionCount']}"
        )
        for item in selection["unresolved"]:
            print(
                f"  unresolved [{item.get('reason')}]: {item.get('detail')}",
                file=sys.stderr,
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
