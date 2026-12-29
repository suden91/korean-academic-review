#!/usr/bin/env python3
"""글의 흐름 진단: 계층 은닉 마르코프 모형

사용법:
  python flow_check.py 원고.tex|.docx|.hwpx|.txt               제목으로 섹션을 나눠 초록, 서론, 관련 연구, 고찰, 결론을 모두 진단한다
  python flow_check.py 글.txt|.docx|.hwpx|.tex --kind 초록|서론|관련연구|결론|고찰 [--before 고치기전] [--json]
  python flow_check.py 원고_한영.json --kind 서론 [--lang ko]     짝 파일은 영문을 진단하고 한국어로도 위치를 보여 준다

P(글) = P(문단 기능의 연쇄 | 섹션) x P(문장 기능의 연쇄 | 문단 기능) x P(단서 | 문장 기능)

이공계 학술지에서 인용이 많은 논문으로 비지도 학습한 모형(models/flow_ko.json, flow_en.json)으로
글의 순서와 구성이 그 논문들의 범위에서 벗어난 곳을 찾는다. 0이면 모두 범위 안이다.
언어는 글을 보고 정한다. --kind를 주면 글 전체를 그 섹션 하나로 본다. 전형적인 글인지를 볼 뿐 좋은 글인지는 재지 않는다.

입력: .txt(빈 줄로 문단을 나눔. 빈 줄이 없으면 줄 하나가 문단 하나), .docx, .hwpx, .tex, 짝 파일 .json.
numpy가 필요하다. 글을 고치거나 외부로 보내지 않는다.
"""
import argparse, itertools, json, os, re, sys
from collections import Counter

try:
    import numpy as np
except ImportError:
    sys.exit('numpy가 필요합니다: pip install numpy')

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import text_check as tc
from en_text import STOP as _STOP, is_ko, split_en
MODELS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'models')
SECTIONS = ['abstract', 'intro', 'related', 'body', 'conclusion', 'discussion']      # 고찰은 영문 모형에만 있다
KINDS = {'초록': 'abstract', '서론': 'intro', '관련연구': 'related', '결론': 'conclusion', '고찰': 'discussion',
         'abstract': 'abstract', 'intro': 'intro', 'related': 'related', 'conclusion': 'conclusion', 'discussion': 'discussion'}
KO_KIND = {v: k for k, v in list(KINDS.items())[:5]}
LAMBDA = 4.0                    # 이웃한 단위의 내용어 유사도 가중치
N_PERM = 400                    # 견줄 순서의 수. 여섯 단위까지는 가능한 순서를 모두 본다
MIN_PAR, MIN_SENT = 3, 4        # 순서를 따질 수 있는 최소 문단 수, 문장 수
LOW, OVER, MUST = 0.05, 0.99, 0.80

# ---------------------------------------------------------------- 문장과 단서
_SUBS = [(re.compile(a, f), b) for a, f, b in [
    (r'\([^()]*(?:19|20)\d\d[a-z]?[^()]*\)|\[[\d,;\s\u2013-]+\]|\[[^\]]*(?:19|20)\d\d[^\]]*\]', 0, ' _cite_ '),
    (r'\bet al\.?(?:\s*,?\s*\(?(?:19|20)\d\d[a-z]?\)?)?|\b[A-Z][a-z]+ \((?:19|20)\d\d[a-z]?\)', 0, ' _cite_ '),
    (r'\b(?:fig(?:ure)?s?|tab(?:le)?s?)\.?\s*\d+\w*', re.I, ' _figure_ '),
    (r'\b(?:sec(?:tion)?s?|chapter)\.?\s*\d[\d.]*', re.I, ' _section_ '),
    (r'\b(?:eq(?:uation)?s?)\.?\s*\(?\d+\)?', re.I, ' _equation_ '),
    (r'\d+(?:[.,]\d+)*\s*%', 0, ' _percent_ '),
    (r'\d+(?:[.,]\d+)*', 0, ' _num_ '),
    (r'[=\u2208\u2211\u220f\u2264\u2265\u223c\u2192\u03b1-\u03c9]', 0, ' _math_ ')]]
