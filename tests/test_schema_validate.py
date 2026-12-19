#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for schemas/*.schema.json + scripts/design/schema_validate.py.

Run:  python tests/test_schema_validate.py
Pure standard library (unittest); does not need jsonschema.

The test fixtures below are a tiny, self-consistent generic example ("5V LED
indicator board") used end-to-end:

    requirements  ->  selection (+ optional connections netlist)  ->  wiring-plan (2 clusters)
                  ->  page-plan (2 pages)  ->  pipeline-run summary (lceda-pipeline-run-v1)

It is intentionally NOT the UNO R3 project: no real LCSC code is invented
(lcsc is null), part keys are generic, and all geometry is on the 5-unit grid.
"""

import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
VALIDATOR = REPO_ROOT / "scripts" / "design" / "schema_validate.py"
SCHEMA_DIR = REPO_ROOT / "schemas"
sys.path.insert(0, str(REPO_ROOT / "scripts" / "design"))

import schema_validate as sv  # noqa: E402

SCHEMA_IDS = {
    "lceda-requirements-v1": "requirements.schema.json",
    "lceda-selection-v1": "selection.schema.json",
    "lceda-connections-v1": "connections.schema.json",
    "lceda-cluster-spec-v1": "cluster-spec.schema.json",
    "lceda-wiring-plan-v1": "wiring-plan.schema.json",
    "lceda-cluster-to-pages-v1": "page-plan.schema.json",
    "lceda-pipeline-run-v1": "pipeline-run.schema.json",
}


# ---------------------------------------------------------------------------
# Valid fixture builders (fresh deep copies each call)
# ---------------------------------------------------------------------------

def make_requirements():
    return {
        "schema": "lceda-requirements-v1",
        "id": "req-blinker-01",
        "title": "5V LED 指示板（通用示例）",
        "text": "用 2P 排针引入 5V 电源，经 1k 限流电阻点亮一颗红色 LED，用于演示通用流水线格式。",
        "power": {
            "rails": [
                {"name": "+5V", "voltage": 5, "current_mA": 20},
                {"name": "GND", "voltage": 0},
            ],
            "input": "外部 5V 电源（J1）",
        },
        "functions": [
            {"id": "F1", "kind": "led_indicator", "qty": 1, "params": {"color": "red", "forward_mA": 10}},
            {"id": "F2", "kind": "current_limit", "qty": 1, "params": {"resistance_ohm": 1000}},
            {"id": "F3", "kind": "power_header", "qty": 1, "params": {"pins": 2}},
        ],
        "interfaces": [
            {"id": "I1", "name": "PWR", "kind": "header-2p", "signals": ["+5V", "GND"]},
        ],
        "constraints": [
            {"id": "C1", "kind": "layout", "text": "R1 与 D1 同页，串联在 +5V 与 GND 之间"},
        ],
        "connections": [
            {"name": "+5V", "members": ["R1.1", "J1.1"]},
            {"name": "LED_A", "members": ["R1.2", "D1.1"]},
            {"name": "GND", "members": ["D1.2", "J1.2"]},
        ],
    }


def _selection_pin(n, name, x, y, side):
    return {"n": n, "name": name, "x": x, "y": y, "side": side}


def make_selection():
    return {
        "schema": "lceda-selection-v1",
        "id": "sel-blinker-01",
        "requirementsId": "req-blinker-01",
        "title": "5V LED 指示板选型（通用示例）",
        "components": [
            {
                "ref": "R1",
                "role": "led-resistor",
                "partKey": "RES_1K",
                "lcsc": None,
                "name": "1k 电阻",
                "mpn": None,
                "package": None,
                "symbol": None,
                "footprint": None,
                "libraryUuid": None,
                "pins": [
                    _selection_pin("1", "1", -20, 0, "left"),
                    _selection_pin("2", "2", 20, 0, "right"),
                ],
                "reason": "限流电阻：5V - LED 压降约 2V，10mA 对应约 1k（示例值）。",
                "confidence": 0.9,
                "source": "catalog:example#RES_1K",
            },
            {
                "ref": "D1",
                "role": "led-indicator",
                "partKey": "LED_RED",
                "lcsc": None,
                "name": "红色 LED",
                "mpn": None,
                "package": None,
                "symbol": None,
                "footprint": None,
                "libraryUuid": None,
                "pins": [
                    _selection_pin("1", "A", -20, 0, "left"),
                    _selection_pin("2", "K", 20, 0, "right"),
                ],
                "reason": "满足 F1 led_indicator。",
                "confidence": 0.85,
                "source": "catalog:example#LED_RED",
            },
            {
                "ref": "J1",
                "role": "power-header",
                "partKey": "HDR_1X02",
                "lcsc": None,
                "name": "2P 排针",
                "mpn": None,
                "package": None,
                "symbol": None,
                "footprint": None,
                "libraryUuid": None,
                "pins": [
                    _selection_pin("1", "1", -20, 10, "left"),
                    _selection_pin("2", "2", -20, -10, "left"),
                ],
                "reason": "满足 F3 power_header，引入 +5V/GND。",
                "confidence": 0.9,
                "source": "catalog:example#HDR_1X02",
            },
        ],
        "bom": [
            {"ref": "R1", "partKey": "RES_1K", "lcsc": None, "name": "1k 电阻", "qty": 1, "role": "led-resistor"},
            {"ref": "D1", "partKey": "LED_RED", "lcsc": None, "name": "红色 LED", "qty": 1, "role": "led-indicator"},
            {"ref": "J1", "partKey": "HDR_1X02", "lcsc": None, "name": "2P 排针", "qty": 1, "role": "power-header"},
        ],
        "assumptions": ["示例为通用教学案例，不对应真实工程；lcsc 留 null 表示未选料号。"],
        "unresolved": [],
        "nets": [
            {"name": "+5V", "members": ["R1.1", "J1.1"]},
            {"name": "LED_A", "members": ["R1.2", "D1.1"]},
            {"name": "GND", "members": ["D1.2", "J1.2"]},
        ],
    }


def make_connections():
    """Standalone explicit connection spec (lceda-connections-v1), same netlist as selection.nets."""
    return {
        "schema": "lceda-connections-v1",
        "title": "5V LED 指示板显式连接规格（通用示例）",
        "nets": [
            {"name": "+5V", "members": ["R1.1", "J1.1"], "type": "power"},
            {"name": "LED_A", "members": ["R1.2", "D1.1"], "type": "signal"},
            {"name": "GND", "members": ["D1.2", "J1.2"], "type": "ground"},
        ],
    }


def make_pipeline_run():
    """Run summary written by scripts/design/run_pipeline.py (lceda-pipeline-run-v1)."""
    return {
        "schema": "lceda-pipeline-run-v1",
        "requirements": "01-requirements.json",
        "selection": "02-selection.json",
        "wiringPlan": "04-wiring-plan.json",
        "pagePlan": "05-page-plan.json",
        "clusterAssignment": None,
        "components": 3,
        "selectionNets": 3,
        "selectionUnresolved": 0,
        "clusters": 2,
        "wiredNets": 5,
        "wiringUnresolved": 0,
        "wiringCrossings": 0,
        "pages": 2,
        "generated": [
            {
                "id": "c-led",
                "spec": "clusters/c-led.json",
                "src": "clusters/c-led.src.js",
                "js": "clusters/c-led.js",
                "ok": True,
                "errors": [],
                "counts": {"components": 2, "wireGroups": 3, "segments": 3, "flags": 2, "labels": 1},
            },
            {
                "id": "c-conn",
                "spec": "clusters/c-conn.json",
                "src": "clusters/c-conn.src.js",
                "js": None,
                "ok": True,
                "errors": [],
                "counts": {"components": 1, "wireGroups": 2, "segments": 2, "flags": 2, "labels": 0},
            },
        ],
    }


def make_cluster_led():
    return {
        "schema": "lceda-cluster-spec-v1",
        "id": "c-led",
        "name": "LED 指示簇",
        "page": 1,
        "pageName": "指示灯页",
        "box": [0, 0, 200, 140],
        "components": [
            {
                "ref": "R1",
                "partKey": "RES_1K",
                "lcsc": None,
                "name": "1k 电阻",
                "x": 60,
                "y": 60,
                "rotation": 0,
                "pins": [
                    {"n": "1", "name": "1", "x": -20, "y": 0, "side": "left"},
                    {"n": "2", "name": "2", "x": 20, "y": 0, "side": "right"},
                ],
            },
            {
                "ref": "D1",
                "partKey": "LED_RED",
                "lcsc": None,
                "name": "红色 LED",
                "x": 120,
                "y": 60,
                "rotation": 0,
                "pins": [
                    {"n": "1", "name": "A", "x": -20, "y": 0, "side": "left"},
                    {"n": "2", "name": "K", "x": 20, "y": 0, "side": "right"},
                ],
            },
        ],
        "nets": [
            {"name": "+5V", "members": ["R1.1"]},
            {"name": "LED_A", "members": ["R1.2", "D1.1"]},
            {"name": "GND", "members": ["D1.2"]},
        ],
        "wires": [
            {"key": "w_r1_5v", "net": "+5V", "segments": [[40, 60, 20, 60]]},
            {"key": "w_led_a", "net": "LED_A", "segments": [[80, 60, 100, 60]]},
            {"key": "w_gnd", "net": "GND", "segments": [[140, 60, 160, 60]]},
        ],
        "flags": [
            {"key": "F_5V", "type": "Power", "net": "+5V", "x": 20, "y": 60, "rot": 0, "showName": True},
            {"key": "F_GND", "type": "Ground", "net": "GND", "x": 160, "y": 60, "rot": 0, "showName": True},
        ],
        "labels": [
            {"net": "LED_A", "x": 90, "y": 60, "rot": 0},
        ],
    }


def make_cluster_conn():
    return {
        "schema": "lceda-cluster-spec-v1",
        "id": "c-conn",
        "name": "电源排针簇",
        "page": 2,
        "pageName": "接口页",
        "box": [0, 0, 120, 120],
        "components": [
            {
                "ref": "J1",
                "partKey": "HDR_1X02",
                "lcsc": None,
                "name": "2P 排针",
                "x": 60,
                "y": 60,
                "rotation": 0,
                "pins": [
                    {"n": "1", "name": "1", "x": -20, "y": 10, "side": "left"},
                    {"n": "2", "name": "2", "x": -20, "y": -10, "side": "left"},
                ],
            },
        ],
        "nets": [
            {"name": "+5V", "members": ["J1.1"]},
            {"name": "GND", "members": ["J1.2"]},
        ],
        "wires": [
            {"key": "w_j1_5v", "net": "+5V", "segments": [[40, 70, 20, 70]]},
            {"key": "w_j1_gnd", "net": "GND", "segments": [[40, 50, 20, 50]]},
        ],
        "flags": [
            {"key": "F_5V_2", "type": "Power", "net": "+5V", "x": 20, "y": 70, "rot": 0, "showName": True},
            {"key": "F_GND_2", "type": "Ground", "net": "GND", "x": 20, "y": 50, "rot": 0, "showName": True},
        ],
        "labels": [],
    }


def make_cluster_nc():
    """Optional L-077 fields: ncPins + components[].internalConnectedPins (4-pin tact switch canonical)."""
    return {
        "schema": "lceda-cluster-spec-v1",
        "id": "c-sw-nc",
        "name": "按键簇（内部短接 + NC）",
        "page": 1,
        "pageName": "P1",
        "box": [0, 0, 200, 160],
        "components": [
            {
                "ref": "SW1",
                "partKey": "SW_TACT_4P",
                "lcsc": None,
                "name": "四脚轻触按键",
                "x": 80,
                "y": 80,
                "rotation": 0,
                "internalConnectedPins": [["1", "2"], ["3", "4"]],
                "pins": [
                    {"n": "1", "x": -20, "y": 20, "side": "left"},
                    {"n": "2", "x": 20, "y": 20, "side": "right"},
                    {"n": "3", "x": -20, "y": -20, "side": "left"},
                    {"n": "4", "x": 20, "y": -20, "side": "right"},
                ],
            }
        ],
        "nets": [
            {"name": "+5V", "members": ["SW1.1"]},
            {"name": "GND", "members": ["SW1.3"]},
        ],
        "wires": [
            {"key": "w_sw1", "net": "+5V", "segments": [[20, 100, 60, 100]]},
            {"key": "w_sw3", "net": "GND", "segments": [[20, 60, 60, 60]]},
        ],
        "flags": [
            {"key": "F_5V", "type": "Power", "net": "+5V", "x": 20, "y": 100, "rot": 0, "showName": True},
            {"key": "F_GND", "type": "Ground", "net": "GND", "x": 20, "y": 60, "rot": 0, "showName": True},
        ],
        "labels": [],
        "ncPins": ["SW1.2", "SW1.4"],
    }


def make_wiring_plan():
    return {
        "schema": "lceda-wiring-plan-v1",
        "id": "wp-blinker-01",
        "title": "5V LED 指示板布线规划（通用示例）",
        "clusters": [make_cluster_led(), make_cluster_conn()],
        "unresolved": [],
        "summary": {"clusterCount": 2, "note": "generic example; no EDA write"},
    }


def make_page_plan():
    return {
        "schema": "lceda-cluster-to-pages-v1",
        "project": {
            "sourceProjectUuid": "example-source-uuid",
            "sourcePath": "examples/blinker/project.eprj3",
            "copyProjectUuid": "example-copy-uuid",
            "copyPath": "examples/blinker/copy.eprj3",
        },
        "strategy": {
            "pageCount": 2,
            "maxClustersPerPage": 3,
            "titleBlockPolicy": "only-detail-page",
        },
        "pages": [
            {
                "id": "P1",
                "name": "指示灯页",
                "clusters": ["c-led"],
                "components": ["R1", "D1"],
                "crossPageNets": ["+5V", "GND"],
                "showTitleBlock": False,
            },
            {
                "id": "P2",
                "name": "接口页",
                "clusters": ["c-conn"],
                "components": ["J1"],
                "crossPageNets": ["+5V", "GND"],
                "showTitleBlock": False,
            },
        ],
        "expected": {"netCount": 3, "connCount": 6, "drcTotal": 0},
    }


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def check(*docs, strict=False, cross=True):
    items = []
    for i, doc in enumerate(docs):
        name = doc.get("schema", "doc") if isinstance(doc, dict) else "doc"
        items.append(("%s#%d.json" % (name, i), doc))
    return sv.validate_documents(items, schema_dir=SCHEMA_DIR, strict=strict, cross=cross)


def file_rules(report, key="errors", index=0):
    return [e["rule"] for e in report["files"][index][key]]


def file_messages(report, key="errors", index=0):
    return [e["message"] for e in report["files"][index][key]]


def all_rules(report, key="errors"):
    found = []
    for entry in report["files"]:
        found.extend(e["rule"] for e in entry[key])
    for entry in report["crossChecks"]:
        found.extend(e["rule"] for e in entry[key])
    return found


def cross_rules(report, key="errors"):
    found = []
    for entry in report["crossChecks"]:
        found.extend(e["rule"] for e in entry[key])
    return found


# ---------------------------------------------------------------------------
# 1. Schema files themselves
# ---------------------------------------------------------------------------

class SchemaFileTests(unittest.TestCase):
    def test_all_schema_files_exist_and_parse(self):
        for schema_id, filename in SCHEMA_IDS.items():
            path = SCHEMA_DIR / filename
            self.assertTrue(path.exists(), "missing schema file %s" % path)
            schema = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(
                schema.get("$schema"),
                "https://json-schema.org/draft/2020-12/schema",
                filename,
            )
            self.assertEqual(schema.get("$id"), sv.SCHEMA_ID_BASE + filename, filename)
            self.assertTrue(schema.get("title"), filename)
            self.assertEqual(schema["properties"]["schema"]["const"], schema_id, filename)
            self.assertIn("schema", schema["required"], filename)
            self.assertEqual(sv.SCHEMA_FILES[schema_id], filename)

    def test_top_level_required_fields_match_contract(self):
        expected = {
            "requirements.schema.json": {
                "schema", "id", "title", "text", "power", "functions", "interfaces", "constraints",
            },
            "selection.schema.json": {
                "schema", "requirementsId", "components", "bom", "assumptions", "unresolved",
            },
            "connections.schema.json": {"schema", "nets"},
            "cluster-spec.schema.json": {
                "schema", "id", "name", "page", "pageName", "box", "components", "nets",
                "wires", "flags", "labels",
            },
            "wiring-plan.schema.json": {"schema", "clusters", "unresolved"},
            "page-plan.schema.json": {"schema", "project", "strategy", "pages", "expected"},
            "pipeline-run.schema.json": {
                "schema", "requirements", "selection", "wiringPlan", "pagePlan",
                "clusterAssignment", "components", "selectionNets", "selectionUnresolved",
                "clusters", "wiredNets", "wiringUnresolved", "wiringCrossings", "pages",
                "generated",
            },
        }
        for filename, required in expected.items():
            schema = json.loads((SCHEMA_DIR / filename).read_text(encoding="utf-8"))
            self.assertEqual(set(schema["required"]), required, filename)

    def test_enums_pin_flag_and_side(self):
        cluster = json.loads((SCHEMA_DIR / "cluster-spec.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(
            cluster["$defs"]["flag"]["properties"]["type"]["enum"],
            ["Power", "Ground", "AnalogGround", "ProtectGround"],
        )
        self.assertEqual(cluster["$defs"]["component"]["properties"]["rotation"]["enum"], [0, 90, 180, 270])
        self.assertEqual(cluster["$defs"]["flag"]["properties"]["rot"]["enum"], [0, 90, 180, 270])
        self.assertEqual(
            cluster["$defs"]["pin"]["properties"]["side"]["enum"],
            ["left", "right", "top", "bottom", None],
        )
        page = json.loads((SCHEMA_DIR / "page-plan.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(
            set(page["$defs"]["page"]["required"]),
            {"id", "name", "clusters", "components", "crossPageNets", "showTitleBlock"},
        )

    def test_pin_convention_is_documented(self):
        cluster = json.loads((SCHEMA_DIR / "cluster-spec.schema.json").read_text(encoding="utf-8"))
        pins_desc = cluster["$defs"]["component"]["properties"]["pins"]["description"]
        self.assertIn("未旋转", pins_desc)
        self.assertIn("R(270)", pins_desc)

    def test_l077_optional_nc_and_internal_short_fields_in_schema(self):
        cluster = json.loads((SCHEMA_DIR / "cluster-spec.schema.json").read_text(encoding="utf-8"))
        # top-level optional ncPins: unique "REF.pin" strings (same member pattern as nets[].members)
        self.assertIn("ncPins", cluster["properties"])
        self.assertNotIn("ncPins", cluster["required"])
        self.assertEqual(cluster["properties"]["ncPins"]["type"], "array")
        self.assertTrue(cluster["properties"]["ncPins"]["uniqueItems"])
        self.assertEqual(cluster["properties"]["ncPins"]["items"], {"$ref": "#/$defs/member"})
        # component-level optional internalConnectedPins: array of arrays of pin-number strings (>=2, unique)
        comp = cluster["$defs"]["component"]
        self.assertIn("internalConnectedPins", comp["properties"])
        self.assertNotIn("internalConnectedPins", comp["required"])
        icp = comp["properties"]["internalConnectedPins"]
        self.assertEqual(icp["type"], "array")
        self.assertEqual(icp["items"]["type"], "array")
        self.assertEqual(icp["items"]["minItems"], 2)
        self.assertTrue(icp["items"]["uniqueItems"])
        self.assertEqual(icp["items"]["items"]["type"], "string")
        # wire.note is accepted for multi-segment justification
        self.assertEqual(cluster["$defs"]["wire"]["properties"]["note"]["type"], "string")
        # all pre-existing required lists stay unchanged (backward compatibility)
        self.assertEqual(
            set(cluster["$defs"]["component"]["required"]),
            {"ref", "partKey", "name", "x", "y", "rotation", "pins"},
        )


# ---------------------------------------------------------------------------
# 2. Valid minimal examples
# ---------------------------------------------------------------------------

class ValidExampleTests(unittest.TestCase):
    def test_valid_requirements(self):
        report = check(make_requirements())
        self.assertTrue(report["ok"], report["files"][0]["errors"])
        self.assertEqual(report["summary"]["errors"], 0)
        self.assertEqual(report["summary"]["warnings"], 0)

    def test_valid_selection(self):
        report = check(make_selection())
        self.assertTrue(report["ok"], report["files"][0]["errors"])
        self.assertEqual(report["summary"]["warnings"], 0)

    def test_valid_cluster_spec(self):
        report = check(make_cluster_led())
        self.assertTrue(report["ok"], report["files"][0]["errors"])
        self.assertEqual(report["summary"]["warnings"], 0, report["files"][0]["warnings"])

    def test_valid_cluster_with_nc_and_internal_short_metadata(self):
        cluster = make_cluster_nc()
        cluster["wires"][0]["note"] = "rule15-①: multi-pin same-net tree"  # optional note accepted
        report = check(cluster)
        self.assertTrue(report["ok"], report["files"][0]["errors"])
        self.assertEqual(report["summary"]["warnings"], 0, report["files"][0]["warnings"])

    def test_valid_wiring_plan_with_nc_cluster(self):
        wiring = make_wiring_plan()
        wiring["clusters"].append(make_cluster_nc())
        # page-plan cross checks are not involved when only the wiring plan is validated
        report = check(wiring)
        self.assertTrue(report["ok"], report["files"][0]["errors"])

    def test_valid_wiring_plan(self):
        report = check(make_wiring_plan())
        self.assertTrue(report["ok"], report["files"][0]["errors"])
        self.assertEqual(report["summary"]["warnings"], 0, report["files"][0]["warnings"])

    def test_valid_page_plan(self):
        report = check(make_page_plan())
        self.assertTrue(report["ok"], report["files"][0]["errors"])
        self.assertEqual(report["summary"]["warnings"], 0, report["files"][0]["warnings"])

    def test_valid_connections(self):
        report = check(make_connections())
        self.assertTrue(report["ok"], report["files"][0]["errors"])
        self.assertEqual(report["summary"]["warnings"], 0, report["files"][0]["warnings"])

    def test_valid_end_to_end_all_stages_together(self):
        report = check(
            make_requirements(),
            make_selection(),
            make_connections(),
            make_wiring_plan(),
            make_page_plan(),
        )
        self.assertTrue(report["ok"], json.dumps(report, ensure_ascii=False, indent=1))
        self.assertEqual(report["summary"]["errors"], 0)
        self.assertEqual(report["summary"]["warnings"], 0, report["crossChecks"])
        self.assertEqual(len(report["files"]), 5)
        names = [c["name"] for c in report["crossChecks"]]
        self.assertIn("requirements -> selection", names)
        self.assertIn("connections -> selection", names)
        self.assertIn("connections -> wiring-plan", names)
        self.assertIn("selection -> wiring-plan", names)
        self.assertIn("requirements.connections -> wiring-plan", names)
        self.assertIn("wiring-plan -> page-plan", names)
        self.assertTrue(all(c["ok"] for c in report["crossChecks"]))

    def test_optional_selection_fields_may_be_omitted(self):
        selection = make_selection()
        for comp in selection["components"]:
            for key in ("lcsc", "mpn", "package", "symbol", "footprint", "libraryUuid"):
                comp.pop(key, None)
        report = check(selection)
        self.assertTrue(report["ok"], report["files"][0]["errors"])

    def test_requirements_accepts_object_constraints_and_string_interfaces(self):
        requirements = make_requirements()
        requirements["constraints"] = {"maxHeight_mm": 1.6, "mustUse": ["J1"]}
        requirements["interfaces"] = ["PWR 2P 排针"]
        requirements["interfaces"].append({"name": "no id needed"})
        requirements["functions"][0]["params"] = {}
        report = check(requirements)
        self.assertTrue(report["ok"], report["files"][0]["errors"])

    def test_grouped_bom_with_refs_is_accepted(self):
        selection = make_selection()
        selection["bom"] = [
            {"refs": ["R1"], "partKey": "RES_1K", "qty": 1},
            {"refs": ["D1"], "partKey": "LED_RED", "qty": 1},
            {"refs": ["J1"], "partKey": "HDR_1X02", "qty": 1},
        ]
        report = check(selection)
        self.assertTrue(report["ok"], report["files"][0]["errors"])
        self.assertEqual(report["summary"]["warnings"], 0, report["files"][0]["warnings"])

    def test_unresolved_accepts_strings_and_non_empty_objects(self):
        selection = make_selection()
        selection["unresolved"] = ["待确认 LED 颜色", {"functionId": "F2", "reason": "电阻精度未定"}]
        report = check(selection)
        self.assertTrue(report["ok"], report["files"][0]["errors"])
        wiring = make_wiring_plan()
        wiring["unresolved"] = [{"kind": "no-route", "reason": "示例"}, "manual review"]
        report = check(wiring)
        self.assertTrue(report["ok"], report["files"][0]["errors"])

    def test_detail_page_with_empty_clusters_is_valid(self):
        page_plan = make_page_plan()
        page_plan["strategy"]["pageCount"] = 3
        page_plan["pages"].append(
            {
                "id": "P3",
                "name": "项目明细表",
                "clusters": [],
                "components": [],
                "crossPageNets": [],
                "showTitleBlock": True,
            }
        )
        report = check(make_wiring_plan(), page_plan)
        self.assertTrue(report["ok"], json.dumps(report, ensure_ascii=False, indent=1))
        self.assertEqual(report["summary"]["warnings"], 0, report["crossChecks"])

    def test_page_plan_clusters_may_reference_cluster_names(self):
        page_plan = make_page_plan()
        page_plan["pages"][0]["clusters"] = ["LED 指示簇"]
        page_plan["pages"][1]["clusters"] = ["电源排针簇"]
        report = check(make_wiring_plan(), page_plan)
        self.assertTrue(report["ok"], json.dumps(report, ensure_ascii=False, indent=1))
        self.assertEqual(report["summary"]["errors"], 0)

    def test_cluster_id_may_be_integer(self):
        cluster = make_cluster_led()
        cluster["id"] = 1
        cluster["page"] = "P1"
        report = check(cluster)
        self.assertTrue(report["ok"], report["files"][0]["errors"])

    def test_extra_keys_are_allowed(self):
        cluster = make_cluster_led()
        cluster["title"] = "1  LED 指示簇"
        cluster["components"][0]["extraField"] = {"anything": [1, 2, 3]}
        cluster["wires"][0]["showName"] = False
        cluster["labels"][0]["align"] = 3
        cluster["flags"][0]["note"] = "Power rot0"
        report = check(cluster)
        self.assertTrue(report["ok"], report["files"][0]["errors"])


# ---------------------------------------------------------------------------
# 3. Schema-level rejections
# ---------------------------------------------------------------------------

class SchemaRejectionTests(unittest.TestCase):
    def test_missing_required_field_requirements(self):
        requirements = make_requirements()
        del requirements["power"]
        report = check(requirements)
        self.assertFalse(report["ok"])
        self.assertIn("schema.required", file_rules(report))
        self.assertTrue(any("'power'" in m for m in file_messages(report)))

    def test_missing_required_field_selection(self):
        selection = make_selection()
        del selection["components"]
        report = check(selection)
        self.assertIn("schema.required", file_rules(report))
        self.assertTrue(any("'components'" in m for m in file_messages(report)))

    def test_missing_required_field_cluster(self):
        cluster = make_cluster_led()
        del cluster["name"]
        report = check(cluster)
        self.assertIn("schema.required", file_rules(report))
        self.assertTrue(any("'name'" in m for m in file_messages(report)))

    def test_missing_required_field_wiring(self):
        wiring = make_wiring_plan()
        del wiring["unresolved"]
        report = check(wiring)
        self.assertIn("schema.required", file_rules(report))

    def test_missing_required_field_page_plan(self):
        page_plan = make_page_plan()
        del page_plan["expected"]
        report = check(page_plan)
        self.assertIn("schema.required", file_rules(report))
        self.assertTrue(any("'expected'" in m for m in file_messages(report)))

    def test_missing_nested_required_field(self):
        cluster = make_cluster_led()
        del cluster["flags"][0]["showName"]
        report = check(cluster)
        self.assertIn("schema.required", file_rules(report))
        self.assertTrue(any("showName" in m for m in file_messages(report)))

    def test_wrong_types_are_rejected(self):
        requirements = make_requirements()
        requirements["functions"][0]["qty"] = "1"
        report = check(requirements)
        self.assertIn("schema.type", file_rules(report))

        selection = make_selection()
        selection["components"][0]["confidence"] = 1.5
        report = check(selection)
        self.assertIn("schema.maximum", file_rules(report))

        cluster = make_cluster_led()
        cluster["wires"][0]["segments"] = [40, 60, 20, 60]
        report = check(cluster)
        self.assertIn("schema.type", file_rules(report))

        page_plan = make_page_plan()
        page_plan["pages"][0]["showTitleBlock"] = "false"
        report = check(page_plan)
        self.assertIn("schema.type", file_rules(report))

    def test_bad_enum_values_are_rejected(self):
        cluster = make_cluster_led()
        cluster["flags"][0]["type"] = "VCC"
        report = check(cluster)
        self.assertIn("schema.enum", file_rules(report))

        cluster = make_cluster_led()
        cluster["components"][0]["rotation"] = 45
        report = check(cluster)
        self.assertIn("schema.enum", file_rules(report))

        cluster = make_cluster_led()
        cluster["labels"][0]["rot"] = 33
        report = check(cluster)
        self.assertIn("schema.enum", file_rules(report))

    def test_wrong_schema_const_is_rejected(self):
        requirements = make_requirements()
        requirements["schema"] = "lceda-requirements-v2"
        report = check(requirements)
        self.assertIn("schema.unknown", file_rules(report))

        cluster = make_cluster_led()
        cluster["schema"] = "lceda-cluster-spec-v0"
        report = check(cluster)
        self.assertIn("schema.unknown", file_rules(report))

    def test_missing_schema_field_is_rejected(self):
        requirements = make_requirements()
        del requirements["schema"]
        report = check(requirements)
        self.assertIn("schema.missing", file_rules(report))

    def test_non_object_root_is_rejected(self):
        report = check([make_requirements()])
        self.assertIn("schema.root", file_rules(report))

    def test_unknown_top_level_schema_id_lists_known_ids(self):
        requirements = make_requirements()
        requirements["schema"] = "something-else"
        report = check(requirements)
        message = " ".join(file_messages(report))
        self.assertIn("lceda-requirements-v1", message)

    def test_empty_object_unresolved_is_rejected(self):
        selection = make_selection()
        selection["unresolved"] = [{}]
        report = check(selection)
        self.assertIn("schema.oneOf", file_rules(report))

    def test_box_must_have_four_numbers(self):
        cluster = make_cluster_led()
        cluster["box"] = [0, 0, 200]
        report = check(cluster)
        self.assertIn("schema.minItems", file_rules(report))

    def test_wiring_embedded_cluster_must_carry_schema_field(self):
        wiring = make_wiring_plan()
        del wiring["clusters"][0]["schema"]
        report = check(wiring)
        self.assertIn("schema.required", file_rules(report))
        self.assertTrue(any("'schema'" in m for m in file_messages(report)))

    def test_l077_nc_pins_and_internal_short_schema_rejections(self):
        cases = []

        def add(name, rule, fn):
            cases.append((name, rule, fn))

        def cluster():
            return make_cluster_nc()

        add("ncPins must be an array", "schema.type", lambda c: c.__setitem__("ncPins", "SW1.2"))
        add("ncPins entry must be REF.pin", "schema.pattern", lambda c: c.__setitem__("ncPins", ["SW1-2"]))
        add("ncPins entry must be a string", "schema.type", lambda c: c.__setitem__("ncPins", [2]))
        add("ncPins entries must be unique", "schema.uniqueItems", lambda c: c.__setitem__("ncPins", ["SW1.2", "SW1.2"]))
        add("internal group needs at least two pins", "schema.minItems",
            lambda c: c["components"][0].__setitem__("internalConnectedPins", [["1"]]))
        add("internal group pins must be strings", "schema.type",
            lambda c: c["components"][0].__setitem__("internalConnectedPins", [[1, 2]]))
        add("internal group pins must be unique", "schema.uniqueItems",
            lambda c: c["components"][0].__setitem__("internalConnectedPins", [["1", "1"]]))
        add("internalConnectedPins must be an array of arrays", "schema.type",
            lambda c: c["components"][0].__setitem__("internalConnectedPins", ["1", "2"]))
        add("wire note must be a string", "schema.type",
            lambda c: c["wires"][0].__setitem__("note", ["对齐"]))

        for name, expected_rule, fn in cases:
            with self.subTest(case=name):
                c = cluster()
                fn(c)
                report = check(c)
                self.assertFalse(report["ok"], name)
                self.assertIn(expected_rule, file_rules(report), name)


# ---------------------------------------------------------------------------
# 4. Cluster semantic checks
# ---------------------------------------------------------------------------

class ClusterSemanticTests(unittest.TestCase):
    def assertRule(self, report, rule, key="errors"):
        self.assertIn(rule, all_rules(report, key), json.dumps(report, ensure_ascii=False, indent=1))

    def test_bad_grid_wire_endpoint(self):
        cluster = make_cluster_led()
        cluster["wires"][0]["segments"] = [[40, 60, 23, 60]]
        report = check(cluster)
        self.assertFalse(report["ok"])
        self.assertRule(report, "cluster.grid")
        self.assertTrue(any("5-unit grid" in m for m in file_messages(report)))

    def test_bad_grid_flag(self):
        cluster = make_cluster_led()
        cluster["flags"][0]["x"] = 22
        report = check(cluster)
        self.assertRule(report, "cluster.grid")

    def test_bad_grid_label(self):
        cluster = make_cluster_led()
        cluster["labels"][0]["x"] = 91
        report = check(cluster)
        self.assertRule(report, "cluster.grid")

    def test_bad_grid_component_anchor(self):
        cluster = make_cluster_led()
        cluster["components"][0]["x"] = 62
        report = check(cluster)
        self.assertRule(report, "cluster.grid")

    def test_diagonal_wire_is_rejected(self):
        cluster = make_cluster_led()
        cluster["wires"][1]["segments"] = [[80, 60, 100, 65]]
        report = check(cluster)
        self.assertRule(report, "cluster.wire_orthogonal")

    def test_zero_length_wire_is_rejected(self):
        cluster = make_cluster_led()
        cluster["wires"][1]["segments"] = [[80, 60, 80, 60]]
        report = check(cluster)
        self.assertRule(report, "cluster.wire_zero")

    def test_wire_unknown_net_is_rejected(self):
        cluster = make_cluster_led()
        cluster["wires"][1]["net"] = "LED_B"
        report = check(cluster)
        self.assertRule(report, "cluster.wire_net_unknown")

    def test_net_member_unknown_ref_is_rejected(self):
        cluster = make_cluster_led()
        cluster["nets"][1]["members"] = ["R1.2", "D9.1"]
        report = check(cluster)
        self.assertRule(report, "cluster.net_member_ref")

    def test_net_member_unknown_pin_is_rejected(self):
        cluster = make_cluster_led()
        cluster["nets"][1]["members"] = ["R1.2", "D1.9"]
        report = check(cluster)
        self.assertRule(report, "cluster.net_member_pin")

    def test_net_member_bad_format_is_rejected(self):
        cluster = make_cluster_led()
        cluster["nets"][1]["members"] = ["R1.2", "D1-1"]
        report = check(cluster)
        self.assertRule(report, "schema.pattern")

    def test_duplicate_pin_number_is_rejected(self):
        cluster = make_cluster_led()
        cluster["components"][0]["pins"][1]["n"] = "1"
        report = check(cluster)
        self.assertRule(report, "cluster.pin_duplicate")

    def test_duplicate_component_ref_is_rejected(self):
        cluster = make_cluster_led()
        cluster["components"][1]["ref"] = "R1"
        report = check(cluster)
        self.assertRule(report, "cluster.component_ref")

    def test_pin_coincidence_is_rejected(self):
        cluster = make_cluster_led()
        cluster["components"][1]["x"] = 100  # D1.1 world (80,60) == R1.2 world (80,60)
        report = check(cluster)
        self.assertRule(report, "cluster.pin_coincide")

    def test_pin_in_two_nets_is_rejected(self):
        cluster = make_cluster_led()
        cluster["nets"][1]["members"].append("R1.1")
        report = check(cluster)
        self.assertRule(report, "cluster.pin_multi_net")

    def test_duplicate_net_name_is_rejected(self):
        cluster = make_cluster_led()
        cluster["nets"].append({"name": "GND", "members": ["D1.2"]})
        report = check(cluster)
        self.assertRule(report, "cluster.net_duplicate")

    def test_flag_not_on_wire_endpoint_is_rejected(self):
        cluster = make_cluster_led()
        cluster["flags"][0]["x"] = 30  # on the wire interior, not an endpoint
        report = check(cluster)
        self.assertRule(report, "cluster.flag_anchor")

    def test_flag_on_wire_of_other_net_is_rejected(self):
        cluster = make_cluster_led()
        cluster["flags"][0]["net"] = "GND"
        cluster["flags"][0]["x"] = 20  # endpoint of the +5V wire, not GND
        report = check(cluster)
        self.assertRule(report, "cluster.flag_anchor")

    def test_flag_unknown_net_is_rejected(self):
        cluster = make_cluster_led()
        cluster["flags"][0]["net"] = "+3V3"
        report = check(cluster)
        self.assertRule(report, "cluster.flag_net_unknown")

    def test_flag_on_device_pin_is_rejected(self):
        cluster = make_cluster_led()
        # R1.1 world is (40,60); make it a GND wire endpoint with a flag there.
        cluster["wires"].append({"key": "w_bad", "net": "GND", "segments": [[40, 60, 40, 80]]})
        cluster["flags"].append(
            {"key": "F_BAD", "type": "Ground", "net": "GND", "x": 40, "y": 60, "rot": 0, "showName": True}
        )
        report = check(cluster)
        self.assertRule(report, "cluster.flag_pin_coincide")

    def test_flag_on_rotated_pin_world_position_is_rejected(self):
        # C1 at (60,100) rot270: pin1 (-20,0) -> world (60,120), pin2 (20,0) -> world (60,80).
        # The flag at (60,80) coincides with C1.2 only when the rotation is applied.
        cluster = {
            "schema": "lceda-cluster-spec-v1",
            "id": "c-rot",
            "name": "rot270 pin test",
            "page": 1,
            "pageName": "P1",
            "box": [0, 0, 120, 160],
            "components": [
                {
                    "ref": "C1",
                    "partKey": "CAP_100N",
                    "name": "100nF",
                    "x": 60,
                    "y": 100,
                    "rotation": 270,
                    "pins": [
                        {"n": "1", "x": -20, "y": 0, "side": "left"},
                        {"n": "2", "x": 20, "y": 0, "side": "right"},
                    ],
                }
            ],
            "nets": [{"name": "GND", "members": ["C1.2"]}],
            "wires": [{"key": "w1", "net": "GND", "segments": [[60, 80, 60, 60]]}],
            "flags": [{"key": "FG", "type": "Ground", "net": "GND", "x": 60, "y": 80, "rot": 0, "showName": True}],
            "labels": [],
        }
        report = check(cluster)
        self.assertRule(report, "cluster.flag_pin_coincide")
        self.assertTrue(any("C1.2" in m for m in file_messages(report)))

    def test_rotation_helper_matches_uno_verified_convention(self):
        self.assertEqual(sv._rotate(-20, 0, 270), (0.0, 20.0))
        self.assertEqual(sv._rotate(20, 0, 270), (0.0, -20.0))
        self.assertEqual(sv._rotate(-20, 0, 90), (0.0, -20.0))
        self.assertEqual(sv._rotate(20, 0, 180), (-20.0, 0.0))

    def test_label_coincidence_is_rejected(self):
        cluster = make_cluster_led()
        cluster["labels"].append({"net": "LED_A", "x": 90, "y": 60, "rot": 0})
        report = check(cluster)
        self.assertRule(report, "cluster.label_coincide")

    def test_label_unknown_net_is_rejected(self):
        cluster = make_cluster_led()
        cluster["labels"][0]["net"] = "NOPE"
        report = check(cluster)
        self.assertRule(report, "cluster.label_net_unknown")

    def test_disconnected_wire_group_is_rejected(self):
        cluster = make_cluster_led()
        cluster["wires"][2]["segments"] = [[140, 60, 160, 60], [170, 60, 170, 40]]
        report = check(cluster)
        self.assertRule(report, "cluster.wire_disconnected")

    def test_wire_cycle_is_rejected(self):
        cluster = make_cluster_led()
        cluster["wires"][2]["segments"] = [
            [140, 60, 160, 60],
            [160, 60, 160, 40],
            [160, 40, 140, 40],
            [140, 40, 140, 60],
        ]
        report = check(cluster)
        self.assertRule(report, "cluster.wire_cycle")

    def test_duplicate_segment_is_rejected(self):
        cluster = make_cluster_led()
        cluster["wires"].append({"key": "w_dup", "net": "LED_A", "segments": [[80, 60, 100, 60]]})
        report = check(cluster)
        self.assertRule(report, "cluster.segment_duplicate")

    def test_collinear_overlap_is_rejected(self):
        cluster = make_cluster_led()
        cluster["wires"].append({"key": "w_overlap", "net": "LED_A", "segments": [[80, 60, 90, 60]]})
        report = check(cluster)
        self.assertRule(report, "cluster.segment_overlap")

    def test_endpoint_on_segment_interior_is_rejected(self):
        cluster = make_cluster_led()
        cluster["wires"].append({"key": "w_t", "net": "LED_A", "segments": [[90, 60, 90, 80]]})
        report = check(cluster)
        self.assertRule(report, "cluster.endpoint_on_segment")

    def test_wire_key_must_be_unique(self):
        cluster = make_cluster_led()
        cluster["wires"][1]["key"] = "w_r1_5v"
        report = check(cluster)
        self.assertRule(report, "cluster.wire_key_duplicate")

    def test_flag_key_must_be_unique(self):
        cluster = make_cluster_led()
        cluster["flags"][1]["key"] = "F_5V"
        report = check(cluster)
        self.assertRule(report, "cluster.flag_key_duplicate")

    def test_box_geometry_must_be_positive_area(self):
        cluster = make_cluster_led()
        cluster["box"] = [200, 140, 0, 0]
        report = check(cluster)
        self.assertRule(report, "cluster.box")

    def test_box_containment_is_a_warning_not_an_error(self):
        cluster = make_cluster_led()
        cluster["components"][0]["x"] = 10  # R1.1 world (-10,60) leaves the box
        report = check(cluster)
        self.assertTrue(report["ok"], report["files"][0]["errors"])
        self.assertIn("cluster.outside_box", file_rules(report, "warnings"))
        strict = check(cluster, strict=True)
        self.assertFalse(strict["ok"])

    def test_label_off_wire_is_a_warning_not_an_error(self):
        cluster = make_cluster_led()
        cluster["labels"][0]["x"] = 110
        cluster["labels"][0]["y"] = 80
        report = check(cluster)
        self.assertTrue(report["ok"], report["files"][0]["errors"])
        self.assertIn("cluster.label_off_wire", file_rules(report, "warnings"))

    def test_pin_off_grid_absolute_is_a_warning(self):
        cluster = make_cluster_led()
        cluster["components"][0]["pins"][0]["x"] = -17  # world 43,60 off grid
        report = check(cluster)
        self.assertTrue(report["ok"], report["files"][0]["errors"])
        self.assertIn("cluster.pin_grid", file_rules(report, "warnings"))


# ---------------------------------------------------------------------------
# 5. Selection semantic checks
# ---------------------------------------------------------------------------

class SelectionSemanticTests(unittest.TestCase):
    def test_duplicate_component_ref(self):
        selection = make_selection()
        selection["components"][1]["ref"] = "R1"
        report = check(selection)
        self.assertIn("selection.component_ref", file_rules(report))

    def test_duplicate_pin_number(self):
        selection = make_selection()
        selection["components"][0]["pins"][1]["n"] = "1"
        report = check(selection)
        self.assertIn("selection.pin_duplicate", file_rules(report))

    def test_bom_unknown_ref(self):
        selection = make_selection()
        selection["bom"][0]["ref"] = "R9"
        report = check(selection)
        self.assertIn("selection.bom_unknown_ref", file_rules(report))

    def test_bom_qty_mismatch(self):
        selection = make_selection()
        selection["bom"][0]["qty"] = 2
        report = check(selection)
        self.assertIn("selection.bom_qty", file_rules(report))

    def test_bom_duplicate_ref(self):
        selection = make_selection()
        selection["bom"].append({"ref": "R1", "partKey": "RES_1K", "qty": 1})
        report = check(selection)
        self.assertIn("selection.bom_duplicate_ref", file_rules(report))

    def test_bom_coverage_warning(self):
        selection = make_selection()
        selection["bom"] = selection["bom"][:2]
        report = check(selection)
        self.assertTrue(report["ok"], report["files"][0]["errors"])
        self.assertIn("selection.bom_coverage", file_rules(report, "warnings"))

    def test_grouped_bom_qty_mismatch(self):
        selection = make_selection()
        selection["bom"] = [{"refs": ["R1", "D1"], "partKey": "X", "qty": 3}, {"ref": "J1", "qty": 1}]
        report = check(selection)
        self.assertIn("selection.bom_qty", file_rules(report))

    def test_placeholder_lcsc_only_warns(self):
        selection = make_selection()
        selection["components"][0]["lcsc"] = "C000000"
        report = check(selection)
        self.assertTrue(report["ok"], report["files"][0]["errors"])
        self.assertIn("selection.placeholder_lcsc", file_rules(report, "warnings"))

    def test_net_member_unknown_ref(self):
        selection = make_selection()
        selection["nets"][0]["members"] = ["R1.1", "J9.1"]
        report = check(selection)
        self.assertIn("selection.net_member_ref", file_rules(report))

    def test_net_member_unknown_pin(self):
        selection = make_selection()
        selection["nets"][0]["members"] = ["R1.1", "J1.7"]
        report = check(selection)
        self.assertIn("selection.net_member_pin", file_rules(report))

    def test_pin_in_two_nets(self):
        selection = make_selection()
        selection["nets"][0]["members"].append("D1.2")
        report = check(selection)
        self.assertIn("selection.pin_multi_net", file_rules(report))

    def test_duplicate_net_name(self):
        selection = make_selection()
        selection["nets"].append({"name": "GND", "members": ["J1.2"]})
        report = check(selection)
        self.assertIn("selection.net_duplicate", file_rules(report))

    def test_confidence_range(self):
        selection = make_selection()
        selection["components"][0]["confidence"] = -0.1
        report = check(selection)
        self.assertIn("schema.minimum", file_rules(report))

    def test_confidence_must_be_number(self):
        selection = make_selection()
        selection["components"][0]["confidence"] = "high"
        report = check(selection)
        self.assertIn("schema.type", file_rules(report))


# ---------------------------------------------------------------------------
# 6. Requirements semantic checks
# ---------------------------------------------------------------------------

class RequirementsSemanticTests(unittest.TestCase):
    def test_duplicate_function_id(self):
        requirements = make_requirements()
        requirements["functions"][1]["id"] = "F1"
        report = check(requirements)
        self.assertIn("requirements.function_id_duplicate", file_rules(report))

    def test_duplicate_rail_name(self):
        requirements = make_requirements()
        requirements["power"]["rails"].append({"name": "+5V", "voltage": 5})
        report = check(requirements)
        self.assertIn("requirements.rail_duplicate", file_rules(report))

    def test_duplicate_interface_id(self):
        requirements = make_requirements()
        requirements["interfaces"].append({"id": "I1", "name": "dup"})
        report = check(requirements)
        self.assertIn("requirements.interface_id_duplicate", file_rules(report))

    def test_duplicate_constraint_id(self):
        requirements = make_requirements()
        requirements["constraints"].append({"id": "C1", "kind": "x", "text": "dup"})
        report = check(requirements)
        self.assertIn("requirements.constraint_id_duplicate", file_rules(report))

    def test_connection_member_duplicate(self):
        requirements = make_requirements()
        requirements["connections"][0]["members"].append("R1.1")
        report = check(requirements)
        self.assertIn("requirements.net_member_duplicate", file_rules(report))

    def test_pin_in_two_connections(self):
        requirements = make_requirements()
        requirements["connections"][1]["members"].append("R1.1")
        report = check(requirements)
        self.assertIn("requirements.pin_multi_net", file_rules(report))

    def test_connection_member_format(self):
        requirements = make_requirements()
        requirements["connections"][0]["members"] = ["R1"]
        report = check(requirements)
        self.assertIn("schema.pattern", file_rules(report))

    def test_functions_need_params_object(self):
        requirements = make_requirements()
        del requirements["functions"][0]["params"]
        report = check(requirements)
        self.assertIn("schema.required", file_rules(report))

    def test_qty_must_be_positive_integer(self):
        requirements = make_requirements()
        requirements["functions"][0]["qty"] = 0
        report = check(requirements)
        self.assertIn("schema.minimum", file_rules(report))

    def test_rails_need_name_and_voltage(self):
        requirements = make_requirements()
        del requirements["power"]["rails"][0]["voltage"]
        report = check(requirements)
        self.assertIn("schema.required", file_rules(report))

    def test_current_mA_is_optional(self):
        requirements = make_requirements()
        del requirements["power"]["rails"][0]["current_mA"]
        report = check(requirements)
        self.assertTrue(report["ok"], report["files"][0]["errors"])


# ---------------------------------------------------------------------------
# 6b. Connections (standalone explicit netlist) semantic + cross-file checks
# ---------------------------------------------------------------------------

class ConnectionsTests(unittest.TestCase):
    def test_title_and_type_are_optional(self):
        connections = make_connections()
        del connections["title"]
        for net in connections["nets"]:
            del net["type"]
        report = check(connections)
        self.assertTrue(report["ok"], report["files"][0]["errors"])
        self.assertEqual(report["summary"]["warnings"], 0)

    def test_nets_is_required(self):
        connections = make_connections()
        del connections["nets"]
        report = check(connections)
        self.assertIn("schema.required", file_rules(report))
        self.assertTrue(any("'nets'" in m for m in file_messages(report)))

    def test_net_members_must_not_be_empty(self):
        connections = make_connections()
        connections["nets"][0]["members"] = []
        report = check(connections)
        self.assertIn("schema.minItems", file_rules(report))

    def test_duplicate_net_name(self):
        connections = make_connections()
        connections["nets"].append({"name": "GND", "members": ["D1.2"]})
        report = check(connections)
        self.assertIn("connections.net_duplicate", file_rules(report))

    def test_duplicate_member_in_net(self):
        connections = make_connections()
        connections["nets"][0]["members"].append("R1.1")
        report = check(connections)
        self.assertIn("connections.net_member_duplicate", file_rules(report))

    def test_member_format_must_be_ref_pin(self):
        connections = make_connections()
        connections["nets"][0]["members"] = ["R1"]
        report = check(connections)
        self.assertIn("schema.pattern", file_rules(report))

    def test_pin_in_two_nets(self):
        connections = make_connections()
        connections["nets"][1]["members"].append("R1.1")
        report = check(connections)
        self.assertIn("connections.pin_multi_net", file_rules(report))

    def test_title_must_be_string(self):
        connections = make_connections()
        connections["title"] = 123
        report = check(connections)
        self.assertIn("schema.type", file_rules(report))

    def test_type_must_be_string(self):
        connections = make_connections()
        connections["nets"][0]["type"] = 5
        report = check(connections)
        self.assertIn("schema.type", file_rules(report))

    def test_valid_connections_with_selection(self):
        report = check(make_selection(), make_connections())
        self.assertTrue(report["ok"], json.dumps(report, ensure_ascii=False, indent=1))
        self.assertEqual(report["summary"]["warnings"], 0, report["crossChecks"])
        paired = [c for c in report["crossChecks"] if c["name"] == "connections -> selection"]
        self.assertEqual(len(paired), 1)
        self.assertIn("6/6 members resolve", paired[0]["detail"])

    def test_connections_unknown_ref_against_selection(self):
        connections = make_connections()
        connections["nets"][0]["members"].append("X9.1")
        report = check(make_selection(), connections)
        self.assertFalse(report["ok"])
        self.assertIn("cross.connection_ref_unknown", cross_rules(report))

    def test_connections_unknown_pin_against_selection(self):
        connections = make_connections()
        connections["nets"][1]["members"] = ["R1.2", "D1.9"]
        report = check(make_selection(), connections)
        self.assertFalse(report["ok"])
        self.assertIn("cross.connection_pin_unknown", cross_rules(report))

    def test_connections_vs_selection_nets_mismatch_warns(self):
        connections = make_connections()
        connections["nets"][0]["members"] = ["R1.1"]  # J1.1 dropped
        report = check(make_selection(), connections)
        self.assertTrue(report["ok"], cross_rules(report))
        warnings = cross_rules(report, "warnings")
        self.assertIn("cross.connection_selection_mismatch", warnings)

    def test_connections_vs_selection_nets_extra_net_warns(self):
        connections = make_connections()
        connections["nets"][1]["name"] = "LED_X"  # renamed; members still valid
        report = check(make_selection(), connections)
        self.assertTrue(report["ok"], cross_rules(report))
        warnings = cross_rules(report, "warnings")
        self.assertIn("cross.connection_selection_mismatch", warnings)

    def test_valid_connections_with_wiring_plan(self):
        report = check(make_connections(), make_wiring_plan())
        self.assertTrue(report["ok"], json.dumps(report, ensure_ascii=False, indent=1))
        self.assertEqual(report["summary"]["warnings"], 0, report["crossChecks"])
        paired = [c for c in report["crossChecks"] if c["name"] == "connections -> wiring-plan"]
        self.assertEqual(len(paired), 1)
        self.assertIn("3/3 net(s) match exactly", paired[0]["detail"])

    def test_connections_net_missing_from_wiring_warns(self):
        connections = make_connections()
        connections["nets"][1]["name"] = "LED_X"  # wiring has LED_A instead
        report = check(connections, make_wiring_plan())
        self.assertTrue(report["ok"], cross_rules(report))
        self.assertIn("cross.connections_net_missing", cross_rules(report, "warnings"))

    def test_connections_net_member_mismatch_with_wiring_warns(self):
        connections = make_connections()
        connections["nets"][0]["members"] = ["R1.1"]  # wiring +5V also has J1.1
        report = check(connections, make_wiring_plan())
        self.assertTrue(report["ok"], cross_rules(report))
        warnings = cross_rules(report, "warnings")
        self.assertIn("cross.connections_net_mismatch", warnings)

    def test_connections_pairs_with_own_selection_among_many(self):
        connections = make_connections()
        other = make_selection()
        other["id"] = "sel-other"
        for comp in other["components"]:
            comp["ref"] = comp["ref"] + "_X"
        for line in other["bom"]:
            line["ref"] = line["ref"] + "_X"
        for net in other["nets"]:
            net["members"] = [
                m.split(".", 1)[0] + "_X." + m.split(".", 1)[1] for m in net["members"]
            ]
        report = check(other, make_selection(), connections, make_wiring_plan())
        self.assertTrue(report["ok"], json.dumps(report, ensure_ascii=False, indent=1))
        paired = [c for c in report["crossChecks"] if c["name"] == "connections -> selection"]
        self.assertEqual(len(paired), 1)
        self.assertIn("6/6 members resolve", paired[0]["detail"])
        self.assertEqual(report["summary"]["warnings"], 0, report["crossChecks"])

    def test_connections_for_different_refs_with_single_selection_reports_unknown_refs(self):
        connections = make_connections()
        for net in connections["nets"]:
            net["members"] = [
                m.split(".", 1)[0] + "_Z." + m.split(".", 1)[1] for m in net["members"]
            ]
        report = check(make_selection(), connections)
        self.assertFalse(report["ok"])
        self.assertIn("cross.connection_ref_unknown", cross_rules(report))

    def test_connections_unrelated_to_all_selections_is_skipped(self):
        connections = make_connections()
        for net in connections["nets"]:
            net["members"] = [
                m.split(".", 1)[0] + "_Z." + m.split(".", 1)[1] for m in net["members"]
            ]
        other = make_selection()
        other["id"] = "sel-other"
        for comp in other["components"]:
            comp["ref"] = comp["ref"] + "_X"
        for line in other["bom"]:
            line["ref"] = line["ref"] + "_X"
        for net in other["nets"]:
            net["members"] = [
                m.split(".", 1)[0] + "_X." + m.split(".", 1)[1] for m in net["members"]
            ]
        report = check(make_selection(), other, connections)
        self.assertTrue(report["ok"], json.dumps(report, ensure_ascii=False, indent=1))
        details = [c["detail"] for c in report["crossChecks"]]
        self.assertTrue(any("skipped" in d for d in details), details)


# ---------------------------------------------------------------------------
# 7. Wiring-plan semantic checks
# ---------------------------------------------------------------------------

class WiringPlanSemanticTests(unittest.TestCase):
    def test_duplicate_cluster_id(self):
        wiring = make_wiring_plan()
        wiring["clusters"][1]["id"] = "c-led"
        report = check(wiring)
        self.assertIn("wiring.cluster_id_duplicate", file_rules(report))

    def test_component_ref_unique_across_clusters(self):
        wiring = make_wiring_plan()
        wiring["clusters"][1]["components"][0]["ref"] = "R1"
        report = check(wiring)
        self.assertIn("wiring.component_ref_duplicate", file_rules(report))

    def test_embedded_cluster_is_semantically_checked(self):
        wiring = make_wiring_plan()
        wiring["clusters"][1]["wires"][0]["segments"] = [[40, 70, 20, 73]]
        report = check(wiring)
        rules = file_rules(report)
        self.assertIn("cluster.grid", rules)
        self.assertIn("cluster.wire_orthogonal", rules)
        # path must point into the embedded cluster
        messages = [e["path"] for e in report["files"][0]["errors"]]
        self.assertTrue(any(p.startswith("$.clusters[1]") for p in messages), messages)

    def test_page_name_mismatch_is_warning(self):
        wiring = make_wiring_plan()
        wiring["clusters"][1]["page"] = 1
        report = check(wiring)
        self.assertTrue(report["ok"], report["files"][0]["errors"])
        self.assertIn("wiring.page_name_mismatch", file_rules(report, "warnings"))

    def test_duplicate_cluster_name_is_warning(self):
        wiring = make_wiring_plan()
        wiring["clusters"][1]["name"] = wiring["clusters"][0]["name"]
        report = check(wiring)
        self.assertTrue(report["ok"], report["files"][0]["errors"])
        self.assertIn("wiring.cluster_name_duplicate", file_rules(report, "warnings"))

    def test_unresolved_entry_must_be_string_or_nonempty_object(self):
        wiring = make_wiring_plan()
        wiring["unresolved"] = [{}]
        report = check(wiring)
        self.assertIn("schema.oneOf", file_rules(report))


# ---------------------------------------------------------------------------
# 8. Page-plan semantic checks
# ---------------------------------------------------------------------------

class PagePlanSemanticTests(unittest.TestCase):
    def test_page_count_must_match_pages_length(self):
        page_plan = make_page_plan()
        page_plan["strategy"]["pageCount"] = 3
        report = check(page_plan)
        self.assertIn("pageplan.page_count", file_rules(report))

    def test_max_clusters_per_page_is_enforced(self):
        page_plan = make_page_plan()
        page_plan["strategy"]["pageCount"] = 1
        page_plan["strategy"]["maxClustersPerPage"] = 1
        page_plan["pages"] = [
            {
                "id": "P1",
                "name": "全部",
                "clusters": ["c-led", "c-conn"],
                "components": ["R1", "D1", "J1"],
                "crossPageNets": [],
                "showTitleBlock": False,
            }
        ]
        report = check(page_plan)
        self.assertIn("pageplan.max_clusters", file_rules(report))

    def test_titleblock_policy_only_detail_page(self):
        page_plan = make_page_plan()
        page_plan["pages"][0]["showTitleBlock"] = True
        page_plan["pages"][1]["showTitleBlock"] = True
        report = check(page_plan)
        self.assertIn("pageplan.titleblock_policy", file_rules(report))

    def test_titleblock_policy_all(self):
        page_plan = make_page_plan()
        page_plan["strategy"]["titleBlockPolicy"] = "all"
        report = check(page_plan)
        self.assertIn("pageplan.titleblock_policy", file_rules(report))

    def test_titleblock_policy_none(self):
        page_plan = make_page_plan()
        page_plan["strategy"]["titleBlockPolicy"] = "none"
        page_plan["pages"][0]["showTitleBlock"] = True
        report = check(page_plan)
        self.assertIn("pageplan.titleblock_policy", file_rules(report))

    def test_unknown_titleblock_policy_only_warns(self):
        page_plan = make_page_plan()
        page_plan["strategy"]["titleBlockPolicy"] = "custom-policy"
        report = check(page_plan)
        self.assertTrue(report["ok"], report["files"][0]["errors"])
        self.assertIn("pageplan.titleblock_policy_unknown", file_rules(report, "warnings"))

    def test_duplicate_page_id(self):
        page_plan = make_page_plan()
        page_plan["pages"][1]["id"] = "P1"
        report = check(page_plan)
        self.assertIn("pageplan.page_id_duplicate", file_rules(report))

    def test_duplicate_page_name(self):
        page_plan = make_page_plan()
        page_plan["pages"][1]["name"] = page_plan["pages"][0]["name"]
        report = check(page_plan)
        self.assertIn("pageplan.page_name_duplicate", file_rules(report))

    def test_duplicate_entries_within_page(self):
        page_plan = make_page_plan()
        page_plan["pages"][0]["crossPageNets"] = ["+5V", "+5V"]
        report = check(page_plan)
        self.assertIn("pageplan.duplicate_entry", file_rules(report))

    def test_component_on_two_pages(self):
        page_plan = make_page_plan()
        page_plan["pages"][1]["components"].append("R1")
        report = check(page_plan)
        self.assertIn("pageplan.component_duplicate", file_rules(report))

    def test_cluster_on_two_pages(self):
        page_plan = make_page_plan()
        page_plan["pages"][1]["clusters"].append("c-led")
        report = check(page_plan)
        self.assertIn("pageplan.cluster_duplicate", file_rules(report))

    def test_expected_drc_positive_warns(self):
        page_plan = make_page_plan()
        page_plan["expected"]["drcTotal"] = 2
        report = check(page_plan)
        self.assertTrue(report["ok"], report["files"][0]["errors"])
        self.assertIn("pageplan.drc_expected", file_rules(report, "warnings"))

    def test_empty_non_detail_page_warns(self):
        page_plan = make_page_plan()
        page_plan["pages"][1]["clusters"] = []
        page_plan["pages"][1]["components"] = []
        report = check(page_plan)
        self.assertTrue(report["ok"], report["files"][0]["errors"])
        self.assertIn("pageplan.empty_page", file_rules(report, "warnings"))

    def test_expected_negative_value_is_schema_error(self):
        page_plan = make_page_plan()
        page_plan["expected"]["netCount"] = -1
        report = check(page_plan)
        self.assertIn("schema.minimum", file_rules(report))

    def test_strategy_requires_all_three_fields(self):
        page_plan = make_page_plan()
        del page_plan["strategy"]["titleBlockPolicy"]
        report = check(page_plan)
        self.assertIn("schema.required", file_rules(report))

    def test_project_requires_source_uuid(self):
        page_plan = make_page_plan()
        del page_plan["project"]["sourceProjectUuid"]
        report = check(page_plan)
        self.assertIn("schema.required", file_rules(report))


# ---------------------------------------------------------------------------
# 8b. Pipeline-run summary (lceda-pipeline-run-v1, written by run_pipeline.py)
# ---------------------------------------------------------------------------

class PipelineRunTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write_pipeline_dir(self, summary=None, extra=None):
        folder = self.dir / "run"
        folder.mkdir(exist_ok=True)
        files = {
            "01-requirements.json": make_requirements(),
            "02-selection.json": make_selection(),
            "04-wiring-plan.json": make_wiring_plan(),
            "05-page-plan.json": make_page_plan(),
            "06-pipeline-summary.json": summary if summary is not None else make_pipeline_run(),
        }
        if extra:
            files.update(extra)
        for name, doc in files.items():
            path = folder / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(doc, ensure_ascii=False), encoding="utf-8")
        return folder

    def test_valid_pipeline_run_alone(self):
        report = check(make_pipeline_run())
        self.assertTrue(report["ok"], report["files"][0]["errors"])
        self.assertEqual(report["summary"]["warnings"], 0, report["files"][0]["warnings"])
        # without the referenced documents the cross check is skipped, not failed
        cross = [c for c in report["crossChecks"] if c["name"] == "pipeline-run -> referenced docs"]
        self.assertEqual(len(cross), 1)
        self.assertTrue(cross[0]["ok"])
        self.assertIn("skipped", cross[0]["detail"])

    def test_generated_js_and_counts_may_be_null(self):
        summary = make_pipeline_run()
        summary["generated"][0]["js"] = None
        summary["generated"][1]["counts"] = None
        summary["wiredNets"] = None
        summary["wiringCrossings"] = None
        report = check(summary)
        self.assertTrue(report["ok"], report["files"][0]["errors"])

    def test_cluster_assignment_nullable_or_string(self):
        summary = make_pipeline_run()
        summary["clusterAssignment"] = "examples/uno-r3/generic/uno-r3.clusters.json"
        self.assertTrue(check(summary)["ok"])
        summary["clusterAssignment"] = 5
        report = check(summary)
        self.assertIn("schema.type", file_rules(report))

    def test_missing_required_fields(self):
        summary = make_pipeline_run()
        del summary["generated"]
        report = check(summary)
        self.assertIn("schema.required", file_rules(report))
        summary = make_pipeline_run()
        del summary["wiredNets"]
        report = check(summary)
        self.assertIn("schema.required", file_rules(report))
        summary = make_pipeline_run()
        del summary["generated"][0]["ok"]
        report = check(summary)
        self.assertIn("schema.required", file_rules(report))

    def test_count_types_and_ranges(self):
        summary = make_pipeline_run()
        summary["components"] = -1
        report = check(summary)
        self.assertIn("schema.minimum", file_rules(report))
        summary = make_pipeline_run()
        summary["pages"] = "2"
        report = check(summary)
        self.assertIn("schema.type", file_rules(report))
        summary = make_pipeline_run()
        summary["generated"][0]["ok"] = "yes"
        report = check(summary)
        self.assertIn("schema.type", file_rules(report))

    def test_generated_duplicate_id(self):
        summary = make_pipeline_run()
        summary["generated"][1]["id"] = "c-led"
        report = check(summary)
        self.assertIn("pipelinerun.generated_id_duplicate", file_rules(report))

    def test_generated_not_ok_is_warning(self):
        summary = make_pipeline_run()
        summary["generated"][0]["ok"] = False
        summary["generated"][0]["errors"] = [{"rule": "PREFLIGHT", "msg": "bad"}, "plain text error"]
        report = check(summary)
        self.assertTrue(report["ok"], report["files"][0]["errors"])
        self.assertIn("pipelinerun.generated_not_ok", file_rules(report, "warnings"))

    def test_generated_more_than_clusters_is_error(self):
        summary = make_pipeline_run()
        summary["generated"].append(dict(summary["generated"][0], id="c-extra"))
        report = check(summary)
        self.assertIn("pipelinerun.generated_count", file_rules(report))

    def test_generated_partial_is_warning(self):
        summary = make_pipeline_run()
        summary["clusters"] = 3
        report = check(summary)
        self.assertTrue(report["ok"], report["files"][0]["errors"])
        self.assertIn("pipelinerun.generated_partial", file_rules(report, "warnings"))

    def test_empty_generated_is_valid(self):
        summary = make_pipeline_run()
        summary["generated"] = []
        report = check(summary)
        self.assertTrue(report["ok"], report["files"][0]["errors"])
        self.assertEqual(report["summary"]["warnings"], 0)

    def test_errors_accept_strings_and_objects(self):
        summary = make_pipeline_run()
        summary["generated"][1]["errors"] = ["e1", {"rule": "X", "msg": "m"}]
        report = check(summary)
        self.assertTrue(report["ok"], report["files"][0]["errors"])

    def test_pipeline_run_cross_checks_clean(self):
        folder = self.write_pipeline_dir()
        report = sv.run_validation([str(folder)], schema_dir=SCHEMA_DIR)
        self.assertTrue(report["ok"], json.dumps(report, ensure_ascii=False, indent=1))
        self.assertEqual(report["summary"]["errors"], 0)
        self.assertEqual(report["summary"]["warnings"], 0, report["crossChecks"])
        cross = [c for c in report["crossChecks"] if c["name"] == "pipeline-run -> referenced docs"]
        self.assertEqual(len(cross), 1)
        self.assertEqual(cross[0]["detail"], "paired with: selection, wiring-plan, page-plan")
        self.assertEqual(cross[0]["errors"], [])
        self.assertEqual(cross[0]["warnings"], [])

    def test_pipeline_run_cross_selection_counts_mismatch(self):
        summary = make_pipeline_run()
        summary["components"] = 4
        report = sv.run_validation([str(self.write_pipeline_dir(summary))], schema_dir=SCHEMA_DIR)
        self.assertFalse(report["ok"])
        self.assertIn("cross.pipelinerun_selection_counts", cross_rules(report))

    def test_pipeline_run_cross_wiring_and_page_counts_mismatch(self):
        summary = make_pipeline_run()
        summary["clusters"] = 5
        summary["wiredNets"] = 9
        summary["pages"] = 4
        report = sv.run_validation([str(self.write_pipeline_dir(summary))], schema_dir=SCHEMA_DIR)
        self.assertFalse(report["ok"])
        rules = cross_rules(report)
        self.assertIn("cross.pipelinerun_wiring_counts", rules)
        self.assertIn("cross.pipelinerun_page_counts", rules)

    def test_pipeline_run_generated_unknown_cluster(self):
        summary = make_pipeline_run()
        summary["generated"][0]["id"] = "c-nope"
        report = sv.run_validation([str(self.write_pipeline_dir(summary))], schema_dir=SCHEMA_DIR)
        self.assertIn("cross.pipelinerun_generated_cluster", cross_rules(report))

    def test_pipeline_run_generated_counts_mismatch_warns(self):
        summary = make_pipeline_run()
        summary["generated"][0]["counts"]["segments"] = 5  # actual 3
        report = sv.run_validation([str(self.write_pipeline_dir(summary))], schema_dir=SCHEMA_DIR)
        self.assertTrue(report["ok"], cross_rules(report))
        self.assertIn("cross.pipelinerun_generated_counts", cross_rules(report, "warnings"))

    def test_pipeline_run_generated_spec_id_mismatch(self):
        summary = make_pipeline_run()
        spec = make_cluster_led()
        spec["id"] = "c-other"
        folder = self.write_pipeline_dir(summary, extra={"clusters/c-led.json": spec})
        report = sv.run_validation(
            [str(folder), str(folder / "clusters" / "c-led.json")], schema_dir=SCHEMA_DIR
        )
        self.assertIn("cross.pipelinerun_generated_spec", cross_rules(report))

    def test_pipeline_run_generated_spec_counts_match(self):
        summary = make_pipeline_run()
        folder = self.write_pipeline_dir(
            summary, extra={"clusters/c-led.json": make_cluster_led()}
        )
        report = sv.run_validation(
            [str(folder), str(folder / "clusters" / "c-led.json")], schema_dir=SCHEMA_DIR
        )
        self.assertTrue(report["ok"], json.dumps(report, ensure_ascii=False, indent=1))
        self.assertEqual(report["summary"]["warnings"], 0, report["crossChecks"])


# ---------------------------------------------------------------------------
# 9. Cross-file checks
# ---------------------------------------------------------------------------

class CrossFileTests(unittest.TestCase):
    def test_requirements_selection_id_mismatch(self):
        selection = make_selection()
        selection["requirementsId"] = "req-other"
        report = check(make_requirements(), selection)
        self.assertFalse(report["ok"])
        self.assertIn("cross.requirements_id", cross_rules(report))

    def test_selection_wiring_unknown_ref(self):
        wiring = make_wiring_plan()
        wiring["clusters"][1]["components"].append(
            {
                "ref": "X9",
                "partKey": "TESTPOINT",
                "name": "测试点",
                "x": 100,
                "y": 100,
                "rotation": 0,
                "pins": [{"n": "1", "x": -10, "y": 0}, {"n": "2", "x": 10, "y": 0}],
            }
        )
        wiring["clusters"][1]["nets"].append({"name": "TP", "members": ["X9.1"]})
        report = check(make_selection(), wiring)
        self.assertIn("cross.selection_ref", cross_rules(report))

    def test_selection_wiring_partkey_mismatch(self):
        wiring = make_wiring_plan()
        wiring["clusters"][0]["components"][0]["partKey"] = "RES_2K2"
        report = check(make_selection(), wiring)
        self.assertIn("cross.partkey_mismatch", cross_rules(report))

    def test_selection_wiring_unknown_pin(self):
        wiring = make_wiring_plan()
        wiring["clusters"][0]["components"][0]["pins"].append({"n": "3", "x": 0, "y": 0})
        report = check(make_selection(), wiring)
        self.assertIn("cross.pin_unknown", cross_rules(report))

    def test_selection_net_membership_mismatch_warns(self):
        selection = make_selection()
        selection["nets"][0]["members"] = ["R1.1"]
        report = check(selection, make_wiring_plan())
        self.assertTrue(report["ok"], cross_rules(report))
        self.assertIn("cross.selection_net_mismatch", cross_rules(report, "warnings"))

    def test_requirements_connections_membership_mismatch_warns(self):
        requirements = make_requirements()
        requirements["connections"][2]["members"] = ["D1.2"]
        report = check(requirements, make_selection(), make_wiring_plan())
        self.assertTrue(report["ok"], cross_rules(report))
        self.assertIn("cross.connection_net_mismatch", cross_rules(report, "warnings"))

    def test_page_plan_unknown_cluster(self):
        page_plan = make_page_plan()
        page_plan["pages"][1]["clusters"] = ["c-nope"]
        report = check(make_wiring_plan(), page_plan)
        rules = cross_rules(report)
        self.assertIn("cross.unknown_cluster", rules)
        self.assertIn("cross.unassigned_cluster", rules)

    def test_page_plan_missing_component(self):
        page_plan = make_page_plan()
        page_plan["pages"][0]["components"] = ["R1"]
        report = check(make_wiring_plan(), page_plan)
        rules = cross_rules(report)
        self.assertIn("cross.page_component_missing", rules)
        self.assertIn("cross.unassigned_component", rules)

    def test_page_plan_extra_component(self):
        page_plan = make_page_plan()
        page_plan["pages"][1]["components"].append("R9")
        report = check(make_wiring_plan(), page_plan)
        self.assertIn("cross.page_component_extra", cross_rules(report))

    def test_page_plan_cluster_assigned_to_two_pages(self):
        # c-conn referenced by id on P1 and by name on P2: intra-file check cannot see it,
        # the cross-file check can.
        page_plan = make_page_plan()
        page_plan["pages"][0]["clusters"] = ["c-led", "电源排针簇"]
        page_plan["pages"][0]["components"] = ["R1", "D1", "J1"]
        page_plan["pages"][1]["components"] = []
        report = check(make_wiring_plan(), page_plan)
        self.assertTrue(report["files"][1]["ok"], report["files"][1]["errors"])
        self.assertIn("cross.cluster_multi_page", cross_rules(report))

    def test_page_plan_unassigned_cluster(self):
        page_plan = make_page_plan()
        page_plan["pages"][1]["clusters"] = []
        page_plan["pages"][1]["components"] = []
        report = check(make_wiring_plan(), page_plan)
        rules = cross_rules(report)
        self.assertIn("cross.unassigned_cluster", rules)
        self.assertIn("cross.unassigned_component", rules)

    def test_crosspage_net_must_exist(self):
        page_plan = make_page_plan()
        page_plan["pages"][0]["crossPageNets"].append("VIN")
        report = check(make_wiring_plan(), page_plan)
        self.assertIn("cross.crosspage_unknown_net", cross_rules(report))

    def test_crosspage_not_spanning_warns(self):
        page_plan = make_page_plan()
        page_plan["pages"][0]["crossPageNets"] = ["+5V", "GND", "LED_A"]
        report = check(make_wiring_plan(), page_plan)
        self.assertTrue(report["ok"], cross_rules(report))
        self.assertIn("cross.crosspage_not_on_page", cross_rules(report, "warnings"))

    def test_crosspage_missing_declaration_warns(self):
        page_plan = make_page_plan()
        page_plan["pages"][0]["crossPageNets"] = ["+5V"]
        page_plan["pages"][1]["crossPageNets"] = ["+5V"]
        report = check(make_wiring_plan(), page_plan)
        self.assertTrue(report["ok"], cross_rules(report))
        self.assertIn("cross.crosspage_missing", cross_rules(report, "warnings"))

    def test_expected_counts_mismatch_warns(self):
        page_plan = make_page_plan()
        page_plan["expected"]["netCount"] = 4
        page_plan["expected"]["connCount"] = 7
        report = check(make_wiring_plan(), page_plan)
        self.assertTrue(report["ok"], cross_rules(report))
        warnings = cross_rules(report, "warnings")
        self.assertIn("cross.expected_netcount", warnings)
        self.assertIn("cross.expected_conncount", warnings)

    def test_unrelated_documents_are_skipped_not_failed(self):
        # A second, unrelated selection document must not cause false cross errors.
        other_selection = make_selection()
        other_selection["id"] = "sel-other"
        other_selection["requirementsId"] = "req-other"
        for comp in other_selection["components"]:
            comp["ref"] = comp["ref"] + "_X"
        for line in other_selection["bom"]:
            line["ref"] = line["ref"] + "_X"
        for net in other_selection["nets"]:
            net["members"] = [
                m.split(".", 1)[0] + "_X." + m.split(".", 1)[1] for m in net["members"]
            ]
        report = check(make_requirements(), make_selection(), other_selection, make_wiring_plan(), make_page_plan())
        self.assertTrue(report["ok"], json.dumps(report, ensure_ascii=False, indent=1))
        details = [c["detail"] for c in report["crossChecks"]]
        self.assertTrue(any("skipped" in d for d in details), details)

    def test_cross_checks_can_be_disabled(self):
        page_plan = make_page_plan()
        page_plan["pages"][1]["clusters"] = ["c-nope"]
        report = check(make_wiring_plan(), page_plan, cross=False)
        self.assertTrue(report["ok"], report["files"][1]["errors"])
        self.assertEqual(report["crossChecks"], [])

    def test_pairing_prefers_exact_ref_set_and_partkey_agreement(self):
        selection_a = make_selection()
        # Same refs and partKeys plus one extra component: not the exact source.
        selection_b = make_selection()
        selection_b["id"] = "sel-b"
        selection_b["components"].append(
            {
                "ref": "X1",
                "role": "testpoint",
                "partKey": "TP",
                "name": "测试点",
                "pins": [{"n": "1", "x": -10, "y": 0}],
                "reason": "extra",
                "confidence": 0.5,
                "source": "catalog:example#TP",
            }
        )
        selection_b["bom"].append({"ref": "X1", "partKey": "TP", "qty": 1})
        # Same refs, different partKeys: not the source either.
        selection_c = make_selection()
        selection_c["id"] = "sel-c"
        for comp in selection_c["components"]:
            comp["partKey"] = "OTHER_" + comp["partKey"]
        report = check(selection_a, selection_b, selection_c, make_wiring_plan())
        self.assertTrue(report["ok"], json.dumps(report, ensure_ascii=False, indent=1))
        paired = [c for c in report["crossChecks"] if c["name"] == "selection -> wiring-plan"]
        self.assertEqual(len(paired), 1)
        self.assertIn("selection-v1#0.json", paired[0]["detail"])
        self.assertIn("exact ref set: yes", paired[0]["detail"])
        self.assertIn("3 partKey match(es)", paired[0]["detail"])

    def test_multiple_requirements_do_not_cause_false_mismatch(self):
        other_requirements = make_requirements()
        other_requirements["id"] = "req-other"
        selection = make_selection()  # requirementsId = req-blinker-01 -> matches the first
        report = check(other_requirements, make_requirements(), selection)
        self.assertTrue(report["ok"], json.dumps(report, ensure_ascii=False, indent=1))
        self.assertEqual(report["summary"]["errors"], 0)


# ---------------------------------------------------------------------------
# 10. CLI behaviour
# ---------------------------------------------------------------------------

class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, name, doc):
        path = self.dir / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8")
        return path

    def run_cli(self, *args):
        return subprocess.run(
            [sys.executable, str(VALIDATOR)] + [str(a) for a in args],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=str(REPO_ROOT),
        )

    def test_cli_pass_returns_0(self):
        path = self.write("cluster.json", make_cluster_led())
        result = self.run_cli(path)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("PASS", result.stdout)
        self.assertIn("lceda-cluster-spec-v1", result.stdout)

    def test_cli_fail_returns_1_with_readable_error(self):
        cluster = make_cluster_led()
        cluster["wires"][1]["segments"] = [[80, 60, 100, 65]]
        path = self.write("bad.json", cluster)
        result = self.run_cli(path)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("FAIL", result.stdout)
        self.assertIn("cluster.wire_orthogonal", result.stdout)
        self.assertIn("$.wires[1].segments[0]", result.stdout)

    def test_cli_json_report(self):
        cluster = make_cluster_led()
        cluster["wires"][0]["segments"] = [[40, 60, 23, 60]]
        path = self.write("bad.json", cluster)
        result = self.run_cli("--json", path)
        self.assertEqual(result.returncode, 1)
        report = json.loads(result.stdout)
        self.assertFalse(report["ok"])
        rules = [e["rule"] for e in report["files"][0]["errors"]]
        self.assertIn("cluster.grid", rules)
        # the flag at (20,60) is no longer on a wire endpoint after the wire moved to x=23
        self.assertIn("cluster.flag_anchor", rules)
        self.assertEqual(report["summary"]["errors"], len(rules))
        self.assertEqual(report["files"][0]["schema"], "lceda-cluster-spec-v1")

    def test_cli_strict_turns_warning_into_failure(self):
        cluster = make_cluster_led()
        cluster["components"][0]["x"] = 10  # outside box -> warning only
        path = self.write("warn.json", cluster)
        self.assertEqual(self.run_cli(path).returncode, 0)
        strict = self.run_cli("--strict", path)
        self.assertEqual(strict.returncode, 1, strict.stdout)
        self.assertIn("cluster.outside_box", strict.stdout)

    def test_cli_directory_end_to_end(self):
        folder = self.dir / "pipeline"
        folder.mkdir()
        (folder / "01-requirements.json").write_text(json.dumps(make_requirements(), ensure_ascii=False), encoding="utf-8")
        (folder / "02-selection.json").write_text(json.dumps(make_selection(), ensure_ascii=False), encoding="utf-8")
        (folder / "03-connections.json").write_text(json.dumps(make_connections(), ensure_ascii=False), encoding="utf-8")
        (folder / "04-wiring-plan.json").write_text(json.dumps(make_wiring_plan(), ensure_ascii=False), encoding="utf-8")
        (folder / "05-page-plan.json").write_text(json.dumps(make_page_plan(), ensure_ascii=False), encoding="utf-8")
        (folder / "06-pipeline-summary.json").write_text(json.dumps(make_pipeline_run(), ensure_ascii=False), encoding="utf-8")
        result = self.run_cli(folder)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Summary: 6 file(s), 6 passed, 0 failed; 0 error(s), 0 warning(s)", result.stdout)
        self.assertIn("cross connections -> selection", result.stdout)
        self.assertIn("cross connections -> wiring-plan", result.stdout)
        self.assertIn("cross wiring-plan -> page-plan", result.stdout)
        self.assertIn(
            "cross pipeline-run -> referenced docs -- paired with: selection, wiring-plan, page-plan",
            result.stdout,
        )

    def test_cli_glob_pattern_is_recursive(self):
        folder = self.dir / "tree"
        (folder / "a").mkdir(parents=True)
        (folder / "b").mkdir(parents=True)
        (folder / "a" / "requirements.json").write_text(json.dumps(make_requirements(), ensure_ascii=False), encoding="utf-8")
        (folder / "b" / "selection.json").write_text(json.dumps(make_selection(), ensure_ascii=False), encoding="utf-8")
        result = self.run_cli(str(folder / "**" / "*.json"))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Summary: 2 file(s), 2 passed, 0 failed; 0 error(s), 0 warning(s)", result.stdout)
        self.assertIn("cross requirements -> selection", result.stdout)

    def test_cli_recursive_flag(self):
        folder = self.dir / "tree"
        (folder / "a").mkdir(parents=True)
        (folder / "b").mkdir(parents=True)
        (folder / "a" / "requirements.json").write_text(json.dumps(make_requirements(), ensure_ascii=False), encoding="utf-8")
        (folder / "b" / "selection.json").write_text(json.dumps(make_selection(), ensure_ascii=False), encoding="utf-8")
        non_recursive = self.run_cli(folder)
        self.assertEqual(non_recursive.returncode, 1, non_recursive.stdout)
        self.assertIn("no *.json files", non_recursive.stdout)
        result = self.run_cli("--recursive", folder)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("Summary: 2 file(s), 2 passed, 0 failed; 0 error(s), 0 warning(s)", result.stdout)

    def test_cli_glob_no_match_returns_1(self):
        result = self.run_cli(str(self.dir / "nothing" / "**" / "*.json"))
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("pattern matched no files", result.stdout)

    def test_cli_connections_pass_and_fail(self):
        good = self.write("connections.json", make_connections())
        result = self.run_cli(good)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("PASS", result.stdout)
        self.assertIn("lceda-connections-v1", result.stdout)

        bad = make_connections()
        bad["nets"].append({"name": "GND", "members": ["D1.2"]})
        bad_path = self.write("bad-connections.json", bad)
        result = self.run_cli(bad_path)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("connections.net_duplicate", result.stdout)

    def test_cli_force_schema_connections_short_name(self):
        path = self.write("connections.json", make_connections())
        result = self.run_cli("--schema", "connections", path)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_cli_no_cross_skips_cross_checks(self):
        page_plan = make_page_plan()
        page_plan["pages"][1]["clusters"] = ["c-nope"]
        wiring = self.write("wiring.json", make_wiring_plan())
        pages = self.write("pages.json", page_plan)
        with_cross = self.run_cli(wiring, pages)
        self.assertEqual(with_cross.returncode, 1, with_cross.stdout)
        self.assertIn("cross.unknown_cluster", with_cross.stdout)
        without_cross = self.run_cli("--no-cross", wiring, pages)
        self.assertEqual(without_cross.returncode, 0, without_cross.stdout)

    def test_cli_force_schema_short_name(self):
        path = self.write("requirements.json", make_requirements())
        result = self.run_cli("--schema", "requirements", path)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_cli_force_schema_full_id(self):
        path = self.write("requirements.json", make_requirements())
        result = self.run_cli("--schema", "lceda-requirements-v1", path)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_cli_bad_schema_option_is_usage_error(self):
        path = self.write("requirements.json", make_requirements())
        result = self.run_cli("--schema", "nope", path)
        self.assertEqual(result.returncode, 2)

    def test_cli_missing_file_returns_1(self):
        result = self.run_cli(self.dir / "does-not-exist.json")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("io", result.stdout)

    def test_cli_invalid_json_returns_1(self):
        path = self.dir / "broken.json"
        path.write_text("{ not json", encoding="utf-8")
        result = self.run_cli(path)
        self.assertEqual(result.returncode, 1)
        self.assertIn("FAIL", result.stdout)

    def test_cli_list(self):
        result = self.run_cli("--list")
        self.assertEqual(result.returncode, 0)
        for schema_id in SCHEMA_IDS:
            self.assertIn(schema_id, result.stdout)

    def test_cli_without_arguments_is_usage_error(self):
        result = self.run_cli()
        self.assertEqual(result.returncode, 2)

    def test_validator_runs_without_site_packages(self):
        # -S disables site-packages: proves the validator is stdlib-only.
        path = self.write("cluster.json", make_cluster_led())
        result = subprocess.run(
            [sys.executable, "-S", str(VALIDATOR), str(path)],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            cwd=str(REPO_ROOT),
        )
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_run_validation_api_on_missing_file(self):
        report = sv.run_validation([str(self.dir / "nope.json")], schema_dir=SCHEMA_DIR)
        self.assertFalse(report["ok"])
        self.assertEqual(report["files"][0]["errors"][0]["rule"], "io")


# ---------------------------------------------------------------------------
# 11. Example consistency (docs snippet is the same fixture)
# ---------------------------------------------------------------------------

class ExampleConsistencyTests(unittest.TestCase):
    def test_fixture_roundtrips_through_json(self):
        for builder in (make_requirements, make_selection, make_connections, make_cluster_led,
                        make_cluster_conn, make_wiring_plan, make_page_plan, make_pipeline_run):
            doc = builder()
            self.assertEqual(json.loads(json.dumps(doc, ensure_ascii=False)), doc)

    def test_fixture_is_fresh_copy(self):
        first = make_cluster_led()
        second = make_cluster_led()
        first["components"][0]["x"] = 999
        self.assertNotEqual(first["components"][0]["x"], second["components"][0]["x"])

    def test_end_to_end_example_has_no_placeholder_lcsc(self):
        text = json.dumps([make_selection(), make_connections(), make_wiring_plan()], ensure_ascii=False)
        self.assertNotIn("C000000", text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
