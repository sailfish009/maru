#!/usr/bin/env python3
"""maru v0.0013 — row-filtered opaque STORE-I8/CELL/OOP + SPONENTRY audit.
Baseline (maru_v0.0012 instruction rows starting with TAB):
lines=58534, instr_rows=48701, bitcast_rows=579, bitcast_oop_rows=324,
to_i8_rows=8, to_oop_rows=140, typed_i8_gep=8, typed_oop_gep=140,
identity_bitcast_rows=142, typed_store_i8_rows=5."""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IR = ROOT / "runtime/maru-socket.ll"
OUT = ROOT / "out/memory_store_lowering.json"
BASE = {"lines": 58534, "instr_rows": 48701, "bitcast_rows": 579,
        "bitcast_oop_rows": 324, "to_i8_rows": 8, "to_oop_rows": 140,
        "typed_i8_gep": 8, "typed_oop_gep": 140,
        "identity_bitcast_rows": 142, "typed_store_i8_rows": 5}


def main():
    lines = IR.read_text().splitlines()
    instr = [l for l in lines if l.startswith("\t")]
    def c(p): return sum(1 for l in instr if re.search(p, l))
    m = {
        "lines": len(lines), "instr_rows": len(instr),
        "bitcast_rows": c(r"bitcast"), "bitcast_oop_rows": c(r"bitcast %oop "),
        "to_i8_rows": c(r"to \[0 x i8\]\*"), "to_oop_rows": c(r"to \[0 x %oop\]\*"),
        "typed_i8_gep": c(r"getelementptr \[0 x i8\]"),
        "typed_oop_gep": c(r"getelementptr \[0 x %oop\]"),
        "identity_bitcast_rows": c(r"bitcast %oop %\S+ to %oop$"),
        "typed_store_i8_rows": c(r"store i8 .* i8\*"),
        "store_i8_opaque": c(r"store i8 .* %oop "),
        "store_oop_opaque": c(r"store %oop .* %oop "),
        "gep_i8_opaque": c(r"getelementptr i8, %oop"),
        "gep_oop_opaque": c(r"getelementptr %oop, %oop"),
    }
    s1 = (m["to_i8_rows"] == 0 and m["to_oop_rows"] == 0
          and m["typed_i8_gep"] == 0 and m["typed_oop_gep"] == 0
          and m["identity_bitcast_rows"] == 0)
    s2 = (m["store_i8_opaque"] >= 5 and m["store_oop_opaque"] > 100
          and m["gep_i8_opaque"] > 20 and m["gep_oop_opaque"] > 1800)
    bitcast_reduction = BASE["bitcast_rows"] - m["bitcast_rows"]
    line_reduction = BASE["lines"] - m["lines"]
    s3_prereg = (bitcast_reduction >= 300)
    line_ok = (line_reduction >= 140)
    structural = s1 and s2 and line_ok
    res = {"baseline": BASE, "metrics": m,
           "S1_typed_and_identity_rows_zero": s1,
           "S2_opaque_store_patterns": s2,
           "S3_prereg_bitcast_reduction_ge_300": s3_prereg,
           "S3_bitcast_reduction_observed": bitcast_reduction,
           "line_reduction_observed": line_reduction,
           "line_reduction_ge_140": line_ok,
           "structural_pass": structural}
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(res, indent=2))
    print("MEMSTORE-AUDIT lines=%d (base %d) instr_rows=%d bitcast_rows=%d (base %d) bitcast_oop=%d to_i8=%d to_oop=%d ident_bitcast=%d typed_i8_gep=%d typed_oop_gep=%d store_i8_t=%d store_i8_o=%d store_oop_o=%d" % (
        m["lines"], BASE["lines"], m["instr_rows"], m["bitcast_rows"], BASE["bitcast_rows"],
        m["bitcast_oop_rows"], m["to_i8_rows"], m["to_oop_rows"], m["identity_bitcast_rows"],
        m["typed_i8_gep"], m["typed_oop_gep"], m["typed_store_i8_rows"],
        m["store_i8_opaque"], m["store_oop_opaque"]))
    print("MEMSTORE-AUDIT S1=%s S2=%s line_reduction_ge_140=%s S3_PREREG_GE300=%s observed_bitcast_reduction=%d" % (
        s1, s2, line_ok, s3_prereg, bitcast_reduction))
    print("MEMSTORE-AUDIT", "STRUCTURAL PASS" if structural else "FAIL")
    if not structural:
        sys.exit(1)


if __name__ == "__main__":
    main()
