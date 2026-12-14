"""generator/pipeline.py 시험(B-24 Claude 몫, 2026-12-14). 네트워크·모델 호출 없음 — 견본 수학 블록으로 흐름만 확인한다.
실행: python generator/tests/test_pipeline.py"""
import copy, json, os, shutil, sys, tempfile
from pathlib import Path
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import yaml
from generator import pipeline as P
from generator.publish import queue

DATE = "2027-01-25"          # 2029 코호트 g1(3문항)·2028 코호트 g2 생성일
EX = ROOT / "content/schema/examples/lessons/2029/2026/12/2026-12-04.md"
head = yaml.safe_load(EX.read_text(encoding="utf-8").split("---\n")[1])
MATH = copy.deepcopy(head["subjects"][0])
for q in MATH["problems"]:
    q.pop("verification", None); q.pop("copyright", None)
MATH["problems"][0]["check"] = "sum(Matrix([[1,3],[2,0]])+2*Matrix([[2,-1],[0,4]])) == 16"
MATH["problems"][1]["check"] = "2+4 == 6"
MATH["problems"][2]["check"] = "3+2*3 == 9"
BLIND = [{"subject": "math", "num": q["num"], "answer": q["answer"], "behavior": q["behavior"]} for q in MATH["problems"]]
NOW = "2027-01-25T05:40:00+09:00"


def setup(blocks, blind):
    d = Path(tempfile.mkdtemp()); work, priv, out = d / "work", d / "private", d / "out"
    for p in (work, priv, out): p.mkdir()
    (work / f"2029-{DATE}.yaml").write_text(yaml.safe_dump(blocks, allow_unicode=True), encoding="utf-8")
    (work / f"2029-{DATE}.blind.yaml").write_text(yaml.safe_dump(blind, allow_unicode=True), encoding="utf-8")
    return d, work, priv, out

# 1. plan: 2027-01-25 = 2029(g1·3문항)·2028(g2·4문항), 2026-12-14 = 생성 없음(코호트 시작 전)
pl = P.plan(DATE)
assert [(c["cohort"], c["track"], c["problems_per_subject"]) for c in pl["cohorts"]] == [(2029, "g1", 3), (2028, "g2", 4)], pl
assert P.plan("2026-12-14")["cohorts"] == []

# 2. 모두 일치 → 수학 게시 판정, 나머지 5과목 없음·예비분 없음 → 파일은 '보류'로 기록, 로그 3줄, 2028은 작업 파일 없음
d, work, priv, out = setup([copy.deepcopy(MATH)], BLIND)
r = P.finish(DATE, work, priv, apply=True, now=NOW, out=out)
c29 = r["cohorts"][0]
assert c29["subjects"] == {"2029-math": "게시"} and c29["held"] == 0 and c29["written"], c29
assert c29["status"] == "보류" and "예비분 없음" in c29["hold_reason"] and len(c29["missing_subjects"]) == 5, c29
assert r["cohorts"][1]["error"] == "작업 파일 없음"
lf = out / c29["lesson"]; les = yaml.safe_load(lf.read_text(encoding="utf-8").split("---\n")[1])
qs = les["subjects"][0]["problems"]
assert all("check" not in q and q["verification"]["result"] == "일치" for q in qs), "생성기 전용 check 칸 제거·검증 칸 추가"
logs = [json.loads(l) for l in (out / f"logs/verify/{DATE}.jsonl").read_text(encoding="utf-8").splitlines()]
assert len(logs) == 3 and all(l["result"] == "게시" and l["checks"]["V-3"] == "통과" for l in logs), logs

# 3. 분리 검증 답이 다르면(첫 시도) → 재생성 목록만, 파일 안 씀 / --retry로 두 번째도 다르면 검수 대기 → review/ 기록
bad = copy.deepcopy(BLIND); bad[1]["answer"] = 7
d, work, priv, out = setup([copy.deepcopy(MATH)], bad)
r = P.finish(DATE, work, priv, apply=True, now=NOW, out=out)
assert r["cohorts"][0]["regenerate"] == [f"2029-{DATE}-math-2"] and not r["cohorts"][0]["written"]
assert not (out / "content").exists()
r = P.finish(DATE, work, priv, retry=[f"2029-{DATE}-math-2"], apply=True, now=NOW, out=out)
c = r["cohorts"][0]
assert c["subjects"] == {"2029-math": "예비분"} and c["held"] == 1 and c["written"] and c["status"] == "보류", c
assert len(list((priv / "review" / DATE).glob("*.md"))) == 1

# 4. 코드 검산 불일치 → V-3 보류 → 검수 대기, 예비분이 있으면 그 과목을 예비분으로 바꿔 씀
m = copy.deepcopy(MATH); m["problems"][0]["check"] = "1 == 2"
d, work, priv, out = setup([m], BLIND)
queue.put_reserve(priv, 2029, "math", copy.deepcopy(MATH), made="2027-01-20")
r = P.finish(DATE, work, priv, apply=True, now=NOW, out=out)
c = r["cohorts"][0]
assert c["reserve_used"] == ["math"] and queue.reserve_count(priv, 2029, "math") == 0, c

# 5. 비교 자료와 30자 이상 겹치면 V-5 보류(문장 원문은 출력하지 않음)
ref = Path(tempfile.mkdtemp()) / "ref.txt"
ref.write_text("아무 관련 없는 글 " + MATH["concept"]["definition"] + " 끝", encoding="utf-8")
lst = ref.parent / "refs.txt"; lst.write_text(str(ref), encoding="utf-8")
d, work, priv, out = setup([copy.deepcopy(MATH)], BLIND)
r = P.finish(DATE, work, priv, refs_file=lst, apply=False, now=NOW, out=out)
c = r["cohorts"][0]
assert r["refs"] == 1 and c["subjects"] == {"2029-math": "예비분"} and not c["written"], c
assert MATH["concept"]["definition"][:20] not in json.dumps(r, ensure_ascii=False)

# 6. 비공개 경로가 공개 저장소 안이면 거부
try:
    P.finish(DATE, work, ROOT / "tmp_private", now=NOW, out=out); raise AssertionError("거부해야 함")
except SystemExit:
    pass

print("ALL PASS — plan 2경우·모두 일치 게시 판정·과목 부족 보류·재생성 1회→검수 대기·V-3 불일치→예비분 교체·V-5 겹침·공개 경로 거부")
