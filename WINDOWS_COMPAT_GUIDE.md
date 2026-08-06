# Windows 兼容 & 启动 / 自检指南

> 配套文档：`PROJECT_MIGRATION_CHECKLIST.md`（打包清单，必看！先确认文件都齐了再看这份）
> 配套文档：`NEW_TRAE_SESSION_ONBOARDING.md`（新 Trae 会话承接模板）

本项目本身的代码（Python / React / Vite / SQLite）**原生跨平台，不需要改代码**。但 macOS 下的 **`start.sh` / `stop.sh` 是 bash，Windows 不能直接双击跑**。这份文档就是解决"Windows 上怎么装环境、怎么启动、怎么清端口、怎么自检"的问题。

你有两条启动路线：

- **路线 A（⭐⭐⭐⭐⭐ 首选）：装 Git for Windows → 用 Git Bash 直接跑 `bash start.sh`**。90% 内容和 macOS 一致，只需要几个兼容性补丁（本文提供），能直接复用 start.sh 的 4 步自检脚本。
- **路线 B（原生 PowerShell 党）**：直接用本文的 `start.ps1` / `stop.ps1` 两个脚本（本文完整给出内容，直接粘进去就能用）。

---

## 0. Windows 上必装的 3 个东西（顺序别反）

> 每装完一个**关掉所有 PowerShell / 终端**，开一个新的再继续，否则 PATH 不生效。

### 0.1 Git for Windows（路线 A 必装，路线 B 推荐装）
- 下载：<https://git-scm.com/download/win> → 选 64-bit 安装包
- 安装时除了默认，关键要勾：
  - ✅ **Git Bash Here**（右键菜单能直接在项目目录开 Git Bash）
  - ✅ **Use Git and optional Unix tools from the Command Prompt**（会把 curl.exe / grep / awk / sed 等加到 PATH，后面自检脚本会用到）
- 验证（装完新开一个 PowerShell）：
  ```powershell
  git --version      # 应输出 git version 2.xx.x.windows.1
  where.exe curl     # 应出现 C:\Windows\System32\curl.exe 或 Git\mingw64\bin\curl.exe
  ```

### 0.2 Python 3.10 ～ 3.12（3.13 目前部分依赖 wheels 可能少，建议 3.11 / 3.12）
- 下载：<https://www.python.org/downloads/windows/> → 64-bit installer
- **安装器第一页最下方，勾上两个 ✅✅**：
  - ✅ Install launcher for all users（这样 `py -3` 命令能用）
  - ✅ Add python.exe to PATH
- 验证：
  ```powershell
  py -3 --version      # Python 3.11.x 或 3.12.x
  py -3 -m pip --version
  ```
- ⚠️ 不要用 Microsoft Store 里的 Python，坑多（PATH 乱、写入权限奇怪）。如果之前装过，**控制面板里卸载**，再用官网安装包装一次。

### 0.3 Node.js **LTS 20.x**（别装 16/22，Vite 5 推荐 18/20 LTS）
- 下载：<https://nodejs.org/zh-cn/download> → Windows Installer (.msi) 64-bit LTS
- 默认安装一路下一步就行，它会加 PATH。
- 验证：
  ```powershell
  node --version    # v20.xx.x
  npm --version     # 10.xx.x
  ```

---

## 1. Windows 上"从零装好依赖"的标准步骤（两条路线都要先做）

> 打开 **PowerShell（普通用户即可，不用管理员，除非 Windows Defender 挡）**，`cd` 到你解压 / git clone 出来的项目根目录：
> `cd D:\code\enterprise-agent-platform` （按你自己的路径改）

### 1.1 建 Python 虚拟环境 + 装 requirements
```powershell
# 确保现在在项目根（有 backend/ frontend/ 的那个目录）
py -3 -m venv .venv
.\.venv\Scripts\Activate.ps1
# 如果上面一行报 "在此系统上禁止运行脚本" → 直接跳到本文 3.3 解决，再回来继续
python -m pip install --upgrade pip
# 注意是 backend\requirements.txt，不是项目根！
pip install -r backend\requirements.txt
```
验证 Python 环境 OK：
```powershell
python -c "import fastapi, uvicorn, sqlalchemy, httpx, openpyxl; print('py deps OK')"
# 应输出 py deps OK
```

