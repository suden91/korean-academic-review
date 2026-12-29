#!/usr/bin/env python3
"""국문 학술 문서 기계 점검

사용법:
  python text_check.py 원고.tex [--unit 구조|문단|문장] [--genre 학술|지원서류] [--limit 500,1000] [--glossary 용어집.csv] [--json]

--genre 지원서류: 연구계획 에세이, 자기소개서처럼 지원서에 내는 글. 구체적 수치(K-P02),
가운뎃점(K-F07)을 지적하고, 출신이 드러나는 정보(K-P01)를 필수로 올린다.
--limit 최소,최대: 글자 수(공백 포함)가 범위를 벗어나면 알린다(K-P03). 최대만 주려면 --limit 1000.

입력: .tex, .docx, .hwpx, .txt (바이너리 .hwp는 지원하지 않음. 한글에서 HWPX로 저장)
.txt는 줄 하나를 문단 하나로 본다. 지원서 입력 칸에 쓴 글을 붙여 넣어 점검할 때 쓴다.
출력: 규칙에 걸린 문장 목록 (위치, 규칙, 등급, 걸린 부분). 문장을 고쳐 쓰지는 않는다.

여기서 잡는 것은 정규식으로 판정할 수 있는 규칙뿐이다. 문맥을 봐야 하는 규칙
(접속어 논리, 지시어 선행사, 근거 없는 단정 등)은 SKILL.md의 절차대로 Claude가 판단한다.
"""
import re, sys, json, zipfile, argparse, csv
from collections import defaultdict

# ---------------------------------------------------------------- 입력 읽기
def read_tex(path):
    raw = open(path, encoding='utf-8', errors='ignore').read()
    lines = raw.split('\n')
    s = raw.find('\\begin{document}')
    start_line = raw[:s].count('\n') if s >= 0 else 0
    t = raw[s:] if s >= 0 else raw
    for end in ('\\begin{thebibliography}', '\\bibliography{', '\\printbibliography'):
        e = t.find(end)
        if e > 0:
            t = t[:e]
            break
    t = re.sub(r'\\(url|href)\{[^{}]*\}', '', t)      # 주소 속 %를 주석으로 읽지 않게 먼저 지운다
    t = re.sub(r'(?<!\\)%.*', '', t)
    # 장·절 제목은 문단 경계로 바꾼다 (제목이 다음 문장 앞에 붙지 않게)
    t = re.sub(r'\\(chapter|section|subsection|subsubsection|paragraph)\*?(\[[^\]]*\])?\{[^{}]*\}', '\n\n', t)
    # .aux가 있으면 \ref를 실제 번호로 바꾼다 (번호 뒤 조사 점검용)
    import os
    auxp = os.path.splitext(path)[0] + '.aux'
    labels = {}
    if os.path.exists(auxp):
        for m in re.finditer(r'\\newlabel\{([^}]*)\}\{\{([^}]*)\}', open(auxp, encoding='utf-8', errors='ignore').read()):
            labels[m.group(1)] = m.group(2)
    t = re.sub(r'\\(ref|eqref|autoref|cref|Cref)\{([^}]*)\}', lambda m: labels.get(m.group(2), '[번호]'), t)
    # 본문이 아닌 환경은 자리표시만 남긴다 (문맥이 끊겨 보이지 않게)
    def place(kind):
        return lambda m: ' [' + kind + '] '
    for env, kind in [('table', '표'), ('figure', '그림'), ('tikzpicture', '그림'),
                      ('equation', '수식'), ('align', '수식'), ('gather', '수식'),
                      ('multline', '수식'), ('eqnarray', '수식'), ('tabular', '표')]:
        t = re.sub(r'\\begin\{' + env + r'\*?\}.*?\\end\{' + env + r'\*?\}', place(kind), t, flags=re.S)
    t = re.sub(r'\$\$.*?\$\$', ' [수식] ', t, flags=re.S)
    t = re.sub(r'\\\[.*?\\\]', ' [수식] ', t, flags=re.S)
    t = re.sub(r'\$[^$]*\$', 'X', t)
    t = re.sub(r'\\cite[tp]?\*?(\[[^\]]*\])*\{[^}]*\}', '', t)
    t = t.replace('~', ' ')
    keep = r'textbf|textit|emph|text|textrm|mathrm|section|subsection|subsubsection|paragraph|caption|footnote|ref|eqref|autoref|cref|Cref|label'
    def cmd(m):
        c = m.group(1)
        if c == 'label':
            return ''
        if c in ('ref', 'eqref', 'autoref', 'cref', 'Cref'):
            return '[번호]'
        return m.group(2)
    for _ in range(2):
        t = re.sub(r'\\(' + keep + r')\*?\{([^{}]*)\}', cmd, t)
    t = re.sub(r'\\[a-zA-Z]+\*?(\[[^\]]*\])?(\{[^{}]*\})?', '', t)
    t = re.sub(r'[{}]', '', t)
    paras = [re.sub(r'\s+', ' ', p).strip() for p in re.split(r'\n\s*\n', t)]
    paras = [re.sub(r' +([.,])', r'\1', p) for p in paras if p]
    return paras, lines, start_line


