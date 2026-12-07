"""선지 후처리(06 10-2절 F15·F19).
choices에는 번호 기호를 넣지 않는다. 생성 모델이 '① 본문'처럼 기호를 붙여 내면 기호만 지운다.
기호만 있는 선지(영어 어법 밑줄형 '①' 등)는 그대로 둔다. 출력은 고친 개수만."""
import re

MARK = re.compile(r"^\s*(?:[①②③④⑤]|\(?[1-5]\)|[1-5]\.)\s+(?=\S)")


def clean_choice(c):
    if not isinstance(c, str):
        return c, False
    s = c.strip()
    if s in "①②③④⑤" and len(s) == 1:
        return c, False                     # 기호만 있는 선지(밑줄형) — 그대로
    new = MARK.sub("", c, count=1)
    return new, new != c


def clean_block(block):
    """subject 블록 1개(생성 결과)의 모든 문제 choices를 고친다. 고친 개수를 돌려준다."""
    n = 0
    for q in block.get("problems", []):
        ch = q.get("choices")
        if isinstance(ch, list):
            out = []
            for c in ch:
                c2, changed = clean_choice(c); out.append(c2); n += changed
            q["choices"] = out
    return n
