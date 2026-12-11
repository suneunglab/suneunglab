"""B-26 시험 — 가짜 비공개 저장소(임시 폴더)로 운영자 상태 보고서를 만든다. 사용: python tools/test_ops_status.py"""
import json, os, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); sys.path.insert(0, os.path.join(ROOT, "tools"))
import ops_status
from generator.publish import queue


def main():
    with tempfile.TemporaryDirectory() as tmp:
        # 빈 비공개 저장소: 기록이 없어도 멈추지 않는다
        assert ops_status.main(["--private", tmp, "--today", "2027-01-25"]) == 0
        cs = os.path.join(tmp, "crawler-state"); os.makedirs(cs)
        json.dump({"run_at": "2027-01-25T04:31:00+09:00", "new": 3, "total_saved": 120, "sources": [
            {"id": "moe-press", "org": "교육부", "board": "보도자료", "result": "ok", "items": 2, "robots": "allowed"},
            {"id": "ice-exam", "org": "인천광역시교육청", "board": "학력평가자료", "result": "zero_match", "items": 0, "robots": "allowed"},
            {"id": "pen-press", "org": "부산광역시교육청", "board": "보도자료", "result": "fetch_fail", "error": "timeout", "items": 0, "robots": "allowed"},
            {"id": "korea-press", "org": "정책브리핑", "board": "교육부", "result": "ok", "items": 1, "fallback_of": "moe-press"}]},
            open(os.path.join(cs, "crawl_status.json"), "w", encoding="utf-8"))
        json.dump({"moe-press": {"days": 0, "last_ok": "2027-01-25"}, "ice-exam": {"days": 1, "last_ok": "2027-01-24"},
                   "pen-press": {"days": 3, "last_ok": "2027-01-22"}}, open(os.path.join(cs, "streak.json"), "w", encoding="utf-8"))
        queue.put_review(tmp, "2029-2027-01-24-korean-2", "2027-01-24", {"num": 2}, ["V-5"])
        queue.put_review(tmp, "2029-2027-01-25-math-3", "2027-01-25", {"num": 3}, ["V-3"])
        for i in range(7):
            queue.put_reserve(tmp, 2029, "math", {"subject": "math"}, made=f"2027-01-0{i+1}")
        os.makedirs(os.path.join(tmp, "logs", "verify"))
        with open(os.path.join(tmp, "logs", "verify", "2027-01-25.jsonl"), "w", encoding="utf-8") as f:
            for n, r in ((1, "게시"), (2, "게시"), (3, "보류")):
                f.write(json.dumps({"date": "2027-01-25", "problem_id": f"2029-2027-01-25-math-{n}", "checks": {}, "result": r, "retry": 0,
                                    "at": f"2027-01-25T05:5{n}:00+09:00"}, ensure_ascii=False) + "\n")
        with open(os.path.join(tmp, "ops", "history.jsonl"), "w", encoding="utf-8") as f:
            f.write(json.dumps({"date": "2027-01-24", "ok": 3, "total": 3, "new": 0}) + "\n")
        out = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "ops_status.py"), "--private", tmp, "--today", "2027-01-25"],
                             capture_output=True, text=True, check=True).stdout.strip()
        assert out == "[2027-01-25] 수집 1/3 정상·신규 3·실패 2곳 / 생성 2027-01-25 게시 2·보류 1 / 검수 대기 2건(가장 오래 1일)", out
        md = open(os.path.join(tmp, "ops", "status.md"), encoding="utf-8").read()
        assert "| pen-press | 부산광역시교육청 | 보도자료 | fetch_fail | 0 | 3 ⚠ | 2027-01-22 |" in md          # 3일 연속 표시
        assert "korea-press" not in md                                                              # 예비 경로는 따로 세지 않음
        assert "최근 2일 성공률: 67%" in md                                                          # (3 + 1) / (3 + 3)
        assert "2029-math" not in md.split("예비분 7일 미만:")[1].split("\n")[0] and "2029-korean 0" in md
        assert "마지막 생성·검증 기록: 2027-01-25T05:53:00+09:00" in md
        hist = [json.loads(l) for l in open(os.path.join(tmp, "ops", "history.jsonl"), encoding="utf-8")]
        assert [h["date"] for h in hist] == ["2027-01-24", "2027-01-25"]
        # 같은 날 다시 돌려도 기록은 하루 1줄
        ops_status.main(["--private", tmp, "--today", "2027-01-25"])
        assert len(open(os.path.join(tmp, "ops", "history.jsonl"), encoding="utf-8").read().strip().splitlines()) == 2
    # 공개 저장소 안 경로는 거부
    try:
        ops_status.main(["--private", os.path.join(ROOT, "x")]); raise AssertionError("공개 경로를 막지 못함")
    except SystemExit:
        pass
    # 공개 작업 폴더 아래라도 별도 git 저장소(Actions의 _private)면 허용
    import shutil
    sep = os.path.join(ROOT, "_private_test")
    try:
        os.makedirs(os.path.join(sep, ".git"), exist_ok=True)
        ops_status.main(["--private", sep, "--today", "2027-01-25"])
        assert os.path.exists(os.path.join(sep, "ops", "status.md"))
    finally:
        shutil.rmtree(sep, ignore_errors=True)
    print("ALL PASS — 빈 저장소·크롤러 표·연속 3일 표시·7일 성공률·검수 대기·예비분 부족·생성 시각·X6 한 줄·공개 경로 거부·별도 저장소 허용")


if __name__ == "__main__":
    main()