def _xml_paras(xml, ptag, ttag):
    out = []
    for p in re.findall(r'<' + ptag + r'[ >].*?</' + ptag + r'>', xml, flags=re.S):
        txt = ''.join(re.findall(r'<' + ttag + r'(?: [^>]*)?>([^<]*)</' + ttag + r'>', p))
        txt = (txt.replace('&lt;', '<').replace('&gt;', '>').replace('&amp;', '&')
               .replace('&quot;', '"').replace('&apos;', "'"))
        if txt.strip():
            out.append(txt.strip())
    return out


def read_txt(path):
    raw = open(path, encoding='utf-8-sig', errors='ignore').read()
    return [l.strip() for l in raw.splitlines() if l.strip()]


def read_docx(path):
    with zipfile.ZipFile(path) as z:
        xml = z.read('word/document.xml').decode('utf-8', 'ignore')
    return _xml_paras(xml, 'w:p', 'w:t')


def read_hwpx(path):
    with zipfile.ZipFile(path) as z:
        names = sorted(n for n in z.namelist() if re.match(r'Contents/section\d+\.xml', n))
        paras = []
        for n in names:
            paras += _xml_paras(z.read(n).decode('utf-8', 'ignore'), 'hp:p', 'hp:t')
    return paras


# 문장 끝: "다." "요." "함." 등과 느낌표, 물음표, 그리고 "다(Kim 등, 2020)."처럼 인용 괄호가 붙은 끝
SENT_END = re.compile(r'(?:(?<=[다요함음됨임])(?:\([^()]*\))?\.|(?<=[가-힣])(?:\([^()]*\))?[!?]+)(?=\s|$)')


def split_sents(para):
    """끝맺은 문장만 돌려준다. 제목, 양식 칸, 표 칸처럼 끝맺지 않은 조각은 버린다."""
    out, last = [], 0
    for m in SENT_END.finditer(para):
        s = para[last:m.end()].strip()
        last = m.end()
        if len(re.findall(r'[가-힣]', s)) >= 8:
            out.append(s)
    return out


# 개조식 표지: 줄머리 기호, 명사형 끝맺음("~함", "~음", "~됨", "~임")
BULLET = re.compile(r'^\s*([○□■◦•▪●◆◇▶]|-\s)')
NOMEND = re.compile(r'[가-힣](함|음|됨|임)(\([^()]*\))?\.?$')


def items_of(para):
    """문단을 점검 단위 문장으로 나눈다. (문장, 개조식 여부)의 목록.
    끝맺지 않은 문단도 개조식 항목(줄머리 기호 + 명사형 끝 또는 한글 20자 이상,
    또는 명사형 끝 + 한글 8자 이상)이면 한 문장으로 본다."""
    ss = split_sents(para)
    if ss:
        return [(s, bool(BULLET.match(s) or NOMEND.search(s))) for s in ss]
    h = len(re.findall(r'[가-힣]', para))
    if (BULLET.match(para) and (NOMEND.search(para) or h >= 20)) or (NOMEND.search(para) and h >= 8):
        return [(para, True)]
    return []


def locate(sent, lines, start, pos):
    """tex 원문에서 문장이 시작하는 줄 번호를 찾는다 (앞에서부터 차례로)."""
    words = [w for w in sent.split() if re.search(r'[가-힣]{2,}', w)][:4]
    for k in range(len(words) - 1):
        a, b = words[k], words[k + 1]
        for i in range(max(pos, start), len(lines)):
            if a in lines[i] and (b in lines[i] or (i + 1 < len(lines) and b in lines[i + 1])):
                return i + 1
    for w in words:
        for i in range(max(pos, start), len(lines)):
            if w in lines[i]:
                return i + 1
    return None

