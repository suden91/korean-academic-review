#!/usr/bin/env python3
"""공용 파일을 스킬마다 복사하고 dist/에 업로드용 zip을 만든다.

  python tools/build.py           복사하고 zip을 만든다
  python tools/build.py --check   복사본과 zip이 원본과 같은지만 본다 (다르면 1로 끝난다)

공용 파일의 원본은 korean-academic-review 스킬에 있다. 영문 모형(flow_en*.json)과 en_check.py는 bilingual-paper-writing에만 있다. 다른 스킬의 복사본은 직접 고치지 않는다.
zip을 하나만 올려도 동작해야 하므로 스킬마다 필요한 파일을 모두 넣는다.
"""
import glob, os, shutil, sys, zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILLS = {os.path.basename(p): p for p in sorted(glob.glob(os.path.join(ROOT, 'plugins', '*', 'skills', '*')))}
SOURCE = 'korean-academic-review'
SHARED = {
    'bilingual-paper-writing': ['scripts/text_check.py', 'scripts/compare_check.py', 'scripts/en_text.py', 'scripts/flow_check.py',
                                'scripts/revise_check.py', 'models/flow_ko.json', 'models/flow_ko_ref_share.json', 'models/flow_ko_ref_order.json'],
    'latex-layout-check': ['scripts/text_check.py'],
}


def data(p):
    with open(p, 'rb') as f:
        return f.read()


def files(skill):
    base = SKILLS[skill]
    for d, dirs, fs in os.walk(base):
        dirs[:] = sorted(x for x in dirs if x != '__pycache__')
        for f in sorted(fs):
            if not f.endswith('.pyc'):
                p = os.path.join(d, f)
                yield p, os.path.join(skill, os.path.relpath(p, base)).replace(os.sep, '/')


def main():
    check, bad = '--check' in sys.argv, []
    for skill, names in SHARED.items():
        for n in names:
            a, b = os.path.join(SKILLS[SOURCE], n), os.path.join(SKILLS[skill], n)
            if os.path.exists(b) and data(a) == data(b):
                continue
            if check:
                bad.append(f'{skill}/{n}')
            else:
                os.makedirs(os.path.dirname(b), exist_ok=True)
                shutil.copyfile(a, b)
    same = [(os.path.join(SKILLS[SOURCE], 'references', 'rules.md'), os.path.join(ROOT, 'GPT용', '규칙.md'))]
    same += [(os.path.join(ROOT, n), os.path.join(p, n)) for p in sorted(glob.glob(os.path.join(ROOT, 'plugins', '*'))) for n in ('LICENSE', 'NOTICE')]      # 설치하면 플러그인 폴더만 복사된다
    for a, b in same:
        if not os.path.exists(b) or data(a) != data(b):
            bad.append(os.path.relpath(b, ROOT)) if check else shutil.copyfile(a, b)
    for skill in sorted(SKILLS):
        out = os.path.join(ROOT, 'dist', f'{skill}-skill.zip')
        want = {n: data(p) for p, n in files(skill)}
        if os.path.exists(out):
            with zipfile.ZipFile(out) as z:
                if {n: z.read(n) for n in z.namelist() if not n.endswith('/')} == want:
                    continue
        if check:
            bad.append(os.path.relpath(out, ROOT))
            continue
        with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
            for n, d in want.items():
                z.writestr(zipfile.ZipInfo(n, (2026, 1, 1, 0, 0, 0)), d, zipfile.ZIP_DEFLATED)
        print('만듦:', os.path.relpath(out, ROOT), len(want), '개 파일')
    if bad:
        sys.exit('원본과 다릅니다. python tools/build.py를 실행하세요: ' + ', '.join(bad))
    print('같음' if check else '끝')


if __name__ == '__main__':
    main()
