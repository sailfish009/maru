#!/usr/bin/env python3
"""Row-filtered opaque-pointer + literal word-alias audit (v0.0016)."""
import json, re, sys
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
IR = ROOT / "runtime/maru-socket.ll"
BASE_PATH = ROOT / "out/addr_call_baseline_v0015.json"


def measure(path):
    text = path.read_text()
    lines = text.splitlines()
    instr = [l for l in lines if l.startswith("\t")]
    def c(pat):
        return sum(1 for l in instr if re.search(pat, l))
    # roundtrip scan per function: inttoptr %oop -> ptrtoint %oop to %word
    rt = Counter()
    intops = {}
    for l in lines:
        if l.startswith("define "):
            intops = {}
        if not l.startswith("\t"):
            continue
        m = re.search(r'(%[^\s=]+)\s*=\s*inttoptr\s+(\S+)\s+(.+?)\s+to\s+%oop', l)
        if m:
            intops[m.group(1)] = (m.group(2), m.group(3).strip())
        m2 = re.search(r'(%[^\s=]+)\s*=\s*ptrtoint\s+%oop\s+(%[^\s]+)\s+to\s+%word\b', l)
        if m2 and m2.group(2) in intops:
            ty, src = intops[m2.group(2)]
            if ty == "%word" and re.match(r"^-?[0-9]+$", src):
                rt["word_const"] += 1
            elif ty == "%word":
                rt["word_reg"] += 1
            elif ty in ("i1", "i8"):
                rt[ty] += 1
            else:
                rt["other"] += 1
    return {
        "lines": len(lines),
        "instr_rows": len(instr),
        "bitcast_rows": c(r"bitcast"),
        "bitcast_oop_ptr_rows": c(r"bitcast %oop\*"),
        "indirect_call_bitcast_rows": c(r"bitcast %oop \S+ to %oop \(.*\)\*"),
        "indirect_call_single_param_rows": c(r"bitcast %oop \S+ to %oop \(%oop\)\*"),
        "indirect_call_opaque_rows": c(r"call %oop %\S+\("),
        "gep_oop_opaque_rows": c(r"getelementptr %oop, %oop "),
        "typed_gep_oop_rows": c(r"getelementptr %oop, %oop\*"),
        "ptrtoint_rows": c(r"ptrtoint"),
        "ptrtoint_oop_fulltext": len(re.findall(r"ptrtoint %oop", text)),
        "store_oop_opaque_rows": c(r"store %oop .*%oop "),
        "roundtrip_total": sum(rt.values()),
        "word_const_roundtrips": rt["word_const"],
        "word_reg_roundtrips": rt["word_reg"],
        "i1_roundtrips": rt["i1"],
        "i8_roundtrips": rt["i8"],
        "roundtrip_other": rt["other"],
    }


def main():
    cur = measure(IR)
    base = json.loads(BASE_PATH.read_text())
    checks = {
        "bitcast_oop_ptr_removed": cur["bitcast_oop_ptr_rows"] == 0,
        "indirect_call_bitcast_removed": cur["indirect_call_bitcast_rows"] == 0,
        "indirect_call_single_param_removed": cur["indirect_call_single_param_rows"] == 0,
        "bitcast_rows_le_28": cur["bitcast_rows"] <= 28,
        "lines_upper_56000": cur["lines"] <= 56000,
        "ptrtoint_rows_upper_3000": cur["ptrtoint_rows"] <= 3000,
        "word_const_roundtrips_zero": cur["word_const_roundtrips"] == 0,
        "roundtrip_total_le_380": cur["roundtrip_total"] <= 380,
    }
    structural_pass = all(checks.values())
    out = {"baseline_v0015": base, "current": cur, "checks": checks,
           "prereg_miss": [k for k, v in checks.items() if not v],
           "structural_pass": structural_pass}
    (ROOT / "out/addr_call_lowering.json").write_text(json.dumps(out, indent=2))
    print("ADDR-CALL-CURRENT", json.dumps(cur, sort_keys=True))
    print("ADDR-CALL-CHECKS", json.dumps(checks, sort_keys=True))
    print("LITERAL-ALIAS word_const=%d ptrtoint_rows=%d lines=%d roundtrip_total=%d" % (
        cur["word_const_roundtrips"], cur["ptrtoint_rows"], cur["lines"], cur["roundtrip_total"]))
    if out["prereg_miss"]:
        print("PREREG-MISS", ",".join(out["prereg_miss"]))
    print("G-ADDR-CALL-LOWERING", "STRUCTURAL PASS" if structural_pass else "FAIL")
    if not structural_pass:
        sys.exit(1)


if __name__ == "__main__":
    main()
