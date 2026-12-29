"""디렉터리판(directory/)이 받아 주는 파일만 담고, 전체판의 규칙과 어긋나지 않는지 본다"""
import json, os, re, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KO, EN = (os.path.join(ROOT, 'directory', n) for n in ('water-degree', 'water-degree-global'))
REF = os.path.join(KO, 'skills', 'water-degree', 'references')
FULL = os.path.join(ROOT, 'plugins', 'korean-academic-review', 'skills', 'korean-academic-review', 'references')


def read(*p):
    with open(os.path.join(*p), encoding='utf-8') as f:
        return f.read()


class Directory(unittest.TestCase):
    def files(self, *roots):
        return [os.path.join(d, f) for r in roots or (KO, EN) for d, _, fs in os.walk(r) for f in fs]

    def test_only_accepted_files(self):
        for root in (KO, EN):
            size = 0
            for p in self.files(root):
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

    def test_no_new_address(self):
        # 게시된 판에 없던 주소가 생기면 업데이트가 자동으로 거절된다. 검사는 .md 파일 이름도 주소로 읽는다.
        # 폴더를 붙인 `references/review.md`만 있던 판에 `review.md`라고 쓰면 새 주소다. 그래서 앞의 폴더까지 그대로 견준다
        rx = re.compile(r"""(?:https?://)?[A-Za-z0-9/_-]*[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}(?:/[^\s)"'<>`]*)?""")
        with open(os.path.join(ROOT, 'tests', 'live_addresses.json'), encoding='utf-8') as f:
            live = json.load(f)
        for root in (KO, EN):
            now = {m for p in self.files(root) if not p.endswith('.png') for m in rx.findall(read(p))}
            self.assertEqual(now - set(live[os.path.basename(root)]), set())

    def test_privacy_policy_exists(self):
        for root in (KO, EN):
            d = json.loads(read(root, '.claude-plugin', 'plugin.json'))
            for k in ('privacyPolicyUrl', 'documentationUrl'):
                self.assertTrue(os.path.exists(os.path.join(ROOT, d[k].split('/blob/main/')[1])), k)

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
        for root in (KO, EN):
            name = os.path.basename(root)
            skill = os.path.join(root, 'skills', name)
            for link in re.findall(r'\]\((?!https?:|#)([^)]+)\)', read(root, 'README.md')):
                self.assertTrue(os.path.exists(os.path.join(root, link)), link)
            for f in ['SKILL.md'] + [os.path.join('references', n) for n in os.listdir(os.path.join(skill, 'references'))]:
                for n in set(re.findall(r'`(?:references/)?([a-z]+\.md)`', read(skill, f))):
                    self.assertTrue(os.path.exists(os.path.join(skill, 'references', n)), (f, n))
            self.assertEqual(json.loads(read(root, '.claude-plugin', 'plugin.json'))['name'], name)
            self.assertIn(f'name: {name}\n', read(skill, 'SKILL.md'))

    def test_english_rules_exist_in_the_full_version(self):
        full = os.path.join(ROOT, 'plugins', 'bilingual-paper-writing', 'skills', 'bilingual-paper-writing', 'references')
        known = set(re.findall(r'E-[A-Z]?\d+', read(full, 'english.md') + read(full, 'english-review.md')))
        for p in self.files(EN):
            if p.endswith('.md'):
                self.assertLessEqual(set(re.findall(r'\bE-[A-Z]?\d+', read(p))), known, p)


if __name__ == '__main__':
    unittest.main()
