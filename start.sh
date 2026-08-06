#!/usr/bin/env bash
# start.sh: 一键启动后端(8000) + 前端(3000)，并自检联通性
# 用法:
#   bash start.sh            # 默认从头启动（先 stop.sh 清理再启动）
#   bash start.sh --no-stop  # 不执行 stop.sh（仅启动，依赖端口已空闲）
set -u

C_BOLD='\033[1m'
C_RED='\033[0;31m'
C_GREEN='\033[0;32m'
C_YEL='\033[1;33m'
C_BLUE='\033[1;34m'
C_CLR='\033[0m'

log()    { echo -e "${C_BOLD}${C_BLUE}[start]${C_CLR} $*"; }
ok()     { echo -e "${C_BOLD}[start] ${C_GREEN}✅${C_CLR} $*"; }
warn()   { echo -e "${C_BOLD}[start] ${C_YEL}⚠️${C_CLR} $*"; }
fail()   { echo -e "${C_BOLD}[start] ${C_RED}❌${C_CLR} $*"; }
section(){ echo; log "───────────────────────────────────"; log "$*"; log "───────────────────────────────────"; }

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
BACK_DIR="${SCRIPT_DIR}/backend"
FRONT_DIR="${SCRIPT_DIR}/frontend"
STOP_SH="${SCRIPT_DIR}/stop.sh"

BACK_HOST="127.0.0.1"
BACK_PORT="8000"
BACK_LOG="${BACK_DIR}/uvicorn.log"
BACK_PID_FILE="${SCRIPT_DIR}/.runtime_backend.pid"

FRONT_HOST="127.0.0.1"
FRONT_PORT="3000"
FRONT_LOG="${FRONT_DIR}/vite.log"
FRONT_PID_FILE="${SCRIPT_DIR}/.runtime_frontend.pid"

# 读取/覆盖 LLM 配置的来源优先级:
#  1. 本脚本显式 export （最高，优先覆盖）
#  2. backend/.env 文件（作为默认值）
#  3. 系统环境变量（不依赖，防止 zsh 旧配置污染）
load_backend_env() {
  if [ -f "${BACK_DIR}/.env" ]; then
    log "读取 ${BACK_DIR}/.env 作为 LLM 默认配置"
    set -a
    # shellcheck disable=SC1091
    . "${BACK_DIR}/.env"
    set +a
  else
    warn "${BACK_DIR}/.env 不存在，纯依赖本脚本里的显式 LLM 变量"
  fi
  # 再显式 export 一遍（防止 shell 里的同名旧变量覆盖 .env），值沿用当前已有的
  : "${LLM_PROVIDER:=deepseek}"
  : "${LLM_MODEL:=deepseek-v4-flash}"
  : "${LLM_BASE_URL:=https://api.deepseek.com/v1}"
  export LLM_PROVIDER LLM_MODEL LLM_BASE_URL
  # LLM_API_KEY 如已在环境或 .env 中就沿用，否则报错
  if [ -z "${LLM_API_KEY:-}" ]; then
    fail "缺少 LLM_API_KEY：请在 backend/.env 写 LLM_API_KEY=sk-xxxx，或在当前 shell 里 export LLM_API_KEY=sk-xxxx"
    exit 2
  fi
  export LLM_API_KEY
  export LANG=en_US.UTF-8
  export PYTHONPATH="${BACK_DIR}:${PYTHONPATH:-}"
  log "LLM 生效配置: provider=${LLM_PROVIDER} model=${LLM_MODEL} base_url=${LLM_BASE_URL} key=***${LLM_API_KEY: -4}"
}

######################################################################
# curl API: 统一用 --noproxy '*' 直连（避免 shell 的 http_proxy 污染 Vite/后端）
######################################################################
CURL() {
  # 追加: --noproxy '*' + 默认超时 --max-time 15
  local opts=()
  local found_timeout=0
  for a in "$@"; do
    opts+=("$a")
    case "$a" in
      --max-time|-m) found_timeout=1;;
    esac
  done
  [ "$found_timeout" -eq 0 ] && opts+=(--max-time 15)
  curl -sS --noproxy '*' "${opts[@]}"
}

