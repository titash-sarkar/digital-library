"""Refresh public preview images for linked library resources."""
import argparse
import concurrent.futures
import html
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from paths import DIST, PEOPLE, THUMBNAILS
from portraits import portrait

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--people-only', action='store_true', help='Fetch only missing People portraits')
args = parser.parse_args()

urls = set()
if not args.people_only:
    catalog = DIST / 'library.json'
    if not catalog.is_file():
        parser.error('Run python3 scripts/build.py first to generate dist/library.json')
    library = json.loads(catalog.read_text())['data']
    urls = {row[2] for category,rows in library.items() if category!='People' for row in rows if not row[3]}
meta = re.compile(r'<meta\b[^>]*>', re.I)
attrs = re.compile(r'([\w:-]+)\s*=\s*(?:"([^"]*)"|\'([^\']*)\'|([^\s>]+))')
yt_hosts = ('www.youtube.com', 'youtube.com', 'youtu.be', 'www.youtu.be', 'm.youtube.com')
image_keys = ('og:image:secure_url', 'og:image', 'og:image:url', 'twitter:image:src', 'twitter:image', 'image')
ua = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.0.0 Safari/537.36'
headers = {'User-Agent': ua, 'Accept': 'text/html,application/xhtml+xml,*/*;q=0.8', 'Accept-Language': 'en-US,en;q=0.9'}

def extract_meta_image(body, base_url):
    found = {}
    for tag in meta.findall(body):
        parsed_attrs = {k.lower(): (v1 or v2 or v3) for k, v1, v2, v3 in attrs.findall(tag)}
        key = (parsed_attrs.get('property') or parsed_attrs.get('name') or parsed_attrs.get('itemprop') or '').lower()
        val = html.unescape(parsed_attrs.get('content', '')).strip()
        if key in image_keys and val and key not in found:
            found[key] = urllib.parse.urljoin(base_url, val)
    return next((found[k] for k in image_keys if k in found), '')

def normalize_https(image):
    if image.startswith('http://'):
        return 'https://' + image[len('http://'):]
    return image if image.startswith('https://') else ''

def youtube_video_id(parsed):
    if parsed.hostname in ('youtu.be', 'www.youtu.be'):
        return parsed.path.lstrip('/').split('/')[0]
    if parsed.path == '/watch':
        return urllib.parse.parse_qs(parsed.query).get('v', [''])[0]
    return ''

def fetch(url):
    parsed = urllib.parse.urlsplit(url)
    host = (parsed.hostname or '').lower()
    if host.endswith('google.com') and host != 'deepmind.google':
        return url, ''
    youtube = host in yt_hosts
    if youtube:
        is_video_or_list = parsed.path in ('/watch', '/playlist') or host in ('youtu.be', 'www.youtu.be')
        if is_video_or_list:
            lookup = 'https://www.youtube.com/oembed?' + urllib.parse.urlencode({'url': url, 'format': 'json'})
            try:
                with urllib.request.urlopen(urllib.request.Request(lookup, headers=headers), timeout=9) as response:
                    image = normalize_https(json.load(response).get('thumbnail_url', ''))
                    if image:
                        return url, image
            except (OSError, ValueError, KeyError, urllib.error.HTTPError):
                pass
    try:
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=12) as response:
            final_url = response.geturl()
            content_type = response.headers.get('Content-Type', '').lower()
            if 'html' not in content_type and content_type:
                return url, ''
            limit = 1500000 if youtube else 500000
            body = response.read(limit).decode('utf-8', 'ignore')
            image = normalize_https(extract_meta_image(body, final_url))
            if 'arxiv.org/static/' in image or 'arxiv-logo' in image:
                image = ''
            if image:
                return url, image
    except (OSError, ValueError, KeyError, urllib.error.HTTPError):
        pass
    if youtube:
        vid = youtube_video_id(parsed)
        if vid:
            return url, f'https://i.ytimg.com/vi/{vid}/hqdefault.jpg'
    return url, ''

thumb_path = THUMBNAILS
existing = json.loads(thumb_path.read_text()) if thumb_path.exists() else {}
missing = sorted(u for u in urls if not existing.get(u))

def valid_image(pair):
    url, image = pair
    if not image:
        return None
    if image.startswith('data:image/'):
        return url, image
    try:
        req = urllib.request.Request(image.split('#', 1)[0], headers={'User-Agent': ua, 'Accept': 'image/*,*/*;q=0.8'})
        with urllib.request.urlopen(req, timeout=10) as response:
            if not response.headers.get('Content-Type', '').lower().startswith('image/'):
                return None
        return url, image
    except (OSError, ValueError, urllib.error.HTTPError):
        return None

with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
    fetched = dict(pool.map(fetch, missing))
with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
    added = dict(pair for pair in pool.map(valid_image, fetched.items()) if pair)

people = [row for row in json.loads(PEOPLE.read_text()) if row.get('portrait')
          and not existing.get('person/' + row['name'])]
with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
    added.update(pair for pair in pool.map(portrait, people) if pair)

images = dict(sorted({**added, **existing}.items()))
thumb_path.write_text(json.dumps(images, indent=2, ensure_ascii=False)+'\n')
portraits = sum(key.startswith('person/') for key in images)
print(f'{len(images)} images including {portraits} portraits ({len(added)} new, {len(existing)} kept)')
