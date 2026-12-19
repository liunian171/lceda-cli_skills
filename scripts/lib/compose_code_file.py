#!/usr/bin/env python3
"""把生成器源码里的 `// @@include <relative-path>` 展开成单文件 lceda-pro --code-file。

用途：lceda-pro invoke 每次只接受一个代码文件；生成期断言库是单一来源，
由本工具在落盘前内联进生成器，运行时不再需要文件读取/模块加载。

用法: python scripts/lib/compose_code_file.py <src.js> <out.js>
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

INCLUDE_RE = re.compile(r"^\s*//\s*@@include\s+(.+?)\s*$")


def expand(path: Path, stack: tuple[Path, ...] = ()) -> str:
    path = path.resolve()
    if path in stack:
        raise ValueError(f"include cycle: {path}")
    chunks: list[str] = []
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        m = INCLUDE_RE.match(line)
        if m:
            child = (path.parent / m.group(1).strip()).resolve()
            chunks.append(expand(child, stack + (path,)))
        else:
            chunks.append(line)
    return "\n".join(chunks)


def main() -> int:
    if len(sys.argv) != 3:
        print("usage: compose_code_file.py <src.js> <out.js>", file=sys.stderr)
        return 2
    src, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    text = expand(src)
    header = (
        f"// GENERATED from {src.name} by scripts/lib/compose_code_file.py — do not edit directly.\n"
        "// 修改生成逻辑请改 .src.js 或 scripts/lib/preflight.js，然后重新 compose。\n"
    )
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(header + text + "\n", encoding="utf-8", newline="\n")
    print(f"composed {src.name} -> {out} ({out.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