_TOKEN = re.compile(r"_[a-z]+_|[a-z]+(?:'[a-z]+)?|\?|:")
def words_en(s):
    for pat, rep in _SUBS:
        s = pat.sub(rep, s)
    return _TOKEN.findall(s.lower())


def tokens_en(s):
    """영문 단서: 두루 쓰이는 낱말, 문장 첫 낱말(S1:)과 첫 두 낱말(S2:), 인용·그림·수식·숫자 기호"""
    t = [w for w in words_en(s) if len(w) > 1 or w in 'ai?:']
    o, a = set(t), [w for w in t if w not in '?:']
    if a:
        o.add('S1:' + a[0])
    if len(a) > 1:
        o.add(f'S2:{a[0]} {a[1]}')
    return o


_CONN = re.compile(r'^(또한|더불어|나아가|아울러|그러나|하지만|따라서|그러므로|이에|이는|이를|이로|이러한|이런|이와|이때|이처럼|그 결과|'
                   r'그런데|반면|한편|즉|다만|특히|예를 들|첫째|둘째|셋째|넷째|마지막으로|다음으로|그리고|여기서|이후|결과적으로|최근|현재|일반적으로|먼저|우선)')
_KCITE = re.compile(r'\([^()]*(?:19|20)\d\d[a-z]?[^()]*\)|\[\d[\d,\s\-–~]*\]|등\s*\((?:19|20)\d\d[a-z]?\)|'
                    r'[A-Z][A-Za-z]+\s*(?:et al\.?|등|and [A-Z][a-z]+)\s*\(?(?:19|20)\d\d[a-z]?\)?')


def tokens_ko(s):
    """국문 단서: 문장 끝(E:), 문장 앞 접속어(C:), 짧은 어절(F:), 내용어(W:), 인용·그림·수식·숫자 기호"""
    o, t = set(), _KCITE.sub(' CITE ', s)
    for tag, rx in (('_cite_', r'CITE'), ('_figure_', r'(?:Fig|Figure|Table|그림|표|사진|Photo)\s*\.?\s*\d'),
                    ('_equation_', r'(?:식|Eq|수식)\s*\.?\s*\(?\d'), ('_section_', r'\d+\s*(?:장|절)(?:에|의|은|는|에서)'), ('_percent_', r'\d\s*%')):
        if re.search(rx, t):
            o.add(tag)
    if re.search(r'\d', re.sub(r'(?:Fig|Figure|Table|그림|표|식|Eq)\s*\.?\s*\(?\d+', ' ', t)):
        o.add('_num_')
    h = re.sub(r'[^가-힣]', '', re.sub(r'\([^()]*\)', '', s))
    o.add('E:' + (h[-3:-1] if h.endswith('다') else h[-2:]))
    s = re.sub(r'[가-힣]+[^가-힣]*$', '', s)      # 끝 어절은 E:로 이미 셌다
    m = _CONN.match(s)
    if m:
        o.add('C:' + m.group(1))
    o.update('F:' + w for w in re.findall('[가-힣]+', s) if len(w) <= 5)
    o.update('W:' + w for w in tc.content_words(s) if re.match('[가-힣]', w) and 'F:' + w not in o)
    return o


def cohesion(units, lang):
    """단위끼리의 내용어 코사인 유사도. 모형은 주제를 보지 않으므로 이 항이 맡는다."""
    bags = []
    for u in units:
        if lang == 'ko':
            bags.append(Counter(tc.content_words(u)))
            continue
        w = [w for w in words_en(u) if len(w) > 2 and w not in _STOP and not w.startswith('_')]
        bags.append(Counter(x[:-1] if x.endswith('s') and not x.endswith('ss') else x for x in w))
    ix = {w: i for i, w in enumerate(sorted({w for b in bags for w in b}))}
    V = np.zeros((len(units), max(1, len(ix))))
    for i, b in enumerate(bags):
        for w, c in b.items():
            V[i, ix[w]] = 1 + np.log(c)
    V /= np.maximum(np.linalg.norm(V, axis=1, keepdims=True), 1e-12)
    return V @ V.T


