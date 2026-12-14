"""하루 생성 파이프라인 연결(B-24 Claude 몫 앞당김, 2026-12-14 — 계획서 82행 '교과서 읽기 → 생성 → 검증 → 커밋'의 검증·합치기 부분).

예약 작업(메인 대화창 메시지 예약, 결정 22)이 하루에 하는 일 중 '사람(모델)이 쓰는 단계'와 '도구가 하는 단계'를 나눈다.
  1. plan   — 그날 생성할 코호트·트랙·과목·문항 수와 작업 파일 이름을 낸다(tools/cohort.py 규칙, 04 11-2절).
  2. (모델) — 프롬프트(generator/prompts)로 코호트마다 6과목 subject 블록을 `작업폴더/{코호트}-{날짜}.yaml`에 쓴다.
             이어서 정답을 보지 않고 다시 풀어(분리 검증, 06 V-2) `작업폴더/{코호트}-{날짜}.blind.yaml`에 [{subject, num, answer, behavior}]를 쓴다.
  3. finish — 도구가 검증(V-1·V-2·V-3·V-5·V-6·V-8) → 게시·보류 판정(gate) → 보류 과목은 예비분으로 교체(queue) →
             학습 파일 `content/lessons/{코호트}/{YYYY}/{MM}/{날짜}.md`·검증 로그 `logs/verify/{날짜}.jsonl`을 쓰고 형식 검사까지 한다.
             V-2만 보류인 문항(첫 시도)은 '재생성'으로 돌려주고 파일을 쓰지 않는다 — 모델이 그 문항만 다시 쓴 뒤 --retry로 다시 finish.

출력 규칙(07 운영규칙): 화면·로그에는 문항 번호·판정·사유 코드·건수만. 문제·해설 글자, 비교 자료(--refs) 글자는 내지 않는다.
비교 자료(교과서 OCR·기출 원문 색인)와 예비분·검수 대기는 비공개 경로에서만 읽고 쓴다(공개 저장소 안 경로면 거부).

사용:
  python -m generator.pipeline plan   --date 2027-01-25
  python -m generator.pipeline finish --date 2027-01-25 --work 작업폴더 --private 비공개저장소 [--refs 목록.txt] [--retry 2029-2027-01-25-math-2,…] [--apply]
  (--apply 없으면 판정 요약만 내고 아무 파일도 쓰지 않는다)
"""
import argparse, copy, datetime as dt, json, os, sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import cohort as C                                    # noqa: E402
import validate_content as VC                         # noqa: E402
from generator.verify import check_runner, blind, overlap, variant   # noqa: E402
from generator.publish import gate, postprocess, queue               # noqa: E402

SUBJECTS = ["korean", "math", "english", "history", "social", "science"]
COUNT = {"g1": 3, "g2": 4, "g3": 5}                   # 과목당 문항 수(04 8-1절)
NEED_CHECK = {"math", "science"}                      # V-3 코드 검산이 필수인 과목(06 6절)
KST = dt.timezone(dt.timedelta(hours=9))


def plan(date, data_dir=None):
    rows = C.load_rows(Path(data_dir)) if data_dir else C.load_rows()
    s = C.summary(date, *rows)
    out = []
    for g in s["generate"]:
        c, tr = g["cohort"], g["track"]
        out.append({"cohort": c, "track": tr, "subjects": SUBJECTS, "problems_per_subject": COUNT[tr],
                    "work": f"{c}-{date}.yaml", "blind": f"{c}-{date}.blind.yaml",
                    "lesson": f"content/lessons/{c}/{date[:4]}/{date[5:7]}/{date}.md"})
    return {"date": date, "cohorts": out}


def _private_ok(p):
    a, b = os.path.realpath(p), os.path.realpath(ROOT)
    if a == b or a.startswith(b + os.sep):
        raise SystemExit("--private·--refs는 공개 저장소 밖 경로여야 합니다")


def _refs(path):
    if not path:
        return []
    _private_ok(path)
    out = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            _private_ok(line)
            out.append(Path(line).read_text(encoding="utf-8"))
    return out


