import copy, json, os, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'plugins/bilingual-paper-writing/skills/bilingual-paper-writing/scripts'))
import bilingual as b
EX = os.path.join(ROOT, 'examples/bilingual/')
PAIR = json.load(open(EX + '서론_한영.json', encoding='utf-8'))
KO = [' '.join(s['ko'] for s in p) for p in PAIR['paragraphs']]


def status(r):
    return [[s['status'] for s in p] for p in r['paragraphs']]


class Diff(unittest.TestCase):
    def test_unchanged(self):
        r = b.make_diff(PAIR, KO)
        self.assertEqual({x for p in status(r) for x in p}, {'유지'})
        self.assertFalse(r['deleted'] or b.check(r))
        self.assertEqual([[s['en'] for s in p] for p in r['paragraphs']], [[s['en'] for s in p] for p in PAIR['paragraphs']])

    def test_example(self):
        r = b.make_diff(PAIR, b.tc.read_txt(EX + '서론_한국어_고침.txt'))
        self.assertEqual(status(r), [['수정'], ['유지', '추가', '유지', '다시 씀'], ['유지', '수정'], ['유지', '유지', '수정']])
        self.assertEqual(len(r['deleted']), 1)
        self.assertTrue(r['paragraphs'][3][0]['seam'])
        self.assertIn('표현만', r['paragraphs'][0][0]['hints'][0])

    def test_part_keeps_other_paragraphs(self):
        r = b.make_diff(PAIR, [KO[1].replace('어떤 순환 모형에도', '대부분의 순환 모형에')], [2])
        self.assertEqual(status(r), [['유지'] * 4, ['유지', '유지', '수정'], ['유지'] * 3])
        self.assertFalse(r['deleted'])


class Check(unittest.TestCase):
    def names(self, r):
        return {x['항목'] for x in b.check(r)}

    def test_must_not_touch_unchanged_or_skip_changed(self):
        r = b.make_diff(PAIR, KO)
        r['paragraphs'][0][0]['en'] = 'Something else.'
        self.assertIn('한국어가 그대로인데 영문이 바뀜', self.names(r))
        r = b.make_diff(PAIR, [KO[0], KO[1], KO[2].replace('보여 준다', '시사한다')])
        self.assertIn('빈 칸', self.names(r))
        s = r['paragraphs'][2][2]
        s['en'] = s['en_old']
        self.assertIn('한국어를 고쳤는데 영문이 그대로임', self.names(r))
        s['note'] = '확인함'
        self.assertEqual(self.names(r), set())

    def test_numbers(self):
        ok = [('27만5000명을 대피시켰다', 'evacuated 275,000 people'), ('1억1천만 달러', '$110 million'), ('12조3천억 번', '12.3 trillion'),
              ('9%포인트 앞섰다', 'by 9 percentage points'), ('세 가지 자료와 3월', 'three datasets and March'), ('17명', 'Seventeen people'),
              ('30만 남겼다', 'kept only 30'), ('60%를', '60 percent of'), ('Kim 등(2020)은', 'Kim et al. (2020) showed'), ('김철수(2020)는', 'Kim (2020) showed')]
        for ko, en in ok:
            self.assertEqual(b.number_gap(ko, en), ([], [], []), (ko, en))
        self.assertEqual(b.number_gap('0.87로 높였다', 'to 0.78'), (['0.87'], ['0.78'], []))
        self.assertEqual(b.number_gap('[1, 2]', '[1]')[2], ['[2]'])


    def test_spoken_edit_example(self):
        # 말로 시킨 수정: 한국어를 먼저 고친 뒤 diff로 옮기면 시킨 칸만 바뀌고, 결과의 한국어와 영문이 짝이 맞는다
        v2, v3 = (b.load_pair(f'{EX}서론v{n}_한영.json') for n in (2, 3))
        r = b.make_diff(v2, [' '.join(s['ko'] for s in p) for p in v3['paragraphs']])
        changed = [(p, k) for p, x in enumerate(r['paragraphs']) for k, s in enumerate(x) if s['status'] != b.SAME]
        self.assertEqual((changed, len(r['deleted'])), ([(2, 1), (3, 1)], 1))
        for x, y in zip(r['paragraphs'], v3['paragraphs']):
            for s, t in zip(x, y):
                if s['status'] == b.SAME and s['en'] != t['en']:
                    self.assertTrue(t['en'].startswith('Early studies'))
                    s['note'] = '사용자가 영어 표현을 정함'
                s['en'] = t['en']
        self.assertFalse([x for x in b.check(r) if x['등급'] == '필수'])


if __name__ == '__main__':
    unittest.main()
