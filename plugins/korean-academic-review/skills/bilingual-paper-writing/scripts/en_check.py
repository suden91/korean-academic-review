#!/usr/bin/env python3
"""영문 원고 문장 점검 (베타 0.9)

사용법:
  python en_check.py 원고.tex|.docx|.txt|원고_한영.json [--json]

정규식으로 판정할 수 있는 것만 본다. 문맥을 봐야 하는 것(논리, 관사의 뜻, 시제)은 references/english.md 4절대로 Claude가 읽는다.
짝 파일을 넣으면 걸린 문장의 한국어도 함께 나온다. 글을 고치지 않는다.
"""
import argparse, json, os, re, sys
from collections import Counter, defaultdict

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from en_text import split_en

# 저널 논문 1,316편에서 100문장당 걸린 수 (training/README.md). 규칙마다 견줄 기준이다
BASE = {'E-F03': 0.32, 'E-F06': 0.11, 'E-S01': 6.17, 'E-S03': 0.39, 'E-S06': 0.19, 'E-S07': 0.19, 'E-S08': 1.29, 'E-T01': 1.41, 'E-T02': 0.35}
AI_WORDS = r'delv(?:e|es|ed|ing)|pivotal|showcas(?:e|es|ed|ing)|intricate|intricacies|meticulous(?:ly)?|underscor(?:e|es|ed|ing)|realm|tapestry|testament|groundbreaking|multifaceted|ever-evolving|game-chang\w+'
RX = [
    ('E-S02', '줄임꼴', '권장', r"\b(?:\w+n['’]t|(?:it|that|there|let)['’]s|(?:we|they|you|I)['’](?:ve|re|ll|d))\b"),
    ('E-S03', '군더더기 도입', '권장', r"\b(?:it (?:was|is|has been) (?:found|observed|shown|noted|confirmed|known|seen) that|it can be (?:seen|noted|observed|known|said|confirmed) that|it is (?:worth|important to) not(?:e|ing) that|it should be noted that|as is well known)"),
    ('E-S04', '명사로 돌려 말한 동사', '참고', r"\b(?:perform|conduct|carr(?:y|ied) out|make|made)(?:ed|s)? (?:an? |the )?(?:analysis|comparison|investigation|evaluation|measurement|prediction|estimation|assessment|calculation|examination)s? (?:of|on|for)\b"),
    ('E-S05', '한국어식 표현', '권장', r"\b(?:in case of|according to the (?:increase|decrease|change|growth)|with the (?:increase|decrease) of|can be known|as the following|is consisted of|are consisted of|discuss(?:es|ed)? about|different with|contribute(?:s|d)? (?:for|on)|focus(?:es|ed)? to|divided to|superior than|inferior than|prefer(?:red)? than)\b"),
    ('E-S06', '강한 단정', '참고', r"\b(?:undoubtedly|obviously|clearly demonstrates?|completely (?:solves?|eliminates?)|unprecedented|always outperforms?|guarantees? that|for the first time|the first (?:study|work|paper|method) (?:to|that))\b"),
    ('E-S07', '상투어', '참고', r"\b(?:" + AI_WORDS + r"|plays? an? (?:crucial|vital|pivotal|key|important) role|in today['’]s)\b"),
    ('E-S08', '가리키는 것이 빠진 This', '참고', r"^(?:This|These) (?:is|are|was|were|can|may|could|will|has|have|shows?|suggests?|indicates?|means?|implies|leads?|allows?|makes?|demonstrates?)\b"),
    ('E-F02', '같은 말 겹침', '필수', r"\b(the|a|an|of|to|in|is|are|and|for|with|on|we|be|by|as|this|was|were)\s+\1\b(?!-)"),
    ('E-F04', '셀 수 없는 명사의 복수', '권장', r"\b(?:informations|equipments|softwares|knowledges|advices|evidences|literatures|researches|datas|hardwares)\b"),
    ('E-F05', '셀 수 없는 명사 앞 a/an', '권장', r"\b(?:a|an) (?:research|evidence|information|software|equipment|knowledge|advice|literature|hardware|training data|progress)(?=[.,;:]| (?:that|which|is|was|of|on|to|for|about|and)\b)"),
    ('E-F06', '문장 부호', '권장', r"\bet al(?![.\w])|\be\.g(?!\.)|\bi\.e(?!\.)|[a-z]\s+[,;](?=\s)|[，。；：]|\w\s+\.(?=\s|$)"),
]
RXC = [(a, b, c, re.compile(d, re.I if a not in ('E-S08',) else 0)) for a, b, c, d in RX]
ADD = re.compile(r'^(?:Also|Moreover|Furthermore|In addition|Additionally|Besides)\b')
LONG, VLONG = 40, 55
SPELL = [('behavior', 'behaviour'), ('color', 'colour'), ('favor', 'favour'), ('labor', 'labour'), ('neighbor', 'neighbour'), ('center', 'centre'), ('fiber', 'fibre'),
         ('modeling', 'modelling'), ('modeled', 'modelled'), ('labeled', 'labelled'), ('labeling', 'labelling'), ('analyze', 'analyse'), ('analyzed', 'analysed'), ('analyzing', 'analysing'),
         ('optimize', 'optimise'), ('optimized', 'optimised'), ('optimization', 'optimisation'), ('characterize', 'characterise'), ('characterized', 'characterised'), ('generalize', 'generalise'),
         ('generalization', 'generalisation'), ('normalized', 'normalised'), ('normalization', 'normalisation'), ('regularization', 'regularisation'), ('summarize', 'summarise'), ('summarized', 'summarised'),
         ('utilize', 'utilise'), ('minimize', 'minimise'), ('maximize', 'maximise'), ('visualization', 'visualisation'), ('randomized', 'randomised'), ('recognize', 'recognise'), ('emphasize', 'emphasise'),
         ('aging', 'ageing'), ('tumor', 'tumour'), ('gray', 'grey'), ('catalog', 'catalogue')]
