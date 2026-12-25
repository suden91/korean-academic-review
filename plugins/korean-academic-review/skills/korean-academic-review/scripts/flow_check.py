#!/usr/bin/env python3
"""영문 흐름 진단: 계층 은닉 마르코프 모형 (베타 0.7)

사용법:
  python flow_check.py 영문.txt --kind abstract|intro|related|conclusion [--before 고치기전.txt] [--json]
  python flow_check.py 원고_한영.json --kind intro          짝 파일이면 한국어 문장으로도 위치를 보여 준다

P(글) = P(문단 기능의 연쇄 | 섹션) x P(문장 기능의 연쇄 | 문단 기능) x P(단서 단어 | 문장 기능)

문단 기능 8개와 문장 기능 12개를 영어 컴퓨터과학 논문에서 비지도로 학습한 모형(models/flow_en.npz, paperflow)으로
글의 순서와 구성이 사람 논문의 범위에서 벗어난 곳을 찾는다. 0이면 모두 범위 안이다.
영어 전용이다. 국문은 SKILL.md의 A-3-1로 본다. 전형적인 글인지를 볼 뿐 좋은 글인지는 재지 않는다.

입력: .txt(빈 줄로 문단을 나눔), .docx, 짝 파일 .json. numpy가 필요하다. 글을 고치거나 외부로 보내지 않는다.
"""
import argparse, itertools, json, os, re, sys
from collections import Counter

try:
    import numpy as np
except ImportError:
    sys.exit('numpy가 필요합니다: pip install numpy')

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
MODEL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'models', 'flow_en.npz')
SECTIONS = ['abstract', 'intro', 'related', 'body', 'conclusion']
KINDS = ['abstract', 'intro', 'related', 'conclusion']
LAMBDA, N_PERM = 4.0, 60        # 이웃한 단위의 내용어 유사도 가중치, 견줄 무작위 순서의 수
MIN_PAR, MIN_SENT = 3, 4        # 순서를 따질 수 있는 최소 문단 수, 문장 수
LOW, OVER, MUST = 0.05, 0.99, 0.80

# ---------------------------------------------------------------- 문장과 단서
_ABBR = re.compile(r'\b(?:e\.g|i\.e|et al|cf|vs|etc|resp|w\.r\.t|Fig|Figs|Eq|Eqs|Sec|Tab|Ref|Refs|No|Dr|Prof|approx|[A-Z])\.')
_SPLIT = re.compile(r'(?<=[.!?])["\')\]]?\s+(?=["\'(\[]?[A-Z0-9])')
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
_STOP = set("""a an the of in on at to for from by with as is are was were be been being and or but not no nor so if than
that this these those it its we our us they their them he she his her you your i which who whom whose what when where
how why can could may might must shall should will would do does did have has had also such more most other some any all
each both between into over under through during then there here only very same just about up out one two three first
second however therefore thus while since because et al using used use based""".split())


def split_en(text):
    text = _ABBR.sub(lambda m: m.group(0)[:-1] + '\u2024', re.sub(r'\s+', ' ', text).strip())
    return [s.replace('\u2024', '.').strip() for s in _SPLIT.split(text) if s.strip()]


def tokenize(s):
    for pat, rep in _SUBS:
        s = pat.sub(rep, s)
    return _TOKEN.findall(s.lower())


def cohesion(units):
    """단위끼리의 내용어 코사인 유사도. 모형은 주제를 보지 않으므로 이 항이 맡는다."""
    bags = []
    for u in units:
        w = [w for w in tokenize(u) if len(w) > 2 and w not in _STOP and not w.startswith('_')]
        bags.append(Counter(x[:-1] if x.endswith('s') and not x.endswith('ss') else x for x in w))
    ix = {w: i for i, w in enumerate(sorted({w for b in bags for w in b}))}
    V = np.zeros((len(units), max(1, len(ix))))
    for i, b in enumerate(bags):
        for w, c in b.items():
            V[i, ix[w]] = 1 + np.log(c)
    V /= np.maximum(np.linalg.norm(V, axis=1, keepdims=True), 1e-12)
    return V @ V.T


