"""All inputs here are synthetic. The private book is not a CI dependency."""
import json
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

from scripts.ingest import ingest, read, resolve


class IngestTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.path = self.root / 'book.epub'
        self.write_book()

    def write_book(self, anchor='sub', text='示例'):
        with ZipFile(self.path, 'w') as archive:
            archive.writestr('META-INF/container.xml', '<container><rootfile full-path="OPS/book.opf"/></container>')
            archive.writestr('OPS/book.opf', '''<package>
                <metadata><title>测试</title></metadata>
                <manifest><item id="toc" href="toc.ncx"/><item id="a" href="text/a.xhtml"/></manifest>
                <spine toc="toc"><itemref idref="a"/></spine></package>''')
            archive.writestr('OPS/toc.ncx', '''<ncx><navMap>
                <navPoint><navLabel><text>第1章 测试</text></navLabel><content src="text/a.xhtml"/>
                <navPoint><navLabel><text>分节</text></navLabel><content src="text/a.xhtml#sub"/>
                </navPoint></navPoint></navMap></ncx>''')
            archive.writestr('OPS/text/a.xhtml', f'''<html><body>
                <p>第1章 测试</p><p>前言<a href="#sub">链接</a></p>
                <p id="{anchor}">分节</p><blockquote>{text}<b>正文</b></blockquote>
                <table><tr><td>甲</td><td>乙</td></tr></table><p><img src="../missing.png"/></p>
                </body></html>''')

    def test_nested_sections_and_unlisted_paragraphs(self):
        sections, manifest = read(self.path)
        self.assertEqual(len(sections), 2)
        self.assertEqual(sections[1]['title'], '第1章 测试 / 分节')
        self.assertIn('前言链接', sections[0]['text'])
        self.assertIn('示例正文', sections[1]['text'])
        self.assertEqual(manifest['unresolved_links'], [])
        self.assertFalse(manifest['images'][0]['present'])
        self.assertEqual(manifest['tables'][0]['rows'], [['甲', '乙']])

    def test_missing_anchor_blocks_publish(self):
        output = self.root / 'local'
        ingest(self.path, output)
        before = (output/'manifest.json').read_bytes()
        self.write_book(anchor='other')
        with self.assertRaisesRegex(ValueError, 'Unresolved NCX'):
            ingest(self.path, output)
        self.assertEqual((output/'manifest.json').read_bytes(), before)

    def test_repeated_import_and_changed_source(self):
        output = self.root / 'local'
        ingest(self.path, output)
        before = (output/'sections.json').read_bytes()
        manifest = json.loads((output/'manifest.json').read_text())
        ingest(self.path, output)
        self.assertEqual(before, (output/'sections.json').read_bytes())
        self.write_book(text='改动')
        changed, meta = read(self.path)
        self.assertNotEqual(manifest['sha256'], meta['sha256'])
        self.assertEqual(changed[1]['id'], manifest['entries'][1]['id'])
        self.assertNotEqual(meta['entries'][1]['digest'], manifest['entries'][1]['digest'])

    def test_archive_paths(self):
        for path in ('../../secret', '%2E%2E/%2E%2E/secret', '/tmp/file', 'https://test', 'file:///etc'):
            with self.subTest(path=path), self.assertRaises(ValueError):
                resolve('OPS/content.opf', path)