KNOWN = set('''DNA RNA mRNA USA UK EU US CPU GPU RAM PDF HTML URL API AI IEEE ACM ISO WHO NIH FDA CDC NASA SD SE CI UTC GPS WiFi pH HIV AIDS COVID SARS PCR ID OK II III IV VI VII VIII IX XI XII AM PM ANOVA MATLAB SPSS SAS CSV JSON XML SQL LED UV IR MRI CT ECG EEG ICU'''.split())
VOWEL_OK = re.compile(r"^(?:one|once|ones|uni|use|usu|uti|eu|ub|ur[ae]|u-|unan)", re.I)
CONS_OK = re.compile(r"^(?:hour|honest|honou?r|heir|herb|[FHLMNRSX](?:[-\d]|$)|[fhlmnrsx](?:[-\d]|$))")


def article(s):
    for m in re.finditer(r"\b(a|an|An|A(?= [a-z]+ [a-z]+ )) ([A-Za-z][\w-]*)", s):
        a, w = m.group(1).lower(), m.group(2)
        if len(w) < 4 or not re.search('[aeiou]', w) or re.match(r'[A-Z]{2,}|[a-z]?[A-Z]', w) or s[max(0, m.start() - 1):m.start()] in ('.', '-', '('):
            continue            # 약어와 기호는 읽는 소리를 알 수 없고, 짧은 낱말 앞의 a는 이름일 수 있다
        v = w[0].lower() in 'aeiou'
        if a == 'a' and v and not VOWEL_OK.match(w) or a == 'an' and not v and not CONS_OK.match(w):
            return m.group(0)
    return None


def acronyms(sents):
    """정의 없이 두 번 넘게 쓰거나, 정의보다 먼저 쓴 약어"""
    first, defined, n = {}, {}, Counter()
    for i, s in enumerate(sents):
        for m in re.finditer(r'(?<![\w/-])([A-Z][A-Za-z]*[A-Z][A-Z]*|[A-Z]{2,})s?(?![\w/])', s):
            w = m.group(1)
            if len(w) > 7 or w in KNOWN or not re.search(r'[A-Z].*[A-Z]', w):
                continue
            n[w] += 1
            par = re.search(r'\([^()]*\b' + re.escape(w) + r's?\b[^()]*\)', s)
            if par and w not in defined and par.start() <= m.start() < par.end() or re.search(re.escape(w) + r's? \([a-zA-Z][a-z]+[ -][a-z]', s):
                defined.setdefault(w, i)
            first.setdefault(w, i)
    out = []
    for w, i in first.items():
        if w not in defined and n[w] >= 3:
            out.append((i, f'{w} ({n[w]}회, 풀이 없음)'))
        elif w in defined and defined[w] > i:
            out.append((i, f'{w} (풀이가 뒤에 나옴)'))
    return out


