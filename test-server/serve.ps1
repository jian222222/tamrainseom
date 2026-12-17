<#
  탐라in섬 내 컴퓨터 테스트 서버 (인터넷에는 올라가지 않아요)

  하는 일
  1. docs 폴더의 사이트를 http://127.0.0.1:8787 로 보여 줘요.
  2. 사이트의 AI 자리가 보낸 요청(POST /api/ai-test)을 queue\in 폴더에 파일로 남겨요.
  3. AI 역할을 맡은 하위 에이전트가 queue\out 폴더에 답 파일을 쓰면, 그 답을 사이트에 돌려줘요.
     - 하위 에이전트가 켜져 있지 않으면(queue\agent.on 파일이 없으면) 바로 503을 돌려줘요 → 사이트는 기본 문구를 보여 줘요.
     - 정해진 시간 안에 답이 없으면 504를 돌려줘요 → 사이트는 기본 문구를 보여 줘요.

  실행:  powershell -NoProfile -ExecutionPolicy Bypass -File test-server\serve.ps1
  AI 열쇠(API 키)는 쓰지 않아요. 답은 하위 에이전트가 직접 써요.
#>
param([int]$Port = 8787, [int]$WaitSec = 115)

$Here  = Split-Path -Parent $MyInvocation.MyCommand.Path
$Root  = [IO.Path]::GetFullPath((Join-Path $Here '..\docs'))
$Queue = Join-Path $Here 'queue'
$In    = Join-Path $Queue 'in'
$Out   = Join-Path $Queue 'out'
$Log   = Join-Path $Queue 'log'
foreach ($d in @($In, $Out, $Log)) { New-Item -ItemType Directory -Force -Path $d | Out-Null }
$utf8 = New-Object System.Text.UTF8Encoding($false)

$types = @{ '.html'='text/html; charset=utf-8'; '.css'='text/css; charset=utf-8'; '.js'='text/javascript; charset=utf-8';
            '.json'='application/json; charset=utf-8'; '.md'='text/markdown; charset=utf-8'; '.png'='image/png';
            '.svg'='image/svg+xml'; '.jpg'='image/jpeg'; '.webp'='image/webp'; '.ico'='image/x-icon' }

function Send-Json($res, [int]$code, [string]$json) {
  $res.StatusCode = $code
  $res.ContentType = 'application/json; charset=utf-8'
  $b = $utf8.GetBytes($json)
  try { $res.OutputStream.Write($b, 0, $b.Length) } catch {}
}

$l = New-Object System.Net.HttpListener
$l.Prefixes.Add("http://127.0.0.1:$Port/")
$l.Start()
Write-Host "테스트 서버 시작: http://127.0.0.1:$Port/"

while ($l.IsListening) {
  $c = $l.GetContext()
  $req = $c.Request; $res = $c.Response
  $res.Headers.Add('Cache-Control', 'no-store')
  try {
    $path = [Uri]::UnescapeDataString($req.Url.AbsolutePath)

    if ($path -eq '/api/ai-test' -and $req.HttpMethod -eq 'POST') {
      $body = (New-Object IO.StreamReader($req.InputStream, $utf8)).ReadToEnd()
      $data = $body | ConvertFrom-Json
      $id = (Get-Date -Format 'HHmmss') + '-' + ([guid]::NewGuid().ToString('N').Substring(0, 6))
      # 전체 요청은 기록으로 남기고, 하위 에이전트에게는 기능 이름과 사용자 입력만 넘겨요
      # (지시문과 재료는 에이전트가 시작할 때 파일에서 한 번 읽어요)
      [IO.File]::WriteAllText((Join-Path $Log "$id.request.json"), $body, $utf8)
      $small = [ordered]@{ id = $id; feature = $data.feature; input = $data.input; answer_format = $data.answer_format }
      $tmp = Join-Path $In "$id.tmp"
      [IO.File]::WriteAllText($tmp, ($small | ConvertTo-Json -Depth 10), $utf8)
      Move-Item $tmp (Join-Path $In "$id.json")
      Write-Host "[$id] 요청 받음: $($data.feature)"

      if (-not (Test-Path (Join-Path $Queue 'agent.on'))) {
        Remove-Item (Join-Path $In "$id.json") -ErrorAction SilentlyContinue
        Write-Host "[$id] AI 역할 에이전트가 꺼져 있어요 → 503"
        Send-Json $res 503 '{"error":"agent off"}'
      } else {
        $ans = Join-Path $Out "$id.json"
        $deadline = (Get-Date).AddSeconds($WaitSec)
        while (-not (Test-Path $ans) -and (Get-Date) -lt $deadline) { Start-Sleep -Milliseconds 300 }
        if (Test-Path $ans) {
          Start-Sleep -Milliseconds 150
          $txt = [IO.File]::ReadAllText($ans, $utf8)
          Move-Item $ans (Join-Path $Log "$id.answer.json") -Force
          Write-Host "[$id] 답 보냄: $txt"
          Send-Json $res 200 $txt
        } else {
          Remove-Item (Join-Path $In "$id.json") -ErrorAction SilentlyContinue
          Write-Host "[$id] 시간 안에 답이 없어요 → 504"
          Send-Json $res 504 '{"error":"timeout"}'
        }
      }
    }
    else {
      $p = $path.TrimStart('/')
      if ($p -eq '') { $p = 'index.html' }
      $full = [IO.Path]::GetFullPath((Join-Path $Root $p))
      if ($full.StartsWith($Root) -and (Test-Path $full -PathType Leaf)) {
        $b = [IO.File]::ReadAllBytes($full)
        $ext = [IO.Path]::GetExtension($full).ToLower()
        $res.ContentType = $(if ($types[$ext]) { $types[$ext] } else { 'application/octet-stream' })
        $res.OutputStream.Write($b, 0, $b.Length)
      } else { $res.StatusCode = 404 }
    }
  } catch {
    Write-Host "오류: $($_.Exception.Message)"
    try { $res.StatusCode = 500 } catch {}
  }
  try { $res.Close() } catch {}
}
