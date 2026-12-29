# water-degree-global: 영문 논문 작성과 첨삭

**한국어만 고치면 영문이 따라 바뀌는** Claude 플러그인입니다. 영어로 글쓰기가 편하지 않은 한국어 사용자를 위해 만들었습니다. 한국어 메모로 영문을 쓰고, 번역본을 고치거나 고칠 곳을 한국어로 말하면 영문에 반영합니다. 이미 쓴 영문도 점검해 한국어로 설명합니다. 자료에 없는 내용은 지어내지 않습니다.

*English summary: helps Korean speakers write and revise English research papers. The user edits a Korean version or describes a change in Korean, and Claude updates the matching English. It also reviews existing English drafts for structure, flow, grammar and wording, and explains every point in Korean. It contains written guidance only.*

## 이런 식으로 씁니다

아래 내용은 지어낸 것입니다. 시험해 볼 메모가 [`examples/memo.txt`](examples/memo.txt)에 있습니다.

"이 메모로 영문 결론을 써 줘"라고 하면 영문과 한국어를 짝으로 받습니다.

| 번호 | 한국어 | 영문 |
|---|---|---|
| 1-1 | 결측이 많은 환자에서 제안 모형의 오차가 더 작았다. | The proposed model had smaller errors in patients with more missing data. |
| 1-2 | 이 차이는 관측 간격이 환자의 상태를 반영하기 때문으로 보인다. | This difference appears to arise because observation intervals reflect patients’ conditions. |
| 1-3 | 제안 모형은 중환자실에서 쓸 수 있으나, 병원 한 곳의 자료로만 확인하였다. | The proposed model can be used in intensive care units, although we evaluated it at only one hospital. |

한국어를 고쳐서 돌려주거나 이렇게 말로 시킵니다.

> 1-3은 쓸 수 있다고 하지 말고, 쓰려면 다른 병원에서도 확인해야 한다고 바꿔 줘

그러면 그 칸만 한국어와 영문이 함께 바뀝니다.

| 시킨 말 | 한국어(고친 뒤) | 새 영문 | 영문에서 다르게 쓴 점 |
|---|---|---|---|
| 1-3을 조건으로 바꾸기 | 병원 한 곳의 자료로만 확인하였으므로, 중환자실에서 쓰려면 다른 병원에서도 확인해야 한다. | Because we evaluated the model at only one hospital, it must be validated at other hospitals before use in intensive care units. | 한국어에 없는 주어 "it"을 넣었고, "확인"은 의학 논문에서 흔한 validate로 씀 |

나머지 칸의 영문은 건드리지 않습니다. Claude가 읽으며 하는 일이라 문장은 쓸 때마다 조금 다를 수 있습니다.

## 이렇게 말해 보세요

| 예시 | 하는 일 |
|---|---|
| "이 메모로 영문 서론 써 줘" | 영문과 한국어 번역본을 번호가 붙은 짝으로 씁니다 |
| "한국어를 이렇게 고쳤어. 영문에 반영해 줘" | 바뀐 문장을 표로 찾아 그 부분의 영문만 고칩니다 |
| "두 번째 문단에서 이 얘기는 빼 줘" | 한국어와 영문을 함께 고칩니다 |
| "이 영문 초록 봐 줘" | 흐름과 문장을 점검해 한국어로 설명합니다 |
| "고쳐 줘" | 문단 순서, 문장 순서, 표현 순으로 고치고 바뀐 뜻을 한국어로 보여 줍니다 |
| "이 국문 초록을 영어로 써 줘" | 한국어의 뜻과 주장의 세기를 지키며 영문을 씁니다 |

뜻은 한국어를 따르고, 영어로 쓰는 방식은 영문 규칙을 따릅니다. 시킨 영어 표현이 문법에 어긋나거나 뜻을 바꾸면 까닭을 한국어로 알려 줍니다. 요청하지 않으면 고쳐 쓰지 않습니다. 긴 원고는 섹션마다 나눠서 전체 구성, 문단, 문장 순으로 봅니다.

흐름을 견주는 기준은 이공계 저널 논문 1,303편에서 셌고 [`flow.md`](skills/water-degree-global/references/flow.md)에 정리했습니다. 문법과 표현의 점검표는 [`checks.md`](skills/water-degree-global/references/checks.md)에 있습니다.

## 들어 있는 것과 다루는 자료

