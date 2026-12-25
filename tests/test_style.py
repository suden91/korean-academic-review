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
MIXED = ['연구는 어디까지 왔는가? 자료가 배포되어졌습니다! 자료를 정리했습니다. 결과를 정리했습니다. 표를 다시 정리했습니다. 보고서를 작성하였습니다. 했다고 하였다.',
         '"이런 연구는 없다" 같은 말을 찾고, 고치고, 다시 읽는다. 소개 글은 [velog](https://velog.io/@a/%EA%B5-1.5-2.5-3.5)에 있고, 있는 그대로 두었다.',
         '‘획기적인’ 방법이라는 표현을 썼으며, 이 연구는 획기적인 결과를 얻었다. 주소는 https://a.kr/국문-1.5%EA 이고 오차는 0.1, 0.25, 0.37이었다.']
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

    def test_urls_are_not_text(self):
        for s in ('소개 글은 [velog](https://velog.io/@a/%EA%B5%AD%EB%AC%B8-1.5-2.5-3.5)에 적어 두었습니다.',
                  '소개 글은 https://velog.io/@a/국문-1.5-2.5%EB%AC-3.5%에 적어 두었습니다.',
                  '자료는 저장소에서 내려받는다(doi:10.1234/ab.1.5-2.5-3.5).'):
            self.assertEqual([h for h in t.check([s])[1] if h[1] in ('K-S19', 'K-F07')], [], s)
            self.assertEqual([h for h in t.check([s], genre='지원서류')[1] if h[1] == 'K-P02'], [], s)
        self.assertEqual(len(t.check([s])[0]), 1)

    def test_url_percent_in_tex_is_not_a_comment(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, 'a.tex')
            with open(p, 'w', encoding='utf-8') as f:
                f.write('\\begin{document}\n자료는 \\url{https://a.kr/%EA%B5}에서 받았다. 오차는 줄었다고 보고하였다.\n\\end{document}')
            self.assertIn('보고하였다', ' '.join(t.read_tex(p)[0]))

    def test_quoted_examples_are_not_claims(self):
        self.assertNotIn('K-A01', {h[1] for h in t.check(['"이런 연구는 없다" 같은 부재 주장을 문장마다 찾는다.'])[1]})
        self.assertIn('K-A01', {h[1] for h in t.check(['"결측"을 직접 다룬 국문 연구는 없다.'])[1]})

    def test_listed_actions(self):
        f = lambda s: [h[5] for h in t.check([s])[1] if h[1] == 'K-S22']
        self.assertEqual(f('영문 원고를 쓰고, 점검하고, 고칩니다.'), ['쓰고, 점검하고, 고칩니다.'])
        self.assertEqual(f('영문 원고의 작성과 점검, 수정을 맡습니다.'), [])
        self.assertEqual(f('첫째 값은 위도이고, 둘째 값은 경도이고, 셋째 값은 고도이다.'), [])

    def test_needed_commas(self):
        self.assertEqual(run(['설명은 한국어로 하고, 한국어 번역본을 고치면, 영문에 반영합니다.']), [])

    def test_removed_comma_that_was_needed(self):
        import compare_check as c
        old = ['설명은 한국어로 하고, 한국어 번역본을 고치면 영문에 반영한다. 자료를 모으고, 결과를 정리하였다.']
        new = [old[0].replace('하고, ', '하고 ').replace('모으고, ', '모으고 ')]
        r = [x['내용'] for x in c.compare((old, old[0]), (new, new[0]))['지적'] if '쉼표' in x['항목']]
        self.assertEqual(r, ['설명은 한국어로 하고 한국어 번역본을'])

    def test_whole_text_is_flagged_once(self):
        s = '또한, 자료를 모으고, 결과를 정리하였다.'
        h = [x for x in run([' '.join([s] * 10)]) if x[2] in ('쉼표 많은 글', '접속어 뒤 쉼표')]
        self.assertEqual([x[2] for x in h], ['쉼표 많은 글', '접속어 뒤 쉼표'])

    def test_polite_endings_and_exclamation(self):
        f = lambda *p: [(h[1], h[5]) for h in t.check(list(p))[1]]
        self.assertIn(('K-S03', '되어졌'), f('서비스가 성공적으로 배포되어졌습니다.'))
        self.assertIn(('K-F06', '!'), f('앞으로도 꾸준히 배우며 성장하겠습니다!'))
        self.assertIn('K-A07', [r for r, _ in f('이 경험이 업무에 도움이 될 것으로 기대됩니다.')])
        self.assertIn('K-S16', [r for r, _ in f('이 경험은 단순한 연습이 아니라 저를 바꾼 계기였지만 소중한 여정이었습니다.')])
        self.assertIn('K-S21', [r for r, _ in f('자료를 직접 수집하였습니다. 결과를 표로 정리했습니다.')])
        # "-했습니다"가 이어지는 것만으로는 문말 반복이 아니다
        self.assertNotIn('K-S20', [r for r, _ in f('자료를 직접 수집했습니다. 결과를 표로 정리했습니다. 보고서를 팀에 공유했습니다.')])
        self.assertIn('K-S20', [r for r, _ in f('자료를 직접 정리했습니다. 결과를 표로 정리했습니다. 보고서를 다시 정리했습니다.')])

    @unittest.skipUnless(shutil.which('node'), 'node가 없음')
    def test_checker_html_agrees(self):
        for name in ('점검기.html', 'tools/checker_src.html'):
            with open(os.path.join(ROOT, name), encoding='utf-8') as f:
                h = f.read()
            bar = '/* ================================================================ '
            js = h[h.index(bar + '문장 점검'):h.index(bar + 'PDF 읽기')]
            with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, encoding='utf-8') as f:
                f.write(js + f'\nconsole.log(JSON.stringify({json.dumps([BAD, GOOD, MIXED], ensure_ascii=False)}.map(p => check(p, null, "학술", null).hits)));')
            try:
                out = json.loads(subprocess.run(['node', f.name], capture_output=True, text=True, check=True).stdout)
            finally:
                os.unlink(f.name)
            for paras, got in zip((BAD, GOOD, MIXED), out):
                self.assertEqual(sorted(map(tuple, got)), sorted(h for h in t.check(paras)[1] if h[1] != 'K-C02'))


if __name__ == '__main__':
    unittest.main()
