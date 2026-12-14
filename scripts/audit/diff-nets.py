#!/usr/bin/env python3
"""diff-nets.py —— 两份 snapshot/audit JSON 的 netMap 逐键比对（带重命名归一）

为什么需要「重命名归一」：
    命名类改动会**替换网络键**（`$1N922` → `VDD33`），如果直接比键集合，
    会把一次纯改名误判成「网络消失 + 新增网络」。正确判据是：
    先把已知的重命名映射归一，再逐键比成员集合；差异必须为 0。

用法:
    python scripts/audit/diff-nets.py <base.json> <after.json> [--rename '$1N922=VDD33,$1N927=VDD18']
    # 文件是 CLI 信封 {ok,value} 或裸对象都收
判读:
    diff=0 → 语义等价（网络数/成员集合全一致）；diff>0 逐条打印 now-only / base-only
"""
import json
import sys


def load(path):
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    return d.get("value", d) if isinstance(d, dict) and "value" in d else d


def netmap(doc):
    if "netMap" in doc:
        return {k: sorted(v) for k, v in doc["netMap"].items()}
    # wire-audit.js 的输出没有顶层 netMap，从 pins/components 也拿不到 → 明确报错
    raise SystemExit("文件里没有 netMap（snapshot.js 才有；wire-audit.js 只给计数）")


def main():
    args = [a for a in sys.argv[1:]]
    rename = {}
    if "--rename" in args:
        i = args.index("--rename")
        spec = args[i + 1]
        args = args[:i] + args[i + 2:]
        for pair in spec.split(","):
            if "=" in pair:
                k, v = pair.split("=", 1)
                rename[k.strip()] = v.strip()
    if len(args) < 2:
        raise SystemExit(__doc__)

    a, b = load(args[0]), load(args[1])
    na, nb = netmap(a), netmap(b)
    na = {rename.get(k, k): v for k, v in na.items()}

    keys = sorted(set(na) | set(nb))
    diffs = []
    for k in keys:
        x, y = na.get(k), nb.get(k)
        if x != y:
            diffs.append({
                "net": k,
                "after_only": sorted(set(x or []) - set(y or [])),
                "base_only": sorted(set(y or []) - set(x or [])),
                "after": x, "base": y,
            })

    print(f"base {args[0]}")
    print(f"after {args[1]}")
    print(f"rename applied: {rename}")
    print(f"nets {len(na)} vs {len(nb)} | pins "
          f"{sum(len(v) for v in na.values())} vs {sum(len(v) for v in nb.values())}")
    print(f"diff keys: {len(diffs)}")
    for d in diffs:
        print(f"  DIFF {d['net']}: after_only={d['after_only']} base_only={d['base_only']}")
        if not d["after_only"] and not d["base_only"]:
            print(f"       顺序/内容差异 after={d['after']} base={d['base']}")
    return 0 if not diffs else 1


if __name__ == "__main__":
    sys.exit(main())
