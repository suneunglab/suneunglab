"""B-22 검증 도구 오프라인 시험 — 실제 교과서·기출 원문 없이 Claude가 만든 가짜 글로만 시험한다."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", ".."))
from generator.verify import check_runner, blind, overlap, variant

blk = {"subject": "math", "concept": {"summary": "같은 꼴 행렬은 같은 자리끼리 더한다.", "definition": "", "principle": "", "examples": [], "pitfalls": []},
       "problems": [
           {"num": 1, "stem": "행렬 A의 모든 성분의 합의 값은?", "choices": ["1", "2", "3", "4", "5"], "answer": "③", "behavior": "calc",
            "explanation": "계산한다.", "check": "sum(Matrix([[1,3],[2,0]])+2*Matrix([[2,-1],[0,4]]))==16"},
           {"num": 2, "stem": "m+n의 값을 구하시오.", "answer": 6, "behavior": "understand", "explanation": "꼴", "check": ["(zeros(2,3)*zeros(3,4)).shape==(2,4)", "2+4==6"]},
           {"num": 3, "stem": "x+2y의 값은?", "choices": ["6", "7", "8", "9", "10"], "answer": "④", "behavior": "reason", "explanation": "연립", "check": "1==2"},
           {"num": 4, "stem": "위험", "answer": "①", "behavior": "calc", "check": "__import__('os').system('echo x')"},
           {"num": 5, "stem": "없음", "answer": "②", "behavior": "calc"}]}
r = {x["num"]: x["check"] for x in check_runner.run(blk)}
assert r == {1: "일치", 2: "일치", 3: "불일치", 4: "오류", 5: "없음"}, r

bl = blind.make(blk)
assert all(k not in q for q in bl[0]["problems"] for k in ("answer", "explanation", "behavior", "check"))
rows, fixed = blind.compare(blk, [{"subject": "math", "num": 1, "answer": "③", "behavior": "calc"},
                                  {"subject": "math", "num": 2, "answer": "06", "behavior": "calc"},
                                  {"subject": "math", "num": 3, "answer": "③", "behavior": "reason"}])
d = {x["num"]: (x["v2"], x["v8"]) for x in rows}
assert d[1] == ("일치", "일치") and d[2] == ("일치", "수정 understand→calc") and d[3][0] == "불일치" and d[4][0] == "검증 답 없음"
assert fixed[0]["problems"][1]["behavior"] == "calc" and blk["problems"][1]["behavior"] == "understand"   # 원본은 그대로

ref = "가상의 참고 문장입니다 이것은 시험용으로 만든 글이며 실제 교과서가 아니다 하나 둘 셋 넷 다섯 여섯 일곱 여덟 아홉 열"
kor = {"subject": "korean", "concept": {"summary": "새로 쓴 요지", "definition": "", "principle": "", "examples": [], "pitfalls": []},
       "problems": [{"num": 1, "stem": "윗글의 내용과 일치하는 것은?", "choices": ["가", "나", "다", "라", "마"], "explanation": "설명"},
                    {"num": 2, "stem": "시험용으로 만든 글이며 실제 교과서가 아니다 하나 둘 셋 넷 다섯 여섯", "choices": ["가", "나", "다", "라", "마"], "explanation": ""}]}
o = {x["field"]: x for x in overlap.measure(kor, [ref + " 윗글의 내용과 일치하는 것은?"])}
assert o["problem-1"]["overlap_check"] == "통과", o["problem-1"]          # 정형 발문은 빼고 잰다(F10)
assert o["problem-2"]["overlap_check"] == "보류" and o["problem-2"]["max_overlap_words"] >= 8
assert "max_overlap_chars" in o["concept"] and o["concept"]["overlap_check"] == "통과"

ex = ["두 점 A(1, 2), B(5, 6)을 잇는 선분을 1 : 3으로 내분하는 점의 좌표는?"]
v = {x["num"]: x["exam_variant"] for x in variant.check({"subject": "math", "problems": [
    {"num": 1, "stem": "두 점 A(2, 7), B(9, 4)을 잇는 선분을 2 : 5로 내분하는 점의 좌표는?"},
    {"num": 2, "stem": "학원 수강생 행렬과 수강료 행렬을 곱해 학원별 합계를 구하시오."}]}, ex)}
assert v == {1: "의심", 2: "아님"}, v
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "..", "tools"))
import validate_content
ks = validate_content.known_standards()
assert len(ks) == 317 and "[10공수1-04-02]" in ks and "[10공수9-99-99]" not in ks
print("ALL PASS — V-1 성취기준 코드 목록(317)·V-3 검산(일치·불일치·오류·없음·차단)·V-2/V-8 비교(수정 반영·원본 보존)·V-5 겹침(정형 발문 제외·8어절)·V-6 뼈대 유사도")
