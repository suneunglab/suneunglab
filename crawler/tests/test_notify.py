"""B-17 알림 발송 오프라인 시험(실제 텔레그램 발송 없음)."""
import os, sys, json, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "tools"))
import notify, telegram_setup


class R:
    def __init__(self, code=200, body=None): self.status_code, self._b = code, body or {}
    def json(self): return self._b


class S:
    def __init__(self, code=200, body=None): self.posts, self.code, self.body = [], code, body
    def post(self, url, data=None, timeout=0): self.posts.append((url, data)); return R(self.code)
    def get(self, url, timeout=0, params=None): return R(200, self.body)


lines = ["[주의] 인천광역시교육청 학력평가자료: 3일 연속 zero_match — 확인 필요 (https://example.org/a)",
         "[정보] 충청북도교육청 보도자료: 오늘 http_error — 연속 1일", "[정보] 서울대학교 입학 공지: 오늘 zero_match — 연속 2일"]
m = notify.messages(lines, "2026-12-05")
assert len(m) == 2 and m[0].startswith("[주의]") and m[1].startswith("[정보] 수능랩 공지 수집 2026-12-05 — 2건"), m
with tempfile.TemporaryDirectory() as d:
    p = os.path.join(d, "alerts.txt"); open(p, "w", encoding="utf-8").write("\n".join(lines))
    for k in ("TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"): os.environ.pop(k, None)
    s = S(); assert notify.main(["--alerts", p], s) == 0 and not s.posts            # 토큰 없으면 보내지 않음
    os.environ["TELEGRAM_BOT_TOKEN"] = "TEST"; json.dump({"chat_id": -100123}, open(os.path.join(d, "telegram.json"), "w"))
    s = S(); assert notify.main(["--alerts", p, "--state", d], s) == 0 and len(s.posts) == 2 and s.posts[0][1]["chat_id"] == "-100123"
    s = S(); assert notify.main(["--test", "--state", d], s) == 0 and len(s.posts) == 3
    s = S(500); assert notify.main(["--test", "--state", d], s) == 1
    s = S(); assert notify.main(["--alerts", os.path.join(d, "없음.txt"), "--state", d], s) == 0 and not s.posts
    upd = {"result": [{"channel_post": {"chat": {"id": -100999, "type": "channel"}}}, {"message": {"chat": {"id": 5, "type": "private"}}}]}
    assert telegram_setup.find(upd) == [-100999]
    assert telegram_setup.find({'result': [{'update_id': 1, 'message': {'chat': {'id': 5, 'type': 'private'}, 'forward_origin': {'type': 'channel', 'chat': {'id': -100777, 'type': 'channel'}}}}]}) == [-100777]   # 전달 방식
    s = S(body=upd); assert telegram_setup.main(["--state", d], s) == 0 and json.load(open(os.path.join(d, "telegram.json")))["chat_id"] == -100999 and not s.posts
    s = S(body=upd); assert telegram_setup.main([], s) == 0 and len(s.posts) == 1      # 상태 폴더 없으면 채널에 안내
    s = S(body={"result": []}); assert telegram_setup.main([], s) == 1
    os.environ.pop("TELEGRAM_BOT_TOKEN")
print("ALL PASS — 알림 묶음(T3)·토큰 없으면 미발송·상태 파일 채널 번호·시험 3종·실패 코드·채널 번호 찾기·저장/안내")
