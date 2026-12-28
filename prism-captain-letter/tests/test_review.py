"""从真实扫数命令到盲选成品，每一步重新打开状态文件。"""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


SKILL = Path(__file__).resolve().parents[1]
SCAN = SKILL.parent/'prism-annual-scan'/'scripts'/'scan.py'
CLI = SKILL/'scripts'/'letters.py'


def candidate(key, body):
    return dict(use=[key], letter=body)


NOTES = [
    candidate('phrase1', '这回轮到我给自己提意见了。「再短一点」。\n好，刚把开场白划掉了。'),
    candidate('topic2', '写周报这事，我也试了一回。\n写到下周计划，我填的是，尽量让你少改两遍。'),
    candidate('change', '年初说起表格，下半年又聊到了 Python。\n下回让它俩见个面，看看谁肯替咱们干活。'),
    candidate('weeks', '我沿着日历往下数，连续 14 周都能找到你的消息。\n那一串小勾，刚好够连成一条航线。'),
    candidate('phrase3', '你说「举个例子」。\n比如现在，话少一点，信纸就能多留一块给你画画。'),
    candidate('term1', '说到 Excel，我有个小请求。\n哪回要给工作表起名字，给我留一张，叫船长的账本。'),
]


class BlindReview(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root/'demo.json'
        subprocess.run([sys.executable, '-B', SCAN, '--demo', '--output', self.source],
                       cwd=self.root, capture_output=True, check=True)

    def cmd(self, *args, data=None, ok=True):
        result = subprocess.run([sys.executable, '-B', CLI, '--state', 'work.db', *args],
                                cwd=self.root, input=json.dumps(data), encoding='utf-8', capture_output=True)
        self.assertNotIn('Traceback', result.stderr)
        self.assertEqual(result.returncode == 0, ok, result.stderr or result.stdout)
        if ok:
            return json.loads(result.stdout)

    def prepare(self):
        self.original = self.source.read_bytes()
        self.cmd('prepare', '--profile', self.source)
        self.task, = self.cmd('next')
        self.token = self.task['id']

    def propose(self, candidates, ok=True):
        self.cmd('propose', data=[dict(id=self.token, candidates=candidates)], ok=ok)

    def review(self, candidates):
        self.propose(candidates)
        self.assertEqual(self.cmd('next'), [])
        packet, = self.cmd('review')
        self.assertEqual(self.cmd('review'), [packet])
        self.assertEqual(set(packet), {'id', 'round', 'scope', 'options'})
        self.assertEqual(packet['id'], self.token)
        self.assertEqual(packet['scope'], self.task['scope'])
        options = packet['options']
        self.assertEqual(len({x['choice'] for x in options}), len(candidates))
        self.assertCountEqual([x['letter'] for x in options], [d['letter'] for d in candidates])
        for opt in options:
            self.assertEqual(set(opt), {'choice', 'letter', 'facts'})
            chosen = next(d for d in candidates if d['letter'] == opt['letter'])
            self.assertEqual(opt['facts'], {key:self.task['facts'][key] for key in chosen['use']})
        return packet

    def pick(self, packet, note, highlight, value='personal'):
        option = next(x for x in packet['options'] if x['letter'] == note['letter'])
        return dict(id=self.token, round=packet['round'], choice=option['choice'],
                    highlight=highlight, value=value)

    def finish(self, winner=None):
        self.cmd('finish', '--out', 'final')
        self.assertEqual(self.source.read_bytes(), self.original)
        expected = json.loads(self.original)
        if winner:
            expected['webText']['letter'] = winner['letter']
        self.assertEqual(json.loads((self.root/'final/profile.json').read_bytes()), expected)

    def test_blind_stable_and_only_the_winner_survives(self):
        self.prepare()
        self.cmd('apply', data=[dict(NOTES[0], id=self.token)], ok=False)
        packet = self.review(NOTES[:5])
        # Retrying the same upload must not reshuffle options or reset the round.
        self.propose(NOTES[:5])
        self.propose(NOTES[:3], ok=False)
        self.assertEqual(self.cmd('review'), [packet])
        self.cmd('finish', '--out', 'final', ok=False)
        self.assertFalse((self.root/'final').exists())
        pick = self.pick(packet, NOTES[0], '刚把开场白划掉了')
        self.cmd('decide', data=[pick])
        self.cmd('decide', data=[pick])
        self.cmd('decide', data=[self.pick(packet, NOTES[1], '写周报这事')], ok=False)
        self.assertEqual(self.cmd('review'), [])
        self.assertEqual(self.cmd('next'), [])
        self.finish(NOTES[0])

    def test_each_proposal_checked_before_starting_review(self):
        self.prepare()
        second_change = candidate('change', '年初在聊表格，下半年又添了 Python。\n我也想要一张自动更新的海图。')
        similar = candidate('phrase1', NOTES[0]['letter'].replace('划掉了','删掉了'))
        cases = [NOTES[:2], NOTES, NOTES[:2]+[NOTES[0]], NOTES[:2]+[similar], NOTES[:3]+[second_change],
                 NOTES[:2]+[dict(NOTES[3], use=['missing'])],
                 NOTES[:2]+[dict(NOTES[3], letter=NOTES[3]['letter'].replace('14 周', '88 周'))],
                 NOTES[:2]+[dict(NOTES[3], author='写手甲')]]
        for bad in cases:
            with self.subTest(count=len(bad)):
                self.propose(bad, ok=False)
        self.assertEqual(self.cmd('review'), [])
        self.assertEqual(self.cmd('next'), [self.task])
        self.review(NOTES[:4])

    def test_decision_requires_a_real_detail_from_the_selected_letter(self):
        self.prepare()
        packet = self.review(NOTES[:3])
        pick = self.pick(packet, NOTES[1], '写到下周计划', value='useful')
        for change in [dict(id='unknown'), dict(choice='not-an-option'), dict(value='best'),
                       dict(highlight='计划'), dict(highlight='刚把开场白划掉了'),
                       dict(highlight='写周报下周计划'), dict(highlight=NOTES[1]['letter']),
                       dict(skip=True), dict(revise='tone'), dict(letter='私自改写')]:
            self.cmd('decide', data=[dict(pick, **change)], ok=False)
        self.assertEqual(self.cmd('review'), [packet])
        self.cmd('decide', data=[pick])
        self.finish(NOTES[1])

    def test_revision_retires_round_and_old_choices(self):
        self.prepare()
        first = self.review(NOTES[:3])
        request = dict(id=self.token, round=first['round'], revise='tone')
        self.cmd('decide', data=[dict(request, revise='任意文本')], ok=False)
        self.cmd('decide', data=[request])
        self.assertEqual(self.cmd('review'), [])
        rewrite, = self.cmd('next')
        self.assertEqual(rewrite['id'], self.token)
        self.assertEqual(rewrite['revise'], 'tone')
        self.assertNotIn('options', rewrite)
        second = self.review(NOTES[3:])
        self.assertNotEqual(first['round'], second['round'])
        pick = self.pick(second, NOTES[3], '刚好够连成一条航线', value='warm')
        self.cmd('decide', data=[dict(pick, round=first['round'])], ok=False)
        self.cmd('decide', data=[dict(pick, choice=first['options'][0]['choice'])], ok=False)
        self.cmd('decide', data=[pick])
        self.finish(NOTES[3])

    def test_skip_keeps_original(self):
        self.prepare()
        packet = self.review(NOTES[:3])
        self.cmd('decide', data=[dict(id=self.token, round=packet['round'], skip=True)])
        self.finish()

    def test_only_one_candidate_can_use_a_comparison(self):
        profile = json.loads(self.source.read_bytes())
        profile['webText'].update(
            trendBase=[6,26,21,44,20,17,10,23,107,80,80,29],
            topicTrends=[dict(label='整理表格', monthly=[6,20,16]+[0]*9, direction='quiet')],
            phraseTrends=[dict(label='再短一点', monthly=[3,4]+[0]*10, direction='quiet')])
        self.source.write_text(json.dumps(profile), encoding='utf-8')
        self.prepare()
        a = candidate('trendTopic', '年初咱们聊过整理表格，到了年底没再聊过。\n我把尺子收起来，桌上腾了个地方放茶杯。')
        b = candidate('trendPhrase', '年初你常说「再短一点」，年底那几页没再见过这句话。\n我也没打算把信写得太长。')
        self.propose([a, b, NOTES[3]], ok=False)
        self.propose([a, NOTES[2], NOTES[3]], ok=False)
        packet = self.review([b, NOTES[1], NOTES[3]])
        self.cmd('decide', data=[self.pick(packet, NOTES[1], '写到下周计划')])
        self.finish(NOTES[1])


if __name__ == '__main__':
    unittest.main()
