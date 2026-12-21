"""Check the published data without access to the EPUB or private logs."""
import unittest
from urllib.parse import urlsplit

from scripts.build_db import ROOT, cards, medical_record, read_json
from scripts.verify_medical import trusted, norm, clean


class ReleaseTests(unittest.TestCase):
    def test_review_coverage_and_links(self):
        records = read_json(ROOT / 'knowledge/medical/reviews.json')
        active = {c['claim_id']: c for c in cards(ROOT) if c['lifecycle'] == 'active'}
        self.assertEqual(set(records), set(active))
        for card in active.values():
            review = medical_record(card, records)
            links = review['sources']
            if review['status'] in ('consistent', 'conflict'):
                self.assertTrue(any(s['evidence_access'] == 'opened' for s in links))
            for source in links:
                url = source['url']
                self.assertEqual(urlsplit(url).scheme, 'https')
                self.assertIsNone(urlsplit(url).username)
                self.assertTrue(trusted(norm(url)[0]))
                self.assertEqual(clean(url), url)
        repairs = read_json(ROOT / 'knowledge/reviews/repairs.json')
        self.assertEqual(len({r['original_id'] for r in repairs}), 155)
        self.assertEqual(len({r['result_id'] for r in repairs}), 155)
        for row in repairs:
            self.assertEqual(active[row['result_id']]['section_id'], row['section_id'])

    def test_image_ledger_contains_only_metadata(self):
        ledger = read_json(ROOT / 'knowledge/reviews/images.json')
        self.assertEqual(len({r['id'] for r in ledger}), 263)
        self.assertEqual(sum(len(r['sections']) for r in ledger), 264)
        for row in ledger:
            self.assertEqual(set(row), {'id','file','sha256','sections','review','kind','uncertain'})
