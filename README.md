# 국문·영문 학술 글쓰기 도구 1.0

논문, 학위논문 요약본, 보고서, 지원서류를 점검하고 고치는 Claude 플러그인 두 개입니다.

| 플러그인 | 하는 일 |
|---|---|
| [`korean-academic-review`](plugins/korean-academic-review) | 국문 원고와 지원서류의 문장·문단·구조 점검과 수정, 흐름 진단, 원문 대조, LaTeX 그림·표 배치 점검 |
| [`bilingual-paper-writing`](plugins/bilingual-paper-writing) | 영문 원고 작성·점검·수정, 흐름 진단. 설명은 한국어로 하고, 한국어로 고치거나 시킨 것을 영문에 반영 |

요청하지 않으면 글을 대신 고쳐 쓰지 않습니다. 점검 스크립트는 원고를 다른 곳으로 보내지 않습니다.

## 설치

### Claude Code

필요한 것만 설치해도 됩니다.

```
/plugin install korean-academic-review --marketplace suden91/korean-academic-review
/plugin install bilingual-paper-writing --marketplace suden91/korean-academic-review
```

`--marketplace`를 모르는 예전 버전이라면 `/plugin marketplace add suden91/korean-academic-review`를 먼저 실행하고, `/plugin install 플러그인이름@suden91-plugins`로 설치합니다.

### claude.ai (웹·데스크톱 앱)

1. 설정의 기능(Capabilities)에서 코드 실행 및 파일 생성을 켭니다.
2. 필요한 zip을 내려받습니다. 하나만 올려도 동작합니다.
   - [국문 점검·수정](dist/korean-academic-review-skill.zip)
   - [영문 작성·점검·수정](dist/bilingual-paper-writing-skill.zip)
   - [LaTeX 조판 점검](dist/latex-layout-check-skill.zip)
3. Customize > Skills > 스킬 업로드에서 zip을 그대로 올립니다.

### 설치 없이 쓰기

- **점검기.html:** [`점검기.html`](점검기.html)을 내려받아 브라우저로 열고 원고를 끌어다 놓습니다. 국문 문장과 LaTeX 조판의 기계 점검이 됩니다. 파일은 브라우저 안에서만 읽습니다. 문맥을 봐야 하는 규칙, 원문 대조, 흐름 진단, 영문 기능은 Claude에서만 됩니다.
- **ChatGPT:** [`GPT용/지침.md`](GPT용/지침.md)를 프로젝트 지침에 붙여 넣고 [`GPT용/규칙.md`](GPT용/규칙.md)를 파일로 올립니다. 국문 점검만 됩니다.

점검기.html과 ChatGPT의 자세한 사용법은 [`사용방법.txt`](사용방법.txt)에 있습니다.

## 사용법

새 대화에 원고를 첨부하고 하고 싶은 일을 말하면 됩니다. 점검만 하면 지적만 받고, "고쳐 줘"라고 해야 고칩니다.

### 국문 원고와 지원서류

| 이렇게 말하면 | 하는 일 |
|---|---|
| "문장 점검해 줘" | 긴 문장, 꾸밈말, 반복, 시제, 번역 투, 근거 없는 단정, 표기 혼용 등을 지적합니다 |
| "초고인데 구조를 봐 줘" | 장·절 구성, 장 사이 중복, 초록·서론·결론이 맞는지 봅니다 |
| "글의 흐름이 괜찮은지 봐 줘" | 문단과 문장의 순서가 학술지 논문의 흔한 흐름에서 벗어난 곳을 찾습니다 |
| "학위논문과 대조해서 요약본 고쳐 줘" | 원문에 없는 내용, 넓어진 주장을 찾아 고치고, 수치와 인용이 원문과 같은지 대조합니다 |
| "자기소개서 봐 줘" | 출신 정보(블라인드), 문항 요구 요소, 문항 사이 중복, 글자 수를 봅니다 |
| "그림이 여백 밖으로 나가" | LaTeX의 `.log`, `.aux`, PDF를 읽어 고칠 tex 줄을 알려 줍니다 |

원고는 `.tex`, `.docx`, `.hwpx`를 읽습니다. 한글 `.hwp`는 [다른 이름으로 저장]에서 HWPX로 바꿔 주세요. 점검 단위를 말하지 않으면 문단 단위로 봅니다. 규칙 69개는 [`rules.md`](plugins/korean-academic-review/skills/korean-academic-review/references/rules.md)에 있습니다.

### 영문 원고

| 이렇게 말하면 | 하는 일 |
|---|---|
| "이 영문 원고 봐 줘" | 섹션을 나눠 흐름과 문장을 점검하고 한국어로 설명합니다 |
| "고쳐 줘" | 문단 순서, 문장 순서, 표현 순으로 고치고 바뀐 뜻을 한국어로 보여 줍니다 |
| "이 메모로 영문 서론 써 줘" | 영문과 한국어 번역본을 함께 줍니다. 한국어만 고쳐서 돌려주면 영문에 반영합니다 |
| "두 번째 문단에서 이 얘기는 빼 줘" | 한국어 번역본과 영문을 함께 고칩니다 |

뜻은 한국어를 따르고, 영어로 쓰는 방식은 영문 규칙을 따릅니다. 자세한 내용은 [영문 플러그인 설명](plugins/bilingual-paper-writing)에 있습니다.

## 베타와 달라진 점

처음 공개한 베타(0.4까지)와 비교했습니다.