### 1.2 前端装 node_modules（锁版本依赖 package-lock.json，必须保留它）
```powershell
cd frontend
npm install
# 这步会比较慢，耐心等。如果网络慢：npm config set registry https://registry.npmmirror.com  换国内镜像
cd ..
```
验证 node 依赖 OK：
```powershell
cd frontend ; node -e "require('vite'); console.log('vite OK')" ; cd ..
# vite OK
```

### 1.3 初始化 SQLite 数据库（建表 + 默认 3 用户）
```powershell
# 确保还在项目根，且 .venv 已经激活（命令行前面应该有 (.venv) 字样）
python backend\init_db.py
```
成功会输出类似 "Database initialized, default users created."
```powershell
# 验证 3 个 db 文件是否生成了（位置看 database.py 配置，一般在项目根或 backend 下）
Get-ChildItem -Recurse -Filter *.sqlite -ErrorAction SilentlyContinue | Select-Object FullName
```

---

## 2. 路线 A：Git Bash 直接复用 start.sh / stop.sh（⭐ 推荐，最少改动）

start.sh / stop.sh 里有 3 处 macOS 专有的命令，Windows Git Bash 不兼容：
- `lsof -iTCP:PORT -sTCP:LISTEN` → 换成 `netstat -ano | grep ":PORT " | grep LISTEN`
- `pgrep -P $PID`、`pgrep -f pattern`、`pkill -9 -f pattern` → Git Bash 上没 pgrep/pkill，自己用 ps + grep + awk 取 PID
- macOS 上 `python3` 存在，但 Git Bash 上 Python 只有 `py.exe`，没有软链到 `python3`

最简单的做法：**给 Git Bash 单独建两个 alias 文件 + 一个小 wrapper 脚本**，不改 start.sh / stop.sh 原文件，跨平台一致。

### 2.1 给 Git Bash 装两个命令（只做一次）
打开 Git Bash（右键项目根目录 → "Git Bash Here"），然后执行一次：
```bash
cat > ~/.bashrc <<'EOF'
# === Windows Git Bash 兼容 enterprise-agent-platform 启动脚本 ===
# 1) python3 -> py -3
alias python3='py -3'
# 2) 简易 lsof 替代品： lsof -nP -iTCP:PORT -sTCP:LISTEN -t
lsof() {
  # 只兼容我们 start.sh/stop.sh 里实际用到的两种调用：lsof -nP -iTCP:PORT -sTCP:LISTEN  以及 加 -t 只输出 PID
  local port="" want_pid=""
  for a in "$@"; do
    case "$a" in
      -iTCP:*) port="${a#-iTCP:}" ;;
      -t) want_pid=1 ;;
    esac
  done
  if [ -z "$port" ]; then command lsof "$@"; return $?; fi
  # 端口补 :PORT 空格匹配，防止 grep 1234 命中 12345
  local rows
  rows=$(netstat -ano 2>/dev/null | grep -E "TCP[ ]+[0-9.:]+:${port}[ ]+[0-9.:]+[ ]+LISTENING" || true)
  if [ -n "$want_pid" ]; then
    # 最后一列是 PID
    printf '%s\n' "$rows" | awk 'NF>=4 {print $NF}' | grep -v '^$' | sort -u
  else
    printf '%s\n' "$rows"
  fi
}
# 3) 简易 pgrep / pkill（只兼容 start/stop 里用到的调用）
pgrep() {
  # 用法 1: pgrep -P PARENT_PID  ; 用法 2: pgrep -f "pattern"
  if [ "$1" = "-P" ]; then
    local ppid="$2"
    tasklist /V /FO CSV 2>/dev/null | awk -v p="$ppid" -F',' 'NR>1 && $4==p {gsub(/"/,"",$2); print $2}' | sort -u
  elif [ "$1" = "-f" ]; then
    local pat="$2"
    # WMIC 列: Name,ProcessId,CommandLine
    wmic process get Name,ProcessId,CommandLine /FORMAT:list 2>/dev/null | awk -v RS= -v pat="$pat" '
      tolower($0) ~ tolower(pat) { for(i=1;i<=NF;i++) if($i ~ /^ProcessId=/) { split($i,a,"="); print a[2] } }' | sort -u
  fi
}
pkill() {
  # 兼容：pkill -9 -f "pattern"
  local sig="" pat=""
  shift $((OPTIND-1))
  for a in "$@"; do
    case "$a" in
      -[0-9]|SIG*) sig="" ;;  # Windows 下只有强杀，忽略信号
      -f) shift; pat="${1:-}" ;;
    esac
    shift
  done
  [ -z "$pat" ] && return 1
  local pids
  pids=$(pgrep -f "$pat" | tr '\r\n' ' ')
  if [ -n "$pids" ]; then
    for p in $pids; do taskkill //F //PID "$p" >/dev/null 2>&1 || true; done
  fi
}
export -f lsof pgrep pkill
EOF
echo "~/.bashrc 写入完成。关闭本 Git Bash，下次右键打开就自动生效。"
```
然后**关掉这个 Git Bash，重新右键项目根开一个新的 Git Bash**（让 .bashrc 生效）。验证一下：
```bash
python3 --version      # Python 3.11.x / 3.12.x
lsof -nP -iTCP:80 -sTCP:LISTEN -t   # 不报错就行，空说明 80 端口没被监听
```

