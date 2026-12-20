"""Report a resumable, text-free progress snapshot for issue #3."""
import json
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo

base=Path(__file__).resolve().parents[1]/'local'
def load(p):
    return json.loads(p.read_text())

sections={s['id']:s for s in load(base/'sections.json') if s['eligible']}
groups=[]
for s in sections.values():
    if not groups or sum(len(x['text']) for x in groups[-1])+len(s['text'])>13500 or len(groups[-1])>=32:
        groups.append([])
    groups[-1].append(s)
done=[]
missing=[]
rows=[]
gaps={}
for i,g in enumerate(groups):
    name=f'b{i:03}'
    draft=base/'drafts'/f'{name}.jsonl'
    gap=base/'runs'/f'{name}.gaps'
    if not draft.exists() or not gap.exists():
        missing.append(name)
        continue
    done.append(name)
    rows.extend(json.loads(line) for line in draft.read_text().splitlines())
    gaps.update(load(gap))
covered={r[0] for r in rows}
reviews=[load(p) for p in (base/'runs').glob('*.json') if 'review-' in p.read_text()[:250]]
print('## 进度快照 · '+datetime.now(ZoneInfo('Asia/Tokyo')).strftime('%Y-%m-%d %H:%M JST'))
print(f'\n#2 导入已完成。#3 GPT-6.3 抽取完成 {len(done)}/{len(groups)} 批，剩余 {len(missing)} 批。')
print(f'\n已有 {len(rows)} 张草稿，来自 {len(covered)}/{len(sections)} 个小节。另有 {len(set(gaps)-covered)} 节无卡，单独记录原因。')
print(f'\n复核缓存已有 {len({r["job"] for r in reviews})} 批。实际可检索数量以最后一次通过校验的索引为准。')
print('\n已完成批号 '+', '.join(done))
print('\n未完成或执行中 '+(', '.join(missing) or '无'))
print('\n从项目根目录运行 `.venv/bin/python scripts/progress.py` 可查看实时进度。中断后按 [运行手册](https://github.com/bigfish-404/parenting-knowledge-mcp/blob/main/docs/runbook.md) 续跑，已有模型输入摘要命中缓存时复用。原书与模型缓存仅在原机器。')
