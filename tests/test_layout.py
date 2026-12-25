import os, re, subprocess, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILLS = os.path.join(ROOT, 'plugins/korean-academic-review/skills')


class Skills(unittest.TestCase):
    def test_copies_and_zips_are_current(self):
        r = subprocess.run([sys.executable, '-B', os.path.join(ROOT, 'tools/build.py'), '--check'], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_frontmatter_and_referenced_files(self):
        for name in os.listdir(SKILLS):
            d = os.path.join(SKILLS, name)
            with open(os.path.join(d, 'SKILL.md'), encoding='utf-8') as f:
                s = f.read()
            m = re.match(r'---\nname: (.+)\ndescription: (.+)\n---\n', s)
            self.assertEqual(m.group(1), name)
            self.assertLessEqual(len(m.group(2)), 1024)
            self.assertNotRegex(m.group(2), '[<>]')
            for p in re.findall(r'(?:scripts|references)/[\w.]+\.(?:py|md)', s):
                self.assertTrue(os.path.exists(os.path.join(d, p)), f'{name}: {p}')


if __name__ == '__main__':
    unittest.main()
