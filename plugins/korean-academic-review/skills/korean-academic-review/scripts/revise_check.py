#!/usr/bin/env python3
"""고친 섹션을 채택할지 판정한다: 흐름이 나아졌고 내용이 그대로인가 (베타 0.9)

사용법:
  python revise_check.py 고치기전 고친글 --kind 초록|서론|관련연구|고찰|결론 --level 문단|문장|표현

--level 문단  문단 순서나 구성을 고쳤을 때. 흐름의 목적함수가 줄어야 채택한다
        문장  한 문단 안의 문장 순서를 고쳤을 때. 목적함수가 줄고, 확정한 문단 구성이 나빠지지 않아야 채택한다
        표현  순서는 두고 문장만 다듬었을 때. 흐름에 새 지적이 생기지 않으면 채택한다

어느 경우든 수치나 인용이 바뀌었거나, 내용어가 30% 넘게 사라졌거나, 길이가 크게 달라졌거나,
문단을 잘게 나눠 채점을 피하면 채택하지 않는다. 국문과 영문 모두 되고, 한영 짝 파일은 영문을 본다.
판정은 낱말, 숫자, 순서만 본 것이다. 뜻이 그대로인지는 직접 읽어야 한다.
"""
import argparse, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import compare_check as cc
import flow_check as fc


def scored(pars):
    """문장 순서를 채점받는 문단에 속한 문장의 비율"""
    n = [len(p) for p in pars]
    return sum(k for k in n if k >= fc.MIN_SENT) / max(1, sum(n))


def judge(old, new, kind, level, load=None):
    lang, a, _ = fc.read(old)
    _, b, _ = fc.read(new, lang)
    if not a or not b:
        sys.exit('읽을 문장이 없습니다.')
    m = fc.Flow(lang)
    x, y = m.diagnose(a, kind), m.diagnose(b, kind)
    why, note = [], []
    c = cc.compare(cc.load(old), cc.load(new), '다듬기')
    for z in c['지적']:
        (why if z['등급'] == '필수' or z['항목'] in ('원문 내용이 많이 사라짐', '길이가 크게 바뀜') else note).append(f"{z['항목']}: {z['내용']}")
    if scored(b) < scored(a) - 0.15:
        why.append('문단을 잘게 나눠 문장 순서의 채점을 피함')
    f, g = x['목적함수'], y['목적함수']
    if level == '표현':
        had = {(t['문단'], t['종류']) for t in x['지적']}
        fresh = [t['내용'] for t in y['지적'] if (t['문단'], t['종류']) not in had]
        if fresh:
            why.append('흐름에 새 지적이 생김: ' + '; '.join(fresh))
    elif f == 0:
        note.append('고치기 전부터 흐름이 학술지 논문의 범위 안이었다. 순서를 바꾼 까닭을 내용으로 설명할 수 있어야 한다')
        if g > 0:
            why.append(f'흐름이 나빠짐(목적함수 {f:.3f}에서 {g:.3f}로)')
    elif g >= f - 1e-9:
        why.append(f'흐름이 나아지지 않음(목적함수 {f:.3f}에서 {g:.3f}로)')
    if level == '문장' and y['문단 구성'] > x['문단 구성'] + 1e-9:
        why.append('확정한 문단 구성이 나빠짐')
    return {'판정': '채택하지 않음' if why else '채택', '까닭': why, '확인할 것': note,
            '목적함수': [round(f, 3), round(g, 3)], '남은 지적': [(f"문단 {t['문단']}: " if t['문단'] else '') + t['내용'] for t in y['지적']]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('old', help='고치기 전')
    ap.add_argument('new', help='고친 글')
    ap.add_argument('--kind', required=True, choices=list(fc.KINDS))
    ap.add_argument('--level', required=True, choices=['문단', '문장', '표현'])
    ap.add_argument('--json', action='store_true')
    a = ap.parse_args()
    r = judge(a.old, a.new, fc.KINDS[a.kind], a.level)
    if a.json:
        print(json.dumps(r, ensure_ascii=False, indent=1))
        return
    print(f"# 수정 판정: {r['판정']}\n\n흐름의 목적함수 {r['목적함수'][0]:.3f}에서 {r['목적함수'][1]:.3f}로 (0이면 학술지 논문의 범위 안)")
    for t in ('까닭', '확인할 것', '남은 지적'):
        if r[t]:
            print(f'\n{t}')
            for x in r[t]:
                print('- ' + x)
    print('\n낱말, 숫자, 순서만 본 판정입니다. 뜻이 그대로인지는 문장마다 읽어서 확인해야 합니다.')


if __name__ == '__main__':
    main()