def permutations(n, m, rng):
    if n <= 5:
        p = [np.array(x) for x in itertools.permutations(range(n))][1:]
        return p if len(p) <= m else [p[i] for i in rng.choice(len(p), m, replace=False)]
    out = []
    while len(out) < m:
        p = rng.permutation(n)
        if (p != np.arange(n)).any():
            out.append(p)
    return out


# ---------------------------------------------------------------- 모형
class Flow:
    def __init__(self, path=MODEL):
        d = np.load(path, allow_pickle=False)
        for k in ('pi', 'T', 'pend', 'init', 'A', 'end', 'theta'):
            setattr(self, k, d[k].astype(np.float64))
        self.S, self.K = int(d['S']), int(d['K'])
        self.index = {str(w): i for i, w in enumerate(d['vocab'])}
        n = json.loads(str(d['names']))
        self.label = {int(k): v[0] for k, v in n['sentence'].items()}
        self.skip, self.vague = set(n.get('noise', [])), set(n.get('vague', []))
        self.ref = {}
        for key in d.files:
            if key.startswith('ref|'):
                _, kind, f = key.split('|')
                self.ref.setdefault(kind, {'par': None})[f] = d[key]

    def emission(self, sents):
        """문장별, 문장 기능별 단서 로그우도"""
        X = np.zeros((len(sents), len(self.index)))
        for i, s in enumerate(sents):
            for w in tokenize(s):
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

    # ---------- 순서 점수와 진단 ----------
    def par_order(self, L, c, pars, perms):
        V = cohesion([' '.join(p) for p in pars])
        g = lambda o: self.section_fb(L[o], c)[0] + LAMBDA * V[o[:-1], o[1:]].sum()
        return g(np.arange(len(L))), np.array([g(p) for p in perms])

    def sent_order(self, B, w, sents):
        n = len(B)
        O = np.stack([np.arange(n)] + permutations(n, N_PERM, np.random.default_rng(0)))
        x = self.par_loglik(B[O]) + np.log(w + 1e-12)
        m = x.max(1, keepdims=True)
        V = cohesion(sents)
        s = m[:, 0] + np.log(np.exp(x - m).sum(1)) + LAMBDA * V[O[:, :-1], O[:, 1:]].sum(1)
        return s[0], s[1:]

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
        if len(pars) >= MIN_PAR and ref['par'] is not None:
            o, q = self.par_order(L, c, pars, permutations(len(L), N_PERM, np.random.default_rng(0)))
            v = (o - q.mean()) / len(L)
            pen = penalty(ref['par'], v)
            if pen > 0:
                sp += pen
                P = permutations(len(L), 119 if len(L) <= 5 else 3000, np.random.default_rng(0))
                best = [int(i) + 1 for i in P[int(np.argmax(self.par_order(L, c, pars, P)[1]))]]
                add(None, '문단 순서', f'문단 순서가 사람 논문의 흐름에서 벗어남(하위 {pct(ref["par"], v):.0%}). 모형이 고른 순서: {", ".join(map(str, best))}')
        long = n >= float(ref['n_med'])
        if long:
            must = [z for z in np.where(ref['present'] >= MUST)[0] if z not in self.skip and z not in self.vague]
            miss = [z for z in must if not present[z]]
            sp += len(miss) / len(must) if must else 0
            for z in miss:
                add(None, '빠진 기능', f"'{self.label[z]}' 문장이 없음(사람 논문의 {ref['present'][z]:.0%}에 있음)")
        q = ref['share'][int(long)]
        for z in range(self.S):
            hi, med = np.interp([OVER, 0.5], np.linspace(0, 1, len(q)), q[:, z])
            if z not in self.skip and share[z] > hi:
                sp += (share[z] - hi) / max(hi - med, 1e-3)
                add(None, '지나친 기능', f"'{self.label[z]}' 문장이 {share[z]:.0%}로 많음(사람 논문의 중앙값 {med:.0%})")
        pens = []
        for j, p in enumerate(pars):
            if len(p) >= MIN_SENT:
                o, q = self.sent_order(Bs[j], W[j], p)
                pens.append(penalty(ref['sent'], (o - q.mean()) / len(p)))
                if pens[-1] > 0:
                    add(j + 1, '문장 순서', '문장 순서가 사람 논문의 흐름에서 벗어남')
        pp = float(np.mean(pens)) if pens else 0.0
        return {'목적함수': sp + pp, '문단 구성': sp, '문장 순서': pp, '지적': out, '문단 순서 제안': best,
                '문장 기능': [[self.label[int(z)] for z in x.argmax(1)] for x in Z]}


