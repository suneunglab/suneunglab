# crawler — 수능랩 공지 수집기 core v1.0 (B-14, 2026-11-25)

- 시제품 v0.2(2026-11-11, 비공개 저장소 `suneunglab-crawler-test`·PC `repo\crawler\`)를 운영용 모듈로 올렸다. 수집 규칙은 그대로다.
  - 목록의 제목·날짜·링크만 수집한다(본문·첨부 미수집, C1).
  - robots.txt는 우리 UA 규칙과 `*` 규칙 중 엄격한 쪽을 따른다(C2).
  - 같은 호스트는 5초 간격(C3), UA를 공개하고(C4), 우회하지 않는다(C5).
- 명세: 02_설계 `05_크롤러명세.md` v1.0의 4·5·9·10·11절, `07_운영규칙.md` 4절(알림 등급), `08_기술스택.md` 4절(저장소 구분).

## 바뀐 점(v0.2 → v1.0)
| 항목 | v0.2 | v1.0 |
|---|---|---|
| 3일 연속 이상 알림 | `[긴급]` | **`[주의]`**. 긴급은 게시 0건·저작권 신고일 때만이고 생성·게시 쪽에서 낸다. 하루만 이상이면 `[정보]` |
| 상태 파일(`streak.json`·`crawl_status.json`·`alerts.txt`) | 공지와 같은 폴더(Actions 캐시) | **비공개 저장소**의 `--state` 폴더. 공개 저장소 안 경로를 주면 멈춘다 |
| 공지 파일 | 실행한 달 기준, 자체 형식 | **`data/notices/{YYYY}/{MM}.jsonl`(게시 월 기준) + `content/schema/notice.schema.json` 형식**(org·board 영문 약칭, posted, summary, first_seen·last_seen) |
| 이어 쓰기 | 그 달 파일만 | 저장된 모든 달을 읽어 id로 합친다. 새 글은 추가하고, 같은 글은 last_seen만 고치고, 제목·날짜가 바뀌면 덮어쓴다(first_seen은 유지) |
| 구조 | `crawl.py` 한 파일 | `core/`(net·extract·model·store·state·alerts·adapter) + `run.py` |

## 파일
- `run.py`: 실행
- `sources.yaml`: 운영 대상 8곳. `org_id`·`board_id`는 공지 파일의 약칭이다.
- `keywords.yaml`: 05 7-2절 키워드 사전
- `categories.yaml`: 05 9절 분류표
- `core/adapter.py`: 어댑터 틀. 일반 게시판은 설정만으로 동작한다.
- `adapters/`(B-15, 2026-11-26): 특수 어댑터. 계획서 66~68행이 적은 경로를 따랐다.
  - `moe`: 교육부 보도자료. 상세 주소 규칙을 적용하고, 여러 쪽(`pages`·`page_param`)을 수집한다.
  - `kcue`: 대교협 보도자료. 어디가 링크는 뺀다(결정 16).
  - `kice`: 평가원 소식 감지(05 7-3). 평가원 누리집은 수집하지 않는다. `kice_watch: true`인 교육부·대교협 공지 제목에서 아래 소식을 감지한다.
    - 감지 대상: 시행계획, 시험일, 채점 결과·성적 통지, 모의평가
    - 감지하면 분류를 보정하고, 비공개 `kice_signals.json`에 신호를 남긴다.
    - 시행계획·시험일이면 `[정보]` 알림을 낸다. 제목에 '11월 18일(목)에 시행'처럼 날짜와 '시행'이 함께 있어도 시험일로 본다(B-30).
    - 시험일 자동 확정(E-6, B-30): 수집 뒤 `tools/exam_date_confirm.py`가 신호를 읽고, 제목·본문 시험일이 같고 성적 통지일이 하나 뽑힐 때만 `data/exam_years.yaml`을 '확정'으로 바꾸고 `data/exam_changes.yaml`에 한 줄 남긴다. 아니면 `[검토 필요]` 알림만 낸다(E1).
- 예비 경로(05 7-4): 원본에 `fallback: {…}`을 두면, 원본이 3일 연속 이상할 때 그 경로로 수집한다. 제목과 게시일이 같은 글은 하나만 저장한다.
  - 정책브리핑 목록 주소와 교육부 2쪽 파라미터는 실제 실행 환경에서 확인한 뒤(B-16) `sources.yaml`에 넣는다.
- `tests/test_adapters.py`: B-15 오프라인 시험이다. 교육부·대교협 어댑터, 평가원 감지 규칙 6개, 예비 경로, 중복 제거를 확인한다.
- `tests/test_core.py`: 오프라인 시험. 아래 항목과 notice 스키마 통과를 확인한다.
  - 다섯 경우(표·목록·구조 변경·robots 금지·접속 실패)
  - 재실행 시 중복 0
  - 수정 감지(first_seen 유지)
  - 3일 연속 `[주의]`
  - 복구 시 연속 일수 0
  - 공개 저장소 안 상태 폴더 차단

## 실행
```
pip install -r crawler/requirements.txt
python crawler/run.py --state ../suneunglab-crawler-test/crawler-state      # 공지는 data/notices/에 쌓인다
python crawler/tests/test_core.py && python crawler/tests/test_adapters.py   # 오프라인 시험(jsonschema 필요)
```
- `[주의]`가 있으면 종료 코드는 1이다. 텔레그램 발송은 B-17이다.

## 매일 예약 실행(B-16, `.github/workflows/crawl.yml`)
- 시각: 매일 04:20 KST(cron `20 19 * * *` UTC). Actions 예약 실행은 30~87분 늦게 시작하므로(K-10) 05:00보다 앞당겼다. 놓친 날은 Actions 화면의 `crawl` → Run workflow(수동 실행)로 다시 돌린다. `only` 칸에 출처 id를 쉼표로 넣으면 일부만 돈다.
- 공개 결과 `data/notices/`만 이 저장소에 커밋한다(커밋 전 검사 통과 필수).
- 상태 파일은 비공개 저장소 `suneunglab/suneunglab-crawler-test`의 `crawler-state/`에 커밋한다. 저장소 Secrets에 `PRIVATE_REPO_TOKEN`(그 저장소 하나만, Contents 읽기·쓰기)이 있어야 한다. 없으면 상태를 임시 폴더에만 두고 경고를 남긴다(공지 수집은 되지만 연속 실패 감지·예비 경로 전환이 꺼진다).
- 워크플로는 예약·수동 실행만 받는다(풀 리퀘스트로는 돌지 않으므로 Secrets가 외부 코드에 노출되지 않는다).
- 2026-12-02 대학 2차(74·75행): 경희대 통합공지사항 추가(첫 화면 메뉴로 주소 확인, 상세 팝업 JS → 목록 주소, 수동 실행 새 공지 10). 성균관대 robots 503 지속 → 입학처 바로가기 확정(매주 법령검토 때 재확인). 한양대 첫 화면 JS → 헤드리스 전 바로가기. 중앙대·한국외대 robots 금지, 서울시립대 게시판 금지 → 링크 안내. 정기 수집 16곳(15 ok, 인천 0건), 누적 106건.
- 2026-12-03 공지 분류·제목 정리(76행): 분류표 보강(접수현황·경쟁률 → 결과 우선, 기본사항 → 정책, 일정의 '발표'를 '합격자 발표' 등으로 좁힘, 결과 발표 → 결과), 제외어 '임용'. 목록 카드에 본문 미리보기가 섞이던 충북 보도자료는 제목 칸(`title_sel: dt`)만 읽고, 150자 넘는 제목은 저장하지 않음(C1). 서울 보도자료·경기·서울대 제목 꼬리(날짜·조회수·새글) 정리. 저장분은 `tools/migrate_76.py` 1회 재적용(미리보기 섞인 2건·임용 1건 삭제). 대교협 공지사항(kcue-notice, 사전 B) 추가 → 18곳. 요약(summary)은 B-14부터 제목·분류로 만든 안내 + '원문 확인'(본문 요약 없음).
- 2026-12-04 운영 알림 준비(B-17, 70행 사전 준비): `tools/notify.py`([주의] 즉시·[정보] 하루 1번 묶음, 토큰·채널 번호가 없으면 보내지 않음, 로그엔 건수·HTTP 상태만), `tools/telegram_setup.py`(운영 채널 번호를 찾아 비공개 상태 저장소에 저장, 없으면 채널에 번호 안내), `.github/workflows/telegram.yml`(수동: setup·test), crawl.yml에 발송 단계 추가. 시험 `tests/test_notify.py`(실제 발송 없음). Secrets 이름: `TELEGRAM_BOT_TOKEN`(Paul 등록), 선택 `TELEGRAM_CHAT_ID`.
- 2026-12-01: 충북 보도자료·공지 추가(첫 화면 메뉴로 주소 확인, 수동 실행 새 공지 3). 강원·전남·광주·울산·세종은 다시 접속 실패 → 링크 안내로 확정. 대학 1차(74행): 서울대·고려대·연세대 정상 수집 확인, 서강대 SSL 오류 → 바로가기, 성균관대는 목록은 읽히나 robots.txt가 503 → **robots 서버 오류(5xx)는 금지로 처리하도록 고침(RFC 9309)**, robots가 정상이 될 때까지 수집 보류.
- 2026-11-30 교육청 2차(73행): 부산 보도자료·공지 추가(1차 SSL 오류 해소, 첫 수동 실행 공지 6건). 충남·제주는 robots 차단, 강원(SSL)·전남·광주·울산·세종은 미국 IP에서 접속 실패, 충북은 허용이나 첫 화면이 JS 이동이라 게시판 주소 미확인, 경북·전북은 검색 봇 금지 취지 존중으로 제외. 진단 `probe_menu.py`(첫 화면 메뉴 링크만 출력, probe.yml 입력 `menu_urls`). 수동 실행 입력 `only`는 쉼표로 구분(`pen-press,pen-notice`).
- 진단(수동 실행 전용 `.github/workflows/probe.yml`): `crawler/tools/probe_links.py`(쪽 이동 단서), `probe_fallback.py`(예비 경로 실제 읽기), `probe_sources.py`(후보 출처 추출 요약). 저장·커밋은 하지 않고 로그에 건수·주소·글 번호만 남긴다(본문을 로그에 찍지 않는다).
- 2026-11-29 실측: 교육부 2쪽은 `page=2`(sources.yaml `pages: 2, page_param: page`), 정책브리핑 예비 경로는 `pressReleaseList.do?repCodeType=A&repCode=A00002`(교육부, 20건 추출·날짜 20/20). 교육청 1차로 서울 보도자료·공지, 경기 보도자료·공지를 추가했다(부산은 robots.txt SSL 오류, 광주·울산·세종은 접속 실패 → B-18).
- 첫 실행(2026-11-28 11:04 KST, 수동): 8곳 모두 ok, 새 공지 74건(교육부 2·대교협 10·서울교육청 10·서울대 10·고려대 27·연세대 10·인천교육청 5·경남교육청 0[해당 글 없음]).
