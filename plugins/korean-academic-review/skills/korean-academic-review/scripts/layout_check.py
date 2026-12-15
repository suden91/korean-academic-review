#!/usr/bin/env python3
"""LaTeX 조판 점검 (베타 0.3)

사용법:
  python layout_check.py 보고서.tex            # 같은 폴더의 .log/.aux/.pdf를 읽는다
  python layout_check.py 보고서.tex --compile  # latexmk -xelatex로 먼저 컴파일
  python layout_check.py 보고서.tex --json

Overleaf를 쓰면: 메뉴의 로그·출력 파일에서 .log, .aux와 PDF를 내려받아 .tex 옆에 같은 이름으로 둔다.

찾는 것: 본문 폭 넘침, 쪽보다 큰 그림·표, [h] 자리에 못 들어간 그림·표,
여백 밖으로 나간 그림·표, 본문 언급과 2쪽 이상 떨어진 그림·표, 쪽 끝에 홀로 남은 제목.
PDF를 이미지로 보지 않고 좌표와 로그만 읽으므로 결과가 짧다.
"""
import re, os, sys, json, subprocess, argparse, statistics as st

HINT = {
    '본문 폭 넘침': '그림이면 width=\\linewidth 이하로, 표면 \\resizebox{\\linewidth}{!}{...}나 tabularx로, 긴 URL·수식이면 줄을 나눈다',
    '그림·표가 쪽보다 큼': '높이를 줄이거나(height=0.8\\textheight, keepaspectratio) 표를 나눈다',
    '[h] 자리에 못 들어감': '[h] 대신 [htbp]를 쓴다',
    '그림·표가 여백 밖으로 나감': 'width=\\linewidth 이하로 줄인다',
    '글자가 여백 밖으로 나감': '표라면 \\resizebox{\\linewidth}{!}{...}나 tabularx로 폭을 맞추고, 본문이라면 긴 단어·URL·수식을 나눈다',
    '본문 언급과 멀리 떨어짐': '그림·표 코드를 처음 언급한 문단 바로 뒤로 옮기고 [htbp]를 쓴다. 절을 넘어가지 않게 하려면 placeins 패키지의 \\FloatBarrier를 절 끝에 둔다',
    '제목이 쪽 끝에 홀로 남음': '제목 바로 앞에 \\needspace{4\\baselineskip}를 둔다 (needspace 패키지)',
}


def synctex_box(tex, line):
    """tex 줄 → (쪽, [x0, top, x1, bottom]) (pt, 왼쪽 위 기준). synctex 파일이 없으면 None."""
    base = os.path.splitext(tex)[0]
    if not os.path.exists(base + '.synctex.gz') or not line:
        return None
    try:
        r = subprocess.run(['synctex', 'view', '-i', f'{line}:0:{os.path.abspath(tex)}', '-o', base + '.pdf'],
                           capture_output=True, text=True, timeout=20).stdout
    except Exception:
        return None
    m = re.search(r'Page:(\d+)\s+x:[^\n]*\s+y:[^\n]*\s+h:([\d.]+)\s+v:([\d.]+)\s+W:([\d.]+)\s+H:([\d.]+)', r)
    if not m:
        return None
    p, h, v, W, H = int(m.group(1)), *map(float, m.group(2, 3, 4, 5))
    return p, [h, v - H, h + W, v + 2]


def find_line(lines, pat):
    for i, l in enumerate(lines, 1):
        if pat in l:
            return i
    return None


