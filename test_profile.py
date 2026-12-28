"""Check the scanner-to-renderer contract without generating the HTML or card."""
from copy import deepcopy
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

import make

sys.path.insert(0, str(make.SCRIPTS))
import scan
from scan_io import write_json


class ProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.demo = scan.make_data(demo=True)

    def test_demo_is_reproducible(self):
        make.verify_profile(self.demo)
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)/'demo.json'
            write_json(output, self.demo)
            self.assertEqual(output.read_bytes(), (make.ROOT/'demo.json').read_bytes())

    def test_optional_rsi_and_legacy_profile(self):
        legacy = dict(self.demo,gapDays=18,returnTime='2026.08.18 10:10')
        legacy.pop('rsiFeedbackCount')
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)/'profile.json'
            write_json(path,legacy)
            with patch.object(sys,'argv',['make.py','--profile',str(path)]):
                _, args = make.parse()
            data,_ = make.scan_data(args,Path(folder))
            make.verify_profile(data)
            for key in ('gapDays','returnTime','rsiFeedbackCount'):
                self.assertNotIn(key,data)
        make.verify_profile(dict(data,rsiFeedbackCount=0))
        for n in (None,True,0.0,'12',-1,2**53):
            with self.subTest(n=n),self.assertRaisesRegex(ValueError,'RSI'):
                make.verify_profile(dict(data,rsiFeedbackCount=n))

    def test_events_with_rsi_cli(self):
        with tempfile.TemporaryDirectory() as folder:
            stage = Path(folder)
            events,rsi = stage/'messages.json',stage/'feedback.json'
            write_json(events,[dict(user='a',client='desktop',id='new',ts='2026-01-01 08:00:00')])
            write_json(rsi,[dict(user='a',end='2026-12-22',rsiFeedbackCount=12)])
            with patch.object(sys,'argv',['make.py','--events',str(events),'--user','a','--rsi',str(rsi)]):
                _, args = make.parse()
            data,_ = make.scan_data(args,stage)
            make.verify_profile(data)
            self.assertEqual(data['rsiFeedbackCount'],12)
            self.assertEqual(data['total'],1)
            args.out = stage
            args.rsi = stage/'profile.json'
            with self.assertRaises(ValueError):
                make.check_paths(args)

    def test_company_language_optional_and_demo_respects_threshold(self):
        legacy = self.demo.copy()
        words = legacy.pop('companyLanguage')
        make.verify_profile(legacy)
        self.assertEqual(list(self.demo)[-1],'companyLanguage')
        self.assertEqual(set(words),{'people','threshold','topics','phrases'})
        self.assertNotIn('companyLanguage',scan.make_data(demo=True,threshold=words['people']+1))
        for key in ('topics','phrases'):
            only = dict(people=5,threshold=5,topics=[],phrases=[])
            only[key] = [['再短一点',5],['说人话',5]]
            make.verify_profile(dict(legacy,companyLanguage=only))

    def test_company_language_rejects_invalid_data(self):
        words = dict(people=7,threshold=5,topics=[['翻译',7]],phrases=[['再短一点',6]])
        for changes in [
            dict(people=0),dict(people=True),dict(people=self.demo['companySize']+1),
            dict(threshold=0),dict(threshold=8),dict(threshold=True),
            dict(terms=[]),dict(raw='敏感'),dict(topics=[],phrases=[]),
            dict(topics='翻译'),dict(topics=[['项目经理',5]]),dict(topics=[['字',6]]),
            dict(topics=[['字'*11,5]]),dict(topics=[['翻译',5],['翻译',5]]),
            dict(phrases=[['继续',4]]),dict(phrases=[['继续',8]]),dict(phrases=[['继续',5.0]]),
            dict(phrases=[['继续',5],['再短一点',6]]),dict(phrases=[['继续',6],['再短一点',6]]),
            dict(phrases=[['继续',5,'附加信息']]),dict(phrases=[['English',5]]),
            dict(phrases=[['请发给经理',5]]),dict(phrases=[['再'*13,5]]),
            dict(phrases=[[f'给{chr(0x4e00+i)}',5] for i in range(11)]),
        ]:
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                make.verify_profile(dict(self.demo,companyLanguage=dict(words,**changes)))

    def test_legacy_profile_cannot_reuse_minute_count(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'legacy.json'
            out = Path(directory)/'preview'
            old = dict(self.demo, others=36)
            for key in ('windowSeconds', 'firstByPort', 'previousWeb'):
                del old[key]
            write_json(path, old)
            result = subprocess.run([sys.executable, '-B', make.ROOT/'make.py', '--profile', path,
                                     '--out', out], capture_output=True, text=True)
            self.assertNotEqual(result.returncode, 0)
            self.assertIn('重新扫数', result.stderr)
            self.assertFalse(out.exists())

    def test_window_and_port_data(self):
        for key in ('windowSeconds', 'firstByPort', 'previousWeb'):
            with self.subTest(missing=key), self.assertRaisesRegex(ValueError, '重新扫数'):
                p = self.demo.copy()
                del p[key]
                make.verify_profile(p)
        for field, bad in [('windowSeconds', 60), ('windowSeconds', None), ('windowSeconds', 600.0),
                           ('others', -1), ('others', self.demo['companySize']), ('others', True),
                           ('previousWeb', 127), ('firstByPort', {}), ('firstByPort', None)]:
            with self.subTest(field=field, bad=bad), self.assertRaises(ValueError):
                make.verify_profile(dict(self.demo, **{field: bad}))
        for port in ('web', 'desktop', 'lark'):
            for bad in (None, '2026.12.23 00:00', '2026.12.12', '2026.12.12 24:00'):
                with self.subTest(port=port, bad=bad), self.assertRaises(ValueError):
                    ports = dict(self.demo['firstByPort'], **{port: bad})
                    make.verify_profile(dict(self.demo, firstByPort=ports))

    def test_all_record_values_maxima_gaps_and_participants(self):
        for i in range(4):
            for key in ('value', 'max', 'gap', 'participants', 'tiedFirst', 'percent'):
                with self.subTest(i=i, key=key), self.assertRaises(ValueError):
                    p = deepcopy(self.demo)
                    entry = p['records'][i]
                    entry[key] = {'gap': 0, 'tiedFirst': 0, 'percent': 100}.get(key, entry[key]+1)
                    make.verify_profile(p)
            with self.subTest(i=i, key='maxima'), self.assertRaises(ValueError):
                p = deepcopy(self.demo)
                p['maxima'][i] += 1
                make.verify_profile(p)

    def test_missing_or_partial_comparisons(self):
        for field, bad in [('records', None), ('records', self.demo['records'][:-1]),
                           ('records', [None]*4), ('companySize', None),
                           ('maxima', None), ('maxima', self.demo['maxima'][:-1])]:
            with self.subTest(field=field, bad=bad), self.assertRaises(ValueError):
                make.verify_profile(dict(self.demo, **{field: bad}))

    def test_scanner_outputs_with_missing_ports_and_company_thresholds(self):
        rows = [dict(user='a', client='desktop', id='old', ts='2025-12-31 08:00:00'),
                dict(user='a', client='web_coworks', id='new', ts='2026-01-01 08:00:00')]
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/'events.json'
            write_json(path, rows)
            for history in (False, True):
                for threshold in (1, 5):
                    with self.subTest(history=history, threshold=threshold):
                        p = scan.make_data(path, 'a', full_history=history, company=True, threshold=threshold)
                        make.verify_profile(p)
                        self.assertIsNone(p['firstByPort']['lark'])
                        self.assertEqual(p['firstByPort']['desktop'], '2025.12.31 08:00' if history else None)
                        if threshold == 1:
                            self.assertEqual(p['others'], 0)
                            self.assertEqual([r['gap'] for r in p['records']], [0]*4)
                        else:
                            self.assertIsNone(p['records'])
                            self.assertIsNone(p['others'])
