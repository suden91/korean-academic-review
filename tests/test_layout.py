import glob, json, os, re, subprocess, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLUGINS = os.path.join(ROOT, 'plugins')


class Skills(unittest.TestCase):
    def test_copies_and_zips_are_current(self):
        r = subprocess.run([sys.executable, '-B', os.path.join(ROOT, 'tools/build.py'), '--check'], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_frontmatter_and_referenced_files(self):
        dirs = glob.glob(os.path.join(PLUGINS, '*/skills/*'))
        self.assertEqual(len(dirs), 3)
        for d in dirs:
            name = os.path.basename(d)
            with open(os.path.join(d, 'SKILL.md'), encoding='utf-8') as f:
                s = f.read()
            m = re.match(r'---\nname: (.+)\ndescription: (.+)\n---\n', s)
            self.assertEqual(m.group(1), name)
            self.assertLessEqual(len(m.group(2)), 1024)
            self.assertNotRegex(m.group(2), '[<>]')
            for p in re.findall(r'(?:scripts|references)/[\w.]+\.(?:py|md)', s):
                self.assertTrue(os.path.exists(os.path.join(d, p)), f'{name}: {p}')

    def test_marketplace_lists_every_plugin(self):
        with open(os.path.join(ROOT, '.claude-plugin/marketplace.json'), encoding='utf-8') as f:
            listed = {p['name']: p['source'] for p in json.load(f)['plugins']}
        self.assertEqual(sorted(listed), sorted(os.listdir(PLUGINS)))
        for name, src in listed.items():
            with open(os.path.join(ROOT, src, '.claude-plugin/plugin.json'), encoding='utf-8') as f:
                self.assertEqual(json.load(f)['name'], name)


if __name__ == '__main__':
    unittest.main()
