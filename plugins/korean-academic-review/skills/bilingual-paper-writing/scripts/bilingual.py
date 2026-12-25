#!/usr/bin/env python3
"""한영 짝 원고: 사용자는 한국어만 고치고, 영문은 바뀐 곳만 따라 고친다 (베타 0.6)

사용법:
  python bilingual.py export 원고_한영.json [-o 폴더]             한국어.txt와 영문.txt를 쓴다
  python bilingual.py diff 원고_한영.json 고친한국어.txt [--part 2,3] -o 새원고_한영.json
                                                                무엇이 바뀌었는지 찾고, 영문을 채울 새 짝 파일을 만든다
  python bilingual.py check 새원고_한영.json                      영문을 채운 뒤 짝이 맞는지 본다

짝 파일(JSON):
  {"terms": [{"ko": "결측", "en": "missing"}],
   "paragraphs": [[{"en": "One or more sentences.", "ko": "그에 대응하는 한국어."}, ...], ...]}
한 칸의 영어와 한국어는 문장 수가 달라도 된다.

고친 한국어는 .txt(줄 하나가 문단 하나), .docx, .hwpx를 받는다. 일부 문단만 받았으면 --part로 문단 번호를 준다.
이 스크립트는 번역하지 않는다. 영문은 Claude가 references/english.md에 따라 쓴다.
"""
import argparse, difflib, json, os, re, sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import text_check as tc
import compare_check as cc

SAME, EDIT, NEW, REWRITE = '유지', '수정', '추가', '다시 씀'
norm = lambda s: re.sub(r'\s+', ' ', s).strip()
_END = re.compile(r'(?<=[가-힣)\]}"”’%])[.?!]["”’]?(?=\s|$)')


def split_ko(p):
    """문장으로 나눈다. 짧거나 끝맺지 않은 조각도 버리지 않는다."""
    out, last = [], 0
    for m in _END.finditer(p):
        out.append(p[last:m.end()].strip())
        last = m.end()
    if p[last:].strip():
        out.append(p[last:].strip())
    return out


def grams(s):
    s = re.sub(r'[^가-힣A-Za-z0-9]', '', s)
    return Counter(s[i:i + 2] for i in range(len(s) - 1))


def dice(a, b):
    return 2 * sum((a & b).values()) / max(1, sum(a.values()) + sum(b.values()))


def inside(a, b):
    """a의 글자 짝 가운데 b에 있는 비율"""
    return sum((a & b).values()) / max(1, sum(a.values()))


