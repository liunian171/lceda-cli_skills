#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Tests for the cluster->page planner and the UNO R3 generic extraction.

Run from the repository root::

    python tests/test_cluster_to_pages.py

Covers:
  * cluster_to_pages.py: 2/3-page assignment, max 3 clusters/page, pageHint
    grouping, crossPageNets (per page + spanning), decoupling/follows,
    cross-page net minimisation, unique refs, determinism, expected/project,
    CLI.
  * examples/uno-r3/generic/: wiring-plan shape, refs/nets consistency with
    the final netMap, 5-grid orthogonal source-LINE wire trees, flags/labels,
    no duplicate refs, page plan max 3, schema_validate clean.
"""

from __future__ import annotations

import collections
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DESIGN_DIR = REPO_ROOT / "scripts" / "design"
if str(DESIGN_DIR) not in sys.path:
    sys.path.insert(0, str(DESIGN_DIR))

import cluster_to_pages as c2p  # noqa: E402
import uno_to_generic as u2g  # noqa: E402

GENERIC_DIR = REPO_ROOT / "examples" / "uno-r3" / "generic"
CLUSTERS_JSON = GENERIC_DIR / "uno-r3.clusters.json"
PAGE_PLAN_JSON = GENERIC_DIR / "page-plan.json"


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def _cluster(cid, name, refs, nets=None, **extra):
    c = {"id": cid, "name": name, "components": list(refs)}
    if nets is not None:
        c["nets"] = nets
    c.update(extra)
    return c


def _load(path):
    with open(path, "r", encoding="utf-8-sig") as fh:
        return json.load(fh)


def _rot(x, y, r):
    if r == 0:
        return (x, y)
    if r == 90:
        return (-y, x)
    if r == 180:
        return (-x, -y)
    if r == 270:
        return (y, -x)
    raise AssertionError("bad rotation %r" % (r,))


def _world_pins(comp):
    out = {}
    for p in comp["pins"]:
        rx, ry = _rot(p["x"], p["y"], comp["rotation"])
        out[p["n"]] = (comp["x"] + rx, comp["y"] + ry)
    return out


def _point_on_segment(px, py, seg):
    x1, y1, x2, y2 = seg
    if x1 == x2 == px:
        return min(y1, y2) <= py <= max(y1, y2)
    if y1 == y2 == py:
        return min(x1, x2) <= px <= max(x1, x2)
    return False


# ---------------------------------------------------------------------------
# cluster_to_pages.py
# ---------------------------------------------------------------------------


class ClusterToPagesPlanTests(unittest.TestCase):
    def test_two_page_assignment(self):
        clusters = [
            _cluster("c1", "USB Input", ["U1"]),
            _cluster("c2", "USB UART", ["U2"]),
            _cluster("c3", "Power", ["U3"]),
            _cluster("c4", "LED", ["U4"]),
        ]
        plan = c2p.plan_pages(clusters)
        self.assertEqual(plan["schema"], "lceda-cluster-to-pages-v1")
        self.assertEqual(plan["strategy"]["pageCount"], 2)
        self.assertEqual(plan["strategy"]["maxClustersPerPage"], 3)
        self.assertEqual(plan["strategy"]["titleBlockPolicy"], "only-detail-page")
        self.assertEqual(len(plan["pages"]), 2)
        self.assertEqual([p["id"] for p in plan["pages"]], ["P1", "P2"])
        self.assertEqual([len(p["clusters"]) for p in plan["pages"]], [2, 2])
        self.assertEqual([p["clusters"] for p in plan["pages"]], [["USB Input", "USB UART"], ["Power", "LED"]])
        self.assertEqual([p["components"] for p in plan["pages"]], [["U1", "U2"], ["U3", "U4"]])
        for page in plan["pages"]:
            self.assertFalse(page["showTitleBlock"])
            self.assertIn("crossPageNets", page)
        self.assertEqual(plan["expected"], {"netCount": 0, "connCount": 0, "drcTotal": 0})

    def test_three_page_assignment_and_2_3_sizes(self):
        expected = [
            (4, 2, [2, 2]),
            (5, 2, [2, 3]),
            (6, 2, [3, 3]),
            (7, 3, [2, 2, 3]),
            (8, 3, [2, 3, 3]),
            (9, 3, [3, 3, 3]),
        ]
        for n, page_count, sizes in expected:
            with self.subTest(n=n):
                clusters = [
                    _cluster("c%d" % i, "Cluster %d" % i, ["U%d" % i]) for i in range(1, n + 1)
                ]
                plan = c2p.plan_pages(clusters)
                self.assertEqual(plan["strategy"]["pageCount"], page_count)
                self.assertEqual(len(plan["pages"]), page_count)
                self.assertEqual([len(p["clusters"]) for p in plan["pages"]], sizes)
                self.assertEqual(plan["strategy"]["clusterCount"], n)
                all_refs = [r for p in plan["pages"] for r in p["components"]]
                self.assertEqual(all_refs, ["U%d" % i for i in range(1, n + 1)])
                self.assertEqual(len(all_refs), len(set(all_refs)))

    def test_max_clusters_per_page(self):
        clusters = [
            _cluster("c%d" % i, "Cluster %d" % i, ["U%d" % i]) for i in range(1, 11)
        ]
        plan = c2p.plan_pages(clusters)
        self.assertEqual(len(plan["pages"]), 4)
        for page in plan["pages"]:
            self.assertLessEqual(len(page["clusters"]), 3)
            self.assertGreaterEqual(len(page["clusters"]), 1)
        self.assertEqual(sum(len(p["clusters"]) for p in plan["pages"]), 10)

        # explicit max=2 config
        small = [_cluster("c%d" % i, "Cluster %d" % i, ["U%d" % i]) for i in range(1, 6)]
        plan2 = c2p.plan_pages(
            small, config={"maxClustersPerPage": 2, "minClustersPerPage": 2}
        )
        self.assertEqual(plan2["strategy"]["maxClustersPerPage"], 2)
        self.assertEqual(plan2["strategy"]["pageCount"], 3)
        self.assertEqual(len(plan2["pages"]), 3)
        for page in plan2["pages"]:
            self.assertLessEqual(len(page["clusters"]), 2)

        # forced group of 4 cannot fit max 3 -> explicit error, never violate max
        forced = [
            _cluster("c1", "C1", ["U1"]),
            _cluster("c2", "C2", ["U2"], decoupledWith="c1"),
            _cluster("c3", "C3", ["U3"], follows="c1"),
            _cluster("c4", "C4", ["U4"], decoupledWith="c1"),
        ]
        with self.assertRaises(c2p.PlanError):
            c2p.plan_pages(forced, config={"maxClustersPerPage": 3})

    def test_page_hint_grouping_and_names(self):
        clusters = [
            _cluster(3, "Power", ["U3"], pageHint="P2", pageName="电源与指示"),
            _cluster(1, "USB", ["U1"], pageHint="P1", pageName="USB输入与主控"),
            _cluster(4, "LED", ["U4"], pageHint="P2", pageName="电源与指示"),
            _cluster(2, "MCU", ["U2"], pageHint="P1", pageName="USB输入与主控"),
            _cluster(5, "Extra", ["U5"], pageHint="P2", pageName="电源与指示"),
            _cluster(6, "Header", ["U6"], pageHint="P3", pageName="排针"),
            _cluster(7, "Crystal", ["U7"], pageHint="P3", pageName="排针"),
        ]
        plan = c2p.plan_pages(clusters)
        self.assertEqual([p["id"] for p in plan["pages"]], ["P1", "P2", "P3"])
        self.assertEqual([p["name"] for p in plan["pages"]], ["USB输入与主控", "电源与指示", "排针"])
        self.assertEqual([p["clusters"] for p in plan["pages"]], [
            ["USB", "MCU"],
            ["Power", "LED", "Extra"],
            ["Header", "Crystal"],
        ])
        self.assertEqual(plan["strategy"]["grouping"], "pageHint")

        # descriptive hints become page names; ids stay sequential P1/P2
        descriptive = [
            _cluster("a", "A", ["U1"], pageHint="power"),
            _cluster("b", "B", ["U2"], pageHint="power"),
            _cluster("c", "C", ["U3"], pageHint="signal"),
            _cluster("d", "D", ["U4"], pageHint="signal"),
        ]
        plan2 = c2p.plan_pages(descriptive)
        self.assertEqual([p["id"] for p in plan2["pages"]], ["P1", "P2"])
        self.assertEqual([p["name"] for p in plan2["pages"]], ["power", "signal"])
        self.assertEqual([p["clusters"] for p in plan2["pages"]], [["A", "B"], ["C", "D"]])

    def test_cross_page_nets_per_page(self):
        clusters = [
            _cluster("c1", "C1", ["U1"], nets=["GND", "LOCAL1"]),
            _cluster("c2", "C2", ["U2"], nets=["GND", "LOCAL1", "BUS"]),
            _cluster("c3", "C3", ["U3"], nets=["GND", "BUS", "LOCAL2"]),
            _cluster("c4", "C4", ["U4"], nets=["GND", "LOCAL2"]),
        ]
        plan = c2p.plan_pages(clusters)
        self.assertEqual([p["clusters"] for p in plan["pages"]], [["C1", "C2"], ["C3", "C4"]])
        # GND and BUS span both pages; LOCAL1/LOCAL2 stay on one page.
        self.assertEqual(plan["crossPageNets"], ["BUS", "GND"])
        self.assertEqual(plan["pages"][0]["crossPageNets"], ["BUS", "GND"])
        self.assertEqual(plan["pages"][1]["crossPageNets"], ["BUS", "GND"])

        # net spanning three pages must be listed on all three pages only
        clusters3 = [_cluster("c%d" % i, "C%d" % i, ["U%d" % i]) for i in range(1, 8)]
        clusters3[0]["nets"] = ["X", "ONLY1"]
        clusters3[3]["nets"] = ["X", "ONLY2"]
        clusters3[6]["nets"] = ["X", "ONLY3"]
        plan3 = c2p.plan_pages(clusters3)
        self.assertEqual([p["clusters"] for p in plan3["pages"]], [
            ["C1", "C2"],
            ["C3", "C4"],
            ["C5", "C6", "C7"],
        ])
        for page in plan3["pages"]:
            self.assertEqual(page["crossPageNets"], ["X"])
        self.assertEqual(plan3["crossPageNets"], ["X"])

        # netMap fallback (clusters without nets) also computes cross-page nets
        bare = [_cluster("c%d" % i, "C%d" % i, ["U%d" % i]) for i in range(1, 5)]
        doc = {
            "clusters": bare,
            "netMap": {
                "GND": ["U1.1", "U2.1", "U3.1", "U4.1"],
                "LOCAL": ["U1.2", "U2.2"],
            },
        }
        plan4 = c2p.plan_pages(doc)
        self.assertEqual(plan4["pages"][0]["crossPageNets"], ["GND"])
        self.assertEqual(plan4["pages"][1]["crossPageNets"], ["GND"])
        self.assertEqual(plan4["expected"], {"netCount": 2, "connCount": 6, "drcTotal": 0})

    def test_decoupling_and_follows(self):
        # decoupledWith by component ref, follows by cluster id / cluster name
        clusters = [
            _cluster("ic1", "IC One", ["U1"], nets=["GND"]),
            _cluster("usb", "USB", ["J1"], nets=["GND"]),
            _cluster("cap1", "CAP One", ["C1"], nets=["GND"], decoupledWith="U2"),
            _cluster("ic2", "IC Two", ["U2"], nets=["GND"]),
            _cluster("cap2", "CAP Two", ["C2"], nets=["GND"], follows="ic1"),
            _cluster("cap3", "CAP Three", ["C3"], nets=["GND"], decoupledWith="IC Two"),
        ]
        plan = c2p.plan_pages(clusters)
        page_of = {}
        for page in plan["pages"]:
            for cname in page["clusters"]:
                page_of[cname] = page["id"]
        self.assertEqual(page_of["IC One"], page_of["CAP Two"])
        self.assertEqual(page_of["IC Two"], page_of["CAP One"])
        self.assertEqual(page_of["IC Two"], page_of["CAP Three"])
        self.assertNotEqual(page_of["IC One"], page_of["IC Two"])
        for page in plan["pages"]:
            self.assertLessEqual(len(page["clusters"]), 3)
        # components stay original refs and unique
        refs = [r for p in plan["pages"] for r in p["components"]]
        self.assertEqual(sorted(refs), sorted(["U1", "J1", "C1", "U2", "C2", "C3"]))
        self.assertEqual(len(refs), len(set(refs)))

        # transitive chain: a follows b, b decoupledWith c -> all on one page
        chain = [
            _cluster("a", "A", ["U1"], follows="b"),
            _cluster("b", "B", ["U2"], decoupledWith="c"),
            _cluster("c", "C", ["U3"]),
            _cluster("d", "D", ["U4"]),
        ]
        plan2 = c2p.plan_pages(chain)
        p2 = {}
        for page in plan2["pages"]:
            for cname in page["clusters"]:
                p2[cname] = page["id"]
        self.assertEqual(p2["A"], p2["B"])
        self.assertEqual(p2["B"], p2["C"])
        self.assertNotEqual(p2["A"], p2["D"])

        # unknown target and conflicting hints are rejected
        with self.assertRaises(c2p.PlanError):
            c2p.plan_pages([_cluster("a", "A", ["U1"], decoupledWith="NOPE")])
        with self.assertRaises(c2p.PlanError):
            c2p.plan_pages([
                _cluster("a", "A", ["U1"], pageHint="P1"),
                _cluster("b", "B", ["U2"], pageHint="P2", follows="a"),
            ])

    def test_minimize_cross_page_nets(self):
        # 5 clusters -> 2 pages.  3+2 puts A entirely on page 1 and B entirely
        # on page 2, leaving only C crossing; 2+3 would cross both A and C.
        clusters = [
            _cluster("c1", "C1", ["U1"], nets=["A"]),
            _cluster("c2", "C2", ["U2"], nets=["A", "C"]),
            _cluster("c3", "C3", ["U3"], nets=["A"]),
            _cluster("c4", "C4", ["U4"], nets=["B", "C"]),
            _cluster("c5", "C5", ["U5"], nets=["B"]),
        ]
        plan = c2p.plan_pages(clusters)
        self.assertEqual([p["clusters"] for p in plan["pages"]], [["C1", "C2", "C3"], ["C4", "C5"]])
        self.assertEqual(plan["crossPageNets"], ["C"])
        self.assertEqual(plan["pages"][0]["crossPageNets"], ["C"])
        self.assertEqual(plan["pages"][1]["crossPageNets"], ["C"])

    def test_unique_refs_and_input_validation(self):
        # duplicate component ref across clusters -> error
        with self.assertRaises(c2p.PlanError):
            c2p.plan_pages([
                _cluster("a", "A", ["U1", "R1"]),
                _cluster("b", "B", ["U1"]),
            ])
        # duplicate cluster id -> error
        with self.assertRaises(c2p.PlanError):
            c2p.plan_pages([
                _cluster("same", "A", ["U1"]),
                _cluster("same", "B", ["U2"]),
            ])
        # missing / empty components -> error
        with self.assertRaises(c2p.PlanError):
            c2p.plan_pages([{"id": "a", "name": "A"}])
        with self.assertRaises(c2p.PlanError):
            c2p.plan_pages([{"id": "a", "name": "A", "components": []}])
        # duplicate ref inside one cluster is collapsed; output stays unique
        plan = c2p.plan_pages([_cluster("a", "A", ["U1", "U1", "R1"])])
        self.assertEqual(plan["pages"][0]["components"], ["U1", "R1"])
        # duplicate cluster names -> page-plan references ids, never ambiguous names
        plan2 = c2p.plan_pages([
            _cluster("a", "Same", ["U1"]),
            _cluster("b", "Same", ["U2"]),
            _cluster("c", "Other", ["U3"]),
        ])
        self.assertEqual(plan2["pages"][0]["clusters"], ["a", "b", "c"])
        self.assertEqual(plan2["pages"][0]["clusterIds"], ["a", "b", "c"])

    def test_determinism(self):
        clusters = [
            _cluster("c%d" % i, "C%d" % i, ["U%d" % i], nets=["GND", "N%d" % (i % 3)])
            for i in range(1, 8)
        ]
        plan_a = c2p.plan_pages(clusters)
        plan_b = c2p.plan_pages(json.loads(json.dumps(clusters)))
        self.assertEqual(
            json.dumps(plan_a, ensure_ascii=False, sort_keys=True),
            json.dumps(plan_b, ensure_ascii=False, sort_keys=True),
        )
        # sorted cross-page nets and stable page order
        for page in plan_a["pages"]:
            self.assertEqual(page["crossPageNets"], sorted(page["crossPageNets"]))
        self.assertEqual([p["id"] for p in plan_a["pages"]], ["P1", "P2", "P3"])

    def test_expected_project_and_config(self):
        clusters = [
            _cluster("c1", "A", ["U1"], nets=[{"name": "GND", "members": ["U1.1"]}, {"name": "SIG", "members": ["U1.2"]}]),
            _cluster("c2", "B", ["U2"], nets=[{"name": "GND", "members": ["U2.1"]}]),
        ]
        plan = c2p.plan_pages(clusters)
        self.assertEqual(plan["expected"], {"netCount": 2, "connCount": 3, "drcTotal": 0})
        self.assertEqual(plan["project"]["sourceProjectUuid"], "unresolved")

        doc = {
            "clusters": clusters,
            "project": {"sourceProjectUuid": "proj-123", "sourcePath": "/tmp/src"},
            "expected": {"netCount": 2, "connCount": 3, "drcTotal": 1},
        }
        plan2 = c2p.plan_pages(doc, config={"pageSize": [1170, 825]})
        self.assertEqual(plan2["project"]["sourceProjectUuid"], "proj-123")
        self.assertEqual(plan2["project"]["sourcePath"], "/tmp/src")
        self.assertEqual(plan2["expected"], {"netCount": 2, "connCount": 3, "drcTotal": 1})
        self.assertEqual(plan2["strategy"]["pageSize"], [1170, 825])

    def test_cli_input_out_config(self):
        clusters = [
            _cluster(
                1, "USB", ["J1"], pageHint="P1",
                nets=[{"name": "GND", "members": ["J1.1"]}, {"name": "USB_DP", "members": ["J1.2"]}],
            ),
            _cluster(
                2, "UART", ["U2"], pageHint="P1",
                nets=[{"name": "GND", "members": ["U2.1"]}, {"name": "USB_DP", "members": ["U2.2"]}],
            ),
            _cluster(
                3, "Power", ["U3"], pageHint="P2",
                nets=[{"name": "GND", "members": ["U3.1"]}, {"name": "+5V", "members": ["U3.2"]}],
            ),
            _cluster(
                4, "LED", ["U4"], pageHint="P2",
                nets=[{"name": "GND", "members": ["U4.1"]}, {"name": "+5V", "members": ["U4.2"]}],
            ),
        ]
        config = {
            "maxClustersPerPage": 3,
            "minClustersPerPage": 2,
            "titleBlockPolicy": "only-detail-page",
            "pageNames": ["Input", "Power"],
            "project": {"sourceProjectUuid": "cli-proj", "sourcePath": "/tmp/cli"},
        }
        with tempfile.TemporaryDirectory() as tmp:
            tmpdir = Path(tmp)
            inp = tmpdir / "clusters.json"
            cfg = tmpdir / "config.json"
            out = tmpdir / "out" / "page-plan.json"
            inp.write_text(json.dumps(clusters, ensure_ascii=False), encoding="utf-8")
            cfg.write_text(json.dumps(config, ensure_ascii=False), encoding="utf-8")
            proc = subprocess.run(
                [
                    sys.executable,
                    str(DESIGN_DIR / "cluster_to_pages.py"),
                    "--input",
                    str(inp),
                    "--config",
                    str(cfg),
                    "--out",
                    str(out),
                ],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertTrue(out.exists())
            plan = _load(out)
            self.assertEqual(plan["schema"], "lceda-cluster-to-pages-v1")
            self.assertEqual(plan["project"]["sourceProjectUuid"], "cli-proj")
            self.assertEqual([p["name"] for p in plan["pages"]], ["Input", "Power"])
            self.assertEqual(plan["strategy"]["pageCount"], 2)
            self.assertEqual(plan["pages"][0]["crossPageNets"], ["GND"])
            self.assertEqual(plan["pages"][1]["crossPageNets"], ["GND"])
            self.assertEqual(plan["expected"], {"netCount": 3, "connCount": 8, "drcTotal": 0})

            # invalid input -> non-zero exit with a readable error
            bad = tmpdir / "bad.json"
            bad.write_text(
                json.dumps([_cluster("a", "A", ["U1"]), _cluster("b", "B", ["U1"])]),
                encoding="utf-8",
            )
            proc2 = subprocess.run(
                [
                    sys.executable,
                    str(DESIGN_DIR / "cluster_to_pages.py"),
                    "--input",
                    str(bad),
                    "--out",
                    str(tmpdir / "bad-out.json"),
                ],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                encoding="utf-8",
            )
            self.assertNotEqual(proc2.returncode, 0)
            self.assertIn("multiple clusters", proc2.stderr)


# ---------------------------------------------------------------------------
# UNO R3 generic example
# ---------------------------------------------------------------------------


class UnoGenericExampleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.wiring = _load(CLUSTERS_JSON)
        cls.plan = _load(PAGE_PLAN_JSON)
        cls.mp = _load(REPO_ROOT / "design" / "uno-multipage-plan-v5.json")
        cls.uno_plan = _load(REPO_ROOT / "design" / "uno-plan.json")
        cls.after = {
            tag: _load(REPO_ROOT / "design" / "local-migration" / ("after-e34-%s.json" % tag))
            for tag in ("P1", "P2", "P3")
        }
        cls.l072 = _load(REPO_ROOT / "design" / "local-migration" / "l072-final-state.json")
        cls.clusters = cls.wiring["clusters"]
        cls.cluster_by_ref = {}
        for c in cls.clusters:
            for comp in c["components"]:
                cls.cluster_by_ref[comp["ref"]] = c

    # -- shape -------------------------------------------------------------

    def test_wiring_plan_shape(self):
        w = self.wiring
        self.assertEqual(w["schema"], "lceda-wiring-plan-v1")
        self.assertEqual(w["unresolved"], [])
        self.assertEqual(len(self.clusters), 8)
        self.assertEqual([c["id"] for c in self.clusters], list(range(1, 9)))
        required = [
            "schema", "id", "name", "page", "pageName", "box",
            "components", "nets", "wires", "flags", "labels",
        ]
        expected_pages = {
            1: ("P1", "USB输入与串口"),
            2: ("P1", "USB输入与串口"),
            3: ("P2", "电源与复位指示"),
            4: ("P2", "电源与复位指示"),
            5: ("P2", "电源与复位指示"),
            6: ("P3", "主控晶振排针"),
            7: ("P3", "主控晶振排针"),
            8: ("P3", "主控晶振排针"),
        }
        for c in self.clusters:
            for key in required:
                self.assertIn(key, c, "cluster %s missing %s" % (c.get("id"), key))
            self.assertEqual(c["schema"], "lceda-cluster-spec-v1")
            self.assertEqual((c["page"], c["pageName"]), expected_pages[c["id"]])
            self.assertEqual(len(c["box"]), 4)
            x1, y1, x2, y2 = c["box"]
            self.assertLess(x1, x2)
            self.assertLess(y1, y2)
            self.assertTrue(c["components"])
            self.assertTrue(c["wires"])
            for comp in c["components"]:
                for key in ("ref", "partKey", "name", "x", "y", "rotation", "pins", "lcsc"):
                    self.assertIn(key, comp)
                self.assertIn(comp["rotation"], (0, 90, 180, 270))
                self.assertEqual(comp["x"] % 5, 0)
                self.assertEqual(comp["y"] % 5, 0)
                self.assertTrue(comp["pins"])
                for pin in comp["pins"]:
                    self.assertIn("n", pin)
                    self.assertIn("x", pin)
                    self.assertIn("y", pin)
                    self.assertIsInstance(pin["n"], str)
                # component metadata must come from design/uno-plan.json
                pmeta = {p["ref"]: p for p in self.uno_plan["components"]}[comp["ref"]]
                self.assertEqual(comp["partKey"], pmeta["key"])
                self.assertEqual(comp["name"], pmeta["name"])
                self.assertEqual(comp["lcsc"], pmeta["lcsc"])
        summary = w["summary"]
        self.assertEqual(summary["clusterCount"], 8)
        self.assertEqual(summary["componentCount"], 30)
        self.assertEqual(summary["netCount"], 38)
        self.assertEqual(summary["connCount"], 137)
        self.assertEqual(summary["wireCount"], 119)
        self.assertEqual(summary["segmentCount"], 148)
        self.assertEqual(summary["flagCount"], 21)
        self.assertEqual(summary["labelCount"], 99)
        self.assertEqual(summary["sourceSegCount"], {"P1": 34, "P2": 35, "P3": 79})

    # -- refs / nets -------------------------------------------------------

    def test_refs_and_nets_consistency(self):
        refs = []
        pin_sets = {}
        for c in self.clusters:
            for comp in c["components"]:
                refs.append(comp["ref"])
                pin_sets[comp["ref"]] = {p["n"] for p in comp["pins"]}
        self.assertEqual(len(refs), 30)
        self.assertEqual(len(refs), len(set(refs)), "duplicate component ref")
        self.assertEqual(set(refs), {p["ref"] for p in self.uno_plan["components"]})
        self.assertEqual(len({c["id"] for c in self.clusters}), 8)

        # cluster membership / page matches multipage-plan-v5
        mp_members = {}
        for page in self.mp["pages"]:
            for cl in page["clusters"]:
                mp_members[cl["id"]] = (page["tag"], page["name"], cl["members"])
        for c in self.clusters:
            tag, pname, members = mp_members[c["id"]]
            self.assertEqual(c["page"], tag)
            self.assertEqual(c["pageName"], pname)
            self.assertEqual([comp["ref"] for comp in c["components"]], members)

        net_map = self.after["P1"]["netMap"]
        for tag in ("P2", "P3"):
            self.assertEqual(self.after[tag]["netMap"], net_map)
        self.assertEqual(len(net_map), 38)
        self.assertEqual(sum(len(v) for v in net_map.values()), 137)

        union = collections.defaultdict(set)
        seen_pin_net = {}
        declared_nets = {}
        for c in self.clusters:
            names = []
            for net in c["nets"]:
                self.assertTrue(net["members"])
                names.append(net["name"])
                for member in net["members"]:
                    ref, pin = member.split(".", 1)
                    self.assertIn(ref, {x["ref"] for x in c["components"]})
                    self.assertIn(pin, pin_sets[ref], "net %s member %s is not an existing pin" % (net["name"], member))
                    key = (c["id"], ref, pin)
                    self.assertNotIn(key, seen_pin_net, "pin %s appears in multiple nets" % member)
                    seen_pin_net[key] = net["name"]
                    union[net["name"]].add(member)
            self.assertEqual(len(names), len(set(names)), "duplicate net name in cluster %s" % c["id"])
            declared_nets[c["id"]] = set(names)
        self.assertEqual(set(union), set(net_map))
        for net, members in net_map.items():
            self.assertEqual(union[net], set(members), "netMap mismatch for %s" % net)
        self.assertEqual(sum(len(v) for v in union.values()), 137)

        # every wire / flag / label net is declared in its cluster
        for c in self.clusters:
            declared = declared_nets[c["id"]]
            for wire in c["wires"]:
                self.assertIn(wire["net"], declared)
            for flag in c["flags"]:
                self.assertIn(flag["net"], declared)
            for label in c["labels"]:
                self.assertIn(label["net"], declared)

    # -- geometry ----------------------------------------------------------

    def test_component_world_pins_and_rotations(self):
        # explicit regression values from the recorded apply logs
        expected = {
            "C1": (690, 365, 270, {"1": (690, 385), "2": (690, 345)}),
            "C6": (1000, 395, 270, {"1": (1000, 415), "2": (1000, 375)}),
            "C7": (150, 300, 270, {"1": (150, 320), "2": (150, 280)}),
            "R5": (420, 650, 0, {"1": (400, 650), "2": (440, 650)}),
            "C5": (420, 570, 270, {"1": (420, 590), "2": (420, 550)}),
            "LED1": (810, 620, 180, {"1": (830, 620), "2": (790, 620)}),
            "LED2": (1040, 455, 0, {"1": (1020, 450), "2": (1060, 450)}),
            "R6": (710, 620, 0, {"1": (690, 620), "2": (730, 620)}),
            "R7": (950, 450, 0, {"1": (930, 450), "2": (970, 450)}),
        }
        all_world = {}
        for c in self.clusters:
            cluster_pins = []
            for comp in c["components"]:
                world = _world_pins(comp)
                all_world[comp["ref"]] = world
                for n, (wx, wy) in world.items():
                    self.assertEqual(wx % 5, 0, "%s.%s x off grid" % (comp["ref"], n))
                    self.assertEqual(wy % 5, 0, "%s.%s y off grid" % (comp["ref"], n))
                    cluster_pins.append((comp["ref"], n, wx, wy))
                if comp["ref"] in expected:
                    x, y, rot, pins = expected[comp["ref"]]
                    self.assertEqual((comp["x"], comp["y"], comp["rotation"]), (x, y, rot))
                    self.assertEqual(world, pins)
            # no two absolute pin endpoints coincide within a cluster
            coords = [(wx, wy) for _, _, wx, wy in cluster_pins]
            self.assertEqual(len(coords), len(set(coords)), "pins coincide in cluster %s" % c["id"])

    def test_wire_geometry_grid_orthogonal_trees(self):
        wire_counts = collections.Counter()
        seg_counts = collections.Counter()
        all_wire_keys = []
        for c in self.clusters:
            cluster_segs = []
            for wire in c["wires"]:
                self.assertIn("key", wire)
                self.assertIn("net", wire)
                self.assertIn("segments", wire)
                all_wire_keys.append(wire["key"])
                segs = wire["segments"]
                self.assertTrue(segs)
                wire_counts[c["page"]] += 1
                seg_counts[c["page"]] += len(segs)
                verts = set()
                adj = collections.defaultdict(set)
                edges = 0
                for seg in segs:
                    self.assertEqual(len(seg), 4)
                    x1, y1, x2, y2 = seg
                    for v in seg:
                        self.assertEqual(v % 5, 0, "off-grid wire endpoint %r" % (seg,))
                    self.assertTrue(x1 == x2 or y1 == y2, "non-orthogonal segment %r" % (seg,))
                    self.assertFalse(x1 == x2 and y1 == y2, "zero-length segment %r" % (seg,))
                    a, b = (x1, y1), (x2, y2)
                    verts.update((a, b))
                    adj[a].add(b)
                    adj[b].add(a)
                    edges += 1
                    cluster_segs.append((wire["key"], seg))
                # connected + acyclic (tree)
                start = next(iter(verts))
                seen = {start}
                stack = [start]
                while stack:
                    v = stack.pop()
                    for w in adj[v]:
                        if w not in seen:
                            seen.add(w)
                            stack.append(w)
                self.assertEqual(seen, verts, "wire %s is disconnected" % wire["key"])
                self.assertEqual(edges, len(verts) - 1, "wire %s is not a tree" % wire["key"])
                # every wire must touch at least one component pin of its cluster
                pins = {
                    pt
                    for comp in c["components"]
                    for pt in _world_pins(comp).values()
                }
                self.assertTrue(
                    any(pt in pins for pt in verts),
                    "wire %s has no component pin endpoint" % wire["key"],
                )
            # global checks within the cluster
            seen_edges = set()
            for i, (wkey, seg) in enumerate(cluster_segs):
                x1, y1, x2, y2 = seg
                key = tuple(sorted(((x1, y1), (x2, y2))))
                self.assertNotIn(key, seen_edges, "duplicate segment %r in cluster %s" % (seg, c["id"]))
                seen_edges.add(key)
                for j, (okey, oseg) in enumerate(cluster_segs):
                    if i == j:
                        continue
                    ox1, oy1, ox2, oy2 = oseg
                    same_ends = key == tuple(sorted(((ox1, oy1), (ox2, oy2))))
                    # collinear positive-length overlap
                    if not same_ends and y1 == y2 == oy1 == oy2:
                        lo, hi = max(min(x1, x2), min(ox1, ox2)), min(max(x1, x2), max(ox1, ox2))
                        self.assertFalse(lo < hi, "collinear overlap %r / %r" % (seg, oseg))
                    if not same_ends and x1 == x2 == ox1 == ox2:
                        lo, hi = max(min(y1, y2), min(oy1, oy2)), min(max(y1, y2), max(oy1, oy2))
                        self.assertFalse(lo < hi, "collinear overlap %r / %r" % (seg, oseg))
                    # endpoint strictly inside another segment
                    for px, py in ((x1, y1), (x2, y2)):
                        if (px, py) in ((ox1, oy1), (ox2, oy2)):
                            continue
                        inside = (ox1 == ox2 == px and min(oy1, oy2) < py < max(oy1, oy2)) or (
                            oy1 == oy2 == py and min(ox1, ox2) < px < max(ox1, ox2)
                        )
                        self.assertFalse(
                            inside,
                            "endpoint %r of %s lies inside %r (%s)" % ((px, py), wkey, oseg, okey),
                        )
        self.assertEqual(len(all_wire_keys), len(set(all_wire_keys)), "duplicate wire key")
        self.assertEqual(len(all_wire_keys), 119)
        self.assertEqual(wire_counts, {"P1": 25, "P2": 15, "P3": 79})
        self.assertEqual(seg_counts, {"P1": 34, "P2": 35, "P3": 79})
        self.assertEqual(sum(seg_counts.values()), 148)

    # -- flags / labels ----------------------------------------------------

    def test_flags_and_labels(self):
        allowed_flag_types = {"Power", "Ground", "AnalogGround", "ProtectGround"}
        all_flag_keys = []
        hidden_flags = set()
        flag_counts = collections.Counter()
        label_counts = collections.Counter()
        all_label_ids = []
        for c in self.clusters:
            pins = {
                pt
                for comp in c["components"]
                for pt in _world_pins(comp).values()
            }
            # flags
            for flag in c["flags"]:
                for key in ("key", "type", "net", "x", "y", "rot", "showName"):
                    self.assertIn(key, flag)
                self.assertIn(flag["type"], allowed_flag_types)
                self.assertIn(flag["rot"], (0, 90, 180, 270))
                self.assertIsInstance(flag["showName"], bool)
                self.assertEqual(flag["x"] % 5, 0)
                self.assertEqual(flag["y"] % 5, 0)
                self.assertNotIn((flag["x"], flag["y"]), pins, "flag sits on a component pin")
                all_flag_keys.append(flag["key"])
                if not flag["showName"]:
                    hidden_flags.add(flag["key"])
                flag_counts[c["page"]] += 1
                # anchor must be an endpoint of a same-net wire in this cluster
                ok = False
                for wire in c["wires"]:
                    if wire["net"] != flag["net"]:
                        continue
                    for seg in wire["segments"]:
                        if (flag["x"], flag["y"]) in ((seg[0], seg[1]), (seg[2], seg[3])):
                            ok = True
                self.assertTrue(ok, "flag %s not on a same-net wire endpoint" % flag["key"])
            # labels
            coords = set()
            for label in c["labels"]:
                for key in ("net", "x", "y", "rot"):
                    self.assertIn(key, label)
                self.assertIn(label["rot"], (0, 90, 180, 270))
                self.assertEqual(label["x"] % 5, 0)
                self.assertEqual(label["y"] % 5, 0)
                self.assertNotIn((label["x"], label["y"]), pins, "label anchor on a pin")
                self.assertNotIn((label["x"], label["y"]), coords, "two labels share coordinates")
                coords.add((label["x"], label["y"]))
                all_label_ids.append(label.get("id"))
                label_counts[c["page"]] += 1
                on_wire = False
                for wire in c["wires"]:
                    if wire["net"] != label["net"]:
                        continue
                    if any(_point_on_segment(label["x"], label["y"], seg) for seg in wire["segments"]):
                        on_wire = True
                self.assertTrue(on_wire, "label %r not on a wire of same net" % label["net"])
        self.assertEqual(len(all_flag_keys), 21)
        self.assertEqual(len(all_flag_keys), len(set(all_flag_keys)))
        self.assertEqual(flag_counts, {"P1": 11, "P2": 10})
        self.assertEqual(hidden_flags, {
            "ffd8ea8f3377d6f3",
            "a452109e5fbcac9b",
            "eebf4c55715d19c6",
            "582f46991f8655a4",
            "15dc7e75026111dc",
            "211b3698529f8f08",
        })
        self.assertEqual(len(all_label_ids), 99)
        self.assertEqual(len(all_label_ids), len(set(all_label_ids)))
        self.assertEqual(label_counts, {"P1": 15, "P2": 5, "P3": 79})

    # -- page plan ---------------------------------------------------------

    def test_page_plan_max_3_and_existing_layout(self):
        plan = self.plan
        self.assertEqual(plan["schema"], "lceda-cluster-to-pages-v1")
        self.assertEqual(plan["project"]["sourceProjectUuid"], self.l072["projectUuid"])
        self.assertEqual(plan["project"]["sourcePath"], self.l072["projectPath"])
        strategy = plan["strategy"]
        self.assertEqual(strategy["pageCount"], 3)
        self.assertEqual(strategy["maxClustersPerPage"], 3)
        self.assertEqual(strategy["minClustersPerPage"], 2)
        self.assertEqual(strategy["titleBlockPolicy"], "only-detail-page")
        self.assertEqual(strategy["grouping"], "pageHint")
        self.assertEqual(len(plan["pages"]), 3)
        self.assertEqual([p["id"] for p in plan["pages"]], ["P1", "P2", "P3"])
        self.assertEqual(
            [p["name"] for p in plan["pages"]],
            [pg["name"] for pg in self.mp["pages"]],
        )
        self.assertEqual([len(p["clusters"]) for p in plan["pages"]], [2, 3, 3])
        for page in plan["pages"]:
            self.assertLessEqual(len(page["clusters"]), 3)
            self.assertFalse(page["showTitleBlock"])

        # cluster names/components reproduce multipage-plan-v5 exactly
        mp_by_tag = {pg["tag"]: pg for pg in self.mp["pages"]}
        for page in plan["pages"]:
            mp_page = mp_by_tag[page["id"]]
            self.assertEqual(page["clusters"], [c["name"] for c in mp_page["clusters"]])
            expected_components = [ref for c in mp_page["clusters"] for ref in c["members"]]
            self.assertEqual(page["components"], expected_components)
            self.assertEqual(len(page["components"]), len(set(page["components"])))

        # independent recomputation of cross-page nets
        pages_for_net = collections.defaultdict(set)
        for page in plan["pages"]:
            refs = set(page["components"])
            for c in self.clusters:
                if c["page"] != page["id"]:
                    continue
                for net in c["nets"]:
                    pages_for_net[net["name"]].add(page["id"])
        spanning = {n: pgs for n, pgs in pages_for_net.items() if len(pgs) > 1}
        self.assertEqual(set(spanning), {"+3V3", "+5V", "D0", "D1", "D13", "DTR", "GND", "RESET", "VIN"})
        self.assertEqual(len(spanning), 9)
        for page in plan["pages"]:
            expected_cross = sorted(n for n, pgs in spanning.items() if page["id"] in pgs)
            self.assertEqual(page["crossPageNets"], expected_cross)
        self.assertEqual(
            {p["id"]: set(p["crossPageNets"]) for p in plan["pages"]},
            {
                "P1": {"+5V", "D0", "D1", "DTR", "GND"},
                "P2": {"+3V3", "+5V", "D13", "DTR", "GND", "RESET", "VIN"},
                "P3": {"+3V3", "+5V", "D0", "D1", "D13", "GND", "RESET", "VIN"},
            },
        )
        self.assertEqual(plan["expected"], {"netCount": 38, "connCount": 137, "drcTotal": 0})

    # -- regeneration + validator -----------------------------------------

    def test_regeneration_matches_committed_example(self):
        wiring2 = u2g.extract_uno_clusters(REPO_ROOT)
        self.assertEqual(
            json.dumps(wiring2, ensure_ascii=False, sort_keys=True),
            json.dumps(self.wiring, ensure_ascii=False, sort_keys=True),
        )
        plan2 = c2p.plan_pages(
            wiring2,
            config={
                "maxClustersPerPage": 3,
                "minClustersPerPage": 2,
                "titleBlockPolicy": "only-detail-page",
            },
        )
        self.assertEqual(
            json.dumps(plan2, ensure_ascii=False, sort_keys=True),
            json.dumps(self.plan, ensure_ascii=False, sort_keys=True),
        )

    def test_schema_validator_clean(self):
        validator = DESIGN_DIR / "schema_validate.py"
        if not validator.exists():
            self.skipTest("scripts/design/schema_validate.py not present")
        proc = subprocess.run(
            [
                sys.executable,
                str(validator),
                str(CLUSTERS_JSON),
                str(PAGE_PLAN_JSON),
                "--json",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        report = json.loads(proc.stdout)
        self.assertTrue(report["ok"])
        self.assertEqual(report["summary"]["errors"], 0)
        self.assertEqual(report["summary"]["warnings"], 0)
        self.assertEqual(report["summary"]["passed"], 2)
        self.assertEqual(report["summary"]["failed"], 0)
        # cross-file wiring-plan -> page-plan check actually paired
        names = [c["name"] for c in report["crossChecks"]]
        self.assertIn("wiring-plan -> page-plan", names)
        paired = next(c for c in report["crossChecks"] if c["name"] == "wiring-plan -> page-plan")
        self.assertTrue(paired["ok"])
        self.assertEqual(paired["errors"], [])
        self.assertEqual(paired["warnings"], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
