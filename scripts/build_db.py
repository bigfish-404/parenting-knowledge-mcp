"""Build one private, atomic SQLite snapshot. No model calls or network access."""
import hashlib
import json
from pathlib import Path
import re
import sqlite3
import tempfile
import unicodedata
from contextlib import closing
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
DB = Path("generated/parenting.sqlite")
MEDICAL_STATUSES = ("consistent", "conflict", "partial", "unresolved")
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


def medical_path(root):
    published = root / "knowledge/medical/reviews.json"
    return published if published.is_file() else root / "local/medical.json"


REVISION_PATH = Path("knowledge/medical/revisions.json")


def effective_reviews(root):
    path = medical_path(root)
    base = read_json(path) if path.is_file() else {}
    if not isinstance(base, dict):
        raise ValueError("Expected medical reviews indexed by claim ID")
    if not (root / REVISION_PATH).is_file():
        return base
    changes = read_json(root / REVISION_PATH)
    expected = {k for k, v in base.items() if v["status"] in ("conflict", "unresolved")}
    if set(changes) != expected:
        raise ValueError("Missing or unexpected medical revision")
    for cid, item in changes.items():
        prior = base[cid]
        statement = item["current_statement"]
        unresolved = item["status"] == "unresolved"
        if (prior["status"] != item["previous_status"]
                or prior["statement_sha256"] != item["statement_sha256"]
                or (unresolved and (statement is not None or prior["status"] == "conflict"))
                or (not unresolved and (not isinstance(statement, str) or not statement.strip()))
                or any(s["evidence_access"] != "opened" or not s["url"].startswith("https://")
                       or not all(s[k].strip() for k in ("issuer", "kind", "locator"))
                       for s in item["sources"])):
            raise ValueError(f"Invalid medical revision for {cid}")
        # Older stdio clients display only reason. Never send the old threshold as advice.
        if statement:
            item = dict(item, difference=item["reason"], reason=statement)
        base[cid] = item
    return base


def release_basis(root):
    """Detect a newer import or rendered card set even while the old database exists."""
    state = {}
    for name in ("manifest.json", "render-manifest.json", "reviewed.json", "images/index.json"):
        path = root / "local" / name
        state[name] = digest(path.read_bytes()) if path.is_file() else None
    path = medical_path(root)
    if path.is_file():
        state[str(path.relative_to(root))] = digest(path.read_bytes())
    return state


def revision_digest(root):
    path = root / REVISION_PATH
    return digest(path.read_bytes()) if path.is_file() else None


def medical_record(card, records):
    """Bind the external comparison to the same sentence without changing the book's claim."""
    cid = card["claim_id"]
    if cid not in records:
        return None
    review = records.pop(cid)
    if (review["statement_sha256"] != digest(card["statement"].encode())
            or review["status"] not in MEDICAL_STATUSES
            or not isinstance(review["reason"], str) or not review["reason"].strip()
            or not isinstance(review["sources"], list)
            or (review["status"] != "unresolved" and not review["sources"])):
        raise ValueError(f"Invalid medical review for {cid}")
    for source in review["sources"]:
        if not all(isinstance(source[k], str) and source[k].strip() for k in ("url", "title", "date")):
            raise ValueError(f"Incomplete medical citation for {cid}")
        url = urlsplit(source["url"])
        if url.scheme not in ("http", "https") or not url.hostname:
            raise ValueError(f"Invalid medical citation URL for {cid}")
    return review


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


def index_images(con, root, manifest, sections):
    """Section links mean shared context, never support for the claim itself."""
    ids = {sid: [] for sid in sections}
    path = root / "local/images/index.json"
    if not path.is_file():
        return ids
    catalog = read_json(path)
    if catalog["source_sha256"] != manifest["sha256"]:
        raise ValueError("Visual index belongs to another book revision")
    expected = {}
    for ref in manifest.get("images", []):
        if ref["present"]:
            expected.setdefault(ref["file"], set()).add(ref["section"])
    if {image["file"] for image in catalog["images"]} != expected.keys():
        raise ValueError("Incomplete image index")
    for i, image in enumerate(catalog["images"], 1):
        iid = image["id"]
        if (not iid or not re.fullmatch("[0-9a-f]{64}", image["sha256"])
                or image["review"] not in ("matched", "flagged", "pending")
                or not isinstance(image["uncertain"], bool)
                or image["file"] not in expected
                or set(image["sections"]) != expected[image["file"]]):
            raise ValueError(f"Invalid visual evidence {iid}")
        source = path.parent / "files" / (image["sha256"] + ".jpg")
        if source.resolve() != source or not source.is_file() or digest(source.read_bytes()) != image["sha256"]:
            raise ValueError(f"Visual input drift {iid}")
        links = []
        for sid in dict.fromkeys(image["sections"]):
            ids[sid].append(iid)
            links.append(dict(section_id=sid, title=sections[sid]["title"], locator=sections[sid]["locator"]))
            con.execute("INSERT INTO image_links VALUES(?,?)", (iid, sid))
        payload = dict(image, model=catalog["model"], links=links)
        con.execute("INSERT INTO images VALUES(?,?,?,?)",
                    (iid, image["file"], image["review"], json.dumps(payload, ensure_ascii=False)))
        text = " ".join([image["description"], image["text"], *[x["title"] for x in links]])
        con.execute("INSERT INTO image_fts(rowid,terms) VALUES(?,?)", (i, " ".join(tokens(text))))
    return ids


