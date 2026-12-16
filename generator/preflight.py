"""생성 예약 작업 사전 점검(dry-run) — 계획서 83행 리허설 준비(B-24, 2026-12-16 앞당김).

생성은 하지 않고, 그날 예약 작업이 돌 수 있는지만 본다. 출력은 항목·통과 여부·건수만(교과서·문제 글자 없음).
  1. 도구: sympy·yaml 불러오기, 한국 시각(KST) 날짜
  2. plan: 그 날짜에 생성할 코호트가 있는지(없으면 '대상 없음' — 운영 첫날 2027-01-25 전에는 정상)
  3. 프롬프트: 00_공통 + 과목 6종 + 해당 트랙 지시문(토요일 g3는 실전 세트) 파일이 있는지
  4. 비공개 작업 위치(--private): 공개 저장소 밖·폴더 있음·git 저장소인지, review/·reserve/ 예비분 일수
  5. 비교 자료(--refs): 목록 파일과 각 항목이 공개 저장소 밖에 있고 비어 있지 않은지(개수만)

사용:
  python -m generator.preflight --date 2027-01-25 --private /home/claude/private [--refs /home/claude/private_refs/list.txt]
끝 코드 0 = 모두 통과(대상 없음 포함), 1 = 실패 항목 있음.
"""
import argparse, datetime as dt, importlib, json, os, sys
from pathlib import Path

from generator import pipeline as P

PROMPTS = P.ROOT / "generator" / "prompts"
SUBJECT_FILES = ["00_공통.md", "01_국어.md", "02_수학.md", "03_영어.md", "04_한국사.md", "05_통합사회.md", "06_통합과학.md"]


def _outside(p):
    a, b = os.path.realpath(p), os.path.realpath(P.ROOT)
    return not (a == b or a.startswith(b + os.sep))


def check(date, private, refs=None, data_dir=None):
    res = []

    def add(name, ok, note=""):
        res.append({"check": name, "ok": bool(ok), "note": note})

    for mod in ("sympy", "yaml"):
        try:
            importlib.import_module(mod)
            add(f"모듈 {mod}", True)
        except ImportError:
            add(f"모듈 {mod}", False, "pip install --break-system-packages sympy pyyaml")
    add("KST 날짜", True, dt.datetime.now(P.KST).strftime("%Y-%m-%d"))

    pl = P.plan(date, data_dir)
    cohorts = pl["cohorts"]
    add("plan", True, f"코호트 {len(cohorts)}" + ("" if cohorts else " (대상 없음)"))

    need = list(SUBJECT_FILES)
    weekday = dt.date.fromisoformat(date).weekday()
    for c in cohorts:
        need.append(f"tracks/{c['track']}.md")
        if c["track"] == "g3" and weekday == 5:
            need.append("tracks/g3_실전세트.md")
    missing = [n for n in dict.fromkeys(need) if not (PROMPTS / n).is_file()]
    add("프롬프트", not missing, f"없음 {len(missing)}: {', '.join(missing)}" if missing else f"{len(set(need))}개")

    pv = Path(private)
    ok_pv = _outside(pv) and pv.is_dir() and (pv / ".git").exists()
    add("비공개 작업 위치", ok_pv, "공개 저장소 밖·폴더·git" if ok_pv else "공개 저장소 안이거나 없음·git 아님")
    if ok_pv:
        rv = pv / "reserve"
        days = len([d for d in rv.iterdir() if d.is_dir()]) if rv.is_dir() else 0
        add("예비분", True, f"{days}일치(목표 7)")

    if refs:
        rf = Path(refs)
        if not (_outside(rf) and rf.is_file()):
            add("비교 자료 목록", False, "공개 저장소 안이거나 없음")
        else:
            lines = [l.strip() for l in rf.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
            bad = [l for l in lines if not (_outside(l) and Path(l).is_file() and Path(l).stat().st_size > 0)]
            add("비교 자료 목록", not bad and lines, f"{len(lines)}개, 문제 {len(bad)}개")
    else:
        add("비교 자료 목록", True, "지정 안 함(교과서 미입력 과목만)")
    return {"date": date, "ok": all(r["ok"] for r in res), "checks": res}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", required=True)
    ap.add_argument("--private", required=True)
    ap.add_argument("--refs")
    ap.add_argument("--data-dir")
    a = ap.parse_args(argv)
    r = check(a.date, a.private, a.refs, a.data_dir)
    print(json.dumps(r, ensure_ascii=False, indent=1))
    return 0 if r["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
