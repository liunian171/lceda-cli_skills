#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""lcsc-datasheet.py —— 通过立创商城数据手册页下载“具体 LCSC 料号”的 PDF 数据手册。

背景（2026-12-22 实测）：
- `lceda-pro doc api --search datasheet` 在 eda 公开命名空间中无结果；没有专门的取手册 API。
- 但 `eda.lib_Device.getByLcscIds('C2687116')` 返回对象的 `otherProperty.Datasheet` 是
  立创商城数据手册页 URL（`https://item.szlcsc.com/datasheet/<型号>/<id>.html`）。
- 该页面是 Next.js SSR，HTML 的 `<script id="__NEXT_DATA__">` 中
  `props.pageProps.webData.productRecord.pdfFileDetailVO.fileUrl`（优先，配 `urlSign`）
  或 `fileTypeVOList[].detailVOList[].fileUrl` 给出真实 PDF 路径；PDF 位于
  `https://atta.szlcsc.com<fileUrl>`。
- 默认 Python UA 会被站点的 405 拦截；本脚本带浏览器 UA + Referer。
- 有些料号 `Datasheet` 为空（如 C717054 LM66100DCKR、C9900014631 SS14），此时必须回退原厂资料。

用法：
  # 通过当前打开的 EDA 会话取得 Datasheet 链接并下载 PDF
  python scripts/audit/lcsc-datasheet.py --lcsc C2687116 C438897 --out-dir design/uno-improve/datasheets/lcsc
  # 直接给立创数据手册页 URL（无需 EDA 会话）
  python scripts/audit/lcsc-datasheet.py --url https://item.szlcsc.com/datasheet/USBLC6-2SC6/2790619.html --out-dir ...
  # 直接给原厂/其他 PDF URL（不需要解析页面）
  python scripts/audit/lcsc-datasheet.py --url https://example.com/x.pdf --name custom --out-dir ...

输出：PDF 落盘 + `<out-dir>/index.json`（追加/更新），标准输出为每条结果的 JSON summary。
注意：这是对公开网页 SSR 数据的解析，不是官方稳定 API；页面改版时脚本会报错，需要回退手工下载。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import ssl
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")


def http_get(url: str, referer: str | None = None, timeout: int = 40) -> bytes:
    headers = {
        "User-Agent": UA,
        "Accept": "text/html,application/xhtml+xml,application/pdf,*/*",
        "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    }
    if referer:
        headers["Referer"] = referer
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=timeout, context=ssl.create_default_context()) as r:
        return r.read()


def safe_name(s: str) -> str:
    s = re.sub(r"[^A-Za-z0-9._-]+", "_", s).strip("._-")
    return s[:80] or "datasheet"


def eda_get_links(ids: list[str], session: str, timeout_ms: int = 120000) -> list[dict]:
    """调用 lceda-pro invoke 读取 lib_Device.getByLcscIds(id).otherProperty.Datasheet。"""
    exe = shutil.which("lceda-pro") or shutil.which("lceda-pro.exe")
    if not exe:
        raise RuntimeError("找不到 lceda-pro 可执行文件；请把 --url 直接传给脚本。")
    tmp = ROOT / "design" / "_tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    js = tmp / f"lcsc-datasheet-links-{int(time.time())}.js"
    code = "\n".join([
        "const ids = (typeof __CLI__ !== 'undefined' && __CLI__.args && __CLI__.args.ids) || [];",
        "const out = [];",
        "for (const id of ids) {",
        "  let d = null, err = null;",
        "  try { d = await eda.lib_Device.getByLcscIds(String(id)); } catch (e) { err = String((e && e.message) || e).slice(0, 200); }",
        "  if (!d) { out.push({ lcsc: String(id), missing: !err, err }); continue; }",
        "  let prop = d.otherProperty;",
        "  if (typeof prop === 'string') { try { prop = JSON.parse(prop); } catch (e) { prop = {}; } }",
        "  out.push({ lcsc: String(id), name: d.name || null, manufacturer: d.manufacturer || null, supplierId: d.supplierId || null, datasheet: (prop && (prop.Datasheet || prop.datasheet)) || null });",
        "}",
        "return out;",
    ])
    js.write_text(code, encoding="utf-8")
    try:
        r = subprocess.run(
            [exe, "invoke", "--session", session, "--timeout", str(timeout_ms),
             "--code-file", str(js), "--args", json.dumps({"ids": ids})],
            capture_output=True, timeout=timeout_ms / 1000.0 + 60,
        )
        out = r.stdout.decode("utf-8", "replace")
        i = out.find("{")
        if i < 0:
            raise RuntimeError("lceda-pro invoke 没有返回 JSON: " + (out + r.stderr.decode("utf-8", "replace"))[:500])
        d = json.loads(out[i:])
        if not d.get("ok"):
            raise RuntimeError("lceda-pro invoke 失败: " + json.dumps(d, ensure_ascii=False)[:500])
        return d.get("value") or []
    finally:
        try:
            js.unlink()
        except OSError:
            pass


