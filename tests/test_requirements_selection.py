#!/usr/bin/env python3
"""Tests for the requirements -> selection stage (T2).

Run from the repository root::

    python tests/test_requirements_selection.py

The tests are stdlib-only (unittest) and never touch the EDA project.  They
cover:
  * catalog provenance (every LCSC / name / UUID / bbox / pin matches
    design/uno-probeD.json; no invented LCSC numbers),
  * the valid uno-like example (refs / partKeys / nets identical to the real
    UNO R3 plan) and its generated selection,
  * unsupported function kinds -> unresolved[] (never silently dropped),
  * qty expansion, reference uniqueness / collision avoidance,
  * BOM line counts and fields,
  * no invented LCSC (unknown LCSC / part hints -> unresolved),
  * connections pass-through + validation,
  * CLI behaviour and byte-for-byte determinism.
"""

from __future__ import annotations

import copy
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from collections import OrderedDict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "design" / "requirements_to_selection.py"
CATALOG_PATH = ROOT / "scripts" / "design" / "catalog" / "parts.json"
REQ_EXAMPLE = ROOT / "examples" / "requirements" / "uno-like.json"
SEL_EXAMPLE = ROOT / "examples" / "selection" / "uno-like.selection.json"
PROBE_D = ROOT / "design" / "uno-probeD.json"
UNO_PLAN = ROOT / "design" / "uno-plan.json"

if str(SCRIPT.parent) not in sys.path:
    sys.path.insert(0, str(SCRIPT.parent))

import requirements_to_selection as r2s  # noqa: E402


EXPECTED_PARTS = {
    "TYPEC": ("C9900216560", "Type-C-16P"),
    "U_USB": ("C84681", "CH340C"),
    "U_MCU": ("C14877", "ATMEGA328P-AU"),
    "U_LDO": ("C2891839", "AMS1117-3.3"),
    "C_100N": ("C1591", "CL10B104KB8NNNC"),
    "C_10U": ("C2922480", "CL21A106KAYNNNE_C2922480"),
    "C_22P": ("C105620", "CC0603JRNPO9BN220"),
    "R_10K": ("C25804", "0603WAF1002T5E"),
    "R_1K": ("C21190", "0603WAF1001T5E"),
    "R_22R": ("C23345", "0603WAF220JT5E"),
    "R_5K1": ("C23186", "0603WAF5101T5E"),
    "LED_G": ("C12624", "KT-0603G"),
    "LED_Y": ("C2287", "KT-0603Y"),
    "HDR_8": ("C492407", "PZ254V-11-08P"),
    "HDR_6": ("C492405", "PZ254V-11-06P"),
    "HDR_10": ("C492409", "PZ254V-11-10P"),
    "HDR_2X3": ("C41355731", "PZ254V-12-06P-RD"),
    "XTAL": ("C2449895", "ECS-160-18-5PXEN-TR"),
    "D_SS14": ("C9900014631", "SS14_C9900014631"),
    "SW": ("C318884", "TS-1187A-B-A-B"),
}

EXPECTED_UNO_REF_ORDER = [
    "J1", "U1", "U2", "U3",
    "C1", "C2", "C3", "C4", "C5", "C6", "C7", "C8", "C9",
    "LED1", "LED2", "SW1", "Y1",
    "R1", "R2", "R3", "R4", "R5", "R6", "R7",
    "D1", "J2", "J3", "J4", "J5", "J6",
]

EXPECTED_PART_COUNTS = {
    "TYPEC": 1, "U_MCU": 1, "U_USB": 1, "U_LDO": 1,
    "C_100N": 5, "C_10U": 2, "C_22P": 2,
    "LED_G": 1, "LED_Y": 1, "SW": 1, "XTAL": 1,
    "R_22R": 2, "R_5K1": 2, "R_10K": 1, "R_1K": 2,
    "D_SS14": 1, "HDR_8": 2, "HDR_6": 1, "HDR_10": 1, "HDR_2X3": 1,
}


def make_requirements(functions, connections=None, constraints=None, req_id="req-test"):
    """Build a minimal schema-conformant lceda-requirements-v1 document."""
    doc = {
        "schema": "lceda-requirements-v1",
        "id": req_id,
        "title": "Unit-test requirements",
        "text": "Unit-test requirements document for the requirements -> selection stage.",
        "power": {
            "input": "USB 5V",
            "rails": [
                {"name": "+5V", "voltage": 5.0},
                {"name": "GND", "voltage": 0},
            ],
        },
        "functions": functions,
        "interfaces": [],
        "constraints": constraints if constraints is not None else {},
    }
    if connections is not None:
        doc["connections"] = connections
    return doc


