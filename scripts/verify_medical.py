"""Cross-check web evidence against the same job's live search log before release."""
import json
from collections import Counter
from urllib.parse import urlsplit,parse_qsl,urlencode,unquote
from pathlib import Path
if __package__:
    from .medical import ROOT, OUT, cards, digest
else:
    from medical import ROOT, OUT, cards, digest
import argparse

# Remove search referrals and failed-login parameters, preserving document selectors.
DROP = set("nfstatus nfstatusdescription nftoken trk psafe_param kbid aitrk autologincheck sc_cid form gclid fbclid xd_co_f swpmtxnonce cdc_aaref_val".split())
AUTHORITIES = set("""gov who.int nhs.uk nice.org.uk aap.org healthychildren.org heart.org
aad.org aaos.org ada.org ameriburn.org idsociety.org aapd.org aacap.org aapos.org acog.org aao.org
diabetesjournals.org chestnet.org posna.org bfmed.org hcvguidelines.org smfm.org aaidd.org aacpdm.org spinabifidaassociation.org ahajournals.org hematology.org asha.org auanet.org urologyhealth.org aaaai.org acaai.org aafp.org redcross.org poison.org""".split())

def trusted(host):
    return host == 'entnet.org' or any(host == domain or host.endswith('.'+domain) for domain in AUTHORITIES)

def clean(url):
    u=urlsplit(url)
    params=parse_qsl(u.query,keep_blank_values=True)
    if (u.hostname or '').removeprefix('www.') == 'healthychildren.org':
        params=[(k,v) for k,v in params if k.lower() in ('symptom','lang','language','id')]
    query=urlencode([(k,v) for k,v in params
                     if k.lower() not in DROP and not k.lower().startswith('utm_')])
    return u._replace(query=query,fragment=u.fragment if u.fragment.startswith('page=') else '').geturl()

def norm(url):
    u=urlsplit(clean(url))
    path=unquote(u.path).rstrip('/').lower()
    return (u.hostname or '').lower().removeprefix('www.'),path,urlencode(sorted((k,v) for k,v in parse_qsl(u.query) if not k.startswith('utm_')))

def trace(path):
    seen=set()
    opened=set()
    for line in path.read_text().splitlines():
        if not line.startswith('{'):continue
        obj=json.loads(line)
        item=obj.get('item',{})
        if obj.get('type')!='item.completed' or item.get('type')!='web_search':continue
        for r in item.get('results') or []:
            if not r.get('url') or r.get('snippet') == 'Total lines: 0' or r.get('title') == 'Internal Error':continue
            u=norm(r['url'])
            seen.add(u)
            if 'view' in r.get('ref_id',''):opened.add(u)
    return seen,opened

def summarize(publish=False):
    book={c['claim_id']:c for c in cards() if c['lifecycle']=='active'}
    verified={}
    domains=Counter()
    discarded=[]
    for p in sorted(OUT.glob('*.json'),key=lambda f:f.stat().st_mtime):
        job=json.loads(p.read_text())
        seen,opened=trace(p.with_suffix('.events'))
        for cid,r in job['results'].items():
            if cid not in book or r['statement_sha256']!=digest(book[cid]['statement']):continue
            sources=[]
            for ref in r['sources']:
                url=norm(ref['url'])
                if url not in seen or not trusted(url[0]) or urlsplit(ref['url']).username is not None:
                    discarded.append(ref['url'])
                    continue
                domains[url[0]]+=1
                sources.append(dict(ref,url=clean(ref['url']),evidence_access='opened' if url in opened else 'search_result'))
            if not sources and r['status']!='unresolved':
                r.update(status='unresolved',reason='本批检索日志无法验证直接来源，暂不采纳判断。')
            elif r['status'] in ('consistent','conflict') and (len(sources)!=len(r['sources']) or not any(s['evidence_access']=='opened' for s in sources)):
                r.update(status='partial',reason='直接来源核验不完整，待复查。'+r['reason'])
            sources.sort(key=lambda s:s['evidence_access'] != 'opened')
            r.update(sources=sources,checked_at=job['at'][:10],review_batch=p.stem)
            verified[cid]=r
    print('Reviewed',len(verified),'of',len(book),Counter(r['status'] for r in verified.values()),'missing URL refs',len(discarded))
    print('Domains',domains.most_common(15))
    (OUT/'unmatched.txt').write_text('\n'.join(sorted(set(discarded))))
    if publish:
        if set(verified)!=set(book):raise ValueError('Incomplete coverage')
        dest=ROOT/'knowledge/medical/reviews.json'
        dest.parent.mkdir(parents=True,exist_ok=True)
        dest.write_text(json.dumps(verified,ensure_ascii=False,indent=2,sort_keys=True)+'\n')
    return verified

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--publish',action='store_true')
    summarize(parser.parse_args().publish)