# ---------------------------------------------------------------- 입력과 출력
def read(path):
    """(문단마다 영어 문장 목록, 문장마다 한국어 또는 None)"""
    f = path.lower()
    if f.endswith('.json'):
        d = json.load(open(path, encoding='utf-8-sig'))
        E, K = [], []
        for p in d['paragraphs']:
            e, k = [], []
            for s in p:
                x = split_en(s.get('en', ''))
                e += x
                k += [s['ko']] + ['(위와 같은 칸)'] * (len(x) - 1) if x else []
            if e:
                E.append(e)
                K.append(k)
        return E, K
    if f.endswith('.docx'):
        import text_check as tc
        pars = tc.read_docx(path)
    elif f.endswith('.txt'):
        with open(path, encoding='utf-8-sig') as h:
            pars = re.split(r'\n\s*\n', h.read().replace('\r', ''))
    else:
        sys.exit('지원 형식: .txt(빈 줄로 문단 구분), .docx, 짝 파일 .json')
    return [x for x in map(split_en, pars) if x], None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('file')
    ap.add_argument('--kind', required=True, choices=KINDS, help='초록, 서론, 관련 연구, 결론')
    ap.add_argument('--before', help='고치기 전 영문. 목적함수가 줄었는지 견준다')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    E, K = read(a.file)
    text = ' '.join(s for p in E for s in p)
    if not E:
        sys.exit('영문 문장이 없습니다.')
    if len(re.findall(r'[가-힣]', text)) > len(re.findall(r'[A-Za-z]', text)):
        sys.exit('영어 모형이라 국문은 진단하지 않습니다. 국문은 SKILL.md의 A-3-1로 보세요.')
    m = Flow()
    r = m.diagnose(E, a.kind)
    if a.before:
        r['고치기 전 목적함수'] = m.diagnose(read(a.before)[0], a.kind)['목적함수']
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return
    print(f"# 영문 흐름 진단 ({a.kind})\n\n목적함수 {r['목적함수']:.3f} (문단 구성 {r['문단 구성']:.3f}, 문장 순서 {r['문장 순서']:.3f}). 0이면 사람 논문의 범위 안입니다.")
    if a.before:
        b = r['고치기 전 목적함수']
        print(f"고치기 전 {b:.3f}: " + ('줄었습니다.' if r['목적함수'] < b - 1e-9 else '줄지 않았습니다.'))
    print()
    for i, (p, z) in enumerate(zip(E, r['문장 기능'])):
        print(f'[문단 {i + 1}]')
        for j, (s, f) in enumerate(zip(p, z)):
            print(f'  {f} | {s[:80]}' + (f' | {K[i][j][:40]}' if K else ''))
    print('\n고칠 곳 후보' if r['지적'] else '\n벗어난 곳이 없습니다.')
    for x in r['지적']:
        print(f"- {'문단 ' + str(x['문단']) + ': ' if x['문단'] else ''}{x['내용']}")
    print('\n전형적인 순서인지만 본 결과입니다. 기능 이름은 모형이 붙인 추정입니다.')


if __name__ == '__main__':
    main()
