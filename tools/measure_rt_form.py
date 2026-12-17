#!/usr/bin/env python3
"""dlm 0.0530 — 런타임 special-form 합성: Maru vs Python(AST 변환) 대조 측정."""
import os, re, subprocess, sys

root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(root)
files = [l.strip() for l in open("channel.lst") if l.strip()] + ["tests/support.l"]
p = subprocess.run(["./runtime/maru-socket"] + files + ["tests/exp_rt_form.l"],
                   capture_output=True, text=True, timeout=60)
out = (p.stdout or "") + (p.stderr or "")
rf = {m.group(1): m.group(2) for m in re.finditer(r"@@(RF-\d+) (.*?)@@", out)}
py = subprocess.run([sys.executable, "tools/rt_form_py.py"], capture_output=True, text=True, timeout=30)
pyt = {}
for line in py.stdout.splitlines():
    parts = line.split(None, 1)
    if len(parts) == 2:
        pyt[parts[0]] = parts[1].strip()
ok = True
def chk(c, m):
    global ok
    if not c:
        ok = False; print("FAIL:", m)
if p.returncode != 0 or py.returncode != 0:
    ok = False; print("FAIL: exit", p.returncode, py.returncode); print(out); print(py.stderr)
for k in [2, 4, 6, 7, 8, 10, 11, 14]:
    a = rf.get(f"RF-{k}")
    b = pyt.get(f"PY-{k}")
    chk(a == b, f"RF-{k}={a!r} vs PY-{k}={b!r}")
chk(rf.get("RF-2") == "42" and rf.get("RF-4") == "20", "basic forms")
chk(rf.get("RF-6") == "true" and rf.get("RF-7") == "0" and rf.get("RF-8") == "1",
    "short-circuit: arg not evaluated (ctr 0 then 1)")
chk(rf.get("RF-11") == "32", "composition of runtime forms")
chk(rf.get("RF-14") == "(22 42)", "cell-grown forms")

def code_metrics(path, py=False):
    lines = open(path).read().split("\n")
    code = []
    for l in lines:
        l2 = l.split(";;")[0]
        if py:
            l2 = l2.split("#")[0]
        l2 = l2.rstrip()
        if l2.strip():
            code.append(l2)
    txt = "\n".join(code)
    return len(code), len(txt)

ml, mc = code_metrics("tests/exp_rt_form.l")
pl, pc = code_metrics("tools/rt_form_py.py", py=True)
print("RT-FORM-CODE maru lines=%d chars=%d | python lines=%d chars=%d" % (ml, mc, pl, pc))
print("RT-FORM-MECH maru=define-form+eval(populate live env) python=ast.parse+NodeTransformer+compile+exec(snippet only)")
if ok:
    print("RT-FORM PASS (동치 8/8: 42,20,true,ctr0/1,8,32,22/42; 단락 평가로 함수와 차별)")
else:
    print("RT-FORM FAIL"); sys.exit(1)
