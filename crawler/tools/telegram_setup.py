"""운영 채널 번호 찾기(B-17, 70행). 봇을 채널 관리자로 넣고 채널에 글을 1개 올린 뒤 실행한다.
getUpdates에서 봇이 받은 채널 글(channel_post)의 채널 번호를 찾아
① 비공개 상태 폴더가 있으면 telegram.json에 저장(공개 저장소에는 쓰지 않음)하고
② 없으면 그 채널에 번호 안내 메시지를 보내 Paul이 Secrets(TELEGRAM_CHAT_ID)에 넣게 한다.
로그에는 찾은 채널 수와 저장 방식만 쓴다(번호·토큰·채널 이름 미출력, Actions에서는 ::add-mask::)."""
import argparse, json, os, sys
import requests


def find(updates):
    seen = []
    for u in updates.get("result", []):
        ch = (u.get("channel_post") or u.get("my_chat_member") or {}).get("chat") or {}
        m = u.get("message") or {}   # 대안(2026-12-11): 채널 글을 봇 1:1 대화로 '전달'하면 원래 채널 정보가 붙어 온다
        fwd = (m.get("forward_origin") or {}).get("chat") or m.get("forward_from_chat") or {}
        for c in (ch, fwd):
            if c.get("type") == "channel" and c.get("id") not in seen:
                seen.append(c.get("id"))
    return seen


def main(argv=None, session=requests):
    ap = argparse.ArgumentParser(); ap.add_argument("--state", default=""); a = ap.parse_args(argv)
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        print("setup: TELEGRAM_BOT_TOKEN 없음"); return 1
    # 진단(2026-12-11): 봇 사용자 이름(공개 정보)·웹훅 설정 여부·대기 건수만 출력
    try:
        me = session.get(f"https://api.telegram.org/bot{token}/getMe", timeout=20).json().get("result", {})
        wh = session.get(f"https://api.telegram.org/bot{token}/getWebhookInfo", timeout=20).json().get("result", {})
        print(f"setup: 봇 @{me.get('username')}, 웹훅 {'있음' if wh.get('url') else '없음'}, 대기 {wh.get('pending_update_count')}")
    except Exception as e:
        print(f"setup: 진단 실패 {type(e).__name__}")
    # allowed_updates를 명시(채널 글·봇 권한 변경) — 2026-12-11 첫 실행 0개 진단
    r = session.get(f"https://api.telegram.org/bot{token}/getUpdates",
                    params={"allowed_updates": json.dumps(["channel_post", "my_chat_member", "message"])}, timeout=20)
    if r.status_code != 200:
        print(f"setup: getUpdates HTTP {r.status_code}"); return 1
    data = r.json()
    kinds = sorted({k for u in data.get("result", []) for k in u if k != "update_id"})
    print(f"setup: 받은 업데이트 {len(data.get('result', []))}건, 종류 {kinds}")   # 건수·종류만(내용 미출력)
    ids = find(data)
    print(f"setup: 찾은 채널 {len(ids)}개")
    if len(ids) != 1:
        print("setup: 채널이 1개가 아님 — 봇을 운영 채널 관리자로 넣고 채널에 글을 1개 올린 뒤 다시 실행"); return 1
    cid = ids[0]
    if os.environ.get("GITHUB_ACTIONS"):
        print(f"::add-mask::{cid}")
    if a.state and os.path.isdir(a.state):
        json.dump({"chat_id": cid}, open(os.path.join(a.state, "telegram.json"), "w", encoding="utf-8"))
        print("setup: 비공개 상태 저장소에 저장함"); return 0
    s = session.post(f"https://api.telegram.org/bot{token}/sendMessage",
                     data={"chat_id": cid, "text": f"수능랩 운영 채널 번호: {cid}\nGitHub Secrets에 이름 TELEGRAM_CHAT_ID로 이 숫자를 넣어 주세요(PRIVATE_REPO_TOKEN을 등록하면 이 단계 없이 자동 저장됩니다)."}, timeout=20)
    print(f"setup: 채널에 번호 안내 보냄(HTTP {s.status_code}) — 비공개 상태 저장소 없음"); return 0 if s.status_code == 200 else 1


if __name__ == "__main__":
    sys.exit(main())
