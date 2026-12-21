"""Public release invariants for medical revisions; no EPUB or remote access needed."""
import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from scripts.build_db import ROOT, REVISION_PATH, effective_reviews, read_json, medical_record
from scripts.medical import cards
from scripts.publish_revisions import accepted
from scripts.revise import parse_answer
from scripts.verify_medical import clean


class RevisionTests(unittest.TestCase):
    def test_exact_cohort_and_clinical_evidence(self):
        prior = read_json(ROOT/'knowledge/medical/reviews.json')
        changed = read_json(ROOT/REVISION_PATH)
        self.assertEqual(Counter(item['previous_status'] for item in changed.values()),
                         {'conflict':138, 'unresolved':160})
        active = effective_reviews(ROOT)
        book = {c['claim_id']:c for c in cards()}
        self.assertEqual(set(active), set(prior))
        for cid,old in prior.items():
            expected = changed.get(cid, old)
            if expected.get('current_statement'):
                expected = dict(expected, difference=expected['reason'], reason=expected['current_statement'])
            self.assertEqual(active[cid], expected)
            if cid not in changed:
                continue
            record = medical_record(book[cid], active)
            self.assertEqual(record['previous_status'],old['status'])
            if old['status']=='conflict':
                self.assertTrue(record['current_statement'])
            for s in record['sources']:
                self.assertTrue(accepted(s['url']))
                self.assertEqual(clean(s['url']),s['url'])
                self.assertEqual(s['evidence_access'],'opened')
        self.assertEqual(sum(book[k]['risk']=='urgent' for k in changed),22)

    def test_refuse_stale_or_incomplete(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            dest=root/REVISION_PATH
            dest.parent.mkdir(parents=True)
            original=read_json(ROOT/REVISION_PATH)
            cid=next(k for k,r in original.items() if r['previous_status']=='conflict')
            old=read_json(ROOT/'knowledge/medical/reviews.json')[cid]
            (dest.parent/'reviews.json').write_text(json.dumps({cid:old}))
            for changes in [None, {'current_statement':None}, {'statement_sha256':'changed'},
                            {'previous_status':'unresolved'}, {'status':'unresolved','current_statement':None}]:
                dest.write_text(json.dumps({} if changes is None else {cid:{**original[cid],**changes}}))
                with self.assertRaises(ValueError):
                    effective_reviews(root)

    def test_trailing_bracket_only(self):
        self.assertEqual(parse_answer('{"rows":[[1,[2]]}'),{'rows':[[1,[2]]]})
        with self.assertRaises(ValueError):
            parse_answer('{"rows":[[1 xxx]]}')
