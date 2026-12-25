#!/usr/bin/env python3
"""고친 글을 원문과 대조한다

사용법:
  python compare_check.py 원문 고친글 [--mode 다듬기|요약] [--genre 학술|지원서류] [--json]

--mode 다듬기 (기본): 같은 글을 고친 경우. 수치와 인용이 하나라도 바뀌면 필수로 알린다.
--mode 요약: 긴 원문(학위논문 등)에서 요약본을 만든 경우. 빠진 수치는 괜찮고, 원문에 없는 수치와 인용만 필수로 알린다.

입력: .tex, .docx, .hwpx, .txt, 한영 짝 파일 .json (국문과 영문 모두. 원문과 고친 글의 형식이 달라도 된다)

낱말과 숫자만 비교한다. 주장의 뜻, 범위, 뉘앙스가 바뀌었는지(K-A09)는 판정하지 못하므로
통과해도 Claude나 사용자가 문장마다 읽어야 한다. 글을 고치지는 않는다.
"""
import argparse, json, os, re, sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import text_check as tc
from en_text import content_en, is_ko, split_en

KEEP = 0.7            # 다듬기: 원문 내용어가 남아 있어야 하는 비율
LENGTH = (0.7, 1.4)   # 다듬기: 글자 수 비율의 범위
SUPPORT = 0.5         # 요약: 문장의 내용어가 원문에 있어야 하는 비율
STRONG = ['매우', '크게', '상당히', '뚜렷', '현저', '획기적', '혁신적', '탁월', '압도적', '완벽', '바람직', '반드시',
          '최초', '유일', '입증', '증명', '확실', '항상', '언제나', '그대로 적용', '널리']

STRONG_EN = ['very', 'highly', 'significantly', 'dramatically', 'drastically', 'remarkably', 'substantially', 'clearly', 'obviously', 'undoubtedly', 'completely',
             'always', 'never', 'novel', 'unprecedented', 'superior', 'prove', 'proves', 'proved', 'demonstrate', 'demonstrates', 'demonstrated', 'guarantee', 'guarantees',
             'optimal', 'best', 'first', 'only', 'must', 'ensure', 'ensures']
EN_NUM = dict(zip('one two three four five six seven eight nine ten eleven twelve'.split(), range(1, 13)))


def load(path):
    """(문단 목록, 수치와 인용을 셀 글). tex는 수식 속 숫자와 \\cite도 세야 하므로 따로 읽는다."""
    f = path.lower()
    if f.endswith('.tex'):
        paras = tc.read_tex(path)[0]
        t = open(path, encoding='utf-8', errors='ignore').read()
        i = t.find('\\begin{document}')
        t = t[i:] if i >= 0 else t
        for end in ('\\begin{thebibliography}', '\\bibliography{', '\\printbibliography'):
            if t.find(end) > 0:
                t = t[:t.find(end)]
        t = re.sub(r'\\(url|href)\{[^{}]*\}', ' ', t)
        t = re.sub(r'(?<!\\)%.*', '', t)
        # 조판용 숫자는 뺀다
        t = re.sub(r'\\(label|ref|eqref|autoref|cref|Cref|pageref|input|include|vspace|hspace|setlength|cmidrule|cline|bibliographystyle)\*?(\([^)]*\))?(\[[^\]]*\])?\{[^{}]*\}', ' ', t)
        t = re.sub(r'\\includegraphics(\[[^\]]*\])?\{[^{}]*\}', ' ', t)
        t = re.sub(r'\\(multicolumn|multirow)\{[^{}]*\}\{[^{}]*\}|\\begin\{(tabular|tabularx|minipage|array)\*?\}(\[[^\]]*\])?(\{[^{}]*\}){1,2}|\\resizebox\{[^{}]*\}\{[^{}]*\}', ' ', t)
        t = re.sub(r'\d+(\.\d+)?\s*(\\(line|text|column)width|\\textheight|\\baselineskip|(pt|em|ex|mm|cm)\b)', ' ', t)
        return paras, t.replace('\\%', '%').replace('{,}', ',')
    if f.endswith('.json'):      # 한영 짝 파일은 영문을 대조한다
        with open(path, encoding='utf-8-sig') as h:
            paras = [' '.join(s['en'] for s in p) for p in json.load(h)['paragraphs']]
        return paras, '\n'.join(paras)
    read = {'.docx': tc.read_docx, '.hwpx': tc.read_hwpx, '.txt': tc.read_txt}.get(os.path.splitext(f)[1])
    if not read:
        sys.exit('지원 형식: .tex, .docx, .hwpx, .txt (.hwp는 한글에서 HWPX로 저장)')
    paras = read(path)
    return paras, '\n'.join(paras)