# ---------------------------------------------------------------- 맞대기
def align(base, new):
    """base: 원래 칸의 한국어 목록, new: 고친 한국어 문장 목록.
    반환: [(새 문장 번호들, 원래 칸 번호들, 확실한가)]를 새 글의 순서로, 그리고 지워진 칸 번호들"""
    nb, nn = [norm(x) for x in base], [norm(x) for x in new]
    owner = {}                       # 새 문장 -> 원래 칸
    used = {}                        # 원래 칸 -> 새 문장들
    # 1. 글자가 그대로인 칸 (한 칸이 여러 문장일 수 있다)
    j = 0
    while j < len(nn):
        for k in range(min(6, len(nn) - j), 0, -1):
            t = ' '.join(nn[j:j + k])
            c = [i for i, b in enumerate(nb) if b == t and i not in used]
            if c:
                i = min(c, key=lambda i: abs(i - j))
                used[i] = list(range(j, j + k))
                owner.update({x: i for x in used[i]})
                j += k
                break
        else:
            j += 1
    gb, gn = [grams(x) for x in nb], [grams(x) for x in nn]
    # 2. 비슷한 칸 (가까운 자리를 조금 우대)
    L = max(len(nb), len(nn), 1)
    cand = sorted(((dice(gb[i], gn[j]) - 0.1 * abs(i - j) / L, i, j) for i in range(len(nb)) if i not in used
                   for j in range(len(nn)) if j not in owner), reverse=True)
    for v, i, j in cand:
        if v >= 0.35 and i not in used and j not in owner:
            used[i], owner[j] = [j], i
    # 3. 나눈 문장: 이웃 문장이 짝지어진 칸에 내용이 들어 있으면 그 칸에 붙인다
    for order in (range(len(nn)), range(len(nn) - 1, -1, -1)):
        for j in order:
            if j in owner:
                continue
            for x in (j - 1, j + 1):
                i = owner.get(x)
                if i is not None and ' '.join(nn[y] for y in used[i]) != nb[i] and inside(gn[j], gb[i]) >= 0.6:
                    owner[j] = i
                    used[i] = sorted(used[i] + [j])
                    break
    # 4. 합친 문장: 지워진 듯한 칸의 내용이 이웃 칸의 새 문장에 들어 있으면 함께 묶는다
    joined = {}
    for i in range(len(nb)):
        if i in used:
            continue
        for x in (i - 1, i + 1):
            if x in used and ' '.join(nn[y] for y in used[x]) != nb[x] \
                    and inside(gb[i], sum((gn[y] for y in used[x]), Counter())) >= 0.6:
                joined.setdefault(x, []).append(i)
                break
    gone = [i for i in range(len(nb)) if i not in used and not any(i in v for v in joined.values())]
    # 5. 같은 자리에서 통째로 다시 쓴 문장: 앞뒤 짝이 같은 틈에 남은 것끼리 순서대로 잇는다 (대응은 불확실)
    unsure = set()
    j = 0
    while j < len(nn):
        if j in owner:
            j += 1
            continue
        k = j
        while k < len(nn) and k not in owner:
            k += 1
        lo = owner[j - 1] if j else -1
        hi = owner[k] if k < len(nn) else len(nb)
        gap = [i for i in gone if lo < i < hi]
        if gap and len(gap) == k - j:
            for i, y in zip(gap, range(j, k)):
                used[i], owner[y] = [y], i
                unsure.add(i)
                gone.remove(i)
        j = k
    out, seen = [], set()
    for j in range(len(nn)):
        i = owner.get(j)
        if i is None:
            out.append(([j], [], True))
        elif i not in seen:
            seen.add(i)
            out.append((used[i], sorted([i] + joined.get(i, [])), i not in unsure))
    return out, gone


def moved(seq):
    """원래 순서에서 벗어난 칸 (가장 긴 증가 부분열에 들지 않는 것)"""
    n = len(seq)
    best, prev = [1] * n, [-1] * n
    for a in range(n):
        for b in range(a):
            if seq[b] < seq[a] and best[b] + 1 > best[a]:
                best[a], prev[a] = best[b] + 1, b
    keep, a = set(), max(range(n), key=lambda x: best[x]) if n else -1
    while a >= 0:
        keep.add(seq[a])
        a = prev[a]
    return set(seq) - keep


HEDGE = r'할 수 있|될 수 있|수도 있|보인다|보였다|추정|가능성|시사|듯하|것 같|아마|짐작|판단된다|생각된다|기대'
NEG = r'않|없|아니|못하|어렵|불가'
TOPIC = [('부정이 바뀜', NEG), ('단정의 세기가 바뀜', HEDGE + '|' + '|'.join(cc.STRONG)),
         ('인과나 대조가 바뀜', r'때문|므로|따라서|그러나|하지만|반면|지만|그래서|덕분|탓|비록'),
         ('범위나 수량이 바뀜', r'모든|모두|일부|대부분|대체로|각각|오직|만을|뿐|이상|이하|미만|초과')]


def hints(old, new):
    """뜻이 달라졌을 만한 자리. 하나도 없고 내용어가 같으면 표현만 다듬은 것으로 본다."""
    out = []
    (na, ca), (nb, cb) = cc.facts(old), cc.facts(new)
    if na != nb:
        out.append('수치가 바뀜')
    if ca != cb:
        out.append('인용이 바뀜')
    for name, rx in TOPIC:
        if Counter(re.findall(rx, old)) != Counter(re.findall(rx, new)):
            out.append(name)
    past = lambda s: len(re.findall(r'[가-힣]*[았었였했됐졌]다', s))
    if past(old) != past(new):
        out.append('시제가 바뀐 듯')
    a, b = set(tc.content_words(old)), set(tc.content_words(new))
    if a != b:
        minus, plus = [w for w in a - b if w not in new], [w for w in b - a if w not in old]
        if minus or plus:
            out.append('내용어가 바뀜')
    return out or ['표현만 바뀐 듯(영문을 그대로 둘지 먼저 볼 것)']