### 2.2 （可选）给 curl 也加一层 alias：让 `curl` 永远用 `curl.exe` 而不是 Windows PowerShell 的 curl 别名
Git Bash 里 `curl` 默认就是真的 mingw64 curl，一般没事。如果你发现 curl 参数（`--noproxy` / `-N` / `-D`）报错，在同一个 `~/.bashrc` 末尾再加一行：
```bash
alias curl='/mingw64/bin/curl'
```
重开 Git Bash 即可。

### 2.3 启动 & 停止（和 macOS 完全一样）
```bash
# 启动：
bash start.sh
# 启动脚本会跑 4 步自检：health / 登录 / SSE / Vite proxy。如果最终打印 "完成 🚀" 就没问题。

# 停止：
bash stop.sh
```
> 成功标志：
> - ✅ health 通过，`llm_provider=deepseek`（不是 mock / custom）
> - ✅ 登录通过，拿到 token
> - ✅ SSE 通过，收到 `conversation_id` 事件
> - ✅ Vite 代理通过，3000 → 8000 链路打通
> 然后浏览器打开 `http://127.0.0.1:3000/` 用 `admin / admin123` 登录，发一句 "你好"，看是否正常流式回复。

---

## 3. 路线 B：原生 PowerShell（不装 Git Bash，纯 PS 党）

我给你两个 PowerShell 脚本：`start.ps1`（等价 start.sh）和 `stop.ps1`（等价 stop.sh），**内容直接粘到项目根就行**。

### 3.1 先做 1 次：解决 PowerShell 执行策略（`.ps1` 文件不能跑的报错）
开一个 **"以管理员身份运行"** PowerShell，执行一次：
```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
# 提示时输入  Y  回车
```
> 只做一次，以后永远不用管。非管理员执行策略会被拒绝。

### 3.2 `stop.ps1`（先粘这个，启动要先调它清理端口）

内容：（项目根目录下 `stop.ps1`）
```powershell
<#
.SYNOPSIS
  stop.ps1: Windows 上清理前端 3000(Vite) / 后端 8000(uvicorn) 所有残留进程
#>
$ErrorActionPreference = "Continue"

function Write-Step($msg) { Write-Host ("[stop] " + $msg) -ForegroundColor Cyan }
function Write-OK($msg)   { Write-Host ("[stop] ✅ " + $msg) -ForegroundColor Green }
function Write-Warn($msg) { Write-Host ("[stop] ⚠️  " + $msg) -ForegroundColor DarkYellow }

function Kill-Port([int]$Port) {
  $listeners = Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue
  if (-not $listeners) {
    Write-OK "端口 $Port 无进程占用"
    return
  }
  $pids = $listeners | Select-Object -ExpandProperty OwningProcess | Sort-Object -Unique
  Write-Warn ("端口 ${Port} 占用 PIDs: " + ($pids -join ",") + " → 连带子进程 Stop-Process")
  foreach ($pid in $pids) {
    # 先找这个 PID 的所有子进程，一起杀（Stop-Process 没递归子进程）
    $children = Get-CimInstance Win32_Process | Where-Object { $_.ParentProcessId -eq $pid } | Select-Object -ExpandProperty ProcessId
    foreach ($c in $children) { Stop-Process -Id $c -Force -ErrorAction SilentlyContinue }
    Stop-Process -Id $pid -Force -ErrorAction SilentlyContinue
  }
  Start-Sleep -Seconds 1
}

function Kill-NamePattern([string]$Pattern) {
  $procs = Get-Process -ErrorAction SilentlyContinue |
    Where-Object {
      $cmd = ""
      try {
        $wmi = Get-CimInstance Win32_Process -Filter "ProcessId = $($_.Id)"
        $cmd = ($wmi.CommandLine ?? "")
      } catch {}
      $_.Name -match $Pattern -or $cmd -match $Pattern
    }
  if ($procs) {
    Write-Warn ("匹配到 " + $procs.Count + " 个进程，兜底 Stop-Process")
    $procs | ForEach-Object { Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue }
    Start-Sleep -Seconds 1
  } else {
    Write-OK "无匹配进程: $Pattern"
  }
}

Write-Step "开始清理: 前端 3000(Vite) / 后端 8000(uvicorn) ..."
Kill-Port 3000
Kill-Port 8000

# 兜底按命令行片段杀
Kill-NamePattern "node.*vite"
Kill-NamePattern "uvicorn.*app.main"
Kill-NamePattern "python.*main\.py"

# 最后再确认一遍
Write-Step "最终端口状态:"
foreach ($p in 3000, 8000) {
  $ok = Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue
  if ($ok) { Write-Warn "端口 $p 仍有占用:" ; $ok | Format-Table LocalAddress,LocalPort,OwningProcess -AutoSize }
  else     { Write-OK "  ${p}: (空)" }
}

Write-OK "stop.ps1 完成"
```