def verify(cohort, date, blocks, answers, refs, retry_ids=()):
    """블록 목록(6과목) → (검증 행 목록, 고친 블록). 행 = gate 입력 {problem_id, checks, retry}."""
    for b in blocks:
        postprocess.clean_block(b)
    v2rows, blocks = blind.compare(blocks, answers)                       # V-2·V-8(행동 영역 고침 반영)
    v2 = {(r["subject"], r["num"]): r for r in v2rows}
    v3 = {(r["subject"], r["num"]): r["check"] for r in check_runner.run(blocks)}
    v5 = overlap.measure(blocks, refs) if refs else []
    v6 = {(r["subject"], r["num"]): r for r in (variant.check(blocks, refs) if refs else [])}
    known = VC.known_standards()
    rows = []
    for b in blocks:
        s = b.get("subject")
        ov = [r for r in v5 if r["subject"] == s]
        subj_hold = any(r["overlap_check"] == "보류" and not r["field"].startswith("problem-") for r in ov)
        cmax = max([r for r in ov if not r["field"].startswith("problem-")] or [{"max_overlap_words": 0, "max_overlap_chars": 0}],
                   key=lambda r: (r["max_overlap_words"], r["max_overlap_chars"]))
        b.setdefault("concept", {})["copyright"] = {
            "overlap_check": "보류" if subj_hold else "통과", "max_overlap_words": cmax["max_overlap_words"],
            "max_overlap_chars": cmax["max_overlap_chars"], "exam_variant": "아님",
            "literature": b.get("concept", {}).get("copyright", {}).get("literature")}
        for q in b.get("problems", []):
            n = q.get("num")
            pid = f"{cohort}-{date}-{s}-{n}"
            pr = next((r for r in ov if r["field"] == f"problem-{n}"), {"overlap_check": "통과", "max_overlap_words": 0, "max_overlap_chars": 0})
            r3 = v3.get((s, n), "없음")
            r2 = v2.get((s, n), {"v2": "검증 답 없음", "v8": "-"})
            r6 = v6.get((s, n), {"exam_variant": "아님"})
            stds = [q.get("standard")] + list(b.get("concept", {}).get("standards", []))
            checks = {
                "V-1": "통과" if (known is None or all(x in known for x in stds if x)) else "보류",
                "V-2": "통과" if r2["v2"] == "일치" else "보류",
                "V-3": {"일치": "통과", "불일치": "보류", "오류": "보류"}.get(r3, "보류" if s in NEED_CHECK else "해당 없음"),
                "V-5": "보류" if (subj_hold or pr["overlap_check"] == "보류") else "통과",
                "V-6": "보류" if r6["exam_variant"] == "의심" else "통과",
                "V-7": "해당 없음",
                "V-8": "수정" if str(r2["v8"]).startswith("수정") else ("통과" if r2["v8"] == "일치" else "보류"),
            }
            q["verification"] = {"method": ["분리 검증", "코드 검산"] if s in NEED_CHECK else ["분리 검증"],
                                 "result": "일치" if checks["V-2"] == "통과" else "불일치",
                                 "log": f"logs/verify/{date}.jsonl"}
            q["copyright"] = {"overlap_check": checks["V-5"], "max_overlap_words": pr["max_overlap_words"],
                              "max_overlap_chars": pr["max_overlap_chars"],
                              "exam_variant": r6["exam_variant"] if r6["exam_variant"] != "경고" else "아님"}
            q.pop("check", None)                    # 생성기 전용 칸은 게시 파일에 남기지 않음
            rows.append({"problem_id": pid, "checks": checks, "retry": 1 if pid in retry_ids else 0})
    return rows, blocks


