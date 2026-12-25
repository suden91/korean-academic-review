# 국문 학술 문서 점검 (베타 0.10)

> 소개 글: [국문 논문과 자기소개서를 점검해 주는 도구를 만들었습니다(베타)](https://velog.io/@suden91/%EA%B5%AD%EB%AC%B8-%EB%85%BC%EB%AC%B8%EA%B3%BC-%EC%9E%90%EA%B8%B0%EC%86%8C%EA%B0%9C%EC%84%9C%EB%A5%BC-%EC%A0%90%EA%B2%80%ED%95%B4-%EC%A3%BC%EB%8A%94-%EB%8F%84%EA%B5%AC%EB%A5%BC-%EB%A7%8C%EB%93%A4%EC%97%88%EC%8A%B5%EB%8B%88%EB%8B%A4%EB%B2%A0%ED%83%80)

국문 학위논문, 학위논문 요약본, 학술지 원고, 실험·연구 보고서를 점검하는 Claude 플러그인입니다. 영문 원고용 플러그인 [`bilingual-paper-writing`](plugins/bilingual-paper-writing)도 이 저장소에 있고, 따로 설치합니다.

| 플러그인 | 스킬 | 하는 일 | 이렇게 말합니다 |
|---|---|---|---|
| `korean-academic-review` | `korean-academic-review` | 국문 점검·수정, 흐름 진단, 지원서류 | "문장 점검해 줘", "자기소개서 봐 줘" |
| `korean-academic-review` | `latex-layout-check` | LaTeX 그림·표 배치 점검 | "그림이 여백 밖으로 나가" |
| `bilingual-paper-writing` | `bilingual-paper-writing` | 영문 작성·점검·수정, 흐름 진단, 한국어로 고치거나 시킨 것을 영문에 반영 | "이 영문 원고 흐름 봐 줘", "이 메모로 영문 서론 써 줘" |

- **점검:** 구조·문단·문장 단위로 문제를 지적합니다. 긴 문장과 꾸밈말, 모델명·수치 반복, 시제, 번역 투, 근거 없는 단정, 표기 혼용, 본문 기호 등을 봅니다.
- **원문 기반 요약·수정:** 요약본을 학위논문과 대조해 원문에 없는 내용, 주장 범위가 넓어진 문장, 장 사이 중복을 찾고, 요청하면 고칩니다. 고친 뒤에는 스크립트가 수치와 인용이 원문과 같은지 대조합니다.
- **흐름 점검:** 문단마다 기능(배경, 선행 연구, 제안, 결과 등)을 붙여 순서가 어긋난 곳을 보고, 문단에서 동떨어진 문장의 후보를 찾습니다.
- **지원서류 점검:** 연구계획 에세이, 자기소개서, 역량기술서에서 출신 정보(블라인드), 구체적 수치와 구현 세부, 문항 사이 중복, 문항 요구 요소 누락, 글자 수 범위를 봅니다. 입력 칸에 쓴 글은 점검기에 붙여 넣으면 됩니다.
- **흐름 진단 (국문·영문):** 이공계 학술지에서 인용이 많은 논문으로 학습한 계층 은닉 마르코프 모형이 초록, 서론, 관련 연구, 결론에서 문단과 문장의 순서가 흔한 흐름에서 벗어난 곳을 후보로 냅니다. 영문은 고찰(Discussion)도 봅니다. numpy만 있으면 되고, 원고를 밖으로 보내지 않습니다.
- **조판 점검 (LaTeX):** 그림·표가 잘리거나 여백 밖으로 나가거나 본문과 멀리 떨어진 곳을 찾아, 고칠 tex 줄을 알려 줍니다.

요청하지 않으면 글을 대신 고쳐 쓰지 않습니다. 지원 형식은 `.tex`, `.docx`, `.hwpx`입니다. 한글 `.hwp`는 [다른 이름으로 저장]에서 HWPX로 바꿔 주세요.

## 설치

### Claude Code

```
/plugin install korean-academic-review --marketplace suden91/korean-academic-review
/plugin install bilingual-paper-writing --marketplace suden91/korean-academic-review
```

둘 가운데 필요한 것만 설치해도 됩니다. 베타 0.9까지 `korean-academic-review`에 들어 있던 영문 기능은 `bilingual-paper-writing`으로 옮겼으니, 계속 쓰려면 새로 설치해 주세요.

예전 버전의 Claude Code라면 나눠 실행합니다.

```
/plugin marketplace add suden91/korean-academic-review
/plugin install korean-academic-review@suden91-plugins
/plugin install bilingual-paper-writing@suden91-plugins
```

### claude.ai (웹·데스크톱 앱)

1. 설정의 기능(Capabilities)에서 코드 실행 및 파일 생성을 켭니다.
2. 필요한 zip을 내려받습니다: [국문 점검·수정](dist/korean-academic-review-skill.zip), [영문 작성·점검·수정](dist/bilingual-paper-writing-skill.zip), [LaTeX 조판 점검](dist/latex-layout-check-skill.zip). 하나만 올려도 동작합니다.
3. Customize > Skills > 스킬 업로드에서 zip을 그대로 올립니다.
4. 새 대화에 원고를 첨부하고 "문장 점검해 줘", "학위논문과 대조해서 요약본 고쳐 줘", "조판 점검해 줘"처럼 요청합니다.

### 설치 없이: 점검기.html

[`점검기.html`](점검기.html)을 내려받아 브라우저로 열고 원고 파일을 끌어다 놓으면 됩니다.

- `.tex`만 놓으면 문장 점검을 합니다.
- PDF, `.log`, `.aux`, `.synctex.gz`도 같이 놓으면 쪽 미리보기와 조판 점검, 고친 tex 내려받기까지 됩니다.
- 파일은 브라우저 안에서만 읽고 어디에도 올리지 않습니다.
- 문맥을 봐야 하는 규칙(접속어, 지시어, 근거 없는 단정 등)과 원문 대조, 끊긴 문장 후보, 한영 연동, 흐름 진단은 Claude에서만 됩니다.

### ChatGPT

[`GPT용/지침.md`](GPT용/지침.md)를 ChatGPT 프로젝트 지침이나 맞춤형 GPT 지침에 붙여 넣고, [`GPT용/규칙.md`](GPT용/규칙.md)를 파일로 올립니다. 점검기.html의 **목록 복사** 결과를 붙여 넣으면, 기계 점검 결과는 그대로 두고 문맥 규칙만 이어서 봅니다.

## 점검 단위

| 단위 | 언제 | 보는 것 |
|---|---|---|
| 구조 | 초고 | 장·절 구성, 장 사이 중복, 초록·서론·결론 일치 |
| 문단 | 다듬는 중 (기본값) | 문단 흐름, 접속어, 지시어 |
| 문장 | 제출 직전 | 길이, 꾸밈말, 반복, 시제, 번역 투, 표기, 기호 |

규칙 69개의 목록은 [`references/rules.md`](plugins/korean-academic-review/skills/korean-academic-review/references/rules.md)에 있습니다.

## 검증

- 국문 석사 학위논문 한 편의 수정 버전 51개로, 기계 규칙에 걸린 문장이 실제로 고쳐졌는지 측정했습니다. 부재 주장, 상투적 결론, 표기 혼용, 긴 문장 규칙은 문장 길이를 보정해도 고쳐질 비율이 기준보다 2배 이상 높았습니다.
- 문맥 규칙은 정답을 모르는 별도 검토자에게 고친 문장 100개와 고치지 않은 문장 100개를 판정하게 했습니다. 보수적 설정에서 정밀도는 0.79, 재현율은 0.11이었습니다.
- 학위논문 요약본 한 편을 실제로 점검하고 고치면서 원문 대조, 꾸밈말, 반복, 시제, 기호 규칙을 추가했습니다.

- 끊긴 문장 후보(K-C02)는 깃허브에 공개된 국문 논문·보고서 tex 35편으로 시험했습니다. 학생 보고서와 번역문도 섞여 있습니다. 17편에서 방식을 고르고 나머지 18편(4문장 이상 문단 325개)에서 재니, 같은 글의 다른 절 문장을 끼워 넣으면 36%(95% 신뢰구간 31~41%)를 찾았고 원래 문장에는 3.8%(2.9~5.6%)에 울렸습니다.
- 수정 채택 판정은 시험용 논문의 서론 300편씩으로 확인했습니다. 흐름 지적이 나온 섞인 서론을 원래대로 되돌린 수정은 영문 87%, 국문 89%를 채택했고, 거꾸로 섞는 수정은 영문 78%, 국문 70%를 거절했습니다. 숫자 하나를 바꾼 수정 243건은 모두 거절했습니다.
- 흐름 진단 모형은 국문 학술지 논문 5,866편(56종), 영문 저널 논문 8,770편(53종)과 전산 논문 2,337편을 학습, 검증, 시험으로 나눠 만들었습니다. 시험용 논문에서 원래 순서와 섞은 순서 가운데 원래 순서를 고른 비율은 국문 서론의 문단 순서가 0.917, 결론이 0.867이고, 영문 서론이 0.921, 결론이 0.694입니다(우연이면 0.5).
- 문단을 섞은 서론에서는 국문 69%, 영문 72%에서 경보가 울렸고, 원래 서론에서는 6%와 4%였습니다. 다만 원래 서론에서도 무엇이든 하나 이상 울린 비율이 국문 34%, 영문 44%라서 후보로만 씁니다. 자료, 전체 성적, 논문 목록은 [`training`](training)에 있습니다.

원고 한두 편으로 검증한 베타입니다. 다른 분야와 장르의 원고로 써 보신 결과를 이슈로 남겨 주시면 규칙을 다듬는 데 쓰겠습니다.

## 폴더 구성

```
.claude-plugin/marketplace.json        Claude Code 마켓플레이스
plugins/korean-academic-review/         국문 플러그인
  skills/korean-academic-review/        국문 점검·수정, 지원서류
  skills/latex-layout-check/            LaTeX 조판 점검, 대시보드
plugins/bilingual-paper-writing/        영문 플러그인: 작성·점검·수정, 한영 연동
dist/                                   claude.ai 업로드용 zip (스킬마다 하나)
점검기.html                              설치 없이 쓰는 점검기
GPT용/                                   ChatGPT용 지침과 규칙
examples/                               일부러 문제를 넣은 견본 보고서, 한영 연동과 흐름 진단, 영문 수정 예
training/                               흐름 진단 모형의 학습 코드, 논문 목록, 성적
tools/                                  공용 파일 복사와 zip 만들기(build.py), 점검기.html 만들기
tests/                                  시험 (python -m unittest discover tests)
```

여러 스킬이 함께 쓰는 스크립트와 모형의 원본은 `plugins/korean-academic-review/skills/korean-academic-review`에 있습니다. 원본을 고친 뒤 `python tools/build.py`를 실행하면 다른 스킬의 복사본과 zip이 함께 바뀝니다.

## 라이선스

MIT. 일부 규칙은 SNL-UCSB paper-writing-skill(MIT)과 SciWrite(CC BY 4.0)를 참고해 한국어용으로 새로 썼습니다. `점검기.html`에는 Mozilla의 pdf.js(Apache License 2.0)가 들어 있습니다. 자세한 내용은 [`NOTICE`](NOTICE)를 보세요.
