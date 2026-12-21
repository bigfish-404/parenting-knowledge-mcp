"""Publish only source-bound corrections. Never substitute the historical text."""
import argparse
from collections import Counter
import json
from urllib.parse import urlsplit
if __package__:
    from .revise import WORK, ROOT, batches, MODEL, digest
    from .verify_medical import norm, trace, clean, trusted
else:
    from revise import WORK, ROOT, batches, MODEL, digest
    from verify_medical import norm, trace, clean, trusted


# Reviewed supplementary sources for this release, restricted to exact hosts.
SUPPLEMENT = set("""seattlechildrens.org epilepsy.com childprotection.sa.gov.au obgyn.wustl.edu
adoptioncouncil.org blog.adoptuskids.org pregnancybirthbaby.org.au startingblocks.gov.au
seslhd.health.nsw.gov.au hse.ie riseandshine.childrensnational.org health.clevelandclinic.org
zerotothree.org portseattle.org deltahealthco.org chla.org ndsu.edu nrcgt.uconn.edu
eastern.usu.edu naeyc.org nationwidechildrens.org yalehealth.yale.edu baystatehealth.org
childrenswi.org answers.childrenshospital.org patient-education.seattlecca.org
bkc-od-media.vmhost.psu.edu pal.ua.edu militaryonesource.mil health.nzdf.mil.nz cookchildrens.org twinstrust.org
kidshealth.org childmind.org breastfeedingmedicine.com hopkinsmedicine.org stanfordchildrens.org aboutkidshealth.ca
childrenscolorado.org health.choc.org chp.edu extensionpubs.unl.edu developingchild.harvard.edu
parenting.extension.wisc.edu michiganmedicine.org raisingchildren.net.au
cff.org pathways.pemcincinnati.com rch.org.au cps.ca medconnection.ucsfbenioffchildrens.org kidney.org
erlanger.org my.clevelandclinic.org mayoclinic.org jcih.org childrensmercy.org""".split())


def accepted(url):
    host = norm(url)[0]
    if url in {
        "https://doi.org/10.1186/s40608-018-0214-4",
        "https://academic.oup.com/jpepsy/article/42/8/837/3067518",
        "https://www.jcdr.net/ReadXMLFile.aspx?id=13618",
        "https://journals.plos.org/plosone/article?id=10.1371%2Fjournal.pone.0142922",
        "https://www.mdpi.com/2072-6643/16/9/1355/pdf?version=1714462841",
        "https://eguideline.guidelinecentral.com/i/1512413-antiseizure-medication-withdrawal/2",
    }:
        return True
    return (trusted(host) or host in SUPPLEMENT
            or url == 'https://link.springer.com/article/10.1186/s12887-019-1775-1'
            or url == 'https://academic.oup.com/jpids/article/12/8/481/7227704')


def assemble(publish=False):
    records = {}
    missing = []
    errors = []
    for i,group,_,key in batches():
        source = WORK/(key+'.json')
        if not source.exists():
            missing.append(i)
            continue
        result = json.loads(source.read_text())
        if result['ids'] != [c['claim_id'] for c,r in group]:
            raise ValueError(f'Claim mismatch in {key}')
        _,opened = trace(source.with_suffix('.events'))
        for j,status,current,reason,refs in result['rows']:
            card,prior = group[j]
            cid = card['claim_id']
            if cid in records or prior['statement_sha256'] != digest(card['statement']):
                raise ValueError(cid)
            if status not in ('conflict','partial','consistent','unresolved') or not reason.strip():
                raise ValueError(cid)
            if cid in ('CLM-aap7-f667d39da89508415f5b','CLM-aap7-fcf60a62f75ba069bf34'):
                status,current,refs='unresolved','',[]
                reason='此条属于原书编写说明，书籍平台仅可用于定位，不能构成独立医学依据。'
            if cid=='CLM-aap7-80c0678cf8f8977ca74f':
                status='partial'
                current='据爱尔兰卫生服务执行局，12～15个月的宝宝通常在中午小睡一次。个体过渡时间有差异。'
                reason='有作息参考，未核实原书所列比例能否代表当代儿童。'
            if cid=='CLM-aap7-8747aa32dffdec156ced':
                status='partial'
                current='学龄前儿童逐渐停止午睡的年龄存在差异。研究中的午睡比例不能直接作为个体作息标准。'
                reason='系统综述显示研究间有较大差异，不能把单一样本的比例推广到所有3岁儿童。'
            refs_out = []
            for ref in refs:
                if type(ref) != int or ref < 0:
                    raise ValueError(cid)
                title,url,date,issuer,kind,locator = result['sources'][ref]
                if url == "https://link.springer.com/article/10.1186/s40608-018-0214-4":
                    url = "https://doi.org/10.1186/s40608-018-0214-4"
                u = norm(url)
                if u[0] in ('clinicalinfo.hiv.gov','artifacts.childwelfare.gov') and not u[2] and u[1].endswith('.pdf'):
                    matches=[x for x in opened if x[:2]==u[:2] and ((x[2].startswith('v=') and x[2][2:].isdigit()) or x[2].startswith('VersionId='))]
                    if len(matches)==1:
                        u=matches[0]
                        url=url.split('#')[0]+'?'+u[2]
                if u[0] in ('ridesafer.net','healthline.com','uploads.teachablecdn.com','marcweissbluth.com'):
                    # Product instructions cannot establish a general medical rule.
                    continue
                if not accepted(url) or u not in opened or urlsplit(url).scheme != 'https' or urlsplit(url).username:
                    errors.append((i,j,'domain' if not accepted(url) else 'not opened',u[0]))
                    continue
                refs_out.append(dict(title=title,url=clean(url),date=date or '未标注',issuer=issuer,
                                     kind=kind,locator=locator,evidence_access='opened'))
            if (status != 'unresolved' and not current.strip()) or (status=='unresolved' and current.strip()):
                errors.append((i,j,'invalid conclusion',status))
            if status != 'unresolved' and not refs_out:
                errors.append((i,j,'no reference',prior['status']))
            if prior['status']=='conflict' and status=='unresolved':
                errors.append((i,j,'missing correction',cid))
            if cid=='CLM-aap7-3e40e21da1ff24449502':
                status='partial'
                reason='仅有1997年的教育资料支持多元探索与尊重兴趣，未核实为现行专业指南。'
            if cid=='CLM-aap7-36a55fa4648c47e99c95':
                current='新生儿哭泣时暂时看不到眼泪通常正常。明显的哭泣流泪一般在出生后4～8周开始出现。'
                reason='克利夫兰诊所支持明显流泪的时间范围，未核实出生时的泪液量及其保护程度。'
            records[cid] = dict(previous_status=prior['status'],status=status,reason=reason,
                current_statement=current.strip() or None,statement_sha256=prior['statement_sha256'],
                checked_at=result['at'],review_batch=key,sources=refs_out,model=MODEL)
    print('Reviewed',len(records),'remaining batches',missing)
    print(Counter((r['previous_status'],r['status']) for r in records.values()))
    print('Exceptions',len(errors),Counter(e[2] for e in errors))
    (WORK/'exceptions.txt').write_text('\n'.join(map(str,errors)))
    if publish:
        if missing or errors or len(records)!=298:
            raise ValueError('Incomplete release')
        target=ROOT/'knowledge/medical/revisions.json'
        target.write_text(json.dumps(records,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
    return records


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--publish',action='store_true')
    assemble(ap.parse_args().publish)
