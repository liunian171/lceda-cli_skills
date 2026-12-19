#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Cluster -> page planner (``lceda-cluster-to-pages-v1``).

Implements the design in ``docs/cluster-to-pages-design.md`` section 9:

* input: a cluster list (``[{id, name, components, nets?, boundaryNets?,
  pageHint?, decoupledWith?, follows?, ...}]``) plus optional config;
* rules: 2~3 clusters per page (max 3 by default), group by ``pageHint`` or by
  signal-flow/order, keep decoupling caps on the same page as their IC
  (``decoupledWith`` / ``follows``), minimise cross-page nets, original refs
  in ``pages[].components``, circuit pages hide the title block
  (``titleBlockPolicy = "only-detail-page"``), deterministic output.

Public API::

    from cluster_to_pages import plan_pages, PlanError
    plan = plan_pages(clusters, config={"maxClustersPerPage": 3})

CLI::

    python scripts/design/cluster_to_pages.py --input clusters.json \
        --config config.json --out page-plan.json

The output is validated by ``scripts/design/schema_validate.py`` against
``schemas/page-plan.schema.json``.  When the input is a wiring-plan
(``lceda-wiring-plan-v1``) the planner reads the embedded cluster specs and
uses ``cluster.page`` / ``cluster.pageName`` as grouping hints, so the
existing UNO R3 3-page plan is reproduced verbatim.
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

SCHEMA = "lceda-cluster-to-pages-v1"
DEFAULT_MAX_CLUSTERS_PER_PAGE = 3
DEFAULT_MIN_CLUSTERS_PER_PAGE = 2
DEFAULT_TITLE_BLOCK_POLICY = "only-detail-page"
VALID_TITLE_BLOCK_POLICIES = ("only-detail-page", "all", "none")

_ORDER_FIELDS = ("order", "seq", "index", "flowOrder", "stage", "signalFlow")
_LINK_FIELDS = (
    "decoupledWith",
    "decoupleWith",
    "decoupled_with",
    "follows",
    "follow",
)


class PlanError(ValueError):
    """Raised when the cluster input cannot be turned into a valid page plan."""


# ---------------------------------------------------------------------------
# small helpers
# ---------------------------------------------------------------------------


def _is_number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _load_json(path: Path) -> Any:
    with open(path, "r", encoding="utf-8-sig") as fh:
        return json.load(fh)


def _refs_from_components(components: Any, cluster_label: str) -> List[str]:
    """Normalise ``components`` (refs or component dicts) to unique refs."""
    if components is None:
        raise PlanError("%s: missing 'components' (list of refs)" % cluster_label)
    if not isinstance(components, list):
        raise PlanError("%s: 'components' must be a list" % cluster_label)
    refs: List[str] = []
    seen = set()
    for item in components:
        if isinstance(item, str):
            ref = item.strip()
        elif isinstance(item, dict):
            ref = item.get("ref")
            ref = ref.strip() if isinstance(ref, str) else ""
        else:
            ref = ""
        if not ref:
            raise PlanError(
                "%s: invalid component entry %r (expected ref string or {ref})"
                % (cluster_label, item)
            )
        if ref in seen:
            continue  # duplicate inside one cluster: keep first, output stays unique
        seen.add(ref)
        refs.append(ref)
    if not refs:
        raise PlanError("%s: 'components' must not be empty" % cluster_label)
    return refs


def _normalise_nets(raw: Any) -> List[Tuple[str, List[str]]]:
    """Return ``[(net_name, members)]`` from the flexible cluster net shapes.

    Accepted shapes:
      * ``["GND", "+5V"]``
      * ``[{"name": "GND", "members": ["J1.1", ...]}, ...]``
      * ``{"GND": ["J1.1", ...], "+5V": [...]}``
    """
    out: List[Tuple[str, List[str]]] = []
    if raw is None:
        return out
    if isinstance(raw, dict):
        items: Iterable[Any] = [{"name": k, "members": v} for k, v in raw.items()]
    elif isinstance(raw, list):
        items = raw
    else:
        raise PlanError("'nets' must be a list or an object, got %r" % type(raw).__name__)
    for item in items:
        if isinstance(item, str):
            name = item.strip()
            members: List[str] = []
        elif isinstance(item, dict):
            name = item.get("name")
            name = name.strip() if isinstance(name, str) else ""
            raw_members = item.get("members")
            if raw_members is None:
                raw_members = item.get("pins")
            if raw_members is None:
                members = []
            elif isinstance(raw_members, list):
                members = [str(m) for m in raw_members if isinstance(m, str) and m.strip()]
            else:
                raise PlanError("net %r: 'members' must be a list" % (name or item))
        else:
            raise PlanError("invalid net entry %r" % (item,))
        if not name:
            continue
        out.append((name, members))
    return out


