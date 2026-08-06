#!/usr/bin/env bash
# stop.sh: 清理前端 3000（Vite） + 后端 8000（uvicorn） 所有残留进程/端口
# 用法: bash stop.sh
set -u

C_BOLD='\033[1m'
C_RED='\033[0;31m'
C_GREEN='\033[0;32m'
C_YEL='\033[1;33m'
C_CLR='\033[0m'

log()  { echo -e "${C_BOLD}[stop]${C_CLR} $*"; }
ok()   { echo -e "${C_BOLD}[stop] ${C_GREEN}✅${C_CLR} $*"; }
warn() { echo -e "${C_BOLD}[stop] ${C_YEL}⚠️${C_CLR} $*"; }

############################################
# 通用: 清理指定 TCP 端口的 LISTEN 进程
############################################
kill_port() {
  local port="$1"
  local pids
  pids=$(lsof -nP -iTCP:"${port}" -sTCP:LISTEN -t 2>/dev/null | sort -u || true)
  if [ -z "${pids}" ]; then
    ok "端口 ${port} 无进程占用"
    return 0
  fi
  warn "端口 ${port} 占用 PIDs: ${pids} → 连父带子 kill -9"
  # 先 kill 本身，再 kill 其子进程，最后兜底 pkill
  # shellcheck disable=SC2086
  kill -9 ${pids} 2>/dev/null || true
  for p in ${pids}; do
    # shellcheck disable=SC2046
    child_pids=$(pgrep -P "${p}" 2>/dev/null || true)
    if [ -n "${child_pids}" ]; then
      # shellcheck disable=SC2086
      kill -9 ${child_pids} 2>/dev/null || true
    fi
  done
  sleep 1
}

############################################
# 按进程名再兜底（防止父子进程的父被 kill 后子还活着）
############################################
pkill_by_name() {
  local name_regex="$1"
  local count
  count=$(pgrep -f "${name_regex}" 2>/dev/null | wc -l | tr -d ' ')
  if [ "${count}" -gt 0 ]; then
    warn "按模式 \"${name_regex}\" 匹配到 ${count} 个进程，兜底 pkill -9"
    pkill -9 -f "${name_regex}" 2>/dev/null || true
    sleep 1
  else
    ok "模式 \"${name_regex}\" 无匹配进程"
  fi
}

######################################################################
# 主流程
######################################################################
log "开始清理: 前端 3000(Vite) / 后端 8000(uvicorn) ..."

kill_port 3000
kill_port 8000

# 兜底: 按进程名杀
pkill_by_name "node.*vite"
pkill_by_name "uvicorn app\.main:app"
pkill_by_name "python.*app/main\.py"

# 再确认一遍端口
for PORT in 3000 8000; do
  remain=$(lsof -nP -iTCP:"${PORT}" -sTCP:LISTEN -t 2>/dev/null | sort -u || true)
  if [ -n "${remain}" ]; then
    warn "端口 ${PORT} 仍有残留: ${remain}，最后一次强杀"
    # shellcheck disable=SC2086
    kill -9 ${remain} 2>/dev/null || true
  fi
done

sleep 1
echo
log "最终端口状态:"
for PORT in 3000 8000; do
  out=$(lsof -nP -iTCP:"${PORT}" -sTCP:LISTEN 2>/dev/null | head -n 2 || true)
  if [ -z "${out}" ]; then
    ok "  ${PORT}: (空)"
  else
    warn "  ${PORT} 仍有占用:"
    echo "${out}" | sed 's/^/    /'
  fi
done
echo
ok "stop.sh 完成"