| | 베타 | 1.0 |
|---|---|---|
| 구성 | 플러그인 하나, 스킬 하나 | 국문과 영문 플러그인으로 나눔. LaTeX 조판 점검은 국문 플러그인 안의 별도 스킬 |
| 영문 원고 | 없음 | 작성, 점검, 수정. 한국어만 고치거나 말로 시켜도 영문에 반영 |
| 글의 흐름 | Claude가 읽고 판단 | 이공계 논문으로 학습한 모형(계층 은닉 마르코프 모형)이 순서가 어긋난 문단과 문장의 후보를 먼저 찾음. 국문은 학술지 논문 5,866편, 영문은 저널 논문 8,770편과 전산 논문 2,337편 사용 |
| 문단에서 동떨어진 문장 | Claude가 읽고 판단 | 스크립트가 후보를 찾아 줌 |
| 원문 대조 | Claude가 읽고 대조 | 수치와 인용, 원문에 근거가 없어 보이는 문장을 스크립트로도 확인 |
| 수정 순서 | 문단과 문장을 나누지 않고 고침 | 문단 구성부터 확정하고 문장으로 내려감. 순서를 바꾼 섹션은 흐름이 나아졌고 수치와 인용이 그대로인지 스크립트로 판정 |

**베타를 쓰던 분은** 업데이트한 뒤 영문 기능이 필요하면 `bilingual-paper-writing`을 새로 설치해 주세요. 베타 0.6부터 0.9까지 `korean-academic-review`에 들어 있던 영문 기능은 이 플러그인으로 옮겼습니다. Claude Code라면 터미널에서 이렇게 업데이트합니다.

```
claude plugin marketplace update suden91-plugins
claude plugin update korean-academic-review@suden91-plugins
```

claude.ai에 zip으로 올렸다면 예전 스킬을 지우고 새 zip을 올립니다. 베타 때 쓴 소개 글은 [velog](https://velog.io/@suden91/%EA%B5%AD%EB%AC%B8-%EB%85%BC%EB%AC%B8%EA%B3%BC-%EC%9E%90%EA%B8%B0%EC%86%8C%EA%B0%9C%EC%84%9C%EB%A5%BC-%EC%A0%90%EA%B2%80%ED%95%B4-%EC%A3%BC%EB%8A%94-%EB%8F%84%EA%B5%AC%EB%A5%BC-%EB%A7%8C%EB%93%A4%EC%97%88%EC%8A%B5%EB%8B%88%EB%8B%A4%EB%B2%A0%ED%83%80)에 있습니다.

## 검증과 한계

지적은 모두 **후보**입니다. 고칠지는 글쓴이가 정합니다.

- **문장 규칙:** 국문 석사 학위논문 한 편의 수정 버전 51개로 확인했습니다. 부재 주장, 상투적 결론, 표기 혼용, 긴 문장에 걸린 문장은 실제로 고쳐진 비율이 기준보다 2배 이상 높았습니다. 문맥 규칙은 정밀도 0.79, 재현율 0.11로, 지적하면 대체로 맞지만 놓치는 것이 많습니다.
- **흐름 진단:** 시험용 논문의 서론에서 문단을 섞으면 국문 69%, 영문 72%에서 경보가 울렸고, 원래 서론에서는 6%와 4%였습니다. 문단과 문장을 통틀면 원래 서론에서도 국문 34%, 영문 44%에서 하나 이상 울립니다.
- **동떨어진 문장:** 다른 절의 문장을 끼워 넣으면 36%를 찾았고, 원래 문장에는 3.8%에서 울렸습니다(공개 국문 글 18편).
- **수정 채택 판정:** 섞인 서론을 원래대로 되돌린 수정은 영문 87%, 국문 89%를 채택했고, 거꾸로 섞는 수정은 영문 78%, 국문 70%를 거절했습니다. 숫자 하나를 바꾼 수정 243건은 모두 거절했습니다.
- **아직 재지 않은 것:** 영문 문법 오류를 얼마나 찾는지, 새로 쓴 영문이 얼마나 자연스러운지는 평가하지 않았습니다.
- 흐름 진단 모형은 이공계 논문으로 학습했으므로 인문사회 글에는 맞지 않을 수 있습니다.

전체 성적과 학습에 쓴 논문 목록은 [`training`](training)에 있습니다. 써 보신 결과를 [이슈](https://github.com/suden91/korean-academic-review/issues)로 남겨 주시면 규칙을 다듬는 데 쓰겠습니다.

## 폴더 구성

```
plugins/korean-academic-review/      국문 플러그인 (국문 점검·수정, LaTeX 조판 점검)
plugins/bilingual-paper-writing/     영문 플러그인
dist/                                claude.ai 업로드용 zip
점검기.html, 사용방법.txt              설치 없이 쓰는 점검기와 사용법
GPT용/                                ChatGPT용 지침과 규칙
examples/                            견본 보고서, 한영 연동, 흐름 진단, 영문 수정 예
training/                            흐름 진단 모형의 학습 코드, 논문 목록, 성적
tools/, tests/                       zip 만들기, 시험
```

두 플러그인이 함께 쓰는 스크립트의 원본은 `plugins/korean-academic-review/skills/korean-academic-review`에 있습니다. 고친 뒤 `python tools/build.py`를 실행하면 복사본과 zip이 함께 바뀝니다. 시험은 `python -m unittest discover tests`로 돌립니다.

## 라이선스

MIT. 일부 규칙은 SNL-UCSB paper-writing-skill(MIT)과 SciWrite(CC BY 4.0)를 참고해 한국어용으로 새로 썼습니다. `점검기.html`에는 Mozilla의 pdf.js(Apache License 2.0)가 들어 있습니다. 자세한 내용은 [`NOTICE`](NOTICE)를 보세요.
