"""V-2 분리 검증·V-8 행동 영역 판정(06 6절)을 위한 도구.
1) make: 생성 결과에서 정답·해설·행동 영역·출제 의도·check·facts·self_check를 지운 '문제만' 파일을 만든다
   → 검증 세션(생성 내용을 보지 않은 별도 세션)이 이 파일만 보고 풀이·행동 영역을 적는다(answers.yaml).
2) compare: 생성 정답·행동 영역과 검증 세션 답을 비교해 문항별 V-2(일치/불일치)·V-8(일치/검증값으로 수정) 결과를 낸다.
   V-8이 다르면 검증값으로 태그를 고친다(보류하지 않음, 06 6절). 출력은 번호·판정만.
사용: python -m generator.verify.blind make 결과.yaml 문제만.yaml
      python -m generator.verify.blind compare 결과.yaml answers.yaml [고친결과.yaml]
answers.yaml 형식: [{subject: math, num: 1, answer: ③, behavior: calc}, …]"""
import copy, json, sys
import yaml

HIDE = ("answer", "explanation", "behavior", "intent", "check", "facts", "points")


def make(blocks):
    out = []
    for b in blocks if isinstance(blocks, list) else [blocks]:
        nb = {"subject": b.get("subject"), "passage": b.get("passage", ""), "problems": []}
        for q in b.get("problems", []):
            nb["problems"].append({k: v for k, v in q.items() if k not in HIDE and k not in ("figure_svg",)} | ({"figure_svg": q["figure_svg"]} if q.get("figure_svg") else {}))
        out.append(nb)
    return out


def norm(a):
    s = str(a).strip()
    return s.lstrip("0") or "0" if s.isdigit() else s


def compare(blocks, answers):
    blocks = copy.deepcopy(blocks if isinstance(blocks, list) else [blocks])
    key = {(a["subject"], a["num"]): a for a in answers}
    rows = []
    for b in blocks:
        for q in b.get("problems", []):
            a = key.get((b.get("subject"), q.get("num")))
            if not a:
                rows.append({"subject": b.get("subject"), "num": q.get("num"), "v2": "검증 답 없음", "v8": "-"}); continue
            v2 = "일치" if norm(a.get("answer")) == norm(q.get("answer")) else "불일치"
            if a.get("behavior") and a["behavior"] != q.get("behavior"):
                v8 = f"수정 {q.get('behavior')}→{a['behavior']}"; q["behavior"] = a["behavior"]
            else:
                v8 = "일치"
            rows.append({"subject": b.get("subject"), "num": q.get("num"), "v2": v2, "v8": v8})
    return rows, blocks


def main(argv):
    cmd = argv[0]
    blocks = yaml.safe_load(open(argv[1], encoding="utf-8"))
    if cmd == "make":
        yaml.safe_dump(make(blocks), open(argv[2], "w", encoding="utf-8"), allow_unicode=True, sort_keys=False)
        print(f"blind: 문제만 파일 작성 {sum(len(b['problems']) for b in make(blocks))}문항"); return 0
    rows, fixed = compare(blocks, yaml.safe_load(open(argv[2], encoding="utf-8")))
    for r in rows:
        print(json.dumps(r, ensure_ascii=False))
    if len(argv) > 3:
        yaml.safe_dump(fixed, open(argv[3], "w", encoding="utf-8"), allow_unicode=True, sort_keys=False)
    return 1 if any(r["v2"] != "일치" for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
