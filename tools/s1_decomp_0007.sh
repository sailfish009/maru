#!/usr/bin/env bash
# maru_v0.0072 / decomp_v0.0007 — shell-only native Maru decomposition reflection runner.
# Usage: tools/s1_decomp_0007.sh <commands_file> <trace_file>
set -euo pipefail
cd /research/maru_v0.0072
CMDFILE="${1:?commands_file required}"
TRACE="${2:?trace_file required}"
MARU=/research/BACKUP/maru_v0.0034
DLM=/research/BACKUP/dlm_v0.0902
MFILES=$(for f in $(cat "$MARU/channel.lst"); do printf '%s/%s ' "$MARU" "$f"; done)
FILES=$(for f in $(cat "$DLM/channel_guide.lst"); do printf '%s/%s ' "$DLM" "$f"; done)
FILES="$FILES /research/maru_v0.0072/src/maru/source/s1_decomp_0007.l"
mkdir -p "$(dirname "$TRACE")"
timeout 300 "$MARU/runtime/maru-socket" $MFILES $FILES "$DLM/src/agent/run_grammar.l" < "$CMDFILE" > "$TRACE" 2>&1 || true
