"""Build one private, atomic SQLite snapshot. No model calls or network access."""
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import tempfile
import unicodedata
from contextlib import closing

ROOT = Path(__file__).resolve().parents[1]
DB = Path("generated/parenting.sqlite")
FENCE = re.compile(r"^" + chr(96)*3 + r"claim[ \t]*\n(.*?)^" + chr(96)*3 + r"\s*$", re.M | re.S)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def tokens(text):
    text = unicodedata.normalize("NFKC", text).lower()
    for word in re.findall(r"[\u3400-\u9fff]+|[a-z0-9]+", text):
        if len(word) < 2 or word.isascii():
            yield word
        else:
            yield from (word[i:i + 2] for i in range(len(word) - 1))


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def release_basis(root):
    """Detect a newer import or rendered card set even while the old database exists."""
    state = {}
    for name in ("manifest.json", "render-manifest.json", "reviewed.json"):
        path = root / "local" / name
        state[name] = digest(path.read_bytes()) if path.is_file() else None
    return state


def cards(root):
    ledger = root / "local/render-manifest.json"
    expected = read_json(ledger)["files"] if ledger.exists() else None
    found = set()
    for path in sorted((root / "knowledge/claims").rglob("*.md")):
        if path.resolve() != path:
            raise ValueError(f"Unsafe card path {path}")
        rel = str(path.relative_to(root))
        found.add(rel)
        raw = path.read_bytes()
        if expected is not None and expected.get(rel) != digest(raw):
            raise ValueError(f"Unreviewed change in {rel}")
        blocks = FENCE.findall(raw.decode())
        if len(blocks) != 1:
            raise ValueError(f"Expected one claim block in {path}")
        yield json.loads(blocks[0])
    if expected is not None and found != expected.keys():
        raise ValueError("Missing cards listed in render manifest")


def build(root=ROOT):
    root = root.resolve()
    target = root / DB
    target.parent.mkdir(parents=True, exist_ok=True)
    sections_path = root / "local/sections.json"
    basis = release_basis(root)
    manifest = read_json(root / "local/manifest.json")
    raw = sections_path.read_bytes()
    sections = json.loads(raw)
    section_by_id = {s["id"]: s for s in sections}
    if len(section_by_id) != len(sections):
        raise ValueError("Duplicate section IDs")
    entries = {e["id"]: e for e in manifest["entries"]}
    if entries.keys() != section_by_id.keys():
        raise ValueError("Incomplete sections")
    for sid, s in section_by_id.items():
        if entries[sid]["digest"] != digest(s["text"].encode()) or entries[sid]["locator"] != s["locator"]:
            raise ValueError(f"Section drift {sid}")
    sha = hashlib.sha256(Path(__file__).read_bytes())
    sha.update(raw)
    sha.update(json.dumps(manifest, sort_keys=True).encode())
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as f:
        tmp = Path(f.name)
    try:
        with closing(sqlite3.connect(tmp)) as con, con:
            con.executescript("""
                CREATE TABLE meta(payload TEXT NOT NULL);
                CREATE TABLE sections(id TEXT PRIMARY KEY, chapter INTEGER, title TEXT, locator TEXT,
                                      eligible INTEGER, body TEXT);
                CREATE TABLE claims(id TEXT PRIMARY KEY, sid TEXT, domain TEXT, payload TEXT);
                CREATE VIRTUAL TABLE evidence_fts USING fts5(title,body,content='');
                CREATE VIRTUAL TABLE claim_fts USING fts5(questions,statement,context,content='');
            """)
            for i, s in enumerate(sections, 1):
                con.execute("INSERT INTO sections VALUES(?,?,?,?,?,?)",
                            tuple(s[k] for k in ("id", "chapter", "title", "locator", "eligible", "text")))
                if s["eligible"] and s["text"].strip():
                    con.execute("INSERT INTO evidence_fts(rowid,title,body) VALUES(?,?,?)",
                                (i, " ".join(tokens(s["title"])), " ".join(tokens(s["text"]))))
            count = 0
            drafted = set()
            for c in cards(root):
                drafted.add(c["section_id"])
                if c["lifecycle"] != "active":
                    continue
                if c.get("synthetic") or c["review"]["status"] == "unreviewed" or not c["review"]["record_id"]:
                    raise ValueError(f"Unreleased claim {c['claim_id']}")
                if c["review"]["record_id"] != c["claim_id"] + "@" + digest(c["statement"].encode()):
                    raise ValueError(f"Stale review {c['claim_id']}")
                s = section_by_id[c["section_id"]]
                left, right = c["evidence_start"], c["evidence_end"]
                if not (s["eligible"] and c["locator"] == s["locator"]
                        and c["source_revision"] == manifest["sha256"]
                        and c["source_id"] == manifest["source_id"]
                        and 0 <= left < right <= len(s["text"])):
                    raise ValueError(f"Evidence mismatch {c['claim_id']}")
                payload = json.dumps(c, sort_keys=True, ensure_ascii=False)
                sha.update(payload.encode())
                count += 1
                con.execute("INSERT INTO claims VALUES(?,?,?,?)",
                            (c["claim_id"], s["id"], c["domain"], payload))
                query_text = " ".join(c["questions"] + c["tags"])
                con.execute("INSERT INTO claim_fts(rowid,questions,statement,context) VALUES(?,?,?,?)",
                            (count, " ".join(tokens(query_text)), " ".join(tokens(c["statement"])),
                             " ".join(tokens(s["title"]))))
            if basis != release_basis(root) or raw != sections_path.read_bytes():
                raise ValueError("Snapshot inputs changed during build")
            metadata = dict(snapshot_id=sha.hexdigest()[:24], source_id=manifest["source_id"], basis=basis,
                            source_revision=manifest["sha256"], sections_sha256=digest(raw),
                            sections=len(sections), active=count, sections_with_drafts=len(drafted),
                            eligible=sum(bool(s["eligible"]) for s in sections))
            con.execute("INSERT INTO meta VALUES(?)", (json.dumps(metadata),))
        tmp.replace(target)
        return metadata
    finally:
        tmp.unlink(missing_ok=True)


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False, indent=2))
