"""E-6 시험일 발표 자동 확정(04_데이터모델 v1.0 11-1절 E-6, 확인 결과 E1 — 2026-10-18 권고안).
B-30, 2026-12-10(계획서 76~77행 몫 앞당김).

흐름
  1. 수집기(crawler/run.py)가 남긴 비공개 kice_signals.json에서, 제목에 '{학년도}학년도 대학수학능력시험(또는 수능)'과
     '시행'이 함께 있는 교육부 공지를 후보로 잡는다.
  2. 그 학년도가 data/exam_years.yaml에 '예상'으로 있으면 원문(공지 상세)을 읽어 제목 날짜와 본문 날짜를 뽑는다.
  3. 제목의 시험일과 본문의 시험일이 같고(본문 시험일 후보가 하나뿐), 본문에서 성적 통지일도 하나 뽑히면
     → exam_years.yaml을 '확정'으로 바꾸고(exam_date·result_date·announced·source) data/exam_changes.yaml에 한 줄 남긴다.
     그렇지 않으면 바꾸지 않고 '검토 필요'로 알린다(E1: 제목·본문 날짜가 같을 때만 자동 확정).
  4. 알림은 비공개 alerts.txt 끝에 붙인다(텔레그램 발송 단계가 읽음). 한 번 판정한 공지는 비공개 exam_confirm.json에 남겨 다시 읽지 않는다.

출력 규칙(07 운영규칙): 로그에는 공지 번호·주소·판정·사유 코드만 쓴다. 공지 제목·본문·요약은 출력하지 않는다.
사용: python tools/exam_date_confirm.py --signals <state>/kice_signals.json --data data --state <state> [--apply]
  --apply 없이 실행하면 판정만 출력하고 파일은 바꾸지 않는다(시험용).
"""
import argparse, datetime as dt, json, os, re, sys

TITLE_HIT = re.compile(r"(20\d\d)\s*학년도\s*(?:대학수학능력시험|수능)")
D_FULL = re.compile(r"(20\d\d)\s*[년.]\s*(\d{1,2})\s*[월.]\s*(\d{1,2})\s*일?")
D_SHORT = re.compile(r"(?<![\d.])(\d{1,2})\s*월\s*(\d{1,2})\s*일")
SCORE_CTX = re.compile(r"성적|통지")
EXAM_CTX = re.compile(r"수능|수학능력시험|시행|실시|시험일")
ORG_OK = ("교육부",)   # E-6: 교육부 보도자료만 자동 확정 근거로 쓴다


def dates_in(text, base_year):
    """문장 하나에서 날짜 목록. 연도가 없으면 base_year(시험 시행 연도)로 본다."""
    out, used = [], []
    for m in D_FULL.finditer(text):
        try:
            out.append(dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))); used.append(m.span())
        except ValueError:
            pass
    for m in D_SHORT.finditer(text):
        if any(a <= m.start() < b for a, b in used):
            continue
        try:
            out.append(dt.date(base_year, int(m.group(1)), int(m.group(2))))
        except ValueError:
            pass
    return out


def in_exam_window(d, run_year):
    """수능은 시행 연도 11월(코로나 해 2020-12-03 예외) → 11/1~12/10."""
    return d.year == run_year and (d.month == 11 or (d.month == 12 and d.day <= 10))


def in_score_window(d, run_year):
    return d.year == run_year and d.month == 12


def sentences(text):
    return [s for s in re.split(r"(?<=[.。!?])\s+|\n+", text) if s.strip()]


def judge(title, body, year):
    """→ (판정, 사유, 값). 판정: confirm / review. 값: {exam_date, result_date}."""
    run_year = year - 1
    t_exam = sorted({d for d in dates_in(title, run_year) if in_exam_window(d, run_year)})
    b_exam, b_score = set(), set()
    for s in sentences(body or ""):
        ds = dates_in(s, run_year)
        if SCORE_CTX.search(s):
            b_score |= {d for d in ds if in_score_window(d, run_year)}
        elif EXAM_CTX.search(s):
            b_exam |= {d for d in ds if in_exam_window(d, run_year)}
    if not body:
        return "review", "body_unreadable", {}
    if len(t_exam) != 1:
        return "review", "title_date_missing" if not t_exam else "title_date_many", {}
    if len(b_exam) != 1:
        return "review", "body_date_missing" if not b_exam else "body_date_many", {}
    if t_exam[0] != next(iter(b_exam)):
        return "review", "title_body_mismatch", {}
    if len(b_score) != 1:
        return "review", "score_date_missing" if not b_score else "score_date_many", {}
    return "confirm", "match", {"exam_date": t_exam[0], "result_date": next(iter(b_score))}


def body_text(html):
    from bs4 import BeautifulSoup
    soup = BeautifulSoup(html, "html.parser")
    for t in soup(["script", "style", "nav", "header", "footer"]):
        t.decompose()
    return soup.get_text("\n")


def fetch_body(url):
    """robots·5초 간격(05 C2·C3)을 지키며 원문을 읽는다. 실패하면 None."""
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "crawler"))
    from core import net
    s = net.session()
    ok, _ = net.Robots(s).allowed(url)
    if not ok:
        return None
    html, err = net.fetch(s, url)
    return body_text(html) if html else None


WD = "월화수목금토일"


def fmt(d):
    return f"{d.isoformat()}({WD[d.weekday()]})"