- 글로 된 지침과 규칙만 들어 있습니다.
- Claude는 사용자가 준 글만 읽습니다. 플러그인은 원고를 모으거나 다른 곳으로 보내지 않습니다.
- 두 글을 맞대거나 수치를 맞춰 볼 때, 코드 실행 기능이 켜져 있으면 Claude가 그 기능을 쓸 수 있습니다.
- 용어의 쓰임을 확인해야 할 때는 Claude가 웹에서 그 용어를 검색할 수 있습니다.
- 원본 파일은 덮어쓰지 않고 새 이름으로 저장합니다.

자세한 내용은 [개인정보 처리방침](https://github.com/suden91/korean-academic-review/blob/main/directory/privacy/water-degree-global.md)에 있습니다.

## 전체판과 다른 점

같은 저장소의 [전체판](https://github.com/suden91/korean-academic-review/tree/main/plugins/bilingual-paper-writing)은 같은 일을 프로그램으로도 확인합니다.

| | 디렉터리판 | 전체판 |
|---|---|---|
| 바뀐 한국어 찾기 | Claude가 문장끼리 표로 맞댐 | 프로그램이 찾음 |
| 수치와 인용 대조 | 표로 적어 맞춰 봄 | 프로그램으로도 확인 |
| 글의 흐름 | 논문에서 센 비율과 순서에 견줌 | 학습한 모형으로 진단 |

초록이나 서론처럼 짧은 글은 디렉터리판으로 충분합니다. 논문 전체를 다루거나 수치가 많은 글을 고칠 때는 프로그램으로도 확인하는 전체판을 권합니다.

둘 중 하나만 쓰면 됩니다. 국문 원고의 첨삭은 [`water-degree`](https://github.com/suden91/korean-academic-review/tree/main/directory/water-degree)가 맡습니다.

## 문제가 생기면

| 증상 | 해결 방법 |
|---|---|
| 작업이 시작되지 않음 | "water-degree-global 스킬로 해 줘"라고 말합니다 |
| 다른 대화에서 이어 가고 싶음 | 번호가 붙은 짝을 함께 올립니다 |
| 긴 원고를 보다가 중간에 멈춤 | "이어서 해 줘"라고 하면 다음 섹션부터 합니다 |
| 고친 한국어가 영문에 반영되지 않은 곳이 있음 | 그 번호를 말합니다. 긴 글은 문단 몇 개씩 나눠서 부탁합니다 |
| 영문이 한국어와 다르게 느껴짐 | "2-3은 왜 이렇게 썼어?"라고 물으면 한국어로 설명합니다 |
| 전문 용어가 분야의 말과 다름 | "결측은 missingness로 써 줘"처럼 용어를 정해 줍니다 |

## 한계

- 새로 쓴 영문이 얼마나 자연스러운지는 사람이 평가하지 않았습니다. 중요한 투고 원고는 영어를 잘 아는 사람에게 한 번 더 보여 주세요.
- 이 판이 문제를 얼마나 정확히 찾는지는 따로 재지 않았습니다. 전체판의 시험 성적은 이 판에 해당하지 않습니다.
- 바뀐 곳 찾기와 수치 대조는 긴 글에서 놓칠 수 있습니다.
- 흐름의 기준은 이공계 논문에서 셌으므로 인문사회 논문에는 맞지 않을 수 있습니다.
- 논문용입니다. 커버레터나 자기소개서를 위한 규칙은 없습니다.

## 문의와 라이선스

질문과 오류 제보는 [이슈](https://github.com/suden91/korean-academic-review/issues)로 받습니다. 라이선스는 [MIT](LICENSE.md)입니다.

## 출처

일부 규칙과 점검 구성은 아래 저작물을 참고해 새로 썼습니다. 원문을 그대로 옮기지 않았습니다.

- [SNL-UCSB paper-writing-skill](https://github.com/SNL-UCSB/paper-writing-skill) (MIT License): 두 단계 점검 구성과 일부 문체 규칙
- [SciWrite](https://github.com/labarba/sciwrite) ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)): 점검 순서, 심각도 표시, 점검 방식의 구분

흐름 표의 비율은 PMC Open Access Subset과 arXiv의 저널 논문에서 셌습니다. 논문의 문장은 들어 있지 않으며, 논문 목록은 [학습 기록](https://github.com/suden91/korean-academic-review/tree/main/training)에 있습니다.
