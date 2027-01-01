"""Prepare the static site without the private feed cache."""
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from feeds import collect
from paths import SRC, DIST


def write(name, text):
    path = DIST / name
    if path.exists() and path.read_text() == text:
        return
    with NamedTemporaryFile(mode='w', dir=DIST.parent, delete=False) as temp:
        temp.write(text)
    staged = Path(temp.name)
    staged.chmod(0o644)
    staged.replace(path)


def export_site(library, images, sources, profiles):
    # Keep saved items available even when the updates request fails.
    links = {name: [(label, url) for label, url in rows if not label.startswith('Feed · ')]
             for name, rows in sources.items()}
    curated = collect(links, False, {})
    updates = {}
    for name, profile in profiles.items():
        curated[name]['official'] = profile['official']
        saved = {item[2] for item in curated[name]['items']}
        updates[name] = dict(items=[item for item in profile['items'] if item[2] not in saved],
                             feeds=profile['feeds'])
    data = dict(data=library, images=images, peopleSources=links, profiles=curated)
    html = (SRC / 'index.html').read_text()
    for filename, tag in [('styles.css', 'style'), ('app.js', 'script')]:
        source = (SRC / filename).read_text()
        html = html.replace(f'<!-- {filename} -->', f'<{tag}>\n{source}</{tag}>')
    DIST.mkdir(parents=True, exist_ok=True)
    write('library.json', json.dumps(data, ensure_ascii=False, indent=2) + '\n')
    write('people-updates.json', json.dumps(updates, ensure_ascii=False, indent=2) + '\n')
    write('index.html', html)
