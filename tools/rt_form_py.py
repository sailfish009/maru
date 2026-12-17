#!/usr/bin/env python3
"""dlm 0.0530 — 대조군: Python 에서 '런타임 special form 합성'을 흉내내는 최소 구현.
CPython 자체 평가기에는 새 폼을 등록할 수 없으므로, ast.NodeTransformer 로
별도 소스 조각을 변환 -> compile -> exec 해야 한다 (전역 코드에는 적용 불가)."""
import ast, copy, json

SPECIAL = ("twice", "quad", "rf_or", "rf_bind", "cell_000", "cell_001")

class RF(ast.NodeTransformer):
    def __call__(self, *a, **k):
        return super().__call__(*a, **k)

    def visit_Call(self, node):
        self.generic_visit(node)
        if isinstance(node.func, ast.Name) and node.func.id in SPECIAL:
            name = node.func.id
            a = node.args
            if name == "twice":
                x = copy.deepcopy(a[0])
                return ast.copy_location(ast.BinOp(x, ast.Add(), copy.deepcopy(a[0])), node)
            if name == "quad":
                x = copy.deepcopy(a[0])
                t = ast.BinOp(copy.deepcopy(x), ast.Add(), copy.deepcopy(x))
                return ast.copy_location(ast.BinOp(t, ast.Add(), ast.BinOp(copy.deepcopy(x), ast.Add(), copy.deepcopy(x))), node)
            if name == "rf_or":
                return ast.copy_location(ast.BoolOp(ast.Or(), [a[0], a[1]]), node)
            if name == "rf_bind":
                v, val, body = a
                if not isinstance(v, ast.Name):
                    raise SyntaxError("rf_bind: first arg must be a name")
                lam = ast.Lambda(args=ast.arguments(posonlyargs=[], args=[ast.arg(arg=v.id)], kwonlyargs=[], kw_defaults=[], defaults=[]), body=body)
                return ast.copy_location(ast.Call(lam, [val], []), node)
            if name == "cell_000":
                return ast.copy_location(ast.BinOp(a[0], ast.Add(), ast.Constant(1)), node)
            if name == "cell_001":
                return ast.copy_location(ast.BinOp(a[0], ast.Add(), copy.deepcopy(a[0])), node)
        return node

def run_forms(src, env=None):
    env = {} if env is None else env
    tree = RF().visit(ast.parse(src))
    ast.fix_missing_locations(tree)
    exec(compile(tree, "<rf>", "exec"), env)
    return env

SRC = """
ctr = 0
def bump():
    global ctr
    ctr += 1
    return ctr
r2 = twice(21)
r4 = quad(5)
r6 = rf_or(True, bump())
r7 = ctr
r8 = rf_or(False, bump())
r10 = rf_bind(z, 7, z + 1)
r11 = rf_bind(w, twice(4), quad(w))
r14 = [cell_000(21), cell_001(21)]
"""
env = run_forms(SRC)
print("PY-2", env["r2"])
print("PY-4", env["r4"])
print("PY-6", str(env["r6"]).lower())
print("PY-7", env["r7"])
print("PY-8", env["r8"])
print("PY-10", env["r10"])
print("PY-11", env["r11"])
print("PY-14", "(%d %d)" % tuple(env["r14"]))