def _hint_is_numeric(hint: Any) -> bool:
    if isinstance(hint, int) and not isinstance(hint, bool):
        return True
    if isinstance(hint, str):
        return re.match(r"^[Pp]?\d+$", hint.strip()) is not None
    return False


def _hint_number(hint: Any) -> int:
    if isinstance(hint, int):
        return hint
    text = str(hint).strip()
    m = re.match(r"^[Pp]?(\d+)$", text)
    if not m:
        raise PlanError("hint %r is not numeric" % (hint,))
    return int(m.group(1))


def _hint_page_id(hint: Any) -> str:
    return "P%d" % _hint_number(hint)


def _sort_hints(hints: Sequence[Any]) -> List[Any]:
    """Order page hints: numeric P1/P2/3 sorted by number, else first-seen."""
    if hints and all(_hint_is_numeric(h) for h in hints):
        return sorted(hints, key=lambda h: (_hint_number(h), str(h)))
    seen = []
    for h in hints:
        if h not in seen:
            seen.append(h)
    return seen


def _page_size_of_unit(unit: Dict[str, Any]) -> int:
    return int(unit["size"])


# ---------------------------------------------------------------------------
# cluster normalisation / validation
# ---------------------------------------------------------------------------


def _normalise_clusters(raw_clusters: Any) -> List[Dict[str, Any]]:
    if not isinstance(raw_clusters, list) or not raw_clusters:
        raise PlanError("'clusters' must be a non-empty list")
    infos: List[Dict[str, Any]] = []
    id_seen: Dict[str, int] = {}
    ref_owner: Dict[str, int] = {}
    for idx, raw in enumerate(raw_clusters):
        if not isinstance(raw, dict):
            raise PlanError("clusters[%d]: expected an object" % idx)
        label = "clusters[%d]" % idx
        cid = raw.get("id", idx + 1)
        if isinstance(cid, bool) or not isinstance(cid, (str, int)):
            raise PlanError("%s: 'id' must be a non-empty string or integer" % label)
        if isinstance(cid, str) and not cid.strip():
            raise PlanError("%s: 'id' must not be empty" % label)
        id_key = str(cid)
        if id_key in id_seen:
            raise PlanError(
                "%s: duplicate cluster id %r (also clusters[%d])" % (label, cid, id_seen[id_key])
            )
        id_seen[id_key] = idx
        name = raw.get("name")
        name = name.strip() if isinstance(name, str) else ""
        if not name:
            name = "cluster-%s" % cid
        label = "cluster %r (%s)" % (cid, name)
        refs = _refs_from_components(raw.get("components", raw.get("members")), label)
        for ref in refs:
            if ref in ref_owner and ref_owner[ref] != idx:
                raise PlanError(
                    "component ref %r appears in multiple clusters: clusters[%d] and clusters[%d]"
                    % (ref, ref_owner[ref], idx)
                )
            ref_owner[ref] = idx

        order_key = None
        for field in _ORDER_FIELDS:
            value = raw.get(field)
            if _is_number(value):
                order_key = float(value)
                break
        if order_key is None:
            order_key = float(idx)

        hint = raw.get("pageHint")
        if hint is None:
            # A wiring-plan cluster carries its existing page in ``page``;
            # treat it as a grouping hint so the extracted UNO plan reproduces
            # the existing 3-page layout.
            hint = raw.get("page")
        if isinstance(hint, str):
            hint = hint.strip()
            if not hint:
                hint = None
        elif isinstance(hint, bool):
            hint = None
        elif hint is not None and not isinstance(hint, int):
            hint = str(hint)

        page_name_hint = raw.get("pageName") or raw.get("pageNameHint")
        if isinstance(page_name_hint, str):
            page_name_hint = page_name_hint.strip() or None
        else:
            page_name_hint = None

        declared: List[Tuple[str, List[str]]] = _normalise_nets(raw.get("nets"))
        boundary = _normalise_nets(raw.get("boundaryNets"))
        net_names: List[str] = []
        members_by_net: Dict[str, List[str]] = {}
        for net_name, members in declared + boundary:
            if net_name not in members_by_net:
                members_by_net[net_name] = []
                net_names.append(net_name)
            for m in members:
                if m not in members_by_net[net_name]:
                    members_by_net[net_name].append(m)

        links: List[str] = []
        for field in _LINK_FIELDS:
            if field not in raw:
                continue
            value = raw.get(field)
            if value is None:
                continue
            values = value if isinstance(value, list) else [value]
            for v in values:
                if v is None:
                    continue
                if isinstance(v, (str, int)) and not isinstance(v, bool):
                    text = str(v).strip()
                    if text and text not in links:
                        links.append(text)
                else:
                    raise PlanError(
                        "%s: '%s' target %r must be a ref/cluster id string"
                        % (label, field, v)
                    )

        infos.append(
            {
                "index": idx,
                "id": cid,
                "name": name,
                "refs": refs,
                "order_key": order_key,
                "hint": hint,
                "page_name_hint": page_name_hint,
                "net_names": net_names,
                "members_by_net": members_by_net,
                "links": links,
                "raw": raw,
            }
        )
    return infos


