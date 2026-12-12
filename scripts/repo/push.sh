#!/usr/bin/env bash
# push.sh —— 等 GitHub 可达就自动推送，省得反复手敲
#
# 用法：bash scripts/repo/push.sh [最多等待秒数，默认 600]
#
# 为什么需要重试：本机走 Clash TUN，节点失效时 github 全 000、国内仍 200。
# 换好节点后链路可能还有几秒抖动，这个脚本会一直等到真正推成功为止。

set -u
cd "$(dirname "$0")/../.." || exit 1

WAIT="${1:-600}"
INTERVAL=5
DEADLINE=$(( $(date +%s) + WAIT ))

probe() {
  # 能拿到任意 HTTP 响应码即视为可达（包括 301/403）
  local code
  code=$(curl -sS -o /dev/null -w '%{http_code}' --connect-timeout 5 --max-time 8 https://github.com 2>/dev/null)
  [ -n "$code" ] && [ "$code" != "000" ]
}

echo "仓库：$(git remote get-url origin 2>/dev/null || echo '(未配置)')"
echo "分支：$(git branch --show-current)"
echo "待推：$(git log --oneline origin/main..HEAD 2>/dev/null | wc -l) 个提交"
echo

i=0
while [ "$(date +%s)" -lt "$DEADLINE" ]; do
  i=$((i + 1))
  if probe; then
    echo "[$i] GitHub 可达，开始推送…"
    if git push -u origin main; then
      echo
      echo "✓ 推送成功"
      git log --oneline -1
      exit 0
    fi
    echo "[$i] 推送被拒或中断，重试中…"
  else
    printf "[%d] GitHub 不可达（节点未生效？），%d 秒后重试\n" "$i" "$INTERVAL"
  fi
  sleep "$INTERVAL"
done

echo
echo "✗ ${WAIT} 秒内没能推送成功"
echo "请检查：Clash Verge 里当前节点是否可用（国内通、国外 000 = 节点全挂）"
echo "查当前节点真实存活状态（走命名管道，不依赖 GUI）："
echo "  powershell -File scripts/repo/mihomo.ps1 -Action status"
echo "切到可用节点："
echo "  powershell -File scripts/repo/mihomo.ps1 -Action switch -Group Proxies -Node '<节点名>'"
echo "若是系统代理模式（非 TUN），需要额外执行："
echo "  git config http.proxy http://127.0.0.1:7897"
exit 1
