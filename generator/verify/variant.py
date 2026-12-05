"""V-6 기출 변형 검사(06 6-2, B-22 방법 확정 2026-12-05): 숫자·이름만 바꾼 문제인지 '뼈대'를 비교한다.
- 뼈대: 숫자 → #, 수식($…$) → $, 따옴표 속 고유 표현 → "", 공백 정리. 생성 문항 뼈대와 기출 문항 뼈대의 유사도(difflib 비율).
- 기준: 유사도 0.80 이상이면 '구조 일치' → 검수 대기(06 7절). 0.60~0.80은 경고만(사람 검수 때 참고).
- 기출 문항 텍스트는 비공개 환경에서 파일로만 받는다(한 줄에 한 문항). 출력은 문항 번호·유사도·판정만.
사용: python -m generator.verify.variant 결과.yaml 기출문항.txt [...]"""
import difflib, json, re, sys
import yaml

HOLD, WARN = 0.80, 0.60


def skeleton(t):
    t = re.sub(r"\$[^$]*\$", "$", t or "")
    t = re.sub(r"[0-9０-９]+([.,][0-9]+)?", "#", t)
    t = re.sub(r"[‘'\"“][^‘'\"“”’]{1,20}[’'\"”]", '""', t)
    return re.sub(r"\s+", " ", t).strip()


def check(blocks, refs):
    rs = [skeleton(r) for r in refs if r.strip()]
    out = []
    for b in blocks if isinstance(blocks, list) else [blocks]:
        for q in b.get("problems", []):
            s = skeleton(" ".join([str(q.get("stem", "")), " ".join(map(str, q.get("choices", []) or []))]))
            best = max((difflib.SequenceMatcher(None, s, r).ratio() for r in rs), default=0.0)
            out.append({"subject": b.get("subject"), "num": q.get("num"), "similarity": round(best, 3),
                        "exam_variant": "의심" if best >= HOLD else ("경고" if best >= WARN else "아님")})
    return out


def main(argv):
    blocks = yaml.safe_load(open(argv[0], encoding="utf-8"))
    refs = [l for p in argv[1:] for l in open(p, encoding="utf-8").read().splitlines()]
    rows = check(blocks, refs)
    for r in rows:
        print(json.dumps(r, ensure_ascii=False))
    return 1 if any(r["exam_variant"] == "의심" for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