# ---------------------------------------------------------------------------
# decoupling / follows resolution (union-find)
# ---------------------------------------------------------------------------


def _build_units(infos: List[Dict[str, Any]], max_clusters: int) -> List[Dict[str, Any]]:
    n = len(infos)
    parent = list(range(n))

    def find(a: int) -> int:
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def union(a: int, b: int) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[rb] = ra

    id_map: Dict[str, int] = {}
    name_map: Dict[str, List[int]] = {}
    ref_map: Dict[str, int] = {}
    for info in infos:
        id_map[str(info["id"])] = info["index"]
        name_map.setdefault(info["name"], []).append(info["index"])
        for ref in info["refs"]:
            ref_map[ref] = info["index"]

    for info in infos:
        for target in info["links"]:
            resolved: Optional[int] = None
            if target in id_map:
                resolved = id_map[target]
            elif target in name_map and len(name_map[target]) == 1:
                resolved = name_map[target][0]
            elif target in ref_map:
                resolved = ref_map[target]
            elif target in name_map:
                raise PlanError(
                    "cluster %r: link target %r is an ambiguous cluster name; use the cluster id"
                    % (info["id"], target)
                )
            if resolved is None:
                raise PlanError(
                    "cluster %r: unresolved decoupledWith/follows target %r "
                    "(not a cluster id, unique cluster name, or component ref)"
                    % (info["id"], target)
                )
            union(info["index"], resolved)

    groups: Dict[int, List[int]] = {}
    for i in range(n):
        groups.setdefault(find(i), []).append(i)

    units: List[Dict[str, Any]] = []
    for members in groups.values():
        members.sort(key=lambda i: (infos[i]["order_key"], infos[i]["index"]))
        size = len(members)
        if size > max_clusters:
            raise PlanError(
                "decoupledWith/follows group {%s} has %d clusters, exceeding "
                "maxClustersPerPage=%d; it cannot be placed on one page"
                % (
                    ", ".join(repr(infos[i]["id"]) for i in members),
                    size,
                    max_clusters,
                )
            )
        hints = [infos[i]["hint"] for i in members if infos[i]["hint"] is not None]
        distinct_hints = []
        for h in hints:
            if h not in distinct_hints:
                distinct_hints.append(h)
        if len(distinct_hints) > 1:
            raise PlanError(
                "decoupledWith/follows group {%s} has conflicting pageHint values %r"
                % (", ".join(repr(infos[i]["id"]) for i in members), distinct_hints)
            )
        units.append(
            {
                "indices": members,
                "size": size,
                "hint": distinct_hints[0] if distinct_hints else None,
                "order_key": min(infos[i]["order_key"] for i in members),
                "first_index": min(members),
            }
        )
    units.sort(key=lambda u: (u["order_key"], u["first_index"]))
    return units


