#!/usr/bin/env python3
"""점검 대시보드 (베타 0.4)

조판 점검과 문장 점검 결과를 PDF 쪽 미리보기 위에 표시한 HTML 파일 하나를 만든다.

사용법:
  python dashboard.py 보고서.tex [--compile] [--unit 문단] [--glossary 용어집.csv]
  python dashboard.py 원고.docx --pdf 원고.pdf        # Word·한글 원고는 PDF로 내보낸 파일을 함께 준다
결과: 원고 옆에 `<이름>_점검.html`. 브라우저로 연다.

쪽 그림은 이 스크립트가 직접 그려 HTML에 넣는다. Claude가 쪽 이미지를 읽을 필요가 없다.
"""
import os, re, sys, json, base64, io, argparse, datetime
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import layout_check, text_check

DPI = 110


def norm(s):
    return re.sub(r'\s+', '', s)


def page_index(pages):
    """쪽마다 공백을 뺀 글자열과 글자 상자 목록."""
    idx = []
    for p in pages:
        cs = [c for c in p.chars if c['text'].strip()]
        idx.append((''.join(c['text'] for c in cs), cs))
    return idx


def boxes_of(seg):
    rows = {}
    for c in seg:
        rows.setdefault(round(c['top'] / 3), []).append(c)
    return sorted([[min(c['x0'] for c in r), min(c['top'] for c in r), max(c['x1'] for c in r), max(c['bottom'] for c in r)]
                   for r in rows.values()], key=lambda b: b[1])[:6]


def find_sentence(sent, idx, start_page=0):
    """문장 앞부분을 PDF에서 찾아 (쪽, 줄별 상자 목록, 시작 위치)를 낸다."""
    head = re.split(r'X|\[번호\]|\[수식\]|\[표\]|\[그림\]', sent)[0]
    key = norm(head)[:14]
    if len(key) < 6:
        return None
    total = len(norm(sent))
    order = list(range(start_page, len(idx))) + list(range(0, start_page))
    for pi in order:
        s, cs = idx[pi]
        k = s.find(key)
        if k < 0:
            continue
        return pi + 1, boxes_of(cs[k:min(len(cs), k + total)]), k, total
    return None


def find_frag(frag, idx, hit):
    """문장 안에서 걸린 부분만 찾아 상자를 낸다. 못 찾으면 None."""
    if not frag or not hit:
        return None
    pg, _, k, total = hit
    s, cs = idx[pg - 1]
    key = norm(frag)
    j = s.find(key, k, k + total + 10)
    if j < 0:
        return None
    return boxes_of(cs[j:j + len(key)])


