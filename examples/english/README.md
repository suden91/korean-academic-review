# 영문 점검·수정 예

문단이 뒤섞이고 문법과 표현에 문제가 있는 서론을 고친 과정이다. 내용은 예로 지어낸 것이다.

    python flow_check.py 0_원고.txt --kind 서론
    python en_check.py 0_원고.txt
    python revise_check.py 0_원고.txt 1_문단.txt --kind 서론 --level 문단

| 단계 | 한 일 | 판정 |
|---|---|---|
| 점검 | 문단 순서가 어긋남(하위 2%). researches, It was found that, in case of, performed an evaluation of | |
| 1 문단 | 배경, 선행 연구, 공백, 제안, 결과, 구성 안내 순으로 옮김(2, 5, 4, 1, 6, 3) | 채택 (0.118에서 0으로) |
| 2 문장 | 둘째 문단의 선행 연구를 넓은 말에서 최근 연구로 가게 뒤집음. 스크립트는 이 문단을 지적하지 못했고 읽어서 찾았다 | 채택 |
| 3 표현 | 걸린 네 곳을 고침 | 채택 |

3단계에서 0.87을 0.89로 잘못 옮기면 `revise_check.py`가 채택하지 않는다.
