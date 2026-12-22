#!/usr/bin/env python3
"""maru v0.0012 — opaque-pointer LOAD-I8/LOAD-CELL/LOAD-OOP proof/A-B audit.
Baseline (maru_v0.0011 runtime/maru-socket.ll): lines=60062, bitcast_total=3731,
bitcast_oop=2121, load_oop_ptr=5998, load_i8_typed=19, gep_oop_typed=1651."""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IR = ROOT / "runtime/maru-socket.ll"
OUT = ROOT / "out/memory_load_lowering.json"
BASE = {"lines": 60062, "bitcast_total": 3731, "bitcast_oop": 2121,
        "load_oop_ptr": 5998, "load_i8_typed": 19, "gep_oop_typed": 1651}


def main():
    text = IR.read_text()
    lines = text.splitlines()
    m = {
        "lines": len(lines),
        "bitcast_total": len(re.findall(r"bitcast", text)),
        "bitcast_oop": len(re.findall(r"bitcast %oop", text)),
        "load_oop_ptr": len(re.findall(r"load %oop, %oop\*", text)),
        "load_oop_opaque": len(re.findall(r"load %oop, %oop ", text)),
        "load_i8_typed": len(re.findall(r"load i8, i8\*", text)),
        "load_i8_opaque": len(re.findall(r"load i8, %oop", text)),
        "gep_oop_typed": len(re.findall(r"getelementptr \[0 x %oop\]", text)),
        "gep_oop_opaque": len(re.findall(r"getelementptr %oop, %oop", text)),
        "gep_i8_typed": len(re.findall(r"getelementptr \[0 x i8\]", text)),
        "gep_i8_opaque": len(re.findall(r"getelementptr i8, %oop", text)),
    }
    ok = (
        m["lines"] <= BASE["lines"] - 1500
        and m["bitcast_total"] <= BASE["bitcast_total"] - 1500
        and m["bitcast_oop"] <= BASE["bitcast_oop"] - 1500
        and m["load_oop_ptr"] <= BASE["load_oop_ptr"] - 1500
        and m["load_i8_typed"] == 0
        and m["load_i8_opaque"] > 0
        and m["load_oop_opaque"] > 1000
        and m["gep_oop_typed"] <= BASE["gep_oop_typed"] - 1400
    )
    res = {"baseline": BASE, "metrics": m, "pass": ok}
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(res, indent=2))
    print("MEMLOAD-AUDIT lines=%d bitcast_total=%d bitcast_oop=%d load_oop_ptr=%d load_oop_opaque=%d load_i8_typed=%d load_i8_opaque=%d gep_oop_typed=%d gep_oop_opaque=%d" % (
        m["lines"], m["bitcast_total"], m["bitcast_oop"], m["load_oop_ptr"], m["load_oop_opaque"],
        m["load_i8_typed"], m["load_i8_opaque"], m["gep_oop_typed"], m["gep_oop_opaque"]))
    print("MEMLOAD-AUDIT", "PASS" if ok else "FAIL")
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