def parse_next_data(html: str) -> dict:
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        raise RuntimeError("页面里没有 __NEXT_DATA__（可能被反爬/改版）")
    return json.loads(m.group(1))


def extract_pdf_from_page(page_url: str) -> dict:
    """从立创数据手册页取 PDF 路径/签名；返回 {pdf_url, name, title, ...}。"""
    html = http_get(page_url, referer="https://item.szlcsc.com/").decode("utf-8", "replace")
    j = parse_next_data(html)
    rec = (((j.get("props") or {}).get("pageProps") or {}).get("webData") or {}).get("productRecord")
    if not isinstance(rec, dict):
        raise RuntimeError("__NEXT_DATA__ 中找不到 productRecord")
    pdf = rec.get("pdfFileDetailVO") or {}
    file_url = pdf.get("fileUrl") or ""
    sign = pdf.get("urlSign") or ""
    source = "pdfFileDetailVO"
    if not file_url:
        for g in rec.get("fileTypeVOList") or []:
            for d in g.get("detailVOList") or []:
                u = d.get("fileUrl") or ""
                if u.lower().endswith(".pdf"):
                    file_url, sign, source = u, "", "fileTypeVOList"
                    break
            if file_url:
                break
    if not file_url:
        raise RuntimeError("数据手册页里未找到 PDF 文件链接（可能只有预览/无资料）")
    if file_url.startswith("http://") or file_url.startswith("https://"):
        pdf_url = file_url
    else:
        pdf_url = "https://atta.szlcsc.com" + file_url
    if sign:
        pdf_url += sign if sign.startswith("?") else "?" + sign
    return {
        "pdf_url": pdf_url,
        "pdf_source": source,
        "pdf_file_name": pdf.get("fileName") or None,
        "page_file_name": rec.get("productName") or rec.get("fileName") or None,
        "product_name": rec.get("productName") or rec.get("name") or None,
        "product_model": rec.get("productModel") or None,
        "product_code": rec.get("productCode") or None,
    }


