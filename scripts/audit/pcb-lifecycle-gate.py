#!/usr/bin/env python3
"""PCB lifecycle gates: completion report and PCB change/ECO record.

Structure/evidence/impact-declaration gate only. It does NOT replace native
DRC, release-gate checks, actual EDA readback, or user approval to order.
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
from pathlib import Path

try:
    import yaml
except Exception as exc:  # pragma: no cover
    print(json.dumps({"ok": False, "errors": [{"code": "YAML_UNAVAILABLE", "msg": str(exc)}]}))
    raise SystemExit(2)

OUT_SCHEMA = "lceda-pcb-lifecycle-gate/v1"
REPORT_DOC_SCHEMA = "lceda-pcb-design-report/v1"
ECO_DOC_SCHEMA = "lceda-pcb-eco/v1"
PLACEHOLDERS = ("<项目名>", "<填写", "待填写", "待补充", "TODO", "TBD", "<编号>", "<PCB-ECO-", "PCB-ECO-<编号>")
REPORT_SECTIONS = [
    "概要、版本与交付范围",
    "板框、机械、接口与装配",
    "层叠、工艺与阻抗边界",
    "电源、保护、热与载流",
    "关键信号、布线与铺铜策略",
    "布局、丝印、位号与可装配性",
    "验收证据与结果",
    "变更、未验证项与制造放行边界",
    "交付结论与遗留事项",
]
REPORT_EVIDENCE_TYPES = {"pcb-drc", "geometry", "routing-policy", "layout-quality", "release-gate", "render"}
ECO_SECTIONS = [
    "变更原因与用户原文",
    "变更前后差异",
    "影响分析",
    "回流/授权与版本",
    "执行与回滚步骤",
    "验证计划与判据",
    "原理图/上游联动",
    "未验证项与关闭条件",
    "验证证据与关闭记录",
]
ECO_CHANGE_CLASSES = {"layout", "routing", "pour", "silk", "policy", "footprint", "mechanical", "stackup", "other"}
ECO_ALLOWED_AFFECTS = {"placement", "routing", "pour", "silk", "policy", "footprint", "pcb", "requirements", "kickoff", "schematic", "bom", "docs", "release", "3d", "dfm"}


def is_placeholder(value) -> bool:
    s = str(value or "")
    return any(p.lower() in s.lower() for p in PLACEHOLDERS)


def as_int(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.isdigit():
        return int(value)
    return None


def parse_front_matter(path: Path, errors: list[dict]):
    raw = path.read_text(encoding="utf-8-sig")
    lines = raw.splitlines()
    fences = [i for i, line in enumerate(lines) if line.strip() == "---"]
    fm = {}
    if len(fences) < 2:
        errors.append({"code": "FRONT_MATTER_MISSING", "msg": "no delimited --- front matter found"})
    else:
        try:
            loaded = yaml.safe_load("\n".join(lines[fences[0] + 1:fences[1]])) or {}
            if isinstance(loaded, dict):
                fm = loaded
            else:
                errors.append({"code": "FRONT_MATTER_INVALID", "msg": "front matter is not a mapping"})
        except Exception as exc:
            errors.append({"code": "FRONT_MATTER_INVALID", "msg": f"YAML front matter parse failed: {exc}"})
    return raw, lines, fm


def check_project_date(fm: dict, errors: list[dict]):
    project = str(fm.get("project") or "").strip()
    if not project or is_placeholder(project):
        errors.append({"code": "PROJECT_MISSING", "msg": "front matter project must be filled"})
    date = fm.get("date")
    try:
        if isinstance(date, datetime.date):
            date = date.isoformat()
        datetime.date.fromisoformat(str(date))
    except Exception:
        errors.append({"code": "DATE_INVALID", "msg": "front matter date must be YYYY-MM-DD"})


def check_sections(lines: list[str], required: list[str], errors: list[dict]):
    headings = [(i, line) for i, line in enumerate(lines) if line.startswith("## ")]
    checked = []
    for req in required:
        hit = next(((i, line) for i, line in headings if req.lower() in line.lower()), None)
        if not hit:
            errors.append({"code": "REQUIRED_SECTION_MISSING", "msg": f"required section missing: {req}", "section": req})
            continue
        hi = hit[0]
        nxt = next((i for i, _ in headings if i > hi), len(lines))
        body = "\n".join(lines[hi + 1:nxt])
        checked.append(req)
        if len(re.sub(r"\s+", "", body)) < 20:
            errors.append({"code": "REQUIRED_SECTION_EMPTY", "msg": f"required section has no substantive content: {req}", "section": req})
        if is_placeholder(body):
            errors.append({"code": "PLACEHOLDER_LEFT", "msg": f"placeholder remains in section: {req}", "section": req})
    return checked


def check_existing_path(root: Path, value, code_prefix: str, label: str, errors: list[dict]):
    s = str(value or "").strip()
    if not s or is_placeholder(s):
        errors.append({"code": code_prefix + "_MISSING", "msg": f"front matter {label} must be filled"})
        return None
    p = Path(s)
    target = p if p.is_absolute() else (root / p)
    if not target.is_file():
        errors.append({"code": code_prefix + "_FILE_MISSING", "msg": f"{label} file not found: {s}", "path": s})
        return None
    return target


def check_evidence(root: Path, fm: dict, required_types: set[str], errors: list[dict]):
    raw_types = fm.get("evidence_types")
    types = {str(x).strip().lower() for x in raw_types} if isinstance(raw_types, list) else set()
    if not isinstance(raw_types, list) or not raw_types:
        errors.append({"code": "EVIDENCE_TYPES_MISSING", "msg": "front matter evidence_types must be a non-empty list"})
    missing = sorted(t for t in required_types if t not in types)
    if missing:
        errors.append({"code": "EVIDENCE_TYPES_INCOMPLETE", "msg": "evidence_types missing required categories: " + ", ".join(missing), "missing": missing})
    entries = fm.get("evidence")
    if not isinstance(entries, list) or not entries:
        errors.append({"code": "EVIDENCE_MISSING", "msg": "front matter evidence must be a non-empty list of existing files"})
        return types
    for i, entry in enumerate(entries):
        if isinstance(entry, dict):
            entry = entry.get("path")
        s = str(entry or "").strip()
        if not s or is_placeholder(s):
            errors.append({"code": "EVIDENCE_INVALID", "msg": f"evidence[{i}] is empty or placeholder"})
            continue
        p = Path(s)
        target = p if p.is_absolute() else (root / p)
        if not target.is_file():
            errors.append({"code": "EVIDENCE_FILE_MISSING", "msg": f"evidence file not found: {s} (resolved {target})", "path": s})
    return types


def check_report(path: Path, root: Path) -> dict:
    errors, warnings = [], []
    if not path.is_file():
        errors.append({"code": "REPORT_MISSING", "msg": f"PCB design report not found: {path}"})
        return {"schema": OUT_SCHEMA, "kind": "report", "ok": False, "file": str(path), "errors": errors, "warnings": warnings, "checkedSections": []}
    _, lines, fm = parse_front_matter(path, errors)
    check_project_date(fm, errors)
    if fm.get("schema") != REPORT_DOC_SCHEMA:
        errors.append({"code": "DOC_SCHEMA_INVALID", "msg": f"front matter schema must be {REPORT_DOC_SCHEMA}; got {fm.get('schema')!r}"})
    if str(fm.get("stage") or "").strip().lower() != "pcb":
        errors.append({"code": "STAGE_MISMATCH", "msg": "front matter stage must be pcb"})
    ver = as_int(fm.get("version"))
    if ver is None or ver < 1:
        errors.append({"code": "VERSION_INVALID", "msg": "front matter version must be a positive integer"})
    if str(fm.get("status") or "").strip().lower() != "complete":
        errors.append({"code": "REPORT_NOT_COMPLETE", "msg": f"report status must be complete before claiming PCB completion; got {fm.get('status')!r}"})
    for key, code in (("prepared_by", "PREPARED_BY_MISSING"), ("verified_by", "VERIFIED_BY_MISSING"), ("source", "SOURCE_MISSING")):
        if not str(fm.get(key) or "").strip() or is_placeholder(fm.get(key)):
            errors.append({"code": code, "msg": f"front matter {key} must be filled"})
    req_ver = as_int(fm.get("requirements_version"))
    if req_ver is None or req_ver < 1:
        errors.append({"code": "REQUIREMENTS_VERSION_INVALID", "msg": "front matter requirements_version must be a positive integer"})
    check_existing_path(root, fm.get("requirements_summary"), "REQUIREMENTS_SUMMARY", "requirements_summary", errors)
    check_existing_path(root, fm.get("routing_policy"), "ROUTING_POLICY", "routing_policy", errors)
    check_existing_path(root, fm.get("placement_plan"), "PLACEMENT_PLAN", "placement_plan", errors)
    check_existing_path(root, fm.get("layout_spec"), "LAYOUT_SPEC", "layout_spec", errors)
    checked = check_sections(lines, REPORT_SECTIONS, errors)
    types = check_evidence(root, fm, REPORT_EVIDENCE_TYPES, errors)
    return {"schema": OUT_SCHEMA, "kind": "report", "ok": not errors, "file": str(path), "project": fm.get("project"), "version": ver, "requirements_version": req_ver, "checkedSections": checked, "evidenceTypes": sorted(types), "errors": errors, "warnings": warnings, "scope": "PCB completion report structure/evidence existence only; not a technical or manufacturing sign-off"}


def check_eco(path: Path, root: Path, mode: str) -> dict:
    errors, warnings = [], []
    if not path.is_file():
        errors.append({"code": "ECO_MISSING", "msg": f"PCB ECO file not found: {path}"})
        return {"schema": OUT_SCHEMA, "kind": "eco", "mode": mode, "ok": False, "file": str(path), "errors": errors, "warnings": warnings, "checkedSections": []}
    _, lines, fm = parse_front_matter(path, errors)
    check_project_date(fm, errors)
    if fm.get("schema") != ECO_DOC_SCHEMA:
        errors.append({"code": "DOC_SCHEMA_INVALID", "msg": f"front matter schema must be {ECO_DOC_SCHEMA}; got {fm.get('schema')!r}"})
    eco_id = str(fm.get("id") or "").strip()
    if not re.match(r"^PCB-ECO-[A-Za-z0-9_-]+$", eco_id) or is_placeholder(eco_id):
        errors.append({"code": "ECO_ID_INVALID", "msg": "front matter id must look like PCB-ECO-001"})
    status = str(fm.get("status") or "").strip().lower()
    if status not in {"draft", "approved", "in_progress", "verified", "closed"}:
        errors.append({"code": "ECO_STATUS_INVALID", "msg": f"invalid ECO status: {status!r}"})
    change_class = str(fm.get("change_class") or "").strip().lower()
    if change_class not in ECO_CHANGE_CLASSES:
        errors.append({"code": "CHANGE_CLASS_INVALID", "msg": f"change_class must be one of {sorted(ECO_CHANGE_CLASSES)}"})
    for key, code in (("requested_by", "REQUESTED_BY_MISSING"), ("source", "SOURCE_MISSING")):
        if not str(fm.get(key) or "").strip() or is_placeholder(fm.get(key)):
            errors.append({"code": code, "msg": f"front matter {key} must be filled"})
    confirmed = str(fm.get("confirmed_by") or "").strip()
    if not confirmed or is_placeholder(confirmed):
        errors.append({"code": "CONFIRMED_BY_MISSING", "msg": "front matter confirmed_by must name who approved the change"})
    before = as_int(fm.get("requirements_before"))
    after = as_int(fm.get("requirements_after"))
    if before is None or before < 1:
        errors.append({"code": "REQUIREMENTS_BEFORE_INVALID", "msg": "requirements_before must be a positive integer"})
    if after is None or after < 1:
        errors.append({"code": "REQUIREMENTS_AFTER_INVALID", "msg": "requirements_after must be a positive integer"})
    if before is not None and after is not None and after < before:
        errors.append({"code": "VERSION_REGRESSION", "msg": "requirements_after must not be less than requirements_before"})
    affects_raw = fm.get("affects")
    affects = {str(x).strip().lower() for x in affects_raw} if isinstance(affects_raw, list) else set()
    if not isinstance(affects_raw, list) or not affects:
        errors.append({"code": "AFFECTS_MISSING", "msg": "front matter affects must be a non-empty list"})
    unknown = sorted(a for a in affects if a not in ECO_ALLOWED_AFFECTS)
    if unknown:
        errors.append({"code": "AFFECT_UNKNOWN", "msg": "affects contains unknown targets: " + ", ".join(unknown)})
    if change_class != "other" and "pcb" not in affects:
        errors.append({"code": "PCB_AFFECT_MISSING", "msg": "PCB ECO must include 'pcb' in affects (except change_class other with reason)"})
    for key in ("requires_kickoff", "requires_schematic_change"):
        if not isinstance(fm.get(key), bool):
            errors.append({"code": key.upper() + "_INVALID", "msg": f"front matter {key} must be true/false"})
    if change_class in {"mechanical", "stackup"} and fm.get("requires_kickoff") is not True:
        errors.append({"code": "KICKOFF_RECHECK_REQUIRED", "msg": "mechanical/stackup changes require requires_kickoff: true and re-confirmation of requirements/Kickoff"})
    if fm.get("requires_schematic_change") is True:
        se = str(fm.get("schematic_eco") or "").strip()
        if not se or is_placeholder(se):
            errors.append({"code": "SCHEMATIC_ECO_REF_MISSING", "msg": "requires_schematic_change: true requires schematic_eco path"})
        else:
            targets = [se]
            if not se.lower().endswith(".md"):
                targets = [se + ".md"]
            target = None
            for t in targets:
                p = Path(t)
                cand = p if p.is_absolute() else (root / p)
                if cand.is_file():
                    target = cand
                    break
            if target is None:
                errors.append({"code": "SCHEMATIC_ECO_FILE_MISSING", "msg": f"schematic_eco file not found: {se}"})
            elif mode == "close":
                _raw, _lines, sfm = parse_front_matter(target, [])
                if str(sfm.get("status") or "").strip().lower() not in {"verified", "closed"}:
                    errors.append({"code": "SCHEMATIC_ECO_NOT_CLOSED", "msg": f"referenced schematic ECO is not verified/closed: {se}"})
    checked = check_sections(lines, ECO_SECTIONS, errors)
    if mode == "plan":
        if status not in {"approved", "in_progress", "verified", "closed"}:
            errors.append({"code": "ECO_NOT_APPROVED", "msg": f"plan gate requires status approved/in_progress (or later); got {status!r}"})
    else:
        if status not in {"verified", "closed"}:
            errors.append({"code": "ECO_NOT_VERIFIED", "msg": f"close gate requires status verified/closed; got {status!r}"})
        if str(fm.get("verification_result") or "").strip().lower() != "pass":
            errors.append({"code": "VERIFICATION_NOT_PASS", "msg": "close gate requires front matter verification_result: pass"})
        required_types = {"pcb-drc", "geometry", "release-gate"}
        if affects & {"placement", "routing", "pour", "silk", "footprint"}:
            required_types.add("render")
        if fm.get("requires_schematic_change") is True:
            required_types |= {"netmap", "drc"}
        check_evidence(root, fm, required_types, errors)
    types = {str(x).strip().lower() for x in fm.get("evidence_types")} if isinstance(fm.get("evidence_types"), list) else set()
    return {"schema": OUT_SCHEMA, "kind": "eco", "mode": mode, "ok": not errors, "file": str(path), "id": eco_id, "project": fm.get("project"), "status": status, "change_class": change_class, "affects": sorted(affects), "requires_kickoff": fm.get("requires_kickoff"), "requires_schematic_change": fm.get("requires_schematic_change"), "schematic_eco": fm.get("schematic_eco"), "checkedSections": checked, "evidenceTypes": sorted(types), "errors": errors, "warnings": warnings, "scope": "PCB ECO process record structure, status and evidence existence only; not a technical/manufacturing sign-off"}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--kind", required=True, choices=["report", "eco"])
    ap.add_argument("--mode", choices=["plan", "close"], default="plan", help="ECO only")
    ap.add_argument("--file", required=True)
    ap.add_argument("--root", default=".")
    ap.add_argument("--out")
    args = ap.parse_args()
    path = Path(args.file)
    root = Path(args.root).resolve()
    out = check_report(path, root) if args.kind == "report" else check_eco(path, root, args.mode)
    if args.out:
        outp = Path(args.out)
        outp.parent.mkdir(parents=True, exist_ok=True)
        outp.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