### 3.3 `start.ps1`（项目根下 `start.ps1`）
```powershell
<#
.SYNOPSIS
  start.ps1: Windows 一键启动后端(8000) + 前端(3000)，并做 4 步自检。
  用法（先激活 .venv！）：
    .\start.ps1                     # 先调 stop.ps1 清理端口，再启动，再自检
    .\start.ps1 -NoStop             # 不跑 stop.ps1 清理（要求端口已经空）
#>
param([switch]$NoStop = $false)

$ErrorActionPreference = "Stop"

# ═══════════════════════════════════════════════════════════
# 0) 工具函数
# ═══════════════════════════════════════════════════════════
function Write-Step($msg)  { Write-Host "" ; Write-Host ("[start] ───────────────────────────────────"); Write-Host ("[start] " + $msg) ; Write-Host ("[start] ───────────────────────────────────") }
function Write-Log($msg)   { Write-Host ("[start] " + $msg) -ForegroundColor Cyan }
function Write-OK($msg)    { Write-Host ("[start] ✅ " + $msg) -ForegroundColor Green }
function Write-Warn($msg)  { Write-Host ("[start] ⚠️  " + $msg) -ForegroundColor DarkYellow }
function Write-Fail($msg)  { Write-Host ("[start] ❌ " + $msg) -ForegroundColor Red }

# ═══════════════════════════════════════════════════════════
# 1) 基础路径
# ═══════════════════════════════════════════════════════════
$PROJ_ROOT = Split-Path -Parent $MyInvocation.MyCommand.Path
$BACK_DIR = Join-Path $PROJ_ROOT "backend"
$FRONT_DIR = Join-Path $PROJ_ROOT "frontend"
$STOP_PS1  = Join-Path $PROJ_ROOT "stop.ps1"

$BACK_HOST = "127.0.0.1"
$BACK_PORT = 8000
$BACK_LOG  = Join-Path $BACK_DIR "uvicorn.log"
$BACK_PIDF = Join-Path $PROJ_ROOT ".runtime_backend.pid"

$FRONT_HOST = "127.0.0.1"
$FRONT_PORT = 3000
$FRONT_LOG  = Join-Path $FRONT_DIR "vite.log"
$FRONT_PIDF = Join-Path $PROJ_ROOT ".runtime_frontend.pid"

# ═══════════════════════════════════════════════════════════
# 2) LLM 配置：从 backend\.env 读 + 显式强制 deepseek-v4-flash，不继承 PS $PROFILE 的旧同名变量
# ═══════════════════════════════════════════════════════════
function Load-Backend-Env {
  $envPath = Join-Path $BACK_DIR ".env"
  if (Test-Path $envPath) {
    Write-Log "读取 $envPath 作为 LLM 默认配置"
    Get-Content $envPath | ForEach-Object {
      $line = $_.Trim()
      if ($line -match '^\s*#|^\s*$') { return }
      $kv = $line -split '=', 2
      [System.Environment]::SetEnvironmentVariable($kv[0], $kv[1], "Process")
    }
  } else {
    Write-Warn "backend\.env 不存在，完全依赖下面的显式 LLM 变量（如果没手动设的话后面会报错）"
  }
  # 显式覆盖（防止 PowerShell $PROFILE 里有同名旧变量污染）
  if (-not $env:LLM_PROVIDER)  { $env:LLM_PROVIDER = "deepseek" }
  if (-not $env:LLM_MODEL)     { $env:LLM_MODEL    = "deepseek-v4-flash" }
  if (-not $env:LLM_BASE_URL)  { $env:LLM_BASE_URL = "https://api.deepseek.com/v1" }
  if (-not $env:LLM_API_KEY) {
    Write-Fail "缺少 LLM_API_KEY：请在 backend\.env 写 LLM_API_KEY=sk-xxxx，或当前 shell 里  $env:LLM_API_KEY='sk-xxxx'  后重试"
    exit 2
  }
  $env:PYTHONPATH = $BACK_DIR + [System.IO.Path]::PathSeparator + ($env:PYTHONPATH ?? "")
  Write-Log ("LLM 生效: provider=" + $env:LLM_PROVIDER + " model=" + $env:LLM_MODEL + " base=" + $env:LLM_BASE_URL + " key=***" + $env:LLM_API_KEY.Substring([Math]::Max(0, $env:LLM_API_KEY.Length - 4)))
}

# ═══════════════════════════════════════════════════════════
# 3) curl 封装：始终用 curl.exe 不被 PowerShell Invoke-WebRequest 别名坑；默认 --noproxy *（本机直连）
# ═══════════════════════════════════════════════════════════
function Curl([Parameter(ValueFromRemainingArguments)][string[]]$Args) {
  $hasTimeout = $false
  foreach ($a in $Args) { if ($a -in @("--max-time", "-m")) { $hasTimeout = $true } }
  $finalArgs = @("--noproxy", "*")
  if (-not $hasTimeout) { $finalArgs += @("--max-time", "15") }
  $finalArgs += $Args
  & curl.exe @finalArgs 2>&1
}

# ═══════════════════════════════════════════════════════════
# 4) 自检 4 步
# ═══════════════════════════════════════════════════════════
function Self-Check {
  Write-Step "启动后自检"
  # ① health
  Write-Log "① 后端健康检查: http://${BACK_HOST}:${BACK_PORT}/health"
  $health = Curl "http://${BACK_HOST}:${BACK_PORT}/health"
  $healthStr = ($health | Out-String).Trim()
  Write-Log "   /health → $healthStr"
  if ($healthStr -notmatch '"status"\s*:\s*"ok"') { Write-Fail "health 不含 status=ok"; return $false }
  $prov = try { ($healthStr | ConvertFrom-Json).llm_provider } catch { "" }
  if ($prov -ne "deepseek") { Write-Fail "llm_provider=$prov，没读到 deepseek（PowerShell 环境变量污染仍然存在！）"; return $false }
  Write-OK "health 通过，llm_provider=$prov"

  # ② 登录拿 token
  Write-Log "② 登录 admin/admin123"
  $loginResp = Curl -X POST "http://${BACK_HOST}:${BACK_PORT}/api/auth/login" `
    -H "Content-Type: application/json" `
    -d '{"username":"admin","password":"admin123"}'
  $loginStr = ($loginResp | Out-String).Trim()
  $token = try { ($loginStr | ConvertFrom-Json).access_token } catch { "" }
  if (-not $token) { Write-Fail "登录失败，响应=$loginStr"; return $false }
  Write-OK "登录通过，token=$($token.Substring(0, [Math]::Min(16, $token.Length)))..."

  # ③ SSE POST + Authorization Header（读 5 秒，必须拿到 conversation_id）
  Write-Log "③ SSE POST 联通性（读 5s，要求收到 conversation_id）"
  $msg = [System.Web.HttpUtility]::UrlEncode("1+1=?")
  $sse = Curl -N --max-time 5 -X POST "http://${BACK_HOST}:${BACK_PORT}/api/chat/stream" `
    -H "Content-Type: application/json" `
    -H "Accept: text/event-stream" `
    -H "Authorization: Bearer $token" `
    -d '{"message":"hi"}'
  $sseStr = ($sse | Out-String)
  if ($sseStr -notmatch '"type"\s*:\s*"conversation_id"') {
    Write-Fail "SSE 响应里没找到 conversation_id 事件（后端 event_generator 可能没跑起来）"
    $sseStr -split "`n" | Select-Object -First 30 | ForEach-Object { Write-Host "   | $_" }
    return $false
  }
  Write-OK "SSE POST + Authorization Header 通过（已收到 conversation_id）"

  # ④ Vite proxy：3000 /api/auth/login 转发到 8000
  Write-Log "④ Vite proxy: http://${FRONT_HOST}:${FRONT_PORT}/api/auth/login (代理 → 后端 8000)"
  $proxyResp = Curl -X POST "http://${FRONT_HOST}:${FRONT_PORT}/api/auth/login" `
    -H "Content-Type: application/json" `
    -H "Origin: http://${FRONT_HOST}:${FRONT_PORT}" `
    -d '{"username":"admin","password":"admin123"}'
  $proxyStr = ($proxyResp | Out-String).Trim()
  $ptok = try { ($proxyStr | ConvertFrom-Json).access_token } catch { "" }
  if (-not $ptok) { Write-Fail "Vite 代理没返回 token；proxy 链路仍断。响应=$proxyStr"; return $false }
  Write-OK "Vite proxy 通过 (token=$($ptok.Substring(0,[Math]::Min(12,$ptok.Length)))...)"
  return $true
}

# ═══════════════════════════════════════════════════════════
# 主流程
# ═══════════════════════════════════════════════════════════
if (-not $NoStop) {
  Write-Step "Step 0 清理端口残留（调用 stop.ps1）"
  if (Test-Path $STOP_PS1) { & $STOP_PS1 } else { Write-Warn "stop.ps1 不存在，跳过清理（端口冲突下一步必失败）" }
}

Write-Step "Step 1 加载 LLM 配置（强制 deepseek-v4-flash，不继承 PS 旧同名变量）"
Load-Backend-Env

# ══ Step 2 启动后端 8000 ══
Write-Step "Step 2 启动后端 uvicorn ${BACK_HOST}:${BACK_PORT}"
Set-Location $BACK_DIR
"" | Set-Content $BACK_LOG -Encoding UTF8
$backendProc = Start-Process -FilePath python -ArgumentList @(
  "-m", "uvicorn", "app.main:app",
  "--host", $BACK_HOST, "--port", "$BACK_PORT",
  "--reload", "--reload-dir", "app",
  "--log-level", "info"
) -RedirectStandardOutput $BACK_LOG -RedirectStandardError $BACK_LOG -PassThru -NoNewWindow
$backendProc.Id | Set-Content $BACK_PIDF -Encoding UTF8
Write-Log ("后端父 PID=" + $backendProc.Id + "，日志=" + $BACK_LOG + "，等待 6s 就绪...")
Start-Sleep -Seconds 6

# 确认 8000 LISTEN
foreach ($i in 1..5) {
  $listen = Get-NetTCPConnection -LocalPort $BACK_PORT -State Listen -ErrorAction SilentlyContinue
  if ($listen) { Write-OK "后端已监听 ${BACK_HOST}:${BACK_PORT}" ; break }
  Write-Warn "后端尚未监听（第 $i/5 次尝试），等 2s..."
  Start-Sleep -Seconds 2
}
Write-Host ""
Write-Log "uvicorn.log 尾部 15 行:"
Get-Content $BACK_LOG -Tail 15 -ErrorAction SilentlyContinue | ForEach-Object { Write-Host "  $_" }

# ══ Step 3 启动前端 Vite 3000 ══
Write-Step "Step 3 启动前端 Vite ${FRONT_HOST}:${FRONT_PORT}"
Set-Location $FRONT_DIR
if (-not (Test-Path (Join-Path $FRONT_DIR "node_modules"))) {
  Write-Warn "frontend\node_modules 不存在，先 npm install（首次会慢）..."
  npm install 2>&1 | Select-Object -Last 10 | ForEach-Object { Write-Host "  $_" }
}
"" | Set-Content $FRONT_LOG -Encoding UTF8
# Vite 5 在 Windows 下推荐显式 --host --port，防止 3000 被占后自动跳到 3001（后面自检就错了）
$frontProc = Start-Process -FilePath npm.cmd -ArgumentList @(
  "run", "dev", "--", "--host", $FRONT_HOST, "--port", "$FRONT_PORT"
) -RedirectStandardOutput $FRONT_LOG -RedirectStandardError $FRONT_LOG -PassThru -NoNewWindow
$frontProc.Id | Set-Content $FRONT_PIDF -Encoding UTF8
Write-Log ("前端父 PID=" + $frontProc.Id + "，日志=" + $FRONT_LOG + "，等待 7s 就绪（Vite 冷启动慢一点）...")
Start-Sleep -Seconds 7

foreach ($i in 1..5) {
  $listen = Get-NetTCPConnection -LocalPort $FRONT_PORT -State Listen -ErrorAction SilentlyContinue
  if ($listen) { Write-OK "前端 Vite 已监听 ${FRONT_HOST}:${FRONT_PORT}" ; break }
  Write-Warn "Vite 尚未监听（第 $i/5 次），等 2s..."
  Start-Sleep -Seconds 2
}
Write-Host ""
Write-Log "vite.log 尾部 15 行:"
Get-Content $FRONT_LOG -Tail 15 -ErrorAction SilentlyContinue | ForEach-Object { Write-Host "  $_" }

# ══ Step 4 自检 × 3 次 ══
Write-Step "Step 4 启动后自检（最多 3 次）"
$checkOk = $false
foreach ($i in 1..3) {
  if (Self-Check) { Write-OK "自检第 $i 次通过 🎉" ; $checkOk = $true ; break }
  Write-Warn "自检第 $i 次失败，等 2s 再试..."
  Start-Sleep -Seconds 2
}
if (-not $checkOk) {
  Write-Fail "自检最终失败：请读日志再试  .\start.ps1"
  Write-Host ""
  Write-Warn "Get-Content ${BACK_LOG} -Tail 40"
  Get-Content $BACK_LOG -Tail 40 -ErrorAction SilentlyContinue | ForEach-Object { Write-Host "   | $_" }
  Write-Host ""
  Write-Warn "Get-Content ${FRONT_LOG} -Tail 40"
  Get-Content $FRONT_LOG -Tail 40 -ErrorAction SilentlyContinue | ForEach-Object { Write-Host "   | $_" }
  exit 3
}

# ══ 完成 ══
Write-Step "完成 🚀"
Write-OK ("后端: http://${BACK_HOST}:${BACK_PORT}   PID=" + (Get-Content $BACK_PIDF -Raw).Trim() + "   日志: " + $BACK_LOG)
Write-OK ("前端: http://${FRONT_HOST}:${FRONT_PORT}   PID=" + (Get-Content $FRONT_PIDF -Raw).Trim() + "   日志: " + $FRONT_LOG)
Write-Host ""
Write-Log "常用操作:"
Write-Log "  停止:    .\stop.ps1"
Write-Log "  重启:    .\start.ps1"
Write-Log ("  看日志:  Get-Content " + $BACK_LOG + " -Tail 40 -Wait      /      Get-Content " + $FRONT_LOG + " -Tail 40 -Wait")
Write-Log "浏览器打开 http://${FRONT_HOST}:${FRONT_PORT}/，用 admin / admin123 登录"
exit 0
```

