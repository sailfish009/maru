#!/usr/bin/env bash
# Enter the standalone Maru REPL (core boot + Arc surface).
set -euo pipefail
cd "$(dirname "$0")"
exec runtime/maru-socket $(tr '\n' ' ' < channel.lst)