YEAR = r'(?:19|20)\d\d[a-z]?'
NAME = r'([A-Z][A-Za-z-]+|[가-힣]{2,4})'


def facts(t):
    """(수치, 인용)의 Counter. 인용으로 읽은 부분은 수치에서 뺀다."""
    cites = Counter()

    def tex(m):
        cites.update(k.strip() for k in m.group(1).split(',') if k.strip())
        return ' '

    def bracket(m):
        for part in re.split(r'[,;]', m.group(1)):
            r = [int(x) for x in re.findall(r'\d+', part)]
            if len(r) == 2 and r[0] < r[1] <= r[0] + 50:
                cites.update(f'[{k}]' for k in range(r[0], r[1] + 1))
            else:
                cites.update(f'[{k}]' for k in r)
        return ' '

    def paren(m):
        found = False
        for part in m.group(1).split(';'):
            a, y = re.match(r'\s*' + NAME, part), re.findall(YEAR, part)
            if a and y:
                found = True
                cites.update(f'{a.group(1)} {k}' for k in y)
        return ' ' if found else m.group(0)

    def inline(m):
        cites[f'{m.group(1)} {m.group(2)}'] += 1
        return ' '

    t = re.sub(r'\\[cC]ite[a-zA-Z]*\*?(?:\[[^\]]*\])*\{([^}]*)\}', tex, t)
    t = re.sub(r'\[(\d+(?:\s*[,;–~-]\s*\d+)*)\]', bracket, t)
    t = re.sub(r'\(([^()]*,\s*' + YEAR + r'[^()]*)\)', paren, t)
    t = re.sub(r'(?<![가-힣A-Za-z])' + NAME + r'(?:\s*(?:등|외|et al\.?|(?:와|과|and|&)\s*[A-Z가-힣][A-Za-z가-힣-]*))*\s*\((' + YEAR + r')\)', inline, t)
    nums = Counter()
    for m in re.finditer(r'\d+(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?', t):
        pct = re.match(r'\s*(%|퍼센트|프로(?![가-힣])|per ?cent\b)', t[m.end():])
        nums[m.group(0).replace(',', '') + ('%' if pct else '')] += 1
    return nums, cites


def rounded_from(n, pool):
    """n이 원문 수치를 반올림한 값이면 그 원문 수치"""
    v, p = n.rstrip('%'), n.endswith('%')
    d = len(v.split('.')[1]) if '.' in v else 0
    for x in pool:
        w = x.rstrip('%')
        if x.endswith('%') == p and '.' in w and len(w.split('.')[1]) > d and abs(float(w) - float(v)) <= 0.5 * 10 ** -d + 1e-12:
            return x
    return None


def names(t):
    t = re.sub(r'\\[cC]ite[a-zA-Z]*\*?(?:\[[^\]]*\])*\{[^}]*\}|\\(?:begin|end)\{[^}]*\}', ' ', t)
    t = re.sub(r'\\[a-zA-Z]+|\$[^$]*\$', ' ', t)
    return {w.lower(): w for w in re.findall(r'(?<![A-Za-z\\])[A-Za-z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)*', t) if len(w) > 1}


def names_en(t):
    """영문 글에서는 이름과 약어로 보이는 것만: 문장 첫머리가 아닌 대문자 낱말, 대문자가 둘 이상인 낱말"""
    t = re.sub(r'\\[a-zA-Z]+(?:\{[^}]*\})?|\$[^$]*\$', ' ', t)
    out = {}
    for s in split_en(t):
        for m in re.finditer(r'[A-Za-z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)*', s):
            w = m.group(0)
            if len(w) > 1 and (len(re.findall('[A-Z]', w)) > 1 or w[0].isupper() and m.start() > 1):
                out[w.lower()] = w
    return out


def sentences(paras):
    if not is_ko(' '.join(paras)):
        return [s for p in paras for s in split_en(p)]
    return [s for p in paras for s, _ in tc.items_of(p)]


def kept(old, new):
    f = tc.content_words if is_ko(old) else content_en
    a, b = Counter(f(old)), Counter(f(new))
    return sum((a & b).values()) / max(1, sum(a.values()))


def support(sent, source):
    """문장의 내용어 가운데 원문에 나오는 비율 (내용어가 다섯 개보다 적으면 None)"""
    w = set(tc.content_words(sent) if is_ko(sent) else content_en(sent))
    return sum(x in source for x in w) / len(w) if len(w) >= 5 else None


