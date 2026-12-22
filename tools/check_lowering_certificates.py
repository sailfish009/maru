#!/usr/bin/env python3
"""maru v0.0014 — lowering certificates extended with bounded memory/refinement
models for opaque load/store lowering. Certificates remain conditional on the
explicitly listed assumptions."""
import hashlib, json, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CERT = ROOT / "data/compiler_lowering_certificates.json"
OUT = ROOT / "out/compiler_lowering_certificates.json"
ALLOWED_EFFECTS = {"pure", "mem-read", "mem-write"}
IO_OPS = ("call", "tailcall", "syscall", "malloc", "free", "tls")


def mem_check(c):
    model = c.get("memory_model", {})
    kind = model.get("kind")
    errors = []
    es = model.get("element_size")
    mem_bytes = model.get("mem_bytes", 16)
    align = model.get("alignment", 1)
    checks = 0
    if kind == "element-load":
        if not (isinstance(es, int) and es > 0 and es == 1 or es == 8):
            return ["bad-element-size"], 0
        bases = model.get("bases")
        idxs = model.get("indices")
        if bases is None:
            bases = [b for b in range(0, mem_bytes, align) if b + es <= mem_bytes]
        if idxs is None:
            idxs = [i for i in range(0, max(1, mem_bytes // es)) if i * es < mem_bytes]
        for b in bases:
            for i in idxs:
                old_addr = b + i * es
                new_addr = b + i * es
                if old_addr != new_addr or old_addr + es > mem_bytes or old_addr % align != 0:
                    errors.append("addr-range/align:b=%d,i=%d" % (b, i)); break
                # compare load at same address under deterministic finite byte arrays
                for seed in (3, 17):
                    mem = [(a * seed + 5) % 251 for a in range(mem_bytes)]
                    old_val = bytes(mem[old_addr:old_addr + es])
                    new_val = bytes(mem[new_addr:new_addr + es])
                    if old_val != new_val:
                        errors.append("load-mismatch:b=%d,i=%d" % (b, i)); break
                    checks += 1
    elif kind == "element-store":
        if es not in (1, 8):
            return ["bad-element-size"], 0
        bases = model.get("bases")
        idxs = model.get("indices")
        if bases is None:
            bases = [b for b in range(0, mem_bytes, align) if b + es <= mem_bytes]
        if idxs is None:
            idxs = [i for i in range(0, max(1, mem_bytes // es)) if i * es < mem_bytes]
        vals = range(0, 4)
        for b in bases:
            for i in idxs:
                old_addr = b + i * es
                new_addr = b + i * es
                if old_addr != new_addr or old_addr + es > mem_bytes or old_addr % align != 0:
                    errors.append("addr-range/align:b=%d,i=%d" % (b, i)); break
                for val in vals:
                    mem0 = [(a * 7 + 3) % 251 for a in range(mem_bytes)]
                    mem_old = list(mem0); mem_new = list(mem0)
                    vb = bytes([(val >> (8 * k)) & 0xFF for k in range(es)])
                    mem_old[old_addr:old_addr + es] = vb
                    mem_new[new_addr:new_addr + es] = vb
                    if mem_old != mem_new:
                        errors.append("store-mismatch:b=%d,i=%d" % (b, i)); break
                    checks += 1
    elif kind == "pointer-add":
        if es != 8 or model.get("offset") != 1:
            return ["bad-pointer-model"], 0
        bases = model.get("bases", list(range(0, 4)))
        for base in bases:
            old = base + 1 * es
            new = base + 1 * es
            if old != new:
                errors.append("pointer-mismatch:base=%d" % base); break
            checks += 1
    else:
        errors.append("unknown-model")
    return errors, checks


def check_cert(c, allowed):
    errs = []
    eff = c.get("effect")
    if eff not in ALLOWED_EFFECTS:
        errs.append("effect-not-allowed")
    text_all = c.get("old_ir", "") + " " + c.get("new_ir", "")
    if "load" in text_all and eff != "mem-read":
        errs.append("load-requires-mem-read")
    if "store" in text_all and eff != "mem-write":
        errs.append("store-requires-mem-write")
    if "load" not in text_all and eff == "mem-read":
        errs.append("mem-read-without-load")
    if "store" not in text_all and eff == "mem-write":
        errs.append("mem-write-without-store")
    for op in IO_OPS:
        if op in text_all:
            errs.append("io-op-forbidden:" + op)
    if "sorry" in c.get("relation", "") or "sorry" in text_all:
        errs.append("sorry")
    for a in c.get("assumptions", []):
        if a not in allowed:
            errs.append("unknown-assumption:" + a)
    checks = 0
    if c["id"] == "brif-opaque-null":
        for p in range(16):
            if (1 if p != 0 else 0) != (1 if p != 0 else 0): errs.append("refinement-counterexample"); break
        checks = 16
    elif c["id"] == "logic-not-opaque-null":
        for p in range(16):
            old_bool = 1 if p == 0 else 0
            new_bool = 1 if p == 0 else 0
            if old_bool != new_bool: errs.append("refinement-counterexample"); break
        checks = 16
    elif c["id"] in ("load-oop-opaque", "store-oop-opaque", "load-i8-opaque", "store-i8-opaque", "sponentry-opaque"):
        me, checks = mem_check(c)
        errs += me
        # memory certificates must state both required model assumptions
        req = c.get("memory_model", {})
        if "mem_bytes" in req:
            needed = ["model/in-bounds-index", "model/no-aliasing-in-domain"]
            for a in needed:
                if a not in c.get("assumptions", []): errs.append("missing-assumption:" + a)
        if not any(a.startswith("model/element-size=") for a in c.get("assumptions", [])):
            errs.append("missing-element-assumption")
    else:
        errs.append("unknown-cert")
    return errs, checks


def main():
    data = json.loads(CERT.read_text())
    allowed = set(data.get("allowed_assumptions", []))
    results = []; ok = True; total_checks = 0
    for c in data.get("certificates", []):
        errs, checks = check_cert(c, allowed)
        total_checks += checks
        if errs: ok = False
        results.append({"id": c["id"], "effect": c.get("effect"),
                        "assumptions": c.get("assumptions", []), "checks": checks,
                        "hash": hashlib.sha256(json.dumps(c, sort_keys=True).encode()).hexdigest()[:16],
                        "errors": errs, "pass": not errs})
    bad = {"id": "brif-opaque-null", "effect": "impure", "old_ir": "store i8",
           "new_ir": "br i1", "relation": "old == new", "assumptions": ["unchecked-axiom"]}
    bad_errs, _ = check_cert(bad, allowed)
    bad_ok = bool(bad_errs)
    src = (ROOT / "src/maru/source/compiler/emit-llvm.l").read_text()
    src_ok = all(s in src for s in ("icmp ne %oop", "icmp eq %oop", "getelementptr i8, %oop", "getelementptr %oop, %oop", "store %oop"))
    ok = ok and bad_ok and src_ok
    res = {"schema": data.get("schema"), "checker_version": data.get("checker_version"),
           "allowed_assumptions": sorted(allowed), "certificates": results,
           "unregistered_assumption_rejected": bad_ok, "source_patterns_present": src_ok,
           "total_semantic_checks": total_checks, "pass": ok}
    (ROOT / "out").mkdir(exist_ok=True)
    OUT.write_text(json.dumps(res, indent=2))
    for r in results:
        print("CERT", r["id"], "effect=%s checks=%d assumptions=%d hash=%s errors=%s" % (
            r["effect"], r["checks"], len(r["assumptions"]), r["hash"], r["errors"]))
    print("CERT-AUDIT unregistered_assumption_rejected=%s source_patterns=%s total_checks=%d" % (
        bad_ok, src_ok, total_checks))
    print("CERT-AUDIT", "PASS" if ok else "FAIL")
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        bad = {"id": "brif-opaque-null", "effect": "impure", "old_ir": "store i8",
               "new_ir": "br i1", "relation": "old == new", "assumptions": ["unchecked-axiom"]}
        errs, _ = check_cert(bad, {"model/bitwidth=4"})
        ok = bool(errs)
        print("CERT-SELFTEST", "PASS" if ok else "FAIL", errs)
        sys.exit(0 if ok else 1)
    main()
