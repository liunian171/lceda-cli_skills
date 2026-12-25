#!/usr/bin/env python3
"""Lifecycle gates for schematic completion report and change/ECO records.

Checks document structure, explicit confirmation/status, evidence paths and
PCB-impact declarations. It is a process gate, NOT a technical correctness or
actual EDA readback proof.
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from pathlib import Path

try:
    import yaml
except Exception as exc:  # pragma: no cover
    print(json.dumps({"ok": False, "errors": [{"code": "YAML_UNAVAILABLE", "msg": str(exc)}]}))
    raise SystemExit(2)

OUT_SCHEMA = "lceda-schematic-lifecycle-gate/v1"
REPORT_DOC_SCHEMA = "lceda-schematic-design-report/v1"
ECO_DOC_SCHEMA = "lceda-schematic-eco/v1"
PLACEHOLDERS = ("<项目名>", "<填写", "待填写", "待补充", "TODO", "TBD", "<编号>", "<report", "<ECO-")

REPORT_SECTIONS = [
    "概要、版本与交付范围",
    "功能架构与设计意图",
    "电源、保护与热边界",
    "接口、引脚分配与关键网络",
    "选型与 BOM",
    "验收证据与结果",
    "变更、未验证项与上电注意",
    "交付结论与遗留事项",
]
REPORT_REQUIRED_EVIDENCE_TYPES = {"netmap", "drc", "render", "rules"}
RULES_EVIDENCE_SCHEMAS = ("schematic-page-rules-audit/v1", "lceda-sch-frame-check/v1")

ECO_SECTIONS = [
    "变更原因与用户原文",
    "变更前后差异",
    "影响分析",
    "回流路径与版本",
    "执行与回滚步骤",
    "验证计划与判据",
    "PCB 影响与处理",
    "未验证项与关闭条件",
    "验证证据与关闭记录",
]
ECO_CHANGE_CLASSES = {"function", "topology", "part", "ref", "note", "other"}
ECO_IMPACT_CLASSES = {"function", "topology", "part", "ref"}
ECO_ALLOWED_AFFECTS = {
    "requirements", "selection", "wiring", "wiring-plan", "page-plan",
    "schematic", "pcb", "bom", "docs", "tests",
}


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
        compact = re.sub(r"\s+", "", body)
        checked.append(req)
        if len(compact) < 20:
            errors.append({"code": "REQUIRED_SECTION_EMPTY", "msg": f"required section has no substantive content: {req}", "section": req})
        if is_placeholder(body):
            errors.append({"code": "PLACEHOLDER_LEFT", "msg": f"placeholder remains in section: {req}", "section": req})
    return checked


def check_evidence(root: Path, fm: dict, required_types: set[str], errors: list[dict]):
    raw_types = fm.get("evidence_types")
    types = {str(x).strip().lower() for x in raw_types} if isinstance(raw_types, list) else set()
    missing = sorted(t for t in required_types if t not in types)
    if not isinstance(raw_types, list) or not raw_types:
        errors.append({"code": "EVIDENCE_TYPES_MISSING", "msg": "front matter evidence_types must be a non-empty list"})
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


def _rules_doc_summary(doc: dict) -> dict:
    """把规则审计 JSON 归一成 {schema, ok, errors, byRule}；多 brief 的 results 逐个合并。"""
    if isinstance(doc.get("results"), list):
        parts = [_rules_doc_summary(x) for x in doc["results"] if isinstance(x, dict)]
        by_rule: dict = {}
        for p in parts:
            for k, v in p["byRule"].items():
                by_rule[k] = by_rule.get(k, 0) + v
        return {"schema": doc.get("schema"), "ok": bool(parts) and all(p["ok"] for p in parts),
                "errors": sum(p["errors"] for p in parts), "byRule": by_rule}

    schema = doc.get("schema")
    errs, by_rule = 0, {}
    if schema == "schematic-page-rules-audit/v1":
        for f in doc.get("findings") or []:
            if isinstance(f, dict) and str(f.get("severity")) == "error":
                rule = str(f.get("rule"))
                errs += 1
                by_rule[rule] = by_rule.get(rule, 0) + 1
    elif schema == "lceda-sch-frame-check/v1":
        for v in doc.get("violations") or []:
            if isinstance(v, dict) and str(v.get("severity")) == "error":
                rule = str(v.get("rule"))
                n = int(v.get("count") or 1)
                errs += n
                by_rule[rule] = by_rule.get(rule, 0) + n
    return {"schema": schema, "ok": doc.get("ok") is True, "errors": errs, "byRule": by_rule}


def check_rules_evidence(root: Path, fm: dict, errors: list[dict]) -> dict:
    """规则审计证据必须「真清零」，不是「文件存在」。

    旧门禁只校验 evidence 里的文件存在，于是拿着 3 条 error 的规则审计 JSON 也能 ok:true。
    这里额外要求：至少一份规则审计 JSON（两个 schema 之一），且 ok=true、error 级违规数为 0。
    只声明规则而拿不出证据的（例如只有空 {} 的占位文件）同样判红。
    """
    entries = fm.get("evidence") or []
    found = []
    for entry in entries if isinstance(entries, list) else []:
        if isinstance(entry, dict):
            entry = entry.get("path")
        s = str(entry or "").strip()
        if not s or is_placeholder(s):
            continue
        p = Path(s)
        target = p if p.is_absolute() else (root / p)
        if not target.is_file():
            continue
        try:
            doc = json.loads(target.read_text(encoding="utf-8", errors="ignore"))
        except Exception:  # noqa: BLE001 — 非 JSON 证据与规则无关，跳过
            continue
        if not isinstance(doc, dict) or doc.get("schema") not in RULES_EVIDENCE_SCHEMAS:
            continue
        summary = _rules_doc_summary(doc)
        summary["path"] = s
        found.append(summary)

    if not found:
        errors.append({"code": "RULES_EVIDENCE_MISSING",
                       "msg": "缺少规则审计证据：需附 schematic-page-rules-audit/v1 或 lceda-sch-frame-check/v1 的 JSON"})
        return {"files": 0, "errorViolations": 0}
    for f in found:
        if not f["ok"]:
            errors.append({"code": "RULES_EVIDENCE_NOT_OK",
                           "msg": f"规则审计未通过（ok != true）: {f['path']}", "path": f["path"]})
        if f["errors"]:
            errors.append({"code": "RULES_ERRORS_PRESENT",
                           "msg": f"规则审计仍有 {f['errors']} 条 error: {f['byRule']}",
                           "path": f["path"], "byRule": f["byRule"]})
    return {"files": len(found), "errorViolations": sum(f["errors"] for f in found)}


def check_report(path: Path, root: Path) -> dict:
    errors, warnings = [], []
    if not path.is_file():
        errors.append({"code": "REPORT_MISSING", "msg": f"design report not found: {path}"})
        return {"schema": OUT_SCHEMA, "kind": "report", "ok": False, "file": str(path), "errors": errors, "warnings": warnings, "checkedSections": []}
    raw, lines, fm = parse_front_matter(path, errors)
    check_project_date(fm, errors)
    if fm.get("schema") != REPORT_DOC_SCHEMA:
        errors.append({"code": "DOC_SCHEMA_INVALID", "msg": f"front matter schema must be {REPORT_DOC_SCHEMA}; got {fm.get('schema')!r}"})
    if str(fm.get("stage") or "").strip().lower() != "schematic":
        errors.append({"code": "STAGE_MISMATCH", "msg": "front matter stage must be schematic"})
    ver = as_int(fm.get("version"))
    if ver is None or ver < 1:
        errors.append({"code": "VERSION_INVALID", "msg": "front matter version must be a positive integer"})
    if str(fm.get("status") or "").strip().lower() != "complete":
        errors.append({"code": "REPORT_NOT_COMPLETE", "msg": f"report status must be complete before claiming schematic completion; got {fm.get('status')!r}"})
    for key, code in (("prepared_by", "PREPARED_BY_MISSING"), ("verified_by", "VERIFIED_BY_MISSING"), ("source", "SOURCE_MISSING")):
        val = str(fm.get(key) or "").strip()
        if not val or is_placeholder(val):
            errors.append({"code": code, "msg": f"front matter {key} must be filled"})
    req_ver = as_int(fm.get("requirements_version"))
    if req_ver is None or req_ver < 1:
        errors.append({"code": "REQUIREMENTS_VERSION_INVALID", "msg": "front matter requirements_version must be a positive integer"})
    summary = str(fm.get("requirements_summary") or "").strip()
    if not summary or is_placeholder(summary):
        errors.append({"code": "REQUIREMENTS_SUMMARY_MISSING", "msg": "front matter requirements_summary must be filled"})
    else:
        sp = Path(summary)
        target = sp if sp.is_absolute() else (root / sp)
        if not target.is_file():
            errors.append({"code": "REQUIREMENTS_SUMMARY_FILE_MISSING", "msg": f"requirements_summary file not found: {summary}", "path": summary})
    checked = check_sections(lines, REPORT_SECTIONS, errors)
    types = check_evidence(root, fm, REPORT_REQUIRED_EVIDENCE_TYPES, errors)
    rules_ev = check_rules_evidence(root, fm, errors)
    return {"schema": OUT_SCHEMA, "kind": "report", "ok": not errors, "file": str(path), "project": fm.get("project"), "version": ver, "requirements_version": req_ver, "checkedSections": checked, "evidenceTypes": sorted(types), "rulesEvidence": rules_ev, "errors": errors, "warnings": warnings, "scope": "schematic completion report structure + evidence existence + 规则审计真清零（不含电气/热/EMI 正确性）"}


def check_eco(path: Path, root: Path, mode: str) -> dict:
    errors, warnings = [], []
    if not path.is_file():
        errors.append({"code": "ECO_MISSING", "msg": f"ECO file not found: {path}"})
        return {"schema": OUT_SCHEMA, "kind": "eco", "mode": mode, "ok": False, "file": str(path), "errors": errors, "warnings": warnings, "checkedSections": []}
    raw, lines, fm = parse_front_matter(path, errors)
    check_project_date(fm, errors)
    if fm.get("schema") != ECO_DOC_SCHEMA:
        errors.append({"code": "DOC_SCHEMA_INVALID", "msg": f"front matter schema must be {ECO_DOC_SCHEMA}; got {fm.get('schema')!r}"})
    eco_id = str(fm.get("id") or "").strip()
    if not re.match(r"^ECO-[A-Za-z0-9_-]+$", eco_id) or is_placeholder(eco_id):
        errors.append({"code": "ECO_ID_INVALID", "msg": "front matter id must look like ECO-001"})
    status = str(fm.get("status") or "").strip().lower()
    if status not in {"draft", "approved", "in_progress", "verified", "closed"}:
        errors.append({"code": "ECO_STATUS_INVALID", "msg": f"invalid ECO status: {status!r}"})
    change_class = str(fm.get("change_class") or "").strip().lower()
    if change_class not in ECO_CHANGE_CLASSES:
        errors.append({"code": "CHANGE_CLASS_INVALID", "msg": f"change_class must be one of {sorted(ECO_CHANGE_CLASSES)}"})
    for key, code in (("requested_by", "REQUESTED_BY_MISSING"), ("source", "SOURCE_MISSING")):
        if not str(fm.get(key) or "").strip() or is_placeholder(fm.get(key)):
            errors.append({"code": code, "msg": f"front matter {key} must be filled"})
    pcb_started = fm.get("pcb_started")
    if not isinstance(pcb_started, bool):
        errors.append({"code": "PCB_STARTED_INVALID", "msg": "front matter pcb_started must be true/false"})
        pcb_started = False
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
    if pcb_started and change_class in ECO_IMPACT_CLASSES and "pcb" not in affects:
        errors.append({"code": "PCB_IMPACT_NOT_DECLARED", "msg": "PCB already started and this change class must affect pcb; include 'pcb' in affects and complete the PCB impact section"})
    checked = check_sections(lines, ECO_SECTIONS, errors)
    confirmed = str(fm.get("confirmed_by") or "").strip()
    if not confirmed or is_placeholder(confirmed):
        errors.append({"code": "CONFIRMED_BY_MISSING", "msg": "front matter confirmed_by must name who approved the change"})
    if mode == "plan":
        if status not in {"approved", "in_progress", "verified", "closed"}:
            errors.append({"code": "ECO_NOT_APPROVED", "msg": f"plan gate requires status approved/in_progress (or later); got {status!r}"})
    else:  # close
        if status not in {"verified", "closed"}:
            errors.append({"code": "ECO_NOT_VERIFIED", "msg": f"close gate requires status verified/closed; got {status!r}"})
        if str(fm.get("verification_result") or "").strip().lower() != "pass":
            errors.append({"code": "VERIFICATION_NOT_PASS", "msg": "close gate requires front matter verification_result: pass"})
        required_types = {"netmap", "drc"}
        if "pcb" in affects:
            required_types |= {"pcb-drc", "pcb-release-gate"}
        types = check_evidence(root, fm, required_types, errors)
    types = {str(x).strip().lower() for x in fm.get("evidence_types")} if isinstance(fm.get("evidence_types"), list) else set()
    return {"schema": OUT_SCHEMA, "kind": "eco", "mode": mode, "ok": not errors, "file": str(path), "id": eco_id, "project": fm.get("project"), "status": status, "change_class": change_class, "pcb_started": pcb_started, "affects": sorted(affects), "checkedSections": checked, "evidenceTypes": sorted(types), "errors": errors, "warnings": warnings, "scope": "ECO process record structure, approval/status and evidence existence only; not a technical correctness proof"}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--kind", required=True, choices=["report", "eco"])
    ap.add_argument("--mode", choices=["plan", "close"], default="plan", help="ECO only: plan gate before edits, close gate after verification")
    ap.add_argument("--file", required=True)
    ap.add_argument("--root", default=".")
    ap.add_argument("--out")
    args = ap.parse_args()
    path = Path(args.file)
    root = Path(args.root).resolve()
    if args.kind == "report":
        out = check_report(path, root)
    else:
        out = check_eco(path, root, args.mode)
    if args.out:
        outp = Path(args.out)
        outp.parent.mkdir(parents=True, exist_ok=True)
        outp.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