def orders(n, m=N_PERM):
    """견줄 순서들. 첫 줄은 원래 순서"""
    if n <= 6:
        return np.array(list(itertools.permutations(range(n))))
    rng = np.random.default_rng(0)
    return np.stack([np.arange(n)] + [rng.permutation(n) for _ in range(m)])


def log_posterior(score):
    """원래 순서의 로그 사후확률에 견준 순서의 수를 더한 값. 모든 순서가 똑같이 그럴듯하면 0이고, 클수록 원래 순서가 두드러진다"""
    m = score.max()
    return float(score[0] - m - np.log(np.exp(score - m).mean()))


# ---------------------------------------------------------------- 모형
class Flow:
    def __init__(self, lang='en'):
        self.lang, self.tokens = lang, tokens_ko if lang == 'ko' else tokens_en
        path = os.path.join(MODELS, f'flow_{lang}.json')
        if not os.path.exists(path):
            sys.exit('영문 모형은 bilingual-paper-writing 플러그인에 있습니다. 영문 원고는 그 플러그인으로 진단하세요.')
        with open(path, encoding='utf-8') as f:
            d = json.load(f)
        for k in ('pi', 'T', 'pend', 'init', 'A', 'end', 'theta'):
            setattr(self, k, np.array(d[k], dtype=np.float64))
        self.S, self.K = int(d['S']), int(d['K'])
        self.index = {str(w): i for i, w in enumerate(d['vocab'])}
        n = d['names']
        self.label = {int(k): v[0] for k, v in n['sentence'].items()}
        self.skip, self.vague = set(n.get('noise', [])), set(n.get('vague', []))
        self.ref = {}
        for part in ('share', 'order'):
            with open(os.path.join(MODELS, f'flow_{lang}_ref_{part}.json'), encoding='utf-8') as f:
                for key, v in json.load(f).items():
                    _, kind, name = key.split('|')
                    self.ref.setdefault(kind, {})[name] = np.array(v, dtype=int if name.endswith('_n') else float)

    def emission(self, sents):
        """문장별, 문장 기능별 단서 로그우도"""
        X = np.zeros((len(sents), len(self.index)))
        for i, s in enumerate(sents):
            for w in self.tokens(s):
                if w in self.index:
                    X[i, self.index[w]] = 1
        a, b = np.log(self.theta), np.log1p(-self.theta)
        return X @ (a - b).T + b.sum(1)

    def par_loglik(self, B):
        """B [묶음, 문장, 기능]: 길이가 같은 문단들. 문단 기능별 로그우도 [묶음, K]"""
        m = B.max(2)
        E = np.exp(B - m[..., None])
        ll = np.repeat(m.sum(1)[:, None], self.K, 1)
        f = self.init[None] * E[:, None, 0]
        for i in range(B.shape[1]):
            if i:
                f = np.einsum('nkq,kqz->nkz', f, self.A) * E[:, None, i]
            t = f.sum(2)
            ll += np.log(t)
            f = f / t[..., None]
        return ll + np.log((f * self.end[None]).sum(2))

    def section_fb(self, L, c):
        """문단 층의 전방-후방: (로그우도, 문단 기능의 사후확률)"""
        n, m = len(L), L.max(1)
        E = np.exp(L - m[:, None])
        f, sc = np.zeros_like(E), np.zeros(n)
        for t in range(n):
            v = (self.pi[c] if t == 0 else f[t - 1] @ self.T[c]) * E[t]
            sc[t] = v.sum()
            f[t] = v / sc[t]
        e = f[-1] @ self.pend[c]
        b = np.zeros_like(E)
        b[-1] = self.pend[c] / e
        for t in range(n - 2, -1, -1):
            b[t] = self.T[c] @ (E[t + 1] * b[t + 1]) / sc[t + 1]
        return m.sum() + np.log(sc).sum() + np.log(e), f * b

    def sent_post(self, B, w):
        """문장 기능의 사후확률 [문장, 기능]. w: 문단 기능의 확률"""
        n = len(B)
        E = np.exp(B - B.max(1, keepdims=True))
        f, sc = np.zeros((n, self.K, self.S)), np.zeros((n, self.K))
        for i in range(n):
            v = (self.init if i == 0 else np.einsum('kq,kqz->kz', f[i - 1], self.A)) * E[i]
            sc[i] = v.sum(1)
            f[i] = v / sc[i][:, None]
        b = np.zeros_like(f)
        b[-1] = self.end / (f[-1] * self.end).sum(1)[:, None]
        for i in range(n - 2, -1, -1):
            b[i] = np.einsum('kzq,kq->kz', self.A, E[i + 1] * b[i + 1]) / sc[i + 1][:, None]
        w = np.where(w < 1e-6, 0, w)
        return np.einsum('k,nkz->nz', w, f * b)

    def section_ll(self, L, c, O):
        """순서마다 문단 층의 로그우도"""
        m = L.max(1)
        E = np.exp(L - m[:, None])[O]
        v, ll = self.pi[c] * E[:, 0], np.full(len(O), m.sum())
        for t in range(O.shape[1]):
            if t:
                v = (v @ self.T[c]) * E[:, t]
            z = v.sum(1)
            ll += np.log(z)
            v = v / z[:, None]
        return ll + np.log(v @ self.pend[c])

    # ---------- 순서 점수와 진단 ----------
    def par_order(self, L, c, pars, O):
        V = cohesion([' '.join(p) for p in pars], self.lang)
        return self.section_ll(L, c, O) + LAMBDA * V[O[:, :-1], O[:, 1:]].sum(1)

    def sent_order(self, B, w, sents, O):
        x = self.par_loglik(B[O]) + np.log(w + 1e-12)
        m = x.max(1, keepdims=True)
        V = cohesion(sents, self.lang)
        return m[:, 0] + np.log(np.exp(x - m).sum(1)) + LAMBDA * V[O[:, :-1], O[:, 1:]].sum(1)

    def order_ref(self, kind, what, n):
        """길이가 비슷한 학술지 논문의 기준 분포(분위수). 없으면 None"""
        q = self.ref[kind].get(what)
        return None if q is None else q[int(np.searchsorted(self.ref[kind][what + '_n'], n, side='right')) - 1]

    def diagnose(self, pars, kind):
        """pars: 문단마다 문장 목록. 반환: 목적함수, 지적, 문장 기능, 모형이 고른 문단 순서"""
        c, ref = SECTIONS.index(kind), self.ref[kind]
        Bs = [self.emission(p) for p in pars]
        L = np.concatenate([self.par_loglik(B[None]) for B in Bs])
        W = self.section_fb(L, c)[1]
        Z = [self.sent_post(B, w) for B, w in zip(Bs, W)]
        allZ = np.concatenate(Z)
        present, share, n = allZ.max(0) > 0.5, allZ.mean(0), len(allZ)
        pct = lambda q, v: float(np.interp(v, q, np.linspace(0, 1, len(q))))

        def penalty(q, v):
            lo, med = np.interp([LOW, 0.5], np.linspace(0, 1, len(q)), q)
            return max(0.0, (lo - v) / (med - lo))
        out, sp, best = [], 0.0, None
        add = lambda par, name, text: out.append({'문단': par, '종류': name, '내용': text})
        q = self.order_ref(kind, 'par', len(pars)) if len(pars) >= MIN_PAR else None
        if q is not None:
            v = log_posterior(self.par_order(L, c, pars, orders(len(L))))
            pen = penalty(q, v)
            if pen > 0:
                sp += pen
                P = orders(len(L), 3000)
                best = [int(i) + 1 for i in P[int(np.argmax(self.par_order(L, c, pars, P)))]]
                add(None, '문단 순서', f'문단 순서가 학술지 논문의 흐름에서 벗어남(하위 {pct(q, v):.0%}). 모형이 고른 순서: {", ".join(map(str, best))}')
        long = n >= float(ref['n_med'])
        if long:
            must = [z for z in np.where(ref['present'] >= MUST)[0] if z not in self.skip and z not in self.vague]
            miss = [z for z in must if not present[z]]
            sp += len(miss) / len(must) if must else 0
            for z in miss:
                add(None, '빠진 기능', f"'{self.label[z]}' 문장이 없음(학술지 논문의 {ref['present'][z]:.0%}에 있음)")
        q = ref['share'][int(long)]
        for z in range(self.S):
            hi, med = np.interp([OVER, 0.5], np.linspace(0, 1, len(q)), q[:, z])
            if z not in self.skip and share[z] > hi:
                sp += (share[z] - hi) / max(hi - med, 1e-3)
                add(None, '지나친 기능', f"'{self.label[z]}' 문장이 {share[z]:.0%}로 많음(학술지 논문의 중앙값 {med:.0%})")
        pens = []
        for j, p in enumerate(pars):
            if len(p) >= MIN_SENT:
                pens.append(penalty(self.order_ref(kind, 'sent', len(p)), log_posterior(self.sent_order(Bs[j], W[j], p, orders(len(p))))))
                if pens[-1] > 0:
                    add(j + 1, '문장 순서', '문장 순서가 학술지 논문의 흐름에서 벗어남')
        pp = float(np.mean(pens)) if pens else 0.0
        return {'목적함수': sp + pp, '문단 구성': sp, '문장 순서': pp, '지적': out, '문단 순서 제안': best,
                '문장 기능': [[self.label[int(z)] for z in x.argmax(1)] for x in Z]}