def build(root=ROOT):
    root = root.resolve()
    target = root / DB
    target.parent.mkdir(parents=True, exist_ok=True)
    sections_path = root / "local/sections.json"
    basis = release_basis(root)
    revision_sha = revision_digest(root)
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
    sha.update(json.dumps(basis, sort_keys=True).encode())
    medical = effective_reviews(root)
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as f:
        tmp = Path(f.name)
    try:
        with closing(sqlite3.connect(tmp)) as con, con:
            con.executescript("""
                CREATE TABLE meta(payload TEXT NOT NULL);
                CREATE TABLE sections(id TEXT PRIMARY KEY, chapter INTEGER, title TEXT, locator TEXT,
                                      eligible INTEGER, body TEXT);
                CREATE TABLE claims(id TEXT PRIMARY KEY, sid TEXT, domain TEXT, payload TEXT, medical_status TEXT);
                CREATE TABLE images(id TEXT PRIMARY KEY, file TEXT UNIQUE, review TEXT, payload TEXT);
                CREATE TABLE image_links(iid TEXT, sid TEXT, PRIMARY KEY(sid,iid));
                CREATE VIRTUAL TABLE image_fts USING fts5(terms,content='');
                CREATE VIRTUAL TABLE evidence_fts USING fts5(title,body,content='');
                CREATE VIRTUAL TABLE claim_fts USING fts5(questions,statement,context,content='');
            """)
            for i, s in enumerate(sections, 1):
                con.execute("INSERT INTO sections VALUES(?,?,?,?,?,?)",
                            tuple(s[k] for k in ("id", "chapter", "title", "locator", "eligible", "text")))
                if s["eligible"] and s["text"].strip():
                    con.execute("INSERT INTO evidence_fts(rowid,title,body) VALUES(?,?,?)",
                                (i, " ".join(tokens(s["title"])), " ".join(tokens(s["text"]))))
            image_ids = index_images(con, root, manifest, section_by_id)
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
                c["image_ids"] = image_ids[c["section_id"]]
                review = c["medical_review"] = medical_record(c, medical)
                payload = json.dumps(c, sort_keys=True, ensure_ascii=False)
                sha.update(payload.encode())
                count += 1
                con.execute("INSERT INTO claims VALUES(?,?,?,?,?)",
                            (c["claim_id"], s["id"], c["domain"], payload, review["status"] if review else None))
                query_text = " ".join(c["questions"] + c["tags"])
                context = s["title"]
                if review and review["status"] != "unresolved":
                    context += " " + (review.get("current_statement") or review["reason"])
                con.execute("INSERT INTO claim_fts(rowid,questions,statement,context) VALUES(?,?,?,?)",
                            (count, " ".join(tokens(query_text)), " ".join(tokens(c["statement"])),
                             " ".join(tokens(context))))
            if medical:
                raise ValueError(f"Unmatched medical reviews: {len(medical)}")
            if (basis != release_basis(root) or raw != sections_path.read_bytes()
                    or revision_sha != revision_digest(root)):
                raise ValueError("Snapshot inputs changed during build")
            metadata = dict(snapshot_id=sha.hexdigest()[:24], source_id=manifest["source_id"], basis=basis,
                            revision_sha256=revision_sha,
                            source_revision=manifest["sha256"], sections_sha256=digest(raw),
                            sections=len(sections), active=count, sections_with_drafts=len(drafted),
                            image_files=len({x["file"] for x in manifest.get("images", [])}),
                            eligible=sum(bool(s["eligible"]) for s in sections))
            con.execute("INSERT INTO meta VALUES(?)", (json.dumps(metadata),))
        tmp.replace(target)
        return metadata
    finally:
        tmp.unlink(missing_ok=True)


if __name__ == "__main__":
    print(json.dumps(build(), ensure_ascii=False, indent=2))
