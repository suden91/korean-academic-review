"""python -m unittest discover tests"""
import os, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'plugins/korean-academic-review/skills/korean-academic-review/scripts'))
import compare_check as c
import text_check as t

OLD = ['중환자실 시계열 자료에는 결측이 많다(Kim 등, 2020). 기존 연구는 결측값을 평균으로 채웠다 [1, 2].',
       '제안 모형의 AUROC는 0.84에서 0.87로 높아졌다. 결측률이 60%를 넘는 자료에서 차이가 더 컸다.']


def run(new, old=OLD, mode='다듬기'):
    r = c.compare((old, '\n'.join(old)), (new, '\n'.join(new)), mode)
    return {x['항목']: x for x in r['지적']}


class Compare(unittest.TestCase):
    def test_same_text_is_clean(self):
        self.assertEqual(run(OLD), {})

    def test_reordered_paragraphs_are_clean(self):
        self.assertEqual(run(OLD[::-1]), {})

    def test_changed_number(self):
        r = run([OLD[0], OLD[1].replace('0.87', '0.95')])
        self.assertIn('0.95', r['원문에 없는 수치']['내용'])
        self.assertIn('0.87', r['사라진 수치']['내용'])

    def test_swapped_numbers(self):
        r = run([OLD[0], OLD[1].replace('0.84에서 0.87', '0.87에서 0.84')])
        self.assertIn('수치 순서가 바뀜(짝 확인)', r)

    def test_citations(self):
        self.assertIn('Kim 2020', run([OLD[0].replace('(Kim 등, 2020)', ''), OLD[1]])['사라진 인용']['내용'])
        self.assertIn('[3]', run([OLD[0].replace('[1, 2]', '[1-3]'), OLD[1]])['원문에 없는 인용']['내용'])
        # 괄호 인용을 본문 인용으로 바꾼 것은 같은 인용이다
        self.assertEqual(c.facts('Kim 등(2020)은')[1], c.facts('많다(Kim 등, 2020).')[1])

    def test_percent_and_comma(self):
        self.assertEqual(c.facts('60 퍼센트, 1,234명')[0], c.facts('60%, 1234명')[0])

    def test_summary_mode(self):
        r = run(['제안 모형의 AUROC는 0.87이었다. 이는 LSTM보다 매우 바람직한 결과이다.'], mode='요약')
        self.assertNotIn('사라진 수치', r)
        self.assertEqual(r['원문에 없는 영문 이름']['내용'], 'LSTM')
        self.assertIn('바람직', r['새로 들어온 강한 표현(K-S13, K-A09)']['내용'])

    def test_rounding(self):
        r = run(['값은 0.42이다.'], old=['값은 0.4178이다.'], mode='요약')
        self.assertEqual(list(r), ['반올림으로 보이는 수치'])


class Isolated(unittest.TestCase):
    P = ['결측값은 의료 자료에 흔하다.', '결측값을 평균으로 채우는 방법이 많이 쓰였다.',
         '운동장 잔디는 여름마다 관리인이 깎는다.', '평균 대신 순환 신경망으로 결측값을 채우기도 한다.']

    def test_isolated(self):
        self.assertEqual(t.isolated(self.P), [2])

    def test_only_academic(self):
        for genre, n in (('학술', 1), ('지원서류', 0)):
            hits = t.check([' '.join(self.P)], None, genre)[1]
            self.assertEqual(sum(h[1] == 'K-C02' for h in hits), n)


if __name__ == '__main__':
    unittest.main()