# ---------------------------------------------------------------- 규칙
# (번호, 이름, 등급, 단위, 정규식) — 1차 검증(학위논문 51개 버전) 결과를 반영한 판
# 받침이 ㄹ인 글자('할', '볼', '줄'). '실수 없이', '홀수'처럼 낱말인 것은 뺀다
RIEUL = ''.join(c for c in map(chr, range(0xAC00 + 8, 0xD7A4, 28)) if c not in '실홀필탈발')
RX = [
    ('K-S03', '이중 피동', '필수', '문장', r'((되어|잊혀|쓰여|불려|짜여|나뉘어|믿겨|담겨|놓여|열려|닫혀)(지|진|질|져|졌))'),
    ('K-S03', '이중 피동(견해 갈림)', '참고', '문장', r'(보여(지|진|질|져|졌))'),
    ('K-S04', '번역 투', '참고', '문장', r'(에 의해|에 의하여|에 의한|[을를] 가진다|[을를] 가지는|[을를] 가지며|[을를] 가지고|[을를] 가집니다|에 있어서|에 있어 |를 통해|을 통해)'),
    ('K-S05', '명사화 동사', '참고', '문장', r'[을를] (수행|진행|실시)(하|한|했|할|합|함)'),
    ('K-S08', '모호한 매개어', '참고', '문장', r'에 대한 \S+의 '),
    ('K-S09', '군더더기', '권장', '문장', r'((하는|할|되는) 것이 가능|[라다]고 할 수 있|라 할 수 있)'),
    ('K-S16', '수사적 대조·거창한 도입', '참고', '문장', r'([이가] 아니라 [^.]*(이다|입니다|이었다|이었습니다)|주목할 (점|만한)|핵심은 |중요한 것은 )'),
    ('K-A01', '부재 주장', '권장', '문장', r'((연구|사례|보고|논문)[은는이가] (없다|없었다|없습니다|없었습니다|드물다|드뭅니다|거의 없)|아는 한|확인한 (연구|사례)는)'),
    ('K-A06', '과장 형용사', '권장', '문장', r'(획기적|혁신적|탁월한|완벽한|압도적)'),
    ('K-A07', '상투적 결론', '참고', '문장', r'(의의가 있(다|습니다)|시사점을 제공|기여할 것으로 기대|[이가] 기대(된다|됩니다)|것으로 기대(된다|됩니다))'),
    ('K-F01', '띄어쓰기(의존 명사)', '필수', '문장', r'((는|은|을|할|한|될|된)것(이|을|은|으로|도|과|만)|(['+RIEUL+r'한된]수 ?있|(?!일)['+RIEUL+r'한된]수 ?없))'),
    ('K-F01', '띄어쓰기(보조 용언)', '참고', '문장', r'(해(볼|보|본|봤)[가-힣])'),
    ('K-F01', '띄어쓰기(-어야 하다)', '필수', '문장', r'[가-힣]야(한다|하는|하며|하고|하므로|하기|할|했|하였|합니다|함)'),
    ('K-F01', '띄어쓰기(만하다)', '참고', '문장', r'(할|될|볼|쓸|갈|올|줄|살|알|들|을)만(한|하다|하)'),
    ('K-F09', '으로서/으로써', '필수', '문장', r'(팀장|팀원|조장|회장|대표|연구원|연구보조원|보조원|연구자|학생|대학원생|저자|제1저자|교신저자|지원자|책임자|일원|구성원|담당자|발표자|참가자|리더)(으로써|로써)'),
    ('K-F05', '줄표', '참고', '문장', r'(—|---)'),
    ('K-F06', '느낌표', '권장', '문장', r'!'),
    ('K-F07', '본문 기호', '권장', '문장', r'[→⇒←↔⟶※~〜]'),
]
# 지원서류에서만 보는 정규식 규칙
RX_APP = [
    ('K-F07', '가운뎃점', '권장', '문장', r'[·ㆍ∙]'),
]
RXC = [(a, b, c, d, re.compile(e)) for a, b, c, d, e in RX]
RXC_APP = [(a, b, c, d, re.compile(e)) for a, b, c, d, e in RX_APP]
# K-P01: 출신이 드러나는 정보 (블라인드 채용)
BLIND = re.compile(r'[가-힣]{1,10}(대학교|대학원|대학병원|고등학교)|지도교수|교수님')

# 표기 혼용 (K-T01): 흔한 이형 쌍. 사용자 용어집이 있으면 그것을 우선한다.
VAR = [('데이터', '자료'), ('모델', '모형'), ('정칙화', '정규화'), ('에포크', '에폭'),
       ('퍼텐셜', '포텐셜'), ('메시지', '메세지'), ('파라미터', '매개변수'), ('파라메터', '파라미터'),
       ('알고리듬', '알고리즘'), ('시뮬레이션', '모의실험'), ('그래프', '그라프'), ('센서', '감지기')]
BATCHIM = {'0': 1, '1': 1, '2': 0, '3': 1, '4': 0, '5': 0, '6': 1, '7': 1, '8': 1, '9': 0}


