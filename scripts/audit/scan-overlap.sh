#!/usr/bin/env bash
# scan-overlap.sh —— 全页分块渲染，逐块像素判 OVERLAP（盲检的"定位"步）
#
# 为什么不整页一次判：整页只能告诉你"有 5% 接触"，不能告诉你"在哪"。
# 为什么不分得太细：每块一次 invoke（3~8s），24 块近 3 分钟；12 块够定位到"哪一片"，
#                  再对可疑块缩小 region 复查一次即可。
#
# 用法: bash scripts/audit/scan-overlap.sh <sessionId> <outDir> [cols] [rows]
set -u
SID="${1:?sessionId}"
OUT="${2:?outDir}"
COLS="${3:-4}"
ROWS="${4:-3}"
X0=50; X1=960; Y0=90; Y1=740
EXE="D:/Applications/IDEs/lceda-pro/lceda-pro.exe"
PROJ="c963cd8148dc4a7d808dea894826967b"
ROOT="D:/666Workplace/LCEDA-Pro"
mkdir -p "$OUT"

python - "$COLS" "$ROWS" "$X0" "$X1" "$Y0" "$Y1" > "$OUT/grid.txt" <<'PY'
import sys
cols, rows, x0, x1, y0, y1 = int(sys.argv[1]), int(sys.argv[2]), *map(float, sys.argv[3:7])
dx, dy = (x1-x0)/cols, (y1-y0)/rows
for r in range(rows):
    for c in range(cols):
        print('%d_%d %g %g %g %g' % (r, c,
              x0+c*dx, y0+r*dy, x0+(c+1)*dx, y0+(r+1)*dy))
PY

while read -r tag a b c d; do
  REG=$(printf '{"projectId":"%s","region":{"minX":%s,"minY":%s,"maxX":%s,"maxY":%s},"width":900}' \
        "$PROJ" "$a" "$b" "$c" "$d")
  ( cd "D:/Applications/IDEs/lceda-pro" && ./lceda-pro.exe invoke --session "$SID" --timeout 300000 \
      --code-file "$ROOT/scripts/audit/render-region.js" --args "$REG" ) 2>/dev/null > "$OUT/raw_$tag.json"
  python "$ROOT/design/save-shot.py" "$OUT/raw_$tag.json" "$OUT/b_$tag.png" >/dev/null 2>&1 \
    && echo "rendered $tag ($a,$b)-($c,$d)"
done < "$OUT/grid.txt"
