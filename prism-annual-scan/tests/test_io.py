"""Regression checks for personal output isolation and strict JSON."""
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import unittest

SCRIPTS = Path(__file__).resolve().parents[1]/'scripts'
sys.path.insert(0, str(SCRIPTS))
from annual_stats import read
from scan_io import parse_json, read_json, reject_aliases, write_json
from text_scan import read_rows


class ScanIO(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def cli(self, name, *args):
        return subprocess.run([sys.executable, '-B', SCRIPTS/name, *args],
                              cwd=self.root, capture_output=True)

    def test_json_is_strict_for_both_rows_and_objects(self):
        source = self.root/'test.json'
        for content in ('{"topics":{"test":1,"test":2}}', '{"field":NaN}', '[Infinity]',
                        '[-Infinity]', '{"field":1e9999}'):
            with self.subTest(content=content):
                source.write_text(content, encoding='utf-8-sig')
                for reader in (read, read_json, lambda p:list(read_rows(p))):
                    with self.assertRaises(ValueError):
                        reader(source)
                with self.assertRaises(ValueError):
                    parse_json(content)
        source.write_text('{"name":"测试","x":1.25}', encoding='utf-8-sig')
        self.assertEqual(read_json(source), {'name': '测试', 'x': 1.25})

    def test_publish_is_atomic_and_private(self):
        target = self.root/'out'/'one'/'profile.json'
        write_json(target, {'v': 1})
        if os.name == 'posix':
            for folder in (target.parent, target.parent.parent):
                self.assertEqual(stat.S_IMODE(folder.stat().st_mode), 0o700)
            target.chmod(0o644)
        write_json(target, {'v': 2})
        if os.name == 'posix':
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)
        with self.assertRaises(ValueError):
            write_json(target, {'v': float('nan')})
        self.assertEqual(read_json(target), {'v': 2})
        self.assertEqual(list(target.parent.iterdir()), [target])

    def test_conflicts_before_writes(self):
        target = self.root/'out.json'
        for left, right in (([target], [target]), ([], [target, target]),
                            ([], [target, target/'inner.json']), ([], [self.root])):
            with self.assertRaises(ValueError):
                reject_aliases(left, right)
        self.assertFalse(target.exists())

    @unittest.skipUnless(os.name == 'posix', 'Requires POSIX links')
    def test_input_aliases_and_output_symlinks(self):
        source = self.root/'input.json'
        source.write_bytes((SCRIPTS/'fixtures/web.json').read_bytes())
        before = source.read_bytes()
        alias = self.root/'alias'
        os.link(source, alias)
        with self.assertRaises(ValueError):
            reject_aliases([], [source, alias])
        for cli, switch in (('text_scan.py','--input'), ('scan.py','--events')):
            self.assertNotEqual(self.cli(cli, switch, source, '--user', 'demo',
                                         '--output', alias).returncode, 0)
            self.assertEqual(source.read_bytes(), before)
        link = self.root/'symlink'
        link.symlink_to(self.root/'absent')
        with self.assertRaises(ValueError):
            write_json(link, {})
        self.assertFalse((self.root/'absent').exists())

    @unittest.skipUnless(os.name == 'posix', 'Requires POSIX permissions')
    def test_cli_private_outputs(self):
        dest = self.root/'work'/'demo'
        extra, queue, profile = [dest/name for name in ('extra.json','queue.json','profile.json')]
        web = SCRIPTS/'fixtures/web.json'
        events = SCRIPTS/'fixtures/events.json'
        first = self.cli('text_scan.py','--input',web,'--user','demo',
                         '--output',extra,'--review-out',queue)
        self.assertEqual(first.returncode, 0, first.stderr)
        second = self.cli('scan.py','--events',events,'--user','demo',
                          '--extra',extra,'--output',profile)
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertEqual(stat.S_IMODE(dest.stat().st_mode), 0o700)
        for target in (extra, queue, profile):
            self.assertEqual(stat.S_IMODE(target.stat().st_mode), 0o600)


if __name__ == '__main__':
    unittest.main()