def word_diff(old, new):
    a, b, o = old.split(), new.split(), []
    for op, i, j, k, l in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == 'equal':
            o.append(' '.join(a[i:j]))
        else:
            o.append((f"[-{' '.join(a[i:j])}-]" if j > i else '') + (f"{{+{' '.join(b[k:l])}+}}" if l > k else ''))
    return ' '.join(o)


def make_diff(pair, paras, part=None):
    """고친 한국어 문단들로 새 짝 파일을 만든다. 그대로인 칸은 영문을 베껴 두고, 바뀐 칸의 영문은 비운다."""
    P = pair['paragraphs']
    pick = [k - 1 for k in part] if part else list(range(len(P)))
    if any(not 0 <= k < len(P) for k in pick):
        sys.exit(f'--part: 문단 번호는 1부터 {len(P)}까지입니다.')
    base = [(p, s) for p in pick for s in P[p]]
    new = [(q, s) for q, t in enumerate(paras) for s in split_ko(t)]
    pairs, gone = align([s['ko'] for _, s in base], [s for _, s in new])
    # 나눈 문장이 문단을 넘으면 첫 문장의 문단에 둔다
    mv = moved([b[0] for _, b, _ in pairs if b])
    out = [[] for _ in paras]
    before = 'start'                 # 새 글에서 바로 앞 칸의 원래 번호
    for js, bs, sure in pairs:
        ko = ' '.join(new[j][1] for j in js)
        q = new[js[0]][0]
        if not bs:
            out[q].append({'status': NEW, 'ko': ko, 'en': ''})
            before = None
            continue
        ko_old, en_old = (' '.join(base[i][1][x] for i in bs) for x in ('ko', 'en'))
        seg = {'status': SAME, 'ko': ko, 'en': en_old, 'en_old': en_old}
        if norm(ko) != norm(ko_old):
            n0 = sum(len(split_ko(base[i][1]['ko'])) for i in bs)
            seg = {'status': EDIT if sure else REWRITE, 'ko': ko, 'en': '', 'en_old': en_old, 'ko_old': ko_old,
                   'diff': word_diff(ko_old, ko), 'hints': hints(ko_old, ko)}
            if len(bs) > 1:
                seg['hints'].insert(0, f'{len(bs)}칸을 합침')
            elif len(js) > n0:
                seg['hints'].insert(0, f'{n0}문장을 {len(js)}문장으로 나눔')
        if bs[0] in mv:
            seg['moved'] = True
        # 앞 칸이 예전과 다르면 영문의 연결어, 대명사, The + 명사가 가리킬 곳을 잃었을 수 있다
        if seg['status'] == SAME and before != (bs[0] - 1 if bs[0] else 'start'):
            seg['seam'] = True
        before = bs[-1]
        out[q].append(seg)
    out = [p for p in out if p]
    dele = [{'para': base[i][0] + 1, 'ko': base[i][1]['ko'], 'en': base[i][1]['en']} for i in gone]
    if part:      # 받지 않은 문단은 그대로 둔다. 고친 문단은 처음 고른 문단 자리에 넣는다
        keep = lambda k: [{'status': SAME, 'ko': s['ko'], 'en': s['en'], 'en_old': s['en']} for s in P[k]]
        slot = [[] for _ in P]
        if len(out) == len(pick):
            for k, p in zip(pick, out):
                slot[k] = [p]
        else:
            slot[pick[0]] = out
        out = [q for k in range(len(P)) for q in (slot[k] if k in pick else [keep(k)])]
    r = {'terms': pair.get('terms', []), 'paragraphs': out, 'deleted': dele}
    return r


