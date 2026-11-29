"""진단 도구(72행 교육청 어댑터 앞당김): 후보 출처 yaml을 한 번씩 읽어 추출 결과 요약만 출력한다.
저장·커밋하지 않는다(robots·5초 간격 준수). 사용: python crawler/tools/probe_sources.py 후보.yaml"""
import os, sys, time
import yaml
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from core import net, adapter, extract
import adapters  # noqa: F401

KW = yaml.safe_load(open(os.path.join(os.path.dirname(__file__), "..", "keywords.yaml"), encoding="utf-8"))
s = net.session(); rb = net.Robots(s); pol = net.Polite()
for src in yaml.safe_load(open(sys.argv[1], encoding="utf-8")):
    src = dict(src, _no_retry=True)
    ok, st = rb.allowed(src["url"])
    print(f"== {src['id']} {src['url']}\n robots={st} allowed={ok}")
    if not ok:
        continue
    pol.wait(src["url"]); t0 = time.time()
    rows, err, meta = adapter.get(src).rows(s, src); pol.done(src["url"])
    if rows is None:
        print(f" error={err} ms={int((time.time()-t0)*1000)}"); continue
    words = KW["dicts"].get(src.get("keywords") or "", [])
    kw = sum(1 for t, _, _ in rows if any(w in t for w in words)) if words else len(rows)
    dated = sum(1 for _, _, d in rows if extract.norm_date(d or ""))
    hrefs = [h for _, h, _ in rows[:2]]
    print(f" mode={meta} rows={len(rows)} dated={dated} keyword_pass={kw} sample_href={hrefs}")
    if src.get("show_raw"):   # 상세 주소가 JS일 때 onclick 형식 확인용(제목은 출력하지 않음)
        html, _ = net.fetch(s, src["url"], ()); raw, _ = extract.extract(html or "", src)
        print(" raw_onclick:", [r[3] for r in raw[:2]], " raw_href:", [r[1] for r in raw[:2]])
        import re
        print(" data_attrs:", list(dict.fromkeys(re.findall(r'data-[a-z]+="[^"]{1,30}"', html or "")))[:8])
        print(" js_calls:", list(dict.fromkeys(re.findall(r"(?:fn|go)[A-Za-z]*\([^)]{0,60}\)", html or "")))[:8])