# ---------------------------------------------------------------------------
# net spans + DP partition
# ---------------------------------------------------------------------------


def _net_cluster_occurrence(
    infos: List[Dict[str, Any]], net_map: Optional[Dict[str, Any]]
) -> Dict[str, set]:
    """net -> set(cluster index) from declarations and member refs."""
    ref_owner: Dict[str, int] = {}
    for info in infos:
        for ref in info["refs"]:
            ref_owner[ref] = info["index"]
    occ: Dict[str, set] = {}
    for info in infos:
        for net in info["net_names"]:
            occ.setdefault(net, set()).add(info["index"])
        for net, members in info["members_by_net"].items():
            for m in members:
                ref = m.split(".", 1)[0]
                if ref in ref_owner:
                    occ.setdefault(net, set()).add(ref_owner[ref])
    if isinstance(net_map, dict):
        for net, members in net_map.items():
            if not isinstance(net, str) or not isinstance(members, list):
                continue
            for m in members:
                if not isinstance(m, str):
                    continue
                ref = m.split(".", 1)[0]
                if ref in ref_owner:
                    occ.setdefault(net, set()).add(ref_owner[ref])
    return occ


def _unit_net_sets(
    units: List[Dict[str, Any]], infos: List[Dict[str, Any]], occ: Dict[str, set]
) -> List[set]:
    unit_of_cluster: Dict[int, int] = {}
    for ui, unit in enumerate(units):
        for ci in unit["indices"]:
            unit_of_cluster[ci] = ui
    unit_nets: List[set] = [set() for _ in units]
    for net, clusters in occ.items():
        for ci in clusters:
            ui = unit_of_cluster.get(ci)
            if ui is not None:
                unit_nets[ui].add(net)
    return unit_nets


def _net_spans(unit_nets: List[set]) -> List[Tuple[int, int]]:
    first: Dict[str, int] = {}
    last: Dict[str, int] = {}
    for ui, nets in enumerate(unit_nets):
        for net in nets:
            if net not in first:
                first[net] = ui
            last[net] = ui
    return [(first[net], last[net]) for net in first if first[net] < last[net]]


def _partition_units(
    units: List[Dict[str, Any]],
    max_clusters: int,
    spans: List[Tuple[int, int]],
    min_clusters: int = 1,
) -> List[List[int]]:
    """Partition ordered units into pages of <= max_clusters clusters.

    Objective (in order): fewest pages, fewest cross-page nets, most balanced
    page sizes, lexicographically smallest page boundaries.  Pages are
    contiguous ranges of units, so signal-flow order is preserved.
    """
    m = len(units)
    if m == 0:
        return []
    sizes = [u["size"] for u in units]
    total = sum(sizes)
    if max(sizes) > max_clusters:
        raise PlanError("atomic cluster group exceeds maxClustersPerPage=%d" % max_clusters)

    # boundary_cost[p][b] = nets newly crossing at a cut at unit index b when
    # the previous cut was at p: nets with p <= first < b <= last.
    boundary_cost = [[0] * (m + 1) for _ in range(m + 1)]
    for p in range(m):
        for b in range(p + 1, m):
            count = 0
            for first, last in spans:
                if p <= first < b <= last:
                    count += 1
            boundary_cost[p][b] = count

    prefix = [0]
    for s in sizes:
        prefix.append(prefix[-1] + s)

    # dp[(start, k)] -> (cross, imbalance, boundaries tuple, page ends tuple)
    from functools import lru_cache

    @lru_cache(maxsize=None)
    def solve(start: int, k: int):
        if start >= m:
            return (0, 0, (), ()) if k == 0 else None
        if k <= 0:
            return None
        if k == 1:
            size = prefix[m] - prefix[start]
            if size > max_clusters:
                return None
            imbalance = (size * 1 - total) ** 2 + max(0, min_clusters - size) * 1_000_000
            return (0, imbalance, (), (m,))
        best = None
        for b in range(start + 1, m):
            page_size = prefix[b] - prefix[start]
            if page_size > max_clusters:
                break
            rest_size = prefix[m] - prefix[b]
            if rest_size > (k - 1) * max_clusters:
                continue
            if rest_size < (k - 1):
                continue
            sub = solve(b, k - 1)
            if sub is None:
                continue
            cross = boundary_cost[start][b] + sub[0]
            imbalance = (
                (page_size * k - total) ** 2
                + max(0, min_clusters - page_size) * 1_000_000
                + sub[1]
            )
            candidate = (cross, imbalance, (b,) + sub[2], (b,) + sub[3])
            if best is None or candidate < best:
                best = candidate
        return best

    k_min = max(1, int(math.ceil(total / float(max_clusters))))
    for k in range(k_min, m + 1):
        result = solve(0, k)
        if result is None:
            continue
        ends = list(result[3])
        pages: List[List[int]] = []
        start = 0
        for end in ends:
            pages.append(list(range(start, end)))
            start = end
        return pages
    raise PlanError("unable to partition %d clusters with max %d per page" % (total, max_clusters))