def kf02(s):
    for m in re.finditer(r'(Figure|Fig\.|Table|그림|표|식|Eq\.?|\[번호\]) ?\(?([0-9]+(?:\.[0-9]+)?)\)?(와|과|를|을|는|은|가|이)(?![가-힣])', s):
        b = BATCHIM[m.group(2)[-1]]
        p = m.group(3)
        if (b and p in '와를는가') or ((not b) and p in '과을은이'):
            return m.group(0)
    return None


# 내용어 추출: 형태소 분석 없이 조사와 흔한 어미를 끝에서 떼어 낸다 (근사)
JOSA = sorted("""으로부터 에서부터 로부터 에서는 에서의 에서도 으로는 으로도 으로서 으로써 에게서 이라는 라는 이라고 라고
까지의 부터 까지 에서 에게 에는 에도 에의 으로 처럼 보다 마다 조차 이며 이고 이나 이란 란 하고 하는 하여 하며 하였다 한다
했다 하기 하였으며 했으며 하지만 하면 함으로써 하도록 된다 되었다 됐다 되는 되어 되며 되고 된 할 한 해 적인 적으로 들은 들이
들을 들의 은 는 이 가 을 를 의 에 로 와 과 도 만 나 인 적 들 다""".split(), key=len, reverse=True)
STOP = set("""본 이 그 저 및 등 수 것 더 매우 각 각각 모든 다른 같은 위 아래 다음 또한 그러나 따라서 이러한 이는 이를 해당
경우 통해 대한 대해 위해 위한 있 있다 있는 없 없다 않 않는 않았 않는다 때문 의해 따라 따른 관한 관해 가장 연구 논문 본문 그림 표
수식 번호 이때 여기 여기서 즉 한편 먼저 마지막 첫째 둘째 셋째 사용 이용 가능 나타 보여 보인 이상 이하 사이 정도 이후 이전 하나 두
세 가지 여러 반면 특히 결과 또는 아니 것이 것은 것을 것으로 이다 이며 이고 한 할 하 되 the of and in to for a is on with by""".split())


def content_words(s):
    out = []
    for w in re.findall(r'[가-힣]+|[A-Za-z][A-Za-z0-9-]*', s):
        if re.match('[A-Za-z]', w):
            w = w.lower()
            if len(w) > 1 and w not in STOP:
                out.append(w)
            continue
        if w in STOP:
            continue
        for _ in range(2):
            for j in JOSA:
                if w.endswith(j) and len(w) - len(j) >= 2:
                    w = w[:-len(j)]
                    break
            else:
                break
        if len(w) >= 2 and w not in STOP:
            out.append(w)
    return out


def isolated(sents):
    """문단의 나머지 문장과 내용어가 하나도 겹치지 않는 문장의 번호.
    네 문장 이상인 문단에서 첫 문장을 빼고 본다. K-C02의 후보일 뿐 오류라는 뜻이 아니다."""
    if len(sents) < 4:
        return []
    T = [set(content_words(s)) for s in sents]
    return [i for i in range(1, len(T)) if len(T[i]) >= 3
            and not T[i] & set().union(*(t for j, t in enumerate(T) if j != i))]


# K-F10: 나열이 아닌데 찍은 쉼표. 접속어, 연결 어미, 조사 바로 뒤의 쉼표를 센다 (괄호 안과 숫자 사이는 뺀다)
CONJ = '그러나|하지만|그리고|또한|또|따라서|그러므로|그런데|그래서|이에|한편|즉|특히|더불어|나아가|아울러|반면|반면에|결국|다만|이후|이때|여기서|먼저|구체적으로|실제로|마지막으로|결과적으로'
LOOSE = re.compile(r'(?:(?:^|(?<=\s))(?:' + CONJ + r')|[가-힣](?:고|며|지만|으나|므로|아서|어서|여서|해서|하여|되어|면|는데|은데|도록|면서|거나|니|은|는|이|가|을|를|에서|에서는|에는|에|으로|로|로서|으로서|로써|으로써|때|후|위해|위하여|통해|따라|경우|결과|보면)),')
LOOSE_END = re.compile(r'[가-힣](?:고|며|지만|으나|므로|아서|어서|여서|해서|하여|되어|면|는데|은데|도록|면서|거나|니),$')
CONJ_HEAD = re.compile(r'^(?:' + CONJ + r')(,?)\s')
# K-C17 후보: 결론을 먼저 던지고 세부를 뒤에 붙이는 표현, 끝맺은 뒤 덧붙인 구절
LEAD = re.compile('^(?:(?:보다 |좀 더 )?(?:구체적으로|자세히|세부적으로)(?:는|,| )|(?:결론|핵심|요점|답|이유|까닭|원인)부터 |한마디로|(?:핵심|결론|요점|관건|답)(?:은|는) |(?:그 |이런 |이러한 )?(?:이유|까닭|원인)(?:은|는) )|(?:이유|까닭|원인|방법|결과|답|결론|차이|효과)(?:은|는|이|가) (?:분명|명확|간단|단순|명백|뚜렷)(?:하다|했다|하였다|합니다|했습니다)\\.$|(?:은|는|이|가) (?:크게 )?(?:두|세|네|다섯|몇) ?가지(?:이다|다|였다|이었다|가 있다|입니다)\\.$')
INVERT = re.compile(r"""(?:[았었였했됐]|[한된이있없니]|하였|되었)다\s?[,:;—–] ?[^\s"”’\'」』)]""")
FRAGMENT = re.compile(r'다\.\s+([^.]{3,60}?(?:때|때문에|위해서?|에서|만큼|까지|처럼|도록|면서|지만|는데|경우에만|경우에|한해서?|이후로))\.(?=\s|$)')


