"""Run Library maintenance independently of the digest and blog deployment."""
import argparse
from datetime import datetime
import fcntl
import json
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "apps/blog"))
from feeds import IST, hosts, people, refresh_cache
from paths import APP, BLOG, CACHE, PAGE, PEOPLE, STATE

REPORT = STATE / 'maintenance.json'
REVIEW = STATE / 'discovery-review.json'


def read(path):
    return json.loads(path.read_text()) if path.exists() else {}


def save(report):
    temp = REPORT.with_suffix('.tmp')
    temp.write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n')
    temp.replace(REPORT)


def plan(now, report):
    today = now.date().isoformat()
    jobs = []
    if report.get('refresh', {}).get('date') != today or not PAGE.exists() or not CACHE.exists():
        jobs.append('refresh')
    elif any(not (BLOG / name).is_file() for name in ('index.html', 'library.json', 'people-updates.json')):
        jobs.append('rebuild')
    if now.weekday() == 6 and report.get('discovery', {}).get('date') != today:
        jobs.append('discovery')
    return jobs


def rebuild():
    subprocess.run([sys.executable, str(APP / 'build.py')], check=True)
    return dict(status='ok')


def refresh():
    sources = {name: links for _, name, _, links in people(PEOPLE)}
    channels = hosts()
    urls = set(channels.values()) | {url for links in sources.values()
                                    for label, url in links if label.startswith('Feed · ')}
    if not sources or not urls:
        raise ValueError('Empty People directory or feed configuration')
    checked, _ = refresh_cache(sources, channels)
    cache = read(CACHE)
    failed = sorted(url for url in urls if cache.get(url, {}).get('failed')
                    or not cache.get(url, {}).get('items'))
    if len(failed) == len(urls):
        raise RuntimeError('All feeds failed. Previous Library page retained.')
    rebuild()
    return dict(checked=checked, failed=failed, profiles=len(sources),
                status='partial' if failed else 'ok')


def discovery():
    result = subprocess.run([sys.executable, str(APP / 'discover.py'), '--all'])
    review = read(REVIEW)
    names = {name for _, name, _, _ in people(PEOPLE)}
    count = sum(len(review.get(name, {}).get('candidates', [])) for name in names)
    return dict(status='partial' if result.returncode else 'ok', pending_candidates=count)


def run(now, mode):
    report = read(REPORT)
    jobs = plan(now, report) if mode in ('plan', 'scheduled') else [mode]
    if mode == 'plan' or not jobs:
        print(now.date(), 'IST —', ', '.join(jobs) or 'no maintenance due')
        return 0
    failed = False
    for job in jobs:
        try:
            result = {'refresh': refresh, 'rebuild': rebuild, 'discovery': discovery}[job]()
        except (OSError, ValueError, KeyError, RuntimeError, subprocess.CalledProcessError) as error:
            result = dict(status='error', error=str(error))
        if result['status'] != 'error':
            result['date'] = now.date().isoformat()
        result['finished'] = datetime.now(IST).isoformat()
        report[job] = result
        save(report)
        print(job, json.dumps(result, ensure_ascii=False))
        failed |= result['status'] != 'ok'
    return int(failed)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--scheduled', action='store_true', help='Run due jobs once per IST day')
    mode.add_argument('--refresh', action='store_true', help='Force feed refresh and page rebuild')
    mode.add_argument('--discover', action='store_true', help='Force discovery for review only')
    args = parser.parse_args()
    now = datetime.now(IST)
    if not any(vars(args).values()):
        return run(now, 'plan')
    STATE.mkdir(parents=True, exist_ok=True)
    with (STATE / 'maintenance.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print('Library maintenance is already running', file=sys.stderr)
            return 1
        return run(now, 'scheduled' if args.scheduled else 'refresh' if args.refresh else 'discovery')


if __name__ == '__main__':
    sys.exit(main())