def download_one(tag: str, name: str | None, page_url: str | None, pdf_url: str | None,
                 out_dir: Path, referer: str | None, force: bool = False) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    rec: dict = {"tag": tag, "name": name, "page_url": page_url, "fetched_at": time.strftime("%Y-%m-%d %H:%M:%S")}
    if pdf_url:
        rec["pdf_url"] = pdf_url
        rec["pdf_source"] = "direct"
    elif page_url:
        try:
            x = extract_pdf_from_page(page_url)
            rec.update(x)
            pdf_url = rec["pdf_url"]
            if not rec.get("name"):
                rec["name"] = rec.get("product_model") or rec.get("product_name") or name
        except Exception as e:  # noqa: BLE001
            rec.update({"ok": False, "error": "PARSE_PAGE_FAILED", "detail": str(e)[:300]})
            return rec
    else:
        rec.update({"ok": False, "error": "NO_DATASHEET_LINK"})
        return rec
    fname = f"{tag}_{safe_name(rec.get('name') or name or 'datasheet')}.pdf"
    out = out_dir / fname
    if out.exists() and not force:
        data = out.read_bytes()
        rec.update({"ok": data.startswith(b"%PDF"), "file": str(out.relative_to(ROOT)).replace("\\", "/"),
                    "bytes": len(data), "cached": True, "sha256": hashlib.sha256(data).hexdigest()})
        return rec
    try:
        data = http_get(pdf_url, referer=page_url or referer)
    except Exception as e:  # noqa: BLE001
        rec.update({"ok": False, "error": "DOWNLOAD_FAILED", "detail": str(e)[:300]})
        return rec
    ok = data.startswith(b"%PDF") and len(data) > 5000
    if ok:
        out.write_bytes(data)
        rec.update({"ok": True, "file": str(out.relative_to(ROOT)).replace("\\", "/"),
                    "bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()})
    else:
        rec.update({"ok": False, "error": "NOT_A_PDF", "bytes": len(data), "head": data[:20].decode("latin1")})
    return rec


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lcsc", nargs="+", default=[], help="LCSC 料号（如 C2687116），经 EDA lib_Device 取 Datasheet 链接")
    ap.add_argument("--url", nargs="+", default=[], help="立创数据手册页 URL 或直接 PDF URL")
    ap.add_argument("--name", default=None, help="--url 模式下可选的显示名（单个 URL 时使用）")
    ap.add_argument("--out-dir", default="design/uno-improve/datasheets/lcsc")
    ap.add_argument("--session", default=None, help="lceda-pro 会话 id（--lcsc 模式必需）")
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    out_dir = Path(a.out_dir)
    if not out_dir.is_absolute():
        out_dir = ROOT / out_dir
    results = []
    if a.lcsc:
        if not a.session:
            print("ERROR: --lcsc 需要 --session <lceda-pro session id>（或改用 --url）", file=sys.stderr)
            return 2
        links = eda_get_links(a.lcsc, a.session)
        for L in links:
            lcsc = L.get("lcsc")
            if L.get("datasheet"):
                name = L.get("name")
                rec = download_one(lcsc, name, L["datasheet"], None, out_dir, "https://item.szlcsc.com/", a.force)
            else:
                rec = {"tag": lcsc, "name": L.get("name"), "ok": False, "error": "NO_DATASHEET_LINK",
                       "detail": "otherProperty.Datasheet 为空；请回退原厂/其他来源，不要猜 PDF URL",
                       "fetched_at": time.strftime("%Y-%m-%d %H:%M:%S")}
            rec.update({"lcsc": lcsc, "supplierId": L.get("supplierId"), "manufacturer": L.get("manufacturer")})
            results.append(rec)
    for i, u in enumerate(a.url):
        tag = f"URL{i + 1:02d}"
        name = a.name if (a.name and len(a.url) == 1) else None
        if u.lower().endswith(".pdf"):
            rec = download_one(tag, name or Path(urllib.parse.urlparse(u).path).stem, None, u, out_dir, None, a.force)
        else:
            rec = download_one(tag, name, u, None, out_dir, "https://item.szlcsc.com/", a.force)
        rec["source_url"] = u
        results.append(rec)
    # update index
    idx_path = out_dir / "index.json"
    idx = []
    if idx_path.exists():
        try:
            idx = json.loads(idx_path.read_text(encoding="utf-8"))
        except Exception:  # noqa: BLE001
            idx = []
    for r in results:
        key = r.get("lcsc") or r.get("tag")
        idx = [x for x in idx if (x.get("lcsc") or x.get("tag")) != key]
        idx.append(r)
    idx_path.write_text(json.dumps(idx, ensure_ascii=False, indent=1), encoding="utf-8")
    for r in results:
        print(json.dumps(r, ensure_ascii=False))
    return 0 if all(r.get("ok") for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
