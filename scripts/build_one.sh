#!/usr/bin/env bash
# 生成一版 vector 图（单版底层入口；批量/多底图用 ./run.sh 或 wayfolio build-set）。
# 用法：
#   bash scripts/build_one.sh [a4|a3|a0] [theme] [dpi]
# 例：
#   bash scripts/build_one.sh a3 mediterranean_summer_plus 150
#   bash scripts/build_one.sh a0 mediterranean_summer_plus 150
#   DPI=300 bash scripts/build_one.sh a3
# 可选环境变量：
#   PLACE=beijing/haidian/zizhuyuan
#   ROUTE=amap
#   POSTER_TITLE=compact|full|none
#   OUT=/path/to/out.pdf
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

PAPER="${1:-a3}"
THEME="${2:-mediterranean_summer_plus}"
DPI="${3:-${DPI:-150}}"
PLACE="${PLACE:-beijing/haidian/zizhuyuan}"
ROUTE="${ROUTE:-amap}"
POSTER_TITLE="${POSTER_TITLE:-compact}"
OUT="${OUT:-}"
DRAFT="${DRAFT:-0}"

if [[ ! -x .venv/bin/python ]]; then
  echo "找不到 .venv，请先运行：bash scripts/bootstrap.sh" >&2
  exit 1
fi

# 高德路线密钥
if [[ -f "$HOME/.config/bashrc/custom/.secrets.env" ]]; then
  set -a
  # shellcheck disable=SC1090
  . "$HOME/.config/bashrc/custom/.secrets.env"
  set +a
fi

cmd=(.venv/bin/python -m wayfolio build
  --paper "$PAPER"
  --basemap vector
  --route "$ROUTE"
  --place "$PLACE"
  --theme "$THEME"
  --dpi "$DPI"
  --poster-title "$POSTER_TITLE"
)

if [[ "$DRAFT" == "1" ]]; then
  cmd+=(--draft)
fi

if [[ -n "$OUT" ]]; then
  cmd+=(-o "$OUT")
fi

printf '> %s\n' "${cmd[*]}"
"${cmd[@]}"

if [[ -f tools/write_out_manifest.py ]]; then
  .venv/bin/python tools/write_out_manifest.py >/dev/null
fi

echo
echo "完成。产物索引：out/manifest.yaml"
