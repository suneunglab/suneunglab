"""B-23 시험 — 가짜 문항(원문 없음)으로 판정·큐·선지 후처리를 확인한다. 사용: python generator/publish/tests/test_publish.py"""
import json, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tools"))
from generator.publish import gate, queue, postprocess
from jsonschema import Draft202012Validator, FormatChecker

OK = {"V-1": "통과", "V-2": "통과", "V-3": "통과", "V-4": "해당 없음", "V-5": "통과", "V-6": "통과", "V-7": "해당 없음", "V-8": "통과"}


def row(subj, num, retry=0, **bad):
    c = dict(OK); c.update({k.replace("_", "-"): v for k, v in bad.items()})
    return {"problem_id": f"2029-2027-01-25-{subj}-{num}", "checks": c, "retry": retry}


def main():
    # 1) 문항 판정(06 7절)
    assert gate.decide(OK) == ("게시", [])
    assert gate.decide({**OK, "V-8": "수정"})[0] == "게시"            # V-8은 태그 수정, 보류 아님
    assert gate.decide({**OK, "V-2": "보류"}, 0) == ("재생성", ["V-2"])
    assert gate.decide({**OK, "V-2": "보류"}, 1)[0] == "검수 대기"
    for k in ("V-3", "V-4", "V-5", "V-6", "V-1", "V-7"):
        assert gate.decide({**OK, k: "보류"}, 0)[0] == "검수 대기", k   # V-5·V-6 자동 재생성 없음
    assert gate.decide({**OK, "V-2": "보류", "V-5": "보류"}, 0)[0] == "검수 대기"
    # 2) 과목·하루 판정
    rows = [row("math", n) for n in (1, 2, 3)] + [row("korean", 1), row("korean", 2, V_5="보류"), row("korean", 3)] \
         + [row("english", 1, V_2="보류"), row("english", 2), row("english", 3)]
    r = gate.judge(rows)
    assert r["subjects"] == {"2029-english": "재생성 대기", "2029-korean": "예비분", "2029-math": "게시"}, r["subjects"]
    assert r["day"]["problems"] == 8 and r["day"]["held"] == 1 and r["day"]["alert"] is None
    assert r["day"]["reserve_needed"] == ["2029-korean"]
    many = [row("social", n, V_5="보류") for n in (1, 2)] + [row("social", 3)]
    assert gate.judge(many)["day"]["alert"] == "주의"                 # 2/3 > 30%
    try:
        gate.split_id("2029-2027-1-25-math-1"); raise SystemExit("id 형식 오류를 못 잡음")
    except ValueError:
        pass
    # 3) 검증 로그 줄 = verify_log 스키마
    sch = Draft202012Validator(json.loads((ROOT / "content/schema/verify_log.schema.json").read_text(encoding="utf-8")), format_checker=FormatChecker())
    lines = gate.log_lines(rows, r, at="2027-01-25T05:50:00+09:00")
    assert len(lines) == 8 and not any(l["problem_id"].endswith("english-1") for l in lines)  # 재생성분은 기록 보류
    for l in lines:
        errs = list(sch.iter_errors(l)); assert not errs, errs[0].message
    assert {l["result"] for l in lines} == {"게시", "보류"}
    # 4) 큐(임시 폴더 = 비공개 저장소 자리)
    with tempfile.TemporaryDirectory() as tmp:
        p = queue.put_review(tmp, "2029-2027-01-25-korean-2", "2027-01-25", {"num": 2, "stem": "가짜 문항"}, ["V-5"])
        assert p.relative_to(tmp).as_posix() == "review/2027-01-25/2029-2027-01-25-korean-2.md"
        assert len(queue.list_review(tmp)) == 1
        dst, body = queue.resolve(tmp, p, "게시", today="2027-01-26")
        assert body["num"] == 2 and "_done/2027-01-25" in dst.as_posix() and queue.list_review(tmp) == []
        assert "status: 게시" in dst.read_text(encoding="utf-8") and "resolved: '2027-01-26'" in dst.read_text(encoding="utf-8")
        for i in range(3):
            queue.put_reserve(tmp, 2029, "korean", {"subject": "korean", "problems": [{"num": 1, "stem": f"예비 {i}"}]}, made=f"2027-01-0{i+1}")
        assert queue.reserve_count(tmp, 2029, "korean") == 3
        assert queue.take_reserve(tmp, 2029, "korean")["problems"][0]["stem"] == "예비 0"   # 오래된 것부터
        assert queue.reserve_count(tmp, 2029, "korean") == 2 and queue.take_reserve(tmp, 2029, "math") is None
        assert queue.reserve_report(tmp, [2029], ["korean", "math"]) == {"2029-korean": 2, "2029-math": 0}
    # 5) 선지 후처리(F15·F19)
    blk = {"problems": [{"choices": ["① 가", "②  나", "(3) 다", "4. 라", "마"]}, {"choices": ["①", "②", "③", "④", "⑤"]}]}
    assert postprocess.clean_block(blk) == 4
    assert blk["problems"][0]["choices"] == ["가", "나", "다", "라", "마"] and blk["problems"][1]["choices"] == ["①", "②", "③", "④", "⑤"]
    # 5-1) 공개 저장소에 큐가 들어오면 커밋 전 검사가 막는다
    import precommit_check as pc
    assert len(pc.check(["review/2027-01-25/x.md", "reserve/2029/math/a.yaml"])) == 2
    print("ALL PASS — 문항 판정 6규칙·과목 예비분·하루 30% 알림·verify_log 스키마·검수 대기/예비분 큐·선지 후처리·공개 차단")


if __name__ == "__main__":
    main()
