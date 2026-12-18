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

# ===== 가입·로그인과 도장 기록 (내 컴퓨터 테스트용) =====
#  - 가입자: data\users.json  (아이디, 비밀번호 해시, 가입한 날)
#  - 도장 기록: data\stamps.json (기록 번호, 아이디, 섬, 장소, 체험/진짜, 날짜, 모은 개수, 추러비 한마디)
#  - data 폴더는 .gitignore로 GitHub에 올라가지 않아요.
#  - 비밀번호는 PBKDF2-SHA256(사람마다 다른 소금 16바이트, 10만 번 반복)으로 바꿔서 저장해요. 원래 비밀번호는 어디에도 남기지 않아요.
#  - 로그인 열쇠는 서버 메모리에만 둬요. 서버를 끄면 모두 로그아웃돼요.
$DataDir    = Join-Path $Here 'data'
New-Item -ItemType Directory -Force -Path $DataDir | Out-Null
$UsersFile  = Join-Path $DataDir 'users.json'
$StampsFile = Join-Path $DataDir 'stamps.json'
$Sessions   = @{}   # 로그인 열쇠 → 아이디
$Fails      = @{}   # 아이디 → 로그인 실패 횟수와 잠금 시각
$Places     = @('나바론 절벽', '신양항(하추자) 올레길 스탬프', '최영 장군 사당')
$Rng        = [Security.Cryptography.RandomNumberGenerator]::Create()

function Read-List([string]$file) {
  if (-not (Test-Path $file)) { return @() }
  $t = [IO.File]::ReadAllText($file, $utf8)
  if (-not $t.Trim()) { return @() }
  $o = ConvertFrom-Json -InputObject $t
  return @($o | ForEach-Object { $_ })
}
function Write-List([string]$file, $list) {
  $json = ConvertTo-Json -InputObject @($list) -Depth 5
  $tmp = "$file.tmp"
  [IO.File]::WriteAllText($tmp, $json, $utf8)
  Move-Item $tmp $file -Force
}
function To-Json($obj) {
  if ($obj -is [array]) { return (ConvertTo-Json -InputObject @($obj) -Depth 5 -Compress) }
  return (ConvertTo-Json -InputObject $obj -Depth 5 -Compress)
}
function New-RandomHex([int]$n) {
  $b = New-Object byte[] $n; $Rng.GetBytes($b)
  return (($b | ForEach-Object { $_.ToString('x2') }) -join '')
}
function New-PwHash([string]$pw) {
  $salt = New-Object byte[] 16; $Rng.GetBytes($salt)
  $kdf = [Security.Cryptography.Rfc2898DeriveBytes]::new($pw, $salt, 100000, [Security.Cryptography.HashAlgorithmName]::SHA256)
  $h = $kdf.GetBytes(32); $kdf.Dispose()
  return 'pbkdf2-sha256$100000$' + [Convert]::ToBase64String($salt) + '$' + [Convert]::ToBase64String($h)
}
function Test-PwHash([string]$pw, [string]$stored) {
  $p = $stored.Split('$'); if ($p.Count -ne 4) { return $false }
  $salt = [Convert]::FromBase64String($p[2]); $want = [Convert]::FromBase64String($p[3])
  $kdf = [Security.Cryptography.Rfc2898DeriveBytes]::new($pw, $salt, [int]$p[1], [Security.Cryptography.HashAlgorithmName]::SHA256)
  $got = $kdf.GetBytes($want.Length); $kdf.Dispose()
  $diff = 0
  for ($i = 0; $i -lt $want.Length; $i++) { $diff = $diff -bor ($got[$i] -bxor $want[$i]) }
  return ($diff -eq 0)
}
function Read-Body($req) {
  $t = (New-Object IO.StreamReader($req.InputStream, $utf8)).ReadToEnd()
  if (-not $t) { return $null }
  try { return (ConvertFrom-Json -InputObject $t) } catch { return $null }
}
function Send-Err($res, [int]$code, [string]$msg) { Send-Json $res $code (To-Json ([ordered]@{ error = $msg })) }