def finish_one(cohort, date, track, work, private, refs, retry_ids, apply, now, out=ROOT):
    blocks = yaml.safe_load((work / f"{cohort}-{date}.yaml").read_text(encoding="utf-8"))
    bf = work / f"{cohort}-{date}.blind.yaml"
    answers = yaml.safe_load(bf.read_text(encoding="utf-8")) if bf.exists() else []
    missing = [s for s in SUBJECTS if s not in {b.get("subject") for b in blocks}]
    rows, blocks = verify(cohort, date, blocks, answers, refs, retry_ids)
    res = gate.judge(rows)
    regen = [p["problem_id"] for p in res["problems"] if p["decision"] == "재생성"]
    rep = {"cohort": cohort, "track": track, "problems": len(rows), "missing_subjects": missing,
           "regenerate": regen, "subjects": res["subjects"], "held": res["day"]["held"], "alert": res["day"]["alert"]}
    if regen or not apply:
        rep["written"] = False
        return rep
    by = {b["subject"]: b for b in blocks}
    used_reserve, hold_reason = [], None
    for key, st in res["subjects"].items():
        s = key.split("-", 1)[1]
        if st != "예비분":
            continue
        for p in res["problems"]:                    # 검수 대기 문항 → 비공개 review/
            if p["subject"] == s and p["decision"] == "검수 대기":
                q = next(q for q in by[s]["problems"] if q["num"] == p["num"])
                queue.put_review(private, p["problem_id"], date, q, p["reasons"])
        rb = queue.take_reserve(private, cohort, s)
        if rb:
            by[s] = rb; used_reserve.append(s)
        else:
            hold_reason = f"{s} 보류·예비분 없음"
    for s in missing:
        rb = queue.take_reserve(private, cohort, s)
        if rb:
            by[s] = rb; used_reserve.append(s)
        else:
            hold_reason = hold_reason or f"{s} 생성 없음·예비분 없음"
    lesson = {"id": f"{cohort}-{date}", "cohort": cohort, "date": date,
              "status": "보류" if hold_reason else "게시", "badge": "자동 검증",
              "prompt_version": "v1.0", "generated_at": now, "verified_at": now,
              "subjects": [by[s] for s in SUBJECTS if s in by]}
    if hold_reason:
        lesson["hold_reason"] = hold_reason
    path = Path(out) / "content" / "lessons" / str(cohort) / date[:4] / date[5:7] / f"{date}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("---\n" + yaml.safe_dump(lesson, allow_unicode=True, sort_keys=False, width=1000) + "---\n", encoding="utf-8")
    errors, _ = VC.check_file(path)
    if errors and lesson["status"] == "게시":     # 형식 검사 실패 → 게시하지 않음(사이트는 '게시'만 읽음)
        lesson["status"], lesson["hold_reason"] = "보류", f"형식 검사 {len(errors)}건"
        path.write_text("---\n" + yaml.safe_dump(lesson, allow_unicode=True, sort_keys=False, width=1000) + "---\n", encoding="utf-8")
    log = Path(out) / "logs" / "verify" / f"{date}.jsonl"
    log.parent.mkdir(parents=True, exist_ok=True)
    with log.open("a", encoding="utf-8") as f:
        for line in gate.log_lines(rows, res, at=now):
            f.write(json.dumps(line, ensure_ascii=False) + "\n")
    rep.update({"written": True, "status": lesson["status"], "hold_reason": lesson.get("hold_reason"),
                "reserve_used": used_reserve, "format_errors": len(errors),
                "lesson": path.relative_to(out).as_posix()})
    return rep


def finish(date, work, private, refs_file=None, retry=(), apply=False, data_dir=None, now=None, out=ROOT):
    _private_ok(private)
    now = now or dt.datetime.now(KST).isoformat(timespec="seconds")
    refs = _refs(refs_file)
    work = Path(work)
    res = []
    for t in plan(date, data_dir)["cohorts"]:
        if not (work / t["work"]).exists():
            res.append({"cohort": t["cohort"], "track": t["track"], "written": False, "error": "작업 파일 없음"})
            continue
        res.append(finish_one(t["cohort"], date, t["track"], work, private, refs, set(retry), apply, now, out))
    return {"date": date, "refs": len(refs), "cohorts": res}


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p1 = sub.add_parser("plan"); p1.add_argument("--date", default=None)
    p2 = sub.add_parser("finish")
    p2.add_argument("--date", required=True); p2.add_argument("--work", required=True); p2.add_argument("--private", required=True)
    p2.add_argument("--refs"); p2.add_argument("--retry", default=""); p2.add_argument("--apply", action="store_true")
    a = ap.parse_args(argv)
    if a.cmd == "plan":
        r = plan(a.date or C.kst_today())
    else:
        r = finish(a.date, a.work, a.private, a.refs, [x for x in a.retry.split(",") if x], a.apply)
    print(json.dumps(r, ensure_ascii=False, indent=1))       # 번호·판정·건수만(문제 글자 없음)


if __name__ == "__main__":
    main()