def check(paras):
    """paras: 문단마다 영어 문장 목록. 반환: (문장 목록, 지적 (번호, 규칙, 이름, 등급, 걸린 부분))"""
    S = [(pi, s) for pi, p in enumerate(paras) for s in p]
    H, prev_add, run, prev = [], False, 0, None
    for i, (pi, s) in enumerate(S):
        n = len(re.findall(r"[A-Za-z][\w'’-]*", re.sub(r'\([^()]*\)|\[[^\]]*\]', ' ', s)))
        if n > LONG:
            H.append((i, 'E-S01', '긴 문장', '권장' if n > VLONG else '참고', f'{n}단어'))
        for rid, name, grade, rx in RXC:
            m = rx.search(s)
            if m:
                H.append((i, rid, name, grade, m.group(0).strip()))
        a = article(s)
        if a:
            H.append((i, 'E-F01', 'a와 an', '필수', a))
        add = bool(ADD.match(s))
        if add and prev_add:
            H.append((i, 'E-S09', '덧붙이는 접속어 연속', '참고', s.split()[0]))
        prev_add = add
        w = (pi, re.sub(r'\W', '', s.split()[0]).lower())
        run = run + 1 if w == prev and w[1] != 'the' else 1
        prev = w
        if run == 4:
            H.append((i, 'E-S10', '같은 말로 시작', '참고', f'"{s.split()[0]}" 4문장 연속'))
    T = ' '.join(s for _, s in S).lower()
    cnt = lambda w: len(re.findall(r'\b' + w + (r'\b' if w == 'analyse' else r's?\b'), T))      # analyses는 analysis의 복수일 수 있다
    us, uk = [(a, cnt(a)) for a, _ in SPELL], [(b, cnt(b)) for _, b in SPELL]
    nus, nuk = sum(n for _, n in us), sum(n for _, n in uk)
    if nus and nuk:
        few, other = (us, '영국식') if nus < nuk else (uk, '미국식')
        for w, k in few:
            i = next((i for i, (_, s) in enumerate(S) if re.search(r'\b' + w, s, re.I)), None) if k else None
            if i is not None:
                H.append((i, 'E-F03', '철자 섞임', '권장', f'{w} (글 전체는 {other})'))
    for w, k in Counter(re.findall(r'\b[a-z]{2,}-[a-z]{3,}\b', T)).items():
        c = w.replace('-', '')
        if cnt(c):
            i = next(i for i, (_, s) in enumerate(S) if w in s.lower() or c in s.lower())
            H.append((i, 'E-T02', '붙임표 섞임', '참고', f'{w} / {c}'))
    if cnt('dataset') and cnt('data set'):
        H.append((next(i for i, (_, s) in enumerate(S) if 'data set' in s.lower()), 'E-T02', '붙임표 섞임', '참고', 'data set / dataset'))
    H += [(i, 'E-T01', '약어 풀이', '참고', d) for i, d in acronyms([s for _, s in S])]
    return S, sorted(H, key=lambda h: h[0])


def main():
    import flow_check as fc
    ap = argparse.ArgumentParser()
    ap.add_argument('file')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    paras, ko, where = [], [], []
    for kind, head, E, K in fc.load_sections(a.file, 'en'):
        for j, p in enumerate(E):
            paras.append(p)
            ko += K[j] if K else [None] * len(p)
            where += [f'{head + " " if head else ""}{j + 1}-{i + 1}' for i in range(len(p))]
    S, H = check(paras)
    if not S:
        sys.exit('영문 문장이 없습니다.')
    order = {'필수': 0, '권장': 1, '참고': 2}
    H.sort(key=lambda h: (order[h[3]], h[0]))
    if a.json:
        print(json.dumps({'문장 수': len(S), '지적': [{'위치': where[i], '규칙': r, '이름': n, '등급': g, '걸린 부분': d, '문장': S[i][1], **({'한국어': ko[i]} if ko[i] else {})}
                                                for i, r, n, g, d in H]}, ensure_ascii=False, indent=1))
        return
    print(f'# 영문 문장 점검 (문장 {len(S)}개)\n')
    if H:
        print('| 위치 | 규칙 | 등급 | 걸린 부분 | 문장 |\n|---|---|---|---|---|')
        for i, r, n, g, d in H:
            t = S[i][1][:70] + (f' ({ko[i][:40]})' if ko[i] else '')
            print(f"| {where[i]} | {r} {n} | {g} | {d.replace('|', '/')} | {t.replace('|', '/')} |")
    else:
        print('걸린 문장이 없습니다.')
    c = Counter((r, n) for _, r, n, _, _ in H)
    over = [f'{n} {100 * k / len(S):.1f}건(학술지 {BASE[r]}건)' for (r, n), k in c.items() if r in BASE and k >= 3 and 100 * k / len(S) > 2 * BASE[r]]
    if over and len(S) >= 30:
        print('\n학술지 논문보다 두 배 넘게 잦은 것 (100문장당): ' + ', '.join(over))


if __name__ == '__main__':
    main()
