"""진단 도구(B-15): sources.yaml의 예비 경로(fallback)를 실제로 한 번 읽어 추출 건수와 키워드 통과 건수만 출력한다.
저장·커밋하지 않는다(robots·5초 간격 준수). 사용: python crawler/tools/probe_fallback.py moe-press"""
import os, sys
import yaml
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from core import net, adapter, extract
import adapters  # noqa: F401

cfg = yaml.safe_load(open(os.path.join(os.path.dirname(__file__), "..", "sources.yaml"), encoding="utf-8"))
for sid in sys.argv[1:]:
    src = [x for x in cfg if x["id"] == sid][0]
    fb = dict(src["fallback"], org_id=src["org_id"], board_id=src["board_id"])
    s = net.session(); ok, st = net.Robots(s).allowed(fb["url"])
    print(f"== {sid} fallback {fb['url']}\n robots={st} allowed={ok}")
    if ok:
        rows, err, meta = adapter.get(fb).rows(s, fb)
        print(" error:", err, " meta:", meta, " rows:", 0 if rows is None else len(rows))
        if rows:
            print(" dated:", sum(1 for r in rows if extract.norm_date(r[2] or "")), " sample_dates:", [r[2] for r in rows[:3]])
