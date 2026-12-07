# generator/publish — 게시·보류 판정과 검수 대기 큐 v1.0 (B-23, 계획서 81행, 2026-12-07)

설계: `02_설계\06_생성검증명세.md` 7절·10-2절(F19), `07_운영규칙.md` 2·3절, `04_데이터모델.md` 10-1절(비공개 설계 폴더). 도구는 **판정·개수·경로만** 출력한다(문항 글자 미출력).

| 파일 | 하는 일 |
|---|---|
| `postprocess.py` | 선지 후처리(F15·F19): '① 본문'·'(1) 본문'·'1. 본문'의 기호만 지움, 기호만 있는 밑줄형 선지는 그대로 |
| `gate.py` | 문항·과목·하루 판정 + 검증 로그 줄(`content/schema/verify_log.schema.json`) |
| `queue.py` | 검수 대기·예비분 큐 읽기·쓰기 — 루트는 **비공개 저장소**(이 저장소에는 두지 않음, `.gitignore`·`tools/precommit_check.py`가 `review/`·`reserve/` 차단) |

## 판정 규칙(06 7절, Paul 확인 V1)
| 검증 결과 | 문항 판정 |
|---|---|
| 모두 통과(V-8 '수정'·'해당 없음' 포함) | 게시 |
| V-2만 불일치, 첫 번째 | 재생성(그 문제만 1회 → 다시 V-1~V-8) |
| V-2 불일치, 재생성 뒤 | 검수 대기 |
| V-3·V-4 불일치, V-5·V-6 걸림 | 검수 대기(V-5·V-6은 자동 재생성 없음) |
| V-1·V-7 보류 | 검수 대기 — 06 7절 표에 없는 경우를 사람 확인으로 둔 해석 |

- 과목: 검수 대기가 1문항이라도 있으면 그 과목 세트를 예비분으로 바꾼다(06 7절). 재생성 중이면 '재생성 대기'.
- 하루: 검수 대기 비율이 30%를 넘으면 운영 알림 '주의'(07 4절 X6).

## 큐 위치(비공개 저장소 suneunglab/suneunglab-crawler-test, 결정 11)
```
review/{YYYY-MM-DD}/{problem_id}.md         검수 대기 1문항(머리말: 사유·상태·들어온 날)
review/_done/{YYYY-MM-DD}/{problem_id}.md   처리 뒤(상태 게시·새로 씀·폐기, 처리일) — 게시는 배지 '사람 검수(날짜)'
reserve/{코호트}/{과목}/{만든날}-{n}.yaml    예비분 1세트(검증 통과분, 복습형) — 오래된 것부터 꺼내 씀, 7일분 유지
```

## 사용(예약 작업 안, 82행에서 연결)
1. 생성 결과 → `postprocess.clean_block` → `generator/verify` V-1~V-8
2. `python -m generator.publish.gate 검증결과.json --log logs/verify/YYYY-MM-DD.jsonl`
3. '재생성' 문항만 1회 다시 생성·검증 → 다시 2
4. '검수 대기' 문항은 `queue.put_review`, 그 과목은 `queue.take_reserve`로 예비분 세트 사용, 없으면 그 과목 '준비 중'
5. 게시 과목만 학습 파일로 합쳐 `python tools/validate_content.py` → 공개 저장소 `content/lessons/`

## 시험
`python generator/publish/tests/test_publish.py` — 가짜 문항으로 판정 6규칙·과목 예비분·30% 알림·로그 스키마·큐·선지 후처리·공개 차단을 확인.

## 변경 이력
| 판 | 날짜 | 내용 |
|---|---|---|
| v1.0 | 2026-12-07 | 신설(B-23, 81행 앞당김 — 원래 12/16). 계획서의 `repo\content\pending\` 표기 대신 설계 04 10-1절 경로(비공개 저장소 `review/`·`reserve/`)를 따름 |
