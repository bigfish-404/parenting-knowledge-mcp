"""Vision artifact tests use synthetic bytes and model responses only."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from scripts import images


class VisionTests(unittest.TestCase):
    def test_exact_source_and_duplicate_occurrences(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root/'local').mkdir()
            book = root/'book.epub'
            with ZipFile(book,'w') as z:
                z.writestr('images/art.jpg',b'synthetic artifact')
            manifest = {'sha256':images.sha(book.read_bytes()),
                        'images':[{'file':'images/art.jpg','section':s} for s in ('a','a','b')]}
            (root/'local/manifest.json').write_text(json.dumps(manifest))
            rev, rows = images.prepare(root)
            self.assertEqual(rev,manifest['sha256'])
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]['sections'],['a','a','b'])
            self.assertEqual((root/'local/images/files'/(rows[0]['sha256']+'.jpg')).read_bytes(),b'synthetic artifact')
            book.write_bytes(b'different')
            with self.assertRaisesRegex(ValueError,'revision'):
                images.prepare(root)

    def test_no_dropped_or_reordered_results(self):
        for rows in ([], [[2,True,''],[1,True,'']], [[1,True,''],[1,True,'']]):
            with self.assertRaises(ValueError):
                images.validate(rows,2,True)

    def test_flag_needs_reason_and_is_not_treated_as_verified(self):
        with self.assertRaises(ValueError):
            images.validate([[1,False,'']],1,True)
        with self.assertRaises(ValueError):
            images.validate([[1,'chart','图例','',True,'']],1,False)
        results = [[[1,'table','表格','数值',False,'']],[[1,False,'数字模糊']]]
        with patch.object(images,'call',side_effect=results):
            row, = images.run([{'file':'fixture'}])
        self.assertTrue(row['uncertain'])
        self.assertEqual(row['review'],'flagged')
        self.assertIn('数字模糊',row['notes'])

    def test_offline_cache_must_match_content(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(images,'OUT',Path(directory)):
            with self.assertRaisesRegex(ValueError,'Missing vision job'):
                images.call([{'sha256':'fixture'}],offline=True)
