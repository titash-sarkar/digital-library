"""Prepare a standalone static-site directory without the private feed cache."""
import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from feeds import collect
from paths import APP, BLOG


def write(name, text):
    path = BLOG / name
    if path.exists() and path.read_text() == text:
        return
    with NamedTemporaryFile(mode='w', dir=BLOG.parent, delete=False) as temp:
        temp.write(text)
    staged = Path(temp.name)
    staged.chmod(0o644)
    staged.replace(path)


def export_blog(template, library, images, sources, profiles):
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
    start = """(async()=>{
document.querySelector('h1').textContent='Loading Library…';
"""
    end = """})().catch(()=>{
 document.querySelector('h1').textContent='Library unavailable';
 document.querySelector('#intro').textContent='Could not load the Library. Please reload the page.';
});"""
    html = template.replace('/*INIT*/', start + (APP / 'blog.js').read_text()).replace('/*END*/', end)
    BLOG.mkdir(parents=True, exist_ok=True)
    write('library.json', json.dumps(data, ensure_ascii=False, indent=2) + '\n')
    write('people-updates.json', json.dumps(updates, ensure_ascii=False, indent=2) + '\n')
    write('index.html', html)
