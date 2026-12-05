"""V-5 문장 중복 검사(06 6-1, 결정 21·V2): 생성 결과 글과 비공개 원문(교과서 OCR·기출 텍스트)의 겹침을 잰다.
기준: 연속 8어절 이상 **또는** 공백 뺀 30자 이상 겹치면 걸림(→ 검수 대기). 정형 발문(phrases.yaml)은 먼저 지운다(F10).
- 원문은 실행할 때 파일 경로로만 받는다(비공개 환경). 이 도구·저장소에 원문을 두지 않는다.
- 출력: 필드별 최대 겹침 어절 수·글자 수와 판정만. **겹친 글자 자체는 어디에도 출력·저장하지 않는다.**
사용: python -m generator.verify.overlap 결과.yaml 원문1.txt [원문2.txt …]"""
import json, os, re, sys
import yaml

WORDS, CHARS = 8, 30
HERE = os.path.dirname(__file__)


def phrases(subject=None):
    p = yaml.safe_load(open(os.path.join(HERE, "phrases.yaml"), encoding="utf-8"))
    out = list(p.get("common", [])) + list(p.get(subject or "", []) if subject else [])
    return sorted(out, key=len, reverse=True)


def clean(text, ph):
    t = re.sub(r"\$[^$]*\$", " ", text or "")          # 수식(KaTeX)은 빼고 잰다
    for x in ph:
        t = t.replace(x, " ")
    return re.sub(r"\s+", " ", t).strip()


def words(t):
    return re.findall(r"[^\s]+", t)


def max_word_run(a, b_index, n_max=60):
    """a 어절 목록에서 b에 연속으로 있는 가장 긴 어절 수(n-gram 집합 이용)."""
    best = 0
    for n in range(1, n_max + 1):
        grams = b_index.get(n)
        if grams is None:
            break
        if any(tuple(a[i:i + n]) in grams for i in range(len(a) - n + 1)):
            best = n
        else:
            break
    return best


def index_words(ref_words, n_max=60):
    return {n: {tuple(ref_words[i:i + n]) for i in range(len(ref_words) - n + 1)} for n in range(1, n_max + 1)}


def max_char_run(a, b):
    """공백 뺀 문자열 a, b의 가장 긴 공통 부분 문자열 길이(이분 탐색 + 해시 집합)."""
    lo, hi = 0, min(len(a), len(b))
    while lo < hi:
        mid = (lo + hi + 1) // 2
        s = {b[i:i + mid] for i in range(len(b) - mid + 1)}
        if any(a[i:i + mid] in s for i in range(len(a) - mid + 1)):
            lo = mid
        else:
            hi = mid - 1
    return lo


def texts(block):
    c = block.get("concept", {})
    yield "concept", " ".join(str(c.get(k, "")) for k in ("summary", "definition", "principle")) + " " + " ".join(map(str, c.get("examples", []) + c.get("pitfalls", [])))
    if block.get("passage"):
        yield "passage", block["passage"]
    for q in block.get("problems", []):
        yield f"problem-{q.get('num')}", " ".join([str(q.get("passage", "")), str(q.get("stem", "")), " ".join(map(str, q.get("choices", []) or [])), str(q.get("explanation", ""))])


def measure(blocks, refs):
    ref_w = words(re.sub(r"\s+", " ", " ".join(refs)))
    ref_c = re.sub(r"\s+", "", " ".join(refs))
    widx = index_words(ref_w)
    out = []
    for b in blocks if isinstance(blocks, list) else [blocks]:
        ph = phrases(b.get("subject"))
        for field, t in texts(b):
            t = clean(t, ph)
            w = max_word_run(words(t), widx)
            ch = max_char_run(re.sub(r"\s+", "", t), ref_c)
            out.append({"subject": b.get("subject"), "field": field, "max_overlap_words": w, "max_overlap_chars": ch,
                        "overlap_check": "보류" if (w >= WORDS or ch >= CHARS) else "통과"})
    return out


def main(argv):
    blocks = yaml.safe_load(open(argv[0], encoding="utf-8"))
    refs = [open(p, encoding="utf-8").read() for p in argv[1:]]
    rows = measure(blocks, refs)
    for r in rows:
        print(json.dumps(r, ensure_ascii=False))
    return 1 if any(r["overlap_check"] == "보류" for r in rows) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