# ---------------------------------------------------------------- 한국어와 영어의 짝 점검
MONTH = dict(zip('january february march april may june july august september october november december'.split(), range(1, 13)))
EN_NUM = dict(zip('one two three four five six seven eight nine ten eleven twelve'.split(), range(1, 13)))
EN_NUM.update(zip('first second third fourth fifth sixth seventh eighth ninth tenth'.split(), range(1, 11)), once=1, twice=2, both=2, single=1, half=2)
KO_NUM = [(1, r'한 |하나|첫|단일'), (2, r'두 |둘|양쪽|이중|절반|두번'), (3, r'세 |셋|삼'), (4, r'네 |넷|사분'), (5, r'다섯|오분'), (6, r'여섯'),
          (7, r'일곱'), (8, r'여덟'), (9, r'아홉'), (10, r'열 |열째'), (11, r'열한'), (12, r'열두')]


UNIT = {'백': 1e2, '천': 1e3, '만': 1e4, '억': 1e8, '조': 1e12}
_BIG = re.compile(r'(?:\d[\d,]*(?:\.\d+)?\s?[조억만천백]+\s?)+(?:\d[\d,]*(?![\d.]*\s?[년월일%]))?')


def ko_numbers(t, units=True):
    """units=False면 "30만"을 30으로 읽는다 ("30만 남긴다"의 '만'은 조사일 수 있다)"""
    def big(m):
        total = sec = 0
        for n, u in re.findall(r'(\d[\d,]*(?:\.\d+)?)\s?([조억만천백]*)', m.group(0)):
            v = float(n.replace(',', ''))
            for c in u:
                if c in '백천':
                    v *= UNIT[c]
                else:
                    total += (sec + v) * UNIT[c]
                    sec = v = 0
            sec += v
        return f' {total + sec:.10g} ' if total + sec < 1e9 else f' {int(round(total + sec))} '
    t = re.sub(r'(\d)\s*(?:%|퍼센트)\s*(?:포인트|p\b)', r'\1', t)
    return cc.facts(_BIG.sub(big, t) if units else t)


def en_numbers(t):
    t = re.sub(r'(\d)\s*per\s?cent\b', r'\1%', t)
    scale = {'thousand': 1e3, 'million': 1e6, 'billion': 1e9, 'trillion': 1e12}
    t = re.sub(r'(\d(?:[\d,.]*\d)?)\s*(thousand|million|billion|trillion)\b',
               lambda m: str(int(round(float(m.group(1).replace(',', '')) * scale[m.group(2)]))), t)
    return cc.facts(t)


_ONES = 'one two three four five six seven eight nine'.split()
_TENS = 'twenty thirty forty fifty sixty seventy eighty ninety'.split()
for i, w in enumerate('thirteen fourteen fifteen sixteen seventeen eighteen nineteen'.split()):
    EN_NUM[w] = 13 + i
for i, w in enumerate(_TENS):
    EN_NUM[w] = 20 + 10 * i
    for k, o in enumerate(_ONES):
        EN_NUM[f'{w}[- ]{o}'] = 21 + 10 * i + k
EN_NUM['hundred'] = 100


def _gap(ko, en, units):
    (a, ca), (b, cb) = ko_numbers(ko, units), en_numbers(en)
    f = lambda c: Counter({(f'{float(k.rstrip("%")):g}' if float(k.rstrip('%')) < 1e6 else k.rstrip('%')) + ('%' if k.endswith('%') else ''): v for k, v in c.items()})
    a, b = f(a), f(b)
    ew = {n for w, n in {**EN_NUM, **MONTH}.items() if re.search(rf'\b{w}\b', en, re.I)}
    kw = {n for n, rx in KO_NUM if re.search(rx, ko)}
    x = [k for k in a if k not in b and not (k.isdigit() and int(k) in ew)]
    y = [k for k in b if k not in a and not (k.isdigit() and int(k) in kw)]
    yr = lambda c: Counter(re.findall(r'(?:19|20)\d\d[a-z]?$|^\[\d+\]$|^[^\s\[]+$', k)[0] if re.findall(r'(?:19|20)\d\d[a-z]?$|^\[\d+\]$|^[^\s\[]+$', k) else k for k in c.elements())
    ya, yb = yr(ca), yr(cb)
    z = sorted(set((ya - yb) + (yb - ya)))
    return x, y, z


def number_gap(ko, en):
    """(한국어에만 있는 수, 영어에만 있는 수, 어긋난 인용 연도). 낱말로 쓴 작은 수와 달 이름은 맞는 것으로 본다.
    같은 수를 몇 번 말했는지는 보지 않는다."""
    return min((_gap(ko, en, u) for u in (True, False)), key=lambda r: sum(map(len, r)))