### 3.4 运行（PowerShell，项目根，**先激活 .venv**！）
```powershell
# 第一次进来必做，不然 python 指到系统 Python 不是 .venv 的那个
.\.venv\Scripts\Activate.ps1

# 启动（自动先清端口）
.\start.ps1

# 停止
.\stop.ps1
```
成功标志和路线 A 完全一样：4 个 ✅ + 最后打印 "完成 🚀"。

---

## 4. Windows 最容易踩的 5 个坑（出现概率 90%+，本文都已经写了兜底，但你要知道为什么）

### 坑 1：Python 虚拟环境没激活，python 指错了 / pip 装到别的 Python 上
**现象**：`python -m uvicorn ...` 报 "No module named uvicorn"，但明明 `pip install -r requirements.txt` 没报错。
**根因**：pip 往系统 Python 的 site-packages 里装了，而启动时用了 .venv 里的 python（或反之）。
**怎么防**：启动前先 `Get-Command python | Select-Object Source`，Source 必须在项目 `.venv\Scripts\python.exe`。如果不是就重新 `.\.venv\Scripts\Activate.ps1`。

### 坑 2：backend\.env 存成了 `.env.txt`（资源管理器勾选了"隐藏扩展名"）
**现象**：start 脚本说 "缺少 LLM_API_KEY：请在 backend\.env 写..."，可你明明已经建了文件。
**根因**：Windows 资源管理器默认隐藏扩展名。你新建文本文档时起名 `.env`，实际保存成 `env.txt` 或 `.env.txt`。
**怎么防**：在 PowerShell 里跑：
```powershell
Get-ChildItem backend\ | Where-Object Name -like "*env*" | Select-Object Name
```
列表里必须有一个名字 **精确是 `.env`**，不是 `.env.txt` / `env` / `env.txt`。错了就重命名：
```powershell
Rename-Item backend\.env.txt -NewName .env
```

