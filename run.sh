#!/usr/bin/env bash
# 默认重出紫竹院 A0 Mediterranean：
#   out/Beijing/Haidian/Zizhuyuan/a0/vector_mediterranean_summer_plus.pdf
#
# 用法：
#   ./run.sh                 # a0 + mediterranean_summer_plus + 150dpi
#   ./run.sh a4              # 换纸型
#   ./run.sh a0 midnight_blue 150
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

PAPER="${1:-a0}"
THEME="${2:-mediterranean_summer_plus}"
DPI="${3:-150}"
PLACE="${PLACE:-beijing/haidian/zizhuyuan}"

# 地铁线随 place.bbox 自动重生成（500m 外扩，保留完整线路）
if [[ "${REFRESH_TRANSIT:-1}" == "1" && -f .venv/bin/python ]]; then
  .venv/bin/python tools/build_transit.py --place "$PLACE" >/dev/null
fi

exec bash scripts/build_one.sh "$PAPER" "$THEME" "$DPI"
