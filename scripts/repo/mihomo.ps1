param([string]$Action = "status", [string]$Group = "", [string]$Node = "")

function Invoke-PipeJson {
  param([string]$Method = "GET", [string]$Path = "/version", [string]$Body = "")
  $pipe = New-Object System.IO.Pipes.NamedPipeClientStream(".", "verge-mihomo", [System.IO.Pipes.PipeDirection]::InOut)
  try { $pipe.Connect(3000) } catch { return "PIPE_FAIL" }
  $bl = [Text.Encoding]::UTF8.GetByteCount($Body)
  $req = "$Method $Path HTTP/1.1`r`nHost: localhost`r`nAuthorization: Bearer set-your-secret`r`nConnection: close`r`nContent-Length: $bl`r`n`r`n$Body"
  $b = [Text.Encoding]::UTF8.GetBytes($req)
  $pipe.Write($b, 0, $b.Length); $pipe.Flush()
  $ms = New-Object System.IO.MemoryStream
  $buf = New-Object byte[] 65536
  while ($true) { $n = $pipe.Read($buf, 0, $buf.Length); if ($n -le 0) { break }; $ms.Write($buf, 0, $n) }
  $pipe.Dispose()
  $all = $ms.ToArray()
  $hdrEnd = -1
  for ($i = 0; $i -lt $all.Length - 4; $i++) {
    if ($all[$i] -eq 13 -and $all[$i+1] -eq 10 -and $all[$i+2] -eq 13 -and $all[$i+3] -eq 10) { $hdrEnd = $i + 4; break }
  }
  if ($hdrEnd -lt 0) { return "" }
  $hdrText = [Text.Encoding]::ASCII.GetString($all, 0, $hdrEnd)
  $bodyBytes = $all[$hdrEnd..($all.Length - 1)]
  # 只有 chunked 才需要解码；短响应通常是 Content-Length
  if ($hdrText -notmatch '(?i)transfer-encoding:\s*chunked') {
    return [Text.Encoding]::UTF8.GetString($bodyBytes)
  }
  $outMs = New-Object System.IO.MemoryStream
  $pos = 0
  while ($pos -lt $bodyBytes.Length) {
    $lineEnd = -1
    for ($i = $pos; $i -lt $bodyBytes.Length - 1; $i++) {
      if ($bodyBytes[$i] -eq 13 -and $bodyBytes[$i+1] -eq 10) { $lineEnd = $i; break }
    }
    if ($lineEnd -lt 0) { break }
    $sizeStr = [Text.Encoding]::ASCII.GetString($bodyBytes, $pos, $lineEnd - $pos).Trim()
    if ($sizeStr -notmatch '^[0-9a-fA-F]+$') { break }
    $size = [Convert]::ToInt32($sizeStr, 16)
    if ($size -eq 0) { break }
    $outMs.Write($bodyBytes, $lineEnd + 2, $size)
    $pos = $lineEnd + 2 + $size + 2
  }
  return [Text.Encoding]::UTF8.GetString($outMs.ToArray())
}

if ($Action -eq "switch") {
  $body = @{ name = $Node } | ConvertTo-Json -Compress
  $path = "/proxies/" + [Uri]::EscapeDataString($Group)
  $r = Invoke-PipeJson -Method "PUT" -Path $path -Body $body
  "switch result: [$r]"
  exit 0
}

if ($Action -eq "delay") {
  $path = "/proxies/" + [Uri]::EscapeDataString($Node) + "/delay?timeout=5000&url=" + [Uri]::EscapeDataString("https://www.gstatic.com/generate_204")
  $r = Invoke-PipeJson -Path $path
  "delay[$Node]: $r"
  exit 0
}

$raw = Invoke-PipeJson -Path "/proxies"
if ($raw -eq "PIPE_FAIL" -or $raw.Length -lt 10) { "API_FAIL len=$($raw.Length)"; exit 1 }
$d = $raw | ConvertFrom-Json
$p = $d.proxies

"=== GROUPS ==="
$groups = $p.PSObject.Properties | Where-Object { $_.Value.type -in @("Selector", "URLTest", "Fallback", "LoadBalance") }
foreach ($g in $groups) {
  $now = $g.Value.now
  $dl = "-"
  if ($now -and $p.$now -and $p.$now.history -and $p.$now.history.Count -gt 0) { $dl = $p.$now.history[-1].delay }
  "[{0}] type={1} now={2} delay={3}" -f $g.Name, $g.Value.type, $now, $dl
}

"`n=== NODES ==="
$nodes = $p.PSObject.Properties | Where-Object { $_.Value.type -in @("Shadowsocks", "Vmess", "Trojan", "Vless", "Hysteria2", "Tuic", "WireGuard", "Snell", "Socks5") }
"count=$($nodes.Count)"
$i = 0
foreach ($n in $nodes) {
  $i++
  $h = $n.Value.history
  $dl = if ($h -and $h.Count -gt 0) { $h[-1].delay } else { "-" }
  "{0,3}. alive={1,-5} delay={2,-6} {3}" -f $i, $n.Value.alive, $dl, $n.Name
}