# ---------------------------------------------------------------- 입력과 출력
HEADS = [      # 큰 제목을 섹션 종류로. 앞에 있는 것이 먼저다
    ('abstract', r'^(?:abstract|초록|요약|국문초록|요약문)$'),
    ('body', r'results?and|실험및|결과및|방법및'),
    ('intro', r'^(?:introduction|서론|머리말|연구(?:의)?배경(?:및목적)?)'),
    ('related', r'relatedwork|previouswork|priorwork|literaturereview|선행연구|관련연구|이론적배경|문헌연구'),
    ('conclusion', r'conclu|^summary|futurework|결론|맺음말|결언'),
    ('discussion', r'^(?:general)?discussions?$|^고찰$|^논의$'),
]
_STOPHEAD = re.compile(r'^(?:references?|bibliography|acknowledge?ments?|appendix|참고문헌|감사의글|부록|funding|authorcontributions?|dataavailability.*|conflictsofinterest)', re.I)
_NUM = re.compile(r'^\s*(?:제?\s*\d{1,2}(?:\.\d{1,2})*\s*[.장]?|[IVX]{1,4}\.|[ⅠⅡⅢⅣⅤⅥⅦⅧ]\s*\.?)\s*')


def head_kind(h):
    k = re.sub(r'[^A-Za-z가-힣]', '', _NUM.sub('', h)).lower()
    if _STOPHEAD.match(k):
        return 'stop'
    return next((n for n, rx in HEADS if re.search(rx, k)), 'body')


