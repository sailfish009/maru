#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python3 tools/verify_veir_lang_0034.py
