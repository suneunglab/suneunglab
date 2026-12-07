# generator/verify — 검증 도구 v1.0 (B-22, 계획서 80행, 2026-12-05)

설계: `02_설계\06_생성검증명세.md` 6·7·10절(비공개 설계 폴더). 모든 도구는 **판정과 숫자만** 출력한다(문항·원문 글자 미출력).

| 검증 | 도구 | 실행 위치 | 판정 |
|---|---|---|---|
| V-1 형식 | `tools/validate_content.py`(학습 파일) — 필수 칸·코드가 `data/standards.yaml`(317개)에 있는지·format/answer 값(F5)·정답 분포(F20)·행동 영역 2문항 한도(F3)·선지 기호(F15) | 공개 저장소 Actions·생성 세션 | 오류 0 |
| V-2 분리 검증 | `blind.py make` → 별도 검증 세션이 문제만 보고 풀이 → `blind.py compare` | 생성 세션(예약 작업) 안의 별도 하위 세션 | 정답 일치 |
| V-3 코드 검산 | `check_runner.py`(SymPy, 허용 함수만, import·대입·밑줄 금지) | 생성 세션 | 모든 check True |
| V-4 사실 대조 | 검증 세션이 `facts` 목록을 교과서 OCR 쪽·공식 출처와 대조(사람이 읽는 판단) | 생성 세션 | 불일치 0 |
| V-5 문장 중복 | `overlap.py` + `phrases.yaml`(정형 발문 F10 제외) | 생성 세션(교과서 OCR) · 비공개 저장소 Actions(기출 텍스트) | 8어절 미만 그리고 30자 미만 |
| V-6 기출 변형 | `variant.py`(숫자·수식·고유 표현을 지운 뼈대 유사도) | 비공개 저장소 Actions(기출 텍스트) | 0.80 미만(0.60~0.80 경고) |
| V-7 인용 | `self_check.literature` 기록 확인(validate·검증 세션) | 생성 세션 | 기록 있음 또는 인용 없음 |
| V-8 행동 영역 | `blind.py compare`가 검증 세션 판정과 비교, 다르면 검증값으로 수정 | 생성 세션 | 수정 기록 |

## 실행 순서(예약 작업 안, 82행에서 연결)
1. 생성 결과(subject 블록) 저장 → `python -m generator.verify.check_runner 결과.yaml`
2. `python -m generator.verify.blind make 결과.yaml 문제만.yaml` → 검증 하위 세션이 문제만.yaml만 받아 answers.yaml 작성 → `blind compare 결과.yaml answers.yaml 고친결과.yaml`
3. `python -m generator.verify.overlap 고친결과.yaml <그날 교과서 OCR 쪽 텍스트>` (텍스트는 임시 파일, 실행 뒤 삭제)
4. 비공개 저장소 Actions: `overlap`(기출)·`variant`
5. 학습 파일로 합친 뒤 `python tools/validate_content.py` → 게시/보류 판정 `generator/publish/gate.py`(81행, B-23)

## 시험
`python generator/verify/tests/test_verify.py` — 원문 없이 만든 가짜 글로 시험한다.

## 변경 이력
| 판 | 날짜 | 내용 |
|---|---|---|
| v1.0 | 2026-12-05 | 신설(B-22 80행 앞당김): check_runner·blind·overlap·variant·phrases(정형 발문 v1.0), V-1 성취기준 코드 존재 검사 추가 |