SUBJECT = re.compile(r'[가-힣A-Za-z0-9)](?:은|는|이|가)$')


def lost_commas(po, pn):
    """쉼표를 뺀 뒤 헷갈릴 수 있는 자리: (같은 말이 붙은 곳, 앞뒤 절의 주어가 다른 곳)"""
    new = ' ' + ' '.join(' '.join(tc.bare(tc.no_url(p)).split()) for p in pn) + ' '
    same, subj = [], []
    for s in sentences([tc.no_url(p) for p in po]):
        w = tc.bare(s).split()
        for i in range(1, len(w) - 1):
            if not tc.LOOSE_END.search(w[i]) or f' {w[i - 1]} {w[i][:-1]} {w[i + 1]} ' not in new:
                continue
            show = ' '.join(w[max(0, i - 2):i] + [w[i][:-1]] + w[i + 1:i + 3])
            if tc.near_same(w, i):
                same.append(show)
            elif any(SUBJECT.search(x) for x in w[max(0, i - 8):i]) and any(SUBJECT.search(x) for x in w[i + 1:i + 4]):
                subj.append(show)
    return same, subj


def compare(old, new, mode='다듬기', genre='학술'):
    (po, to), (pn, tn) = old, new
    out = []
    add = lambda grade, name, detail: out.append({'등급': grade, '항목': name, '내용': detail})
    (no, co), (nn, cn) = facts(to), facts(tn)
    polish = mode == '다듬기'
    show = lambda c: ', '.join(f'{k}({v}회)' if v > 1 else k for k, v in c.items())

    if polish:
        plus, minus = nn - no, no - nn
        gone, extra = co - cn, cn - co
    else:
        plus, minus = Counter({k: v for k, v in nn.items() if k not in no}), Counter()
        gone, extra = Counter(), Counter({k: v for k, v in cn.items() if k not in co})
    ko = is_ko(' '.join(po))
    if polish and not ko:        # 3을 three로 쓰는 것은 바뀐 것이 아니다
        word = lambda t: Counter(EN_NUM[w] for w in re.findall(r'[a-z]+', t.lower()) if w in EN_NUM)
        wo, wn = word(to), word(tn)
        minus = Counter({k: v for k, v in minus.items() if not (k.isdigit() and int(k) in (wn - wo))})
        plus = Counter({k: v for k, v in plus.items() if not (k.isdigit() and int(k) in (wo - wn))})
    for k in list(plus):
        r = rounded_from(k, minus if polish else no)
        if r:
            add('참고', '반올림으로 보이는 수치', f'{r}에서 {k}로')
            del plus[k]
            if polish:
                minus -= Counter([r])
    if plus:
        add('필수', '원문에 없는 수치', show(plus))
    if minus:
        add('필수', '사라진 수치', show(minus))
    if extra:
        add('필수', '원문에 없는 인용', show(extra))
    if gone:
        add('필수', '사라진 인용', show(gone))

    so, sn = sentences(po), sentences(pn)
    # 같은 수치가 순서만 바뀐 문장: 수치와 대상의 짝이 어긋났을 수 있다
    seq = lambda s: re.findall(r'\d+(?:\.\d+)?', s)
    src = {}
    for s in so:
        q = seq(s)
        if len(set(q)) >= 2:
            src.setdefault(tuple(sorted(q)), []).append(q)
    for s in sn:
        q = seq(s)
        if len(set(q)) >= 2 and tuple(sorted(q)) in src and q not in src[tuple(sorted(q))]:
            add('권장', '수치 순서가 바뀜(짝 확인)', s[:40])

    bo, bn = ' '.join(po), ' '.join(pn)
    a, b = (names(to), names(tn)) if ko else (names_en(to), names_en(tn))
    a.update({w.lower(): w for w in re.findall(r'[A-Za-z][\w-]*', to)} if not ko else {})
    new_names = [b[k] for k in sorted(b) if k not in a]
    if new_names:
        add('권장', '원문에 없는 영문 이름', ', '.join(new_names[:15]) + (f' 외 {len(new_names) - 15}개' if len(new_names) > 15 else ''))
    num = (lambda w, t: t.count(w)) if ko else (lambda w, t: len(re.findall(r'\b' + w + r'\b', t.lower())))
    st = [w for w in (STRONG if ko else STRONG_EN) if (num(w, bn) > num(w, bo) if polish else num(w, bn) and not num(w, bo))]
    if st:
        add('권장', '새로 들어온 강한 표현' + ('(K-S13, K-A09)' if ko else '(E-04)'), ', '.join(st))

    ratio = len(bn) / max(1, len(bo))
    keep = kept(bo, bn)
    if polish:
        if keep < KEEP:
            add('권장', '원문 내용이 많이 사라짐', f'내용어의 {keep:.0%}만 남음')
        if not LENGTH[0] <= ratio <= LENGTH[1]:
            add('권장', '길이가 크게 바뀜', f'원문의 {ratio:.0%}')
    source = re.sub(r'\s+', ' ', bo + ' ' + to).lower()
    for s in sn:
        v = support(s, source)
        if v is not None and v < SUPPORT:
            add('권장', '원문에 근거가 적은 문장' + ('(K-A10 후보)' if ko else '(E-02 후보)'), f'내용어의 {v:.0%}만 원문에 있음: {s[:40]}')

    if not ko:
        order = {'필수': 0, '권장': 1, '참고': 2}
        out.sort(key=lambda x: order[x['등급']])
        verdict = '되돌리거나 다시 고칠 것' if any(x['등급'] == '필수' for x in out) else ('확인할 곳 있음' if out else '걸린 것 없음')
        return {'판정': verdict, '방식': mode, '지적': out, '요약': {'글자 수': [len(bo), len(bn)], '내용어 유지율': round(keep, 2)}}

    if polish:
        same, subj = lost_commas(po, pn)
        for x in same:
            add('권장', '쉼표를 뺀 뒤 헷갈릴 수 있음(같은 말이 붙음)', x)
        if subj:
            add('참고', '쉼표를 뺀 곳에서 앞뒤 절의 주어가 다름', ' / '.join(subj[:5]) + (f' 외 {len(subj) - 5}곳' if len(subj) > 5 else ''))

    # 규칙 지적 수의 변화: 고친 뒤 늘어난 규칙만 알린다
    def tally(p):
        s, h = tc.check(p, None, genre)
        return len(s), Counter((x[1], x[2], x[3]) for x in h if x[1] != 'K-C02')
    (ln, ho), (mn, hn) = tally(po), tally(pn)
    if polish:
        for (rid, name, grade), v in (hn - ho).items():
            if grade != '참고':
                add('필수' if grade == '필수' else '권장', '고친 뒤 늘어난 지적', f'{rid} {name} {v}건')
    per = lambda h, n, g: round(100 * sum(v for k, v in h.items() if k[2] == g) / max(1, n), 1)
    order = {'필수': 0, '권장': 1, '참고': 2}
    out.sort(key=lambda x: order[x['등급']])
    must = any(x['등급'] == '필수' for x in out)
    verdict = '되돌리거나 다시 고칠 것' if must else ('확인할 곳 있음' if out else '걸린 것 없음')
    return {'판정': verdict, '방식': mode, '지적': out,
            '요약': {'글자 수': [len(bo), len(bn)], '내용어 유지율': round(keep, 2),
                    '100문장당 필수': [per(ho, ln, '필수'), per(hn, mn, '필수')],
                    '100문장당 권장': [per(ho, ln, '권장'), per(hn, mn, '권장')]}}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('old', help='원문')
    ap.add_argument('new', help='고친 글')
    ap.add_argument('--mode', default='다듬기', choices=['다듬기', '요약'])
    ap.add_argument('--genre', default='학술', choices=['학술', '지원서류'])
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    r = compare(load(a.old), load(a.new), a.mode, a.genre)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return
    q = r['요약']
    print(f"# 원문 대조 결과 ({r['방식']})\n\n판정: {r['판정']}\n")
    if r['지적']:
        print('| 등급 | 항목 | 내용 |\n|---|---|---|')
        for x in r['지적']:
            print(f"| {x['등급']} | {x['항목']} | {x['내용'].replace('|', '/')} |")
    print(f"\n글자 수 {q['글자 수'][0]}자에서 {q['글자 수'][1]}자로, 내용어 유지율 {q['내용어 유지율']:.0%}")
    for g in ('필수', '권장') if '100문장당 필수' in q else ():
        print(f"100문장당 {g} 지적 {q['100문장당 ' + g][0]}건에서 {q['100문장당 ' + g][1]}건으로")
    print('\n낱말과 숫자만 비교한 결과입니다. 뜻과 주장 범위(K-A09)는 문장마다 읽어서 확인해야 합니다.')


if __name__ == '__main__':
    main()
