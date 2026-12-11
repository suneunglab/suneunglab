"""운영자 상태 보고서(비공개, B-26 — 계획서 88행, 설계 03 9절 X2·X3·X6, 07 4절).

공개 사이트에 넣지 않는다. 비공개 저장소(suneunglab/suneunglab-crawler-test, 결정 11) 안의 파일만 읽고 거기에 쓴다.
  읽기: crawler-state/crawl_status.json·streak.json(X3), review/·reserve/(X2, generator/publish/queue.py),
        logs/verify/YYYY-MM-DD.jsonl(생성 결과, 06 10-1절)
  쓰기: ops/status.md(운영자 상태 한 장), ops/history.jsonl(날짜별 수집 요약 — 7일 성공률용, 같은 날은 덮어씀)
출력(표준 출력): X6 하루 요약 한 줄 — 개수만(공지 제목·본문·문항 글자 없음).
사용: python tools/ops_status.py --private <비공개 저장소 경로> [--today YYYY-MM-DD]"""
import argparse, datetime as dt, glob, json, os, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
KST = dt.timezone(dt.timedelta(hours=9))
SUBJECTS = ("korean", "math", "english", "history", "social", "science")
PER_DAY = 18           # 하루 게시 목표 = 3트랙 × 6과목(07 1절) — 2트랙 기간에는 12
RESERVE_NEED = 7       # 예비분 7일(07 3절)


def _load(p, default):
    try:
        return json.load(open(p, encoding="utf-8"))
    except (OSError, ValueError):
        return default


def guard(private):
    a, b = os.path.realpath(private), os.path.realpath(ROOT)
    # Actions에서는 비공개 저장소를 공개 작업 폴더 아래(_private)에 따로 받는다 — 그 폴더가 별도 git 저장소면 허용(2026-12-11 첫 실행에서 발견)
    separate = a != b and os.path.isdir(os.path.join(a, ".git"))
    if (a == b or a.startswith(b + os.sep)) and not separate:
        raise SystemExit("비공개 저장소 경로를 주세요 — 공개 저장소 안에는 운영자 상태를 쓰지 않습니다(08 4절)")


def crawler_part(private, today):
    st = _load(os.path.join(private, "crawler-state", "crawl_status.json"), {})
    sk = _load(os.path.join(private, "crawler-state", "streak.json"), {})
    srcs = [s for s in st.get("sources", []) if not s.get("fallback_of")]
    ok = sum(s.get("result") == "ok" for s in srcs)
    hist_p = os.path.join(private, "ops", "history.jsonl")
    hist = {}
    if os.path.exists(hist_p):
        for line in open(hist_p, encoding="utf-8"):
            if line.strip():
                h = json.loads(line); hist[h["date"]] = h
    if srcs:
        hist[today] = {"date": today, "ok": ok, "total": len(srcs), "new": st.get("new", 0), "run_at": st.get("run_at")}
    week = [hist[d] for d in sorted(hist)[-7:]]
    rate7 = (sum(h["ok"] for h in week) / sum(h["total"] for h in week)) if week and sum(h["total"] for h in week) else None
    rows = []
    for s in srcs:
        e = sk.get(s["id"], {})
        rows.append({"id": s["id"], "org": s.get("org", ""), "board": s.get("board", ""), "result": s.get("result"),
                     "items": s.get("items", 0), "streak": e.get("days", 0), "last_ok": e.get("last_ok") or "-",
                     "robots": s.get("robots", "-"), "error": (s.get("error") or "")[:60]})
    return {"run_at": st.get("run_at"), "ok": ok, "total": len(srcs), "new": st.get("new", 0), "saved": st.get("total_saved"),
            "rate7": rate7, "days7": len(week), "rows": rows, "history": [hist[d] for d in sorted(hist)]}


def review_part(private, today):
    from generator.publish import queue
    items = queue.list_review(private)
    t = dt.date.fromisoformat(today)
    ages = [(t - dt.date.fromisoformat(p.parent.name)).days for p in items]
    by_date = {}
    for p in items:
        by_date[p.parent.name] = by_date.get(p.parent.name, 0) + 1
    res = {}
    base = os.path.join(private, "reserve")
    for c in sorted(os.listdir(base)) if os.path.isdir(base) else []:
        for s in SUBJECTS:
            res[f"{c}-{s}"] = queue.reserve_count(private, c, s)
    return {"waiting": len(items), "oldest_days": max(ages) if ages else 0, "by_date": by_date,
            "reserve": res, "reserve_low": {k: v for k, v in res.items() if v < RESERVE_NEED}}


