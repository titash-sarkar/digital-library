"""Join the People directory, curated entries and feed configuration."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from email.utils import parsedate_to_datetime
from html import unescape
from pathlib import Path
from paths import CONTENT, FEED_CACHE, PEOPLE
from urllib.parse import urlsplit, urljoin, parse_qs
from urllib.request import Request, urlopen
from xml.etree import ElementTree
import json
import re
import argparse
import time
import unicodedata
from urllib.error import HTTPError
from threading import Lock
import fcntl
import os

IST = timezone(timedelta(hours=5, minutes=30))



def parse(raw, url, now):
    if len(raw) > 12000000 or b'<!ENTITY' in raw.upper():
        raise ValueError('Unexpected feed size or entities')
    if urlsplit(url).path.rstrip('/') == '/the-batch/tag/letters':
        result = []
        for card in re.findall(r'<article\b[^>]*>(.*?)</article>', raw.decode(), re.S):
            title = re.search(r'<h3[^>]*>(.*?)</h3>', card, re.S)
            date = re.search(r'<footer[^>]*>\s*<span>([^<]+)', card)
            link = re.search(r'href="(/the-batch/[^/"]+)"', card)
            if title and date and link:
                stamp = datetime.strptime(date[1], '%B %d, %Y').replace(tzinfo=IST)
                if stamp <= now:
                    result.append([stamp.isoformat(), unescape(title[1]), urljoin(url, link[1])])
        if not result:
            raise ValueError('No dated letters')
        return sorted(result, reverse=True)
    root = ElementTree.fromstring(raw)
    for node in root.iter():
        node.tag = node.tag.split('}')[-1]
    entries = root.findall('.//item') + root.findall('entry')
    result = []
    author = None
    def normalize(value):
        return ''.join(c for c in unicodedata.normalize('NFKD', value.casefold()) if c.isalnum())
    if urlsplit(url).hostname == 'export.arxiv.org':
        query = parse_qs(urlsplit(url).query)['search_query'][0]
        author = normalize(re.fullmatch(r'au:"([^"]+)"', query)[1])
    for entry in entries:
        if author and not any(normalize(n.text or '') == author for n in entry.findall('author/name')):
            continue
        date = entry.findtext('pubDate') or entry.findtext('published') or entry.findtext('updated')
        if not date:
            continue
        try:
            try:
                stamp = datetime.fromisoformat(date.strip().replace('Z','+00:00'))
            except ValueError:
                stamp = parsedate_to_datetime(date)
            if not stamp.tzinfo or stamp > now:
                continue
        except (ValueError, TypeError, OverflowError):
            continue
        target = next((link.get('href') or link.text for link in entry.findall('link')
                       if link.get('rel','alternate') == 'alternate'), None)
        title = unescape(entry.findtext('title') or '').strip()
        if not title or not target:
            continue
        target = urljoin(url, target.strip())
        if author:
            target = target.replace('http://arxiv.org/', 'https://arxiv.org/')
            title = ' '.join(title.split())
        if urlsplit(target).scheme in ('https','http') and urlsplit(target).hostname:
            result.append([stamp.astimezone(IST).isoformat(), title[:300], target])
    if not result:
        raise ValueError('No dated entries')
    return sorted(result, reverse=True)


CHANNELS = CONTENT / 'channels.json'


def hosts():
    return json.loads(CHANNELS.read_text())


def fetch_feed(url, pace):
    youtube = url.startswith('https://www.youtube.com/feeds/videos.xml?channel_id=UC')
    for attempt in range(3):
        target = url.replace('channel_id=UC', 'playlist_id=UU') if youtube and attempt == 1 else url
        pace(urlsplit(url).hostname)
        try:
            req = Request(target, headers={'User-Agent': 'Mozilla/5.0 Fieldnotes/1.0'})
            with urlopen(req, timeout=12) as response:
                return parse(response.read(12000001), response.url, datetime.now(IST))
        except OSError as error:
            if attempt == 2:
                raise
            delay = 2 ** attempt
            if isinstance(error, HTTPError):
                if error.code not in (408, 429, 500, 502, 503, 504) and not (youtube and attempt == 0):
                    raise
                retry_after = error.headers.get('Retry-After') if error.headers else None
                if retry_after:
                    if not retry_after.isdigit() or int(retry_after) > 15:
                        raise
                    delay = max(delay, int(retry_after))
            time.sleep(delay)


def refresh_cache(sources, channels, *, failed_only=False):
    """Refresh configured URLs and merge results with concurrent card refreshes."""
    cache = json.loads(FEED_CACHE.read_text()) if FEED_CACHE.exists() else {}
    feeds = {url for links in sources.values() for label,url in links if label.startswith('Feed · ')}
    feeds.update(channels.values())
    archives = {url for host,url in channels.items() if host.endswith(' archive')}
    if failed_only:
        feeds = {u for u in feeds if cache.get(u, {}).get('failed') or not cache.get(u, {}).get('items')}
    if not feeds:
        return 0, 0

    intervals = {'www.youtube.com': 0.6, 'export.arxiv.org': 3.1}
    locks = {host: Lock() for host in intervals}
    next_request = dict.fromkeys(intervals, 0)

    def pace(host):
        if host in locks:
            with locks[host]:
                wait = next_request[host] - time.monotonic()
                if wait > 0:
                    time.sleep(wait)
                next_request[host] = time.monotonic() + intervals[host]

    def poll(url):
        try:
            items = fetch_feed(url, pace)
            if url in channels.values():
                if not items:
                    raise ValueError('No uploads')
                if url in archives:
                    for row in items:
                        row[2] = row[2].split('?utm_')[0]
                previous = cache.get(url,{}).get('items',[])
                items = sorted({row[2]:row for row in previous + items}.values(),reverse=True)
                if url not in archives:
                    items = items[:100]
            else:
                items = items[:5]
            return {'checked':datetime.now(IST).isoformat(), 'items':items}
        except Exception as error:
            message = f'{type(error).__name__}: {error}'[:200]
            print(url, message)
            return dict(cache.get(url, {}), failed=True,
                        last_attempt=datetime.now(IST).isoformat(),
                        error=message, http_status=getattr(error, 'code', None),
                        consecutive_failures=cache.get(url, {}).get('consecutive_failures', 0) + 1)

    # Keep the slower research requests from occupying the entire worker pool.
    urls = sorted(feeds, key=lambda url: (urlsplit(url).hostname == 'export.arxiv.org', url))
    with ThreadPoolExecutor(6) as pool:
        results = dict(zip(urls, pool.map(poll, urls)))

    FEED_CACHE.parent.mkdir(parents=True, exist_ok=True)
    directory_fd = os.open(FEED_CACHE.parent, os.O_RDONLY)
    try:
        fcntl.flock(directory_fd, fcntl.LOCK_EX)
        latest = json.loads(FEED_CACHE.read_text()) if FEED_CACHE.exists() else {}
        for url, result in results.items():
            # A newer card refresh can finish while a full run is still polling.
            current = latest.get(url, {})
            if current != cache.get(url, {}) and current.get('checked', '') > result.get('checked', ''):
                continue
            latest[url] = result
        tmp = FEED_CACHE.with_suffix('.tmp')
        tmp.write_text(json.dumps(latest, ensure_ascii=False, indent=2)+'\n')
        tmp.replace(FEED_CACHE)
    finally:
        os.close(directory_fd)
    return len(urls), sum(bool(latest[u].get('failed')) for u in urls)


def collect(sources, refresh, channels):
    if refresh:
        refresh_cache(sources, channels)
    cache = json.loads(FEED_CACHE.read_text()) if FEED_CACHE.exists() else {}
    output = {}
    for name, links in sources.items():
        items = {}
        status = []
        person = name.split(' (')[0]
        for host,feed_url in channels.items():
            if any(label.startswith('Feed · ') and link == feed_url for label,link in links):
                continue
            for row in cache.get(feed_url,{}).get('items',[]):
                guest = row[1]
                if host.startswith('Lex Fridman archive'):
                    guest = guest.split(':',1)[0]
                elif host.startswith('Dwarkesh Podcast archive'):
                    guest = re.split(r' [–—-] ',guest,1)[0]
                elif host == 'All-In archive' and re.match(r'^E\d+:',guest):
                    guest = re.split(r'\bwith ',guest,flags=re.I)[-1] if ' with ' in guest.lower() else ''
                if person == 'Michael Jordan':
                    guest = re.sub(r'Michael I\.? Jordan','Michael Jordan',guest)
                if person+' Award' in guest:
                    continue
                if re.search(r'(?<!\w)' + re.escape(person) + r'(?!\w)',guest,re.I):
                    items[row[2]] = row + [host+' · Title match']

        for label,url in links:
            if re.match(r'^\d{4}-\d{2}-\d{2} · ',label):
                date,host,title = label.split(' · ',2)
                items[url] = [datetime.fromisoformat(date).replace(tzinfo=IST).isoformat(),title,url,host]
            if not label.startswith('Feed · '):
                continue
            feed = cache.get(url,{})
            status.append([label[7:],feed.get('checked'),bool(feed.get('failed'))])
            for row in feed.get('items',[])[:5]:
                items[row[2]] = row+[label[7:]]
        output[name] = {'items':sorted(items.values(),reverse=True), 'feeds':status}
    return output


def people(path):
    """Adapt structured profiles to the Library and feed collector's link lists."""
    seen = set()
    for profile in json.loads(path.read_text()):
        name, topic = profile['name'], profile['topic']
        if not name.strip() or not topic.strip() or name in seen:
            raise ValueError(f'Invalid or duplicate person: {name}')
        seen.add(name)
        official = [(item['label'], item['url']) for item in profile.get('official', [])]
        links = official.copy()
        for item in profile.get('entries', []):
            label = item['title']
            if 'date' in item:
                date = datetime.strptime(item['date'], '%Y-%m-%d').date()
                label = f"{date} · {item['source']} · {label}"
            links.append((label, item['url']))
        for feed in profile.get('feeds', []):
            links.append(('Feed · ' + feed['label'], feed['url']))
        for label, url in links:
            target = urlsplit(url)
            if not label.strip() or target.scheme not in ('http', 'https') or not target.hostname:
                raise ValueError(f'Invalid link for {name}: {url}')
        yield topic, name, official, links


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Export People for a static site using only Python’s standard library.')
    parser.add_argument('directory', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--refresh', action='store_true', help='Fetch feeds before exporting')
    args = parser.parse_args()
    if args.output.resolve() in {FEED_CACHE.resolve(), CHANNELS.resolve(), args.directory.resolve(),
                                 PEOPLE.resolve(), Path(__file__).resolve()}:
        parser.error('Choose a separate output file')
    rows = list(people(args.directory))
    updates = collect({name: links for _, name, _, links in rows}, args.refresh, hosts())
    profiles = []
    for topic, name, official, links in rows:
        profile = updates[name]
        profiles.append(dict(name=name, topic=topic,
            official=[dict(label=l,url=u) for l,u in official],
            entries=[dict(label=l,url=u) for l,u in links if (l,u) not in official and not l.startswith('Feed · ')],
            sources=[dict(label=label, url=url) for label,url in links],
            feeds=[dict(label=label, last_success=stamp, failed=failed)
                   for label,stamp,failed in profile['feeds']],
            updates=[dict(date=date, title=title, url=url, source=source)
                     for date,title,url,source in profile['items']]))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(profiles, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