# 링크 주소는 본문이 아니다. [글](주소)는 글만 남긴다
LINK = re.compile(r'\[([^\[\]]*)\]\((?=[^()\s]*[/.#])[^()\s]*\)')
URL = re.compile(r'(?:https?://|www\.|doi:\s?|(?<![\d.])10\.\d{4,}/)(?:[가-힣]+(?=[-_/%])|[^\s가-힣<>()\[\]"\'”’])*(?<![.,;:!?])')
# 따옴표 안은 남의 말이나 예로 든 표현이므로 표현 규칙에서 뺀다
QUOTE = re.compile(r'"[^"]{1,80}"|“[^”]{1,80}”|‘[^’]{1,80}’|`[^`]{1,80}`|(?<![A-Za-z0-9가-힣])\'[^\']{1,80}\'(?![A-Za-z0-9])')


def no_url(p):
    return URL.sub('', LINK.sub(r'\1', p))


def no_quote(s):
    return QUOTE.sub('""', s)


def near_same(words, i):
    """words[i] 뒤에 쉼표가 없으면 같은 말이 붙어 헷갈릴 수 있는 자리인가 ("설명은 한국어로 하고, 한국어 번역본을")"""
    key = lambda w: re.sub(r'[^가-힣A-Za-z0-9]', '', w)[:2]
    a = {key(w) for w in words[max(0, i - 2):i + 1]}
    return any(len(key(w)) == 2 and key(w) in a for w in words[i + 1:i + 3])


ACTION = re.compile(r'(?<![이있없였았었했])고,$')


def action_list(t):
    """동작을 "~고, ~고, ~다"로 늘어놓은 자리 ("원고를 쓰고, 점검하고, 고친다"). 없으면 빈 글"""
    w = t.split()
    at = [i for i, x in enumerate(w) if ACTION.search(x)]
    for a, b in zip(at, at[1:]):
        if b - a <= 4:
            return ' '.join(w[a:b + 2])
    return ''


def loose_commas(t):
    """지워도 될 만한 쉼표의 수. 지우면 헷갈릴 쉼표와, K-S22가 따로 보는 "~고, ~고" 나열은 세지 않는다."""
    w = t.split()
    at = [i for i, x in enumerate(w) if x.endswith(',') and LOOSE.search(x)]
    go = [i for i in at if w[i].endswith('고,')]
    listed = {k for a, b in zip(go, go[1:]) if b - a <= 4 for k in (a, b)}
    return sum(i not in listed and not (LOOSE_END.search(w[i]) and near_same(w, i)) for i in at)


def bare(s):
    return re.sub(r'(?<=\d),\s?(?=\d)', '', re.sub(r'\([^()]*\)|\[[^\]]*\]', '', s))


