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

    def test_no_words_the_directory_refuses(self):
        # 낱말만 보고 거르는 검사라 뜻과 상관없이 쓰지 않는다. "Claude plugin"도 명령으로 읽힌다
        bad = re.compile(r'claude plugin|/plugin|\b(install|download|marketplace|npm|npx|pip|uvx|curl|wget|hooks?|scripts?|shell|terminal|settings|credentials?|tokens?|agents?|mcp)\b'
                         r'|설치|내려받|다운로드|터미널|스크립트|훅|\$\w|--[a-z]|&#|CLAUDE\.md|AGENTS\.md', re.I)
        for p in self.files():
            if not p.endswith(('.png', 'LICENSE.md')):
                self.assertIsNone(bad.search(re.sub(r'https?://[^\s)"]+', '', read(p))), p)

    def test_addresses_only_where_updates_allow(self):
        for p in self.files():
            if not p.endswith(('.png', 'README.md', 'LICENSE.md', 'plugin.json')):
                self.assertNotIn('://', read(p), p)

    def test_privacy_policy_exists(self):
        d = json.loads(read(LITE, '.claude-plugin', 'plugin.json'))
        self.assertTrue(os.path.exists(os.path.join(ROOT, d['privacyPolicyUrl'].split('/blob/main/')[1])))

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
