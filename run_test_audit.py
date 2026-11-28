"""Run each discovered unittest in a separate process; retain failures and timings."""
import argparse
from concurrent.futures import ThreadPoolExecutor,as_completed
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import unittest

ROOT=Path(__file__).resolve().parent


def flatten(suite):
    for item in suite:
        if isinstance(item,unittest.TestSuite):yield from flatten(item)
        else:yield item.id()


def source_digest():
    digest=hashlib.sha256()
    for p in sorted(ROOT.iterdir()):
        if p.is_file() and p.suffix in ('.py','.lua','.js','.html'):
            digest.update(p.name.encode());digest.update(p.read_bytes())
    return digest.hexdigest()


def run_one(identity,logs):
    started=time.monotonic()
    try:
        p=subprocess.run([sys.executable,'-m','unittest',identity,'-v'],cwd=ROOT,
            capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=1200)
        text=p.stdout+p.stderr
        status='passed' if p.returncode==0 else 'FAILED'
        if p.returncode==0 and 'skipped=' in text:status='skipped'
    except subprocess.TimeoutExpired as error:
        text=str(error);status='TIMEOUT'
    (logs/(identity+'.txt')).write_text(text,encoding='utf-8')
    return dict(test=identity,status=status,seconds=round(time.monotonic()-started,3),
        error=text[-12000:] if status in ('FAILED','TIMEOUT') else '')


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--workers',type=int,default=6)
    parser.add_argument('--output',default='development/full_audit_tests.json')
    args=parser.parse_args();path=ROOT/args.output;path.parent.mkdir(parents=True,exist_ok=True)
    logs=path.with_suffix('');logs.mkdir(exist_ok=True)
    ids=sorted(set(flatten(unittest.defaultTestLoader.discover(str(ROOT),pattern='test_*.py'))))
    before=source_digest();started=time.monotonic();results=[];last=started
    print('Isolated tests:',len(ids),flush=True)
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        futures=[pool.submit(run_one,i,logs) for i in ids]
        for future in as_completed(futures):
            item=future.result();results.append(item)
            if item['status'] in ('FAILED','TIMEOUT'):print(json.dumps(item,ensure_ascii=False),flush=True)
            now=time.monotonic()
            if now-last>=15 or len(results)==len(ids):
                counts={s:sum(r['status']==s for r in results) for s in ('passed','skipped','FAILED','TIMEOUT')}
                print(f'{len(results)}/{len(ids)} {counts} elapsed={now-started:.0f}s',flush=True);last=now
                path.write_text(json.dumps(dict(source_sha256=before,stable_source=before==source_digest(),
                    counts=counts,elapsed_seconds=round(now-started,2),tests=results),ensure_ascii=False,indent=2),encoding='utf-8')
    if any(r['status'] in ('FAILED','TIMEOUT') for r in results):raise SystemExit(1)


if __name__=='__main__':main()