def run(tex, do_compile):
    base = os.path.splitext(tex)[0]
    if do_compile:
        d = os.path.dirname(os.path.abspath(tex))
        subprocess.run(['latexmk', '-xelatex', '-synctex=1', '-interaction=nonstopmode', os.path.basename(tex)],
                       cwd=d, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=600)
    lines = open(tex, encoding='utf-8', errors='ignore').read().split('\n')
    out, missing = [], []
    log = open(base + '.log', encoding='utf-8', errors='ignore').read() if os.path.exists(base + '.log') else None
    aux = open(base + '.aux', encoding='utf-8', errors='ignore').read() if os.path.exists(base + '.aux') else ''
    if log is None:
        missing.append('.log')
    else:
        for m in re.finditer(r'^! (.*)$', log, flags=re.M):
            out.append({'종류': '컴파일 오류', '내용': m.group(1)[:80]})
        for m in re.finditer(r'Overfull \\hbox \(([\d.]+)pt too wide\) (?:in paragraph|in alignment|detected) at lines? (\d+)', log):
            if float(m.group(1)) > 1:
                out.append({'종류': '본문 폭 넘침', '줄': int(m.group(2)), '크기': '%.0fpt' % float(m.group(1))})
        for m in re.finditer(r'Float too large for page by ([\d.]+)pt on input line (\d+)', log):
            out.append({'종류': '그림·표가 쪽보다 큼', '줄': int(m.group(2)), '크기': '%.0fpt' % float(m.group(1))})
        for m in re.finditer(r"`h' float specifier changed to `ht'\.\s*\(?[^\n]*?on input line (\d+)", log):
            out.append({'종류': '[h] 자리에 못 들어감', '줄': int(m.group(1))})
    lab = {}
    for m in re.finditer(r'\\newlabel\{([^}]*)\}\{\{([^}]*)\}\{(\d+)\}', aux):
        k = m.group(1)
        if re.match(r'(fig|tab)', k):
            lab[k] = (m.group(2), int(m.group(3)))
    if not aux:
        missing.append('.aux')
    pdfp = base + '.pdf'
    try:
        import pdfplumber
    except ImportError:
        pdfplumber = None
        missing.append('pdfplumber (pip install pdfplumber)')
    npages = None
    text_box = None
    if pdfplumber and os.path.exists(pdfp):
        pdf = pdfplumber.open(pdfp)
        P = pdf.pages
        npages = len(P)
        txt = [p.extract_text() or '' for p in P]
        # 본문 폭: 줄마다 시작·끝 x를 모아 중앙값으로 잡는다 (넘친 줄 몇 개에 흔들리지 않게)
        L, R = [], []
        for p in P:
            rows = {}
            for c in p.chars:
                if c['size'] > 8 and c['text'].strip():
                    rows.setdefault(round(c['top']), []).append(c)
            for cs in rows.values():
                if len(cs) >= 15:
                    L.append(min(c['x0'] for c in cs)); R.append(max(c['x1'] for c in cs))
        if L:
            l, r = st.median(L), st.median(R)
            text_box = [l, r]
            for i, p in enumerate(P, 1):
                worst, wo = 0, None
                for o in list(p.images) + [x for x in p.rects if x['width'] > 20]:
                    d = max(l - o['x0'], o['x1'] - r)
                    if d > worst:
                        worst, wo = d, o
                if worst > 3:
                    out.append({'종류': '그림·표가 여백 밖으로 나감', '쪽': i, '크기': '%.0fpt' % worst,
                                'bbox': [wo['x0'], wo['top'], wo['x1'], wo['bottom']]})
                over = [c for c in p.chars if c['x1'] > r + 3 and c['text'].strip()]
                if len(over) >= 3:
                    w = max(c['x1'] for c in over) - r
                    out.append({'종류': '글자가 여백 밖으로 나감', '쪽': i, '크기': '%.0fpt' % w,
                                '내용': ''.join(c['text'] for c in over[:12]),
                                'bbox': [min(c['x0'] for c in over), min(c['top'] for c in over),
                                         max(c['x1'] for c in over), max(c['bottom'] for c in over)]})
        for k, (num, pg) in lab.items():
            kind = '그림' if k.startswith('fig') else '표'
            pats = [f'그림 {num}', f'Figure {num}', f'Fig. {num}'] if kind == '그림' else [f'표 {num}', f'Table {num}']
            first = next((i for i, t in enumerate(txt, 1) for q in pats
                          if re.search(re.escape(q) + r'(?![\d.])', t)), None)
            if first and abs(pg - first) >= 2:
                o = {'종류': '본문 언급과 멀리 떨어짐', '대상': f'{kind} {num}', '언급 쪽': first,
                     '놓인 쪽': pg, '줄': find_line(lines, '\\label{' + k + '}'), '쪽': pg}
                objs = sorted(list(P[pg - 1].images), key=lambda x: -(x['x1'] - x['x0']) * (x['bottom'] - x['top']))
                if objs:
                    o['bbox'] = [objs[0]['x0'], objs[0]['top'], objs[0]['x1'], objs[0]['bottom']]
                out.append(o)
        for m in re.finditer(r'\\contentsline \{(section|subsection)\}\{(?:\\numberline \{([^}]*)\})?([^}]*)\}\{(\d+)\}', aux):
            num, title, pg = m.group(2), m.group(3).strip(), int(m.group(4))
            if not num or not title or pg > npages:
                continue
            p = P[pg - 1]
            ws = p.extract_words()
            first = title.split()[0][:2]
            hit = [w for j, w in enumerate(ws) if w['text'] == num and j + 1 < len(ws)
                   and ws[j + 1]['text'].startswith(first) and abs(ws[j + 1]['bottom'] - w['bottom']) < 2]
            if hit:
                y = hit[0]['bottom']
                below = [w for w in ws if w['bottom'] > y + 2]
                if y > p.height * 0.80 and len(below) <= 3:
                    w = hit[0]
                    out.append({'종류': '제목이 쪽 끝에 홀로 남음', '대상': f'{num} {title[:20]}', '쪽': pg,
                                '줄': find_line(lines, title[:12]), 'bbox': [w['x0'], w['top'], p.width - w['x0'], w['bottom']]})
    elif not os.path.exists(pdfp):
        missing.append('.pdf')
    # 같은 쪽에서 거의 같은 자리를 가리키는 문제는 하나로 합친다 (줄 번호가 있는 쪽을 남김)
    def iou(a, b):
        x0, y0, x1, y1 = max(a[0], b[0]), max(a[1], b[1]), min(a[2], b[2]), min(a[3], b[3])
        inter = max(0, x1 - x0) * max(0, y1 - y0)
        aa, ab = (a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1])
        small = min(aa, ab)
        return inter / small if small > 0 else 0   # 작은 상자가 큰 상자에 대부분 들어가면 같은 문제
    for o in out:
        if '쪽' not in o and o.get('줄'):
            sb = synctex_box(tex, o['줄'])
            if sb:
                o['쪽'], o['bbox'] = sb
    merged = []
    for o in out:
        twin = next((m for m in merged if m.get('쪽') == o.get('쪽') and 'bbox' in m and 'bbox' in o
                     and iou(m['bbox'], o['bbox']) > 0.5), None)
        if twin:
            if not twin.get('줄') and o.get('줄'):
                twin['줄'] = o['줄']
            twin.setdefault('같은 자리', []).append(o['종류'])
        else:
            merged.append(o)
    out = merged
    for o in out:
        if '쪽' not in o and o.get('줄'):
            sb = synctex_box(tex, o['줄'])
            if sb:
                o['쪽'], o['bbox'] = sb
        if o['종류'] in HINT:
            o['고치는 법'] = HINT[o['종류']]
        if o['종류'] == '본문 폭 넘침' and o.get('줄'):
            near = '\n'.join(lines[max(0, o['줄'] - 12):o['줄']])
            here = lines[o['줄'] - 1] if o['줄'] - 1 < len(lines) else ''
            if 'includegraphics' in here:
                o['고치는 법'] = '그림 폭을 width=\\linewidth 이하로 줄인다'
            elif near.rfind('\\begin{tabular') > near.rfind('\\end{tabular'):
                o['고치는 법'] = '표를 \\resizebox{\\linewidth}{!}{...}로 감싸거나 tabularx로 바꾼다. 열이 너무 많으면 표를 나누거나 sidewaystable로 돌린다'
            else:
                o['고치는 법'] = '긴 단어·URL·수식을 나누거나 문장을 조금 바꿔 줄바꿈 자리를 만든다'
    return {'쪽수': npages, '문제': out, '없는 파일': missing, '본문 폭': text_box}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('tex')
    ap.add_argument('--compile', action='store_true')
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    res = run(a.tex, a.compile)
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
        return
    print(f"# 조판 점검 결과 ({res['쪽수'] or '?'}쪽)\n")
    if res['없는 파일']:
        print('읽지 못한 파일: ' + ', '.join(res['없는 파일']) + ' (해당 항목은 점검하지 못했습니다)\n')
    if not res['문제']:
        print('찾은 문제가 없습니다.')
    for o in res['문제']:
        where = ', '.join(f'{k} {v}' for k, v in o.items() if k in ('줄', '쪽', '대상', '언급 쪽', '놓인 쪽', '크기', '내용') and v)
        print(f"- **{o['종류']}** ({where})" + (f"\n  - 고치는 법: {o['고치는 법']}" if '고치는 법' in o else ''))


if __name__ == '__main__':
    main()
