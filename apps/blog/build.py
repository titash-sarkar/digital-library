"""Build the standalone Library from Markdown and cached feeds."""
import json
import argparse
from blog import export_blog
from feeds import collect, people, hosts, refresh_cache
import re
from paths import APP, KNOWLEDGE, PEOPLE, PAGE, STATE, THUMBNAILS
from urllib.parse import quote_plus, urlsplit

parser = argparse.ArgumentParser(description=__doc__)
mode = parser.add_mutually_exclusive_group()
mode.add_argument('--retry-failed', action='store_true', help='Retry failed or missing feeds only')
mode.add_argument('--refresh', action='store_true', help='Fetch live feeds before building')
args = parser.parse_args()

STATE.mkdir(parents=True, exist_ok=True)
temp = PAGE.with_suffix('.tmp')

library = {}
links = re.compile(r'\[([^\]]+)\]\((https?://[^)]+)\)')

def add(category, group, title, url='', query=''):
    title = title.strip()
    search = not url
    if url:
        assert urlsplit(url).scheme in ('http','https') and urlsplit(url).hostname
    if search:
        base = {'Books':'books.google.com/books?q=', 'Papers':'scholar.google.com/scholar?q='}.get(category,'www.google.com/search?q=')
        url = 'https://' + base + quote_plus(query or title)
    rows = library.setdefault(category, [])
    if not any(row[2] == url for row in rows):
        rows.append([group, title, url, search])

def lines(name):
    path, = KNOWLEDGE.glob('*/'+name+'.md')
    group = ''
    for line in path.read_text().splitlines():
        if line.startswith('## '):
            group = line[3:]
        elif re.match(r'^\s*(?:-|\d+\.) ', line):
            yield group, re.sub(r'^\s*(?:-|\d+\.) ', '', line).strip()

for file, cat, default in [
    ('educational-channels','YT channels and Playlists','Video & lectures'), ('courses','Courses',''), ('podcasts','Podcasts','Shows & interviews'),
    ('books','Books','Monthly reading'),
    ('papers','Papers','Research'), ('blogs','Blogs',''),
    ('read-it-later','Saved',''), ('study-path','Blogs','')]:
    for group, item in lines(file):
        group = group or default
        if file == 'study-path':
            if group != 'Software engineering blogs':
                continue
            category = 'Blogs'
        else:
            category = cat
        if item == 'The beginning of infinity':
            continue
        if item.startswith('http'):
            add(category,group,{'www.navalmanack.com':'Naval’s recommended reading','www.tensortonic.com':'TensorTonic'}.get(urlsplit(item).hostname,item),item)
        elif links.findall(item):
            for title,url in links.findall(item):
                add(category,group,title + (' · 3:03' if 't=183s' in url else ''),url)
        else:
            title = item.split(' — ')[0]
            if title.startswith('Attral'):
                title = 'Attral Edu · subscriber lessons'
            if category == 'Papers' and title.isupper():
                title = title.capitalize()
            add(category,group,title,query=('Karpathy '+title if group=='Code it up' else title))

official = {}
people_sources = {}
for topic, name, accounts, found in people(PEOPLE):
    official[name] = accounts
    url = 'person/' + name
    legacy = 'https://www.google.com/search?q=' + quote_plus(name+' official website')
    library.setdefault('People', []).append([topic, name, url, False, legacy])
    people_sources[name] = found

finance = (KNOWLEDGE/'information-diet/finance.md').read_text()
for row in finance.splitlines():
    if row.startswith('| '):
        for title,url in links.findall(row):
            add('Finance',row.split('|')[1].strip(),title,url)
for group, item in lines('finance'):
    if group.startswith('People'):
        group, item = item.split(' — ')
        group = group.strip('*')
    for name in re.split(', (?:and )?| and ',item.rstrip('.')):
        match = links.fullmatch(name)
        if match:
            add('Finance',group,*match.groups())
        elif name:
            add('Finance',group,name)

channels = hosts()
failed = 0
if args.refresh or args.retry_failed:
    checked, failed = refresh_cache(people_sources, channels, failed_only=args.retry_failed)
    print(f'{checked} feeds checked, {failed} failed')
profiles = collect(people_sources, False, channels)
images = json.loads(THUMBNAILS.read_text()) if THUMBNAILS.exists() else {}
images = {r[2]:images[r[2]] for rows in library.values() for r in rows if r[2] in images}
data = json.dumps([library,images,people_sources],ensure_ascii=False).replace('<',r'\u003c')
for name,links in official.items():
    profiles[name]['official'] = links
profile_data = json.dumps(profiles,ensure_ascii=False).replace('<',r'\u003c')
channels = json.dumps(channels).replace('<',r'\u003c')
refresh_js = (APP/'refresh.js').read_text().replace('/*CHANNELS*/',channels)
template = (APP/'template.html').read_text()
init = f'const [data,images,peopleSources]={data};\nconst profiles={profile_data};\n{refresh_js}'
temp.write_text(template.replace('/*END*/', '').replace('/*INIT*/', init))
export_blog(template, library, images, people_sources, profiles)
temp.replace(PAGE)
print({k:len(v) for k,v in library.items()})
if failed:
    raise SystemExit('Library rebuilt with cached results where available. Run again with --retry-failed.')
