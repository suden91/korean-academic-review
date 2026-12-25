"""python -m unittest discover tests"""
import base64, json, os, re, unittest
from urllib.parse import unquote
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(name, mode='r'):
    with open(os.path.join(ROOT, name), mode, **({} if 'b' in mode else {'encoding': 'utf-8'})) as f:
        return f.read()


class Web(unittest.TestCase):
    def test_index_opens_the_checker(self):
        h = read('index.html')
        targets = re.findall(r'url=([^"]+)|<a href="([^"]+)"', h)
        self.assertEqual({unquote(a or b) for a, b in targets}, {'점검기.html'})
        img = re.search(r'og:image" content="https://suden91\.github\.io/korean-academic-review/([^"]+)', h).group(1)
        self.assertTrue(os.path.exists(os.path.join(ROOT, img)))
        self.assertTrue(os.path.exists(os.path.join(ROOT, '.nojekyll')))

    def test_built_in_sample_is_the_example_report(self):
        for name in ('점검기.html', 'tools/checker_src.html'):
            d = json.loads(re.search(r'id="sampleData">(\{[^<]*\})</script>', read(name)).group(1))
            self.assertEqual({k.split('.', 1)[1] for k in d}, {'tex', 'pdf', 'log', 'aux', 'synctex.gz'})
            self.assertEqual(base64.b64decode(d['sample_report.tex']), read('examples/sample_report.tex', 'rb'), name)


if __name__ == '__main__':
    unittest.main()
