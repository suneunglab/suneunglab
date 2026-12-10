"""tools/exam_date_confirm.py 시험(B-30, 04 11-3 리허설 '시험일 확정': 가짜 보도자료로 E-6 실행).
실행: python tools/test_exam_date_confirm.py — 네트워크를 쓰지 않는다(본문은 가짜 함수로 넣음)."""
import json, os, shutil, sys, tempfile
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import exam_date_confirm as E
import yaml

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
URL = "https://www.moe.go.kr/boardCnts/viewRenew.do?boardID=294&boardSeq=999999"
BODY_OK = ("교육부는 2030학년도 대학수학능력시험을 2029년 11월 15일(목)에 시행한다고 밝혔다.\n"
           "성적은 2029년 12월 7일(금)에 수험생에게 통지된다.\n문의 대입정책과")
BODY_BAD = ("2030학년도 수능은 2029년 11월 22일(목)에 실시한다.\n성적 통지는 12월 14일(금)이다.")
BODY_NOSCORE = "2030학년도 대학수학능력시험은 11월 15일(목) 시행한다."


def setup(signals):
    d = tempfile.mkdtemp()
    data, st = os.path.join(d, "data"), os.path.join(d, "state")
    os.makedirs(data); os.makedirs(st)
    for f in ("exam_years.yaml", "exam_changes.yaml"):
        shutil.copy(os.path.join(ROOT, "data", f), data)
    json.dump({"signals": signals}, open(os.path.join(st, "kice_signals.json"), "w", encoding="utf-8"), ensure_ascii=False)
    return d, data, st


def sig(title, sid="moe-1", kind="exam_date", org="교육부"):
    return {"kind": kind, "id": sid, "org": org, "title": title, "posted": "2027-07-30", "url": URL}


def row(data, y):
    return {r["year"]: r for r in yaml.safe_load(open(os.path.join(data, "exam_years.yaml"), encoding="utf-8"))}[y]


T_OK = "2030학년도 수능은 2029년 11월 15일(목)에 시행"

# 1. 제목·본문 날짜 일치 → 확정 + 변경 이력 1줄 + 알림 1줄, 다시 실행하면 건너뜀
d, data, st = setup([sig(T_OK)])
res, msgs = E.run(os.path.join(st, "kice_signals.json"), data, st, apply=True, fetch=lambda u: BODY_OK, today="2027-07-30")
assert [r["verdict"] for r in res] == ["confirm"], res
r = row(data, 2030)
assert r["status"] == "확정" and str(r["exam_date"]) == "2029-11-15" and str(r["result_date"]) == "2029-12-07" and r["source"] == URL, r
ch = yaml.safe_load(open(os.path.join(data, "exam_changes.yaml"), encoding="utf-8"))
assert len(ch) == 1 and ch[0]["year"] == 2030 and "2029-11-15(목)" in ch[0]["after"] and ch[0]["url"] == URL, ch
assert open(os.path.join(st, "alerts.txt"), encoding="utf-8").read().count("자동 확정") == 1
assert str(row(data, 2028)["exam_date"]) == "2027-11-18"           # 다른 학년도는 그대로
res2, _ = E.run(os.path.join(st, "kice_signals.json"), data, st, apply=True, fetch=lambda u: 1 / 0, today="2027-07-31")
assert res2 == [], res2                                           # 판정한 공지는 다시 읽지 않음

# 2. 제목·본문 날짜가 다르면 바꾸지 않고 '검토 필요'
d, data, st = setup([sig(T_OK)])
res, msgs = E.run(os.path.join(st, "kice_signals.json"), data, st, apply=True, fetch=lambda u: BODY_BAD)
assert res[0]["verdict"] == "review" and res[0]["why"] == "title_body_mismatch", res
assert row(data, 2030)["status"] == "예상" and "검토 필요" in msgs[0]

# 3. 제목에 날짜가 없으면(시행기본계획 등) 검토 필요
d, data, st = setup([sig("2030학년도 대학수학능력시험 시행 기본계획 발표", kind="plan")])
res, _ = E.run(os.path.join(st, "kice_signals.json"), data, st, apply=True, fetch=lambda u: BODY_OK)
assert res[0]["why"] == "title_date_missing" and row(data, 2030)["status"] == "예상", res

# 4. 성적 통지일을 못 뽑으면 확정하지 않음(빌드 규칙: 확정이면 result_date 필수)
d, data, st = setup([sig(T_OK)])
res, _ = E.run(os.path.join(st, "kice_signals.json"), data, st, apply=True, fetch=lambda u: BODY_NOSCORE)
assert res[0]["why"] == "score_date_missing" and row(data, 2030)["status"] == "예상", res

# 5. 원문을 못 읽음 / 이미 확정된 학년도 / 모의평가·다른 기관은 후보 아님
d, data, st = setup([sig(T_OK, "a"), sig("2029학년도 수능 시행일 안내", "b"),
                     sig("2030학년도 수능 6월 모의평가 시행", "c", kind="mock"),
                     sig(T_OK, "d", org="한국대학교육협의회")])
res, _ = E.run(os.path.join(st, "kice_signals.json"), data, st, apply=False, fetch=lambda u: None)
assert [(r["id"], r["why"]) for r in res] == [("a", "body_unreadable"), ("b", "already_confirmed")], res
assert not os.path.exists(os.path.join(st, "alerts.txt"))         # --apply 없으면 파일을 바꾸지 않음

# 6. 날짜 뽑기: 연도 생략·점 표기
assert E.dates_in("2029. 11. 15.(목) 시행", 2029)[0].isoformat() == "2029-11-15"
assert E.dates_in("11월 15일 시행", 2029)[0].isoformat() == "2029-11-15"

# 7. 공개 data/ 안을 상태 폴더로 쓰면 거부
import subprocess
p = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "exam_date_confirm.py"), "--signals", "x.json",
                    "--data", os.path.join(ROOT, "data"), "--state", os.path.join(ROOT, "data", "st")], capture_output=True, text=True)
assert p.returncode != 0 and "data/ 밖" in p.stderr, p.stderr

print("ALL PASS — 일치 확정·이력·알림·재실행 건너뜀 / 불일치·제목 날짜 없음·성적일 없음 검토 / 원문 실패·이미 확정·후보 제외 / 날짜 표기 / 공개 폴더 거부")
