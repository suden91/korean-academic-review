# 한영 연동 예

`서론_한영.json`이 처음 만든 짝 파일이고, `서론_한국어_고침.txt`가 사용자가 한국어만 고친 글이다. 반영한 결과는 `서론v2_영문.txt`와 `서론v2_한영.json`이다. 내용은 예로 지어낸 것이다.

    python bilingual.py diff 서론_한영.json 서론_한국어_고침.txt -o 서론v2_한영.json

| 위치 | 한국어에서 바뀐 것 | 새 영문 | 영문에서 다르게 쓴 점 |
|---|---|---|---|
| 1-1 | 표현만 다듬음 | 그대로 둠 | |
| 2-2 | 추가 | This is because clinicians order only the tests they consider necessary. | |
| 2-4 | 다시 씀 | The fact that a test was not ordered was therefore never available for prediction. | "그래서"를 문장 앞이 아니라 가운데(therefore)에 둠 |
| 원래 2-2 | 삭제 | 지움 | |
| 3-2 | 범위를 좁히고 한계를 더함 | It can be attached to most recurrent models, but we have not applied it to Transformers. | "대체로"를 most로 씀 |
| 4-1 | 앞으로 옮김 | The method brought a larger improvement when more than 60% of the values were missing. | 한국어는 그대로지만, 앞 문장이 없어져 The gain을 풀어 씀 |
| 4-3 | 세기를 낮춤 | This result suggests that missingness may carry information about the patient. | "가능성"은 may로, "시사한다"는 suggests로 나눠 씀 |
