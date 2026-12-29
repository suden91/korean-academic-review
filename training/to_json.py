#!/usr/bin/env python3
"""학습한 모형(.npz)을 사람이 읽을 수 있는 글자 파일로 바꾼다. 스킬은 이 파일을 읽는다.

  python to_json.py ko|en 모형.npz 출력폴더

flow_<언어>.json       단서 목록, 문장 기능 이름, 전이·출현 확률
flow_<언어>_ref_share.json, flow_<언어>_ref_order.json   검증용 논문에서 잰 기준 분포(기능별 비율, 문단·문장 순서)
"""
import json, os, sys
import numpy as np


def dump(path, items, digits=6):
    def text(v):
        if isinstance(v, str):
            return json.dumps(json.loads(v), ensure_ascii=False)
        v = np.asarray(v)
        if v.ndim < 2:
            return json.dumps(nums(v), ensure_ascii=False, separators=(',', ':'))
        return '[\n' + ',\n'.join(json.dumps(nums(x), separators=(',', ':')) for x in v) + '\n]'      # 한 줄에 한 행

    def nums(v):
        v = v.tolist()
        if isinstance(v, list):
            return [nums(np.asarray(x)) for x in v]
        v = float(f'{v:.{digits}g}') if isinstance(v, float) else v
        return int(v) if v in (0, 1) else v
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write('{\n' + ',\n'.join(f'{json.dumps(k)}: {text(v)}' for k, v in items) + '\n}\n')


if __name__ == '__main__':
    lang, src, out = sys.argv[1:4]
    d = np.load(src, allow_pickle=False)
    val = lambda k: str(d[k]) if k == 'names' else d[k]
    dump(os.path.join(out, f'flow_{lang}.json'), [(k, val(k)) for k in d.files if not k.startswith('ref|')])
    ref = [k for k in d.files if k.startswith('ref|')]
    dump(os.path.join(out, f'flow_{lang}_ref_share.json'), [(k, val(k)) for k in ref if k.split('|')[2] in ('share', 'present', 'n_med')], digits=4)
    dump(os.path.join(out, f'flow_{lang}_ref_order.json'), [(k, val(k)) for k in ref if k.split('|')[2] not in ('share', 'present', 'n_med')])