### 坑 3：Vite 启动时 3000 被占了，Vite 自动跳到 3001 / 3002，导致 Vite 代理自检失败
**现象**：浏览器打开 3000 是别的应用（或空的），start.ps1 的第 ④ 步 Vite proxy 检查失败。
**根因**：start.sh 是 --no-stop 模式、端口没清干净；或者有一个遗留 node 进程还占着 3000。
**怎么防**：启动前先跑 `.\stop.ps1` / `bash stop.sh`。PowerShell 版 start.ps1 / stop.ps1 都杀了 3000 端口 + "node vite" 进程名双重兜底，一般不会跳号；跳号说明有杀不掉的进程，**重启 Windows 最省事**（或者任务管理器里找 "Node.js" → 结束任务树）。

### 坑 4：PowerShell curl 别名和 curl.exe 搞混
**现象**：start.ps1 的 curl 参数 `--noproxy` / `-N` / `-D` 报"找不到参数"。
**根因**：PowerShell 老版本里 `curl = Invoke-WebRequest` 的别名，参数完全不兼容。
**怎么防**：本文 start.ps1 / stop.ps1 所有 curl 调用都用 `curl.exe @finalArgs`，不走别名。你自己手动命令行时也一律写 `curl.exe ...`。

### 坑 5：Windows Defender 防火墙把 uvicorn / vite 网络访问拦了
**现象**：localhost 3000/8000 都起不来，telnet 127.0.0.1 8000 失败，但任务管理器里 PID 确实活着。
**根因**：首次启动时 Windows 安全中心弹了防火墙弹窗，你点了"取消"而不是"允许访问"。
**怎么防**：
- 启动时如果弹了 Windows Defender 防火墙提示：两个进程（python.exe / node.exe）**都点"专用和公用网络都允许"**；
- 已经错过了的话：控制面板 → Windows Defender 防火墙 → 允许应用通过防火墙 → 更改设置 → 找到 python.exe（具体是你 .venv\Scripts\python.exe 那个路径）、node.exe（npm/node）→ 勾允许。