######################################################################
# 自检: /health → 登录拿 token → SSE 拿 conversation_id
######################################################################
self_check() {
  section "启动后自检"

  # 1. health
  log "① 后端健康检查: http://${BACK_HOST}:${BACK_PORT}/health"
  HEALTH=$(CURL "http://${BACK_HOST}:${BACK_PORT}/health" 2>&1) || { fail "health 请求失败"; return 1; }
  log "   /health → ${HEALTH}"
  if ! echo "${HEALTH}" | grep -q '"status":"ok"'; then fail "health 不含 status=ok"; return 1; fi
  PROVIDER=$(python3 -c "import sys,json
try: d=json.load(sys.stdin); print(d.get('llm_provider',''))
except: print('')" <<<"${HEALTH}")
  if [ "${PROVIDER}" != "deepseek" ]; then
    fail "llm_provider=${PROVIDER:-空}，没有成功使用 deepseek（说明 Shell 环境变量污染仍然存在）"
    return 1
  fi
  ok "health 通过，llm_provider=${PROVIDER}"

  # 2. 登录
  log "② 登录接口（admin/admin123）"
  LOGIN=$(CURL -X POST "http://${BACK_HOST}:${BACK_PORT}/api/auth/login" \
    -H 'Content-Type: application/json' \
    -d '{"username":"admin","password":"admin123"}' 2>&1) || { fail "login 请求失败"; return 1; }
  TOKEN=$(python3 -c "import sys,json
try: d=json.load(sys.stdin); print(d.get('access_token',''))
except: print('')" <<<"${LOGIN}")
  if [ -z "${TOKEN}" ]; then fail "登录失败，未获取 access_token，响应=${LOGIN}"; return 1; fi
  ok "登录通过，token=${TOKEN:0:16}..."

  # 3. SSE: GET /api/chat/stream 短读 3 秒，必须拿到 conversation_id 事件
  log "③ SSE 联通性检查（读 3 秒，要求收到 conversation_id 事件）"
  MSG="1+1=?"
  MSG_ENC=$(python3 -c "import urllib.parse,sys; print(urllib.parse.quote(sys.argv[1]))" "${MSG}")
  SSE_OUT=$(set +e; CURL -N -m 3 -D - "http://${BACK_HOST}:${BACK_PORT}/api/chat/stream?message=${MSG_ENC}&token=${TOKEN}" 2>&1; exit 0)
  HTTP_LINE=$(echo "${SSE_OUT}" | head -n 1)
  if echo "${HTTP_LINE}" | grep -vqE "200 OK"; then
    fail "SSE 首行响应非 200: ${HTTP_LINE}"
    echo "${SSE_OUT}" | sed 's/^/   | /' | head -n 20
    return 1
  fi
  if ! echo "${SSE_OUT}" | grep -q '"type": "conversation_id"'; then
    fail "SSE 响应里没找到 conversation_id 事件（后端 event_generator 可能未执行）"
    echo "${SSE_OUT}" | sed 's/^/   | /' | head -n 30
    return 1
  fi
  ok "SSE 通过（已收到 conversation_id）"

  # 4. Vite proxy 同源检查: 3000 /health_proxy 通过 login 返回 token 来验证代理
  log "④ Vite proxy 检查: http://${FRONT_HOST}:${FRONT_PORT}/api/auth/login（代理 → 后端 8000）"
  PROXY_LOGIN=$(CURL -X POST "http://${FRONT_HOST}:${FRONT_PORT}/api/auth/login" \
    -H 'Content-Type: application/json' -H "Origin: http://${FRONT_HOST}:${FRONT_PORT}" \
    -d '{"username":"admin","password":"admin123"}' 2>&1) || { fail "Vite 代理登录失败"; return 1; }
  PROXY_TOKEN=$(python3 -c "import sys,json
try: d=json.load(sys.stdin); print(d.get('access_token',''))
except: print('')" <<<"${PROXY_LOGIN}")
  if [ -z "${PROXY_TOKEN}" ]; then
    fail "Vite 代理登录没拿到 token，代理链路仍断。响应=${PROXY_LOGIN}"
    return 1
  fi
  ok "Vite 代理通过（token=${PROXY_TOKEN:0:12}...）"
  return 0
}

######################################################################
# 主流程
######################################################################
DO_STOP=1
for a in "$@"; do
  case "$a" in
    --no-stop|-n) DO_STOP=0;;
  esac
done

if [ "${DO_STOP}" -eq 1 ]; then
  section "Step 0: 清理端口残留（调用 stop.sh）"
  if [ -x "${STOP_SH}" ] || [ -f "${STOP_SH}" ]; then
    bash "${STOP_SH}" || { fail "stop.sh 异常，继续尝试启动"; }
  else
    warn "${STOP_SH} 不存在，跳过清理（端口冲突会导致下一步失败）"
  fi
fi

section "Step 1: 加载 LLM 配置（LLM_PROVIDER 强制 deepseek，不继承 shell 旧 custom）"
load_backend_env

######################################################################
# Step 2: 启动后端 8000
######################################################################
section "Step 2: 启动后端 uvicorn（${BACK_HOST}:${BACK_PORT}）"
cd "${BACK_DIR}"
: > "${BACK_LOG}"
# nohup 后台启动，并把父 PID 写到 pidfile
( nohup python3 -m uvicorn app.main:app \
  --host "${BACK_HOST}" --port "${BACK_PORT}" \
  --reload --reload-dir app \
  --log-level info \
  > "${BACK_LOG}" 2>&1 ) &
BACK_PARENT_PID=$!
echo "${BACK_PARENT_PID}" > "${BACK_PID_FILE}"
log "后端父 PID=${BACK_PARENT_PID}，日志=${BACK_LOG}，等待 6s 就绪..."
sleep 6

# 确认 8000 LISTEN
for i in 1 2 3 4 5; do
  LISTEN=$(lsof -nP -iTCP:${BACK_PORT} -sTCP:LISTEN 2>/dev/null | head -n 3 || true)
  if [ -n "${LISTEN}" ]; then
    ok "后端已监听 ${BACK_HOST}:${BACK_PORT}"
    break
  fi
  warn "后端尚未监听（第 ${i}/5 次尝试），等 2s..."
  sleep 2
done
# uvicorn.log 尾部 15 行
echo
log "uvicorn.log 尾部 15 行:"
tail -n 15 "${BACK_LOG}" | sed 's/^/  /' || true

######################################################################
# Step 3: 启动前端 Vite 3000
######################################################################
section "Step 3: 启动前端 Vite（${FRONT_HOST}:${FRONT_PORT}）"
cd "${FRONT_DIR}"
if ! [ -d node_modules ]; then
  warn "frontend/node_modules 不存在，先执行 npm install（首次会慢）..."
  npm install 2>&1 | tail -n 10
fi
: > "${FRONT_LOG}"
( nohup npm run dev > "${FRONT_LOG}" 2>&1 ) &
FRONT_PARENT_PID=$!
echo "${FRONT_PARENT_PID}" > "${FRONT_PID_FILE}"
log "前端父 PID=${FRONT_PARENT_PID}，日志=${FRONT_LOG}，等待 6s 就绪..."
sleep 6

for i in 1 2 3 4 5; do
  LISTEN=$(lsof -nP -iTCP:${FRONT_PORT} -sTCP:LISTEN 2>/dev/null | head -n 3 || true)
  if [ -n "${LISTEN}" ]; then
    ok "前端 Vite 已监听 ${FRONT_HOST}:${FRONT_PORT}"
    break
  fi
  warn "Vite 尚未监听（第 ${i}/5 次），等 2s..."
  sleep 2
done
echo
log "vite.log 尾部 15 行:"
tail -n 15 "${FRONT_LOG}" | sed 's/^/  /' || true

######################################################################
# Step 4: 自检
######################################################################
section "Step 4: 启动后自检"
for i in 1 2 3; do
  if self_check; then
    ok "自检第 ${i} 次通过 🎉"
    break
  else
    warn "自检第 ${i} 次失败，等 2s 重试（最多 3 次）..."
    sleep 2
  fi
done
if ! self_check; then
  fail "自检最终失败：请检查日志再手动重试 bash start.sh"
  echo
  warn "tail -n 40 ${BACK_LOG}"
  tail -n 40 "${BACK_LOG}" | sed 's/^/   | /' || true
  echo
  warn "tail -n 40 ${FRONT_LOG}"
  tail -n 40 "${FRONT_LOG}" | sed 's/^/   | /' || true
  exit 3
fi

######################################################################
# 完成
######################################################################
section "完成 🚀"
ok "后端: http://${BACK_HOST}:${BACK_PORT}   PID=$(cat "${BACK_PID_FILE}")   日志: ${BACK_LOG}"
ok "前端: http://${FRONT_HOST}:${FRONT_PORT}   PID=$(cat "${FRONT_PID_FILE}")   日志: ${FRONT_LOG}"
echo
log "常用操作:"
log "  停止:    bash ${SCRIPT_DIR}/stop.sh"
log "  重启:    bash ${SCRIPT_DIR}/start.sh"
log "  看日志:  tail -f ${BACK_LOG}   /   tail -f ${FRONT_LOG}"
log "浏览器打开 http://${FRONT_HOST}:${FRONT_PORT}/ ，用 admin / admin123 登录"
exit 0