def _tex(path):
    """tex의 제목, 인용, 번호, 수식을 모형이 읽는 꼴로 바꾼 뒤 text_check로 읽는다"""
    import tempfile
    with open(path, encoding='utf-8', errors='ignore') as f:
        t = re.sub(r'(?<!\\)%.*', '', f.read())
    t = re.sub(r'\\begin\{abstract\}', '\n\n@@Abstract@@\n\n', t)
    t = re.sub(r'\\end\{abstract\}', '\n\n@@본문@@\n\n', t)
    t = re.sub(r'\\(section|chapter)\*?(?:\[[^\]]*\])?\{((?:[^{}]|\{[^{}]*\})*)\}', lambda m: f'\n\n@@{re.sub(chr(92) * 2 + "[a-zA-Z]+|[{}]", "", m.group(2))}@@\n\n', t)
    t = re.sub(r'~?\\[cC]ite[a-zA-Z]*\*?(?:\[[^\]]*\])*\{[^}]*\}', ' [1]', t)
    t = re.sub(r'\\(?:eq|auto|c|C|page)?ref\{[^}]*\}', '1', t)
    fd, p = tempfile.mkstemp('.tex')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(t)
        paras = tc.read_tex(p)[0]
    finally:
        os.remove(p)
    ko = is_ko(' '.join(paras))
    return [p if ko else re.sub(r'\[(?:그림|표)\]', ' ', re.sub(r'\[수식\]|(?<![\w-])X(?![\w-])', ' \u2208 ', p)) for p in paras]


