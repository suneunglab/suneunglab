"""76행(2026-12-03) 1회 정리: 이미 저장된 공지에 새 제목 정리·제외어·분류 규칙을 다시 적용한다. 건수만 출력(제목 미출력).
- 충북 보도자료: 제목에 목록 미리보기(본문 일부)가 섞여 저장된 글은 지운다(C1). 다음 정기 수집이 제목 칸(dt)만 다시 읽는다.
- 제목 정리(strip_title)·제외어(임용)·분류(categories.yaml 보강)·기본 분류(kcue-press → etc)를 다시 적용하고 id·content_hash·summary를 다시 계산한다."""
import os, re, sys, collections
import yaml
HERE = os.path.join(os.path.dirname(__file__), "..")
sys.path.insert(0, HERE)
from core import store, model, extract

src = {(s["org_id"], s["board_id"]): s for s in yaml.safe_load(open(os.path.join(HERE, "sources.yaml"), encoding="utf-8")) if s.get("org_id")}
cats = yaml.safe_load(open(os.path.join(HERE, "categories.yaml"), encoding="utf-8"))
kw = yaml.safe_load(open(os.path.join(HERE, "keywords.yaml"), encoding="utf-8"))
extra = {("sen", "press"): [r"\s+20\d{2}\.\d{2}\.\d{2}\s+\d+$"]}   # title_sel 이전 저장분(날짜·조회수 꼬리)
db = store.NoticeStore(os.path.join(HERE, "..", "data", "notices"))
cnt = collections.Counter(); out = {}
for o in db.items.values():
    s = src[(o["org"], o["board"])]
    if (o["org"], o["board"]) == ("cbe", "press") and len(o["title_raw"]) > 60:
        cnt["removed_preview"] += 1; continue
    t = o["title_raw"]
    for rx in s.get("strip_title", []) + extra.get((o["org"], o["board"]), []):
        t = re.sub(rx, "", t).strip()
    t = extract.norm_title(t)
    words = kw["dicts"].get(s.get("keywords") or "", [])
    if not model.keep(t, words, kw["exclude"]):
        cnt["removed_filter"] += 1; continue
    cat = model.classify(t, cats) or s.get("category_default", "etc")
    n = dict(o, title=t, title_raw=t if t != extract.norm_title(o["title_raw"]) else o["title_raw"], category=cat,
             summary=model.summary(s["org"], s["board"], cat), content_hash=model.content_hash(t, o["posted"]),
             id=model.notice_id(o["org"], o["url"], t, s["url"]))
    cnt["title_cleaned"] += t != o["title"]; cnt["recategorized"] += cat != o["category"]; cnt["id_changed"] += n["id"] != o["id"]
    out[n["id"]] = n
db.items = out
for f in __import__("glob").glob(os.path.join(HERE, "..", "data", "notices", "*", "*.jsonl")):
    os.remove(f)
db.save()
print(dict(cnt), "total", len(out), collections.Counter(o["category"] for o in out.values()))
