"""Resolve People portraits from explicit sources. Avoid guessing namesakes."""
import json
import time
from urllib.parse import quote
from urllib.request import Request, urlopen

HEADERS = {'User-Agent': 'FieldnotesLibrary/1.0 (personal library portraits; https://github.com/titash-sarkar)'}


def resolve(source):
    if 'wikipedia' not in source:
        return source['image'], source['page']
    title = quote(source['wikipedia'].replace(' ', '_'))
    api = 'https://en.wikipedia.org/api/rest_v1/page/summary/' + title
    with urlopen(Request(api, headers=HEADERS), timeout=12) as response:
        page = json.load(response)
    if page.get('type') != 'standard':
        raise ValueError('Ambiguous page')
    image = page['thumbnail']['source'].split('?')[0]
    filename = image.split('/')[-2 if '/thumb/' in image else -1]
    wiki = 'commons.wikimedia.org' if '/commons/' in image else 'en.wikipedia.org'
    return image, 'https://' + wiki + '/wiki/File:' + filename


def portrait(person):
    try:
        time.sleep(.4)
        image, credit = resolve(person['portrait'])
        error = 'Invalid image'
        for candidate in dict.fromkeys([image, image.replace('thumb.wikimedia.org','upload.wikimedia.org')]):
            try:
                with urlopen(Request(candidate, headers=HEADERS), timeout=12) as response:
                    if response.headers.get_content_type().startswith('image/') and len(response.read(512)) == 512:
                        return 'person/' + person['name'], dict(src=candidate, credit=credit)
            except OSError as exc:
                error = str(exc)
        print(person['name'], error, flush=True)
    except (OSError, ValueError, KeyError) as exc:
        print(person['name'], exc, flush=True)
    return None
