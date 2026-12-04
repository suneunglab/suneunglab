"""운영 텔레그램 알림 발송(B-17, 70행 — 07 운영규칙 4절 등급, T3 권장안: 긴급·주의는 즉시, 정보는 하루 1번 묶음).
- 토큰은 환경변수 TELEGRAM_BOT_TOKEN(GitHub Secrets)에서만 읽고 출력하지 않는다. 채널 번호는 TELEGRAM_CHAT_ID 또는
  비공개 상태 폴더의 telegram.json(telegram_setup.py가 저장)에서 읽는다. 둘 중 하나라도 없으면 아무것도 보내지 않고 끝낸다(종료 0).
- 출력은 보낸 건수·HTTP 상태만(알림 문구·토큰·채널 번호는 로그에 쓰지 않는다).
사용: python crawler/tools/notify.py --alerts STATE/alerts.txt [--state STATE] [--test] [--dry-run]"""
import argparse, json, os, sys
import requests

API = "https://api.telegram.org/bot{token}/sendMessage"


def chat_id(state):
    cid = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not cid and state and os.path.exists(os.path.join(state, "telegram.json")):
        cid = str(json.load(open(os.path.join(state, "telegram.json"), encoding="utf-8")).get("chat_id", "")).strip()
    return cid


def messages(lines, today=""):
    """[긴급]·[주의]는 한 줄씩 즉시, [정보]는 하루 1번 묶음(T3)."""
    urgent = [l for l in lines if l.startswith(("[긴급]", "[주의]"))]
    info = [l for l in lines if l.startswith("[정보]")]
    out = list(urgent)
    if info:
        out.append(f"[정보] 수능랩 공지 수집 {today} — {len(info)}건\n" + "\n".join("· " + l[len('[정보] '):] for l in info))
    return out


def send(text, token, cid, session=requests):
    r = session.post(API.format(token=token), data={"chat_id": cid, "text": text[:4000], "disable_web_page_preview": "true"}, timeout=20)
    return r.status_code


def main(argv=None, session=requests):
    ap = argparse.ArgumentParser()
    ap.add_argument("--alerts", default="")
    ap.add_argument("--state", default="")
    ap.add_argument("--test", action="store_true", help="시험 알림 3종(긴급·주의·정보) 발송")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args(argv)
    token, cid = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip(), chat_id(a.state)
    if a.test:
        msgs = ["[긴급] 시험 알림 — 수능랩 운영 채널 연결 확인(실제 장애 아님)",
                "[주의] 시험 알림 — 3일 연속 이상 감지 문구 형식",
                "[정보] 시험 알림 — 하루 1번 묶음 형식"]
    else:
        lines = [l.strip() for l in open(a.alerts, encoding="utf-8")] if a.alerts and os.path.exists(a.alerts) else []
        msgs = messages([l for l in lines if l], os.environ.get("TODAY", ""))
    if not msgs:
        print("notify: 보낼 알림 0건"); return 0
    if a.dry_run or not token or not cid:
        print(f"notify: 발송 안 함({'시험 실행' if a.dry_run else '토큰 또는 채널 번호 없음'}) — 대상 {len(msgs)}건"); return 0
    codes = [send(m, token, cid, session) for m in msgs]
    ok = sum(c == 200 for c in codes)
    print(f"notify: 보냄 {ok}/{len(msgs)}건, HTTP {sorted(set(codes))}")
    return 0 if ok == len(msgs) else 1


if __name__ == "__main__":
    sys.exit(main())
