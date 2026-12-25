"""python -m unittest discover tests"""
import json, os, shutil, subprocess, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'plugins/korean-academic-review/skills/korean-academic-review/scripts'))
import text_check as t

BAD = ['차이는 분명했다. 결측률이 60%를 넘는 자료에서 오차가 절반으로 줄었다. 특히 관측 간격이 길 때.',
       '이유는 두 가지다. 또한, 본 연구는, 표본이 적고, 관측 기간이 짧아서, 결과를 일반화하기 어렵다.',
       '제안 방법은 학습 속도를 높였다, 특히 자료가 클 때 그 효과가 컸다.']
GOOD = ['결측률이 60%를 넘는 자료에서 오차가 절반으로 줄었다. 체온, 맥박, 혈압, 호흡수를 한 시간마다 기록하였다.',
        '표본이 적고 관측 기간이 짧아 결과를 일반화하기 어렵다. 실험 조건은 다음과 같다. 오차는 1,234건에서 줄었다.',
        '결측률이 높은 자료에서 오차가 더 컸다. 이는 관측값이 적어 추정이 불안정했기 때문이다.']
RULES = ('K-F10', 'K-C17')


def run(paras):
    return [h for h in t.check(paras)[1] if h[1] in RULES]


class Style(unittest.TestCase):
    def test_flags(self):
        h = run(BAD)
        self.assertEqual({(x[1], x[5]) for x in h}, {
            ('K-C17', '차이는 분명했다.'), ('K-C17', '특히 관측 간격이 길 때'), ('K-C17', '이유는 두 가지다.'),
            ('K-C17', '였다, 특'), ('K-F10', '나열이 아닌 쉼표 4개')})

    def test_lists_and_plain_text_are_clean(self):
        self.assertEqual(run(GOOD), [])

    def test_whole_text_is_flagged_once(self):
        s = '또한, 자료를 모으고, 결과를 정리하였다.'
        h = [x for x in run([' '.join([s] * 10)]) if x[2] in ('쉼표 많은 글', '접속어 뒤 쉼표')]
        self.assertEqual([x[2] for x in h], ['쉼표 많은 글', '접속어 뒤 쉼표'])

    @unittest.skipUnless(shutil.which('node'), 'node가 없음')
    def test_checker_html_agrees(self):
        for name in ('점검기.html', 'tools/checker_src.html'):
            with open(os.path.join(ROOT, name), encoding='utf-8') as f:
                h = f.read()
            bar = '/* ================================================================ '
            js = h[h.index(bar + '문장 점검'):h.index(bar + 'PDF 읽기')]
            with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, encoding='utf-8') as f:
                f.write(js + f'\nconsole.log(JSON.stringify({json.dumps([BAD, GOOD], ensure_ascii=False)}.map(p => check(p, null, "학술", null).hits)));')
            try:
                out = json.loads(subprocess.run(['node', f.name], capture_output=True, text=True, check=True).stdout)
            finally:
                os.unlink(f.name)
            for paras, got in zip((BAD, GOOD), out):
                self.assertEqual(sorted(map(tuple, (x for x in got if x[1] in RULES))), sorted(run(paras)))


if __name__ == '__main__':
    unittest.main()