def year_block(lines, year):
    """exam_years.yaml에서 '- year: {year}' 블록의 (시작, 끝) 줄 번호."""
    start = next((i for i, l in enumerate(lines) if re.match(rf"-\s*year:\s*{year}\s*$", l.split("#")[0].rstrip())), None)
    if start is None:
        return None
    end = next((i for i in range(start + 1, len(lines)) if lines[i].startswith("- ")), len(lines))
    return start, end


def set_key(lines, rng, key, value):
    for i in range(*rng):
        if re.match(rf"\s+{key}:", lines[i]):
            indent = re.match(r"(\s+)", lines[i]).group(1)
            lines[i] = f"{indent}{key}: {value}\n"
            return
    raise KeyError(f"{key} 없음")


def read_years(path):
    import yaml
    return {r["year"]: r for r in yaml.safe_load(open(path, encoding="utf-8"))}


def apply_confirm(data_dir, year, vals, sig, today):
    yp = os.path.join(data_dir, "exam_years.yaml")
    lines = open(yp, encoding="utf-8").readlines()
    rng = year_block(lines, year)
    before = read_years(yp)[year]
    for k, v in (("exam_date", vals["exam_date"].isoformat()), ("result_date", vals["result_date"].isoformat()),
                 ("status", "확정"), ("announced", sig["posted"] or today), ("source", sig["url"]),
                 ("source_org", "교육부"), ("note", f"교육부 발표 자동 확정(E-6, {today})")):
        set_key(lines, rng, k, v)
    open(yp, "w", encoding="utf-8").writelines(lines)
    cp = os.path.join(data_dir, "exam_changes.yaml")
    old = str(before.get("exam_date"))
    entry = (f"- date: {sig['posted'] or today}\n  year: {year}\n  item: 시험일·성적 통지일 발표\n"
             f"  before: \"예상 {old}\"\n  after: \"{fmt(vals['exam_date'])} · 성적 {fmt(vals['result_date'])}\"\n"
             f"  org: 교육부\n  title: \"{year}학년도 수능 시행일 발표(자동 확정)\"\n  url: \"{sig['url']}\"\n")
    with open(cp, "a", encoding="utf-8") as f:
        f.write(entry)


def run(signals_path, data_dir, state_dir, apply=False, fetch=fetch_body, today=None):
    today = today or dt.date.today().isoformat()
    sig_all = json.load(open(signals_path, encoding="utf-8")).get("signals", []) if os.path.exists(signals_path) else []
    seen_p = os.path.join(state_dir, "exam_confirm.json")
    seen = json.load(open(seen_p, encoding="utf-8")) if os.path.exists(seen_p) else {}
    years = read_years(os.path.join(data_dir, "exam_years.yaml"))
    results, msgs = [], []
    for sig in sig_all:
        m = TITLE_HIT.search(sig.get("title", ""))
        if not (sig.get("kind") in ("plan", "exam_date") and m and "시행" in sig["title"] and any(o in sig.get("org", "") for o in ORG_OK)):
            continue
        year = int(m.group(1))
        if sig["id"] in seen:
            continue
        row = years.get(year)
        if row is None:
            verdict, why, vals = "review", "year_not_in_data", {}
        elif row["status"] == "확정":
            # 이미 확정: 날짜가 바뀌는 발표(E-8 연기 등)는 자동으로 바꾸지 않는다
            verdict, why, vals = "skip", "already_confirmed", {}
        else:
            verdict, why, vals = judge(sig["title"], fetch(sig["url"]), year)
        if verdict == "confirm" and apply:
            apply_confirm(data_dir, year, vals, sig, today)
            years = read_years(os.path.join(data_dir, "exam_years.yaml"))
        if verdict == "confirm":
            msgs.append(f"[정보] {year}학년도 수능 시험일 자동 확정: {vals['exam_date']} · 성적 {vals['result_date']} ({sig['url']})")
        elif verdict == "review":
            msgs.append(f"[검토 필요] {year}학년도 수능 시험일 발표 후보 — 자동 확정 안 함({why}) ({sig['url']})")
        results.append({"id": sig["id"], "year": year, "verdict": verdict, "why": why, "url": sig["url"]})
        if apply and verdict != "skip":
            seen[sig["id"]] = {"year": year, "verdict": verdict, "why": why, "at": today}
    if apply:
        os.makedirs(state_dir, exist_ok=True)
        json.dump(seen, open(seen_p, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        if msgs:
            with open(os.path.join(state_dir, "alerts.txt"), "a", encoding="utf-8") as f:
                f.write("\n".join(msgs) + "\n")
    return results, msgs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--signals", required=True)
    ap.add_argument("--data", default="data")
    ap.add_argument("--state", required=True)
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    data, st = os.path.realpath(a.data), os.path.realpath(a.state)
    if st == data or st.startswith(data + os.sep):
        raise SystemExit("--state는 공개 data/ 밖(비공개 상태 폴더)이어야 합니다")
    results, _ = run(a.signals, a.data, a.state, apply=a.apply)
    for r in results:   # 번호·학년도·판정·사유·주소만(제목·본문 출력 금지)
        print(f"exam_confirm: id={r['id']} year={r['year']} verdict={r['verdict']} why={r['why']} url={r['url']}")
    print(f"exam_confirm: candidates={len(results)} confirm={sum(r['verdict']=='confirm' for r in results)} "
          f"review={sum(r['verdict']=='review' for r in results)}")


if __name__ == "__main__":
    main()