def paragraphs(path):
    f = path.lower()
    if f.endswith('.txt'):
        with open(path, encoding='utf-8-sig') as h:
            t = h.read().replace('\r', '')
        return re.split(r'\n\s*\n', t.strip()) if re.search(r'\n\s*\n', t.strip()) else t.split('\n')
    if f.endswith('.docx'):
        return tc.read_docx(path)
    if f.endswith('.hwpx'):
        return tc.read_hwpx(path)
    if f.endswith('.tex'):
        return _tex(path)
    sys.exit('지원 형식: .txt, .docx, .hwpx, .tex, 짝 파일 .json')


def heading(p):
    """제목 줄이면 제목. tex는 표시로, 나머지는 짧고 끝맺지 않은 줄로 안다"""
    p = p.strip()
    m = re.match(r'^@@(.*)@@$', p)
    if m:
        return m.group(1).strip()
    if '\n' in p or len(p) > 60 or re.search(r'[.?!,;:]$|다$', p) or re.match(r'\s*\d+\.\d', p):
        return None
    return p if head_kind(p) != 'body' or re.match(r'\s*(?:\d{1,2}\s*[.장]?|[IVX]{1,4}\.|[ⅠⅡⅢⅣⅤⅥⅦⅧ]\s*\.?)\s+[A-Za-z가-힣]', p) else None


def load_sections(path, lang=None):
    """[(종류, 제목, 문단마다 문장 목록, 문장마다 한국어 또는 None)]. 제목이 없으면 종류는 None"""
    if path.lower().endswith('.json'):
        l, E, K = read(path, lang)
        return [(None, '', E, K)]
    P = paragraphs(path)
    lang = lang or ('ko' if is_ko(' '.join(P)) else 'en')
    split = tc.split_sents if lang == 'ko' else split_en
    out, kind, head, cur = [], None, '', []

    def close():
        x = [y for y in map(split, cur) if y]
        if x:
            out.append((kind, head, x, None))
    for p in P:
        h = heading(p)
        if h is None:
            cur.append(p)
            continue
        close()
        kind, head, cur = 'body' if h == '본문' else head_kind(h), h, []
        if kind == 'stop':
            break
    else:
        close()
    return out


def read(path, lang=None):
    """섹션 하나로 읽는다: (언어, 문단마다 문장 목록, 짝 파일이면 문장마다 한국어)"""
    if path.lower().endswith('.json'):
        with open(path, encoding='utf-8-sig') as h:
            P = json.load(h)['paragraphs']
        if lang == 'ko':
            return 'ko', [x for x in (tc.split_sents(' '.join(s['ko'] for s in p)) for p in P) if x], None
        E, K = [], []
        for p in P:
            e, k = [], []
            for s in p:
                x = split_en(s.get('en', ''))
                e += x
                k += [s['ko']] + ['(위와 같은 칸)'] * (len(x) - 1) if x else []
            if e:
                E.append(e)
                K.append(k)
        return 'en', E, K
    P = [p for p in paragraphs(path) if heading(p) is None]
    lang = lang or ('ko' if is_ko(' '.join(P)) else 'en')
    split = tc.split_sents if lang == 'ko' else split_en
    return lang, [x for x in map(split, P) if x], None


