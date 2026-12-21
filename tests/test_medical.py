import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import verify_medical as review


class ReviewTests(unittest.TestCase):
    def test_link_identity_and_privacy(self):
        link = 'https://www.cdc.gov/doc?symptom=fever&nftoken=x&utm_source=y'
        self.assertEqual(review.clean(link), 'https://www.cdc.gov/doc?symptom=fever')
        self.assertNotEqual(review.norm(link), review.norm('https://www.cdc.gov/doc?symptom=rash'))
        self.assertTrue(review.trusted('publications.aap.org'))
        self.assertFalse(review.trusted('aap.org.example.com'))
        self.assertFalse(review.trusted('fakeaap.org'))

    def test_release_requires_same_batch_and_statement(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            book = [dict(claim_id=str(i), lifecycle='active', statement='abc') for i in range(5)]
            urls = ['https://www.cdc.gov/'+str(i) for i in range(4)] + ['https://example.com/']
            results = {str(i): dict(status='conflict', reason='difference',
                                    statement_sha256=review.digest('abc'),
                                    sources=[dict(url=u, title='title', date='2026')])
                       for i,u in enumerate(urls)}
            results['3']['statement_sha256'] = review.digest('old')
            (root/'one.json').write_text(json.dumps(dict(at='2026-12-21',results=results)))
            event = dict(type='item.completed', item=dict(type='web_search', results=[
                dict(url=urls[0],ref_id='turn1view0'), dict(url=urls[1],ref_id='turn1search0'),
                dict(url=urls[4],ref_id='turn2view0')]))
            (root/'one.events').write_text(json.dumps(event))
            with patch.multiple(review, ROOT=root, OUT=root, cards=lambda: book):
                records = review.summarize()
                self.assertEqual(records['0']['status'], 'conflict')
                self.assertEqual(records['1']['status'], 'partial')
                self.assertEqual(records['2']['status'], 'unresolved')
                self.assertNotIn('3', records)
                self.assertEqual(records['4']['sources'], [])
                with self.assertRaisesRegex(ValueError, 'Incomplete'):
                    review.summarize(True)
