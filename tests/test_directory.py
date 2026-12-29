"""디렉터리판(directory/)이 받아 주는 파일만 담고, 전체판의 규칙과 어긋나지 않는지 본다"""
import json, os, re, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LITE = os.path.join(ROOT, 'directory', 'water-degree')
REF = os.path.join(LITE, 'skills', 'water-degree', 'references')
FULL = os.path.join(ROOT, 'plugins', 'korean-academic-review', 'skills', 'korean-academic-review', 'references')


def read(*p):
    with open(os.path.join(*p), encoding='utf-8') as f:
        return f.read()


class Directory(unittest.TestCase):
    def files(self):
        return [os.path.join(d, f) for d, _, fs in os.walk(LITE) for f in fs]

    def test_only_accepted_files(self):
        size = 0
        for p in self.files():
            self.assertIn(os.path.splitext(p)[1], ('.md', '.txt', '.json', '.png'), p)
            if not p.endswith('.png'):
                t = read(p)
                size += os.path.getsize(p)
                self.assertFalse(t.startswith('#!') or '\0' in t, p)
                self.assertIsNone(re.search(r'\.py\b|```|^\s*(import|def|pip|npm|npx|curl) ', t, re.M), p)
        self.assertLess(size, 500 * 1024)

    def test_rules_match_the_full_version(self):
        rows = lambda t: [(m[0], m[1]) for m in re.findall(r'^\| (K-[A-Z]\d+) \|.*\| ([^|]+) \| [^|]+ \|$', t, re.M)]
        self.assertEqual(rows(read(REF, 'rules.md')), rows(read(FULL, 'rules.md')))
        for n in ('application.md', 'hwpx.md'):
            self.assertEqual(read(REF, n), read(FULL, n))

    def test_every_rule_named_exists(self):
        known = set(re.findall(r'^\| (K-[A-Z]\d+)', read(REF, 'rules.md'), re.M))
        for p in self.files():
            if p.endswith('.md'):
                self.assertLessEqual(set(re.findall(r'K-[A-Z]\d+', read(p))), known, p)

    def test_links_and_references(self):
        for link in re.findall(r'\]\((?!https?:|#)([^)]+)\)', read(LITE, 'README.md')):
            self.assertTrue(os.path.exists(os.path.join(LITE, link)), link)
        for n in set(re.findall(r'references/([a-z]+\.md)', read(os.path.dirname(REF), 'SKILL.md'))):
            self.assertTrue(os.path.exists(os.path.join(REF, n)), n)
        self.assertEqual(json.loads(read(LITE, '.claude-plugin', 'plugin.json'))['name'], 'water-degree')


if __name__ == '__main__':
    unittest.main()
