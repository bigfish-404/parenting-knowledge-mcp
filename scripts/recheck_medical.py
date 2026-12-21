"""Re-search unresolved safety items in smaller groups with section context."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from medical import cards, run
from verify_medical import summarize


def jobs(risks):
    reviews = summarize()
    todo = [c for c in cards() if c['risk'] in risks and
            reviews.get(c['claim_id'], {}).get('status') == 'unresolved']
    todo.sort(key=lambda c: (c['risk'] != 'urgent', c['chapter'], c['section_title'], c['claim_id']))
    for i in range(0, len(todo), 12):
        yield f'recheck-{i}', todo[i:i+12], True


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--workers', type=int, choices=range(1,6), default=1)
    ap.add_argument('--risks', nargs='+', default=['urgent'], choices=['urgent','medical','routine'])
    ap.add_argument('--report', action='store_true')
    args = ap.parse_args()
    batches = list(jobs(args.risks))
    print('Recheck', sum(len(b[1]) for b in batches), 'in', len(batches), 'batches', flush=True)
    if not args.report:
        with ThreadPoolExecutor(args.workers) as pool:
            list(pool.map(run, batches))
