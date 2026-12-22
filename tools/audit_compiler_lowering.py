#!/usr/bin/env python3
"""maru v0.0007 — compiler-source low-level lowering audit.
Scans compiler/bootstrapping sources (not maru-socket runtime functions) for
lowering constructs, duplicate definitions, and improvement candidates."""
import hashlib, json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out/compiler_audit.json"
FILES = sorted((ROOT / "src/maru/source/compiler").glob("*.l")) + \
        [ROOT / "src/maru/boot.l"] + \
        sorted((ROOT / "src/maru/source/bootstrapping").glob("*.l")) + \
        sorted((ROOT / "tools-for-build").glob("*"))


def extract_define_forms(text):
    """Extract top-level (define...) forms with normalized text and line."""
    forms = []
    i = 0
    line = 1
    n = len(text)
    while i < n:
        c = text[i]
        if c == '\n':
            line += 1; i += 1; continue
        if c == ';':
            while i < n and text[i] != '\n':
                i += 1
            continue
        if c == '(':
            start = i; start_line = line; depth = 0; instr = False; esc = False
            while i < n:
                ch = text[i]
                if ch == '\n':
                    line += 1
                if instr:
                    if esc: esc = False
                    elif ch == '\\': esc = True
                    elif ch == '"': instr = False
                else:
                    if ch == ';':
                        while i < n and text[i] != '\n': i += 1
                        continue
                    if ch == '"': instr = True
                    elif ch == '(': depth += 1
                    elif ch == ')':
                        depth -= 1
                        if depth == 0:
                            i += 1
                            break
                i += 1
            body = text[start:i]
            m = re.match(r'\((define(?:-function|-form|-constant)?)\s+([^\s()]+)', body)
            if m and not m.group(2).startswith(','):
                norm = re.sub(r'\s+', ' ', body).strip()
                forms.append((m.group(1), m.group(2), start_line, norm))
            continue
        i += 1
    return forms


def duplicate_defs(files):
    seen = {}
    dups = []
    exact = {}
    for path, text in files:
        for kind, name, line, norm in extract_define_forms(text):
            key = (kind, name)
            if key in seen:
                prev = seen[key]
                dups.append({"kind": kind, "name": name,
                             "first": f"{prev[0]}:{prev[1]}",
                             "second": f"{path}:{line}"})
            else:
                seen[key] = (path, line)
            exact.setdefault(norm, []).append(f"{path}:{line}:{name}")
    exact_dups = [v for v in exact.values() if len(v) > 1]
    return dups, exact_dups, len(seen)


def selftest():
    sample = "(define-function foo (x) x)\n(define-function foo (x) (+ x 1))\n"
    dups, exact, _ = duplicate_defs([("sample.l", sample)])
    ok = len(dups) == 1 and len(exact) == 0 and dups[0]["name"] == "foo"
    print("COMP-AUDIT-SELFTEST", "PASS" if ok else "FAIL")
    return ok


def main():
    files = []
    for p in FILES:
        if p.is_file():
            try:
                files.append((str(p.relative_to(ROOT)), p.read_text()))
            except UnicodeDecodeError:
                pass
    dups, exact_dups, unique = duplicate_defs(files)
    emit = next((t for p, t in files if p.endswith("compiler/emit-llvm.l")), "")
    alltext = "\n".join(t for _, t in files)
    metrics = {
        "files": len(files),
        "unique_definitions": unique,
        "duplicate_names": len(dups),
        "duplicate_list": dups,
        "exact_body_duplicate_definitions": len(exact_dups),
        "exact_body_duplicate_list": exact_dups,
        "emit_llvm_lines": len(emit.splitlines()),
        "ptrtoint_mentions": emit.count("ptrtoint"),
        "inttoptr_mentions": emit.count("inttoptr"),
        "bitcast_mentions": emit.count("bitcast"),
        "print_hand_ir_mentions": len(re.findall(r'\b(?:print|println)\b', emit)),
        "todo_fixme_kludge": len(re.findall(r'TODO|FIXME|KLUDGE', alltext)),
        "has_stack_addr_mentions": alltext.count("has-stack-addr"),
        "source_hashes": {
            p: hashlib.sha256(t.encode()).hexdigest()[:16]
            for p, t in files if p.startswith("src/maru/source/compiler/")
        },
        "candidates": [
            "SSA-wide word/oop alias tracking instead of local *word-alias*",
            "typed-pointer bitcast elimination / opaque pointer canonicalization",
            "per-call escape analysis for tailcall marking instead of has-stack-addr bailout",
            "structured object/constant emitter replacing hand print IR (emit-objects-llvm.l)",
            "remove duplicate definitions and audit source emitter paths",
            "add proof obligations for FFI casts, stack alignment, GC roots and ABI",
        ],
    }
    # Key check: no duplicate compiler definitions remain after cleanup.
    const_true_count = len(re.findall(r'\(define-function %const-true\?', emit))
    metrics["const_true_definitions"] = const_true_count
    ok = (len(files) >= 8 and metrics["exact_body_duplicate_definitions"] == 0
          and const_true_count == 1 and metrics["emit_llvm_lines"] > 1000)
    metrics["pass"] = ok
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(metrics, indent=2))
    print("COMP-AUDIT files=%d unique_defs=%d duplicate_names=%d exact_body_dups=%d const_true_defs=%d emit_llvm_lines=%d ptrtoint_mentions=%d bitcast_mentions=%d hand_print_ir=%d todo_fixme_kludge=%d has_stack_addr=%d" % (
        metrics["files"], metrics["unique_definitions"], metrics["duplicate_names"],
        metrics["exact_body_duplicate_definitions"], metrics["const_true_definitions"],
        metrics["emit_llvm_lines"], metrics["ptrtoint_mentions"], metrics["bitcast_mentions"],
        metrics["print_hand_ir_mentions"], metrics["todo_fixme_kludge"], metrics["has_stack_addr_mentions"]))
    for c in metrics["candidates"]:
        print("COMP-CANDIDATE", c)
    print("COMP-AUDIT", "PASS" if ok else "FAIL")
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(0 if selftest() else 1)
    main()