def fn(fid, kind, qty=1, **params):
    return {"id": fid, "kind": kind, "qty": qty, "params": params}


def load_probe_devs():
    with open(PROBE_D, encoding="utf-8") as handle:
        return json.load(handle)["value"]["devs"]


class SelectionStageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.catalog = r2s.load_catalog(CATALOG_PATH)
        cls.parts = cls.catalog["parts"]
        cls.probe_devs = load_probe_devs()

    def build(self, requirements):
        return r2s.build_selection(requirements, self.catalog, catalog_path=CATALOG_PATH)

    # -- catalog provenance -------------------------------------------------

    def test_catalog_matches_probe_evidence_and_lead_list(self):
        self.assertEqual(self.catalog["schema"], "lceda-parts-catalog-v1")
        self.assertEqual(set(self.parts), set(EXPECTED_PARTS))
        self.assertEqual(len(self.parts), 20)
        self.assertEqual(len(self.catalog["recipeKinds"]), 15)

        lcscs = []
        for key, (lcsc, name) in EXPECTED_PARTS.items():
            part = self.parts[key]
            dev = self.probe_devs[key]
            self.assertEqual(part["lcsc"], lcsc, key)
            self.assertEqual(part["name"], name, key)
            # Every provenance field is copied verbatim from uno-probeD.json.
            self.assertEqual(part["lcsc"], dev["lcsc"], key)
            self.assertEqual(part["name"], dev["name"], key)
            self.assertEqual(part["libraryUuid"], dev["libraryUuid"], key)
            self.assertEqual(part["symbolUuid"], dev["symbolUuid"], key)
            self.assertEqual(part["bbox"], dev["bbox"], key)
            self.assertEqual(len(part["pins"]), len(dev["pins"]), key)
            for catalog_pin, probe_pin in zip(part["pins"], dev["pins"]):
                self.assertEqual(catalog_pin["n"], str(probe_pin["n"]), key)
                self.assertEqual(catalog_pin["name"], probe_pin.get("name", str(probe_pin["n"])), key)
                self.assertEqual(catalog_pin["x"], probe_pin["x"], key)
                self.assertEqual(catalog_pin["y"], probe_pin["y"], key)
                self.assertEqual(catalog_pin.get("side"), probe_pin.get("side"), key)
            # Metadata requested by the lead: tags / functions / role (+ refPrefix, attributes).
            self.assertTrue(part["role"])
            self.assertIsInstance(part["functions"], list)
            self.assertTrue(part["functions"])
            self.assertIsInstance(part["tags"], list)
            self.assertTrue(part["tags"])
            self.assertRegex(part["refPrefix"], r"^[A-Z]+$")
            self.assertIsInstance(part["attributes"], dict)
            self.assertTrue(part["source"].startswith("design/uno-probeD.json"))
            # package/footprint are unknown in the repo evidence -> null, never invented.
            self.assertIsNone(part["package"], key)
            self.assertIsNone(part["footprint"], key)
            self.assertIn("evidence", part)
            lcscs.append(part["lcsc"])

        self.assertEqual(len(lcscs), len(set(lcscs)), "catalog LCSC numbers must be unique")
        for lcsc in lcscs:
            self.assertRegex(lcsc, r"^C[0-9]+$")

        # Every pin number is unique within a part.
        for key, part in self.parts.items():
            pin_numbers = [p["n"] for p in part["pins"]]
            self.assertEqual(len(pin_numbers), len(set(pin_numbers)), key)

        # The catalog carries no LCSC number that is absent from the repo evidence.
        probe_lcscs = {dev["lcsc"] for dev in self.probe_devs.values()}
        self.assertTrue(set(lcscs) <= probe_lcscs)

    # -- valid example ------------------------------------------------------

    def test_valid_uno_like_sample(self):
        requirements = r2s.load_requirements(REQ_EXAMPLE)
        self.assertEqual(requirements["schema"], "lceda-requirements-v1")
        self.assertEqual(len(requirements["functions"]), 24)
        self.assertEqual(len(requirements["connections"]), 38)

        selection = self.build(requirements)
        self.assertEqual(selection["schema"], "lceda-selection-v1")
        self.assertEqual(selection["requirementsId"], requirements["id"])
        self.assertEqual(selection["id"], "sel-uno-like-r3")
        self.assertEqual(selection["title"], requirements["title"])

        # A valid, fully matched sample has no unresolved items.
        self.assertEqual(selection["unresolved"], [])

        components = selection["components"]
        self.assertEqual(len(components), 30)
        self.assertEqual([c["ref"] for c in components], EXPECTED_UNO_REF_ORDER)
        self.assertEqual(selection["summary"]["componentCount"], 30)
        self.assertEqual(selection["summary"]["functionCount"], 24)
        self.assertEqual(selection["summary"]["functionsResolved"], 24)
        self.assertEqual(selection["summary"]["functionsUnresolved"], 0)
        self.assertEqual(selection["summary"]["unresolvedCount"], 0)
        self.assertEqual(selection["summary"]["partCounts"], EXPECTED_PART_COUNTS)
        self.assertEqual(set(selection["summary"]["partCounts"]), set(EXPECTED_PARTS))

        # Every component carries the catalog provenance and the required schema fields.
        required_fields = [
            "ref", "role", "partKey", "name", "pins", "reason", "confidence", "source",
        ]
        for component in components:
            for field in required_fields:
                self.assertIn(field, component, component["ref"])
            self.assertIsInstance(component["confidence"], (int, float))
            self.assertGreaterEqual(component["confidence"], 0)
            self.assertLessEqual(component["confidence"], 1)
            self.assertIn(component["source"], {p["source"] for p in self.parts.values()})
            self.assertEqual(component["lcsc"], self.parts[component["partKey"]]["lcsc"])
            self.assertEqual(component["name"], self.parts[component["partKey"]]["name"])
            self.assertEqual(component["role"], self.parts[component["partKey"]]["role"])
            self.assertIsNone(component["package"])
            self.assertIsNone(component["footprint"])
            self.assertTrue(component["reason"])
            self.assertTrue(component["pins"])
            for pin in component["pins"]:
                self.assertIn("n", pin)
                self.assertIn("x", pin)
                self.assertIn("y", pin)
                self.assertIn(pin.get("side"), ("left", "right", "top", "bottom", None))

        # Catalog block: path + sha256 of the catalog actually used.
        self.assertEqual(selection["catalog"]["path"], "scripts/design/catalog/parts.json")
        self.assertEqual(
            selection["catalog"]["sha256"],
            hashlib.sha256(CATALOG_PATH.read_bytes()).hexdigest(),
        )
        self.assertEqual(selection["catalog"]["partCount"], 20)

        # Footprint evidence is explicitly recorded in assumptions, never invented.
        joined_assumptions = "\n".join(selection["assumptions"])
        self.assertIn("footprint", joined_assumptions.lower())
        self.assertIn("package=null", joined_assumptions)

        # 38 nets / 137 members, validated against selected components/pins.
        nets = selection["nets"]
        self.assertEqual(len(nets), 38)
        self.assertEqual(sum(len(n["members"]) for n in nets), 137)
        self.assertEqual(selection["summary"]["netCount"], 38)
        self.assertEqual(selection["summary"]["netMemberCount"], 137)
        self.assertEqual(len({n["name"] for n in nets}), 38)
        seen_pins = set()
        pin_index = {c["ref"]: {p["n"] for p in c["pins"]} for c in components}
        for net in nets:
            self.assertTrue(net["name"])
            self.assertGreaterEqual(len(net["members"]), 2, net["name"])
            for member in net["members"]:
                ref, pin = member.rsplit(".", 1)
                self.assertIn(ref, pin_index, member)
                self.assertIn(pin, pin_index[ref], member)
                self.assertNotIn(member, seen_pins, f"{member} is in more than one net")
                seen_pins.add(member)

    def test_example_selection_file_is_generated_and_in_sync(self):
        built = r2s.selection_from_files(REQ_EXAMPLE, CATALOG_PATH)
        on_disk = json.loads(SEL_EXAMPLE.read_text(encoding="utf-8"))
        self.assertEqual(on_disk, built)
        expected_bytes = (json.dumps(built, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        self.assertEqual(SEL_EXAMPLE.read_bytes(), expected_bytes)
        self.assertNotIn(b"\r\n", SEL_EXAMPLE.read_bytes())

    def test_uno_like_refs_partkeys_and_nets_match_real_uno_plan(self):
        """The example is an exact UNO R3 extraction: same refs, partKeys and netlist.

        Regression for the C3/C4 (22pF, XTAL1/XTAL2) vs C8/C9 (100nF, +5V)
        mismatch that cross-file validation against T4's UNO clusters flagged.
        """
        with open(UNO_PLAN, encoding="utf-8") as handle:
            plan = json.load(handle)
        selection = self.build(r2s.load_requirements(REQ_EXAMPLE))

        expected_partkeys = {c["ref"]: c["key"] for c in plan["components"]}
        actual_partkeys = {c["ref"]: c["partKey"] for c in selection["components"]}
        self.assertEqual(actual_partkeys, expected_partkeys)
        # Explicitly pin the previously swapped capacitors.
        self.assertEqual(actual_partkeys["C3"], "C_22P")
        self.assertEqual(actual_partkeys["C4"], "C_22P")
        self.assertEqual(actual_partkeys["C8"], "C_100N")
        self.assertEqual(actual_partkeys["C9"], "C_100N")

        expected_nets = OrderedDict()
        for stub in plan["stubs"]:
            expected_nets.setdefault(stub["net"], []).append(f"{stub['ref']}.{stub['pin']}")
        actual_nets = OrderedDict((net["name"], net["members"]) for net in selection["nets"])
        self.assertEqual(list(actual_nets.keys()), list(expected_nets.keys()))
        self.assertEqual(actual_nets, expected_nets)
        self.assertEqual(actual_nets["XTAL1"], ["U1.7", "Y1.1", "C3.1"])
        self.assertEqual(actual_nets["XTAL2"], ["U1.8", "Y1.2", "C4.1"])
        self.assertIn("C8.1", actual_nets["+5V"])
        self.assertIn("C9.1", actual_nets["+5V"])
        self.assertNotIn("C3.1", actual_nets["+5V"])
        self.assertNotIn("C4.1", actual_nets["+5V"])

    # -- unsupported kinds / unresolved ------------------------------------

    def test_unsupported_function_yields_unresolved_not_dropped(self):
        requirements = make_requirements(
            [
                fn("fpga-1", "fpga", 1, family="Artix-7"),
                fn("mcu-1", "mcu", 1, family="ATmega328P"),
            ]
        )
        selection = self.build(requirements)
        self.assertEqual([c["ref"] for c in selection["components"]], ["U1"])
        self.assertEqual(selection["components"][0]["partKey"], "U_MCU")
        self.assertEqual(len(selection["unresolved"]), 1)
        item = selection["unresolved"][0]
        self.assertEqual(item["functionId"], "fpga-1")
        self.assertEqual(item["kind"], "fpga")
        self.assertEqual(item["qty"], 1)
        self.assertEqual(item["reason"], "unsupported_function_kind")
        self.assertIn("fpga", item["detail"])
        self.assertIn("not silently dropped", item["detail"])
        self.assertEqual(selection["summary"]["functionCount"], 2)
        self.assertEqual(selection["summary"]["functionsResolved"], 1)
        self.assertEqual(selection["summary"]["functionsUnresolved"], 1)
        self.assertEqual(selection["summary"]["unresolvedCount"], 1)
        # The unsupported function must not appear in components/BOM.
        self.assertEqual(len(selection["bom"]), 1)
        self.assertNotIn("fpga", json.dumps(selection["components"]).lower())

    def test_unmatched_params_yield_unresolved(self):
        cases = [
            (fn("ldo-5v", "ldo", 1, voltage="5.0V"), "no_matching_part", "U_LDO"),
            (fn("ldo-missing", "ldo", 1), "missing_param", "voltage"),
            (fn("cap-47n", "decoupling", 1, value="47nF"), "no_matching_part", "100nF"),
            (fn("led-blue", "status_led", 1, color="blue"), "no_matching_part", "green"),
            (fn("xtal-12m", "crystal", 1, frequency="12MHz"), "no_matching_part", "16MHz"),
            (fn("hdr-none", "header", 1), "missing_param", "pins"),
            (fn("hdr-ambig", "header", 1, pins=6), "ambiguous_match", "HDR_6"),
            (fn("bad-ldo", "ldo", 1, voltage="not-a-voltage"), "invalid_param", "voltage"),
        ]
        for function, reason, needle in cases:
            with self.subTest(function=function["id"]):
                selection = self.build(make_requirements([function]))
                self.assertEqual(selection["components"], [])
                self.assertEqual(len(selection["unresolved"]), 1)
                item = selection["unresolved"][0]
                self.assertEqual(item["functionId"], function["id"])
                self.assertEqual(item["reason"], reason)
                self.assertIn(needle, item["detail"])
                self.assertEqual(selection["bom"], [])

    def test_invalid_qty_yields_unresolved(self):
        for qty in (0, -1, "many", None):
            with self.subTest(qty=qty):
                selection = self.build(make_requirements([fn("cap", "decoupling", qty, value="100nF")]))
                self.assertEqual(selection["components"], [])
                self.assertEqual(selection["unresolved"][0]["reason"], "invalid_qty")

    # -- qty expansion ------------------------------------------------------

    def test_qty_expansion(self):
        requirements = make_requirements(
            [
                fn("caps", "decoupling", 3, value="100nF"),
                fn("leds", "status_led", 2, color="green"),
                fn("headers", "header", 2, pins=8, rows=1),
            ]
        )
        selection = self.build(requirements)
        refs = [c["ref"] for c in selection["components"]]
        self.assertEqual(refs, ["C1", "C2", "C3", "LED1", "LED2", "J1", "J2"])
        self.assertEqual(
            [c["partKey"] for c in selection["components"]],
            ["C_100N", "C_100N", "C_100N", "LED_G", "LED_G", "HDR_8", "HDR_8"],
        )
        self.assertEqual(
            [c["functionId"] for c in selection["components"]],
            ["caps", "caps", "caps", "leds", "leds", "headers", "headers"],
        )
        self.assertEqual(selection["summary"]["componentCount"], 7)
        self.assertEqual(selection["summary"]["functionCount"], 3)
        self.assertEqual(selection["summary"]["functionsResolved"], 3)
        self.assertEqual(
            selection["summary"]["partCounts"],
            {"C_100N": 3, "LED_G": 2, "HDR_8": 2},
        )
        self.assertEqual(len(selection["bom"]), 7)
        self.assertEqual(selection["summary"]["bomQtyTotal"], 7)
        self.assertEqual(selection["unresolved"], [])

        # qty accepts a numeric string too (coerced deterministically).
        selection_str = self.build(make_requirements([fn("caps", "decoupling", "2", value="10uF")]))
        self.assertEqual([c["ref"] for c in selection_str["components"]], ["C1", "C2"])
        self.assertTrue(all(c["partKey"] == "C_10U" for c in selection_str["components"]))

    # -- reference designators ---------------------------------------------

    def test_refs_unique_with_stable_prefixes(self):
        requirements = r2s.load_requirements(REQ_EXAMPLE)
        selection = self.build(requirements)
        refs = [c["ref"] for c in selection["components"]]
        self.assertEqual(len(refs), len(set(refs)))
        prefix_by_part = {key: part["refPrefix"] for key, part in self.parts.items()}
        for component in selection["components"]:
            match = None
            for key, prefix in prefix_by_part.items():
                if key == component["partKey"]:
                    match = prefix
                    break
            self.assertIsNotNone(match)
            self.assertRegex(component["ref"], rf"^{match}[0-9]+$")
        # Deterministic: rebuilding gives the exact same refs.
        again = self.build(r2s.load_requirements(REQ_EXAMPLE))
        self.assertEqual(refs, [c["ref"] for c in again["components"]])

    def test_ref_collision_hints_and_reserved_refs(self):
        requirements = make_requirements(
            [
                fn("r-a", "reset_pullup", 1, value="10kΩ", refs=["R1"]),
                fn("r-b", "led_resistor", 1, value="1kΩ", refs=["R1"]),
                fn("c-a", "decoupling", 2, value="100nF", refs=["C1", "C1"]),
                fn("u-a", "mcu", 1, family="ATmega328P"),
                fn("weird", "reset_button", 1, refs=["C9"]),
            ],
            constraints={"reservedRefs": ["U1"]},
        )
        selection = self.build(requirements)
        refs = [c["ref"] for c in selection["components"]]
        self.assertEqual(refs, ["R1", "R2", "C1", "C2", "U2", "SW1"])
        self.assertEqual(len(refs), len(set(refs)))
        self.assertNotIn("U1", refs)  # reserved ref is skipped
        notes = "\n".join(selection["assumptions"])
        self.assertIn("ref hint 'R1'", notes)
        self.assertIn("ref hint 'C9'", notes)
        self.assertEqual(selection["unresolved"], [])

    # -- BOM ----------------------------------------------------------------

    def test_bom_counts_and_fields(self):
        selection = self.build(r2s.load_requirements(REQ_EXAMPLE))
        components = selection["components"]
        bom = selection["bom"]
        self.assertEqual(len(bom), len(components))
        self.assertEqual([line["ref"] for line in bom], [c["ref"] for c in components])
        required = {"ref", "partKey", "lcsc", "name", "qty", "role", "reason"}
        by_ref = {c["ref"]: c for c in components}
        for line in bom:
            self.assertEqual(set(line), required)
            self.assertEqual(line["qty"], 1)
            self.assertIsInstance(line["qty"], int)
            component = by_ref[line["ref"]]
            for field in ("partKey", "lcsc", "name", "role", "reason"):
                self.assertEqual(line[field], component[field], (line["ref"], field))
        self.assertEqual(sum(line["qty"] for line in bom), len(components))
        self.assertEqual(selection["summary"]["bomLines"], len(bom))
        self.assertEqual(selection["summary"]["bomQtyTotal"], len(components))
        # Per-partKey BOM counts agree with components and summary.
        bom_counts = {}
        for line in bom:
            bom_counts[line["partKey"]] = bom_counts.get(line["partKey"], 0) + line["qty"]
        self.assertEqual(bom_counts, EXPECTED_PART_COUNTS)
        self.assertEqual(bom_counts, selection["summary"]["partCounts"])

    # -- no invented LCSC ---------------------------------------------------

    def test_no_invented_lcsc(self):
        catalog_lcscs = {part["lcsc"] for part in self.parts.values()}
        selection = self.build(r2s.load_requirements(REQ_EXAMPLE))
        for component in selection["components"]:
            self.assertIn(component["lcsc"], catalog_lcscs)
        for line in selection["bom"]:
            self.assertIn(line["lcsc"], catalog_lcscs)

        # An LCSC hint that is not in the catalog must NOT be selected or echoed into components/BOM.
        requirements = make_requirements(
            [
                fn("mcu", "mcu", 1, family="ATmega328P"),
                fn("ghost", "ldo", 1, lcsc="C9999999999"),
                fn("ghost-part", "ldo", 1, part="LM7805"),
            ]
        )
        selection = self.build(requirements)
        self.assertEqual([c["ref"] for c in selection["components"]], ["U1"])
        reasons = {item["functionId"]: item["reason"] for item in selection["unresolved"]}
        self.assertEqual(reasons, {"ghost": "unknown_lcsc", "ghost-part": "unknown_part"})
        serialized = json.dumps({"components": selection["components"], "bom": selection["bom"]})
        self.assertNotIn("C9999999999", serialized)
        self.assertNotIn("LM7805", serialized)
        for component in selection["components"]:
            self.assertIn(component["lcsc"], catalog_lcscs)
        self.assertEqual(len(selection["components"]), 1)
        self.assertEqual(len(selection["bom"]), 1)

        # Explicit catalog hints (partKey / lcsc / part) resolve to the exact catalog part.
        hinted = self.build(
            make_requirements(
                [
                    fn("h1", "ldo", 1, partKey="U_LDO"),
                    fn("h2", "ldo", 1, lcsc="C2891839"),
                    fn("h3", "diode", 1, part="SS14"),
                ]
            )
        )
        self.assertEqual(
            [(c["ref"], c["partKey"]) for c in hinted["components"]],
            [("U1", "U_LDO"), ("U2", "U_LDO"), ("D1", "D_SS14")],
        )
        self.assertEqual(hinted["unresolved"], [])

        # Incompatible explicit hints are unresolved too (never silently substituted).
        incompatible = self.build(make_requirements([fn("bad", "mcu", 1, partKey="U_USB")]))
        self.assertEqual(incompatible["unresolved"][0]["reason"], "incompatible_part")
        self.assertEqual(incompatible["components"], [])

    # -- connections --------------------------------------------------------

    def test_connections_pass_through_and_validation(self):
        requirements = make_requirements(
            [
                fn("usb", "usb_c_connector", 1, connector="USB-C"),
                fn("series", "usb_series_resistors", 1, value="22Ω"),
                fn("mcu", "mcu", 1, family="ATmega328P"),
            ],
            connections=[
                {"name": "USB_DP", "members": ["J1.A6", "J1.B6", "R1.1"]},
                {"name": "GOOD", "members": ["R1.2", "U1.4"]},
                {"name": "BAD", "members": ["J9.1", "U1.99", "no-dot", "J1.A6"]},
            ],
        )
        selection = self.build(requirements)
        self.assertEqual(
            selection["nets"],
            [
                {"name": "USB_DP", "members": ["J1.A6", "J1.B6", "R1.1"]},
                {"name": "GOOD", "members": ["R1.2", "U1.4"]},
            ],
        )
        by_reason = {}
        for item in selection["unresolved"]:
            by_reason.setdefault(item["reason"], []).append(item)
        self.assertEqual(set(by_reason), {"unknown_ref", "unknown_pin", "malformed_pin_ref", "pin_in_multiple_nets", "net_underfilled"})
        self.assertEqual(by_reason["unknown_ref"][0]["member"], "J9.1")
        self.assertEqual(by_reason["unknown_pin"][0]["member"], "U1.99")
        self.assertEqual(by_reason["malformed_pin_ref"][0]["member"], "no-dot")
        self.assertEqual(by_reason["pin_in_multiple_nets"][0]["member"], "J1.A6")
        self.assertEqual(by_reason["net_underfilled"][0]["net"], "BAD")
        self.assertEqual(selection["summary"]["netCount"], 2)
        self.assertEqual(selection["summary"]["netMemberCount"], 5)
        self.assertEqual(selection["summary"]["unresolvedCount"], 5)

        # Object mapping form and duplicate-net merge are accepted as well.
        mapping = make_requirements(
            [fn("usb", "usb_c_connector", 1, connector="USB-C"), fn("mcu", "mcu", 1, family="ATmega328P")],
            connections={"VBUS": ["J1.A4B9", "U1.4"], "GND": ["J1.1", "U1.3"]},
        )
        mapping_selection = self.build(mapping)
        self.assertEqual(
            mapping_selection["nets"],
            [
                {"name": "VBUS", "members": ["J1.A4B9", "U1.4"]},
                {"name": "GND", "members": ["J1.1", "U1.3"]},
            ],
        )
        self.assertEqual(mapping_selection["unresolved"], [])

        # Without connections -> nets is an empty list.
        plain = self.build(make_requirements([fn("mcu", "mcu", 1, family="ATmega328P")]))
        self.assertEqual(plain["nets"], [])
        self.assertEqual(plain["summary"]["netCount"], 0)

    # -- constraints / assumptions -----------------------------------------

    def test_constraints_footprint_and_unknown_keys(self):
        requirements = make_requirements(
            [fn("mcu", "mcu", 1, family="ATmega328P")],
            constraints={"footprint": "must be verified", "customKey": "kept"},
        )
        selection = self.build(requirements)
        self.assertEqual(len(selection["unresolved"]), 1)
        item = selection["unresolved"][0]
        self.assertEqual(item["reason"], "footprint_unverified")
        self.assertEqual(item["scope"], "constraints")
        self.assertIn("U_MCU", item["detail"])
        self.assertIsNone(selection["components"][0]["package"])
        self.assertIsNone(selection["components"][0]["footprint"])
        notes = "\n".join(selection["assumptions"])
        self.assertIn("constraints.customKey", notes)
        self.assertIn("footprint", notes.lower())

        # A constraints list is tolerated (schema allows arrays).
        list_constraints = make_requirements(
            [fn("mcu", "mcu", 1, family="ATmega328P")],
            constraints=["keep the design simple"],
        )
        list_selection = self.build(list_constraints)
        self.assertEqual(list_selection["unresolved"], [])
        self.assertTrue(any("not interpreted" in a for a in list_selection["assumptions"]))

    def test_default_recipes_and_value_aliases(self):
        requirements = make_requirements(
            [
                fn("led", "status_led", 1, color="green"),
                fn("cap-a", "decoupling", 1, value="0.1uF"),
                fn("cap-b", "decoupling", 1, value="100n"),
                fn("cap-c", "decoupling", 1, value="10µF"),
                fn("r-a", "usb_cc_resistors", 1, value="5k1"),
                fn("r-b", "usb_series_resistors", 1, value="22R"),
                fn("r-c", "reset_pullup", 1, value="10k"),
                fn("r-d", "led_resistor", 1, value="1000Ω"),
                fn("ldo", "ldo", 1, voltage="3V3"),
                fn("xtal", "crystal", 1, frequency="16M"),
                fn("sw", "reset_button", 1),
                fn("hdr", "header", 1, layout="2×3"),
            ]
        )
        selection = self.build(requirements)
        self.assertEqual(selection["unresolved"], [])
        parts = [c["partKey"] for c in selection["components"]]
        self.assertEqual(
            parts,
            [
                "LED_G", "C_100N", "C_100N", "C_10U",
                "R_5K1", "R_22R", "R_10K", "R_1K",
                "U_LDO", "XTAL", "SW", "HDR_2X3",
            ],
        )
        # Default (no-param) recipes are marked slightly lower confidence than exact matches.
        by_ref = {c["ref"]: c for c in selection["components"]}
        self.assertEqual(by_ref["SW1"]["confidence"], 0.9)
        self.assertEqual(by_ref["U1"]["confidence"], 1.0)

        # A header pins=6 + rows=2 is also the 2x3 header; pins=6 + rows=1 is HDR_6.
        single = self.build(make_requirements([fn("h", "header", 1, pins=6, rows=1)]))
        self.assertEqual(single["components"][0]["partKey"], "HDR_6")
        dual = self.build(make_requirements([fn("h", "header", 1, pins=6, rows=2)]))
        self.assertEqual(dual["components"][0]["partKey"], "HDR_2X3")
        by_part = self.build(make_requirements([fn("h", "header", 1, partKey="HDR_10")]))
        self.assertEqual(by_part["components"][0]["partKey"], "HDR_10")

    # -- CLI / determinism --------------------------------------------------

    def test_cli_is_deterministic_and_matches_example(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmpdir = Path(tmp)
            out1 = tmpdir / "nested" / "sel1.json"
            out2 = tmpdir / "sel2.json"
            for out in (out1, out2):
                proc = subprocess.run(
                    [
                        sys.executable,
                        str(SCRIPT),
                        "--input",
                        str(REQ_EXAMPLE),
                        "--out",
                        str(out),
                        "--catalog",
                        str(CATALOG_PATH),
                    ],
                    capture_output=True,
                    text=True,
                    encoding="utf-8",
                    cwd=str(ROOT),
                )
                self.assertEqual(proc.returncode, 0, proc.stderr)
                self.assertIn("components=30", proc.stdout)
            self.assertEqual(out1.read_bytes(), out2.read_bytes())
            self.assertEqual(out1.read_bytes(), SEL_EXAMPLE.read_bytes())

            # A tiny custom requirements file through the CLI.
            req_path = tmpdir / "req.json"
            req_path.write_text(
                json.dumps(
                    make_requirements(
                        [fn("c", "decoupling", 2, value="100nF"), fn("x", "fpga", 1)],
                        req_id="req-cli-check",
                    ),
                    ensure_ascii=False,
                    indent=2,
                ),
                encoding="utf-8",
            )
            out3 = tmpdir / "sel3.json"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--input",
                    str(req_path),
                    "--out",
                    str(out3),
                    "--catalog",
                    str(CATALOG_PATH),
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                cwd=str(ROOT),
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            result = json.loads(out3.read_text(encoding="utf-8"))
            self.assertEqual(result["schema"], "lceda-selection-v1")
            self.assertEqual(result["requirementsId"], "req-cli-check")
            self.assertEqual([c["ref"] for c in result["components"]], ["C1", "C2"])
            self.assertEqual(result["unresolved"][0]["reason"], "unsupported_function_kind")
            self.assertIn("unresolved", proc.stderr)

            # Invalid input schema -> exit code 2 and no output file.
            bad_req = tmpdir / "bad.json"
            bad_req.write_text(json.dumps({"schema": "wrong"}), encoding="utf-8")
            out4 = tmpdir / "sel4.json"
            proc = subprocess.run(
                [
                    sys.executable,
                    str(SCRIPT),
                    "--input",
                    str(bad_req),
                    "--out",
                    str(out4),
                    "--catalog",
                    str(CATALOG_PATH),
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                cwd=str(ROOT),
            )
            self.assertEqual(proc.returncode, 2)
            self.assertIn("error:", proc.stderr)
            self.assertFalse(out4.exists())

    def test_validation_rejects_bad_documents(self):
        good = make_requirements([fn("mcu", "mcu", 1, family="ATmega328P")])
        r2s.validate_requirements(good)

        bad_schema = copy.deepcopy(good)
        bad_schema["schema"] = "something-else"
        with self.assertRaises(r2s.RequirementsError):
            self.build(bad_schema)

        bad_functions = copy.deepcopy(good)
        bad_functions["functions"] = [{"id": "x", "kind": "mcu", "qty": 1}]
        with self.assertRaises(r2s.RequirementsError):
            self.build(bad_functions)

        duplicate_ids = copy.deepcopy(good)
        duplicate_ids["functions"].append(copy.deepcopy(duplicate_ids["functions"][0]))
        with self.assertRaises(r2s.RequirementsError):
            self.build(duplicate_ids)

        empty_functions = copy.deepcopy(good)
        empty_functions["functions"] = []
        with self.assertRaises(r2s.RequirementsError):
            self.build(empty_functions)

        bad_power = copy.deepcopy(good)
        bad_power["power"] = {"rails": []}
        with self.assertRaises(r2s.RequirementsError):
            self.build(bad_power)

        bad_catalog = copy.deepcopy(self.catalog)
        bad_catalog["parts"]["U_MCU"]["lcsc"] = "NOT-AN-LCSC"
        with self.assertRaises(r2s.CatalogError):
            r2s.validate_catalog(bad_catalog)

        duplicate_lcsc = copy.deepcopy(self.catalog)
        duplicate_lcsc["parts"]["U_USB"]["lcsc"] = duplicate_lcsc["parts"]["U_MCU"]["lcsc"]
        with self.assertRaises(r2s.CatalogError):
            r2s.validate_catalog(duplicate_lcsc)


if __name__ == "__main__":
    unittest.main(verbosity=2)
