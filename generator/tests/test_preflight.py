"""generator/preflight.py 시험 — 실행: python generator/tests/test_preflight.py"""
import subprocess, sys, tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from generator import preflight as F  # noqa: E402


def by(r):
    return {c["check"]: c for c in r["checks"]}


with tempfile.TemporaryDirectory() as t:
    t = Path(t)
    pv = t / "private"
    pv.mkdir()
    subprocess.run(["git", "init", "-q", str(pv)], check=True)
    (pv / "reserve" / "2027-01-25").mkdir(parents=True)
    ref = t / "ref1.md"
    ref.write_text("x", encoding="utf-8")
    lst = t / "list.txt"
    lst.write_text(f"# 목록\n{ref}\n", encoding="utf-8")

    # 1) 운영일: 코호트 2, 모두 통과, 예비분 1일치
    r = F.check("2027-01-25", str(pv), str(lst))
    b = by(r)
    assert r["ok"], r
    assert b["plan"]["note"].startswith("코호트 2"), b["plan"]
    assert b["예비분"]["note"].startswith("1일치")
    assert b["비교 자료 목록"]["note"] == "1개, 문제 0개"

    # 2) 운영 전 날짜: 대상 없음도 통과
    r = F.check("2026-12-16", str(pv))
    assert r["ok"] and "대상 없음" in by(r)["plan"]["note"]

    # 3) 비공개 위치가 git 아님 → 실패
    nogit = t / "nogit"
    nogit.mkdir()
    assert not F.check("2027-01-25", str(nogit))["ok"]

    # 4) 공개 저장소 안 경로 → 실패
    assert not by(F.check("2027-01-25", str(ROOT)))["비공개 작업 위치"]["ok"]

    # 5) 비교 자료 항목이 비어 있음 → 실패
    empty = t / "empty.md"
    empty.write_text("", encoding="utf-8")
    lst.write_text(f"{empty}\n", encoding="utf-8")
    assert not by(F.check("2027-01-25", str(pv), str(lst)))["비교 자료 목록"]["ok"]

    # 6) 출력에 비교 자료 글자 없음
    lst.write_text(f"{ref}\n", encoding="utf-8")
    ref.write_text("비밀문장 교과서 본문", encoding="utf-8")
    assert "비밀문장" not in str(F.check("2027-01-25", str(pv), str(lst)))

print("ALL PASS — 운영일 통과·대상 없음 통과·git 아님 실패·공개 경로 실패·빈 비교 자료 실패·글자 미출력")