BACK = re.compile(r'^(This|These|That|Those|It|They|Such|Its|Their|However|Therefore|Thus|Hence|Moreover|Furthermore|In addition|In contrast|'
                  r'Consequently|As a result|Accordingly|Nevertheless|Similarly|Also|Then|Instead|The (?:former|latter|same))\b')


def term_in(term, text):
    w = re.escape(term.lower()).replace(r'\ ', r'[\s-]+').replace(r'\-', r'[\s-]+')
    return re.search(r'(?<![a-z])' + w, text.lower()) is not None


def check(pair):
    out = []
    P = pair['paragraphs']
    flat = [(f'{p + 1}-{k + 1}', s) for p, x in enumerate(P) for k, s in enumerate(x)]
    add = lambda g, w, n, d: out.append({'등급': g, '위치': w, '항목': n, '내용': d})
    gone = {norm(d['ko']) for d in pair.get('deleted', [])}
    for idx, (w, s) in enumerate(flat):
        en, ko, st = norm(s.get('en', '')), norm(s.get('ko', '')), s.get('status')
        if not en or not ko:
            add('필수', w, '빈 칸', '영문이 없음' if ko else '한국어가 없음')
            continue
        if re.search(r'[가-힣]', en):
            add('필수', w, '영문에 한글이 남음', re.search(r'[가-힣]+', en).group(0))
        x, y, z = number_gap(ko, en)
        if x or y:
            big = [k for k in x + y if not (k.isdigit() and int(k) <= 12)]
            add('필수' if big else '권장', w, '수치가 서로 다름', f"한국어에만 {', '.join(x) or '없음'}, 영문에만 {', '.join(y) or '없음'}")
        if z:
            add('필수', w, '인용이 서로 다름', ', '.join(z))
        for t in pair.get('terms', []):
            ens = t['en'] if isinstance(t['en'], list) else [t['en']]
            if t['ko'] in ko and not any(term_in(e, en) for e in ens):
                add('권장', w, '용어표와 다름', f"{t['ko']}: {' / '.join(ens)}")
        if re.search(r"\b(?:\w+n['’]t|it['’]s|we['’](?:ve|re|ll)|that['’]s|let['’]s)\b", en, re.I):
            add('권장', w, '줄임꼴', re.search(r"\b\w+['’]\w+\b", en).group(0))
        long_ = max(len(q.split()) for q in re.split(r'(?<=[.?!])\s+(?=[A-Z])', en))
        if long_ > 40:
            add('참고', w, '긴 영문 문장', f'{long_}단어')
        if 'en_old' in s:
            touched = en != norm(s['en_old'])
            if st == SAME and touched and not s.get('note'):
                add('필수', w, '한국어가 그대로인데 영문이 바뀜', '되돌리거나 note에 까닭을 적을 것')
            if st in (EDIT, REWRITE) and not touched and not s.get('note'):
                add('필수', w, '한국어를 고쳤는데 영문이 그대로임', '반영하거나 note에 그대로 둔 까닭을 적을 것')
        if st == SAME and not s.get('note'):
            prev = flat[idx - 1][1] if idx else {}
            if s.get('seam') or prev.get('status') in (EDIT, REWRITE, NEW) and BACK.match(en):
                add('참고', w, '앞 문장이 달라짐(이어지는지 확인)', ' '.join(en.split()[:6]))
    order = {'필수': 0, '권장': 1, '참고': 2}
    out.sort(key=lambda x: order[x['등급']])
    return out


# ---------------------------------------------------------------- 명령
def load_pair(path):
    d = json.load(open(path, encoding='utf-8-sig'))
    if not d.get('paragraphs') or not all(isinstance(p, list) and all('ko' in s for s in p) for p in d['paragraphs']):
        sys.exit('짝 파일 형식이 아닙니다: {"terms": [...], "paragraphs": [[{"en": "...", "ko": "..."}]]}')
    return d