def show(r, E, K, title, brief=False):
    print(f"# {title}\n\n목적함수 {r['목적함수']:.3f} (문단 구성 {r['문단 구성']:.3f}, 문장 순서 {r['문장 순서']:.3f}). 0이면 학술지 논문의 범위 안입니다.")
    if '고치기 전 목적함수' in r:
        b = r['고치기 전 목적함수']
        print(f"고치기 전 {b:.3f}: " + ('줄었습니다.' if r['목적함수'] < b - 1e-9 else '줄지 않았습니다.'))
    if '주의' in r:
        print(r['주의'])
    print()
    if not brief or r['지적']:
        for i, (p, z) in enumerate(zip(E, r['문장 기능'])):
            print(f'[문단 {i + 1}]')
            for j, (s, f) in enumerate(zip(p, z)):
                print(f'  {f} | {s[:80]}' + (f' | {K[i][j][:40]}' if K else ''))
        print()
    print('고칠 곳 후보' if r['지적'] else '벗어난 곳이 없습니다.')
    for x in r['지적']:
        print(f"- {'문단 ' + str(x['문단']) + ': ' if x['문단'] else ''}{x['내용']}")


def whole(path, lang, as_json):
    """원고 전체: 제목으로 섹션을 나눠 진단할 수 있는 것만 진단한다"""
    S = load_sections(path, lang)
    if not S:
        sys.exit('읽을 문장이 없습니다.')
    lang = lang or ('ko' if is_ko(' '.join(s for _, _, E, _ in S for p in E for s in p)) else 'en')
    ok = [x for x in S if x[0] in KINDS.values() and not (lang == 'ko' and x[0] == 'discussion')]
    if not ok:
        sys.exit('서론, 결론 같은 제목을 찾지 못했습니다. 섹션을 떼어 --kind로 종류를 알려 주세요.')
    m, out = Flow(lang), []
    for kind, head, E, K in ok:
        out.append({'제목': head, '종류': KO_KIND[kind], '문단 수': len(E), **m.diagnose(E, kind),
                    **({'주의': '문단이 20개를 넘습니다. 학습 자료에는 이렇게 긴 섹션이 없어 결과를 덜 믿을 만합니다.'} if len(E) > 20 else {})})
    skip = [h for k, h, _, _ in S if h and h != '본문' and (k, h) not in [(x[0], x[1]) for x in ok]]
    if as_json:
        print(json.dumps({'언어': lang, '섹션': out, '진단하지 않은 섹션': skip}, ensure_ascii=False, indent=1))
        return
    for r, (_, _, E, K) in zip(out, ok):
        show(r, E, K, f"{r['제목']} ({r['종류']}, 문단 {r['문단 수']}개)", brief=True)
        print()
    if skip:
        print('진단하지 않은 섹션: ' + ', '.join(skip))
    print('전형적인 순서인지만 본 결과입니다. 기능 이름은 모형이 붙인 추정입니다.')


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('file')
    ap.add_argument('--kind', default='전체', choices=['전체'] + list(KINDS), help='섹션 종류. 주지 않으면 원고 전체에서 제목으로 나눈다')
    ap.add_argument('--lang', choices=['ko', 'en'], help='주지 않으면 글을 보고 정한다. 짝 파일은 영문이 기본')
    ap.add_argument('--before', help='고치기 전 글. 목적함수가 줄었는지 견준다 (--kind와 함께)')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    if a.kind == '전체':
        if a.before or a.file.lower().endswith('.json'):
            sys.exit('짝 파일이나 --before에는 --kind로 섹션 종류를 알려 주세요.')
        return whole(a.file, a.lang, a.json)
    lang, E, K = read(a.file, a.lang)
    kind = KINDS[a.kind]
    if not E:
        sys.exit('읽을 문장이 없습니다.')
    if kind == 'discussion' and lang == 'ko':
        sys.exit('고찰은 영문만 진단합니다. 국문 고찰이 결론을 겸하면 --kind 결론으로 보세요.')
    m = Flow(lang)
    r = {'언어': lang, **m.diagnose(E, kind)}
    if a.before:
        r['고치기 전 목적함수'] = m.diagnose(read(a.before, lang)[1], kind)['목적함수']
    if len(E) > 20:
        r['주의'] = '문단이 20개를 넘습니다. 섹션 하나만 넣었는지 확인하세요.'
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return
    show(r, E, K, f"{'국문' if lang == 'ko' else '영문'} 흐름 진단 ({KO_KIND[kind]})")
    print('\n전형적인 순서인지만 본 결과입니다. 기능 이름은 모형이 붙인 추정입니다.')


if __name__ == '__main__':
    main()
