#!/usr/bin/env python3
"""Pre-design requirements-summary gate (schematic / PCB).

Blocks starting a NEW drawing until the project has a user-confirmed requirements
summary. This is a process gate on document structure and confirmation state,
NOT a proof that the requirements are technically correct.
"""
from __future__ import annotations
import argparse, datetime, json, re, sys
from pathlib import Path
try:
    import yaml
except Exception as e:  # pragma: no cover
    print(json.dumps({"ok": False, "errors": [{"code": "YAML_UNAVAILABLE", "msg": str(e)}]}))
    raise SystemExit(2)

SCHEMA = "lceda-pre-design-requirements-gate/v1"
DOC_SCHEMA = "lceda-pre-design-requirements/v1"
REQUIRED = {
    "schematic": [
        "功能与使用场景", "实现方式与系统框图", "选型要求与约束",
        "接口、电气与电源边界", "关键器件、封装与可制造性",
        "保护、热、EMC/ESD 边界", "验证、交付与验收", "未决问题、风险与用户确认",
    ],
    "pcb": [
        "上游冻结输入", "功能、使用场景与产品形态",
        "机械、板框、安装孔与接口位置", "层叠、工艺、装配面与阻抗",
        "电源、保护、热与载流边界", "关键信号、EMC 与布线路由优先级",
        "布局对齐、GND via、丝印与位号要求", "交付、验收与 waiver 政策",
        "未决问题、风险与用户确认",
    ],
}
PLACEHOLDERS = ("<项目名>", "待填写", "待补充", "TODO", "TBD")


def check_file(path: Path, stage: str) -> dict:
    errors, warnings = [], []

    def err(code, msg, **d):
        errors.append({"code": code, "msg": msg, **d})

    if not path.is_file():
        err("REQUIREMENTS_SUMMARY_MISSING", f"requirements summary not found: {path}")
        return {"schema": SCHEMA, "ok": False, "stage": stage, "file": str(path),
                "errors": errors, "warnings": warnings, "checkedSections": []}
    raw = path.read_text(encoding="utf-8-sig")
    lines = raw.splitlines()
    fences = [i for i, l in enumerate(lines) if l.strip() == "---"]
    if len(fences) < 2:
        err("FRONT_MATTER_MISSING", "no delimited --- front matter found")
        fm = {}
    else:
        try:
            fm = yaml.safe_load("\n".join(lines[fences[0] + 1:fences[1]])) or {}
            if not isinstance(fm, dict):
                err("FRONT_MATTER_INVALID", "front matter is not a mapping")
                fm = {}
        except Exception as e:
            err("FRONT_MATTER_INVALID", f"YAML front matter parse failed: {e}")
            fm = {}
    if fm.get("schema") != DOC_SCHEMA:
        err("DOC_SCHEMA_INVALID", f"front matter schema must be {DOC_SCHEMA}; got {fm.get('schema')!r}")
    if str(fm.get("stage") or "").strip() != stage:
        err("STAGE_MISMATCH", f"front matter stage must be {stage}; got {fm.get('stage')!r}")
    project = str(fm.get("project") or "").strip()
    if not project or project in PLACEHOLDERS:
        err("PROJECT_MISSING", "front matter project must be filled")
    ver = fm.get("version")
    if isinstance(ver, bool) or not (isinstance(ver, int) or (isinstance(ver, str) and ver.isdigit())):
        err("VERSION_INVALID", "front matter version must be a positive integer")
    elif int(ver) < 1:
        err("VERSION_INVALID", "front matter version must be >= 1")
    date = fm.get("date")
    try:
        if isinstance(date, datetime.date):
            date = date.isoformat()
        datetime.date.fromisoformat(str(date))
    except Exception:
        err("DATE_INVALID", "front matter date must be YYYY-MM-DD")
    if str(fm.get("status") or "").strip().lower() != "confirmed":
        err("NOT_USER_CONFIRMED", f"front matter status must be confirmed before drawing; got {fm.get('status')!r}")
    conf = str(fm.get("confirmed_by") or "").strip()
    if not conf or any(p in conf for p in PLACEHOLDERS):
        err("CONFIRMED_BY_MISSING", "front matter confirmed_by must name who confirmed the summary")
    src = str(fm.get("source") or "").strip()
    if not src or any(p in src for p in PLACEHOLDERS):
        err("SOURCE_MISSING", "front matter source must reference the user request/answer")

    headings = [(i, l) for i, l in enumerate(lines) if l.startswith("## ")]
    checked = []
    for req in REQUIRED[stage]:
        hit = next(((i, l) for i, l in headings if req in l), None)
        if not hit:
            err("REQUIRED_SECTION_MISSING", f"required section missing: {req}", section=req)
            continue
        hi = hit[0]
        nxt = next((i for i, _ in headings if i > hi), len(lines))
        body = "\n".join(lines[hi + 1:nxt])
        compact = re.sub(r"\s+", "", body)
        checked.append(req)
        if len(compact) < 20:
            err("REQUIRED_SECTION_EMPTY", f"required section has no substantive content: {req}", section=req)
        for ph in PLACEHOLDERS:
            if ph in body:
                err("PLACEHOLDER_LEFT", f"placeholder {ph!r} remains in section: {req}", section=req)
                break
    return {"schema": SCHEMA, "ok": not errors, "stage": stage, "file": str(path),
            "project": project or None, "version": ver, "date": str(date),
            "status": fm.get("status"), "confirmed_by": conf or None,
            "checkedSections": checked, "errors": errors, "warnings": warnings,
            "scope": "pre-write process gate: document structure + explicit user confirmation only; not a proof of technical correctness"}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stage", required=True, choices=["schematic", "pcb"])
    ap.add_argument("--file", required=True)
    ap.add_argument("--out")
    a = ap.parse_args()
    out = check_file(Path(a.file), a.stage)
    if a.out:
        Path(a.out).write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("ok", "stage", "file", "checkedSections", "errors")}, ensure_ascii=False))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
