# UNO R3 → generic cluster specs (regression / demonstration example)

This directory is generated from the real UNO R3 assets already recorded in the
repository. Nothing here is hand-invented and nothing touches the EDA project.

| File | What it is |
|---|---|
| `uno-r3.clusters.json` | `lceda-wiring-plan-v1` containing 8 `lceda-cluster-spec-v1` clusters (P1: 2, P2: 3, P3: 3) |
| `page-plan.json` | `lceda-cluster-to-pages-v1` produced by `scripts/design/cluster_to_pages.py` from the clusters above |

## Counts (checked by `tests/test_cluster_to_pages.py`)

| Item | Value |
|---|---:|
| pages / clusters / components | 3 / 8 / 30 |
| nets / net members (connections) | 38 / 137 (same as final `netMap`) |
| wire trees / source-LINE segments | 119 / 148 (P1 25/34, P2 15/35, P3 79/79) |
| netflags | 21 (P1 11, P2 10) |
| net labels | 99 (P1 15, P2 5, P3 79) |
| page-plan cross-page nets | 9 (`+3V3`, `+5V`, `D0`, `D1`, `D13`, `DTR`, `GND`, `RESET`, `VIN`) |
| page-plan expected | `netCount=38`, `connCount=137`, `drcTotal=0` |

## Regenerate

From the repository root:

```powershell
python scripts/design/uno_to_generic.py `
  --out examples/uno-r3/generic/uno-r3.clusters.json `
  --page-plan-out examples/uno-r3/generic/page-plan.json
```

The same page plan can be produced with the standalone planner CLI:

```powershell
python scripts/design/cluster_to_pages.py `
  --input examples/uno-r3/generic/uno-r3.clusters.json `
  --out examples/uno-r3/generic/page-plan.json
```

Validate against the shared schemas (0 errors, 0 warnings):

```powershell
python scripts/design/schema_validate.py `
  examples/uno-r3/generic/uno-r3.clusters.json `
  examples/uno-r3/generic/page-plan.json
```

Run the tests:

```powershell
python tests/test_cluster_to_pages.py
```

## Where each field comes from

* **Pages / clusters / boxes / members** — `design/uno-multipage-plan-v5.json`
  (cross-checked with `design/uno-cluster-plan.json`).
* **Component metadata** (`partKey`, `name`, `lcsc`) — `design/uno-plan.json`.
* **Pins** — `design/uno-probeD.json` unrotated symbol offsets
  (`pins[].x/y`); world pin = anchor + `R_ccw(rotation) · pin`.
* **Anchors / absolute pins** — `design/local-migration/pages-pre-work.json`
  (P1/P2), `design/uno-mp-geom-now.json` (P3, unchanged since), overridden by
  the recorded apply results for the local rework:
  * `design/uno-c1c6-adjust-c1.json` (C1 final),
  * `design/uno-c1c6-feedback-apply.json` (C6 final),
  * `design/uno-u3-opt3-p2.json` (C7 final),
  * `design/uno-c4c5-apply-p2.json` (R5, C5, R6, LED1, R7, LED2 final).
* **Rotation** — derived for every component by matching probeD offsets to the
  recorded absolute pins (unique candidate) and checked against the explicit
  apply-log rotation where one exists.
* **Nets / members** — final `netMap` in
  `design/local-migration/after-e34-P{1,2,3}.json` (all three pages agree).
  Members are cluster-local; the union over clusters reproduces the 38 nets /
  137 connections exactly.
* **Wires** — final snapshot `wires` from `after-e34-P*.json`. For P1/P2 the
  snapshot `getAll().line` value is pseudo geometry (zero-length, duplicated
  and diagonal artefacts in branch groups); `uno_to_generic.py` recovers the
  real orthogonal source-LINE tree by dropping zero-length/non-orthogonal
  artefacts and de-duplicating undirected edges. The recovered per-page
  segment totals match the authoritative `sourceSegCount` in
  `design/local-migration/e27-summary.json` (34 / 35 / 79). P3 is already
  clean single-segment stubs.
* **Flags** — final snapshot component ids (non-electrical placeholder
  excluded) + `design/uno-usb-opt-*`, `design/uno-v9-apply-p1.json`,
  `design/uno-usbgnd-merge-apply-p1.json`, `design/uno-c1c6-*`,
  `design/uno-u3-opt3-p2.json`, `design/uno-c4c5-apply-p2.json` for
  type / anchor / rot / `showName` (the final snapshots do not carry flag
  visibility or type).
* **Labels** — final snapshot wire-parent `Name` attributes; netflag Name
  attributes are represented by `flags[].showName` instead. Label rotation is
  taken from the recorded geometry/label dump when present, otherwise derived
  from the parent wire orientation (all final net labels sit on horizontal
  wires, `rot=0`).

## Known derived fields (not stored directly in the final snapshots)

The final `after-e34-P*.json` snapshots store wires/labels/comps/netMap/DRC but
not component anchors/rotation, flag type/showName or label rotation. Those
values are reconstructed from the recorded apply logs and final pin geometry
as described above; no placeholder values are used and `unresolved` is `[]`.
