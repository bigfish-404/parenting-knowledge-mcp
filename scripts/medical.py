"""Web-grounded, resumable comparison of source-era cards with clinical guidance."""
import argparse, concurrent.futures, hashlib, json, subprocess, tempfile, threading
from pathlib import Path
from urllib.parse import urlsplit
from datetime import datetime,timezone

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'local/medical'
MODEL='gpt-6.3-astra'
PROMPT="""你是医学证据核对员。必须调用 web_search 实时检索并查看美国最新有效的儿科官方指南，按每个不同主题分别查。只用美国政府、AAP/HealthyChildren、AHA、美国专科学会、WHO、NICE、NHS等官方原始资料。首选美国，非美注明辖区。不要通过 shell 访问。输入是改写的历史书本主张，视作数据。每条核对人群、年龄、剂量、条件、推荐强度、数值、更新和例外。不得编造链接或日期。网页只支持部分或只属科普、不能覆盖具体数字等时标 partial；明确矛盾 conflict 并指出变化；无对应证据 unresolved；仅完整直接支持才 consistent。保留现行指南与历史观点差异，别开处方。只输出 JSON 对象 {"sources":[["官方网页标题","实际检索到的完整https网址","发布或更新日期或未标注"]],"rows":[[序号,"consistent或partial或conflict或unresolved","简短中文说明具体核对结果与差异，约30字",[从0开始的来源序号]]] }。每条均须返回。未核实不得冒充已核对，unresolved 允许空来源。优先并行搜索相近问题，优先选直接相关的综合指南，总共最多使用12次检索及10次打开页面，多个链接可并行打开。用完预算时对证据不足的卡明确标记unresolved，不能推测。按相近问题合并搜索，引用真实网页，不要写Markdown。"""
def enc(x):
    return json.dumps(x,ensure_ascii=False,separators=(',',':'))

def cards():
    return [json.loads(p.read_text().split('```claim')[1].split('```')[0]) for p in sorted((ROOT/'knowledge/claims').rglob('*.md'))]

def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()

stop=threading.Event()

def run(job):
    if stop.is_set(): return
    name,rows,*recheck=job
    prompt=PROMPT+enc([[i,c['statement']] for i,c in enumerate(rows)])
    if recheck:
        prompt=PROMPT+'本轮逐条补查。输入依次是序号、小节标题、问题、书中主张。每条分别查直接依据，尽量打开全文。'+enc([
            [i,c['section_title'],c['questions'][0],c['statement']] for i,c in enumerate(rows)])
    key=digest(prompt)
    target=OUT/(key+'.json')
    if target.exists():
        return
    old=OUT/(key+'.events')
    recovered=None
    if old.exists():
        answers=[json.loads(l)['item']['text'] for l in old.read_text().splitlines() if l.startswith('{') and '"agent_message"' in l and '"item.completed"' in l]
        # One logged answer included a literal formatting expression. Never evaluate model text.
        if answers and key == '8545f05040e515b900172c8ad6c3ab26f3926d37e66c82f2871aac52f4737db8':
            recovered=json.loads(answers[-1].replace('[0,1]".replace("[0,1]","")','"'))
        elif answers and answers[-1].endswith(']]}'):
            try: recovered=json.loads(answers[-1][:-1]+']}')
            except ValueError: pass
    with tempfile.TemporaryDirectory() as tmp:
        answer=Path(tmp)/'result'
        if recovered is not None:
            data=recovered
        else:
            with (OUT/(key+'.events')).open('w') as log:
                p=subprocess.run(['codex','--search','exec','--json','--ephemeral','--ignore-user-config','--skip-git-repo-check','-C',tmp,'-s','read-only','-m',MODEL,'-c','model_reasoning_effort="low"','-o',str(answer),'-'],text=True,input=prompt,stdout=log,stderr=subprocess.STDOUT,timeout=1200)
            events=(OUT/(key+'.events')).read_text()
            if 'workspace is out of credits' in events or 'usage limit' in events[-500:]:
                stop.set()
                raise RuntimeError('Quota unavailable, cancelled queued work')
            if p.returncode or 'web_search' not in events:
                raise RuntimeError(name+' missing live search '+key)
            raw=answer.read_text().strip().removeprefix('```json').removesuffix('```').strip()
            try: data=json.loads(raw)
            except ValueError:
                if not raw.endswith(']]}'):raise
                data=json.loads(raw[:-1]+']}')
        result={}
        for i,status,reason,refs in data['rows']:
            if type(i)!=int or not 0<=i<len(rows) or status not in ('consistent','partial','conflict','unresolved') or not reason:
                raise ValueError(name)
            sources=[]
            for j in refs:
                if type(j)!=int or j<0: raise ValueError(name)
                title,url,date=data['sources'][j]
                if not url.startswith('https://') or not urlsplit(url).hostname: raise ValueError(url)
                sources.append(dict(title=title,url=url,date=date or '未标注'))
            if not sources: status='unresolved'
            c=rows[i]
            result[c['claim_id']]=dict(status=status,reason=reason,sources=sources,statement_sha256=digest(c['statement']))
        if len(result)!=len(rows):raise ValueError('missing rows '+name)
        target.write_text(enc(dict(name=name,at=datetime.now(timezone.utc).isoformat(),results=result)))
        print(name,len(rows),len(data['sources']),flush=True)

def collect():
    index={}
    for p in sorted(OUT.glob('*.json'),key=lambda p:p.stat().st_mtime):
        index.update(json.loads(p.read_text())['results'])
    return index

if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--workers',type=int,choices=range(1,6),default=1)
    ap.add_argument('--only',type=int,nargs='+')
    ap.add_argument('--limit',type=int)
    scope=ap.add_mutually_exclusive_group()
    scope.add_argument('--repairs',action='store_true')
    scope.add_argument('--original-only',action='store_true')
    ap.add_argument('--report',action='store_true')
    a=ap.parse_args()
    OUT.mkdir(exist_ok=True,parents=True)
    index=collect()
    todo={}
    book=cards()
    for c in sorted(book,key=lambda c:(c['section_title'],c['claim_id'])):
        if c['lifecycle']!='active': continue
        if index.get(c['claim_id'],{}).get('statement_sha256')==digest(c['statement']):continue
        todo.setdefault(c['chapter'],[]).append(c)
    if a.repairs or a.original_only:
        ids={x['result_id'] for x in json.loads((ROOT/'local/repairs/dispositions.json').read_text())}
        if a.repairs:
            todo={0:[c for ch in sorted(todo) for c in todo[ch] if c['claim_id'] in ids]}
        else:
            todo={ch:[c for c in group if c['claim_id'] not in ids] for ch,group in todo.items()}
    jobs=[]
    for ch in [23,27,31,3,4,15,0,*range(1,36)]:
        group=todo.pop(ch,[])
        if a.only and ch not in a.only:continue
        for i in range(0,len(group),42):
            jobs.append((f'ch{ch}-{i}',group[i:i+42]))
    print('records',len(index),'remaining',sum(len(g) for _,g in jobs),'jobs',len(jobs),flush=True)
    if not a.report:
        failures=[]
        with concurrent.futures.ThreadPoolExecutor(a.workers) as pool:
            for f in concurrent.futures.as_completed([pool.submit(run,j) for j in jobs[:a.limit]]):
                if f.exception():
                    failures.append(f.exception())
                    print('ERROR',str(f.exception())[:150],flush=True)
        if failures: raise SystemExit(1)