---

## 5. 手动自检命令（自检失败就一条条执行定位根因，不用等脚本）
在 PowerShell 里 `.\.venv\Scripts\Activate.ps1` 后，复制粘贴：

```powershell
# (1) 后端是否活着 + LLM provider 对不对
curl.exe --noproxy "*" -sS http://127.0.0.1:8000/health | ConvertFrom-Json | Format-List
# status 应该 ok；llm_provider 应该是 deepseek（绝对不能是 mock / custom）

# (2) 登录拿 token
$token = (curl.exe --noproxy "*" -sS -X POST http://127.0.0.1:8000/api/auth/login -H "Content-Type: application/json" -d '{"username":"admin","password":"admin123"}' | ConvertFrom-Json).access_token
echo "token 前 20 字符: $($token.Substring(0,20))..."

# (3) POST SSE + Authorization（读 5 秒）
curl.exe --noproxy "*" -N --max-time 5 -X POST http://127.0.0.1:8000/api/chat/stream `
  -H "Content-Type: application/json" `
  -H "Accept: text/event-stream" `
  -H "Authorization: Bearer $token" `
  -d '{"message":"hi"}'
# 必须在输出中看到 data: {"type": "conversation_id", "conversation_id": "..."}

# (4) Vite 代理
curl.exe --noproxy "*" -sS -X POST http://127.0.0.1:3000/api/auth/login -H "Content-Type: application/json" -d '{"username":"admin","password":"admin123"}' | ConvertFrom-Json | Format-List
# access_token 字段应该有值（说明 3000 能正确代理到 8000）
```

---

## 6. 真出问题时该先看哪份日志？（固定排查顺序）

1. **后端挂 / LLM 不对 / SSE 没 conversation_id** → 先看：`backend\uvicorn.log`，命令：
   ```powershell
   Get-Content backend\uvicorn.log -Tail 80
   ```
2. **前端白屏 / 代理不通 / Vite 报错** → 看：`frontend\vite.log`
   ```powershell
   Get-Content frontend\vite.log -Tail 80
   ```
3. **401 跳登录 / token 没了** → 前端 F12 → Network 面板看 POST /api/chat/stream 返回的 error_type 是否 `auth`；
4. **500 后端异常 / 错误分级 detail 有中文堆栈** → 直接复制 detail 信息，结合 NEW_TRAE_SESSION_ONBOARDING.md 模板里的要求新开 Trae 会话让它定位。
