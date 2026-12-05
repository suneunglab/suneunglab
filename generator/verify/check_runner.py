"""V-3 코드 검산(06 6절): 생성 결과의 문제별 `check` 식을 SymPy로 실행해 True인지 본다.
- 입력: 생성기 출력 YAML(subject 블록 1개 또는 목록). 생성기 전용 칸 `check`를 읽는다.
- 안전: 내장 함수를 막고(허용 목록만), 이름은 SymPy 수학 함수만 쓴다. import·속성 접근(__)·대입 금지.
- 출력: 문항별 {subject, num, result: 일치|불일치|오류|없음} JSON 줄. 식 내용은 출력하지 않는다.
사용: python -m generator.verify.check_runner 결과.yaml"""
import ast, json, sys
import sympy as sp
import yaml

ALLOWED = {k: getattr(sp, k) for k in (
    "Matrix", "Rational", "Integer", "Float", "sqrt", "pi", "E", "I", "oo", "symbols", "Symbol", "solve", "simplify",
    "expand", "factor", "Eq", "nsimplify", "sin", "cos", "tan", "log", "exp", "Abs", "zeros", "eye", "binomial",
    "factorial", "diff", "integrate", "limit", "summation", "Sum", "Poly", "gcd", "lcm", "floor", "ceiling", "N",
    "Interval", "solveset", "S", "linsolve", "nsolve", "Piecewise", "Min", "Max")}
ALLOWED.update({"abs": abs, "min": min, "max": max, "sum": sum, "len": len, "range": range, "round": round,
                "all": all, "any": any, "list": list, "tuple": tuple, "set": set, "True": True, "False": False})
BANNED = (ast.Import, ast.ImportFrom, ast.Assign, ast.AugAssign, ast.Delete, ast.Global, ast.Nonlocal,
          ast.With, ast.Try, ast.Raise, ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef, ast.While)


def safe_eval(expr):
    tree = ast.parse(expr.strip(), mode="eval")
    for node in ast.walk(tree):
        if isinstance(node, BANNED):
            raise ValueError("허용되지 않는 구문")
        if isinstance(node, ast.Attribute) and node.attr.startswith("_"):
            raise ValueError("밑줄 속성 접근 금지")
        if isinstance(node, ast.Name) and node.id.startswith("_"):
            raise ValueError("밑줄 이름 금지")
    return eval(compile(tree, "<check>", "eval"), {"__builtins__": {}}, dict(ALLOWED))


def run(blocks):
    out = []
    for b in blocks if isinstance(blocks, list) else [blocks]:
        for q in b.get("problems", []):
            chk = q.get("check")
            if not chk:
                res = "없음"
            else:
                exprs = chk if isinstance(chk, list) else [chk]
                try:
                    vals = [safe_eval(e) for e in exprs]
                    res = "일치" if all(bool(v) is True or v == sp.true for v in vals) else "불일치"
                except Exception:
                    res = "오류"
            out.append({"subject": b.get("subject"), "num": q.get("num"), "check": res})
    return out


def main(argv):
    data = yaml.safe_load(open(argv[0], encoding="utf-8"))
    rows = run(data)
    for r in rows:
        print(json.dumps(r, ensure_ascii=False))
    bad = [r for r in rows if r["check"] in ("불일치", "오류")]
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
