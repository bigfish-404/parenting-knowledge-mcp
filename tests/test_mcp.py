"""Exercise the real stdio wire protocol using only temporary fixture data."""
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from scripts.build_db import ROOT, build, digest, read_json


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

    async def test_stdio(self):
        params = StdioServerParameters(command=sys.executable, args=[str(self.root / "scripts/server.py")])
        async with stdio_client(params) as (r, w), ClientSession(r, w) as session:
            await session.initialize()
            tools = await session.list_tools()
            self.assertEqual(len(tools.tools), 7)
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
            (self.root / "local/revoked.json").write_text('["card-1"]')
            self.assertEqual((await call("get_claim", claim_id="card-1"))["status"], "not_found")
            self.source.write_text("[]")
            self.assertEqual((await call("get_coverage"))["status"], "evidence_drift")
            self.source.unlink()
            self.assertEqual((await call("get_coverage"))["status"], "source_unavailable")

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
