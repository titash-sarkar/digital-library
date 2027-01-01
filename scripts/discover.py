"""Search for new podcast appearances outside the Library refresh path."""
import argparse
import json
import re
import sys
import time
import unicodedata
from datetime import datetime
from pathlib import Path
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

from feeds import IST, collect, hosts, people

from paths import PEOPLE, CACHE_DIR


def normalized(text):
    return ' '.join(re.findall(r'[a-z0-9]+', unicodedata.normalize('NFKD',text).casefold()))


def show_key(name):
    return re.sub(r'\b(the|podcast|archive|show|patel)\b','',normalized(name)).strip()


def search(name):
    params = urlencode(dict(term=name, media='podcast', entity='podcastEpisode', limit=100))
    request = Request('https://itunes.apple.com/search?' + params, headers={'User-Agent':'Fieldnotes/1.0'})
    with urlopen(request, timeout=20) as response:
        return json.load(response)['results']


def candidates(name, links, items, results):
    seen = {url for _,url in links} | {row[2] for row in items}
    titles = {normalized(row[1]) for row in items}
    shows = {(row[0][:10],show_key(row[3].split(' archive')[0])) for row in items}
    for entry in results:
        title = entry.get('trackName','')
        publisher = entry.get('collectionName','')
        link = entry.get('trackViewUrl','').split('&uo=')[0]
        if urlsplit(link).hostname != 'podcasts.apple.com' or not publisher:
            continue
        date = entry.get('releaseDate','')[:10]
        if not re.fullmatch(r'\d{4}-\d{2}-\d{2}',date) or date > datetime.now(IST).date().isoformat():
            continue
        if ' '+normalized(name)+' ' not in ' '+normalized(title)+' ':
            continue
        if link in seen or normalized(title) in titles or (date,show_key(publisher)) in shows:
            continue
        seen.add(link)
        titles.add(normalized(title))
        yield dict(date=date, publisher=publisher, title=title, url=link)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--directory',type=Path,default=PEOPLE)
    selector = parser.add_mutually_exclusive_group(required=True)
    selector.add_argument('--person', action='append')
    selector.add_argument('--all',action='store_true')
    parser.add_argument('--output',type=Path,default=CACHE_DIR/'discovery-review.json')
    args = parser.parse_args()
    sources = {name:links for _,name,_,links in people(args.directory)}
    selected = list(sources) if args.all else args.person
    if set(selected)-sources.keys():
        parser.error('Use exact directory names')
    if args.output.resolve() in {args.directory.resolve(), PEOPLE.resolve()} or args.output.suffix != '.json' or args.output.name in {'people-updates.json','latest.json','thumbnails.json'}:
        parser.error('Choose a separate review JSON file')
    profiles = collect(sources,False,hosts())
    review = json.loads(args.output.read_text()) if args.output.exists() else {}
    errors = []
    for index,name in enumerate(selected):
        if index:
            time.sleep(3.2)
        query = name.split(' (')[0]
        try:
            rows = list(candidates(query,sources[name],profiles[name]['items'],search(query)))
        except (OSError, ValueError, KeyError) as exc:
            print(name,exc,file=sys.stderr)
            errors.append(name)
            if getattr(exc,'code',None) == 429:
                break
            continue
        review[name] = dict(checked=datetime.now(IST).isoformat(),candidates=rows)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        tmp = args.output.with_suffix('.tmp')
        tmp.write_text(json.dumps(review,indent=2,ensure_ascii=False)+'\n')
        tmp.replace(args.output)
        print(name,len(rows),'candidates')
    return int(bool(errors))


if __name__ == '__main__':
    sys.exit(main())