def generation_part(private):
    logs = sorted(glob.glob(os.path.join(private, "logs", "verify", "20*.jsonl")))
    if not logs:
        return {"last_at": None, "date": None, "posted": 0, "held": 0}
    lines = [json.loads(l) for l in open(logs[-1], encoding="utf-8") if l.strip()]
    return {"last_at": max((l["at"] for l in lines), default=None), "date": os.path.basename(logs[-1])[:10],
            "posted": sum(l["result"] == "게시" for l in lines), "held": sum(l["result"] == "보류" for l in lines)}


def summary_line(cr, rv, gen, today):
    """X6 하루 요약(07 4절 '정보' 묶음용) — 실패가 없으면 짧게."""
    fail = cr["total"] - cr["ok"]
    g = (f"생성 {gen['date']} 게시 {gen['posted']}·보류 {gen['held']}" if gen["date"] else "생성 기록 없음(B-24 연결 전)")
    q = f"검수 대기 {rv['waiting']}건" + (f"(가장 오래 {rv['oldest_days']}일)" if rv["waiting"] else "")
    return f"[{today}] 수집 {cr['ok']}/{cr['total']} 정상·신규 {cr['new']}" + (f"·실패 {fail}곳" if fail else "") + f" / {g} / {q}"


def render(cr, rv, gen, today, line):
    pct = lambda x: "-" if x is None else f"{x * 100:.0f}%"
    out = [f"# 운영자 상태 — {today} (비공개, 자동 생성)", "",
           "- 만든 도구: 공개 저장소 `tools/ops_status.py`(B-26). 이 파일은 비공개 저장소에만 둔다(공개 금지).",
           f"- 오늘 요약(X6): {line}", "",
           "## 1. 크롤러(X3)", "",
           f"- 마지막 수집: {cr['run_at'] or '-'} · 정상 {cr['ok']}/{cr['total']} · 신규 {cr['new']} · 누적 {cr['saved'] if cr['saved'] is not None else '-'}",
           f"- 최근 {cr['days7']}일 성공률: {pct(cr['rate7'])} (대상별 정상 횟수 ÷ 전체)", "",
           "| 대상 | 기관 | 게시판 | 결과 | 신규 | 연속 이상(일) | 마지막 정상 | robots | 오류 |", "|---|---|---|---|---|---|---|---|---|"]
    for r in cr["rows"]:
        warn = " ⚠" if r["streak"] >= 3 else ""
        out.append(f"| {r['id']} | {r['org']} | {r['board']} | {r['result']} | {r['items']} | {r['streak']}{warn} | {r['last_ok']} | {r['robots']} | {r['error']} |")
    out += ["", "## 2. 검수 대기·예비분(X2)", "",
            f"- 검수 대기 {rv['waiting']}건" + (f", 가장 오래된 것 {rv['oldest_days']}일" if rv["waiting"] else "") + " — `review/{날짜}/`",
            *[f"  - {d}: {n}건" for d, n in sorted(rv["by_date"].items())],
            f"- 예비분 7일 미만: {', '.join(f'{k} {v}' for k, v in rv['reserve_low'].items()) or '없음'}" + ("" if rv["reserve"] else " (예비분 폴더 없음 — B-24 연결 전)"), "",
            "## 3. 생성(X6)", "",
            f"- 마지막 생성·검증 기록: {gen['last_at'] or '없음'}" + (f" ({gen['date']} — 게시 {gen['posted']}·보류 {gen['held']}, 목표 {PER_DAY})" if gen["date"] else ""), "",
            "## 4. 날짜별 수집 기록(최근 14일)", "", "| 날짜 | 정상/전체 | 신규 |", "|---|---|---|",
            *[f"| {h['date']} | {h['ok']}/{h['total']} | {h['new']} |" for h in cr["history"][-14:]], ""]
    return "\n".join(out)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--private", required=True)
    ap.add_argument("--today", default=dt.datetime.now(KST).date().isoformat())
    a = ap.parse_args(argv)
    guard(a.private)
    cr, rv, gen = crawler_part(a.private, a.today), review_part(a.private, a.today), generation_part(a.private)
    line = summary_line(cr, rv, gen, a.today)
    os.makedirs(os.path.join(a.private, "ops"), exist_ok=True)
    with open(os.path.join(a.private, "ops", "history.jsonl"), "w", encoding="utf-8") as f:
        for h in cr["history"]:
            f.write(json.dumps(h, ensure_ascii=False) + "\n")
    with open(os.path.join(a.private, "ops", "status.md"), "w", encoding="utf-8") as f:
        f.write(render(cr, rv, gen, a.today, line))
    print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
