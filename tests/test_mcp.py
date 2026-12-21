"""Exercise the real stdio wire protocol using only temporary fixture data."""
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from scripts.build_db import ROOT, build, digest, read_json, effective_reviews


class MCPTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        for folder in ("scripts", "local", "knowledge/claims/sleep"):
            (self.root / folder).mkdir(parents=True)
        for script in ("server.py", "build_db.py"):
            shutil.copyfile(ROOT / "scripts" / script, self.root / "scripts" / script)
        self.source = self.root / "local/sections.json"
        body = "模拟睡前程序。发热只是测试索引词。"
        section = dict(id="s0", chapter=1, title="睡前程序", text=body, locator="x#y", eligible=True)
        self.source.write_text(json.dumps([section]))
        manifest = dict(source_id="fixture", sha256="revision",
                        entries=[dict(id="s0", locator="x#y", digest=digest(body.encode()))])
        (self.root / "local/manifest.json").write_text(json.dumps(manifest))
        for index in range(3):
            card = read_json(ROOT / "examples/synthetic/parenting-sidecar.json")["claims"][0]
            card.update(claim_id=f"card-{index}", section_id="s0", source_id="fixture",
                        questions=["睡前程序"], statement="测试睡前程序", lifecycle="active",
                        evidence_start=2, evidence_end=6, source_revision="revision", locator="x#y",
                        risk="medical" if index == 1 else "routine", domain="sleep")
            card["review"].update(status="model_checked",
                                  record_id=card["claim_id"] + "@" + digest(card["statement"].encode()))
            if not index:
                card["applicability"]["age"].update(min_months=6, max_months=10, basis="source_explicit")
            self.path = self.root / f"knowledge/claims/sleep/{index}.md"
            self.path.write_text(chr(96)*3 + "claim\n" + json.dumps(card) + "\n" + chr(96)*3 + "\n")
        build(self.root)

    def add_reviews(self):
        local = self.root / "local"
        h = digest("测试睡前程序".encode())
        reviews = {"card-1": dict(status="conflict", statement_sha256=h, reason="合成冲突",
                                  sources=[dict(title="测试", url="https://example.org/guide", date="未标注")]),
                   "card-2": dict(status="unresolved", statement_sha256=h, reason="资料不足", sources=[])}
        (local / "medical.json").write_text(json.dumps(reviews))
        image = b"fixture-image-data"
        sha = digest(image)
        (local / "images/files").mkdir(parents=True)
        (local / "images/files" / (sha + ".jpg")).write_bytes(image)
        item = dict(id="img-0", file="f.jpg", sha256=sha, sections=["s0", "s0"], review="flagged",
                    uncertain=True, text="图片文字", description="模拟识别描述", notes="模糊", kind="text")
        catalog = dict(source_sha256="revision", model="fixture", images=[item])
        (local / "images/index.json").write_text(json.dumps(catalog))
        manifest = read_json(local / "manifest.json")
        manifest["images"] = [dict(file="f.jpg", section="s0", present=True)] * 2
        (local / "manifest.json").write_text(json.dumps(manifest))

    async def test_stdio(self):
        params = StdioServerParameters(command=sys.executable, args=[str(self.root / "scripts/server.py")])
        async with stdio_client(params) as (r, w), ClientSession(r, w) as session:
            await session.initialize()
            tools = await session.list_tools()
            self.assertEqual(len(tools.tools), 10)
            self.assertTrue(all(t.annotations.readOnlyHint for t in tools.tools))

            async def call(name, **params):
                r = await session.call_tool(name, params)
                self.assertFalse(r.isError, r.content)
                return r.structuredContent

            page = await call("search_claims", query="宝宝睡前程序", age_months=12, limit=1)
            c = page["data"]["claims"][0]
            self.assertEqual(c["claim_id"], "card-1")
            self.assertEqual(c["applicability_status"], "uncertain")
            self.assertTrue(c["historical_source_only"])
            self.assertEqual(c["actions"], [])
            self.assertEqual(page["data"]["action_candidates"], [])
            second = await call("search_claims", query="宝宝睡前程序", age_months=12, cursor=page["next_cursor"])
            self.assertEqual(second["data"]["claims"][0]["claim_id"], "card-2")
            invalid = await call("search_claims", query="其他", cursor=page["next_cursor"])
            self.assertEqual(invalid["status"], "cursor_expired")
            self.assertEqual((await call("get_claim", claim_id="card-1"))["status"], "ok")
            self.assertEqual((await call("get_conflicts", claim_id="card-1"))["status"], "ok")
            self.assertEqual((await call("list_topics"))["data"]["topics"][0]["active"], 3)
            self.assertEqual((await call("get_coverage"))["data"]["active_claims"], 3)
            self.assertEqual((await call("search_claims", query="  "))["status"], "bad_argument")
            self.assertEqual((await call("read_evidence", evidence_id="../../etc"))["status"], "not_found")
            evidence = await call("read_evidence", evidence_id=c["evidence_id"])
            self.assertEqual(evidence["data"]["excerpt"], "睡前程序")
            alias = await call("search_evidence", query="孩子发烧怎么办")
            self.assertEqual(alias["data"]["sections"][0]["evidence_id"], "s0")
            self.assertIsNone(c["medical_review"])
            self.assertEqual((await call("search_images"))["status"], "not_found")
            self.add_reviews()
            self.assertEqual((await call("get_claim", claim_id="card-1"))["status"], "not_ready")
            build(self.root)
            medical = await call("get_medical_review", claim_id="card-1")
            evidence = (await call("search_medical_evidence", query="睡前程序"))["data"]["evidence"]
            conflict = next(e for e in evidence if e["status"] == "conflict")
            self.assertIn("勿按", conflict["policy"])
            self.assertNotIn("statement", conflict)
            self.assertNotIn("actions", conflict)
            self.assertIsNone(next(e for e in evidence if e["status"] == "unresolved")["comparison"])
            comparison = medical["data"]["medical_review"]
            self.assertEqual(comparison["status"], "conflict")
            self.assertEqual(comparison["sources"][0]["date"], "未标注")
            self.assertTrue(medical["data"]["historical_source_only"])
            query = await call("search_claims", query="睡前程序", medical_status="conflict")
            self.assertEqual(len(query["data"]["claims"]), 1)
            self.assertEqual(query["data"]["claims"][0]["medical_review"], comparison)
            self.assertEqual(query["data"]["action_candidates"], [])
            self.assertEqual(query["data"]["claims"][0]["image_ids"], ["img-0"])
            self.assertEqual((await call("get_claim", claim_id="card-1"))["data"]["claim"]["medical_review"], comparison)
            self.assertEqual((await call("get_conflicts", claim_id="card-1"))["data"]["medical_review"], comparison)
            self.assertEqual((await call("search_claims", query="睡前程序", medical_status="xyz"))["status"], "bad_argument")
            images = await call("search_images", query="图片文字", section_id="s0")
            self.assertTrue(images["warnings"])
            self.assertEqual(images["data"]["images"][0]["notes"], "模糊")
            self.assertEqual(len(images["data"]["images"][0]["links"]), 1)
            self.assertEqual((await call("search_images", image_id="../../"))["status"], "not_found")
            coverage = (await call("get_coverage"))["data"]
            self.assertEqual(coverage["image_reviews"], {"flagged": 1})
            self.assertEqual(coverage["medical_reviews"], {"conflict": 1, "unresolved": 1})
            published = self.root / "knowledge/medical/reviews.json"
            published.parent.mkdir()
            newer = read_json(self.root / "local/medical.json")
            newer["card-1"]["status"] = "partial"
            published.write_text(json.dumps(newer))
            self.assertEqual((await call("get_coverage"))["status"], "not_ready")
            build(self.root)
            resolved = (await call("get_medical_review", claim_id="card-1"))["data"]
            self.assertEqual(resolved["medical_review"]["status"], "partial")
            self.assertTrue(resolved["historical_source_only"])
            (self.root / "local/revoked.json").write_text('["card-1"]')
            self.assertEqual((await call("get_claim", claim_id="card-1"))["status"], "not_found")
            self.assertEqual((await call("get_medical_review", claim_id="card-1"))["status"], "not_found")
            self.assertEqual((await call("get_coverage"))["data"]["medical_reviews"], {"unresolved": 1})
            self.source.write_text("[]")
            self.assertEqual((await call("get_coverage"))["status"], "evidence_drift")
            self.source.unlink()
            self.assertEqual((await call("get_coverage"))["status"], "source_unavailable")

    def test_reject_stale_comparisons_and_images(self):
        self.add_reviews()
        local = self.root / "local"
        path = local / "medical.json"
        reviews = read_json(path)
        initial = path.read_bytes()
        reviews["card-1"]["statement_sha256"] = "wrong"
        path.write_text(json.dumps(reviews))
        with self.assertRaisesRegex(ValueError, "Invalid medical review"):
            build(self.root)
        path.write_bytes(initial)
        next((local / "images/files").glob("*.jpg")).write_bytes(b"drift")
        with self.assertRaisesRegex(ValueError, "Visual input drift"):
            build(self.root)

    def test_atomic_rebuild(self):
        db = self.root / "generated/parenting.sqlite"
        old = db.read_bytes()
        self.path.write_text(self.path.read_text().replace("x#y", "x#missing"))
        with self.assertRaisesRegex(ValueError, "Evidence mismatch"):
            build(self.root)
        self.assertEqual(old, db.read_bytes())