# ---------------------------------------------------------------------------
# planner
# ---------------------------------------------------------------------------


def plan_pages(
    clusters: Any,
    config: Optional[Dict[str, Any]] = None,
    project: Optional[Dict[str, Any]] = None,
    expected: Optional[Dict[str, Any]] = None,
    net_map: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Build a ``lceda-cluster-to-pages-v1`` page plan.

    ``clusters`` may be a cluster list or an input document containing
    ``clusters`` plus optional ``project`` / ``expected`` / ``netMap``.
    """
    cfg: Dict[str, Any] = dict(config or {})
    input_doc: Dict[str, Any] = {}
    if isinstance(clusters, dict):
        input_doc = clusters
        raw_clusters = input_doc.get("clusters")
        if project is None and isinstance(input_doc.get("project"), dict):
            project = input_doc["project"]
        if expected is None and isinstance(input_doc.get("expected"), dict):
            expected = input_doc["expected"]
        if net_map is None:
            if isinstance(input_doc.get("netMap"), dict):
                net_map = input_doc["netMap"]
            elif isinstance(input_doc.get("nets"), dict):
                net_map = input_doc["nets"]
    else:
        raw_clusters = clusters

    max_clusters = cfg.get("maxClustersPerPage", DEFAULT_MAX_CLUSTERS_PER_PAGE)
    if isinstance(max_clusters, bool) or not isinstance(max_clusters, int) or max_clusters < 1:
        raise PlanError("config.maxClustersPerPage must be a positive integer")
    min_clusters = cfg.get("minClustersPerPage", DEFAULT_MIN_CLUSTERS_PER_PAGE)
    if isinstance(min_clusters, bool) or not isinstance(min_clusters, int) or min_clusters < 1:
        raise PlanError("config.minClustersPerPage must be a positive integer")
    if min_clusters > max_clusters:
        raise PlanError(
            "config.minClustersPerPage=%d exceeds maxClustersPerPage=%d"
            % (min_clusters, max_clusters)
        )
    policy = cfg.get("titleBlockPolicy", DEFAULT_TITLE_BLOCK_POLICY)
    if not isinstance(policy, str) or not policy.strip():
        raise PlanError("config.titleBlockPolicy must be a non-empty string")
    policy = policy.strip()

    infos = _normalise_clusters(raw_clusters)
    units = _build_units(infos, max_clusters)
    occ = _net_cluster_occurrence(infos, net_map)
    unit_nets = _unit_net_sets(units, infos, occ)
    spans = _net_spans(unit_nets)

    # -- page assembly: list of {"units": [...], "hint": hint|None} ---------
    page_specs: List[Dict[str, Any]] = []
    hinted_units = [u for u in units if u["hint"] is not None]
    unhinted_units = [u for u in units if u["hint"] is None]
    unit_pos = {id(u): i for i, u in enumerate(units)}

    if hinted_units:
        by_hint: Dict[Any, List[Dict[str, Any]]] = {}
        for unit in hinted_units:
            by_hint.setdefault(unit["hint"], []).append(unit)
        ordered_hints = _sort_hints(list(by_hint.keys()))
        for hint in ordered_hints:
            group_units = sorted(by_hint[hint], key=lambda u: (u["order_key"], u["first_index"]))
            # restrict spans to this hint group's units for a fair split cost
            sub_nets = [unit_nets[unit_pos[id(u)]] for u in group_units]
            sub_spans = _net_spans(sub_nets)
            chunks = _partition_units(group_units, max_clusters, sub_spans, min_clusters)
            for chunk in chunks:
                page_specs.append(
                    {"units": [group_units[i] for i in chunk], "hint": hint}
                )

        # distribute unhinted units into existing capacity first
        for unit in sorted(unhinted_units, key=lambda u: (u["order_key"], u["first_index"])):
            best_page = None
            best_key = None
            for pi, spec in enumerate(page_specs):
                used = sum(u["size"] for u in spec["units"])
                if used + unit["size"] > max_clusters:
                    continue
                trial = [dict(s) for s in page_specs]
                trial[pi] = {"units": spec["units"] + [unit], "hint": spec["hint"]}
                trial_cluster_nets: List[set] = []
                for s in trial:
                    sset = set()
                    for u in s["units"]:
                        sset |= unit_nets[unit_pos[id(u)]]
                    trial_cluster_nets.append(sset)
                cross = 0
                all_nets = set()
                for sset in trial_cluster_nets:
                    all_nets |= sset
                for net in all_nets:
                    if sum(1 for sset in trial_cluster_nets if net in sset) > 1:
                        cross += 1
                key = (cross, len(trial), pi)
                if best_key is None or key < best_key:
                    best_key = key
                    best_page = pi
            if best_page is None:
                page_specs.append({"units": [unit], "hint": None})
            else:
                page_specs[best_page]["units"].append(unit)
        grouping = "pageHint" if not unhinted_units else "pageHint+order"
    else:
        chunks = _partition_units(units, max_clusters, spans, min_clusters)
        for chunk in chunks:
            page_specs.append({"units": [units[i] for i in chunk], "hint": None})
        grouping = "order"

    # -- page ids -----------------------------------------------------------
    hints_all = [spec["hint"] for spec in page_specs]
    hint_values = [h for h in hints_all if h is not None]
    hints_unique = len(hint_values) == len(hints_all) and len(set(hint_values)) == len(hint_values)
    use_hint_ids = (
        hinted_units
        and not unhinted_units
        and hints_unique
        and all(_hint_is_numeric(h) for h in hints_all)
    )
    page_ids: List[str] = []
    if use_hint_ids:
        page_ids = [_hint_page_id(h) for h in hints_all]
    else:
        page_ids = ["P%d" % (i + 1) for i in range(len(page_specs))]

    # -- page names ---------------------------------------------------------
    page_names_cfg = cfg.get("pageNames")
    used_names: set = set()

    def pick_page_name(idx: int, spec: Dict[str, Any], page_id: str) -> str:
        clusters_on_page = [infos[ci] for u in spec["units"] for ci in u["indices"]]
        hint = spec["hint"]
        # 1) explicit config pageNames
        if isinstance(page_names_cfg, list):
            if idx < len(page_names_cfg) and isinstance(page_names_cfg[idx], str):
                cand = page_names_cfg[idx].strip()
                if cand:
                    return _unique_name(cand, used_names)
        elif isinstance(page_names_cfg, dict):
            for key in (
                hint,
                str(hint) if hint is not None else None,
                page_id,
                str(idx),
                idx,
            ):
                if key is None:
                    continue
                try:
                    if key in page_names_cfg and isinstance(page_names_cfg[key], str):
                        cand = page_names_cfg[key].strip()
                        if cand:
                            return _unique_name(cand, used_names)
                except TypeError:
                    continue
        # 2) existing pageName shared by all clusters on the page
        names = {c["page_name_hint"] for c in clusters_on_page if c["page_name_hint"]}
        if len(names) == 1:
            return _unique_name(next(iter(names)), used_names)
        # 3) descriptive page hint (not P1/1 style)
        if hint is not None and not _hint_is_numeric(hint):
            return _unique_name(str(hint), used_names)
        # 4) derive from cluster names
        cluster_names = []
        for c in clusters_on_page:
            if c["name"] not in cluster_names:
                cluster_names.append(c["name"])
        if len(cluster_names) == 1:
            derived = cluster_names[0]
        else:
            derived = " + ".join(cluster_names)
        return _unique_name(derived, used_names)

    pages_out: List[Dict[str, Any]] = []
    page_cluster_infos: List[List[Dict[str, Any]]] = []
    for pi, spec in enumerate(page_specs):
        page_id = page_ids[pi]
        name = pick_page_name(pi, spec, page_id)
        clusters_on_page = [infos[ci] for u in spec["units"] for ci in u["indices"]]
        page_cluster_infos.append(clusters_on_page)
        components: List[str] = []
        for c in clusters_on_page:
            for ref in c["refs"]:
                if ref not in components:
                    components.append(ref)
        show_tb = policy == "all"
        pages_out.append(
            {
                "id": page_id,
                "name": name,
                "clusters": [],  # filled after deciding names vs ids
                "clusterIds": [c["id"] for c in clusters_on_page],
                "components": components,
                "crossPageNets": [],
                "showTitleBlock": show_tb,
            }
        )

    # -- reference clusters by name when names are unique, else by id ------
    name_counts: Dict[str, int] = {}
    for info in infos:
        name_counts[info["name"]] = name_counts.get(info["name"], 0) + 1
    use_names = all(count == 1 for count in name_counts.values()) and all(
        name_counts.get(c["name"]) == 1 for page in page_cluster_infos for c in page
    )
    for page, clusters_on_page in zip(pages_out, page_cluster_infos):
        page["clusters"] = [c["name"] if use_names else c["id"] for c in clusters_on_page]

    # -- cross-page nets ----------------------------------------------------
    pages_for_net: Dict[str, set] = {}
    ref_to_page: Dict[str, int] = {}
    for pi, clusters_on_page in enumerate(page_cluster_infos):
        for c in clusters_on_page:
            for ref in c["refs"]:
                ref_to_page[ref] = pi
            for net in c["net_names"]:
                pages_for_net.setdefault(net, set()).add(pi)
            for net, members in c["members_by_net"].items():
                for m in members:
                    ref = m.split(".", 1)[0]
                    if ref in ref_to_page:
                        pages_for_net.setdefault(net, set()).add(ref_to_page[ref])
    if isinstance(net_map, dict):
        for net, members in net_map.items():
            if not isinstance(net, str) or not isinstance(members, list):
                continue
            for m in members:
                if not isinstance(m, str):
                    continue
                ref = m.split(".", 1)[0]
                if ref in ref_to_page:
                    pages_for_net.setdefault(net, set()).add(ref_to_page[ref])
    spanning = {net: pgs for net, pgs in pages_for_net.items() if len(pgs) > 1}
    cross_page_all = sorted(spanning.keys())
    for pi, page in enumerate(pages_out):
        page["crossPageNets"] = sorted(
            net for net, pgs in spanning.items() if pi in pgs
        )

    # -- expected reference counts -----------------------------------------
    expected_out = _build_expected(
        infos=infos,
        net_map=net_map,
        explicit=expected if isinstance(expected, dict) else None,
        cfg=cfg,
        input_doc=input_doc,
    )

    # -- project ------------------------------------------------------------
    project_out = _build_project(project, cfg, input_doc)

    # -- strategy -----------------------------------------------------------
    strategy: Dict[str, Any] = {
        "pageCount": len(pages_out),
        "maxClustersPerPage": max_clusters,
        "minClustersPerPage": min_clusters,
        "titleBlockPolicy": policy,
        "grouping": grouping,
        "clusterCount": len(infos),
        "crossPageNetCount": len(cross_page_all),
    }
    if "pageSize" in cfg:
        strategy["pageSize"] = cfg["pageSize"]
    for extra_key in ("strategy", "notes"):
        if extra_key in cfg and extra_key not in strategy:
            strategy[extra_key] = cfg[extra_key]

    plan: Dict[str, Any] = {
        "schema": SCHEMA,
        "project": project_out,
        "strategy": strategy,
        "pages": pages_out,
        "expected": expected_out,
        "crossPageNets": cross_page_all,
    }
    return plan


def _unique_name(name: str, used: set) -> str:
    candidate = name
    suffix = 2
    while candidate in used:
        candidate = "%s (%d)" % (name, suffix)
        suffix += 1
    used.add(candidate)
    return candidate


def _build_project(
    project: Optional[Dict[str, Any]],
    cfg: Dict[str, Any],
    input_doc: Dict[str, Any],
) -> Dict[str, Any]:
    out: Dict[str, Any] = {}
    for source in (input_doc.get("project"), cfg.get("project"), project):
        if isinstance(source, dict):
            out.update(source)
    for key in ("sourceProjectUuid", "sourcePath", "copyProjectUuid", "copyPath"):
        if key in cfg and key not in out:
            out[key] = cfg[key]
    if not out.get("sourceProjectUuid"):
        out["sourceProjectUuid"] = (
            cfg.get("sourceProjectUuid")
            or input_doc.get("sourceProjectUuid")
            or "unresolved"
        )
    return out


def _build_expected(
    infos: List[Dict[str, Any]],
    net_map: Optional[Dict[str, Any]],
    explicit: Optional[Dict[str, Any]],
    cfg: Dict[str, Any],
    input_doc: Dict[str, Any],
) -> Dict[str, Any]:
    computed_net_names: set = set()
    computed_members: Dict[str, set] = {}
    for info in infos:
        for net in info["net_names"]:
            computed_net_names.add(net)
            computed_members.setdefault(net, set())
        for net, members in info["members_by_net"].items():
            for m in members:
                computed_members.setdefault(net, set()).add(m)
    if isinstance(net_map, dict):
        for net, members in net_map.items():
            if not isinstance(net, str) or not isinstance(members, list):
                continue
            computed_net_names.add(net)
            computed_members.setdefault(net, set()).update(
                m for m in members if isinstance(m, str)
            )
    computed_net_count = len(computed_net_names)
    computed_conn_count = sum(len(v) for v in computed_members.values())

    if explicit is not None:
        out = dict(explicit)
        out.setdefault("netCount", computed_net_count)
        out.setdefault("connCount", computed_conn_count)
        out.setdefault("drcTotal", cfg.get("drcTotal", 0))
        return {
            "netCount": int(out["netCount"]),
            "connCount": int(out["connCount"]),
            "drcTotal": int(out["drcTotal"]),
            **{k: v for k, v in out.items() if k not in ("netCount", "connCount", "drcTotal")},
        }

    drc_total = cfg.get("drcTotal", input_doc.get("drcTotal", 0))
    return {
        "netCount": int(computed_net_count),
        "connCount": int(computed_conn_count),
        "drcTotal": int(drc_total),
    }


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cluster_to_pages.py",
        description=(
            "Plan schematic pages from functional clusters "
            "(output schema: lceda-cluster-to-pages-v1)."
        ),
    )
    parser.add_argument("--input", "-i", required=True, help="cluster list / wiring-plan JSON")
    parser.add_argument("--out", "-o", required=True, help="output page-plan JSON (or '-' for stdout)")
    parser.add_argument("--config", "-c", default=None, help="optional planner config JSON")
    parser.add_argument("--project-uuid", default=None, help="override project.sourceProjectUuid")
    parser.add_argument("--project-path", default=None, help="override project.sourcePath")
    parser.add_argument("--indent", type=int, default=2, help="JSON indent (default 2)")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        input_path = Path(args.input)
        doc = _load_json(input_path)
        cfg: Dict[str, Any] = {}
        if args.config:
            cfg = _load_json(Path(args.config))
            if not isinstance(cfg, dict):
                raise PlanError("config must be a JSON object")
        project = None
        if args.project_uuid or args.project_path:
            project = {}
            if args.project_uuid:
                project["sourceProjectUuid"] = args.project_uuid
            if args.project_path:
                project["sourcePath"] = args.project_path
        plan = plan_pages(doc, config=cfg, project=project)
    except (PlanError, OSError, json.JSONDecodeError) as exc:
        print("cluster_to_pages: error: %s" % exc, file=sys.stderr)
        return 2

    text = json.dumps(plan, ensure_ascii=False, indent=args.indent) + "\n"
    if args.out == "-":
        sys.stdout.write(text)
    else:
        out_path = Path(args.out)
        if out_path.parent and not out_path.parent.exists():
            out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        print(
            "cluster_to_pages: wrote %s (%d pages, %d clusters, %d cross-page nets)"
            % (
                out_path,
                len(plan["pages"]),
                plan["strategy"].get("clusterCount", 0),
                len(plan.get("crossPageNets", [])),
            )
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
