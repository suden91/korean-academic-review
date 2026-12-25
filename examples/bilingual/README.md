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

## 말로 시켰을 때

위 결과(`서론v2_한영.json`)에 이어서 파일은 고치지 않고 말로 네 가지를 시킨 예다. 한국어 번역본을 먼저 고치고 같은 순서로 영문에 반영했다. 결과는 `서론v3_한국어.txt`, `서론v3_영문.txt`, `서론v3_한영.json`이다.

| 시킨 말 | 위치 | 한국어(고치기 전과 뒤) | 새 영문 | 영문에서 다르게 쓴 점 |
|---|---|---|---|---|
| "의료진이 필요한 검사만 처방한다는 문장은 빼 줘" | 원래 2-2 | 전: 의료진은 필요하다고 판단한 검사만 처방하기 때문이다. 뒤: 지움 | 지움 | |
| "트랜스포머 얘기는 안 해 봤다고 하지 말고 앞으로 할 일로 써 줘" | 3-2 | 전: 트랜스포머에는 적용해 보지 않았다. 뒤: 트랜스포머에 적용하는 것은 후속 연구로 남긴다. | ..., and we leave its application to Transformers for future work. | 한계가 아니라 계획이 되어 but을 and로 바꿈 |
| "0.87이 아니라 0.86이야" | 4-2 | 전: 0.84에서 0.87로 높였다. 뒤: 0.84에서 0.86으로 높였다. | ... from 0.84 to 0.86. | |
| "영어에서 Earlier 말고 Early로" | 2-2 | 그대로 둠 | Early studies filled the gaps ... | |

나머지 여섯 칸은 한국어도 영문도 그대로다.