class LocalBook:
    """Explicit local SDK smoke check. Never processed by unittest discovery."""

    @staticmethod
    async def check(require_claims):
        params = StdioServerParameters(command=sys.executable, args=[str(ROOT / "scripts/server.py")])
        async with stdio_client(params) as (r, w), ClientSession(r, w) as session:
            await session.initialize()
            tools = await session.list_tools()
            print("tools", [t.name for t in tools.tools])

            async def call(name, **params):
                result = await session.call_tool(name, params)
                if result.isError or not result.structuredContent or result.structuredContent["status"] != "ok":
                    raise RuntimeError(f"{name} failed: {result.content}")
                return result.structuredContent["data"]

            coverage = await call("get_coverage", source_id="aap7")
            print("coverage", coverage)
            if coverage["image_reviews"]:
                first = (await call("search_images", limit=1))["images"][0]
                lookup = await call("search_images", section_id=first["sections"][0], image_id=first["id"])
                if lookup["images"][0]["sha256"] != first["sha256"]:
                    raise RuntimeError("Visual evidence locator mismatch")
                print("PASS: image locator and section lookup")
            checks = [("孩子发烧了怎么办", "发热"), ("宝宝睡前总闹怎么办", "睡"),
                      ("什么时候可以添加辅食", "辅食"), ("孩子老是拉肚子", "腹泻"),
                      ("两岁孩子乱发脾气", "发脾气"), ("打疫苗", "疫苗接种"),
                      ("孩子出门坐安全座椅", "安全座椅"), ("宝宝长牙了", "长牙")]
            for q, target in checks:
                hits = (await call("search_evidence", query=q))["sections"]
                if not any(target in h["title"] for h in hits):
                    raise RuntimeError(f"Missing expected topic {target} for {q}")
                item = hits[0]
                trace = await call("read_evidence", evidence_id=item["evidence_id"], offset=item["offset"])
                if not trace["excerpt"].startswith(item["excerpt"]):
                    raise RuntimeError("Search result does not resolve to the displayed evidence")
            print("PASS: 8/8 expected book topics in top 5 and first excerpts resolved")
            if not require_claims:
                return
            if coverage["active_claims"] < 1:
                raise RuntimeError("No active claims")
            print("topics", (await call("list_topics"))["topics"])
            by_id = {s["id"]: s for s in read_json(ROOT / "local/sections.json")}
            from scripts.build_db import cards
            rows = [c for c in cards(ROOT) if c["lifecycle"] == "active"]
            if not rows:
                raise RuntimeError("No active cards on disk")
            if coverage["medical_reviews"]:
                reviews = effective_reviews(ROOT)
                for status in coverage["medical_reviews"]:
                    cid = next(k for k, v in reviews.items() if v["status"] == status)
                    record = await call("get_medical_review", claim_id=cid)
                    card = (await call("get_claim", claim_id=cid))["claim"]
                    if (record["medical_review"] != reviews[cid] or card["medical_review"] != reviews[cid]
                            or card["actions"] or not card["historical_source_only"]):
                        raise RuntimeError(f"External review mismatch for {cid}")
                print("PASS: medical review and historical claim returned together for each status")
                changed = [cid for cid, value in reviews.items() if "previous_status" in value]
                if changed:
                    original = {r["claim_id"]:r["statement"] for r in rows}
                    for cid in changed:
                        rec = await call("get_medical_review", claim_id=cid)
                        if rec["statement"] != original[cid] or rec["medical_review"] != reviews[cid]:
                            raise RuntimeError(f"Correction or book statement mismatch: {cid}")
                    print(f"PASS: {len(changed)} revisions and historical statements checked via stdio")
                if len(reviews) == len(rows):
                    for q, site in [("发烧抽搐", "healthychildren.org"), ("孩子吃东西噎住了", "cpr.heart.org")]:
                        hits = (await call("search_medical_evidence", query=q))["evidence"]
                        if not any(e["status"] == "conflict" and (not changed or e["current_statement"]) and any(site in src["url"] for src in e["sources"])
                                   for e in hits[:3]) or any("statement" in e or "actions" in e for e in hits):
                            raise RuntimeError(f"Missing external evidence or leaked historical instructions for {q}")
                    print("PASS: AAP and AHA conflict retrieval without book instructions")
            samples = rows[::max(1, len(rows)//10)][:10]
            recalled = 0
            for c in samples:
                q = c["questions"][0]
                results = (await call("search_claims", query=q, limit=10))["claims"]
                recalled += any(hit["claim_id"] == c["claim_id"] for hit in results)
                first = results[0]
                details = (await call("get_claim", claim_id=first["claim_id"]))["claim"]
                await call("get_conflicts", claim_id=details["claim_id"])
                evidence = await call("read_evidence", evidence_id=details["evidence_id"])
                s = by_id[details["section_id"]]
                if evidence["excerpt"] != s["text"][details["evidence_start"]:details["evidence_end"]]:
                    raise RuntimeError(f"Evidence mismatch for {first['claim_id']}")
                if details["risk"] != "routine" and not details["historical_source_only"]:
                    raise RuntimeError("Medical record allowed without current review")
            print(f"Known card question lookup hit@10: {recalled}/{len(samples)}. First evidence verified.")


if __name__ == "__main__":
    import argparse
    import asyncio
    parser = argparse.ArgumentParser()
    parser.add_argument("--source-only", action="store_true")
    args = parser.parse_args()
    asyncio.run(LocalBook.check(not args.source_only))
