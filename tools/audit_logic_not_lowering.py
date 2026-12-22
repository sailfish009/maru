#!/usr/bin/env python3
"""maru v0.0010 — LOGIC-NOT opaque-pointer lowering proof/A-B audit.
Baseline (maru_v0.0009 runtime/maru-socket.ll): lines=60121,
ptrtoint_oop=6218, old_logic_not_patterns=57."""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IR = ROOT / "runtime/maru-socket.ll"
OUT = ROOT / "out/logic_not_lowering.json"
BASE = {"lines": 60121, "ptrtoint_oop": 6218, "old_patterns": 57}


def main():
    text = IR.read_text()
    lines = text.splitlines()
    ptr = len(re.findall(r"ptrtoint %oop", text))
    old = new = 0
    for i in range(3, len(lines)):
        a, b, c, d = lines[i-3:i+1]
        ma = re.search(r"(%[A-Za-z0-9_.-]+) = ptrtoint %oop (%[A-Za-z0-9_.-]+) to %word", a)
        mb = re.search(r"(%[A-Za-z0-9_.-]+) = icmp eq %word (%[A-Za-z0-9_.-]+), 0", b)
        mc = re.search(r"(%[A-Za-z0-9_.-]+) = zext i1 (%[A-Za-z0-9_.-]+) to %word", c)
        md = re.search(r"(%[A-Za-z0-9_.-]+) = inttoptr %word (%[A-Za-z0-9_.-]+) to %oop", d)
        if (ma and mb and mc and md and ma.group(1) == mb.group(2)
                and mb.group(1) == mc.group(2) and mc.group(1) == md.group(2)):
            old += 1
    valid_new = 0
    for i in range(2, len(lines)):
        a, b, c = lines[i-2:i+1]
        ma = re.search(r"(%[A-Za-z0-9_.-]+) = icmp eq %oop (%[A-Za-z0-9_.-]+), null", a)
        mb = re.search(r"(%[A-Za-z0-9_.-]+) = zext i1 (%[A-Za-z0-9_.-]+) to %word", b)
        mc = re.search(r"(%[A-Za-z0-9_.-]+) = inttoptr %word (%[A-Za-z0-9_.-]+) to %oop", c)
        if ma:
            new += 1
            if mb and mc and ma.group(1) == mb.group(2) and mb.group(1) == mc.group(2):
                valid_new += 1
    ok = (old == 0 and valid_new >= 50 and new == valid_new
          and ptr <= BASE["ptrtoint_oop"] - 50
          and len(lines) <= BASE["lines"] - 50)
    res = {"baseline": BASE, "lines": len(lines), "ptrtoint_oop": ptr,
           "old_patterns": old, "new_patterns": new, "valid_new_patterns": valid_new,
           "pass": ok}
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(res, indent=2))
    print("LOGIC-NOT-AUDIT lines=%d (base %d) ptrtoint_oop=%d (base %d) old=%d new=%d valid_new=%d" % (
        len(lines), BASE["lines"], ptr, BASE["ptrtoint_oop"], old, new, valid_new))
    print("LOGIC-NOT-STRUCTURAL old=%d valid_new_ge_50=%s new_eq_valid=%s" % (
        old, "true" if valid_new >= 50 else "false", "true" if new == valid_new else "false"))
    print("LOGIC-NOT-AUDIT", "PASS" if ok else "FAIL")
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
