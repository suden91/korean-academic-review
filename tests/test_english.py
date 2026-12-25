import json, os, sys, tempfile, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'plugins/bilingual-paper-writing/skills/bilingual-paper-writing/scripts'))
import en_check as e
import flow_check as f
import revise_check as r

BAD = {'E-F01': 'We use a optimal value.', 'E-F02': 'We test the the model on real data.', 'E-F04': 'Many researches have studied this topic.',
       'E-F05': 'This is a research on missing data.', 'E-F06': 'Kim et al (2020) proposed a method.', 'E-S02': "The model doesn't converge.",
       'E-S03': 'It was found that the error increased.', 'E-S04': 'We performed an analysis of the data.', 'E-S05': 'In case of large samples, the bias vanishes.',
       'E-S06': 'This is unprecedented in the field.', 'E-S07': 'We delve into the results.', 'E-S08': 'This shows the effect of noise.'}
GOOD = ['We use an hour of data and a unified model.', 'The European data are from an MRI study.', 'We analyze the data in a one-step procedure.',
        'Kim et al. (2020) proposed a method, e.g., for small samples.', 'Section A of the appendix gives the proof.']
PAPER = 'Abstract\n\nWe propose a method. It works well on two datasets.\n\n1 Introduction\n\n{}\n\n2 Method\n\nWe fit the model by maximum likelihood.\n\n5. Conclusion\n\nWe proposed a method. Future work will study larger samples.\n\nReferences\n\nKim (2020). A paper.'


def tmp(text, ext='.txt'):
    fd, p = tempfile.mkstemp(ext)
    with os.fdopen(fd, 'w', encoding='utf-8') as h:
        h.write(text)
    return p


class Check(unittest.TestCase):
    def test_bad(self):
        for rule, s in BAD.items():
            self.assertIn(rule, [h[1] for h in e.check([[s]])[1]], s)

    def test_good(self):
        for s in GOOD:
            self.assertEqual([h for h in e.check([[s]])[1] if h[3] != '참고'], [], s)

    def test_spelling_mix(self):
        H = e.check([['We analyze behavior.', 'The modeling of color is new.', 'This behaviour is common here.']])[1]
        self.assertEqual([h[4] for h in H if h[1] == 'E-F03'], ['behaviour (글 전체는 미국식)'])


class Whole(unittest.TestCase):
    INTRO = 'Clinical data are often missing. Many methods fill the gaps [1].\n\nHowever, they ignore the reason. We address this gap.'

    def kinds(self, p):
        return [x[0] for x in f.load_sections(p, 'en')]

    def test_txt(self):
        self.assertEqual(self.kinds(tmp(PAPER.format(self.INTRO))), ['abstract', 'intro', 'body', 'conclusion'])

    def test_tex(self):
        t = r'\documentclass{article}\begin{document}\begin{abstract}We propose a method.\end{abstract}\section{Introduction}\label{s}' \
            r' Many methods fill the gaps \citep{a,b}. We set $x=1$ here.' '\n\n' r'\section{Related Work} Some work exists.\end{document}'
        S = f.load_sections(tmp(t, '.tex'), 'en')
        self.assertEqual([x[0] for x in S], ['abstract', 'intro', 'related'])
        self.assertIn('[1]', S[1][2][0][0])


class Gate(unittest.TestCase):
    def setUp(self):
        d = os.path.join(ROOT, 'examples/flow/')
        self.good, self.bad = d + '서론.txt', d + '서론_섞음.txt'

    def test_korean(self):
        self.assertEqual(r.judge(self.bad, self.good, 'intro', '문단')['판정'], '채택')
        self.assertEqual(r.judge(self.good, self.bad, 'intro', '문단')['판정'], '채택하지 않음')
        self.assertEqual(r.judge(self.good, self.good, 'intro', '표현')['판정'], '채택')

    def test_english_numbers(self):
        pair = os.path.join(ROOT, 'examples/bilingual/서론_한영.json')
        with open(pair, encoding='utf-8') as h:
            t = h.read()
        bad = r.judge(pair, tmp(t.replace('0.84 to 0.87', '0.84 to 0.97'), '.json'), 'intro', '표현')
        self.assertTrue(any('0.97' in x for x in bad['까닭']))
        same = r.judge(pair, tmp(t.replace('The two stages share', 'Two stages share'), '.json'), 'intro', '표현')
        self.assertEqual(same['판정'], '채택')


class Example(unittest.TestCase):
    def test_draft_is_flagged_and_steps_accepted(self):
        d = os.path.join(ROOT, 'examples/english/')
        a = r.judge(d + '0_원고.txt', d + '1_문단.txt', 'intro', '문단')
        self.assertGreater(a['목적함수'][0], 0)
        self.assertEqual(a['판정'], '채택')
        self.assertEqual(r.judge(d + '2_문장.txt', d + '3_표현.txt', 'intro', '표현')['판정'], '채택')


if __name__ == '__main__':
    unittest.main()
