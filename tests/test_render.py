import json
import tempfile
import unittest
from pathlib import Path

from scripts.render import TITLE, dump, render, sha


class RenderTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = root = Path(tmp.name)
        self.local = local = root / "local"
        (local / "drafts").mkdir(parents=True)
        (root / (TITLE + ".epub")).write_text("fixture")
        entry = dict(id="s01", title="合成用例", locator="abc#loc", chapter=1)
        text = "故事里的书架上只摆着图画书，旁边有个玩具箱。"
        (local / "manifest.json").write_text(dump(dict(
            source_id="aap7", sha256=sha("fixture"),
            entries=[dict(**entry, digest=sha(text), status="pending")])))
        (local / "sections.json").write_text(dump([dict(**entry, text=text, eligible=True)]))
        self.row = ["s01", "书架上只摆着图画书", "daily_care", "书架上放了什么？",
                    "故事里，书架上的书都是图画书。", None, None, "routine"]
        self.save()

    def save(self):
        (self.local / "drafts/one.jsonl").write_text(json.dumps(self.row) + "\n")

    def test_review_and_invalidation(self):
        self.assertEqual(render(self.root)["active"], 0)
        queue = json.loads((self.local / "review_queue.jsonl").read_text())
        (self.local / "reviewed.json").write_text(dump({queue["claim_id"]: queue["sha256"]}))
        self.assertEqual(render(self.root)["active"], 1)
        path, = (self.root / "knowledge/claims").rglob("*.md")
        self.assertNotIn(self.row[1], path.read_text())
        self.row[4] += "玩具箱在附近。"
        self.save()
        self.assertEqual(render(self.root)["active"], 0)
        self.row[4] = queue["statement"]
        self.row[5] = 10
        self.save()
        self.assertEqual(render(self.root)["active"], 0)
        self.assertFalse(path.exists())

    def test_quote_must_exist_in_its_section(self):
        self.row[1] = "另一段落"
        self.save()
        with self.assertRaisesRegex(ValueError, "excerpt not found"):
            render(self.root)
        self.assertFalse((self.root / "knowledge").exists())

    def test_source_drift(self):
        (self.root / (TITLE + ".epub")).write_text("other")
        with self.assertRaisesRegex(ValueError, "version mismatch"):
            render(self.root)

    def test_manual_card_not_overwritten(self):
        render(self.root)
        card, = (self.root / "knowledge/claims").rglob("*.md")
        card.write_text("manual correction")
        with self.assertRaisesRegex(ValueError, "manual edit"):
            render(self.root)
        self.assertEqual(card.read_text(), "manual correction")
