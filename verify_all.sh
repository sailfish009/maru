#!/usr/bin/env bash
# maru_v0.0002 — all standalone Maru suites + self-host fixed point.
set -euo pipefail
cd "$(dirname "$0")"
echo "== Maru gates =="; bash verify.sh | tail -1
echo "== self-host fixed point =="; bash tools/selfhost_fixedpoint.sh | tail -1
echo "V0002-ALL-SUITES-PASS"