def write(path, text):
    with open(path, 'w', encoding='utf-8') as f:
        f.write(text)
    print('저장:', path)


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest='cmd', required=True)
    e = sub.add_parser('export'); e.add_argument('pair'); e.add_argument('-o', '--out', default='.')
    d = sub.add_parser('diff'); d.add_argument('pair'); d.add_argument('edited'); d.add_argument('--part'); d.add_argument('-o', '--out', required=True)
    c = sub.add_parser('check'); c.add_argument('pair'); c.add_argument('--json', action='store_true')
    a = ap.parse_args()
    pair = load_pair(a.pair)
    if a.cmd == 'export':
        bad = [x for x in check(pair) if x['등급'] == '필수']
        if bad:
            sys.exit('필수 문제가 남아 있습니다. 먼저 check를 실행하세요: ' + '; '.join(f"{x['위치']} {x['항목']}" for x in bad))
        stem = os.path.join(a.out, re.sub(r'_한영$', '', os.path.splitext(os.path.basename(a.pair))[0]))
        os.makedirs(a.out, exist_ok=True)
        for lang, name in (('ko', '한국어'), ('en', '영문')):
            write(f'{stem}_{name}.txt', '\n\n'.join(' '.join(norm(s[lang]) for s in p) for p in pair['paragraphs']) + '\n')
        clean = {'terms': pair.get('terms', []), 'paragraphs': [[{'en': norm(s['en']), 'ko': norm(s['ko'])} for s in p] for p in pair['paragraphs']]}
        write(f'{stem}_한영.json', json.dumps(clean, ensure_ascii=False, indent=1) + '\n')
    elif a.cmd == 'diff':
        if os.path.abspath(a.out) == os.path.abspath(a.pair):
            sys.exit('원래 짝 파일을 덮어쓰지 않습니다. -o에 다른 이름을 주세요.')
        read = {'.txt': tc.read_txt, '.docx': tc.read_docx, '.hwpx': tc.read_hwpx}.get(os.path.splitext(a.edited.lower())[1])
        if not read:
            sys.exit('고친 한국어의 형식: .txt, .docx, .hwpx')
        r = make_diff(pair, read(a.edited), [int(x) for x in re.findall(r'\d+', a.part)] if a.part else None)
        segs = [(f'{p + 1}-{k + 1}', s) for p, x in enumerate(r['paragraphs']) for k, s in enumerate(x)]
        n = Counter(s['status'] for _, s in segs)
        print(f"# 한국어에서 바뀐 곳\n\n유지 {n[SAME]}칸, 수정 {n[EDIT]}칸, 다시 씀 {n[REWRITE]}칸, 추가 {n[NEW]}칸, 삭제 {len(r['deleted'])}칸, "
              f"자리 옮김 {sum(bool(s.get('moved')) for _, s in segs)}칸\n")
        for w, s in segs:
            if s['status'] != SAME or s.get('moved') or s.get('seam'):
                print(f"[{w}] {s['status']}{' (자리 옮김)' if s.get('moved') else ''}{' (앞 문장이 달라짐)' if s.get('seam') else ''}{': ' + ', '.join(s['hints']) if s.get('hints') else ''}")
                print('  한국어:', s.get('diff', s['ko']))
                if s.get('en_old'):
                    print('  지금 영문:', s['en_old'])
        for x in r['deleted']:
            print(f"[원래 {x['para']}문단] 삭제\n  한국어: {x['ko']}\n  지울 영문: {x['en']}")
        print()
        write(a.out, json.dumps(r, ensure_ascii=False, indent=1) + '\n')
    else:
        r = check(pair)
        if a.json:
            print(json.dumps(r, ensure_ascii=False, indent=1))
            return
        print('# 한영 짝 점검\n')
        if not r:
            print('걸린 것이 없습니다.')
        else:
            print('| 등급 | 위치 | 항목 | 내용 |\n|---|---|---|---|')
            for x in r:
                print(f"| {x['등급']} | {x['위치']} | {x['항목']} | {x['내용'].replace('|', '/')} |")
        print('\n수치, 인용, 용어와 바뀐 칸만 봅니다. 뜻이 같은지와 영어로 자연스러운지는 직접 읽어서 확인해야 합니다.')


if __name__ == '__main__':
    main()