function Handle-Account($req, $res, [string]$path) {
  $m = $req.HttpMethod
  $ck = $req.Cookies['tamra_sid']
  $sid = if ($ck) { $ck.Value } else { '' }
  $me = if ($sid -and $Sessions.ContainsKey($sid)) { $Sessions[$sid] } else { $null }

  # 지금 로그인한 사람
  if ($path -eq '/api/me' -and $m -eq 'GET') { Send-Json $res 200 (To-Json ([ordered]@{ id = $me })); return }

  # 가입 · 로그인
  if (($path -eq '/api/signup' -or $path -eq '/api/login') -and $m -eq 'POST') {
    $b = Read-Body $req
    $id = if ($b) { [string]$b.id } else { '' }
    $pw = if ($b) { [string]$b.pw } else { '' }
    if ($id -cnotmatch '^[a-z0-9]{4,20}$') { Send-Err $res 400 '아이디는 영문 소문자와 숫자로 4~20자예요.'; return }
    if ($pw.Length -lt 8 -or $pw.Length -gt 64) { Send-Err $res 400 '비밀번호는 8자 이상 64자 이하예요.'; return }
    $users = @(Read-List $UsersFile)
    if ($path -eq '/api/signup') {
      if (@($users | Where-Object { $_.id -ceq $id }).Count) { Send-Err $res 409 '이미 있는 아이디예요. 다른 아이디를 써 줘.'; return }
      $users += [pscustomobject][ordered]@{ id = $id; pw_hash = (New-PwHash $pw); created = (Get-Date -Format 'yyyy-MM-dd') }
      Write-List $UsersFile $users
      Write-Host "[계정] 가입: $id"
    } else {
      $f = $Fails[$id]
      if ($f -and $f.until -gt (Get-Date)) { Send-Err $res 429 '여러 번 틀려서 잠깐 막았어요. 1분 뒤에 다시 해 줘.'; return }
      $u = @($users | Where-Object { $_.id -ceq $id }) | Select-Object -First 1
      if (-not $u -or -not (Test-PwHash $pw $u.pw_hash)) {
        $n = if ($f) { $f.n + 1 } else { 1 }
        $Fails[$id] = @{ n = $n; until = $(if ($n -ge 5) { (Get-Date).AddMinutes(1) } else { Get-Date }) }
        if ($n -ge 5) { $Fails[$id].n = 0 }
        Send-Err $res 401 '아이디나 비밀번호가 맞지 않아요.'; return
      }
      $Fails.Remove($id)
      Write-Host "[계정] 로그인: $id"
    }
    $tok = New-RandomHex 32
    $Sessions[$tok] = $id
    $res.AppendHeader('Set-Cookie', "tamra_sid=$tok; Path=/; HttpOnly; SameSite=Strict")
    Send-Json $res 200 (To-Json ([ordered]@{ id = $id })); return
  }

  # 로그아웃
  if ($path -eq '/api/logout' -and $m -eq 'POST') {
    if ($sid) { $Sessions.Remove($sid) }
    $res.AppendHeader('Set-Cookie', 'tamra_sid=; Path=/; HttpOnly; SameSite=Strict; Max-Age=0')
    Send-Json $res 200 '{"ok":true}'; return
  }

  # 도장 기록: 로그인한 사람의 것만
  if ($path -eq '/api/stamps' -or $path.StartsWith('/api/stamps/')) {
    if (-not $me) { Send-Err $res 401 '로그인이 필요해요.'; return }
    $all = @(Read-List $StampsFile)
    $mine = @($all | Where-Object { $_.user -ceq $me })

    if ($path -eq '/api/stamps' -and $m -eq 'GET') {
      $list = @($mine); [array]::Reverse($list)   # 최근에 받은 도장이 위로 (파일에는 받은 순서대로 쌓여요)
      Send-Json $res 200 (To-Json $list); return
    }
    if ($path -eq '/api/stamps' -and $m -eq 'POST') {
      $b = Read-Body $req
      $place = if ($b) { [string]$b.place } else { '' }
      $kind  = if ($b) { [string]$b.kind } else { '' }
      $say   = if ($b -and $b.say) { ([string]$b.say).Trim() } else { '' }
      $count = 0; if ($b) { [void][int]::TryParse([string]$b.count, [ref]$count) }
      if ($Places -notcontains $place) { Send-Err $res 400 '없는 장소예요.'; return }
      if (@('체험', '진짜') -notcontains $kind) { Send-Err $res 400 '도장 종류가 맞지 않아요.'; return }
      if ($count -lt 1 -or $count -gt $Places.Count) { Send-Err $res 400 '모은 개수가 맞지 않아요.'; return }
      if ($say.Length -gt 80) { $say = $say.Substring(0, 80) }
      $rec = [pscustomobject][ordered]@{
        record_id = 'r-' + (New-RandomHex 4); user = $me; island = '#01 추자도'; place = $place; kind = $kind
        date = (Get-Date -Format 'yyyy-MM-dd'); count = $count; say = $say
      }
      $all += $rec
      Write-List $StampsFile $all
      Write-Host "[기록] $me : $place ($kind)"
      Send-Json $res 200 (To-Json $rec); return
    }
    if ($m -eq 'DELETE') {
      if ($path -eq '/api/stamps') {
        $left = @($all | Where-Object { $_.user -cne $me })
        $gone = $all.Count - $left.Count
      } else {
        $rid = $path.Substring('/api/stamps/'.Length)
        $left = @($all | Where-Object { -not ($_.user -ceq $me -and $_.record_id -ceq $rid) })
        $gone = $all.Count - $left.Count
        if (-not $gone) { Send-Err $res 404 '그 기록을 찾지 못했어요.'; return }
      }
      Write-List $StampsFile $left
      Write-Host "[기록] $me : $gone 개 지움"
      Send-Json $res 200 (To-Json ([ordered]@{ deleted = $gone })); return
    }
  }
  Send-Err $res 404 '없는 주소예요.'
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
    elseif ($path.StartsWith('/api/')) {
      Handle-Account $req $res $path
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