def style_hits(paras, sents):
    """쉼표 남용(K-F10), 동작 나열(K-S22), 결론을 먼저 던지는 구조의 후보(K-C17).
    기준은 국문 이공계 학술지 논문의 빈도로 정했다: 셋 이상은 문장의 0.6%, 평균 0.9개 초과는 섹션의 3%."""
    hits, total, conj, comma = [], 0, 0, 0
    for idx, (pi, s) in enumerate(sents):
        t = bare(s)
        n = loose_commas(t)
        total += n
        if n >= 3:
            hits.append((idx, 'K-F10', '쉼표 남용', '권장', '문장', f'나열이 아닌 쉼표 {n}개'))
        elif n == 2 and len(s.split()) <= 15:
            hits.append((idx, 'K-F10', '쉼표 남용', '참고', '문장', '짧은 문장에 나열이 아닌 쉼표 2개'))
        m = action_list(no_quote(t))
        if m:
            hits.append((idx, 'K-S22', '동작 나열', '권장', '문장', m))
        m = CONJ_HEAD.match(t)
        if m:
            conj += 1
            comma += m.group(1) == ','
        m = LEAD.search(no_quote(s)) or INVERT.search(no_quote(t))
        if m:
            hits.append((idx, 'K-C17', '결론 먼저 후보', '참고', '문단', m.group(0).strip()))
    if len(sents) >= 10 and total > 0.9 * len(sents):
        hits.append((0, 'K-F10', '쉼표 많은 글', '권장', '문장', f'나열이 아닌 쉼표가 문장마다 평균 {total / len(sents):.1f}개'))
    if comma >= 5 and comma > 0.7 * conj:
        hits.append((0, 'K-F10', '접속어 뒤 쉼표', '참고', '문장', f'접속어 {conj}곳 중 {comma}곳'))
    # 끝맺은 문장 뒤에 떨어져 나온 조각("... 올랐다. 특히 결측이 많을 때.")
    for pi, p in enumerate(paras):
        for m in FRAGMENT.finditer(p):
            near = [i for i, (q, s) in enumerate(sents) if q == pi and 0 <= p.find(s) <= m.start()]
            if near:
                hits.append((near[-1], 'K-C17', '결론 먼저 후보', '참고', '문단', m.group(1).strip()))
        # "이유는 두 가지다."처럼 split_sents가 버리는 짧은 문장. 바로 뒤 문장에 붙여 알린다
        last = 0
        for m in SENT_END.finditer(p):
            s, at, last = p[last:m.end()].strip(), last, m.end()
            if len(re.findall(r'[가-힣]', s)) < 8 and LEAD.search(s):
                near = [i for i, (q, x) in enumerate(sents) if q == pi and p.find(x) > at]
                if near:
                    hits.append((near[0], 'K-C17', '결론 먼저 후보', '참고', '문단', s))
    return hits


