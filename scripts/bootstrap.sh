#!/usr/bin/env bash
# 重建本地开发环境：.venv + 可编辑安装 + 自检。
# 用法：bash scripts/bootstrap.sh
set -euo pipefail

cd "$(dirname "$0")/.."

# 本机 uv 的 mise shim 在只读文件系统下会失败，优先用独立安装的二进制。
UV_BIN="${UV_BIN:-}"
if [[ -z "$UV_BIN" ]]; then
  for cand in "$HOME/.local/bin/uv" "$(command -v uv || true)"; do
    if [[ -n "$cand" && -x "$cand" ]]; then UV_BIN="$cand"; break; fi
  done
fi
if [[ -z "$UV_BIN" ]]; then
  echo "找不到 uv，请先安装：https://docs.astral.sh/uv/" >&2
  exit 1
fi

export UV_CACHE_DIR="${UV_CACHE_DIR:-$PWD/.uvcache}"
export UV_DEFAULT_INDEX="${UV_DEFAULT_INDEX:-https://pypi.tuna.tsinghua.edu.cn/simple}"
export UV_PYTHON_DOWNLOADS="${UV_PYTHON_DOWNLOADS:-never}"

PYTHON_BIN="${PYTHON:-}"
if [[ -z "$PYTHON_BIN" ]]; then
  for cand in python3.12 python3.14 python3.13 python3; do
    if command -v "$cand" >/dev/null 2>&1; then PYTHON_BIN="$cand"; break; fi
  done
fi
if [[ -z "$PYTHON_BIN" ]]; then
  echo "找不到 Python（建议 3.12 或 3.14）" >&2
  exit 1
fi
echo "使用 $PYTHON_BIN（$("$PYTHON_BIN" -V 2>&1)）"

"$UV_BIN" venv --python "$PYTHON_BIN" .venv
"$UV_BIN" pip install --python .venv/bin/python -e .

echo
.venv/bin/wayfolio doctor
