# PCB routing policy examples

| file | purpose |
|---|---|
| `smoke-policy.yaml` + `smoke-geometry.json` → `smoke-audit.json` | minimal **PASS** fixture for learning CLI/output; synthetic, not a board reference |
| `policy-example.yaml` | worked project policy derived from the portable power-quality-analyzer review; **not universal defaults** |
| `../../design/power-analyzer-pcb-review/target-geometry.json` + `policy-audit-example.json` | real source-derived geometry and the example audit result (99 findings, including via-in-pad/stack-up risks) |
| `policy-liangshan-example.yaml` + `../../design/liangshan-pi-pcb-review/target-geometry.json` → `policy-audit-example.json` | GD32F450+SDRAM dense double-sided example: 4-layer planes, serpentine arc length groups, explicit teardrops, zero via-in-pad, **but imported copy native DRC failed 16 (duplicate vias / plane clearance / netlist mismatch)**; layout-style reference only |

Run the synthetic smoke case:

```bash
python scripts/audit/pcb-routing-policy-audit.py \
  --geometry examples/pcb-routing/smoke-geometry.json \
  --policy examples/pcb-routing/smoke-policy.yaml \
  --out examples/pcb-routing/smoke-audit.json
```

Expected: exit 0, `verdict: PASS`, `counts.errors: 0`.

Re-run the energy-analyzer example (project evidence only, never edits the target):

```bash
python design/power-analyzer-pcb-review/export_policy_geometry.py
python scripts/audit/pcb-routing-policy-audit.py \
  --geometry design/power-analyzer-pcb-review/target-geometry.json \
  --policy examples/pcb-routing/policy-example.yaml \
  --out design/power-analyzer-pcb-review/policy-audit-example.json
```

Expected: exit 1 / `verdict: FAIL` under this strict example. Native DRC is passed, but
the policy deliberately forbids unfilled via-in-pad, rejects the anomalous stack-up
total thickness and tests class-specific long-diagonal/bend limits. Read the JSON
instead of treating either exit code as the whole conclusion.

Re-run the Liangshan Pi worked example (copy `workcopy` is temporary and removed):

```bash
python design/liangshan-pi-pcb-review/export_policy_geometry.py
python scripts/audit/pcb-routing-policy-audit.py \
  --geometry design/liangshan-pi-pcb-review/target-geometry.json \
  --policy examples/pcb-routing/policy-liangshan-example.yaml \
  --out design/liangshan-pi-pcb-review/policy-audit-example.json
```

Expected: exit 1 / `FAIL 11` — `DRC_VIOLATIONS` ×1 summarizing 16 native violations
(1 plane clearance, 14 hole-to-hole, 1 netlist mismatch) plus
`ROUTE_COINCIDENT_VIA_GROUP` ×10 (two triple + eight double = 12 excess vias).
`ROUTE_LENGTH_GROUP_OK` ×1 shows inferred EXMC_A0-A5 spread 1.284 mm ≤ 1.5 mm.
`viaInPad=0/429`, `teardrops=1138`, `arcRole=serpentine` reports are also present.
This confirms the audit surfaces real import-integrity issues rather than
labeling a popular reference board as clean.

The input contract and field semantics are in `docs/pcb-routing-policy.md`. The
sample policy is schema-validated by `schemas/pcb-routing-policy.schema.json` in the
unit tests. Copy the starter `rules/pcb-routing-policy.yaml` for a real project and
set values from its stack-up, fab, current and signal requirements.
