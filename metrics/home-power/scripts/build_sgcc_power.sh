#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
SRC="${SGCC_POWER_SRC:-/tmp/sgcc-power}"
OUT="$ROOT/bin/sgcc-power"
mkdir -p "$ROOT/bin"
if [[ ! -d "$SRC/.git" && ! -f "$SRC/go.mod" ]]; then
  git clone --depth 1 https://github.com/XuXuebin/sgcc-power.git "$SRC"
fi
GO_BIN="${GO_BIN:-go}"
if command -v /tmp/go-install/go/bin/go >/dev/null 2>&1; then
  GO_BIN=/tmp/go-install/go/bin/go
fi
(
  cd "$SRC"
  CGO_ENABLED=0 GOOS=linux GOARCH=amd64 "$GO_BIN" build -trimpath -ldflags="-s -w" -o "$OUT" ./cmd/sgcc-power
)
chmod 755 "$OUT"
echo "built $OUT"
