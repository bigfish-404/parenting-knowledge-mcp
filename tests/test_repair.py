"""Rehearse a repair and an unresolved edit with isolated synthetic data."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import repair
from scripts.render import TITLE, atomic, build_item, dump, render, sha


class RepairTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        local = root / 'local'
        self.local = local
        work = local / 'repairs'
        self.work = work
        self.patch = patch.multiple(repair, ROOT=root, LOCAL=local, WORK=work, BASE=work / 'backup')
        self.patch.start()
        self.addCleanup(self.patch.stop)
        (root / (TITLE + '.epub')).write_text('fixture')
        entry = dict(id='section', title='合成案例', locator='test#id', chapter=1)
        text = '蓝色书放在左边，绿色书放在中间，白色书放在右边。'
        section = dict(**entry, text=text, eligible=True)
        atomic(local / 'manifest.json', dump(dict(source_id='aap7', sha256=sha('fixture'),
            entries=[dict(**entry, digest=sha(text), status='pending')])))
        atomic(local / 'sections.json', dump([section]))
        rows = [['section', c + '色书放在', 'daily_care', c + '书在哪？', c + '书靠左。', None, None, 'routine']
                for c in '蓝绿白']
        atomic(local / 'drafts/b000.jsonl', ''.join(dump_line(r) for r in rows))
        cards = [build_item(r, section, 1, sha('fixture'), {})[-1] for r in rows]
        self.old = {cards[0]['claim_id']: cards[0]['sha256']}
        for name, value in [('reviewed', self.old), ('recommendations', {}), ('coverage', {}),
                            ('rejected', {c['claim_id']:'位置错误' for c in cards[1:]})]:
            atomic(local / f'{name}.json', dump(value))
        render(root)
        repair.backup()
        self.decisions = {
            cards[1]['claim_id']: dict(fix=[0, '绿书在哪？', '绿书在中间。', None, None, 'routine',
                                          '绿色书放在中间', '保留方位'], audit=['fact','位置吻合'],
                                      edit_run=sha('edit'), audit_run=sha('check')),
            cards[2]['claim_id']: dict(fix=[1, '无充分证据'], audit=['reject','待查'],
                                      edit_run=sha('edit'), audit_run=None)}
        for key, values in [('edit', [x['fix'] for x in self.decisions.values()]),
                            ('check', [[0, 'fact', '位置吻合']])]:
            atomic(work / (sha(key)+'.json'), dump(dict(model=repair.MODEL, input=sha(key), rows=values)))
        atomic(work / 'decisions.json', dump(self.decisions))

    def test_replay_preserves_accepted_and_quarantines_unresolved(self):
        for _ in range(2):
            repair.materialize()
            active = repair.load(self.local / 'reviewed.json')
            self.assertTrue(self.old.items() <= active.items())
            self.assertEqual(len(active), 2)
            self.assertEqual(len(repair.load(self.local / 'rejected.json')), 1)
            self.assertEqual(len(repair.load(self.work / 'dispositions.json')), 2)

    def test_missing_review_cannot_promote(self):
        next(iter(self.decisions.values()))['audit_run'] = None
        atomic(self.work / 'decisions.json', dump(self.decisions))
        with self.assertRaisesRegex(ValueError, 'missing successful audit'):
            repair.materialize()
        self.assertEqual(repair.load(self.local / 'reviewed.json'), self.old)

    def test_missing_disposition_cannot_publish(self):
        self.decisions.popitem()
        atomic(self.work / 'decisions.json', dump(self.decisions))
        with self.assertRaisesRegex(ValueError, 'every rejection'):
            repair.materialize()


def dump_line(row):
    return json.dumps(row, ensure_ascii=False) + '\n'