def render_pages(pdf_path):
    import pdfplumber
    pdf = pdfplumber.open(pdf_path)
    imgs, sizes = [], []
    for p in pdf.pages:
        im = p.to_image(resolution=DPI).original.convert('RGB')
        buf = io.BytesIO()
        im.save(buf, 'JPEG', quality=74, optimize=True)
        imgs.append('data:image/jpeg;base64,' + base64.b64encode(buf.getvalue()).decode())
        sizes.append([p.width, p.height])
    return pdf, imgs, sizes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('file')
    ap.add_argument('--pdf', help='docx·hwpx 원고의 PDF (tex는 같은 이름의 PDF를 자동으로 찾음)')
    ap.add_argument('--compile', action='store_true')
    ap.add_argument('--unit', default='문단', choices=['구조', '문단', '문장'])
    ap.add_argument('--glossary')
    ap.add_argument('--out')
    a = ap.parse_args()
    f = a.file
    base = os.path.splitext(f)[0]
    ext = os.path.splitext(f)[1].lower()
    layout = None
    if ext == '.tex':
        layout = layout_check.run(f, a.compile)
        paras, lines, start = text_check.read_tex(f)
    elif ext == '.docx':
        paras, lines, start = text_check.read_docx(f), None, 0
    elif ext == '.hwpx':
        paras, lines, start = text_check.read_hwpx(f), None, 0
    else:
        sys.exit('지원 형식: .tex, .docx, .hwpx')
    gl = None
    if a.glossary:
        import csv
        gl = [tuple(r[:2]) for r in csv.reader(open(a.glossary, encoding='utf-8-sig')) if len(r) >= 2 and r[0].strip()]
    sents, hits = text_check.check(paras, gl)

    pdf_path = a.pdf or (base + '.pdf')
    pages, imgs, sizes, idx = [], [], [], []
    if os.path.exists(pdf_path):
        pdf, imgs, sizes = render_pages(pdf_path)
        pages = pdf.pages
        idx = page_index(pages)

    # 문장 위치: tex 줄 번호 또는 문단 번호, 그리고 PDF 위치
    loc, pdfloc, pos, last_page = {}, {}, 0, 0
    for i, (pi, s) in enumerate(sents):
        if lines is not None:
            ln = text_check.locate(s, lines, start, pos)
            if ln:
                pos = ln - 1
            loc[i] = f'{ln}줄' if ln else ''
        else:
            loc[i] = f'{pi + 1}문단'
        if idx:
            r = find_sentence(s, idx, last_page)
            if r:
                pdfloc[i] = r
                last_page = r[0] - 1

    sel = text_check.UNIT_ORDER[a.unit]
    items, below = [], {}
    if layout:
        for o in layout['문제']:
            items.append({
                'cat': '조판', 'grade': '필수' if o['종류'] in ('컴파일 오류', '본문 폭 넘침', '그림·표가 쪽보다 큼',
                                                          '그림·표가 여백 밖으로 나감', '글자가 여백 밖으로 나감') else '권장',
                'title': o['종류'], 'where': ', '.join(x for x in [f"{o['줄']}줄" if o.get('줄') else '',
                                                                f"{o['쪽']}쪽" if o.get('쪽') else ''] if x),
                'detail': ', '.join(f'{k} {v}' for k, v in o.items() if k in ('대상', '언급 쪽', '놓인 쪽', '크기', '내용') and v),
                'hint': o.get('고치는 법', ''), 'also': o.get('같은 자리', []),
                'page': o.get('쪽'), 'boxes': [o['bbox']] if o.get('bbox') else []})
    order = {'필수': 0, '권장': 1, '참고': 2}
    for i, rid, name, grade, unit, frag in sorted(hits, key=lambda h: (order[h[3]], h[0])):
        key = re.match(r'"([^"]+)"', frag).group(1) if rid == 'K-T01' else (frag if rid != 'K-S01' else None)
        u = text_check.UNIT_ORDER.get(unit)
        if not (unit == '용어' or u is None or u <= sel):
            if grade == '필수':
                below[unit] = below.get(unit, 0) + 1
            continue
        pl = pdfloc.get(i)
        fb = find_frag(key, idx, pl) if key else None
        items.append({'cat': '문장', 'grade': grade, 'title': f'{rid} {name}', 'unit': unit,
                      'where': ', '.join(x for x in [loc[i], f'{pl[0]}쪽' if pl else ''] if x),
                      'frag': frag, 'sent': sents[i][1][:90], 'page': pl[0] if pl else None,
                      'boxes': fb or (pl[1] if pl else []), 'whole': not fb})
    # 조판 먼저, 그다음 문장(등급 순). 번호는 이 순서대로 붙인다
    items.sort(key=lambda it: (0 if it['cat'] == '조판' else 1, order[it['grade']]))
    for n, it in enumerate(items, 1):
        it['n'] = n

    density = round(100 * len(hits) / max(1, len(sents)), 1)
    hist_path = base + '_점검기록.json'
    prev = None
    if os.path.exists(hist_path):
        try:
            prev = json.load(open(hist_path, encoding='utf-8'))
        except Exception:
            prev = None
    now = {'시각': datetime.datetime.now().strftime('%Y-%m-%d %H:%M'), '조판': sum(1 for it in items if it['cat'] == '조판'),
           '문장 지적': len(hits), '문장 수': len(sents), '100문장당': density}
    json.dump(now, open(hist_path, 'w', encoding='utf-8'), ensure_ascii=False)

    data = {'file': os.path.basename(f), 'unit': a.unit, 'pages': imgs, 'sizes': sizes, 'items': items,
            'textBox': (layout or {}).get('본문 폭'), 'below': below, 'now': now, 'prev': prev,
            'missing': (layout or {}).get('없는 파일', []), 'hasPdf': bool(imgs), 'nsent': len(sents)}
    tpl = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'dashboard_template.html'), encoding='utf-8').read()
    html = tpl.replace('/*__DATA__*/null', json.dumps(data, ensure_ascii=False))
    out = a.out or (base + '_점검.html')
    open(out, 'w', encoding='utf-8').write(html)
    nl = sum(1 for it in items if it['cat'] == '조판')
    print(f'{out} 를 만들었습니다. 쪽 {len(imgs)}개, 조판 {nl}건, 문장 {len(items) - nl}건')


if __name__ == '__main__':
    main()
