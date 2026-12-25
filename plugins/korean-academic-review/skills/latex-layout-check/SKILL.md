---
name: latex-layout-check
description: LaTeX 문서의 조판을 점검하고 tex 수정안을 낸다. 그림·표가 잘리거나 여백 밖으로 나가거나 본문 폭을 넘칠 때(Overfull hbox), 그림·표가 본문과 멀리 떨어질 때, 쪽 끝에 제목만 남을 때 쓴다. Overleaf 로그로도 된다. 글의 문장은 고치지 않는다.
---

# LaTeX 조판 점검 (베타 0.9)

그림·표가 잘리거나, 여백 밖으로 나가거나, 본문과 멀리 떨어진 곳을 찾아 tex 수정안을 낸다.

## 원칙

- **문장은 바꾸지 않는다.** 그림 폭, 배치 옵션, 패키지처럼 조판 코드만 고친다. 문장 점검을 원하면 국문은 `korean-academic-review`, 영문은 `bilingual-paper-writing` 스킬이 맡는다.
- 사용자가 고쳐 달라고 하기 전에는 원본 파일을 바꾸지 않고 수정안만 보인다.
- PDF 쪽을 이미지로 보지 않는다. 스크립트 출력과 해당 tex 줄만 읽는다.
- 사용자가 준 파일만 읽고, 원고를 외부에 공개하지 않는다.

## 순서

1. `원고.tex`와 같은 이름의 `.log`, `.aux`, `.pdf`, `.synctex.gz`를 확인한다. TeX가 없으면 Overleaf의 로그·출력 파일에서 내려받아 달라고 한다.
2. 스크립트가 있으면 실행한다: `python scripts/layout_check.py 원고.tex [--compile] --json`. 대시보드가 필요하면 `scripts/dashboard.py`를 쓴다.
3. 문제마다 해당 tex 줄 앞뒤만 읽고 최소 수정안을 낸다. 문장은 바꾸지 않는다.
   - 폭 넘침·여백 밖 그림: `width=\linewidth` 이하로 줄인다. 표는 `\resizebox{\linewidth}{!}{...}`나 `tabularx`를 쓴다.
   - 쪽보다 큰 그림: `height=0.8\textheight,keepaspectratio`.
   - `[h]`가 안 들어감, 본문 언급과 멀리 떨어짐: `[htbp]`로 바꾸고 첫 언급 문단 뒤로 옮긴다. 필요하면 `placeins`의 `\FloatBarrier`를 쓴다.
   - 쪽 끝에 홀로 남은 제목: `needspace`의 `\needspace{4\baselineskip}`를 넣는다.
4. 적용한 뒤 다시 컴파일해 다시 점검한다. 3번까지 반복한다.

PDF와 `.docx`, `.hwpx`를 함께 주면 `dashboard.py 원고.docx --pdf 원고.pdf`로 쪽 미리보기도 만들 수 있다. 대시보드에는 문장 기계 점검 결과가 함께 나온다. 사용자가 조판만 물었으면 그 부분은 설명하지 않는다.

## 한계

- 로그와 PDF의 좌표만 본다. 그림 안의 글자가 작거나 흐린 것은 찾지 못한다.
- `--compile`에는 `latexmk`와 XeLaTeX가, PDF 점검에는 `pdfplumber`가 필요하다.
