#!/usr/bin/env python3
"""maru v0.0008 — compiler lowering graph audit over compiler source.
Builds an instruction-emitter -> LLVM-opcode graph from emit-llvm.l and checks
structural obligations/candidates (not full LLVM semantics)."""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "out/compiler_lowering_graph.json"
EMIT = ROOT / "src/maru/source/compiler/emit-llvm.l"
SRC_FILES = sorted((ROOT / "src/maru/source/compiler").glob("*.l")) + [ROOT / "src/maru/boot.l"]

KNOWN_OPS = {
    "ret", "br", "phi", "icmp", "add", "sub", "mul", "sdiv", "and", "or", "xor",
    "shl", "ashr", "load", "store", "getelementptr", "alloca", "trunc", "zext",
    "sext", "bitcast", "ptrtoint", "inttoptr", "call", "declare", "define",
}


def extract_forms(text, head):
    forms = []; i = 0; line = 1; n = len(text)
    while i < n:
        c = text[i]
        if c == '\n':
            line += 1; i += 1; continue
        if c == ';':
            while i < n and text[i] != '\n': i += 1
            continue
        if c == '(':
            start = i; start_line = line; depth = 0; instr = False; esc = False
            while i < n:
                ch = text[i]
                if ch == '\n': line += 1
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
                            i += 1; break
                i += 1
            body = text[start:i]
            if re.match(r'\(' + re.escape(head) + r'\s', body):
                forms.append((start_line, body))
            continue
        i += 1
    return forms


def parse_instruction_form(line, body):
    m = re.match(r'\(define-instruction\s+([^\s()]+)\s+([^\s()]*)', body)
    if not m:
        return None
    name = m.group(1)
    # find first balanced (...) after name = reg spec (if present)
    pos = body.find(name) + len(name)
    regspec = ""
    j = pos
    while j < len(body) and body[j].isspace(): j += 1
    if j < len(body) and body[j] == '(':
        depth = 0
        k = j
        while k < len(body):
            if body[k] == '(': depth += 1
            elif body[k] == ')':
                depth -= 1
                if depth == 0:
                    regspec = body[j:k+1]; break
            k += 1
    literals = re.findall(r'"([^"]*)"', body)
    blob = " ".join(literals) + " " + body
    ops = []
    for op in sorted(KNOWN_OPS):
        if re.search(r'(?<![A-Za-z0-9_])' + re.escape(op) + r'(?![A-Za-z0-9_])', blob):
            ops.append(op)
    return {
        "name": name, "line": line, "regspec": regspec, "opcodes": ops,
        "risk_ptrtoint": len(re.findall(r'ptrtoint', blob)),
        "risk_inttoptr": len(re.findall(r'inttoptr', blob)),
        "risk_bitcast": len(re.findall(r'bitcast', blob)),
        "risk_typed_pointer": len(re.findall(r'to\s+\[[^\]]+\]\*|to\s+%[A-Za-z0-9_.-]+\*', blob)),
        "risk_printf_ir": len(re.findall(r'\b(?:print|println)\b', body)),
    }


def selftest():
    sample = '(define-instruction TEST (true 2 true) ((LOCAL) (println "\\t%r = ptrtoint %oop %x to %word")))\n'
    f = extract_forms(sample, "define-instruction")
    rec = parse_instruction_form(f[0][0], f[0][1]) if f else None
    ok = bool(rec and rec["name"] == "TEST" and "ptrtoint" in rec["opcodes"] and rec["risk_ptrtoint"] >= 1)
    print("COMP-LOWERING-SELFTEST", "PASS" if ok else "FAIL")
    return ok


def main():
    text = EMIT.read_text()
    forms = extract_forms(text, "define-instruction")
    emitters = []
    for line, body in forms:
        rec = parse_instruction_form(line, body)
        if rec:
            emitters.append(rec)
    # macro-generated instruction emitters (cmp/arithmetic forms in emit-llvm.l)
    for m in re.finditer(r'\(define-(cmp|arithmetic)-instruction\s+([^\s()]+)\s+"([^"]*)"\)', text):
        kind, name, op = m.groups()
        ops = ["icmp"] if kind == "cmp" else [op]
        emitters.append({
            "name": name, "line": text[:m.start()].count("\n") + 1,
            "regspec": "(macro-generated)", "opcodes": ops,
            "risk_ptrtoint": 0, "risk_inttoptr": 0, "risk_bitcast": 0,
            "risk_typed_pointer": 0, "risk_printf_ir": 0,
        })
    # top-level definitions/calls in compiler files
    defs = {}
    for p in SRC_FILES:
        s = p.read_text()
        for m in re.finditer(r'\((define(?:-function|-form|-constant)?)\s+([^\s()]+)', s):
            name = m.group(2).rstrip(')')
            if not name.startswith(','):
                defs.setdefault(name, []).append(f"{p.relative_to(ROOT)}:{s[:m.start()].count(chr(10))+1}")
    alltext = "\n".join(p.read_text() for p in SRC_FILES)
    dead = sorted(n for n in defs if len(re.findall(r'(?<![A-Za-z0-9_.-])' + re.escape(n) + r'(?![A-Za-z0-9_.-])', alltext)) <= 1)
    unknown_ops = []
    nodes = []; edges = []
    for e in emitters:
        nodes.append(e["name"])
        for op in e["opcodes"]:
            if op not in KNOWN_OPS:
                unknown_ops.append((e["name"], op))
            edges.append([e["name"], "opcode:" + op])
    names = [e["name"] for e in emitters]
    duplicates = sorted({x for x in names if names.count(x) > 1})
    risky = [e["name"] for e in emitters if e["risk_typed_pointer"] or e["risk_bitcast"] or e["risk_ptrtoint"]]
    graph = {
        "emitters": emitters, "nodes": nodes, "edges": edges,
        "emitter_count": len(emitters), "unique_emitters": len(set(names)),
        "duplicate_emitter_names": duplicates, "unknown_opcodes": unknown_ops,
        "risky_emitters": risky, "dead_definition_candidates": dead,
        "definition_counts": {k: len(v) for k, v in defs.items()},
    }
    ok = (len(emitters) > 0 and len(edges) > 0 and not unknown_ops
          and len(set(names)) > 0)
    graph["pass"] = ok
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(graph, indent=2))
    print("COMP-LOWERING emitters=%d unique=%d edges=%d duplicate_names=%s unknown_ops=%s risky=%s dead_candidates=%s" % (
        len(emitters), len(set(names)), len(edges), duplicates, unknown_ops, risky, dead))
    print("COMP-LOWERING", "PASS" if ok else "FAIL")
    if not ok:
        sys.exit(1)


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        sys.exit(0 if selftest() else 1)
    main()
