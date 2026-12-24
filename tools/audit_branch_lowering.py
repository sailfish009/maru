#!/usr/bin/env python3
"""maru v0.0009 — BRIF opaque-pointer lowering proof/A-B audit.
Baseline (maru_v0.0008 runtime/maru-socket.ll): lines=62175, ptrtoint_oop=8273,
old branch triples=2054, null-pointer branch pairs=0."""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IR = ROOT / "runtime/maru-socket.ll"
OUT = ROOT / "out/branch_lowering.json"
BASELINE = {"lines": 62175, "ptrtoint_oop": 8273, "old_branch_triples": 2054}


def main():
    text = IR.read_text()
    lines = text.splitlines()
    ptr = len(re.findall(r"ptrtoint %oop", text))
    old = new = 0
    for i in range(2, len(lines)):
        if ("= ptrtoint %oop" in lines[i-2] and "= icmp ne %word" in lines[i-1]
                and lines[i].strip().startswith("br i1 ")):
            old += 1
        if ("= icmp ne %oop" in lines[i-1] and " null" in lines[i-1]
                and lines[i].strip().startswith("br i1 ")):
            new += 1
    # function-scoped i1 definition tracking for branch condition proof
    bad_cond = []
    branch_count = 0
    i1_defs = set()
    ptr_defs = set()
    for i, line in enumerate(lines):
        irline = re.sub(r'"(?:\\.|[^"\\])*"', '""', line)
        if line.startswith("define "):
            i1_defs = set()
            ptr_defs = set()
            continue
        m = re.match(r"\s*(%[A-Za-z0-9_.-]+)\s*=\s*(.*)", irline)
        if m:
            name, rest = m.group(1), m.group(2)
            if rest.startswith("ptrtoint "):
                ptr_defs.add(name)
            if (rest.startswith("icmp ")
                    or re.match(r"(?:and|or|xor|phi|select)\s+i1\b", rest)
                    or rest.startswith("load i1,")):
                i1_defs.add(name)
        bm = re.search(r"\bbr i1 (%[A-Za-z0-9_.-]+),", irline)
        if bm:
            branch_count += 1
            cond = bm.group(1)
            if cond not in i1_defs or cond in ptr_defs:
                bad_cond.append((i + 1, cond))
    direct = branch_count - new
    ok = (old == 0 and new >= 1000 and direct >= 400
          and ptr <= BASELINE["ptrtoint_oop"] - 2000
          and len(lines) < BASELINE["lines"] and len(bad_cond) == 0 and branch_count > 0)
    res = {
        "baseline": BASELINE,
        "lines": len(lines), "ptrtoint_oop": ptr,
        "old_branch_triples": old, "null_branch_pairs": new,
        "branch_count": branch_count, "direct_i1_branches": direct,
        "bad_branch_conditions": bad_cond[:10],
        "pass": ok,
    }
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(res, indent=2))
    print("BRIF-AUDIT lines=%d (base %d) ptrtoint_oop=%d (base %d) old_triples=%d null_pairs=%d branches=%d bad_conds=%d" % (
        res["lines"], BASELINE["lines"], ptr, BASELINE["ptrtoint_oop"], old, new, branch_count, len(bad_cond)))
    print("BRIF-STRUCTURAL old_triples=%d bad_conds=%d null_pairs_ge_1000=%s direct_ge_400=%s branches=%d" % (
        old, len(bad_cond), "true" if new >= 1000 else "false",
        "true" if direct >= 400 else "false", branch_count))
    print("BRIF-AUDIT", "PASS" if ok else "FAIL")
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    main()
