"""디렉터리 심사에서 걸리는 것을 미리 본다. python -m unittest discover tests"""
import glob, os, re, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'plugins', 'korean-academic-review', 'skills', 'korean-academic-review', 'scripts'))
import text_check


class Plugins(unittest.TestCase):
    def files(self):
        for d, dirs, fs in os.walk(os.path.join(ROOT, 'plugins')):
            dirs[:] = [x for x in dirs if x != '__pycache__']
            yield from (os.path.join(d, f) for f in fs if not f.endswith('.pyc'))

    def test_every_file_is_small_text(self):
        for p in self.files():
            self.assertLess(os.path.getsize(p), 256 * 1024, p)
            if p.endswith('.claude-plugin/icon.png'.replace('/', os.sep)):
                continue
            with open(p, encoding='utf-8') as f:
                self.assertNotIn('\0', f.read(), p)

    def test_nothing_is_loaded_from_the_network(self):
        for p in self.files():
            if p.endswith(('.py', '.html')):
                with open(p, encoding='utf-8') as f:
                    self.assertIsNone(re.search(r'(src|href)="https?://|^\s*(import|from) (requests|urllib|socket|http)\b', f.read(), re.M), p)

    def test_readme_and_license(self):
        for p in glob.glob(os.path.join(ROOT, 'plugins', '*')):
            with open(os.path.join(p, 'README.md'), encoding='utf-8') as f:
                t = f.read()
            self.assertGreater(len(re.sub(r'```.*?```', '', t, flags=re.S).split()), 40, p)
            self.assertTrue(os.path.exists(os.path.join(p, 'LICENSE')) and os.path.exists(os.path.join(p, 'NOTICE')), p)
            for link in re.findall(r'\]\((?!https?:|#)([^)]+)\)', t):
                self.assertTrue(os.path.exists(os.path.join(p, link)), link)

    def test_bound_noun_su(self):
        rx = re.compile(next(r[4] for r in text_check.RX if '의존 명사' in r[1]))
        for s in ('활용할수 있다', '알수 없다', '볼수있다', '줄일수 있었다', '환자일수 있다'):
            self.assertTrue(rx.search(s), s)
        for s in ('활용할 수 있다', '실수 없이', '필수 있음', '재원일수 없이', '상당수 있다', '변수 없이'):
            self.assertFalse(rx.search(s), s)


if __name__ == '__main__':
    unittest.main()
