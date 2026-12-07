"""검수 대기·예비분 큐(04 10-1절, 07 3절, 08 4절). 위치는 **비공개 저장소**(suneunglab/suneunglab-crawler-test, 결정 11)
루트를 인자로 받는다 — 공개 저장소에서는 .gitignore·precommit_check가 review/·reserve/를 막는다.

  review/{YYYY-MM-DD}/{problem_id}.md   검수 대기 1문항(머리말 YAML: 사유·상태 + 본문 = 문항 YAML)
  review/_done/{YYYY-MM-DD}/…           사람 검수 뒤 처리한 것(상태: 게시·새로 씀·폐기, 처리일)
  reserve/{코호트}/{과목}/{만든날}-{번호}.yaml   예비분 subject 블록 1세트(검증 통과분만, 복습형)

출력은 개수·경로만(문항 글자 미출력)."""
import datetime as dt, os, shutil
from pathlib import Path
import yaml

KST = dt.timezone(dt.timedelta(hours=9))


def _today():
    return dt.datetime.now(KST).date().isoformat()


def put_review(root, problem_id, date, problem, reasons):
    p = Path(root) / "review" / date / f"{problem_id}.md"
    p.parent.mkdir(parents=True, exist_ok=True)
    head = {"problem_id": problem_id, "date": date, "reasons": list(reasons), "status": "검수 대기", "queued": _today()}
    body = yaml.safe_dump(problem, allow_unicode=True, sort_keys=False)
    p.write_text("---\n" + yaml.safe_dump(head, allow_unicode=True, sort_keys=False) + "---\n" + body, encoding="utf-8")
    return p


def _read(p):
    t = p.read_text(encoding="utf-8")
    _, head, body = t.split("---\n", 2)
    return yaml.safe_load(head), yaml.safe_load(body)


def list_review(root):
    base = Path(root) / "review"
    return sorted(p for p in base.glob("20*/*.md")) if base.exists() else []


def resolve(root, path, action, today=None):
    """action: 게시(사람 검수 통과 — 배지 '사람 검수(날짜)') · 새로 씀 · 폐기. 처리 기록과 함께 _done으로 옮긴다."""
    if action not in ("게시", "새로 씀", "폐기"):
        raise ValueError(action)
    path = Path(path); head, body = _read(path)
    head.update({"status": action, "resolved": today or _today()})
    dst = Path(root) / "review" / "_done" / head["date"] / path.name
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text("---\n" + yaml.safe_dump(head, allow_unicode=True, sort_keys=False) + "---\n"
                   + yaml.safe_dump(body, allow_unicode=True, sort_keys=False), encoding="utf-8")
    path.unlink()
    try:
        path.parent.rmdir()
    except OSError:
        pass
    return dst, body if action == "게시" else None


def put_reserve(root, cohort, subject, block, made=None):
    d = Path(root) / "reserve" / str(cohort) / subject
    d.mkdir(parents=True, exist_ok=True)
    made = made or _today()
    n = 1 + sum(1 for p in d.glob(f"{made}-*.yaml"))
    p = d / f"{made}-{n}.yaml"
    p.write_text(yaml.safe_dump(block, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return p


def reserve_count(root, cohort, subject):
    d = Path(root) / "reserve" / str(cohort) / subject
    return len(list(d.glob("*.yaml"))) if d.exists() else 0


def take_reserve(root, cohort, subject):
    """가장 오래된 예비분 1세트를 꺼낸다(파일 삭제). 없으면 None — 07 3절: 쓴 만큼 다음 날 다시 채운다."""
    d = Path(root) / "reserve" / str(cohort) / subject
    files = sorted(d.glob("*.yaml")) if d.exists() else []
    if not files:
        return None
    block = yaml.safe_load(files[0].read_text(encoding="utf-8")); files[0].unlink()
    return block


def reserve_report(root, cohorts, subjects, need=7):
    """매주 일요일 점검(07 3절): 7일분 미만인 트랙·과목."""
    return {f"{c}-{s}": reserve_count(root, c, s) for c in cohorts for s in subjects if reserve_count(root, c, s) < need}
