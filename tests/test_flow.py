import json, os, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'plugins/korean-academic-review/skills/korean-academic-review/scripts'))
import flow_check as f

GOOD = '''Clinical time series are now collected in most intensive care units. They are used to predict mortality, length of stay, and the need for intervention. Such data are often irregular, and many values are never measured.

Many approaches have been proposed to handle missing values in time series. Early work filled the gaps with the mean or the last observed value [1, 2]. More recent studies have used recurrent networks that impute values during training [3, 4].

However, these methods treat missingness as noise to be removed. They cannot use the fact that a test was not ordered.

In this paper, we propose a two-stage method that first learns when a value is likely to be missing and then predicts the outcome. We train both stages jointly with a shared recurrent encoder.

We evaluate the method on two public datasets. The results show that it improves the area under the curve from 0.84 to 0.87.

The rest of this paper is organized as follows. Section 2 reviews related work. Section 3 describes the method.'''


class Flow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = f.Flow('en')

    def run_(self, order):
        p = [f.split_en(x) for x in GOOD.split('\n\n')]
        return self.m.diagnose([p[i] for i in order], 'intro')

    def test_order(self):
        good, bad = self.run_(range(6)), self.run_([3, 0, 5, 2, 1, 4])
        self.assertEqual(good['문단 구성'], 0)
        self.assertGreater(bad['목적함수'], good['목적함수'])
        self.assertIn('문단 순서', [x['종류'] for x in bad['지적']])
        self.assertEqual(sorted(bad['문단 순서 제안']), [1, 2, 3, 4, 5, 6])

    def test_posteriors_sum_to_one(self):
        B = self.m.emission(f.split_en(GOOD.split('\n\n')[0]))
        L = self.m.par_loglik(B[None])
        w = self.m.section_fb(L, 1)[1]
        f.np.testing.assert_allclose(w.sum(1), 1, atol=1e-9)
        f.np.testing.assert_allclose(self.m.sent_post(B, w[0]).sum(1), 1, atol=1e-4)

    def test_pair_file(self):
        _, E, K = f.read(os.path.join(ROOT, 'examples/bilingual/서론_한영.json'))
        self.assertEqual([len(x) for x in E], [len(x) for x in K])
        self.assertEqual(self.m.diagnose(E, 'intro')['지적'], [])


class FlowKo(unittest.TestCase):
    def test_order(self):
        m, d = f.Flow('ko'), os.path.join(ROOT, 'examples/flow/')
        lang, good, _ = f.read(d + '서론.txt')
        self.assertEqual(lang, 'ko')
        self.assertEqual(m.diagnose(good, 'intro')['지적'], [])
        bad = m.diagnose(f.read(d + '서론_섞음.txt')[1], 'intro')
        self.assertIn('문단 순서', [x['종류'] for x in bad['지적']])

    def test_pair_file_korean_side(self):
        lang, E, K = f.read(os.path.join(ROOT, 'examples/bilingual/서론_한영.json'), 'ko')
        self.assertEqual((lang, len(E), K), ('ko', 3, None))


if __name__ == '__main__':
    unittest.main()
