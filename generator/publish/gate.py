"""게시·보류 판정(06 7절, 07 2절 재시도 표, Paul 확인 V1 = 1회 재생성 후 검수 대기).

입력: 문항별 검증 결과 목록 — [{problem_id, checks: {"V-1": "통과", …, "V-8": "수정"}, retry: 0|1}, …]
     (problem_id = {코호트}-{YYYY-MM-DD}-{과목}-{번호}, 04 10-1절·verify_log 스키마)
판정(문항):
  - 모두 통과('통과'·'수정'·'해당 없음')          → 게시
  - V-2만 보류이고 retry 0                        → 재생성(그 문제만 1회, 다시 V-1~V-8)
  - V-2 보류이고 retry 1                          → 검수 대기
  - V-3·V-4·V-5·V-6 보류                         → 검수 대기(V-5·V-6은 자동 재생성 없음)
  - V-1·V-7 보류(06 7절 표에 없음)                → 검수 대기 [해석: 형식·인용 문제는 사람이 본다]
판정(과목): 과목 안에 검수 대기가 1개라도 있으면 그 과목 세트는 예비분으로 바꾼다(06 7절 '그 과목만 예비분').
판정(하루): 검수 대기 문항 수 / 전체 문항 수 > 30% → 운영 알림 '주의'(07 4절 X6).
출력: 판정 표(번호·판정·사유 코드만, 문제 글자 없음)와 verify_log 줄(content/schema/verify_log.schema.json).
사용: python -m generator.publish.gate 검증결과.json [--log logs/verify/YYYY-MM-DD.jsonl]"""
import collections, datetime as dt, json, re, sys

PASS = {"통과", "수정", "해당 없음"}
NEED = ("V-1", "V-2", "V-5", "V-6", "V-7", "V-8")   # verify_log 스키마 필수 칸
HOLD_LIMIT = 0.30
PID = re.compile(r"^(20[0-9]{2})-(20[0-9]{2}-[01][0-9]-[0-3][0-9])-(korean|math|english|history|social|science)-([1-5])$")


def split_id(pid):
    m = PID.match(pid)
    if not m:
        raise ValueError(f"problem_id 형식 오류: {pid}")
    return {"cohort": m[1], "date": m[2], "subject": m[3], "num": int(m[4])}


def decide(checks, retry=0):
    """문항 1개 판정 → (판정, 사유 목록)."""
    bad = sorted(k for k, v in checks.items() if v not in PASS)
    if not bad:
        return "게시", []
    if bad == ["V-2"] and retry == 0:
        return "재생성", bad
    return "검수 대기", bad


def judge(rows):
    """문항 목록 → {problems: [...], subjects: {...}, day: {...}}"""
    probs, by_subj = [], collections.defaultdict(list)
    for r in rows:
        meta = split_id(r["problem_id"])
        d, why = decide(r["checks"], int(r.get("retry", 0)))
        p = {"problem_id": r["problem_id"], "decision": d, "reasons": why, **meta}
        probs.append(p); by_subj[(meta["cohort"], meta["subject"])].append(p)
    subjects = {}
    for (c, s), ps in sorted(by_subj.items()):
        if any(p["decision"] == "재생성" for p in ps):
            st = "재생성 대기"
        elif any(p["decision"] == "검수 대기" for p in ps):
            st = "예비분"
        else:
            st = "게시"
        subjects[f"{c}-{s}"] = st
    final = [p for p in probs if p["decision"] != "재생성"]
    held = sum(p["decision"] == "검수 대기" for p in final)
    ratio = held / len(final) if final else 0.0
    day = {"problems": len(final), "held": held, "hold_ratio": round(ratio, 3),
           "alert": "주의" if ratio > HOLD_LIMIT else None,
           "reserve_needed": sorted(k for k, v in subjects.items() if v == "예비분")}
    return {"problems": probs, "subjects": subjects, "day": day}


def log_lines(rows, result, at=None):
    """최종 판정(재생성 아닌 것)만 verify_log 줄로. '재생성'은 다시 검증한 뒤 기록한다."""
    at = at or dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).isoformat(timespec="seconds")
    dec = {p["problem_id"]: p["decision"] for p in result["problems"]}
    out = []
    for r in rows:
        d = dec[r["problem_id"]]
        if d == "재생성":
            continue
        checks = {k: r["checks"].get(k, "해당 없음") for k in NEED}
        checks.update({k: v for k, v in r["checks"].items() if k not in checks})
        out.append({"date": split_id(r["problem_id"])["date"], "problem_id": r["problem_id"], "checks": checks,
                    "result": "게시" if d == "게시" else "보류", "retry": int(r.get("retry", 0)), "at": at})
    return out


def main(argv):
    rows = json.load(open(argv[0], encoding="utf-8"))
    res = judge(rows)
    for p in res["problems"]:
        print(json.dumps({"id": p["problem_id"], "판정": p["decision"], "사유": p["reasons"]}, ensure_ascii=False))
    print(json.dumps({"과목": res["subjects"], "하루": res["day"]}, ensure_ascii=False))
    if "--log" in argv:
        path = argv[argv.index("--log") + 1]
        with open(path, "a", encoding="utf-8") as f:
            for line in log_lines(rows, res):
                f.write(json.dumps(line, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