def check(paras, glossary=None, genre='학술', limit=None):
    app = genre == '지원서류'
    paras = [no_url(p) for p in paras]
    its = [(pi, s, g) for pi, p in enumerate(paras) for s, g in items_of(p)]
    sents = [(pi, s) for pi, s, _ in its]
    hits = []
    txt = ' '.join(s for _, s in sents)
    pairs = glossary or VAR
    minority = []
    for a, b in pairs:
        ca, cb = txt.count(a), txt.count(b)
        if glossary:      # 용어집: (표준, 이형) → 이형만 지적
            if cb:
                minority.append((b, a))
        elif ca and cb:   # 둘 다 쓰이면 적게 쓰인 쪽을 지적 (같으면 둘 다)
            if ca == cb:
                minority += [(a, b), (b, a)]
            else:
                minority.append((a, b) if ca < cb else (b, a))
    prev_conn = False
    rules = RXC + (RXC_APP if app else [])
    for idx, (pi, s) in enumerate(sents):
        n = len(s.split())
        q = no_quote(s)
        if n > 35:
            hits.append((idx, 'K-S01', '긴 문장', '권장', '문장', f'{n}어절'))
        elif n > 25:
            hits.append((idx, 'K-S01', '긴 문장', '참고', '문장', f'{n}어절'))
        for rid, name, grade, unit, rx in rules:
            m = rx.search(q)
            if m:
                hits.append((idx, rid, name, grade, unit, m.group(0).strip()))
        if len(re.findall(r'적(인|으로)', s)) >= 3:
            hits.append((idx, 'K-S14', '~적 남용', '참고', '문장', '~적 3회 이상'))
        k = kf02(s)
        if k:
            hits.append((idx, 'K-F02', '숫자 뒤 조사', '필수', '문장', k))
        conn = bool(re.match(r'^(또한|더불어|나아가|아울러)', s))
        if conn and prev_conn:
            hits.append((idx, 'K-S12', '문두 접속어 연속', '참고', '문단', s.split()[0]))
        prev_conn = conn
        # K-S19: 한 문장에 수치 3개 이상 (인용 연도는 뺀다)
        nums = re.findall(r'\d+\.\d+|\d{1,3}(?:,\d{3})+|\d+(?:\.\d+)?%', re.sub(r'(?<!\d)(19|20)\d{2}\)', ')', s))
        if app:
            # K-P02: 지원서류에는 구체적 수치를 쓰지 않는다 (연도는 뺀다)
            nn = re.findall(r'\d+(?:[.,]\d+)*%?', re.sub(r'(?<!\d)(19|20)\d{2}(?!\d)', '', s))
            if nn:
                hits.append((idx, 'K-P02', '구체적 수치', '권장', '문단', f'수치 {len(nn)}개'))
        elif len(nums) >= 3:
            hits.append((idx, 'K-S19', '수치 밀도', '권장', '문장', f'수치 {len(nums)}개'))
        for mino, major in minority:
            if mino in s:
                hits.append((idx, 'K-T01', '표기 혼용', '필수', '용어', (f'"{mino}" / "{major}" 같은 수로 섞임' if txt.count(mino) == txt.count(major) else f'"{mino}" (문서 다수: "{major}")')))
    # K-S19: 한 문단에 같은 모형·자료 이름(하이픈이 든 고유명) 3회 이상
    seen = defaultdict(int)
    for idx, (pi, s) in enumerate(sents):
        for name in re.findall(r'(?<![A-Za-z0-9-])[A-Za-z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)+(?![A-Za-z0-9-])', s):
            seen[(pi, name)] += 1
            if seen[(pi, name)] == 3:
                hits.append((idx, 'K-S19', '이름 반복', '권장', '문장', f'"{name}" 같은 문단 3회째'))
    # K-S20: 같은 문말이 한 문단에서 3문장 연속 (끝 한글 4자로 비교)
    prev, run = None, 0
    for idx, (pi, s) in enumerate(sents):
        tail = ''.join(re.findall(r'[가-힣]', re.sub(r'(\([^()]*\))?\.?$', '', s)))
        tail = tail[-6:] if tail.endswith('습니다') else tail[-4:]      # "-했습니다"만 같은 것은 반복으로 보지 않는다
        key = (pi, tail) if len(tail) >= 4 else None
        run = run + 1 if key and key == prev else 1
        prev = key
        if run == 3:
            hits.append((idx, 'K-S20', '문말 반복', '참고', '문단', f'"…{tail}" 3문장 연속'))
    # K-F08: 서술식 글에 섞인 개조식 표지. 절반 넘게 개조식이면 문서 전체에 한 번만 알린다
    gi = [idx for idx, (_, _, g) in enumerate(its) if g]
    if gi and len(gi) * 2 > len(its):
        hits.append((gi[0], 'K-F08', '개조식 문서', '참고', '문단', f'{len(its)}문장 중 {len(gi)}개가 개조식'))
    else:
        for idx in gi:
            s = sents[idx][1]
            m = BULLET.match(s) or NOMEND.search(s)
            hits.append((idx, 'K-F08', '개조식 표지', '권장', '문단', m.group(0).strip()))
    # K-S21: 어미 혼용 ("-하였다"와 "-했다", "-되었다"와 "-됐다"). 적게 쓰인 쪽을 지적한다
    for long_, short_ in (('하였', '했'), ('되었', '됐')):
        end = lambda s, w: re.search(w + r'(?:다|습니다)(\([^()]*\))?\.?$', s)
        il = [i for i, (_, s) in enumerate(sents) if end(s, long_)]
        ish = [i for i, (_, s) in enumerate(sents) if end(s, short_) and not end(s, long_)]
        if il and ish:
            mino, w, other = (il, long_, short_) if len(il) < len(ish) else (ish, short_, long_)
            if len(il) == len(ish):
                mino, w, other = il + ish, long_ + '/' + short_, '같은 수'
            for i in mino:
                hits.append((i, 'K-S21', '어미 혼용', '참고', '문장', f'"-{w}다" (문서 다수: "-{other}다")' if other != '같은 수' else f'"-{long_}다"와 "-{short_}다"가 같은 수로 섞임'))
    # K-P03: 글자 수 범위 (공백 포함)
    if limit and sents:
        lo, hi = limit
        n = sum(len(p) for p in paras)
        if n < lo or n > hi:
            hits.append((0, 'K-P03', '글자 수 범위', '필수', '서류', f'공백 포함 {n}자 (범위 {lo}~{hi}자)'))
    # K-C02 후보: 문단의 나머지와 내용어가 겹치지 않는 문장 (학술만. Claude가 읽고 판단한다)
    if not app:
        group = defaultdict(list)
        for idx, (pi, s, g) in enumerate(its):
            if not g:
                group[pi].append(idx)
        for ids in group.values():
            for i in isolated([sents[k][1] for k in ids]):
                hits.append((ids[i], 'K-C02', '끊긴 문장 후보', '참고', '문단', '같은 문단과 겹치는 낱말 없음'))
    hits += style_hits(paras, sents)
    # K-P01: 출신이 드러나는 정보 (지원서류는 필수, 그 밖에는 블라인드 제출 대비 참고)
    for idx, (pi, s) in enumerate(sents):
        m = BLIND.search(s)
        if m:
            hits.append((idx, 'K-P01', '출신 정보(블라인드)', '필수' if app else '참고', '서류', m.group(0)))
    # K-C08: 같은 문단에 "본 연구에서는" 2회 이상
    per = defaultdict(int)
    for idx, (pi, s) in enumerate(sents):
        if '본 연구에서는' in s:
            per[pi] += 1
            if per[pi] == 2:
                hits.append((idx, 'K-C08', '"본 연구에서는" 반복', '참고', '문단', '같은 문단 2회째'))
    return sents, hits


