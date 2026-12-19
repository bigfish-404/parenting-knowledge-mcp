"""Reconcile the local extraction ledger and active cards against the entire book."""
from collections import Counter, defaultdict
from pathlib import Path
import json

def audit(root):
    local=root/'local'
    sections={s['id']:s for s in json.loads((local/'sections.json').read_text()) if s['eligible']}
    drafted=Counter()
    gaps={}
    for path in (local/'drafts').glob('b*.jsonl'):
        for row in path.read_text().splitlines():
            drafted[json.loads(row)[0]]+=1
        gaps.update(json.loads((local/'runs'/(path.stem+'.gaps')).read_text()))
    active=Counter()
    domains=Counter()
    risk=Counter()
    statements=defaultdict(list)
    rejected=json.loads((local/'rejected.json').read_text())
    passed=json.loads((local/'reviewed.json').read_text())
    queue=[json.loads(line) for line in (local/'review_queue.jsonl').read_text().splitlines()]
    for card in queue:
        cid=card['claim_id']
        if passed.get(cid)==card['sha256']:
            active[card['section_id']]+=1
            domains[card['domain']]+=1
            risk[card['risk']]+=1
            statements[card['statement']].append(cid)
        elif cid not in rejected:
            raise ValueError('Not reviewed: '+cid)
    if len(queue)!=sum(drafted.values()) or len(queue)!=len(passed)+len(rejected):
        raise ValueError('Draft/review count mismatch')
    entries=[dict(id=k,chapter=v['chapter'],drafts=drafted[k],active=active[k],gap=gaps.get(k)) for k,v in sections.items()]
    summary=dict(eligible=len(entries),drafted_sections=len(drafted),active_sections=len(active),
                 drafts=len(queue),active=len(passed),rejected=len(rejected),domains=domains,risk=risk,
                 chapters=sorted({sections[k]['chapter'] for k in active if sections[k]['chapter']}),
                 no_claim=sum(not e['drafts'] for e in entries),
                 unexplained=[e['id'] for e in entries if not e['drafts'] and e['gap'] in (None,'missing','quote mismatch')],
                 duplicate_groups=sum(len(v)>1 for v in statements.values()))
    (local/'coverage.json').write_text(json.dumps(dict(summary=summary,entries=entries,
        duplicates=[v for v in statements.values() if len(v)>1]),ensure_ascii=False,indent=2))
    print(json.dumps(summary,ensure_ascii=False))
    if summary['unexplained'] or len(summary['chapters'])!=35:
        raise ValueError('Incomplete chapter or section coverage')

if __name__=='__main__':
    audit(Path(__file__).resolve().parents[1])