UNIT_ORDER = {'구조': 0, '문단': 1, '문장': 2}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('file')
    ap.add_argument('--unit', default='문단', choices=['구조', '문단', '문장'])
    ap.add_argument('--genre', default='학술', choices=['학술', '지원서류'])
    ap.add_argument('--limit', help='글자 수 범위: 최소,최대 또는 최대')
    ap.add_argument('--glossary', help='CSV: 표준,이형 (머리줄 없이 한 줄에 한 쌍)')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    f = a.file.lower()
    lines, start = None, 0
    if f.endswith('.tex'):
        paras, lines, start = read_tex(a.file)
    elif f.endswith('.docx'):
        paras = read_docx(a.file)
    elif f.endswith('.hwpx'):
        paras = read_hwpx(a.file)
    elif f.endswith('.txt'):
        paras = read_txt(a.file)
    elif f.endswith('.hwp'):
        sys.exit('바이너리 .hwp는 지원하지 않습니다. 한글에서 [다른 이름으로 저장 → HWPX]로 저장해 주세요.')
    else:
        sys.exit('지원 형식: .tex, .docx, .hwpx, .txt')
    gl = None
    if a.glossary:
        gl = [tuple(r[:2]) for r in csv.reader(open(a.glossary, encoding='utf-8-sig')) if len(r) >= 2 and r[0].strip()]
    lim = None
    if a.limit:
        v = [int(x) for x in re.findall(r'\d+', a.limit)]
        lim = (v[0], v[1]) if len(v) >= 2 else (0, v[0])
    sents, hits = check(paras, gl, a.genre, lim)
    nchar = sum(len(p) for p in paras)
    nchar_ns = sum(len(re.sub(r'\s', '', p)) for p in paras)
    sel = UNIT_ORDER[a.unit]
    shown, counted = [], defaultdict(int)
    for h in hits:
        idx, rid, name, grade, unit, frag = h
        u = UNIT_ORDER.get(unit)
        if unit in ('용어', '서류') or u is None or u <= sel:
            shown.append(h)
        elif grade == '필수':
            counted[unit] += 1          # 고른 단위보다 아래 단위의 필수 오류는 개수만
    pos, loc = 0, {}
    for idx, (pi, s) in enumerate(sents):
        if lines is not None:
            ln = locate(s, lines, start, pos)
            if ln:
                pos = ln - 1
            loc[idx] = f'{ln}줄' if ln else '?'
        else:
            loc[idx] = f'{pi + 1}문단'
    if a.json:
        print(json.dumps({'문장 수': len(sents), '문서 종류': a.genre, '글자 수': {'공백 포함': nchar, '공백 제외': nchar_ns},
                          '지적': [{'위치': loc[i], '규칙': r, '이름': n, '등급': g, '단위': u, '걸린 부분': fr,
                                   '문장': sents[i][1][:80]} for i, r, n, g, u, fr in shown],
                          '아래 단위 필수 오류 수': dict(counted)}, ensure_ascii=False, indent=1))
        return
    print(f'# 기계 점검 결과 ({a.genre}, {a.unit} 단위까지, 문장 {len(sents)}개)\n')
    print(f'글자 수: 공백 포함 {nchar}자, 공백 제외 {nchar_ns}자' + (f' (범위 {lim[0]}~{lim[1]}자)' if lim else '') + '\n')
    order = {'필수': 0, '권장': 1, '참고': 2}
    if not shown:
        print('걸린 문장이 없습니다.')
    else:
        print('| 위치 | 규칙 | 등급 | 걸린 부분 | 문장 앞부분 |\n|---|---|---|---|---|')
        for i, r, n, g, u, fr in sorted(shown, key=lambda h: (order[h[3]], h[0])):
            print(f'| {loc[i]} | {r} {n} | {g} | {fr} | {sents[i][1][:40]}… |')
    for u, c in counted.items():
        print(f'\n{u} 단위 필수 오류 {c}건은 {u} 단위 점검 때 보여 드립니다.')
    n_hit = sum(h[1] != 'K-C02' for h in hits)      # 후보는 지적 수에서 뺀다 (0.4 이전 기록과 비교할 수 있게)
    print(f'\n100문장당 지적 {100 * n_hit / max(1, len(sents)):.1f}건 (같은 문서를 다시 점검할 때 비교용)')


if __name__ == '__main__':
    main()
